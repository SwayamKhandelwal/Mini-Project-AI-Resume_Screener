import logging
import math
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status as http_status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.db_models import Application, Candidate, CandidateSkill, Job
from app.schemas.matching_schemas import (
    CandidateMatchResponse,
    JobScreeningResponse,
    ReindexResponse,
)
from app.schemas.ranking_schemas import (
    CandidateRankingItem,
    JobCandidateRankingResponse,
)
from app.services.matching_service import matching_service
from app.services.vector_service import vector_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="", tags=["Candidate Ranking & AI Screening"])


@router.get(
    "/jobs/{job_id}/candidates",
    response_model=JobCandidateRankingResponse,
    status_code=http_status.HTTP_200_OK,
    summary="Get candidates ranked by match score with pagination and filtering",
    description="Retrieves candidate applications associated with the selected job, ranked by final match score with stable sorting. Supports pagination and filtering by minimum final score and review status.",
)
def get_ranked_candidates(
    job_id: int,
    page: int = Query(1, ge=1, description="Page number (1-based)"),
    page_size: int = Query(10, ge=1, le=100, description="Number of items per page"),
    min_score: Optional[float] = Query(
        None, ge=0.0, le=100.0, description="Filter candidates by minimum final score (0.0 to 100.0)"
    ),
    status_filter: Optional[str] = Query(
        None, alias="status", description="Filter candidates by review status (e.g. APPLIED, SCREENED, UNDER_REVIEW, SHORTLISTED, REJECTED)"
    ),
    db: Session = Depends(get_db),
):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail=f"Job with ID {job_id} not found",
        )

    try:
        ranked_list = matching_service.get_ranked_candidates_for_job(
            job_id=job_id,
            db=db,
            min_score=min_score,
            status_filter=status_filter,
        )
    except Exception as e:
        logger.error(f"Error retrieving ranked candidates for job {job_id}: {e}")
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error retrieving candidate rankings: {str(e)}",
        )

    total_items = len(ranked_list)
    total_pages = math.ceil(total_items / page_size) if total_items > 0 else 0

    # Paginate
    start_idx = (page - 1) * page_size
    end_idx = start_idx + page_size
    paged_items = ranked_list[start_idx:end_idx]

    return JobCandidateRankingResponse(
        job_id=job.id,
        job_title=job.title,
        total=total_items,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        items=[CandidateRankingItem(**item) for item in paged_items],
    )


@router.post(
    "/jobs/{job_id}/match",
    response_model=JobScreeningResponse,
    status_code=http_status.HTTP_200_OK,
    summary="Recalculate matching scores for all candidates associated with a job",
    description="Recalculates skill match % (60% weight), dense semantic similarity via ChromaDB (40% weight), and composite final score for all candidates who applied to the job. Preserves recruiter decisions (UNDER_REVIEW, SHORTLISTED, REJECTED) and safeguards previously stored scores if any processing error occurs.",
)
def match_candidates_for_job(
    job_id: int,
    weight_skills: Optional[float] = Query(
        None, ge=0.0, le=1.0, description="Override weight for skill matching (default: 0.60)"
    ),
    weight_semantic: Optional[float] = Query(
        None, ge=0.0, le=1.0, description="Override weight for semantic similarity (default: 0.40)"
    ),
    db: Session = Depends(get_db),
):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail=f"Job with ID {job_id} not found",
        )

    try:
        ranked_candidates = matching_service.match_and_score_job(
            job_id=job_id,
            db=db,
            weight_skills=weight_skills,
            weight_semantic=weight_semantic,
        )
    except Exception as e:
        logger.error(f"Error matching candidates for job {job_id}: {e}")
        # Rollback so partial updates do not corrupt or destroy previously stored state
        db.rollback()
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error recalculating candidate matches: {str(e)}",
        )

    return JobScreeningResponse(
        job_id=job.id,
        job_title=job.title,
        required_skills=job.required_skills or [],
        total_candidates=len(ranked_candidates),
        candidates=[CandidateMatchResponse(**cand) for cand in ranked_candidates],
    )


@router.get(
    "/jobs/{job_id}/matches",
    response_model=JobScreeningResponse,
    status_code=http_status.HTTP_200_OK,
    summary="Get ranked candidates for a job (unpaginated)",
    description="Retrieves the ranked candidate applications for a job ordered by final_score descending.",
)
def get_job_matches(
    job_id: int,
    db: Session = Depends(get_db),
):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail=f"Job with ID {job_id} not found",
        )

    ranked_candidates = matching_service.get_ranked_candidates_for_job(job_id=job_id, db=db)

    return JobScreeningResponse(
        job_id=job.id,
        job_title=job.title,
        required_skills=job.required_skills or [],
        total_candidates=len(ranked_candidates),
        candidates=[CandidateMatchResponse(**cand) for cand in ranked_candidates],
    )


@router.post(
    "/reindex",
    response_model=ReindexResponse,
    status_code=http_status.HTTP_200_OK,
    summary="Reindex all candidates and resumes",
    description="Maintenance utility: iterates over all candidates in the database, extracts skills from resumes, generates dense vector embeddings, and updates persistent ChromaDB storage.",
)
def reindex_all_resumes(db: Session = Depends(get_db)):
    try:
        result = vector_service.reindex_all_resumes(db=db)
        return ReindexResponse(**result)
    except Exception as e:
        logger.error(f"Reindex failed: {e}")
        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Reindexing failed: {str(e)}",
        )
