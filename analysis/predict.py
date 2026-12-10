#!/usr/bin/env python3
"""Predict a case by hand rules (no simulation), and check the rules against netlab.

Version history
- v1.0 (2026-12-09): first version. Rules for clip time, update delay, held updates
  and outage losses; --check compares them with the simulator on public + stress cases.
- v1.1 (2026-12-09): R3 refined: an update created after the clip has finished meets
  an empty queue, so its delay is the floor 10 + d.
- v1.2 (2026-12-09): the video queue is limited by the shared queue too:
  q = min(bulk_queue_bytes, router_queue_bytes) (idea taken from the v2.0 package's model).
- v1.3 (2026-12-09): delay floor = (steps to send 200 B) x 10 + d, not 10 + d (matters
  below 160 kb/s); --check now flags clip on-time/late class errors in both directions.
- v1.4 (2026-12-09): --out FILE saves the prediction as JSON (kind "netlab-prediction")
  so the ops page can show it before the run and compare it with the result after.
- v1.5 (2026-12-09): R6 range. Each update gets a delay range [low, high], not one number
  (where the 10 ms step and the queue level fall is not known by hand). If the deadline
  is inside the range the update is "borderline" (may go either way). --check counts
  only sure calls as mismatches and reports the borderline count. Found by the new-case
  test: ttl 90 ms at 2 Mb/s arrived in 80 ms but was predicted at 90 ms (expired).
  R3 refined: an update created less than q*8/L before the clip ends waits only behind
  the rest of the clip: d + min(q*8/L, clip end - d - created).
  R3b: updates from an earlier step that are still queued are ahead too (a burst that is
  still being sent). R2 refined: update bytes delay the clip only when the link is the video
  limit, only before the clip ends, and not for updates that are never sent (created while
  down and dropped, or held past their deadline). R4 with the range: an outage that starts
  inside an update's delay range makes it borderline when held and not-held give different
  outcomes. At t = 0 and at the step the link returns no video is queued yet. Held updates
  that expire before the link returns are not re-sent. Found by 3,600 random cases
  (scripts in the step 9 test notes).

Usage (from the repo root):
  python3 analysis/predict.py path/to/case.json [--policy policy.json] [--out pred.json]   # predict one case
  python3 analysis/predict.py --check                                       # rules vs simulator, both policies

The rules (all times in ms; L = link b/s; q = bulk_queue_bytes; d = one-way delay):
  R1 video speed   v = min(L, q*800, bulk_rate_bps), with q = min(bulk_queue_bytes, shared queue size)
  R2 clip time     clip bytes * 8 / v (+ 200 B per update sent before the clip ends, when v = L)
                   + each outage that starts before the clip ends (its length)
                   + (10 + d) once, + (10 + d) per such outage after t = 0 (packets lost in flight)
  R3 update delay  link up: max(floor, d + q*8/L), to the 10 ms step; n updates in one step add n*200*8/L;
                   floor = (steps to send 200 B, 1 at >= 160 kb/s) x 10 + d; near the clip's end the
                   wait is only the clip sending time left (v1.5), and after the clip is done: floor;
                   updates from earlier steps still queued add their bytes too (a burst still being sent)
  R4 hold          an update created during an outage, or still in flight/queued when it starts,
                   is sent when the link returns: arrives at (outage end + 10 + d)
  R5 deadline      delivered only if it arrives before its deadline; otherwise expired
  R6 range         delay is in [low, high]: high = R3/R4 value + 10, low = R3/R4 value - 20
                   - 1,000 B * 8 / L (one video chunk), never below the floor;
                   deadline above high: delivered; at or below low: expired; else borderline
"""

import argparse
import json
from collections import deque
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from netlab.metrics import with_metrics                      # noqa: E402
from netlab.model import load_policy, load_scenario, simulate  # noqa: E402
from netlab.scenarios import PUBLIC                          # noqa: E402

STEP = 10


