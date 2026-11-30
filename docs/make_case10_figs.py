#!/usr/bin/env python3
"""Figures for the Case 10 report (docs/make_case10_report.js). Reads results/case10/crosscheck_rows_<case>.csv
(written by crosscheck_case10.py from the raw Fluent outputs) and results_1d/case10_bubbles_*.csv.

    python docs/make_case10_figs.py [--out E:/claude_tools/docfigs_out]
"""
import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent.parent
RES = HERE / "results" / "case10"
ONE = HERE / "results_1d"
NOTE = "Resolved oscillating flow (ANSYS Fluent, Navier-Stokes), no D_osc closure; bubble-free; c_sat 0.70 mM ASSUMED."
D_H2 = 9.59e-9
GREY, BLUE, ORANGE, GREEN, RED = "#7f7f7f", "#2a6fb0", "#e67e22", "#2ca02c", "#c0392b"


def rows(case):
    with open(RES / f"crosscheck_rows_{case}.csv", newline="") as f:
        return [{k: float(v) for k, v in r.items()} for r in csv.DictReader(f)]


def fig_deff(out):
    fig, ax = plt.subplots(1, 2, figsize=(12.5, 5.6), gridspec_kw=dict(width_ratios=[1.25, 1]))
    r15, r90, rc = rows("R15_flat"), rows("R90_flat"), rows("R15_comb")
    a = ax[0]
    y = [p["y_um"] for p in r15]
    a.plot([p["Deff_B_over_D"] for p in r15], y, color=GREY, lw=2.2, label="no sound (R0 = phase B)")
    a.plot([p["Deff_S_over_D"] for p in r90], [p["y_um"] for p in r90], color=BLUE, lw=1.6, label="90 deg MegPie (R90_flat)")
    a.plot([p["Deff_S_over_D"] for p in r15], y, color=ORANGE, lw=1.6, ls="--", label="15 deg (R15_flat)")
    a.plot([p["Deff_S_over_D"] for p in rc], [p["y_um"] for p in rc], color=GREEN, lw=1.2, ls="-.", label="15 deg, comb walls (R15_comb)")
    # old closure, as the old model used it: 1 + D_osc/D with D_osc = u_t^2/(2 w) over the whole film
    a.axvline(1 + 7.7e-9 / D_H2, color=RED, lw=2, ls=":", label="OLD closure: 1 + D_osc/D = 1.80 over the whole film")
    for h, t in ((0.389, "Stokes layer delta = 0.39 um"), (1.79, "slip down to 1 % = 1.79 um"), (10.0, "top of the Fluent cell = 10 um")):
        a.axhline(h, color="k", lw=0.7, ls=(0, (4, 3)))
        a.text(1.83, h * 1.08, t, fontsize=8, ha="right", va="bottom")
    a.set(yscale="log", ylim=(2e-3, 13), xlim=(0.9, 1.9), xlabel="D_eff / D_H2  (vertical H2 transport, measured per row)",
          ylabel="height above the wafer (um)", title="(a) How much the sound speeds up vertical H2 transport")
    a.legend(fontsize=8, loc="center right", bbox_to_anchor=(1.0, 0.33))
    b = ax[1]
    for p_, col, lab in ((r90, BLUE, "90 deg"), (r15, ORANGE, "15 deg flat"), (rc, GREEN, "15 deg comb")):
        b.plot([(p["Deff_ratio"] - 1) * 100 for p in p_], [p["y_um"] for p in p_], color=col, lw=1.4, label=lab)
    b.axvline(0, color=GREY, lw=1)
    b.axvspan(-0.5, 0.5, color="#eeeeee", zorder=0, label="+-0.5 % settle tolerance")
    for h in (0.389, 1.79):
        b.axhline(h, color="k", lw=0.7, ls=(0, (4, 3)))
    b.set(yscale="log", ylim=(2e-3, 13), xlim=(-1, 1), xlabel="change in D_eff with sound (%)",
          title="(b) Zoom: sound vs no sound, same row")
    b.legend(fontsize=8, loc="upper right")
    fig.suptitle(NOTE, fontsize=8.5)
    fig.tight_layout()
    fig.savefig(out / "case10_deff.png", dpi=150)


