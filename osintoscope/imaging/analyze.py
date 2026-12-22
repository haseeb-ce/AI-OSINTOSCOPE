"""One call for POST /api/image: bytes in, everything we can say about the photo out."""
from __future__ import annotations

import re

from .exif import parse_exif
from .geo import location_candidates
from .hashing import ImageSupportMissing, dhash_bytes
from .ocr import extract_text

MAX_BYTES = 25 * 1024 * 1024


def analyze_image(data: bytes, filename: str | None = None) -> dict:
    if not data:
        raise ValueError("empty file")
    if len(data) > MAX_BYTES:
        raise ValueError("image larger than 25 MB")
    name = re.sub(r"[^A-Za-z0-9._-]", "_", (filename or "upload.jpg").split("/")[-1].split("\\")[-1])[:80] or "upload.jpg"
    exif = parse_exif(data)
    ocr = extract_text(data)
    try:
        dh, hash_note = dhash_bytes(data), "ok"
    except ImageSupportMissing as exc:
        dh, hash_note = None, str(exc)
    except Exception:
        dh, hash_note = None, "could not decode the image"
    locations = location_candidates(exif, ocr["text"])
    attrs = {k: v for k, v in {"phash": dh, "taken": exif["taken"], "size": exif["size"]}.items() if v}
    return {"filename": name, "format": exif["format"], "metadata": exif,
            "hash": {"dhash": dh, "note": hash_note}, "text": ocr, "locations": locations,
            "warnings": exif["warnings"],
            "node": {"id": f"image:{name}", "type": "image", "label": name, "attrs": attrs}}
