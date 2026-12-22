"""Build a FICTIONAL demo photo with fake EXIF (camera, time, GPS) for demos and tests.
Pure Python writer for the metadata; draws a simple picture too when Pillow is installed."""
from __future__ import annotations

import io
import struct

ROTTERDAM = (51.9225, 4.4792)


def _asc(s):
    return (2, len(s.encode()) + 1, s.encode() + b"\x00")


def _rat(vals):
    return (5, len(vals), b"".join(struct.pack("<II", n, d) for n, d in vals))


def _ifd(entries, start):
    entries = sorted(entries, key=lambda t: t[0])
    n = len(entries)
    blob, off, rows = b"", start + 2 + 12 * n + 4, b""
    for tag, (typ, cnt, data) in entries:
        if len(data) <= 4:
            val = data.ljust(4, b"\x00")
        else:
            val = struct.pack("<I", off)
            blob += data + (b"\x00" if len(data) % 2 else b"")
            off += len(data) + (len(data) % 2)
        rows += struct.pack("<HHI", tag, typ, cnt) + val
    return struct.pack("<H", n) + rows + b"\x00\x00\x00\x00" + blob


def _dms(deg):
    deg = abs(deg)
    d = int(deg)
    m = int((deg - d) * 60)
    s = round(((deg - d) * 60 - m) * 60 * 10000)
    return _rat([(d, 1), (m, 1), (s, 10000)])


def build_exif(make="ExampleCam", model="X1 (fictional)", taken="2024-05-03 14:22:10", gps=ROTTERDAM,
               serial="FICT-0001", owner="Mara V. (fictional)", software="ExamplePhoto 1.0", size=(320, 240)) -> bytes:
    short = lambda v: (3, 1, struct.pack("<H", v))
    long_ = lambda v: (4, 1, struct.pack("<I", v))
    exif_e = [(0x9003, _asc(taken)), (0xA002, long_(size[0])), (0xA003, long_(size[1])), (0xA431, _asc(serial)), (0xA430, _asc(owner))]
    gps_e = []
    if gps:
        lat, lon = gps
        gps_e = [(1, _asc("N" if lat >= 0 else "S")), (2, _dms(lat)), (3, _asc("E" if lon >= 0 else "W")), (4, _dms(lon))]
    ifd0 = [(0x010F, _asc(make)), (0x0110, _asc(model)), (0x0112, short(1)), (0x0131, _asc(software)), (0x8769, long_(0))]
    if gps_e:
        ifd0.append((0x8825, long_(0)))
    l0, le = len(_ifd(ifd0, 0)), len(_ifd(exif_e, 0))
    exif_at, gps_at = 8 + l0, 8 + l0 + le
    ifd0 = [(t, long_(exif_at)) if t == 0x8769 else (t, long_(gps_at)) if t == 0x8825 else (t, v) for t, v in ifd0]
    tiff = b"II" + struct.pack("<HI", 42, 8) + _ifd(ifd0, 8) + _ifd(exif_e, exif_at) + (_ifd(gps_e, gps_at) if gps_e else b"")
    return b"Exif\x00\x00" + tiff


def make_demo_photo(**kw) -> bytes:
    """JPEG bytes with fake EXIF. Real pixels if Pillow is installed, otherwise a metadata-only JPEG."""
    exif = build_exif(**kw)
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        app1 = b"\xff\xe1" + struct.pack(">H", len(exif) + 2) + exif
        return b"\xff\xd8" + app1 + b"\xff\xd9"
    im = Image.new("RGB", (320, 240))
    px = im.load()
    for y in range(240):
        for x in range(320):
            px[x, y] = (x * 255 // 319, y * 255 // 239, 128)
    d = ImageDraw.Draw(im)
    d.rectangle((60, 60, 260, 180), outline=(255, 255, 255), width=4)
    d.text((80, 110), "FICTIONAL DEMO BADGE", fill=(255, 255, 255))
    buf = io.BytesIO()
    im.save(buf, "JPEG", exif=exif, quality=90)
    return buf.getvalue()
