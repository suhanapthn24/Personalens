"""
Deterministic mock LLM provider used for local development, offline demos,
and automated tests -- so the whole pipeline (ingestion -> concept
extraction -> question generation -> chat) can be exercised without an API
key or network access. Never used in production unless LLM_PROVIDER=mock
is explicitly set (e.g. CI).

It is intentionally simple and rule-based, NOT a language model -- it
exists to prove the calling code's contract (structured prompts in,
structured JSON out) rather than to produce realistic prose.
"""
from __future__ import annotations

import json
import re

from app.llm.base import LLMProvider, LLMResponse


class MockLLMProvider(LLMProvider):
    def complete(self, system_prompt: str, user_prompt: str, max_tokens: int = 1000) -> LLMResponse:
        if "json" in system_prompt.lower() or "JSON" in system_prompt:
            return LLMResponse(text=self._mock_json_for(user_prompt))
        return LLMResponse(text=self._mock_explanation_for(user_prompt))

    @staticmethod
    def _mock_json_for(user_prompt: str) -> str:
        # Extremely simple heuristic concept extraction: capitalised
        # multi-word phrases become concepts. Good enough to exercise the
        # ingestion pipeline end-to-end offline; a real deployment
        # replaces this provider entirely.
        candidates = re.findall(r"\b([A-Z][a-zA-Z]+(?:\s[A-Z][a-zA-Z]+){0,3})\b", user_prompt)
        seen, concepts = set(), []
        for c in candidates:
            key = c.lower()
            if key not in seen and len(c.split()) <= 4:
                seen.add(key)
                concepts.append({"name": c, "type": "concept"})
        return json.dumps({"concepts": concepts[:15], "relations": []})

    @staticmethod
    def _mock_explanation_for(user_prompt: str) -> str:
        return (
            "Based on your current learner state, this concept was prioritised "
            "because the system's confidence in its mastery estimate is low and "
            "the concept is structurally important. (mock LLM response — set "
            "LLM_PROVIDER to a real provider for production use)"
        )
