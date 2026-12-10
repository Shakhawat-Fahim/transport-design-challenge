# The video buffer dilemma: 4 KB or 8 KB?

Version v1.2 (2026-12-10). v1.2: status changed to decided (6 KB, step 24); the body below is kept as written when the choice was still open, so its "repo recommends 8 KB" wording is history. v1.1: separates "full clip speed" (the cap) from "clip still on time" (the 30 % spare test), and adds the 6 KB option (section 6b), after an outside review. Status: **decided: 6 KB** (2026-12-10). `policy.json` is now `bulk_queue_bytes` 6000, `bulk_rate_bps` 10 Mb/s (was 8000). The alternative stays 30 KB (`alternative.json`). Evidence for 6 KB: `analysis/SIX_KB_EVIDENCE.md`.

All numbers below come from the unchanged simulator, run by `analysis/buffer_study.py` v1.0 (about 30 s). Re-run it to check any number: `python3 analysis/buffer_study.py`.

---

## 1. The question in one paragraph

The video queue size (`bulk_queue_bytes`, "the buffer") is the one setting that decides our policy. A **smaller** buffer means crew updates wait behind less video, so they arrive sooner. A **bigger** buffer lets the video use a faster link. On the course's 2 Mb/s link, both 4 KB and 8 KB deliver the clip at exactly the same time; 4 KB makes updates 20 ms faster (60 ms vs 80 ms). 8 KB sends video at full link speed up to 6.4 Mb/s (its cap) and still gets the clip there on time, with 30 % spare time, on links up to about 8 Mb/s; 4 KB: full speed up to 3.2 Mb/s, on time up to about 4 Mb/s. So the choice depends on one assumption: **will a review or hidden case use a faster link than 2 Mb/s?**

## 2. How the buffer works (checked in `netlab/model.py` and the run log)

- The clip is cut into **1,000 B video chunks** (`CHUNK_BYTES = 1_000`, fixed by the simulator). Crew updates are **200 B** packets.
- Every 10 ms step: updates join the queue first (`control_first: true`), then video chunks, then the link sends.
- The 2 Mb/s link sends **2,500 B per 10 ms step** (2,000,000 b/s × 0.01 s ÷ 8).
- A chunk joins only if all three limits allow it:
  - admission rate `bulk_rate_bps` (10 Mb/s = 12,500 B per step);
  - video buffer `bulk_queue_bytes`;
  - shared queue `router_queue_bytes` (262,144 B in the public cases).
- **Video speed cap = whole chunks in the buffer × 1,000 B per 10 ms = whole chunks × 0.8 Mb/s.** The buffer holds whole chunks only, so 2.5 KB acts like 2 KB and 3.5 KB like 3 KB (Tables 1 and 3 show identical rows).
- **Update delay ≈ one-way delay + 10 ms + (video ahead × 8 ÷ link speed).** With 8 KB at 2 Mb/s, about 5,000 B is ahead → 80 ms. The lowest possible delay is 10 ms + 50 ms = **60 ms**.
- Log rows (healthy, first steps). Ours: queue `0 → 8,000 → 6,000 B`, then it stays between 5,000 and 8,000 B. Starter (180 KB buffer): `0 → 12,000 → 10,000 B`, then it grows about 10,000 B per step until full, which is why its updates wait about 760 ms.
- At 10 Mb/s the admission rate never limits our policy: the buffer always binds first.
- **Two different numbers, do not mix them up:**
  - **Video cap** = the fastest the buffer can send (4 KB: 3.2 Mb/s, 6 KB: 4.8, 8 KB: 6.4). On a faster link the extra speed is wasted.
  - **Fastest link with clip on time** = the fastest link where the clip still meets a limit with 30 % spare time (4 KB: 4 Mb/s, 6 KB: 6, 8 KB: 8). This is higher than the cap only because the spare time hides the slower sending. An 8 KB buffer does **not** fill an 8 Mb/s link.

## 3. What the README says

- The video and updates "share a 2 Mb/s wireless link".
- "The garage must receive every byte of the clip within the case's upload time limit." (must)
- "keep crew updates timely"; "An update that arrives exactly at its deadline is stale." (deadline-based, not "as fast as possible")
- "You'll get a separate case during the live review. Other grading checks will stay private." (unknown cases)
- Memo: "State your goals" and "explain when you'd choose each one" (the choice is ours to defend).

## 4. Evidence

### Table 1 - the five public cases at 2 Mb/s

