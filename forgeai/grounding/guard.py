"""Groundability guard: check every requested topic against document evidence before an agent is built.

Evidence is topic-specific: a topic is scored against single SENTENCES (with their section heading and file
name as context, since "attendance policy" is described by attendance_policy.txt as a whole), and each
topic word is weighted by IDF, so rare topic words ("attendance", "salary") decide the score and words that
occur everywhere ("employee", "day") barely count. Words scattered over a chunk no longer add up.
The optional LLM review can only DOWNGRADE a topic, by at most one level.
Conflicts come from a deterministic cross-document scan plus the LLM review; either way a conflict is kept
only if both quotes are verbatim in the named documents AND `incompatible()` holds.
"""
from __future__ import annotations

import itertools
import math
import re
from typing import Literal

from pydantic import BaseModel, Field

from forgeai.core.llm import LLM, LLMError, chat_json
from forgeai.core.models import Conflict, Document, Evidence, GroundabilityReport, Requirements, TopicEvidence
from forgeai.generation import prompt_templates as P
from forgeai.retrieval.chunker import sections
from forgeai.retrieval.retriever import normalize, numbers, tokenize

SUPPORTED_AT, PARTIAL_AT = 0.75, 0.34
RANK = {"unsupported": 0, "partial": 1, "supported": 2}
NUMBER_WORDS = {w: str(i) for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())}
CURRENCIES = {"usd", "inr", "eur", "gbp", "rs", "sgd"}
EXCEPTION = re.compile(r"\b(unless|except|otherwise)\b", re.I)


def _is_num(t: str) -> bool:
    return bool(re.fullmatch(r"[\d.]+", t))


def sentences(d: Document) -> list[tuple[str, str]]:
    """(heading, sentence) units. CSV rows are units with the column list as heading."""
    if d.doc_type == "csv":
        cols = ", ".join(d.metadata["columns"])
        return [(cols, " | ".join(f"{k}: {v}" for k, v in r.items())) for r in d.rows]
    # split per section so headings never glue onto a sentence; join wrapped lines within a section
    return [(h, s.strip()) for h, body in sections(d) for s in re.split(r"(?<=[.!?])\s+", " ".join(body.split())) if s.strip()]


class EvidenceIndex:
    """IDF-weighted topic coverage over sentence units (shared by the guard and the eval generator)."""

    def __init__(self, docs: list[Document]):
        self.units = [(d.name, h, s) for d in docs for h, s in sentences(d)]
        self.tokens = [(set(tokenize(f"{src.replace('_', ' ')} {h}")), set(tokenize(s))) for src, h, s in self.units]
        df: dict[str, int] = {}
        for ctx, body in self.tokens:
            for t in ctx | body:
                df[t] = df.get(t, 0) + 1
        n = len(self.units)
        self.idf = {t: math.log(1 + n / f) for t, f in df.items()}
        self.max_idf = math.log(1 + n)  # a word in no document weighs the most

    def score(self, phrase: str) -> tuple[float, list[str], list[tuple[str, str, str]]]:
        """(coverage, missing terms of the best unit, up to 3 best units).
        Ties prefer units matching in both context and sentence (the topic's own document and section)."""
        terms = [t for t in dict.fromkeys(tokenize(phrase)) if not _is_num(t)]
        if not terms or not self.units:
            return 0.0, terms, []
        w = {t: self.idf.get(t, self.max_idf) for t in terms}
        total = sum(w.values())
        ranked = []
        for unit, (ctx, body) in zip(self.units, self.tokens):
            cov = sum(w[t] for t in terms if t in ctx or t in body) / total
            depth = sum(w[t] for t in terms if t in body) + sum(w[t] for t in terms if t in ctx)
            ranked.append((cov, depth, unit, [t for t in terms if t not in ctx and t not in body]))
        ranked.sort(key=lambda r: (-r[0], -r[1]))
        best = ranked[0]
        return best[0], best[3], [r[2] for r in ranked[:3] if r[0] > 0]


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


