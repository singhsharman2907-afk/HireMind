from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class JobCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    department: Optional[str] = Field(default=None, max_length=120)
    location: Optional[str] = Field(default=None, max_length=120)
    employment_type: str = Field(default="Full-time", max_length=50)
    description: str = Field(min_length=20)
    required_skills: List[str] = Field(default_factory=list)
    optional_skills: List[str] = Field(default_factory=list)
    min_experience_years: float = Field(default=0.0, ge=0.0, le=50.0)
    education_requirement: Optional[str] = Field(default=None, max_length=200)
    status: str = Field(default="active", pattern="^(active|closed|draft)$")


class JobUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=200)
    department: Optional[str] = Field(default=None, max_length=120)
    location: Optional[str] = Field(default=None, max_length=120)
    employment_type: Optional[str] = Field(default=None, max_length=50)
    description: Optional[str] = Field(default=None, min_length=20)
    required_skills: Optional[List[str]] = None
    optional_skills: Optional[List[str]] = None
    min_experience_years: Optional[float] = Field(default=None, ge=0.0, le=50.0)
    education_requirement: Optional[str] = Field(default=None, max_length=200)
    status: Optional[str] = Field(default=None, pattern="^(active|closed|draft)$")


class JobResponse(BaseModel):
    id: str
    user_id: str
    title: str
    department: Optional[str]
    location: Optional[str]
    employment_type: str
    description: str
    required_skills: List[str]
    optional_skills: List[str]
    min_experience_years: float
    education_requirement: Optional[str]
    structured_requirements: Dict[str, Any]
    status: str
    applicant_count: int = 0
    shortlisted_count: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