| Video queue | Video cap | Public checks | healthy clip | large clip (limit 290 s) | large p50 / p90 / p99 | busy p99 |
|---|---|---|---|---|---|---|
| 2 KB | 1.6 Mb/s | FAIL: medium, large | 100.05 s | INCOMPLETE | 60 / 60 / 60 ms | 60 ms |
| 2.5 KB | 2 Mb/s | FAIL: medium, large | 100.05 s | INCOMPLETE | 60 / 60 / 60 ms | 60 ms |
| 3 KB | 2.4 Mb/s | all 5 PASS | 80.06 s | 240.18 s | 60 / 60 / 60 ms | 60 ms |
| 3.5 KB | 2.8 Mb/s | all 5 PASS | 80.06 s | 240.18 s | 60 / 60 / 60 ms | 60 ms |
| 4 KB | 3.2 Mb/s | all 5 PASS | 80.06 s | 240.15 s | 60 / 60 / 60 ms | 60 ms |
| 5 KB | 4 Mb/s | all 5 PASS | 80.06 s | 240.15 s | 60 / 70 / 70 ms | 70 ms |
| 6 KB | 4.8 Mb/s | all 5 PASS | 80.06 s | 240.15 s | 70 / 70 / 70 ms | 70 ms |
| 8 KB | 6.4 Mb/s | all 5 PASS | 80.06 s | 240.15 s | 80 / 80 / 80 ms | 80 ms |
| 12 KB | 9.6 Mb/s | all 5 PASS | 80.06 s | 240.15 s | 90 / 90 / 100 ms | 90 ms |
| 16 KB | 12.8 Mb/s | all 5 PASS | 80.06 s | 240.15 s | 110 / 110 / 110 ms | 110 ms |
| 24 KB | 19.2 Mb/s | all 5 PASS | 80.06 s | 240.15 s | 140 / 140 / 140 ms | 140 ms |
| 30 KB | 24 Mb/s | all 5 PASS | 80.06 s | 240.15 s | 160 / 170 / 170 ms | 170 ms |
| 40 KB | 32 Mb/s | all 5 PASS | 80.06 s | 240.15 s | 200 / 210 / 210 ms | 210 ms |
| 64 KB | 51.2 Mb/s | all 5 PASS | 80.06 s | 240.15 s | 300 / 300 / 300 ms | 300 ms |

### Table 2 - compared with 8 KB on all 24 cases with a 2 Mb/s link (public, stress and rehearsal)

| Video queue | Clip time vs 8 KB (worst case) | Update p99 vs 8 KB | Delivered updates vs 8 KB |
|---|---|---|---|
| 2 KB | +24.99 s | -20 to +0 ms | rc-burst +25 |
| 2.5 KB | +24.99 s | -20 to +0 ms | rc-burst +25 |
| 3 KB | +0.03 s | -20 to +0 ms | rc-burst +25 |
| 3.5 KB | +0.03 s | -20 to +0 ms | rc-burst +25 |
| 4 KB | +0.00 s | -20 to +0 ms | rc-burst +20 |
| 5 KB | +0.00 s | -20 to +0 ms | rc-burst +15 |
| 6 KB | +0.00 s | -10 to +0 ms | rc-burst +10 |
| 8 KB | +0.00 s | +0 to +0 ms | same |
| 12 KB | +0.00 s | -80 to +20 ms | rc-burst -20, rc-thin-margin -2 |
| 16 KB | +0.00 s | -80 to +30 ms | stress-08-tight-deadline -5, rc-burst -40, rc-thin-margin -2 |
| 24 KB | +0.00 s | -80 to +60 ms | stress-08-tight-deadline -5, rc-burst -80, rc-thin-margin -2 |
| 30 KB | +0.00 s | -80 to +90 ms | stress-08-tight-deadline -5, rc-burst -110, rc-thin-margin -2 |
| 40 KB | +0.00 s | -80 to +130 ms | stress-08-tight-deadline -5, rc-burst -160, rc-thin-margin -2 |
| 64 KB | +0.00 s | -80 to +220 ms | stress-08-tight-deadline -5, rc-burst -280, rc-thin-margin -2 |

### Table 3 - limits: tight deadlines, bursts, faster links, stress cases

Tests behind the columns:
- **Tightest deadline:** 2 Mb/s, 20 MB clip, 6 updates with the same deadline; the smallest deadline where all 6 arrive.
- **Largest burst:** 2 Mb/s, N updates created in the same 10 ms step, each with an 850 ms deadline; the largest N where all arrive.
- **Fastest link:** a 30 MB clip with a time limit 30 % above the full-link time; the fastest link where the clip is still on time.
- **Stress cases that fail:** the clip is late, or fewer updates arrive than with the best size for that case.

