import json

import scenario_helpers as h

SC = h.load("lantern")


def test_contract_and_fictional():
    h.check_contract(SC)
    assert 28 <= len(SC["nodes"]) <= 32
    assert all(e["evidence"][0]["source"] == "scenario:lantern" for e in SC["edges"])
    assert "example." in json.dumps(SC)


def test_has_hub_and_weak_edges():
    a = h.adj(SC)
    assert len(a["ip:192.0.2.10"]) >= 9                        # hub with high branching
    assert sum(e["confidence"] < 0.4 for e in SC["edges"]) >= 3


def test_threshold_and_depth_change_answers():
    p0 = h.bfs(SC, 0.0)
    assert len(p0) - 1 == 2                                    # weak shortcut when unfiltered
    p4 = h.bfs(SC, 0.4)
    assert len(p4) - 1 == 3 and 0.2 < h.conf(SC, p4) < 0.23    # via the hub
    assert h.bfs(SC, 0.7, max_depth=6) is None                 # hub pruned, chain too deep
    deep = h.bfs(SC, 0.7, max_depth=8)
    assert len(deep) - 1 == 7 and h.conf(SC, deep) > 0.69      # strong 7-hop chain


def test_ucs_depends_on_depth_limit():
    shallow, deep = h.ucs(SC, 0.4, 6), h.ucs(SC, 0.4, 8)
    assert len(shallow) - 1 == 4                               # best answer reachable within depth 6
    assert len(deep) - 1 == 7 and h.conf(SC, deep) > 3 * h.conf(SC, shallow)


def test_dfs_is_different_and_worse():
    d = h.dfs(SC, 0.4, 6)
    assert d is not None and d != h.bfs(SC, 0.4) and d != h.ucs(SC, 0.4, 8)
    assert h.conf(SC, d) < h.conf(SC, h.ucs(SC, 0.4, 8))
