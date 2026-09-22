"""
Provider selection from environment variables. This is the ONLY place in
the codebase that branches on LLM_PROVIDER -- every caller elsewhere just
receives an LLMProvider instance and calls .complete()/.complete_json().
"""
from __future__ import annotations

import os

from app.llm.base import LLMError, LLMProvider


def get_llm_provider() -> LLMProvider:
    provider_name = os.environ.get("LLM_PROVIDER", "mock").lower()

    if provider_name == "mock":
        from app.llm.mock_provider import MockLLMProvider
        return MockLLMProvider()

    if provider_name in ("openai", "openai_compatible"):
        from app.llm.openai_compatible import OpenAICompatibleProvider
        return OpenAICompatibleProvider(
            api_key=os.environ.get("LLM_API_KEY", ""),
            model=os.environ.get("LLM_MODEL", "gpt-4o-mini"),
            base_url=os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1"),
        )

    raise LLMError(
        f"Unknown LLM_PROVIDER='{provider_name}'. Supported: mock, openai. "
        f"Add a new LLMProvider subclass under app/llm/ to support another vendor."
    )
