from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class JobApplicantsStat(BaseModel):
    job_id: str
    title: str
    status: str
    applicants: int
    shortlisted: int
    avg_score: float


class AuditLogItem(BaseModel):
    id: str
    action: str
    resource_type: str
    resource_id: Optional[str]
    details: Dict[str, Any]
    created_at: datetime

    model_config = {"from_attributes": True}


class DashboardOverviewResponse(BaseModel):
    total_resumes_processed: int
    active_jobs: int
    total_jobs: int
    total_candidates: int
    shortlisted_candidates: int
    average_match_score: float
    candidates_per_job: List[JobApplicantsStat]
    processing_status_summary: Dict[str, int]
    recent_processing_jobs: List[Dict[str, Any]]
    recent_activity: List[AuditLogItem]
    top_skills: List[Dict[str, int | str]]
    ai_provider_status: Dict[str, str]
