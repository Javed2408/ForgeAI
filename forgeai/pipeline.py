"""The factory: brief + documents -> requirements -> groundability -> agent -> evals -> judge -> optimizer -> report.

Each stage's artifact is written as soon as it exists, and a report is written even when a stage fails,
so a run never silently stops or claims results it did not produce.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from pydantic import BaseModel

from forgeai.core.config import Settings
from forgeai.core.llm import LLM, get_llm
from forgeai.evaluation.eval_generator import EvalGenerationError, generate_evals
from forgeai.generation.agent_generator import generate_agent
from forgeai.grounding import guard
from forgeai.intake.document_loader import describe, load_folder
from forgeai.intake.interviewer import Ask, build_requirements, clarifying_questions, interview
from forgeai.optimization.optimizer import optimize, run_suite
from forgeai.reporting.report_generator import render


def _save(path: Path, obj) -> None:
    if isinstance(obj, BaseModel):
        text = obj.model_dump_json(indent=2)
    else:
        text = json.dumps([o.model_dump() if isinstance(o, BaseModel) else o for o in obj] if isinstance(obj, list) else obj, indent=2, default=str)
    path.write_text(text + "\n")


def run_factory(brief: str, docs_dir: Path, out: Path, settings: Settings, ask: Ask | None = None,
                llm: LLM | None = None, judge_llm: LLM | None = None, progress: Callable[[str], None] = print) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    (out / "brief.txt").write_text(brief.strip() + "\n")
    d: dict = {"name": out.name, "brief": brief, "stages": [], "threshold": settings.threshold,
               "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"), "model": settings.model, "judge_model": settings.judge_model}

    def stage(name: str, fn: Callable, detail: Callable[[object], str] = lambda _: ""):
        progress(f"[forgeai] {name} ...")
        try:
            result = fn()
        except Exception as e:
            d["stages"].append({"stage": name, "status": "failed", "detail": str(e).splitlines()[0][:300]})
            (out / "report.md").write_text(render(d))
            raise
        d["stages"].append({"stage": name, "status": "done", "detail": detail(result)})
        return result

    docs, skipped = stage("load_documents", lambda: load_folder(docs_dir), lambda r: f"{len(r[0])} documents, {len(r[1])} skipped")
    d["documents"], d["skipped"] = [describe(x).model_dump() for x in docs], skipped
    _save(out / "documents.json", [{**describe(x).model_dump(), "metadata": x.metadata} for x in docs])

    if llm is None:
        llm = stage("llm_preflight", lambda: get_llm(settings), lambda r: r.name)
    if judge_llm is None:
        judge_llm = llm if settings.judge_model == settings.model else stage("judge_preflight", lambda: get_llm(settings, "judge"), lambda r: r.name)
    d["model"], d["judge_model"] = llm.name, judge_llm.name

    qs = stage("intake_questions", lambda: clarifying_questions(llm, brief, docs), lambda r: f"{len(r.questions)} questions")
    clar = interview(qs.questions, ask)
    _save(out / "clarifying_questions.json", {"missing_information": qs.missing_information, "answers": [c.model_dump() for c in clar]})

    req = stage("requirements", lambda: build_requirements(llm, brief, docs, clar), lambda r: f"{len(r.supported_topics)} supported topics requested")
    d["requirements"] = req
    _save(out / "requirements.json", req)

    ground = stage("groundability", lambda: guard.check(req, docs, llm),
                   lambda r: f"{len(r.supported)} supported, {len(r.partially_supported)} partial, {len(r.unsupported)} unsupported, {len(r.conflicts)} conflicts")
    d["groundability"] = ground
    _save(out / "groundability_report.json", ground)

    agent, tool_log = stage("agent_generation", lambda: generate_agent(brief, req, ground, docs, out), lambda r: f"tools: {[t.name for t in r[0].tools] or 'none'}")
    d["agent"], d["tool_log"] = agent, tool_log
    _save(out / "agent_initial.json", agent)
    _save(out / "agent.json", agent)
    _save(out / "tool_selection.json", tool_log)

    def make_evals():
        try:
            return generate_evals(llm, req, ground, docs, agent.name, progress=progress)
        except EvalGenerationError as e:
            _save(out / "eval_generation_log.json", e.log)
            raise

    eval_set, gen_log = stage("eval_generation", make_evals, lambda r: f"{len(r[0].cases)} valid cases")
    d["eval_set"] = eval_set
    _save(out / "eval_set.json", eval_set)
    _save(out / "eval_generation_log.json", gen_log)

    (out / "scorecards").mkdir(exist_ok=True)

    def evaluate(a, label):
        card = run_suite(a, out, eval_set.cases, llm, judge_llm, label, settings.judge_swap, progress)
        _save(out / "scorecards" / f"{label}.json", card)
        progress(f"[forgeai] {label}: overall {card.overall_score:.3f}, pass rate {card.pass_rate:.3f} ({card.passed}/{card.total})")
        return card

    best, final, cards, logs = stage("evaluate_and_optimize", lambda: optimize(agent, evaluate, settings.threshold, settings.max_iterations),
                                     lambda r: f"{len(r[3])} iterations, final pass rate {r[1].pass_rate}")
    d.update(agent=best, scorecards=cards, iterations=logs, final=final)
    _save(out / "agent.json", best)
    _save(out / "optimization_log.json", logs)
    _save(out / "final_scorecard.json", final)
    (out / "report.md").write_text(render(d))
    return d
