"""Groundability guard: check every requested topic against document evidence before an agent is built.

Deterministic first: a topic is supported only if one retrieved chunk contains most of its terms.
The optional LLM review can only DOWNGRADE a topic, by at most one level (a small model must not erase a
well-evidenced topic). Conflicts come from a deterministic cross-document scan plus the LLM review; either
way a conflict is kept only if both quotes are verbatim in the named documents AND state the same fact
with different numbers, so neither source can invent or misread a contradiction.
"""
from __future__ import annotations

import itertools
import re

from typing import Literal

from pydantic import BaseModel, Field

from forgeai.core.llm import LLM, LLMError, chat_json
from forgeai.core.models import ChunkingConfig, Conflict, Document, Evidence, GroundabilityReport, Requirements, TopicEvidence
from forgeai.generation import prompt_templates as P
from forgeai.retrieval.chunker import chunk_all, sections
from forgeai.retrieval.retriever import BM25Index, normalize, numbers, term_coverage, tokenize

SUPPORTED_AT, PARTIAL_AT = 0.75, 0.34
RANK = {"unsupported": 0, "partial": 1, "supported": 2}


class _RawConflict(BaseModel):
    source_a: str
    quote_a: str
    source_b: str
    quote_b: str
    explanation: str = ""


class _Review(BaseModel):
    support: Literal["supported", "partial", "unsupported"]
    reason: str = ""
    conflicts: list[_RawConflict] = Field(default_factory=list)


def assess_topic(index: BM25Index, topic: str) -> TopicEvidence:
    hits = index.search(topic, top_k=5)
    best, missing = 0.0, term_coverage(topic, "")[1]
    for chunk, _ in hits:
        cov, miss = term_coverage(topic, chunk.source + " " + chunk.section + " " + chunk.text)
        if cov > best:
            best, missing = cov, miss
    status = "supported" if best >= SUPPORTED_AT else "partial" if best >= PARTIAL_AT else "unsupported"
    evidence = [Evidence(source=c.source, text=c.text[:500]) for c, _ in hits[:3]] if status != "unsupported" else []
    return TopicEvidence(topic=topic, status=status, coverage=round(best, 2), evidence=evidence, missing_terms=missing)


def same_fact_different_value(qa: str, qb: str) -> bool:
    """Most words shared (the same fact) but different numbers (different values)."""
    ta = {t for t in tokenize(qa) if not re.fullmatch(r"[\d.]+", t)}
    tb = {t for t in tokenize(qb) if not re.fullmatch(r"[\d.]+", t)}
    na, nb = numbers(qa), numbers(qb)
    return bool(ta and tb and na and nb) and len(ta & tb) / len(ta | tb) >= 0.5 and na != nb


def _verified(conflict: _RawConflict, texts: dict[str, str]) -> bool:
    def found(src: str, quote: str) -> bool:
        return bool(quote.strip()) and normalize(quote) in normalize(texts.get(src, ""))

    return (conflict.source_a != conflict.source_b and found(conflict.source_a, conflict.quote_a)
            and found(conflict.source_b, conflict.quote_b) and same_fact_different_value(conflict.quote_a, conflict.quote_b))


def numeric_conflicts(docs: list[Document]) -> list[Conflict]:
    """Sentences in different prose documents that state the same fact with different numbers."""
    def sentences(d: Document) -> list[str]:
        # split per section so headings never glue onto a sentence; join wrapped lines within a section
        return [s.strip() for _, body in sections(d) for s in re.split(r"(?<=[.!?])\s+", " ".join(body.split()))]

    sents = [(d.name, s) for d in docs if d.doc_type != "csv" for s in sentences(d) if numbers(s) and len(s.split()) >= 4]
    out = []
    for (a, sa), (b, sb) in itertools.combinations(sents, 2):
        if a != b and same_fact_different_value(sa, sb):
            shared = sorted(set(tokenize(sa)) & set(tokenize(sb)) - numbers(sa) - numbers(sb))
            out.append(Conflict(topic=" ".join(shared), source_a=a, quote_a=sa, source_b=b, quote_b=sb,
                                explanation=f"same fact, different values: {sorted(numbers(sa))} vs {sorted(numbers(sb))}"))
    return out


def check(requirements: Requirements, docs: list[Document], llm: LLM | None = None) -> GroundabilityReport:
    index = BM25Index(chunk_all(docs, ChunkingConfig()))
    texts = {d.name: d.text for d in docs}
    topics = list(dict.fromkeys(t.strip() for t in requirements.supported_topics + requirements.must_answer_topics if t.strip()))
    results = [assess_topic(index, t) for t in topics]
    conflicts = numeric_conflicts(docs)
    review = "skipped: no LLM configured" if llm is None else "executed"
    if llm is not None:
        for r in results:
            if r.status == "unsupported":
                continue
            excerpts = "\n\n".join(f"[{e.source}] {e.text}" for e in r.evidence)
            try:
                rv = chat_json(llm, P.GROUND_REVIEW_SYSTEM, P.GROUND_REVIEW_USER.format(topic=r.topic, excerpts=excerpts), _Review)
            except LLMError as e:
                r.note = f"LLM review failed, kept deterministic status: {e}"[:300]
                continue
            if RANK[rv.support] < RANK[r.status]:  # downgrade only, one level at most
                new = max(rv.support, {"supported": "partial", "partial": "unsupported"}[r.status], key=RANK.get)
                r.note = f"downgraded from {r.status} to {new} by LLM review: {rv.reason}"[:300]
                r.status = new
            for c in rv.conflicts:
                qa, qb = normalize(c.quote_a), normalize(c.quote_b)
                dup = any((qa in normalize(x.quote_a) and qb in normalize(x.quote_b)) or (qa in normalize(x.quote_b) and qb in normalize(x.quote_a))
                          for x in conflicts)
                if _verified(c, texts) and not dup:
                    conflicts.append(Conflict(topic=r.topic, **c.model_dump()))
    by = {s: [r for r in results if r.status == s] for s in RANK}
    restrictions = [f"Refuse questions about '{r.topic}': no supplied document covers it." for r in by["unsupported"]]
    restrictions += [
        f"For '{r.topic}', answer only with documented facts and say that details on {', '.join(r.missing_terms) or 'the rest'} are not covered."
        for r in by["partial"]
    ]
    restrictions += [
        f"For '{c.topic}', report both values ({c.source_a}: \"{c.quote_a}\"; {c.source_b}: \"{c.quote_b}\") and advise confirming with the document owner."
        for c in conflicts
    ]
    restrictions += [f"Refuse: {t} (out of scope per requirements)." for t in requirements.must_refuse_topics]
    return GroundabilityReport(
        supported=by["supported"],
        partially_supported=by["partial"],
        unsupported=by["unsupported"],
        conflicts=conflicts,
        missing_sources=[f"No document covers '{r.topic}'." for r in by["unsupported"]],
        recommended_restrictions=restrictions,
        llm_review=review,
    )
