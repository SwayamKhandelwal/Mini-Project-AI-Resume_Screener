from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class JobBase(BaseModel):
    title: str = Field(
        ...,
        min_length=2,
        max_length=255,
        description="Title of the job position",
        examples=["Senior Python Developer"],
    )
    description: str = Field(
        ...,
        min_length=10,
        description="Comprehensive description of the job responsibilities and role",
        examples=["We are seeking an experienced Python developer proficient in FastAPI and PostgreSQL."],
    )
    required_skills: List[str] = Field(
        default_factory=list,
        description="List of skills required for the role",
        examples=[["Python", "FastAPI", "PostgreSQL", "Docker"]],
    )

    @field_validator("title")
    @classmethod
    def validate_title_not_empty(cls, v: str) -> str:
        trimmed = v.strip()
        if not trimmed:
            raise ValueError("Job title cannot be empty or only whitespace")
        return trimmed

    @field_validator("description")
    @classmethod
    def validate_description_not_empty(cls, v: str) -> str:
        trimmed = v.strip()
        if len(trimmed) < 10:
            raise ValueError("Job description must contain at least 10 non-whitespace characters")
        return trimmed

    @field_validator("required_skills", mode="before")
    @classmethod
    def clean_skills(cls, v):
        if isinstance(v, list):
            cleaned = []
            for item in v:
                if isinstance(item, str):
                    s = item.strip()
                    if s and s not in cleaned:
                        cleaned.append(s)
            return cleaned
        return v


class JobCreate(JobBase):
    pass


class JobUpdate(BaseModel):
    title: Optional[str] = Field(
        None,
        min_length=2,
        max_length=255,
        description="Updated job title",
        examples=["Lead Python Developer"],
    )
    description: Optional[str] = Field(
        None,
        min_length=10,
        description="Updated job description",
        examples=["Updated responsibilities for the lead developer role."],
    )
    required_skills: Optional[List[str]] = Field(
        None,
        description="Updated list of required skills",
        examples=[["Python", "FastAPI", "PostgreSQL", "Kubernetes"]],
    )

    @field_validator("title")
    @classmethod
    def validate_title_optional(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            trimmed = v.strip()
            if not trimmed:
                raise ValueError("Job title cannot be empty or only whitespace")
            return trimmed
        return v

    @field_validator("description")
    @classmethod
    def validate_description_optional(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            trimmed = v.strip()
            if len(trimmed) < 10:
                raise ValueError("Job description must contain at least 10 characters")
            return trimmed
        return v

    @field_validator("required_skills", mode="before")
    @classmethod
    def clean_skills_optional(cls, v):
        if isinstance(v, list):
            cleaned = []
            for item in v:
                if isinstance(item, str):
                    s = item.strip()
                    if s and s not in cleaned:
                        cleaned.append(s)
            return cleaned
        return v


class JobResponse(JobBase):
    id: int
    created_at: datetime
    application_count: Optional[int] = 0

    model_config = ConfigDict(from_attributes=True)


class MessageResponse(BaseModel):
    message: str
    detail: Optional[str] = None
