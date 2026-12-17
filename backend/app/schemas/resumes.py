from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel


class ResumeResponse(BaseModel):
    id: str
    original_filename: str
    file_size: int
    mime_type: str
    sha256_hash: str
    page_count: int
    parse_status: str
    parse_error: Optional[str]
    candidate_id: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ProcessingJobResponse(BaseModel):
    id: str
    resume_id: Optional[str]
    job_id: Optional[str]
    task_type: str
    status: str
    progress: int
    message: str
    error_detail: Optional[str]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ResumeUploadResult(BaseModel):
    filename: str
    status: str  # processed | duplicate | failed
    duplicate: bool = False
    resume_id: Optional[str] = None
    candidate_id: Optional[str] = None
    processing_job_id: Optional[str] = None
    message: str


class BatchUploadResponse(BaseModel):
    total_files: int
    processed_count: int
    duplicate_count: int
    failed_count: int
    results: List[ResumeUploadResult]
