from __future__ import annotations

from tests.conftest import make_pdf_bytes, register_and_auth_headers


def test_matching_scoring_override_comparison_and_llm_fallback(isolated_env, monkeypatch):
    client = isolated_env["client"]
    headers = register_and_auth_headers(client, "matcher@hiremind.dev", "Match Tester")

    # Simulate external LLM timeout/failure to prove graceful local NLP fallback
    from app.services.llm_client import LLMClient

    def failing_json(self, system_prompt, user_prompt):
        return None, "local_nlp_fallback"

    monkeypatch.setattr(LLMClient, "generate_json", failing_json)

    # Create a Full-Stack Developer job
    job_resp = client.post(
        "/api/jobs",
        headers=headers,
        json={
            "title": "Full-Stack Developer",
            "description": "Build modern web apps using React, TypeScript, Python, FastAPI, and PostgreSQL.",
            "required_skills": ["React", "TypeScript", "Python", "FastAPI", "PostgreSQL"],
            "optional_skills": ["Docker", "AWS"],
            "min_experience_years": 3,
            "education_requirement": "Bachelor's degree in Computer Science",
        },
    )
    assert job_resp.status_code == 201
    job_id = job_resp.json()["id"]

    # Strong candidate
    strong_pdf = make_pdf_bytes(
        "Maya Lin\nmaya.lin@example.com\n"
        "Summary\nSenior Full-Stack Engineer with 5 years of experience.\n"
        "Skills\nReact, TypeScript, Python, FastAPI, PostgreSQL, Docker, AWS\n"
        "Experience\nFull-Stack Developer at WebScale 2020 - Present\n"
        "- Built React + TypeScript frontend and FastAPI + PostgreSQL backend.\n"
        "Education\nB.S. Computer Science, Stanford University, 2019\n"
    )
    # Partial candidate (missing fields like phone/certifications, fewer matching skills)
    partial_pdf = make_pdf_bytes(
        "Noah Kim\n"
        "Junior Developer with 1 year of experience in Java and MySQL.\n"
        "Skills: Java, MySQL, HTML, CSS\n"
        "Projects: Inventory App using Java and MySQL.\n"
    )

    up_batch = client.post(
        "/api/resumes/upload-batch",
        headers=headers,
        data={"job_id": job_id},
        files=[
            ("files", ("maya.pdf", strong_pdf, "application/pdf")),
            ("files", ("noah.pdf", partial_pdf, "application/pdf")),
        ],
    )
    assert up_batch.status_code == 200
    assert up_batch.json()["processed_count"] == 2
    maya_id = up_batch.json()["results"][0]["candidate_id"]
    noah_id = up_batch.json()["results"][1]["candidate_id"]

    # Verify match ordering & scoring calculations
    applicants = client.get(f"/api/jobs/{job_id}/applicants", headers=headers).json()["applicants"]
    assert len(applicants) == 2
    assert applicants[0]["candidate_id"] == maya_id
    assert applicants[0]["match"]["overall_score"] > applicants[1]["match"]["overall_score"]
    assert set(applicants[0]["match"]["matched_required_skills"]) == {
        "React",
        "TypeScript",
        "Python",
        "FastAPI",
        "PostgreSQL",
    }
    assert len(applicants[1]["match"]["missing_required_skills"]) >= 4

    # Human recruiter overrides match decision & score
    maya_match_id = applicants[0]["match"]["id"]
    ov_resp = client.patch(
        f"/api/matches/{maya_match_id}/override",
        headers=headers,
        json={
            "recruiter_override_score": 96.5,
            "recruiter_decision": "shortlisted",
            "override_reason": "Strong system architecture evidence in interview screen.",
        },
    )
    assert ov_resp.status_code == 200
    assert ov_resp.json()["recruiter_override_score"] == 96.5
    assert ov_resp.json()["recruiter_decision"] == "shortlisted"

    # Side-by-side comparison endpoint
    cmp_resp = client.post(
        "/api/candidates/compare",
        headers=headers,
        json={"candidate_ids": [maya_id, noah_id], "job_id": job_id},
    )
    assert cmp_resp.status_code == 200
    cmp_data = cmp_resp.json()
    assert len(cmp_data["candidates"]) == 2
    assert cmp_data["candidates"][0]["effective_score"] == 96.5
    assert "decision support" in cmp_data["ai_disclaimer"].lower() or "hiring" in cmp_data["ai_disclaimer"].lower()

    # Configurable matching weights update & re-evaluation
    wt_resp = client.put(
        "/api/auth/settings",
        headers=headers,
        json={
            "match_weights": {
                "skill": 0.50,
                "semantic": 0.20,
                "experience": 0.15,
                "coverage": 0.10,
                "education": 0.05,
            }
        },
    )
    assert wt_resp.status_code == 200
    eval_resp = client.post(
        "/api/matches/evaluate",
        headers=headers,
        json={"job_id": job_id, "candidate_ids": [noah_id]},
    )
    assert eval_resp.status_code == 200
    assert eval_resp.json()[0]["weights_used"]["skill"] == 0.5

    # Filter candidates by min_score and skill
    filtered = client.get(
        f"/api/candidates?job_id={job_id}&skill=React&min_score=60",
        headers=headers,
    ).json()
    assert len(filtered) == 1
    assert filtered[0]["id"] == maya_id

