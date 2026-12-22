/* ---------------------------------------------------------------------------------------------------------
 * Case 10, RESOLVED oscillation (appended to etch.c by run_resolved.py; no D_osc closure).
 *
 * The megasonic field is not turned into a mixing coefficient. The species are carried by the actual
 * oscillating velocity that Fluent solves every time step (40 steps per acoustic period).
 *
 * Driving (wafer frame, x along the wafer, y up; the cell is << the wavelength, so the wave is uniform in it):
 *   tangential:  body force  S_x = RHO U_T OMEGA cos(OMEGA (t - t0))  in every liquid cell. Far from the wafer the
 *                liquid then slides as U_T sin(OMEGA (t - t0)); the no-slip wafer makes the Stokes layer itself.
 *   normal (pressure antinode, compression): the liquid is compressed by p(t) = P_WALL sin(OMEGA (t - t0)),
 *                which is a mass source  S_m = -(1/c^2) dp/dt = -(OMEGA P_WALL / c^2) cos(OMEGA (t - t0))  in every
 *                liquid cell (linear acoustics; p is uniform over the cell because lambda = 1.55 mm). The same mass
 *                leaves through the top (velocity inlet v_top, set by run_resolved.py from the meshed liquid area).
 * SOUND_ON is switched by the on-demand functions sound_on / sound_off; t0 is the time of sound_on.
 *
 * Measurement (acc_rows, called by run_resolved.py every STEPS_PER_SAMPLE steps): for every cell, the H2 flux
 * through its TOP face, split into convection (Fluent's face mass flux / RHO x face-average c) and diffusion
 * (-D_H2 dc/dy x face length), and dc/dy x face length; also the cell's c_H2 and the velocity statistics used by
 * the old closure (UDM 1-4, 8), so finish_avg can still compute the closure D_osc for comparison.
 * Per horizontal row of faces (post-processing):  D_eff(y) = -(sum J) / (sum dc/dy x length)  -- the mixing the
 * resolved flow really produces at that height. Pure diffusion gives D_eff = D_H2 exactly.
 * --------------------------------------------------------------------------------------------------------- */
#define UDM_RJC 10   /* sum of convective H2 flux through the top face [mol/s per m depth] */
#define UDM_RJD 11   /* sum of diffusive H2 flux through the top face */
#define UDM_RG 12    /* sum of dc/dy x face length [mol/m3] */
#define UDM_RC 13    /* sum of c_H2 [mol/m3] */
#define UDM_RN 14    /* number of samples */
#define UDM_RLEN 15  /* top-face length [m] (0 = no interior top face) */
#define UDM_RYF 16   /* top-face y [m] */
#define UDM_RSH 17   /* sum of the shear du/dy at the top face [1/s] */
#define UDM_RSH2 18  /* sum of its square */
#define N_UDM_RESOLVED 19

/* Set B1 (run_streaming.py, 2026-12-21). Where the compression of the liquid goes, for a wave that runs along the wafer
 * (incident + reflected share k_x) and stands in height, at a rigid wall, theta from the wafer surface:
 *   div v = du/dx + dv/dy;  outside the Stokes layer dv/dy carries SRC_A = sin^2(theta) of it (dv/dy = tan^2 du/dx),
 *   inside the layer du/dx -> 0 at the wall, so dv/dy carries the rest with the layer's phase:
 *   dv/dy / div = SRC_A + SRC_E e^(-z/delta) [cos(z/delta) + sin(z/delta) tan(phase)]  (SRC_E = cos^2 theta),
 * i.e. the mass source below has the profile a(y) cos + b(y) sin. Case 10 (these macros absent) put ALL of the
 * compression into dv/dy (SRC_A = 1, SRC_E = 0), right at 90 deg and inside the slit, 15x too strong at 15 deg. */
#ifndef SRC_A
#define SRC_A 1.0
#define SRC_E 0.0
#define DELTA_AC 1.0
#endif

#if !RP_HOST
static int sound_flag = 0;
static real t_zero = 0.0;
static int stream_flag = 0;   /* Set B1: steady streaming force (UDM_FX/FY) on, sound off */
#endif

DEFINE_ON_DEMAND(sound_on)
{
#if !RP_HOST
    sound_flag = 1;
    t_zero = CURRENT_TIME;
    Message0("sound_on at t0 = %.12g s (U_T %g m/s, P_WALL %g Pa)\n", t_zero, U_T, P_WALL);
#endif
}

