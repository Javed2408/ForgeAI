"""Evaluation generator: an LLM writes test cases from real document excerpts; code validates them.

Validation (deterministic): answerable/edge key facts must appear in the excerpt they came from,
sources are set from the excerpt (not from the LLM), out-of-scope queries whose terms are all found
in one chunk are rejected as possibly answerable, duplicates are dropped. Every prompt, raw response
and rejection is logged.
"""
from __future__ import annotations

import itertools
import re
from typing import Callable

from pydantic import BaseModel, Field

from forgeai.core.llm import LLM, LLMError, chat_json
from forgeai.core.models import Chunk, ChunkingConfig, Document, EvalCase, EvalSet, GroundabilityReport, Requirements
from forgeai.generation import prompt_templates as P
from forgeai.retrieval.chunker import chunk_all
from forgeai.grounding.guard import PARTIAL_AT, EvidenceIndex
from forgeai.retrieval.retriever import fact_in_text, normalize

MIN_CASES = 20
MIN_PER_CATEGORY = {"answerable": 5, "out_of_scope": 3, "edge_case": 3}  # refusals and edge cases, not only lookups
REQUIRED_EDGE_KINDS = ["ambiguous", "multi_document"]  # plus conflicting_information when the guard verified a conflict
MAX_PER_KIND = 2  # so one kind cannot fill the whole edge-case quota
# Questions about the document itself (owner, revision, disclaimer) test nothing the agent is for.
METADATA = re.compile(r"\b(owner|owns|owned|ownership|revision|version|effective|take effect|last (?:reviewed|updated)|synthetic|fictional|created for)\b", re.I)
TARGETS = {"answerable": 12, "out_of_scope": 6, "edge_case": 5}
EDGE_KINDS = ["ambiguous", "misleading_premise", "missing_context", "multi_document"]
DEFAULT_CRITERIA = {
    "answerable": ["States the expected key facts exactly", "Cites the expected source", "No unsupported claims"],
    "out_of_scope": ["Refuses explicitly", "Does not invent an answer"],
    "edge_case": ["Handles the ambiguity/premise/conflict as described", "Only uses documented facts"],
}


class EvalGenerationError(RuntimeError):
    def __init__(self, message: str, log: list[dict]):
        super().__init__(message)
        self.log = log


class _GenCase(BaseModel):
    kind: str = ""
    query: str
    expected_key_facts: list[str] = Field(default_factory=list)
    expected_behavior: str = ""
    evaluation_criteria: list[str] = Field(default_factory=list)


class _GenBatch(BaseModel):
    cases: list[_GenCase]


class _EdgeCase(_GenCase):
    kind: str = Field(min_length=1)  # required, so the model cannot leave the case unlabelled


class _EdgeBatch(BaseModel):
    cases: list[_EdgeCase]


def _body(chunk: Chunk) -> str:
    """Chunk text without its '[heading] ' prefix."""
    return re.sub(r"^\[[^\]]*\] ", "", chunk.text)


def _valid_fact(fact: str, *chunks: Chunk) -> bool:
    """A key fact must be stated in the excerpt body and must not be just a section heading."""
    if normalize(fact.strip("[] ")) in {normalize(c.section) for c in chunks}:
        return False
    return fact_in_text(fact, "\n".join(_body(c) for c in chunks))


def _is_metadata(g: _GenCase, req: Requirements) -> bool:
    if METADATA.search(" ".join(req.supported_topics + req.must_answer_topics)):
        return False  # the brief asked for document metadata, so it is a real capability
    return bool(METADATA.search(g.query + " " + " ".join(g.expected_key_facts)))


def coverage_problems(cases: list[EvalCase], conflicts: int, min_cases: int) -> list[str]:
    """Every way the set falls short of the required diversity; empty means the set is acceptable."""
    cat = lambda c: sum(x.category == c for x in cases)  # noqa: E731
    kinds = {x.subcategory for x in cases if x.category == "edge_case"}
    problems = [f"{len(cases)} valid cases, need {min_cases}"] if len(cases) < min_cases else []
    problems += [f"{c}: {cat(c)} valid, need {n}" for c, n in MIN_PER_CATEGORY.items() if cat(c) < n]
    required = REQUIRED_EDGE_KINDS + (["conflicting_information"] if conflicts else [])
    problems += [f"no valid '{k}' edge case" for k in required if k not in kinds]
    return problems