def fig_mouth(out):
    labels = ["no sound\n(ANSYS)", "90 deg MegPie\n(ANSYS)", "15 deg\n(ANSYS)", "15 deg, hand\nskin 0.39 um", "15 deg, hand\nskin 1.79 um",
              "15 deg, OLD\nclosure (1D)"]
    vals = [63.37, 63.37, 63.37, 62.8, 62.1, 42.6]
    cols = [GREY, BLUE, ORANGE, "#f5c48f", "#f5c48f", RED]
    fig, ax = plt.subplots(figsize=(9.5, 4.6))
    bars = ax.bar(range(len(vals)), vals, color=cols, width=0.62)
    for b_, v in zip(bars, vals):
        ax.text(b_.get_x() + b_.get_width() / 2, v + 1, f"{v:.1f}x" if v != 63.37 else "63.37x", ha="center", fontsize=9)
    ax.axhline(13.9, color="k", lw=0.8, ls="--")
    ax.text(5.4, 14.6, "13.9x: a slit-wide plug can grow", fontsize=8, ha="right")
    ax.set_xticks(range(len(vals)), labels, fontsize=8.5)
    ax.set(ylabel="H2 in the first row above the wafer (x saturation)", ylim=(0, 75),
           title="Mouth H2: what the sound really does (ANSYS) vs the estimates")
    fig.text(0.5, 0.005, "ANSYS: first-row H2, cycle-averaged, flat walls (R0/R90/R15_flat, 10 um cell).\nHand: layered-film estimate. "
             "OLD: Levich with D + D_osc over the whole 54 um film (now withdrawn).", ha="center", fontsize=7.5)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(out / "case10_mouth.png", dpi=150)


def fig_bubbles(out):
    fs = ONE / "case10_bubbles_fewseeds.csv"
    cb = ONE / "case10_bubbles_comb.csv"
    c8 = ONE / "case8_bottom_vs_recess.csv"
    if not (fs.exists() and cb.exists() and c8.exists()):
        print("bubble CSVs missing: skip fig_bubbles")
        return
    rd = lambda p: list(csv.DictReader(open(p, newline="")))  # noqa: E731
    old, new, few = rd(c8), rd(cb), rd(fs)
    fig, ax = plt.subplots(1, 2, figsize=(12.5, 4.8))
    a = ax[0]
    sty = {"no sound": (GREY, "-", "no sound"), "vertical 90 deg, continuous": (BLUE, "-", "90 deg, continuous"),
           "horizontal 15 deg, continuous": (RED, ":", "15 deg OLD (closure mouth 43x)")}
    for lab, (col, ls, name) in sty.items():
        t = [r for r in old if r["condition"] == lab]
        a.plot([max(float(r["recess_nm"]), 0.5) for r in t], [float(r["er_bottom_nm_min"]) for r in t], ls, color=col, marker="o", ms=4, label=name)
    a.plot([max(float(r["recess_nm"]), 0.5) for r in new], [float(r["er_bottom_nm_min"]) for r in new], "--", color=ORANGE,
           marker="s", ms=4, label="15 deg CORRECTED (Case 10 mouth)")
    a.set(xscale="log", xlabel="poly-Si recess already there (nm; 0 drawn at 0.5)", ylabel="bottom etch with bubbles (nm/min)",
          title="(a) Comb walls, seeds present (bubbles start at 13.9x)")
    a.legend(fontsize=8)
    b = ax[1]
    names = [r["condition"].replace(" (", "\n(") for r in few]
    v = [float(r["er_bottom_nm_min"]) for r in few]
    bars = b.bar(range(len(v)), v, color=[GREY, RED, ORANGE], width=0.6)
    for b_, x in zip(bars, v):
        b.text(b_.get_x() + b_.get_width() / 2, x + 0.8, f"{x:.1f}", ha="center", fontsize=9)
    b.set_xticks(range(len(v)), names, fontsize=8)
    b.set(ylabel="bottom etch (nm/min)", title="(b) Flat walls, few seeds (bubbles start at 100x)")
    fig.suptitle("1D bubble cycle redone with the mouth H2 that Case 10 solved. In-slit plug pulsation kept; "
                 "1 MHz, 2 W/cm2, 60 C, 300 rpm.", fontsize=9)
    fig.tight_layout()
    fig.savefig(out / "case10_bubbles.png", dpi=150)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="E:/claude_tools/docfigs_out")
    o = Path(ap.parse_args().out)
    o.mkdir(parents=True, exist_ok=True)
    fig_deff(o)
    fig_mouth(o)
    fig_bubbles(o)
    print("figures in", o)
