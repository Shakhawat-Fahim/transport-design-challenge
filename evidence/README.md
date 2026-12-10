# Evidence

All files here are produced by one command, run from the repo root:

```
bash evidence/run_evidence.sh
```

To check the saved files later: `python3 evidence/verify.py` re-runs all 15 runs and confirms each one matches exactly (Windows: `py -3 evidence\verify.py`).

`run-output.txt` records the Python version, the SHA-256 of every input (both policies, the starter policy, `netlab/*.py`), each exact command, its terminal output and its exit status.

## Submission runs (10)

| Case | Recommended (`policy.json`) | Alternative (`alternative.json`) |
|---|---|---|
| healthy | `healthy-policy.json` | `healthy-alternative.json` |
| busy | `busy-policy.json` | `busy-alternative.json` |
| outage | `outage-policy.json` | `outage-alternative.json` |
| medium | `medium-policy.json` | `medium-alternative.json` |
| large | `large-policy.json` | `large-alternative.json` |

Each command has this form:

```
python3 -m netlab --case <case> --policy <policy.json|alternative.json> --out evidence/<case>-<policy|alternative>.json
```

All 10 runs pass (exit status 0).

## Baseline (reference only, not a submitted policy)

`baseline/<case>-starter.json` is the supplied starter policy (`analysis/starter-policy.json`) on each public case. It is used in the memo and Fig. 1 to show what the starter did.

- `baseline/busy-starter-trace.txt` follows `log-debris`: 177,200 B of video was ahead of it, so it arrived after 760 ms.
- `baseline/outage-starter-trace.txt` follows the Turn 4 replay tag: it was dropped at 3.65 s, although the link returned at 4.0 s and its deadline was 5.15 s.
