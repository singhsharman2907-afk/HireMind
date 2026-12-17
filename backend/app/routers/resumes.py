from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import Candidate, ProcessingJob, Resume, User
from app.routers.deps import get_current_user
from app.schemas.resumes import BatchUploadResponse, ProcessingJobResponse, ResumeResponse, ResumeUploadResult
from app.services.audit import log_audit
from app.services.document_parser import delete_stored_blob
from app.services.rag_service import RagService
from app.services.resume_pipeline import process_resume_upload

router = APIRouter(prefix="/api/resumes", tags=["Resumes"])


@router.post("/upload", response_model=ResumeUploadResult)
async def upload_single_resume(
    request: Request,
    file: UploadFile = File(...),
    job_id: Optional[str] = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    content = await file.read()
    ip_addr = request.client.host if request.client else None
    result = process_resume_upload(
        db=db,
        user=current_user,
        filename=file.filename or "resume",
        content=content,
        job_id=job_id or None,
        ip_address=ip_addr,
    )
    if result.status == "failed" and result.resume_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=result.message)
    return result


@router.post("/upload-batch", response_model=BatchUploadResponse)
async def upload_batch_resumes(
    request: Request,
    files: List[UploadFile] = File(...),
    job_id: Optional[str] = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not files:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No files provided.")
    if len(files) > 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Maximum 100 resumes can be uploaded per batch.",
        )

    ip_addr = request.client.host if request.client else None
    results: List[ResumeUploadResult] = []
    for upload in files:
        content = await upload.read()
        res = process_resume_upload(
            db=db,
            user=current_user,
            filename=upload.filename or "resume",
            content=content,
            job_id=job_id or None,
            ip_address=ip_addr,
        )
        results.append(res)

    return BatchUploadResponse(
        total_files=len(results),
        processed_count=sum(1 for r in results if r.status == "processed"),
        duplicate_count=sum(1 for r in results if r.status == "duplicate"),
        failed_count=sum(1 for r in results if r.status == "failed"),
        results=results,
    )


@router.get("", response_model=List[ResumeResponse])
def list_resumes(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    resumes = (
        db.query(Resume)
        .filter(Resume.user_id == current_user.id)
        .order_by(Resume.created_at.desc())
        .all()
    )
    out: List[ResumeResponse] = []
    for r in resumes:
        cand = db.query(Candidate).filter(Candidate.resume_id == r.id).first()
        out.append(
            ResumeResponse(
                id=r.id,
                original_filename=r.original_filename,
                file_size=r.file_size,
                mime_type=r.mime_type,
                sha256_hash=r.sha256_hash,
                page_count=r.page_count,
                parse_status=r.parse_status,
                parse_error=r.parse_error,
                candidate_id=cand.id if cand else None,
                created_at=r.created_at,
            )
        )
    return out


@router.get("/processing-jobs", response_model=List[ProcessingJobResponse])
def list_processing_jobs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    jobs = (
        db.query(ProcessingJob)
        .filter(ProcessingJob.user_id == current_user.id)
        .order_by(ProcessingJob.created_at.desc())
        .limit(50)
        .all()
    )
    return [ProcessingJobResponse.model_validate(j) for j in jobs]


@router.delete("/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_resume(
    resume_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    resume = db.query(Resume).filter(Resume.id == resume_id, Resume.user_id == current_user.id).first()
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found.")

    if resume.candidate:
        RagService().delete_candidate_vectors(resume.candidate.id)
    delete_stored_blob(resume.file_path)

    log_audit(
        db,
        user_id=current_user.id,
        action="resume_deleted",
        resource_type="resume",
        resource_id=resume.id,
        details={"filename": resume.original_filename},
    )
    db.delete(resume)
    db.commit()
    return None
