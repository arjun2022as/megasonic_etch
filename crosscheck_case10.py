#!/usr/bin/env python3
"""Case 10 independent read (Step 1 of docs/Case10_crosscheck_context): every number from the RAW Fluent outputs
(rows_B/S_*.csv per-cell time averages, field_B/S_*.csv phase-matched snapshots, summary.json, mouth_log), no
closure and no hand-analysis value used as an input.

    python crosscheck_case10.py --root E:/claude_tools/case10_set2/results [--out results/case10]

Per run:
  validity  - settled_B, H2 out/made at the end of phase B, Stokes metrics, the first-row H2 through settle+measure
  motion    - u amplitude (sideways), v amplitude (up-down, from the recorded variances), oscillating shear amplitude,
              per height, in the column farthest from the slit and in the column above the slit
  timing    - whole-cycle snapshot: bulk at the zero of sin(wt); field_S.u - field_B.u (steady spin shear removed) is
              the part of the Stokes layer out of step with the bulk; exact = u_t e^-s sin s
  mixing    - D_eff(row) = -(sum jc + sum jd) / sum grad (row total), sound / no sound, per height
  gain      - total H2 out through the top, first-row and slit-top H2, sound vs no sound
  drift     - steady (cycle-mean) velocity minus the no-sound steady spin shear
Writes crosscheck_case10.csv (per run), crosscheck_rows_<case>.csv (per height), crosscheck_case10.png.
Resolved oscillating flow (ANSYS Fluent, Navier-Stokes), no D_osc closure; bubble-free; c_sat 0.70 mM ASSUMED.
"""
import argparse
import csv
import glob
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CSAT = 0.70            # mM, ASSUMED (same as analyze_resolved / props)
D_H2 = 9.59e-9         # m2/s, the value compiled into the UDF (props.D["H2"] at 60 C)
RUNS = ["R0_flat", "R0_comb", "R15_flat", "R15_comb", "R90_flat", "R15_flat_H5", "R15_flat_H20", "R15_flat_fine"]


def load(run, prefix):
    rows = []
    for f in sorted(glob.glob(str(run / f"{prefix}[0-9]*.csv"))):
        with open(f, newline="") as fh:
            for r in csv.DictReader(fh):
                rows.append({k: (float(v) if k != "zone" else v) for k, v in r.items()})
    seen, out = set(), []
    for r in rows:                       # partitions do not overlap (interior loops), but be safe
        key = (round(r["x"] * 1e12), round(r["y"] * 1e12))
        if key not in seen:
            seen.add(key)
            out.append(r)
    return out


def by_row(rows, key="y"):
    g = defaultdict(list)
    for r in rows:
        g[round(r[key] * 1e12)].append(r)
    return {k / 1e12: v for k, v in sorted(g.items())}


def column(rows, x_target):
    xs = sorted({round(r["x"] * 1e12) for r in rows})
    xb = min(xs, key=lambda x: abs(x / 1e12 - x_target))
    return sorted((r for r in rows if round(r["x"] * 1e12) == xb), key=lambda r: r["y"]), xb / 1e12


def stokes_amp(z, d):
    s = z / d
    return abs(1 - complex(math.exp(-s) * math.cos(s), -math.exp(-s) * math.sin(s)))


