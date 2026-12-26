"""OSINTOSCOPE comparison server (separate from the original SNOOP web app).

Run:  python -m osintoscope.server        ->  http://127.0.0.1:8100
Binds to localhost only. Serves fictional/simulated scenarios; no network access, no crawling.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from aiohttp import web

from .agents import render_markdown, run_investigation
from .data import list_scenarios, load_scenario_by_id, scenario_ids
from .exposure import apply_exposure, exposure_for
from .exposure.matcher import load_scenario as load_scenario_dict
from .imaging.analyze import MAX_BYTES, analyze_image
from .imaging.demo import make_demo_photo
from .models import Graph, GraphError
from .search.runner import ALGORITHM_INFO, ALGORITHMS, compare, search

STATIC = Path(__file__).parent / "static"
HOST, PORT = "127.0.0.1", 8100


def _error(status: int, message: str) -> web.Response:
    return web.json_response({"error": message}, status=status)


@web.middleware
async def errors(request: web.Request, handler):
    try:
        return await handler(request)
    except web.HTTPException:
        raise
    except (GraphError, ValueError, TypeError, KeyError) as exc:
        return _error(400, str(exc.args[0]) if exc.args else exc.__class__.__name__)


def _scenario_or_404(scenario_id: str) -> None:
    if scenario_id not in scenario_ids():
        raise web.HTTPNotFound(
            text='{"error": "unknown scenario"}', content_type="application/json"
        )


async def _body(request: web.Request) -> dict[str, Any]:
    try:
        data = await request.json()
    except Exception as exc:
        raise ValueError("body must be JSON") from exc
    if not isinstance(data, dict):
        raise TypeError("body must be a JSON object")
    return data


def _graph_for(data: dict[str, Any]) -> tuple[Graph, str, str]:
    sid = data.get("scenario")
    if not isinstance(sid, str):
        raise TypeError("'scenario' is required")
    _scenario_or_404(sid)
    if data.get("exposure"):
        graph = Graph.from_dict(apply_exposure(load_scenario_dict(sid), exposure_for(sid)))
    else:
        graph = load_scenario_by_id(sid)
    start = data.get("start") or graph.suggested.get("start")
    goal = data.get("goal") or graph.suggested.get("goal")
    if not start or not goal:
        raise ValueError("'start' and 'goal' are required")
    return graph, start, goal


def _limits(data: dict[str, Any]) -> tuple[int, float]:
    return data.get("max_depth", 6), float(data.get("min_conf", 0.0))


async def api_algorithms(request: web.Request) -> web.Response:
    return web.json_response(ALGORITHM_INFO)


async def api_scenarios(request: web.Request) -> web.Response:
    return web.json_response(list_scenarios())


async def api_graph(request: web.Request) -> web.Response:
    sid = request.match_info["id"]
    _scenario_or_404(sid)
    return web.json_response(load_scenario_by_id(sid).to_dict())


async def api_search(request: web.Request) -> web.Response:
    data = await _body(request)
    graph, start, goal = _graph_for(data)
    algo = data.get("algo")
    if algo not in ALGORITHMS:
        raise ValueError(f"'algo' must be one of {sorted(ALGORITHMS)}")
    depth, conf = _limits(data)
    return web.json_response(search(graph, start, goal, algo, depth, conf).to_dict())


async def api_compare(request: web.Request) -> web.Response:
    data = await _body(request)
    graph, start, goal = _graph_for(data)
    depth, conf = _limits(data)
    results = compare(graph, start, goal, max_depth=depth, min_conf=conf)
    return web.json_response([r.to_dict() for r in results])


async def api_exposure(request: web.Request) -> web.Response:
    sid = request.match_info["id"]
    _scenario_or_404(sid)
    return web.json_response(exposure_for(sid))


async def api_image(request: web.Request) -> web.Response:
    if not request.content_type.startswith("multipart/"):
        raise ValueError("send the photo as multipart form data, field name 'file'")
    reader = await request.multipart()
    field = await reader.next()
    if field is None or field.name != "file":
        raise ValueError("missing 'file' field")
    data = bytearray()
    while chunk := await field.read_chunk():
        data += chunk
        if len(data) > MAX_BYTES:
            raise ValueError("image larger than 25 MB")
    return web.json_response(analyze_image(bytes(data), field.filename))


async def api_demo_photo(request: web.Request) -> web.Response:
    """A generated FICTIONAL photo with invented EXIF, so the demo never needs a real person's picture."""
    return web.Response(body=make_demo_photo(), content_type="image/jpeg")


async def api_investigate(request: web.Request) -> web.Response:
    data = await _body(request)
    sid = data.get("scenario")
    if not isinstance(sid, str):
        raise TypeError("'scenario' is required")
    _scenario_or_404(sid)
    depth, conf = _limits(data)
    result = run_investigation(
        sid, data.get("start"), data.get("goal"), depth, conf, bool(data.get("exposure"))
    )
    return web.json_response(result)


async def api_report(request: web.Request) -> web.Response:
    """Report for a scenario, using its suggested start and goal unless the query says otherwise.

    Query: depth, min_conf, exposure=1, start, goal, format=json|md
    """
    sid = request.match_info["id"]
    _scenario_or_404(sid)
    q = request.query
    try:
        depth, conf = int(q.get("depth", 6)), float(q.get("min_conf", 0.0))
    except ValueError as exc:
        raise ValueError("depth must be a whole number and min_conf a number") from exc
    result = run_investigation(
        sid, q.get("start"), q.get("goal"), depth, conf, q.get("exposure") in ("1", "true")
    )
    if q.get("format") == "md":
        return web.Response(
            text=render_markdown(result),
            content_type="text/markdown",
            headers={"Content-Disposition": f'attachment; filename="report_{sid}.md"'},
        )
    return web.json_response(result)


async def report_page(request: web.Request) -> web.StreamResponse:
    return web.FileResponse(STATIC / "report.html")


async def index(request: web.Request) -> web.StreamResponse:
    return web.FileResponse(STATIC / "index.html")


def create_app() -> web.Application:
    app = web.Application(middlewares=[errors], client_max_size=MAX_BYTES + 1024 * 1024)
    app.add_routes(
        [
            web.get("/", index),
            web.get("/report", report_page),
            web.get("/api/algorithms", api_algorithms),
            web.get("/api/scenarios", api_scenarios),
            web.get("/api/graph/{id}", api_graph),
            web.post("/api/search", api_search),
            web.post("/api/compare", api_compare),
            web.post("/api/investigate", api_investigate),
            web.get("/api/exposure/{id}", api_exposure),
            web.post("/api/image", api_image),
            web.get("/api/demo-photo", api_demo_photo),
            web.get("/api/report/{id}", api_report),
            web.static("/static", STATIC),
        ]
    )
    return app


def main() -> None:
    parser = argparse.ArgumentParser(description="OSINTOSCOPE algorithm-comparison server")
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--open", action="store_true", help="open the page in your browser")
    args = parser.parse_args()
    if args.open:
        import threading
        import webbrowser

        threading.Timer(1.0, webbrowser.open, [f"http://{HOST}:{args.port}/"]).start()
    print(f"OSINTOSCOPE on http://{HOST}:{args.port}  (Ctrl+C to stop)")
    web.run_app(create_app(), host=HOST, port=args.port, print=None)


if __name__ == "__main__":
    main()