/* Steady spin shear set to its exact answer before phase B (cross-check 2026-11-30: with 1 ms steps and 20 iterations
 * per step the Couette profile never finished building: 69 % of G y at 3.9 um in the 10 um cell, 27 % in the 20 um
 * cell). Liquid above the wafer (y > 0): u = G_SPIN y, v = 0; inside the slit: at rest. Previous time levels are set
 * too where they are stored, so the second-order time scheme starts without a jump. */
DEFINE_ON_DEMAND(init_couette)
{
#if !RP_HOST
    Domain *d = Get_Domain(1);
    Thread *t;
    cell_t c;
    int n = 0;
    thread_loop_c(t, d)
    {
        int m1 = NNULLP(THREAD_STORAGE(t, SV_U_M1)) && NNULLP(THREAD_STORAGE(t, SV_V_M1));
        int m2 = NNULLP(THREAD_STORAGE(t, SV_U_M2)) && NNULLP(THREAD_STORAGE(t, SV_V_M2));
        begin_c_loop_all(c, t)
        {
            real x[ND_ND], u;
            C_CENTROID(x, c, t);
            u = (x[1] > 0.0) ? G_SPIN * x[1] : 0.0;
            C_U(c, t) = u;
            C_V(c, t) = 0.0;
            if (m1) { C_U_M1(c, t) = u; C_V_M1(c, t) = 0.0; }
            if (m2) { C_U_M2(c, t) = u; C_V_M2(c, t) = 0.0; }
            n++;
        }
        end_c_loop_all(c, t)
    }
    n = PRF_GISUM1(n);
    Message0("init_couette: %d cells set to u = %g * y above the wafer, 0 in the slit\n", n, G_SPIN);
#endif
}

DEFINE_ON_DEMAND(sound_off)
{
#if !RP_HOST
    sound_flag = 0;
#endif
}

#define UDM_FX 27    /* Set B1: cycle-averaged Nyborg force density, x [N/m3] (after finish_force) */
#define UDM_FY 28    /* y */

DEFINE_SOURCE(xmom_src, c, t, dS, eqn)
{
    dS[eqn] = 0.0;
#if !RP_HOST
    if (sound_flag)
        return RHO * U_T * OMEGA_AC * cos(OMEGA_AC * (CURRENT_TIME - t_zero));
    if (stream_flag && HAS_UDM(t))
        return C_UDMI(c, t, UDM_FX);
#endif
    return 0.0;
}

DEFINE_SOURCE(ymom_src, c, t, dS, eqn)
{
    dS[eqn] = 0.0;
#if !RP_HOST
    if (stream_flag && !sound_flag && HAS_UDM(t))
        return C_UDMI(c, t, UDM_FY);
#endif
    return 0.0;
}

#if !RP_HOST
/* compression profile (see SRC_A above): mass source = -(w P_WALL / c^2) [a cos(phase) + b sin(phase)] */
static void comp_ab(real y, real *a, real *b)
{
    if (y > 0.0)
    {
        real z = y / DELTA_AC;
        *a = SRC_A + SRC_E * exp(-z) * cos(z);
        *b = SRC_E * exp(-z) * sin(z);
    }
    else                       /* slit / pockets: the liquid cannot slide, all compression is vertical */
    {
        *a = 1.0;
        *b = 0.0;
    }
}
#endif

DEFINE_SOURCE(mass_src, c, t, dS, eqn)
{
    dS[eqn] = 0.0;
#if !RP_HOST
    if (sound_flag)
    {
        real x[ND_ND], a, b, ph = OMEGA_AC * (CURRENT_TIME - t_zero);
        C_CENTROID(x, c, t);
        comp_ab(x[1], &a, &b);
        return -OMEGA_AC * P_WALL / (C_SOUND_L * C_SOUND_L) * (a * cos(ph) + b * sin(ph));
    }
#endif
    return 0.0;
}

/* src_sum_<id>.csv: sum of a V and b V over this process's cells [m2 per m depth]; run_streaming.py sets the top
   outflow v_top = -(w P_WALL / (RHO c^2)) (A_a cos + A_b sin) / pitch from it, so the cell is exactly mass-balanced */
