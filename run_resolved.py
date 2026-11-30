#!/usr/bin/env python3
"""Case 10: RESOLVED megasonic oscillation over the slit (no D_osc closure), bubble-free.

    python run_resolved.py --case R15_flat --procs 4
    python run_resolved.py --case R15_flat --setup-only     # a few steps of each phase -> results/R15_flat_test
    python run_resolved.py --case R15_flat --plan-only      # print the plan (no Fluent)

Cell: one pitch (1 um), periodic left/right, the slit (flat or comb walls) and H of liquid above the wafer.
  top (y = H): velocity inlet u = G H + amp_t u_t sin(w (t - t0)), v = v_top(t); species held at the values of
               the no-sound Levich film at height H (outer film: plain D; the run checks that H2 is uniform along
               the wafer there, which is the condition for sound to have no effect above H).
  sound:       body force RHO u_t w cos(w (t - t0)) (tangential slip) and the compression mass source
               -(w p_wall / c^2) cos(w (t - t0)) (pressure antinode), see fluent2d/udf/resolved_extra.c.
Phases:
  B  no sound: the same quasi-steady TMAH transport as run_case.py (reaction + diffusion + migration, no D_osc).
     Rows of H2 flux are recorded at the end (baseline D_eff, = D_H2 if the solver and the measurement agree).
  S  sound on (sound cases only): 40 steps per acoustic period; SETTLE cycles, then MEASURE cycles sampled
     every 4 steps: cycle-averaged H2 flux and gradient per row -> D_eff(y), plus the closure D_osc for comparison.
Output in results/<case>/: rows_B_*.csv, rows_S_*.csv, mouth log, dump_*.csv, field_*.csv, summary.json.
Post-processing on the laptop: analyze_resolved.py.
"""
import argparse
import csv
import glob
import json
import math
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from fluent2d import api, mesh2d  # noqa: E402
from fluent2d.params import GAP, PHASE_B, header  # noqa: E402
from etchsim import acoustics as A  # noqa: E402
from etchsim import props as P  # noqa: E402
from run_case import MAX_EXTRA_BLOCKS, metrics, read_dumps  # noqa: E402
import analyze_resolved as AR  # noqa: E402

CASES_CSV = HERE / "cases_resolved.csv"
FLUID_ZONES = ("bulk", "slit", "pocket")
STEPS_PER_CYCLE, SAMPLE_EVERY, LOG_EVERY_CYCLES = 40, 4, 50
N_UDM = 19
# numerics test (--numerics-test, fix 2026-11-27): label, iterations per step, explicit momentum/pressure relaxation
# (None = Fluent default); riskiest last. Each runs NT_SETTLE + NT_MEASURE cycles and is scored against the exact
# Stokes layer (analyze_resolved.stokes_metrics). Pass: bulk amplitude within 1 %, wall shear within 3 % of exact.
NUMERICS = [("C10", 10, None), ("C40", 40, None), ("C100", 100, None), ("C20_relax1", 20, 1.0)]
NT_SETTLE, NT_MEASURE = 5, 5
PASS_BULK, PASS_SHEAR = 0.01, 0.03     # bulk judged against bdf2_amp(spc), not 1 (review 2026-11-27)


def bdf2_amp(spc):
    """amplitude a perfectly converged 2nd-order implicit (BDF2) step gives a forced oscillation: 0.9919 at 40
    steps per cycle, 0.9980 at 80 (|i w dt / (3 - 4 z^-1 + z^-2)/2|, z = e^(i w dt))"""
    wdt = 2 * math.pi / spc
    z = complex(math.cos(wdt), math.sin(wdt))
    return abs(1j * wdt / ((3 - 4 / z + 1 / z ** 2) / 2))


def stokes_pass(sc, spc):
    return (abs(sc["bulk"] / bdf2_amp(spc) - 1) < PASS_BULK and abs(sc["wall_shear"] - 1) < PASS_SHEAR)


