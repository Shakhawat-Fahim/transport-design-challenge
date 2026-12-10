#!/usr/bin/env python3
"""Generate stress-case JSON files for the sender policy.

Version history
- v1.0 (2026-12-09): first version, 14 cases.
- v1.1 (2026-12-09): added 15 very fast link (20 Mb/s) and 16 very slow link
  (0.5 Mb/s) to test the two ends of the queue-size trade-off.

Each case targets one way a policy can break. Run from the repo root:
  python3 stress/make_stress.py          # writes stress/*.json
  python3 -m netlab --scenario-file stress/stress-02-slow-link.json --policy policy.json

All cases keep the public defaults unless the case says otherwise:
  link 2 Mb/s, one-way delay 50 ms, shared queue 262,144 B.
"""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
MB = 1_000_000
BASE = dict(link_bps=2_000_000, one_way_ms=50, router_queue_bytes=262_144)


def cmd(id_, at_ms, ttl_ms):
    return {"id": id_, "at_ms": at_ms, "ttl_ms": ttl_ms}


def case(name, upload_mb, limit_ms, commands, outages=(), **override):
    return {"name": name, **BASE, **override, "upload_bytes": upload_mb * MB,
            "limit_ms": limit_ms, "commands": list(commands), "outages": [list(o) for o in outages]}


flap = [(5_000 + 8_000 * k, 6_500 + 8_000 * k) for k in range(10)]

CASES = [
    # 01 Faster link (5 Mb/s). 60 MB needs 96 s at full speed; limit 110 s.
    #    Breaks policies whose video queue is too small to fill a fast link.
    case("stress-01-fast-link", 60, 110_000,
         [cmd("log-gauge", 1_500, 850), cmd("check-camera", 60_000, 850)], link_bps=5_000_000),
    # 02 Slower link (1 Mb/s). A big video queue now takes longer to drain.
    case("stress-02-slow-link", 20, 200_000,
         [cmd(f"op-{i}", t, 850) for i, t in enumerate((1_500, 30_000, 90_000, 150_000))],
         link_bps=1_000_000),
    # 03 Long outage (15 s). Long-life updates should survive it; short ones cannot.
    case("stress-03-long-outage", 20, 125_000,
         [cmd("pre-drop", 9_950, 20_000), cmd("replay-tag", 12_000, 20_000),
          cmd("camera-status", 15_000, 1_000), cmd("after", 26_000, 850)],
         outages=[(10_000, 25_000)]),
    # 04 Flapping link: ten 1.5 s outages. Routine updates every 4 s (850 ms);
    #    a replay tag 0.5 s into each outage (3 s life).
    case("stress-04-flapping", 20, 110_000,
         [cmd(f"routine-{t // 1000:03}", t, 850) for t in range(1_000, 98_000, 4_000)]
         + [cmd(f"tag-{k}", s + 500, 3_000) for k, (s, _) in enumerate(flap)],
         outages=flap),
    # 05 Burst: 40 updates in one step, then 40 updates 10 ms apart.
    case("stress-05-burst", 20, 120_000,
         [cmd(f"burst-a{i:02}", 5_000, 850) for i in range(40)]
         + [cmd(f"burst-b{i:02}", 30_000 + 10 * i, 850) for i in range(40)]),
    # 06 Tight video: 60 MB + 2 s outage, limit 243 s (full speed needs ~242.2 s).
    case("stress-06-tight-video", 60, 243_000,
         [cmd(f"op-{i}", 5_000 + 24_000 * i, 850) for i in range(10)],
         outages=[(100_000, 102_000)]),
    # 07 Updates in flight or queued at the moment the link drops.
    case("stress-07-drop-edge", 20, 120_000,
         [cmd("in-flight", 1_950, 1_500), cmd("just-queued", 1_990, 1_500),
          cmd("during", 2_200, 1_500)],
         outages=[(2_000, 2_500)]),
    # 08 Tight update deadline (100 ms). Lowest possible delay is 60 ms.
    case("stress-08-tight-deadline", 20, 120_000,
         [cmd(f"fast-{i}", t, 100) for i, t in enumerate((3_000, 20_000, 40_000, 60_000, 79_000))]),
    # 09 Short-life status created near the end of an outage: it can still arrive.
    case("stress-09-status-after-outage", 20, 125_000,
         [cmd("replay-tag", 31_000, 3_000), cmd("camera-status", 32_500, 1_000)],
         outages=[(30_000, 33_000)]),
    # 10 Small shared queue (50,000 B). Video can fill it and block updates.
    case("stress-10-small-router", 20, 120_000,
         [cmd("a", 1_500, 850), cmd("b", 10_000, 850), cmd("c", 50_000, 850)],
         router_queue_bytes=50_000),
    # 11 Long one-way delay (300 ms) plus a 1 s outage.
    case("stress-11-long-delay", 20, 120_000,
         [cmd("a", 1_500, 850), cmd("b", 20_000, 850), cmd("c", 60_000, 850),
          cmd("tag", 40_500, 2_000)],
         outages=[(40_000, 41_000)], one_way_ms=300),
    # 12 Public "outage" pattern moved later, plus busy-style updates.
    case("stress-12-review-like", 20, 125_000,
         [cmd("log-gauge", 10_000, 850), cmd("log-debris", 10_700, 850),
          cmd("before", 49_000, 1_200), cmd("camera-status", 51_000, 500),
          cmd("replay-tag", 52_800, 1_500), cmd("after", 53_500, 1_200)],
         outages=[(50_000, 53_000)]),
    # 13 Link down at time 0 for 3 s.
    case("stress-13-outage-at-start", 20, 120_000,
         [cmd("early", 0, 5_000), cmd("normal", 10_000, 850)], outages=[(0, 3_000)]),
    # 14 5 s outage near the end of the upload; limit 86 s (needs ~85.1 s).
    case("stress-14-outage-near-end", 20, 86_000,
         [cmd("late-tag", 80_000, 6_000), cmd("final", 85_000, 850)], outages=[(79_000, 84_000)]),
    # 15 Very fast link (20 Mb/s). 100 MB needs 40 s at full speed; limit 50 s.
    case("stress-15-very-fast-link", 100, 50_000,
         [cmd("a", 1_500, 850), cmd("b", 20_000, 850)], link_bps=20_000_000),
    # 16 Very slow link (0.5 Mb/s). 10 MB needs 160 s; limit 200 s.
    case("stress-16-very-slow-link", 10, 200_000,
         [cmd(f"op-{i}", t, 850) for i, t in enumerate((1_500, 50_000, 120_000))],
         link_bps=500_000),
]

if __name__ == "__main__":
    for c in CASES:
        (HERE / f"{c['name']}.json").write_text(json.dumps(c, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(CASES)} cases to {HERE}")