DEFINE_ON_DEMAND(src_sum)
{
#if !RP_HOST
    Domain *d = Get_Domain(1);
    Thread *t;
    cell_t c;
    char name[64];
    FILE *fp;
    real sa = 0.0, sb = 0.0;
#if PARALLEL
    int id = myid;
#else
    int id = 0;
#endif
    thread_loop_c(t, d)
    {
        begin_c_loop_int(c, t)
        {
            real x[ND_ND], a, b, vol = C_VOLUME(c, t);
            C_CENTROID(x, c, t);
            comp_ab(x[1], &a, &b);
            sa += a * vol;
            sb += b * vol;
        }
        end_c_loop_int(c, t)
    }
    sprintf(name, "src_sum_%d.csv", id);
    fp = fopen(name, "w");
    if (fp == NULL)
        return;
    fprintf(fp, "sa,sb\n%.15e,%.15e\n", sa, sb);
    fclose(fp);
#endif
}

#if !RP_HOST
/* the face above cell c (outward normal +y), or -1 */
static int top_face(cell_t c, Thread *t, face_t *fo, Thread **to)
{
    int n;
    real xc[ND_ND];
    C_CENTROID(xc, c, t);
    c_face_loop(c, t, n)
    {
        face_t f = C_FACE(c, t, n);
        Thread *tf = C_FACE_THREAD(c, t, n);
        real A[ND_ND], xf[ND_ND];
        F_AREA(A, f, tf);
        F_CENTROID(xf, f, tf);
        if (fabs(A[1]) > 10.0 * fabs(A[0]) && xf[1] > xc[1])
        {
            *fo = f;
            *to = tf;
            return n;
        }
    }
    return -1;
}
#endif

DEFINE_ON_DEMAND(start_rows)
{
#if !RP_HOST
    Domain *d = Get_Domain(1);
    zero_udm(d, UDM_RJC, UDM_RSH2);
    zero_udm(d, UDM_SU, UDM_SVV);
    zero_udm(d, UDM_N, UDM_N);
    Message0("start_rows: accumulating H2 fluxes per row and velocity statistics\n");
#endif
}

DEFINE_ON_DEMAND(acc_rows)
{
#if !RP_HOST
    Domain *d = Get_Domain(1);
    Thread *t;
    cell_t c;
    thread_loop_c(t, d)
    {
        if (!HAS_UDM(t) || !HAS_UDS(t))
            continue;
        begin_c_loop_int(c, t)
        {
            face_t f;
            Thread *tf;
            real u = C_U(c, t), v = C_V(c, t), ci = cell_c(c, t, 2);
            C_UDMI(c, t, UDM_SU) += u;                       /* closure statistics, as accumulate_now */
            C_UDMI(c, t, UDM_SV) += v;
            C_UDMI(c, t, UDM_SUU) += u * u;
            C_UDMI(c, t, UDM_SVV) += v * v;
            C_UDMI(c, t, UDM_N) += 1.0;
            C_UDMI(c, t, UDM_RC) += ci;
            C_UDMI(c, t, UDM_RN) += 1.0;
            if (top_face(c, t, &f, &tf) >= 0 && !BOUNDARY_FACE_THREAD_P(tf))
            {
                cell_t cn;
                Thread *tn;
                real A[ND_ND], xc[ND_ND], xn[ND_ND], xf[ND_ND], len, dy, cnv, q, mflux;
                int is0 = (F_C0(f, tf) == c && THREAD_T0(tf) == t);
                if (is0) { cn = F_C1(f, tf); tn = THREAD_T1(tf); }
                else { cn = F_C0(f, tf); tn = THREAD_T0(tf); }
                if (!HAS_UDS(tn))
                    continue;
                F_AREA(A, f, tf);
                F_CENTROID(xf, f, tf);
                C_CENTROID(xc, c, t);
                C_CENTROID(xn, cn, tn);
                len = NV_MAG(A);
                dy = xn[1] - xc[1];
                cnv = cell_c(cn, tn, 2);
                mflux = NNULLP(THREAD_STORAGE(tf, SV_FLUX)) ? F_FLUX(f, tf) : 0.0;   /* kg/s per m, c0 -> c1 */
                q = (is0 ? mflux : -mflux) / RHO;                                   /* upward volume flux */
                C_UDMI(c, t, UDM_RJC) += q * 0.5 * (ci + cnv);
                C_UDMI(c, t, UDM_RJD) += -D_H2 * (cnv - ci) / dy * len;
                C_UDMI(c, t, UDM_RG) += (cnv - ci) / dy * len;
                C_UDMI(c, t, UDM_RLEN) = len;
                C_UDMI(c, t, UDM_RYF) = xf[1];
                {
                    real sh = (C_U(cn, tn) - u) / dy;          /* shear the flow itself makes */
                    C_UDMI(c, t, UDM_RSH) += sh;
                    C_UDMI(c, t, UDM_RSH2) += sh * sh;
                }
            }
        }
        end_c_loop_int(c, t)
    }
#endif
}

