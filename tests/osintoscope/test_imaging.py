import io
import struct

import pytest

from osintoscope.imaging import analyze, geo, hashing, ocr
from osintoscope.imaging.analyze import analyze_image
from osintoscope.imaging.demo import build_exif, make_demo_photo
from osintoscope.imaging.exif import parse_exif


def jpeg_with(exif: bytes) -> bytes:
    return b"\xff\xd8" + b"\xff\xe1" + struct.pack(">H", len(exif) + 2) + exif + b"\xff\xd9"


def test_exif_roundtrip():
    r = parse_exif(jpeg_with(build_exif()))
    assert r["has_exif"] and r["camera"]["make"] == "ExampleCam" and r["taken"] == "2024-05-03T14:22:10"
    assert r["gps"]["lat"] == pytest.approx(51.9225, abs=1e-4) and r["gps"]["lon"] == pytest.approx(4.4792, abs=1e-4)
    assert r["owner"]["body_serial"] == "FICT-0001" and r["size"] == {"width": 320, "height": 240}
    assert r["orientation"] == 1 and len(r["warnings"]) == 5


def test_exif_southern_western_hemisphere_and_no_gps():
    r = parse_exif(jpeg_with(build_exif(gps=(-33.8688, -70.6693))))
    assert r["gps"]["lat"] < 0 and r["gps"]["lon"] < 0
    r = parse_exif(jpeg_with(build_exif(gps=None)))
    assert r["gps"] is None and not any("GPS" in w for w in r["warnings"])


def test_exif_edge_cases_never_crash():
    assert parse_exif(b"\xff\xd8\xff\xd9")["has_exif"] is False
    png = parse_exif(b"\x89PNG\r\n\x1a\n" + b"0" * 20)
    assert png["format"] == "png" and not png["has_exif"] and png["warnings"]
    assert parse_exif(b"hello")["format"] == "unknown"
    good = jpeg_with(build_exif())
    for cut in range(2, len(good), 7):                                # truncated files
        parse_exif(good[:cut])
    for pos in range(12, len(good), 5):                               # corrupted bytes
        bad = bytearray(good)
        bad[pos] ^= 0xFF
        parse_exif(bytes(bad))


def test_geo():
    assert geo.haversine_km(51.9225, 4.4792, 52.0907, 5.1214) == pytest.approx(48, abs=4)    # Rotterdam-Utrecht
    assert geo.nearest_places(51.93, 4.48, 1)[0]["name"] == "Rotterdam"
    assert {p["name"] for p in geo.find_places_in_text("Flight from São Paulo to lisbon via LISBON")} == {"Lisbon", "Sao Paulo"}
    exif = parse_exif(jpeg_with(build_exif()))
    c = geo.location_candidates(exif, "Welcome to Lisbon conference")
    assert [x["source"] for x in c] == ["exif_gps", "text"] and c[0]["label"] == "Rotterdam, NL" and c[0]["confidence"] > c[1]["confidence"]
    far = geo.location_candidates({"gps": {"lat": -60.0, "lon": 100.0}})
    assert far[0]["label"] == "-60.0, 100.0"                           # nothing close: show coordinates
    assert geo.location_candidates(None, "") == []


def grad(w=32, h=32, f=lambda x, y: x * 8):
    return [[f(x, y) for x in range(w)] for y in range(h)]


def test_dhash():
    a = hashing.dhash_from_gray(grad(f=lambda x, y: x * 7 + (y % 5)))
    assert len(a) == 16 and hashing.hamming(a, a) == 0 and hashing.similarity(a, a) == 1.0
    brighter = hashing.dhash_from_gray(grad(f=lambda x, y: x * 7 + (y % 5) + 20))
    assert hashing.hamming(a, brighter) == 0                            # brightness change keeps the hash
    flipped = hashing.dhash_from_gray(grad(f=lambda x, y: (31 - x) * 7 + (y % 5)))
    assert hashing.hamming(a, flipped) > 32                             # mirror image looks very different
    with pytest.raises(ValueError):
        hashing.hamming("ab", "abcd")
    with pytest.raises(ValueError):
        hashing.dhash_from_gray([])


def test_dhash_real_images_need_pillow():
    pytest.importorskip("PIL")
    from PIL import Image
    photo = make_demo_photo()
    again = io.BytesIO()
    Image.open(io.BytesIO(photo)).save(again, "JPEG", quality=40)       # re-compressed copy
    small = io.BytesIO()
    Image.open(io.BytesIO(photo)).resize((160, 120)).save(small, "JPEG")
    h0 = hashing.dhash_bytes(photo)
    assert hashing.hamming(h0, hashing.dhash_bytes(again.getvalue())) <= 6
    assert hashing.hamming(h0, hashing.dhash_bytes(small.getvalue())) <= 6


def test_ocr_unavailable_is_graceful(monkeypatch):
    monkeypatch.setattr(ocr, "ocr_available", lambda: False)
    r = ocr.extract_text(b"anything")
    assert r["available"] is False and r["text"] == "" and "not available" in r["note"]


def test_analyze_image(monkeypatch):
    monkeypatch.setattr(analyze, "extract_text", lambda d: {"available": False, "text": "", "note": "x"})
    r = analyze_image(make_demo_photo(), "../../my badge.jpg")
    assert r["filename"] == "my_badge.jpg" and r["node"]["id"] == "image:my_badge.jpg" and r["node"]["type"] == "image"
    assert r["locations"][0]["label"] == "Rotterdam, NL" and len(r["warnings"]) == 5
    assert r["metadata"]["gps"] and "text" in r and set(r) >= {"hash", "node", "format"}
    with pytest.raises(ValueError):
        analyze_image(b"")
    monkeypatch.setattr(analyze, "MAX_BYTES", 10)
    with pytest.raises(ValueError):
        analyze_image(b"x" * 11)


def test_analyze_without_pillow(monkeypatch):
    def boom(_):
        raise hashing.ImageSupportMissing("Pillow is not installed")
    monkeypatch.setattr(analyze, "dhash_bytes", boom)
    monkeypatch.setattr(analyze, "extract_text", lambda d: {"available": False, "text": "", "note": "x"})
    r = analyze_image(make_demo_photo())
    assert r["hash"]["dhash"] is None and "Pillow" in r["hash"]["note"] and r["metadata"]["has_exif"]
    assert "phash" not in r["node"]["attrs"]


def test_demo_photo_matches_scenario_location():
    import scenario_helpers as h
    r = parse_exif(make_demo_photo())
    ro = next(n for n in h.load("fox")["nodes"] if n["id"] == "location:rotterdam")["attrs"]
    assert geo.haversine_km(r["gps"]["lat"], r["gps"]["lon"], ro["lat"], ro["lon"]) < 1
