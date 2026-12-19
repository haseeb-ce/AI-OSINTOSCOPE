"""Noisy-OR: combine several independent pieces of evidence into one confidence.

    C = 1 - (1 - s1) * (1 - s2) * ... * (1 - sn)

Each signal s is the chance that signal alone proves the link. The link is wrong only if
every signal is wrong, so more agreeing evidence raises confidence but never above 1.
Assumes the signals are independent; related clues should be merged before combining.
"""

from __future__ import annotations

from collections.abc import Sequence


def _check(score: float, name: str = "signal") -> float:
    if isinstance(score, bool) or not isinstance(score, (int, float)):
        raise TypeError(f"{name} must be a number")
    if not 0.0 <= score <= 1.0:
        raise ValueError(f"{name} must be between 0 and 1, got {score}")
    return float(score)


def noisy_or(scores: Sequence[float], weights: Sequence[float] | None = None) -> float:
    """Combine signal scores (0 to 1). Optional weights (0 to 1) say how far to trust each."""
    if weights is not None and len(weights) != len(scores):
        raise ValueError("weights and scores must have the same length")
    doubt = 1.0
    for index, score in enumerate(scores):
        value = _check(score)
        if weights is not None:
            value *= _check(weights[index], "weight")
        doubt *= 1.0 - value
    return 1.0 - doubt


def explain(signals: dict[str, float]) -> list[dict[str, float | str]]:
    """Step-by-step breakdown for the evidence panel: how the confidence builds up."""
    doubt = 1.0
    steps: list[dict[str, float | str]] = []
    for name, score in signals.items():
        value = _check(score, name)
        doubt *= 1.0 - value
        steps.append({"signal": name, "score": value, "confidence_so_far": 1.0 - doubt})
    return steps


def edge_confidence(value: float, floor: float = 0.01) -> float:
    """Clamp a combined confidence into the range edges accept, (0, 1]."""
    return min(1.0, max(floor, _check(value, "confidence")))
