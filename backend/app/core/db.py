"""SQLAlchemy engine/session setup for the PostgreSQL relational store."""
from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.models.orm import Base

_settings = get_settings()
engine = create_engine(_settings.DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def init_db() -> None:
    """Create any tables that don't already exist. Safe to call every startup."""
    Base.metadata.create_all(engine)
