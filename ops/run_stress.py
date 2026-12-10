#!/usr/bin/env python3
"""Run every stress case with the three policies and save the results for the ops page.

Version history
- v1.0 (2026-12-10): first version.

Usage (from the repo root; Windows: py -3 or python in the venv):
  python3 ops/run_stress.py               # recommended, alternative and starter: 16 cases x 3 = 48 runs
  python3 ops/run_stress.py --no-starter  # only the two submitted policies

It runs the unchanged simulator (python -m netlab --scenario-file ... --out ...) and writes
runs/<case>-policy.json, runs/<case>-alternative.json and runs/<case>-starter.json.
Then, with the server running (python3 -m http.server 8000 from the repo root), open
http://localhost:8000/ops/?served  (or press "Load saved runs") and pick a stress case in "Case".
runs/ is git-ignored: these files are for looking, not for the submission.
"""

import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
POLICIES = {"policy": "policy.json", "alternative": "alternative.json", "starter": "analysis/starter-policy.json"}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-starter", action="store_true", help="skip the starter policy")
    a = ap.parse_args()
    pols = {k: v for k, v in POLICIES.items() if not (a.no_starter and k == "starter")}
    cases = sorted((ROOT / "stress").glob("stress-*.json"))
    if not cases:
        sys.exit("No stress cases found in stress/. Run: python3 stress/make_stress.py")
    out = ROOT / "runs"; out.mkdir(exist_ok=True)
    print(f"{len(cases)} stress cases x {len(pols)} policies -> runs/")
    print(f"{'case':<32}" + "".join(f"{k:>24}" for k in pols))
    for case in cases:
        cells = []
        for key, pfile in pols.items():
            dest = out / f"{case.stem}-{key}.json"
            cmd = [sys.executable, "-m", "netlab", "--scenario-file", case.relative_to(ROOT).as_posix(),
                   "--policy", pfile, "--out", dest.relative_to(ROOT).as_posix()]
            run = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
            if run.returncode != 0 or not dest.exists():
                cells.append("ERROR"); print(run.stderr.strip().splitlines()[-1:] or ""); continue
            r = json.loads(dest.read_text(encoding="utf-8"))
            n = len(r["commands"]); d = sum(1 for v in r["commands"].values() if v["status"] == "delivered")
            clip = f"clip {r['upload_complete_ms'] / 1000:.1f}s" if r["upload_complete_ms"] is not None else "clip INCOMPLETE"
            cells.append(f"{clip}, {d}/{n}")
        print(f"{case.stem:<32}" + "".join(f"{c:>24}" for c in cells))
    print("\nOpen http://localhost:8000/ops/?served (server running from the repo root), then choose a case in \"Case\".")


if __name__ == "__main__":
    main()
