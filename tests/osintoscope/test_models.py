import json
import math

import pytest

from osintoscope.models import (
    Edge,
    Graph,
    GraphError,
    Node,
    SearchResult,
    load_scenario,
    trace_event,
)


def make_graph() -> Graph:
    g = Graph(id="t", title="Test", suggested={"start": "handle:a", "goal": "ip:z"})
    for node_id, kind in [
        ("handle:a", "handle"),
        ("domain:b", "domain"),
        ("email:c", "email"),
        ("ip:z", "ip"),
    ]:
        g.add_node(Node(node_id, kind, node_id.split(":")[1]))
    evidence = [{"label": "bio", "source": "s"}]
    g.add_edge(Edge("e1", "handle:a", "domain:b", "bio_link", 0.9, evidence))
    g.add_edge(Edge("e2", "handle:a", "email:c", "same_handle", 0.3))
    g.add_edge(Edge("e3", "domain:b", "ip:z", "shared_host", 0.5))
    g.add_edge(Edge("e4", "email:c", "ip:z", "exposure", 0.8, directed=True))
    return g


def test_node_validation():
    with pytest.raises(GraphError):
        Node("", "handle", "x")
    with pytest.raises(GraphError):
        Node("n", "spaceship", "x")
    assert Node("n", "handle", "").label == "n"


@pytest.mark.parametrize("bad", [0, 0.0, -0.1, 1.01, True, "0.5", None])
def test_edge_confidence_must_be_in_range(bad):
    with pytest.raises(GraphError):
        Edge("e", "a", "b", "bio_link", bad)


def test_edge_other_checks():
    with pytest.raises(GraphError):
        Edge("e", "a", "a", "bio_link", 0.5)
    with pytest.raises(GraphError):
        Edge("e", "a", "b", "teleport", 0.5)
    with pytest.raises(GraphError):
        Edge("e", "a", "b", "bio_link", 0.5, evidence=[{"source": "no label"}])
    assert Edge("e", "a", "b", "bio_link", 1.0).cost == 0.0


def test_edge_cost_is_negative_log():
    assert Edge("e", "a", "b", "bio_link", 0.5).cost == pytest.approx(math.log(2))


def test_graph_rejects_duplicates_and_unknown_endpoints():
    g = make_graph()
    with pytest.raises(GraphError):
        g.add_node(Node("handle:a", "handle", "again"))
    with pytest.raises(GraphError):
        g.add_edge(Edge("e1", "handle:a", "ip:z", "bio_link", 0.5))
    with pytest.raises(GraphError):
        g.add_edge(Edge("e9", "handle:a", "ghost", "bio_link", 0.5))
    assert (g.node_count, g.edge_count) == (4, 4)


def test_neighbors_order_direction_and_threshold():
    g = make_graph()
    pairs = [(e.id, n) for e, n in g.neighbors("handle:a")]
    assert pairs == [("e1", "domain:b"), ("e2", "email:c")]
    # undirected edge works both ways
    assert [n for _, n in g.neighbors("domain:b")] == ["handle:a", "ip:z"]
    # directed edge e4 only from its source
    assert ("e4", "ip:z") in [(e.id, n) for e, n in g.neighbors("email:c")]
    assert "e4" not in [e.id for e, _ in g.neighbors("ip:z")]
    # threshold hides weak edges
    assert [e.id for e, _ in g.neighbors("handle:a", min_conf=0.5)] == ["e1"]
    assert g.degree("handle:a", min_conf=0.95) == 0
    with pytest.raises(GraphError):
        g.neighbors("ghost")


def test_path_metrics():
    g = make_graph()
    confidence, cost = g.path_metrics(["e1", "e3"])
    assert confidence == pytest.approx(0.45)
    assert cost == pytest.approx(-math.log(0.45))
    assert g.path_metrics([]) == (1.0, 0.0)
    with pytest.raises(GraphError):
        g.path_metrics(["nope"])


def test_dict_round_trip_and_file_loading(tmp_path):
    g = make_graph()
    data = g.to_dict()
    again = Graph.from_dict(json.loads(json.dumps(data)))
    assert again.to_dict() == data
    assert again.suggested == {"start": "handle:a", "goal": "ip:z"}
    path = tmp_path / "scenario.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    assert load_scenario(path).node_count == 4


def test_from_dict_reports_missing_fields():
    with pytest.raises(GraphError):
        Graph.from_dict({"nodes": [{"id": "x"}]})
    with pytest.raises(GraphError):
        Graph.from_dict({"nodes": [], "edges": [{"id": "e"}]})


def test_search_result_serialises_to_contract():
    result = SearchResult(algo="bfs", found=True, path=["a", "b"], edges=["e1"], hops=1)
    result.trace.append(trace_event(1, "expand", "a", 0, 0.0))
    data = json.loads(json.dumps(result.to_dict()))
    assert set(data) == {
        "algo", "found", "path", "edges", "hops", "path_confidence", "cost",
        "nodes_expanded", "max_frontier", "time_ms", "trace",
    }
    with pytest.raises(GraphError):
        trace_event(1, "teleport", "a", 0, 0.0)
