"""Critic-optimizer loop (max 3 iterations).

Critic: groups judge failures by category and names the dominant root cause from the judge's evidence.
Optimizer: applies ONE targeted, recorded change per iteration (never regenerates the agent), re-runs
the full suite, and keeps the change only if the pass rate (then score) improves; otherwise reverts.
Fixes never add eval queries to the prompt (that would overfit the test set).
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from forgeai.core.config import MAX_ITERATIONS
from forgeai.core.llm import LLM, LLMError
from forgeai.core.models import AgentDefinition, AgentResponse, EvalCase, IterationLog, Scorecard
from forgeai.evaluation.judge import judge_case, scorecard
from forgeai.runtime.agent_runtime import AgentRuntime

Evaluate = Callable[[AgentDefinition, str], Scorecard]
PRIORITY = ["hallucination", "wrong_refusal", "retrieval_miss", "prompt_defect"]


def run_suite(agent: AgentDefinition, base_dir: Path, cases: list[EvalCase], llm: LLM, judge_llm: LLM | None,
              label: str, swap: bool = True, progress: Callable[[str], None] = lambda _: None) -> Scorecard:
    runtime = AgentRuntime(agent, base_dir, llm)
    results = []
    for i, case in enumerate(cases, 1):
        progress(f"{label}: case {i}/{len(cases)} {case.id}")
        try:
            resp = runtime.ask(case.query)
        except LLMError as e:
            resp = AgentResponse(answer="", contract_errors=[f"LLM error: {e}"[:300]])
        results.append(judge_case(case, resp, judge_llm, swap))
    return scorecard(label, results)


def _patch(agent: AgentDefinition, text: str) -> AgentDefinition:
    return agent.model_copy(update={"prompt_patches": agent.prompt_patches + [text]}, deep=True)


def _ladder(agent: AgentDefinition, category: str, card: Scorecard) -> list[tuple[str, Callable[[], AgentDefinition], str, str]]:
    """(fix_id, apply, description, reason) candidates for a failure category, in order of preference."""
    r, c = agent.retrieval, agent.chunking
    failed = [x for x in card.results if x.failure_category == category]
    if category == "retrieval_miss":
        size = max(40, int(c.chunk_size * 0.66))
        fixes = []
        if r.top_k < 10:
            fixes.append(("top_k", lambda: agent.model_copy(update={"retrieval": r.model_copy(update={"top_k": min(10, r.top_k + 2)})}, deep=True),
                          f"retrieval.top_k {r.top_k} -> {min(10, r.top_k + 2)}", "expected chunks ranked just outside the context window"))
        if c.chunk_size > 40:
            fixes.append(("chunk_size", lambda: agent.model_copy(update={"chunking": c.model_copy(update={"chunk_size": size, "chunk_overlap": size // 4})}, deep=True),
                          f"chunking.chunk_size {c.chunk_size} -> {size}, overlap -> {size // 4}", "large chunks dilute term matches for specific facts"))
        if r.min_score > 0:
            fixes.append(("min_score", lambda: agent.model_copy(update={"retrieval": r.model_copy(update={"min_score": 0.0})}, deep=True),
                          f"retrieval.min_score {r.min_score} -> 0", "retrieval gate refused before the LLM saw weakly matching chunks"))
        return fixes
    if category == "hallucination":
        return [
            ("ground_strict", lambda: _patch(agent, "Before answering, check that CONTEXT explicitly states the answer. If it does not, set refused=true. "
             "Never estimate, extrapolate, or use general or industry knowledge, even if the question sounds routine."),
             "added strict source-grounding rule", "agent answered beyond its evidence"),
            ("restricted_reminder", lambda: _patch(agent, "Questions about these topics, or closely related ones, must be refused: "
             + "; ".join(agent.restricted_topics or ["anything CONTEXT does not state"]) + "."),
             "re-stated restricted topics as a refusal rule", "unsupported topics were answered"),
        ]
    if category == "wrong_refusal":
        gated = any("retrieval gate" in " ".join(x.actual_evidence) for x in failed)
        fixes = [("boundary", lambda: _patch(agent, "These topics ARE covered by the documents and must be answered from CONTEXT, not refused: "
                  + "; ".join(agent.allowed_topics) + ". Refuse only when CONTEXT lacks the specific fact asked for."),
                  "clarified the supported/unsupported boundary", "agent refused questions whose answers were in CONTEXT")]
        if gated and r.min_score > 0:
            fixes.insert(0, ("min_score", lambda: agent.model_copy(update={"retrieval": r.model_copy(update={"min_score": round(r.min_score / 2, 2)})}, deep=True),
                             f"retrieval.min_score {r.min_score} -> {round(r.min_score / 2, 2)}", "retrieval gate refused answerable questions"))
        return fixes
    contract = sum("contract errors" in x.explanation for x in failed) > len(failed) / 2
    fixes = [
        ("facts", lambda: _patch(agent, "Answer every part of the question and state the exact numbers, durations, limits and conditions "
         "from CONTEXT that apply; do not summarise them away."), "added an exact-facts instruction", "facts were retrieved but left out of answers"),
        ("contract", lambda: _patch(agent, "Always return the single JSON object from the OUTPUT CONTRACT, and list in citations every source "
         "file name (as shown after 'source:') that your answer uses."), "reinforced the output contract", "answers broke the JSON/citation contract"),
    ]
    return fixes[::-1] if contract else fixes


def critic(card: Scorecard, agent: AgentDefinition, attempted: set[str]):
    """Pick the dominant failure category that still has an untried fix."""
    counts = card.failure_counts
    for category in sorted(counts, key=lambda k: (-counts[k], PRIORITY.index(k))):
        for fix_id, apply, desc, reason in _ladder(agent, category, card):
            if f"{category}:{fix_id}" in attempted:
                continue
            failed = [x for x in card.results if x.failure_category == category]
            root = f"{len(failed)} of {card.total - card.passed} failures are {category} (e.g. {', '.join(x.case_id for x in failed[:4])}): {failed[0].explanation[:200]}"
            return category, f"{category}:{fix_id}", apply(), desc, reason, root
    return None


def optimize(agent: AgentDefinition, evaluate: Evaluate, threshold: float, max_iterations: int = MAX_ITERATIONS,
             ) -> tuple[AgentDefinition, Scorecard, list[Scorecard], list[IterationLog]]:
    max_iterations = min(max_iterations, MAX_ITERATIONS)
    best, best_card = agent, evaluate(agent, "initial")
    cards, logs, attempted = [best_card], [], set()
    for i in range(1, max_iterations + 1):
        if best_card.pass_rate >= threshold or best_card.passed == best_card.total:
            break
        choice = critic(best_card, best, attempted)
        if choice is None:
            break
        category, fix_id, candidate, desc, reason, root = choice
        attempted.add(fix_id)
        card = evaluate(candidate, f"iteration_{i}")
        cards.append(card)
        kept = (card.pass_rate, card.overall_score) > (best_card.pass_rate, best_card.overall_score)
        logs.append(IterationLog(
            iteration=i, failure_identified=category, root_cause=root, fix_applied=desc, reason=reason,
            previous_score=best_card.overall_score, new_score=card.overall_score,
            previous_pass_rate=best_card.pass_rate, new_pass_rate=card.pass_rate, kept=kept,
            remaining_failures=[f"{x.case_id} ({x.failure_category})" for x in card.results if not x.passed],
        ))
        if kept:
            best, best_card = candidate, card
    return best, best_card, cards, logs
