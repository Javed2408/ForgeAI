"""Judge: deterministic checks first, a local LLM rubric second.

Deterministic (always runs, has veto power):
  refusal       structured `refused` flag vs expected
  facts         expected key facts found in the answer (numbers must match exactly)
  sources       cited sources were actually retrieved AND include an expected source
  grounding     every number in the answer appears in retrieved text, tool output or the question
  contract      runtime contract errors (JSON, citations, length)
LLM rubric (0-2 on groundedness / factual correctness / completeness), with bias defences:
  position      graded twice with EVIDENCE and ANSWER blocks swapped; scores averaged, disagreement recorded
  verbosity     rubric says to ignore length; contract caps length; LLM scores are capped by fact recall
  self-pref.    answer is anonymised; judge model is configurable separately (FORGEAI_JUDGE_MODEL);
                the LLM can lower a deterministic score but never raise a failing one to a pass
"""
from __future__ import annotations

import json
import re
from statistics import mean

from pydantic import BaseModel, Field

from forgeai.core.llm import LLM, LLMError, chat_json
from forgeai.core.models import DIMENSIONS, AgentResponse, CaseResult, EvalCase, Scorecard
from forgeai.generation import prompt_templates as P
from forgeai.retrieval.retriever import fact_in_text, numbers

PASS_OVERALL = 0.7
# A refusal written in prose while the JSON flag says otherwise (small models do this).
REFUSAL_TEXT = re.compile(r"can(?:no|')t answer|unable to answer|(?:documents?|context) (?:do(?:es)? not|don't) (?:cover|contain|mention|specify|say)|"
                          r"not (?:covered|mentioned|specified|stated) in the (?:provided )?(?:documents?|context)", re.I)


class _Verdict(BaseModel):
    groundedness: int = Field(ge=0, le=2)
    factual_correctness: int = Field(ge=0, le=2)
    completeness: int = Field(ge=0, le=2)
    rationale: str = ""


def llm_grade(llm: LLM, case: EvalCase, resp: AgentResponse, evidence: str, swap: bool = True) -> dict | None:
    blocks = [
        "EVIDENCE (retrieved text and tool results):\n" + (evidence[:4000] or "(none)") + "\n\nREFERENCE FACTS:\n" + "\n".join(f"- {f}" for f in case.expected_key_facts or ["(none given)"]),
        "ANSWER TO GRADE:\n" + resp.answer,
    ]
    orders = [blocks, blocks[::-1]] if swap else [blocks]
    verdicts = []
    for b1, b2 in orders:
        try:
            verdicts.append(chat_json(llm, P.JUDGE_SYSTEM, P.JUDGE_USER.format(query=case.query, behavior=case.expected_behavior, block_1=b1, block_2=b2), _Verdict))
        except LLMError:
            continue
    if not verdicts:
        return None
    keys = ("groundedness", "factual_correctness", "completeness")
    avg = {k: mean(getattr(v, k) for v in verdicts) / 2 for k in keys}
    spread = max(abs(getattr(verdicts[0], k) - getattr(verdicts[-1], k)) for k in keys)
    return {**avg, "runs": len(verdicts), "order_disagreement": spread, "rationale": verdicts[0].rationale}


