"""
LLM provider abstraction.

The rest of the application depends only on this interface, never on a
specific vendor SDK. Swapping providers means changing environment
variables (LLM_PROVIDER, LLM_API_KEY, LLM_MODEL, LLM_BASE_URL), not
application code. This is what section 5 of the spec requires.

CRITICAL BOUNDARY: this module (and everything under app/llm/) is used
ONLY for:
  - concept/relationship extraction (structured JSON, validated downstream)
  - diagnostic-question wording (never which concept to probe)
  - natural-language explanation phrasing (never which evidence "counts")
  - conversational responses (grounded in structured context assembled
    by application code, not free-form)

It must NEVER be the source of truth for mastery, confidence, uncertainty,
graph traversal, or evaluation metrics -- those live in app/ml, app/graph,
app/probing, app/recommendation, all of which have zero dependency on
this package.
"""
from __future__ import annotations

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass


class LLMError(Exception):
    """Raised when an LLM call fails or returns unusable output after retries."""


@dataclass
class LLMResponse:
    text: str
    raw: dict | None = None


class LLMProvider(ABC):
    """Abstract interface every concrete LLM backend must implement."""

    @abstractmethod
    def complete(self, system_prompt: str, user_prompt: str, max_tokens: int = 1000) -> LLMResponse:
        """Return a free-text completion."""

    def complete_json(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = 1000,
        max_retries: int = 2,
    ) -> dict:
        """
        Request a JSON-only response and parse it, retrying on malformed
        output. Used for concept/relationship extraction, where downstream
        code (app/ingestion/concept_extraction.py) further validates the
        parsed structure -- this method only guarantees "valid JSON was
        returned", not "the JSON is semantically correct".
        """
        strict_system = (
            system_prompt
            + "\n\nRespond with ONLY valid JSON. No markdown fences, no commentary, no preamble."
        )
        last_error: Exception | None = None
        for attempt in range(max_retries + 1):
            response = self.complete(strict_system, user_prompt, max_tokens=max_tokens)
            cleaned = response.text.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.strip("`")
                cleaned = cleaned[cleaned.find("\n") + 1 :] if "\n" in cleaned else cleaned
            try:
                return json.loads(cleaned)
            except json.JSONDecodeError as exc:
                last_error = exc
                continue
        raise LLMError(f"LLM did not return valid JSON after {max_retries + 1} attempts: {last_error}")
