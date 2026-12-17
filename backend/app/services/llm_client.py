from __future__ import annotations

import hashlib
import json
import math
import re
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from app.core.config import get_settings
from app.core.logging import logger


class LLMClient:
    """Unified LLM and Embedding wrapper supporting Gemini, OpenAI, and local fallback."""

    def __init__(self) -> None:
        self.settings = get_settings()

    def active_llm_backend(self) -> str:
        provider = self.settings.LLM_PROVIDER.lower()
        if provider == "local":
            return "local_nlp_fallback"
        if provider in ("auto", "gemini") and self.settings.GEMINI_API_KEY:
            return f"gemini:{self.settings.GEMINI_MODEL}"
        if provider in ("auto", "openai") and self.settings.OPENAI_API_KEY:
            return f"openai:{self.settings.OPENAI_MODEL}"
        return "local_nlp_fallback"

    def active_embedding_backend(self) -> str:
        provider = self.settings.EMBEDDING_PROVIDER.lower()
        if provider == "local":
            return "local_semantic_hashing_384d"
        if provider in ("auto", "gemini") and self.settings.GEMINI_API_KEY:
            return "gemini_embeddings"
        if provider in ("auto", "openai") and self.settings.OPENAI_API_KEY:
            return "openai_embeddings"
        return "local_semantic_hashing_384d"

    def generate_json(self, system_prompt: str, user_prompt: str) -> Tuple[Optional[Dict[str, Any]], str]:
        """Call configured LLM with strict timeout and parse JSON output.

        Returns (parsed_json_or_none, mode_used). Never raises on LLM failure.
        """
        backend = self.active_llm_backend()
        if backend == "local_nlp_fallback":
            return None, "local_nlp_fallback"

        try:
            if backend.startswith("gemini:"):
                from langchain_google_genai import ChatGoogleGenerativeAI
                from langchain_core.messages import HumanMessage, SystemMessage

                model = ChatGoogleGenerativeAI(
                    model=self.settings.GEMINI_MODEL,
                    google_api_key=self.settings.GEMINI_API_KEY,
                    temperature=0.1,
                    timeout=self.settings.LLM_TIMEOUT_SECONDS,
                )
                resp = model.invoke([
                    SystemMessage(content=system_prompt),
                    HumanMessage(content=user_prompt),
                ])
                raw_text = str(resp.content)
                parsed = _extract_json_block(raw_text)
                if parsed is not None:
                    return parsed, "llm"

            elif backend.startswith("openai:"):
                from langchain_openai import ChatOpenAI
                from langchain_core.messages import HumanMessage, SystemMessage

                model = ChatOpenAI(
                    model=self.settings.OPENAI_MODEL,
                    api_key=self.settings.OPENAI_API_KEY,
                    temperature=0.1,
                    request_timeout=self.settings.LLM_TIMEOUT_SECONDS,
                )
                resp = model.invoke([
                    SystemMessage(content=system_prompt),
                    HumanMessage(content=user_prompt),
                ])
                raw_text = str(resp.content)
                parsed = _extract_json_block(raw_text)
                if parsed is not None:
                    return parsed, "llm"
        except Exception as exc:
            logger.warning("LLM JSON generation fell back to local NLP: %s", type(exc).__name__)

        return None, "local_nlp_fallback"

    def generate_text(self, system_prompt: str, user_prompt: str) -> Tuple[Optional[str], str]:
        """Generate grounded natural language text via configured LLM or return None for fallback."""
        backend = self.active_llm_backend()
        if backend == "local_nlp_fallback":
            return None, "local_extractive"

        try:
            if backend.startswith("gemini:"):
                from langchain_google_genai import ChatGoogleGenerativeAI
                from langchain_core.messages import HumanMessage, SystemMessage

                model = ChatGoogleGenerativeAI(
                    model=self.settings.GEMINI_MODEL,
                    google_api_key=self.settings.GEMINI_API_KEY,
                    temperature=0.2,
                    timeout=self.settings.LLM_TIMEOUT_SECONDS,
                )
                resp = model.invoke([
                    SystemMessage(content=system_prompt),
                    HumanMessage(content=user_prompt),
                ])
                text = str(resp.content).strip()
                if text:
                    return text, "llm"

            elif backend.startswith("openai:"):
                from langchain_openai import ChatOpenAI
                from langchain_core.messages import HumanMessage, SystemMessage

                model = ChatOpenAI(
                    model=self.settings.OPENAI_MODEL,
                    api_key=self.settings.OPENAI_API_KEY,
                    temperature=0.2,
                    request_timeout=self.settings.LLM_TIMEOUT_SECONDS,
                )
                resp = model.invoke([
                    SystemMessage(content=system_prompt),
                    HumanMessage(content=user_prompt),
                ])
                text = str(resp.content).strip()
                if text:
                    return text, "llm"
        except Exception as exc:
            logger.warning("LLM text generation fell back to local extractive mode: %s", type(exc).__name__)

        return None, "local_extractive"

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Generate dense semantic embeddings for a list of strings."""
        if not texts:
            return []

        backend = self.active_embedding_backend()
        if backend == "gemini_embeddings":
            try:
                from langchain_google_genai import GoogleGenerativeAIEmbeddings

                embedder = GoogleGenerativeAIEmbeddings(
                    model="models/text-embedding-004",
                    google_api_key=self.settings.GEMINI_API_KEY,
                )
                return embedder.embed_documents(texts)
            except Exception as exc:
                logger.warning("Gemini embedding fallback triggered: %s", type(exc).__name__)

        if backend == "openai_embeddings":
            try:
                from langchain_openai import OpenAIEmbeddings

                embedder = OpenAIEmbeddings(
                    model="text-embedding-3-small",
                    api_key=self.settings.OPENAI_API_KEY,
                    request_timeout=self.settings.LLM_TIMEOUT_SECONDS,
                )
                return embedder.embed_documents(texts)
            except Exception as exc:
                logger.warning("OpenAI embedding fallback triggered: %s", type(exc).__name__)

        return [local_semantic_embed(t) for t in texts]


def local_semantic_embed(text: str, dims: int = 384) -> List[float]:
    """Deterministic 384-d semantic hashing embedding combining word unigrams, bigrams, and char trigrams.

    Provides genuine cosine similarity over lexical and sub-word semantics offline with zero external network calls.
    """
    vec = np.zeros(dims, dtype=np.float32)
    cleaned = re.sub(r"[^a-z0-9+#. ]", " ", text.lower())
    tokens = [t for t in cleaned.split() if len(t) > 1]

    features: List[Tuple[str, float]] = []
    for i, tok in enumerate(tokens):
        features.append((f"w:{tok}", 1.5))
        if i + 1 < len(tokens):
            features.append((f"bg:{tok}_{tokens[i + 1]}", 1.2))
        if len(tok) >= 3:
            for j in range(len(tok) - 2):
                features.append((f"c3:{tok[j:j+3]}", 0.35))

    if not features:
        vec[0] = 1.0
        return vec.tolist()

    for feat, weight in features:
        digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
        h = int.from_bytes(digest, "little")
        idx = h % dims
        sign = 1.0 if ((h >> 17) & 1) == 0 else -1.0
        vec[idx] += sign * weight

    norm = float(np.linalg.norm(vec))
    if norm > 0:
        vec /= norm
    return vec.tolist()


def cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    na = math.sqrt(sum(a * a for a in vec_a))
    nb = math.sqrt(sum(b * b for b in vec_b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return max(0.0, min(1.0, dot / (na * nb)))


def _extract_json_block(text: str) -> Optional[Dict[str, Any]]:
    text = text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.DOTALL)
    if fence_match:
        text = fence_match.group(1)
    else:
        brace_match = re.search(r"\{.*\}", text, re.DOTALL)
        if brace_match:
            text = brace_match.group(0)
    try:
        data = json.loads(text)
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        return None
