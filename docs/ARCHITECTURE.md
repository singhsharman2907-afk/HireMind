# HireMind — System Architecture & Engineering Plan (Stage 1)

## 1. Functional Requirements

### 1.1 Authentication & Multi-Tenant Isolation
- Recruiter registration, login, and stateless JWT-based session authentication (access + refresh/logout revocation list or token validation).
- Bcrypt password hashing with per-user salts.
- Strict tenant isolation: every query on jobs, resumes, candidates, matches, vector chunks, processing jobs, and audit logs is scoped by `user_id == current_user.id`.

### 1.2 Job Description Management
- CRUD operations for job postings (`title`, `department`, `location`, `employment_type`, `description`, `required_skills`, `optional_skills`, `min_experience_years`, `education_requirement`, `status`).
- Job Requirement Analysis Agent normalizes skill lists, extracts implicit requirements from free-text descriptions, and stores structured expectations.
- View ranked applicants per job and trigger batch re-evaluation against updated job criteria or updated matching weights.

### 1.3 Resume Upload, Validation & Document Processing
- Accept `.pdf` and `.docx` files via single or multi-file upload (up to 50+ resumes in batch).
- Enforce strict file validation: extension allowlist, magic-byte / MIME verification, file size cap (default 10 MB per file), sanitized UUID-based storage paths preventing path traversal.
- SHA-256 content hashing for per-recruiter duplicate detection.
- Never execute uploaded files; treat all content purely as untrusted text input.

### 1.4 AI Resume Analysis (Multi-Agent Pipeline)
1. **Resume Parser Agent**: Transforms raw extracted text into structured sections (contact info, education, work experience, projects, certifications).
2. **Skill Extraction Agent**: Identifies technical skills, normalizes aliases (e.g., `ReactJS` -> `React`, `Postgres` -> `PostgreSQL`), categorizes skills, estimates proficiency/years, and attaches exact resume evidence snippets.
3. **Job Requirement Analysis Agent**: Parses job descriptions into weighted skill requirements, experience thresholds, and educational criteria.
4. **Candidate Matching Agent**: Computes transparent, multi-factor match scores across skills, semantic similarity, experience, education, and requirement coverage.
5. **Explanation & Summary Agent**: Produces human-readable, evidence-cited match explanations, strengths, gaps, and comparison narratives without inferring protected demographic attributes.

### 1.5 Intelligent Candidate Matching & Human-in-the-Loop Controls
- Configurable matching weights (default: Skill 35%, Semantic 25%, Experience 20%, Coverage 10%, Education 10%).
- Explainable formula exposed in the UI alongside matched/missing skills and evidence snippets.
- Human recruiters can shortlist, hold, decline, add notes, and override AI scores with an audit trail. AI never autonomously rejects candidates.

### 1.6 Retrieval-Augmented Generation (RAG) Resume Search
- Chunk parsed resume sections (`summary`, `skills`, `experience`, `projects`, `education`, `certifications`) with metadata (`user_id`, `candidate_id`, `resume_id`, `section_type`).
- Generate dense vector embeddings and store in ChromaDB partitioned/filtered strictly by `user_id`.
- Natural-language Q&A retrieves top-k relevant sections, synthesizes context-grounded answers, and returns clickable source citations.

### 1.7 Recruiter Dashboard & Side-by-Side Comparison
- 9 dedicated views: Dashboard Overview, Job Management, Resume Upload, Candidate Listing, Candidate Profile, Candidate Comparison, AI Insights, Resume Search (RAG), and Settings.
- Side-by-side comparison of 2–4 candidates against a target job or overall profile.

---

## 2. Non-Functional Requirements

- **Security & Privacy**: Zero secret exposure, no PII in server logs, path-traversal-proof file storage, GDPR-style candidate/resume hard deletion (removing DB records, disk files, and vector embeddings).
- **Reliability & Graceful Degradation**: Structured JSON validation via Pydantic; bounded LLM API timeouts with automatic retry and deterministic local NLP fallback when API keys are absent or external APIs fail.
- **Performance**: Asynchronous background task tracking (`ProcessingJob`) for batch uploads; indexed SQL queries; vectorized similarity search in ChromaDB.
- **Maintainability**: Modular Clean Architecture (`routers` -> `services` -> `agents` -> `repositories/models`), typed TypeScript frontend, comprehensive Pytest + Vitest test suites.

---

## 3. System Architecture

