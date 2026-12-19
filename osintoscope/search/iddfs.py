"""Iterative Deepening DFS: repeated depth-limited DFS with limit 0, 1, 2, ...

Uses little memory like DFS but, like BFS, finds the path with the fewest hops. The price
is re-exploring shallow nodes on every pass, which shows up in nodes_expanded.
"""

from __future__ import annotations

from osintoscope.models import Graph, SearchResult
from osintoscope.search._common import Tracer
from osintoscope.search.dfs import depth_limited


def iddfs(graph: Graph, start: str, goal: str, max_depth: int, min_conf: float) -> SearchResult:
    tracer = Tracer("iddfs")
    for limit in range(max_depth + 1):
        found, hit_limit = depth_limited(graph, start, goal, limit, min_conf, tracer)
        if found is not None:
            return tracer.finish(graph, found)
        if not hit_limit:
            break  # the whole reachable graph fits inside this limit: deeper passes add nothing
    return tracer.finish(graph, None)
