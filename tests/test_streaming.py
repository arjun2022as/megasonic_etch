"""Set B1 checks (run_streaming.py + resolved_extra.c), independent routes:
  1. the compression split of the UDF (a, b profile) equals div v - du/dx of the true travelling wave;
  2. the periodic-cell model field (du/dx = 0, dv/dy = mass source / rho) with the UDF's force formula
     F_x = -rho <u du/dx + v du/dy + u div> gives the exact Schlichting streaming K_E = 1/4 - tan^2(theta)/2;
  3. the UDF's Stokes-drift algebra equals a direct complex evaluation, -> U^2/(2 c_p) outside the layer;
  4. the top outflow from the source integral (analytic delta/2 terms) and the BDF2 response used for the top.
    uv run --no-project --with numpy --with pytest pytest tests/test_streaming.py -q
"""
import cmath
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import run_streaming as RS  # noqa: E402

RHO, MU, C, W = 983.2, 0.4665e-3, 1551.0, 2 * math.pi * 1e6
NU = MU / RHO
DELTA = math.sqrt(2 * NU / W)


def comp_ab(y, th):
    """port of resolved_extra.c comp_ab"""
    sa, se = math.sin(th) ** 2, math.cos(th) ** 2
    z = y / DELTA
    return np.where(y > 0, sa + se * np.exp(-z) * np.cos(z), 1.0), np.where(y > 0, se * np.exp(-z) * np.sin(z), 0.0)


def u_sd_udf(y, U, kx, alpha):
    """line-by-line port of resolved_extra.c u_sd"""
    z = y / DELTA
    er, ei = math.exp(-z) * math.cos(z), math.exp(-z) * math.sin(z)
    u1r, u1i = U * (1 - er), -U * ei
    dur, dui = U * (er + ei) / DELTA, U * (ei - er) / DELTA
    wr, wi = 1 - er, -ei
    ir, ii = alpha * z + 0.5 * (wr - wi), 0.5 * (wr + wi)
    v1r, v1i = -kx * U * DELTA * ii, kx * U * DELTA * ir
    return (kx * (u1r ** 2 + u1i ** 2) + (-v1i * dur + v1r * dui)) / (2 * W)


def test_split_equals_true_dvdy():
    th, U = math.radians(15), 0.31
    kx, a = W * math.cos(th) / C, math.tan(math.radians(15)) ** 2
    D = (1 + a) * kx * U
    y = np.linspace(1e-9, 3e-6, 400)
    z = y / DELTA
    for ph in np.linspace(0, 2 * math.pi, 9):
        A, B = comp_ab(y, th)
        model = -D * (A * math.cos(ph) + B * math.sin(ph))
        div = -D * math.cos(ph)
        dudx = -kx * U * (math.cos(ph) - np.exp(-z) * np.cos(ph - z))      # u = U[sin ph - e^-z sin(ph - z)]
        assert np.allclose(model, div - dudx, atol=1e-9 * D)


def streaming_from_model(theta_deg, U=0.31, n=6000, zmax=14.0, nt=40):
    """time-domain periodic-cell field, UDF force formula, then mu u'' = -F_x with u(0) = 0, u'(inf) = 0"""
    th = math.radians(theta_deg)
    kx, a = W * math.cos(th) / C, math.tan(th) ** 2
    D = (1 + a) * kx * U
    y = np.linspace(0, zmax * DELTA, n)
    z = y / DELTA
    A, B = comp_ab(np.maximum(y, 1e-30), th)
    IA = np.concatenate([[0], np.cumsum(0.5 * (A[1:] + A[:-1]) * np.diff(y))])
    IB = np.concatenate([[0], np.cumsum(0.5 * (B[1:] + B[:-1]) * np.diff(y))])
    F = np.zeros_like(y)
    for ph in np.linspace(0, 2 * math.pi, nt, endpoint=False):
        u = U * (math.sin(ph) - np.exp(-z) * np.sin(ph - z))
        uy = np.gradient(u, y)
        vy = -D * (A * math.cos(ph) + B * math.sin(ph))
        v = -D * (IA * math.cos(ph) + IB * math.sin(ph))
        F += -RHO * (v * uy + u * vy)                     # u_x = 0 in the periodic cell, div = v_y
    F /= nt
    # mu u'' = -F: u'(y) = (1/mu) int_y^inf F, u(inf) = int_0^inf u'
    tail = np.concatenate([np.cumsum((0.5 * (F[1:] + F[:-1]) * np.diff(y))[::-1])[::-1], [0]])
    du = tail / MU
    uE = np.trapezoid(du, y)
    cp = C / math.cos(th)
    return uE, uE * cp / U ** 2, F, y