```mermaid
flowchart TB
    subgraph Client["Frontend (React + TypeScript + Vite + Tailwind + Recharts)"]
        UI[Recruiter SaaS Dashboard]
        AuthCtx[JWT Auth & Theme Context]
        API[Typed API Client]
        UI --> AuthCtx --> API
    end

    subgraph Backend["Backend API (FastAPI + Pydantic)"]
        MW[JWT Auth Middleware & CORS & Security Headers]
        Routers[Modular Routers: Auth, Jobs, Resumes, Candidates, Matches, RAG, Dashboard]
        MW --> Routers
    end

    subgraph Services["Core Services & Multi-Agent Pipeline"]
        DocProc[Document Processor: PyMuPDF / python-docx]
        Agents[5 AI Agents: Parser, Skill Extractor, Job Analyzer, Matcher, Explainer]
        MatchEng[Transparent Scoring Engine]
        RAG[RAG Pipeline: Chunker, Embedder, Retriever, Grounded QA]
        Routers --> DocProc
        Routers --> Agents
        Routers --> MatchEng
        Routers --> RAG
    end

    subgraph ExternalAI["LLM & Embedding Providers"]
        LLM[Gemini / OpenAI via LangChain]
        LocalNLP[Local NLP & Embeddings Fallback]
        Agents --> LLM
        Agents --> LocalNLP
        RAG --> LLM
        RAG --> LocalNLP
    end

    subgraph Storage["Persistence Layer"]
        DB[(PostgreSQL / SQLite via SQLAlchemy)]
        VectorDB[(ChromaDB Vector Store)]
        FileStore[Secure UUID Local Blob Store]
        Services --> DB
        RAG --> VectorDB
        DocProc --> FileStore
    end

    API -->|HTTPS / JSON| MW
```

---

## 4. Resume Processing Pipeline

```mermaid
sequenceDiagram
    actor Recruiter
    participant API as FastAPI /resumes/upload
    participant Val as Validator & Hasher
    participant Store as Secure Storage
    participant Parse as PyMuPDF / python-docx
    participant Agents as Parser & Skill Agents
    participant RAG as ChromaDB Indexer
    participant DB as SQL Database

    Recruiter->>API: Upload PDF/DOCX (+ optional job_id)
    API->>Val: Verify extension, magic bytes, size <= 10MB, SHA-256
    alt Duplicate SHA-256 for user
        Val-->>Recruiter: Return existing candidate & duplicate notice
    else New File
        Val->>Store: Save with UUID filename outside webroot
        Val->>DB: Create Resume & ProcessingJob (queued)
        API-->>Recruiter: 202 Accepted / Job ID
        Parse->>Store: Read bytes safely (never execute)
        Parse->>Agents: Extract raw text & page count
        Agents->>DB: Save Candidate, ExtractedSkills, ResumeAnalysis
        Agents->>RAG: Chunk sections & upsert embeddings (scoped by user_id)
        opt job_id provided
            Agents->>DB: Run CandidateMatch scoring & explanation
        end
        Agents->>DB: Mark ProcessingJob completed & write AuditLog
    end
```

---

## 5. AI-Powered Matching Pipeline

The matching score $S \in [0, 100]$ is a weighted linear combination of five transparent sub-scores:

$$S = w_{\text{skill}} S_{\text{skill}} + w_{\text{sem}} S_{\text{sem}} + w_{\text{exp}} S_{\text{exp}} + w_{\text{cov}} S_{\text{cov}} + w_{\text{edu}} S_{\text{edu}}$$

Default weights (configurable per recruiter in Settings):
- **Skill Match ($w_{\text{skill}} = 0.35$)**: Weighted overlap of normalized candidate skills against job `required_skills` (80%) and `optional_skills` (20%).
- **Semantic Similarity ($w_{\text{sem}} = 0.25$)**: Cosine similarity between job description embedding and candidate profile/experience embedding.
- **Experience Match ($w_{\text{exp}} = 0.20$)**: Ratio of candidate `total_experience_years` against `min_experience_years`, capped smoothly at 100% with partial credit for close experience.
- **Requirement Coverage ($w_{\text{cov}} = 0.10$)**: Percentage of explicit mandatory job requirements backed by concrete evidence snippets in resume text/projects/work experience.
- **Education Relevance ($w_{\text{edu}} = 0.10$)**: Alignment of candidate degrees/certifications with `education_requirement`.

**Responsible AI Safeguards**:
- Protected attributes (age, gender, race, religion, marital status, nationality, photo) are never extracted, stored, embedded, or used in scoring.
- Every AI-generated score, summary, and comparison carries an explicit AI-assisted disclosure banner and allows human override.

---

## 6. RAG Architecture

```mermaid
flowchart LR
    Q[Recruiter Question + Optional Job Filter] --> EmbedQ[Query Embedding]
    EmbedQ --> Filter["ChromaDB Similarity Search (where: user_id == current_user)"]
    Filter --> TopK[Top-K Resume Section Chunks]
    TopK --> GroundedPrompt[Context-Grounded Prompt + Strict Citation Rules]
    GroundedPrompt --> Synthesizer[LLM or Local Extractive Synthesizer]
    Synthesizer --> Resp[Answer + Candidate Source Citations + Section Snippets]
```

- **Chunking Strategy**: Section-aware chunking (`summary`, `skills`, `experience_i`, `project_i`, `education`, `certifications`) with 600-character max window and 100-character overlap for long entries.
- **Isolation**: Every vector document stores `user_id` metadata; every ChromaDB query enforces `where={"user_id": str(current_user.id)}`. Deletion of a candidate/resume deletes all associated vectors by `candidate_id`.

---

## 7. Database Schema (Entity-Relationship)