/* rows_<id>.csv: per cell, the time-averaged top-face fluxes, c_H2, and the closure D_osc (UDM 5, after finish_avg) */
DEFINE_ON_DEMAND(dump_rows)
{
#if !RP_HOST
    Domain *d = Get_Domain(1);
    Thread *t;
    cell_t c;
    char name[64];
    FILE *fp;
    real x[ND_ND];
#if PARALLEL
    int id = myid;
#else
    int id = 0;
#endif
    sprintf(name, "rows_%d.csv", id);
    fp = fopen(name, "w");
    if (fp == NULL)
        return;
    fprintf(fp, "zone,x,y,dx,y_face,len,jc,jd,grad,c_h2,n,d_osc,u_amp,shear_mean,shear_amp\n");
    thread_loop_c(t, d)
    {
        if (!HAS_UDM(t) || !HAS_UDS(t))
            continue;
        begin_c_loop_int(c, t)
        {
            real n = C_UDMI(c, t, UDM_RN), dxc = 0.0;
            int k;
            real xmin = 1e30, xmax = -1e30;
            if (n < 0.5)
                continue;
            C_CENTROID(x, c, t);
            c_node_loop(c, t, k)
            {
                Node *nd = C_NODE(c, t, k);
                xmin = MIN(xmin, NODE_X(nd));
                xmax = MAX(xmax, NODE_X(nd));
            }
            dxc = xmax - xmin;
            {
                /* oscillation amplitudes from the sampled statistics (sinusoid: amplitude = sqrt(2 variance)) */
                real nu_ = MAX(C_UDMI(c, t, UDM_N), 1.0), mu_ = C_UDMI(c, t, UDM_SU) / nu_;
                real u_amp = sqrt(2.0 * MAX(C_UDMI(c, t, UDM_SUU) / nu_ - mu_ * mu_, 0.0));
                real sm = C_UDMI(c, t, UDM_RSH) / n;
                real s_amp = sqrt(2.0 * MAX(C_UDMI(c, t, UDM_RSH2) / n - sm * sm, 0.0));
                fprintf(fp, "%d,%.9e,%.9e,%.6e,%.9e,%.6e,%.9e,%.9e,%.9e,%.9e,%g,%.6e,%.6e,%.6e,%.6e\n", THREAD_ID(t),
                        x[0], x[1], dxc, C_UDMI(c, t, UDM_RYF), C_UDMI(c, t, UDM_RLEN), C_UDMI(c, t, UDM_RJC) / n,
                        C_UDMI(c, t, UDM_RJD) / n, C_UDMI(c, t, UDM_RG) / n, C_UDMI(c, t, UDM_RC) / n, n,
                        C_UDMI(c, t, UDM_DOSC), u_amp, sm, s_amp);
            }
        }
        end_c_loop_int(c, t)
    }
    fclose(fp);
#endif
}

/* mouth_<id>.csv: length-weighted sum of the INSTANTANEOUS c_H2 in the first liquid row above the wafer and at
   the slit top, so run_resolved.py can log how the mouth H2 drifts while the sound is on; plus the H2 that leaves
   through the pinned top row (integral of the pin source, mol/s per m depth) and the top row's volume-weighted
   c_H2 (must equal PIN_C_H2) */