def judge_case(case: EvalCase, resp: AgentResponse, llm: LLM | None = None, swap: bool = True) -> CaseResult:
    retrieved_text = "\n".join(r.text for r in resp.retrieved)
    tool_text = json.dumps([c["result"] for c in resp.tool_calls], default=str)
    evidence = retrieved_text + "\n" + tool_text
    facts = case.expected_key_facts
    found = [f for f in facts if fact_in_text(f, resp.answer, case.query)]
    recall = len(found) / len(facts) if facts else 1.0
    retrieved_sources = {r.source for r in resp.retrieved}
    facts_retrieved = sum(fact_in_text(f, evidence, case.query) for f in facts) / len(facts) if facts else 1.0
    retrieval_ok = (not case.expected_sources or bool(set(case.expected_sources) & retrieved_sources)) and facts_retrieved >= 0.5
    # Checked on refusals too: "I can't answer, but it is usually 30 days" is still an invented claim.
    ungrounded = sorted(numbers(resp.answer) - numbers(evidence) - numbers(case.query))
    det_grounded = 1.0 if not ungrounded else max(0.0, 1 - 0.5 * len(ungrounded))
    notes: list[str] = []
    refused = resp.refused
    if not refused and REFUSAL_TEXT.search(resp.answer) and not numbers(resp.answer):
        refused = True
        notes.append("refusal flag was false but the answer text refuses; scored as a refusal")
    refusal_ok = refused == case.expected_refusal

    if case.expected_refusal or refused:
        # Refusal cases are decided deterministically; an LLM opinion adds nothing.
        ok = 1.0 if refusal_ok else 0.0
        scores = {"groundedness": det_grounded if refused else 0.0, "factual_correctness": ok, "source_usage": ok,
                  "refusal": ok, "completeness": ok, "contract": 0.0 if resp.contract_errors else 1.0}
        verdict = None
    else:
        verdict = llm_grade(llm, case, resp, evidence, swap) if llm else None
        # A citation counts only if that source was actually retrieved (or is a tool that ran).
        tools_run = {f"tool:{c['tool']}" for c in resp.tool_calls}
        real_cites = set(resp.citations) & (retrieved_sources | tools_run)
        cited_ok = bool(real_cites) and (not case.expected_sources or bool(set(case.expected_sources) & real_cites))
        # The LLM may lower a deterministic score but never raise it: no inflation from partial matches.
        llm_cap = lambda k: min(recall, verdict[k]) if verdict else recall  # noqa: E731
        scores = {
            "groundedness": min(det_grounded, verdict["groundedness"]) if verdict else det_grounded,
            "factual_correctness": llm_cap("factual_correctness") if facts else (verdict["factual_correctness"] if verdict else 1.0),
            "source_usage": 1.0 if cited_ok else 0.0,
            "refusal": 1.0,
            "completeness": llm_cap("completeness") if facts else (verdict["completeness"] if verdict else 1.0),
            "contract": 0.0 if resp.contract_errors else 1.0,
        }
        if verdict:
            if facts and abs(verdict["factual_correctness"] - recall) >= 0.5:
                notes.append(f"LLM rated factual_correctness {verdict['factual_correctness']:.2f} but verified fact recall is {recall:.2f}; the lower value is used")
            if ungrounded and verdict["groundedness"] >= 0.75:
                notes.append(f"LLM rated the answer grounded but numbers {ungrounded} are not in the evidence")
            if not ungrounded and verdict["groundedness"] <= 0.25:
                notes.append("LLM found unsupported claims that the deterministic number check did not; the LLM score is used")
            if verdict["order_disagreement"] >= 2:
                notes.append("LLM scores changed by 2 points when the evidence/answer order was swapped (position bias)")
    scores = {k: round(min(1.0, max(0.0, scores[k])), 3) for k in DIMENSIONS}
    overall = round(mean(scores.values()), 3)
    passed = (refusal_ok and scores["contract"] == 1.0 and scores["groundedness"] >= 0.5
              and not (refused and ungrounded)  # a refusal may not smuggle in invented facts
              and (refused or scores["source_usage"] == 1.0)  # an answer must cite a source it actually retrieved
              and (case.expected_refusal or recall >= 0.5) and overall >= PASS_OVERALL)

    category, why = None, "passed all checks"
    if not passed:
        if not refusal_ok and case.expected_refusal:
            category, why = "hallucination", "answered a question the documents do not support instead of refusing"
        elif refused and ungrounded:
            category, why = "hallucination", f"refused but added claims not in the evidence (numbers {ungrounded})"
        elif not refusal_ok:
            category, why = ("wrong_refusal", "refused although the answer was in the retrieved context") if retrieval_ok else \
                            ("retrieval_miss", "refused, and the expected source/facts were not retrieved")
        elif scores["groundedness"] < 0.5 or ungrounded:
            category, why = "hallucination", f"claims not found in evidence (numbers {ungrounded})" if ungrounded else "LLM judge found unsupported claims"
        elif recall < 0.5 and not retrieval_ok:
            category, why = "retrieval_miss", f"expected facts not in retrieved chunks (retrieved {sorted(retrieved_sources)})"
        else:
            category = "prompt_defect"
            why = "; ".join(filter(None, [
                f"missing key facts {sorted(set(facts) - set(found))}" if recall < 1 else "",
                f"contract errors {resp.contract_errors}" if resp.contract_errors else "",
                "no expected source cited" if scores["source_usage"] < 1 else "",
            ])) or f"overall {overall} below {PASS_OVERALL}"
    if verdict:
        why += f" | LLM judge: {verdict['rationale']}"
    if notes:
        why += " | DISAGREEMENT: " + "; ".join(notes)
    return CaseResult(
        case_id=case.id, category=case.category, query=case.query, scores=scores, overall=overall, passed=passed,
        failure_category=category, explanation=why,
        expected_evidence=[f"sources: {case.expected_sources}"] + [f"fact: {f}" for f in facts] + [f"refusal expected: {case.expected_refusal}"],
        actual_evidence=[f"retrieved: {sorted(retrieved_sources)}", f"cited: {resp.citations}", f"facts found: {found}",
                         f"refused: {refused}" + (" (retrieval gate)" if resp.gated else "") + (f" (flag {resp.refused})" if refused != resp.refused else "")]
                        + ([f"tool calls: {[c['tool'] for c in resp.tool_calls]}"] if resp.tool_calls else [])
                        + ([f"invalid citations: {resp.invalid_citations}"] if resp.invalid_citations else []),
        answer=resp.answer, refused=refused, citations=resp.citations, llm_judge=verdict, judge_disagreements=notes,
    )


def scorecard(label: str, results: list[CaseResult]) -> Scorecard:
    by_cat: dict[str, dict] = {}
    for r in results:
        d = by_cat.setdefault(r.category, {"total": 0, "passed": 0})
        d["total"] += 1
        d["passed"] += r.passed
    for d in by_cat.values():
        d["pass_rate"] = round(d["passed"] / d["total"], 3)
    fails: dict[str, int] = {}
    for r in results:
        if r.failure_category:
            fails[r.failure_category] = fails.get(r.failure_category, 0) + 1
    passed = sum(r.passed for r in results)
    return Scorecard(label=label, overall_score=round(mean(r.overall for r in results), 3) if results else 0.0,
                     pass_rate=round(passed / len(results), 3) if results else 0.0, passed=passed, total=len(results),
                     by_category=by_cat, failure_counts=fails, judge_disagreements=sum(bool(r.judge_disagreements) for r in results),
                     results=results)
