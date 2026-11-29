"""Intake interviewer: brief + documents -> at most 5 clarifying questions -> requirements document."""
from __future__ import annotations

from typing import Callable

from forgeai.core.llm import LLM, chat_json
from forgeai.core.models import Clarification, ClarifyingQuestions, Document, Requirements, RequirementsDraft
from forgeai.generation import prompt_templates as P
from forgeai.intake.document_loader import describe
from forgeai.tools.registry import registry

MAX_QUESTIONS = 5
Ask = Callable[[str], str | None]  # returns the answer, or None/"" to skip


def inventory(docs: list[Document], preview_chars: int = 400) -> str:
    lines = []
    for d in docs:
        preview = " ".join(d.text[:preview_chars].split())
        lines.append(f"- {d.name}: {describe(d).summary}\n  opening: {preview}")
    return "\n".join(lines)


def clarifying_questions(llm: LLM, brief: str, docs: list[Document]) -> ClarifyingQuestions:
    q = chat_json(llm, P.INTAKE_QUESTIONS_SYSTEM, P.INTAKE_QUESTIONS_USER.format(brief=brief, inventory=inventory(docs)), ClarifyingQuestions)
    q.questions = [s.strip() for s in q.questions if s.strip()][:MAX_QUESTIONS]
    return q


def interview(questions: list[str], ask: Ask | None) -> list[Clarification]:
    """`ask=None` means non-interactive: every question is recorded as skipped."""
    out = []
    for question in questions[:MAX_QUESTIONS]:
        answer = ask(question) if ask else None
        out.append(Clarification(question=question, answer=(answer or "").strip() or None))
    return out


def build_requirements(llm: LLM, brief: str, docs: list[Document], clarifications: list[Clarification]) -> Requirements:
    clar = "\n".join(f"- {c.question} -> {c.answer or 'SKIPPED'}" for c in clarifications) or "(none)"
    tools = sorted(registry())
    draft = chat_json(
        llm,
        P.INTAKE_REQUIREMENTS_SYSTEM.format(tools=tools),
        P.INTAKE_REQUIREMENTS_USER.format(brief=brief, inventory=inventory(docs), clarifications=clar),
        RequirementsDraft,
    )
    data = draft.model_dump()
    data["required_tools"] = [t for t in data["required_tools"] if t in tools]  # never trust unknown tool names
    # Sources come from the files themselves, never from the LLM.
    return Requirements(**data, knowledge_sources=[describe(d) for d in docs], clarifications=clarifications)
