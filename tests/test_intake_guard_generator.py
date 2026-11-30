import json

import pytest

from forgeai.core.llm import LLMError, chat_json
from forgeai.core.models import AgentDefinition, ClarifyingQuestions, OutputContract, RefusalRule
from forgeai.generation.agent_generator import GenerationError, generate_agent, select_tools
from forgeai.grounding.guard import check
from forgeai.intake.interviewer import build_requirements, clarifying_questions, interview
from tests.conftest import ScriptedLLM, make_requirements

DRAFT = {
    "agent_name": "hr_helper", "objective": "Answer HR questions.", "scope": "HR policies", "target_audience": "employees",
    "supported_topics": ["annual leave"], "must_refuse_topics": ["legal advice"], "required_tools": ["weather", "teleport"],
    "expected_answer_format": "short", "grounding_requirements": [], "acceptance_criteria": [],
}


# ---------------------------------------------------------------- intake

def test_questions_capped_at_five_and_skippable(hr_docs):
    llm = ScriptedLLM(lambda m: {"missing_information": ["audience"], "questions": [f"Q{i}?" for i in range(8)]})
    q = clarifying_questions(llm, "brief", hr_docs)
    assert len(q.questions) == 5
    answers = iter(["Employees in India", "", None, "short answers", ""])
    clar = interview(q.questions, lambda _: next(answers))
    assert [c.answer for c in clar] == ["Employees in India", None, None, "short answers", None]
    assert all(c.answer is None for c in interview(q.questions, None))  # non-interactive = all skipped


def test_requirements_use_real_sources_and_drop_unknown_tools(hr_docs):
    llm = ScriptedLLM(lambda m: {**DRAFT, "knowledge_sources": [{"name": "invented.pdf", "doc_type": "pdf", "summary": "fake"}]})
    req = build_requirements(llm, "brief", hr_docs, [])
    assert {k.name for k in req.knowledge_sources} == {d.name for d in hr_docs}
    assert req.required_tools == ["weather"]  # 'teleport' is not a registered tool


def test_chat_json_retries_then_fails():
    replies = iter(["not json", json.dumps({"questions": ["ok?"]})])
    llm = ScriptedLLM(lambda m: next(replies))
    assert chat_json(llm, "s", "u", ClarifyingQuestions).questions == ["ok?"]
    assert len(llm.calls[1]) == 4  # error fed back to the model
    with pytest.raises(LLMError):
        chat_json(ScriptedLLM(lambda m: '{"questions": 5}'), "s", "u", ClarifyingQuestions)


# ---------------------------------------------------------------- groundability

def test_guard_detects_supported_and_unsupported(hr_docs):
    req = make_requirements(hr_docs, ["sick leave", "medical insurance", "stock options", "salary payment dates"], refuse=["legal advice"])
    g = check(req, hr_docs)
    assert {t.topic for t in g.supported} == {"sick leave", "medical insurance"}
    # 'salary' and 'date' occur only in unrelated sentences ("deducted from salary", "date of joining"),
    # so sentence-level evidence finds no support (run 1's chunk-level overlap called this partial)
    assert {t.topic for t in g.unsupported} == {"stock options", "salary payment dates"}
    assert all(t.evidence for t in g.supported)
    assert any("stock options" in r and r.startswith("Refuse") for r in g.recommended_restrictions)
    assert any("legal advice" in r for r in g.recommended_restrictions)
    assert g.llm_review.startswith("skipped")


