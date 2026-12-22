import copy
import json

import scenario_helpers as h

from osintoscope.exposure import (
    apply_exposure,
    exposure_for,
    exposure_report,
    load_dataset,
)
from osintoscope.exposure.matcher import _level


def by(rep):
    return {(f["node"], f["source"]): f for f in rep["findings"]}


def test_dataset_is_simulated_and_has_no_secrets():
    ds = load_dataset()
    assert ds["simulated"] is True and "SIMULATED" in ds["notice"]
    allowed = {"email", "handle", "domain", "note"}
    for s in ds["sources"]:
        assert s["kind"] in {"breach", "ransomware", "forum_post"} and 1 <= s["severity"] <= 5
        assert "simulated" in s["name"].lower() or "fictional" in s["name"].lower()
        for e in s["entries"]:
            assert set(e) <= allowed                          # field names only: no passwords, hashes, dumps
            for k in ("email", "domain"):
                assert "example." in e.get(k, "example.")    # only reserved example domains
    assert "password" not in json.dumps(ds["sources"]).replace("password_hash", "")


def test_fox_findings():
    rep = exposure_for("fox")
    f = by(rep)
    assert f[("email:mara.veldt@example.org", "shopzone_2022")]["match"] == "exact"
    assert f[("handle:pixel_pantry_shop", "shopzone_2022")]["confidence"] == 0.8
    assert f[("domain:cheapdeals.example.net", "blackorchid_2024")]["severity"] == 5
    assert f[("handle:fox_trader_77", "darkbazaar_thread_0412")]["source_kind"] == "forum_post"
    near = f[("handle:dark_fox_99", "darkbazaar_thread_0412")]
    assert near["match"] == "fuzzy" and near["possible"] and near["confidence"] < 0.5
    assert rep["findings"][0]["risk"] >= rep["findings"][-1]["risk"]          # sorted by risk
    assert rep["level"] == "critical" and rep["score"] > 85
    assert rep["recommendations"] and rep["dataset"]["simulated"]


def test_lantern_and_clean_result():
    rep = exposure_for("lantern")
    assert len(rep["findings"]) == 1 and rep["level"] == "medium" and 20 <= rep["score"] < 45
    clean = exposure_report({"id": "clean", "nodes": [{"id": "email:nobody@example.com", "type": "email", "label": "nobody@example.com", "attrs": {}}], "edges": []})
    assert clean["findings"] == [] and clean["score"] == 0 and clean["level"] == "none"


def test_match_kinds():
    nodes = [{"id": "handle:fox_trader_77", "type": "handle", "label": "Fox-Trader.77", "attrs": {}},
             {"id": "email:ceo@cheapdeals.example.net", "type": "email", "label": "ceo@cheapdeals.example.net", "attrs": {}},
             {"id": "handle:wolf", "type": "handle", "label": "grey_wolf_6", "attrs": {}}]
    rep = exposure_report({"id": "t", "nodes": nodes, "edges": []})
    f = by(rep)
    assert f[("handle:fox_trader_77", "cryptoforum_2021")]["match"] == "normalized"
    assert f[("email:ceo@cheapdeals.example.net", "blackorchid_2024")]["match"] == "email_domain"
    assert f[("handle:wolf", "darkbazaar_thread_0412")]["match"] == "fuzzy"
    assert _level(10) == "low" and _level(30) == "medium" and _level(50) == "high" and _level(90) == "critical"


def test_apply_exposure_adds_valid_graph_without_mutating():
    sc = h.load("fox")
    before = copy.deepcopy(sc)
    rep = exposure_for("fox")
    out = apply_exposure(sc, rep)
    assert sc == before                                                         # input untouched
    h.check_contract(out)
    ids = {n["id"] for n in out["nodes"]}
    assert "breach:blackorchid_2024" in ids and "breach:darkbazaar_thread_0412" in ids
    pairs = [(e["source"], e["target"]) for e in out["edges"] if e["kind"] == "exposure"]
    assert len(pairs) == len({frozenset(p) for p in pairs})                   # no duplicate exposure edges
    assert ("email:mara.veldt@example.org", "breach:shopzone_2022") in pairs     # existing edge kept, not repeated
    assert sum(p == ("email:mara.veldt@example.org", "breach:shopzone_2022") for p in pairs) == 1