| Video queue | Video cap | Tightest deadline that works (2 Mb/s) | Largest burst on time (850 ms, 2 Mb/s) | Fastest link with clip on time (30 % spare) | Stress cases that fail |
|---|---|---|---|---|---|
| 2 KB | 1.6 Mb/s | 70 ms | 987 | 2 Mb/s | 01-fast-link, 04-flapping, 06-tight-video, 14-outage-near-end, 15-very-fast-link |
| 2.5 KB | 2 Mb/s | 70 ms | 987 | 2 Mb/s | 01-fast-link, 04-flapping, 06-tight-video, 14-outage-near-end, 15-very-fast-link |
| 3 KB | 2.4 Mb/s | 70 ms | 987 | 3 Mb/s | 01-fast-link, 15-very-fast-link |
| 3.5 KB | 2.8 Mb/s | 70 ms | 987 | 3 Mb/s | 01-fast-link, 15-very-fast-link |
| 4 KB | 3.2 Mb/s | 70 ms | 982 | 4 Mb/s | 01-fast-link, 15-very-fast-link |
| 5 KB | 4 Mb/s | 80 ms | 977 | 5 Mb/s | 01-fast-link, 15-very-fast-link |
| 6 KB | 4.8 Mb/s | 80 ms | 972 | 6 Mb/s | 15-very-fast-link |
| 8 KB | 6.4 Mb/s | 90 ms | 962 | 8 Mb/s | 15-very-fast-link |
| 12 KB | 9.6 Mb/s | 100 ms | 942 | 12 Mb/s | 15-very-fast-link |
| 16 KB | 12.8 Mb/s | 120 ms | 922 | 16 Mb/s | 08-tight-deadline, 15-very-fast-link |
| 24 KB | 19.2 Mb/s | 150 ms | 882 | 24 Mb/s | 08-tight-deadline |
| 30 KB | 24 Mb/s | 180 ms | 852 | 30 Mb/s | 08-tight-deadline |
| 40 KB | 32 Mb/s | 220 ms | 802 | 40 Mb/s | 08-tight-deadline |
| 64 KB | 51.2 Mb/s | 310 ms | 682 | 64 Mb/s | 08-tight-deadline, 16-very-slow-link |

### Table 4 - rehearsal cases whose link is not 2 Mb/s

| Case | Link | 3 KB | 4 KB | 5 KB | 6 KB | 8 KB | 12 KB | 30 KB |
|---|---|---|---|---|---|---|---|---|
| rc-fast-link | 12 Mb/s | LATE, 2/2 | LATE, 2/2 | LATE, 2/2 | LATE, 2/2 | LATE, 2/2 | on time, 2/2 | on time, 2/2 |
| rc-slow-link | 0.25 Mb/s | on time, 3/3 | on time, 3/3 | on time, 3/3 | on time, 3/3 | on time, 1/3 | on time, 0/3 | on time, 0/3 |
| drill-2-slow-radio | 1 Mb/s | on time, 13/13 | on time, 13/13 | on time, 13/13 | on time, 13/13 | on time, 13/13 | on time, 13/13 | on time, 1/13 |
| drill-3-fast-radio | 8 Mb/s | LATE, 3/3 | LATE, 3/3 | LATE, 3/3 | LATE, 3/3 | on time, 3/3 | on time, 3/3 | on time, 3/3 |

### Table 5 - limiting video with the admission rate instead of the buffer (large case, 2 Mb/s link)

| Admission rate | Video queue | large p50 / p99 | large clip (limit 290 s) |
|---|---|---|---|
| 10 Mb/s | 4 KB | 60 / 60 ms | 240.15 s |
| 3.2 Mb/s | 4 KB | 60 / 60 ms | 240.15 s |
| 10 Mb/s | 8 KB | 80 / 80 ms | 240.15 s |
| 1.9 Mb/s | 180 KB | 60 / 60 ms | 252.69 s |
| 2 Mb/s | 180 KB | 100 / 150 ms | 240.15 s |
| 2.2 Mb/s | 180 KB | 760 / 770 ms | 240.15 s |
| 10 Mb/s | 180 KB | 760 / 770 ms | 240.15 s |

## 5. Reading the evidence, size by size

