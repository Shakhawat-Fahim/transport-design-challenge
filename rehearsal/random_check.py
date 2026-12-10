#!/usr/bin/env python3
"""Check the predict.py rules on many random cases (not only the 21 known ones).

Version history
- v1.0 (2026-12-09): first version.
- v1.1 (2026-12-09): failing cases are saved to REPO_DIR/runs/rand-fail/ (was a fixed path);
  same checks.
Usage (from the repo root): python3 rehearsal/random_check.py . [N] [SEED]
"""
import json
import random
import sys
from pathlib import Path

repo = Path(sys.argv[1]).resolve()
N = int(sys.argv[2]) if len(sys.argv) > 2 else 300
rng = random.Random(int(sys.argv[3]) if len(sys.argv) > 3 else 9)
sys.path.insert(0, str(repo)); sys.path.insert(0, str(repo / "analysis"))
from netlab.model import Command, Scenario, load_policy, simulate   # noqa: E402
from netlab.metrics import with_metrics                              # noqa: E402
from predict import predict                                          # noqa: E402

al = lambda x: int(round(x / 10)) * 10


def make(i):
    L = int(rng.choice([0.25, 0.5, 1, 2, 2, 3, 5, 8, 12, 20]) * 1e6)
    d = rng.choice([10, 30, 50, 50, 100, 200])
    rq = rng.choice([262144] * 6 + [20000, 6000])
    T = rng.uniform(10, 60)
    up = int(T * min(L, 6.4e6) / 8 / 1000) * 1000
    limit = al(T * 1000 * rng.uniform(0.8, 1.6) + 2000)
    outs, t = [], rng.uniform(0, 15000)
    for _ in range(rng.choice([0, 0, 1, 2, 3])):
        s = al(t); e = al(s + rng.uniform(100, 5000))
        if e >= limit: break
        outs.append((s, e)); t = e + rng.uniform(1000, 25000)
    cmds = []
    for j in range(rng.randint(2, 14)):
        cmds.append(Command(id=f"c{j:02d}", at_ms=al(rng.uniform(0, limit * 0.95)),
                            ttl_ms=rng.choice([50, 70, 80, 90, 100, 120, 150, 200, 300, 500, 850, 850, 1500, 3000])))
    if rng.random() < 0.2:
        at = al(rng.uniform(1000, limit * 0.7))
        cmds += [Command(id=f"b{j:03d}", at_ms=at, ttl_ms=850) for j in range(rng.randint(20, 400))]
    return Scenario(name=f"rand-{i}", link_bps=L, one_way_ms=d, router_queue_bytes=rq, upload_bytes=up,
                    limit_ms=limit, commands=tuple(cmds), outages=tuple(outs))


DUMP = repo / "runs" / "rand-fail"; DUMP.mkdir(parents=True, exist_ok=True)


def dump(sc, seed):
    f = DUMP / f"s{seed}-{sc.name}.json"
    f.write_text(json.dumps({"name": f"s{seed}-{sc.name}", "link_bps": sc.link_bps, "one_way_ms": sc.one_way_ms,
                             "router_queue_bytes": sc.router_queue_bytes, "upload_bytes": sc.upload_bytes,
                             "limit_ms": sc.limit_ms, "outages": [list(o) for o in sc.outages],
                             "commands": [{"id": c.id, "at_ms": c.at_ms, "ttl_ms": c.ttl_ms} for c in sc.commands]}))


SEED = int(sys.argv[3]) if len(sys.argv) > 3 else 9
bad = {"policy.json": [], "alternative.json": []}
border = {k: 0 for k in bad}; total = {k: 0 for k in bad}; clipbad = {k: 0 for k in bad}
for i in range(N):
    sc = make(i)
    for pf in bad:
        pol = load_policy(repo / pf)
        clip, ups = predict(sc, pol)
        res = with_metrics(simulate(sc, pol))
        real = res["upload_complete_ms"]
        real_ok = real is not None and real <= sc.limit_ms
        if real_ok != (clip <= sc.limit_ms) and abs(clip - sc.limit_ms) > 100:
            clipbad[pf] += 1; bad[pf].append(f"{sc.name}: clip {clip:.0f} vs real {real} limit {sc.limit_ms}")
        for cid, (st, lat, lo, hi) in ups.items():
            r = res["commands"][cid]; total[pf] += 1
            if st == "borderline":
                border[pf] += 1
            elif st == "delivered" and r["status"] != "delivered":
                dump(sc, SEED); bad[pf].append(f"{sc.name}/{cid}: predicted delivered {lat} ({lo}-{hi}), real {r['status']} | L {sc.link_bps} d {sc.one_way_ms} rq {sc.router_queue_bytes}")
            elif st in ("expired", "dropped") and r["status"] == "delivered":
                dump(sc, SEED); bad[pf].append(f"{sc.name}/{cid}: predicted {st} {lat} ({lo}-{hi}), real delivered {r['latency_ms']} | L {sc.link_bps} d {sc.one_way_ms} rq {sc.router_queue_bytes}")
for pf in bad:
    print(f"{pf}: {N} random cases, {total[pf]} updates | borderline {border[pf]} ({100 * border[pf] / max(1, total[pf]):.1f}%) | "
          f"sure-call mismatches {len(bad[pf]) - clipbad[pf]} | clip class mismatches (>0.1 s from limit) {clipbad[pf]}")
    for line in bad[pf][:12]:
        print("   ", line)
