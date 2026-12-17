from __future__ import annotations

from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class EvaluateMatchRequest(BaseModel):
    job_id: str
    candidate_ids: Optional[List[str]] = None  # If None, evaluate all user candidates


class MatchOverrideRequest(BaseModel):
    recruiter_override_score: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    recruiter_decision: Optional[str] = Field(
        default=None, pattern="^(pending|shortlisted|hold|declined)$"
    )
    override_reason: Optional[str] = Field(default=None, max_length=1000)


class SkillGapItem(BaseModel):
    skill: str
    demand_count: int
    supply_count: int
    gap: int


class InsightsResponse(BaseModel):
    total_candidates: int
    total_matches: int
    average_match_score: float
    score_distribution: List[Dict[str, int | str]]
    top_candidate_skills: List[Dict[str, int | str]]
    skill_supply_vs_demand: List[SkillGapItem]
    decision_breakdown: List[Dict[str, int | str]]
    responsible_ai_notice: str
