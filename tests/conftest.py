"""Shared fixtures. `ScriptedLLM` is a test double for the LLM provider ONLY; documents, retrieval,
tools, validation, judging and optimization all run for real."""
import json
from pathlib import Path

import pytest

from forgeai.core.models import AgentDefinition, Requirements
from forgeai.intake.document_loader import describe, load_folder

ROOT = Path(__file__).resolve().parents[1]
HR_DOCS = ROOT / "data/demos/hr_policy/docs"
PROC_DOCS = ROOT / "data/demos/procurement/docs"


class ScriptedLLM:
    name = "scripted:test"

    def __init__(self, handler):
        self.handler, self.calls = handler, []

    def chat(self, messages, schema=None):
        self.calls.append(list(messages))
        out = self.handler(messages)
        return out if isinstance(out, str) else json.dumps(out)


@pytest.fixture
def hr_docs():
    return load_folder(HR_DOCS)[0]


@pytest.fixture
def proc_docs():
    return load_folder(PROC_DOCS)[0]


def make_requirements(docs, topics, refuse=(), tools=(), answers=()):
    from forgeai.core.models import Clarification

    return Requirements(
        agent_name="test_agent", objective="Answer questions from the documents.", scope="Company documents only.",
        target_audience="employees", supported_topics=list(topics), must_refuse_topics=list(refuse),
        required_tools=list(tools), expected_answer_format="2-4 sentences with sources",
        grounding_requirements=["Cite sources"], acceptance_criteria=["80% pass"],
        knowledge_sources=[describe(d) for d in docs],
        clarifications=[Clarification(question="q", answer=a) for a in answers],
    )


@pytest.fixture
def hr_agent(tmp_path, hr_docs) -> tuple[AgentDefinition, Path]:
    from forgeai.generation.agent_generator import generate_agent
    from forgeai.grounding.guard import check

    req = make_requirements(hr_docs, ["annual leave", "sick leave", "medical insurance", "stock options"])
    agent, _ = generate_agent("HR policy assistant", req, check(req, hr_docs), hr_docs, tmp_path)
    (tmp_path / "agent.json").write_text(agent.model_dump_json())
    return agent, tmp_path
