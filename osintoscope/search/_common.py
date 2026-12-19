"""Shared bookkeeping for all search algorithms: path entries and the step trace."""

from __future__ import annotations

from typing import NamedTuple

from osintoscope.models import Graph, SearchResult, trace_event

# Safety valve so a huge graph cannot produce an enormous trace.
MAX_TRACE_EVENTS = 20000


class Entry(NamedTuple):
    """One search state: a node reached at some depth by following a chain of edges."""

    node: str
    depth: int  # hops from the start node
    g: float  # path cost so far: sum of -ln(confidence)
    edge: str | None  # edge used to arrive here (None for the start node)
    prev: Entry | None  # previous entry on the path


class Tracer:
    """Counts work and records the events the frontend plays back step by step.

    Events: "visit" = node discovered and put on the frontier, "expand" = node taken off
    the frontier and its neighbours examined, "prune" = node skipped (already reached by a
    path at least as good, or the depth limit stopped us), "goal" = target reached.
    """

    def __init__(self, algo: str) -> None:
        self.algo = algo
        self.trace: list[dict] = []
        self.step = 0
        self.expanded = 0
        self.max_frontier = 0

    def _add(self, event: str, entry: Entry) -> None:
        self.step += 1
        if len(self.trace) < MAX_TRACE_EVENTS:
            self.trace.append(trace_event(self.step, event, entry.node, entry.depth, entry.g))

    def expand(self, entry: Entry) -> None:
        self.expanded += 1
        self._add("expand", entry)

    def visit(self, entry: Entry) -> None:
        self._add("visit", entry)

    def prune(self, entry: Entry) -> None:
        self._add("prune", entry)

    def goal(self, entry: Entry) -> None:
        self._add("goal", entry)

    def frontier(self, size: int) -> None:
        self.max_frontier = max(self.max_frontier, size)

    def finish(self, graph: Graph, goal_entry: Entry | None) -> SearchResult:
        result = SearchResult(
            algo=self.algo,
            nodes_expanded=self.expanded,
            max_frontier=self.max_frontier,
            trace=self.trace,
        )
        if goal_entry is None:
            return result
        nodes: list[str] = []
        edges: list[str] = []
        current: Entry | None = goal_entry
        while current is not None:
            nodes.append(current.node)
            if current.edge is not None:
                edges.append(current.edge)
            current = current.prev
        nodes.reverse()
        edges.reverse()
        confidence, cost = graph.path_metrics(edges)
        result.found = True
        result.path = nodes
        result.edges = edges
        result.hops = len(edges)
        result.path_confidence = confidence
        result.cost = cost
        return result
