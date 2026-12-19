import math
import random

import pytest

from osintoscope.models import TRACE_EVENTS, Edge, Graph, GraphError, Node
from osintoscope.search import ALGORITHMS, compare, search


def trap_graph() -> Graph:
    """Start S, goal G. Neighbour order at S is T1 (trap), A (strong route), X (weak shortcut).

    short/weak : S-X-G            2 hops, confidence 0.2 * 0.2 = 0.04
    long/strong: S-A-B-C-G        4 hops, confidence 0.95 ** 4 ~ 0.81
    trap       : S-T1-T2-T3-T4    dead end with a cycle T3-T1
    """
    g = Graph(id="trap")
    for name in ["S", "T1", "T2", "T3", "T4", "A", "B", "C", "X", "G"]:
        g.add_node(Node(name, "handle", name))
    edges = [
        ("S", "T1", 0.9),
        ("T1", "T2", 0.9),
        ("T2", "T3", 0.9),
        ("T3", "T4", 0.9),
        ("T3", "T1", 0.9),
        ("S", "A", 0.95),
        ("A", "B", 0.95),
        ("B", "C", 0.95),
        ("C", "G", 0.95),
        ("S", "X", 0.2),
        ("X", "G", 0.2),
    ]
    for index, (a, b, conf) in enumerate(edges):
        g.add_edge(Edge(f"e{index}", a, b, "bio_link", conf))
    return g


def run(g, algo, **kwargs):
    return search(g, "S", "G", algo, **kwargs)


def test_algorithms_give_different_answers_on_the_trap_graph():
    g = trap_graph()
    bfs, dfs, iddfs, ucs, best = (
        run(g, name) for name in ["bfs", "dfs", "iddfs", "ucs", "best_first"]
    )
    assert bfs.path == ["S", "X", "G"] and bfs.hops == 2
    assert iddfs.hops == 2
    assert ucs.path == ["S", "A", "B", "C", "G"]
    assert ucs.path_confidence == pytest.approx(0.95**4)
    assert dfs.found and dfs.path == ["S", "A", "B", "C", "G"]
    assert best.found and best.path == ["S", "A", "B", "C", "G"]
    # DFS dives into the trap first, so it does more work than BFS
    assert dfs.nodes_expanded > bfs.nodes_expanded
    # IDDFS re-explores shallow nodes
    assert iddfs.nodes_expanded > bfs.nodes_expanded


def test_depth_limit_changes_the_cheapest_path():
    g = trap_graph()
    assert run(g, "ucs", max_depth=3).path == ["S", "X", "G"]  # strong route needs 4 hops
    assert run(g, "ucs", max_depth=4).path == ["S", "A", "B", "C", "G"]
    assert run(g, "bfs", max_depth=1).found is False
    assert run(g, "dfs", max_depth=3).path == ["S", "X", "G"]


def test_confidence_threshold_removes_weak_links():
    g = trap_graph()
    for algo in ALGORITHMS:
        result = run(g, algo, min_conf=0.5)
        assert result.found
        assert result.path == ["S", "A", "B", "C", "G"]


def test_start_equals_goal_and_unreachable_goal():
    g = trap_graph()
    same = search(g, "S", "S", "bfs")
    assert same.found and same.path == ["S"] and same.hops == 0
    assert same.path_confidence == 1.0 and same.cost == 0.0
    g.add_node(Node("island", "domain", "island"))
    for algo in ALGORITHMS:
        result = search(g, "S", "island", algo)
        assert result.found is False
        assert result.path == [] and result.hops == 0
        assert result.nodes_expanded > 0


def test_input_validation():
    g = trap_graph()
    with pytest.raises(GraphError):
        run(g, "teleport")
    with pytest.raises(GraphError):
        search(g, "nope", "G", "bfs")
    with pytest.raises(GraphError):
        search(g, "S", "nope", "bfs")
    with pytest.raises(GraphError):
        run(g, "bfs", max_depth=-1)
    with pytest.raises(GraphError):
        run(g, "bfs", min_conf=1.5)


