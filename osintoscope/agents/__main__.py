"""python -m osintoscope.agents fox_ring [--depth 6] [--min-conf 0.0] [--exposure] [--ollama MODEL]"""

from __future__ import annotations

import argparse

from osintoscope.agents import ollama_narrator, render_markdown, run_investigation


def main() -> None:
    p = argparse.ArgumentParser(description="Run the investigation agents on a fictional scenario")
    p.add_argument("scenario", nargs="?", default="fox_ring")
    p.add_argument("--depth", type=int, default=6)
    p.add_argument("--min-conf", type=float, default=0.0)
    p.add_argument("--exposure", action="store_true", help="add simulated breach exposure")
    p.add_argument("--ollama", metavar="MODEL", help="optional local model to reword the summary")
    a = p.parse_args()
    narrator = ollama_narrator(a.ollama) if a.ollama else None
    result = run_investigation(
        a.scenario,
        max_depth=a.depth,
        min_conf=a.min_conf,
        include_exposure=a.exposure,
        narrator=narrator,
    )
    print("AGENT LOG")
    for m in result["log"]:
        print(f"  [{m['agent']}] {m['action']}: {m['detail']}")
    print()
    print(render_markdown(result))


if __name__ == "__main__":
    main()