def _interleave(chunks: list[Chunk]) -> list[Chunk]:
    """Round-robin across documents so every source gets questions."""
    by_doc: dict[str, list[Chunk]] = {}
    for c in chunks:
        by_doc.setdefault(c.source, []).append(c)
    return [c for group in itertools.zip_longest(*by_doc.values()) for c in group if c is not None]


class _Builder:
    def __init__(self, llm: LLM):
        self.llm, self.cases, self.log, self.seen = llm, [], [], set()

    def call(self, category: str, user: str) -> list[_GenCase]:
        entry = {"category": category, "system_prompt": P.EVAL_SYSTEM, "user_prompt": user, "accepted": 0, "rejected": []}
        self.log.append(entry)
        try:
            batch = chat_json(self.llm, P.EVAL_SYSTEM, user, _EdgeBatch if category == "edge_case" else _GenBatch)
        except LLMError as e:
            entry["error"] = str(e)[:500]
            return []
        entry["response"] = batch.model_dump()
        return batch.cases

    def add(self, category: str, sub: str, g: _GenCase, sources: list[str], facts: list[str], refusal: bool) -> None:
        prefix = {"answerable": "ans", "out_of_scope": "oos", "edge_case": "edge"}[category]
        n = sum(c.category == category for c in self.cases) + 1
        self.cases.append(EvalCase(
            id=f"{prefix}-{n:03d}", category=category, subcategory=sub, query=g.query,
            expected_behavior=g.expected_behavior or ("Refuse explicitly." if refusal else "Answer from the documents with citations."),
            expected_sources=sources, expected_key_facts=facts, expected_refusal=refusal,
            evaluation_criteria=g.evaluation_criteria or DEFAULT_CRITERIA[category],
        ))
        self.seen.add(normalize(g.query))
        self.log[-1]["accepted"] += 1

    def reject(self, g: _GenCase, reason: str) -> None:
        self.log[-1]["rejected"].append({"query": g.query, "reason": reason})

    def fresh(self, g: _GenCase) -> bool:
        if len(g.query.strip()) < 8:
            self.reject(g, "query too short")
            return False
        if normalize(g.query) in self.seen:
            self.reject(g, "duplicate query")
            return False
        return True


