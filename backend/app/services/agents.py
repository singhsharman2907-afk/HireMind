from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from pydantic import BaseModel, Field

from app.services.llm_client import LLMClient
from app.services.skill_taxonomy import extract_skills_from_text, normalize_skill


class ParsedEducationItem(BaseModel):
    degree: str = ""
    institution: str = ""
    field_of_study: str = ""
    graduation_year: str = ""


class ParsedExperienceItem(BaseModel):
    role: str = ""
    company: str = ""
    duration: str = ""
    highlights: List[str] = Field(default_factory=list)


class ParsedProjectItem(BaseModel):
    name: str = ""
    description: str = ""
    technologies: List[str] = Field(default_factory=list)


class ParsedResumeStructured(BaseModel):
    full_name: str = "Unknown Candidate"
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    summary: str = ""
    total_experience_years: float = 0.0
    education: List[ParsedEducationItem] = Field(default_factory=list)
    work_experience: List[ParsedExperienceItem] = Field(default_factory=list)
    projects: List[ParsedProjectItem] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)
    strengths: List[str] = Field(default_factory=list)
    gaps_and_risks: List[str] = Field(default_factory=list)


class ResumeParserAgent:
    """Agent 1: Extracts structured candidate profile without protected personal attributes."""

    def __init__(self, llm_client: Optional[LLMClient] = None) -> None:
        self.llm = llm_client or LLMClient()

    def run(self, raw_text: str, filename_hint: str = "") -> Tuple[ParsedResumeStructured, str]:
        system_prompt = (
            "You are a Resume Parser Agent for an ethical recruitment SaaS. "
            "Extract ONLY job-relevant structured information into strict JSON with keys: "
            "full_name, email, phone, location, summary, total_experience_years (number), "
            "education (list of {degree, institution, field_of_study, graduation_year}), "
            "work_experience (list of {role, company, duration, highlights}), "
            "projects (list of {name, description, technologies}), "
            "certifications (list of strings), strengths (list of strings), gaps_and_risks (list of strings). "
            "NEVER infer or output age, gender, race, religion, nationality, or marital status."
        )
        user_prompt = f"Filename hint: {filename_hint}\n\nResume text:\n{raw_text[:12000]}"

        llm_json, mode = self.llm.generate_json(system_prompt, user_prompt)
        if llm_json:
            try:
                parsed = ParsedResumeStructured.model_validate(llm_json)
                if not parsed.full_name or parsed.full_name == "Unknown Candidate":
                    parsed.full_name = _extract_name(raw_text, filename_hint)
                return parsed, mode
            except Exception:
                pass

        return self._parse_locally(raw_text, filename_hint), "local_nlp_fallback"

    def _parse_locally(self, text: str, filename_hint: str) -> ParsedResumeStructured:
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        full_name = _extract_name(text, filename_hint)
        email_match = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text)
        phone_match = re.search(
            r"(?:\+?\d{1,3}[-.\s]?)?(?:\(?\d{3}\)?[-.\s]?)?\d{3}[-.\s]?\d{4}", text
        )
        location = _extract_location(lines[:8])

        sections = _split_into_sections(text)
        summary = _extract_summary(sections, lines)
        education = _extract_education(sections.get("education", ""))
        work_experience = _extract_experience(sections.get("experience", ""))
        projects = _extract_projects(sections.get("projects", ""))
        certifications = _extract_certifications(sections.get("certifications", ""))
        total_years = _estimate_experience_years(text, work_experience)

        strengths: List[str] = []
        gaps: List[str] = []
        if total_years >= 3:
            strengths.append(f"Approximately {total_years:.1f} years of professional experience identified.")
        if projects:
            strengths.append(f"Demonstrates hands-on implementation across {len(projects)} documented project(s).")
        if education:
            strengths.append(f"Formal educational background listed ({education[0].degree or 'Degree'}).")
        if not work_experience:
            gaps.append("No formal work experience section detected; verify internships or project history.")
        if not education:
            gaps.append("Education section was not explicitly detected in document.")

        return ParsedResumeStructured(
            full_name=full_name,
            email=email_match.group(0) if email_match else None,
            phone=phone_match.group(0).strip() if phone_match else None,
            location=location,
            summary=summary,
            total_experience_years=total_years,
            education=education,
            work_experience=work_experience,
            projects=projects,
            certifications=certifications,
            strengths=strengths,
            gaps_and_risks=gaps,
        )


