#!/usr/bin/env python3
"""Live-review helper: predict a new case, pause, then run both policies.

Version history
- v1.0 (2026-12-09): first version. Python (works on Windows, WSL, macOS, Linux).
  Replaces the logic of ops/run_case.sh, which now just calls this script.
- v1.1 (2026-12-09): a bad case file gives a short message, not a traceback;
  the prediction lists each update (created, deadline, predicted delay or range, outcome),
  with "borderline" when the deadline is inside the range (predict.py v1.5); p99 says
  "n/a" when no update is predicted to arrive; prints the review/ file names at the start;
  exit code 1 with a one-line reason when the file is missing or rejected.
- v1.2 (2026-12-10): rejected-file message says "their case", not "the course's case".

Usage (from anywhere):
  python3 ops/run_case.py path/to/case.json            # Windows: py -3 ops\\run_case.py case.json
  python3 ops/run_case.py path/to/case.json --no-pause # skip the pause (rehearsal, scripts)

Steps:
  1. copies the case to review/<name>.json
  2. predicts both policies with analysis/predict.py rules, prints it and saves
     review/<name>-policy-prediction.json and review/<name>-alternative-prediction.json
  3. waits for Enter: say your prediction out loud now
  4. runs the unchanged simulator: review/<name>-policy.json and review/<name>-alternative.json
  5. prints the ops-page link that opens the case, both predictions and both results
"""

import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "analysis"))
from netlab.model import load_policy, load_scenario   # noqa: E402
from predict import prediction_record                  # noqa: E402

POLICIES = ("policy", "alternative")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("case", type=Path)
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--no-pause", action="store_true")
    a = ap.parse_args()

    try:
        sc = load_scenario(a.case)                               # validates the file first
    except FileNotFoundError:
        sys.exit(f"Case file not found: {a.case}. Check the name and the folder (ls *.json).")
    except (ValueError, TypeError, KeyError, json.JSONDecodeError) as e:
        sys.exit(f"Case file rejected by the simulator's own checks: {e}.\n"
                 "Nothing was run. Ask for a corrected file; do not edit their case.")
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", sc.name)
    review = ROOT / "review"; review.mkdir(exist_ok=True)
    case_copy = review / f"{safe}.json"
    if a.case.resolve() != case_copy.resolve():
        shutil.copyfile(a.case, case_copy)

    # ---- 1. prediction (before any simulation) ----
    outs = ", ".join(f"{s0 / 1000:g}-{e0 / 1000:g} s" for s0, e0 in sc.outages) or "none"
    print(f"Case {sc.name}: link {sc.link_bps / 1e6:g} Mb/s, one-way {sc.one_way_ms} ms, shared queue {sc.router_queue_bytes:,} B, "
          f"clip {sc.upload_bytes / 1e6:g} MB by {sc.limit_ms / 1000:g} s, {len(sc.commands)} updates, outages {outs}")
    print(f"Files go to review/{safe}*.json")
    for p in POLICIES:
        rec = prediction_record(sc, load_policy(ROOT / f"{p}.json"))
        (review / f"{safe}-{p}-prediction.json").write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
        s = rec["summary"]; n = len(rec["updates"])
        p99 = f"{s['p99_ms']} ms" if s["p99_ms"] is not None else "n/a (none predicted to arrive)"
        print(f"\nPREDICTION {p}.json: clip ≈ {rec['clip_ms'] / 1000:.2f} s -> {'on time' if rec['clip_on_time'] else 'LATE'}; "
              f"{s['delivered']}/{n} updates delivered, {s['borderline']} borderline, {s['not_delivered']} not delivered; p99 ≈ {p99}")
        rows = list(rec["updates"].items())
        rest = [r for r in rows[4:] if r[1]["status"] != "delivered"]
        show = rows if len(rows) <= 12 else rows[:4] + [None] + rest[:7]
        for r in show:
            if r is None:
                print(f"  … {len(rows) - 4} more: " + (f"{len(rest)} not surely delivered, first ones:" if rest else "all delivered")); continue
            cid, u = r
            when = f"created {u['at_ms'] / 1000:g} s, deadline {u['ttl_ms']} ms"
            if u["latency_ms"] is None:
                print(f"  {cid:<12} {when}: dropped (link down, on_disconnect = drop)")
            else:
                lo, hi = u["range_ms"]
                print(f"  {cid:<12} {when}: arrives in ≈{u['latency_ms']} ms (range {lo}-{hi}) -> {u['status'].upper() if u['status'] != 'delivered' else 'delivered'}")

    if not a.no_pause:
        try:
            input("\nSay your prediction now. Press Enter to run the simulator… ")
        except (EOFError, KeyboardInterrupt):
            sys.exit("\nStopped before the run. The prediction files are saved in review/.")

    # ---- 2. the real runs (unchanged simulator) ----
    for p in POLICIES:
        out = review / f"{safe}-{p}.json"
        rel = lambda f: f.relative_to(ROOT).as_posix()
        cmd = [sys.executable, "-m", "netlab", "--scenario-file", rel(case_copy), "--policy", f"{p}.json", "--out", rel(out)]
        print("\n$ python -m netlab " + " ".join(cmd[3:]))
        subprocess.run(cmd, cwd=ROOT, check=False)

    files = [f"{safe}.json"] + [f"{safe}-{p}-prediction.json" for p in POLICIES] + [f"{safe}-{p}.json" for p in POLICIES]
    print(f"\nOps page (server: python3 -m http.server {a.port} from the repo root):")
    print(f"  http://localhost:{a.port}/ops/?load=" + ",".join("../review/" + f for f in files))
    print("No server? Open ops/index.html and drop these files from review/: " + ", ".join(files))


if __name__ == "__main__":
    main()
