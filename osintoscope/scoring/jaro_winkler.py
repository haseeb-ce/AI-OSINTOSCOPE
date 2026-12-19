"""Jaro-Winkler string similarity, tuned for usernames and names.

Result is between 0.0 (nothing in common) and 1.0 (identical). It rewards strings that
share characters in roughly the same order and gives a bonus for a shared prefix, which
suits handles such as "dark_fox_99" and "darkfox99".
"""

from __future__ import annotations

import unicodedata


def jaro(first: str, second: str) -> float:
    if first == second:
        return 1.0
    len1, len2 = len(first), len(second)
    if len1 == 0 or len2 == 0:
        return 0.0
    window = max(max(len1, len2) // 2 - 1, 0)
    matched1 = [False] * len1
    matched2 = [False] * len2
    matches = 0
    for i, char in enumerate(first):
        low = max(0, i - window)
        high = min(len2, i + window + 1)
        for j in range(low, high):
            if not matched2[j] and second[j] == char:
                matched1[i] = matched2[j] = True
                matches += 1
                break
    if matches == 0:
        return 0.0
    # count characters that matched but appear in a different order (half of them = transpositions)
    transpositions = 0
    k = 0
    for i in range(len1):
        if matched1[i]:
            while not matched2[k]:
                k += 1
            if first[i] != second[k]:
                transpositions += 1
            k += 1
    transpositions //= 2
    return (matches / len1 + matches / len2 + (matches - transpositions) / matches) / 3.0


def jaro_winkler(
    first: str,
    second: str,
    prefix_weight: float = 0.1,
    max_prefix: int = 4,
    boost_threshold: float = 0.7,
) -> float:
    """Jaro similarity plus a bonus for a common prefix (up to max_prefix characters)."""
    if not 0.0 <= prefix_weight <= 0.25:
        raise ValueError("prefix_weight must be between 0 and 0.25")
    base = jaro(first, second)
    if base < boost_threshold:
        return base
    prefix = 0
    for a, b in zip(first, second, strict=False):
        if a != b or prefix == max_prefix:
            break
        prefix += 1
    return base + prefix * prefix_weight * (1.0 - base)


def normalize_handle(value: str) -> str:
    """Lowercase, strip accents, keep only letters and digits: 'Dark_Fox-99' -> 'darkfox99'."""
    decomposed = unicodedata.normalize("NFKD", value)
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return "".join(ch for ch in stripped.casefold() if ch.isalnum())


def handle_similarity(first: str, second: str) -> float:
    """Jaro-Winkler on normalised handles, so punctuation and case do not matter."""
    return jaro_winkler(normalize_handle(first), normalize_handle(second))
