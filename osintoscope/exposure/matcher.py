"""Exposure monitoring on a SIMULATED dataset: which indicators of a scenario appear in breaches,
ransomware listings or forum threads. Standard library only. No network, no crawling.

Matching (per indicator = email, domain or handle node of a scenario):
  exact       same value                                 base confidence by type (email .95, domain .90, handle .80)
  normalized  handles equal after dropping - _ . and case   .65
  email_domain  email whose domain is a listed victim domain  .50
  fuzzy       handles with difflib ratio >= threshold      ratio * 0.5   (flagged "possible")
Risk of one finding = confidence * severity / 5.
Exposure score = 100 * (1 - prod(1 - 0.6 * risk_i))   (Noisy-OR, same idea as link confidence).
"""
from __future__ import annotations

import copy
import json
import math
import re
from difflib import SequenceMatcher
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
BASE_CONF = {"email": 0.95, "domain": 0.90, "handle": 0.80}
ADVICE = {
    "password_hash": "Change the password on that service and on any site where it was reused; turn on two-factor authentication.",
    "email": "Expect phishing to that address; use a unique alias per service.",
    "phone": "Be careful with SMS phishing (smishing) and SIM-swap attempts; ask the carrier for a port-out lock.",
    "ip_address": "Treat old IP-based trust (allow-lists) as stale; review login alerts.",
    "address": "Postal address exposed: be careful with delivery and impersonation scams.",
    "name": "Name exposed: expect more convincing social-engineering messages.",
    "internal_documents": "Organisation-level incident: contact the affected organisation's security contact and rotate shared credentials.",
    "customer_data": "Customer data may be exposed: check the organisation's breach notice and your own accounts there.",
    "handle_mention": "Read the public thread for context; no action needed unless you recognise the activity.",
    "handle": "Handle exposed: it makes cross-site linking easier; use different handles for sensitive accounts.",
}


def load_dataset(path=None) -> dict:
    p = Path(path) if path else DATA / "exposure" / "records.json"
    return json.loads(p.read_text(encoding="utf-8"))


def load_scenario(scenario_id: str) -> dict:
    return json.loads((DATA / "scenarios" / f"{scenario_id}.json").read_text(encoding="utf-8"))


def _norm_handle(h: str) -> str:
    return re.sub(r"[-_.\s]", "", h.lower())


def _indicators(scenario: dict) -> list[dict]:
    out = []
    for n in scenario["nodes"]:
        if n["type"] in BASE_CONF:
            out.append({"node": n["id"], "type": n["type"], "value": n["label"].strip().lower()})
    return out


def _match(ind: dict, entry: dict, fuzzy_threshold: float):
    """Return (match_kind, confidence, matched_value) or None."""
    t, v = ind["type"], ind["value"]
    if t == "email":
        if str(entry.get("email", "")).lower() == v:
            return "exact", BASE_CONF["email"], v
        dom = v.split("@", 1)[-1]
        if str(entry.get("domain", "")).lower() == dom:
            return "email_domain", 0.50, dom
    elif t == "domain":
        if str(entry.get("domain", "")).lower() == v:
            return "exact", BASE_CONF["domain"], v
    elif t == "handle":
        e = str(entry.get("handle", "")).lower()
        if not e:
            return None
        if e == v:
            return "exact", BASE_CONF["handle"], e
        if _norm_handle(e) == _norm_handle(v):
            return "normalized", 0.65, e
        r = SequenceMatcher(None, e, v).ratio()
        if r >= fuzzy_threshold:
            return "fuzzy", round(r * 0.5, 2), e
    return None


def _level(score: int) -> str:
    return "low" if score < 20 else "medium" if score < 45 else "high" if score < 70 else "critical"


