from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

# Canonical skill -> (category, aliases)
SKILL_CATALOG: Dict[str, Tuple[str, List[str]]] = {
    # Languages
    "Python": ("language", ["python", "python3", "py"]),
    "TypeScript": ("language", ["typescript", "ts"]),
    "JavaScript": ("language", ["javascript", "js", "es6", "ecmascript"]),
    "Java": ("language", ["java", "jdk"]),
    "C#": ("language", ["c#", "csharp", ".net core", "dotnet"]),
    "C++": ("language", ["c++", "cpp"]),
    "Go": ("language", ["golang", "go language"]),
    "Rust": ("language", ["rust", "rustlang"]),
    "SQL": ("language", ["sql", "t-sql", "pl/sql"]),
    "HTML": ("language", ["html", "html5"]),
    "CSS": ("language", ["css", "css3", "scss", "sass"]),
    "Bash": ("language", ["bash", "shell scripting", "zsh"]),
    # Frontend
    "React": ("framework", ["react", "reactjs", "react.js"]),
    "Next.js": ("framework", ["nextjs", "next.js"]),
    "Vue.js": ("framework", ["vue", "vuejs", "vue.js"]),
    "Angular": ("framework", ["angular", "angularjs"]),
    "Tailwind CSS": ("framework", ["tailwind", "tailwindcss", "tailwind css"]),
    "Vite": ("tool", ["vite", "vitejs"]),
    "Redux": ("framework", ["redux", "redux toolkit"]),
    # Backend
    "FastAPI": ("framework", ["fastapi", "fast api"]),
    "Django": ("framework", ["django", "django rest framework", "drf"]),
    "Flask": ("framework", ["flask"]),
    "Node.js": ("framework", ["node", "nodejs", "node.js"]),
    "Express.js": ("framework", ["express", "expressjs", "express.js"]),
    "Spring Boot": ("framework", ["spring boot", "spring"]),
    "GraphQL": ("api", ["graphql", "apollo"]),
    "REST API": ("api", ["rest", "restful", "rest api", "rest apis"]),
    "gRPC": ("api", ["grpc"]),
    "SQLAlchemy": ("framework", ["sqlalchemy"]),
    "Pydantic": ("framework", ["pydantic"]),
    # Databases
    "PostgreSQL": ("database", ["postgresql", "postgres", "pgvector"]),
    "MongoDB": ("database", ["mongodb", "mongo"]),
    "MySQL": ("database", ["mysql"]),
    "Redis": ("database", ["redis"]),
    "SQLite": ("database", ["sqlite"]),
    "Elasticsearch": ("database", ["elasticsearch", "elastic search"]),
    "DynamoDB": ("database", ["dynamodb"]),
    "ChromaDB": ("database", ["chromadb", "chroma"]),
    "Pinecone": ("database", ["pinecone"]),
    # Cloud & DevOps
    "Docker": ("cloud_devops", ["docker", "dockerfile", "docker compose", "docker-compose"]),
    "Kubernetes": ("cloud_devops", ["kubernetes", "k8s"]),
    "AWS": ("cloud_devops", ["aws", "amazon web services", "ec2", "s3", "lambda", "ecs", "eks"]),
    "GCP": ("cloud_devops", ["gcp", "google cloud", "google cloud platform"]),
    "Azure": ("cloud_devops", ["azure", "microsoft azure"]),
    "Terraform": ("cloud_devops", ["terraform"]),
    "GitHub Actions": ("cloud_devops", ["github actions", "ci/cd", "cicd"]),
    "Linux": ("cloud_devops", ["linux", "ubuntu", "debian"]),
    "Nginx": ("cloud_devops", ["nginx"]),
    "Git": ("tool", ["git", "github", "gitlab"]),
    # AI / ML / Data
    "LangChain": ("ai_ml", ["langchain", "langgraph"]),
    "RAG": ("ai_ml", ["rag", "retrieval augmented generation", "retrieval-augmented generation"]),
    "OpenAI API": ("ai_ml", ["openai", "gpt-4", "gpt-4o"]),
    "Gemini API": ("ai_ml", ["gemini", "google gemini"]),
    "PyTorch": ("ai_ml", ["pytorch"]),
    "TensorFlow": ("ai_ml", ["tensorflow"]),
    "scikit-learn": ("ai_ml", ["scikit-learn", "sklearn"]),
    "Pandas": ("ai_ml", ["pandas"]),
    "NumPy": ("ai_ml", ["numpy"]),
    "Hugging Face": ("ai_ml", ["hugging face", "huggingface", "transformers"]),
    "PyMuPDF": ("tool", ["pymupdf", "fitz"]),
    # Testing
    "Pytest": ("testing", ["pytest"]),
    "Jest": ("testing", ["jest"]),
    "Vitest": ("testing", ["vitest"]),
    "Playwright": ("testing", ["playwright"]),
    "Cypress": ("testing", ["cypress"]),
}

_ALIAS_TO_CANONICAL: Dict[str, Tuple[str, str]] = {}
for canonical, (cat, aliases) in SKILL_CATALOG.items():
    _ALIAS_TO_CANONICAL[canonical.lower()] = (canonical, cat)
    for alias in aliases:
        _ALIAS_TO_CANONICAL[alias.lower()] = (canonical, cat)


def normalize_skill(skill: str) -> Tuple[str, str]:
    """Return (canonical_name, category) for a raw skill string."""
    cleaned = re.sub(r"\s+", " ", skill.strip())
    low = cleaned.lower()
    if low in _ALIAS_TO_CANONICAL:
        return _ALIAS_TO_CANONICAL[low]
    return cleaned, "technical"


def extract_skills_from_text(text: str) -> List[Dict[str, Optional[str | float]]]:
    """Scan text for known technical skills and return normalized records with evidence snippets."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    found: Dict[str, Dict[str, Optional[str | float]]] = {}

    for canonical, (category, aliases) in SKILL_CATALOG.items():
        patterns = [canonical] + aliases
        matched_line = None
        for pat in patterns:
            # Word boundary aware match supporting C++, C#, .js, .NET
            escaped = re.escape(pat)
            regex = re.compile(rf"(?<![A-Za-z0-9]){escaped}(?![A-Za-z0-9])", re.IGNORECASE)
            if regex.search(text):
                for line in lines:
                    if regex.search(line):
                        matched_line = line[:240]
                        break
                break
        if matched_line is not None:
            found[canonical.lower()] = {
                "skill_name": canonical,
                "normalized_name": canonical.lower(),
                "category": category,
                "proficiency_level": _infer_proficiency(matched_line),
                "years_used": None,
                "evidence_snippet": matched_line,
            }

    return list(found.values())


def _infer_proficiency(snippet: str) -> str:
    low = snippet.lower()
    if any(k in low for k in ["architect", "led", "senior", "expert", "production", "scaled"]):
        return "advanced"
    if any(k in low for k in ["familiar", "basic", "coursework", "learning"]):
        return "foundational"
    return "intermediate"
