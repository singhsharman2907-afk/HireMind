from __future__ import annotations

from tests.conftest import make_docx_bytes, make_pdf_bytes, register_and_auth_headers


def test_pdf_and_docx_parsing_and_duplicate_detection(isolated_env):
    client = isolated_env["client"]
    headers = register_and_auth_headers(client, "parser@hiremind.dev", "Parser Tester")

    # 1. Valid PDF upload
    pdf_bytes = make_pdf_bytes(
        "Jordan Blake\n"
        "jordan.blake@example.com | +1 415-555-0192 | Austin, TX\n"
        "Summary\n"
        "Full-Stack Developer with 4 years of experience building React and Node.js applications.\n"
        "Skills\n"
        "React, TypeScript, Node.js, PostgreSQL, Docker, AWS\n"
        "Experience\n"
        "Software Engineer at FinTech Co 2022 - Present\n"
        "- Built React dashboards and Node.js REST APIs backed by PostgreSQL.\n"
        "Projects\n"
        "InvoiceFlow: Automated billing service using TypeScript, React, and Docker.\n"
        "Education\n"
        "B.S. in Computer Science, University of Texas, 2020\n"
        "Certifications\n"
        "AWS Certified Developer\n"
    )
    resp1 = client.post(
        "/api/resumes/upload",
        headers=headers,
        files={"file": ("jordan_blake.pdf", pdf_bytes, "application/pdf")},
    )
    assert resp1.status_code == 200
    data1 = resp1.json()
    assert data1["status"] == "processed"
    assert data1["duplicate"] is False
    cand_id = data1["candidate_id"]

    detail = client.get(f"/api/candidates/{cand_id}", headers=headers).json()
    assert detail["full_name"] == "Jordan Blake"
    assert detail["email"] == "jordan.blake@example.com"
    skill_names = {s["skill_name"] for s in detail["skills"]}
    assert {"React", "TypeScript", "Node.js", "PostgreSQL", "Docker", "AWS"}.issubset(skill_names)
    assert len(detail["education"]) >= 1
    assert len(detail["projects"]) >= 1
    assert "AWS Certified Developer" in detail["certifications"]

    # 2. Duplicate PDF upload -> flagged as duplicate
    dup_resp = client.post(
        "/api/resumes/upload",
        headers=headers,
        files={"file": ("jordan_copy.pdf", pdf_bytes, "application/pdf")},
    )
    assert dup_resp.status_code == 200
    assert dup_resp.json()["duplicate"] is True
    assert dup_resp.json()["status"] == "duplicate"

    # 3. Valid DOCX upload
    docx_bytes = make_docx_bytes([
        "Elena Rostova",
        "elena.rostova@example.com",
        "Summary",
        "Python and FastAPI engineer specializing in RAG systems and MongoDB.",
        "Skills",
        "Python, FastAPI, LangChain, MongoDB, ChromaDB, Pytest",
        "Experience",
        "AI Backend Engineer at DataCore 2021 - 2025",
        "- Developed FastAPI endpoints and LangChain RAG pipelines.",
        "Education",
        "M.S. in Data Science, 2021",
    ])
    resp2 = client.post(
        "/api/resumes/upload",
        headers=headers,
        files={
            "file": (
                "elena_rostova.docx",
                docx_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert resp2.status_code == 200
    assert resp2.json()["status"] == "processed"

    # 4. Candidate deletion cleans up DB, disk blob, and vector store
    upload_dir = isolated_env["upload_dir"]
    files_before = list(upload_dir.iterdir())
    assert len(files_before) == 2

    del_resp = client.delete(f"/api/candidates/{cand_id}", headers=headers)
    assert del_resp.status_code == 204
    assert client.get(f"/api/candidates/{cand_id}", headers=headers).status_code == 404
    files_after = list(upload_dir.iterdir())
    assert len(files_after) == 1


def test_invalid_oversized_corrupted_and_path_traversal_uploads(isolated_env):
    client = isolated_env["client"]
    headers = register_and_auth_headers(client, "sec@hiremind.dev", "Security Tester")

    # 1. Invalid extension (.txt / .exe)
    bad_ext = client.post(
        "/api/resumes/upload",
        headers=headers,
        files={"file": ("malware.exe", b"MZ\x90\x00not a resume", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    # 2. Spoofed PDF magic bytes
    spoof = client.post(
        "/api/resumes/upload",
        headers=headers,
        files={"file": ("fake.pdf", b"NOT_A_PDF_HEADER", "application/pdf")},
    )
    assert spoof.status_code == 400

    # 3. Oversized file (> 1 MB configured in isolated_env)
    oversized = b"%PDF-1.4\n" + (b"A" * (1024 * 1024 + 50))
    big_resp = client.post(
        "/api/resumes/upload",
        headers=headers,
        files={"file": ("huge.pdf", oversized, "application/pdf")},
    )
    assert big_resp.status_code == 400

    # 4. Corrupted PDF body with valid header
    corrupt_batch = client.post(
        "/api/resumes/upload-batch",
        headers=headers,
        files=[("files", ("corrupt.pdf", b"%PDF-1.4\n%%%%broken-pdf-body", "application/pdf"))],
    )
    assert corrupt_batch.status_code == 200
    assert corrupt_batch.json()["failed_count"] == 1

    # 5. Path traversal filename still stores safely inside upload_dir with UUID
    valid_pdf = make_pdf_bytes(
        "Samira Patel\nsamira@example.com\nSkills: Python, SQL, React\nExperience: 2 years experience."
    )
    trav_resp = client.post(
        "/api/resumes/upload",
        headers=headers,
        files={"file": ("../../outside_secret.pdf", valid_pdf, "application/pdf")},
    )
    assert trav_resp.status_code == 200
    assert trav_resp.json()["status"] == "processed"
    stored_files = list(isolated_env["upload_dir"].iterdir())
    assert len(stored_files) == 1
    assert "outside_secret" not in stored_files[0].name
