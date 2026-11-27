import pytest
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.db_models import Job, Candidate, CandidateSkill, Application
from app.services.skill_extractor import SkillExtractor
from app.services.matching_service import MatchingService, matching_service
from app.services.vector_service import VectorService, vector_service


# =========================================================================
# 1. Skill Extraction & Boundary Tests
# =========================================================================

class TestSkillExtractor:
    def test_case_insensitive_matching(self):
        extractor = SkillExtractor()
        text = "I have strong experience in python, FASTAPI, and postgreSQL database."
        skills = extractor.extract_skills(text)
        assert "Python" in skills
        assert "FastAPI" in skills
        assert "PostgreSQL" in skills

    def test_word_boundaries_prevent_false_substrings(self):
        extractor = SkillExtractor()
        
        # 'Java' should not match inside 'JavaScript'
        text_js = "I specialize in JavaScript and TypeScript development."
        skills_js = extractor.extract_skills(text_js)
        assert "JavaScript" in skills_js
        assert "TypeScript" in skills_js
        assert "Java" not in skills_js

        # 'Go' should not match inside 'Google', 'going', or 'good'
        text_go = "I am going to Google for a good conference."
        skills_go = extractor.extract_skills(text_go)
        assert "Go" not in skills_go

        # 'Go' should match when it is a standalone word
        text_real_go = "Backend developer experienced with Go and Docker."
        skills_real_go = extractor.extract_skills(text_real_go)
        assert "Go" in skills_real_go
        assert "Docker" in skills_real_go

    def test_symbols_cplusplus_and_csharp(self):
        extractor = SkillExtractor()
        text = "High performance systems engineer using C++ and C# with .NET."
        skills = extractor.extract_skills(text)
        assert "C++" in skills
        assert "C#" in skills

    def test_alias_and_synonym_resolution(self):
        extractor = SkillExtractor()
        text = "Built microservices using springboot, k8s, postgres, and aws."
        skills = extractor.extract_skills(text)
        assert "Spring Boot" in skills
        assert "Kubernetes" in skills
        assert "PostgreSQL" in skills
        assert "AWS" in skills

    def test_rest_api_variations(self):
        extractor = SkillExtractor()
        text = "Designed RESTful APIs and modern REST API architectures."
        skills = extractor.extract_skills(text)
        assert "REST API" in skills

    def test_empty_or_none_text_handling(self):
        extractor = SkillExtractor()
        assert extractor.extract_skills("") == []
        assert extractor.extract_skills("   ") == []
        assert extractor.extract_skills(None) == []

    def test_save_candidate_skills_avoids_duplicates(self, db_session: Session):
        extractor = SkillExtractor()
        candidate = Candidate(name="Alice Doe", email="alice_unique@test.com")
        db_session.add(candidate)
        db_session.commit()
        db_session.refresh(candidate)

        # Initial save of 2 skills
        skills_1 = ["Python", "FastAPI"]
        saved_1 = extractor.save_candidate_skills(db_session, candidate.id, skills_1)
        assert len(saved_1) == 2

        # Second save of overlapping skills
        skills_2 = ["Python", "Docker", "FastAPI"]
        saved_2 = extractor.save_candidate_skills(db_session, candidate.id, skills_2)
        assert len(saved_2) == 3
        
        all_skills = [s.skill_name for s in saved_2]
        assert set(all_skills) == {"Python", "FastAPI", "Docker"}


# =========================================================================
# 2. Scoring Engine Tests
# =========================================================================

class TestScoringEngine:
    def test_skill_score_calculation(self):
        service = MatchingService()
        required = ["Python", "FastAPI", "PostgreSQL", "Docker"]
        candidate = ["Python", "PostgreSQL", "React"]

        score, matched, missing = service.calculate_skill_score(required, candidate)
        # 2 out of 4 matched = 50.0%
        assert score == 50.0
        assert matched == ["PostgreSQL", "Python"]
        assert missing == ["Docker", "FastAPI"]

    def test_zero_required_skills_fallback(self):
        service = MatchingService()
        # Edge case: No required skills specified in Job -> 100.0% fallback
        score, matched, missing = service.calculate_skill_score([], ["Python", "Git"])
        assert score == 100.0
        assert matched == []
        assert missing == []

        score_none, _, _ = service.calculate_skill_score(None, ["Python"])
        assert score_none == 100.0

    def test_final_score_formula_and_clamping(self):
        service = MatchingService(weight_skills=0.60, weight_semantic=0.40)
        
        # 0.60 * 80 + 0.40 * 70 = 48.0 + 28.0 = 76.0
        final = service.calculate_final_score(skill_score=80.0, similarity_score=70.0)
        assert final == 76.0

        # Clamping to [0, 100]
        assert service.calculate_final_score(skill_score=100.0, similarity_score=100.0) == 100.0
        assert service.calculate_final_score(skill_score=0.0, similarity_score=0.0) == 0.0


# =========================================================================
# 3. Vector Service Tests
# =========================================================================

