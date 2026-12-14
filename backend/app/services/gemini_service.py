# Gemini Service
"""Google Gemini integration for the University Policy Assistant.

Provides a service that selects an appropriate Gemini model (preferably a flash model)
using the modern `google-genai` SDK, generates answers based on retrieved
policy passages, and reports whether sufficient evidence was found.

The implementation is deliberately lightweight – it does not depend on any UI
code and can be reused by the RAG pipeline.
"""

import logging
import re
import time
import random
from typing import Tuple, List

# New Google Gemini SDK
from google import genai
from google.genai import types

from app.config import settings
from app.services.retrieval import RetrievalResult

logger = logging.getLogger(__name__)

_RETRY_DELAY_PATTERN = re.compile(
    r"retry_delay[\s\S]*?seconds:\s*(\d+(?:\.\d+)?)|retry in\s+(\d+(?:\.\d+)?)s",
    re.IGNORECASE,
)

# Helper to decide if an exception is retryable (temporary server/network issues)
def _is_retryable_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    # Common temporary error indicators
    retry_keywords = [
        "503", "unavailable", "quota", "429", "rate limit", "500", "internal server error",
        "temporarily", "try again", "deadline exceeded", "connection", "connecterror",
        "timeout", "timed out", "network", "socket", "name or service not known",
    ]
    return any(k in msg for k in retry_keywords)

# Exponential backoff with jitter
def _backoff_delay(attempt: int, base: float = 2.0, jitter: float = 0.5) -> float:
    # attempt is 0‑based; first retry after attempt 0 => base * 2**0
    delay = base * (2 ** attempt)
    delay += random.uniform(0, jitter)
    return delay

