"""
PersonaLens FastAPI application entrypoint.

Run locally with:
    uvicorn app.main:app --reload --port 8000

All routers are mounted here. CORS is restricted to FRONTEND_ORIGIN (see
app/core/config.py) -- never left open ("*") in a way that would leak
learner data to arbitrary origins.
"""
from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import chat, concepts, documents, evidence, experiments, feedback, probes, recommendations
from app.core.config import get_settings
from app.core.logging import get_logger
from app.llm.base import LLMError

settings = get_settings()
logger = get_logger("main")

app = FastAPI(
    title="PersonaLens API",
    description="Uncertainty-aware, self-correcting personal learning digital twin.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_ORIGIN],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(LLMError)
async def llm_error_handler(request: Request, exc: LLMError):
    # A single failed LLM call must never crash the whole app (section 41):
    # explanation/question-wording calls degrade to a generic fallback message.
    logger.warning(f"LLM error handled gracefully: {exc}")
    return JSONResponse(status_code=503, content={"detail": f"LLM service temporarily unavailable: {exc}"})


@app.get("/health")
def health_check():
    return {"status": "ok", "app": settings.APP_NAME, "env": settings.ENV}


app.include_router(documents.router)
app.include_router(concepts.router)
app.include_router(evidence.router)
app.include_router(probes.router)
app.include_router(recommendations.router)
app.include_router(chat.router)
app.include_router(feedback.router)
app.include_router(experiments.router)