| Size | What happens | Verdict |
|---|---|---|
| **2 KB, 2.5 KB** | Only 2 whole chunks fit → 1.6 Mb/s, slower than the 2 Mb/s link. The link sits partly idle; healthy takes 100.05 s instead of 80.06 s; **medium and large fail the public checks** (clip incomplete). Updates are fast (60 ms), but the clip, the main job, fails. | Too small |
| **3 KB, 3.5 KB** | 3 chunks → 2.4 Mb/s, just above the link. All 5 public cases pass; delay 60 ms; large clip 0.03 s slower than 8 KB. Only 20 % speed margin: full clip speed only up to 2.4 Mb/s (clip on time with 30 % spare up to about 3 Mb/s). | Works, almost no margin |
| **4 KB** | 3.2 Mb/s, 60 % above the link. Same clip time as 8 KB on all 24 cases at 2 Mb/s, **60 ms delay (the minimum)**, works for deadlines down to 70 ms, 982 updates in one burst. Clip on time up to about 4 Mb/s. | Best for the stated 2 Mb/s link |
| **5 KB, 6 KB** | 4.0 / 4.8 Mb/s. Delay 60-70 ms. 6 KB passes stress-01 (5 Mb/s) with 9 % clip spare. Fails the 8 Mb/s drill. | Middle ground |
| **8 KB (now)** | 6.4 Mb/s. Delay 80 ms; deadlines down to 90 ms; 962 in a burst. Clip on time up to about 8 Mb/s; only 8 KB and larger pass the 8 Mb/s drill. Fails rc-slow-link (0.25 Mb/s, 300 ms deadline): 1/3 vs 3/3 for 3-6 KB. | Best general coverage |
| **12-30 KB** | 9.6-24 Mb/s. Delay 90-170 ms; from 16 KB the tight-deadline stress case fails. 30 KB is our alternative: covers links up to about 24-30 Mb/s. | Fast-link policies |
| **40-64 KB** | Delay 200-300 ms; deadlines need 220-310 ms; 64 KB also fails the very slow link. Only useful above about 30 Mb/s. | Too big |

The pattern: every extra 1 KB of buffer costs about 4-5 ms of update delay at 2 Mb/s (1,000 B × 8 ÷ 2 Mb/s = 4 ms, rounded up to 10 ms steps: 60 ms at 4 KB, 80 ms at 8 KB) and about 5 updates of burst room (1,000 B ÷ 200 B), and buys 0.8 Mb/s of video speed.

## 6. The dilemma

| | Option A: keep 8 KB | Option B: switch to 4 KB |
|---|---|---|
| Assumption | The review or hidden cases may use a faster link | The link stays 2 Mb/s, as the README states |
| Update delay at 2 Mb/s | 80 ms | **60 ms (minimum)** |
| Clip at 2 Mb/s | same | same (0.00 s difference on 24 cases) |
| Tightest deadline that works | 90 ms | **70 ms** |
| Burst on time (850 ms) | 962 | **982** |
| Clip on time up to | **about 8 Mb/s** | about 4 Mb/s |
| Stress cases that fail | 1 (very-fast-link) | 2 (fast-link, very-fast-link) |
| Rule for the two policies | 8 KB up to about 6 Mb/s, 30 KB above | 4 KB up to about 3 Mb/s, 30 KB above |
| Rework before the demo | none | evidence, memo + PDF + figure, predictions, rehearsal book, playbook |

What the 20 ms means:
- It does **not** change the video: the clip finishes at the same time.
- It does **not** change what a replay tag points to ("00:14, front tires locked" is a time in the clip).
- It is 2.4 % of an 850 ms deadline, 4 % of the 500 ms camera status deadline, 1.3 % of the 1,500 ms tag deadline.
- It only matters for cases stricter than the public ones: deadlines under 90 ms, or bursts of more than about 960 updates.

Risks:
- **Option A:** a hidden case with a tight deadline (below about 90 ms) or a huge burst at 2 Mb/s.
- **Option B:** a hidden case with a faster link (above about 4 Mb/s) and a tight time limit; the alternative then has to be used.

## 6b. The 6 KB option (from an outside review, checked)

An outside review proposed **6 KB + 30 KB**. Its numbers match the tables above. Extra check with the real recommended settings (rate 10 Mb/s):

| Buffer | stress-01 (5 Mb/s, 60 MB by 110 s) | stress-08 (100 ms deadline) | Large p50 / p99 at 2 Mb/s | Tightest deadline | 0.25 Mb/s case | 8 Mb/s drill |
|---|---|---|---|---|---|---|
| 4 KB | clip incomplete | 5/5, worst 60 ms | 60 / 60 ms | 70 ms | 3/3 | late |
| 5 KB | clip incomplete | 5/5, worst 70 ms | 60 / 70 ms | 80 ms | 3/3 | late |
| **6 KB** | **100.05 s (9.0 % spare)** | 5/5, worst 70 ms | 70 / 70 ms | 80 ms | 3/3 | late |
| 8 KB | 96.06 s (12.7 % spare) | 5/5, worst 80 ms | 80 / 80 ms | 90 ms | 1/3 | on time |

