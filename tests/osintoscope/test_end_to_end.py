"""Whole-system checks: every scenario, every algorithm, many limits, plus project promises."""

import asyncio
import json
from pathlib import Path

import pytest
from aiohttp.test_utils import TestClient, TestServer

import osintoscope
from osintoscope.agents import run_investigation
from osintoscope.data import load_scenario_by_id, scenario_ids
from osintoscope.search import ALGORITHMS, compare
from osintoscope.server import create_app

SETTINGS = [(d, c) for d in (1, 2, 3, 4, 6, 8) for c in (0.0, 0.4, 0.7)]


@pytest.mark.parametrize("scenario_id", scenario_ids())
def test_algorithm_guarantees_hold_on_every_scenario(scenario_id):
    graph = load_scenario_by_id(scenario_id)
    start, goal = graph.suggested["start"], graph.suggested["goal"]
    for depth, conf in SETTINGS:
        results = {r.algo: r for r in compare(graph, start, goal, max_depth=depth, min_conf=conf)}
        assert set(results) == set(ALGORITHMS)
        found = [r for r in results.values() if r.found]
        if not found:
            continue
        # BFS and IDDFS promise the fewest hops; UCS promises the best confidence
        fewest = min(r.hops for r in found)
        assert results["bfs"].found and results["bfs"].hops == fewest
        assert results["iddfs"].found and results["iddfs"].hops == fewest
        best = max(r.path_confidence for r in found)
        assert results["ucs"].path_confidence == pytest.approx(best)
        for r in found:
            assert r.hops <= depth
            assert r.path[0] == start and r.path[-1] == goal
            assert len(r.edges) == r.hops
            for edge_id in r.edges:
                assert graph.edge(edge_id).confidence >= conf


@pytest.mark.parametrize("scenario_id", scenario_ids())
def test_agents_run_on_every_scenario(scenario_id):
    for depth, conf in [(6, 0.0), (7, 0.4), (2, 0.7)]:
        result = run_investigation(scenario_id, max_depth=depth, min_conf=conf)
        report = result["report"]
        json.dumps(result)  # must be serialisable for the API
        assert report["verdict"] in {"verified", "needs_review", "rejected", "no_link_found"}
        assert report["limits"] and "fictional" in report["ethics"].lower()
        if report["routes"]:
            assert report["attribution_confidence"] >= report["routes"][0]["confidence"] - 1e-9


def test_whole_api_flow():
    async def go():
        async with TestClient(TestServer(create_app())) as c:
            for item in await (await c.get("/api/scenarios")).json():
                sid = item["id"]
                assert (await c.get(f"/api/graph/{sid}")).status == 200
                assert (await c.post("/api/compare", json={"scenario": sid})).status == 200
                assert (await c.post("/api/investigate", json={"scenario": sid})).status == 200
                assert (await c.get(f"/api/exposure/{sid}")).status == 200
                assert (await c.get(f"/api/report/{sid}")).status == 200
            assert (await c.get("/report")).status == 200

    asyncio.run(go())


def test_code_makes_no_network_calls():
    """Promise to the instructor: no scraping, no crawling. Only the optional local model may open URLs."""
    root = Path(osintoscope.__file__).parent
    banned = (
        "import requests",
        "import socket",
        "http.client",
        "import httpx",
        "aiohttp.ClientSession",
        "import tor",
    )
    for path in root.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        for word in banned:
            assert word not in text, f"{path.name} uses {word}"
        if "urllib.request" in text:
            assert path.name == "llm.py", f"{path.name} must not open URLs"


def test_no_face_recognition_in_code():
    root = Path(osintoscope.__file__).parent
    for path in root.rglob("*.py"):
        text = path.read_text(encoding="utf-8").lower()
        for word in ("face_recognition", "deepface", "dlib", "facenet", "insightface"):
            assert word not in text, f"{path.name} mentions {word}"