class SkillExtractionAgent:
    """Agent 2: Extracts normalized technical skills with categories and resume evidence snippets."""

    def __init__(self, llm_client: Optional[LLMClient] = None) -> None:
        self.llm = llm_client or LLMClient()

    def run(self, raw_text: str) -> List[Dict[str, Any]]:
        taxonomy_skills = extract_skills_from_text(raw_text)
        merged: Dict[str, Dict[str, Any]] = {
            item["normalized_name"]: item for item in taxonomy_skills if item.get("normalized_name")
        }

        system_prompt = (
            "You are a Skill Extraction Agent. Extract technical skills explicitly evidenced in the resume. "
            "Return JSON: {\"skills\": [{\"skill_name\": str, \"category\": str, \"proficiency_level\": "
            "\"foundational\"|\"intermediate\"|\"advanced\", \"years_used\": number|null, \"evidence_snippet\": str}]}"
        )
        llm_json, _ = self.llm.generate_json(system_prompt, raw_text[:10000])
        if llm_json and isinstance(llm_json.get("skills"), list):
            for entry in llm_json["skills"]:
                if not isinstance(entry, dict) or not entry.get("skill_name"):
                    continue
                canonical, cat = normalize_skill(str(entry["skill_name"]))
                norm = canonical.lower()
                snippet = str(entry.get("evidence_snippet") or "")[:240]
                if norm not in merged:
                    merged[norm] = {
                        "skill_name": canonical,
                        "normalized_name": norm,
                        "category": str(entry.get("category") or cat),
                        "proficiency_level": str(entry.get("proficiency_level") or "intermediate"),
                        "years_used": entry.get("years_used"),
                        "evidence_snippet": snippet or None,
                    }

        return list(merged.values())


class JobRequirementAnalysisAgent:
    """Agent 3: Normalizes job requirements and extracts implicit skills from the JD text."""

    def __init__(self, llm_client: Optional[LLMClient] = None) -> None:
        self.llm = llm_client or LLMClient()

    def run(
        self,
        title: str,
        description: str,
        required_skills: List[str],
        optional_skills: List[str],
        min_experience_years: float,
        education_requirement: Optional[str],
    ) -> Dict[str, Any]:
        req_norm = [normalize_skill(s)[0] for s in required_skills if s.strip()]
        opt_norm = [normalize_skill(s)[0] for s in optional_skills if s.strip()]

        # Also extract skills mentioned in description if recruiter didn't list all explicitly
        inferred = [s["skill_name"] for s in extract_skills_from_text(f"{title}\n{description}")]
        req_set = {s.lower() for s in req_norm}
        opt_set = {s.lower() for s in opt_norm}
        for sk in inferred:
            if sk.lower() not in req_set and sk.lower() not in opt_set:
                if not req_norm:
                    req_norm.append(sk)
                    req_set.add(sk.lower())
                else:
                    opt_norm.append(sk)
                    opt_set.add(sk.lower())

        return {
            "normalized_required_skills": req_norm,
            "normalized_optional_skills": opt_norm,
            "min_experience_years": min_experience_years,
            "education_requirement": education_requirement or "",
            "key_responsibilities": _extract_bullet_lines(description)[:8],
        }


