import logging
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.db_models import Application, CandidateSkill
from app.schemas.ranking_schemas import (
    ApplicationDetailResponse,
    ApplicationStatusResponse,
    ApplicationStatusUpdate,
)
from app.services.matching_service import matching_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/applications", tags=["Applications & Recruiter Review"])


@router.get(
    "/{application_id}",
    response_model=ApplicationDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Get application details and score breakdown",
    description="Retrieves comprehensive details for an individual candidate application, including job requirements, matched vs. missing skills, semantic similarity score, composite final score, review status, and resume text.",
)
def get_application_detail(
    application_id: int,
    db: Session = Depends(get_db),
):
    application = db.get(Application, application_id)
    if not application:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Application with ID {application_id} not found",
        )

    job = application.job
    candidate = application.candidate

    # Fetch candidate skills
    candidate_skills_records = (
        db.query(CandidateSkill)
        .filter(CandidateSkill.candidate_id == candidate.id)
        .all()
    )
    cand_skill_names = [s.skill_name for s in candidate_skills_records]

    # Calculate matched and missing skills against job requirements
    skill_score, matched_skills, missing_skills = matching_service.calculate_skill_score(
        required_skills=job.required_skills,
        candidate_skills=cand_skill_names,
    )

    # Use stored score if present, else calculated
    sim_score = application.similarity_score if application.similarity_score is not None else 0.0
    calc_skill_score = application.skill_score if application.skill_score is not None else skill_score
    fin_score = application.final_score if application.final_score is not None else 0.0

    # Never expose full server filesystem paths to API clients
    safe_resume_name = Path(candidate.resume_path).name if candidate.resume_path else None

    return ApplicationDetailResponse(
        application_id=application.id,
        job_id=job.id,
        job_title=job.title,
        job_required_skills=job.required_skills or [],
        candidate_id=candidate.id,
        candidate_name=candidate.name,
        candidate_email=candidate.email,
        resume_path=safe_resume_name,
        extracted_text=candidate.extracted_text,
        skill_score=calc_skill_score,
        semantic_score=sim_score,
        similarity_score=sim_score,
        final_score=fin_score,
        review_status=application.status,
        status=application.status,
        matched_skills=matched_skills,
        missing_skills=missing_skills,
        candidate_skills=cand_skill_names,
        created_at=application.created_at,
    )


@router.patch(
    "/{application_id}/status",
    response_model=ApplicationStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Update application review status",
    description="Updates the recruiter review status for an application. Supported statuses: UNDER_REVIEW, SHORTLISTED, REJECTED. Recruiters maintain full decision-making control; automated scores do not automatically change recruiter review states.",
)
def update_application_status(
    application_id: int,
    payload: ApplicationStatusUpdate,
    db: Session = Depends(get_db),
):
    application = db.get(Application, application_id)
    if not application:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Application with ID {application_id} not found",
        )

    previous_status = application.status
    new_status = payload.status

    application.status = new_status
    db.commit()
    db.refresh(application)

    logger.info(
        f"Application {application_id} status updated from '{previous_status}' to '{new_status}'"
    )

    return ApplicationStatusResponse(
        application_id=application.id,
        candidate_id=application.candidate_id,
        job_id=application.job_id,
        previous_status=previous_status,
        status=application.status,
        message=f"Application status successfully updated to '{new_status}'",
    )
