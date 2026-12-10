#!/usr/bin/env python3
"""Evidence table for the recommended video buffer: 3 to 8 KB, with the real recommended settings.

Version history
- v1.0 (2026-12-10): first version. Fixed experiments E1-E11 with pass rules set before running,
  plus a randomised test R (seeded) of cases with links from 1 to 6 Mb/s.
- v1.1 (2026-12-10): Table A has a "30 KB alt" column (alternative.json: 30,000 B, 100 Mb/s rate,
  hold), run through the same experiments and pass rules. "Best" in E2/E4 is still taken over the
  3-8 KB sizes, so their cells are unchanged. E4 names the failed stress cases when they are not
  only stress-15; E6 says "(all late)" when no update arrives.
- v1.2 (2026-12-10): clearer E2 wording only (what is timed, and the pass rule); no number changes.

Usage (from the repo root; PowerShell: python instead of python3):
  python3 analysis/six_kb_evidence.py            # about 3-5 minutes; prints Markdown tables

Policy for every candidate: bulk_rate_bps 10 Mb/s, control_first true, on_disconnect hold;
only bulk_queue_bytes changes. The 30 KB alternative (100 Mb/s) is shown for reference.
"""

import random
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from netlab.checks import case_problems                           # noqa: E402
from netlab.metrics import with_metrics                            # noqa: E402
from netlab.model import Command, Policy, Scenario, load_scenario, simulate   # noqa: E402
from netlab.scenarios import PUBLIC                                # noqa: E402

SIZES = [3000, 4000, 5000, 6000, 7000, 8000]
ALT = Policy(bulk_rate_bps=100_000_000, bulk_queue_bytes=30_000, control_first=True, on_disconnect="hold")
BASE = dict(name="t", one_way_ms=50, router_queue_bytes=262144, outages=())


def pol(q):
    return Policy(bulk_rate_bps=10_000_000, bulk_queue_bytes=q, control_first=True, on_disconnect="hold")


def run(sc, p):
    return with_metrics(simulate(sc, p))


def dl(r):
    return sum(v["status"] == "delivered" for v in r["commands"].values())


def on_time(sc, r):
    d = r["upload_complete_ms"]
    return d is not None and d <= sc.limit_ms


def tightest(p):
    for ttl in range(60, 400, 10):
        sc = Scenario(link_bps=2_000_000, upload_bytes=20_000_000, limit_ms=120_000,
                      commands=tuple(Command(id=f"u{i}", at_ms=3000 + 9970 * i, ttl_ms=ttl) for i in range(6)), **BASE)
        if dl(run(sc, p)) == 6:
            return ttl


def burst(p):
    lo, hi = 0, 1200
    while hi - lo > 1:
        n = (lo + hi) // 2
        sc = Scenario(link_bps=2_000_000, upload_bytes=20_000_000, limit_ms=120_000,
                      commands=tuple(Command(id=f"u{i:04d}", at_ms=5000, ttl_ms=850) for i in range(n)), **BASE)
        lo, hi = (n, hi) if dl(run(sc, p)) == n else (lo, n)
    return lo


def random_case(rng, i):
    L = rng.choice([1.0, 1.5, 2.0, 2.0, 2.0, 2.5, 3.0, 3.5, 4.0, 5.0, 6.0])
    d = rng.choice([20, 50, 50, 50, 100])
    full = rng.uniform(30, 120)
    limit = int(min(295, full * rng.uniform(1.10, 1.50) + 1)) * 1000
    up = int(full * L * 1e6 / 8 / 1000) * 1000
    outs, t = [], rng.uniform(5000, 40000)
    for _ in range(rng.choice([0, 0, 1, 1, 2])):
        s = int(t / 10) * 10; e = int((s + rng.uniform(500, 4000)) / 10) * 10
        if e >= limit:
            break
        outs.append((s, e)); t = e + rng.uniform(5000, 30000)
    cmds = [Command(id=f"c{j}", at_ms=int(rng.uniform(1000, limit * 0.9) / 10) * 10,
                    ttl_ms=rng.choice([100, 150, 200, 300, 500, 850, 850, 1200, 1500])) for j in range(rng.randint(3, 12))]
    if rng.random() < 0.2:
        at = int(rng.uniform(2000, limit * 0.7) / 10) * 10
        cmds += [Command(id=f"b{j}", at_ms=at, ttl_ms=850) for j in range(rng.randint(10, 100))]
    return Scenario(name=f"r{i}", link_bps=int(L * 1e6), one_way_ms=d, router_queue_bytes=262144, upload_bytes=up,
                    limit_ms=limit, commands=tuple(cmds), outages=tuple(outs))


