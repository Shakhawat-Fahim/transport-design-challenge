#!/usr/bin/env python3
"""Sweep sender policies over the public cases and our stress cases.

Version history
- v1.0 (2026-12-09): first version. Policy grid, public + stress cases,
  per-run CSV, per-policy summary CSV, feasibility oracle for stress cases.
- v1.1 (2026-12-09): oracle counts the update's own sending time (200 B needs more
  than one 10 ms step below 160 kb/s). Found by an external review: at 8 kb/s the
  old oracle called an impossible update savable.

Usage (from the repo root):
  python3 analysis/sweep.py --out runs/sweep            # default grid
  python3 analysis/sweep.py --queues 3000 4000 --rates 10000000 --out runs/s1

Outputs:
  <out>/runs.csv     one row per (policy, case)
  <out>/policies.csv one row per policy, summed over cases
"""

import argparse
import csv
import itertools
from multiprocessing import Pool
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from netlab.checks import case_problems                      # noqa: E402
from netlab.metrics import with_metrics                       # noqa: E402
from netlab.model import TICK_MS, Policy, load_scenario, simulate  # noqa: E402
from netlab.scenarios import PUBLIC                           # noqa: E402

# ---- default grid (kept in one place) ---------------------------------------
GRID = dict(
    rates=[1_800_000, 1_900_000, 2_000_000, 2_500_000, 4_000_000, 10_000_000, 100_000_000],
    queues=[2_000, 2_500, 3_000, 3_500, 4_000, 5_000, 6_000, 8_000, 10_000, 12_000,
            16_000, 20_000, 30_000, 50_000, 100_000, 180_000, 262_144],
    control_first=[True, False],
    on_disconnect=["hold", "drop"],
)
# ------------------------------------------------------------------------------


def load_cases(stress_dir):
    cases = {name: ("public", sc) for name, sc in PUBLIC.items()}
    if stress_dir and Path(stress_dir).is_dir():
        for path in sorted(Path(stress_dir).glob("*.json")):
            sc = load_scenario(path)
            cases[sc.name] = ("stress", sc)
    return cases


def best_case_latency(sc, cmd):
    """Oracle: earliest delivery any policy could get (empty queue, sent at once).

    A packet that starts sending in tick t needs ceil(200 B / bytes-per-tick) ticks,
    then one_way: arrival = t + ticks*TICK + one_way. It is lost if an outage starts
    in (t, arrival]. This is an optimistic bound (empty queue, one update alone). Returns latency in ms, or None if the update
    cannot be delivered before its deadline by any policy.
    """
    deadline = cmd.at_ms + cmd.ttl_ms
    send_ticks = -(-200 * 8_000 // (sc.link_bps * TICK_MS))      # steps to send 200 B, at least 1
    for t in range(cmd.at_ms, min(deadline, sc.limit_ms), TICK_MS):
        arrival = t + send_ticks * TICK_MS + sc.one_way_ms
        if arrival >= deadline:
            return None
        if any(s <= t < e for s, e in sc.outages):
            continue                      # link down when we would send
        if any(t < s <= arrival for s, _ in sc.outages):
            continue                      # link drops while packet in flight
        return arrival - cmd.at_ms
    return None


def run_one(job):
    (kind, sc), pol = job
    res = with_metrics(simulate(sc, Policy(**pol)))
    m = res["command_metrics"]
    done = res["upload_complete_ms"]
    video_ok = done is not None and done <= sc.limit_ms
    missed_feasible, infeasible, margins = 0, 0, []
    for cmd in sc.commands:
        rec = res["commands"][cmd.id]
        floor = best_case_latency(sc, cmd)
        if floor is None:
            infeasible += 1
        elif rec["status"] != "delivered":
            missed_feasible += 1
        if rec["status"] == "delivered":
            margins.append(cmd.ttl_ms - rec["latency_ms"])
    official = None
    if kind == "public":
        official = not any(case_problems(sc, res).values())
    generic = video_ok and missed_feasible == 0 and res["peak_queue_bytes"] <= sc.router_queue_bytes
    return {
        **pol, "case": sc.name, "kind": kind,
        "video_s": None if done is None else done / 1000, "limit_s": sc.limit_ms / 1000,
        "video_margin_s": None if done is None else (sc.limit_ms - done) / 1000,
        "video_ok": video_ok, "updates": len(sc.commands), "delivered": m["delivered"],
        "expired": m["expired"], "dropped": m["dropped"], "pending": m["pending"],
        "infeasible": infeasible, "missed_feasible": missed_feasible,
        "p50_ms": m["p50_ms"], "p90_ms": m["p90_ms"], "p99_ms": m["p99_ms"],
        "min_margin_ms": min(margins) if margins else None,
        "peak_queue": res["peak_queue_bytes"], "official_pass": official, "generic_pass": generic,
    }


def summarise(rows):
    by_pol = {}
    for r in rows:
        key = (r["bulk_rate_bps"], r["bulk_queue_bytes"], r["control_first"], r["on_disconnect"])
        s = by_pol.setdefault(key, dict(zip(
            ("bulk_rate_bps", "bulk_queue_bytes", "control_first", "on_disconnect"), key),
            public_pass=0, stress_pass=0, stress_total=0, missed_feasible=0,
            worst_p99_ms=0, worst_min_margin_ms=None, worst_video_margin_s=None, failed=[]))
        if r["kind"] == "public":
            s["public_pass"] += bool(r["official_pass"])
            ok = r["official_pass"]
        else:
            s["stress_total"] += 1
            s["stress_pass"] += bool(r["generic_pass"])
            ok = r["generic_pass"]
        if not ok:
            s["failed"].append(r["case"])
        s["missed_feasible"] += r["missed_feasible"]
        if r["p99_ms"] is not None:
            s["worst_p99_ms"] = max(s["worst_p99_ms"], r["p99_ms"])
        for col, src in (("worst_min_margin_ms", "min_margin_ms"), ("worst_video_margin_s", "video_margin_s")):
            v = r[src]
            if v is None and src == "video_margin_s":
                v = float("-inf")
            if v is not None and (s[col] is None or v < s[col]):
                s[col] = v
    out = []
    for s in by_pol.values():
        s["failed"] = " ".join(s["failed"])
        out.append(s)
    return out


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rates", type=int, nargs="+", default=GRID["rates"])
    ap.add_argument("--queues", type=int, nargs="+", default=GRID["queues"])
    ap.add_argument("--control-first", choices=["true", "false"], nargs="+",
                    default=[str(v).lower() for v in GRID["control_first"]])
    ap.add_argument("--on-disconnect", choices=["hold", "drop"], nargs="+", default=GRID["on_disconnect"])
    ap.add_argument("--stress-dir", default=str(ROOT / "stress"))
    ap.add_argument("--public-only", action="store_true")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()

    cases = load_cases(None if a.public_only else a.stress_dir)
    policies = [dict(bulk_rate_bps=r, bulk_queue_bytes=q, control_first=c == "true", on_disconnect=d)
                for r, q, c, d in itertools.product(a.rates, a.queues, a.control_first, a.on_disconnect)]
    jobs = [(case, pol) for pol in policies for case in cases.values()]
    with Pool() as pool:
        rows = pool.map(run_one, jobs, chunksize=8)
    write_csv(a.out / "runs.csv", rows)
    write_csv(a.out / "policies.csv", summarise(rows))
    print(f"{len(policies)} policies x {len(cases)} cases = {len(rows)} runs -> {a.out}")


if __name__ == "__main__":
    main()
