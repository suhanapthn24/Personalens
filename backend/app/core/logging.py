"""Structured application logging (section 40 of the spec)."""
from __future__ import annotations

import logging
import sys

_LOGGERS: dict[str, logging.Logger] = {}


def get_logger(name: str) -> logging.Logger:
    if name in _LOGGERS:
        return _LOGGERS[name]
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s"))
        logger.addHandler(handler)
    _LOGGERS[name] = logger
    return logger


def log_event(logger: logging.Logger, event: str, **fields) -> None:
    details = " ".join(f"{k}={v!r}" for k, v in fields.items())
    logger.info(f"event={event} {details}")
