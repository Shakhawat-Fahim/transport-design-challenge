# Rehearsal cases

Practice files for the live review. See the Claude doc "Phase 6 — rehearsal book" for the steps,
the expected output of every command, and the answer key.

| File | Use |
|---|---|
| `cases/example-rc-go.json` | Round 3 worked example |
| `cases/d01-...` to `cases/d10-...` | Practice drills: predict first, then run |
| `cases/f01-name-with-spaces.json` | Fault drill: case name with spaces becomes `review/Review_Case_9*.json` |
| `cases/f02-bad-time.json` | Fault drill: invalid file (update time not on the 10 ms step) |
| `make_cases.py` | Writes the original test files t1-t10 next to itself; they are copied here as example, d01-d07, f01, f02 (d08-d10 are the step 6 drills) |
| `tiebreak_study.py` | Runs 3 policies on 32 cases and records which one the ops page prefers: `python3 rehearsal/tiebreak_study.py .` (needs playwright and Chrome) |
| `random_check.py` | Checks `analysis/predict.py` on random cases: `python3 rehearsal/random_check.py . 600 1` |

Run one drill (from the repo root):

```
python3 -m json.tool rehearsal/cases/d01-fast-link.json | head -40   # read and predict first
python3 ops/run_case.py rehearsal/cases/d01-fast-link.json           # then compare, press Enter, open the link
```
