from __future__ import annotations

import io
import os
import sys
from pathlib import Path

import pymupdf
import pytest
from docx import Document as DocxDocument
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_path = tmp_path / "test_hiremind.db"
    upload_dir = tmp_path / "uploads"
    chroma_dir = tmp_path / "chroma"
    upload_dir.mkdir(parents=True, exist_ok=True)
    chroma_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path.as_posix()}")
    monkeypatch.setenv("UPLOAD_DIR", str(upload_dir))
    monkeypatch.setenv("CHROMA_DIR", str(chroma_dir))
    monkeypatch.setenv("SECRET_KEY", "pytest-super-secret-key-at-least-32-bytes-long")
    monkeypatch.setenv("LLM_PROVIDER", "local")
    monkeypatch.setenv("EMBEDDING_PROVIDER", "local")
    monkeypatch.setenv("MAX_UPLOAD_SIZE_MB", "1")

    from app.core.config import get_settings
    get_settings.cache_clear()

    from app.core import database as db_mod
    db_mod.engine.dispose()
    db_mod.engine = db_mod._build_engine(f"sqlite:///{db_path.as_posix()}")
    db_mod.SessionLocal.configure(bind=db_mod.engine)
    db_mod.init_db()

    from app.main import create_app
    app = create_app()
    with TestClient(app) as client:
        yield {
            "client": client,
            "upload_dir": upload_dir,
            "chroma_dir": chroma_dir,
            "db_path": db_path,
        }

    db_mod.engine.dispose()
    get_settings.cache_clear()


def make_pdf_bytes(text: str) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    y = 50
    for line in text.splitlines():
        page.insert_text((50, y), line, fontsize=10)
        y += 14
        if y > 780:
            page = doc.new_page()
            y = 50
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def make_docx_bytes(lines: list[str]) -> bytes:
    doc = DocxDocument()
    for line in lines:
        doc.add_paragraph(line)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def register_and_auth_headers(client: TestClient, email: str, name: str = "Recruiter One") -> dict[str, str]:
    resp = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "full_name": name,
            "company_name": "Test Talent Inc",
            "password": "StrongPassword123!",
        },
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
