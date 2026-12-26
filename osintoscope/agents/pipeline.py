"""Runs the five agents in order and returns the log, plan and report."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from osintoscope.agents.roles import Blackboard, collector, correlator, planner, reporter, verifier
from osintoscope.data import load_scenario_by_id
from osintoscope.exposure import apply_exposure, exposure_for
from osintoscope.exposure.matcher import load_scenario as load_scenario_dict
from osintoscope.models import Graph, GraphError


def run_investigation(
    scenario_id: str,
    start: str | None = None,
    goal: str | None = None,
    max_depth: int = 6,
    min_conf: float = 0.0,
    include_exposure: bool = False,
    narrator: Callable[[str], str | None] | None = None,
) -> dict[str, Any]:
    if isinstance(max_depth, bool) or not isinstance(max_depth, int) or max_depth < 1:
        raise GraphError("max_depth must be a whole number, 1 or more")
    if not 0.0 <= min_conf <= 1.0:
        raise GraphError("min_conf must be between 0 and 1")
    exposure = None
    if include_exposure:
        exposure = exposure_for(scenario_id)
        graph = Graph.from_dict(apply_exposure(load_scenario_dict(scenario_id), exposure))
    else:
        graph = load_scenario_by_id(scenario_id)
    start = start or graph.suggested.get("start")
    goal = goal or graph.suggested.get("goal")
    if not start or not goal:
        raise GraphError("start and goal are required")
    board = Blackboard(graph, start, goal, max_depth, min_conf, exposure, narrator)
    for agent in (planner, collector, correlator, verifier, reporter):
        agent(board)
    return {"plan": board.plan, "log": board.log, "report": board.report}


def render_markdown(result: dict[str, Any]) -> str:
    """Plain-text version of the report, for the terminal or a file."""
    r = result["report"]
    out = [
        f"# {r['title']}",
        "",
        (
            f"**Verdict: {r['verdict']}** (combined confidence "
            f"{r['attribution_confidence'] * 100:.1f}%{', corroborated' if r['corroborated'] else ''})"
        ),
        "",
        r["summary"],
        "",
    ]
    if r["narrative"]:
        out += [r["narrative"], ""]
    if r["best_route_steps"]:
        out.append("## Best route")
        for i, s in enumerate(r["best_route_steps"], 1):
            ev = "; ".join(s["evidence"])
            out.append(f"{i}. {s['from']} -> {s['to']} [{s['kind']}, {s['confidence']}] {ev}")
        out.append("")
    out += ["## Routes checked"]
    for i, route in enumerate(r["routes"], 1):
        out.append(
            f"{i}. {route['verdict']} ({route['confidence'] * 100:.1f}%): "
            + " -> ".join(route["path_labels"])
        )
        out += [f"   - {p}" for p in route["problems"]]
    out += [
        "",
        "## Algorithm comparison",
        "| Algorithm | Hops | Confidence | Expanded |",
        "|---|---|---|---|",
    ]
    for c in r["algorithm_comparison"]:
        out.append(
            f"| {c['label']} | {c['hops'] if c['found'] else '-'} | "
            f"{c['confidence']:.3f} | {c['expanded']} |"
        )
    if r["exposure"]:
        e = r["exposure"]
        out += [
            "",
            "## Exposure (simulated)",
            f"Score {e['score']}/100, {e['level']}, {e['findings']} finding(s).",
        ]
    out += ["", "## Limits"] + [f"- {x}" for x in r["limits"]] + ["", f"_{r['ethics']}_"]
    return "\n".join(out)