def load(name, path):
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            if r["case"] == name:
                return r
    raise SystemExit(f"case {name} not in {path}")


def top_values(H):
    """Species at height H in the no-sound Levich film: c(H) = c_b + (c_s - c_b)(1 - k H / D) (near-wall profile is
    linear: the spin flow's convection is negligible below ~10 um, Pe = 0.51 Om^1.5 nu^-0.5 H^3 / D ~ 0.014).
    c_s = mouth (wafer-level) values of the no-sound 1D model (cases.csv, M0_none)."""
    m0 = load("M0_none", HERE / "cases.csv")
    cs = {"OH": float(m0["c_oh_surf"]), "SIL": float(m0["c_sil_surf"]), "H2": float(m0["c_h2_surf"])}
    cb = {"OH": P.C_BULK, "SIL": 0.0, "H2": 0.0}
    om = P.omega_spin()
    out = {}
    for k in ("OH", "SIL", "H2"):
        km = P.levich_km(P.D[k], om)
        out[k] = cb[k] + (cs[k] - cb[k]) * (1 - km * H / P.D[k])
    return out, cs


def plan(row):
    f = float(row["f_MHz"]) * 1e6 or 1e6
    I = float(row["I_W_cm2"])
    theta = float(row["theta_deg"])
    H = float(row["H_um"]) * 1e-6
    recess = float(row["recess_nm"]) * 1e-9
    om = 2 * math.pi * f
    if I > 0:
        wv = A.wall_velocities(I, theta)
        u_t = wv["u_t"] if int(row["slip"]) else 0.0
        p_wall = wv["p_wall"] if int(row["compress"]) else 0.0
    else:
        u_t = p_wall = 0.0
    tops, cs = top_values(H)
    refine = float(row.get("refine") or 1)
    spc = int(row.get("steps_per_cycle") or STEPS_PER_CYCLE)
    p = dict(refine=refine, spc=spc, sample_every=max(1, spc // 10),case=row["case"], f=f, I=I, theta=theta, omega=om, u_t=u_t, p_wall=p_wall, H=H, recess=recess,
             G=P.omega_spin() * P.R_PROBE / GAP, gap=GAP, c_top=tops, c_mouth_1d=cs, sound=u_t > 0 or p_wall > 0,
             settle_cycles=int(row["settle_cycles"]), measure_cycles=int(row["measure_cycles"]),
             iters=int(row["iters"]), iters_B=20, dt=1 / (spc * f),
             delta=A.stokes_delta(f), er_ref=P.ER_REF, order=P.ORDER_OH, migration=1, osc_scale=1.0,
             pump=dict(D={k: 0.0 for k in ("OH", "SIL", "H2", "TMA")}),
             mesh=dict(W=P.W_SLIT, L=P.L_SLIT, layer=P.LAYER, recess=recess, pitch=P.PITCH, H=H, dx=5e-9 / refine,
                       dy=10e-9 / refine, dy_top=5e-9 / refine, ratio=1.1, bubble_top=0.0, bubble_len=0.0))
    return p


def mesh_args(p, out):
    m = p["mesh"]
    return ["--W", str(m["W"]), "--L", str(m["L"]), "--layer", str(m["layer"]), "--recess", str(m["recess"]),
            "--pitch", str(m["pitch"]), "--H", str(m["H"]), "--dx", str(m["dx"]), "--dy", str(m["dy"]),
            "--dy-top", str(m["dy_top"]), "--ratio", str(m["ratio"]), "--periodic-sides", "-o", str(out)]


def pin_top(p):
    """Top row held at the no-sound film values at the height of its centroids (fix 2026-11-27: Fluent did not apply
    the inlet's UDS Specified Value as a Dirichlet condition). Penalty rate 100 D_BASE / h_top^2."""
    mi = p["mesh_info"]
    p["H_bc"] = mi["y_top_cell"]
    p["c_top"], _ = top_values(p["H_bc"])
    p["top_pin_k"] = 100.0 * max(P.D[k] for k in ("OH", "SIL", "H2")) / mi["h_top_cell"] ** 2


def production(er_nm_min):
    """H2 made per second in one pitch [mol/s per m depth]: 2 H2 per Si, both walls of every poly layer
    (same formula as analyze_resolved.production x pitch)"""
    n_poly = round(P.L_SLIT / P.LAYER) // 2
    return 2 * er_nm_min / 6e10 * P.RHO_SI / P.M_SI * (2 * n_poly * P.LAYER)


def header_resolved(p):
    extra = dict(U_T=p["u_t"], P_WALL=p["p_wall"], C_SOUND_L=P.C_SOUND, ROW1_Y=p["mesh"]["dy_top"],
                 DY_SLIT=p["mesh"]["dy"], TOP_ID=mesh2d.TOP_ID, TOP_PIN_K=p["top_pin_k"],
                 PIN_C_OH=p["c_top"]["OH"], PIN_C_SIL=p["c_top"]["SIL"], PIN_C_H2=p["c_top"]["H2"],
                 G_SPIN=p["G"])
    return header(p) + "".join(f"#define {k} {v:.12g}\n" for k, v in extra.items())


def expressions(p, t0, amp_t, amp_n):
    w = "{:.12g}".format
    u = f"{w(p['G'] * p['H'])} [m/s]"
    if amp_t and p["u_t"] > 0:
        u += f" + {w(p['u_t'])} [m/s] * sin({w(p['omega'])} [s^-1] * (t - {w(t0)} [s]))"
    v = "0 [m/s]"
    if amp_n and p["p_wall"] > 0:
        v = f"-{w(p['v_top_amp'])} [m/s] * cos({w(p['omega'])} [s^-1] * (t - {w(t0)} [s]))"
    return u, v


def solver_methods(solver, s):
    """Explicit numerics (independent review 2026-11-26): the default SIMPLE with low under-relaxation barely
    converges a step whose viscous number nu dt / dy^2 is ~470 (each step is a near-steady Stokes solve); first-order
    upwind on the scalars would add numerical lateral diffusion ~u dx / 2 = 8 % of D_H2. So: Coupled pressure-velocity,
    second-order upwind for momentum, pressure second order, and every scalar; logged for the report."""
    meth = s.solution.methods
    api.first_ok("p-v coupling = Coupled",
                 lambda: api.setv(meth.p_v_coupling.flow_scheme, "Coupled"),
                 lambda: api.tui(solver, "/solve/set/p-v-coupling 24"))
    def scheme_map():                     # 24.1: methods.discretization_scheme (from the 2026-11-26 traceback)
        for name in ("discretization_scheme", "spatial_discretization"):
            try:
                obj = getattr(meth, name)
                return obj.discretization_scheme if name == "spatial_discretization" else obj
            except AttributeError:
                continue
        raise AttributeError("no discretization_scheme under solution.methods")

    def want(k, cur):
        return "second-order" if k == "pressure" else "second-order-upwind" if (k == "mom" or k.startswith("uds")) else cur

    def whole_map():
        ds = scheme_map()
        api.setv(ds, {k: want(k, v) for k, v in ds.get_state().items()})

    def per_key():
        ds = scheme_map()
        for k, v in ds.get_state().items():
            if want(k, v) != v:
                api.setv(ds[k], want(k, v))

    try:
        api.log("discretization BEFORE:", scheme_map().get_state())
        api.first_ok("second-order schemes", whole_map, per_key)
    except Exception as e:  # noqa: BLE001  (not fatal: the actual schemes are logged and reported)
        api.log("WARNING: could not set the schemes; running with Fluent's defaults:", e)
    try:
        api.log("discretization AFTER:", scheme_map().get_state())
        api.log("p-v coupling AFTER:", meth.p_v_coupling.get_state())
    except Exception as e:  # noqa: BLE001
        api.log("methods state not readable:", e)


def set_relax(s, value):
    """explicit momentum and pressure relaxation of the Coupled solver (None: leave as is); state logged"""
    pv = api.pick(s.solution.controls, "p_v_controls", "pressure_velocity_coupling_controls")
    if value is not None:
        for name in ("explicit_momentum_under_relaxation", "explicit_pressure_under_relaxation"):
            try:
                api.setv(getattr(pv, name), value)
            except Exception as e:  # noqa: BLE001
                api.log(f"WARNING: {name} not set: {e}")
    try:
        api.log("p-v controls:", pv.get_state())
    except Exception as e:  # noqa: BLE001
        api.log("p-v controls not readable:", e)


def score_rows(out, prefix, p):
    rows = AR.read_csvs(out, f"{prefix}[0-9]*.csv")
    return AR.stokes_metrics(rows, p["u_t"], p["delta"], p["H"])


def numerics_test(solver, s, p, out, rc, ne, t_sim):
    """sound on exactly as in production (oscillating top u, compression outflow v_top, same t0), then each
    NUMERICS setting in turn: settle, measure, score against the exact Stokes layer"""
    res = []
    u1, v1 = expressions(p, t_sim, 1, 1)
    ne["u_top"] = {"definition": u1}
    ne["v_top"] = {"definition": v1}
    api.on_demand(solver, "sound_on")
    api.setv(rc.time_step_size, p["dt"])
    spc, se = p["spc"], p["sample_every"]
    for label, iters, relax in NUMERICS:
        try:
            set_relax(s, relax)
        except Exception as e:  # noqa: BLE001
            api.log(f"WARNING: relaxation controls not found ({e}); {label} runs with the current ones")
        t_w = time.time()
        api.iterate(solver, NT_SETTLE * spc, iters)
        api.on_demand(solver, "start_rows")
        for _ in range(NT_MEASURE * spc // se):
            api.iterate(solver, se, iters)
            api.on_demand(solver, "acc_rows")
        api.on_demand(solver, "dump_rows")
        collect(out, "rows_[0-9]*.csv", f"rows_N{label}_")
        sc = score_rows(out, f"rows_N{label}_", p)
        sec = (time.time() - t_w) / ((NT_SETTLE + NT_MEASURE) * spc)
        ok = stokes_pass(sc, spc)
        res.append(dict(label=label, iters=iters, relax=relax, s_per_step=sec, passed=ok, **sc))
        api.log(f"NUMERICS {label}: bulk/u_t {sc['bulk']:.4f} (converged BDF2 {bdf2_amp(spc):.4f}), wall shear/exact {sc['wall_shear']:.4f}, "
                f"1 % layer/exact {sc['layer']:.4f}, profile err {sc['profile_err']:.4f}, {sec:.2f} s/step "
                f"-> {'PASS' if ok else 'fail'}")
        (out / "numerics_test.json").write_text(json.dumps(res, indent=1))
    api.on_demand(solver, "sound_off")
    return res


def collect(out, pattern, new_prefix):
    """rename the per-process files of the last dump (rows_<id>.csv -> rows_B_<id>.csv)"""
    for fn in glob.glob(str(out / pattern)):
        q = Path(fn)
        q.replace(q.with_name(new_prefix + q.name.split("_", 1)[1]))


def mouth_now(out, full=False):
    """first-row mean and slit-top c_H2; with full=True also the H2 leaving through the pinned top row
    [mol/s per m] and the top row's mean c_H2"""
    s_row = l_row = s_slit = n_slit = out_h2 = s_top = v_top = 0.0
    for fn in glob.glob(str(out / "mouth_*.csv")):
        with open(fn, newline="") as f:
            r = next(csv.DictReader(f))
        s_row += float(r["s_row"]); l_row += float(r["l_row"])
        s_slit += float(r["s_slit"]); n_slit += float(r["n_slit"])
        out_h2 += float(r["out_h2"]); s_top += float(r["s_top"]); v_top += float(r["v_top"])
    res = (s_row / l_row if l_row else float("nan"), s_slit / n_slit if n_slit else float("nan"))
    return res + (out_h2, s_top / v_top if v_top else float("nan"), v_top) if full else res


def couette_check(out, prefix, G, H, margin=0.5e-6):
    """steady spin shear in the column farthest from the slit vs the exact G y, for margin < y < H - margin
    (cross-check 2026-11-30). Returns the largest |u / (G y) - 1| and the height where it occurs."""
    rows = AR.read_csvs(out, f"{prefix}[0-9]*.csv")
    if not rows:
        return float("nan"), float("nan")
    xs = sorted({round(r["x"] * 1e12) for r in rows})
    xb = xs[0]
    worst, y_worst = 0.0, float("nan")
    for r in rows:
        if round(r["x"] * 1e12) == xb and margin < r["y"] < H - margin:
            e = abs(r["u"] / (G * r["y"]) - 1.0)
            if e > worst:
                worst, y_worst = e, r["y"]
    return worst, y_worst


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--case", required=True)
    ap.add_argument("--procs", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", 4)))
    ap.add_argument("--setup-only", action="store_true")
    ap.add_argument("--plan-only", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--numerics-test", action="store_true",
                    help="full phase B (checks the top fix), then the NUMERICS settings with sound; no phase S")
    ap.add_argument("--iters", type=int, help="iterations per sound step (overrides cases_resolved.csv)")
    ap.add_argument("--relax", type=float, help="explicit momentum/pressure relaxation of the Coupled solver")
    a = ap.parse_args()

    p = plan(load(a.case, CASES_CSV))
    if a.iters:
        p["iters"] = a.iters
    p["relax"] = a.relax
    tag = "_test" if a.setup_only else "_numerics" if a.numerics_test else ""
    out = (HERE / "results" / f"{a.case}{tag}").resolve()
    msh = out / f"{a.case}.msh"
    if a.plan_only:
        api.log("plan", json.dumps(p, indent=1, default=str))
        return
    if a.numerics_test and not p["u_t"] > 0:
        raise SystemExit("--numerics-test needs a case with tangential slip (u_t > 0), e.g. R15_flat")
    if (out / "summary.json").exists() and not (a.force or a.setup_only):
        raise SystemExit(f"{out} already has a finished run; use --force")
    out.mkdir(parents=True, exist_ok=True)
    for old in [*out.glob("dump_*.csv"), *out.glob("field_*.csv"), *out.glob("rows_*.csv"), *out.glob("mouth_*.csv")]:
        old.unlink()
    p["mesh_info"] = mesh2d.main(mesh_args(p, msh))
    pin_top(p)
    # compression: all the liquid in the cell is squeezed, the same volume leaves through the top
    p["v_top_amp"] = (p["omega"] * p["p_wall"] * p["mesh_info"]["liquid_area"]
                      / (P.RHO_L * P.C_SOUND ** 2 * P.PITCH))
    api.log("case", a.case, json.dumps({k: v for k, v in p.items() if k not in ("mesh_info",)}, indent=1, default=str))
    src = (HERE / "fluent2d" / "udf" / "etch.c").read_text()
    inc = '#include "etch_params.h"'
    extra_c = (HERE / "fluent2d" / "udf" / "resolved_extra.c").read_text()
    (out / "etch.c").write_text(src.replace(inc, f"/* ---- inlined parameters ---- */\n{header_resolved(p)}\n")
                                + "\n" + extra_c)

    solver = api.launch(a.procs, out)
    t0_wall = time.time()
    try:
        s = api.settings(solver)
        try:
            api.tui(solver, '/file/start-transcript "transcript.txt"')
        except Exception as e:  # noqa: BLE001
            api.log("transcript not started:", e)
        api.first_ok("read mesh", lambda: s.file.read_mesh(file_name=msh.name),
                     lambda: s.file.read(file_type="mesh", file_name=msh.name))
        api.make_periodic(solver, "left", "right")
        api.first_ok("transient", lambda: api.setv(api.pick(s.setup.general.solver, "time"), "unsteady-2nd-order"))
        api.first_ok("laminar", lambda: api.setv(api.pick(s.setup.models.viscous, "model"), "laminar"))
        fl = s.setup.materials.fluid
        mat = list(fl.get_object_names())[0]
        api.first_ok(f"liquid properties on {mat}",
                     lambda: (api.setv(fl[mat].density.option, "constant"), api.setv(fl[mat].density.value, P.RHO_L),
                              api.setv(fl[mat].viscosity.option, "constant"),
                              api.setv(fl[mat].viscosity.value, P.MU_L)))
        api.user_memory(solver, N_UDM)
        api.compile_load_udf(solver, out)
        api.user_scalars(solver, 3, f"uds_flux::{api.UDF_LIB}")
        solver_methods(solver, s)
        try:
            set_relax(s, a.relax)
        except Exception as e:  # noqa: BLE001
            if a.relax is not None:
                raise
            api.log("p-v controls not found (default relaxation kept):", e)
        api.first_ok("early initialization", lambda: s.solution.initialization.standard_initialize())
        d_base = max(P.D[k] for k in ("OH", "SIL", "H2"))
        api.uds_diffusivity(solver, mat, [P.RHO_L * d_base] * 3)
        zones = [z for z in FLUID_ZONES if z in p["mesh_info"]["cell_zones"]]
        api.cell_sources(solver, zones, {0: f"src_oh::{api.UDF_LIB}", 1: f"src_sil::{api.UDF_LIB}",
                                         2: f"src_h2::{api.UDF_LIB}"})
        api.cell_sources_named(solver, zones, {"mass": f"mass_src::{api.UDF_LIB}",
                                               "x-momentum": f"xmom_src::{api.UDF_LIB}"})
        ne = s.setup.named_expressions
        u0, v0 = expressions(p, 0.0, 0, 0)
        ne["u_top"] = {"definition": u0}
        ne["v_top"] = {"definition": v0}
        api.set_inlet_components(s, "top", "u_top", "v_top")
        phi = [p["c_top"][k] / P.RHO_L for k in ("OH", "SIL", "H2")]
        api.uds_values(solver, "velocity_inlet", "top", phi)
        rd = s.solution.monitor.residual.equations
        for n_ in rd.get_object_names():
            try:
                api.setv(rd[n_].absolute_criteria, 1e-8)
            except Exception:  # noqa: BLE001
                pass
        ini = s.solution.initialization
        api.first_ok("standard initialization", lambda: ini.standard_initialize(), lambda: ini.initialize())
        for i, v in enumerate(phi):
            api.patch_uds(solver, p["mesh_info"]["cell_zones"], i, v)
        api.on_demand(solver, "init_poly_area")
        api.on_demand(solver, "init_couette")       # exact steady spin shear from the start (cross-check 2026-11-30)
        rc = s.solution.run_calculation.transient_controls

        # ---------------- phase B: no sound, quasi-steady
        hist, t_sim = [], 0.0
        p["settled_B"] = True

        def stages():
            yield from PHASE_B
            for _ in range(0 if a.setup_only else MAX_EXTRA_BLOCKS):
                h0, h1 = hist[-2], hist[-1]
                if (abs(h1["uniformity"] - h0["uniformity"]) < 1e-4
                        and abs(h1["c_oh_bottom"] - h0["c_oh_bottom"]) < 1e-4 * max(abs(h1["c_oh_bottom"]), 1.0)
                        and abs(h1["c_sil_bottom"] - h0["c_sil_bottom"]) < 5e-4 * max(abs(h1["c_sil_bottom"]), 1.0)
                        and abs(h1["c_h2_mouth"] - h0["c_h2_mouth"]) < 1e-4 * max(abs(h1["c_h2_mouth"]), 1.0)
                        and abs(h1["out_over_made"] - 1.0) < 5e-3 and abs(h1["top_err"]) < 1e-3):
                    return
                yield 1e-3, 50
            api.log(f"WARNING: not settled after {MAX_EXTRA_BLOCKS} extra 50 ms blocks")
            p["settled_B"] = False

        for dt, n in stages():
            n = 2 if a.setup_only else n
            api.setv(rc.time_step_size, dt)
            api.iterate(solver, n, p["iters_B"])
            t_sim += dt * n
            api.on_demand(solver, "dump")
            api.on_demand(solver, "dump_mouth")
            m = metrics(*read_dumps(out))
            mrow, mslit, h2_out, c_toprow, v_toprow = mouth_now(out, full=True)
            v_expect = P.PITCH * p["mesh_info"]["h_top_cell"]
            if abs(v_toprow / v_expect - 1) > 1e-3:     # the pin must act on exactly the top row (zone-id check)
                raise RuntimeError(f"pinned volume {v_toprow:.6g} m2 != pitch x top cell {v_expect:.6g} m2")
            made = production(m["er_mean_nm_min"])
            hist.append(dict(t=t_sim, dt=dt, c_h2_mouth=mrow, c_h2_slit_top=mslit, h2_out=h2_out, h2_made=made,
                             out_over_made=h2_out / made if made else float("nan"),
                             top_err=c_toprow / p["c_top"]["H2"] - 1,
                             **{k: v for k, v in m.items() if k != "layers"}))
            api.log(f"phase B t = {t_sim:.4g} s: bottom/top {m['uniformity']:.5f}, H2 first-row mean {mrow:.3f} mM "
                    f"({mrow / P.H2_SAT:.2f}x), slit top {mslit:.3f} mM, c_SIL bottom {m['c_sil_bottom']:.1f}; "
                    f"H2 out/made {hist[-1]['out_over_made']:.4f}, top row {c_toprow:.4f} vs pin {p['c_top']['H2']:.4f} mM")
        # baseline rows (steady): a few samples with the same measurement
        api.on_demand(solver, "start_rows")
        api.setv(rc.time_step_size, 1e-4)
        for _ in range(2 if a.setup_only else 10):
            api.iterate(solver, 1, p["iters_B"])
            t_sim += 1e-4
            api.on_demand(solver, "acc_rows")
        api.on_demand(solver, "dump_rows")
        collect(out, "rows_[0-9]*.csv", "rows_B_")
        api.on_demand(solver, "dump_field")
        collect(out, "field_[0-9]*.csv", "field_B_")
        err, y_err = couette_check(out, "field_B_", p["G"], p["H"])
        p["couette_err_B"], p["couette_ok_B"] = err, bool(err < 0.01)
        api.log(f"phase B spin shear vs exact G y (far column): worst {100 * err:.3f} % at y = {y_err * 1e6:.2f} um "
                f"-> {'ok' if err < 0.01 else 'NOT CONVERGED'}")
        result_B = metrics(*read_dumps(out))
        api.first_ok("write case/data B", lambda: s.file.write(file_type="case-data", file_name=f"{a.case}-B.cas.h5"))

        # ---------------- phase S: sound on, resolved
        mouth_log, numerics = [], None
        if a.numerics_test:
            numerics = numerics_test(solver, s, p, out, rc, ne, t_sim)
        elif p["sound"]:
            t0 = t_sim            # sound_on stores Fluent's own flow time as t0 for the sources (same value)
            u1, v1 = expressions(p, t0, 1, 1)
            ne["u_top"] = {"definition": u1}
            ne["v_top"] = {"definition": v1}
            api.on_demand(solver, "sound_on")
            api.setv(rc.time_step_size, p["dt"])
            settle = 2 if a.setup_only else p["settle_cycles"]
            done = 0
            while done < settle:
                nc = min(LOG_EVERY_CYCLES, settle - done)
                api.iterate(solver, (1 if a.setup_only else nc * p["spc"]), p["iters"])
                done += nc
                api.on_demand(solver, "dump_mouth")
                mrow, mslit = mouth_now(out)
                mouth_log.append(dict(cycles=done, c_h2_row_mean=mrow, c_h2_slit_top=mslit))
                api.log(f"phase S settle: {done} cycles, H2 first-row mean {mrow:.3f} mM ({mrow / P.H2_SAT:.2f}x), "
                        f"slit top {mslit:.3f} mM (instantaneous)")
            api.on_demand(solver, "start_rows")
            se, spc = p["sample_every"], p["spc"]
            n_samples = 4 if a.setup_only else p["measure_cycles"] * spc // se
            for k in range(n_samples):
                api.iterate(solver, se, p["iters"])
                api.on_demand(solver, "acc_rows")
                if (k + 1) % (LOG_EVERY_CYCLES * spc // se) == 0:
                    api.on_demand(solver, "dump_mouth")
                    mrow, mslit = mouth_now(out)
                    mouth_log.append(dict(cycles=settle + (k + 1) * se // spc,
                                          c_h2_row_mean=mrow, c_h2_slit_top=mslit))
                    api.log(f"phase S measure: sample {k + 1}/{n_samples}, H2 first-row mean {mrow:.3f} mM, slit top {mslit:.3f} mM")
            api.on_demand(solver, "finish_avg")                        # closure D_osc, for comparison only
            api.on_demand(solver, "dump_rows")
            collect(out, "rows_[0-9]*.csv", "rows_S_")
            sc = score_rows(out, "rows_S_", p)
            p["stokes_metrics_S"] = sc
            api.log(f"phase S numerics: bulk/u_t {sc['bulk']:.4f}, wall shear/exact {sc['wall_shear']:.4f}, "
                    f"1 % layer/exact {sc['layer']:.4f}" + ("" if p["u_t"] > 0 else " (no slip: not applicable)"))
            p["stokes_pass_S"] = stokes_pass(sc, p["spc"]) if p["u_t"] > 0 else None
            # whole number of cycles since sound_on: the liquid is back where it started (displacement
            # (u_t/w)(1 - cos)), so this snapshot is phase-matched with field_B (review A2: compare spreads here,
            # not on cycle-averaged values, which a sliding field blurs)
            api.on_demand(solver, "dump_field")
            collect(out, "field_[0-9]*.csv", "field_S_")
            api.on_demand(solver, "clear_dosc")                        # closure value must not act on a restart
            api.on_demand(solver, "sound_off")
            api.first_ok("write case/data S",
                         lambda: s.file.write(file_type="case-data", file_name=f"{a.case}-S.cas.h5"))
        api.on_demand(solver, "report")
        api.on_demand(solver, "dump")
        m = metrics(*read_dumps(out))
        p.update(result_B={k: v for k, v in result_B.items() if k != "layers"},
                 result_end={k: v for k, v in m.items() if k != "layers"}, history_B=hist, mouth_log=mouth_log,
                 numerics_test=numerics,
                 valid=bool(p["settled_B"] and not a.setup_only and p.get("stokes_pass_S") is not False
                            and p.get("couette_ok_B", True)),
                 setup_only=a.setup_only, wall_s=time.time() - t0_wall)
        (out / "summary.json").write_text(json.dumps(p, indent=1, default=str))
        api.log("done", a.case, f"wall {p['wall_s'] / 3600:.2f} h")
    finally:
        solver.exit()


if __name__ == "__main__":
    main()
