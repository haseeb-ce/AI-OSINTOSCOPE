# OSINTOSCOPE: AI Automated OSINT (multi-hop entity and attribution pivot explorer)

University AI Lab project. OSINTOSCOPE treats an investigation as a **graph** and uses classic **AI search
algorithms** to find how two entities (for example a username and a server) are connected, how confident the
link is, and why. Five rule-based **agents** automate the workflow and write a report.

> Based on **SNOOP** by whoamitang (MIT licence), which provides the original workbench in `snoop/`.
> The licence and copyright notice are kept in `LICENSE`. The OSINTOSCOPE comparison page, search engine,
> scoring, scenarios, exposure and imaging modules, and agents are our own work in `osintoscope/`.

## Run it

```
python -m pip install -e .            # once, inside the venv
python -m osintoscope.server --open   # comparison page, http://127.0.0.1:8100
python -m osintoscope.agents fox_ring # the agents in the terminal
python -m pytest -q                   # tests (one original SNOOP test may fail on long Windows paths)
```

The original SNOOP workbench still runs with `snoop web` (port 8000) and is unchanged except for the visible name.

## How it works

| Part | What it does | Where |
|---|---|---|
| Graph model | Entities (handle, domain, ip, email, person, image, org, location, breach) and evidence-backed links with confidence. Link cost = -ln(confidence), so the cost of a route is the sum of its link costs and its confidence is the product. | `osintoscope/models.py` |
| Search algorithms (hand-written) | BFS (fewest hops), DFS, IDDFS (fewest hops, low memory), UCS (best combined confidence, exact), best-first (follows the strongest lead). Each records a step trace for playback. | `osintoscope/search/` |
| Scoring | Jaro-Winkler handle similarity, TF-IDF + cosine text similarity, dHash image hash, Noisy-OR evidence combination. | `osintoscope/scoring/` |
| Agents | Planner, Collector, Correlator, Verifier, Reporter. Plain rules, every decision logged. Optional local model may only reword the summary. | `osintoscope/agents/` |
| Exposure monitor | Checks scenario indicators against a **simulated** breach/ransomware/forum dataset. Field names only. | `osintoscope/exposure/` |
| Photo analysis | EXIF metadata, privacy warnings, offline place lookup, perceptual hash, optional OCR. No face recognition. | `osintoscope/imaging/` |
| Web page | Graph, algorithm comparison, step-by-step playback, evidence, exposure, photo, agent log, printable report. | `osintoscope/server.py`, `osintoscope/static/` |

## Ethics and safety

- All scenarios are invented (reserved `.example` domains, documentation IP ranges, fictional people).
- No scraping, no crawling, no Tor or dark-web access. The dark-web feature uses a simulated dataset.
- No facial recognition, no live tracking, no private-account access.
- A high confidence is a lead for a human to check, not proof of identity.
- Use only on your own footprint or with consent. Do not type a real person's name into the original SNOOP page.
- An automated test (`test_end_to_end.py`) fails if the code imports network libraries or face-recognition packages.
