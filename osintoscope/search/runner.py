"""Public entry points: search() runs one algorithm, compare() runs several on the same input."""

from __future__ import annotations

import time

from osintoscope.models import Graph, GraphError, SearchResult
from osintoscope.search.best_first import best_first
from osintoscope.search.bfs import bfs
from osintoscope.search.dfs import dfs
from osintoscope.search.iddfs import iddfs
from osintoscope.search.ucs import ucs

ALGORITHMS = {
    "bfs": bfs,
    "dfs": dfs,
    "iddfs": iddfs,
    "ucs": ucs,
    "best_first": best_first,
}

# Plain-language descriptions for the comparison table and the report.
ALGORITHM_INFO = {
    "bfs": {
        "label": "Breadth-First Search",
        "guarantee": "Fewest hops",
        "idea": "Explores every node one hop away, then two hops, and so on.",
    },
    "dfs": {
        "label": "Depth-First Search",
        "guarantee": "Finds a path, not necessarily the best",
        "idea": "Follows one thread as deep as possible before backing up.",
    },
    "iddfs": {
        "label": "Iterative Deepening DFS",
        "guarantee": "Fewest hops, with low memory",
        "idea": "Repeats depth-limited DFS with a growing limit.",
    },
    "ucs": {
        "label": "Uniform Cost Search",
        "guarantee": "Highest combined confidence",
        "idea": "Always expands the path with the lowest total cost (-ln confidence).",
    },
    "best_first": {
        "label": "Best-First (greedy)",
        "guarantee": "Fast, follows the strongest lead, no guarantee",
        "idea": "Always chases the most promising lead next.",
    },
}


def search(
    graph: Graph,
    start: str,
    goal: str,
    algo: str,
    max_depth: int = 6,
    min_conf: float = 0.0,
) -> SearchResult:
    """Run one search algorithm and return a SearchResult (see HANDOFF.md, section 4)."""
    if algo not in ALGORITHMS:
        raise GraphError(f"unknown algorithm {algo!r}; choose one of {sorted(ALGORITHMS)}")
    if not graph.has_node(start):
        raise GraphError(f"unknown start node {start!r}")
    if not graph.has_node(goal):
        raise GraphError(f"unknown goal node {goal!r}")
    if isinstance(max_depth, bool) or not isinstance(max_depth, int) or max_depth < 0:
        raise GraphError("max_depth must be a whole number, 0 or more")
    if not 0.0 <= min_conf <= 1.0:
        raise GraphError("min_conf must be between 0 and 1")

    began = time.perf_counter()
    result = ALGORITHMS[algo](graph, start, goal, max_depth, min_conf)
    result.time_ms = (time.perf_counter() - began) * 1000.0
    return result


def compare(
    graph: Graph,
    start: str,
    goal: str,
    max_depth: int = 6,
    min_conf: float = 0.0,
    algos: list[str] | None = None,
) -> list[SearchResult]:
    """Run several algorithms on exactly the same input (default: all of them)."""
    return [
        search(graph, start, goal, algo, max_depth, min_conf)
        for algo in (algos or list(ALGORITHMS))
    ]
