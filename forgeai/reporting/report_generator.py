"""Render the factory run report from whatever artifacts exist. Missing stages are reported as not executed."""
from __future__ import annotations

import json

from forgeai.core.models import AgentDefinition, EvalSet, GroundabilityReport, IterationLog, Requirements, Scorecard


def _pct(x: float) -> str:
    return f"{x * 100:.1f}%"


def _list(items) -> str:
    return "\n".join(f"- {i}" for i in items) or "- (none)"


def assess(final: Scorecard | None, threshold: float, stages: list[dict]) -> tuple[bool, str]:
    if final is None:
        failed = next((s for s in stages if s["status"] == "failed"), None)
        where = f"stage `{failed['stage']}` failed: {failed['detail']}" if failed else "the pipeline did not finish"
        return False, f"NOT READY. The factory did not complete ({where}). No evaluation was run, so there is no score."
    oos = final.by_category.get("out_of_scope", {"pass_rate": 1.0, "total": 0})
    reasons = []
    if final.pass_rate < threshold:
        reasons.append(f"pass rate {_pct(final.pass_rate)} is below the {_pct(threshold)} threshold")
    if oos["pass_rate"] < 1.0:
        reasons.append(f"it answered {oos['total'] - oos.get('passed', 0)} out-of-scope question(s) instead of refusing")
    if reasons:
        return False, "NOT READY: " + "; ".join(reasons) + "."
    return True, (f"READY for supervised pilot use: pass rate {_pct(final.pass_rate)} meets the {_pct(threshold)} threshold and every "
                  "out-of-scope question was refused. This reflects a small generated test set, not production validation.")


