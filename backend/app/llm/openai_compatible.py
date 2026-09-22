"""
Concrete LLMProvider implementation for any OpenAI-Chat-Completions-
compatible endpoint. This covers OpenAI itself, and any self-hosted or
third-party gateway that speaks the same wire protocol (many providers,
including local model servers, implement this contract because it is a
de-facto standard).

Chosen as the default because:
  - it requires nothing beyond `requests` (already a transitive dependency
    of most Python web stacks, and simple to vendor if not)
  - LLM_BASE_URL makes it trivial to point at a different compatible
    provider without writing a new class
  - it keeps the LLM package small and auditable for a capstone review

If the project instead uses Anthropic's API, implement a sibling
`AnthropicProvider(LLMProvider)` in this same package and select it via
LLM_PROVIDER=anthropic in get_llm_provider() below -- no other file needs
to change.
"""
from __future__ import annotations

import os

import requests

from app.llm.base import LLMError, LLMProvider, LLMResponse


class OpenAICompatibleProvider(LLMProvider):
    def __init__(self, api_key: str, model: str, base_url: str, timeout: int = 30):
        if not api_key:
            raise LLMError("LLM_API_KEY is not set")
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def complete(self, system_prompt: str, user_prompt: str, max_tokens: int = 1000) -> LLMResponse:
        url = f"{self.base_url}/chat/completions"
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        payload = {
            "model": self.model,
            "max_tokens": max_tokens,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=self.timeout)
            resp.raise_for_status()
            data = resp.json()
            text = data["choices"][0]["message"]["content"]
            return LLMResponse(text=text, raw=data)
        except requests.RequestException as exc:
            raise LLMError(f"LLM request failed: {exc}") from exc
        except (KeyError, IndexError) as exc:
            raise LLMError(f"Unexpected LLM response shape: {exc}") from exc