DEFINE_ON_DEMAND(dump_mouth)
{
#if !RP_HOST
    Domain *d = Get_Domain(1);
    Thread *t;
    cell_t c;
    char name[64];
    FILE *fp;
    real x[ND_ND], s_row = 0.0, l_row = 0.0, s_slit = 0.0, n_slit = 0.0;
    real out_h2 = 0.0, s_top = 0.0, v_top_ = 0.0;     /* H2 leaving through the pinned top row; its mean c */
#if PARALLEL
    int id = myid;
#else
    int id = 0;
#endif
    thread_loop_c(t, d)
    {
        if (!HAS_UDS(t))
            continue;
        begin_c_loop_int(c, t)
        {
            C_CENTROID(x, c, t);
            if (top_cell(c, t))
            {
                real vol = C_VOLUME(c, t);
                out_h2 += TOP_PIN_K * (cell_c(c, t, 2) - PIN_C_H2) * vol;   /* mol/s per m depth */
                s_top += cell_c(c, t, 2) * vol;
                v_top_ += vol;
            }
            if (x[1] > 0.0 && x[1] < ROW1_Y)
            {
                real w = C_VOLUME(c, t);
                s_row += cell_c(c, t, 2) * w;
                l_row += w;
            }
            else if (x[1] < 0.0 && x[1] > -DY_SLIT && x[0] > 0.0 && x[0] < W_SLIT)   /* top slit row (centroid
                                                    -DY_SLIT/2; the old -ROW1_Y test missed it, review C1) */
            {
                s_slit += cell_c(c, t, 2);
                n_slit += 1.0;
            }
        }
        end_c_loop_int(c, t)
    }
    sprintf(name, "mouth_%d.csv", id);
    fp = fopen(name, "w");
    if (fp == NULL)
        return;
    fprintf(fp, "s_row,l_row,s_slit,n_slit,out_h2,s_top,v_top\n%.12e,%.12e,%.12e,%g,%.12e,%.12e,%.12e\n", s_row,
            l_row, s_slit, n_slit, out_h2, s_top, v_top_);
    fclose(fp);
#endif
}

/* the closure D_osc (UDM 5) is only for comparison: clear it so a restart from the saved case does not mix twice */
DEFINE_ON_DEMAND(clear_dosc)
{
#if !RP_HOST
    zero_udm(Get_Domain(1), UDM_DOSC, UDM_DOSC);
#endif
}

/* ---------------------------------------------------------------------------------------------------------
 * Set B1 (run_streaming.py, 2026-12-21): second-order (Nyborg / Deymier Eq. 23) force from the first-order field
 * that Fluent itself resolves in phase S, then applied as a steady momentum source (Eq. 22) in phase B1.
 *   F = -RHO < (v'.grad) v' + v' div v' >,   v' = v - <v>  (fluctuation: products of the means are left out, the
 *   steady solve carries the mean flow's own advection itself)
 * Gradients: Green-Gauss on the cell faces (face value interpolated by distance; wall faces: no-slip 0; top inlet:
 * Fluent's face value; other boundary faces (periodic seam, far from the slit, flow uniform along x): zero gradient).
 * Accumulated at the same samples as acc_rows (10 per cycle, whole cycles: exact for the 2w products).
 * --------------------------------------------------------------------------------------------------------- */
#define UDM_SUX 19   /* sums of du/dx, du/dy, dv/dx, dv/dy */
#define UDM_SUY 20
#define UDM_SVX 21
#define UDM_SVY 22
#define UDM_SPX 23   /* sum of u du/dx + v du/dy + u div */
#define UDM_SPY 24   /* sum of u dv/dx + v dv/dy + v div */
#define UDM_SUV 25   /* sum of u v */
#define UDM_NF 26    /* samples */
#define N_UDM_STREAM 29