```mermaid
erDiagram
    USERS ||--o{ JOBS : creates
    USERS ||--o{ RESUMES : uploads
    USERS ||--o{ CANDIDATES : owns
    USERS ||--o{ CANDIDATE_MATCHES : evaluates
    USERS ||--o{ PROCESSING_JOBS : tracks
    USERS ||--o{ AUDIT_LOGS : generates
    RESUMES ||--|| CANDIDATES : yields
    CANDIDATES ||--o{ EXTRACTED_SKILLS : has
    CANDIDATES ||--o{ RESUME_ANALYSES : has
    JOBS ||--o{ CANDIDATE_MATCHES : targets
    CANDIDATES ||--o{ CANDIDATE_MATCHES : scored_in
```

Core tables: `users`, `jobs`, `resumes`, `candidates`, `extracted_skills`, `resume_analyses`, `candidate_matches`, `processing_jobs`, `audit_logs`.

---

## 8. API Design

| Domain | Prefix | Key Endpoints |
|---|---|---|
| Health | `/api/health` | `GET /api/health` |
| Auth | `/api/auth` | `POST /register`, `POST /login`, `POST /logout`, `GET /me`, `PUT /settings` |
| Jobs | `/api/jobs` | `GET /`, `POST /`, `GET /{id}`, `PUT /{id}`, `DELETE /{id}`, `GET /{id}/applicants`, `POST /{id}/match-all` |
| Resumes | `/api/resumes` | `POST /upload`, `POST /upload-batch`, `GET /`, `GET /processing-jobs`, `DELETE /{id}` |
| Candidates | `/api/candidates` | `GET /`, `GET /{id}`, `PATCH /{id}`, `DELETE /{id}`, `POST /compare` |
| Matching | `/api/matches` | `POST /evaluate`, `PATCH /{id}/override`, `GET /insights` |
| RAG Search | `/api/rag` | `POST /query`, `GET /status` |
| Dashboard | `/api/dashboard` | `GET /overview`, `GET /audit-logs` |

---

## 9. Frontend Component Structure

- `src/context/`: `AuthContext.tsx`, `ThemeContext.tsx`
- `src/api/`: `client.ts` (fetch wrapper with JWT header & error normalization), typed endpoint modules (`auth.ts`, `jobs.ts`, `resumes.ts`, `candidates.ts`, `rag.ts`, `dashboard.ts`)
- `src/components/`: `Layout.tsx` (Sidebar + Topbar + Theme toggle + AI disclosure footer), `ProtectedRoute.tsx`, `ScoreRing.tsx`, `SkillBadge.tsx`, `MatchBreakdownCard.tsx`, `StatusBadge.tsx`, `Modal.tsx`
- `src/pages/`: `LoginPage.tsx`, `RegisterPage.tsx`, `DashboardPage.tsx`, `JobsPage.tsx`, `UploadPage.tsx`, `CandidatesPage.tsx`, `CandidateProfilePage.tsx`, `ComparePage.tsx`, `InsightsPage.tsx`, `SearchPage.tsx`, `SettingsPage.tsx`

---

## 10. Security & Privacy Requirements

- JWT signed with HS256 using `SECRET_KEY` from environment; bcrypt password hashing.
- File upload protections: extension check (`.pdf`, `.docx`), magic bytes (`%PDF-` / `PK\x03\x04`), size limit (10 MB), UUID storage filename, non-executable storage directory.
- Zero raw resume text or email/phone logged in application logs or `audit_logs`.
- Full cascade deletion of candidate data across SQL, disk storage, and ChromaDB.

---

## 11. Testing Strategy

- **Backend Unit & Integration Tests (`pytest`)**:
  - Auth registration, login, invalid credentials, protected route enforcement, cross-user data isolation (User A cannot view/modify/delete/RAG-query User B's jobs, resumes, or candidates).
  - Resume upload validation: real generated PDF and DOCX parsing, invalid file format rejection, oversized file rejection, duplicate SHA-256 detection, corrupted/empty file error handling, path traversal filename sanitization.
  - AI pipeline & fallback resilience: LLM timeout/failure fallback, missing resume fields handling, structured JSON schema adherence.
  - Matching engine: deterministic sub-score bounds, weighted score accuracy, recruiter override persistence.
  - RAG pipeline: chunking, vector indexing, user-scoped semantic retrieval, grounded citation output.
- **Frontend Tests (`vitest` + `@testing-library/react`)**:
  - Component rendering, theme toggle, auth flow, candidate filtering, comparison table rendering, score visualization.

---

## 12. Deployment Strategy

- **Containerization**: Multi-stage `Dockerfile` for backend (Python 3.13 slim) and frontend (Node 22 build -> Nginx serving static assets + `/api` reverse proxy).
- **Orchestration**: `docker-compose.yml` running `postgres` (`pg16`), `backend` (FastAPI + Uvicorn), and `frontend` (Nginx).
- **CI/CD**: `.github/workflows/ci.yml` running `pytest`, `npm run lint`/`typecheck`, `npm test`, and `npm run build` on every push and pull request.
