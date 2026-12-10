#!/usr/bin/env python3
"""Make the memo figure (Fig. 1) from saved evidence and measured trade-off runs.

Version history
- v1.0 (2026-12-09): first version. Panel a = crew-update delay (p50-p99) and
  deliveries on the five public cases, read from evidence/*.json. Panel b =
  measured queue-size trade-off: update delay at 2 Mb/s vs fastest link filled.
- v1.1 (2026-12-09): layout fixes only (no data change): Delivered counts in
  fixed right-aligned S/R/A columns, outage note moved off the medium row,
  panel-b labels re-placed so none cross a line or a point.
- v1.2 (2026-12-10): recommended policy is now 6,000 B (point at 4.8 Mb/s, 70 ms); its
  panel-b label moved right so it does not touch the 2 Mb/s line. fig1-caption.md (hand-written) now names v1.2.

Run from the repo root (after bash evidence/run_evidence.sh):
  python3 analysis/make_figure.py
Outputs: analysis/figures/fig1-queue-tradeoff.{pdf,png} and fig1-data.csv (table view)
"""

import csv
import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                      # noqa: E402
from matplotlib.lines import Line2D                  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from netlab.checks import outage_exceptions          # noqa: E402
from netlab.metrics import with_metrics              # noqa: E402
from netlab.model import Policy, Scenario, load_policy, simulate  # noqa: E402
from netlab.scenarios import PUBLIC                  # noqa: E402

# ---- figure config (kept in one place) ---------------------------------------
EVID = ROOT / "evidence"
OUT = ROOT / "analysis" / "figures"
CASES = ["healthy", "busy", "outage", "medium", "large"]
POLICIES = [  # key, label, colour, marker, evidence file pattern
    ("starter", "Starter (reference)", "#8a8a8a", "o", EVID / "baseline" / "{case}-starter.json"),
    ("policy", "Recommended", "#257de0", "s", EVID / "{case}-policy.json"),
    ("alternative", "Alternative", "#f47230", "D", EVID / "{case}-alternative.json"),
]
QUEUES = [3_000, 4_000, 6_000, 8_000, 12_000, 20_000, 30_000, 50_000, 100_000]
TEST_LINK = Scenario("link-capacity-test", 100_000_000, 50, 262_144, 50_000_000, 300_000)
INK, INK2, GRID = "#191919", "#666666", "#e4e4e4"
plt.rcParams.update({
    "font.family": "serif", "font.serif": ["Liberation Serif", "Times New Roman", "DejaVu Serif"],
    "font.size": 8, "axes.titlesize": 8.5, "axes.labelsize": 8, "xtick.labelsize": 7.5,
    "ytick.labelsize": 7.5, "legend.fontsize": 7.5, "pdf.fonttype": 42, "ps.fonttype": 42,
    "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
})
# ------------------------------------------------------------------------------


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def case_deadline(name):
    sc = PUBLIC[name]
    skip = outage_exceptions(sc)
    return min(c.ttl_ms for c in sc.commands if c.id not in skip)


def top_speed_mbps(policy):
    """Measured video throughput on a 100 Mb/s test link (no updates, no outages)."""
    r = simulate(TEST_LINK, policy)
    elapsed = r["upload_complete_ms"] or TEST_LINK.limit_ms
    return r["upload_received_bytes"] * 8 / (elapsed / 1000) / 1e6