#if !RP_HOST
static void gg_grad(cell_t c, Thread *t, real *gu, real *gv)
{
    int n;
    real xc[ND_ND], vol = C_VOLUME(c, t), uc = C_U(c, t), vc = C_V(c, t);
    C_CENTROID(xc, c, t);
    gu[0] = gu[1] = gv[0] = gv[1] = 0.0;
    c_face_loop(c, t, n)
    {
        face_t f = C_FACE(c, t, n);
        Thread *tf = C_FACE_THREAD(c, t, n);
        real A[ND_ND], xf[ND_ND], uf, vf;
        F_AREA(A, f, tf);
        F_CENTROID(xf, f, tf);
        if (!(F_C0(f, tf) == c && THREAD_T0(tf) == t))           /* outward from c */
        {
            A[0] = -A[0];
            A[1] = -A[1];
        }
        if (!BOUNDARY_FACE_THREAD_P(tf))
        {
            cell_t cn;
            Thread *tn;
            real xn[ND_ND], dc, dn, w;
            if (F_C0(f, tf) == c && THREAD_T0(tf) == t) { cn = F_C1(f, tf); tn = THREAD_T1(tf); }
            else { cn = F_C0(f, tf); tn = THREAD_T0(tf); }
            C_CENTROID(xn, cn, tn);
            dc = fabs((xf[0] - xc[0]) * A[0] + (xf[1] - xc[1]) * A[1]);
            dn = fabs((xn[0] - xf[0]) * A[0] + (xn[1] - xf[1]) * A[1]);
            w = (dc + dn <= 0.0 || dn > 10.0 * dc || dc > 10.0 * dn) ? 0.5 : dc / (dc + dn);   /* seam: 0.5 */
            uf = uc + w * (C_U(cn, tn) - uc);
            vf = vc + w * (C_V(cn, tn) - vc);
        }
        else if (THREAD_TYPE(tf) == THREAD_F_WALL)
        {
            uf = 0.0;
            vf = 0.0;
        }
        else if (THREAD_ID(tf) == TOP_ID)
        {
            uf = F_U(f, tf);
            vf = F_V(f, tf);
        }
        else
        {
            uf = uc;
            vf = vc;
        }
        gu[0] += uf * A[0];
        gu[1] += uf * A[1];
        gv[0] += vf * A[0];
        gv[1] += vf * A[1];
    }
    gu[0] /= vol;
    gu[1] /= vol;
    gv[0] /= vol;
    gv[1] /= vol;
}
#endif

DEFINE_ON_DEMAND(start_force)
{
#if !RP_HOST
    zero_udm(Get_Domain(1), UDM_SUX, UDM_FY);
    Message0("start_force: accumulating the Nyborg force from the resolved field\n");
#endif
}

DEFINE_ON_DEMAND(acc_force)
{
#if !RP_HOST
    Domain *d = Get_Domain(1);
    Thread *t;
    cell_t c;
    thread_loop_c(t, d)
    {
        if (!HAS_UDM(t))
            continue;
        begin_c_loop_int(c, t)
        {
            real gu[ND_ND], gv[ND_ND], u = C_U(c, t), v = C_V(c, t), dv;
            gg_grad(c, t, gu, gv);
            dv = gu[0] + gv[1];
            C_UDMI(c, t, UDM_SUX) += gu[0];
            C_UDMI(c, t, UDM_SUY) += gu[1];
            C_UDMI(c, t, UDM_SVX) += gv[0];
            C_UDMI(c, t, UDM_SVY) += gv[1];
            C_UDMI(c, t, UDM_SPX) += u * gu[0] + v * gu[1] + u * dv;
            C_UDMI(c, t, UDM_SPY) += u * gv[0] + v * gv[1] + v * dv;
            C_UDMI(c, t, UDM_SUV) += u * v;
            C_UDMI(c, t, UDM_NF) += 1.0;
        }
        end_c_loop_int(c, t)
    }
#endif
}

/* means -> force in UDM_FX / UDM_FY, interior cells only (UDMs are NOT exchanged to exterior cells after an on-demand
   call; harmless: momentum sources are assembled on interior cells and nothing reads a neighbour's force) */
DEFINE_ON_DEMAND(finish_force)
{
#if !RP_HOST
    Domain *d = Get_Domain(1);
    Thread *t;
    cell_t c;
    real fxmax = 0.0, fymax = 0.0;
    thread_loop_c(t, d)
    {
        if (!HAS_UDM(t))
            continue;
        begin_c_loop_int(c, t)
        {
            real n = C_UDMI(c, t, UDM_NF), nn = C_UDMI(c, t, UDM_N);
            if (n > 0.5 && nn > 0.5)
            {
                real mu = C_UDMI(c, t, UDM_SU) / nn, mv = C_UDMI(c, t, UDM_SV) / nn;
                real mux = C_UDMI(c, t, UDM_SUX) / n, muy = C_UDMI(c, t, UDM_SUY) / n;
                real mvx = C_UDMI(c, t, UDM_SVX) / n, mvy = C_UDMI(c, t, UDM_SVY) / n;
                real mx = mu * mux + mv * muy + mu * (mux + mvy);
                real my = mu * mvx + mv * mvy + mv * (mux + mvy);
                C_UDMI(c, t, UDM_FX) = -RHO * (C_UDMI(c, t, UDM_SPX) / n - mx);
                C_UDMI(c, t, UDM_FY) = -RHO * (C_UDMI(c, t, UDM_SPY) / n - my);
                fxmax = MAX(fxmax, fabs(C_UDMI(c, t, UDM_FX)));
                fymax = MAX(fymax, fabs(C_UDMI(c, t, UDM_FY)));
            }
        }
        end_c_loop_int(c, t)
    }
    fxmax = PRF_GRHIGH1(fxmax);
    fymax = PRF_GRHIGH1(fymax);
    Message0("finish_force: |F_x| max %g N/m3, |F_y| max %g N/m3\n", fxmax, fymax);
#endif
}

