import asyncio

import pytest
from aiohttp.test_utils import TestClient, TestServer

from osintoscope.agents import ollama_narrator, render_markdown, run_investigation
from osintoscope.agents.roles import Blackboard, collector, planner
from osintoscope.data import load_scenario_by_id
from osintoscope.models import GraphError
from osintoscope.server import create_app


def test_fox_ring_report():
    result = run_investigation("fox_ring")
    report = result["report"]
    assert next(m["agent"] for m in result["log"]) == "Planner"
    assert {m["agent"] for m in result["log"]} == {
        "Planner",
        "Collector",
        "Correlator",
        "Verifier",
        "Reporter",
    }
    assert report["verdict"] == "verified" and report["corroborated"]
    best = report["routes"][0]
    assert best["hops"] == 4 and best["verdict"] == "verified"
    # combined confidence over independent routes is Noisy-OR, so it beats the best single route
    assert report["attribution_confidence"] > best["confidence"]
    # routes share no link
    edges = [set(r["edges"]) for r in report["routes"]]
    assert all(not (a & b) for i, a in enumerate(edges) for b in edges[i + 1 :])
    weak = [r for r in report["routes"] if r["verdict"] == "needs_review"]
    assert weak and any("weak link" in p for p in weak[0]["problems"])
    assert len(report["algorithm_comparison"]) == 5
    assert "fictional" in report["ethics"].lower()


def test_depth_and_filter_change_the_answer():
    shallow = run_investigation("lantern", max_depth=6, min_conf=0.4)["report"]
    deep = run_investigation("lantern", max_depth=7, min_conf=0.4)["report"]
    assert shallow["routes"][0]["hops"] == 4
    assert deep["routes"][0]["hops"] == 7
    assert deep["routes"][0]["confidence"] > shallow["routes"][0]["confidence"]


def test_no_route_is_reported_honestly():
    report = run_investigation("lantern", max_depth=2, min_conf=0.7)["report"]
    assert report["verdict"] == "no_link_found" and not report["routes"]
    assert "No route" in report["summary"]
    assert "no_link_found" in render_markdown({"report": report, "log": []})


def test_look_alike_only_route_is_not_verified():
    # fox: the start handle links to a person only through weak/look-alike evidence at 0.5
    report = run_investigation("fox", min_conf=0.0)["report"]
    for route in report["routes"]:
        if any("look-alike" in p for p in route["problems"]):
            assert route["verdict"] == "needs_review"


def test_exposure_included_and_summarised():
    report = run_investigation("fox", include_exposure=True)["report"]
    assert report["exposure"]["score"] > 0 and report["exposure"]["level"]
    assert run_investigation("fox")["report"]["exposure"] is None


def test_bad_input():
    with pytest.raises(GraphError):
        run_investigation("fox_ring", start="nope")
    with pytest.raises(GraphError):
        run_investigation("fox_ring", goal="handle:dark_fox_99")
    with pytest.raises(GraphError):
        run_investigation("fox_ring", max_depth=0)
    with pytest.raises(GraphError):
        run_investigation("fox_ring", min_conf=2)


def test_collector_respects_depth_and_filter():
    board = Blackboard(
        load_scenario_by_id("fox_ring"),
        "handle:dark_fox_99",
        "ip:203.0.113.7",
        max_depth=1,
        min_conf=0.5,
    )
    planner(board)
    collector(board)
    ids = {n.id for n in board.collected.nodes()}
    assert "handle:dark_fox_99" in ids and "ip:203.0.113.7" not in ids
    assert all(e.confidence >= 0.5 for e in board.collected.edges())


def test_narrator_is_optional_and_only_rewords():
    seen = []

    def fake(prompt):
        seen.append(prompt)
        return "A tidy summary."

    report = run_investigation("fox_ring", narrator=fake)["report"]
    assert report["narrative"] == "A tidy summary." and "Use only the facts" in seen[0]
    assert report["summary"]  # the rule-based summary is always kept
    assert run_investigation("fox_ring", narrator=lambda _p: None)["report"]["narrative"] is None


def test_ollama_narrator_is_local_only():
    with pytest.raises(ValueError):
        ollama_narrator(host="example.com:11434")
    narrate = ollama_narrator(host="127.0.0.1:1", timeout=0.5)  # nothing listens there
    assert narrate("hello") is None


def test_investigate_endpoint():
    async def go():
        async with TestClient(TestServer(create_app())) as c:
            r = await c.post("/api/investigate", json={"scenario": "fox_ring"})
            body = await r.json()
            assert r.status == 200 and body["report"]["verdict"] == "verified"
            assert (await c.post("/api/investigate", json={"scenario": "zzz"})).status == 404
            r = await c.post("/api/investigate", json={"scenario": "fox_ring", "max_depth": 0})
            assert r.status == 400

    asyncio.run(go())