- **The rule that picks 6 KB:** "the smallest buffer that passes every stress case except the 20 Mb/s one (which is the alternative's job)". 5 KB fails stress-01; 6 KB is the first size that passes it.
- **What 6 KB gains over 4 KB:** passes the 5 Mb/s stress case; cap 4.8 Mb/s instead of 3.2 Mb/s (50 % more); costs 10 ms (70 ms instead of 60 ms) and 10 ms on the tightest deadline (80 ms instead of 70 ms).
- **What 6 KB gains over 8 KB:** 10 ms lower delay; works for deadlines down to 80 ms (8 KB: 90 ms); delivers 3/3 instead of 1/3 on the 0.25 Mb/s case; 10 more updates in a burst (972 vs 962). Same stress pass count (15/16).
- **What 6 KB gives up:** it fails the 8 Mb/s drill (8 KB passes), and it passes stress-01 with only 9 % spare (8 KB: 12.7 %).
- Both the 5 Mb/s stress case and the 0.25 Mb/s case are our own test cases, not course cases.

## 7. Why not use the admission rate instead (Table 5)

- A rate of 3.2 Mb/s on a 4 KB buffer changes nothing: the buffer already limits video to 4,000 B per step.
- With a big buffer, the rate must match the link exactly: 10 % below (1.9 Mb/s) gives 60 ms but a 5 % slower clip (252.69 s); equal (2.0 Mb/s) gives 100-150 ms; 10 % above (2.2 Mb/s) gives 760-770 ms, as bad as the starter.
- The buffer adjusts itself to any link up to its cap; the rate needs the exact link speed in advance. So we limit video with the buffer.

## 8. Recommendation

- If there is time to redo the evidence and re-rehearse: **switch to 4 KB** (Option B). It is the best size for the link the README describes; the 30 KB alternative covers faster links; the rule "smallest buffer whose cap is above the link speed" is simple to defend.
- If the demo is too close: **keep 8 KB** (Option A) and use this file as the prepared answer: "If the link is guaranteed to stay at 2 Mb/s, 4 KB lowers delay from 80 to 60 ms, the minimum. Each review case can set its own link speed, so I kept 8 KB, which sends at full link speed up to 6.4 Mb/s and keeps the clip on time up to about 8 Mb/s with 30 % spare. The extra 20 ms is about 2 % of an 850 ms deadline."
- **Balanced choice (outside review): 6 KB.** If you want the lowest delay that still passes the same stress cases as 8 KB, 6 KB is the answer (section 6b).
- Never below 3 KB: 2 KB and 2.5 KB fail two public cases.

## 9. Claims and their status

| Claim | Status | Evidence |
|---|---|---|
| 4 KB and 8 KB give the same clip time on every 2 Mb/s case | verified | Table 2, 24 cases, 0.00 s |
| 4 KB gives the lowest possible update delay (60 ms) at 2 Mb/s | verified | Table 1 (3-4 KB: 60 ms); 10 ms step + 50 ms one-way |
| 2 KB and 2.5 KB fail the public medium and large cases | verified | Table 1 |
| The buffer holds whole 1,000 B chunks only (2.5 KB = 2 KB) | verified | identical rows in Tables 1-3; `CHUNK_BYTES` in `netlab/model.py` |
| 4 KB keeps the clip on time up to about 4 Mb/s, 8 KB up to about 8 Mb/s | verified (30 % spare test) | Table 3 |
| 8 KB sends at full speed up to about 8 Mb/s | **retracted** | wrong in v1.0: full speed only up to the 6.4 Mb/s cap; "8 Mb/s" is the 30 % spare test |
| 6 KB passes stress-01 (5 Mb/s) and stress-08 (100 ms) | verified | section 6b: 100.05 s of 110 s; 5/5, worst 70 ms |
| Burst room: 982 (4 KB) vs 962 (8 KB) | verified; **corrected** | Table 3. Earlier chat answers said 980 / 960, from a coarser search (steps of 5) |
| The admission rate never limits our policy | verified | Table 5 rows 1-3; log rows in section 2 |
| The live-review or hidden cases may change the link speed | unverified | README: "Other grading checks will stay private" |
| The link in all cases is 2 Mb/s | external (README text), not guaranteed | README: "share a 2 Mb/s wireless link" |

## 10. Reproduce

```
python3 analysis/buffer_study.py          # all tables in this file (PowerShell: python ...)
python3 analysis/hand_rules.py CASE.json  # the delay and clip rules worked out for one case
python3 ops/run_stress.py                 # the 16 stress cases on the ops page
```
