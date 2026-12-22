#!/usr/bin/env python3
"""Set B1 post-processing (run_streaming.py output in results/<case>/).

    python analyze_streaming.py B1_R15_flat [B1_R90_flat ...]

Per case:
  1. ANSYS force vs theory, far column (flat wafer): F_x(y) against the exact Schlichting profile (crosscheck_forces.f1_exact),
     F_y(y) against -rho d<v'^2>/dy from Fluent's own <v'^2> (two routes through the same field).
  2. Streaming velocity u2(y) = u_B1E - u_B0 (Nyborg steady solve) and the direct one u_mean,S - u_B0 (transient),
     against the exact u_p(y) - u_p(H) y/H (top held at G H).
  3. Mouth: F_y sideways variation (curl of F) and the steady recirculation it drives (v2 at the mouth).
  4. Transport: first-row H2, slit-top H2, bottom etch, D_eff per row, B1E and B1L against B0.
Writes results/<case>/streaming_check.json, streaming_rows.csv and streaming_<case>.png.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import analyze_resolved as AR  # noqa: E402
import crosscheck_forces as CF  # noqa: E402
from etchsim import props as P  # noqa: E402

RHO, MU = CF.RHO, CF.MU


def column(rows, x0, key="x"):
    pts = sorted((r for r in rows if abs(r[key] - x0) < 1e-12), key=lambda r: r["y"])
    return pts


def far_x(rows):
    return min({round(r["x"] * 1e12) for r in rows}) * 1e-12


def exact_streaming(Ut, theta, H, y):
    """u_p from the exact F1 (mu u'' = -F, u(0) = 0, u'(inf) = 0) and the top correction to u(H) = 0"""
    if Ut <= 0:
        return np.zeros_like(y)
    z, F1, uE, K = CF.f1_exact(Ut, theta, n=20000, zmax=30.0)
    tail = np.concatenate([np.cumsum((0.5 * (F1[1:] + F1[:-1]) * np.diff(z))[::-1])[::-1], [0]])
    du = tail / MU
    up = np.concatenate([[0], np.cumsum(0.5 * (du[1:] + du[:-1]) * np.diff(z))])
    upy = np.interp(y, z, up, right=up[-1])
    return upy - up[-1] * y / H


def deff_rows(rows):
    by = {}
    for r in rows:
        if r["len"] <= 0 or r["y_face"] <= 0:
            continue
        k = round(r["y_face"] * 1e12)
        b = by.setdefault(k, [0.0, 0.0])
        b[0] += r["jc"] + r["jd"]
        b[1] += r["grad"]
    return {k * 1e-12: -v[0] / v[1] for k, v in by.items() if v[1] != 0}


def analyze(case):
    out = HERE / "results" / case
    p = json.loads((out / "summary.json").read_text())
    res = {"case": case, "valid": p.get("valid"), "theta": p["theta"]}
    H, Ut = p["H"], p["u_t"] * p["bdf2"]["amp"]
    fs = AR.read_csvs(out, "force_S_[0-9]*.csv")
    b0 = AR.read_csvs(out, "field_B0_[0-9]*.csv")
    b1 = AR.read_csvs(out, "field_B1E_[0-9]*.csv")
    xf = far_x(fs)
    cf, c0, c1 = column(fs, xf), column(b0, xf), column(b1, xf)
    y = np.array([r["y"] for r in cf])
    fx = np.array([r["fx"] for r in cf])
    fy = np.array([r["fy"] for r in cf])
    vv = np.array([r["vv"] for r in cf])
    up = y > 0
    # 1. force vs theory
    z, F1, uE, K = CF.f1_exact(Ut, p["theta"]) if Ut > 0 else (np.array([0, 1]), np.zeros(2), 0.0, 0.0)
    f1_th = np.interp(y, z, F1, right=0.0)
    fy_route2 = -RHO * np.gradient(vv, y)
    i_pk = int(np.argmax(np.abs(fx * up)))
    res["force"] = dict(fx_peak_ansys=float(fx[i_pk]), y_peak_um=float(y[i_pk] * 1e6),
                        fx_peak_exact=float(F1[np.argmax(np.abs(F1))]) if Ut > 0 else 0.0,
                        fx_rms_err=float(np.sqrt(np.mean((fx[up] - f1_th[up]) ** 2)) / max(np.abs(F1).max(), 1e-30)),
                        fy_at_2um=float(np.interp(2e-6, y, fy)), fy_route2_at_2um=float(np.interp(2e-6, y, fy_route2)),
                        uE_exact=uE, K_exact=K)
    # 2. streaming profile
    u2 = np.array([r1["u"] - r0["u"] for r0, r1 in zip(c0, c1)])
    yb = np.array([r["y"] for r in c0])
    u2_th = exact_streaming(Ut, p["theta"], H, np.maximum(yb, 0))
    ud = np.array([r["u_mean"] for r in cf]) - np.interp(y, yb, [r["u"] for r in c0])
    j = int(np.argmin(np.abs(yb - 2e-6)))
    res["streaming"] = dict(u2_B1E_2um=float(u2[j]), u2_exact_2um=float(u2_th[j]),
                            u2_direct_S_2um=float(np.interp(2e-6, y, ud)))
    # 3. mouth: sideways variation of F_y one row above the wafer, recirculation velocity
    y1 = min(r["y"] for r in fs if r["y"] > 0)                # first liquid row only (review M7)
    row = sorted((r for r in fs if abs(r["y"] - y1) < 1e-12), key=lambda r: r["x"])
    res["mouth"] = dict(fy_row1_min=min(r["fy"] for r in row), fy_row1_max=max(r["fy"] for r in row),
                        v2_max_B1E=max(abs(r1["v"] - r0["v"]) for r0, r1 in zip(b0, b1) if r0["y"] > -1e-6))
    # 4. transport
    R = p["results"]
    res["transport"] = {lab: dict(row1_change_pct=100 * (R[lab]["c_h2_row1"] / R["B0"]["c_h2_row1"] - 1),
                                  slit_top_change_pct=100 * (R[lab]["c_h2_slit_top"] / R["B0"]["c_h2_slit_top"] - 1),
                                  bottom_etch_change_pct=100 * (R[lab]["er_bottom_nm_min"] / R["B0"]["er_bottom_nm_min"] - 1))
                        for lab in ("B1E", "B1L") if lab in R}
    d0 = deff_rows(AR.read_csvs(out, "rows_B0_[0-9]*.csv"))
    dE = deff_rows(AR.read_csvs(out, "rows_B1E_[0-9]*.csv"))
    dL = deff_rows(AR.read_csvs(out, "rows_B1L_[0-9]*.csv")) if "B1L" in R else {}
    dS = deff_rows(AR.read_csvs(out, "rows_S_[0-9]*.csv"))        # resolved phase S, for comparison (review M7)
    DH2, nan = P.D["H2"], float("nan")
    with open(out / "streaming_rows.csv", "w") as f:
        f.write("y_um,Deff_B0_over_D,Deff_S_over_D,Deff_B1E_over_D,Deff_B1L_over_D\n")
        for yy in sorted(d0):
            f.write(f"{yy * 1e6:.5f},{d0[yy] / DH2:.6f},{dS.get(yy, nan) / DH2:.6f},{dE.get(yy, nan) / DH2:.6f},"
                    f"{dL.get(yy, nan) / DH2:.6f}\n")
    (out / "streaming_check.json").write_text(json.dumps(res, indent=1))
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(1, 3, figsize=(14, 5))
        ax[0].plot(fx[up], y[up] * 1e6, label="ANSYS F_x (Eq. 23 from the resolved field)")
        ax[0].plot(f1_th[up], y[up] * 1e6, "k:", label="exact Schlichting F1")
        ax[0].set(yscale="log", xlabel="F_x (N/m3)", ylabel="height above wafer (um)", title="(a) F1")
        ax[0].legend(fontsize=8)
        ax[1].plot(fy, y * 1e6, label="ANSYS F_y")
        ax[1].plot(fy_route2, y * 1e6, "k:", label="-rho d<v'^2>/dy (same field)")
        ax[1].set(xlabel="F_y (N/m3)", title="(b) F3, far column")
        ax[1].legend(fontsize=8)
        ax[2].plot(u2 * 1e6, yb * 1e6, label="B1E steady (Nyborg)")
        ax[2].plot(ud * 1e6, y * 1e6, "--", label="direct, transient mean")
        ax[2].plot(u2_th * 1e6, yb * 1e6, "k:", label="exact")
        ax[2].set(xlabel="streaming u2 (um/s)", title="(c) Eulerian streaming")
        ax[2].legend(fontsize=8)
        fig.suptitle(f"{case}: ANSYS Fluent second-order forces and streaming (not an imposed flow)", fontsize=10)
        fig.tight_layout()
        fig.savefig(out / f"streaming_{case}.png", dpi=150)
    except Exception as e:  # noqa: BLE001
        print("plot skipped:", e)
    print(json.dumps(res, indent=1))
    return res


if __name__ == "__main__":
    for c in sys.argv[1:]:
        analyze(c)
