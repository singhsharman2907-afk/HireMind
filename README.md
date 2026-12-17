# HireMind — AI-Powered Recruitment & Resume Intelligence Platform

HireMind is a full-stack recruitment intelligence SaaS platform that helps human recruiters parse resumes (PDF & DOCX), extract verified technical skills, analyze candidate experience and education, transparently match candidates against job descriptions, compare shortlisted talent side by side, and query candidate profiles using Retrieval-Augmented Generation (RAG).

> **Responsible AI Principle**: HireMind is a human-in-the-loop decision-support system. It never infers protected demographic characteristics and never autonomously rejects candidates. Every score includes an explainable breakdown, resume evidence citations, and human override controls.

---

## Key Features

- **Multi-Tenant Authentication & Security**: Recruiter registration, login, logout (token revocation), bcrypt password hashing, JWT bearer auth, and strict user-level data isolation across SQL, local blob storage, and vector embeddings.
- **Job Description Management**: Create, edit, and delete jobs with required/optional skills, experience minimums, education criteria, and batch candidate evaluation.
- **Secure Resume Upload & Parsing**: Single & batch upload (up to 100 files) for `.pdf` (PyMuPDF) and `.docx` (python-docx), magic-byte + MIME + size validation, path-traversal-proof UUID storage, and SHA-256 duplicate detection.
- **5-Agent AI Analysis Pipeline**:
  1. `ResumeParserAgent` (structured profile extraction without protected attributes)
  2. `SkillExtractionAgent` (canonical skill taxonomy normalization + resume evidence snippets)
  3. `JobRequirementAnalysisAgent` (required/optional skill normalization + JD parsing)
  4. `CandidateMatchingAgent` (configurable 5-factor transparent scoring engine)
  5. `ExplanationAndSummaryAgent` (evidence-cited match explanations & side-by-side comparison summaries)
  - Supports **Google Gemini** and **OpenAI** via LangChain, with automatic timeout protection and deterministic **local NLP fallback** when offline or unconfigured.
- **ChromaDB RAG Resume Search**: Section-aware chunking (`summary`, `skills`, `experience`, `projects`, `education`, `certifications`), dense semantic embeddings, user-scoped ChromaDB queries, and grounded answers with clickable candidate citations.
- **9-Page SaaS Dashboard**: Overview, Job Descriptions, Resume Upload, Candidates, Candidate Profile, Candidate Comparison, AI Insights, RAG Search, and Settings with Light/Dark themes and Recharts analytics.

---

## System Architecture

```mermaid
flowchart TB
    subgraph Client["Frontend (React + TypeScript + Vite + Tailwind + Recharts)"]
        UI[Recruiter SaaS Dashboard]
        AuthCtx[JWT Auth & Theme Context]
        UI --> AuthCtx
    end

    subgraph Backend["Backend API (FastAPI + Pydantic)"]
        MW[JWT Auth Middleware & Security Headers]
        Routers[Routers: Auth, Jobs, Resumes, Candidates, Matches, RAG, Dashboard]
        MW --> Routers
    end

    subgraph Services["AI Pipeline & Services"]
        DocProc[PyMuPDF & python-docx Parser]
        Agents[5 Specialized AI Agents]
        Matcher[Transparent Scoring Engine]
        RAG[ChromaDB RAG Service]
        Routers --> DocProc
        Routers --> Agents
        Routers --> Matcher
        Routers --> RAG
    end

    subgraph Providers["LLM & Embeddings"]
        Cloud[Gemini / OpenAI via LangChain]
        Local[Local NLP & 384d Semantic Hashing Fallback]
        Agents --> Cloud
        Agents --> Local
        RAG --> Cloud
        RAG --> Local
    end

    subgraph Persistence["Storage"]
        SQL[(PostgreSQL / SQLite)]
        Chroma[(ChromaDB Vector Store)]
        Blobs[UUID File Blob Store]
        Services --> SQL
        RAG --> Chroma
        DocProc --> Blobs
    end

    AuthCtx -->|REST / JSON| MW
```

---

## Resume Processing Workflow

```mermaid
sequenceDiagram
    actor Recruiter
    participant API as FastAPI /api/resumes/upload
    participant Parser as PyMuPDF / python-docx
    participant Agents as Parser & Skill Agents
    participant Chroma as ChromaDB
    participant DB as SQL Database

    Recruiter->>API: Upload PDF or DOCX (+ optional job_id)
    API->>API: Validate extension, magic bytes, size <= 10MB, SHA-256
    alt Duplicate SHA-256 for user
        API-->>Recruiter: Return existing candidate & duplicate notice
    else New Resume
        API->>Parser: Extract text & page count (never execute file)
        Parser->>Agents: Run ResumeParserAgent & SkillExtractionAgent
        Agents->>DB: Persist Candidate, ExtractedSkills, ResumeAnalysis
        Agents->>Chroma: Upsert section chunks scoped by user_id
        opt job_id provided
            Agents->>DB: Compute CandidateMatch sub-scores & citations
        end
        API-->>Recruiter: Return processed result & candidate_id
    end
```

---

## RAG Architecture

1. **Section-Aware Chunking**: Each candidate's profile is segmented into `summary`, `skills`, `experience_n`, `project_n`, `education`, `certifications`, and sliding raw document windows (`600` chars, `100` overlap).
2. **Embedding Generation**: Uses Gemini (`text-embedding-004`) or OpenAI (`text-embedding-3-small`) when configured, or deterministic 384-dimensional local semantic hashing embeddings offline.
3. **Tenant-Isolated Retrieval**: Every ChromaDB upsert attaches `user_id` metadata, and every query enforces `where={"user_id": current_user.id}`.
4. **Grounded Synthesis**: Top-$k$ excerpts are passed to the configured LLM (or extractive synthesizer) with strict instructions to cite candidate names and sections without fabricating facts.

