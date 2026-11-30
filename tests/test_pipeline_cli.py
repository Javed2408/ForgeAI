"""End-to-end factory with a scripted LLM, plus the honest-failure path when no model is available."""
import json

import pytest

from forgeai import cli
from forgeai.core.config import Settings
from forgeai.pipeline import run_factory
from tests.conftest import HR_DOCS, ScriptedLLM
from tests.test_eval_judge_optimizer import eval_handler

SETTINGS = Settings(model="scripted", judge_model="scripted", ollama_url="http://x", timeout=1, num_ctx=2048, num_predict=256,
                    threshold=0.8, max_iterations=3, judge_swap=True)


def factory_handler(m):
    system, user = m[0]["content"], m[-1]["content"]
    if system.startswith("You are the intake interviewer"):
        return {"missing_information": ["audience"], "questions": ["Who are the users?", "Answer length?"]}
    if system.startswith("You write the requirements document"):
        return {"agent_name": "hr_policy_assistant", "objective": "Answer HR policy questions.", "scope": "Leave, attendance, benefits, holidays.",
                "target_audience": "employees", "supported_topics": ["sick leave", "annual leave", "medical insurance", "public holidays", "stock options"],
                "must_refuse_topics": ["legal advice"], "required_tools": ["weather"], "expected_answer_format": "short with sources",
                "grounding_requirements": ["cite sources"], "acceptance_criteria": ["80% pass rate"]}
    if system.startswith("You check whether"):
        return {"support": "supported", "conflicts": []}
    if system.startswith("You write test cases"):
        return eval_handler(m)
    if system.startswith("You are a strict grader"):
        return {"groundedness": 2, "factual_correctness": 1, "completeness": 1, "rationale": "ok"}
    # the generated agent: echo the first retrieved passage, which is grounded by construction
    first = user.split("[source: ", 1)
    if len(first) < 2:
        return {"action": "final", "answer": "I can't answer that from the available documents.", "citations": [], "refused": True}
    src, text = first[1].split("]\n", 1)
    return {"action": "final", "answer": " ".join(text.split()[:60]), "citations": [src], "refused": False}


def test_full_factory_writes_every_artifact(tmp_path):
    llm = ScriptedLLM(factory_handler)
    out = tmp_path / "hr"
    d = run_factory("Answer employee HR questions.", HR_DOCS, out, SETTINGS, llm=llm, judge_llm=llm, progress=lambda _: None)
    for f in ["brief.txt", "documents.json", "clarifying_questions.json", "requirements.json", "groundability_report.json",
              "agent_initial.json", "agent.json", "tool_selection.json", "eval_set.json", "eval_generation_log.json",
              "optimization_log.json", "final_scorecard.json", "report.md", "scorecards/initial.json"]:
        assert (out / f).exists(), f
    assert len(json.loads((out / "eval_set.json").read_text())["cases"]) >= 20
    assert len(d["iterations"]) <= 3
    agent = json.loads((out / "agent.json").read_text())
    assert agent["tools"] == [] and "stock options" in agent["restricted_topics"]
    report = (out / "report.md").read_text()
    final = d["final"]
    assert f"pass rate {final.pass_rate * 100:.1f}%" in report  # report matches the real scorecard
    for heading in ["## 1. Original brief", "## 3. Groundability report", "## 5. Generated evaluation set", "## 12. Final assessment"]:
        assert heading in report
    assert all(c["answer"] is None for c in json.loads((out / "clarifying_questions.json").read_text())["answers"])


def test_missing_model_stops_honestly(tmp_path, monkeypatch):
    out = tmp_path / "hr"
    no_model = Settings(**{**SETTINGS.__dict__, "model": None, "judge_model": None})
    with pytest.raises(Exception, match="FORGEAI_MODEL is not set"):
        run_factory("brief", HR_DOCS, out, no_model, progress=lambda _: None)
    report = (out / "report.md").read_text()
    assert "| llm_preflight | failed |" in report and "NOT READY" in report and "no score" in report
    assert (out / "documents.json").exists() and not (out / "eval_set.json").exists()


def test_cli_run_loads_generated_agent(hr_agent, monkeypatch, capsys):
    _, folder = hr_agent
    llm = ScriptedLLM(lambda m: {"action": "final", "answer": "12 days of paid sick leave.", "citations": ["leave_policy.md"], "refused": False})
    monkeypatch.setattr(cli, "get_llm", lambda *a, **k: llm)
    assert cli.main(["run", "--agent", str(folder / "agent.json"), "--query", "How many sick days?"]) == 0
    out = capsys.readouterr().out
    assert "tools: none" in out and "Sources: leave_policy.md" in out
    assert cli.main(["run", "--agent", str(folder / "missing.json"), "--query", "x"]) == 1
