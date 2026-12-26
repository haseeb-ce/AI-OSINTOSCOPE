import asyncio
import io
import struct
import zlib

from aiohttp import FormData
from aiohttp.test_utils import TestClient, TestServer

from osintoscope.server import create_app


def run(coro_fn):
    async def main():
        async with TestClient(TestServer(create_app())) as client:
            return await coro_fn(client)

    return asyncio.run(main())


def tiny_png() -> bytes:
    def chunk(tag, body):
        return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body))

    raw = b"".join(b"\x00" + bytes(range(0, 64, 8)) for _ in range(8))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 8, 8, 8, 0, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


def test_scenarios_and_graph():
    async def go(c):
        r = await c.get("/api/scenarios")
        ids = {s["id"] for s in await r.json()}
        assert {"fox_ring", "fox", "lantern"} <= ids
        g = await (await c.get("/api/graph/fox_ring")).json()
        assert g["nodes"] and g["edges"]
        assert (await c.get("/api/graph/nope")).status == 404
        assert (await c.get("/api/graph/..%2Fx")).status == 404
        page = await c.get("/")
        assert page.status == 200
        assert "Compare algorithms" in await page.text()

    run(go)


def test_search_and_compare():
    async def go(c):
        r = await c.post("/api/search", json={"scenario": "fox_ring", "algo": "ucs"})
        body = await r.json()
        assert r.status == 200 and body["found"] and body["hops"] == 4
        r = await c.post("/api/compare", json={"scenario": "fox_ring"})
        results = await r.json()
        assert len(results) == 5 and len({tuple(x["path"]) for x in results}) >= 3
        r = await c.post(
            "/api/search", json={"scenario": "fox_ring", "algo": "bfs", "min_conf": 0.4}
        )
        assert (await r.json())["hops"] == 3

    run(go)


def test_bad_input_is_400_not_500():
    async def go(c):
        for payload in [
            {},
            {"scenario": "fox_ring", "algo": "magic"},
            {"scenario": "fox_ring", "algo": "bfs", "max_depth": -1},
            {"scenario": "fox_ring", "algo": "bfs", "min_conf": 3},
            {"scenario": "fox_ring", "algo": "bfs", "start": "nope"},
        ]:
            assert (await c.post("/api/search", json=payload)).status == 400, payload
        assert (await c.post("/api/search", data="not json")).status == 400
        assert (await c.post("/api/search", json={"scenario": "zzz", "algo": "bfs"})).status == 404

    run(go)


def test_exposure_and_search_with_exposure():
    async def go(c):
        r = await c.get("/api/exposure/fox")
        assert r.status == 200 and "score" in str(await r.json()).lower()
        assert (await c.get("/api/exposure/nope")).status == 404
        r = await c.post("/api/compare", json={"scenario": "fox", "exposure": True})
        assert r.status == 200

    run(go)


def test_image_upload_and_limits():
    async def go(c):
        form = FormData()
        form.add_field(
            "file", io.BytesIO(tiny_png()), filename="photo.png", content_type="image/png"
        )
        r = await c.post("/api/image", data=form)
        body = await r.json()
        assert r.status == 200 and body["filename"] == "photo.png"
        demo = await c.get("/api/demo-photo")
        assert demo.status == 200
        form = FormData()
        form.add_field("file", io.BytesIO(await demo.read()), filename="demo.jpg")
        info = await (await c.post("/api/image", data=form)).json()
        assert info["locations"] and info["warnings"]
        assert (await c.post("/api/image", json={})).status == 400
        report = await c.get("/api/report/fox_ring?depth=6")
        assert report.status == 200 and (await report.json())["report"]["verdict"] == "verified"
        md = await c.get("/api/report/lantern?format=md&depth=7&min_conf=0.4")
        assert (
            md.status == 200
            and "# " in await md.text()
            and "attachment" in md.headers["Content-Disposition"]
        )
        assert (await c.get("/api/report/nope")).status == 404
        assert (await c.get("/api/report/fox_ring?depth=abc")).status == 400
        page = await c.get("/report")
        assert page.status == 200 and "Print" in await page.text()

    run(go)