def exposure_report(scenario: dict, dataset: dict | None = None, fuzzy_threshold: float = 0.9) -> dict:
    ds = dataset or load_dataset()
    best = {}                                               # (node, source) -> best finding
    for ind in _indicators(scenario):
        for src in ds["sources"]:
            for i, entry in enumerate(src["entries"], 1):
                m = _match(ind, entry, fuzzy_threshold)
                if not m:
                    continue
                kind, conf, matched = m
                key = (ind["node"], src["id"])
                if key in best and best[key]["confidence"] >= conf:
                    best[key]["entries_matched"] += 1
                    continue
                prev = best.get(key, {}).get("entries_matched", 0)
                label = {"exact": "Exact match", "normalized": "Match after normalising the handle",
                         "email_domain": "Email's domain is a listed victim", "fuzzy": "Possible match (similar handle)"}[kind]
                best[key] = {
                    "node": ind["node"], "indicator": ind["value"], "indicator_type": ind["type"],
                    "source": src["id"], "source_kind": src["kind"], "source_name": src["name"], "date": src["date"],
                    "match": kind, "possible": kind == "fuzzy", "confidence": round(conf, 3), "severity": src["severity"],
                    "risk": round(conf * src["severity"] / 5, 3), "data_classes": src["data_classes"],
                    "entries_matched": prev + 1,
                    "evidence": [{"label": label, "source": f"exposure:{ds['id']}",
                                  "detail": f"'{matched}' in {src['name']}, record #{i}. Data classes listed: {', '.join(src['data_classes'])}."}],
                }
    findings = sorted(best.values(), key=lambda f: (-f["risk"], f["node"], f["source"]))
    for n, f in enumerate(findings, 1):
        f["id"] = f"x{n:02d}"
    score = round(100 * (1 - math.prod(1 - 0.6 * f["risk"] for f in findings))) if findings else 0
    classes = []
    for f in findings:
        for c in f["data_classes"] + (["handle"] if f["indicator_type"] == "handle" and f["source_kind"] != "forum_post" else []):
            if c in ADVICE and c not in classes:
                classes.append(c)
    return {
        "scenario": scenario["id"],
        "dataset": {"id": ds["id"], "simulated": ds.get("simulated", True), "sources": len(ds["sources"]), "notice": ds.get("notice", "")},
        "indicators": {t: sum(1 for i in _indicators(scenario) if i["type"] == t) for t in BASE_CONF},
        "findings": findings, "score": score, "level": _level(score) if findings else "none",
        "recommendations": [ADVICE[c] for c in classes],
        "graph_additions": _additions(scenario, findings, ds),
        "disclaimer": "Simulated data. A real exposure check would use consented, lawful sources.",
    }


def _additions(scenario: dict, findings: list[dict], ds: dict) -> dict:
    node_ids = {n["id"] for n in scenario["nodes"]}
    have = {(e["kind"], frozenset((e["source"], e["target"]))) for e in scenario["edges"]}
    srcs = {s["id"]: s for s in ds["sources"]}
    nodes, edges = [], []
    for f in findings:
        s = srcs[f["source"]]
        bid = f"breach:{s['id']}"
        if bid not in node_ids and bid not in {n["id"] for n in nodes}:
            nodes.append({"id": bid, "type": "breach", "label": s["name"],
                          "attrs": {"kind": s["kind"], "date": s["date"], "severity": s["severity"], "simulated": True}})
        if ("exposure", frozenset((f["node"], bid))) not in have:
            have.add(("exposure", frozenset((f["node"], bid))))
            edges.append({"id": f"exp{len(edges) + 1:02d}", "source": f["node"], "target": bid, "kind": "exposure",
                          "confidence": f["confidence"], "evidence": f["evidence"]})
    return {"nodes": nodes, "edges": edges}


def apply_exposure(scenario: dict, report: dict) -> dict:
    """Return a COPY of the scenario with the exposure nodes and edges added (input is not modified)."""
    sc = copy.deepcopy(scenario)
    sc["nodes"] += copy.deepcopy(report["graph_additions"]["nodes"])
    sc["edges"] += copy.deepcopy(report["graph_additions"]["edges"])
    return sc


def exposure_for(scenario_id: str, fuzzy_threshold: float = 0.9) -> dict:
    """Entry point for GET /api/exposure/{id}."""
    return exposure_report(load_scenario(scenario_id), fuzzy_threshold=fuzzy_threshold)
