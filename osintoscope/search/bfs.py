"""Breadth-First Search: explores level by level, so it finds the path with the fewest hops."""

from __future__ import annotations

from collections import deque

from osintoscope.models import Graph, SearchResult
from osintoscope.search._common import Entry, Tracer


def bfs(graph: Graph, start: str, goal: str, max_depth: int, min_conf: float) -> SearchResult:
    tracer = Tracer("bfs")
    root = Entry(start, 0, 0.0, None, None)
    if start == goal:
        tracer.goal(root)
        return tracer.finish(graph, root)

    frontier: deque[Entry] = deque([root])
    seen = {start}
    tracer.visit(root)
    tracer.frontier(len(frontier))

    while frontier:
        entry = frontier.popleft()
        if entry.depth >= max_depth:
            tracer.prune(entry)  # depth limit: do not look beyond this node
            continue
        tracer.expand(entry)
        for edge, neighbour in graph.neighbors(entry.node, min_conf):
            child = Entry(neighbour, entry.depth + 1, entry.g + edge.cost, edge.id, entry)
            if neighbour in seen:
                tracer.prune(child)  # already reached by a path with the same or fewer hops
                continue
            seen.add(neighbour)
            if neighbour == goal:
                tracer.goal(child)
                return tracer.finish(graph, child)
            tracer.visit(child)
            frontier.append(child)
            tracer.frontier(len(frontier))
    return tracer.finish(graph, None)
