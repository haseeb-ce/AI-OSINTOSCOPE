# HANDOFF — AI-OSINTOSCOPE

Living file. Every Claude chat reads this first and updates sections 6 and 7 last.
Keep it short: free chats have small context limits.

## 1. Project in one paragraph

University AI-lab project. A local Python web tool that turns one clue (username, domain,
email, image) into an evidence-backed investigation graph. AI agents plan and summarise;
classic search algorithms (BFS, IDDFS, UCS, best-first) find the connecting chains and are
compared side by side. Advanced modules: photo location estimate, dark web *exposure*
monitoring on a simulated dataset. Runs on localhost, costs nothing, uses no paid keys.

Base: fork of SNOOP (MIT, by whoamitang). Its `LICENSE` stays. README has an
"Acknowledgements" line. Everything under `osintoscope/` is our own work.

## 2. Rules for every chat

1. Touch only the folders your chat owns (section 5). Need a change elsewhere? Write it
   under "Requests" in section 7 instead.
2. Do not edit `snoop/` (original code). Read it, import from it, never modify it.
3. Free tools only. No paid API keys. Avoid big downloads (the owner's internet is slow):
   pure Python or small packages. No torch, no scikit-learn.
4. Ethics: demos use fictional data, the owner's own footprint, or team-owned photos.
   No facial recognition. No live tracking. No scraping of private accounts or dark web sites.
5. Code in small commits. Every function that matters gets a test in `tests/osintoscope/`.
6. End of chat: tick the status board, add a session-log entry, list what the next chat needs.

## 3. Repo layout (target)

```
snoop/                     original SNOOP code (read-only for us)
osintoscope/
  __init__.py
  __main__.py              `python -m osintoscope` starts the server on 127.0.0.1:8100
  models.py                Node, Edge, Graph, SearchResult   (Chat A)
  search/                  bfs.py dfs.py iddfs.py ucs.py best_first.py runner.py   (Chat A)
  scoring/                 jaro_winkler.py tfidf.py noisy_or.py phash.py          (Chat A)
  data/scenarios/*.json    fictional investigations                                (Chat B)
  adapters/snoop_case.py   convert a SNOOP case into our Graph                     (Chat B)
  imaging/                 exif.py ocr.py geo.py                                   (Chat B)
  exposure/                simulated breach/ransomware/forum data + matcher        (Chat B)
  web.py                   aiohttp routes (JSON API)                               (Chat C)
  static/                  index.html, app.js, style.css, vendored libs            (Chat C)
  agents/                  planner, collector, correlator, verifier, reporter      (Chat D)
  report/                  case report builder                                     (Chat D)
tests/osintoscope/
HANDOFF.md
```

## 4. Data contract (do not change without logging a Decision)

```jsonc
// Node
{"id": "handle:dark_fox_99", "type": "handle|domain|ip|email|person|image|org|location|breach",
 "label": "dark_fox_99", "attrs": {"bio": "...", "created": "2021-03-04"}}

// Edge (undirected unless "directed": true)
{"id": "e17", "source": "handle:dark_fox_99", "target": "domain:foxlab.example",
 "kind": "bio_link|same_handle|shared_host|cert_overlap|text_similar|image_match|exposure",
 "confidence": 0.82,               // 0 < c <= 1
 "evidence": [{"label": "Bio links to domain", "source": "scenario:fox", "detail": "..."}]}

// Scenario file = {"id","title","description","nodes":[...],"edges":[...],"suggested":{"start":"...","goal":"..."}}
```

Search call and result (Chat A implements, Chat C calls):

```python
search(graph, start, goal, algo, max_depth=6, min_conf=0.0) -> SearchResult
# algo in {"bfs","dfs","iddfs","ucs","best_first"}
SearchResult = {
  "algo": str, "found": bool,
  "path": [node_id, ...], "edges": [edge_id, ...],
  "hops": int, "path_confidence": float,      # product of edge confidences
  "cost": float,                              # sum of -ln(confidence); UCS minimises this
  "nodes_expanded": int, "max_frontier": int, "time_ms": float,
  "trace": [{"step": int, "event": "expand|visit|prune|goal", "node": str, "depth": int, "cost": float}]
}
```

Scoring formulas (Chat A):
- Link confidence from several signals: `C = 1 - prod(1 - s_i)` (Noisy-OR, signals assumed independent).
- Edge cost for UCS: `-ln(C)`, so the cheapest path is the most confident one.
- Handle/name similarity: Jaro-Winkler. Bio/text similarity: TF-IDF + cosine. Image duplicates: perceptual hash + Hamming distance.

JSON API (Chat C, aiohttp, same style as `snoop/web.py`):

| Route | Purpose |
|---|---|
| GET `/api/scenarios` | list scenarios |
| GET `/api/graph/{id}` | nodes and edges |
| POST `/api/search` | one algorithm: `{scenario,start,goal,algo,max_depth,min_conf}` |
| POST `/api/compare` | all algorithms on the same input, returns a list of SearchResult |
| GET `/api/exposure/{id}` | exposure findings and score for a scenario |
| POST `/api/image` | uploaded photo -> metadata, text, location candidates |
| GET `/api/report/{id}` | HTML or Markdown case report |

## 5. Chat ownership

| Chat | Role | Owns | Starts with |
|---|---|---|---|
| A | Core engine | `models.py`, `search/`, `scoring/`, tests for them | models, then BFS + UCS, then the rest |
| B | Data and modules | `data/`, `adapters/`, `imaging/`, `exposure/` | one fictional scenario, then the exposure data |
| C | Frontend and API | `web.py`, `static/`, `__main__.py` | skeleton server with a hardcoded graph, then real routes |
| D | Agents, report, QA | `agents/`, `report/`, docs, integration tests | rule-based agents, then optional Ollama, then report |

Dependencies: B and C can start immediately using the contract above. D needs A's `search()`.

## 6. Status board

- [x] Step 1: fork installed, `snoop web` runs on the owner's laptop
- [ ] Step 2: HANDOFF.md committed and pushed
- [ ] A1 models.py + Graph class
- [ ] A2 BFS, DFS, UCS, IDDFS, best-first + metrics + trace
- [ ] A3 scoring: Jaro-Winkler, TF-IDF, Noisy-OR, phash
- [ ] B1 first fictional scenario (about 25 nodes, one deliberate trap branch and one cycle)
- [ ] B2 second scenario + SNOOP case adapter
- [ ] B3 simulated exposure dataset + matcher
- [ ] B4 image metadata (EXIF) + hashing; OCR and location later
- [ ] C1 server skeleton + graph canvas
- [ ] C2 algorithm comparison panel + step playback
- [ ] C3 evidence panel, filters, depth and confidence sliders
- [ ] C4 map view, exposure view, report page
- [ ] D1 agents (rule-based) driving the search
- [ ] D2 optional local LLM summaries (Ollama), with a rule-based fallback
- [ ] D3 report builder, final integration test, demo script

## 7. Session log (newest first) and requests

Format: `YYYY-MM-DD · Chat X · what changed · what the next chat needs`

- 2026-12-19 · Chat 0 (planning) · HANDOFF.md and chat prompts created · next: owner commits and pushes, then opens chats A to D.

Requests between chats: (none yet)

## 8. Decisions

- Own package `osintoscope/` next to `snoop/`; original code untouched (keeps the MIT licence simple).
- aiohttp for the server (already installed), plain HTML/JS frontend, graph drawn with a library file vendored into `static/` so the demo works offline.
- Search algorithms, similarity and TF-IDF written by hand in pure Python: easier to explain and grade, no big downloads.
- Demo data is fictional. Live SNOOP lookups are optional extras.
- Dark web module uses simulated data only. No Tor, no crawling, no leaked-file storage.

## 9. How to run

```
.\venv\Scripts\Activate.ps1
python -m pytest tests/osintoscope -q
python -m osintoscope            # http://127.0.0.1:8100  (once Chat C has built it)
snoop web                        # original SNOOP workbench, port 8000
```
