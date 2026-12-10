# Phase 6 Decision Memo — Sender policy for the Turn 4 replay upload

Fahim · 10 December 2026

## Recommendation

Change two sender settings: `bulk_queue_bytes` from 180,000 to **6,000 B**, and `on_disconnect` from drop to **hold**. Keep `bulk_rate_bps` (10 Mb/s) and `control_first` (true).

On all five public cases the clip arrives exactly when it did with the starter. In the 850 ms cases, update delay p99 falls from 760–770 ms to 70 ms, and in the outage case the Turn 4 replay tag is delivered instead of dropped.

![Fig. 1](../analysis/figures/fig1-queue-tradeoff.png)

*Fig. 1.* **(a)** Update delay (p50–p99 line, p99 marker, black tick = deadline) and updates delivered, public cases, starter as reference. **(b)** Measured `bulk_queue_bytes` trade-off: delay p99 on `large` at 2 Mb/s vs the fastest link the video can fill. No size is both under 100 ms and above 20 Mb/s, so we keep two policies.

## What the starter did

- **Busy.** `log-debris` waited behind 177,200 B of video and arrived in 760 ms (deadline 850 ms). Video enters at 10 Mb/s, five times the 2 Mb/s link, so the 180,000 B queue stays full and every update waits about 0.7 s.
- **Outage (link down 2.0–4.0 s).** `camera-status` (2.5 s, deadline 3.0 s) lives inside the outage; no policy can deliver it. The Turn 4 replay tag (3.65 s, deadline 5.15 s) is dropped at once, though the link returns at 4.0 s. The crew would want it held: it tells the engineer where to look, and its deadline outlasts the outage.

## Goals and method

Goals: (1) the full clip by the upload limit; (2) no savable update lost, meaning one the link could carry before its deadline; (3) p99 delay at most half the deadline; (4) no slower clip on the 2 Mb/s link. Method: 476 policies × 21 cases (5 public, 16 stress cases we wrote), 9,996 runs; runs and commands are in `evidence/`.

**Race ops page.** `ops/index.html` reads saved `--out` results and shows, per run, GO / CHECK / ACTION with the next action, clip spare time, updates on time and the slowest update against its deadline. It judges `--scenario-file` runs from the case file and matched our sweep on all 48 stress runs (launch: `ops/README.md`).

## The two policies on the public cases

| Case | Clip done / limit | Delivered (Rec · Alt) | Delay p50/p90/p99, Rec (ms) | Delay p50/p90/p99, Alt (ms) |
| --- | --- | --- | --- | --- |
| healthy | 80.06 / 120 s | 1/1 · 1/1 | 70 / 70 / 70 | 170 / 170 / 170 |
| busy | 80.06 / 120 s | 3/3 · 3/3 | 70 / 70 / 70 | 160 / 170 / 170 |
| outage | 82.12 / 125 s | 3/4 · 3/4 | 70 / 410 / 410 | 160 / 410 / 410 |
| medium | 160.06 / 200 s | 2/2 · 2/2 | 70 / 70 / 70 | 160 / 160 / 160 |
| large | 240.15 / 290 s | 120/120 · 120/120 | 70 / 70 / 70 | 160 / 170 / 170 |

**Large runs:** p50/p90/p99 70/70/70 ms (recommended) and 160/170/170 ms (alternative); 0 missing updates in both. In outage, both miss only `camera-status`; their 410 ms p90/p99 is the held tag.

## When to choose each policy

- **Recommended (6,000 B, hold):** links from 0.5 to about 5 Mb/s (the brief's is 2 Mb/s) and tight deadlines. It passed 15 of 16 stress cases, failing only a 20 Mb/s link with a 50 s limit. 6,000 B is the smallest queue that passes our 5 Mb/s case and passed the most of 300 random cases (284).
- **Alternative (`alternative.json`: 30,000 B, 100 Mb/s rate, hold):** a radio far faster than 4.8 Mb/s, a tight clip limit, deadlines of a few hundred ms. It passed 15 of 16, failing only the 100 ms deadline (p99 170 ms).
- **Ours stops making sense** when the link is faster than 4.8 Mb/s and the clip limit is tight, or a deadline is 70 ms or less (ours: 70 ms; any policy's floor: 60 ms). A faster-link case would move us to the alternative; held updates found stale on arrival would make us reconsider `hold`.
- **Rejected:** `drop` never delivered more than `hold` in 4,998 paired runs. Pacing video below 2 Mb/s slowed the clip 5–11% and failed two tight-limit cases.

## Risk: the small queue caps video speed

The 6,000 B queue caps video at 4.8 Mb/s (6,000 B per 10 ms step): on a 20 Mb/s link with a 50 s limit only 29.97 of 100 MB arrived, and our 5 Mb/s case keeps just 9 % spare. Public cases are unaffected; on a faster review case the ops page flags ACTION and `alternative.json` delivers that clip in 40.06 s.

## Two tests

| Test (case in `stress/`) | Pass criteria | Recommended now |
| --- | --- | --- |
| Long outage (`stress-03`): link down 10–25 s; tag created at 12 s, 20 s deadline | Tag delivered ≤ 200 ms after the link returns; clip by the 125 s limit | PASS: 60 ms; clip 95.12 s |
| Burst (`stress-05`): 40 updates in one step, then 40 more 10 ms apart; 850 ms deadlines | 80/80 delivered; p99 ≤ 425 ms; clip by the 120 s limit | PASS: 80/80, p99 100 ms; clip 80.12 s |

## AI verification note

We used Claude to read the simulator and build the sweep, stress cases, figure and ops page, and checked its claims against logs, hand calculations and fresh runs.

- **Changed:** its first pick, a 4,000 B queue with hold, passed all five public cases but failed our 5 Mb/s stress case, because it caps video at 3.2 Mb/s. We moved to 8,000 B, then to 6,000 B, the smallest size that passes it.
- **Verified:** its rule that video is capped at queue × 800 b/s (20 Mb/s log: 6,000 B per step, 4.80 Mb/s).
