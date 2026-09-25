"""
Diagnostic question generation/selection.

Concept selection (WHICH concept to probe) happens entirely in
app.probing.probe_engine and is never delegated to the LLM. This service
only handles WORDING a question for an already-selected concept, grounded
in retrieved source chunks, and validates the LLM's structured output
before it is persisted (per sections 17-18 of the spec: generated
questions must be stored, versioned, and validated -- never ephemeral).
"""
from __future__ import annotations

from dataclasses import dataclass

from app.llm.base import LLMError, LLMProvider

QUESTION_GEN_SYSTEM_PROMPT = """You write short diagnostic quiz questions for a specific concept,
grounded ONLY in the provided source text. Return JSON:
{"question": "...", "options": ["A", "B", "C", "D"] or null, "answer_key": "...", "difficulty": 0.0-1.0}
The question must be answerable from the given source text alone.
If you provide options, answer_key MUST be copied verbatim, character-for-character, from one of
the strings in options -- never a letter like "A" or "B" and never paraphrased. If you do not
provide options, answer_key is the short expected free-text answer instead."""


@dataclass
class GeneratedProbe:
    concept_id: str
    question: str
    options: list[str] | None
    answer_key: str
    difficulty: float
    source_chunk_ids: list[str]


def generate_probe(concept_id: str, source_chunks: list[dict], llm: LLMProvider) -> GeneratedProbe | None:
    if not source_chunks:
        return None
    source_text = "\n".join(c.get("text", "") for c in source_chunks[:3])
    try:
        raw = llm.complete_json(
            QUESTION_GEN_SYSTEM_PROMPT,
            f"Concept: {concept_id}\nSource text:\n{source_text}",
        )
    except LLMError:
        return None

    question = raw.get("question") if isinstance(raw, dict) else None
    answer_key = raw.get("answer_key") if isinstance(raw, dict) else None
    if not isinstance(question, str) or not question.strip() or not isinstance(answer_key, str) or not answer_key.strip():
        return None  # reject malformed generations rather than persisting garbage

    options = raw.get("options")
    if not isinstance(options, list) or not options:
        options = None
    elif not any(answer_key.strip().lower() == opt.strip().lower() for opt in options if isinstance(opt, str)):
        # answer_key must be verbatim one of the options -- otherwise no submitted
        # response could ever match it and correctness would never register.
        return None

    difficulty = raw.get("difficulty", 0.5)
    if not isinstance(difficulty, (int, float)) or not (0.0 <= difficulty <= 1.0):
        difficulty = 0.5

    return GeneratedProbe(
        concept_id=concept_id,
        question=question.strip(),
        options=options,
        answer_key=answer_key.strip(),
        difficulty=float(difficulty),
        source_chunk_ids=[c.get("chunk_id") for c in source_chunks[:3] if c.get("chunk_id")],
    )


def evaluate_response(probe: GeneratedProbe, learner_response: str) -> bool:
    """
    Deterministic rubric evaluation (never delegated to the LLM, per
    section 17: 'the MVP should use objectively gradable probes').
    For multiple choice, exact match against answer_key. For short answer,
    a conservative case-insensitive containment check -- simple, auditable,
    and explicitly documented as an MVP simplification (a stricter rubric
    or constrained LLM-evaluator is listed as future work).
    """
    normalized_response = learner_response.strip().lower()
    normalized_key = probe.answer_key.strip().lower()
    if probe.options:
        return normalized_response == normalized_key
    return normalized_key in normalized_response or normalized_response == normalized_key
