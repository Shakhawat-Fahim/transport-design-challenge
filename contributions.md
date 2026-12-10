# Contributions — Phase 6 Network Design Challenge

## Team

| Name | Phase 6 role |
| --- | --- |
| Fahim | Policy design, experiments, evidence, figure, race ops page, memo |

Fahim did all of the work.

## Fahim

The decisons and design choices were done by Fahim with Claude (Anthropic) as an AI assistant, as the challenge allows. Each result was checked by a rerun, a log trace or a hand calculation (see the memo's AI verification note).

- **Policy design and decision**
  - Chose the recommended policy (`policy.json`: 6,000 B queue, 10 Mb/s rate, updates first, hold; changed from 8,000 B after the buffer study in `analysis/SIX_KB_EVIDENCE.md`).
  - Chose the alternative (`alternative.json`: 30,000 B queue, 100 Mb/s rate, updates first, hold).
  - Reasoning and numbers: `analysis/FINDINGS.md`.
- **Starter analysis.** Traced the busy and outage cases in the starter log. Showed that updates wait behind about 177 KB of video (760–770 ms against 850 ms deadlines), and that the Turn 4 replay tag is dropped even though the link returns before its deadline. Evidence: `evidence/baseline/`.
- **Experiments**
  - `analysis/sweep.py`: 476 policies × 21 cases, 9,996 runs, with a "savable update" check. Results in `analysis/results/`.
  - `stress/make_stress.py`: 16 stress cases (fast and slow links, long and flapping outages, bursts, a 100 ms deadline, a small shared queue, long link delay, tight limits).
- **Evidence.** `evidence/run_evidence.sh` produces the 10 submission runs, plus a starter baseline, an output log and input hashes. Index: `evidence/README.md`.
- **Figure.** `analysis/make_figure.py` produces Fig. 1 (`analysis/figures/`). Every plotted value was cross-checked against the saved JSON and the terminal output (15/15).
- **Race ops page**
  - Files: `ops/index.html` (verdict, next action, key measures, timeline, comparison), `ops/README.md` (launch), `ops/run_case.py` (live-review helper: predicts, runs both policies, prints the page link; `ops/run_case.sh` is the first shell version) and `ops/run_stress.py` (all 16 stress cases on the page).
  - Tested on 48 stress runs: its verdicts match the sweep check in 48/48.
- **Memo.** `memo/MEMO.md` and `memo/MEMO.pdf` (2 pages, built by `memo/build_pdf.py`).
