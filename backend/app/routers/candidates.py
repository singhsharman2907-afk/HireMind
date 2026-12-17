from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import Candidate, CandidateMatch, Job, User
from app.routers.deps import get_current_user
from app.schemas.candidates import (
    CandidateCompareRequest,
    CandidateCompareResponse,
    CandidateComparisonColumn,
    CandidateDetailResponse,
    CandidateListItem,
    CandidateMatchSummary,
    CandidateUpdate,
    ExtractedSkillResponse,
    ResumeAnalysisResponse,
)
from app.services.agents import ExplanationAndSummaryAgent
from app.services.audit import log_audit
from app.services.document_parser import delete_stored_blob
from app.services.matching_engine import CandidateMatchingAgent
from app.services.rag_service import AI_DISCLAIMER, RagService

router = APIRouter(prefix="/api/candidates", tags=["Candidates"])


def _match_to_summary(m: CandidateMatch) -> CandidateMatchSummary:
    return CandidateMatchSummary(
        id=m.id,
        job_id=m.job_id,
        job_title=m.job.title if m.job else None,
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


@router.get("", response_model=List[CandidateListItem])
def list_candidates(
    q: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    skill: Optional[str] = Query(default=None),
    job_id: Optional[str] = Query(default=None),
    min_score: Optional[float] = Query(default=None, ge=0.0, le=100.0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Candidate).filter(Candidate.user_id == current_user.id)
    if status_filter:
        query = query.filter(Candidate.status == status_filter)

    candidates = query.order_by(Candidate.created_at.desc()).all()
    results: List[CandidateListItem] = []

    q_low = q.lower().strip() if q else None
    skill_low = skill.lower().strip() if skill else None

    for c in candidates:
        skill_names = [s.skill_name.lower() for s in c.skills]
        if q_low:
            haystack = f"{c.full_name} {c.summary} {' '.join(skill_names)}".lower()
            if q_low not in haystack:
                continue
        if skill_low and not any(skill_low in sn for sn in skill_names):
            continue

        matches = [m for m in c.matches if (not job_id or m.job_id == job_id)]
        matches.sort(key=lambda m: m.recruiter_override_score if m.recruiter_override_score is not None else m.overall_score, reverse=True)
        top_match = _match_to_summary(matches[0]) if matches else None

        if job_id and not top_match:
            continue
        if min_score is not None:
            score_val = (
                top_match.recruiter_override_score
                if top_match and top_match.recruiter_override_score is not None
                else (top_match.overall_score if top_match else 0.0)
            )
            if score_val < min_score:
                continue

        results.append(
            CandidateListItem(
                id=c.id,
                resume_id=c.resume_id,
                full_name=c.full_name,
                email=c.email,
                phone=c.phone,
                location=c.location,
                summary=c.summary,
                total_experience_years=c.total_experience_years,
                status=c.status,
                skills=[ExtractedSkillResponse.model_validate(s) for s in c.skills],
                top_match=top_match,
                created_at=c.created_at,
            )
        )

    if job_id:
        results.sort(
            key=lambda item: (
                item.top_match.recruiter_override_score
                if item.top_match and item.top_match.recruiter_override_score is not None
                else (item.top_match.overall_score if item.top_match else 0.0)
            ),
            reverse=True,
        )

    return results


@router.post("/compare", response_model=CandidateCompareResponse)
def compare_candidates(
    payload: CandidateCompareRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    unique_ids = list(dict.fromkeys(payload.candidate_ids))
    candidates = (
        db.query(Candidate)
        .filter(Candidate.user_id == current_user.id, Candidate.id.in_(unique_ids))
        .all()
    )
    if len(candidates) < 2:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="At least two valid candidates in your workspace are required for comparison.",
        )

    target_job: Optional[Job] = None
    if payload.job_id:
        target_job = db.query(Job).filter(Job.id == payload.job_id, Job.user_id == current_user.id).first()
        if not target_job:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target job not found.")

    matcher = CandidateMatchingAgent()
    cand_by_id = {c.id: c for c in candidates}
    columns: List[CandidateComparisonColumn] = []

    for cid in unique_ids:
        c = cand_by_id.get(cid)
        if not c:
            continue

        match_obj: Optional[CandidateMatch] = None
        if target_job:
            match_obj = (
                db.query(CandidateMatch)
                .filter(
                    CandidateMatch.user_id == current_user.id,
                    CandidateMatch.job_id == target_job.id,
                    CandidateMatch.candidate_id == c.id,
                )
                .first()
            )
            if not match_obj:
                match_obj = matcher.evaluate_candidate_for_job(
                    db=db,
                    user_id=current_user.id,
                    job=target_job,
                    candidate=c,
                    weights=current_user.match_weights,
                )
                db.commit()

        effective_score = None
        if match_obj:
            effective_score = (
                match_obj.recruiter_override_score
                if match_obj.recruiter_override_score is not None
                else match_obj.overall_score
            )

        top_projects = [
            f"{p.get('name', 'Project')}: {p.get('description', '')[:120]}"
            for p in (c.projects or [])[:3]
            if isinstance(p, dict)
        ]

        columns.append(
            CandidateComparisonColumn(
                candidate_id=c.id,
                full_name=c.full_name,
                total_experience_years=c.total_experience_years,
                education=c.education or [],
                projects_count=len(c.projects or []),
                top_projects=top_projects,
                skills=[s.skill_name for s in c.skills],
                match_score=match_obj.overall_score if match_obj else None,
                effective_score=effective_score,
                matched_required_skills=match_obj.matched_required_skills if match_obj else [],
                missing_required_skills=match_obj.missing_required_skills if match_obj else [],
                explanation=match_obj.explanation if match_obj else c.summary[:220],
                recruiter_decision=match_obj.recruiter_decision if match_obj else "pending",
            )
        )

    summary = ExplanationAndSummaryAgent().summarize_comparison(
        job_title=target_job.title if target_job else None,
        columns=[col.model_dump() for col in columns],
    )

    return CandidateCompareResponse(
        job_id=target_job.id if target_job else None,
        job_title=target_job.title if target_job else None,
        candidates=columns,
        ai_comparison_summary=summary,
        ai_disclaimer=AI_DISCLAIMER,
    )


@router.get("/{candidate_id}", response_model=CandidateDetailResponse)
def get_candidate_detail(
    candidate_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    candidate = (
        db.query(Candidate)
        .filter(Candidate.id == candidate_id, Candidate.user_id == current_user.id)
        .first()
    )
    if not candidate:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Candidate not found.")

    raw_preview = None
    orig_filename = None
    if candidate.resume:
        orig_filename = candidate.resume.original_filename
        raw_preview = candidate.resume.raw_text[:2500] if candidate.resume.raw_text else None

    matches = sorted(candidate.matches, key=lambda m: m.overall_score, reverse=True)
    return CandidateDetailResponse(
        id=candidate.id,
        resume_id=candidate.resume_id,
        full_name=candidate.full_name,
        email=candidate.email,
        phone=candidate.phone,
        location=candidate.location,
        summary=candidate.summary,
        total_experience_years=candidate.total_experience_years,
        education=candidate.education or [],
        work_experience=candidate.work_experience or [],
        projects=candidate.projects or [],
        certifications=candidate.certifications or [],
        status=candidate.status,
        recruiter_notes=candidate.recruiter_notes,
        skills=[ExtractedSkillResponse.model_validate(s) for s in candidate.skills],
        analyses=[ResumeAnalysisResponse.model_validate(a) for a in candidate.analyses],
        matches=[_match_to_summary(m) for m in matches],
        original_filename=orig_filename,
        raw_text_preview=raw_preview,
        created_at=candidate.created_at,
        updated_at=candidate.updated_at,
    )


@router.patch("/{candidate_id}", response_model=CandidateDetailResponse)
def update_candidate(
    candidate_id: str,
    payload: CandidateUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    candidate = (
        db.query(Candidate)
        .filter(Candidate.id == candidate_id, Candidate.user_id == current_user.id)
        .first()
    )
    if not candidate:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Candidate not found.")

    if payload.status is not None:
        candidate.status = payload.status
    if payload.recruiter_notes is not None:
        candidate.recruiter_notes = payload.recruiter_notes
    if payload.full_name is not None:
        candidate.full_name = payload.full_name.strip()

    log_audit(
        db,
        user_id=current_user.id,
        action="candidate_updated",
        resource_type="candidate",
        resource_id=candidate.id,
        details={"status": candidate.status},
    )
    db.commit()
    return get_candidate_detail(candidate_id=candidate_id, current_user=current_user, db=db)


@router.delete("/{candidate_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_candidate(
    candidate_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    candidate = (
        db.query(Candidate)
        .filter(Candidate.id == candidate_id, Candidate.user_id == current_user.id)
        .first()
    )
    if not candidate:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Candidate not found.")

    resume = candidate.resume
    RagService().delete_candidate_vectors(candidate.id)
    if resume:
        delete_stored_blob(resume.file_path)

    log_audit(
        db,
        user_id=current_user.id,
        action="candidate_deleted",
        resource_type="candidate",
        resource_id=candidate.id,
        details={"data_minimization": True},
    )
    if resume:
        db.delete(resume)
    else:
        db.delete(candidate)
    db.commit()
    return None
