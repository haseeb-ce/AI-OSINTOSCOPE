"""Convert a SNOOP case (JSON) into an AI-OSINTOSCOPE scenario dict (HANDOFF section 4 contract).

IMPORTANT: written WITHOUT seeing SNOOP's real case file (GitHub blocked automated reads of snoop/).
So it is deliberately tolerant: it walks the whole case, treats every dict that has a "url" (or "link")
as a search/result record, and reads optional fields title, snippet, confidence/score from it.
Once we have a real case.json, tighten `_records()` and `_target()` to the real keys.

Pure standard library. No network access. Does not modify snoop/.
Use only on your own footprint or consented audits: the output contains real data.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from urllib.parse import urlparse

PLATFORMS = {"github.com", "twitter.com", "x.com", "instagram.com", "linkedin.com", "reddit.com",
             "youtube.com", "facebook.com", "tiktok.com", "medium.com", "gitlab.com", "mastodon.social",
             "stackoverflow.com", "pinterest.com", "twitch.tv", "t.me", "telegram.me"}
_SKIP_SEGS = {"in", "u", "user", "users", "people", "profile", "channel", "c", "pub"}
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
_URL = re.compile(r"https?://[^\s)\]>\"'<]+")
_TEXT_KEYS = ("title", "snippet", "text", "description", "summary", "content", "bio")


def load_case(path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_") or "unknown"


def _target(case: dict) -> str:
    for k in ("target", "subject", "name", "query", "person"):
        v = case.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip()
        if isinstance(v, dict):
            for kk in ("name", "label", "value"):
                if isinstance(v.get(kk), str) and v[kk].strip():
                    return v[kk].strip()
    return "Unknown Subject"


def _records(obj):
    """Yield every dict that looks like a result record (has a string url/link)."""
    if isinstance(obj, dict):
        if isinstance(obj.get("url") or obj.get("link"), str):
            yield obj
        for v in obj.values():
            yield from _records(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _records(v)


def _conf(rec: dict, default: float) -> float:
    for k in ("confidence", "score", "match_score", "relevance"):
        v = rec.get(k)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            v = float(v)
            if v > 1:
                v /= 100.0
            if 0 < v <= 1:
                return v
    return default


def _host(url: str) -> str:
    h = (urlparse(url).hostname or "").lower()
    return h.removeprefix("www.")


def _handle_from_url(url: str) -> str:
    segs = [s for s in urlparse(url).path.split("/") if s]
    while segs and segs[0].lower() in _SKIP_SEGS:
        segs.pop(0)
    return segs[0].lstrip("@").lower() if segs else ""


def _name_match(handle: str, target: str) -> bool:
    toks = re.findall(r"[a-z]+", target.lower())
    h = re.sub(r"[^a-z0-9]", "", handle.lower())
    if not toks or not h:
        return False
    if len(toks) == 1:
        return toks[0] in h
    f, l = toks[0], toks[-1]
    return any(c in h for c in (f + l, f[0] + l, l + f, l + f[0]))


class _Builder:
    def __init__(self, sid: str):
        self.sid, self.nodes, self.links = sid, {}, {}

    def node(self, nid, ntype, label, **attrs):
        self.nodes.setdefault(nid, {"id": nid, "type": ntype, "label": label, "attrs": attrs})
        return nid

    def link(self, a, b, kind, c, label, detail):
        if a == b:
            return
        c = min(max(c, 0.01), 0.99)
        slot = self.links.setdefault((frozenset((a, b)), kind), {"s": a, "t": b, "confs": [], "ev": []})
        slot["confs"].append(c)
        slot["ev"].append({"label": label, "source": f"snoop:{self.sid}", "detail": detail})

    def edges(self):
        out = []
        for i, slot in enumerate(self.links.values(), 1):
            noisy_or = 1 - math.prod(1 - c for c in slot["confs"])      # contract formula
            kind = next(k for (pair, k), v in self.links.items() if v is slot)
            out.append({"id": f"e{i:02d}", "source": slot["s"], "target": slot["t"], "kind": kind,
                        "confidence": round(min(noisy_or, 0.99), 3), "evidence": slot["ev"]})
        return out


def case_to_scenario(case: dict, scenario_id: str | None = None, default_conf: float = 0.5) -> dict:
    target = _target(case)
    sid = scenario_id or f"snoop-{_slug(target)}"
    b = _Builder(sid)
    person = b.node(f"person:{_slug(target)}", "person", target, role="investigation target")
    seen_emails, found = {}, 0

    for rec in _records(case):
        url = rec.get("url") or rec.get("link")
        host = _host(url)
        if not host:
            continue
        found += 1
        c = _conf(rec, default_conf)
        title = str(rec.get("title") or rec.get("platform") or "Result")[:80]
        text = " ".join(str(rec.get(k, "")) for k in _TEXT_KEYS)
        detail = f"{url} {str(rec.get('snippet') or '')[:160]}".strip()

        if host in PLATFORMS:
            handle = _handle_from_url(url)
            if not handle:
                continue
            anchor = b.node(f"handle:{handle}", "handle", handle, platform=host, url=url)
            same = _name_match(handle, target)
            b.link(person, anchor, "same_handle" if same else "text_similar", c if same else c * 0.6,
                   title, detail)
        else:
            anchor = b.node(f"domain:{host}", "domain", host, url=url)
            b.link(person, anchor, "bio_link", c, title, detail)

        for m in _EMAIL.findall(text):
            e = b.node(f"email:{m.lower()}", "email", m.lower())
            seen_emails[e] = m.split("@", 1)[1].lower()
            b.link(anchor, e, "bio_link", c * 0.9, f"Email in: {title}", detail)
        for u in _URL.findall(text):
            h2 = _host(u)
            if not h2 or h2 == host:
                continue
            if h2 in PLATFORMS:
                hd = _handle_from_url(u)
                if hd:
                    b.link(anchor, b.node(f"handle:{hd}", "handle", hd, platform=h2, url=u), "bio_link",
                           c * 0.8, f"Link in: {title}", detail)
            else:
                b.link(anchor, b.node(f"domain:{h2}", "domain", h2, url=u), "bio_link", c * 0.8,
                       f"Link in: {title}", detail)

    if not found:
        raise ValueError("no result records (dicts with a 'url') found in this case")
    for e, dom in seen_emails.items():                         # email -> its own domain, if we have it
        d = f"domain:{dom}"
        if d in b.nodes:
            b.link(e, d, "bio_link", 0.6, "Email belongs to domain", f"{e} is on {dom}")

    others = [n for n in b.nodes if n != person]
    return {"id": sid, "title": f"SNOOP case: {target}",
            "description": "Converted from a SNOOP case. Contains real public data: keep out of git unless it is your own footprint.",
            "nodes": list(b.nodes.values()), "edges": b.edges(),
            "suggested": {"start": person, "goal": others[-1] if others else person}}


def convert_file(case_path, out_path=None, scenario_id: str | None = None) -> dict:
    sc = case_to_scenario(load_case(case_path), scenario_id)
    if out_path:
        Path(out_path).write_text(json.dumps(sc, indent=2, ensure_ascii=False), encoding="utf-8")
    return sc
