#!/usr/bin/env python3
"""Buffer-size study: what the video queue size (bulk_queue_bytes) changes, from 2 KB to 64 KB.

Version history
- v1.0 (2026-12-10): first version. Prints the evidence tables used in analysis/BUFFER_DILEMMA.md.

Usage (from the repo root; PowerShell: python instead of python3):
  python3 analysis/buffer_study.py            # about 2-3 minutes; prints Markdown tables

Every run uses the unchanged simulator. Unless a table says otherwise, the policy is
control_first = true, on_disconnect = hold, bulk_rate_bps = 100 Mb/s (so only the queue size
limits video), and only bulk_queue_bytes changes.
"""

import glob
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from netlab.checks import case_problems                           # noqa: E402
from netlab.metrics import with_metrics                            # noqa: E402
from netlab.model import Command, Policy, Scenario, load_scenario, simulate   # noqa: E402
from netlab.scenarios import PUBLIC                                # noqa: E402

SIZES = [2000, 2500, 3000, 3500, 4000, 5000, 6000, 8000, 12000, 16000, 24000, 30000, 40000, 64000]
BASE = dict(name="t", one_way_ms=50, router_queue_bytes=262144, outages=())


def pol(q, rate=100_000_000):
    return Policy(bulk_rate_bps=rate, bulk_queue_bytes=q, control_first=True, on_disconnect="hold")


def run(sc, p):
    return with_metrics(simulate(sc, p))


def delivered(r):
    return sum(v["status"] == "delivered" for v in r["commands"].values())


def clip(r):
    d = r["upload_complete_ms"]
    return f"{d / 1000:.2f} s" if d is not None else "INCOMPLETE"


def kb(q):
    return f"{q / 1000:g} KB"


def tightest_deadline(p):
    for ttl in range(60, 600, 10):
        sc = Scenario(link_bps=2_000_000, upload_bytes=20_000_000, limit_ms=120_000,
                      commands=tuple(Command(id=f"u{i}", at_ms=3000 + 9970 * i, ttl_ms=ttl) for i in range(6)), **BASE)
        if delivered(run(sc, p)) == 6:
            return ttl
    return None


def burst(p):
    lo, hi = 0, 1200
    while hi - lo > 1:
        n = (lo + hi) // 2
        sc = Scenario(link_bps=2_000_000, upload_bytes=20_000_000, limit_ms=120_000,
                      commands=tuple(Command(id=f"u{i:04d}", at_ms=5000, ttl_ms=850) for i in range(n)), **BASE)
        lo, hi = (n, hi) if delivered(run(sc, p)) == n else (lo, n)
    return lo


def fastest_link(p):
    ok = None
    for L in (1.5, 2, 2.5, 3, 4, 5, 6, 8, 10, 12, 16, 20, 24, 30, 40, 50, 64, 80):   # 1 Mb/s would need a limit over 300 s
        up = 30_000_000
        lim = int(up * 8 / (L * 1e6) * 1.3 + 1) * 1000
        sc = Scenario(link_bps=int(L * 1e6), upload_bytes=up, limit_ms=lim, commands=(Command(id="a", at_ms=2000, ttl_ms=850),), **BASE)
        d = run(sc, p)["upload_complete_ms"]
        if d is not None and d <= lim:
            ok = L
        else:
            break
    return ok


