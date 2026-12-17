from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import Candidate, CandidateMatch, Job, User
from app.routers.deps import get_current_user
from app.schemas.candidates import CandidateMatchSummary
from app.schemas.jobs import JobCreate, JobResponse, JobUpdate
from app.services.agents import JobRequirementAnalysisAgent
from app.services.audit import log_audit
from app.services.matching_engine import CandidateMatchingAgent

router = APIRouter(prefix="/api/jobs", tags=["Jobs"])


def _to_job_response(db: Session, job: Job) -> JobResponse:
    matches = db.query(CandidateMatch).filter(CandidateMatch.job_id == job.id).all()
    shortlisted = sum(1 for m in matches if m.recruiter_decision == "shortlisted")
    return JobResponse(
        id=job.id,
        user_id=job.user_id,
        title=job.title,
        department=job.department,
        location=job.location,
        employment_type=job.employment_type,
        description=job.description,
        required_skills=job.required_skills,
        optional_skills=job.optional_skills,
        min_experience_years=job.min_experience_years,
        education_requirement=job.education_requirement,
        structured_requirements=job.structured_requirements,
        status=job.status,
        applicant_count=len(matches),
        shortlisted_count=shortlisted,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


@router.get("", response_model=List[JobResponse])
def list_jobs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    jobs = (
        db.query(Job)
        .filter(Job.user_id == current_user.id)
        .order_by(Job.created_at.desc())
        .all()
    )
    return [_to_job_response(db, j) for j in jobs]


@router.post("", response_model=JobResponse, status_code=status.HTTP_201_CREATED)
def create_job(
    payload: JobCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    analyzer = JobRequirementAnalysisAgent()
    structured = analyzer.run(
        title=payload.title,
        description=payload.description,
        required_skills=payload.required_skills,
        optional_skills=payload.optional_skills,
        min_experience_years=payload.min_experience_years,
        education_requirement=payload.education_requirement,
    )

    job = Job(
        user_id=current_user.id,
        title=payload.title.strip(),
        department=payload.department.strip() if payload.department else None,
        location=payload.location.strip() if payload.location else None,
        employment_type=payload.employment_type.strip(),
        description=payload.description.strip(),
        required_skills=structured["normalized_required_skills"],
        optional_skills=structured["normalized_optional_skills"],
        min_experience_years=payload.min_experience_years,
        education_requirement=payload.education_requirement,
        structured_requirements=structured,
        status=payload.status,
    )
    db.add(job)
    db.flush()

    log_audit(
        db,
        user_id=current_user.id,
        action="job_created",
        resource_type="job",
        resource_id=job.id,
        details={"title": job.title, "required_skills_count": len(job.required_skills)},
    )
    db.commit()
    db.refresh(job)
    return _to_job_response(db, job)


@router.get("/{job_id}", response_model=JobResponse)
def get_job(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = db.query(Job).filter(Job.id == job_id, Job.user_id == current_user.id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    return _to_job_response(db, job)


@router.put("/{job_id}", response_model=JobResponse)
def update_job(
    job_id: str,
    payload: JobUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = db.query(Job).filter(Job.id == job_id, Job.user_id == current_user.id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    if payload.title is not None:
        job.title = payload.title.strip()
    if payload.department is not None:
        job.department = payload.department.strip() or None
    if payload.location is not None:
        job.location = payload.location.strip() or None
    if payload.employment_type is not None:
        job.employment_type = payload.employment_type.strip()
    if payload.description is not None:
        job.description = payload.description.strip()
    if payload.required_skills is not None:
        job.required_skills = payload.required_skills
    if payload.optional_skills is not None:
        job.optional_skills = payload.optional_skills
    if payload.min_experience_years is not None:
        job.min_experience_years = payload.min_experience_years
    if payload.education_requirement is not None:
        job.education_requirement = payload.education_requirement
    if payload.status is not None:
        job.status = payload.status

    structured = JobRequirementAnalysisAgent().run(
        title=job.title,
        description=job.description,
        required_skills=job.required_skills,
        optional_skills=job.optional_skills,
        min_experience_years=job.min_experience_years,
        education_requirement=job.education_requirement,
    )
    job.required_skills = structured["normalized_required_skills"]
    job.optional_skills = structured["normalized_optional_skills"]
    job.structured_requirements = structured

    log_audit(
        db,
        user_id=current_user.id,
        action="job_updated",
        resource_type="job",
        resource_id=job.id,
        details={"title": job.title},
    )
    db.commit()
    db.refresh(job)
    return _to_job_response(db, job)


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = db.query(Job).filter(Job.id == job_id, Job.user_id == current_user.id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    log_audit(
        db,
        user_id=current_user.id,
        action="job_deleted",
        resource_type="job",
        resource_id=job.id,
        details={"title": job.title},
    )
    db.delete(job)
    db.commit()
    return None


@router.get("/{job_id}/applicants")
def get_job_applicants(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = db.query(Job).filter(Job.id == job_id, Job.user_id == current_user.id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    matches = (
        db.query(CandidateMatch)
        .filter(CandidateMatch.job_id == job.id, CandidateMatch.user_id == current_user.id)
        .order_by(CandidateMatch.overall_score.desc())
        .all()
    )

    results = []
    for m in matches:
        cand = m.candidate
        results.append(
            {
                "candidate_id": cand.id,
                "full_name": cand.full_name,
                "email": cand.email,
                "total_experience_years": cand.total_experience_years,
                "candidate_status": cand.status,
                "skills": [s.skill_name for s in cand.skills],
                "match": CandidateMatchSummary(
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
                ),
            }
        )
    return {"job": _to_job_response(db, job), "applicants": results}


@router.post("/{job_id}/match-all")
def match_all_candidates_for_job(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = db.query(Job).filter(Job.id == job_id, Job.user_id == current_user.id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    candidates = db.query(Candidate).filter(Candidate.user_id == current_user.id).all()
    matcher = CandidateMatchingAgent()
    evaluated = 0
    for cand in candidates:
        matcher.evaluate_candidate_for_job(
            db=db,
            user_id=current_user.id,
            job=job,
            candidate=cand,
            weights=current_user.match_weights,
        )
        evaluated += 1

    log_audit(
        db,
        user_id=current_user.id,
        action="job_batch_matched",
        resource_type="job",
        resource_id=job.id,
        details={"evaluated_candidates": evaluated},
    )
    db.commit()
    return {"job_id": job.id, "evaluated_candidates": evaluated}