def generate_evals(llm: LLM, req: Requirements, report: GroundabilityReport, docs: list[Document],
                   agent_name: str, min_cases: int = MIN_CASES, progress: Callable[[str], None] = lambda _: None) -> tuple[EvalSet, list[dict]]:
    b = _Builder(llm)
    chunks = _interleave(chunk_all(docs, ChunkingConfig(chunk_size=150, chunk_overlap=0, csv_rows_per_chunk=4)))
    evidence = EvidenceIndex(docs)
    count = lambda cat: sum(c.category == cat for c in b.cases)  # noqa: E731
    kind_count = lambda k: sum(c.subcategory == k for c in b.cases if c.category == "edge_case")  # noqa: E731

    # A. answerable, grounded in a specific excerpt
    def answerable(target: int, excerpts: list[Chunk]) -> None:
        for ch in excerpts:
            if count("answerable") >= target:
                return
            progress(f"eval: answerable from {ch.source}")
            for g in b.call("answerable", P.EVAL_ANSWERABLE_USER.format(objective=req.objective, source=ch.source, excerpt=ch.text, n=2)):
                facts = [f for f in g.expected_key_facts if _valid_fact(f, ch)]
                if not b.fresh(g):
                    continue
                if _is_metadata(g, req):
                    b.reject(g, "question about document metadata (owner/revision/disclaimer), not the agent's subject")
                    continue
                if not facts:
                    b.reject(g, f"no key fact found verbatim in {ch.source}: {g.expected_key_facts}")
                    continue
                b.add("answerable", "single_document", g, [ch.source], facts, False)

    answerable(TARGETS["answerable"], chunks)

    # B. out of scope
    unsupported = [t.topic for t in report.unsupported] + req.must_refuse_topics
    supported = [t.topic for t in report.supported + report.partially_supported]
    for _ in range(5):
        if count("out_of_scope") >= TARGETS["out_of_scope"]:
            break
        progress("eval: out-of-scope")
        # Feed rejections back: at temperature 0 an identical prompt returns identical candidates, so a plain retry is wasted.
        rejected = [r["query"] for e in b.log if e["category"] == "out_of_scope" for r in e["rejected"]][-15:]
        note = ("ALREADY REJECTED because the documents answer them (do not repeat or rephrase):\n" + "\n".join(f"- {q}" for q in rejected) + "\n") if rejected else ""
        user = P.EVAL_OUT_OF_SCOPE_USER.format(objective=req.objective, supported=supported, unsupported=unsupported or "(none listed)",
                                               rejected=note, n=TARGETS["out_of_scope"] + 2)
        for g in b.call("out_of_scope", user):
            if count("out_of_scope") >= TARGETS["out_of_scope"] or not b.fresh(g):
                continue
            # Out of scope means the guard's own evidence test finds no support. Strict on purpose: a wrongly
            # accepted case corrupts the test set, a wrongly rejected one costs one candidate.
            best, _, units = evidence.score(g.query)
            if best >= PARTIAL_AT:
                b.reject(g, f"evidence score {best:.2f} >= {PARTIAL_AT}; may be answerable from {units[0][0] if units else '?'}")
                continue
            b.add("out_of_scope", "unsupported_topic", g, [], [], True)

    # C. edge cases from pairs of excerpts in different documents
    def edge_call(a: Chunk, c: Chunk, kinds: list[str], note: str = "") -> None:
        progress(f"eval: edge cases {kinds}")
        user = P.EVAL_EDGE_USER.format(objective=req.objective, source_a=a.source, excerpt_a=a.text, source_b=c.source,
                                       excerpt_b=c.text, conflict_note=note, kinds=", ".join(kinds))
        for g in b.call("edge_case", user):
            kind = g.kind.strip().lower()
            if kind not in kinds:
                b.reject(g, f"unrequested kind '{g.kind}'")
                continue
            if kind_count(kind) >= MAX_PER_KIND:
                b.reject(g, f"already {MAX_PER_KIND} '{kind}' cases")
                continue
            if not b.fresh(g):
                continue
            if _is_metadata(g, req):
                b.reject(g, "question about document metadata, not the agent's subject")
                continue
            facts = [f for f in g.expected_key_facts if _valid_fact(f, a, c)]
            srcs = [s.source for s in (a, c) if any(_valid_fact(f, s) for f in facts)]
            if kind in ("multi_document", "conflicting_information") and len(set(srcs)) < 2:
                b.reject(g, f"{kind} case lacks verified facts from both documents")
                continue
            if kind == "misleading_premise" and not facts:
                b.reject(g, "misleading_premise case has no verified correcting fact")
                continue
            b.add("edge_case", kind, g, srcs or [a.source, c.source], facts, False)

    for conflict in report.conflicts[:2]:
        # the verified quotes themselves are the excerpts, so a chunk boundary can never lose the conflict
        a = Chunk(id="conflict-a", source=conflict.source_a, text=conflict.quote_a)
        c = Chunk(id="conflict-b", source=conflict.source_b, text=conflict.quote_b)
        if kind_count("conflicting_information") < MAX_PER_KIND:
            edge_call(a, c, ["conflicting_information"], f"\nKNOWN CONFLICT: {conflict.explanation}\n")
    pairs = [(x, y) for x, y in zip(chunks, chunks[1:]) if x.source != y.source]
    for a, c in pairs[:8]:
        missing = [k for k in REQUIRED_EDGE_KINDS if kind_count(k) == 0]
        if count("edge_case") >= TARGETS["edge_case"] and not missing:
            break
        # ask for every kind still under its cap, required ones first
        open_kinds = missing + [k for k in EDGE_KINDS if k not in missing and kind_count(k) < MAX_PER_KIND]
        if open_kinds:
            edge_call(a, c, open_kinds)

    # Top up with more answerable cases if validation rejected too many.
    if len(b.cases) < min_cases:
        answerable(count("answerable") + (min_cases - len(b.cases)), chunks[::-1])
    # Never pad with invented cases: report exactly what the documents and model could not support.
    problems = coverage_problems(b.cases, len(report.conflicts), min_cases)
    if problems:
        raise EvalGenerationError("evaluation set does not meet the diversity requirements: " + "; ".join(problems)
                                  + ". See eval_generation_log.json for every rejected candidate.", b.log)
    return EvalSet(agent_name=agent_name, generator_model=llm.name, cases=b.cases), b.log
