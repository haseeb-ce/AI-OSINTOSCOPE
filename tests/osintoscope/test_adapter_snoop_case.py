import json

import pytest
import scenario_helpers as h

from osintoscope.adapters.snoop_case import case_to_scenario, convert_file

CASE = {  # fictional, shaped like a generic search-result case
    "target": "Mira Okonkwo",
    "findings": [
        {"title": "Mira Okonkwo - GitHub", "url": "https://github.com/miraokonkwo", "score": 80,
         "snippet": "Builds tools. Blog: https://mira.example.com. Mail mira@example.com"},
        {"title": "About Mira", "url": "https://www.mira.example.com/about", "confidence": 0.7,
         "snippet": "Contact mira@example.com"},
        {"title": "Another page", "url": "https://mira.example.com/blog", "confidence": 0.5},
        {"title": "Forum post", "url": "https://reddit.com/user/throwaway_77", "confidence": 0.4},
    ],
    "sources": [{"nested": {"url": "https://example.org/", "title": "Mentions her"}}],
}


def test_converts_to_valid_contract():
    sc = case_to_scenario(CASE)
    h.check_contract(sc)
    ids = {n["id"] for n in sc["nodes"]}
    assert {"person:mira_okonkwo", "handle:miraokonkwo", "domain:mira.example.com",
            "email:mira@example.com", "handle:throwaway_77", "domain:example.org"} <= ids


def test_kinds_and_confidence():
    sc = case_to_scenario(CASE)
    by = {(e["source"], e["target"]): e for e in sc["edges"]}
    assert by[("person:mira_okonkwo", "handle:miraokonkwo")]["kind"] == "same_handle"
    assert by[("person:mira_okonkwo", "handle:miraokonkwo")]["confidence"] == 0.8     # score 80 -> 0.8
    assert by[("person:mira_okonkwo", "handle:throwaway_77")]["kind"] == "text_similar"
    dom = by[("person:mira_okonkwo", "domain:mira.example.com")]
    assert len(dom["evidence"]) == 2 and dom["confidence"] == pytest.approx(1 - 0.3 * 0.5, abs=1e-3)  # Noisy-OR


def test_searchable_and_file_roundtrip(tmp_path):
    p = tmp_path / "case.json"
    p.write_text(json.dumps(CASE), encoding="utf-8")
    sc = convert_file(p, tmp_path / "out.json")
    assert json.loads((tmp_path / "out.json").read_text(encoding="utf-8"))["id"] == sc["id"]
    assert h.bfs(sc, 0.0) is not None                                                  # goal reachable


def test_empty_case_rejected():
    with pytest.raises(ValueError):
        case_to_scenario({"target": "Nobody", "notes": ["no urls here"]})
