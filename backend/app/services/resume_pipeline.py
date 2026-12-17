from __future__ import annotations

from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session

from app.core.logging import logger
from app.models.models import (
    Candidate,
    ExtractedSkill,
    Job,
    ProcessingJob,
    Resume,
    ResumeAnalysis,
    User,
)
from app.schemas.resumes import ResumeUploadResult
from app.services.agents import ResumeParserAgent, SkillExtractionAgent
from app.services.audit import log_audit
from app.services.document_parser import (
    DocumentParsingError,
    DocumentValidationError,
    delete_stored_blob,
    extract_document_text,
    save_secure_blob,
    validate_and_hash_upload,
)
from app.services.matching_engine import CandidateMatchingAgent
from app.services.rag_service import RagService


def process_resume_upload(
    db: Session,
    user: User,
    filename: str,
    content: bytes,
    job_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> ResumeUploadResult:
    """Validate, store, parse, analyze, index into RAG, and optionally match a single resume."""
    try:
        safe_name, mime_type, sha256_hex = validate_and_hash_upload(filename, content)
    except DocumentValidationError as exc:
        return ResumeUploadResult(
            filename=filename or "unknown",
            status="failed",
            message=str(exc),
        )

    # Per-user duplicate detection
    existing_resume = (
        db.query(Resume)
        .filter(Resume.user_id == user.id, Resume.sha256_hash == sha256_hex)
        .first()
    )
    if existing_resume:
        existing_candidate = (
            db.query(Candidate)
            .filter(Candidate.resume_id == existing_resume.id, Candidate.user_id == user.id)
            .first()
        )
        # If job_id supplied and candidate exists, ensure match exists for this job too
        if job_id and existing_candidate:
            target_job = db.query(Job).filter(Job.id == job_id, Job.user_id == user.id).first()
            if target_job:
                CandidateMatchingAgent().evaluate_candidate_for_job(
                    db=db,
                    user_id=user.id,
                    job=target_job,
                    candidate=existing_candidate,
                    weights=user.match_weights,
                )
                db.commit()

        return ResumeUploadResult(
            filename=safe_name,
            status="duplicate",
            duplicate=True,
            resume_id=existing_resume.id,
            candidate_id=existing_candidate.id if existing_candidate else None,
            message="Duplicate resume detected (identical SHA-256 content already uploaded).",
        )

    ext = Path(safe_name).suffix.lower()
    stored_filename, file_path = save_secure_blob(content, ext)

    resume = Resume(
        user_id=user.id,
        original_filename=safe_name,
        stored_filename=stored_filename,
        file_path=file_path,
        file_size=len(content),
        mime_type=mime_type,
        sha256_hash=sha256_hex,
        parse_status="processing",
    )
    db.add(resume)
    db.flush()

    proc_job = ProcessingJob(
        user_id=user.id,
        resume_id=resume.id,
        job_id=job_id,
        task_type="resume_parse",
        status="processing",
        progress=15,
        message=f"Extracting text from {safe_name}",
    )
    db.add(proc_job)
    db.flush()

    try:
        parsed_doc = extract_document_text(safe_name, content)
        resume.raw_text = parsed_doc.text
        resume.page_count = parsed_doc.page_count
        resume.parse_status = "completed"

        proc_job.progress = 45
        proc_job.message = "Running AI Parser and Skill Extraction agents"

        parser_agent = ResumeParserAgent()
        structured, analysis_mode = parser_agent.run(parsed_doc.text, filename_hint=safe_name)

        skill_agent = SkillExtractionAgent()
        extracted_skills = skill_agent.run(parsed_doc.text)

        candidate = Candidate(
            user_id=user.id,
            resume_id=resume.id,
            full_name=structured.full_name,
            email=structured.email,
            phone=structured.phone,
            location=structured.location,
            summary=structured.summary,
            total_experience_years=structured.total_experience_years,
            education=[e.model_dump() for e in structured.education],
            work_experience=[w.model_dump() for w in structured.work_experience],
            projects=[p.model_dump() for p in structured.projects],
            certifications=structured.certifications,
            status="new",
        )
        db.add(candidate)
        db.flush()

        for sk in extracted_skills:
            db.add(
                ExtractedSkill(
                    candidate_id=candidate.id,
                    skill_name=str(sk["skill_name"]),
                    normalized_name=str(sk["normalized_name"]),
                    category=str(sk.get("category") or "technical"),
                    proficiency_level=str(sk.get("proficiency_level") or "intermediate"),
                    years_used=sk.get("years_used"),
                    evidence_snippet=sk.get("evidence_snippet"),
                )
            )

        analysis = ResumeAnalysis(
            candidate_id=candidate.id,
            resume_id=resume.id,
            agent_pipeline_version="1.0.0",
            analysis_mode=analysis_mode,
            structured_output=structured.model_dump(),
            strengths=structured.strengths,
            gaps_and_risks=structured.gaps_and_risks,
        )
        db.add(analysis)
        db.flush()

        # Reload candidate skills relationship before indexing & matching
        db.refresh(candidate)

        proc_job.progress = 75
        proc_job.message = "Indexing resume sections into vector database"
        try:
            RagService().index_candidate(candidate, parsed_doc.text)
        except Exception as exc:
            logger.warning("RAG indexing skipped/failed for resume %s: %s", resume.id, type(exc).__name__)

        if job_id:
            target_job = db.query(Job).filter(Job.id == job_id, Job.user_id == user.id).first()
            if target_job:
                proc_job.progress = 90
                proc_job.message = f"Matching candidate against {target_job.title}"
                CandidateMatchingAgent().evaluate_candidate_for_job(
                    db=db,
                    user_id=user.id,
                    job=target_job,
                    candidate=candidate,
                    weights=user.match_weights,
                )

        proc_job.status = "completed"
        proc_job.progress = 100
        proc_job.message = f"Processed {safe_name} successfully"

        log_audit(
            db,
            user_id=user.id,
            action="resume_uploaded",
            resource_type="resume",
            resource_id=resume.id,
            details={"filename": safe_name, "pages": parsed_doc.page_count, "analysis_mode": analysis_mode},
            ip_address=ip_address,
        )
        db.commit()

        return ResumeUploadResult(
            filename=safe_name,
            status="processed",
            duplicate=False,
            resume_id=resume.id,
            candidate_id=candidate.id,
            processing_job_id=proc_job.id,
            message="Resume parsed, analyzed, and indexed successfully.",
        )

    except DocumentParsingError as exc:
        resume.parse_status = "failed"
        resume.parse_error = str(exc)
        proc_job.status = "failed"
        proc_job.progress = 100
        proc_job.message = "Parsing failed"
        proc_job.error_detail = str(exc)
        delete_stored_blob(file_path)
        db.commit()
        return ResumeUploadResult(
            filename=safe_name,
            status="failed",
            resume_id=resume.id,
            processing_job_id=proc_job.id,
            message=str(exc),
        )
    except Exception as exc:
        logger.error("Unexpected pipeline failure for resume %s: %s", resume.id, type(exc).__name__)
        db.rollback()
        delete_stored_blob(file_path)
        return ResumeUploadResult(
            filename=safe_name,
            status="failed",
            message="Unexpected error while processing resume.",
        )
