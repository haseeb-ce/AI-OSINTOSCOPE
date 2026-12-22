"""Perceptual 'difference hash' (dhash) for finding near-duplicate images.
The maths is pure Python and works on a grid of grey values; loading an image file needs Pillow (optional)."""
from __future__ import annotations

import io


class ImageSupportMissing(RuntimeError):
    pass


def _resize_gray(m: list[list[float]], w: int, h: int) -> list[list[float]]:
    """Box-average resize of a grey matrix (rows of numbers) to h rows and w columns."""
    sh, sw = len(m), len(m[0])
    out = []
    for r in range(h):
        y0, y1 = r * sh // h, max((r + 1) * sh // h, r * sh // h + 1)
        row = []
        for c in range(w):
            x0, x1 = c * sw // w, max((c + 1) * sw // w, c * sw // w + 1)
            cells = [m[y][x] for y in range(y0, y1) for x in range(x0, x1)]
            row.append(sum(cells) / len(cells))
        out.append(row)
    return out


def dhash_from_gray(m: list[list[float]], size: int = 8) -> str:
    """64-bit dhash as 16 hex chars: compare each pixel with its right neighbour on a (size+1) x size grid."""
    if not m or not m[0]:
        raise ValueError("empty image")
    g = _resize_gray(m, size + 1, size)
    bits = 0
    for row in g:
        for x in range(size):
            bits = (bits << 1) | (1 if row[x] > row[x + 1] else 0)
    return f"{bits:0{size * size // 4}x}"


def hamming(a: str, b: str) -> int:
    if len(a) != len(b):
        raise ValueError("hashes must have the same length")
    return (int(a, 16) ^ int(b, 16)).bit_count()


def similarity(a: str, b: str) -> float:
    """1.0 = identical, about 0.5 = unrelated. Matches the 'image_match' edge confidence idea."""
    return 1 - hamming(a, b) / (len(a) * 4)


def load_gray(data: bytes) -> list[list[int]]:
    try:
        from PIL import Image
    except ImportError as exc:                                  # pragma: no cover - depends on the machine
        raise ImageSupportMissing("Pillow is not installed (pip install pillow); image hashing is unavailable.") from exc
    with Image.open(io.BytesIO(data)) as im:
        im = im.convert("L")
        im.thumbnail((256, 256))
        w, h = im.size
        px = im.tobytes()
        return [list(px[y * w:(y + 1) * w]) for y in range(h)]


def dhash_bytes(data: bytes) -> str:
    return dhash_from_gray(load_gray(data))
