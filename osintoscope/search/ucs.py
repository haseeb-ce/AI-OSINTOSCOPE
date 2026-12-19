"""Uniform Cost Search: always expands the cheapest path so far.

Edge cost is -ln(confidence), so the cheapest path is the one with the highest combined
confidence (the product of its edge confidences), within the hop limit.
"""

from __future__ import annotations

from osintoscope.models import Graph, SearchResult
from osintoscope.search._common import Tracer
from osintoscope.search._priority import best_first_core


def ucs(graph: Graph, start: str, goal: str, max_depth: int, min_conf: float) -> SearchResult:
    tracer = Tracer("ucs")
    found = best_first_core(
        graph, start, goal, max_depth, min_conf, tracer, priority=lambda child, edge: child.g
    )
    return tracer.finish(graph, found)
