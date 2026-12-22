#!/usr/bin/env python3
"""Cross-check of the slide F1 / F3 numbers (deck "Case 10 megasonics at 90 and 15", slides 8-13) against
(a) the first-order field ANSYS Fluent solved in Case 10 (results/case10/crosscheck_rows_<case>.csv) and
(b) an exact analytic boundary-layer calculation of F1 = -rho d<u1 v1>/dz (travelling along x, standing in z).

F = -rho <(v1.grad)v1 + v1 div v1> = -rho d_j <u_i u_j>   (Nyborg / Deymier Eq. 23)
Run:  python crosscheck_forces.py
"""
import csv
import math
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RHO, MU = 983.2, 0.4665e-3          # etchsim/props.py (water 60 C)
NU = MU / RHO
C, F = 1551.0, 1.0e6
W = 2 * math.pi * F
K = W / C
DELTA = math.sqrt(2 * NU / W)


def rows(case):
    with open(HERE / "results" / "case10" / f"crosscheck_rows_{case}.csv", newline="") as f:
        return [{k: float(v) for k, v in r.items()} for r in csv.DictReader(f)]


def f3_ansys(case):
    """F3 = -rho d<v^2>/dz from the ANSYS v amplitude, <v^2> = v_amp^2/2 (2 W/cm2 run)."""
    r = rows(case)
    y = np.array([p["y_um"] for p in r]) * 1e-6
    v = np.array([p["v_amp"] for p in r])
    f3 = -RHO * np.gradient(v ** 2 / 2, y)
    slope = np.gradient(v, y)
    return y, v, f3, slope


def f3_rigid(I, theta_deg, z, R=1.0):
    """1-D standing wave, v_amp = U0 |1+R| sin(theta) sin(kz z) (R = 1: slide formula)."""
    U0 = math.sqrt(2 * I / (RHO * C))
    s = math.sin(math.radians(theta_deg))
    kz = K * s
    return -RHO * (U0 * (1 + R) * s) ** 2 / 2 * kz * math.sin(2 * kz * z)


def f1_exact(Ut, theta_deg, n=4000, zmax=12.0):
    """Exact Schlichting layer for u1 = Ut(1-E) e^{i(kx x - wt)}, E = exp(-(1-i) z/delta), compressible:
    dv1/dz = i kx Ut (alpha + E), alpha = tan^2(theta) (outer dV/dz = tan^2 * dU/dx at a rigid wall).
    Returns z, F1(z) = -rho d<u1 v1>/dz, u_E = (1/nu) int (<uv> - <uv>_inf) dz, and K_E = u_E c_p / Ut^2."""
    th = math.radians(theta_deg)
    kx, a = K * math.cos(th), math.tan(th) ** 2
    s = 1 - 1j
    zeta = np.linspace(0, zmax, n)
    E = np.exp(-s * zeta)
    u = Ut * (1 - E)
    v = 1j * kx * Ut * DELTA * (a * zeta + (1 - E) / s)
    uv = 0.5 * np.real(u * np.conj(v))
    z = zeta * DELTA
    F1 = -RHO * np.gradient(uv, z)
    uv_inf = 0.5 * np.real(Ut * np.conj(1j * kx * Ut * DELTA * (a * zeta + 1 / s)))
    uE = np.trapezoid(uv - uv_inf, z) / NU
    cp = C / math.cos(th)
    return z, F1, uE, uE * cp / Ut ** 2


def main():
    print(f"delta = {DELTA*1e6:.4f} um, k = {K:.1f} 1/m")
    print("\n=== F3 at 90 deg: ANSYS v field vs slide formula (slide uses rigid R = 1; ANSYS run used R = 0.856) ===")
    y, v, f3, sl = f3_ansys("R90_flat")
    for zt in (DELTA, 2e-6, 5e-6):
        i = int(np.argmin(abs(y - zt)))
        print(f"z = {y[i]*1e6:6.3f} um: v_amp = {v[i]:.5f} m/s, dv/dz = {sl[i]:7.1f} 1/s | F3 ANSYS(2 W/cm2) = {f3[i]:9.1f}"
              f" -> 1 W/cm2 {f3[i]/2:8.1f} | formula R=0.856 {f3_rigid(1e4, 90, y[i], 0.856):8.1f} | slide R=1 {f3_rigid(1e4, 90, y[i]):8.1f} N/m3")
    print("\n=== F3 at 15 deg: ANSYS v field (periodic cell, du/dx = 0) vs true reflected-wave field ===")
    y, v, f3, sl = f3_ansys("R15_flat")
    for zt in (DELTA, 2e-6):
        i = int(np.argmin(abs(y - zt)))
        print(f"z = {y[i]*1e6:6.3f} um: ANSYS dv/dz = {sl[i]:7.1f} 1/s, F3 ANSYS 1 W/cm2 = {f3[i]/2:8.1f} | true (slide) = {f3_rigid(1e4, 15, y[i]):7.2f} N/m3")
    U0 = math.sqrt(2 * 2e4 / (RHO * C))
    print(f"true dv/dz at 15 deg, 2 W/cm2 = 2 U0 k sin^2 = {2*U0*K*math.sin(math.radians(15))**2:.1f} 1/s;"
          f" total div v = w p_wall/(rho c^2) = {W*490292.48/(RHO*C**2):.1f} 1/s")
    print("\n=== F1 at 15 deg: exact boundary-layer profile (Ut from ANSYS) vs slide scale mu uE/delta^2 ===")
    r = rows("R15_flat")
    Ut = float(np.mean([p["u_amp"] for p in r if 2.5 < p["y_um"] < 8]))
    for I, ut in ((2.0, Ut), (1.0, Ut / math.sqrt(2))):
        z, F1, uE, KE = f1_exact(ut, 15)
        i = int(np.argmax(abs(F1)))
        j = int(np.argmin(abs(z - DELTA)))
        print(f"{I:.0f} W/cm2: Ut = {ut:.4f} m/s | uE = {uE*1e6:6.2f} um/s, K_E = {KE:.4f} (formula 1/4 - tan^2/2 = "
              f"{0.25-0.5*math.tan(math.radians(15))**2:.4f}) | F1 peak {F1[i]:9.0f} N/m3 at z = {z[i]*1e6:.3f} um, "
              f"F1(delta) = {F1[j]:9.0f} | scale mu uE/delta^2 = {MU*uE/DELTA**2:8.0f}")
    z, F1, uE, KE = f1_exact(Ut, 0.0)
    print(f"grazing check (Bach & Bruus parallel-wave limit 1/4): K_E = {KE:.4f}")


if __name__ == "__main__":
    main()