def predict(sc, pol):
    L, d = sc.link_bps, sc.one_way_ms
    q = min(pol.bulk_queue_bytes, sc.router_queue_bytes)    # R1: the shared queue can be the tighter limit
    v = min(L, q * 800, pol.bulk_rate_bps)
    upd_ms = 200 * 8 * 1000 / L                             # one 200 B update on the link

    def never_sent(c):                                      # created while down: dropped, or (hold) expires before the link returns
        return any(s <= c.at_ms < e and (pol.on_disconnect == "drop" or c.at_ms + c.ttl_ms <= e) for s, e in sc.outages)

    # R2: video time + outages that start before the clip ends; updates sent before the clip ends
    # delay it only when the link is the video limit (v = L); otherwise they use spare link time.
    clip = sc.upload_bytes * 8 / v * 1000 + (STEP + d)
    events = sorted([(s, 0, (s, e)) for s, e in sc.outages] +
                    [(c.at_ms, 1, None) for c in sc.commands if not never_sent(c)], key=lambda x: (x[0], x[1]))
    for t, kind, out in events:
        if t >= clip:
            break
        if kind == 0:
            clip += (out[1] - out[0]) + (STEP + d if out[0] > 0 else 0)
        elif v >= L:
            clip += upd_ms
    floor = -(-200 * 8_000 // (L * STEP)) * STEP + d   # R3: sending 200 B may take > 1 step on slow links
    ups = {}
    chunk_ms = 1000 * 8 * 1000 / L                         # R6: one video chunk on the link
    queued = deque()                                       # R3b: when earlier updates leave the sender (FIFO order)
    last_t = None
    held_at = {}
    qfull = q * 8 * 1000 / L

    def judge(lat, ttl):                                   # R5 + R6: the delay range decides the status
        low, high = max(floor, lat - 2 * STEP - chunk_ms), lat + STEP
        return ("delivered" if high < ttl else "expired" if low >= ttl else "borderline"), low, high

    for c in sorted(sc.commands, key=lambda c: c.at_ms):
        if last_t is not None and any(last_t < s <= c.at_ms for s, _ in sc.outages):
            queued = deque(x for x in queued if x > c.at_ms)  # an outage cleared the queue; held ones were re-added
        while queued and queued[0] <= c.at_ms:
            queued.popleft()
        last_t = c.at_ms
        left = max(0.0, clip - d - c.at_ms)                  # R3: near the end only the rest of the clip is ahead
        fresh = c.at_ms == 0 or any(c.at_ms == e for _, e in sc.outages)
        vid = 0.0 if fresh else qfull                        # R3: at t = 0 or the step the link returns, no video is queued yet
        base = min(vid, left)
        backlog = len(queued) * upd_ms                       # R3b: earlier updates still queued are ahead too
        extra = min(vid + backlog, max(left, backlog)) - base     # (the clip time left already counts them)
        wait = math.ceil(max(floor, d + base) / STEP - 1e-9) * STEP
        lat = wait + extra
        leave = c.at_ms + base + extra + upd_ms
        st, low, high = judge(lat, c.ttl_ms)
        for s, e in sc.outages:                             # R4: down at creation, or caught before it arrives
            down_now = s <= c.at_ms < e
            if not down_now and not (c.at_ms < s <= c.at_ms + high):
                continue
            k = held_at.get(e, 0)
            if pol.on_disconnect == "drop":
                st_h, lat_h, low_h, high_h = "dropped", None, None, None
            else:
                lat_h = e + STEP + d + k * upd_ms - c.at_ms  # held updates go first when the link returns
                st_h, low_h, high_h = judge(lat_h, c.ttl_ms)
            if down_now or s <= c.at_ms + low:              # surely caught by the outage
                st, lat, low, high = st_h, lat_h, low_h, high_h
            elif (st == "delivered") != (st_h == "delivered") or "borderline" in (st, st_h):
                st, high = "borderline", (high_h if high_h is not None else high)   # may arrive before the outage, or not
            if down_now or s <= c.at_ms + low:
                if st_h != "dropped" and c.at_ms + c.ttl_ms > e:   # still alive when the link returns: re-sent first
                    held_at[e] = k + 1
                    leave = e + (k + 1) * upd_ms
                else:
                    leave = None                                  # dropped, or expires while waiting: never re-sent
            break
        if st == "dropped":
            ups[c.id] = ("dropped", None, None, None)
            continue
        if leave is not None:
            queued.append(leave)
        ups[c.id] = (st, round(lat), round(low), round(high))
    return clip, ups


def prediction_record(sc, pol, rules="predict.py v1.5"):
    """The prediction as a JSON-ready dict (read by ops/index.html)."""
    clip, ups = predict(sc, pol)
    at = {c.id: c.at_ms for c in sc.commands}; ttl = {c.id: c.ttl_ms for c in sc.commands}
    lats = sorted(lat for st, lat, _, _ in ups.values() if st == "delivered")
    border = [cid for cid, u in ups.items() if u[0] == "borderline"]
    p99 = lats[(99 * len(lats) + 99) // 100 - 1] if lats else None     # nearest rank, as netlab/metrics.py
    return {
        "kind": "netlab-prediction", "rules": rules, "scenario": sc.name,
        "policy": {"bulk_rate_bps": pol.bulk_rate_bps, "bulk_queue_bytes": pol.bulk_queue_bytes,
                   "control_first": pol.control_first, "on_disconnect": pol.on_disconnect},
        "upload_bytes": sc.upload_bytes, "limit_ms": sc.limit_ms,
        "clip_ms": round(clip), "clip_on_time": clip <= sc.limit_ms,
        "updates": {cid: {"status": st, "latency_ms": lat, "range_ms": [lo, hi] if lo is not None else None,
                          "at_ms": at[cid], "ttl_ms": ttl[cid]}
                    for cid, (st, lat, lo, hi) in ups.items()},
        "summary": {"delivered": len(lats), "borderline": len(border),
                    "not_delivered": len(ups) - len(lats) - len(border), "p99_ms": p99},
    }


def check():
    cases = dict(PUBLIC)
    for p in sorted((ROOT / "stress").glob("stress-*.json")):
        sc = load_scenario(p); cases[sc.name] = sc
    for pfile in ("policy.json", "alternative.json"):
        pol = load_policy(ROOT / pfile)
        worst_clip = worst_lat = 0; status_bad = []; n_border = n_ups = 0
        for name, sc in cases.items():
            clip, ups = predict(sc, pol)
            res = with_metrics(simulate(sc, pol))
            real = res["upload_complete_ms"]
            real_ok = real is not None and real <= sc.limit_ms
            if real_ok != (clip <= sc.limit_ms):                     # class error, either direction
                status_bad.append(f"{name}: clip predicted {'on time' if clip <= sc.limit_ms else 'late'}, simulator says {'on time' if real_ok else 'late'}")
            elif real_ok:
                worst_clip = max(worst_clip, abs(clip - real))
            for cid, (st, lat, lo, hi) in ups.items():
                rec = res["commands"][cid]; n_ups += 1
                if st == "borderline":                                   # either outcome is allowed
                    n_border += 1
                    if rec["status"] == "delivered" and not lo <= rec["latency_ms"] <= hi:
                        status_bad.append(f"{name}/{cid}: borderline range {lo}-{hi} ms, simulator {rec['latency_ms']} ms")
                elif st != rec["status"] and not (st in ("expired", "dropped") and rec["status"] in ("expired", "dropped")):
                    status_bad.append(f"{name}/{cid}: predicted {st}, simulator {rec['status']}")
                elif st == "delivered":
                    worst_lat = max(worst_lat, abs(lat - rec["latency_ms"]))
                    if not lo <= rec["latency_ms"] <= hi:
                        status_bad.append(f"{name}/{cid}: range {lo}-{hi} ms, simulator {rec['latency_ms']} ms")
        print(f"{pfile}: {len(cases)} cases | worst clip-time error {worst_clip / 1000:.2f} s | "
              f"worst delay error {worst_lat:.0f} ms | borderline {n_border}/{n_ups} updates | "
              f"sure-call mismatches {len(status_bad)}")
        for line in status_bad:
            print("   ", line)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("case", nargs="?")
    ap.add_argument("--policy", default=str(ROOT / "policy.json"))
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--out", type=Path, help="save the prediction as JSON for the ops page")
    a = ap.parse_args()
    if a.check:
        return check()
    sc, pol = load_scenario(a.case), load_policy(a.policy)
    clip, ups = predict(sc, pol)
    ok = clip <= sc.limit_ms
    print(f"{sc.name}: clip ≈ {clip / 1000:.2f} s of {sc.limit_ms / 1000:g} s -> {'on time' if ok else 'LATE'}")
    for cid, (st, lat, lo, hi) in ups.items():
        print(f"  {cid}: {st}" + (f" in ≈{lat} ms (range {lo}-{hi} ms)" if lat is not None else ""))
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(prediction_record(sc, pol), indent=2) + "\n", encoding="utf-8")
        print(f"saved prediction to {a.out}")


if __name__ == "__main__":
    main()
