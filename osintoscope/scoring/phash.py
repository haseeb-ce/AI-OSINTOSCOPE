"""Perceptual image hashing (difference hash) with Hamming distance.

Two copies of the same picture that were resized, recompressed or slightly brightened get
hashes that differ in only a few bits, while unrelated pictures differ in about half.

The hash works on a grid of grey values, so no image library is needed for the maths.
Loading a real file needs Pillow (pip install Pillow), imported only when you call
dhash_from_image().
"""

from __future__ import annotations

import math
from collections.abc import Sequence

HASH_WIDTH = 8
HASH_HEIGHT = 8
HASH_BITS = HASH_WIDTH * HASH_HEIGHT

Pixels = Sequence[Sequence[float]]  # rows of grey values (0-255)


def _area_weights(source_len: int, target_len: int) -> list[list[tuple[int, float]]]:
    """For each target cell: which source pixels it covers and how much of each (sums to 1)."""
    scale = source_len / target_len
    weights: list[list[tuple[int, float]]] = []
    for cell in range(target_len):
        low, high = cell * scale, (cell + 1) * scale
        items: list[tuple[int, float]] = []
        for index in range(math.floor(low), min(source_len, math.ceil(high))):
            overlap = min(high, index + 1) - max(low, index)
            if overlap > 1e-12:
                items.append((index, overlap))
        total = sum(weight for _, weight in items)
        weights.append([(index, weight / total) for index, weight in items])
    return weights


def resize_gray(pixels: Pixels, width: int, height: int) -> list[list[float]]:
    """Resize a grey grid by area averaging, so the same picture at any size gives the
    same thumbnail."""
    rows = len(pixels)
    if rows == 0 or len(pixels[0]) == 0:
        raise ValueError("image has no pixels")
    cols = len(pixels[0])
    if any(len(row) != cols for row in pixels):
        raise ValueError("image rows must all have the same length")
    row_weights = _area_weights(rows, height)
    col_weights = _area_weights(cols, width)
    result: list[list[float]] = []
    for row_items in row_weights:
        out_row: list[float] = []
        for col_items in col_weights:
            total = 0.0
            for r, row_weight in row_items:
                line = pixels[r]
                total += row_weight * sum(line[c] * col_weight for c, col_weight in col_items)
            out_row.append(total)
        result.append(out_row)
    return result


def dhash(pixels: Pixels) -> int:
    """64-bit difference hash: for each row of an 9x8 thumbnail, is each pixel brighter
    than its right-hand neighbour?"""
    small = resize_gray(pixels, HASH_WIDTH + 1, HASH_HEIGHT)
    value = 0
    for row in small:
        for j in range(HASH_WIDTH):
            value = (value << 1) | (1 if row[j] > row[j + 1] else 0)
    return value


def hamming(first: int, second: int) -> int:
    """Number of bits in which two hashes differ."""
    return (first ^ second).bit_count()


def hash_similarity(first: int, second: int, bits: int = HASH_BITS) -> float:
    """1.0 for identical hashes, about 0.5 for unrelated images."""
    return 1.0 - hamming(first, second) / bits


def hash_to_hex(value: int, bits: int = HASH_BITS) -> str:
    return format(value, f"0{bits // 4}x")


def hex_to_hash(text: str) -> int:
    return int(text, 16)


def dhash_from_image(path: str) -> int:
    """Hash an image file. Requires Pillow."""
    try:
        from PIL import Image
    except ImportError as exc:  # pragma: no cover - depends on the environment
        raise ImportError("Reading image files needs Pillow: python -m pip install Pillow") from exc
    with Image.open(path) as image:
        gray = image.convert("L")
        width, height = gray.size
        data = gray.tobytes()  # one byte per pixel in mode 'L'
    return dhash([list(data[row * width : (row + 1) * width]) for row in range(height)])
