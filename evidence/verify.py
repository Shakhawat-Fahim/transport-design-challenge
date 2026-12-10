#!/usr/bin/env python3
"""Check that the saved evidence is exactly what the simulator produces today.

Version history
- v1.0 (2026-12-09): first version. Re-runs the 10 submission runs and the 5 starter
  baseline runs into a temporary folder, compares each JSON with the saved file, and
  runs the course's unit tests. Python only (works on Windows, WSL, macOS, Linux).
  Idea taken from the v2.0 package's release verifier.

Usage (from anywhere):  python3 evidence/verify.py      # Windows: py -3 evidence\\verify.py
Exit status 0 = every file matches and every test passes.
"""

import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CASES = ("healthy", "busy", "outage", "medium", "large")
RUNS = [(f"{p}.json", ROOT / "evidence" / f"{c}-{p}.json", c) for p in ("policy", "alternative") for c in CASES] + \
       [("analysis/starter-policy.json", ROOT / "evidence" / "baseline" / f"{c}-starter.json", c) for c in CASES]


def main():
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        for pol, saved, case in RUNS:
            fresh = Path(tmp) / saved.name
            subprocess.run([sys.executable, "-m", "netlab", "--case", case, "--policy", pol, "--out", str(fresh)],
                           cwd=ROOT, capture_output=True, text=True)
            same = fresh.exists() and json.loads(fresh.read_text()) == json.loads(saved.read_text())
            bad += not same
            print(f"{'MATCH' if same else 'DIFFERS'}  {saved.relative_to(ROOT).as_posix()}  ({pol}, {case})")
    tests = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], cwd=ROOT,
                           capture_output=True, text=True)
    last = (tests.stderr.strip().splitlines() or ["?"])[-1]
    print(f"unit tests: {last}")
    ok = bad == 0 and tests.returncode == 0
    print(f"\n{'PASS' if ok else 'FAIL'}: {len(RUNS) - bad}/{len(RUNS)} saved runs reproduce exactly; tests {'pass' if tests.returncode == 0 else 'FAIL'}.")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
