# Step 2 findings: sweeps, stress cases, policy choice

Date: 2026-12-09 (decision tables updated 2026-12-10 for the 6,000 B switch, step 24). Simulator: repo as supplied (netlab, unchanged).
Status labels: **verified** = checked by a run, log or trace; **inferred** = reasoned from code, not yet tested.

## Decision

| Setting | Starter | Recommended (`policy.json`) | Alternative (`alternative.json`) |
|---|---|---|---|
| `bulk_rate_bps` | 10,000,000 | 10,000,000 | 100,000,000 |
| `bulk_queue_bytes` | 180,000 | **6,000** (was 8,000 until step 24) | **30,000** |
| `control_first` | true | true | true |
| `on_disconnect` | drop | **hold** | **hold** |

- Recommended = **latency-first**: small video queue, keep updates through outages.
- Alternative = **throughput-first**: deeper queue and higher rate, so a much faster link can be filled.

## Public cases (both policies pass all 5)

| Case | Video done / limit (R, A, S) | Updates delivered (R / A / S) | p50 / p90 / p99 ms — R | A | Starter |
|---|---|---|---|---|---|
| healthy | 80.06 / 120 s (all) | 1/1, 1/1, 1/1 | 70/70/70 | 170/170/170 | 250/250/250 |
| busy | 80.06 / 120 s (all) | 3/3, 3/3, 3/3 | 70/70/70 | 160/170/170 | 760/770/770 |
| outage | 82.12 / 125 s (all) | 3/4, 3/4, 2/4 | 70/410/410 | 160/410/410 | 760/760/760 |
| medium | 160.06 / 200 s (all) | 2/2, 2/2, 2/2 | 70/70/70 | 160/160/160 | 760/760/760 |
| large | 240.15 / 290 s (all) | 120/120 (all) | 70/70/70 | 160/170/170 | 760/770/770 |

- In outage, the one undelivered update for R and A is `camera-status`: it is created at 2.5 s with a 3.0 s deadline, inside the 2.0–4.0 s outage, so **no policy can deliver it** (verified by oracle). The starter also loses `turn-4-replay-tag`.
- Large runs: R misses 0 updates and A misses 0 updates (verified).

## Why each setting (evidence)

- **`bulk_queue_bytes` sets the update delay.** (verified)
  - An update waits behind the video already in the FIFO. Delay ≈ bytes ahead ÷ link rate + 10 ms step + 50 ms one-way.
  - Busy trace with R (6,000 B): `log-debris` queued with 4,000 B ahead → sent one step later → 10 ms + 60 ms = **70 ms** measured. (With 8,000 B it was 5,000 B ahead → 80 ms.)
  - Starter: about 177,000 B ahead → 760–770 ms, only 80–90 ms under the 850 ms deadline.
- **`bulk_queue_bytes` also caps video speed: at most one queue's worth per 10 ms step.** (verified)
  - 6,000 B/step = 4.8 Mb/s. On a 20 Mb/s link (stress-15) the log shows exactly 6,000 B sent in each of 5,000 steps, and only 29.97 MB of 100 MB arrives by 50 s. (8,000 B: 39.96 MB.)
  - At 2 Mb/s, at least 3,000 B is needed to keep the link full; 2,000–2,500 B fails `large` and `medium`.
- **6,000 B chosen: the low edge of the passing window of 6,000–12,000 B.** (verified; step 24, evidence in `analysis/SIX_KB_EVIDENCE.md`)
  - It is the smallest size that passes all 6 must-pass experiments, and it passes the most of 300 seeded random cases at 1–6 Mb/s (284; 8,000 B 281, 7,000 B 280, 4,000 B 224).
  - Cost: on the 5 Mb/s case it reaches only 4.8 Mb/s: 100.05 s vs 96.06 s, 9 % spare of the 110 s limit (8,000 B: 13 %).
  - Gain: 10 ms lower update delay (70 ms vs 80 ms). On the 100 ms-deadline case 6,000 B leaves 30 ms of margin; 8,000 B 20 ms; 12,000 B 10 ms.
  - Below 6,000 B the 5 Mb/s case fails (clip incomplete by 110 s).
- **`on_disconnect: hold`.** (verified)
  - Across 4,998 paired runs (final grid, 21 cases), drop never delivered more than hold and never passed where hold failed.
  - Hold saves updates in all 9 outage cases.
  - Held updates still expire at their deadline, so hold never delivers anything late.
- **`control_first: true` kept.** (verified)
  - Each update arrives about 10 ms sooner, because it does not wait behind this step's new video.
  - With `false` and a queue of 50,000 B or more, updates are blocked in the small shared-queue case (stress-10).
