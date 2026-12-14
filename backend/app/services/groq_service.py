# Groq Service
"""Minimal Groq integration used by the RAG pipeline.
The service mirrors the interface of ``gemini_service``:
```
answer_text, has_sufficient, model_name = groq_service.generate_grounded_answer(query, retrieval)
```
It builds a prompt that includes the retrieved policy chunks and asks the model
to answer the user's question while staying grounded in the provided passages.
The implementation focuses on correctness and timeout handling – it does **not**
retry on permanent errors such as authentication failures.
"""

import logging
import time
from typing import Tuple

from app.config import DEFAULT_GROQ_MODEL, settings
from app.services.retrieval import RetrievalResult

logger = logging.getLogger(__name__)

# The Groq SDK provides an OpenAI‑compatible client.
# Import lazily so the backend can start even if the package is missing.
try:
    from groq import Groq
except Exception as e:  # pragma: no cover
    Groq = None
    logger.error("Groq SDK not available: %s", e)

class GroqService:
    def __init__(self) -> None:
        self.api_key: str | None = getattr(settings, "GROQ_API_KEY", None)
        self.model_name: str = getattr(settings, "GROQ_MODEL", None) or DEFAULT_GROQ_MODEL

        self.client = None
        self.unavailable_reason: str = ""

        if not self.api_key:
            self.unavailable_reason = "GROQ_API_KEY is not configured"
            logger.info(self.unavailable_reason)
            return

        if Groq is None:
            self.unavailable_reason = "Groq SDK import failed"
            logger.error(self.unavailable_reason)
            return

        try:
            self.client = Groq(api_key=self.api_key)
            logger.info("Groq client initialised for model %s", self.model_name)
        except Exception as exc:  # pragma: no cover
            self.unavailable_reason = f"Failed to initialise Groq client: {exc}"
            logger.error(self.unavailable_reason)

    def _build_prompt(self, query: str, retrieval: RetrievalResult) -> str:
        """Create a prompt that embeds the retrieved policy passages.
        The format mirrors the Gemini implementation so the behaviour stays
        consistent for the frontend.
        """
        policy_text = "\n\n---\n\n".join(
            f"Source: {c.document_name} (pages {c.start_page}" + (f"-{c.end_page}" if c.end_page != c.start_page else "") + ")\nExcerpt: {c.chunk_text}" 
            for c in retrieval.chunks
        )
        prompt = (
            f"You are a university policy assistant. Use ONLY the following policy passages to answer the question.\n\n"
            f"Policy passages:{policy_text}\n\nQuestion: {query}\n\nProvide a concise answer. If the passages do not contain enough information, explicitly state that."
        )
        return prompt

    def generate_grounded_answer(self, query: str, retrieval: RetrievalResult) -> Tuple[str, bool, str]:
        """Generate an answer via Groq.
        Returns ``(answer_text, has_sufficient, model_name)``.
        ``has_sufficient`` is ``True`` when the answer does not contain any of the
        generic "cannot establish" phrases used by the fallback logic.
        """
        if not self.client:
            raise RuntimeError(self.unavailable_reason or "Groq client not initialised")

        prompt = self._build_prompt(query, retrieval)
        start = time.time()
        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                max_tokens=1000,
            )
            elapsed = time.time() - start
            if elapsed > 30:
                raise TimeoutError(f"Groq request exceeded 30 s (took {elapsed:.1f}s)")
            answer_text = response.choices[0].message.content.strip() if response.choices else ""
            if not answer_text:
                raise RuntimeError("Empty Groq response text")
            insufficient_phrases = [
                "cannot establish an answer",
                "not enough evidence",
                "insufficient evidence",
                "do not provide enough information",
                "no relevant policy passages",
            ]
            has_sufficient = not any(p in answer_text.lower() for p in insufficient_phrases)
            return answer_text, has_sufficient, self.model_name
        except Exception as exc:  # pragma: no cover
            logger.error("Groq generation error: %s", exc)
            raise

# Export a singleton for easy import
groq_service = GroqService()