/* force_<id>.csv: per cell the force, the mean velocity of phase S (direct streaming) and the fluctuation moments */
DEFINE_ON_DEMAND(dump_force)
{
#if !RP_HOST
    Domain *d = Get_Domain(1);
    Thread *t;
    cell_t c;
    char name[64];
    FILE *fp;
    real x[ND_ND];
#if PARALLEL
    int id = myid;
#else
    int id = 0;
#endif
    sprintf(name, "force_%d.csv", id);
    fp = fopen(name, "w");
    if (fp == NULL)
        return;
    fprintf(fp, "x,y,fx,fy,u_mean,v_mean,uu,vv,uv,n\n");
    thread_loop_c(t, d)
    {
        if (!HAS_UDM(t))
            continue;
        begin_c_loop_int(c, t)
        {
            real nn = C_UDMI(c, t, UDM_N), mu, mv;
            if (nn < 0.5)
                continue;
            mu = C_UDMI(c, t, UDM_SU) / nn;
            mv = C_UDMI(c, t, UDM_SV) / nn;
            C_CENTROID(x, c, t);
            fprintf(fp, "%.9e,%.9e,%.9e,%.9e,%.9e,%.9e,%.9e,%.9e,%.9e,%g\n", x[0], x[1], C_UDMI(c, t, UDM_FX),
                    C_UDMI(c, t, UDM_FY), mu, mv, C_UDMI(c, t, UDM_SUU) / nn - mu * mu,
                    C_UDMI(c, t, UDM_SVV) / nn - mv * mv, C_UDMI(c, t, UDM_SUV) / nn - mu * mv, nn);
        }
        end_c_loop_int(c, t)
    }
    fclose(fp);
#endif
}

DEFINE_ON_DEMAND(stream_on)
{
#if !RP_HOST
    stream_flag = 1;
    Message0("stream_on: steady Nyborg force applied as momentum source\n");
#endif
}

DEFINE_ON_DEMAND(stream_off)
{
#if !RP_HOST
    stream_flag = 0;
#endif
}

#ifdef RESOLVED_DRIFT
/* Stokes drift (Lagrangian minus Eulerian mean) of the flat-wafer wave, carried by the species only (the steady flow
 * field holds the Eulerian streaming). Wave e^{i(KX_AC x - w t)}, u1 = U_T (1 - E), E = exp(-(1-i) z), z = y/delta,
 * dv1/dy = i k U_T (ALPHA_AC + E):  u_SD = k |u1|^2 / (2w) + (1/2w) Re(-i v1* du1/dy)  (-> U_T^2 / (2 c_p) outside).
 * Above the wafer only (inside the slit the liquid does not slide). On this mesh every horizontal row has its
 * vertical faces at one height, so the added flux is divergence-free cell by cell. */
#if !RP_HOST
static int drift_flag = 0;
static real drift_gross = 0.0;                                  /* drift_check: sum of |face flux| [mol/s/m] */
#endif

static real u_sd(real y)
{
    real z, er, ei, wr, wi, ir, ii, v1r, v1i, dur, dui, u1r, u1i, k = KX_AC, U = U_T;
    if (y <= 0.0)
        return 0.0;
    z = y / DELTA_AC;
    er = exp(-z) * cos(z);
    ei = exp(-z) * sin(z);
    u1r = U * (1.0 - er);
    u1i = -U * ei;
    dur = U * (er + ei) / DELTA_AC;
    dui = U * (ei - er) / DELTA_AC;
    wr = 1.0 - er;
    wi = -ei;
    ir = ALPHA_AC * z + 0.5 * (wr - wi);
    ii = 0.5 * (wr + wi);
    v1r = -k * U * DELTA_AC * ii;
    v1i = k * U * DELTA_AC * ir;
    return (k * (u1r * u1r + u1i * u1i) + (-v1i * dur + v1r * dui)) / (2.0 * OMEGA_AC);
}