class TestVectorService:
    def test_normalize_text(self):
        dirty = "  John   Doe \n\n Senior   Developer\r\n\tSkills: Python   "
        normalized = VectorService.normalize_text(dirty)
        assert normalized == "John Doe Senior Developer Skills: Python"

    def test_normalize_empty_text(self):
        assert VectorService.normalize_text("") == ""
        assert VectorService.normalize_text("   \n\t  ") == ""
        assert VectorService.normalize_text(None) == ""


# =========================================================================
# 4. End-to-End API Matching Tests
# =========================================================================

class TestMatchingAPI:
    def test_job_match_and_ranking_flow(self, client: TestClient, db_session: Session):
        # 1. Create a Job
        job = Job(
            title="Senior Python Backend Developer",
            description="Looking for an experienced Python developer with FastAPI and Docker experience.",
            required_skills=["Python", "FastAPI", "Docker", "PostgreSQL"],
        )
        db_session.add(job)
        db_session.commit()
        db_session.refresh(job)

        # 2. Create Candidate A (High match: 4/4 skills)
        cand_a = Candidate(
            name="Alice Smith",
            email="alice_match@example.com",
            extracted_text="Senior Engineer with Python, FastAPI, Docker, and PostgreSQL expertise.",
        )
        # Create Candidate B (Medium match: 2/4 skills)
        cand_b = Candidate(
            name="Bob Jones",
            email="bob_match@example.com",
            extracted_text="Web Developer skilled in Python and React.",
        )
        # Create Candidate C (Zero match: 0/4 skills)
        cand_c = Candidate(
            name="Charlie Brown",
            email="charlie_match@example.com",
            extracted_text="Accountant with Excel and QuickBooks experience.",
        )
        db_session.add_all([cand_a, cand_b, cand_c])
        db_session.commit()

        # 3. Create Applications for all three
        app_a = Application(job_id=job.id, candidate_id=cand_a.id, status="APPLIED")
        app_b = Application(job_id=job.id, candidate_id=cand_b.id, status="APPLIED")
        app_c = Application(job_id=job.id, candidate_id=cand_c.id, status="APPLIED")
        db_session.add_all([app_a, app_b, app_c])
        db_session.commit()

        # Mock vector service on matching_service instance
        mock_vec = MagicMock()
        mock_vec.query_similarity_scores.return_value = {
            cand_a.id: 85.0,
            cand_b.id: 60.0,
            cand_c.id: 20.0,
        }
        mock_vec.upsert_candidate_resume.return_value = True

        with patch.object(matching_service, "vector_service", mock_vec):
            # 4. Trigger Screening POST /api/jobs/{job_id}/match
            response = client.post(f"/api/jobs/{job.id}/match")
            assert response.status_code == 200
            data = response.json()

            assert data["job_id"] == job.id
            assert data["total_candidates"] == 3
            candidates = data["candidates"]

            # Candidate A should be Rank 1
            assert candidates[0]["candidate_id"] == cand_a.id
            assert candidates[0]["rank"] == 1
            assert candidates[0]["skill_score"] == 100.0  # 4/4
            assert candidates[0]["similarity_score"] == 85.0
            # final = 0.60 * 100 + 0.40 * 85 = 60 + 34 = 94.0
            assert candidates[0]["final_score"] == 94.0
            assert "Python" in candidates[0]["matched_skills"]
            assert "FastAPI" in candidates[0]["matched_skills"]

            # Candidate B should be Rank 2
            assert candidates[1]["candidate_id"] == cand_b.id
            assert candidates[1]["rank"] == 2
            assert candidates[1]["skill_score"] == 25.0  # 1/4 (Python)
            assert candidates[1]["similarity_score"] == 60.0
            # final = 0.60 * 25 + 0.40 * 60 = 15 + 24 = 39.0
            assert candidates[1]["final_score"] == 39.0

            # Candidate C should be Rank 3
            assert candidates[2]["candidate_id"] == cand_c.id
            assert candidates[2]["rank"] == 3
            assert candidates[2]["skill_score"] == 0.0
            assert candidates[2]["similarity_score"] == 20.0
            # final = 0.60 * 0 + 0.40 * 20 = 8.0
            assert candidates[2]["final_score"] == 8.0

            # 5. Verify database application records were updated
            db_session.refresh(app_a)
            assert app_a.status == "SCREENED"
            assert app_a.final_score == 94.0

            # 6. Verify GET /api/jobs/{job_id}/matches returns persisted ranked list
            get_res = client.get(f"/api/jobs/{job.id}/matches")
            assert get_res.status_code == 200
            get_data = get_res.json()
            assert get_data["total_candidates"] == 3
            assert get_data["candidates"][0]["candidate_name"] == "Alice Smith"

    def test_nonexistent_job_returns_404(self, client: TestClient):
        res = client.post("/api/jobs/9999/match")
        assert res.status_code == 404
        assert "not found" in res.json()["detail"].lower()

        get_res = client.get("/api/jobs/9999/matches")
        assert get_res.status_code == 404
