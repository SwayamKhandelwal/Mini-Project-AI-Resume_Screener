import logging
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File
from sqlalchemy.orm import Session
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app.db.session import get_db
from app.models.db_models import Job, Candidate, Application
from app.models.job_schemas import JobCreate, JobUpdate, JobResponse, MessageResponse
from app.models.resume_schemas import ResumeUploadBatchResponse, ResumeUploadItemResult
from app.services.resume_service import ResumeParserService
from app.services.skill_extractor import skill_extractor
from app.services.vector_service import vector_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/jobs", tags=["Jobs"])


def _to_job_response(job: Job) -> JobResponse:
    app_count = len(job.applications) if job.applications else 0
    return JobResponse(
        id=job.id,
        title=job.title,
        description=job.description,
        required_skills=job.required_skills or [],
        created_at=job.created_at,
        application_count=app_count,
    )


@router.post(
    "",
    response_model=JobResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new Job",
    description="Creates a new job description with required skills.",
)
def create_job(job_in: JobCreate, db: Session = Depends(get_db)):
    job = Job(
        title=job_in.title,
        description=job_in.description,
        required_skills=job_in.required_skills,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return _to_job_response(job)


@router.get(
    "",
    response_model=List[JobResponse],
    summary="List all Jobs",
    description="Retrieves a list of all job postings with optional pagination.",
)
def list_jobs(
    skip: int = Query(0, ge=0, description="Number of items to skip"),
    limit: int = Query(50, ge=1, le=100, description="Max number of items to return"),
    db: Session = Depends(get_db),
):
    jobs = db.query(Job).order_by(Job.created_at.desc()).offset(skip).limit(limit).all()
    return [_to_job_response(j) for j in jobs]


@router.get(
    "/{job_id}",
    response_model=JobResponse,
    summary="Get Job by ID",
    description="Retrieves details of a specific job by its ID.",
)
def get_job(job_id: int, db: Session = Depends(get_db)):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job with ID {job_id} not found",
        )
    return _to_job_response(job)


@router.put(
    "/{job_id}",
    response_model=JobResponse,
    summary="Update a Job",
    description="Updates existing job title, description, or required skills.",
)
def update_job(job_id: int, job_in: JobUpdate, db: Session = Depends(get_db)):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job with ID {job_id} not found",
        )

    # Check if at least one field was provided for update
    update_data = job_in.model_dump(exclude_unset=True)
    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one field (title, description, or required_skills) must be provided to update.",
        )

    requirements_changed = False
    if job_in.title is not None:
        job.title = job_in.title
    if job_in.description is not None and job_in.description != job.description:
        job.description = job_in.description
        requirements_changed = True
    if job_in.required_skills is not None and job_in.required_skills != job.required_skills:
        job.required_skills = job_in.required_skills
        requirements_changed = True

    if requirements_changed:
        # Invalidate stored scores for this job so next ranking fetch recalculates fresh scores,
        # while preserving recruiter review decisions.
        db.query(Application).filter(Application.job_id == job_id).update(
            {
                Application.skill_score: None,
                Application.similarity_score: None,
                Application.final_score: None,
            }
        )
        logger.info("Job %s requirements updated; invalidated cached application scores.", job_id)

    db.commit()
    db.refresh(job)
    return _to_job_response(job)


@router.delete(
    "/{job_id}",
    response_model=MessageResponse,
    summary="Delete a Job",
    description="Deletes a job posting and cascades deletion to associated applications.",
)
def delete_job(job_id: int, db: Session = Depends(get_db)):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job with ID {job_id} not found",
        )

    db.delete(job)
    db.commit()
    return MessageResponse(
        message=f"Job {job_id} ('{job.title}') deleted successfully"
    )