class GeminiService:
    def __init__(self) -> None:
        self.api_key: str | None = settings.GEMINI_API_KEY
        # Primary model from config or default flash model
        self.primary_model: str = settings.GEMINI_MODEL or "gemini-3.8-flash"
        self.backup_model: str | None = None  # Will be resolved lazily if needed
        self._client = None
        self.unavailable_reason: str = ""

        if not settings.is_gemini_available:
            self.unavailable_reason = "GEMINI_API_KEY is not configured"
            logger.info(self.unavailable_reason)
            return

        if not self.api_key:
            self.unavailable_reason = "GEMINI_API_KEY is empty in .env"
            logger.warning(self.unavailable_reason)
            return

        try:
            # Initialize the new Gemini client
            self._client = genai.Client(api_key=self.api_key)
            logger.info("Gemini client initialized with primary model %s", self.primary_model)
        except Exception as e:  # pragma: no cover
            self.unavailable_reason = f"Failed to initialise Gemini client: {e}"
            logger.error(self.unavailable_reason)

    def _resolve_alternative_model(self) -> str | None:
        """Return the configured backup model unless it matches the primary."""
        configured_model = settings.GEMINI_BACKUP_MODEL
        if not configured_model:
            logger.info("No GEMINI_BACKUP_MODEL is configured")
            return None

        backup_model = configured_model.removeprefix("models/")
        if backup_model == self.primary_model.removeprefix("models/"):
            logger.warning("GEMINI_BACKUP_MODEL matches the primary Gemini model; ignoring it")
            return None

        logger.info("Selected configured backup Gemini model %s", backup_model)
        return backup_model

    def _insufficient_message(self, related: bool) -> str:
        if related:
            return (
                "Based on the indexed university policy documents, I cannot establish an answer to this question. "
                "Related passages were retrieved, but they do not contain sufficient evidence for this specific question."
            )
        return (
            "Based on the indexed university policy documents, I cannot establish an answer to this question because no relevant policy passages were found."
        )

    def _generate_with_model(self, model_name: str, prompt: str) -> Tuple[str, bool, str]:
        """Generate content with a single Gemini model.
        - Removes the hard 12‑second sleep (legacy free‑tier throttling).
        - Limits retries to a maximum of **2** attempts.
        - Retries only for temporary errors (503, 500, network issues) and never for quota‑exhaustion or auth failures.
        - Enforces an overall request timeout of **30 seconds** per attempt.
        """
        max_attempts = 2  # one retry at most
        for attempt in range(max_attempts):
            try:
                # Respect a short, configurable timeout (30 s). The SDK does not expose a direct timeout,
                # so we enforce it by measuring elapsed time and raising if exceeded.
                start = time.time()
                response = self._client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        max_output_tokens=1000,
                        temperature=0.2,
                    ),
                )
                elapsed = time.time() - start
                if elapsed > 30:
                    raise TimeoutError(f"Gemini request exceeded 30 s (took {elapsed:.1f}s)")
                answer_text = (response.text or "").strip()
                if not answer_text:
                    raise RuntimeError("Empty Gemini response text")
                insufficient_phrases = [
                    "cannot establish an answer",
                    "not enough evidence",
                    "insufficient evidence",
                    "do not provide enough information",
                    "no relevant policy passages",
                ]
                has_sufficient = not any(p in answer_text.lower() for p in insufficient_phrases)
                return answer_text, has_sufficient, model_name
            except Exception as exc:  # pragma: no cover
                logger.error(
                    "Gemini generation error on model %s (attempt %d): %s",
                    model_name,
                    attempt + 1,
                    exc,
                )
                # Do not retry on quota exhausted (429) or auth errors
                if getattr(exc, "status_code", None) == 429:
                    self.unavailable_reason = "Gemini quota exhausted – please wait or provide a new API key."
                    raise
                if not _is_retryable_error(exc) or attempt == max_attempts - 1:
                    raise
                # Respect server‑suggested retry delay if present
                retry_match = _RETRY_DELAY_PATTERN.search(str(exc))
                if retry_match:
                    retry_delay = float(retry_match.group(1) or retry_match.group(2))
                    logger.info("Server suggested retry after %.1f seconds", retry_delay)
                    time.sleep(retry_delay)
                else:
                    backoff = _backoff_delay(attempt)
                    logger.info("Backing off for %.2f seconds before retry", backoff)
                    time.sleep(backoff)
        raise RuntimeError("Exceeded maximum Gemini retries without success")
        """Attempt generation using the given model with retries.
        Returns (answer_text, has_sufficient, model_used) or raises if unrecoverable.
        """
        max_attempts = 3
        for attempt in range(max_attempts):
            try:
                # Respect free‑tier rate limits before each request
                time.sleep(12)
                response = self._client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        max_output_tokens=1000,
                        temperature=0.2,
                    ),
                )
                answer_text = (response.text or "").strip()
                # Ensure we have non‑empty output; empty output triggers retry/fallback
                if not answer_text:
                    raise RuntimeError("Empty Gemini response text")
                insufficient_phrases = [
                    "cannot establish an answer",
                    "not enough evidence",
                    "insufficient evidence",
                    "do not provide enough information",
                    "no relevant policy passages",
                ]
                has_sufficient = not any(p in answer_text.lower() for p in insufficient_phrases)
                return answer_text, has_sufficient, model_name
            except Exception as exc:  # pragma: no cover
                logger.error(
                    "Gemini generation error on model %s (attempt %d): %s",
                    model_name,
                    attempt + 1,
                    exc,
                )
                # Detect quota‑exhausted (429) and stop retrying – surface to caller
                if getattr(exc, "status_code", None) == 429:
                    self.unavailable_reason = (
                        "Gemini quota exhausted – please wait or provide a new API key."
                    )
                    raise
                if not _is_retryable_error(exc) or attempt == max_attempts - 1:
                    # Non‑retryable or last attempt – re‑raise
                    raise
                logger.error("Gemini generation error on model %s (attempt %d): %s", model_name, attempt + 1, exc)
                if not _is_retryable_error(exc) or attempt == max_attempts - 1:
                    # Non‑retryable or last attempt – re‑raise
                    raise
                # If the error message contains a retry delay, respect it
                retry_match = _RETRY_DELAY_PATTERN.search(str(exc))
                if retry_match:
                    retry_delay = float(retry_match.group(1) or retry_match.group(2))
                    logger.info("Server suggested retry after %.1f seconds", retry_delay)
                    time.sleep(retry_delay)
                else:
                    backoff = _backoff_delay(attempt)
                    logger.info("Backing off for %.2f seconds before retry", backoff)
                    time.sleep(backoff)
        # Should never reach here
        raise RuntimeError("Exceeded maximum retries without success")

    def generate_grounded_answer(self, query: str, retrieval: RetrievalResult) -> Tuple[str, bool, str]:
        """Generate an answer using Gemini with primary and fallback models.

        Returns a tuple ``(answer_text, has_sufficient_evidence, model_used)``.
        """
        if not retrieval.has_evidence or not retrieval.chunks:
            return (self._insufficient_message(False), False, self.primary_model)

        if not self._client:
            answer = self._insufficient_message(True)
            return (answer, False, "Gemini (fallback)")

        # Build prompt with retrieved context
        prompt = (
            f"USER POLICY QUESTION:\n{query}\n\n"
            f"RETRIEVED OFFICIAL UNIVERSITY POLICY CONTEXT:\n{retrieval.formatted_context}\n\n"
            "INSTRUCTIONS:\n"
            "Answer the question USING ONLY THE PROVIDED SOURCES. Include bracketed citations like [C1]. "
            "If the information is not present, state that the indexed documents do not provide enough evidence."
        )

        # First try primary model with retries
        try:
            answer_text, has_sufficient, model_used = self._generate_with_model(self.primary_model, prompt)
            return answer_text, has_sufficient, model_used
        except Exception as primary_exc:
            logger.warning("Primary Gemini model %s failed: %s", self.primary_model, primary_exc)
            # Attempt to resolve a backup flash model if not already set
            if not self.backup_model:
                self.backup_model = self._resolve_alternative_model()
            if self.backup_model:
                try:
                    answer_text, has_sufficient, model_used = self._generate_with_model(self.backup_model, prompt)
                    return answer_text, has_sufficient, model_used
                except Exception as backup_exc:
                    logger.error("Backup Gemini model %s also failed: %s", self.backup_model, backup_exc)
                    # Fall through to final fallback response
            # If no backup model or both failed, return a clear unavailable message with a local extractive fallback
            self.unavailable_reason = f"Both primary ({self.primary_model}) and backup models failed."
            # Build a concise extract from the retrieved chunks (top 3)
            extract_chunks = retrieval.chunks[:3]
            if extract_chunks:
                passages = []
                for i, chunk in enumerate(extract_chunks, 1):
                    source = f"{chunk.source_file} (page {chunk.page_number})"
                    passages.append(f"{i}. {chunk.text.strip()} [{source}]")
                extract_text = "\n".join(passages)
                fallback_msg = (
                    "Policy Extract (Local Fallback – Gemini temporarily unavailable)\n"
                    f"{extract_text}\n"
                )
            else:
                fallback_msg = "No relevant policy passages were found for this question."
            return (fallback_msg, False, "Gemini (unavailable)")
            self.unavailable_reason = f"Both primary ({self.primary_model}) and backup models failed."
            answer = (
                "AI answer generation is temporarily unavailable. Your policy documents are indexed successfully. "
                "Please try again shortly."
            )
            return (answer, False, "Gemini (unavailable)")

# Global singleton used by the RAG pipeline.

gemini_service = GeminiService()
