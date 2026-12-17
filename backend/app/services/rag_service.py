from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

import chromadb

from app.core.config import get_settings
from app.core.logging import logger
from app.models.models import Candidate
from app.services.llm_client import LLMClient
from app.services.skill_taxonomy import extract_skills_from_text

COLLECTION_NAME = "hiremind_resume_chunks"
AI_DISCLAIMER = (
    "AI-assisted retrieval summary based strictly on uploaded resume sections. "
    "Verify original candidate records before making hiring decisions."
)


class RagService:
    """ChromaDB-backed Retrieval-Augmented Generation over user-isolated resume chunks."""

    def __init__(self, llm_client: Optional[LLMClient] = None) -> None:
        self.settings = get_settings()
        self.llm = llm_client or LLMClient()
        self._client = chromadb.PersistentClient(path=self.settings.CHROMA_DIR)
        self._collection = self._client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )

    def index_candidate(self, candidate: Candidate, raw_text: str) -> int:
        """Chunk a candidate's parsed profile & raw resume text and store embeddings in ChromaDB."""
        self.delete_candidate_vectors(candidate.id)

        chunks = _build_candidate_chunks(candidate, raw_text)
        if not chunks:
            return 0

        ids = [f"{candidate.id}::chunk_{idx}" for idx in range(len(chunks))]
        documents = [c["text"] for c in chunks]
        metadatas = [
            {
                "user_id": candidate.user_id,
                "candidate_id": candidate.id,
                "candidate_name": candidate.full_name,
                "resume_id": candidate.resume_id,
                "section_type": c["section_type"],
            }
            for c in chunks
        ]
        embeddings = self.llm.embed_texts(documents)

        self._collection.upsert(
            ids=ids,
            documents=documents,
            metadatas=metadatas,
            embeddings=embeddings,
        )
        return len(chunks)

    def delete_candidate_vectors(self, candidate_id: str) -> None:
        try:
            self._collection.delete(where={"candidate_id": candidate_id})
        except Exception as exc:
            logger.warning("Failed deleting vectors for candidate %s: %s", candidate_id, type(exc).__name__)

    def get_user_index_stats(self, user_id: str) -> Dict[str, Any]:
        try:
            res = self._collection.get(where={"user_id": user_id}, include=["metadatas"])
            metas = res.get("metadatas") or []
            candidate_ids = {m.get("candidate_id") for m in metas if isinstance(m, dict) and m.get("candidate_id")}
            return {
                "indexed_chunks": len(metas),
                "indexed_candidates": len(candidate_ids),
                "embedding_backend": self.llm.active_embedding_backend(),
                "llm_backend": self.llm.active_llm_backend(),
            }
        except Exception:
            return {
                "indexed_chunks": 0,
                "indexed_candidates": 0,
                "embedding_backend": self.llm.active_embedding_backend(),
                "llm_backend": self.llm.active_llm_backend(),
            }

    def query(
        self,
        user_id: str,
        question: str,
        top_k: int = 6,
        allowed_candidate_ids: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        if allowed_candidate_ids is not None and len(allowed_candidate_ids) == 0:
            return {
                "question": question,
                "answer": "No candidates match the selected job or candidate filter.",
                "mode": "local_extractive",
                "citations": [],
                "ai_disclaimer": AI_DISCLAIMER,
            }

        where_filter: Dict[str, Any]
        if allowed_candidate_ids is not None:
            where_filter = {
                "$and": [
                    {"user_id": user_id},
                    {"candidate_id": {"$in": allowed_candidate_ids}},
                ]
            }
        else:
            where_filter = {"user_id": user_id}

        # Determine how many records exist for this user filter so Chroma doesn't fail on n_results > count
        existing = self._collection.get(where=where_filter, include=[])
        available_count = len(existing.get("ids") or [])
        if available_count == 0:
            return {
                "question": question,
                "answer": "No indexed resume chunks are available in your workspace yet. Upload resumes first.",
                "mode": "local_extractive",
                "citations": [],
                "ai_disclaimer": AI_DISCLAIMER,
            }

        n_results = min(max(top_k * 2, top_k), available_count)
        query_emb = self.llm.embed_texts([question])[0]
        raw = self._collection.query(
            query_embeddings=[query_emb],
            n_results=n_results,
            where=where_filter,
            include=["documents", "metadatas", "distances"],
        )

        docs = (raw.get("documents") or [[]])[0]
        metas = (raw.get("metadatas") or [[]])[0]
        dists = (raw.get("distances") or [[]])[0]

        # Rerank lightly with exact keyword/skill match boost while preserving semantic ordering
        query_skills = {s["normalized_name"] for s in extract_skills_from_text(question)}
        query_terms = {
            w for w in re.findall(r"[a-z0-9+#.]{2,}", question.lower())
            if w not in {"which", "candidates", "have", "with", "experience", "find", "compare", "skills", "projects", "and", "the", "who"}
        }

        scored_hits: List[Dict[str, Any]] = []
        for doc, meta, dist in zip(docs, metas, dists):
            if not isinstance(meta, dict) or meta.get("user_id") != user_id:
                continue
            semantic_sim = max(0.0, 1.0 - float(dist))
            doc_low = doc.lower()
            term_hits = sum(1 for t in query_terms if t in doc_low)
            skill_hits = sum(1 for sk in query_skills if sk in doc_low)
            combined_score = semantic_sim + 0.12 * term_hits + 0.2 * skill_hits
            scored_hits.append(
                {
                    "candidate_id": str(meta.get("candidate_id", "")),
                    "candidate_name": str(meta.get("candidate_name", "Candidate")),
                    "resume_id": str(meta.get("resume_id", "")),
                    "section_type": str(meta.get("section_type", "resume")),
                    "relevance_score": round(min(1.0, combined_score), 3),
                    "excerpt": doc[:380],
                }
            )

        scored_hits.sort(key=lambda h: h["relevance_score"], reverse=True)
        top_citations = scored_hits[:top_k]

        context_block = "\n\n".join(
            f"[{i + 1}] Candidate: {c['candidate_name']} (Section: {c['section_type']})\n{c['excerpt']}"
            for i, c in enumerate(top_citations)
        )
        system_prompt = (
            "You are HireMind's Recruitment RAG Assistant. Answer the recruiter's question using ONLY the provided "
            "resume excerpts. Cite candidate names explicitly. If the excerpts do not support a claim, say so clearly. "
            "Never invent experience or skills."
        )
        user_prompt = f"Question: {question}\n\nRetrieved Resume Sections:\n{context_block}"

        llm_answer, mode = self.llm.generate_text(system_prompt, user_prompt)
        if llm_answer:
            answer = llm_answer
        else:
            answer = _build_extractive_answer(question, top_citations, query_terms)
            mode = "local_extractive"

        return {
            "question": question,
            "answer": answer,
            "mode": mode,
            "citations": top_citations,
            "ai_disclaimer": AI_DISCLAIMER,
        }


def _build_candidate_chunks(candidate: Candidate, raw_text: str) -> List[Dict[str, str]]:
    chunks: List[Dict[str, str]] = []

    if candidate.summary:
        chunks.append(
            {
                "section_type": "summary",
                "text": f"Candidate: {candidate.full_name}. Summary: {candidate.summary}",
            }
        )

    if candidate.skills:
        skill_desc = ", ".join(
            f"{s.skill_name} ({s.category}, {s.proficiency_level})" for s in candidate.skills
        )
        chunks.append(
            {
                "section_type": "skills",
                "text": f"Candidate: {candidate.full_name}. Technical Skills: {skill_desc}",
            }
        )

    for idx, exp in enumerate(candidate.work_experience or []):
        if isinstance(exp, dict):
            highlights = "; ".join(exp.get("highlights") or [])
            text = (
                f"Candidate: {candidate.full_name}. Work Experience: "
                f"{exp.get('role', '')} {exp.get('company', '')} ({exp.get('duration', '')}). {highlights}"
            ).strip()
            if len(text) > 25:
                chunks.append({"section_type": f"experience_{idx + 1}", "text": text[:700]})

    for idx, proj in enumerate(candidate.projects or []):
        if isinstance(proj, dict):
            techs = ", ".join(proj.get("technologies") or [])
            text = (
                f"Candidate: {candidate.full_name}. Project: {proj.get('name', '')}. "
                f"{proj.get('description', '')} Technologies: {techs}"
            ).strip()
            if len(text) > 25:
                chunks.append({"section_type": f"project_{idx + 1}", "text": text[:700]})

    if candidate.education:
        edu_text = "; ".join(
            f"{e.get('degree', '')} {e.get('field_of_study', '')} {e.get('institution', '')} {e.get('graduation_year', '')}".strip()
            for e in candidate.education
            if isinstance(e, dict)
        )
        if edu_text:
            chunks.append(
                {
                    "section_type": "education",
                    "text": f"Candidate: {candidate.full_name}. Education: {edu_text}",
                }
            )

    if candidate.certifications:
        chunks.append(
            {
                "section_type": "certifications",
                "text": f"Candidate: {candidate.full_name}. Certifications: {', '.join(candidate.certifications)}",
            }
        )

    # Also window raw text so unsectioned details are always searchable
    cleaned_raw = " ".join(raw_text.split())
    window_size = 600
    overlap = 100
    step = window_size - overlap
    for i, start in enumerate(range(0, min(len(cleaned_raw), 4800), step)):
        segment = cleaned_raw[start : start + window_size]
        if len(segment) >= 40:
            chunks.append(
                {
                    "section_type": f"document_segment_{i + 1}",
                    "text": f"Candidate: {candidate.full_name}. Excerpt: {segment}",
                }
            )

    return chunks


def _build_extractive_answer(
    question: str,
    citations: List[Dict[str, Any]],
    query_terms: set[str],
) -> str:
    if not citations:
        return "No relevant resume evidence was found for your query."

    by_candidate: Dict[str, List[Dict[str, Any]]] = {}
    for hit in citations:
        by_candidate.setdefault(hit["candidate_name"], []).append(hit)

    lines = [f"Based on semantic and keyword retrieval across your uploaded resumes for \"{question}\":"]
    for name, hits in by_candidate.items():
        sections = ", ".join(dict.fromkeys(h["section_type"] for h in hits))
        best = hits[0]
        matched_words = [t for t in sorted(query_terms) if t in best["excerpt"].lower()]
        match_note = f" (matched terms: {', '.join(matched_words)})" if matched_words else ""
        lines.append(
            f"- **{name}**{match_note} — found in `{sections}`: \"{best['excerpt'][:200]}...\""
        )
    return "\n".join(lines)
