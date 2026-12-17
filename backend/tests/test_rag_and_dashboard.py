from __future__ import annotations

from tests.conftest import make_pdf_bytes, register_and_auth_headers


def test_rag_semantic_retrieval_and_dashboard_consistency(isolated_env):
    client = isolated_env["client"]
    headers = register_and_auth_headers(client, "rag@hiremind.dev", "RAG Tester")

    # Upload 2 distinct technical candidates
    react_node_pdf = make_pdf_bytes(
        "Liam Chen\nliam.chen@example.com\n"
        "Summary\nFrontend and JavaScript specialist with 4 years of React and Node.js experience.\n"
        "Skills\nReact, Node.js, Express.js, MongoDB, TypeScript, Tailwind CSS\n"
        "Projects\nRealtime Chat Platform: Built with React, Node.js, and MongoDB.\n"
    )
    python_ai_pdf = make_pdf_bytes(
        "Aisha Verma\naisha.verma@example.com\n"
        "Summary\nBackend & AI Engineer specializing in Python, FastAPI, and RAG pipelines.\n"
        "Skills\nPython, FastAPI, LangChain, PostgreSQL, Pytest, Docker\n"
        "Projects\nDocuSense RAG Engine: Built document intelligence with Python, FastAPI, and LangChain.\n"
    )

    client.post(
        "/api/resumes/upload-batch",
        headers=headers,
        files=[
            ("files", ("liam.pdf", react_node_pdf, "application/pdf")),
            ("files", ("aisha.pdf", python_ai_pdf, "application/pdf")),
        ],
    )

    # Query 1: React and Node.js
    q1 = client.post(
        "/api/rag/query",
        headers=headers,
        json={"question": "Which candidates have React and Node.js experience?", "top_k": 4},
    )
    assert q1.status_code == 200
    d1 = q1.json()
    assert len(d1["citations"]) > 0
    assert d1["citations"][0]["candidate_name"] == "Liam Chen"

    # Query 2: Python and FastAPI projects
    q2 = client.post(
        "/api/rag/query",
        headers=headers,
        json={"question": "Find candidates with Python and FastAPI projects.", "top_k": 4},
    )
    assert q2.status_code == 200
    d2 = q2.json()
    assert len(d2["citations"]) > 0
    assert d2["citations"][0]["candidate_name"] == "Aisha Verma"

    # Dashboard & Insights consistency
    overview = client.get("/api/dashboard/overview", headers=headers).json()
    assert overview["total_resumes_processed"] == 2
    assert overview["total_candidates"] == 2

    insights = client.get("/api/matches/insights", headers=headers).json()
    assert insights["total_candidates"] == 2

    rag_status = client.get("/api/rag/status", headers=headers).json()
    assert rag_status["indexed_candidates"] == 2
    assert rag_status["indexed_chunks"] >= 4
