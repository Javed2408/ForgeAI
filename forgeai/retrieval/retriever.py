"""Dependency-free BM25 retrieval plus the text normalisation shared by the guard and the judge."""
from __future__ import annotations

import math
import re
from collections import Counter

from forgeai.core.models import Chunk

STOPWORDS = set(
    "a an and are as at be by can do does for from has have how i if in is it its me my of on or our per "
    "should so than that the their them then there these they this to under up us was we what when where "
    "which who why will with you your about any all also get into more much many not no only other out "
    "over same some such tell there's would could may might must"
    # generic words that appear in every policy question and say nothing about its topic
    " policy policies company document documents rule rules information detail details"
    # request-type words: they describe what the user wants done, not what the documents cover
    " lookup lookups calculation calculations estimation estimate".split()
)


def normalize(text: str) -> str:
    text = re.sub(r"(?<=\d),(?=\d{3})", "", text.lower())  # 5,000 -> 5000
    return re.sub(r"\s+", " ", text).strip()


def stem(word: str) -> str:
    """Plural folding only: predictable, and enough for policy/catalogue vocabulary."""
    if len(word) <= 3 or word.isdigit():
        return word
    if word.endswith("ies"):
        return word[:-3] + "y"
    if word.endswith(("sses", "xes", "ches", "shes")):
        return word[:-2]
    if word.endswith("s") and not word.endswith(("ss", "us", "is")):
        return word[:-1]
    return word


def tokenize(text: str) -> list[str]:
    return [stem(t) for t in re.findall(r"[a-z0-9]+(?:\.\d+)?", normalize(text)) if t not in STOPWORDS]


def _canon(n: str) -> str:
    return n.rstrip("0").rstrip(".") if "." in n else n  # 420.00 == 420


def numbers(text: str) -> set[str]:
    return {_canon(n) for n in re.findall(r"\d+(?:\.\d+)?", normalize(text))}


class BM25Index:
    def __init__(self, chunks: list[Chunk], k1: float = 1.5, b: float = 0.75):
        self.chunks, self.k1, self.b = chunks, k1, b
        self.docs = [Counter(tokenize(c.source + " " + c.section + " " + c.text)) for c in chunks]
        self.lens = [sum(d.values()) for d in self.docs]
        self.avg = (sum(self.lens) / len(self.lens)) if self.lens else 1.0
        df = Counter(t for d in self.docs for t in d)
        n = len(chunks)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def search(self, query: str, top_k: int, source_filter: list[str] | None = None) -> list[tuple[Chunk, float]]:
        terms = tokenize(query)
        scored = []
        for chunk, tf, length in zip(self.chunks, self.docs, self.lens):
            if source_filter and chunk.source not in source_filter:
                continue
            s = 0.0
            for t in terms:
                if t in tf:
                    f = tf[t]
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * length / self.avg))
            if s > 0:
                scored.append((chunk, s))
        scored.sort(key=lambda x: -x[1])
        return scored[:top_k]


def term_coverage(phrase: str, text: str) -> tuple[float, list[str]]:
    """Share of the phrase's content terms that occur in `text`, and the ones that do not."""
    terms = list(dict.fromkeys(tokenize(phrase)))
    if not terms:
        return 0.0, []
    have = set(tokenize(text))
    missing = [t for t in terms if t not in have]
    return 1 - len(missing) / len(terms), missing


def fact_in_text(fact: str, text: str, query: str = "") -> bool:
    """A key fact is present if it appears verbatim, or if the part of it that answers the query does:
    field labels ("Location:", "on_hand:") are ignored, and so are numbers and words the query already
    contains; every remaining number must appear, and 80% of the remaining words."""
    nf, nt = normalize(fact), normalize(text)
    if nf and nf in nt:
        return True
    core = " ".join(re.sub(r"^[A-Za-z_ ]{1,40}:\s*", "", seg.strip()) for seg in fact.split("|"))
    if not numbers(core) - numbers(query) <= numbers(text):
        return False
    q, have = set(tokenize(query)), set(tokenize(text))
    terms = [t for t in dict.fromkeys(tokenize(core)) if t not in q and not re.fullmatch(r"[\d.]+", t)]
    return not terms or sum(t in have for t in terms) / len(terms) >= 0.8