class ExplanationAndSummaryAgent:
    """Agent 5: Generates evidence-cited explanations for individual matches and side-by-side comparisons."""

    def __init__(self, llm_client: Optional[LLMClient] = None) -> None:
        self.llm = llm_client or LLMClient()

    def explain_match(
        self,
        candidate_name: str,
        job_title: str,
        overall_score: float,
        sub_scores: Dict[str, float],
        matched_required: List[str],
        missing_required: List[str],
        matched_optional: List[str],
        candidate_years: float,
        min_years: float,
        evidence_citations: List[Dict[str, str]],
    ) -> str:
        # Deterministic, transparent explanation grounded strictly in observed metrics
        parts = [
            f"{candidate_name} achieved an overall match score of {overall_score:.1f}/100 for {job_title}."
        ]
        if matched_required:
            parts.append(
                f"Matched required skills ({len(matched_required)}/{len(matched_required) + len(missing_required)}): "
                + ", ".join(matched_required[:10])
                + "."
            )
        if missing_required:
            parts.append(
                f"Missing or unverified required skills: {', '.join(missing_required[:8])}."
            )
        if matched_optional:
            parts.append(f"Bonus optional skills present: {', '.join(matched_optional[:6])}.")

        parts.append(
            f"Experience assessment: {candidate_years:.1f} years parsed vs. {min_years:.1f} years required "
            f"(Experience score: {sub_scores['experience']:.0f}%, Semantic similarity: {sub_scores['semantic']:.0f}%)."
        )
        if evidence_citations:
            top_ev = evidence_citations[0]
            parts.append(
                f"Key evidence ({top_ev.get('skill', 'Skill')}): \"{top_ev.get('snippet', '')[:140]}\"."
            )
        return " ".join(parts)

    def summarize_comparison(
        self,
        job_title: Optional[str],
        columns: List[Dict[str, Any]],
    ) -> str:
        if not columns:
            return "No candidates selected for comparison."

        ordered = sorted(
            columns,
            key=lambda c: (c.get("effective_score") or c.get("match_score") or 0.0, c.get("total_experience_years", 0.0)),
            reverse=True,
        )
        leader = ordered[0]
        target = f" for {job_title}" if job_title else ""

        prompt = (
            f"Compare these candidates{target} concisely in 3-4 sentences based ONLY on the structured facts below. "
            "Remind the recruiter this is AI-assisted decision support.\n"
            f"Data: {ordered}"
        )
        llm_text, _ = self.llm.generate_text(
            "You are an objective recruitment comparison assistant. Cite only observed skills, years, and scores.",
            prompt,
        )
        if llm_text:
            return llm_text

        score_note = (
            f"with a {leader['effective_score']:.1f}% match score"
            if leader.get("effective_score") is not None
            else f"with {leader['total_experience_years']:.1f} years of experience"
        )
        return (
            f"Across the {len(columns)} compared candidates{target}, {leader['full_name']} currently leads "
            f"{score_note} and {len(leader.get('skills', []))} verified technical skills. "
            "Review each candidate's missing required skills and project evidence below before making a shortlist decision."
        )


def _extract_name(text: str, filename_hint: str) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for line in lines[:5]:
        if "@" in line or re.search(r"\d{4,}", line) or "http" in line.lower():
            continue
        words = line.split()
        if 2 <= len(words) <= 4 and all(re.match(r"^[A-Za-z.'-]+$", w) for w in words):
            low = line.lower()
            if not any(h in low for h in ["resume", "curriculum", "vitae", "summary", "profile"]):
                return line[:120]
    if filename_hint:
        stem = re.sub(r"\.(pdf|docx)$", "", filename_hint, flags=re.IGNORECASE)
        stem = re.sub(r"[_-]+", " ", stem).strip()
        stem = re.sub(r"\b(resume|cv)\b", "", stem, flags=re.IGNORECASE).strip()
        if stem:
            return stem.title()[:120]
    return "Candidate Profile"


def _extract_location(top_lines: List[str]) -> Optional[str]:
    for line in top_lines:
        m = re.search(r"\b([A-Z][a-zA-Z]+(?:\s[A-Z][a-zA-Z]+)?,\s*(?:[A-Z]{2}|[A-Z][a-zA-Z]+))\b", line)
        if m and "@" not in line:
            return m.group(1)
    return None


def _split_into_sections(text: str) -> Dict[str, str]:
    headers = {
        "summary": r"^(?:professional\s+)?summary|profile|objective|about\s+me$",
        "skills": r"^(?:technical\s+)?skills|core\s+competencies|technologies|tech\s+stack$",
        "experience": r"^(?:work\s+|professional\s+)?experience|employment(?:\s+history)?$",
        "projects": r"^(?:key\s+|selected\s+)?projects$",
        "education": r"^education(?:al\s+background)?|academic\s+qualifications$",
        "certifications": r"^certifications?|licenses?(?:\s+&\s+certifications?)?$",
    }
    sections: Dict[str, List[str]] = {k: [] for k in headers}
    current = "header"
    for line in text.splitlines():
        stripped = line.strip().rstrip(":")
        matched_section = None
        if len(stripped) <= 45:
            for key, pat in headers.items():
                if re.match(pat, stripped, re.IGNORECASE):
                    matched_section = key
                    break
        if matched_section:
            current = matched_section
            continue
        if current in sections:
            sections[current].append(line)
    return {k: "\n".join(v).strip() for k, v in sections.items()}


def _extract_summary(sections: Dict[str, str], lines: List[str]) -> str:
    if sections.get("summary"):
        return " ".join(sections["summary"].split())[:600]
    body_lines = [l for l in lines[1:8] if "@" not in l and len(l) > 25]
    return " ".join(body_lines)[:400]


