import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Set
from sqlalchemy.orm import Session
from app.core.config import settings
from app.models.db_models import Application, Candidate, CandidateSkill, Job
from app.services.skill_extractor import skill_extractor
from app.services.vector_service import vector_service

logger = logging.getLogger(__name__)


class MatchingService:
    """
    AI Matching & Scoring Engine.
    Combines:
    1. Exact skill matching against job requirements (default weight 60%).
    2. Dense semantic similarity using Sentence Transformers & ChromaDB (default weight 40%).
    
    Produces transparent, explainable rankings with explicit breakdowns
    of matched, missing, and candidate skills.
    """

    def __init__(
        self,
        weight_skills: float = settings.DEFAULT_WEIGHT_SKILLS,
        weight_semantic: float = settings.DEFAULT_WEIGHT_SEMANTIC,
        vector_svc: Optional[Any] = None,
        skill_ext: Optional[Any] = None,
    ):
        self.weight_skills = weight_skills
        self.weight_semantic = weight_semantic
        self.vector_service = vector_svc or vector_service
        self.skill_extractor = skill_ext or skill_extractor

    def calculate_skill_score(
        self,
        required_skills: Optional[List[str]],
        candidate_skills: Optional[List[str]],
    ) -> Tuple[float, List[str], List[str]]:
        """
        Calculates the skill match percentage and categorizes matched vs missing skills.
        
        Formula: (count of matched required skills / total required skills) * 100
        
        Edge case:
        If required_skills is empty (0 skills specified), fallback is 100.0% so
        the candidate is not penalized, allowing semantic similarity to drive ranking.
        """
        if not required_skills or len(required_skills) == 0:
            return 100.0, [], []

        # Canonicalize required skills using the extractor to handle case & alias variations
        req_canonical_map: Dict[str, str] = {}
        for req in required_skills:
            if not req or not req.strip():
                continue
            extracted = self.skill_extractor.extract_skills(req)
            canonical = extracted[0] if extracted else req.strip()
            req_canonical_map[canonical.lower()] = req.strip()

        if not req_canonical_map:
            return 100.0, [], []

        # Canonicalize candidate skills
        cand_canonical_set: Set[str] = set()
        if candidate_skills:
            for cand_skill in candidate_skills:
                if not cand_skill or not cand_skill.strip():
                    continue
                extracted = self.skill_extractor.extract_skills(cand_skill)
                canonical = extracted[0] if extracted else cand_skill.strip()
                cand_canonical_set.add(canonical.lower())

        matched_skills: List[str] = []
        missing_skills: List[str] = []

        for req_lower, req_original in req_canonical_map.items():
            if req_lower in cand_canonical_set:
                matched_skills.append(req_original)
            else:
                missing_skills.append(req_original)

        total_req = len(req_canonical_map)
        matched_count = len(matched_skills)
        skill_score = round((matched_count / total_req) * 100.0, 2)

        return skill_score, sorted(matched_skills), sorted(missing_skills)

    def calculate_final_score(
        self,
        skill_score: float,
        similarity_score: float,
        weight_skills: Optional[float] = None,
        weight_semantic: Optional[float] = None,
    ) -> float:
        """
        Computes the weighted composite final score:
        Final Score = (weight_skills * skill_score) + (weight_semantic * similarity_score)
        
        Clamped strictly to [0.0, 100.0].
        """
        w_skills = self.weight_skills if weight_skills is None else weight_skills
        w_semantic = self.weight_semantic if weight_semantic is None else weight_semantic

        raw_final = (w_skills * skill_score) + (w_semantic * similarity_score)
        clamped_final = max(0.0, min(100.0, raw_final))
        return round(clamped_final, 2)

    def match_and_score_job(
        self,
        job_id: int,
        db: Session,
        weight_skills: Optional[float] = None,
        weight_semantic: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        """
        Screens and scores all candidate applications for a specific job.
        
        Steps:
        1. Retrieves the job and its required skills.
        2. Retrieves all applications associated with the job.
        3. Extracts skills and embeds resumes for any candidates not yet processed.
        4. Queries ChromaDB for semantic similarity between the job description and candidate resumes.
        5. Computes skill match %, semantic similarity %, and final composite score.
        6. Updates application records in the database (skill_score, similarity_score, final_score, status='SCREENED').
        7. Returns ranked list of candidate matches ordered by final_score descending.
        """
        job = db.query(Job).filter(Job.id == job_id).first()
        if not job:
            raise ValueError(f"Job with ID {job_id} not found")

        applications = (
            db.query(Application)
            .filter(Application.job_id == job_id)
            .all()
        )

        if not applications:
            return []

        # Prepare candidates and ensure skills/embeddings exist
        candidate_ids = [app.candidate_id for app in applications]
        candidates = (
            db.query(Candidate)
            .filter(Candidate.id.in_(candidate_ids))
            .all()
        )
        candidates_by_id: Dict[int, Candidate] = {c.id: c for c in candidates}

        for cand in candidates:
            # 1. Ensure skills are extracted from resume text
            if cand.extracted_text and not cand.skills:
                extracted = self.skill_extractor.extract_skills(cand.extracted_text)
                if extracted:
                    self.skill_extractor.save_candidate_skills(db, cand.id, extracted)

            # 2. Ensure embedding exists in ChromaDB
            if cand.extracted_text:
                try:
                    self.vector_service.upsert_candidate_resume(
                        candidate_id=cand.id,
                        text=cand.extracted_text,
                        metadata={"name": cand.name or "", "email": cand.email or ""},
                    )
                except Exception as e:
                    logger.warning(f"Could not index candidate {cand.id} into ChromaDB: {e}")

        # Query semantic similarity scores for all candidate applications
        similarity_scores = self.vector_service.query_similarity_scores(
            query_text=job.description,
            candidate_ids=candidate_ids,
            top_k=len(candidate_ids),
        )

        # Calculate scores and update Application records
        ranked_results: List[Dict[str, Any]] = []

        for app in applications:
            cand = candidates_by_id.get(app.candidate_id)
            if not cand:
                continue

            try:
                # Gather candidate skills
                db_skills = (
                    db.query(CandidateSkill)
                    .filter(CandidateSkill.candidate_id == cand.id)
                    .all()
                )
                cand_skill_names = [s.skill_name for s in db_skills]

                # Compute skill match score
                skill_score, matched_skills, missing_skills = self.calculate_skill_score(
                    required_skills=job.required_skills,
                    candidate_skills=cand_skill_names,
                )

                # Retrieve similarity score (preserve previous if query returned nothing and previous exists)
                if cand.id in similarity_scores:
                    sim_score = similarity_scores[cand.id]
                elif app.similarity_score is not None:
                    sim_score = app.similarity_score
                else:
                    sim_score = 0.0

                # Compute composite final score
                final_score = self.calculate_final_score(
                    skill_score=skill_score,
                    similarity_score=sim_score,
                    weight_skills=weight_skills,
                    weight_semantic=weight_semantic,
                )

                # Update database application record
                app.skill_score = skill_score
                app.similarity_score = sim_score
                app.final_score = final_score

                # Recruiters maintain control of hiring decisions:
                # A recalculated score never automatically rejects or resets recruiter decisions (UNDER_REVIEW, SHORTLISTED, REJECTED)
                if app.status in ("APPLIED", None, ""):
                    app.status = "SCREENED"

            except Exception as e:
                logger.error(f"Error recalculating scores for application {app.id}: {e}. Retaining previous stored scores.")
                # Preserve previously stored scores if available
                skill_score = app.skill_score or 0.0
                sim_score = app.similarity_score or 0.0
                final_score = app.final_score or 0.0
                db_skills = db.query(CandidateSkill).filter(CandidateSkill.candidate_id == cand.id).all()
                cand_skill_names = [s.skill_name for s in db_skills]
                _, matched_skills, missing_skills = self.calculate_skill_score(
                    required_skills=job.required_skills,
                    candidate_skills=cand_skill_names,
                )

            ranked_results.append({
                "application_id": app.id,
                "candidate_id": cand.id,
                "candidate_name": cand.name or "Unknown Candidate",
                "candidate_email": cand.email or "",
                "resume_path": Path(cand.resume_path).name if cand.resume_path else "",
                "created_at": app.created_at,
                "skill_score": skill_score,
                "similarity_score": sim_score,
                "semantic_score": sim_score,
                "final_score": final_score,
                "status": app.status,
                "review_status": app.status,
                "matched_skills": matched_skills,
                "missing_skills": missing_skills,
                "candidate_skills": cand_skill_names,
            })

        # Commit score updates to database
        db.commit()

        # Stable sorting for equal scores:
        # Highest final_score first, ties broken by skill_score, then similarity_score, then stable application_id
        ranked_results.sort(
            key=lambda x: (
                -float(x["final_score"]),
                -float(x["skill_score"]),
                -float(x["similarity_score"]),
                int(x["application_id"]),
            )
        )

        # Assign rank position
        for idx, item in enumerate(ranked_results, start=1):
            item["rank"] = idx

        return ranked_results

    def get_ranked_candidates_for_job(
        self,
        job_id: int,
        db: Session,
        min_score: Optional[float] = None,
        status_filter: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Retrieves all candidates for a specific job, scored, stably sorted, and filtered.
        If any applications for the job have not yet been scored, automatically scores them.
        """
        job = db.query(Job).filter(Job.id == job_id).first()
        if not job:
            raise ValueError(f"Job with ID {job_id} not found")

        applications = (
            db.query(Application)
            .filter(Application.job_id == job_id)
            .all()
        )

        if not applications:
            return []

        # If any applications haven't been screened yet, execute screening
        needs_screening = any(
            app.final_score is None or (app.status == "APPLIED" and app.final_score == 0.0)
            for app in applications
        )
        if needs_screening:
            ranked = self.match_and_score_job(job_id=job_id, db=db)
        else:
            # Reconstruct ranked list from existing database scores
            ranked = []
            for app in applications:
                cand = app.candidate
                db_skills = (
                    db.query(CandidateSkill)
                    .filter(CandidateSkill.candidate_id == cand.id)
                    .all()
                )
                cand_skill_names = [s.skill_name for s in db_skills]
                skill_score, matched_skills, missing_skills = self.calculate_skill_score(
                    required_skills=job.required_skills,
                    candidate_skills=cand_skill_names,
                )

                sim_score = app.similarity_score or 0.0
                fin_score = app.final_score or 0.0

                ranked.append({
                    "application_id": app.id,
                    "candidate_id": cand.id,
                    "candidate_name": cand.name or "Unknown Candidate",
                    "candidate_email": cand.email or "",
                    "resume_path": Path(cand.resume_path).name if cand.resume_path else "",
                    "created_at": app.created_at,
                    "skill_score": app.skill_score if app.skill_score is not None else skill_score,
                    "similarity_score": sim_score,
                    "semantic_score": sim_score,
                    "final_score": fin_score,
                    "status": app.status,
                    "review_status": app.status,
                    "matched_skills": matched_skills,
                    "missing_skills": missing_skills,
                    "candidate_skills": cand_skill_names,
                })

            # Stable sort
            ranked.sort(
                key=lambda x: (
                    -float(x["final_score"]),
                    -float(x["skill_score"]),
                    -float(x["similarity_score"]),
                    int(x["application_id"]),
                )
            )
            for idx, item in enumerate(ranked, start=1):
                item["rank"] = idx

        # Apply filters
        filtered = ranked
        if min_score is not None:
            filtered = [item for item in filtered if item["final_score"] >= min_score]

        if status_filter is not None and status_filter.strip():
            target_status = status_filter.strip().upper()
            filtered = [item for item in filtered if item["status"].upper() == target_status]

        return filtered


# Global singleton instance
matching_service = MatchingService()
