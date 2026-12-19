"""Best-First (greedy) search: always follows the most promising lead next.

The default heuristic is "strongest lead first": a newly found node is ranked by the cost of
the single edge that discovered it (low cost = high confidence). That mirrors how an analyst
chases the most convincing clue. It is fast but not guaranteed to give the best path.

A different heuristic can be passed in (for example by the Planner agent):
    heuristic(graph, node_id, via_edge, goal) -> float, lower = explored sooner.
"""

from __future__ import annotations

from collections.abc import Callable

from osintoscope.models import Edge, Graph, SearchResult
from osintoscope.search._common import Tracer
from osintoscope.search._priority import best_first_core

Heuristic = Callable[[Graph, str, Edge, str], float]


def lead_strength(graph: Graph, node_id: str, via_edge: Edge, goal: str) -> float:
    """Default heuristic: the cost (-ln confidence) of the edge that led to this node."""
    return via_edge.cost


def best_first(
    graph: Graph,
    start: str,
    goal: str,
    max_depth: int,
    min_conf: float,
    heuristic: Heuristic | None = None,
) -> SearchResult:
    tracer = Tracer("best_first")
    rank = heuristic or lead_strength
    found = best_first_core(
        graph,
        start,
        goal,
        max_depth,
        min_conf,
        tracer,
        priority=lambda child, edge: rank(graph, child.node, edge, goal),
    )
    return tracer.finish(graph, found)
