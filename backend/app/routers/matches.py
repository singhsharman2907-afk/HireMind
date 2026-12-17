from __future__ import annotations

from collections import Counter
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import Candidate, CandidateMatch, ExtractedSkill, Job, User
from app.routers.deps import get_current_user
from app.schemas.candidates import CandidateMatchSummary
from app.schemas.matches import EvaluateMatchRequest, InsightsResponse, MatchOverrideRequest, SkillGapItem
from app.services.audit import log_audit
from app.services.matching_engine import CandidateMatchingAgent

router = APIRouter(prefix="/api/matches", tags=["Matching & Insights"])


@router.post("/evaluate", response_model=List[CandidateMatchSummary])
def evaluate_matches(
    payload: EvaluateMatchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = db.query(Job).filter(Job.id == payload.job_id, Job.user_id == current_user.id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    cand_query = db.query(Candidate).filter(Candidate.user_id == current_user.id)
    if payload.candidate_ids:
        cand_query = cand_query.filter(Candidate.id.in_(payload.candidate_ids))
    candidates = cand_query.all()

    matcher = CandidateMatchingAgent()
    out: List[CandidateMatchSummary] = []
    for cand in candidates:
        m = matcher.evaluate_candidate_for_job(
            db=db,
            user_id=current_user.id,
            job=job,
            candidate=cand,
            weights=current_user.match_weights,
        )
        out.append(
            CandidateMatchSummary(
                id=m.id,
                job_id=m.job_id,
                job_title=job.title,
                overall_score=m.overall_score,
                skill_score=m.skill_score,
                semantic_score=m.semantic_score,
                experience_score=m.experience_score,
                education_score=m.education_score,
                coverage_score=m.coverage_score,
                weights_used=m.weights_used,
                matched_required_skills=m.matched_required_skills,
                missing_required_skills=m.missing_required_skills,
                matched_optional_skills=m.matched_optional_skills,
                explanation=m.explanation,
                evidence_citations=m.evidence_citations,
                recruiter_override_score=m.recruiter_override_score,
                recruiter_decision=m.recruiter_decision,
                override_reason=m.override_reason,
                updated_at=m.updated_at,
            )
        )

    log_audit(
        db,
        user_id=current_user.id,
        action="matches_evaluated",
        resource_type="job",
        resource_id=job.id,
        details={"evaluated_count": len(out)},
    )
    db.commit()
    out.sort(key=lambda item: item.overall_score, reverse=True)
    return out


@router.patch("/{match_id}/override", response_model=CandidateMatchSummary)
def override_match(
    match_id: str,
    payload: MatchOverrideRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    match_obj = (
        db.query(CandidateMatch)
        .filter(CandidateMatch.id == match_id, CandidateMatch.user_id == current_user.id)
        .first()
    )
    if not match_obj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Candidate match record not found.")

    if payload.recruiter_override_score is not None:
        match_obj.recruiter_override_score = payload.recruiter_override_score
    if payload.recruiter_decision is not None:
        match_obj.recruiter_decision = payload.recruiter_decision
        # Reflect shortlist status on candidate profile cleanly
        if match_obj.candidate and payload.recruiter_decision == "shortlisted":
            match_obj.candidate.status = "shortlisted"
        elif match_obj.candidate and payload.recruiter_decision in ("hold", "declined") and match_obj.candidate.status == "new":
            match_obj.candidate.status = "reviewed"
    if payload.override_reason is not None:
        match_obj.override_reason = payload.override_reason.strip() or None

    log_audit(
        db,
        user_id=current_user.id,
        action="match_overridden",
        resource_type="candidate_match",
        resource_id=match_obj.id,
        details={
            "decision": match_obj.recruiter_decision,
            "has_override_score": match_obj.recruiter_override_score is not None,
        },
    )
    db.commit()
    db.refresh(match_obj)

    return CandidateMatchSummary(
        id=match_obj.id,
        job_id=match_obj.job_id,
        job_title=match_obj.job.title if match_obj.job else None,
        overall_score=match_obj.overall_score,
        skill_score=match_obj.skill_score,
        semantic_score=match_obj.semantic_score,
        experience_score=match_obj.experience_score,
        education_score=match_obj.education_score,
        coverage_score=match_obj.coverage_score,
        weights_used=match_obj.weights_used,
        matched_required_skills=match_obj.matched_required_skills,
        missing_required_skills=match_obj.missing_required_skills,
        matched_optional_skills=match_obj.matched_optional_skills,
        explanation=match_obj.explanation,
        evidence_citations=match_obj.evidence_citations,
        recruiter_override_score=match_obj.recruiter_override_score,
        recruiter_decision=match_obj.recruiter_decision,
        override_reason=match_obj.override_reason,
        updated_at=match_obj.updated_at,
    )


@router.get("/insights", response_model=InsightsResponse)
def get_matching_insights(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    candidates = db.query(Candidate).filter(Candidate.user_id == current_user.id).all()
    matches = db.query(CandidateMatch).filter(CandidateMatch.user_id == current_user.id).all()
    jobs = db.query(Job).filter(Job.user_id == current_user.id).all()

    cand_ids = [c.id for c in candidates]
    skills = (
        db.query(ExtractedSkill).filter(ExtractedSkill.candidate_id.in_(cand_ids)).all()
        if cand_ids
        else []
    )

    skill_supply = Counter(s.skill_name for s in skills)
    job_demand = Counter()
    for j in jobs:
        for req in j.required_skills or []:
            job_demand[req] += 1

    all_tracked_skills = set(job_demand.keys()) | {k for k, _ in skill_supply.most_common(10)}
    supply_vs_demand: List[SkillGapItem] = []
    for sk in sorted(all_tracked_skills, key=lambda x: (job_demand[x], skill_supply[x]), reverse=True)[:12]:
        demand = job_demand[sk]
        supply = skill_supply[sk]
        supply_vs_demand.append(
            SkillGapItem(
                skill=sk,
                demand_count=demand,
                supply_count=supply,
                gap=max(0, demand - supply),
            )
        )

    buckets = {"0-39": 0, "40-59": 0, "60-79": 0, "80-100": 0}
    eff_scores: List[float] = []
    decision_counts = Counter()
    for m in matches:
        sc = m.recruiter_override_score if m.recruiter_override_score is not None else m.overall_score
        eff_scores.append(sc)
        decision_counts[m.recruiter_decision] += 1
        if sc < 40:
            buckets["0-39"] += 1
        elif sc < 60:
            buckets["40-59"] += 1
        elif sc < 80:
            buckets["60-79"] += 1
        else:
            buckets["80-100"] += 1

    avg_score = round(sum(eff_scores) / len(eff_scores), 1) if eff_scores else 0.0

    return InsightsResponse(
        total_candidates=len(candidates),
        total_matches=len(matches),
        average_match_score=avg_score,
        score_distribution=[{"range": k, "count": v} for k, v in buckets.items()],
        top_candidate_skills=[{"skill": k, "count": v} for k, v in skill_supply.most_common(10)],
        skill_supply_vs_demand=supply_vs_demand,
        decision_breakdown=[
            {"decision": d, "count": decision_counts.get(d, 0)}
            for d in ["pending", "shortlisted", "hold", "declined"]
        ],
        responsible_ai_notice=(
            "HireMind computes explainable scores solely from technical skills, experience, education, "
            "and semantic relevance. Protected attributes are never inferred or used. Human review is required."
        ),
    )