def test_model_force_gives_exact_K():
    for th in (0.0, 15.0, 30.0):
        uE, K, F, y = streaming_from_model(th)
        assert abs(K - (0.25 - 0.5 * math.tan(math.radians(th)) ** 2)) < 2e-3, (th, K)


def test_model_force_peak_matches_crosscheck():
    import crosscheck_forces as CF
    uE, K, F, y = streaming_from_model(15.0, U=0.3079)
    z, F1, uE2, K2 = CF.f1_exact(0.3079, 15.0)
    assert abs(uE / uE2 - 1) < 5e-3
    assert abs(F.max() / F1.max() - 1) < 2e-2


def test_stokes_drift_algebra():
    th, U = math.radians(15), 0.31
    kx, a = W * math.cos(th) / C, math.tan(th) ** 2
    s = 1 - 1j
    for y in (0.05e-6, 0.3e-6, 1e-6, 5e-6):
        z = y / DELTA
        E = cmath.exp(-s * z)
        u1 = U * (1 - E)
        du = U * s * E / DELTA
        v1 = 1j * kx * U * DELTA * (a * z + (1 - E) / s)
        xi_y = 1j * v1 / W
        direct = kx * abs(u1) ** 2 / (2 * W) + 0.5 * (np.conj(xi_y) * du).real
        assert abs(u_sd_udf(y, U, kx, a) - direct) < 1e-12
    assert abs(u_sd_udf(50e-6, U, kx, a) / (U ** 2 * math.cos(th) / (2 * C)) - 1) < 1e-6


def test_top_outflow_analytic():
    th = math.radians(15)
    H = 10e-6
    y = np.linspace(0, H, 200001)
    A, B = comp_ab(np.maximum(y, 1e-30), th)
    sa, se = math.sin(th) ** 2, math.cos(th) ** 2
    assert abs(np.trapezoid(A, y) - (sa * H + se * DELTA / 2)) < 1e-4 * DELTA
    assert abs(np.trapezoid(B, y) - se * DELTA / 2) < 1e-4 * DELTA


def test_bdf2_response():
    spc = 40
    dt = 1 / (spc * 1e6)
    r = RS.bdf2_response(spc)
    u = [0.0, 0.0]
    t = 0.0
    for n in range(2, 400 * spc):
        t = n * dt
        u.append((4 * u[-1] - u[-2] + 2 * dt * W * math.cos(W * t)) / 3)
    tt = np.arange(len(u))[-spc:] * dt
    uu = np.array(u[-spc:])
    uu -= uu.mean()                                      # drop the start-up offset
    fit = np.linalg.lstsq(np.c_[np.sin(W * tt), np.cos(W * tt)], uu, rcond=None)[0]
    amp, ph = math.hypot(*fit), math.atan2(fit[1], fit[0])
    assert abs(amp - abs(r)) < 1e-4 and abs(ph - cmath.phase(r)) < 1e-4


def test_wave_constants():
    p = dict(theta=15.0, omega=W)
    wv = RS.wave(p)
    assert abs(wv["src_a"] + wv["src_e"] - 1) < 1e-12
    assert abs(wv["alpha"] - wv["src_a"] / wv["src_e"]) < 1e-12
    w90 = RS.wave(dict(theta=90.0, omega=W))
    assert w90["src_a"] == 1.0 and w90["src_e"] == 0.0 and w90["alpha"] == 0.0


def test_source_amplitude_ties_to_wall_velocities():
    """review M8: the UDF's mass source uses D = w p_wall / (rho c^2); the split assumes D = (1 + tan^2) k_x u_t.
    Both come from etchsim.acoustics.wall_velocities (elastic R, any angle below 90)."""
    from etchsim import acoustics as A
    from etchsim import props as Pp
    for th in (5.0, 15.0, 30.0, 60.0):
        wv = A.wall_velocities(2.0, th)
        t = math.radians(th)
        D_udf = W * wv["p_wall"] / (Pp.RHO_L * Pp.C_SOUND ** 2)
        D_split = (1 + math.tan(t) ** 2) * (W * math.cos(t) / Pp.C_SOUND) * wv["u_t"]
        assert abs(D_udf / D_split - 1) < 1e-9, (th, D_udf, D_split)
