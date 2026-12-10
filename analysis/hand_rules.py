#!/usr/bin/env python3
"""Show the step 3.3 head prediction worked out line by line, for both policies.

Version history
- v1.1 (2026-12-10): docstring updated for the 6,000 B recommended policy (4.8 Mb/s cap, was 6.4).
  The numbers it prints always come from policy.json, so they needed no change.
- v1.0 (2026-12-10): first version. Uses the simple rules of the rehearsal book (step 3.3),
  prints every number, then the full analysis/predict.py result for comparison.

Usage (from the repo root; PowerShell: python instead of python3):
  python3 analysis/hand_rules.py review-case.json

Rules (L = link in Mb/s, d = one-way delay in ms, q = video queue in bytes):
  R1 video speed   v = min(L, q x 800 b/s): ours 4.8 Mb/s cap (6,000 B), alternative 24 Mb/s cap
  R2 clip time     MB x 8 / v  + each outage that starts before the clip ends
                   + (10 + d) ms per such outage after t = 0  + (10 + d) ms once
                   + n x 1.6 / L ms for updates sent before the clip ends (only when v = L)
  R3 update delay  d + q x 8 / L, rounded up to 10 ms, never below 10 + d;
                   after the clip is done: 10 + d; the k-th update in the same step waits k x 1.6 / L ms more
  R4 hold          created while the link is down, or the link drops before it arrives
                   (still queued or in flight): arrives at outage end + 10 + d
  R5 deadline      on time only if delay < deadline (equal = late)
  R6 borderline    deadline between (delay - 20 - 8 / L) and (delay + 10): may go either way
"""

import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "analysis"))
from netlab.model import load_policy, load_scenario   # noqa: E402
from predict import prediction_record                 # noqa: E402

POLICIES = (("Recommended", "policy.json"), ("Alternative", "alternative.json"))
g = lambda x: f"{x:,.2f}".rstrip("0").rstrip(".")      # 2.50 -> 2.5, 102.12 stays


def ceil10(x):
    return math.ceil(x / 10 - 1e-9) * 10