def test_llm_review_can_only_downgrade_and_conflicts_need_verbatim_quotes(hr_docs):
    def handler(m):
        topic = m[1]["content"].split("\n")[0]
        if "sick leave" in topic:
            return {"support": "supported", "conflicts": [
                {"source_a": "leave_policy.md", "quote_a": "12 days of paid sick leave", "source_b": "attendance_policy.txt",
                 "quote_b": "10 days of paid sick leave", "explanation": "12 vs 10"},
                {"source_a": "leave_policy.md", "quote_a": "15 days of sick leave", "source_b": "attendance_policy.txt",
                 "quote_b": "invented text", "explanation": "fabricated"},
            ]}
        return {"support": "partial", "reason": "only the sum insured is given"}

    req = make_requirements(hr_docs, ["sick leave", "medical insurance", "stock options"])
    g = check(req, hr_docs, ScriptedLLM(handler))
    # the real conflict is found once (deterministic scan; the LLM's copy is a duplicate); the fabricated one is dropped
    assert len(g.conflicts) == 1 and {g.conflicts[0].source_a, g.conflicts[0].source_b} == {"leave_policy.md", "attendance_policy.txt"}
    assert [t.topic for t in g.partially_supported] == ["medical insurance"]  # downgraded
    assert [t.topic for t in g.unsupported] == ["stock options"]  # LLM never reviews/upgrades these
    assert any("report both values" in r for r in g.recommended_restrictions)


# ---------------------------------------------------------------- agent generation

def test_unsupported_topics_become_refusal_rules(hr_docs, tmp_path):
    req = make_requirements(hr_docs, ["annual leave", "stock options"], refuse=["legal advice"])
    agent, _ = generate_agent("HR assistant", req, check(req, hr_docs), hr_docs, tmp_path)
    assert {r.topic for r in agent.refusal_rules} == {"stock options", "legal advice"}
    assert "stock options" in agent.system_prompt.split("RESTRICTED TOPICS")[1].split("GROUNDING")[0]
    assert "stock options" not in agent.allowed_topics
    assert agent.knowledge_base.documents[0].startswith("..")  # relative to the artifact folder
    assert AgentDefinition.model_validate_json(agent.model_dump_json()) == agent


def test_no_grounded_topic_refuses_to_build(hr_docs, tmp_path):
    req = make_requirements(hr_docs, ["stock options", "cafeteria menu"])
    with pytest.raises(GenerationError):
        generate_agent("x", req, check(req, hr_docs), hr_docs, tmp_path)


def test_tool_selection_only_attaches_needed_tools(hr_docs, proc_docs):
    hr_brief = open("data/demos/hr_policy/brief.txt").read()
    proc_brief = open("data/demos/procurement/brief.txt").read()
    hr_tools, log = select_tools(hr_brief, make_requirements(hr_docs, ["leave"], tools=["weather", "calculator"]), hr_docs)
    assert hr_tools == []
    assert any("weather" in l and "overruled" in l for l in log)
    proc_tools, _ = select_tools(proc_brief, make_requirements(proc_docs, ["parts"]), proc_docs)
    assert {t.name for t in proc_tools} == {"csv_lookup", "calculator", "date_time"}
    weather, _ = select_tools("Report the weather at the vessel's position", make_requirements(hr_docs, ["x"]), hr_docs)
    assert [t.name for t in weather] == ["weather"]
    # csv_lookup needs CSV documents even if the brief asks for lookups
    no_csv, log = select_tools("look up part number stock", make_requirements(hr_docs, ["x"]), hr_docs)
    assert "csv_lookup" not in {t.name for t in no_csv} and any("no CSV" in l for l in log)


def test_agent_schema_rejects_inconsistent_definitions(hr_agent):
    agent, _ = hr_agent
    data = agent.model_dump()
    with pytest.raises(ValueError, match="refusal rule"):
        AgentDefinition.model_validate({**data, "restricted_topics": data["restricted_topics"] + ["new topic"]})
    with pytest.raises(ValueError, match="duplicate tool"):
        AgentDefinition.model_validate({**data, "tools": [{"name": "calculator", "reason": "r", "usage_instructions": "u"}] * 2})
    with pytest.raises(ValueError):
        AgentDefinition.model_validate({**data, "allowed_topics": []})
    assert RefusalRule(topic="t", reason="r") and OutputContract(fields={}, refusal_message="no")
