#!/usr/bin/env python3
"""Review-style test cases: one per row of the playbook's keep-or-change table.

Version history
- v1.0 (2026-12-09): first version, 9 valid cases + 1 invalid file.
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
MB = 1_000_000


def case(fname, name, link, mb, limit, cmds, outages=(), d=50):
    return fname, {"name": name, "link_bps": link, "one_way_ms": d, "router_queue_bytes": 262_144,
                   "upload_bytes": mb * MB, "limit_ms": limit,
                   "commands": [{"id": i, "at_ms": a, "ttl_ms": t} for i, a, t in cmds],
                   "outages": [list(o) for o in outages]}


CASES = [
    # T1 expected GO: ordinary 2 Mb/s case, one outage with a held tag
    case("t1.json", "rc-go", 2_000_000, 25, 140_000,
         [("lap", 5_000, 850), ("tag", 30_500, 3_000), ("status", 31_000, 600), ("after", 33_000, 850)], [(30_000, 32_000)]),
    # T2 expected ACTION for ours (capped at 6.4 Mb/s on 12 Mb/s), GO for the alternative
    case("t2.json", "rc-fast-link", 12_000_000, 80, 80_000, [("a", 2_000, 850), ("b", 40_000, 850)]),
    # T3 expected ACTION: 0.25 Mb/s, 300 ms deadlines, updates expire behind queued video
    case("t3.json", "rc-slow-link", 250_000, 2, 100_000, [("a", 2_000, 300), ("b", 30_000, 300), ("c", 60_000, 300)]),
    # T4 expected ACTION: 1,000 updates in one step (burst)
    case("t4.json", "rc-burst", 2_000_000, 10, 60_000, [(f"u{i:04}", 2_000, 850) for i in range(1000)]),
    # T5 expected GO + info: a 50 ms deadline is impossible (floor 60 ms)
    case("t5.json", "rc-impossible", 2_000_000, 20, 120_000, [("too-short", 3_000, 50), ("normal", 6_000, 850)]),
    # T6 expected CHECK: 90 ms deadlines, ours takes 80 ms (thin margin)
    case("t6.json", "rc-thin-margin", 2_000_000, 20, 120_000, [("a", 3_000, 90), ("b", 50_000, 90)]),
    # T7 expected CHECK: clip spare under 5% of the limit
    case("t7.json", "rc-thin-clip", 2_000_000, 20, 82_000, [("a", 3_000, 850)]),
    # T8 expected GO: 200 ms link delay, held tag across an outage (tests the rules with d != 50)
    case("t8.json", "rc-long-delay", 2_000_000, 20, 100_000,
         [("a", 2_000, 850), ("tag", 40_500, 1_500), ("b", 60_000, 850)], [(40_000, 41_000)], d=200),
    # T9 name with spaces: the copy in review/ uses a safe name
    case("t9.json", "Review Case 9", 2_000_000, 5, 40_000, [("a", 1_000, 850)]),
]
BAD = {"name": "rc-bad", "link_bps": 2_000_000, "one_way_ms": 50, "router_queue_bytes": 262_144,
       "upload_bytes": 5 * MB, "limit_ms": 40_000, "commands": [{"id": "a", "at_ms": 1_505, "ttl_ms": 850}], "outages": []}

if __name__ == "__main__":
    for fname, c in CASES:
        (HERE / fname).write_text(json.dumps(c, indent=2) + "\n")
    (HERE / "t10-bad.json").write_text(json.dumps(BAD, indent=2) + "\n")
    print("wrote", len(CASES) + 1, "files")
