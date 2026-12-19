"""Best-first engine shared by Uniform Cost Search and Best-First (greedy) search."""

from __future__ import annotations

import heapq
import itertools
from collections.abc import Callable

from osintoscope.models import Edge, Graph
from osintoscope.search._common import Entry, Tracer

Priority = Callable[[Entry, Edge], float]  # lower value = explored sooner


def best_first_core(
    graph: Graph,
    start: str,
    goal: str,
    max_depth: int,
    min_conf: float,
    tracer: Tracer,
    priority: Priority,
) -> Entry | None:
    """Expand the entry with the lowest priority first. The goal is tested when an entry is
    taken off the queue, which is what makes cost-ordered search optimal.

    The hop limit is handled exactly: an entry is skipped only if the same node was already
    expanded with the same or fewer hops (and therefore a lower or equal cost).
    """
    counter = itertools.count()  # tie-break so equal priorities keep insertion order
    root = Entry(start, 0, 0.0, None, None)
    heap: list[tuple[float, int, Entry]] = [(0.0, next(counter), root)]
    tracer.frontier(len(heap))
    closed: dict[str, int] = {}  # node -> fewest hops it was expanded with

    while heap:
        _, _, entry = heapq.heappop(heap)
        known = closed.get(entry.node)
        if known is not None and known <= entry.depth:
            tracer.prune(entry)
            continue
        closed[entry.node] = entry.depth
        if entry.node == goal:
            tracer.goal(entry)
            return entry
        if entry.depth >= max_depth:
            tracer.prune(entry)
            continue
        tracer.expand(entry)
        for edge, neighbour in graph.neighbors(entry.node, min_conf):
            child = Entry(neighbour, entry.depth + 1, entry.g + edge.cost, edge.id, entry)
            seen = closed.get(neighbour)
            if seen is not None and seen <= child.depth:
                tracer.prune(child)
                continue
            tracer.visit(child)
            heapq.heappush(heap, (priority(child, edge), next(counter), child))
            tracer.frontier(len(heap))
    return None
