#!/usr/bin/env python3
"""Set B1: Schlichting (F1) and normal (F3) second-order forces IN OUR MODEL, and what the steady streaming they drive
does to the H2 / OH- transport and the etch. Built on the Case 10 resolved cell (run_resolved.py), bubble-free.

    python run_streaming.py --case B1_R15_flat --procs 4
    python run_streaming.py --case B1_R15_flat --setup-only     # a few steps of each phase -> results/B1_R15_flat_test
    python run_streaming.py --case B1_R15_flat --plan-only

Nyborg / Deymier chain, every step solved by Fluent on the slit cell:
  B0   no sound: quasi-steady transport, spin shear from its exact value (control, = Case 10 phase B).
  S    sound on, resolved first-order field (40 steps per cycle). Two fixes against Case 10:
         - the compression is split as for a wave running along the wafer: dv/dy carries sin^2(theta) of it outside
           the Stokes layer, all of it at the wall (layer profile), all of it in the slit (resolved_extra.c, SRC_A);
           Case 10 put all of it into dv/dy everywhere (right at 90 deg, 15x too strong at 15 deg);
         - the top u amplitude and phase are those of the BDF2 bulk response (no artificial shear under the top).
       SETTLE cycles, then MEASURE cycles: the force F = -rho <(v'.grad)v' + v' div v'> per cell (Deymier Eq. 23)
       from Fluent's own velocity field, the mean velocity (direct streaming) and the H2 rows.
  B1E  sound off, F applied as a steady momentum source (Eq. 22) on top of the spin flow: Eulerian streaming.
  B1L  as B1E, plus the Stokes drift of the species (flat-wafer analytic, resolved_extra.c u_sd): Lagrangian transport.
Compared per row and at the mouth: B1E and B1L against B0. Post-processing: analyze_streaming.py.
"""
import argparse
import cmath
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
from fluent2d.params import PHASE_B  # noqa: E402
from etchsim import props as P  # noqa: E402
from run_case import MAX_EXTRA_BLOCKS, metrics, read_dumps  # noqa: E402
import run_resolved as RR  # noqa: E402

CASES_CSV = HERE / "cases_streaming.csv"
N_UDM = 29
SETTLE_B1 = [(1e-4, 20)] + [(1e-3, 50)] * 2


def bdf2_response(spc):
    """complex response r of the BDF2 step to the forcing: discrete bulk u = |r| U_T sin(w t + arg r)"""
    wdt = 2 * math.pi / spc
    z = cmath.exp(1j * wdt)
    return 1j * wdt / ((3 - 4 / z + 1 / z ** 2) / 2)


def wave(p):
    """flat-wafer wave constants: theta from the wafer surface"""
    th = math.radians(p["theta"])
    a = math.tan(th) ** 2 if p["theta"] < 89.999 else float("inf")
    return dict(src_a=math.sin(th) ** 2, src_e=math.cos(th) ** 2 if p["theta"] < 89.999 else 0.0,
                kx=p["omega"] * math.cos(th) / P.C_SOUND, alpha=a if math.isfinite(a) else 0.0,
                cp=P.C_SOUND / math.cos(th) if p["theta"] < 89.999 else float("inf"))


def header_streaming(p):
    wv = wave(p)
    extra = dict(SRC_A=wv["src_a"], SRC_E=wv["src_e"], DELTA_AC=p["delta"], KX_AC=wv["kx"], ALPHA_AC=wv["alpha"])
    return (RR.header_resolved(p) + "".join(f"#define {k} {v:.12g}\n" for k, v in extra.items())
            + "#define RESOLVED_DRIFT 1\n")


def expressions(p, t0, sound):
    """top inlet: u = G H (+ BDF2-matched oscillation), v = compression outflow (exact discrete balance, src_sum)"""
    w = "{:.12g}".format
    u = f"{w(p['G'] * p['H'])} [m/s]"
    v = "0 [m/s]"
    if sound and p["u_t"] > 0:
        r = bdf2_response(p["spc"])
        u += f" + {w(p['u_t'] * abs(r))} [m/s] * sin({w(p['omega'])} [s^-1] * (t - {w(t0)} [s]) + {w(cmath.phase(r))})"
    if sound and p["p_wall"] > 0:
        ph = f"{w(p['omega'])} [s^-1] * (t - {w(t0)} [s])"
        v = f"-({w(p['v_top_c'])} [m/s] * cos({ph}) + {w(p['v_top_s'])} [m/s] * sin({ph}))"
    return u, v