def large_p99(policy):
    return with_metrics(simulate(PUBLIC["large"], policy))["command_metrics"]["p99_ms"]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows_a, rows_b = [], []

    fig, (ax_a, ax_b) = plt.subplots(1, 2, figsize=(7.16, 3.1), gridspec_kw={"width_ratios": [1.0, 0.95]})
    cols = {"starter": 1.25, "policy": 1.47, "alternative": 1.69}   # right edges of Delivered columns

    # ---------------- panel a: delay + deliveries per public case -------------
    dodge = {"starter": 0.24, "policy": 0.0, "alternative": -0.24}
    ys = {c: len(CASES) - 1 - i for i, c in enumerate(CASES)}
    for case in CASES:
        y0 = ys[case]
        ax_a.axhspan(y0 - 0.45, y0 + 0.45, color="#f6f6f6" if y0 % 2 else "none", zorder=0, lw=0)
        dl = case_deadline(case)
        ax_a.plot([dl, dl], [y0 - 0.38, y0 + 0.38], color=INK, lw=1.4, zorder=3, solid_capstyle="butt")
        for key, label, col, mk, pat in POLICIES:
            res = load(str(pat).format(case=case))
            m = res["command_metrics"]
            y = y0 + dodge[key]
            ax_a.plot([m["p50_ms"], m["p99_ms"]], [y, y], color=col, lw=2, zorder=4, solid_capstyle="round")
            ax_a.plot(m["p99_ms"], y, marker=mk, ms=6, color=col, mec="white", mew=0.8, zorder=5, ls="none")
            total = len(res["commands"])
            ax_a.text(cols[key], y0, f'{m["delivered"]}/{total}', transform=ax_a.get_yaxis_transform(),
                      va="center", ha="right", fontsize=7.5, color=INK)
            rows_a.append({"panel": "a", "case": case, "policy": label, "p50_ms": m["p50_ms"],
                           "p90_ms": m["p90_ms"], "p99_ms": m["p99_ms"], "delivered": m["delivered"],
                           "updates": total, "deadline_ms": dl,
                           "video_s": res["upload_complete_ms"] / 1000, "limit_s": res["limit_ms"] / 1000})
    top = len(CASES) - 0.42
    for key, letter in (("starter", "S"), ("policy", "R"), ("alternative", "A")):
        ax_a.text(cols[key], top, letter, transform=ax_a.get_yaxis_transform(),
                  va="bottom", ha="right", fontsize=7.5, color=INK2)
    ax_a.text(1.40, top + 0.32, "Delivered", transform=ax_a.get_yaxis_transform(),
              va="bottom", ha="center", fontsize=7.5, color=INK2)
    ax_a.text(475, ys["outage"] - 0.12, "held Turn 4 tag", fontsize=6.8, color=INK2, ha="left", va="center")
    ax_a.set_yticks([ys[c] for c in CASES], CASES)
    ax_a.set_ylim(-0.6, len(CASES) - 0.4)
    ax_a.set_xlim(0, 1300)
    ax_a.set_xticks(range(0, 1301, 250))
    ax_a.grid(axis="x", color=GRID, lw=0.6)
    ax_a.set_axisbelow(True)
    ax_a.set_xlabel("Crew-update delay, p50 to p99 (ms); marker = p99")
    ax_a.set_title("(a) Public cases: update delay and deliveries", loc="left")
    for s in ("top", "right"):
        ax_a.spines[s].set_visible(False)

    # ---------------- panel b: measured queue-size trade-off ------------------
    xs, yv = [], []
    for q in QUEUES:
        pol = Policy(100_000_000, q, True, "hold")
        x, y = top_speed_mbps(pol), large_p99(pol)
        xs.append(x); yv.append(y)
        rows_b.append({"panel": "b", "policy": f"rate 100 Mb/s, queue {q} B, hold",
                       "bulk_queue_bytes": q, "top_speed_mbps": round(x, 2), "large_p99_ms": y})
    ax_b.plot(xs, yv, color="#b5b5b5", lw=1.2, zorder=2)
    ax_b.plot(xs, yv, "o", ms=3.5, color="#b5b5b5", zorder=3)
    for q, x, y in zip(QUEUES, xs, yv):
        if q == 100_000:
            ax_b.annotate(f"{q:,} B", (x, y), xytext=(4, 4), textcoords="offset points",
                          fontsize=6.8, color=INK2)

    files = {"starter": ROOT / "analysis" / "starter-policy.json",
             "policy": ROOT / "policy.json", "alternative": ROOT / "alternative.json"}
    # starter: offset in points; R and A: label placed in empty space above the curve (data coords)
    label_at = {"policy": (4.6, 290), "alternative": (10.3, 430)}
    for key, label, col, mk, _ in POLICIES:
        pol = load_policy(files[key])
        x, y = top_speed_mbps(pol), large_p99(pol)
        rows_b.append({"panel": "b", "policy": label, "bulk_queue_bytes": pol.bulk_queue_bytes,
                       "top_speed_mbps": round(x, 2), "large_p99_ms": y})
        ax_b.plot(x, y, marker=mk, ms=7, color=col, mec="white", mew=0.9, zorder=5, ls="none")
        text = f"{label.replace(' (reference)', '')}\n{pol.bulk_queue_bytes:,} B"
        if key == "starter":
            text += f"\nrate cap {pol.bulk_rate_bps / 1e6:g} Mb/s"
        if key == "starter":
            ax_b.annotate(text, (x, y), xytext=(23, 790), textcoords="data", fontsize=7,
                          color=INK, ha="left", va="top", linespacing=1.05,
                          arrowprops=dict(arrowstyle="-", color=INK2, lw=0.6, shrinkA=1, shrinkB=5))
        else:
            ax_b.annotate(text, (x, y), xytext=label_at[key], textcoords="data", fontsize=7,
                          color=INK, ha="center", va="bottom", linespacing=1.05,
                          arrowprops=dict(arrowstyle="-", color=INK2, lw=0.6, shrinkA=1, shrinkB=5))

    ref = dict(color=INK2, lw=0.8, ls=(0, (3, 2)), zorder=1)
    ax_b.axvline(2, **ref); ax_b.axvline(20, **ref)
    ax_b.axhline(100, **ref); ax_b.axhline(850, **ref)
    ax_b.text(2.08, 1045, "2 Mb/s link (brief)", fontsize=6.8, color=INK2, va="top")
    ax_b.text(20.8, 1045, "20 Mb/s link\n(stress-15)", fontsize=6.8, color=INK2, va="top", linespacing=1.05)
    ax_b.text(2.08, 862, "850 ms deadline\n(public)", fontsize=6.8, color=INK2, ha="left", va="bottom",
              linespacing=1.05)
    ax_b.text(95, 92, "100 ms deadline\n(stress-08)", fontsize=6.8, color=INK2, ha="right", va="top",
              linespacing=1.05)
    ax_b.set_xscale("log")
    ax_b.set_xlim(1.6, 100)
    ax_b.set_xticks([2, 5, 10, 20, 50, 100], ["2", "5", "10", "20", "50", "100"])
    ax_b.set_ylim(0, 1050)
    ax_b.set_yticks(range(0, 1001, 200))
    ax_b.grid(color=GRID, lw=0.6)
    ax_b.set_axisbelow(True)
    ax_b.set_xlabel("Fastest link the video can keep full (Mb/s, measured, log)")
    ax_b.set_ylabel("Update delay p99 on 'large' at 2 Mb/s (ms)")
    ax_b.set_title("(b) Video queue size: delay vs. link headroom", loc="left")
    for s in ("top", "right"):
        ax_b.spines[s].set_visible(False)

    handles = [Line2D([], [], color=c, marker=m, ms=6, mec="white", lw=2, label=l)
               for _, l, c, m, _ in POLICIES]
    handles += [Line2D([], [], color=INK, lw=1.4, label="Deadline"),
                Line2D([], [], color="#b5b5b5", marker="o", ms=3.5, lw=1.2, label="Queue-size sweep (hold)")]
    fig.legend(handles=handles, loc="lower center", ncol=5, frameon=False, bbox_to_anchor=(0.5, -0.005),
               handlelength=1.8, columnspacing=1.4)
    fig.tight_layout(rect=(0, 0.075, 1, 1), w_pad=4.2)

    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"fig1-queue-tradeoff.{ext}", dpi=300, bbox_inches="tight")
    with (OUT / "fig1-data.csv").open("w", newline="", encoding="utf-8") as f:
        keys = sorted({k for r in rows_a + rows_b for k in r}, key=lambda k: (k != "panel", k))
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader(); w.writerows(rows_a + rows_b)
    for r in rows_a + rows_b:
        print(r)


if __name__ == "__main__":
    main()
