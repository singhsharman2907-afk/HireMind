from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ExtractedSkillResponse(BaseModel):
    id: str
    skill_name: str
    normalized_name: str
    category: str
    proficiency_level: str
    years_used: Optional[float]
    evidence_snippet: Optional[str]

    model_config = {"from_attributes": True}


class ResumeAnalysisResponse(BaseModel):
    id: str
    agent_pipeline_version: str
    analysis_mode: str
    strengths: List[str]
    gaps_and_risks: List[str]
    ai_disclaimer: str
    created_at: datetime

    model_config = {"from_attributes": True}


class CandidateMatchSummary(BaseModel):
    id: str
    job_id: str
    job_title: Optional[str] = None
    overall_score: float
    skill_score: float
    semantic_score: float
    experience_score: float
    education_score: float
    coverage_score: float
    weights_used: Dict[str, float]
    matched_required_skills: List[str]
    missing_required_skills: List[str]
    matched_optional_skills: List[str]
    explanation: str
    evidence_citations: List[Dict[str, Any]]
    recruiter_override_score: Optional[float]
    recruiter_decision: str
    override_reason: Optional[str]
    updated_at: datetime

    model_config = {"from_attributes": True}


class CandidateListItem(BaseModel):
    id: str
    resume_id: str
    full_name: str
    email: Optional[str]
    phone: Optional[str]
    location: Optional[str]
    summary: str
    total_experience_years: float
    status: str
    skills: List[ExtractedSkillResponse] = Field(default_factory=list)
    top_match: Optional[CandidateMatchSummary] = None
    created_at: datetime


class CandidateDetailResponse(BaseModel):
    id: str
    resume_id: str
    full_name: str
    email: Optional[str]
    phone: Optional[str]
    location: Optional[str]
    summary: str
    total_experience_years: float
    education: List[Dict[str, Any]]
    work_experience: List[Dict[str, Any]]
    projects: List[Dict[str, Any]]
    certifications: List[str]
    status: str
    recruiter_notes: Optional[str]
    skills: List[ExtractedSkillResponse]
    analyses: List[ResumeAnalysisResponse]
    matches: List[CandidateMatchSummary]
    original_filename: Optional[str] = None
    raw_text_preview: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class CandidateUpdate(BaseModel):
    status: Optional[str] = Field(default=None, pattern="^(new|shortlisted|reviewed|archived)$")
    recruiter_notes: Optional[str] = None
    full_name: Optional[str] = Field(default=None, min_length=1, max_length=200)


class CandidateCompareRequest(BaseModel):
    candidate_ids: List[str] = Field(min_length=2, max_length=4)
    job_id: Optional[str] = None


class CandidateComparisonColumn(BaseModel):
    candidate_id: str
    full_name: str
    total_experience_years: float
    education: List[Dict[str, Any]]
    projects_count: int
    top_projects: List[str]
    skills: List[str]
    match_score: Optional[float] = None
    effective_score: Optional[float] = None
    matched_required_skills: List[str] = Field(default_factory=list)
    missing_required_skills: List[str] = Field(default_factory=list)
    explanation: str = ""
    recruiter_decision: str = "pending"


class CandidateCompareResponse(BaseModel):
    job_id: Optional[str]
    job_title: Optional[str]
    candidates: List[CandidateComparisonColumn]
    ai_comparison_summary: str
    ai_disclaimer: str
