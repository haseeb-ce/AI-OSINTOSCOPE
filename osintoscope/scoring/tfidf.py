"""TF-IDF with cosine similarity, for comparing bios and other short texts.

Words that appear in many documents count for little; words that are rare in the corpus
count for more, so two bios sharing "kubernetes" look more alike than two sharing "the".
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter

STOP_WORDS = frozenset(
    {
     "a", "an", "and", "are", "as", "at", "be", "but", "by", "for", "from", "has", "have", "i",
     "in", "is", "it", "its", "my", "of", "on", "or", "that", "the", "this", "to", "was", "we",
     "with", "you", "your",
    }
)

_WORD = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    """Lowercase, strip accents, split into words, drop common filler words."""
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return [word for word in _WORD.findall(stripped.casefold()) if word not in STOP_WORDS]


Vector = dict[str, float]


def cosine(first: Vector, second: Vector) -> float:
    """Cosine similarity of two sparse vectors, 0.0 to 1.0 for TF-IDF (all weights >= 0)."""
    if not first or not second:
        return 0.0
    if len(first) > len(second):
        first, second = second, first
    dot = sum(weight * second.get(term, 0.0) for term, weight in first.items())
    norm = math.sqrt(sum(w * w for w in first.values())) * math.sqrt(
        sum(w * w for w in second.values())
    )
    return min(1.0, dot / norm) if norm else 0.0


class TfidfIndex:
    """Learns word rarity from a corpus, then turns any text into a TF-IDF vector."""

    def __init__(self, documents: list[str]) -> None:
        self.documents = list(documents)
        self.count = len(self.documents)
        frequency: Counter[str] = Counter()
        for document in self.documents:
            frequency.update(set(tokenize(document)))
        self._df = frequency
        self._vectors = [self.vector(document) for document in self.documents]

    def idf(self, term: str) -> float:
        """Smoothed inverse document frequency: ln((1 + N) / (1 + df)) + 1."""
        return math.log((1 + self.count) / (1 + self._df.get(term, 0))) + 1.0

    def vector(self, text: str) -> Vector:
        counts = Counter(tokenize(text))
        weights = {term: tf * self.idf(term) for term, tf in counts.items()}
        norm = math.sqrt(sum(w * w for w in weights.values()))
        return {term: w / norm for term, w in weights.items()} if norm else {}

    def similarity(self, text_a: str, text_b: str) -> float:
        return cosine(self.vector(text_a), self.vector(text_b))

    def similarity_of(self, index_a: int, index_b: int) -> float:
        """Similarity of two documents from the corpus, by position."""
        return cosine(self._vectors[index_a], self._vectors[index_b])

    def most_similar(self, text: str, top: int = 3) -> list[tuple[int, float]]:
        """Best-matching corpus documents for a text: [(document_index, score), ...]."""
        query = self.vector(text)
        ranked = [(index, cosine(query, vec)) for index, vec in enumerate(self._vectors)]
        ranked.sort(key=lambda item: (-item[1], item[0]))
        return [item for item in ranked[:top] if item[1] > 0.0]


def text_similarity(text_a: str, text_b: str) -> float:
    """Convenience: TF-IDF cosine similarity using just the two texts as the corpus."""
    return TfidfIndex([text_a, text_b]).similarity_of(0, 1)