- **`bulk_rate_bps` 10 Mb/s kept for R.** (verified)
  - 10 Mb/s and 100 Mb/s give identical results for R on all 21 cases (re-checked with 6,000 B), because the queue is the tighter cap.
  - Rates below 2 Mb/s fail `stress-06` (tight video) and `stress-14` (outage near the end).
  - A needs 100 Mb/s: at 10 Mb/s even a deep queue fails the 20 Mb/s link (the starter log shows about 12,500 B/step = 10 Mb/s).

## Stress cases (stress/*.json, 16 cases)

- R fails only **stress-15** (20 Mb/s link, 100 MB by 50 s).
- A fails only **stress-08** (100 ms update deadline): its 30,000 B queue adds about 110 ms.
- The starter fails 12 of 16 stress cases.
- No policy in the 476-policy grid passes all 16. That is the trade-off.
- Full table: `analysis/results/compare-recommended-alternative-starter.csv`.

## When to choose which

- **Choose R (recommended)** when the link is about 2 Mb/s as in the brief, or slower, or up to about 5 Mb/s (full link speed up to 4.8 Mb/s), and crew updates are time-critical.
- **Choose A** when the radio may be much faster than 4.8 Mb/s (for example 20 Mb/s), the video deadline is tight, and every update deadline is well above A's delay.
  - A's measured p99 is 170 ms at 2 Mb/s, 290 ms at 1 Mb/s and 530 ms at 0.5 Mb/s, so it still meets 850 ms deadlines on all three (verified: stress-02, stress-16).
