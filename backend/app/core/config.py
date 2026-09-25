"""
Centralised configuration loaded from environment variables. Nothing here
is hard-coded as a secret; everything sensitive comes from .env (see
.env.example at the project root) and is never committed.
"""
from __future__ import annotations

import os
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()


class Settings:
    APP_NAME: str = "PersonaLens"
    ENV: str = os.environ.get("ENV", "development")
    DEBUG: bool = os.environ.get("DEBUG", "true").lower() == "true"

    DATABASE_URL: str = os.environ.get(
        "DATABASE_URL", "postgresql+psycopg2://personalens:personalens@localhost:5432/personalens"
    )

    NEO4J_URI: str = os.environ.get("NEO4J_URI", "bolt://localhost:7687")
    NEO4J_USER: str = os.environ.get("NEO4J_USER", "neo4j")
    NEO4J_PASSWORD: str = os.environ.get("NEO4J_PASSWORD", "personalens_dev_password")

    FAISS_DATA_DIR: str = os.environ.get("FAISS_DATA_DIR", "./data/faiss")
    EMBEDDING_MODEL: str = os.environ.get("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
    EMBEDDING_DIM: int = int(os.environ.get("EMBEDDING_DIM", "384"))

    LLM_PROVIDER: str = os.environ.get("LLM_PROVIDER", "mock")
    LLM_API_KEY: str = os.environ.get("LLM_API_KEY", "")
    LLM_MODEL: str = os.environ.get("LLM_MODEL", "gpt-4o-mini")
    LLM_BASE_URL: str = os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1")

    UPLOAD_DIR: str = os.environ.get("UPLOAD_DIR", "./data/uploads")
    MAX_UPLOAD_MB: float = float(os.environ.get("MAX_UPLOAD_MB", "50"))

    RECENCY_HALF_LIFE_DAYS: float = float(os.environ.get("RECENCY_HALF_LIFE_DAYS", "14"))

    FRONTEND_ORIGIN: str = os.environ.get("FRONTEND_ORIGIN", "http://localhost:3000")


@lru_cache
def get_settings() -> Settings:
    return Settings()
