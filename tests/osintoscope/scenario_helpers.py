"""Tiny reference searches used only to prove scenario design (not Chat A's code)."""
import heapq
import json
import math
from collections import deque
from itertools import pairwise
from pathlib import Path

SCEN = Path(__file__).resolve().parents[2] / "osintoscope" / "data" / "scenarios"
NODE_TYPES = {"handle", "domain", "ip", "email", "person", "image", "org", "location", "breach"}
KINDS = {"bio_link", "same_handle", "shared_host", "cert_overlap", "text_similar", "image_match", "exposure"}


def load(name):
    return json.loads((SCEN / f"{name}.json").read_text(encoding="utf-8"))


def check_contract(sc):
    ids = [n["id"] for n in sc["nodes"]]
    assert len(ids) == len(set(ids))
    for n in sc["nodes"]:
        assert n["type"] in NODE_TYPES and n["id"].startswith(n["type"] + ":") and n["label"]
    eids = [e["id"] for e in sc["edges"]]
    assert len(eids) == len(set(eids))
    for e in sc["edges"]:
        assert e["source"] in ids and e["target"] in ids and e["source"] != e["target"]
        assert e["kind"] in KINDS and 0 < e["confidence"] <= 1
        assert e["evidence"] and all({"label", "source", "detail"} <= set(x) for x in e["evidence"])
    assert sc["suggested"]["start"] in ids and sc["suggested"]["goal"] in ids


def adj(sc, min_conf=0.0):
    a = {n["id"]: [] for n in sc["nodes"]}
    for e in sc["edges"]:
        if e["confidence"] >= min_conf:
            a[e["source"]].append((e["target"], e["confidence"]))
            a[e["target"]].append((e["source"], e["confidence"]))
    return a


def _path(prev, goal):
    if goal not in prev:
        return None
    p, u = [], goal
    while u is not None:
        p.append(u)
        u = prev[u]
    return p[::-1]


def bfs(sc, min_conf=0.0, max_depth=6):
    s, g, a = sc["suggested"]["start"], sc["suggested"]["goal"], adj(sc, min_conf)
    q, prev, depth = deque([s]), {s: None}, {s: 0}
    while q:
        u = q.popleft()
        if u == g:
            break
        if depth[u] == max_depth:
            continue
        for v, _ in a[u]:
            if v not in prev:
                prev[v], depth[v] = u, depth[u] + 1
                q.append(v)
    return _path(prev, g)


def dfs(sc, min_conf=0.0, max_depth=6):
    s, g, a = sc["suggested"]["start"], sc["suggested"]["goal"], adj(sc, min_conf)
    prev = {s: None}

    def go(u, d):
        if u == g:
            return True
        if d == max_depth:
            return False
        for v, _ in a[u]:
            if v not in prev:
                prev[v] = u
                if go(v, d + 1):
                    return True
        return False
    go(s, 0)
    return _path(prev, g)


def ucs(sc, min_conf=0.0, max_depth=6):
    s, g, a = sc["suggested"]["start"], sc["suggested"]["goal"], adj(sc, min_conf)
    best, prev, h = {(s, 0): 0.0}, {(s, 0): None}, [(0.0, s, 0)]
    while h:
        c, u, d = heapq.heappop(h)
        if u == g:
            p, k = [], (u, d)
            while k is not None:
                p.append(k[0])
                k = prev[k]
            return p[::-1]
        if c > best[(u, d)] or d == max_depth:
            continue
        for v, conf in a[u]:
            nc, k = c - math.log(conf), (v, d + 1)
            if nc < best.get(k, 1e18):
                best[k], prev[k] = nc, (u, d)
                heapq.heappush(h, (nc, v, d + 1))
    return None


def conf(sc, p):
    m = {frozenset((e["source"], e["target"])): e["confidence"] for e in sc["edges"]}
    return math.prod(m[frozenset(x)] for x in pairwise(p))
