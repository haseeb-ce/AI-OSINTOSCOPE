import pytest

from osintoscope.data import list_scenarios, load_scenario_by_id, scenario_ids
from osintoscope.models import GraphError
from osintoscope.scoring.phash import hamming, hex_to_hash
from osintoscope.search import ALGORITHMS, compare, search

DOC_IP_PREFIXES = ("192.0.2.", "198.51.100.", "203.0.113.")


RESERVED = ("example.com", "example.org", "example.net")


@pytest.mark.parametrize("scenario_id", scenario_ids())
def test_scenario_is_valid_connected_and_fictional(scenario_id):
    graph = load_scenario_by_id(scenario_id)
    scenario_title = {i["id"]: i["title"] for i in list_scenarios()}[scenario_id]
    assert 20 <= graph.node_count <= 40
    assert graph.title and graph.description
    start, goal = graph.suggested["start"], graph.suggested["goal"]
    assert graph.has_node(start) and graph.has_node(goal)
    # every link carries evidence
    for edge in graph.edges():
        assert edge.evidence, edge.id
    # every node can be reached from the start (ignoring direction)
    seen, todo = {start}, [start]
    while todo:
        node = todo.pop()
        for edge in graph.edges():
            if node in (edge.source, edge.target):
                other = edge.other_end(node)
                if other not in seen:
                    seen.add(other)
                    todo.append(other)
    assert seen == {node.id for node in graph.nodes()}
    # fictional-data guard: reserved domains and documentation IP ranges only
    for node in graph.nodes():
        if node.type in ("domain", "email"):
            host = node.label.split("@")[-1]
            ok = host in RESERVED or host.endswith((".example", *("." + r for r in RESERVED)))
            assert ok, node.label
        elif node.type == "ip":
            assert node.label.startswith(DOC_IP_PREFIXES), node.label
        elif node.type in ("person", "org"):
            marked = node.label + " " + str(node.attrs.get("note", ""))
            assert "fictional" in (marked + " " + scenario_title).lower(), node.label


def test_loader_and_summaries():
    summaries = {item["id"]: item for item in list_scenarios()}
    assert summaries["fox_ring"]["nodes"] == 29
    assert summaries["fox_ring"]["edges"] == 36
    assert summaries["fox_ring"]["suggested"]["goal"] == "ip:203.0.113.7"
    for bad in ["../etc/passwd", "", "Fox Ring", "missing_one", None]:
        with pytest.raises(GraphError):
            load_scenario_by_id(bad)


# ---- fox_ring is built so the algorithms disagree --------------------------------------

START, GOAL = "handle:dark_fox_99", "ip:203.0.113.7"
WEAK = ["handle:dark_fox_99", "domain:decoy-news.example", "ip:203.0.113.7"]
MEDIUM = [
    "handle:dark_fox_99",
    "handle:foxlab_admin",
    "domain:blog.foxlab.example",
    "ip:203.0.113.7",
]
STRONG = [
    "handle:dark_fox_99",
    "handle:darkfox99",
    "domain:foxlab.example",
    "domain:mail.foxlab.example",
    "ip:203.0.113.7",
]
TRAP = {
    "image:avatar_fox",
    "image:avatar_fox_copy",
    "handle:rowan_gram",
    "email:rowan.v@mailbox.example",
    "person:rowan_vale",
    "location:porto",
}


def by_algo(**kwargs):
    graph = load_scenario_by_id("fox_ring")
    return {r.algo: r for r in compare(graph, START, GOAL, **kwargs)}


def test_fox_ring_algorithms_disagree():
    r = by_algo(max_depth=6)
    assert r["bfs"].path == WEAK and r["bfs"].path_confidence == pytest.approx(0.09)
    assert r["iddfs"].path == WEAK
    assert r["dfs"].path == MEDIUM and r["dfs"].path_confidence == pytest.approx(0.357)
    assert r["ucs"].path == STRONG and r["ucs"].path_confidence == pytest.approx(0.788, abs=1e-3)
    assert r["best_first"].path == STRONG
    # DFS wanders into the look-alike dead end first; BFS barely expands anything
    assert r["bfs"].nodes_expanded < r["iddfs"].nodes_expanded < r["dfs"].nodes_expanded
    assert r["best_first"].nodes_expanded < r["ucs"].nodes_expanded
    dfs_expanded = {e["node"] for e in r["dfs"].trace if e["event"] == "expand"}
    assert {"image:avatar_fox", "person:rowan_vale"} <= dfs_expanded
    for result in r.values():
        assert not TRAP & set(result.path)


def test_fox_ring_confidence_threshold_removes_the_weak_shortcut():
    for threshold in (0.4, 0.5):
        r = by_algo(max_depth=6, min_conf=threshold)
        assert r["bfs"].path == MEDIUM
        assert r["iddfs"].path == MEDIUM
        assert r["ucs"].path == STRONG


def test_fox_ring_hop_limit():
    graph = load_scenario_by_id("fox_ring")
    for algo in ALGORITHMS:
        assert search(graph, START, GOAL, algo, max_depth=2).path == WEAK
        assert search(graph, START, GOAL, algo, max_depth=1).found is False
    assert search(graph, START, GOAL, "ucs", max_depth=3).path == MEDIUM


def test_fox_ring_has_noise_for_the_threshold_to_remove():
    graph = load_scenario_by_id("fox_ring")
    assert sum(edge.confidence < 0.4 for edge in graph.edges()) >= 5


def test_fox_ring_avatar_hashes_are_near_duplicates():
    graph = load_scenario_by_id("fox_ring")
    first = hex_to_hash(graph.node("image:avatar_fox").attrs["dhash"])
    second = hex_to_hash(graph.node("image:avatar_fox_copy").attrs["dhash"])
    assert hamming(first, second) <= 8
