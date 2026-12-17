from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


class RagQueryRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    top_k: int = Field(default=6, ge=1, le=20)
    job_id: Optional[str] = None
    candidate_ids: Optional[List[str]] = None


class RagSourceCitation(BaseModel):
    candidate_id: str
    candidate_name: str
    resume_id: str
    section_type: str
    relevance_score: float
    excerpt: str


class RagQueryResponse(BaseModel):
    question: str
    answer: str
    mode: str  # llm | local_extractive
    citations: List[RagSourceCitation]
    ai_disclaimer: str


class RagStatusResponse(BaseModel):
    indexed_chunks: int
    indexed_candidates: int
    embedding_backend: str
    llm_backend: str