---

## Database Design

```mermaid
erDiagram
    USERS ||--o{ JOBS : creates
    USERS ||--o{ RESUMES : uploads
    USERS ||--o{ CANDIDATES : owns
    USERS ||--o{ CANDIDATE_MATCHES : evaluates
    USERS ||--o{ PROCESSING_JOBS : tracks
    USERS ||--o{ AUDIT_LOGS : logs
    RESUMES ||--|| CANDIDATES : produces
    CANDIDATES ||--o{ EXTRACTED_SKILLS : has
    CANDIDATES ||--o{ RESUME_ANALYSES : has
    JOBS ||--o{ CANDIDATE_MATCHES : scores
    CANDIDATES ||--o{ CANDIDATE_MATCHES : matched_in
```

Core relational tables in [`backend/app/models/models.py`](backend/app/models/models.py):
- `users` — recruiter credentials, company metadata, and custom matching weights
- `jobs` — job descriptions, normalized required/optional skills, experience & education criteria
- `resumes` — file metadata, SHA-256 hash (`UniqueConstraint(user_id, sha256_hash)`), parse status, extracted text
- `candidates` — structured candidate profile, work experience, projects, education, certifications, status
- `extracted_skills` — normalized technical skills, category, proficiency, and resume evidence snippets
- `resume_analyses` — structured agent output, strengths, gaps, and AI disclosure
- `candidate_matches` — transparent sub-scores (`skill`, `semantic`, `experience`, `coverage`, `education`), explanation, citations, and recruiter overrides
- `processing_jobs` — pipeline progress and error tracking
- `audit_logs` — privacy-safe activity trail (never logs raw resume PII)

---

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, Recharts, Lucide React, React Router |
| Backend | Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2.0, PyJWT, bcrypt |
| AI & RAG | LangChain (`langchain-google-genai`, `langchain-openai`), ChromaDB, scikit-learn, NumPy |
| Document Parsing | PyMuPDF (`pymupdf`), `python-docx` |
| Database | PostgreSQL (production / Docker) & SQLite (local dev / pytest) |
| Testing & CI | Pytest, Vitest, React Testing Library, GitHub Actions, Docker Compose |

---

## Local Setup Instructions

### 1. Clone & Configure Environment
```bash
git clone https://github.com/singhsharman2907-afk/HireMind.git
cd HireMind
cp .env.example .env
```

### 2. Backend Setup
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
API docs available at `http://localhost:8000/docs`.

### 3. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

---

## Environment Variables

See [`.env.example`](.env.example):

| Variable | Description | Default |
|---|---|---|
| `SECRET_KEY` | JWT signing secret (use 64+ chars in production) | dev secret |
| `DATABASE_URL` | SQLAlchemy connection string (PostgreSQL or SQLite) | `sqlite:///./hiremind.db` |
| `UPLOAD_DIR` | Secure local resume blob directory | `./storage/resumes` |
| `CHROMA_DIR` | ChromaDB persistent directory | `./chroma_data` |
| `MAX_UPLOAD_SIZE_MB` | Max upload size per resume | `10` |
| `LLM_PROVIDER` | `auto`, `gemini`, `openai`, or `local` | `auto` |
| `GEMINI_API_KEY` | Optional Google Gemini API key | empty |
| `OPENAI_API_KEY` | Optional OpenAI API key | empty |
| `CORS_ORIGINS` | Allowed frontend origins | `http://localhost:5173` |

---

## API Endpoints Summary

- `GET /api/health` — Service health check
- `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`, `PUT /api/auth/settings`
- `GET/POST /api/jobs`, `GET/PUT/DELETE /api/jobs/{job_id}`, `GET /api/jobs/{job_id}/applicants`, `POST /api/jobs/{job_id}/match-all`
- `POST /api/resumes/upload`, `POST /api/resumes/upload-batch`, `GET /api/resumes`, `GET /api/resumes/processing-jobs`, `DELETE /api/resumes/{resume_id}`
- `GET /api/candidates`, `GET/PATCH/DELETE /api/candidates/{id}`, `POST /api/candidates/compare`
- `POST /api/matches/evaluate`, `PATCH /api/matches/{match_id}/override`, `GET /api/matches/insights`
- `POST /api/rag/query`, `GET /api/rag/status`
- `GET /api/dashboard/overview`, `GET /api/dashboard/audit-logs`

---

## Testing Instructions

### Backend Tests (`pytest`)
```bash
cd backend
pytest tests -v
```

### Frontend Tests & Build (`vitest` + `vite`)
```bash
cd frontend
npm test
npm run build
```

---

## Deployment (Docker Compose)

```bash
cp .env.example .env
# Edit .env with strong SECRET_KEY and optional GEMINI_API_KEY / OPENAI_API_KEY
docker compose up --build -d
```
- Frontend (Nginx): `http://localhost:3000`
- Backend API: `http://localhost:8000`
- PostgreSQL 16: internal service `postgres:5432`

---

## Screenshots

Run the application locally (`uvicorn app.main:app --port 8000` and `npm run dev` in `frontend/`) or via `docker compose up --build` to view the 9-page light/dark recruiter dashboard (`Overview`, `Job Descriptions`, `Resume Upload`, `Candidates`, `Candidate Profile`, `Compare`, `AI Insights`, `RAG Search`, and `Settings`).
