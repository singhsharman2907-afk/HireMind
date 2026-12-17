from __future__ import annotations

from tests.conftest import make_pdf_bytes, register_and_auth_headers


def test_auth_lifecycle_and_protected_routes(isolated_env):
    client = isolated_env["client"]

    # Protected route without token must fail
    assert client.get("/api/jobs").status_code == 401
    assert client.get("/api/candidates").status_code == 401

    headers = register_and_auth_headers(client, "alice@hiremind.dev", "Alice Recruiter")
    assert client.get("/api/auth/me", headers=headers).status_code == 200

    # Duplicate email registration blocked
    dup = client.post(
        "/api/auth/register",
        json={"email": "alice@hiremind.dev", "full_name": "Alice", "password": "StrongPassword123!"},
    )
    assert dup.status_code == 409

    # Wrong password rejected
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "alice@hiremind.dev", "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401

    # Valid login works
    good_login = client.post(
        "/api/auth/login",
        json={"email": "alice@hiremind.dev", "password": "StrongPassword123!"},
    )
    assert good_login.status_code == 200
    token2 = good_login.json()["access_token"]
    h2 = {"Authorization": f"Bearer {token2}"}

    # Logout revokes token
    assert client.post("/api/auth/logout", headers=h2).status_code == 200
    assert client.get("/api/auth/me", headers=h2).status_code == 401


def test_cross_user_data_isolation(isolated_env):
    client = isolated_env["client"]
    headers_a = register_and_auth_headers(client, "usera@hiremind.dev", "User A")
    headers_b = register_and_auth_headers(client, "userb@hiremind.dev", "User B")

    # User A creates a job and uploads a resume
    job_resp = client.post(
        "/api/jobs",
        headers=headers_a,
        json={
            "title": "Senior Backend Engineer",
            "description": "Build resilient Python and FastAPI microservices with PostgreSQL.",
            "required_skills": ["Python", "FastAPI", "PostgreSQL"],
            "optional_skills": ["Docker"],
            "min_experience_years": 3,
        },
    )
    assert job_resp.status_code == 201
    job_id = job_resp.json()["id"]

    pdf = make_pdf_bytes(
        "Priya Nair\npriya.nair@example.com\nSummary\nSenior Backend Engineer with 5 years of experience.\n"
        "Skills\nPython, FastAPI, PostgreSQL, Docker\n"
        "Experience\nBackend Lead at CloudSys 2021 - Present\n- Built FastAPI services.\n"
    )
    up_resp = client.post(
        "/api/resumes/upload",
        headers=headers_a,
        files={"file": ("priya_nair.pdf", pdf, "application/pdf")},
        data={"job_id": job_id},
    )
    assert up_resp.status_code == 200
    cand_id = up_resp.json()["candidate_id"]
    resume_id = up_resp.json()["resume_id"]

    # User B must see 0 jobs, 0 resumes, 0 candidates, and get 404 on User A's IDs
    assert client.get("/api/jobs", headers=headers_b).json() == []
    assert client.get("/api/candidates", headers=headers_b).json() == []
    assert client.get("/api/resumes", headers=headers_b).json() == []
    assert client.get(f"/api/jobs/{job_id}", headers=headers_b).status_code == 404
    assert client.get(f"/api/candidates/{cand_id}", headers=headers_b).status_code == 404
    assert client.delete(f"/api/resumes/{resume_id}", headers=headers_b).status_code == 404

    # User B RAG query must NOT retrieve User A's candidate
    rag_b = client.post(
        "/api/rag/query",
        headers=headers_b,
        json={"question": "Find candidates with Python and FastAPI"},
    )
    assert rag_b.status_code == 200
    assert rag_b.json()["citations"] == []
