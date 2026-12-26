"""The five agents. Each reads and writes a shared Blackboard and logs what it did and why.

They are plain rules on purpose: every decision can be explained and tested, and the project
needs no paid AI service. A local model can optionally reword the final summary (llm.py).
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from osintoscope.models import Graph, GraphError, Node, SearchResult
from osintoscope.scoring import noisy_or
from osintoscope.search import ALGORITHM_INFO, compare, search

WEAK = 0.5  # a single link below this needs a human look
SIMILARITY_ONLY = {"text_similar"}  # a look-alike is not proof of identity
STRONG_ROUTE = 0.5
MAX_ROUTES = 3


@dataclass
class Blackboard:
    graph: Graph
    start: str
    goal: str
    max_depth: int = 6
    min_conf: float = 0.0
    exposure: dict[str, Any] | None = None
    narrator: Any = None
    log: list[dict[str, str]] = field(default_factory=list)
    plan: list[dict[str, str]] = field(default_factory=list)
    collected: Graph | None = None
    results: list[Any] = field(default_factory=list)
    routes: list[dict[str, Any]] = field(default_factory=list)
    verification: dict[str, Any] = field(default_factory=dict)
    report: dict[str, Any] = field(default_factory=dict)

    def say(self, agent: str, action: str, detail: str) -> None:
        self.log.append({"agent": agent, "action": action, "detail": detail})


def _label(graph: Graph, node_id: str) -> str:
    return graph.node(node_id).label


def planner(board: Blackboard) -> None:
    """Checks the request and decides the steps and the settings to use."""
    for role, node_id in (("start", board.start), ("goal", board.goal)):
        if not board.graph.has_node(node_id):
            raise GraphError(f"unknown {role} node {node_id!r}")
    if board.start == board.goal:
        raise GraphError("start and goal must be different")
    board.say(
        "Planner",
        "request",
        f"link '{_label(board.graph, board.start)}' to "
        f"'{_label(board.graph, board.goal)}' (max {board.max_depth} hops, "
        f"ignore links below {board.min_conf:.2f}).",
    )
    steps = [
        ("Collector", f"gather every entity within {board.max_depth} hops of the start"),
        ("Correlator", "run all search algorithms and look for independent routes"),
        ("Verifier", "check evidence, weak links and look-alike traps on each route"),
        ("Reporter", "write up the findings, limits and ethics notice"),
    ]
    board.plan = [{"agent": a, "task": t} for a, t in steps]
    if board.exposure is not None:
        board.say(
            "Planner", "decision", "exposure data is on: simulated breach nodes join the graph."
        )
    if board.min_conf > 0:
        board.say(
            "Planner",
            "decision",
            "weak links are filtered out before searching, so a "
            "short route made of weak links cannot win by being short.",
        )


def collector(board: Blackboard) -> None:
    """Simulated collection: reveals entities round by round from the local dataset (no network)."""
    graph, minc = board.graph, board.min_conf
    known = {board.start}
    frontier = [board.start]
    for round_no in range(1, board.max_depth + 1):
        found: dict[str, str] = {}
        for node_id in frontier:
            for edge, other in graph.neighbors(node_id, minc):
                if other not in known and other not in found:
                    found[other] = edge.kind
        if not found:
            board.say("Collector", f"round {round_no}", "nothing new; stopping early.")
            break
        known.update(found)
        frontier = list(found)
        kinds = Counter(found.values())
        types = Counter(graph.node(n).type for n in found)
        board.say(
            "Collector",
            f"round {round_no}",
            f"{len(found)} new entities ({', '.join(f'{v} {k}' for k, v in types.items())}) "
            f"via {', '.join(f'{k} x{v}' for k, v in kinds.items())}.",
        )
    sub = Graph(graph.id, graph.title, graph.description, graph.suggested)
    for node in graph.nodes():
        if node.id in known:
            sub.add_node(Node(node.id, node.type, node.label, dict(node.attrs)))
    for edge in graph.edges():
        if edge.source in known and edge.target in known and edge.confidence >= minc:
            sub.add_edge(edge)
    board.collected = sub
    board.say(
        "Collector", "done", f"{sub.node_count} entities and {sub.edge_count} links collected."
    )


def _without(graph: Graph, banned: set[str]) -> Graph:
    sub = Graph(graph.id, graph.title, graph.description, graph.suggested)
    for node in graph.nodes():
        sub.add_node(Node(node.id, node.type, node.label, dict(node.attrs)))
    for edge in graph.edges():
        if edge.id not in banned:
            sub.add_edge(edge)
    return sub


def correlator(board: Blackboard) -> None:
    """Runs every algorithm, then looks for routes that share no link (independent evidence)."""
    graph = board.collected
    assert graph is not None
    if graph.has_node(board.goal):
        board.results = compare(
            graph, board.start, board.goal, max_depth=board.max_depth, min_conf=0.0
        )
    else:  # the collector never reached the goal, so no algorithm can find it
        board.say(
            "Correlator",
            "goal not collected",
            "the goal lies beyond the hop limit or behind "
            "weak links, so every algorithm reports no route.",
        )
        board.results = [SearchResult(algo=name) for name in ALGORITHM_INFO]
    for res in board.results:
        label = ALGORITHM_INFO[res.algo]["label"]
        if res.found:
            board.say(
                "Correlator",
                label,
                f"{res.hops} hops, confidence {res.path_confidence:.3f}, "
                f"{res.nodes_expanded} nodes expanded.",
            )
        else:
            board.say("Correlator", label, "no route within the limits.")
    banned: set[str] = set()
    for _ in range(MAX_ROUTES if graph.has_node(board.goal) else 0):
        res = search(_without(graph, banned), board.start, board.goal, "ucs", board.max_depth, 0.0)
        if not res.found:
            break
        board.routes.append(
            {
                "path": res.path,
                "edges": res.edges,
                "hops": res.hops,
                "confidence": res.path_confidence,
            }
        )
        banned.update(res.edges)
    if board.routes:
        top = board.routes[0]
        board.say(
            "Correlator",
            "best route",
            f"{top['hops']} hops, confidence {top['confidence']:.3f} "
            "(highest combined confidence).",
        )
        board.say(
            "Correlator", "independent routes", f"{len(board.routes)} route(s) sharing no link."
        )


def verifier(board: Blackboard) -> None:
    """Checks each route against simple evidence rules and gives a verdict a human can follow."""
    graph = board.collected
    assert graph is not None
    checked = []
    for route in board.routes:
        problems: list[str] = []
        for edge_id in route["edges"]:
            edge = graph.edge(edge_id)
            where = f"{_label(graph, edge.source)} - {_label(graph, edge.target)}"
            if not any(ev.get("source") for ev in edge.evidence):
                problems.append(f"no evidence source for {where}")
            if edge.confidence < WEAK:
                problems.append(f"weak link ({edge.confidence:.2f}) {where}")
            if edge.kind in SIMILARITY_ONLY and edge.confidence < 0.8:
                problems.append(f"look-alike only, possible namesake: {where}")
        if any(p.startswith("no evidence") for p in problems):
            verdict = "rejected"
        elif problems or route["confidence"] < STRONG_ROUTE:
            verdict = "needs_review"
            if route["confidence"] < STRONG_ROUTE:
                problems.append(
                    f"route confidence {route['confidence']:.2f} is below {STRONG_ROUTE}"
                )
        else:
            verdict = "verified"
        checked.append({**route, "verdict": verdict, "problems": problems})
        board.say(
            "Verifier",
            f"route {len(checked)}",
            f"{verdict}"
            + (
                f": {'; '.join(problems)}"
                if problems
                else ": every link has evidence and is strong."
            ),
        )
    confidences = [r["confidence"] for r in board.routes]
    good = [r for r in checked if r["verdict"] == "verified"]
    attribution = noisy_or(confidences) if confidences else 0.0
    board.verification = {
        "routes": checked,
        "attribution_confidence": attribution,
        "corroborated": len(good) >= 2,
        "verdict": "verified" if good else ("needs_review" if checked else "no_link_found"),
    }
    board.say(
        "Verifier",
        "overall",
        f"{board.verification['verdict']}; combined confidence over "
        f"independent routes {attribution:.3f}"
        + (" (corroborated)." if board.verification["corroborated"] else "."),
    )


def _facts(board: Blackboard) -> str:
    g = board.collected
    assert g is not None
    best = board.verification["routes"][0] if board.verification["routes"] else None
    if best is None:
        return (
            f"No route links {_label(board.graph, board.start)} to "
            f"{_label(board.graph, board.goal)} within the limits."
        )
    names = " -> ".join(_label(g, n) for n in best["path"])
    return (
        f"Best route ({best['hops']} hops, {best['confidence'] * 100:.1f}% confidence, "
        f"{best['verdict']}): {names}. Overall verdict: {board.verification['verdict']}."
    )


def reporter(board: Blackboard) -> None:
    g = board.collected
    assert g is not None
    v = board.verification
    summary = _facts(board)
    narrative = None
    if board.narrator is not None:
        prompt = (
            "Reword these investigation findings in two plain sentences. Use only the facts "
            "given; add nothing, guess nothing.\n\n" + summary
        )
        narrative = board.narrator(prompt)
        board.say(
            "Reporter",
            "narrator",
            "optional local model reworded the summary."
            if narrative
            else "optional local model unavailable; using the rule-based summary.",
        )
    comparison = [
        {
            "algo": r.algo,
            "label": ALGORITHM_INFO[r.algo]["label"],
            "found": r.found,
            "hops": r.hops,
            "confidence": r.path_confidence,
            "expanded": r.nodes_expanded,
            "frontier": r.max_frontier,
            "path": [_label(g, n) for n in r.path],
        }
        for r in board.results
    ]
    steps = []
    if v["routes"]:
        best = v["routes"][0]
        for i, edge_id in enumerate(best["edges"]):
            e = g.edge(edge_id)
            steps.append(
                {
                    "from": _label(g, best["path"][i]),
                    "to": _label(g, best["path"][i + 1]),
                    "kind": e.kind,
                    "confidence": e.confidence,
                    "evidence": [ev.get("label", "") for ev in e.evidence],
                }
            )
    limits = [
        "All data is fictional or simulated; nothing was fetched from the internet.",
        "Confidence is an estimate: link scores are combined as if independent.",
        "A high score is a lead for a human to check, not proof of identity.",
    ]
    if any(r["verdict"] != "verified" for r in v["routes"]):
        limits.append("Some routes need human review; see their problems below.")
    board.report = {
        "title": f"{g.title or g.id}: {_label(board.graph, board.start)} to "
        f"{_label(board.graph, board.goal)}",
        "scenario": g.id,
        "summary": summary,
        "narrative": narrative,
        "verdict": v["verdict"],
        "attribution_confidence": v["attribution_confidence"],
        "corroborated": v["corroborated"],
        "best_route_steps": steps,
        "routes": [{**r, "path_labels": [_label(g, n) for n in r["path"]]} for r in v["routes"]],
        "algorithm_comparison": comparison,
        "collected": {
            "nodes": g.node_count,
            "edges": g.edge_count,
            "types": dict(Counter(n.type for n in g.nodes())),
        },
        "exposure": (
            {
                "score": board.exposure["score"],
                "level": board.exposure["level"],
                "findings": len(board.exposure["findings"]),
            }
            if board.exposure
            else None
        ),
        "limits": limits,
        "ethics": "Fictional demo data only. No facial recognition, no live tracking, no private "
        "accounts, no dark-web crawling. Use only on your own footprint or with consent.",
    }
    board.say("Reporter", "done", "report ready.")