def main():
    names = [f"{q // 1000} KB" for q in SIZES]
    # Table A columns: the six sizes with the recommended settings, then the 30 KB alternative (v1.1)
    cands = [(f"{q // 1000} KB", pol(q)) for q in SIZES] + [("30 KB alt", ALT)]
    cn = [n for n, _ in cands]
    sizes_only = names                     # "best" in E2/E4 is taken over the 3-8 KB sizes only
    rows = []

    def row(code, test, rule, vals, ok):
        rows.append((code, test, rule, [f"{v} {'✓' if k else '✗'}" if k is not None else f"{v}" for v, k in zip(vals, ok)]))

    def each(fn):
        return {n: fn(p) for n, p in cands}

    def worst(r):
        lat = [v["latency_ms"] for v in r["commands"].values() if v["status"] == "delivered"]
        return max(lat) if lat else None

    # E1 public checks
    pub = each(lambda p: [n for n, sc in PUBLIC.items() if any(case_problems(sc, run(sc, p)).values())])
    row("E1", "5 public cases (course check)", "all 5 PASS", ["5/5" if not pub[n] else f"{5 - len(pub[n])}/5" for n in cn], [not pub[n] for n in cn])
    # E2/E3 large case at 2 Mb/s
    lg = each(lambda p: run(PUBLIC["large"], p))
    best_clip = min(lg[n]["upload_complete_ms"] or 10**9 for n in sizes_only)
    row("E2", "public `large`: when the 60 MB clip finishes (2 Mb/s, limit 290 s)", "at most 0.1 s slower than the fastest size", [f"{lg[n]['upload_complete_ms'] / 1000:.2f} s" for n in cn],
        [lg[n]["upload_complete_ms"] - best_clip <= 100 for n in cn])
    row("E3", "large: update delay p50 / p99 (2 Mb/s)", "lower is better (no pass line)", [f"{lg[n]['command_metrics']['p50_ms']} / {lg[n]['command_metrics']['p99_ms']} ms" for n in cn], [None] * len(cn))
    # E4 stress suite
    stress = sorted((ROOT / "stress").glob("stress-*.json"))
    scs = [load_scenario(f) for f in stress]
    res = each(lambda p: [run(sc, p) for sc in scs])
    bestd = [max(dl(res[n][i]) for n in sizes_only) for i in range(len(scs))]
    fails = {n: [scs[i].name.replace("stress-", "") for i in range(len(scs)) if not on_time(scs[i], res[n][i]) or dl(res[n][i]) < bestd[i]] for n in cn}
    row("E4", "16 stress cases", "pass all but very-fast-link (20 Mb/s, the alternative's job)",
        [f"{16 - len(fails[n])}/16" + ("" if set(fails[n]) <= {"15-very-fast-link"} else " (fails " + ", ".join(f[:2] for f in fails[n]) + ")") for n in cn],
        [set(fails[n]) <= {"15-very-fast-link"} for n in cn])
    # E5 5 Mb/s
    s1 = load_scenario(ROOT / "stress" / "stress-01-fast-link.json")
    r1 = each(lambda p: run(s1, p))
    row("E5", "stress-01: 5 Mb/s link, 60 MB by 110 s", "clip on time with >= 5 % spare (GO)",
        [f"{r1[n]['upload_complete_ms'] / 1000:.1f} s ({100 * (s1.limit_ms - r1[n]['upload_complete_ms']) / s1.limit_ms:.0f} %)" if on_time(s1, r1[n]) else "incomplete" for n in cn],
        [on_time(s1, r1[n]) and (s1.limit_ms - r1[n]["upload_complete_ms"]) >= 0.05 * s1.limit_ms for n in cn])
    # E6 100 ms deadline
    s8 = load_scenario(ROOT / "stress" / "stress-08-tight-deadline.json")
    r8 = each(lambda p: run(s8, p))
    row("E6", "stress-08: 100 ms deadlines", "5/5 delivered with >= 15 % spare (GO)",
        [f"{dl(r8[n])}/5" + (f", worst {worst(r8[n])} ms" if worst(r8[n]) is not None else " (all late)") for n in cn],
        [dl(r8[n]) == 5 and worst(r8[n]) <= 85 for n in cn])
    # E7 tightest deadline, E8 burst
    t = each(tightest)
    row("E7", "tightest deadline that works (2 Mb/s)", "<= 80 ms", [f"{t[n]} ms" for n in cn], [t[n] <= 80 for n in cn])
    b = each(burst)
    row("E8", "largest burst on time (850 ms, 2 Mb/s)", ">= 960 (8 KB level)", [str(b[n]) for n in cn], [b[n] >= 960 for n in cn])
    # E9-E11 rehearsal cases
    for code, f, rule, kind in [("E9", "d02-slow-link.json", "3/3 delivered", "slow"), ("E10", "d09-slow-radio.json", "13/13 delivered", "radio"),
                                ("E11", "d10-fast-radio.json", "clip on time", "fast")]:
        sc = load_scenario(ROOT / "rehearsal" / "cases" / f)
        rr = each(lambda p: run(sc, p))
        label = {"slow": "0.25 Mb/s link, 300 ms deadlines", "radio": "1 Mb/s link, 80 ms one-way", "fast": "8 Mb/s link, 70 MB by 90 s"}[kind]
        if kind == "fast":
            row(code, f"{f[:3]}: {label}", rule + " (else use the alternative)", ["on time" if on_time(sc, rr[n]) else "late" for n in cn], [on_time(sc, rr[n]) for n in cn])
        else:
            row(code, f"{f[:3]}: {label}", rule, [f"{dl(rr[n])}/{len(sc.commands)}" for n in cn], [dl(rr[n]) == len(sc.commands) for n in cn])

    print("## Table A - fixed experiments (3-8 KB: recommended settings, 10 Mb/s, control first, hold; "
          "30 KB alt = alternative.json, 100 Mb/s)\n")
    print("| # | Experiment | Pass rule | " + " | ".join(cn) + " |")
    print("|---|---|---|" + "---|" * len(cn))
    for code, test, rule, cells in rows:
        print(f"| {code} | {test} | {rule} | " + " | ".join(cells) + " |")
    must = [r for r in rows if r[0] in ("E1", "E2", "E4", "E5", "E6", "E7")]
    print("\n| Must-pass experiments (E1, E2, E4, E5, E6, E7) | " + " | ".join(
        f"{sum('✓' in r[3][k] for r in must)}/{len(must)}" for k in range(len(cn))) + " |")
    print("|---|" + "---|" * len(cn))

    # R randomised test
    rng = random.Random(6)
    N = 300
    cases = [random_case(rng, i) for i in range(N)]
    pols = {n: pol(q) for n, q in zip(names, SIZES)}
    pols["30 KB alt"] = ALT
    out = {n: [] for n in pols}
    for sc in cases:
        rs = {n: run(sc, p) for n, p in pols.items()}
        best = max(dl(r) for r in rs.values())
        for n, r in rs.items():
            out[n].append(on_time(sc, r) and dl(r) >= best)
    print(f"\n## Table B - randomised test: {N} random cases (seed 6), links 1-6 Mb/s (2 Mb/s most often)\n")
    print("Pass = clip on time AND no update lost that another candidate delivered. Cases mix one-way delay 20-100 ms, 0-2 outages, "
          "3-12 updates with deadlines 100-1,500 ms, 20 % with a burst of 10-100 updates, time limits 10-50 % above the full-link time.\n")
    print("| | " + " | ".join(pols) + " |")
    print("|---|" + "---|" * len(pols))
    print("| Cases passed | " + " | ".join(f"{sum(v)}/{N} ({100 * sum(v) / N:.0f} %)" for v in out.values()) + " |")
    for lab, lo, hi in [("1-1.5 Mb/s", 0, 1.5), ("2 Mb/s", 1.5, 2.0), ("2.5-3 Mb/s", 2.0, 3.0), ("3.5-4 Mb/s", 3.0, 4.0),
                        ("5 Mb/s", 4.0, 5.0), ("6 Mb/s", 5.0, 6.0)]:
        idx = [i for i, sc in enumerate(cases) if lo < sc.link_bps / 1e6 <= hi]
        print(f"| links {lab} ({len(idx)} cases) | " + " | ".join(f"{sum(out[n][i] for i in idx)}/{len(idx)}" for n in pols) + " |")
    pair = {n: sum(out[n][i] or out["30 KB alt"][i] for i in range(N)) for n in names}
    print("| **with the 30 KB alternative as backup** | " + " | ".join(f"{pair[n]}/{N}" for n in names) + " | - |")


if __name__ == "__main__":
    main()
