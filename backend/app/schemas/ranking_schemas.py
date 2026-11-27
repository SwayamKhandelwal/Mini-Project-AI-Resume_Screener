from datetime import datetime
from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class ReviewStatusEnum(str, Enum):
    APPLIED = "APPLIED"
    SCREENED = "SCREENED"
    UNDER_REVIEW = "UNDER_REVIEW"
    SHORTLISTED = "SHORTLISTED"
    REJECTED = "REJECTED"


class CandidateRankingItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    application_id: int = Field(..., description="Application ID")
    candidate_id: int = Field(..., description="Candidate ID")
    candidate_name: str = Field(..., description="Candidate name")
    candidate_email: Optional[str] = Field(None, description="Candidate email")
    resume_path: Optional[str] = Field(None, description="Path or filename of candidate resume")
    created_at: datetime = Field(..., description="Application creation timestamp")
    skill_score: float = Field(..., description="Skill match percentage (0.0 to 100.0)")
    semantic_score: float = Field(..., description="Semantic cosine similarity percentage (0.0 to 100.0)")
    similarity_score: float = Field(..., description="Semantic cosine similarity percentage (alias)")
    final_score: float = Field(..., description="Weighted final composite score (0.0 to 100.0)")
    rank: int = Field(..., description="Position in ranking among candidates")
    review_status: str = Field(..., description="Recruiter review status (e.g. APPLIED, SCREENED, UNDER_REVIEW, SHORTLISTED, REJECTED)")
    status: str = Field(..., description="Application review status")
    matched_skills: List[str] = Field(default_factory=list, description="Skills matched against job requirements")
    missing_skills: List[str] = Field(default_factory=list, description="Required skills missing from resume")
    candidate_skills: List[str] = Field(default_factory=list, description="All technical skills extracted from resume")


class JobCandidateRankingResponse(BaseModel):
    job_id: int = Field(..., description="Job ID")
    job_title: str = Field(..., description="Job title")
    total: int = Field(..., description="Total count of candidate applications matching filter criteria")
    page: int = Field(..., description="Current page number (1-based)")
    page_size: int = Field(..., description="Number of items per page")
    total_pages: int = Field(..., description="Total pages available")
    items: List[CandidateRankingItem] = Field(default_factory=list, description="Ranked candidate applications")


class ApplicationDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    application_id: int = Field(..., description="Application ID")
    job_id: int = Field(..., description="Job ID")
    job_title: str = Field(..., description="Job title")
    job_required_skills: List[str] = Field(default_factory=list, description="Job required skills")
    candidate_id: int = Field(..., description="Candidate ID")
    candidate_name: Optional[str] = Field(None, description="Candidate name")
    candidate_email: Optional[str] = Field(None, description="Candidate email")
    resume_path: Optional[str] = Field(None, description="Path to stored resume")
    extracted_text: Optional[str] = Field(None, description="Parsed text content from resume")
    skill_score: float = Field(..., description="Skill match percentage (0.0 to 100.0)")
    semantic_score: float = Field(..., description="Semantic similarity percentage (0.0 to 100.0)")
    similarity_score: float = Field(..., description="Semantic similarity percentage")
    final_score: float = Field(..., description="Weighted composite match score (0.0 to 100.0)")
    review_status: str = Field(..., description="Current review status")
    status: str = Field(..., description="Current review status")
    matched_skills: List[str] = Field(default_factory=list, description="Skills matched with job requirements")
    missing_skills: List[str] = Field(default_factory=list, description="Job skills missing from candidate")
    candidate_skills: List[str] = Field(default_factory=list, description="All technical skills recognized in candidate resume")
    created_at: datetime = Field(..., description="Application submission timestamp")


class ApplicationStatusUpdate(BaseModel):
    status: str = Field(
        ...,
        description="Updated review status. Must be one of: UNDER_REVIEW, SHORTLISTED, REJECTED",
        examples=["SHORTLISTED"],
    )

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        clean = v.strip().upper()
        allowed = {s.value for s in ReviewStatusEnum}
        if clean not in allowed:
            raise ValueError(
                f"Invalid review status '{v}'. Allowed statuses: {', '.join(sorted(allowed))}"
            )
        return clean


class ApplicationStatusResponse(BaseModel):
    application_id: int = Field(..., description="Application ID")
    candidate_id: int = Field(..., description="Candidate ID")
    job_id: int = Field(..., description="Job ID")
    previous_status: str = Field(..., description="Status before the update")
    status: str = Field(..., description="Updated review status")
    message: str = Field(..., description="Confirmation message")
