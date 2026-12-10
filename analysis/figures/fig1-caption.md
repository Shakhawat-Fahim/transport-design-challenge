# Fig. 1 — draft caption for the memo

**Fig. 1. Same workload, three policies: what the smaller video queue gains and what it costs.**

**(a)** Crew-update delay on the five public cases.
- The line runs from p50 to p99, and the marker is p99. The black tick is the case deadline.
- The right-hand columns give updates delivered: S = starter, R = recommended, A = alternative.
- In `outage`, the only update R and A miss is `camera-status`. Its whole life falls inside the outage, so no policy can deliver it.

**(b)** Measured effect of the video queue size (`bulk_queue_bytes`).
- A smaller queue lowers the update delay at 2 Mb/s, but it also lowers the fastest link the video can keep full.
- Sweep settings: rate 100 Mb/s, `control_first` = true, `on_disconnect` = hold.
- The top speed is measured on a 100 Mb/s test link (50 MB, no updates). The delay is p99 on `large`.

Source data: `analysis/figures/fig1-data.csv`. Script: `analysis/make_figure.py` (v1.2).
