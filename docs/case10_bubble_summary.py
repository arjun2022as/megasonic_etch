#!/usr/bin/env python3
"""Numbers for the Case 10 report that come from the corrected 15 deg bubble rerun (run_case10_bubbles.py), plus the
slide-by-slide PPT change table that uses them. Writes results_1d/case10_bubbles_summary.json (read by
docs/make_case10_report.js).

    python docs/case10_bubble_summary.py
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
from run_case8 import grow  # noqa: E402

ONE = HERE / "results_1d"
rd = lambda p: list(csv.DictReader(open(ONE / p, newline="")))  # noqa: E731


def curve(rows, lab):
    t = [r for r in rows if r["condition"] == lab]
    Rs = np.array([float(r["recess_nm"]) for r in t])
    ers = np.array([float(r["er_bottom_nm_min"]) for r in t])
    return t, Rs, ers


old = rd("case8_bottom_vs_recess.csv")
new = rd("case10_bubbles_comb.csv")
few = {r["condition"]: r for r in rd("case10_bubbles_fewseeds.csv")}
lab_new = new[0]["condition"]
res = {}
for key, rows, lab in (("none", old, "no sound"), ("real90", old, "vertical 90 deg, real MegPie (33 of 200 ms)"),
                       ("cont90", old, "vertical 90 deg, continuous"), ("old15", old, "horizontal 15 deg, continuous"),
                       ("new15", new, lab_new)):
    t, Rs, ers = curve(rows, lab)
    res[key] = dict(r0=float(t[0]["er_bottom_nm_min"]), r300=float(t[-1]["er_bottom_nm_min"]), cyc0=float(t[0]["period_ms"]),
                    cyc300=float(t[-1]["period_ms"]), b2=grow(0.0, 120, Rs, ers), b2_5=grow(5.0, 120, Rs, ers),
                    r10=float([r for r in t if r["recess_nm"] in ("10", "10.0")][0]["er_bottom_nm_min"]))
f_none = float(few["no sound"]["er_bottom_nm_min"])
f_old = float([v for k, v in few.items() if k.startswith("15 deg OLD")][0]["er_bottom_nm_min"])
f_new = float([v for k, v in few.items() if k.startswith("15 deg CORRECTED")][0]["er_bottom_nm_min"])
c_none = float(few["no sound"]["period_ms"])
c_new = float([v for k, v in few.items() if k.startswith("15 deg CORRECTED")][0]["period_ms"])
n, o, c, v90 = res["none"], res["old15"], res["new15"], res["cont90"]

table = [
    ["Quantity (1D bubble cycle)", "No sound", "15° OLD (closure, 43×)", "15° CORRECTED (Case 10 mouth)"],
    ["Few seeds (start 100×), flat walls: bottom etch", f"{f_none:.2f} nm/min", f"{f_old:.2f} nm/min", f"{f_new:.2f} nm/min"],
    ["Few seeds: cycle", f"{c_none:.1f} ms", f"{float([v for k, v in few.items() if k.startswith('15 deg OLD')][0]['period_ms']):.1f} ms", f"{c_new:.1f} ms"],
    ["Seeds (start 13.9×), comb: bottom etch at recess 0 / 10 / 300 nm", f"{n['r0']:.2f} / {n['r10']:.1f} / {n['r300']:.1f}",
     f"{o['r0']:.2f} / {o['r10']:.1f} / {o['r300']:.1f}", f"{c['r0']:.2f} / {c['r10']:.1f} / {c['r300']:.1f}"],
    ["Seeds, comb: cycle at recess 0 / 300 nm", f"{n['cyc0']:.1f} / {n['cyc300']:.1f} ms", f"{o['cyc0']:.1f} / {o['cyc300']:.1f} ms",
     f"{c['cyc0']:.1f} / {c['cyc300']:.1f} ms"],
    ["Seeds, comb: bottom recess after 2 min from flat walls", f"{n['b2']:.1f} nm", f"{o['b2']:.1f} nm", f"{c['b2']:.1f} nm"],
    ["Seeds, comb: same, from a 5 nm start", f"{n['b2_5']:.0f} nm", f"{o['b2_5']:.0f} nm", f"{c['b2_5']:.0f} nm"],
]
d_few = 100 * (f_new / f_none - 1)
d_b2 = 100 * (c["b2"] / n["b2"] - 1)
reading = (f"with the solved mouth, 15° gives {f_new:.2f} nm/min for few seeds against {f_none:.2f} with no sound "
           f"({d_few:+.1f} %), and {c['b2']:.1f} nm of comb bottom recess in 2 minutes against {n['b2']:.1f} nm "
           f"({d_b2:+.1f} %; 90° continuous {v90['b2']:.1f} nm). The 15° advantage for few seeds (54.5) and its penalty on comb "
           f"walls (253 nm) both disappear: they were two faces of the same closure artefact. What remains of 15° is the small "
           f"in-slit plug pulsation, the same as 90° continuous within its p_wall (0.49 vs 0.458 MPa).")
headline = f"few seeds {f_new:.1f} nm/min (no sound {f_none:.1f}), comb {c['b2']:.0f} nm in 2 min (no sound {n['b2']:.0f})"

ppt = [
    ["Slide", "Now says", "Change to", "Why"],
    ["4", "Title box \"Taylor–Aries dispersion\"", "\"Taylor–Aris dispersion\"", "spelling"],
    ["4", "\"Film mixing: D_osc = u_t²/2ω = 7.7×10⁻⁹ m²/s ≈ D_H₂\"",
     "\"Closure D_osc = u_t²/2ω = 7.7×10⁻⁹ m²/s, only where the liquid is sheared (0.39–1.79 µm). Case 10 (ANSYS, resolved): no added vertical transport, D_eff/D = 1.000\"",
     "the closure counted the rigid slide as mixing (Part C)"],
    ["4", "\"Levich with D + D_osc / Mouth H₂ falls / k_m ∝ (D + D_osc)^⅔ → ×1.48 | 63× → 43× (Fluent 42–43×)\"",
     "\"Mouth H₂ stays: ANSYS Case 10 63.37× → 63.37× (−0.001 %). Old 43× withdrawn (closure over the whole 54 µm film; the old Fluent 42–43× had the same closure built in)\"",
     "from the simulation: first-row H₂, R15_flat"],
    ["4", "Caption: \"... speed and D_osc/D (right panels) are strong above the wafer ...\"",
     "\"... the D_osc/D panel shows the old closure value, not real mixing; Case 10 measured D_eff/D = 1.000\" (or replace the image by the Case 10 D_eff panel)",
     "the image is the closure field"],
    ["4", "Banner \"Fluent imposes the Stokes-layer oscillation and solves its mixing; ... (≈60 µm/s est.)\"",
     "\"Case 10: Fluent resolves the 1 MHz oscillation (Navier–Stokes). Stokes layer within 1 % of theory; the sound adds no vertical H₂ transport. Steady streaming ≈46 µm/s (3u_t²/4c) is not part of this result.\"",
     "Fluent did not solve the mixing before; 46 µm/s is the formula value"],
    ["5", "\"Taylor–Aries D_osc: two limits\"", "\"Taylor–Aris D_osc: two limits\"", "spelling"],
    ["5", "\"... At 90° u_t = 0, so D_osc = 0 in both limits. Case 10 (ANSYS) solves the real value.\"",
     "add: \"Case 10 (ANSYS) result: gain × 1.0000, mouth 63.37× at 90° and 15° – below even the 'least' limit, because a sideways shear cannot lift H₂ that varies only with height (Watson 1983)\"",
     "the runs are done"],
    ["5", "Banner \"... stirring only the 0.39–1.79 µm Stokes layer gives the least (63× → 62–63×)\"",
     "append: \"; ANSYS: no change at all (63.37×)\"", "from the simulation"],
    ["7", "Title \"Horizontal with bubbles: a slower plug cuts both ways\"",
     "\"Horizontal with bubbles: same as no sound once the mouth is solved (Case 10)\"", "the 15° effects were the closure"],
    ["7", "\"−19 to −26 % plug growth (e.g. 151 → 115 µm/s), ANSYS\"",
     "\"≈ no sound (143–183 µm/s): the old 15° plug runs used the closure mouth 43×\"", "inferred from Case 10"],
    ["7", "\"68 ms cycle, up from 48.6 ms (1D) | From 1234.567/min to 882.35/min\"",
     f"\"{c['cyc0']:.1f} ms cycle (no sound {n['cyc0']:.1f} ms) | refills ≈ {60000 / n['cyc0']:.0f} → {60000 / c['cyc0']:.0f} per min\"",
     "1D rerun with the solved mouth"],
    ["7", "\"Few seeds ... (~20 nm radius) ... Bottom 28.7 → 54.5 nm/min\"",
     f"\"Few seeds (start ≈100×, ~13 nm radius): bottom {f_none:.1f} → {f_new:.1f} nm/min (no gain)\"", "1D rerun; 13 nm from Laplace"],
    ["7", "\"Seeds present, comb walls ... Bottom recess in 2 min 312 → 253 nm (−19 %)\"",
     f"\"Bottom recess in 2 min {n['b2']:.0f} → {c['b2']:.0f} nm ({d_b2:+.1f} %)\"", "1D rerun"],
    ["7", "Banner \"... while the mouth is still 42–43×\"", "\"The plug surface stays at 13.9× and the mouth at 63× with or without sound\"", "from the simulation"],
    ["9", "\"ξ (shear) = 0.16 × 1.856 × 54×10⁻⁶ / 1555 ≈ 10 nm\"", "\"ξ (up-down) = 0.16 × 1.856 × 54×10⁻⁶ / 1551 ≈ 10 nm\"",
     "it is a squeeze, not a shear; c = 1551"],
    ["9", "\"... no shear thinning or D_osc happens here\" and \"ξ (shear) = 50nm At 15° ... neighbouring regions move at different moments and that makes sure of the renewal and mixing (D_osc)\"",
     "\"... no shear and no D_osc here.\" and \"At 15° the liquid slides ±49 nm, but neighbouring regions move almost together (0.22° per 1 µm pitch); only the 0.39 µm Stokes layer is sheared, and Case 10 shows even that adds no vertical H₂ transport.\"",
     "0.22° per pitch; the only shear is with height, in the Stokes layer"],
    ["9", "\"Even counting u_n: u_n²/2ω = 4×10⁻¹¹ m²/s = 0.4 % of D_H₂ | Mouth stays at 63×\"",
     "\"... = 0.4 % of D_H₂ (upper bound; really zero, no shear) | Mouth stays at 63× (ANSYS R90: 63.37×, D_eff/D = 1.000)\"", "from the simulation"],
    ["10", "\"ξ = ... / (983 × 1555²) ≈ 1.9 nm\"", "\"... / (983 × 1551²) ≈ 1.9 nm\"", "c = 1551 m/s (value unchanged)"],
    ["10", "Banner \"Sound can renew liquid above the mouth, never inside: ...\"",
     "\"Sound cannot renew the liquid inside the slit, and Case 10 shows it does not renew the film above the mouth either: the in-slit +59× and bottom/top stay put\"",
     "from the simulation"],
    ["11", "\"The H2 saturation in the slit drops in the 15-degree condition, So the plug growth goes down – ... etch rate falls.\"",
     "\"Case 10 shows the 15° mouth does not drop (63.37×), so the plug grows as fast as with no sound and the cycle is unchanged.\"",
     "from the simulation"],
    ["11", "\"bottom/top after 2 minutes is about 0.43 at 15°, against 0.53 with no sound or 90°\"",
     f"\"bottom/top after 2 minutes ≈ {c['b2'] / (2 * 294):.2f} at 15°, {n['b2'] / (2 * 294):.2f} with no sound (top ≈ 294 nm/min)\"",
     "1D rerun"],
    ["11", "\"Few seeds: 15° improves it (bottom 54.5 against 28.7 nm/min).\"",
     f"\"Few seeds: 15° the same as no sound ({f_new:.1f} against {f_none:.1f} nm/min).\"", "1D rerun"],
    ["12", "Row \"Film mixing D_osc\": 0 | 7.7×10⁻⁹ | 0",
     "0 | 7.7×10⁻⁹ closure, skin only; ANSYS: none | 0", "from the simulation"],
    ["12", "Row \"Mouth / floor H₂\": 63×/121× | 43×/102× | 63×/121×", "63×/121× in all three (ANSYS Case 10)", "from the simulation"],
    ["12", "Row \"Plug growth (Fluent)\": ... | 111–137 (−19 to −26 %) | ...", "15°: ≈ no sound (old 111–137 used the closure)", "inferred"],
    ["12", "Row \"Cycle, flat walls\": 48.6 | 68.1 | 48.6 ms", f"15°: {c['cyc0']:.1f} ms", "1D rerun"],
    ["12", "Row \"Bottom etch, few seeds\": 28.7 | 54.5 | 28.85", f"15°: {f_new:.1f} nm/min", "1D rerun"],
    ["12", "Row \"Comb bottom in 2 min, seeds\": 311.7 | 253.3 | 311.7", f"15°: {c['b2']:.1f} nm", "1D rerun"],
    ["12", "Banner \"Only horizontal changes anything, and only above the mouth – ...\"",
     "\"With the mouth solved (Case 10), no orientation changes the H₂ or the bottom; only the levers do\"", "from the simulation"],
    ["15", "\"... 15° mixes the film but cuts both ways.\"", "\"... 15° does not mix the film either (Case 10: mouth 63.37× with and without sound).\"",
     "from the simulation"],
]
out = dict(headline=headline, few15=f"{f_new:.1f}", comb15=f"{c['b2']:.1f}", cyc15=f"{c['cyc0']:.1f}", table=table,
           reading=reading, ppt=ppt, res=res, few=dict(none=f_none, old=f_old, new=f_new))
(ONE / "case10_bubbles_summary.json").write_text(json.dumps(out, indent=1), encoding="utf8")
print(headline)
print(reading)
for r in table:
    print(" | ".join(r))
