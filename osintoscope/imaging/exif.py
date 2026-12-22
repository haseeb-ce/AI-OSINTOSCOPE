"""Pure-Python EXIF reader for JPEG files (no Pillow needed). Reads metadata only.
Ethics: this reports what a photo reveals about its owner (a privacy audit). No face recognition anywhere."""
from __future__ import annotations

import struct

T_MAKE, T_MODEL, T_ORIENT, T_SOFTWARE, T_DATETIME, T_ARTIST = 0x010F, 0x0110, 0x0112, 0x0131, 0x0132, 0x013B
T_WIDTH, T_HEIGHT, T_EXIF_IFD, T_GPS_IFD = 0x0100, 0x0101, 0x8769, 0x8825
T_DT_ORIG, T_PX, T_PY, T_OWNER, T_SERIAL, T_LENS = 0x9003, 0xA002, 0xA003, 0xA430, 0xA431, 0xA434
_SIZES = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 6: 1, 7: 1, 8: 2, 9: 4, 10: 8, 11: 4, 12: 8}


def detect_format(data: bytes) -> str:
    if data[:2] == b"\xff\xd8":
        return "jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:3] == b"GIF":
        return "gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return "unknown"


def _find_exif_segment(data: bytes) -> bytes | None:
    i, n = 2, len(data)
    while i + 4 <= n:
        if data[i] != 0xFF:
            break
        marker = data[i + 1]
        if marker == 0xFF:                       # fill byte
            i += 1
            continue
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        if marker in (0xDA, 0xD9):               # start of scan / end: no more metadata
            break
        (length,) = struct.unpack(">H", data[i + 2:i + 4])
        seg = data[i + 4:i + 2 + length]
        if marker == 0xE1 and seg[:6] == b"Exif\x00\x00":
            return seg[6:]
        i += 2 + length
    return None


def _read_ifd(tiff: bytes, off: int, e: str) -> dict:
    out = {}
    if off <= 0 or off + 2 > len(tiff):
        return out
    (count,) = struct.unpack_from(e + "H", tiff, off)
    for k in range(min(count, 256)):
        p = off + 2 + 12 * k
        if p + 12 > len(tiff):
            break
        tag, typ, cnt = struct.unpack_from(e + "HHI", tiff, p)
        size = _SIZES.get(typ, 0) * cnt
        if size == 0 or cnt > 10000:
            continue
        if size <= 4:
            raw = tiff[p + 8:p + 8 + size]
        else:
            (vo,) = struct.unpack_from(e + "I", tiff, p + 8)
            raw = tiff[vo:vo + size]
        if len(raw) < size:
            continue
        out[tag] = _decode(raw, typ, cnt, e)
    return out


def _decode(raw: bytes, typ: int, cnt: int, e: str):
    if typ == 2:
        return raw.split(b"\x00")[0].decode("utf-8", "replace").strip()
    if typ in (1, 7):
        return raw[0] if cnt == 1 else bytes(raw)
    fmt = {3: "H", 4: "I", 8: "h", 9: "i", 11: "f", 12: "d"}.get(typ)
    if fmt:
        vals = list(struct.unpack(e + fmt * cnt, raw))
    elif typ in (5, 10):
        f = "II" if typ == 5 else "ii"
        flat = struct.unpack(e + f[0] * (2 * cnt), raw)
        vals = [(flat[j] / flat[j + 1]) if flat[j + 1] else None for j in range(0, len(flat), 2)]
    else:
        return None
    return vals[0] if cnt == 1 else vals


def _dms(v, ref) -> float | None:
    if not isinstance(v, list) or len(v) != 3 or None in v:
        return None
    d = v[0] + v[1] / 60 + v[2] / 3600
    return -d if ref in ("S", "W") else d


def parse_exif(data: bytes) -> dict:
    """Return a dict with camera, taken, gps, size, serials and plain-language privacy warnings."""
    res = {"format": detect_format(data), "has_exif": False, "camera": {}, "taken": None, "gps": None,
           "orientation": None, "size": None, "owner": {}, "warnings": []}
    if res["format"] != "jpeg":
        res["warnings"].append(f"Not a JPEG ({res['format']}): EXIF is only read from JPEG files.")
        return res
    tiff = _find_exif_segment(data)
    if not tiff or len(tiff) < 8 or tiff[:2] not in (b"II", b"MM"):
        return res
    e = "<" if tiff[:2] == b"II" else ">"
    try:
        (magic,) = struct.unpack_from(e + "H", tiff, 2)
        (ifd0_off,) = struct.unpack_from(e + "I", tiff, 4)
        if magic != 42:
            return res
        ifd0 = _read_ifd(tiff, ifd0_off, e)
        exif = _read_ifd(tiff, ifd0.get(T_EXIF_IFD, 0), e) if isinstance(ifd0.get(T_EXIF_IFD), int) else {}
        gps = _read_ifd(tiff, ifd0.get(T_GPS_IFD, 0), e) if isinstance(ifd0.get(T_GPS_IFD), int) else {}
    except struct.error:
        return res
    res["has_exif"] = True
    cam = {"make": ifd0.get(T_MAKE), "model": ifd0.get(T_MODEL), "software": ifd0.get(T_SOFTWARE), "lens": exif.get(T_LENS)}
    res["camera"] = {k: v for k, v in cam.items() if v}
    dt = exif.get(T_DT_ORIG) or ifd0.get(T_DATETIME)
    if isinstance(dt, str) and len(dt) >= 19:
        res["taken"] = dt[:4] + "-" + dt[5:7] + "-" + dt[8:10] + "T" + dt[11:19]
    res["orientation"] = ifd0.get(T_ORIENT)
    w, h = exif.get(T_PX) or ifd0.get(T_WIDTH), exif.get(T_PY) or ifd0.get(T_HEIGHT)
    if isinstance(w, int) and isinstance(h, int):
        res["size"] = {"width": w, "height": h}
    lat, lon = _dms(gps.get(2), gps.get(1)), _dms(gps.get(4), gps.get(3))
    if lat is not None and lon is not None and abs(lat) <= 90 and abs(lon) <= 180:
        alt = gps.get(6)
        if isinstance(alt, float) and gps.get(5) == 1:
            alt = -alt
        res["gps"] = {"lat": round(lat, 6), "lon": round(lon, 6), "alt_m": round(alt, 1) if isinstance(alt, float) else None}
    owner = {"owner_name": exif.get(T_OWNER), "artist": ifd0.get(T_ARTIST), "body_serial": exif.get(T_SERIAL)}
    res["owner"] = {k: v for k, v in owner.items() if v}
    w_ = res["warnings"]
    if res["gps"]:
        w_.append("Photo contains exact GPS coordinates: anyone with the file can see where it was taken.")
    if res["taken"]:
        w_.append("Photo contains the capture date and time.")
    if res["owner"].get("body_serial"):
        w_.append("Camera serial number is embedded: it can link photos from the same camera.")
    if res["owner"].get("owner_name") or res["owner"].get("artist"):
        w_.append("Owner or artist name is embedded.")
    if res["has_exif"] and res["camera"]:
        w_.append("Camera make and model are embedded.")
    return res
