"""Depth-First Search: follows one thread as deep as it goes before backing up.

Finds *a* path, not necessarily the shortest or the most confident one.
"""

from __future__ import annotations

from osintoscope.models import Graph, SearchResult
from osintoscope.search._common import Entry, Tracer


def depth_limited(
    graph: Graph, start: str, goal: str, limit: int, min_conf: float, tracer: Tracer
) -> tuple[Entry | None, bool]:
    """One depth-limited DFS pass. Returns (goal_entry or None, hit_the_limit).

    A node is expanded again only if it is reached with fewer hops than before. That
    keeps the search finite on graphs with cycles and still finds every goal that is
    reachable within the limit.
    """
    stack: list[Entry] = [Entry(start, 0, 0.0, None, None)]
    tracer.frontier(len(stack))
    best_depth: dict[str, int] = {}
    hit_limit = False

    while stack:
        entry = stack.pop()
        known = best_depth.get(entry.node)
        if known is not None and known <= entry.depth:
            tracer.prune(entry)  # cycle or a longer route to a node we already explored
            continue
        best_depth[entry.node] = entry.depth
        if entry.node == goal:
            tracer.goal(entry)
            return entry, hit_limit
        if entry.depth >= limit:
            tracer.prune(entry)
            if graph.degree(entry.node, min_conf) > 0:
                hit_limit = True
            continue
        tracer.expand(entry)
        children = [
            Entry(neighbour, entry.depth + 1, entry.g + edge.cost, edge.id, entry)
            for edge, neighbour in graph.neighbors(entry.node, min_conf)
        ]
        for child in children:
            tracer.visit(child)
        stack.extend(reversed(children))  # so the first neighbour is explored first
        tracer.frontier(len(stack))
    return None, hit_limit


def dfs(graph: Graph, start: str, goal: str, max_depth: int, min_conf: float) -> SearchResult:
    tracer = Tracer("dfs")
    found, _ = depth_limited(graph, start, goal, max_depth, min_conf, tracer)
    return tracer.finish(graph, found)
