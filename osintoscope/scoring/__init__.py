"""Hand-written scoring formulas: names, text, images and evidence combination."""

from osintoscope.scoring.jaro_winkler import (
    handle_similarity,
    jaro,
    jaro_winkler,
    normalize_handle,
)
from osintoscope.scoring.noisy_or import edge_confidence, explain, noisy_or
from osintoscope.scoring.phash import dhash, hamming, hash_similarity
from osintoscope.scoring.tfidf import TfidfIndex, cosine, text_similarity, tokenize

__all__ = [
    "TfidfIndex",
    "cosine",
    "dhash",
    "edge_confidence",
    "explain",
    "hamming",
    "handle_similarity",
    "hash_similarity",
    "jaro",
    "jaro_winkler",
    "noisy_or",
    "normalize_handle",
    "text_similarity",
    "tokenize",
]
