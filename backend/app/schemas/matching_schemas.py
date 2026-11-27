from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field


class CandidateMatchResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    application_id: int = Field(..., description="Application ID")
    candidate_id: int = Field(..., description="Candidate ID")
    candidate_name: str = Field(..., description="Extracted or registered name of candidate")
    candidate_email: Optional[str] = Field(None, description="Email of candidate")
    resume_path: Optional[str] = Field(None, description="Server storage path or filename")
    skill_score: float = Field(..., description="Skill match percentage (0.0 to 100.0)")
    similarity_score: float = Field(..., description="Semantic cosine similarity percentage (0.0 to 100.0)")
    final_score: float = Field(..., description="Weighted composite score: 0.60 * skill + 0.40 * semantic")
    status: str = Field(..., description="Application status (e.g., SCREENED)")
    rank: int = Field(..., description="Relative rank among candidates for this job")
    matched_skills: List[str] = Field(default_factory=list, description="Required skills matched in candidate resume")
    missing_skills: List[str] = Field(default_factory=list, description="Required skills absent in candidate resume")
    candidate_skills: List[str] = Field(default_factory=list, description="All technical skills extracted from candidate resume")


class JobScreeningResponse(BaseModel):
    job_id: int = Field(..., description="Job ID")
    job_title: str = Field(..., description="Job Title")
    required_skills: List[str] = Field(default_factory=list, description="Job required skills")
    total_candidates: int = Field(..., description="Number of candidate applications screened")
    candidates: List[CandidateMatchResponse] = Field(default_factory=list, description="Ranked candidates")


class ReindexResponse(BaseModel):
    total_candidates: int
    resumes_indexed: int
    candidates_with_skills_extracted: int
    message: str = "Reindexing and skill extraction complete"
