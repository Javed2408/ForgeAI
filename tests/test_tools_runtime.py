import json

import pytest
import requests

from forgeai.runtime.agent_runtime import AgentRuntime, load_agent
from forgeai.tools.registry import registry
from tests.conftest import ScriptedLLM


def tool(name, **ctx):
    from dataclasses import replace

    return replace(registry()[name], context=ctx)


def test_registry_has_four_described_tools():
    reg = registry()
    assert set(reg) == {"csv_lookup", "calculator", "weather", "date_time"}
    for t in reg.values():
        spec = t.spec()
        assert spec["description"] and spec["input_schema"]["properties"]


def test_calculator_is_safe():
    calc = tool("calculator")
    assert calc.run({"expression": "6 * 420.00 + 185"})["result"]["value"] == 2705
    assert calc.run({"expression": "1,000 * 2"})["result"]["value"] == 2000
    for bad in ["__import__('os').system('ls')", "1/0", "2 ** 1000", "abc"]:
        assert calc.run({"expression": bad})["ok"] is False
    assert "invalid arguments" in calc.run({})["error"]


def test_csv_lookup(proc_docs):
    csvs = {d.name: d for d in proc_docs if d.doc_type == "csv"}
    look = tool("csv_lookup", csv_docs=csvs)
    r = look.run({"file": "parts_catalogue.csv", "query": "msp-1004", "column": "part_number"})
    assert r["ok"] and r["result"]["rows"][0]["unit_price_usd"] == "38500.00"
    assert look.run({"file": "inventory_levels.csv", "query": "MSP-1001"})["result"]["matches"] == 2
    assert "unknown CSV" in look.run({"file": "secret.csv", "query": "x"})["error"]
    assert "unknown column" in look.run({"file": "parts_catalogue.csv", "query": "x", "column": "price"})["error"]


def test_date_time_and_weather_validation(monkeypatch):
    dt = tool("date_time")
    assert dt.run({"timezone": "Asia/Kolkata", "add_days": 26})["ok"]
    assert "invalid arguments" in dt.run({"timezone": "Mars/Base"})["error"]
    w = tool("weather")
    assert "invalid arguments" in w.run({"latitude": 200, "longitude": 0})["error"]

    class Resp:
        def raise_for_status(self): pass
        def json(self): return {"current": {"temperature_2m": 29.1}, "current_units": {"temperature_2m": "°C"}}

    monkeypatch.setattr(requests, "get", lambda *a, **k: Resp())
    assert w.run({"latitude": 12.8, "longitude": 80.0})["result"]["current"]["temperature_2m"] == 29.1

    def boom(*a, **k):
        raise requests.ConnectionError("network down")

    monkeypatch.setattr(requests, "get", boom)
    assert "network down" in w.run({"latitude": 12.8, "longitude": 80.0})["error"]


# ---------------------------------------------------------------- runtime

def final(answer, citations=(), refused=False):
    return {"action": "final", "answer": answer, "citations": list(citations), "refused": refused}


def test_runtime_loads_agent_and_answers_with_citations(hr_agent):
    _, folder = hr_agent
    llm = ScriptedLLM(lambda m: final("You get 12 days of paid sick leave per year.", ["leave_policy.md", "made_up.pdf"]))
    rt = AgentRuntime.from_file(folder / "agent.json", llm)
    assert rt.tools == {}  # HR agent selected no tools, so none are registered
    r = rt.ask("How many days of sick leave do I get?")
    assert r.citations == ["leave_policy.md"] and r.invalid_citations == ["made_up.pdf"]
    assert not r.refused and not r.contract_errors
    assert "leave_policy.md" in llm.calls[0][1]["content"]  # retrieved context reached the model


def test_runtime_retrieval_gate_refuses_without_calling_llm(hr_agent):
    _, folder = hr_agent
    llm = ScriptedLLM(lambda m: pytest.fail("LLM must not be called"))
    r = AgentRuntime.from_file(folder / "agent.json", llm).ask("qwzx vbnm plok")
    assert r.refused and r.gated and llm.calls == []


def test_runtime_flags_contract_violations(hr_agent):
    _, folder = hr_agent
    rt = AgentRuntime.from_file(folder / "agent.json", ScriptedLLM(lambda m: "Sure! 12 days."))
    r = rt.ask("How many days of sick leave do I get?")
    assert "output was not valid contract JSON" in r.contract_errors
    rt = AgentRuntime.from_file(folder / "agent.json", ScriptedLLM(lambda m: final("12 days.")))
    assert "no valid citation for a non-refusal answer" in rt.ask("sick leave days").contract_errors


def test_runtime_tool_loop_uses_only_selected_tools(proc_docs, tmp_path):
    from forgeai.generation.agent_generator import generate_agent
    from forgeai.grounding.guard import check
    from tests.conftest import make_requirements

    req = make_requirements(proc_docs, ["turbocharger cartridge", "approval limits"])
    agent, _ = generate_agent(open("data/demos/procurement/brief.txt").read(), req, check(req, proc_docs), proc_docs, tmp_path)
    (tmp_path / "agent.json").write_text(agent.model_dump_json())
    steps = iter([
        {"action": "tool", "tool": "weather", "arguments": {"latitude": 1, "longitude": 1}},
        {"action": "tool", "tool": "csv_lookup", "arguments": {"file": "parts_catalogue.csv", "query": "MSP-1004"}},
        {"action": "tool", "tool": "calculator", "arguments": {"expression": "2 * 38500"}},
        final("Two TPL65 cartridges cost USD 77000.", ["parts_catalogue.csv", "tool:calculator"]),
    ])
    llm = ScriptedLLM(lambda m: next(steps))
    r = AgentRuntime.from_file(tmp_path / "agent.json", llm).ask("What do 2 turbocharger cartridges MSP-1004 cost?")
    assert [c["tool"] for c in r.tool_calls] == ["weather", "csv_lookup", "calculator"]
    assert "not available" in r.tool_calls[0]["result"]["error"]  # weather was never registered
    assert r.tool_calls[2]["result"]["result"]["value"] == 77000
    assert r.citations == ["parts_catalogue.csv", "tool:calculator"]
    assert "TOOL RESULT (csv_lookup)" in llm.calls[2][-1]["content"]


def test_runtime_rejects_broken_definitions(hr_agent, tmp_path):
    agent, folder = hr_agent
    with pytest.raises(FileNotFoundError):
        load_agent(tmp_path / "nope.json")
    bad = agent.model_dump()
    bad["knowledge_base"]["documents"] = ["../missing.md"]
    (folder / "bad.json").write_text(json.dumps(bad))
    with pytest.raises(FileNotFoundError):
        AgentRuntime.from_file(folder / "bad.json", ScriptedLLM(lambda m: {}))
    bad = agent.model_dump()
    bad["tools"] = [{"name": "shell", "reason": "r", "usage_instructions": "u"}]
    (folder / "bad.json").write_text(json.dumps(bad))
    with pytest.raises(ValueError, match="unknown tools"):
        AgentRuntime.from_file(folder / "bad.json", ScriptedLLM(lambda m: {}))
