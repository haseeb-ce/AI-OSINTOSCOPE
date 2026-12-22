"""Checks that data/scenarios/fox.json follows the HANDOFF contract and really demos the algorithms.
Self-contained: uses tiny search helpers below, not Chat A's code."""
import heapq
import json
import math
from collections import deque
from itertools import pairwise
from pathlib import Path

PATH = Path(__file__).resolve().parents[2] / "osintoscope" / "data" / "scenarios" / "fox.json"
NODE_TYPES = {"handle", "domain", "ip", "email", "person", "image", "org", "location", "breach"}
KINDS = {"bio_link", "same_handle", "shared_host", "cert_overlap", "text_similar", "image_match", "exposure"}
SC = json.loads(PATH.read_text(encoding="utf-8"))
START, GOAL = SC["suggested"]["start"], SC["suggested"]["goal"]


def adj(min_conf=0.0):
    a = {n["id"]: [] for n in SC["nodes"]}
    for e in SC["edges"]:                      # file order = neighbour order
        if e["confidence"] >= min_conf:
            a[e["source"]].append((e["target"], e["confidence"]))
            a[e["target"]].append((e["source"], e["confidence"]))
    return a


def bfs(min_conf):
    a, q, prev = adj(min_conf), deque([START]), {START: None}
    while q:
        u = q.popleft()
        if u == GOAL:
            break
        for v, _ in a[u]:
            if v not in prev:
                prev[v] = u
                q.append(v)
    return path(prev)


def dfs(min_conf, max_depth=6):
    a, prev = adj(min_conf), {START: None}

    def go(u, d):
        if u == GOAL:
            return True
        if d == max_depth:
            return False
        for v, _ in a[u]:
            if v not in prev:
                prev[v] = u
                if go(v, d + 1):
                    return True
        return False
    go(START, 0)
    return path(prev)


def ucs(min_conf):
    a, best, prev, h = adj(min_conf), {START: 0.0}, {START: None}, [(0.0, START)]
    while h:
        c, u = heapq.heappop(h)
        if u == GOAL:
            break
        if c > best[u]:
            continue
        for v, conf in a[u]:
            nc = c - math.log(conf)
            if nc < best.get(v, 1e9):
                best[v], prev[v] = nc, u
                heapq.heappush(h, (nc, v))
    return path(prev)


def path(prev):
    if GOAL not in prev:
        return None
    p, u = [], GOAL
    while u is not None:
        p.append(u)
        u = prev[u]
    return p[::-1]


def conf(p):
    cmap = {frozenset((e["source"], e["target"])): e["confidence"] for e in SC["edges"]}
    return math.prod(cmap[frozenset(x)] for x in pairwise(p))


def test_contract():
    ids = [n["id"] for n in SC["nodes"]]
    assert len(ids) == len(set(ids)) and 22 <= len(ids) <= 28
    for n in SC["nodes"]:
        assert n["type"] in NODE_TYPES and n["id"].startswith(n["type"] + ":") and n["label"]
    eids = [e["id"] for e in SC["edges"]]
    assert len(eids) == len(set(eids))
    for e in SC["edges"]:
        assert e["source"] in ids and e["target"] in ids and e["source"] != e["target"]
        assert e["kind"] in KINDS and 0 < e["confidence"] <= 1
        assert e["evidence"] and all({"label", "source", "detail"} <= set(x) for x in e["evidence"])
    assert START in ids and GOAL in ids


def test_fictional_only():
    text = json.dumps(SC)
    assert "example." in text
    for e in SC["edges"]:
        assert e["evidence"][0]["source"] == "scenario:fox"


def test_has_weak_edges_and_cycle():
    assert sum(e["confidence"] < 0.4 for e in SC["edges"]) >= 3
    a = adj(0.4)
    # cycle check: edges >= nodes - components means a cycle exists
    comps, seen = 0, set()
    for n in a:
        if n not in seen:
            comps += 1
            stack = [n]
            while stack:
                u = stack.pop()
                if u not in seen:
                    seen.add(u)
                    stack.extend(v for v, _ in a[u])
    n_edges = sum(len(v) for v in a.values()) // 2
    assert n_edges > len(a) - comps


def test_algorithms_give_different_answers():
    p_bfs0, p_bfs, p_dfs, p_ucs = bfs(0.0), bfs(0.4), dfs(0.4), ucs(0.4)
    assert len(p_bfs0) - 1 == 1                       # weak shortcut when unfiltered
    assert len(p_bfs) - 1 == 2                        # short but only ~0.31 confident
    assert len(p_ucs) - 1 == 4 and conf(p_ucs) > 0.6  # long but most confident
    assert p_dfs != p_ucs and p_dfs != p_bfs          # DFS wanders into a third answer
    assert conf(p_ucs) > conf(p_dfs) and conf(p_ucs) > conf(p_bfs)


def test_threshold_changes_bfs():
    assert bfs(0.55) != bfs(0.4)                      # 0.52 edge removed
    assert len(bfs(0.55)) - 1 == 3


def test_trap_is_dead_end():
    trap = {"handle:fox_trader_77", "email:fox.trader@example.net", "domain:cheapdeals.example.net",
            "ip:198.51.100.7", "org:greenbyte_hosting", "person:liam_dekker", "location:utrecht",
            "breach:cryptoforum_2021"}
    for algo in (bfs(0.4), dfs(0.4), ucs(0.4)):
        assert not (trap & set(algo))