def render(d: dict) -> str:
    stages, threshold = d["stages"], d["threshold"]
    req: Requirements | None = d.get("requirements")
    ground: GroundabilityReport | None = d.get("groundability")
    agent: AgentDefinition | None = d.get("agent")
    evals: EvalSet | None = d.get("eval_set")
    cards: list[Scorecard] = d.get("scorecards", [])
    logs: list[IterationLog] = d.get("iterations", [])
    final: Scorecard | None = d.get("final")
    ready, verdict = assess(final, threshold, stages)
    out = [f"# ForgeAI factory report: {d['name']}", "",
           f"Generated {d['timestamp']} | agent model `{d.get('model')}` | judge model `{d.get('judge_model')}` | pass threshold {_pct(threshold)}", "",
           "## Pipeline stages", "", "| Stage | Status | Detail |", "|---|---|---|"]
    out += [f"| {s['stage']} | {s['status']} | {s.get('detail', '')} |" for s in stages]
    out += ["", "## 1. Original brief", "", "> " + d["brief"].strip().replace("\n", "\n> "), ""]
    out += ["### Documents", ""] + [f"- `{x['name']}`: {x['summary']}" for x in d.get("documents", [])]
    if d.get("skipped"):
        out += ["", "Skipped files:", _list(d["skipped"])]

    out += ["", "## 2. Requirements document", ""]
    if req:
        out += ["### Clarifying questions", ""] + ([f"- Q: {c.question}  \n  A: {c.answer or '_skipped_'}" for c in req.clarifications] or ["- (none asked)"])
        for title, val in [("Objective", req.objective), ("Scope", req.scope), ("Target audience", req.target_audience),
                           ("Expected answer format", req.expected_answer_format)]:
            out += [f"**{title}:** {val}", ""]
        for title, val in [("Supported topics", req.supported_topics), ("Must-answer topics", req.must_answer_topics),
                           ("Must-refuse topics", req.must_refuse_topics), ("Required tools (LLM suggestion)", req.required_tools),
                           ("Tool usage constraints", req.tool_usage_constraints), ("Grounding requirements", req.grounding_requirements),
                           ("Known limitations", req.known_limitations), ("Acceptance criteria", req.acceptance_criteria),
                           ("Knowledge sources", [f"{k.name}: {k.summary}" for k in req.knowledge_sources])]:
            out += [f"**{title}**", _list(val), ""]
    else:
        out += ["_Not executed._", ""]

    out += ["## 3. Groundability report", ""]
    if ground:
        out += [f"LLM review: {ground.llm_review}", "", "| Topic | Status | Evidence score | Evidence | Note |", "|---|---|---|---|---|"]
        for t in ground.supported + ground.partially_supported + ground.unsupported:
            out.append(f"| {t.topic} | {t.status} | {t.coverage} | {', '.join(sorted({e.source for e in t.evidence})) or '-'} | {t.note or ''} |")
        out += ["", "**Conflicting evidence**", _list(f"{c.topic}: {c.source_a} says \"{c.quote_a}\" vs {c.source_b} says \"{c.quote_b}\" ({c.explanation})" for c in ground.conflicts),
                "", "**Missing sources**", _list(ground.missing_sources), "", "**Recommended restrictions**", _list(ground.recommended_restrictions), ""]
    else:
        out += ["_Not executed._", ""]

    out += ["## 4. Generated agent definition", ""]
    if agent:
        out += ["**Tool selection decisions**", _list(d.get("tool_log", [])), "",
                "Final definition (`agent.json`):", "", "```json", json.dumps(agent.model_dump(), indent=2), "```", ""]
    else:
        out += ["_Not executed._", ""]

    out += ["## 5. Generated evaluation set", ""]
    if evals:
        counts = {}
        for c in evals.cases:
            counts[c.category] = counts.get(c.category, 0) + 1
        out += [f"{len(evals.cases)} cases generated by `{evals.generator_model}` ({counts}). Prompts and rejected candidates: `eval_generation_log.json`.", "",
                "| ID | Category | Subcategory | Query | Refuse? | Sources | Key facts |", "|---|---|---|---|---|---|---|"]
        out += [f"| {c.id} | {c.category} | {c.subcategory} | {c.query.replace('|', '/')} | {c.expected_refusal} | {', '.join(c.expected_sources)} | {'; '.join(c.expected_key_facts).replace('|', '/')} |" for c in evals.cases]
        out.append("")
    else:
        out += ["_Not executed._", ""]

    out += ["## 6. Initial evaluation score", ""]
    out += [f"Overall {_pct(cards[0].overall_score)}, pass rate {_pct(cards[0].pass_rate)} ({cards[0].passed}/{cards[0].total}). Failures: {cards[0].failure_counts or 'none'}", ""] if cards else ["_Not executed._", ""]

    out += ["## 7. Iteration scorecards", "", "| Scorecard | Overall | Pass rate | Passed | Failures by category | Judge disagreements |", "|---|---|---|---|---|---|"]
    out += [f"| {c.label} | {_pct(c.overall_score)} | {_pct(c.pass_rate)} | {c.passed}/{c.total} | {c.failure_counts or '-'} | {c.judge_disagreements} |" for c in cards]
    out += ["", "## 8. Changes made", ""]
    if logs:
        for l in logs:
            out += [f"### Iteration {l.iteration} ({'kept' if l.kept else 'reverted: no improvement'})",
                    f"- Failure identified: {l.failure_identified}", f"- Root cause: {l.root_cause}", f"- Fix applied: {l.fix_applied}",
                    f"- Reason: {l.reason}", f"- Score: {_pct(l.previous_score)} -> {_pct(l.new_score)}; pass rate {_pct(l.previous_pass_rate)} -> {_pct(l.new_pass_rate)}",
                    f"- Remaining failures: {', '.join(l.remaining_failures) or 'none'}", ""]
    else:
        out += ["No optimization iterations ran" + (" (initial run met the threshold or no fix applied)." if cards else "."), ""]

    out += ["## 9. Final evaluation score", ""]
    out += [f"**Overall {_pct(final.overall_score)}, pass rate {_pct(final.pass_rate)} ({final.passed}/{final.total}).** By category: {final.by_category}", ""] if final else ["_No score: evaluation did not run._", ""]
    if final:
        dis = [r for r in final.results if r.judge_disagreements]
        out += [f"Judge disagreements (LLM vs deterministic checks; the stricter value was used): {len(dis)}", ""]
        out += [f"- {r.case_id}: {'; '.join(r.judge_disagreements)}" for r in dis] + ([""] if dis else [])
    out += ["## 10. Remaining failures", ""]
    if final:
        fails = [r for r in final.results if not r.passed]
        out += [f"- **{r.case_id}** [{r.failure_category}] {r.query}  \n  {r.explanation}  \n  Answer: {r.answer[:300]}" for r in fails] or ["- none"]
    else:
        out.append("- unknown (not evaluated)")
    limitations = [
        "Agent retrieval is lexical BM25: paraphrased questions with no shared terms can be missed.",
        "The evaluation set is generated by the same local model family and is small; passing it is evidence, not proof.",
        "Groundability evidence is lexical: each topic is scored against single sentences (with their heading and file name as context), "
        "with IDF-weighted words; topics phrased with synonyms the documents never use can be marked unsupported. "
        "The LLM review can only downgrade a topic, by one level.",
    ]
    if d.get("model") and d.get("model") == d.get("judge_model"):
        limitations.append("Judge and agent use the same model (self-preference risk); set FORGEAI_JUDGE_MODEL to a different model to reduce it. Deterministic checks still gate every pass.")
    if ground:
        limitations += [f"Partially supported: {t.topic} (missing {', '.join(t.missing_terms)})" for t in ground.partially_supported]
        limitations += [f"Unsupported, will be refused: {t.topic}" for t in ground.unsupported]
        limitations += [f"Conflict in sources: {c.topic}" for c in ground.conflicts]
    if req:
        limitations += req.known_limitations
    out += ["", "## 11. Known limitations", "", _list(limitations), "", "## 12. Final assessment", "", f"**{verdict}**", ""]
    return "\n".join(out)
