"""
Conversational assistant service.

Per section 23 of the spec: the LLM is NEVER asked "what should the user
study" directly. Application code first assembles structured context
(learner state, retrieved chunks, graph neighbourhood, recommendations),
then the LLM only converts that context into natural language.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.llm.base import LLMProvider

CHAT_SYSTEM_PROMPT = """You are PersonaLens, a study assistant. You will be given structured
context about the learner (mastery, confidence, uncertainty per concept, recommendations,
retrieved course material). Answer the learner's question using ONLY this context.
Do not invent facts, mastery scores, or recommendations not present in the context.
When you use a fact from RELEVANT COURSE MATERIAL, cite it inline as [filename, p.X]
(omit ", p.X" if no page is given). If the context does not contain enough information
to answer, say so plainly instead of guessing."""


@dataclass
class ChatContext:
    learner_states: list[dict[str, Any]]
    recommendations: list[dict[str, Any]]
    retrieved_chunks: list[dict[str, Any]]
    goals: list[str] = field(default_factory=list)

    def to_prompt_block(self) -> str:
        lines = ["LEARNER STATE:"]
        for s in self.learner_states:
            lines.append(
                f"- {s['concept_id']}: mastery={s['mastery']:.2f} confidence={s['confidence']:.2f} "
                f"uncertainty={s['uncertainty']:.2f} reasons={s.get('reasons', [])}"
            )
        lines.append("\nRECOMMENDATIONS:")
        for r in self.recommendations:
            lines.append(f"- {r['action']} (priority={r['priority']:.2f}): {', '.join(r['reasons'])}")
        if self.retrieved_chunks:
            lines.append("\nRELEVANT COURSE MATERIAL:")
            for c in self.retrieved_chunks:
                label = c.get("filename") or c.get("doc_id")
                page = c.get("page_or_slide")
                source = f"{label}, p.{page}" if page is not None else str(label)
                lines.append(f"- [{source}] {c.get('text', '')[:600]}")
        if self.goals:
            lines.append(f"\nACTIVE GOALS: {', '.join(self.goals)}")
        return "\n".join(lines)


def answer_chat(message: str, context: ChatContext, llm: LLMProvider) -> str:
    user_prompt = f"{context.to_prompt_block()}\n\nLEARNER QUESTION: {message}"
    response = llm.complete(CHAT_SYSTEM_PROMPT, user_prompt, max_tokens=700)
    return response.text