def assess_topic(ev: EvidenceIndex, topic: str) -> TopicEvidence:
    best, missing, units = ev.score(topic)
    status = "supported" if best >= SUPPORTED_AT else "partial" if best >= PARTIAL_AT else "unsupported"
    evidence = [Evidence(source=src, text=(f"[{h}] " if h else "") + s[:400]) for src, h, s in units] if status != "unsupported" else []
    return TopicEvidence(topic=topic, status=status, coverage=round(best, 2), evidence=evidence, missing_terms=missing)


def quantities(sentence: str) -> list[tuple[str, frozenset[str]]]:
    """(value, unit words) per number: 'USD 5,000' -> ('5000', {usd}); '12 days of paid sick leave' -> ('12', {day, paid, sick})."""
    words = re.sub(r"\b(" + "|".join(NUMBER_WORDS) + r")\b", lambda m: NUMBER_WORDS[m.group(1).lower()], sentence, flags=re.I)
    toks = tokenize(words)
    out = []
    for i, t in enumerate(toks):
        if _is_num(t):
            unit = {toks[i - 1]} if i and toks[i - 1] in CURRENCIES else {x for x in toks[i + 1 : i + 4] if not _is_num(x)}
            out.append((numbers(t).pop(), frozenset(unit)))
    return out


def incompatible(qa: str, qb: str) -> bool:
    """True only if both quotes state the SAME field with DIFFERENT values:
    - same subject: Jaccard >= 0.5 over non-number words ("8 days casual leave" vs "10 days sick leave" fails);
    - a quantity with the same unit differs ("3 working days" vs "60 days" alone is not enough without the subject);
    - multi-quantity rules must also agree on one anchor quantity, otherwise they are different tiers
      ("2 quotes above USD 1,000" vs "3 quotes above USD 5,000" are different rules; "3 above 10,000" vs "3 above 5,000" conflict);
    - a default with a stated exception ("60 days unless the directory states otherwise") contradicts nothing."""
    if EXCEPTION.search(qa) or EXCEPTION.search(qb):
        return False
    ta = {t for t in tokenize(qa) if not _is_num(t)}
    tb = {t for t in tokenize(qb) if not _is_num(t)}
    if not ta or not tb or len(ta & tb) / len(ta | tb) < 0.5:
        return False
    qa_q, qb_q = quantities(qa), quantities(qb)
    pairs = []
    for va, ua in qa_q:  # compare each quantity only with its closest-unit counterpart; ties favour agreement
        cands = [(len(ua & ub) / len(ua | ub), va == vb, vb) for vb, ub in qb_q if ua & ub]
        if cands:
            pairs.append((va, max(cands)[2]))
    if not any(va != vb for va, vb in pairs):
        return False
    if len(qa_q) > 1 and len(qb_q) > 1:
        return any(va == vb for va, vb in pairs)
    return True


def _verified(conflict: _RawConflict, texts: dict[str, str]) -> bool:
    def found(src: str, quote: str) -> bool:
        return bool(quote.strip()) and normalize(quote) in normalize(texts.get(src, ""))

    return (conflict.source_a != conflict.source_b and found(conflict.source_a, conflict.quote_a)
            and found(conflict.source_b, conflict.quote_b) and incompatible(conflict.quote_a, conflict.quote_b))


def numeric_conflicts(docs: list[Document]) -> list[Conflict]:
    """Sentences in different prose documents that state the same field with incompatible values."""
    sents = [(d.name, s) for d in docs if d.doc_type != "csv" for _, s in sentences(d) if numbers(s) and len(s.split()) >= 4]
    out = []
    for (a, sa), (b, sb) in itertools.combinations(sents, 2):
        if a != b and incompatible(sa, sb):
            shared = sorted(set(tokenize(sa)) & set(tokenize(sb)) - numbers(sa) - numbers(sb))
            out.append(Conflict(topic=" ".join(shared), source_a=a, quote_a=sa, source_b=b, quote_b=sb,
                                explanation=f"same fact, different values: {sorted(numbers(sa))} vs {sorted(numbers(sb))}"))
    return out


def check(requirements: Requirements, docs: list[Document], llm: LLM | None = None) -> GroundabilityReport:
    ev = EvidenceIndex(docs)
    texts = {d.name: d.text for d in docs}
    topics = list(dict.fromkeys(t.strip() for t in requirements.supported_topics + requirements.must_answer_topics if t.strip()))
    results = [assess_topic(ev, t) for t in topics]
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