@router.post(
    "/{job_id}/resumes",
    response_model=ResumeUploadBatchResponse,
    status_code=status.HTTP_200_OK,
    summary="Upload multiple PDF resumes for a job",
    description="Uploads and parses multiple PDF resumes for a specific job, extracts text and basic candidate info, and creates Application records.",
)
async def upload_resumes_for_job(
    job_id: int,
    files: List[UploadFile] = File(..., description="Multiple PDF resume files to upload and parse"),
    db: Session = Depends(get_db),
):
    # 1. Verify that the job exists
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job with ID {job_id} not found",
        )

    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No files provided for upload.",
        )

    results: List[ResumeUploadItemResult] = []

    for file in files:
        original_name = file.filename or "unknown.pdf"
        
        try:
            # Read file content safely
            file_bytes = await file.read()
        except Exception:
            results.append(
                ResumeUploadItemResult(
                    filename=original_name,
                    status="failed",
                    message="Failed to read uploaded file stream.",
                )
            )
            continue

        # Validate file
        is_valid, validation_error = ResumeParserService.validate_file(
            filename=original_name,
            content_type=file.content_type,
            file_bytes=file_bytes,
        )
        if not is_valid:
            results.append(
                ResumeUploadItemResult(
                    filename=original_name,
                    status="failed",
                    message=validation_error or "Invalid file format.",
                )
            )
            continue

        # Extract text using PyMuPDF
        parse_success, extracted_text, parse_error = ResumeParserService.extract_text_and_pages(file_bytes)
        if not parse_success:
            results.append(
                ResumeUploadItemResult(
                    filename=original_name,
                    status="failed",
                    message=parse_error or "Failed to extract text from PDF.",
                )
            )
            continue

        # Extract basic info
        basic_info = ResumeParserService.extract_basic_info(extracted_text)
        cand_email = basic_info.get("email")
        cand_name = basic_info.get("name")

        # Database transaction for this candidate and application
        # Check for existing candidate & duplicate application BEFORE writing file to disk
        saved_file_path: Optional[str] = None
        try:
            candidate = None
            if cand_email:
                candidate = db.query(Candidate).filter(Candidate.email == cand_email).first()

            if candidate is not None:
                existing_app = db.query(Application).filter(
                    Application.job_id == job_id,
                    Application.candidate_id == candidate.id,
                ).first()
                if existing_app:
                    logger.info(
                        "Rejected duplicate application for job_id=%s candidate_id=%s",
                        job_id,
                        candidate.id,
                    )
                    results.append(
                        ResumeUploadItemResult(
                            filename=original_name,
                            status="failed",
                            message=f"Duplicate application: Candidate {candidate.email or candidate.id} has already applied to this job.",
                            candidate_id=candidate.id,
                            candidate_name=candidate.name,
                            candidate_email=candidate.email,
                            application_id=existing_app.id,
                            text_length=len(extracted_text),
                        )
                    )
                    continue

            # Save file safely to disk only after validation and duplicate check pass
            try:
                saved_file_path = ResumeParserService.save_file_safely(file_bytes, original_name)
            except Exception:
                logger.error("Failed to store uploaded resume file safely for job_id=%s", job_id)
                results.append(
                    ResumeUploadItemResult(
                        filename=original_name,
                        status="failed",
                        message="Failed to safely store file on server.",
                    )
                )
                continue

            if candidate is None:
                candidate = Candidate(
                    name=cand_name,
                    email=cand_email,
                    resume_path=saved_file_path,
                    extracted_text=extracted_text,
                )
                db.add(candidate)
                db.flush()  # populate candidate.id
            else:
                # Update candidate resume and text if applying to a new job
                candidate.resume_path = saved_file_path
                candidate.extracted_text = extracted_text
                if cand_name and not candidate.name:
                    candidate.name = cand_name
                db.flush()

            # Create new Application record (scores left as None until screened)
            application = Application(
                job_id=job_id,
                candidate_id=candidate.id,
                skill_score=None,
                similarity_score=None,
                final_score=None,
                status="APPLIED",
            )
            db.add(application)
            db.commit()
            db.refresh(application)

            # Extract technical skills and store in candidate_skills
            try:
                extracted_skills = skill_extractor.extract_skills(extracted_text)
                if extracted_skills:
                    skill_extractor.save_candidate_skills(db, candidate.id, extracted_skills)
            except Exception as e:
                logger.warning("Error extracting skills for candidate_id=%s: %s", candidate.id, e)

            # Index candidate resume vector in ChromaDB
            try:
                vector_service.upsert_candidate_resume(
                    candidate_id=candidate.id,
                    text=extracted_text,
                    metadata={"name": candidate.name or "", "email": candidate.email or ""},
                )
            except Exception as e:
                logger.warning("Error indexing candidate_id=%s in ChromaDB: %s", candidate.id, e)

            results.append(
                ResumeUploadItemResult(
                    filename=original_name,
                    status="success",
                    message="Resume uploaded and parsed successfully.",
                    candidate_id=candidate.id,
                    candidate_name=candidate.name,
                    candidate_email=candidate.email,
                    application_id=application.id,
                    text_length=len(extracted_text),
                )
            )

        except IntegrityError:
            db.rollback()
            if saved_file_path:
                Path(saved_file_path).unlink(missing_ok=True)
            results.append(
                ResumeUploadItemResult(
                    filename=original_name,
                    status="failed",
                    message="Database integrity error: Duplicate application or invalid reference.",
                )
            )
        except Exception as exc:
            db.rollback()
            if saved_file_path:
                Path(saved_file_path).unlink(missing_ok=True)
            logger.error("Unexpected DB error saving application for job_id=%s: %s", job_id, type(exc).__name__)
            results.append(
                ResumeUploadItemResult(
                    filename=original_name,
                    status="failed",
                    message="Database error occurred while saving candidate application.",
                )
            )

    successful = sum(1 for r in results if r.status == "success")
    failed = len(results) - successful
    logger.info(
        "Resume upload batch completed for job_id=%s: total=%s succeeded=%s failed=%s",
        job_id,
        len(files),
        successful,
        failed,
    )

    return ResumeUploadBatchResponse(
        job_id=job_id,
        total_received=len(files),
        successful_count=successful,
        failed_count=failed,
        results=results,
    )