def analyse(root, case):
    run = root / case
    sm = json.loads((run / "summary.json").read_text())
    res = dict(case=case, valid=sm.get("valid"), settled_B=sm.get("settled_B"), sound=sm.get("sound"),
               theta=sm["theta"], u_t=sm["u_t"], H_um=sm["H"] * 1e6, wall_h=sm.get("wall_s", 0) / 3600)
    hb = sm.get("history_B", [])
    if hb:
        last = hb[-1]
        res["outmade_B"] = (-last["h2_out"] / last["h2_made"]) if last.get("h2_made") else float("nan")
        res["outmade_B_signed"] = last["h2_out"] / last["h2_made"] if last.get("h2_made") else float("nan")
    st = sm.get("stokes_metrics_S") or {}
    res.update({f"stokes_{k}": v for k, v in st.items()})
    ml = sm.get("mouth_log") or []
    if ml:
        res["row1_first_x"] = ml[0]["c_h2_row_mean"] / CSAT
        res["row1_last_x"] = ml[-1]["c_h2_row_mean"] / CSAT
        tail = [m["c_h2_row_mean"] for m in ml[-4:]]
        res["row1_tail_spread_pct"] = 100 * (max(tail) - min(tail)) / np.mean(tail)
    res["er_bottom_B"] = sm["result_B"]["er_bottom_nm_min"]
    res["er_bottom_end"] = sm["result_end"]["er_bottom_nm_min"]
    res["h2_bottom_B_x"] = sm["result_B"]["c_h2_bottom"] / CSAT
    res["h2_bottom_end_x"] = sm["result_end"]["c_h2_bottom"] / CSAT

    rB = load(run, "rows_B_")
    rS = load(run, "rows_S_") if sm.get("sound") else None
    fB = load(run, "field_B_")
    fS = load(run, "field_S_") if sm.get("sound") else None
    W, pitch = sm["mesh"]["W"], sm["mesh"]["pitch"]
    x_far = W / 2 + pitch / 2                   # column farthest from the slit (periodic)
    x_far = x_far if x_far <= sm["mesh_info"]["X1"] else x_far - pitch
    x_slit = W / 2

    def mixing(rows):
        out = {}
        for y, cells in by_row([r for r in rows if r["len"] > 0]).items():
            J = sum(c["jc"] + c["jd"] for c in cells)
            G = sum(c["grad"] for c in cells)
            Jd = sum(c["jd"] for c in cells)
            yf = cells[0]["y_face"]
            out[round(yf * 1e12) / 1e12] = dict(J=J, G=G, Deff=(-J / G if G != 0 else float("nan")),
                                                Ddiff=(-Jd / G if G != 0 else float("nan")),
                                                jc_frac=(sum(c["jc"] for c in cells) / J if J else float("nan")),
                                                c=np.mean([c["c_h2"] for c in cells]), n=len(cells))
        return out

    mB = mixing(rB)
    per_height = []
    if rS is not None:
        mS = mixing(rS)
        far_S, xf = column(rS, x_far)
        slit_S, xs = column(rS, x_slit)
        fS_far, _ = column(fS, x_far)
        fB_far, _ = column(fB, x_far)
        fBu = {round(r["y"] * 1e12): r for r in fB_far}
        omega, d = sm["omega"], sm["delta"]
        slit_by_y = {round(r["y"] * 1e12): r for r in slit_S}
        for r in far_S:
            y = r["y"]
            if y <= 0:
                continue
            var_tot = r["d_osc"] * omega / sm.get("osc_scale", 1.0)     # = var(u) + var(v), recorded before clear
            v_amp = math.sqrt(max(2 * var_tot - r["u_amp"] ** 2, 0.0))
            fs = next((q for q in fS_far if abs(q["y"] - y) < 1e-12), None)
            fb = fBu.get(round(y * 1e12))
            u_snap = (fs["u"] - fb["u"]) if (fs and fb) else float("nan")
            drift_u = (fs["u_mean"] - abs(fb["u"])) if (fs and fb) else float("nan")
            m_s = mS.get(round(r["y_face"] * 1e12) / 1e12) if r["len"] > 0 else None
            m_b = mB.get(round(r["y_face"] * 1e12) / 1e12) if r["len"] > 0 else None
            sl = slit_by_y.get(round(y * 1e12))
            per_height.append(dict(
                y_um=y * 1e6, u_amp=r["u_amp"], u_exact=(sm["u_t"] * stokes_amp(y, d) if sm["u_t"] > 0 else 0.0),
                v_amp=v_amp, shear_amp=r["shear_amp"], shear_mean=r["shear_mean"],
                u_snap=u_snap, u_snap_exact=(sm["u_t"] * math.exp(-y / d) * math.sin(y / d) if sm["u_t"] > 0 else 0.0),
                drift=drift_u,
                u_amp_slitcol=(sl["u_amp"] if sl else float("nan")),
                Deff_S_over_D=(m_s["Deff"] / D_H2 if m_s else float("nan")),
                Deff_B_over_D=(m_b["Deff"] / D_H2 if m_b else float("nan")),
                Deff_ratio=(m_s["Deff"] / m_b["Deff"] if (m_s and m_b) else float("nan")),
                jc_frac_S=(m_s["jc_frac"] if m_s else float("nan")),
                J_S=(m_s["J"] if m_s else float("nan")), J_B=(m_b["J"] if m_b else float("nan"))))
        # in-slit rows (y < 0): same mixing ratio, whole row
        slit_rows = []
        for yf, b in mB.items():
            if yf < 0 and yf in mS:
                slit_rows.append((yf * 1e6, mS[yf]["Deff"] / b["Deff"]))
        res["slit_Deff_ratio_max_dev"] = max((abs(v - 1) for _, v in slit_rows), default=float("nan"))
        ph = [p for p in per_height if not math.isnan(p["Deff_ratio"])]
        dev = [(p["y_um"], p["Deff_ratio"] - 1) for p in ph]
        res["Deff_ratio_max"] = max(p["Deff_ratio"] for p in ph)
        res["Deff_ratio_min"] = min(p["Deff_ratio"] for p in ph)
        res["Deff_ratio_max_y_um"] = max(ph, key=lambda p: p["Deff_ratio"])["y_um"]
        res["Deff_S_over_D_max"] = max(p["Deff_S_over_D"] for p in ph)
        res["highest_row_mix_gt_1pct_um"] = max((y for y, v in dev if v > 0.01), default=float("nan"))
        res["highest_row_mix_gt_0p5pct_um"] = max((y for y, v in dev if v > 0.005), default=float("nan"))
        res["highest_row_mix_gt_0p1pct_um"] = max((y for y, v in dev if v > 0.001), default=float("nan"))
        # deck: 2 um to the top
        deck = [p for p in per_height if p["y_um"] >= 2.0 and p["y_um"] <= res["H_um"] - 0.2]
        if deck and sm["u_t"] > 0:
            ua = [p["u_amp"] for p in deck]
            res["deck_u_amp_min"], res["deck_u_amp_max"] = min(ua), max(ua)
            res["deck_shear_amp_max"] = max(p["shear_amp"] for p in deck)
        if deck:
            res["deck_v_amp_min"] = min(p["v_amp"] for p in deck)
            res["deck_v_amp_max"] = max(p["v_amp"] for p in deck)
            res["deck_u_amp_max_any"] = max(p["u_amp"] for p in deck)
        res["shear_amp_wall"] = per_height[0]["shear_amp"] if per_height else float("nan")
        # Stokes points
        for zt in (0.39, 0.78, 1.8):
            p = min(per_height, key=lambda q: abs(q["y_um"] - zt))
            res[f"u_amp_at_{zt}"] = p["u_amp"]
            res[f"u_exact_at_{zt}"] = p["u_exact"]
            res[f"y_at_{zt}"] = p["y_um"]
            res[f"u_snap_at_{zt}"] = p["u_snap"]
            res[f"u_snap_exact_at_{zt}"] = p["u_snap_exact"]
        res["drift_max"] = np.nanmax([abs(p["drift"]) for p in per_height])
        # flux gain at the top + first row
        top_S = max(mS)
        top_B = max(mB)
        res["J_top_gain"] = mS[top_S]["J"] / mB[top_B]["J"]
        bulk_rows = sorted(y for y in mS if y > 0)
        y1 = bulk_rows[0]
        res["row1_c_B_x"], res["row1_c_S_x"] = mB[y1]["c"] / CSAT, mS[y1]["c"] / CSAT
        res["row1_change_pct"] = 100 * (mS[y1]["c"] / mB[y1]["c"] - 1)
        # whole film: sum of resistances dy / D_eff over the bulk rows (measured), sound / no sound
        ys = sorted(y for y in mS if y > 0)
        RS = RB = 0.0
        for a, b in zip(ys[:-1], ys[1:]):
            dy = b - a
            RS += dy / mS[a]["Deff"]
            RB += dy / mB[a]["Deff"]
        res["film_gain"] = RB / RS
    return res, per_height


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--out", default=str(HERE / "results" / "case10"))
    ap.add_argument("runs", nargs="*", default=RUNS)
    a = ap.parse_args()
    root, out = Path(a.root), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    allres, heights = [], {}
    for c in a.runs:
        r, ph = analyse(root, c)
        allres.append(r)
        heights[c] = ph
        if ph:
            with open(out / f"crosscheck_rows_{c}.csv", "w", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=list(ph[0]))
                w.writeheader()
                w.writerows(ph)
    keys = []
    for r in allres:
        keys += [k for k in r if k not in keys]
    with open(out / "crosscheck_case10.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(allres)
    for r in allres:
        print("==", r["case"])
        for k, v in r.items():
            if k != "case":
                print(f"   {k:32s} {v:.6g}" if isinstance(v, float) else f"   {k:32s} {v}")
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(1, 4, figsize=(19, 5.2))
        for c, ph in heights.items():
            if not ph:
                continue
            y = [p["y_um"] for p in ph]
            ax[0].plot([p["u_amp"] for p in ph], y, label=c)
            ax[1].plot([max(p["shear_amp"], 1e-3) for p in ph], y, label=c)
            ax[2].plot([p["Deff_ratio"] for p in ph], y, label=c)
            ax[3].plot([p["u_snap"] for p in ph], y, label=c)
        ph = heights.get("R15_flat")
        if ph:
            y = [p["y_um"] for p in ph]
            ax[0].plot([p["u_exact"] for p in ph], y, "k:", lw=2, label="exact Stokes (15 deg)")
            ax[3].plot([p["u_snap_exact"] for p in ph], y, "k:", lw=2, label="exact u_t e^-s sin s")
        for x in ax:
            x.set_yscale("log")
            x.set_ylim(5e-3, 25)
            for h, ls in ((0.389, "--"), (1.79, "-.")):
                x.axhline(h, color="grey", ls=ls, lw=0.8)
            x.set_ylabel("height above wafer (um)")
        ax[1].set_xscale("log")
        ax[0].set_xlabel("sideways oscillation amplitude u_amp (m/s)")
        ax[1].set_xlabel("oscillating shear amplitude (1/s)")
        ax[2].set_xlabel("D_eff(sound) / D_eff(no sound), per row")
        ax[3].set_xlabel("whole-cycle snapshot u minus no-sound flow (m/s)")
        ax[0].set_title("how far the sliding reaches")
        ax[1].set_title("where the shear is")
        ax[2].set_title("vertical mixing the sound adds")
        ax[3].set_title("timing check (bulk at zero of its swing)")
        ax[2].set_xlim(0.99, 1.01)
        ax[2].set_xticks([0.99, 0.995, 1.0, 1.005, 1.01])
        ax[0].legend(fontsize=7)
        ax[3].legend(fontsize=7)
        fig.suptitle("Case 10 independent read from raw Fluent outputs. Resolved oscillating flow (ANSYS Fluent, "
                     "Navier-Stokes), no D_osc closure; bubble-free; grey lines: 0.39 um and 1.79 um", fontsize=9)
        fig.tight_layout()
        fig.savefig(out / "crosscheck_case10.png", dpi=130)
        print("figure", out / "crosscheck_case10.png")
    except ImportError:
        pass


if __name__ == "__main__":
    main()