def test_trace_follows_the_contract_and_is_repeatable():
    g = trap_graph()
    for algo in ALGORITHMS:
        first, second = run(g, algo), run(g, algo)
        assert first.trace == second.trace  # deterministic
        steps = [event["step"] for event in first.trace]
        assert steps == list(range(1, len(steps) + 1))
        assert {event["event"] for event in first.trace} <= TRACE_EVENTS
        assert sum(e["event"] == "expand" for e in first.trace) == first.nodes_expanded
        assert first.trace[-1]["event"] == "goal" and first.trace[-1]["node"] == "G"
        assert first.time_ms >= 0 and first.max_frontier >= 1


def test_compare_runs_everything_on_the_same_input():
    results = compare(trap_graph(), "S", "G", max_depth=6)
    assert [r.algo for r in results] == list(ALGORITHMS)
    assert [r.algo for r in compare(trap_graph(), "S", "G", algos=["ucs", "bfs"])] == ["ucs", "bfs"]


# ---- brute-force cross-check on random graphs -----------------------------------------


def random_graph(seed: int) -> Graph:
    rng = random.Random(seed)
    g = Graph(id=f"r{seed}")
    count = rng.randint(3, 9)
    for index in range(count):
        g.add_node(Node(f"n{index}", "handle", f"n{index}"))
    edge_id = 0
    for a in range(count):
        for b in range(a + 1, count):
            if rng.random() < 0.35:
                source, target = (a, b) if rng.random() < 0.5 else (b, a)
                g.add_edge(
                    Edge(
                        f"e{edge_id}",
                        f"n{source}",
                        f"n{target}",
                        "bio_link",
                        rng.choice([0.2, 0.5, 0.7, 0.9, rng.uniform(0.05, 1.0)]),
                        directed=rng.random() < 0.25,
                    )
                )
                edge_id += 1
    return g


def brute_force(g, start, goal, max_depth, min_conf):
    best = {"hops": None, "cost": None}

    def walk(node, visited, hops, cost):
        if node == goal:
            if best["hops"] is None or hops < best["hops"]:
                best["hops"] = hops
            if best["cost"] is None or cost < best["cost"]:
                best["cost"] = cost
            return
        if hops == max_depth:
            return
        for edge, neighbour in g.neighbors(node, min_conf):
            if neighbour not in visited:
                walk(neighbour, visited | {neighbour}, hops + 1, cost + edge.cost)

    walk(start, {start}, 0, 0.0)
    return best["hops"], best["cost"]


def check_path_is_valid(g, result, max_depth, min_conf):
    assert len(result.path) == len(result.edges) + 1
    assert result.hops == len(result.edges) <= max_depth
    for node, nxt, edge_id in zip(result.path[:-1], result.path[1:], result.edges, strict=True):
        assert (g.edge(edge_id), nxt) in g.neighbors(node, min_conf)
    assert result.path_confidence == pytest.approx(math.exp(-result.cost))


@pytest.mark.parametrize("seed", range(120))
def test_all_algorithms_match_brute_force(seed):
    g = random_graph(seed)
    rng = random.Random(seed + 1000)
    names = [node.id for node in g.nodes()]
    start, goal = rng.choice(names), rng.choice(names)
    max_depth = rng.randint(0, 5)
    min_conf = rng.choice([0.0, 0.0, 0.3, 0.6])
    best_hops, best_cost = brute_force(g, start, goal, max_depth, min_conf)
    for algo in ALGORITHMS:
        result = search(g, start, goal, algo, max_depth, min_conf)
        assert result.found == (best_hops is not None), algo
        if not result.found:
            continue
        check_path_is_valid(g, result, max_depth, min_conf)
        if algo in ("bfs", "iddfs"):
            assert result.hops == best_hops, algo
        if algo == "ucs":
            assert result.cost == pytest.approx(best_cost), algo