def hand(sc, pol, show):
    L = sc.link_bps / 1e6; d = sc.one_way_ms
    q = min(pol.bulk_queue_bytes, sc.router_queue_bytes)
    cap = q * 800 / 1e6
    v = min(L, cap, pol.bulk_rate_bps / 1e6)
    p = print if show else (lambda *a, **k: None)
    p(f"R1 video speed: v = min(L {g(L)}, cap {g(cap)}) = {g(v)} Mb/s" + ("   <- the policy's cap is the limit, not the link" if v < L else ""))
    base = sc.upload_bytes / 1e6 * 8 / v
    clip = base + (10 + d) / 1000
    lines = [f"{g(sc.upload_bytes / 1e6)} MB x 8 / {g(v)} Mb/s = {g(base)} s", f"+ {(10 + d) / 1000:g} s once (last chunk: 10 ms + {d} ms one-way)"]
    for s, e in sc.outages:
        if s / 1000 < clip:
            extra = (e - s) / 1000 + ((10 + d) / 1000 if s > 0 else 0)
            clip += extra
            lines.append(f"+ outage {s / 1000:g}-{e / 1000:g} s: {g((e - s) / 1000)} s" + (f" + {(10 + d) / 1000:g} s (in flight lost)" if s > 0 else ""))
    sent_before = sum(1 for c in sc.commands if c.at_ms / 1000 < clip)
    if v >= L and sent_before:
        add = sent_before * 1.6 / L / 1000
        clip += add
        if add >= 0.005:
            lines.append(f"+ {sent_before} updates x 1.6 / {g(L)} ms = {g(add)} s")
    lim = sc.limit_ms / 1000
    p("R2 clip time:   " + "\n                ".join(lines))
    p(f"                = {g(clip)} s of {g(lim)} s -> " + (f"on time, {g(lim - clip)} s spare ({100 * (lim - clip) / lim:.0f}% of the limit)" if clip <= lim else "LATE"))
    qdelay = d + q * 8 / (L * 1000)
    floor = 10 + d
    one = max(floor, ceil10(qdelay))
    p(f"R3 update delay: d + q x 8 / L = {d} + {q:,} x 8 / {g(L)} Mb/s = {g(qdelay)} -> {one} ms (after the clip is done: {floor} ms)")
    res = {}; same = {}; shown_odd = 0
    for c in sorted(sc.commands, key=lambda c: c.at_ms):
        k = same.get(c.at_ms, 0); same[c.at_ms] = k + 1
        held = next(((s, e) for s, e in sc.outages if s <= c.at_ms < e), None)
        anyp = held is not None                          # no policy can send it earlier than the link returns
        if held:
            lat = held[1] + 10 + d - c.at_ms; how = f"link down {held[0] / 1000:g}-{held[1] / 1000:g} s -> hold, arrives {(held[1] + 10 + d) / 1000:g} s"
        elif c.at_ms / 1000 >= clip:
            lat = floor; how = "after the clip -> empty queue"
        else:
            lat = one + k * 1.6 / L; how = "link up" + (f", {k} earlier in this step" if k else "")
            caught = next(((s, e) for s, e in sc.outages if c.at_ms < s < c.at_ms + lat), None)
            if caught:                                   # R4: the link drops before it arrives
                held = caught
                anyp = c.at_ms + floor >= caught[0]      # even an empty queue could not beat the drop
                lat = caught[1] + 10 + d - c.at_ms
                how = f"link drops at {caught[0] / 1000:g} s before it arrives -> hold, arrives {(caught[1] + 10 + d) / 1000:g} s"
        lo, hi = max(floor, lat - 20 - 8 / L), lat + 10
        if held and pol.on_disconnect == "drop":
            st = "DROPPED"
        elif hi < c.ttl_ms:
            st = "delivered"
        elif lo >= c.ttl_ms:
            st = "LATE" + (" (any policy)" if (anyp and held and held[1] + 10 + d - c.at_ms >= c.ttl_ms) or floor >= c.ttl_ms else "")
        else:
            st = "BORDERLINE"
        res[c.id] = (st, lat)
        many = len(sc.commands) > 12
        if show and (not many or (st == "delivered" and k == 0 and len(res) <= 3) or (st != "delivered" and shown_odd < 5)):
            p(f"  {c.id:<14} created {c.at_ms / 1000:g} s, deadline {c.ttl_ms} ms: {how} -> {g(lat)} ms -> {st}")
            shown_odd += st != "delivered"
    sure_late = [k for k, (st, _) in res.items() if st.startswith("LATE") and "(any policy)" not in st or st == "DROPPED"]
    tight = [k for k, (st, lat) in res.items() if st == "delivered" and lat > 0.85 * next(c.ttl_ms for c in sc.commands if c.id == k)]
    verdict = ("ACTION" if clip > lim or sure_late else
               "CHECK" if (lim - clip) < 0.05 * lim or tight or any(st == "BORDERLINE" for st, _ in res.values()) else "GO")
    n_ok = sum(1 for st, _ in res.values() if st == "delivered")
    n_b = sum(1 for st, _ in res.values() if st == "BORDERLINE")
    if len(sc.commands) > 12:
        p(f"  ({len(res)} updates: {n_ok} delivered, {n_b} borderline, {len(res) - n_ok - n_b} not delivered; only a few lines shown)")
    p(f"=> guess: {verdict}  (clip {'on time' if clip <= lim else 'LATE'}, {n_ok}/{len(res)} updates delivered" + (f", {n_b} borderline" if n_b else "") + ")")
    return clip, res, verdict


def main():
    if len(sys.argv) != 2:
        sys.exit("Usage: python3 analysis/hand_rules.py CASE.json")
    try:
        sc = load_scenario(Path(sys.argv[1]))
    except FileNotFoundError:
        sys.exit(f"Case file not found: {sys.argv[1]}")
    except (ValueError, TypeError, KeyError) as e:
        sys.exit(f"Case file rejected by the simulator's own checks: {e}")
    outs = ", ".join(f"{s / 1000:g}-{e / 1000:g} s" for s, e in sc.outages) or "none"
    print(f"Case {sc.name}: link {sc.link_bps / 1e6:g} Mb/s, one-way {sc.one_way_ms} ms, shared queue {sc.router_queue_bytes:,} B, "
          f"clip {sc.upload_bytes / 1e6:g} MB by {sc.limit_ms / 1000:g} s, outages {outs}, {len(sc.commands)} updates")
    for label, pf in POLICIES:
        pol = load_policy(ROOT / pf)
        print(f"\n--- {label} ({pf}: video queue {pol.bulk_queue_bytes:,} B, on_disconnect {pol.on_disconnect}) ---")
        hand(sc, pol, True)
        rec = prediction_record(sc, pol)
        s = rec["summary"]
        print(f"   full script (analysis/predict.py): clip {rec['clip_ms'] / 1000:.2f} s, {s['delivered']}/{len(rec['updates'])} delivered"
              + (f", {s['borderline']} borderline" if s["borderline"] else "") + f", {s['not_delivered']} not delivered")
    print("\nThis is a head-math check only: nothing was simulated. Run python3 ops/run_case.py for the real runs.")


if __name__ == "__main__":
    main()
