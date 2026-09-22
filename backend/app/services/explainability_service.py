"""
Explainability service.

Builds a structured "evidence trace" from inspectable facts (evidence
events, graph relationships, learner-state numbers) and only THEN asks the
LLM to phrase it in natural language. The LLM never invents evidence: it
receives the trace as context and is instructed to only restate it.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from app.llm.base import LLMProvider


@dataclass
class EvidenceTrace:
    concept_id: str
    reasons: list[str]
    evidence_summary: list[str]
    graph_paths: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "concept_id": self.concept_id,
            "reasons": self.reasons,
            "evidence_summary": self.evidence_summary,
            "graph_paths": self.graph_paths,
        }


EXPLANATION_SYSTEM_PROMPT = """You are the explanation-writing component of PersonaLens.
You will be given a structured evidence trace (reasons, evidence summary, graph paths).
Rewrite it as 2-4 clear sentences for a student. Do NOT invent any fact, evidence,
number, or relationship that is not present in the trace you were given."""


def build_evidence_trace(concept_id: str, reasons: list[str], evidence_summary: list[str], graph_paths: list[str]) -> EvidenceTrace:
    return EvidenceTrace(concept_id=concept_id, reasons=reasons, evidence_summary=evidence_summary, graph_paths=graph_paths)


def explain(trace: EvidenceTrace, llm: LLMProvider) -> str:
    user_prompt = (
        f"Concept: {trace.concept_id}\n"
        f"Reasons: {', '.join(trace.reasons) or 'none'}\n"
        f"Evidence: {', '.join(trace.evidence_summary) or 'none'}\n"
        f"Graph paths: {', '.join(trace.graph_paths) or 'none'}"
    )
    response = llm.complete(EXPLANATION_SYSTEM_PROMPT, user_prompt, max_tokens=250)
    return response.text