def main():
    stress = [load_scenario(f) for f in sorted(glob.glob(str(ROOT / "stress" / "stress-*.json")))]
    rehearsal = [load_scenario(f) for f in sorted(glob.glob(str(ROOT / "rehearsal" / "cases" / "[de]*.json")))]
    two = [sc for sc in list(PUBLIC.values()) + stress + rehearsal if sc.link_bps == 2_000_000]

    print("## Table 1 - the five public cases at 2 Mb/s\n")
    print("| Video queue | Video cap | Public checks | healthy clip | large clip (limit 290 s) | large p50 / p90 / p99 | busy p99 |")
    print("|---|---|---|---|---|---|---|")
    for q in SIZES:
        p = pol(q); fails = []; res = {}
        for n, sc in PUBLIC.items():
            r = run(sc, p); res[n] = r
            if any(case_problems(sc, r).values()):
                fails.append(n)
        lg = res["large"]; m = lg["command_metrics"]
        print(f"| {kb(q)} | {q * 800 / 1e6:g} Mb/s | {'all 5 PASS' if not fails else 'FAIL: ' + ', '.join(fails)} | "
              f"{clip(res['healthy'])} | {clip(lg)} | "
              f"{m.get('p50_ms')} / {m.get('p90_ms')} / {m.get('p99_ms')} ms | {res['busy']['command_metrics'].get('p99_ms')} ms |")

    print(f"\n## Table 2 - compared with 8 KB on every 2 Mb/s case we have ({len(two)} cases)\n")
    print("| Video queue | Clip time vs 8 KB (worst case) | Update p99 vs 8 KB | Delivered updates vs 8 KB |")
    print("|---|---|---|---|")
    ref = {sc.name: run(sc, pol(8000)) for sc in two}
    for q in SIZES:
        dc, dp, dd = [], [], []
        for sc in two:
            r = run(sc, pol(q)); b = ref[sc.name]
            if r["upload_complete_ms"] is not None and b["upload_complete_ms"] is not None:
                dc.append(r["upload_complete_ms"] - b["upload_complete_ms"])
            dp.append((r["command_metrics"].get("p99_ms") or 0) - (b["command_metrics"].get("p99_ms") or 0))
            if delivered(r) != delivered(b):
                dd.append(f"{sc.name} {delivered(r) - delivered(b):+d}")
        worst = max(dc, key=abs) if dc else 0
        print(f"| {kb(q)} | {worst / 1000:+.2f} s | {min(dp):+d} to {max(dp):+d} ms | {', '.join(dd) or 'same'} |")

    print("\n## Table 3 - limits: tight deadlines, bursts, faster links, stress cases\n")
    print("| Video queue | Video cap | Tightest deadline that works (2 Mb/s) | Largest burst on time (850 ms, 2 Mb/s) | Fastest link with clip on time (30 % spare) | Stress cases that fail |")
    print("|---|---|---|---|---|---|")
    sres = {q: [run(sc, pol(q)) for sc in stress] for q in SIZES}
    best = [max(delivered(sres[q][i]) for q in SIZES) for i in range(len(stress))]
    for q in SIZES:
        p = pol(q)
        fails = [stress[i].name.replace("stress-", "") for i in range(len(stress))
                 if sres[q][i]["upload_complete_ms"] is None or sres[q][i]["upload_complete_ms"] > stress[i].limit_ms or delivered(sres[q][i]) < best[i]]
        t = tightest_deadline(p)
        print(f"| {kb(q)} | {q * 800 / 1e6:g} Mb/s | {f'{t} ms' if t else 'over 590 ms'} | {burst(p)} | {fastest_link(p)} Mb/s | {', '.join(fails) or 'none'} |")

    print("\n## Table 4 - rehearsal cases whose link is not 2 Mb/s (clip on time? updates delivered)\n")
    sub = [3000, 4000, 5000, 6000, 8000, 12000, 30000]
    print("| Case | Link | " + " | ".join(kb(q) for q in sub) + " |")
    print("|---|---|" + "---|" * len(sub))
    for sc in rehearsal:
        if sc.link_bps == 2_000_000:
            continue
        cells = []
        for q in sub:
            r = run(sc, pol(q)); d = r["upload_complete_ms"]
            cells.append(("on time" if d is not None and d <= sc.limit_ms else "LATE") + f", {delivered(r)}/{len(sc.commands)}")
        print(f"| {sc.name} | {sc.link_bps / 1e6:g} Mb/s | " + " | ".join(cells) + " |")

    print("\n## Table 5 - limiting video with the admission rate instead of the queue (large case, 2 Mb/s link)\n")
    print("| Admission rate | Video queue | large p50 / p99 | large clip (limit 290 s) |")
    print("|---|---|---|---|")
    for rate, q in [(10e6, 4000), (3.2e6, 4000), (10e6, 8000), (1.9e6, 180000), (2.0e6, 180000), (2.2e6, 180000), (10e6, 180000)]:
        r = run(PUBLIC["large"], pol(q, int(rate))); m = r["command_metrics"]
        print(f"| {rate / 1e6:g} Mb/s | {kb(q)} | {m.get('p50_ms')} / {m.get('p99_ms')} ms | {clip(r)} |")


if __name__ == "__main__":
    main()
