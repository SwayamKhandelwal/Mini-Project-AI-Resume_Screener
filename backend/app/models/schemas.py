from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime

class WorkExperience(BaseModel):
    role: str
    company: Optional[str] = "Confidential"
    duration: Optional[str] = ""
    years: Optional[float] = 0.0
    description: Optional[str] = ""

class ResumeData(BaseModel):
    id: str
    filename: str
    name: Optional[str] = "Candidate"
    email: Optional[str] = ""
    phone: Optional[str] = ""
    skills: List[str] = []
    experience_years: float = 0.0
    education_level: Optional[str] = "Bachelor's"
    education_details: List[str] = []
    work_history: List[WorkExperience] = []
    certifications: List[str] = []
    summary: Optional[str] = ""
    anonymized_text: Optional[str] = ""
    raw_text: Optional[str] = ""
    created_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())

class JobDescription(BaseModel):
    id: str
    title: str
    department: Optional[str] = "Engineering"
    required_skills: List[str] = []
    nice_to_have_skills: List[str] = []
    min_experience_years: float = 0.0
    target_education: Optional[str] = "Bachelor's"
    description: str
    created_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())

class MatchResult(BaseModel):
    candidate_id: str
    candidate_name: str
    job_id: str
    composite_score: float
    semantic_score: float
    skills_score: float
    experience_score: float
    education_score: float
    matched_skills: List[str] = []
    missing_skills: List[str] = []
    strengths: List[str] = []
    weaknesses: List[str] = []
    ai_summary: str = ""
    suggested_interview_questions: List[str] = []

class ConfigSettings(BaseModel):
    gemini_api_key: Optional[str] = ""
    blind_screening_default: bool = True
    weight_semantic: float = 0.35
    weight_skills: float = 0.35
    weight_experience: float = 0.20
    weight_education: float = 0.10