DEFINE_ON_DEMAND(drift_on)
{
#if !RP_HOST
    drift_flag = 1;
    Message0("drift_on: species carried by the Stokes drift too (u_SD outside the layer %g m/s)\n", u_sd(1e3 * DELTA_AC));
#endif
}

DEFINE_ON_DEMAND(drift_off)
{
#if !RP_HOST
    drift_flag = 0;
#endif
}

/* advective flux u_SD c through the vertical faces of cell c, as a cell source [mol/m3/s]; central face value */
static real drift_src(cell_t c, Thread *t, int i, real *dsd)
{
    int n;
    real s = 0.0, diag = 0.0;
    *dsd = 0.0;
#if !RP_HOST
    if (!drift_flag)
        return 0.0;
    c_face_loop(c, t, n)
    {
        face_t f = C_FACE(c, t, n);
        Thread *tf = C_FACE_THREAD(c, t, n);
        cell_t cn;
        Thread *tn;
        real A[ND_ND], xf[ND_ND], q, cf;
        F_AREA(A, f, tf);
        if (fabs(A[0]) < 10.0 * fabs(A[1]))
            continue;
        F_CENTROID(xf, f, tf);
        if (F_C0(f, tf) != c || THREAD_T0(tf) != t)
            A[0] = -A[0];                                       /* outward from c */
        q = u_sd(xf[1]) * A[0];                                 /* outward volume flux [m2/s per m depth] */
        if (q == 0.0)
            continue;
        if (BOUNDARY_FACE_THREAD_P(tf))
            /* review C1 (2026-12-21): Fluent may store the periodic seam (and its shadow) as boundary faces with no
               neighbour cell; use the cell's own value on both sides of the seam so the drift crosses it (field is
               uniform along x there). Walls with u_SD != 0 do not exist: vertical walls are below the wafer. */
            cf = cell_c(c, t, i);
        else
        {
            if (F_C0(f, tf) == c && THREAD_T0(tf) == t) { cn = F_C1(f, tf); tn = THREAD_T1(tf); }
            else { cn = F_C0(f, tf); tn = THREAD_T0(tf); }
            if (!HAS_UDS(tn))
                continue;
            cf = 0.5 * (cell_c(c, t, i) + cell_c(cn, tn, i));
        }
        s -= q * cf;
        drift_gross += fabs(q * cf);
        if (q > 0.0)
            diag -= 0.5 * q * RHO;
    }
    *dsd = diag / C_VOLUME(c, t);
#endif
    return s / C_VOLUME(c, t);
}
#endif

#ifdef RESOLVED_DRIFT
/* review C1: drift_check_<id>.csv = sum over cells of the drift source x volume for H2 (must be ~0: the drift only
   moves H2 sideways), the sum of its magnitude, and the gross face flux sum |u_SD c A| (the right yardstick: each
   cell source is a near-cancelling difference of face fluxes, so sum|source| is itself tiny) [mol/s per m depth] */
DEFINE_ON_DEMAND(drift_check)
{
#if !RP_HOST
    Domain *d = Get_Domain(1);
    Thread *t;
    cell_t c;
    char name[64];
    FILE *fp;
    real net = 0.0, mag = 0.0;
#if PARALLEL
    int id = myid;
#else
    int id = 0;
#endif
    drift_gross = 0.0;
    thread_loop_c(t, d)
    {
        if (!HAS_UDS(t))
            continue;
        begin_c_loop_int(c, t)
        {
            real dd, sv = drift_src(c, t, 2, &dd) * C_VOLUME(c, t);
            net += sv;
            mag += fabs(sv);
        }
        end_c_loop_int(c, t)
    }
    sprintf(name, "drift_check_%d.csv", id);
    fp = fopen(name, "w");
    if (fp == NULL)
        return;
    fprintf(fp, "net,mag,gross\n%.12e,%.12e,%.12e\n", net, mag, drift_gross);
    fclose(fp);
#endif
}
#endif
