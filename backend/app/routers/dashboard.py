from __future__ import annotations

from collections import Counter
from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import (
    AuditLog,
    Candidate,
    CandidateMatch,
    ExtractedSkill,
    Job,
    ProcessingJob,
    Resume,
    User,
)
from app.routers.deps import get_current_user
from app.schemas.dashboard import AuditLogItem, DashboardOverviewResponse, JobApplicantsStat
from app.services.llm_client import LLMClient

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/overview", response_model=DashboardOverviewResponse)
def get_dashboard_overview(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    resumes = db.query(Resume).filter(Resume.user_id == current_user.id).all()
    jobs = db.query(Job).filter(Job.user_id == current_user.id).order_by(Job.created_at.desc()).all()
    candidates = db.query(Candidate).filter(Candidate.user_id == current_user.id).all()
    matches = db.query(CandidateMatch).filter(CandidateMatch.user_id == current_user.id).all()
    proc_jobs = (
        db.query(ProcessingJob)
        .filter(ProcessingJob.user_id == current_user.id)
        .order_by(ProcessingJob.created_at.desc())
        .limit(8)
        .all()
    )
    audit_logs = (
        db.query(AuditLog)
        .filter(AuditLog.user_id == current_user.id)
        .order_by(AuditLog.created_at.desc())
        .limit(12)
        .all()
    )

    cand_ids = [c.id for c in candidates]
    skills = (
        db.query(ExtractedSkill).filter(ExtractedSkill.candidate_id.in_(cand_ids)).all()
        if cand_ids
        else []
    )
    skill_counts = Counter(s.skill_name for s in skills)

    candidates_per_job: List[JobApplicantsStat] = []
    for j in jobs:
        j_matches = [m for m in matches if m.job_id == j.id]
        j_scores = [
            m.recruiter_override_score if m.recruiter_override_score is not None else m.overall_score
            for m in j_matches
        ]
        candidates_per_job.append(
            JobApplicantsStat(
                job_id=j.id,
                title=j.title,
                status=j.status,
                applicants=len(j_matches),
                shortlisted=sum(1 for m in j_matches if m.recruiter_decision == "shortlisted"),
                avg_score=round(sum(j_scores) / len(j_scores), 1) if j_scores else 0.0,
            )
        )

    all_scores = [
        m.recruiter_override_score if m.recruiter_override_score is not None else m.overall_score
        for m in matches
    ]
    avg_match = round(sum(all_scores) / len(all_scores), 1) if all_scores else 0.0

    proc_summary = Counter(p.status for p in proc_jobs)
    llm_client = LLMClient()

    return DashboardOverviewResponse(
        total_resumes_processed=sum(1 for r in resumes if r.parse_status == "completed"),
        active_jobs=sum(1 for j in jobs if j.status == "active"),
        total_jobs=len(jobs),
        total_candidates=len(candidates),
        shortlisted_candidates=sum(1 for c in candidates if c.status == "shortlisted"),
        average_match_score=avg_match,
        candidates_per_job=candidates_per_job,
        processing_status_summary={
            "completed": proc_summary.get("completed", 0),
            "processing": proc_summary.get("processing", 0),
            "queued": proc_summary.get("queued", 0),
            "failed": proc_summary.get("failed", 0),
        },
        recent_processing_jobs=[
            {
                "id": p.id,
                "status": p.status,
                "progress": p.progress,
                "message": p.message,
                "created_at": p.created_at,
            }
            for p in proc_jobs
        ],
        recent_activity=[AuditLogItem.model_validate(a) for a in audit_logs],
        top_skills=[{"skill": k, "count": v} for k, v in skill_counts.most_common(8)],
        ai_provider_status={
            "llm_backend": llm_client.active_llm_backend(),
            "embedding_backend": llm_client.active_embedding_backend(),
        },
    )


@router.get("/audit-logs", response_model=List[AuditLogItem])
def get_audit_logs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.user_id == current_user.id)
        .order_by(AuditLog.created_at.desc())
        .limit(50)
        .all()
    )
    return [AuditLogItem.model_validate(a) for a in logs]
