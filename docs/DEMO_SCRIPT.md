# Demo script (about 8 minutes)

Before you start: `python -m osintoscope.server --open`. Use fictional data only.

## 1. The idea (1 min)
"An investigation is a graph. Entities are nodes, evidence-backed links are edges, and each link has a
confidence. The question is: how is a username connected to a server, and how sure are we? Choosing the
search algorithm changes the answer, so we implemented five and compare them."

## 2. Compare the algorithms on **The Fox Ring** (2 min)
Press **Compare algorithms** (max hops 6, filter 0.00). Read the table:

| Algorithm | Hops | Confidence | Expanded | Say |
|---|---|---|---|---|
| BFS | 2 | 0.090 | 4 | Fewest hops, but it took the weak shortcut through a decoy site. |
| IDDFS | 2 | 0.090 | 5 | Same answer as BFS with far less memory. |
| DFS | 3 | 0.357 | 10 | Dives into the look-alike trap first, then finds an average route. |
| UCS | 4 | 0.788 | 11 | Longest route but highest confidence: product of 0.97, 0.95, 0.92, 0.93. |
| Best-first | 4 | 0.788 | 7 | Same answer as UCS here with fewer expansions, but no guarantee. |

Click the **BFS** row, press **Play**, then the **UCS** row and **Play**. "Shortest is not the most trustworthy."

## 3. Show that settings matter (1.5 min)
- Move **Ignore links below confidence** to 0.40: BFS now takes a 3-hop route (0.357); weak links turn dashed.
- Switch to **The Lantern Cafe**, max hops 6: UCS gives a weak 4-hop answer (0.225). Set max hops to 7:
  UCS finds a 7-hop chain with confidence 0.706. "A depth limit can hide the best evidence."

## 4. Evidence (1 min)
Click a node, then one of its links. Show the evidence label, source and the cost -ln(confidence).
"Every link must have a source, otherwise the Verifier rejects the route."

## 5. Agents and report (1.5 min)
On Fox Ring press **Investigate (agents)**. Narrate the log: Planner sets limits, Collector reveals entities
round by round, Correlator runs the five algorithms and finds three routes that share no link, Verifier marks
two verified and one needs review (weak links), Reporter writes the result. Combined confidence 91.9% uses
Noisy-OR: `1 - (1-0.788)(1-0.581)(1-0.09)`. Open the full report and show Print / Markdown.

## 6. Exposure and photo (1 min)
- **Exposure** tab: simulated breach data, score and advice. "Field names only; no real leak, no Tor."
- **Photo** tab: **Use fictional demo photo**. Show the privacy warnings (GPS, time, camera serial) and the
  location candidate. "No face recognition; locations come from metadata and place names."

## Likely questions
- **Which AI algorithms did you use?** BFS, DFS, IDDFS, UCS, best-first (informed search), plus Jaro-Winkler,
  TF-IDF cosine, perceptual hashing and Noisy-OR for scoring.
- **Why is UCS optimal here?** Costs are -ln(confidence), non-negative, so minimum total cost equals maximum
  product of confidences. We cross-checked it against brute force on random graphs.
- **Why does DFS find worse routes?** It follows the first branch deeply and returns the first goal it meets.
- **What is the heuristic in best-first?** The strength of the next link (lowest edge cost); it is greedy.
- **Where is the "AI agent" part?** Five agents with separate roles share a blackboard; the optional local model
  only rewords text. Rules keep every decision explainable.
- **Is real personal data used?** No. All scenarios are fictional and the dark-web module is simulated.
- **What is reused?** The SNOOP workbench (MIT) is kept as-is; the search, scoring, agents and comparison page are ours.
