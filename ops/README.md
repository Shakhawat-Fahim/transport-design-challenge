# Race Link Ops — Policy Checker (the ops page)

One HTML file (`ops/index.html`). It needs no build step, no install and no internet. It reads saved simulator results (`python3 -m netlab ... --out FILE.json`) and answers one question for the crew:

**Can the garage engineer start on the clip, and does anyone need to act?**

**Windows:** use `py -3` (or `python`) where these notes say `python3`. Inside WSL, `python3` works as written.

## Launch

**Option A — local server (recommended).** This also enables the *Load saved runs* button.

```
python3 -m http.server 8000          # run from the repo root
```

Open <http://localhost:8000/ops/> and click **Load saved runs**. The page reads every `.json` in `evidence/`, `evidence/baseline/`, `runs/`, `review/` and `stress/`. Case files from `stress/` and `review/` give the page each update's deadline.

**Option B — no server.** Open `ops/index.html` in a browser. Then drop JSON files onto the page, or use **Open result files…**.

**Direct links** (with Option A running):

- Outage, three policies:
  <http://localhost:8000/ops/?load=../evidence/outage-policy.json,../evidence/outage-alternative.json,../evidence/baseline/outage-starter.json>
- Busy, three policies:
  <http://localhost:8000/ops/?load=../evidence/busy-policy.json,../evidence/busy-alternative.json,../evidence/baseline/busy-starter.json>
- Add `&theme=dark` for dark mode.

## Live review: predict, then run

```
python3 ops/run_case.py path/to/review-case.json      # Windows: py -3 ops\run_case.py review-case.json
```

What the script does, in order:

1. **Predict.** It prints the rule-based prediction for both policies: clip time, updates delivered, p99, and each update with its predicted delay, range and outcome. An update whose deadline is inside its range is **borderline** (may go either way); the page does not count it as a miss. A missing or invalid case file gives a one-line message and nothing is run. It also saves the predictions to `review/<case>-policy-prediction.json` and `-alternative-prediction.json`.
2. **Pause.** It waits for Enter. Say your prediction out loud now. To show it on screen, open the ops page with the case file and the two prediction files: each policy gets a grey **PREDICTED** card.
3. **Run.** It runs the unchanged simulator for both policies (`review/<case>-policy.json`, `-alternative.json`).
4. **Compare.** It prints a link that loads the case, both predictions and both results. Each result card then shows **Prediction made before the run vs measured**: clip time, updates delivered, p99, and any update whose outcome differed.

To check your head math line by line (the simple rules, every number shown): `python3 analysis/hand_rules.py case.json`.

The prediction alone, without the script: `python3 analysis/predict.py case.json --out review/case-policy-prediction.json`. `bash ops/run_case.sh` still works; it calls the Python script.

`netlab --scenario-file` prints no PASS/FAIL, so the page makes the judgement itself, using the deadlines and outages in the case file. If you load a result without its case file, the page still shows the clip and delay numbers. It marks any missed update as "not judged" until you load the case file.

## What the page shows (per run)

1. **Verdict**:
   - **GO**: full clip on time, and every update that could be delivered was delivered.
   - **CHECK**: everything arrived, but there is little time to spare (an update had less than 15% of its deadline left, or the clip had less than 5% of the limit left).
   - **ACTION**: the clip is incomplete, or an update was lost that could have been saved.
2. **Next actions** in plain words, for example: "Resend “Turn 4 replay tag” by hand now… Policy fix: on_disconnect = hold."
3. **Three measures**:
   - clip arrival time and the time to spare
   - updates on time / updates that could be sent
   - update delay p99, with the maximum and the worst margin before its deadline
4. **Prediction vs measured** (when a prediction file for the same case and policy is loaded).
5. **Timeline**:
   - one row per update: created → arrived or lost, with its deadline tick
   - link-down periods shaded
   - hover or tab to any row for exact values
6. **Details and the full update table**: settings, sender video cap, p50/p90/p99, peak queue, and the public check (PASS/FAIL) for the five public cases.

Above the run chips, a **Case settings** panel shows the selected case: what it tests (public and stress cases), link speed, one-way delay, shared queue, clip and time limit, the clip time at full link speed, outages and crew updates (count and deadlines). It reads the case file, or the built-in table for the five public cases; with only a result file loaded, the link settings show as unknown.

When two or more runs of the same case are shown, a headline says which run to prefer, what decided it, and what differs. The order:

1. Better verdict (GO > CHECK > ACTION), then fewer lost updates, then a complete clip.
2. Bigger **weakest-point headroom**. Headroom = spare as a % of the limit: the clip against its time limit, the worst delivered update against its deadline. The smaller of the two is the weakest point. A difference under 1 point is a tie.
3. Bigger other headroom.
4. Lower p50 delay, then lower p99 delay, then earlier clip finish.

The title names the preferred policy in a dark highlight (for example "On “outage”, prefer the **Recommended policy** GO"). The box is outlined in that policy's verdict colour and has one **combined chart**: a row per run (ranked 1, 2, 3, with its verdict) and a column per ranking measure: clip headroom and worst-update headroom (0–100 %, higher is better, CHECK limits dashed), then update delay p50 and p99 (0 to the largest p99 shown, lower is better). The column that decided is shaded and tagged **decided here**. Hover a bar for the numbers behind it. "Every difference, run by run" opens the full list.

Example (`rehearsal/cases/d01-fast-link.json`, alternative and starter both GO): the alternative wins on clip headroom, 33.3% vs 19.9%. The starter's p99 is 10 ms lower, but that comes later in the order.

## How "could have been saved" is decided

An update counts as lost (savable) only if some policy could have delivered it. That means the link was up at some moment *t* between its creation and its deadline, and stayed up until the packet arrived, before the deadline. Arrival = *t* + the time to send 200 B (one 10 ms step at 160 kb/s or faster) + one-way delay. This is an optimistic bound: it looks at one update alone with an empty queue.

An update that cannot meet this (for example `camera-status` in the outage case) is shown as *could not be sent*. It is not counted against the policy, and the page suggests asking the crew for a fresh one if it is still needed. This is the same rule as `best_case_latency` in `analysis/sweep.py`.

The thresholds are in the `CFG` block at the top of the script in `index.html`.

## All 16 stress cases on the page

```
python3 ops/run_stress.py            # 16 stress cases x 3 policies = 48 runs, about 4 s, into runs/
python3 -m http.server 8000          # from the repo root, in a second terminal (if not running)
```

Open `http://localhost:8000/ops/?served` (or press **Load saved runs**) and pick a stress case in **Case**. Each has three cards: Recommended, Alternative, Starter. `--no-starter` skips the starter. The files go to `runs/`, which is git-ignored (not part of the submission).
