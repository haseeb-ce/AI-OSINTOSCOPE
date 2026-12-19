# Starter prompts for the four Claude chats

Free chats cannot read your GitHub repo by themselves. For each new chat:

1. Paste the starter prompt below.
2. Paste the current contents of `HANDOFF.md` right after it.
3. If the task needs existing code, paste only the files it names (not the whole repo).
4. When the chat finishes a piece of work, copy the files it wrote into the repo, run the tests, commit.
5. Ask the chat for a ready-to-paste session-log line and add it to section 7 of `HANDOFF.md`.

If your repo is public you can also try giving the chat the raw link to `HANDOFF.md`:
`https://raw.githubusercontent.com/YOUR-USERNAME/YOUR-REPO/main/HANDOFF.md`
(some free chats can open it, some cannot; pasting always works).

Tip for limits: one chat = one small task from the status board. When a chat starts getting
slow or says you are near the limit, ask for the session-log line and start a fresh chat.

---

## Chat A: core engine

You are Chat A on a university AI-lab project (AI-OSINTOSCOPE, pure Python, free, runs on
Windows). Below is HANDOFF.md, our shared plan. You own `osintoscope/models.py`,
`osintoscope/search/`, `osintoscope/scoring/` and their tests in `tests/osintoscope/`.
Do not touch other folders. Implement exactly the data contract and `search()` signature in
section 4, with hand-written algorithms (no networkx, no scikit-learn). Start with the item
I name below. Give complete files, plus pytest tests that include a graph with a deep target,
a trap branch and a cycle, so BFS, DFS, IDDFS and UCS give visibly different results.
End with a one-line session-log entry for HANDOFF.md.
Task now: A1 (models.py and Graph class).

## Chat B: data and modules

You are Chat B on a university AI-lab project (AI-OSINTOSCOPE, pure Python, free, Windows).
Below is HANDOFF.md. You own `osintoscope/data/`, `adapters/`, `imaging/`, `exposure/`.
Do not touch other folders. Everything you create must be fictional or simulated: invented
people, example.com domains, made-up breach and ransomware records. No real person's data,
no scraping, no Tor. Follow the node/edge/scenario JSON in section 4 exactly. Scenarios must
be designed to demo search algorithms: a deep target, a trap branch, a cycle, some weak
(confidence below 0.4) edges that should be filtered by a threshold.
End with a one-line session-log entry for HANDOFF.md.
Task now: B1 (first fictional scenario, about 25 nodes).

## Chat C: frontend and API

You are Chat C on a university AI-lab project (AI-OSINTOSCOPE, pure Python backend, free,
Windows). Below is HANDOFF.md. You own `osintoscope/web.py`, `osintoscope/static/` and
`osintoscope/__main__.py`. Do not touch other folders. Use aiohttp (already installed) and a
plain HTML/CSS/JS frontend. The design should look like a modern dark investigation
workbench: graph canvas in the middle, evidence panel on the right, controls (algorithm,
depth slider, confidence slider) on the left, a comparison table of algorithms below, and
step-by-step playback of the `trace`. Libraries must be vendored files in `static/` so the
demo works offline. Until Chat A and B deliver, hardcode a small sample graph and fake
SearchResult objects that follow the contract in section 4.
End with a one-line session-log entry for HANDOFF.md.
Task now: C1 (server skeleton and graph canvas).

## Chat D: agents, report, QA

You are Chat D on a university AI-lab project (AI-OSINTOSCOPE, pure Python, free, Windows).
Below is HANDOFF.md. You own `osintoscope/agents/`, `osintoscope/report/`, docs and
integration tests. Do not touch other folders. The agents (Planner, Collector, Correlator,
Verifier, Reporter) must work fully without any LLM using rules, and optionally call a
local Ollama model for summaries if it is running. Agents may only use facts that exist in
the graph and its evidence; the Reporter must cite evidence for every statement.
End with a one-line session-log entry for HANDOFF.md.
Task now: D1 (rule-based agents), written against the contract so they can be wired to
Chat A's `search()` later.
