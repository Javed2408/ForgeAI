"""Groundability guard: check every requested topic against document evidence before an agent is built.

Deterministic first: a topic is supported only if one retrieved chunk contains most of its terms.
The optional LLM review can only DOWNGRADE a topic and report conflicts; a conflict is kept only if
both quotes are found verbatim in the named documents, so the LLM cannot invent evidence.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from forgeai.core.llm import LLM, LLMError, chat_json
from forgeai.core.models import ChunkingConfig, Conflict, Document, Evidence, GroundabilityReport, Requirements, TopicEvidence
from forgeai.generation import prompt_templates as P
from forgeai.retrieval.chunker import chunk_all
from forgeai.retrieval.retriever import BM25Index, normalize, term_coverage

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
        cov, miss = term_coverage(topic, chunk.section + " " + chunk.text)
        if cov > best:
            best, missing = cov, miss
    status = "supported" if best >= SUPPORTED_AT else "partial" if best >= PARTIAL_AT else "unsupported"
    evidence = [Evidence(source=c.source, text=c.text[:500]) for c, _ in hits[:3]] if status != "unsupported" else []
    return TopicEvidence(topic=topic, status=status, coverage=round(best, 2), evidence=evidence, missing_terms=missing)


def _verified(conflict: _RawConflict, texts: dict[str, str]) -> bool:
    def found(src: str, quote: str) -> bool:
        return bool(quote.strip()) and normalize(quote) in normalize(texts.get(src, ""))

    return conflict.source_a != conflict.source_b and found(conflict.source_a, conflict.quote_a) and found(conflict.source_b, conflict.quote_b)


def check(requirements: Requirements, docs: list[Document], llm: LLM | None = None) -> GroundabilityReport:
    index = BM25Index(chunk_all(docs, ChunkingConfig()))
    texts = {d.name: d.text for d in docs}
    topics = list(dict.fromkeys(t.strip() for t in requirements.supported_topics + requirements.must_answer_topics if t.strip()))
    results = [assess_topic(index, t) for t in topics]
    conflicts: list[Conflict] = []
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
            if RANK[rv.support] < RANK[r.status]:  # downgrade only
                r.note = f"downgraded from {r.status} by LLM review: {rv.reason}"[:300]
                r.status = rv.support
            for c in rv.conflicts:
                if _verified(c, texts):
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
