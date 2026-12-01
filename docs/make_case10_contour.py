#!/usr/bin/env python3
"""Fluent-style contour of the INSTANTANEOUS horizontal velocity u solved by ANSYS Fluent in Case 10 (R15_flat,
end of phase S), from the cell export field_S_*.csv. For the slide "15 deg: shear lives only in the Stokes layer".

    python docs/make_case10_contour.py --run E:/claude_tools/case10_set2/results/R15_flat --out E:/claude_tools/docfigs_out
"""
import argparse
import csv
import glob
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.tri as mtri  # noqa: E402
import numpy as np  # noqa: E402

DELTA, H99, W = 0.389, 1.79, 0.1  # um: Stokes layer, 1 % height, slit width


def load(run):
    x, y, u = [], [], []
    for f in sorted(glob.glob(str(Path(run) / "field_S_*.csv"))):
        for r in csv.DictReader(open(f, newline="")):
            x.append(float(r["x"]) * 1e6); y.append(float(r["y"]) * 1e6); u.append(float(r["u"]))
    return np.array(x), np.array(y), np.array(u)


def panel(ax, x, y, u, ylo, yhi, levels, title):
    s = (y > ylo - 0.3) & (y < yhi + 0.3)
    tri = mtri.Triangulation(x[s], y[s])
    xc, yc = x[s][tri.triangles].mean(1), y[s][tri.triangles].mean(1)
    xs = x[s][tri.triangles]
    # no liquid below the wafer outside the slit; no triangles spanning the periodic seam
    tri.set_mask(((yc < 0) & ((xc < 0) | (xc > W))) | (xs.max(1) - xs.min(1) > 0.05))
    cs = ax.tricontourf(tri, u[s], levels=levels, cmap="jet", extend="both")
    ax.fill_between([x.min(), 0.0], ylo, 0, color="#b0b0b0", lw=0)
    ax.fill_between([W, x.max()], ylo, 0, color="#b0b0b0", lw=0)
    for h, lab in ((DELTA, "Stokes layer 0.39 um"), (H99, "1 % height 1.79 um")):
        if h < yhi:
            ax.axhline(h, color="w", lw=1.1, ls="--")
            ax.text(x.max() - 0.02, h + (yhi - ylo) * 0.008, lab, color="w", fontsize=8, ha="right", va="bottom",
                    fontweight="bold")
    ax.set(xlim=(x.min(), x.max()), ylim=(ylo, yhi), xlabel="x (um)", title=title)
    ax.set_aspect("auto")
    return cs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="E:/claude_tools/case10_set2/results/R15_flat")
    ap.add_argument("--out", default="E:/claude_tools/docfigs_out")
    ap.add_argument("--umin", type=float, default=-0.02)
    ap.add_argument("--umax", type=float, default=0.31, help="top of colour scale (0.31 m/s = slide amplitude u_t)")
    a = ap.parse_args()
    x, y, u = load(a.run)
    levels = np.linspace(a.umin, a.umax, 34)
    fig, ax = plt.subplots(1, 2, figsize=(7.2, 7.4), gridspec_kw=dict(width_ratios=[1, 1.15]))
    panel(ax[0], x, y, u, -0.6, 10.0, levels, "whole cell (10 um)")
    cs = panel(ax[1], x, y, u, -0.3, 2.2, levels, "zoom: bottom 2.2 um")
    ax[0].set_ylabel("height above wafer (um)")
    ax[0].text(W / 2, -0.3, "slit", ha="center", va="center", fontsize=7, color="k", rotation=90)
    ax[1].text(W / 2, -0.15, "slit", ha="center", va="center", fontsize=7, color="w")
    cb = fig.colorbar(cs, ax=ax, orientation="horizontal", fraction=0.05, pad=0.09, ticks=[t for t in np.round(np.arange(0.0, a.umax + 1e-9, 0.05), 2) if a.umax - t > 0.03] + [a.umax])
    cb.set_label("x velocity u (m/s), one instant of the 1 MHz cycle")
    fig.suptitle("ANSYS Fluent, Case 10 R15_flat: x-velocity contour\n(sliding liquid near the wafer; uniform above)",
                 fontsize=10.5)
    fig.text(0.5, 0.005, "Fluent cell values (field export, end of phase S), plotted with matplotlib. Wafer = grey; "
             "periodic 1 um pitch, 100 nm slit at x = 0 to 0.1 um.", ha="center", fontsize=7)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / "case10_ansys_u_contour_0p31.png", dpi=200, bbox_inches="tight")
    print("wrote", out / "case10_ansys_u_contour_0p31.png")


if __name__ == "__main__":
    main()
