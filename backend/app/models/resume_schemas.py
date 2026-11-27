from datetime import datetime
from typing import List, Optional, Any
from pydantic import BaseModel, ConfigDict


class ResumeUploadItemResult(BaseModel):
    filename: str
    status: str  # "success" or "failed"
    message: str
    candidate_id: Optional[int] = None
    candidate_name: Optional[str] = None
    candidate_email: Optional[str] = None
    application_id: Optional[int] = None
    text_length: Optional[int] = None


class ResumeUploadBatchResponse(BaseModel):
    job_id: int
    total_received: int
    successful_count: int
    failed_count: int
    results: List[ResumeUploadItemResult]
