from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.models import Candidate, CandidateMatch, DEFAULT_MATCH_WEIGHTS, Job
from app.services.agents import ExplanationAndSummaryAgent
from app.services.llm_client import LLMClient, cosine_similarity
from app.services.skill_taxonomy import normalize_skill


class CandidateMatchingAgent:
    """Agent 4: Transparent, configurable, evidence-backed candidate-to-job matching engine."""

    def __init__(self, llm_client: Optional[LLMClient] = None) -> None:
        self.llm = llm_client or LLMClient()
        self.explainer = ExplanationAndSummaryAgent(self.llm)

    def evaluate_candidate_for_job(
        self,
        db: Session,
        user_id: str,
        job: Job,
        candidate: Candidate,
        weights: Optional[Dict[str, float]] = None,
    ) -> CandidateMatch:
        active_weights = _normalize_weights(weights or DEFAULT_MATCH_WEIGHTS)

        req_skills_raw = job.required_skills or job.structured_requirements.get("normalized_required_skills", [])
        opt_skills_raw = job.optional_skills or job.structured_requirements.get("normalized_optional_skills", [])

        req_skills = list(dict.fromkeys(normalize_skill(s)[0] for s in req_skills_raw if s.strip()))
        opt_skills = list(dict.fromkeys(normalize_skill(s)[0] for s in opt_skills_raw if s.strip()))

        candidate_skills_map = {
            sk.normalized_name: sk for sk in candidate.skills
        }
        candidate_skill_names = set(candidate_skills_map.keys())

        matched_required = [s for s in req_skills if s.lower() in candidate_skill_names]
        missing_required = [s for s in req_skills if s.lower() not in candidate_skill_names]
        matched_optional = [s for s in opt_skills if s.lower() in candidate_skill_names]

        # 1. Skill Score (0-100)
        if req_skills and opt_skills:
            req_ratio = len(matched_required) / len(req_skills)
            opt_ratio = len(matched_optional) / len(opt_skills)
            skill_score = (req_ratio * 0.8 + opt_ratio * 0.2) * 100.0
        elif req_skills:
            skill_score = (len(matched_required) / len(req_skills)) * 100.0
        elif opt_skills:
            skill_score = (len(matched_optional) / len(opt_skills)) * 100.0
        else:
            skill_score = 70.0 if candidate_skill_names else 30.0

        # 2. Semantic Similarity Score (0-100)
        job_text = f"{job.title}\n{job.description}\nRequired: {', '.join(req_skills)}\nOptional: {', '.join(opt_skills)}"
        cand_text = _build_candidate_semantic_text(candidate)
        embeddings = self.llm.embed_texts([job_text, cand_text])
        sim = cosine_similarity(embeddings[0], embeddings[1]) if len(embeddings) == 2 else 0.0
        # Calibrate cosine similarity to intuitive 0-100 scale
        semantic_score = min(100.0, max(0.0, sim * 135.0))

        # 3. Experience Score (0-100)
        min_exp = float(job.min_experience_years or 0.0)
        cand_exp = float(candidate.total_experience_years or 0.0)
        if min_exp <= 0:
            experience_score = 100.0 if cand_exp >= 0 else 80.0
        elif cand_exp >= min_exp:
            experience_score = 100.0
        else:
            experience_score = max(0.0, (cand_exp / min_exp) * 100.0)

        # 4. Requirement Coverage Score (0-100): matched required skills backed by evidence snippet
        evidence_citations: List[Dict[str, str]] = []
        evidenced_count = 0
        for req in matched_required:
            sk_obj = candidate_skills_map.get(req.lower())
            snippet = (sk_obj.evidence_snippet if sk_obj else None) or ""
            if snippet:
                evidenced_count += 1
                evidence_citations.append({"skill": req, "snippet": snippet[:220]})
            else:
                evidence_citations.append({"skill": req, "snippet": f"Listed {req} in candidate profile."})

        if req_skills:
            coverage_score = (evidenced_count / len(req_skills)) * 100.0
            if coverage_score == 0 and matched_required:
                coverage_score = (len(matched_required) / len(req_skills)) * 75.0
        else:
            coverage_score = 80.0 if evidence_citations or candidate.work_experience else 50.0

        # 5. Education Score (0-100)
        education_score = _score_education(job.education_requirement, candidate.education, candidate.certifications)

        overall_score = round(
            active_weights["skill"] * skill_score
            + active_weights["semantic"] * semantic_score
            + active_weights["experience"] * experience_score
            + active_weights["coverage"] * coverage_score
            + active_weights["education"] * education_score,
            2,
        )

        sub_scores = {
            "skill": round(skill_score, 2),
            "semantic": round(semantic_score, 2),
            "experience": round(experience_score, 2),
            "coverage": round(coverage_score, 2),
            "education": round(education_score, 2),
        }

        explanation = self.explainer.explain_match(
            candidate_name=candidate.full_name,
            job_title=job.title,
            overall_score=overall_score,
            sub_scores=sub_scores,
            matched_required=matched_required,
            missing_required=missing_required,
            matched_optional=matched_optional,
            candidate_years=cand_exp,
            min_years=min_exp,
            evidence_citations=evidence_citations,
        )

        existing = (
            db.query(CandidateMatch)
            .filter(
                CandidateMatch.user_id == user_id,
                CandidateMatch.job_id == job.id,
                CandidateMatch.candidate_id == candidate.id,
            )
            .first()
        )

        if existing:
            match_obj = existing
        else:
            match_obj = CandidateMatch(
                user_id=user_id,
                job_id=job.id,
                candidate_id=candidate.id,
            )
            db.add(match_obj)

        match_obj.overall_score = overall_score
        match_obj.skill_score = sub_scores["skill"]
        match_obj.semantic_score = sub_scores["semantic"]
        match_obj.experience_score = sub_scores["experience"]
        match_obj.education_score = sub_scores["education"]
        match_obj.coverage_score = sub_scores["coverage"]
        match_obj.weights_used = active_weights
        match_obj.matched_required_skills = matched_required
        match_obj.missing_required_skills = missing_required
        match_obj.matched_optional_skills = matched_optional
        match_obj.explanation = explanation
        match_obj.evidence_citations = evidence_citations[:10]

        db.flush()
        return match_obj