- **R stops making sense** when:
  - the link is faster than 4.8 Mb/s and the video limit is tight, or
  - an update deadline is 70 ms or less at 2 Mb/s (R's delay is 70 ms; the lowest possible delay is 60 ms).

## Rejected options (evidence)

- **`drop`**: loses savable updates in every outage stress case (22+ missed across the set) and gains nothing measurable.
- **Pacing below the link (1.8–1.9 Mb/s)**: keeps the queue empty, but slows video by 5–11% and fails stress-06 and stress-14.
- **Pacing at exactly 2 Mb/s**: lowest delay (60 ms) at no video cost on 2 Mb/s, but fails any faster link (stress-01, stress-15).

## Candidates for the memo AI-verification note

- **Changed:** the first AI suggestion was a 4,000 B queue + hold (it passes all 5 public cases with 60 ms delay). The stress-01 run (5 Mb/s link) showed 4,000 B caps video at 3.2 Mb/s and fails, so we moved to 8,000 B. A later buffer study (step 23) showed 6,000 B is the smallest size that still passes stress-01 and gives 10 ms lower delay, so we moved to 6,000 B (step 24).
- **Inferred, then verified:** "queue size caps throughput at one queue per step". Confirmed in the stress-15 log: 6,000 B sent in every one of 5,000 steps on a 20 Mb/s link; 29.97 MB in 50 s = 4.795 Mb/s against 4.8 predicted (8,000 B: 8,000 B per step, 6.39 against 6.4).

## Open items

- Semantic risk of `hold`: a held status (for example "camera recording") may be untrue by the time it arrives. The simulator only checks deadlines. **Action:** state this risk in the memo and propose a test.
- Done (step 3): 10 evidence runs + commands (`evidence/`, all pass), starter baseline, Fig. 1 (`analysis/figures/`), checked against the JSON and terminal output (15/15 points match).
- Done (step 4): race ops page `ops/index.html` (v1.1) + `ops/README.md` (launch) + `ops/run_case.sh` (live-review helper).
  - Tested on 48 stress runs (16 cases × recommended/alternative/starter): the page's ACTION verdict and its "lost" count agree with the sweep oracle in 48/48.
  - With no case file loaded, misses are shown as "not judged", never as GO.
  - Tested from file:// and over a local server, in light/dark mode and at 400 px width, with 0 console errors.
- Done (step 5): decision memo — `memo/MEMO.md` + `memo/MEMO.pdf` (exactly 2 pages, 11 pt; built by `memo/build_pdf.py` v1.3) and a matching Claude doc; `contributions.md` drafted.
- Done (step 6): live-review rehearsal kit (Claude doc); `analysis/predict.py` v1.1 — five hand rules, checked on 21 cases: all outcomes right, clip ±0.01 s, delay ±20 ms (recommended) / ±50 ms (alternative); ops page v1.2 groups many lost updates into one action line; three unseen drill cases (outside the repo).
- Done (step 7, external review of this package by the v2.0 project's assistant), each claim checked by a run:
  - Fixed: "could have been saved" ignored the update's own sending time below 160 kb/s (8 kb/s counterexample confirmed). Fixed in `analysis/sweep.py` v1.1, `ops/index.html` v1.3, `analysis/predict.py` v1.3. No reported number changes: all our cases are ≥ 0.5 Mb/s.
  - Fixed: p99 tile was labelled "slowest"; it now shows p99 and max separately. The cause of a miss is now read from the bytes ahead (video vs a burst of updates). A case file is used only if its update times and outages match the result. `predict.py --check` flags clip class errors in both directions.
  - Policies unchanged, checked on 37 cases (5 public + our 16 + v2.0's 7 + 9):
    - 6 KB fails v2.0's own 8 Mb/s case.
    - 7 KB = 8 KB on all 37, with the same 80 ms p99.
    - 25 KB = 30 KB on all 37; 30 KB has more headroom for the fast-link role.
    - 4 cases fail for every candidate.
- Done (step 8): prediction is now shown, not only spoken.
  - `analysis/predict.py --out` (v1.4) saves the prediction.
  - `ops/run_case.py` predicts, pauses, then runs (Python; `run_case.sh` is now a wrapper).
  - `ops/index.html` v1.4 shows grey PREDICTED cards before the run and a "predicted vs measured" table after it; updates no policy could deliver now suggest asking the crew for a fresh one.
  - `evidence/verify.py`: 15/15 saved runs reproduce exactly. Windows notes in `ops/README.md`. Four new Q&A rows in the rehearsal kit.
- Done (step 9): the new-case procedure tested end to end on 10 test cases + 3 drills (`rehearsal/cases/`), on a clean unzip of step 8.
  - Found: 3 wrong sure calls near a deadline (e.g. 90 ms deadline at 2 Mb/s: real 80 ms, predicted 90 ms = late). Fixed in `analysis/predict.py` v1.5:
    - R6: each update gets a delay range; a deadline inside it is "borderline" (may go either way).
    - R3: near the clip's end only the rest of the clip is ahead; at t = 0 and when the link returns no video is queued yet.
    - R3b: earlier updates still queued (a burst still being sent) are ahead too.
    - R2: update bytes delay the clip only when the link is the video limit, before the clip ends, and only if the update is sent.
    - R4: an outage inside the delay range makes the update borderline when held and not-held differ; held updates that expire before the link returns are not re-sent.
  - Checked: `--check` on 21 cases: 0 sure-call mismatches, clip ±0.02 s, delay ±20 ms (both policies; alternative was ±50 ms). 6,000 random cases per policy (`rehearsal/random_check.py`, seeds 1–3, 9, 11–16): about 2 % of updates borderline; 3 wrong sure calls in total (2 updates, 1 clip on-time call), all on 0.25 Mb/s links with a 20,000 B shared queue and a big burst (updates that expire while waiting for room are not modelled).
  - `ops/run_case.py` v1.1: clean one-line message for a missing or rejected case file (was a traceback); prints each update's predicted delay, range and outcome; "p99 n/a" when none is predicted to arrive; Ctrl+C at the pause stops cleanly.
  - `ops/index.html` v1.5: borderline shown on the prediction card and as an "allowed" row in predicted vs measured; "could not reach the garage" now says why (link down, or a deadline not longer than the fastest trip; it said "link down" when the link was up).
  - Result: all 13 test cases end with "outcomes as predicted" on both cards. The printed `?load=` link was tested through a local server.
  - Rehearsal book (Claude doc) with every command and its real output; `.gitignore` now ignores `review/`, `review-case.json`, `trial.json`.
- Done (step 10): tie-break when verdicts are equal (`ops/index.html` v1.6).
  - Before: lost updates, then p99, then p50 decided. On d01-fast-link (alternative and starter both GO) it picked the starter for a 10 ms lower p99, although its clip headroom was 19.9% vs 33.3%.
  - Now: after verdict and lost updates, the bigger weakest-point headroom wins (spare as % of the limit; clip vs time limit, worst delivered update vs its deadline; under 1 point = tie), then the other headroom, then p50 and p99. The headline says what decided.
  - Checked on 32 cases × 3 policies (5 public, 11 rehearsal, 16 stress): the pick changes only on d01-fast-link (starter → alternative). All 11 rehearsal cases still end "outcomes as predicted" with 0 page errors.
- Done (step 11): the recommendation box (`ops/index.html` v1.7) is outlined in the preferred run's verdict colour, has a "Decided by" line and a headroom chart (clip and worst-update headroom per run on one 0–100 % scale, CHECK limits dashed, "decided here" tag). Bar colour `--series` checked with the dataviz palette validator on both surfaces (light #ffffff, dark #191919): all checks pass. Rendered in light, dark and 420 px width with 0 page errors.
- Done (step 12): `ops/index.html` v1.8: the preferred policy's name is the highlighted part of the box title; the "PREFERRED" badge is gone (the verdict stays as a small badge). Details row "Public check" (was "Course public check"); `ops/run_case.py` v1.2 says "their case".
- Done (step 13): `ops/index.html` v1.9: the "could not reach the garage under any policy" lines are folded by default under one line per card ("1 update could not be sent by any policy (not counted)"); click to open.
- Done (step 14): `ops/index.html` v1.10 opens in the Light theme (was Auto, which turned dark on computers set to dark mode). Dark and Auto stay in the Theme menu.
- Done (step 15): `ops/index.html` v1.11: the recommendation box has one combined chart (rows = runs; columns = clip headroom, worst-update headroom, delay p50, delay p99; the deciding column shaded and tagged). Checked on outage (p50 decides), busy (worst-update headroom decides), d01 (clip headroom decides), light/dark, 420 px (scrolls sideways), 0 page errors.
- Done (step 16): `ops/index.html` v1.12 counts updates out of all updates, matching the simulator (outage: "3/4 updates on time (1 could not be sent by any policy)", tile 3/4), not 3/3 "sendable".
- Done (step 17): `ops/run_stress.py` v1.0 runs the 16 stress cases with the three policies into `runs/` (48 runs, about 4 s). Through the server, "Load saved runs" shows all 21 cases with 3 runs each; stress-08: only Recommended GO; stress-15: only Alternative GO (as in the step 3 sweep).
- Done (step 18): `ops/index.html` v1.13: "Case settings" panel for the selected case (what it tests; link speed, one-way delay, shared queue, clip and limit, clip time at full link speed, outages, updates), replacing the "Case files loaded" note. Checked on the 5 public cases, 16 stress cases (served), a 0.25 Mb/s case file and a result without a case file; 0 page errors.
- Done (step 19): `ops/index.html` v1.14: title "Race Link Ops — Policy Checker" with a subtitle that says what the page decides.
- Done (step 20): `analysis/hand_rules.py` v1.0 prints the step 3.3 head prediction line by line (R1–R6 with every number) for both policies, then the full predict.py result. Checked on 32 cases × 2 policies (5 public, 16 stress, 11 rehearsal): 0 wrong sure calls, 0 clip on-time/late errors, 106 of 2,672 updates borderline. Added the "link drops before it arrives" case to R4 after d08 brake-temp showed it.
- Done (step 21): buffer-size study `analysis/buffer_study.py` v1.0 (2 KB to 64 KB) and the decision note `analysis/BUFFER_DILEMMA.md` (4 KB vs 8 KB). Found: 2 KB and 2.5 KB fail public medium and large (only whole 1,000 B chunks fit, so 1.6 Mb/s); 3-4 KB give the 60 ms minimum delay; 4 KB = 8 KB clip time on all 24 cases at 2 Mb/s. Decision on 4 KB vs 8 KB still open.
- Done (step 23): `analysis/six_kb_evidence.py` v1.0 + `analysis/SIX_KB_EVIDENCE.md`: 6 KB is the smallest buffer passing all 6 must-pass experiments, and passes the most of 300 seeded random cases (284; 8 KB 281, 7 KB 280, 4 KB 224); 6 KB + 30 KB covers 299/300. Policy not switched yet.
- Done (step 24): **switched the recommended policy to `bulk_queue_bytes` 6,000** (was 8,000). Evidence regenerated (`evidence/run_evidence.sh`: 0 failing; `evidence/verify.py`: 15/15 reproduce, unit tests OK). Public: all 5 PASS, same clip times, p50/p99 70 ms (outage p90/p99 410 ms, the held tag), peak queue 6,200 B (large 6,400 B). Stress: R fails only stress-15 (15/16), as before. `predict.py --check`: 0 sure-call mismatches. Updated: `ops/index.html` v1.15 (4.8 Mb/s cap in Case settings), `analysis/hand_rules.py` v1.1, memo, figure, `contributions.md`, `BUFFER_DILEMMA.md`, `SIX_KB_EVIDENCE.md`.
- Open: (1) confirm the team list in `contributions.md` (Shamik's part or "worked alone"), and the memo byline; (2) confirm the memo format the course announcement asks for; (3) GitHub fork, `my-policy` branch, draft PR, public CI check; (4) live-review rehearsal (rehearsal book).

## Reproduce

```
python3 stress/make_stress.py                              # writes stress/*.json (v1.1, 16 cases)
python3 analysis/sweep.py --out runs/sweep-full-v2         # 476 policies x 21 cases, about 3 min
python3 -m netlab --all                                    # recommended, public cases
python3 -m netlab --all --policy alternative.json          # alternative
python3 -m unittest discover -s tests                      # CI suite
```