def _extract_education(edu_text: str) -> List[ParsedEducationItem]:
    if not edu_text:
        return []
    items: List[ParsedEducationItem] = []
    degree_pattern = re.compile(
        r"\b(B\.?S\.?|B\.?Sc\.?|B\.?Tech\.?|B\.?E\.?|M\.?S\.?|M\.?Sc\.?|M\.?Tech\.?|MBA|Ph\.?D\.?|Bachelor|Master|Associate|Diploma)\b",
        re.IGNORECASE,
    )
    for line in [l.strip() for l in edu_text.splitlines() if l.strip()]:
        if degree_pattern.search(line) or any(w in line.lower() for w in ["university", "college", "institute"]):
            year_match = re.search(r"\b(19\d{2}|20\d{2})\b", line)
            items.append(
                ParsedEducationItem(
                    degree=line[:140],
                    institution="",
                    field_of_study="",
                    graduation_year=year_match.group(1) if year_match else "",
                )
            )
    return items[:5]


def _extract_experience(exp_text: str) -> List[ParsedExperienceItem]:
    if not exp_text:
        return []
    items: List[ParsedExperienceItem] = []
    current: Optional[ParsedExperienceItem] = None

    date_pat = re.compile(r"\b((?:19|20)\d{2})\s*[-–—to]+\s*((?:19|20)\d{2}|present|current)\b", re.IGNORECASE)
    for line in [l.strip() for l in exp_text.splitlines() if l.strip()]:
        is_bullet = line.startswith(("-", "•", "*"))
        has_date = bool(date_pat.search(line))
        if not is_bullet and (has_date or len(line) < 95) and (current is None or has_date):
            if current:
                items.append(current)
            m = date_pat.search(line)
            current = ParsedExperienceItem(
                role=line[:120],
                company="",
                duration=m.group(0) if m else "",
                highlights=[],
            )
        else:
            if current is None:
                current = ParsedExperienceItem(role="Experience", company="", duration="", highlights=[])
            clean_bullet = line.lstrip("-•* ").strip()
            if clean_bullet and len(current.highlights) < 6:
                current.highlights.append(clean_bullet[:240])
    if current:
        items.append(current)
    return items[:8]


def _extract_projects(proj_text: str) -> List[ParsedProjectItem]:
    if not proj_text:
        return []
    projects: List[ParsedProjectItem] = []
    for line in [l.strip() for l in proj_text.splitlines() if l.strip()]:
        clean = line.lstrip("-•* ").strip()
        if not clean:
            continue
        if ":" in clean and len(clean.split(":", 1)[0]) < 60:
            name, desc = clean.split(":", 1)
            techs = [s["skill_name"] for s in extract_skills_from_text(clean)]
            projects.append(ParsedProjectItem(name=name.strip(), description=desc.strip()[:260], technologies=techs))
        elif len(projects) == 0 or not line.startswith(("-", "•", "*")):
            techs = [s["skill_name"] for s in extract_skills_from_text(clean)]
            projects.append(ParsedProjectItem(name=clean[:80], description=clean[:260], technologies=techs))
        else:
            projects[-1].description = (projects[-1].description + " " + clean).strip()[:300]
    return projects[:8]


def _extract_certifications(cert_text: str) -> List[str]:
    if not cert_text:
        return []
    return [line.lstrip("-•* ").strip()[:160] for line in cert_text.splitlines() if line.strip()][:10]


def _estimate_experience_years(full_text: str, work_items: List[ParsedExperienceItem]) -> float:
    explicit = re.findall(r"(\d+(?:\.\d+)?)\+?\s+years?\s+(?:of\s+)?experience", full_text, re.IGNORECASE)
    if explicit:
        try:
            vals = [float(x) for x in explicit if float(x) <= 45]
            if vals:
                return round(max(vals), 1)
        except ValueError:
            pass

    # Compute span from year ranges
    ranges = re.findall(r"\b((?:19|20)\d{2})\s*[-–—to]+\s*((?:19|20)\d{2}|present|current)\b", full_text, re.IGNORECASE)
    total = 0.0
    for start_s, end_s in ranges:
        start_y = int(start_s)
        end_y = 2026 if end_s.lower() in ("present", "current") else int(end_s)
        if 1980 <= start_y <= end_y <= 2030:
            total += max(0.5, float(end_y - start_y))
    if total > 0:
        return round(min(40.0, total), 1)

    return round(min(15.0, float(len(work_items)) * 1.5), 1) if work_items else 0.0


def _extract_bullet_lines(text: str) -> List[str]:
    lines = [l.lstrip("-•* ").strip() for l in text.splitlines() if l.strip()]
    return [l[:200] for l in lines if len(l) > 10]
