#!/usr/bin/env python3
"""Case 10 consequence for the bubble results: redo the 15 deg bubble numbers with the mouth H2 that Case 10 SOLVED.

Case 10 (resolved oscillating flow, ANSYS Fluent) found that 15 deg sound leaves the mouth H2 unchanged (64.15x with and
without sound in the 10 um cell; the 1D no-sound mouth 63x stands). The old 15 deg inputs used the closure mouth 43x
(cases.csv A_f1_I2_t15). Here the 15 deg runs use the no-sound mouth (M0_none) and keep everything else the same:
the in-slit plug pulsation/pumping at 15 deg (p_wall-driven, a separate in-slit mechanism, not the film closure).

    python run_case10_bubbles.py      # ~10 min on the laptop

  few seeds (bubbles start at 100x), flat walls, as run_plug.py (t_end 0.3 s): none / 15 deg old / 15 deg corrected
  seeds (bubbles start at 13.9x), comb walls, bottom etch vs recess, as run_case8.py: 15 deg corrected
Writes results_1d/case10_bubbles_fewseeds.csv, case10_bubbles_comb.csv and prints the 2-minute start-up recess.
ASSUMED as in cases 4 and 8. Imposed in-slit pulsation + modelled pumping; mouth from Case 10 (resolved).
"""
import csv

from etchsim import plug as PL
from run_case8 import RECESS_NM, grow, read, save
from run_plug import mouth

import numpy as np


def main():
    m0, m15_old = mouth("M0_none"), mouth("A_f1_I2_t15")
    few = []
    for label, surf, theta in (("no sound", m0, None), ("15 deg OLD (closure mouth 43x)", m15_old, 15.0),
                               ("15 deg CORRECTED (Case 10 mouth = no sound)", m0, 15.0)):
        pump = PL.pump_fn(1e6, 2.0, theta) if theta else None
        sm = PL.summarise(PL.simulate(surf, pump, t_end=0.3, s_nuc=100.0))
        few.append(dict(condition=label, mouth_h2_x=round(surf["H2"] / 0.70, 2),
                        er_bottom_nm_min=round(sm["er_bottom_nm_min"], 2), period_ms=round(sm["period_ms"], 2),
                        uniformity=round(sm["uniformity"], 4)))
        print(few[-1], flush=True)
    save("case10_bubbles_fewseeds.csv", few)

    rows = []
    kw = dict(sound=PL.pulsation(1e6, 2.0, 15.0), rect=True, xi_vent=True)
    for R in RECESS_NM:
        sm = PL.summarise(PL.simulate(m0, t_end=0.2, s_nuc=PL.S_PLUG, recess=R * 1e-9, **kw))
        rows.append(dict(condition="horizontal 15 deg CORRECTED (Case 10 mouth), continuous", recess_nm=R,
                         er_bottom_nm_min=round(sm["er_bottom_nm_min"], 2), er_top_nm_min=round(sm["er_top_nm_min"], 2),
                         period_ms=round(sm["period_ms"], 2)))
        print(rows[-1], flush=True)
        save("case10_bubbles_comb.csv", rows)

    old = read("case8_bottom_vs_recess.csv")
    allrows = old + [{k: str(v) for k, v in r.items()} for r in rows]
    for lab in sorted({r["condition"] for r in allrows}):
        t = [r for r in allrows if r["condition"] == lab]
        Rs = np.array([float(r["recess_nm"]) for r in t])
        ers = np.array([float(r["er_bottom_nm_min"]) for r in t])
        print(f"{lab:60s} 2-min bottom from 0 nm {grow(0.0, 120, Rs, ers):7.1f} nm, from 5 nm {grow(5.0, 120, Rs, ers):7.1f} nm,"
              f" cycle at R=0 {float(t[0]['period_ms']):6.1f} ms")


if __name__ == "__main__":
    main()