def top_outflow(p, sa, sb):
    """v_top = -(D/pitch)(A_a cos + A_b sin), D = w p_wall / (rho c^2) = mass source / rho (resolved_extra.c)"""
    D = p["omega"] * p["p_wall"] / (P.RHO_L * P.C_SOUND ** 2)
    return D * sa / P.PITCH, D * sb / P.PITCH


def read_src_sum(out):
    sa = sb = 0.0
    for fn in glob.glob(str(out / "src_sum_*.csv")):
        with open(fn, newline="") as f:
            r = next(csv.DictReader(f))
        sa += float(r["sa"])
        sb += float(r["sb"])
    return sa, sb


def read_drift_check(out):
    net = mag = gross = 0.0
    for fn in glob.glob(str(out / "drift_check_*.csv")):
        with open(fn, newline="") as f:
            r = next(csv.DictReader(f))
        net += float(r["net"])
        mag += float(r["mag"])
        gross += float(r.get("gross") or 0.0)
    return net, mag, gross


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--case", required=True)
    ap.add_argument("--procs", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", 4)))
    ap.add_argument("--setup-only", action="store_true")
    ap.add_argument("--plan-only", action="store_true")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()

    p = RR.plan(RR.load(a.case, CASES_CSV))
    p["wave"] = wave(p)
    p["bdf2"] = dict(amp=abs(bdf2_response(p["spc"])), phase=cmath.phase(bdf2_response(p["spc"])))
    out = (HERE / "results" / f"{a.case}{'_test' if a.setup_only else ''}").resolve()
    msh = out / f"{a.case}.msh"
    if a.plan_only:
        api.log("plan", json.dumps(p, indent=1, default=str))
        return
    if (out / "summary.json").exists() and not (a.force or a.setup_only):
        raise SystemExit(f"{out} already has a finished run; use --force")
    out.mkdir(parents=True, exist_ok=True)
    for pat in ("dump_*.csv", "field_*.csv", "rows_*.csv", "mouth_*.csv", "force_*.csv", "src_sum_*.csv", "drift_check_*.csv"):
        for old in out.glob(pat):
            old.unlink()
    p["mesh_info"] = mesh2d.main(RR.mesh_args(p, msh))
    RR.pin_top(p)
    api.log("case", a.case, json.dumps({k: v for k, v in p.items() if k != "mesh_info"}, indent=1, default=str))
    src = (HERE / "fluent2d" / "udf" / "etch.c").read_text()
    extra_c = (HERE / "fluent2d" / "udf" / "resolved_extra.c").read_text()
    (out / "etch.c").write_text(src.replace('#include "etch_params.h"',
                                            f"/* ---- inlined parameters ---- */\n{header_streaming(p)}\n")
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
        RR.solver_methods(solver, s)
        try:
            RR.set_relax(s, None)
        except Exception as e:  # noqa: BLE001
            api.log("p-v controls not found (default relaxation kept):", e)
        api.first_ok("early initialization", lambda: s.solution.initialization.standard_initialize())
        d_base = max(P.D[k] for k in ("OH", "SIL", "H2"))
        api.uds_diffusivity(solver, mat, [P.RHO_L * d_base] * 3)
        zones = [z for z in RR.FLUID_ZONES if z in p["mesh_info"]["cell_zones"]]
        api.cell_sources(solver, zones, {0: f"src_oh::{api.UDF_LIB}", 1: f"src_sil::{api.UDF_LIB}",
                                         2: f"src_h2::{api.UDF_LIB}"})
        api.cell_sources_named(solver, zones, {"mass": f"mass_src::{api.UDF_LIB}",
                                               "x-momentum": f"xmom_src::{api.UDF_LIB}",
                                               "y-momentum": f"ymom_src::{api.UDF_LIB}"})
        ne = s.setup.named_expressions
        api.on_demand(solver, "src_sum")
        sa, sb = read_src_sum(out)
        p["src_sum"] = dict(sa=sa, sb=sb, liquid_area=p["mesh_info"]["liquid_area"])
        p["v_top_c"], p["v_top_s"] = top_outflow(p, sa, sb)
        api.log(f"compression outflow: A_a {sa:.6g} m2 (liquid area {p['mesh_info']['liquid_area']:.6g}), A_b {sb:.6g} m2"
                f" -> v_top = -({p['v_top_c']:.6g} cos + {p['v_top_s']:.6g} sin) m/s")
        u0, v0 = expressions(p, 0.0, False)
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
        api.on_demand(solver, "init_couette")
        rc = s.solution.run_calculation.transient_controls
        t_sim = [0.0]
        results, settled = {}, {}

        def quasi_steady(label, stage_list):
            """phase B machinery of run_resolved.py: blocks until the transport is settled, then rows + field"""
            hist = []

            def stages():
                yield from stage_list
                for _ in range(0 if a.setup_only else MAX_EXTRA_BLOCKS):
                    h0, h1 = hist[-2], hist[-1]
                    if (abs(h1["uniformity"] - h0["uniformity"]) < 1e-4
                            and abs(h1["c_oh_bottom"] - h0["c_oh_bottom"]) < 1e-4 * max(abs(h1["c_oh_bottom"]), 1.0)
                            and abs(h1["c_sil_bottom"] - h0["c_sil_bottom"]) < 5e-4 * max(abs(h1["c_sil_bottom"]), 1.0)
                            and abs(h1["c_h2_mouth"] - h0["c_h2_mouth"]) < 1e-4 * max(abs(h1["c_h2_mouth"]), 1.0)
                            and abs(h1["out_over_made"] - 1.0) < 5e-3 and abs(h1["top_err"]) < 1e-3):
                        return
                    yield 1e-3, 50
                api.log(f"WARNING: {label} not settled after {MAX_EXTRA_BLOCKS} extra 50 ms blocks")
                settled[label] = False

            settled[label] = True
            for dt, n in stages():
                n = 2 if a.setup_only else n
                api.setv(rc.time_step_size, dt)
                api.iterate(solver, n, p["iters_B"])
                t_sim[0] += dt * n
                api.on_demand(solver, "dump")
                api.on_demand(solver, "dump_mouth")
                m = metrics(*read_dumps(out))
                mrow, mslit, h2_out, c_toprow, v_toprow = RR.mouth_now(out, full=True)
                made = RR.production(m["er_mean_nm_min"])
                hist.append(dict(t=t_sim[0], dt=dt, c_h2_mouth=mrow, c_h2_slit_top=mslit, h2_out=h2_out, h2_made=made,
                                 out_over_made=h2_out / made if made else float("nan"),
                                 top_err=c_toprow / p["c_top"]["H2"] - 1,
                                 **{k: v for k, v in m.items() if k != "layers"}))
                api.log(f"phase {label} t = {t_sim[0]:.4g} s: H2 first-row mean {mrow:.4f} mM ({mrow / P.H2_SAT:.4f}x), "
                        f"bottom/top {m['uniformity']:.6f}, H2 out/made {hist[-1]['out_over_made']:.4f}")
            api.on_demand(solver, "start_rows")
            api.setv(rc.time_step_size, 1e-4)
            for _ in range(2 if a.setup_only else 10):
                api.iterate(solver, 1, p["iters_B"])
                t_sim[0] += 1e-4
                api.on_demand(solver, "acc_rows")
            api.on_demand(solver, "dump_rows")
            RR.collect(out, "rows_[0-9]*.csv", f"rows_{label}_")
            api.on_demand(solver, "dump_field")
            RR.collect(out, "field_[0-9]*.csv", f"field_{label}_")
            api.on_demand(solver, "dump")
            api.on_demand(solver, "dump_mouth")
            m = metrics(*read_dumps(out))
            mrow, mslit = RR.mouth_now(out)
            results[label] = dict({k: v for k, v in m.items() if k != "layers"}, c_h2_row1=mrow, c_h2_slit_top=mslit,
                                  history=hist)
            api.log(f"phase {label} done: H2 first-row mean {mrow:.6f} mM, bottom etch "
                    f"{m.get('er_bottom_nm_min', float('nan')):.4f} nm/min")

        # ---------------- B0: control (no sound)
        quasi_steady("B0", PHASE_B)
        err, y_err = RR.couette_check(out, "field_B0_", p["G"], p["H"])
        p["couette_err_B0"], p["couette_ok_B0"] = err, bool(err < 0.01)
        api.log(f"B0 spin shear vs exact G y: worst {100 * err:.3f} % at y = {y_err * 1e6:.2f} um")
        api.first_ok("write case/data B0", lambda: s.file.write(file_type="case-data", file_name=f"{a.case}-B0.cas.h5"))

        # ---------------- S: resolved first-order field, force accumulated
        if p["sound"]:
            t0 = t_sim[0]
            u1, v1 = expressions(p, t0, True)
            ne["u_top"] = {"definition": u1}
            ne["v_top"] = {"definition": v1}
            api.on_demand(solver, "sound_on")
            api.setv(rc.time_step_size, p["dt"])
            settle = 2 if a.setup_only else p["settle_cycles"]
            done, steps = 0, 0
            while done < settle:
                nc = min(RR.LOG_EVERY_CYCLES, settle - done)
                n_it = 1 if a.setup_only else nc * p["spc"]
                api.iterate(solver, n_it, p["iters"])
                steps += n_it
                done += nc
                api.log(f"phase S settle: {done}/{settle} cycles")
            api.on_demand(solver, "start_rows")
            api.on_demand(solver, "start_force")
            se, spc = p["sample_every"], p["spc"]
            n_samples = 4 if a.setup_only else p["measure_cycles"] * spc // se
            for k in range(n_samples):
                api.iterate(solver, se, p["iters"])
                api.on_demand(solver, "acc_rows")
                api.on_demand(solver, "acc_force")
                if (k + 1) % (RR.LOG_EVERY_CYCLES * spc // se) == 0:
                    api.log(f"phase S measure: sample {k + 1}/{n_samples}")
            t_sim[0] += (steps + n_samples * se) * p["dt"]
            api.on_demand(solver, "finish_force")
            api.on_demand(solver, "dump_force")
            RR.collect(out, "force_[0-9]*.csv", "force_S_")
            api.on_demand(solver, "dump_rows")
            RR.collect(out, "rows_[0-9]*.csv", "rows_S_")
            sc = RR.score_rows(out, "rows_S_", p)
            p["stokes_metrics_S"] = sc
            p["stokes_pass_S"] = RR.stokes_pass(sc, p["spc"]) if p["u_t"] > 0 else None
            api.log(f"phase S numerics: bulk/u_t {sc['bulk']:.4f}, wall shear/exact {sc['wall_shear']:.4f}")
            api.on_demand(solver, "dump_field")
            RR.collect(out, "field_[0-9]*.csv", "field_S_")
            api.on_demand(solver, "clear_dosc")
            api.on_demand(solver, "sound_off")
            u0, v0 = expressions(p, 0.0, False)
            ne["u_top"] = {"definition": u0}
            ne["v_top"] = {"definition": v0}
            api.first_ok("write case/data S", lambda: s.file.write(file_type="case-data", file_name=f"{a.case}-S.cas.h5"))

            # ---------------- B1E: steady streaming force (Eulerian), then B1L: + Stokes drift of the species
            api.on_demand(solver, "stream_on")
            quasi_steady("B1E", SETTLE_B1)
            if p["u_t"] > 0:
                api.on_demand(solver, "drift_on")
                api.on_demand(solver, "drift_check")
                net, mag, gross = read_drift_check(out)
                # yardstick = gross face flux sum|u_SD c A| (sum|cell source| is itself a near-cancelling residue)
                p["drift_check"] = dict(net=net, mag=mag, gross=gross, ratio=net / gross if gross else 0.0)
                p["drift_ok"] = bool(gross == 0 or abs(net) < 1e-6 * gross)
                api.log(f"Stokes drift H2 balance (review C1): net {net:.4g}, sum|source| {mag:.4g}, "
                        f"gross face flux {gross:.4g} mol/s/m, net/gross {net / gross if gross else 0:.3g} -> "
                        f"{'ok' if p['drift_ok'] else 'NOT CONSERVATIVE'}")
                quasi_steady("B1L", SETTLE_B1)
                api.on_demand(solver, "drift_off")
            api.on_demand(solver, "stream_off")
            api.first_ok("write case/data B1", lambda: s.file.write(file_type="case-data", file_name=f"{a.case}-B1.cas.h5"))

        b0 = results["B0"]
        for lab in ("B1E", "B1L"):
            if lab in results:
                r = results[lab]
                api.log(f"{lab} vs B0: first-row H2 {100 * (r['c_h2_row1'] / b0['c_h2_row1'] - 1):+.5f} %, "
                        f"bottom etch {100 * (r['er_bottom_nm_min'] / b0['er_bottom_nm_min'] - 1):+.5f} %")
        p.update(results=results, settled=settled,
                 valid=bool(all(settled.values()) and not a.setup_only and p.get("couette_ok_B0")
                            and p.get("drift_ok", True)
                            and p.get("stokes_pass_S") is not False),
                 setup_only=a.setup_only, wall_s=time.time() - t0_wall)
        (out / "summary.json").write_text(json.dumps(p, indent=1, default=str))
        api.log("done", a.case, f"wall {p['wall_s'] / 3600:.2f} h")
    finally:
        solver.exit()


if __name__ == "__main__":
    main()