def _normalize_weights(weights: Dict[str, float]) -> Dict[str, float]:
    keys = ["skill", "semantic", "experience", "coverage", "education"]
    vals = {k: max(0.0, float(weights.get(k, DEFAULT_MATCH_WEIGHTS[k]))) for k in keys}
    total = sum(vals.values())
    if total <= 0:
        return dict(DEFAULT_MATCH_WEIGHTS)
    return {k: round(v / total, 4) for k, v in vals.items()}


def _build_candidate_semantic_text(candidate: Candidate) -> str:
    parts = [candidate.summary or ""]
    parts.append("Skills: " + ", ".join(s.skill_name for s in candidate.skills))
    for exp in candidate.work_experience or []:
        if isinstance(exp, dict):
            parts.append(f"{exp.get('role', '')} {exp.get('company', '')} {' '.join(exp.get('highlights', []))}")
    for proj in candidate.projects or []:
        if isinstance(proj, dict):
            parts.append(f"{proj.get('name', '')} {proj.get('description', '')}")
    for edu in candidate.education or []:
        if isinstance(edu, dict):
            parts.append(f"{edu.get('degree', '')} {edu.get('field_of_study', '')}")
    return "\n".join(p for p in parts if p.strip())


def _score_education(
    requirement: Optional[str],
    education_items: List[Dict[str, Any]],
    certifications: List[str],
) -> float:
    if not requirement or not requirement.strip():
        return 100.0 if education_items else 75.0
    if not education_items:
        return 45.0 if certifications else 20.0

    req_low = requirement.lower()
    edu_text = " ".join(
        f"{e.get('degree', '')} {e.get('field_of_study', '')} {e.get('institution', '')}"
        for e in education_items
        if isinstance(e, dict)
    ).lower()

    tier_map = {
        "phd": 4, "doctor": 4,
        "master": 3, "m.s": 3, "msc": 3, "m.tech": 3, "mba": 3,
        "bachelor": 2, "b.s": 2, "bsc": 2, "b.tech": 2, "b.e": 2,
        "associate": 1, "diploma": 1,
    }
    req_tier = max((lvl for k, lvl in tier_map.items() if k in req_low), default=2)
    cand_tier = max((lvl for k, lvl in tier_map.items() if k in edu_text), default=1)

    if cand_tier >= req_tier:
        base = 90.0
    elif cand_tier == req_tier - 1:
        base = 65.0
    else:
        base = 40.0

    # Bonus if field of study keywords appear
    field_tokens = [w for w in re.findall(r"[a-z]{4,}", req_low) if w not in {"degree", "bachelor", "master", "required", "science"}]
    if field_tokens and any(tok in edu_text for tok in field_tokens):
        base = min(100.0, base + 10.0)
    elif not field_tokens:
        base = min(100.0, base + 10.0)
    return base
