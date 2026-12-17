from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import Candidate, CandidateMatch, Job, User
from app.routers.deps import get_current_user
from app.schemas.rag import RagQueryRequest, RagQueryResponse, RagStatusResponse
from app.services.audit import log_audit
from app.services.rag_service import RagService

router = APIRouter(prefix="/api/rag", tags=["RAG Resume Search"])


@router.post("/query", response_model=RagQueryResponse)
def query_resumes_rag(
    payload: RagQueryRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    allowed_candidate_ids: Optional[List[str]] = None

    if payload.job_id:
        job = db.query(Job).filter(Job.id == payload.job_id, Job.user_id == current_user.id).first()
        if not job:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
        matches = (
            db.query(CandidateMatch.candidate_id)
            .filter(CandidateMatch.job_id == job.id, CandidateMatch.user_id == current_user.id)
            .all()
        )
        allowed_candidate_ids = [row[0] for row in matches]

    if payload.candidate_ids:
        user_owned = (
            db.query(Candidate.id)
            .filter(Candidate.user_id == current_user.id, Candidate.id.in_(payload.candidate_ids))
            .all()
        )
        owned_ids = [row[0] for row in user_owned]
        if allowed_candidate_ids is not None:
            allowed_set = set(allowed_candidate_ids)
            allowed_candidate_ids = [cid for cid in owned_ids if cid in allowed_set]
        else:
            allowed_candidate_ids = owned_ids

    rag = RagService()
    result = rag.query(
        user_id=current_user.id,
        question=payload.question.strip(),
        top_k=payload.top_k,
        allowed_candidate_ids=allowed_candidate_ids,
    )

    log_audit(
        db,
        user_id=current_user.id,
        action="rag_query_executed",
        resource_type="rag",
        details={"citations_count": len(result["citations"]), "mode": result["mode"]},
    )
    db.commit()
    return RagQueryResponse(**result)


@router.get("/status", response_model=RagStatusResponse)
def get_rag_status(current_user: User = Depends(get_current_user)):
    stats = RagService().get_user_index_stats(current_user.id)
    return RagStatusResponse(**stats)
