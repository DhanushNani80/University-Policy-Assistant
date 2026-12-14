"""Ollama Service

Provides a thin wrapper around the local Ollama HTTP API. The public interface mirrors
``groq_service`` and ``gemini_service`` so the RAG pipeline can call it
transparently.
"""

import logging
import json
import re
import time
from typing import Tuple
from urllib import request
from urllib.error import URLError, HTTPError

from app.config import settings
from app.services.retrieval import RetrievalResult

logger = logging.getLogger(__name__)

class OllamaService:
    def __init__(self) -> None:
        # Ollama does not need an API key – just a reachable base URL.
        self.base_url: str = getattr(settings, "OLLAMA_BASE_URL", "http://127.0.0.1:11434").replace(
            "http://localhost:11434",
            "http://127.0.0.1:11434",
        )
        self.model: str = getattr(settings, "OLLAMA_MODEL", "qwen2.5:3b")
        # Simple connectivity test – performed lazily on first request.
        self._checked = False
        self.unavailable_reason: str = ""

    def check_connection(self) -> None:
        """Verify that Ollama is reachable and that the configured model is present."""
        health_url = f"{self.base_url.rstrip('/')}/api/tags"
        try:
            with request.urlopen(health_url, timeout=min(settings.REQUEST_TIMEOUT_SECONDS, 10)) as resp:
                if resp.status != 200:
                    raise RuntimeError(f"Ollama health check failed with status {resp.status}")
                tags = json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            self.unavailable_reason = f"Ollama server not reachable at {health_url}: {exc}"
            self._checked = False
            raise RuntimeError(self.unavailable_reason)

        installed = {
            item.get("name") or item.get("model")
            for item in tags.get("models", [])
            if item.get("name") or item.get("model")
        }
        if self.model not in installed:
            raise RuntimeError(
                f"Ollama model '{self.model}' is not installed. Installed models: {sorted(installed)}"
            )
        self.unavailable_reason = ""
        self._checked = True

    def _ensure_server(self) -> None:
        if self._checked:
            return
        self.check_connection()

    def _build_prompt(self, query: str, retrieval: RetrievalResult) -> str:
        """Construct the prompt that will be sent to Ollama.

        The format follows the existing Groq/Gemini prompts – a short instruction
        plus the retrieved policy passages.
        """
        query_terms = [
            term for term in re.findall(r"[a-z0-9]+", query.lower())
            if len(term) > 2
        ]
        distinctive_terms = [
            term for term in query_terms
            if term not in {
                "what", "where", "which", "when", "can", "students",
                "student", "university", "about", "rules", "policy",
            }
        ]

        def exact_term_count(chunk) -> int:
            text = chunk.chunk_text.lower()
            return sum(1 for term in distinctive_terms if term in text)

        selected_chunks = sorted(
            retrieval.chunks,
            key=lambda chunk: (
                exact_term_count(chunk),
                chunk.combined_score,
                chunk.lexical_score,
                chunk.similarity_score,
            ),
            reverse=True,
        )[:4]
        asks_for_url = any(term in query.lower() for term in ("portal", "link", "website", "access"))
        if asks_for_url:
            url_chunks = [
                chunk for chunk in retrieval.chunks
                if "http://" in chunk.chunk_text.lower() or "https://" in chunk.chunk_text.lower()
            ]
            for chunk in url_chunks:
                if chunk not in selected_chunks:
                    selected_chunks[-1:] = [chunk]
                    break
        policy_text = "\n\n---\n\n".join(
            f"Source: {c.document_name} (pages {c.start_page}{'-' + str(c.end_page) if c.end_page != c.start_page else ''})\nExcerpt: {c.chunk_text}"
            for c in selected_chunks
        )
        prompt = (
            "You are a university policy assistant. Answer the exact question using ONLY the policy passages below.\n"
            "Include the relevant facts, conditions, and citation ID [C1], [C2], and so on for each claim. "
            "Do not add information that is not stated in the passages.\n\n"
            f"Policy passages:\n{policy_text}\n\nQuestion: {query}\n\n"
            "Give a concise answer grounded in the passages."
        )
        return prompt

    def generate_grounded_answer(self, query: str, retrieval: RetrievalResult) -> Tuple[str, bool, str]:
        """Generate an answer via the local Ollama server.

        Returns ``(answer_text, has_sufficient, model_name)``.
        ``has_sufficient`` is ``True`` when the answer does not contain one of the
        generic "cannot answer" phrases.
        """
        # Ensure the server is reachable before making the request.
        self._ensure_server()

        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": self._build_prompt(query, retrieval)}],
            "stream": False,
            "options": {"temperature": 0.2, "num_predict": 512},
        }
        data = json.dumps(payload).encode("utf-8")
        url = f"{self.base_url.rstrip('/')}/api/chat"
        req = request.Request(url, data=data, method="POST")
        req.add_header("Content-Type", "application/json")
        start = time.time()
        try:
            with request.urlopen(req, timeout=settings.REQUEST_TIMEOUT_SECONDS) as resp:
                raw = resp.read().decode("utf-8")
                response = json.loads(raw)
        except (HTTPError, URLError) as exc:
            logger.error("Ollama generation error: %s", exc)
            raise RuntimeError(f"Ollama request failed: {exc}")
        elapsed = time.time() - start
        if elapsed > settings.REQUEST_TIMEOUT_SECONDS:
            raise TimeoutError(f"Ollama request exceeded {settings.REQUEST_TIMEOUT_SECONDS}s (took {elapsed:.1f}s)")

        # Ollama returns a stream of messages; the final answer is in ``message.content``.
        answer_text = response.get("message", {}).get("content", "").strip()
        if not answer_text:
            raise RuntimeError("Empty Ollama response text")
        insufficient_phrases = [
            "cannot establish an answer",
            "not enough evidence",
            "insufficient evidence",
            "do not provide enough information",
            "no relevant policy passages",
        ]
        has_sufficient = not any(p in answer_text.lower() for p in insufficient_phrases)
        return answer_text, has_sufficient, self.model

# Export a singleton for easy import throughout the codebase.
ollama_service = OllamaService()
