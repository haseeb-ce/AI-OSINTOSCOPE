"""Core data model: nodes, edges, graph and search results.

This file is the shared contract between all chats (see HANDOFF.md, section 4).
Pure Python, standard library only.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

NODE_TYPES = frozenset(
    {"handle", "domain", "ip", "email", "person", "image", "org", "location", "breach"}
)
EDGE_KINDS = frozenset(
    {
        "bio_link",
        "same_handle",
        "shared_host",
        "cert_overlap",
        "text_similar",
        "image_match",
        "exposure",
    }
)
TRACE_EVENTS = frozenset({"expand", "visit", "prune", "goal"})


class GraphError(ValueError):
    """Raised when a node, edge or graph breaks the data contract."""


@dataclass
class Node:
    id: str
    type: str
    label: str
    attrs: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.id or not isinstance(self.id, str):
            raise GraphError("node id must be a non-empty string")
        if self.type not in NODE_TYPES:
            raise GraphError(f"node {self.id!r}: unknown type {self.type!r}")
        if not self.label:
            self.label = self.id

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "type": self.type, "label": self.label, "attrs": dict(self.attrs)}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Node:
        try:
            return cls(
                id=data["id"],
                type=data["type"],
                label=data.get("label", ""),
                attrs=dict(data.get("attrs") or {}),
            )
        except KeyError as exc:
            raise GraphError(f"node is missing field {exc}") from exc


@dataclass
class Edge:
    id: str
    source: str
    target: str
    kind: str
    confidence: float
    evidence: list[dict[str, Any]] = field(default_factory=list)
    directed: bool = False

    def __post_init__(self) -> None:
        if not self.id or not isinstance(self.id, str):
            raise GraphError("edge id must be a non-empty string")
        if self.kind not in EDGE_KINDS:
            raise GraphError(f"edge {self.id!r}: unknown kind {self.kind!r}")
        if self.source == self.target:
            raise GraphError(f"edge {self.id!r}: self-loops are not allowed")
        if not isinstance(self.confidence, (int, float)) or isinstance(self.confidence, bool):
            raise GraphError(f"edge {self.id!r}: confidence must be a number")
        if not 0.0 < self.confidence <= 1.0:
            raise GraphError(f"edge {self.id!r}: confidence must be in (0, 1]")
        for item in self.evidence:
            if not isinstance(item, dict) or not item.get("label"):
                raise GraphError(f"edge {self.id!r}: each evidence item needs a 'label'")

    @property
    def cost(self) -> float:
        """Cost for cost-based search: -ln(confidence). Higher confidence = cheaper."""
        return -math.log(self.confidence)

    def other_end(self, node_id: str) -> str:
        if node_id == self.source:
            return self.target
        if node_id == self.target:
            return self.source
        raise GraphError(f"node {node_id!r} is not an end of edge {self.id!r}")

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "id": self.id,
            "source": self.source,
            "target": self.target,
            "kind": self.kind,
            "confidence": self.confidence,
            "evidence": [dict(item) for item in self.evidence],
        }
        if self.directed:
            data["directed"] = True
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Edge:
        try:
            return cls(
                id=data["id"],
                source=data["source"],
                target=data["target"],
                kind=data["kind"],
                confidence=data["confidence"],
                evidence=[dict(item) for item in data.get("evidence") or []],
                directed=bool(data.get("directed", False)),
            )
        except KeyError as exc:
            raise GraphError(f"edge is missing field {exc}") from exc


class Graph:
    """A weighted entity graph. Neighbour order is deterministic (edge insertion order)."""

    def __init__(
        self,
        id: str = "",
        title: str = "",
        description: str = "",
        suggested: dict[str, str] | None = None,
    ) -> None:
        self.id = id
        self.title = title
        self.description = description
        self.suggested = dict(suggested or {})
        self._nodes: dict[str, Node] = {}
        self._edges: dict[str, Edge] = {}
        self._adj: dict[str, list[str]] = {}

    # ---- building -------------------------------------------------------------------
    def add_node(self, node: Node) -> Node:
        if node.id in self._nodes:
            raise GraphError(f"duplicate node id {node.id!r}")
        self._nodes[node.id] = node
        self._adj[node.id] = []
        return node

    def add_edge(self, edge: Edge) -> Edge:
        if edge.id in self._edges:
            raise GraphError(f"duplicate edge id {edge.id!r}")
        for end in (edge.source, edge.target):
            if end not in self._nodes:
                raise GraphError(f"edge {edge.id!r} refers to unknown node {end!r}")
        self._edges[edge.id] = edge
        self._adj[edge.source].append(edge.id)
        if not edge.directed:
            self._adj[edge.target].append(edge.id)
        return edge

    # ---- reading --------------------------------------------------------------------
    def has_node(self, node_id: str) -> bool:
        return node_id in self._nodes

    def node(self, node_id: str) -> Node:
        try:
            return self._nodes[node_id]
        except KeyError:
            raise GraphError(f"unknown node {node_id!r}") from None

    def edge(self, edge_id: str) -> Edge:
        try:
            return self._edges[edge_id]
        except KeyError:
            raise GraphError(f"unknown edge {edge_id!r}") from None

    def nodes(self) -> list[Node]:
        return list(self._nodes.values())

    def edges(self) -> list[Edge]:
        return list(self._edges.values())

    @property
    def node_count(self) -> int:
        return len(self._nodes)

    @property
    def edge_count(self) -> int:
        return len(self._edges)

    def neighbors(self, node_id: str, min_conf: float = 0.0) -> list[tuple[Edge, str]]:
        """Edges you can follow from node_id, as (edge, neighbour_id) pairs.

        Edges below min_conf are skipped. Directed edges are followed only from their
        source. The order is the order the edges were added, so searches are repeatable.
        """
        if node_id not in self._nodes:
            raise GraphError(f"unknown node {node_id!r}")
        found: list[tuple[Edge, str]] = []
        for edge_id in self._adj[node_id]:
            edge = self._edges[edge_id]
            if edge.confidence >= min_conf:
                found.append((edge, edge.other_end(node_id)))
        return found

    def degree(self, node_id: str, min_conf: float = 0.0) -> int:
        return len(self.neighbors(node_id, min_conf))

    def path_metrics(self, edge_ids: list[str]) -> tuple[float, float]:
        """Return (path_confidence, cost) for a list of edge ids.

        path_confidence is the product of edge confidences; cost is the sum of -ln(c),
        so cost == -ln(path_confidence). An empty path has confidence 1.0 and cost 0.0.
        """
        confidence = 1.0
        cost = 0.0
        for edge_id in edge_ids:
            edge = self.edge(edge_id)
            confidence *= edge.confidence
            cost += edge.cost
        return confidence, cost

    # ---- JSON -----------------------------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "nodes": [node.to_dict() for node in self._nodes.values()],
            "edges": [edge.to_dict() for edge in self._edges.values()],
            "suggested": dict(self.suggested),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Graph:
        graph = cls(
            id=data.get("id", ""),
            title=data.get("title", ""),
            description=data.get("description", ""),
            suggested=data.get("suggested"),
        )
        for item in data.get("nodes") or []:
            graph.add_node(Node.from_dict(item))
        for item in data.get("edges") or []:
            graph.add_edge(Edge.from_dict(item))
        return graph


def load_scenario(path: str | Path) -> Graph:
    """Load a scenario JSON file (see HANDOFF.md, section 4) into a Graph."""
    with open(path, encoding="utf-8") as handle:
        return Graph.from_dict(json.load(handle))


@dataclass
class SearchResult:
    """Outcome of one search run. to_dict() matches the contract in HANDOFF.md."""

    algo: str
    found: bool = False
    path: list[str] = field(default_factory=list)
    edges: list[str] = field(default_factory=list)
    hops: int = 0
    path_confidence: float = 0.0
    cost: float = 0.0
    nodes_expanded: int = 0
    max_frontier: int = 0
    time_ms: float = 0.0
    trace: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "algo": self.algo,
            "found": self.found,
            "path": list(self.path),
            "edges": list(self.edges),
            "hops": self.hops,
            "path_confidence": self.path_confidence,
            "cost": self.cost,
            "nodes_expanded": self.nodes_expanded,
            "max_frontier": self.max_frontier,
            "time_ms": self.time_ms,
            "trace": [dict(event) for event in self.trace],
        }


def trace_event(step: int, event: str, node: str, depth: int, cost: float) -> dict[str, Any]:
    """Build one trace entry for step-by-step playback in the frontend."""
    if event not in TRACE_EVENTS:
        raise GraphError(f"unknown trace event {event!r}")
    return {"step": step, "event": event, "node": node, "depth": depth, "cost": cost}
