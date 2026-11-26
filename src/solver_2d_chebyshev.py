# redo/baseline/versions/v1_3/src/solver_2d_chebyshev.py
"""
Exact Scale-Adaptive 2D Anonymous Linear Pricing Solver (tau_prio, sigma_unit) for v1.3:
  - Exact Fraction polygon clipping P(a; u) + Vectorized NumPy pre-filter + 100% Exact Fraction confirmation.
  - SymLP Safe Unique-Region Center (strictly PROHIBITS AsymOwnLP) with safe K=5 fallback
    (max_cells & max_wall_s guard + explicit symlp_truncated flag).
  - Strict BB Conditional Pareto-IR Rebate (`compute_conditional_ir_rebate`, sum_i t_i == 0) checking Leader
    post-rebate gain directly under CVaR subadditivity.
  - Weak BB Closed-System Cost-Sharing Pareto-IR (`compute_wbb_ir_rebate`, sum_i s_i + s_L == 0; V12-S2)
    strictly separated from Strict BB so teams reimburse Leader expansion fee iff total individual surplus >= 0.
  - Clean 1D Tau Comparator with lump-sum rebates strictly DISABLED on 1D_Tau_Unique.
"""
from fractions import Fraction as F
import math
import time

import numpy as np
from scipy.optimize import linprog
from shapely.geometry import Polygon as ShapelyPolygon


def j_sys_exact(u: int, a: tuple, profile_stats: dict, lam: F, fee: F) -> F:
    """Unified coherent system objective: J_sys(u, a) = (1 + lam)*fee*u + E[L_phys] + lam*CVaR_90(L_phys)."""
    st = profile_stats[a]["total"]
    return (F(1) + lam) * fee * F(u) + st["mean"] + lam * st["cvar"]


def team_jt_phys_map(feas_u1: list, profile_stats: dict, lam: F, k_teams: int) -> dict:
    return {
        a: tuple(
            profile_stats[a]["team"][i]["mean"] + lam * profile_stats[a]["team"][i]["cvar"]
            for i in range(k_teams)
        )
        for a in feas_u1
    }


def leader_rho_map(feas_u1: list, profile_stats: dict, lam: F) -> dict:
    """Exact per-profile Leader physical risk rho_lam(l_L(a)) where l_L(a,y) = L_phys - sum_i l_i (V10-S6)."""
    return {
        a: profile_stats[a]["leader"]["mean"] + lam * profile_stats[a]["leader"]["cvar"]
        for a in feas_u1
    }


def transfers_2d(modes: list, a: tuple, tau: F, sigma: F) -> tuple:
    """2D budget-balanced anonymous linear transfers for K >= 2 teams (exact marginal coef = 1)."""
    k = len(modes)
    if tau == 0 and sigma == 0:
        return tuple(F(0) for _ in range(k))
    denom = F(k - 1)
    bs = [F(int(modes[i][a[i]]["priority_boost"])) for i in range(k)]
    ws = [F(int(modes[i][a[i]]["units"])) for i in range(k)]
    tb, tw = sum(bs), sum(ws)
    ts = tuple(
        tau * (bs[i] - (tb - bs[i]) / denom) - sigma * (ws[i] - (tw - ws[i]) / denom)
        for i in range(k)
    )
    if sum(ts) != 0:
        raise ArithmeticError("2D transfer budget balance violated")
    return ts


def compute_regret_2d(a: tuple, feas_set: set, jt_phys: dict, modes: list, lam: F, tau: F, sigma: F) -> tuple:
    """Return (r_max, v_ni, witness_team, witness_mode) under 2D pricing (tau, sigma)."""
    k = len(modes)
    factor = F(1) + lam
    r_teams = []
    wit_team = None
    wit_mode = None
    best_all = F(0)
    for i in range(k):
        bi_a = int(modes[i][a[i]]["priority_boost"])
        wi_a = int(modes[i][a[i]]["units"])
        best_i = F(0)
        for m_idx in range(len(modes[i])):
            if m_idx == a[i]:
                continue
            b = a[:i] + (m_idx,) + a[i + 1 :]
            if b not in feas_set:
                continue
            db = int(modes[i][m_idx]["priority_boost"]) - bi_a
            dw = int(modes[i][m_idx]["units"]) - wi_a
            gain = (jt_phys[a][i] - jt_phys[b][i]) - factor * (tau * db - sigma * dw)
            if gain > best_i:
                best_i = gain
                if gain > best_all:
                    best_all = gain
                    wit_team = i
                    wit_mode = m_idx
        r_teams.append(best_i)
    r_max = max(r_teams)
    v_ni = sum(r_teams)
    if not (r_max <= v_ni <= F(k) * r_max):
        raise ArithmeticError("Violated r_max <= V_NI <= K * r_max")
    return r_max, v_ni, wit_team, wit_mode


def exact_eq_set_2d(feas_list: list, feas_set: set, jt_phys: dict, modes: list, lam: F, tau: F, sigma: F) -> list:
    """Exact Fraction equilibrium set E(tau, sigma) across feas_list."""
    return [a for a in feas_list if compute_regret_2d(a, feas_set, jt_phys, modes, lam, tau, sigma)[0] == 0]


# ---------------------------------------------------------------------------
# Exact Rational 2D Polygon Clipping & Chebyshev Interior Center
# ---------------------------------------------------------------------------
def clip_polygon_halfplane(poly: list, a_coef: F, b_coef: F, rhs: F) -> list:
    if not poly:
        return []
    out = []
    n = len(poly)
    for i in range(n):
        p1 = poly[i]
        p2 = poly[(i + 1) % n]
        v1 = a_coef * p1[0] + b_coef * p1[1] - rhs
        v2 = a_coef * p2[0] + b_coef * p2[1] - rhs
        in1 = v1 >= 0
        in2 = v2 >= 0
        if in1 and in2:
            out.append(p2)
        elif in1 and not in2:
            t = v1 / (v1 - v2)
            out.append((p1[0] + t * (p2[0] - p1[0]), p1[1] + t * (p2[1] - p1[1])))
        elif not in1 and in2:
            t = v1 / (v1 - v2)
            out.append((p1[0] + t * (p2[0] - p1[0]), p1[1] + t * (p2[1] - p1[1])))
            out.append(p2)
    dedup = []
    for pt in out:
        if not dedup or pt != dedup[-1]:
            dedup.append(pt)
    if len(dedup) > 1 and dedup[0] == dedup[-1]:
        dedup.pop()
    return dedup


def adaptive_box_bounds(feas_list: list, jt_phys: dict, lam: F) -> tuple:
    vals = [jt_phys[a][i] for a in feas_list for i in range(len(jt_phys[a]))]
    spread = float(max(vals) - min(vals)) if vals else 1.0
    factor = float(F(1) + lam)
    m_int = max(32, int(math.ceil(4.0 * spread / max(1e-9, factor))) + 16)
    return F(m_int), F(m_int)


def polygon_for_profile_2d(a: tuple, feas_set: set, jt_phys: dict, modes: list, lam: F, tau_max: F, sigma_max: F):
    k = len(modes)
    factor = F(1) + lam
    poly = [(F(0), -sigma_max), (tau_max, -sigma_max), (tau_max, sigma_max), (F(0), sigma_max)]
    ineqs = [
        (F(1), F(0), F(0)),
        (F(-1), F(0), -tau_max),
        (F(0), F(1), -sigma_max),
        (F(0), F(-1), -sigma_max),
    ]
    tightest = {}
    for i in range(k):
        bi_a = int(modes[i][a[i]]["priority_boost"])
        wi_a = int(modes[i][a[i]]["units"])
        for m_idx in range(len(modes[i])):
            if m_idx == a[i]:
                continue
            b = a[:i] + (m_idx,) + a[i + 1 :]
            if b not in feas_set:
                continue
            db = int(modes[i][m_idx]["priority_boost"]) - bi_a
            dw = int(modes[i][m_idx]["units"]) - wi_a
            rhs = (jt_phys[a][i] - jt_phys[b][i]) / factor
            if db == 0 and dw == 0:
                if rhs > 0:
                    return [], []
                continue
            g = math.gcd(abs(db), abs(dw))
            key = (db // g, (-dw) // g)
            r_norm = rhs / F(g)
            prev = tightest.get(key)
            if prev is None or r_norm > prev:
                tightest[key] = r_norm

    for (ac, bc), rhs in tightest.items():
        acf, bcf = F(ac), F(bc)
        ineqs.append((acf, bcf, rhs))
        poly = clip_polygon_halfplane(poly, acf, bcf, rhs)
        if not poly:
            return [], []
    return poly, ineqs


def chebyshev_center_2d(ineqs: list, r_cap=None):
    A_ub = []
    b_ub = []
    for a_c, b_c, rhs in ineqs:
        af, bf, rf = float(a_c), float(b_c), float(rhs)
        norm = math.hypot(af, bf)
        if norm < 1e-12:
            continue
        A_ub.append([-af, -bf, norm])
        b_ub.append(-rf)
    r_bounds = (0.0, float(r_cap)) if r_cap is not None else (0.0, None)
    res = linprog(
        [0.0, 0.0, -1.0],
        A_ub=np.array(A_ub, dtype=float),
        b_ub=np.array(b_ub, dtype=float),
        bounds=[(None, None), (None, None), r_bounds],
        method="highs",
    )
    if not res.success:
        return None
    tau_f, sig_f, r_f = res.x
    return (F(tau_f).limit_denominator(100000), F(sig_f).limit_denominator(100000), float(r_f))


def operating_chebyshev_center_2d(a: tuple, feas_set: set, jt_phys: dict, modes: list, lam: F, raw_ineqs: list, raw_poly: list):
    v_lb = min(raw_poly, key=lambda p: (p[0], abs(p[1])))
    rhs_vals = [abs(float(rhs)) / max(1.0, math.hypot(float(ac), float(bc))) for ac, bc, rhs in raw_ineqs[4:]]
    local_scale = max(4.0, max(rhs_vals, default=4.0), float(v_lb[0]) + 4.0, abs(float(v_lb[1])) + 4.0)
    t_cap = F(int(math.ceil(local_scale * 2.0)) + 4)
    s_cap = F(int(math.ceil(local_scale * 2.0)) + 4)
    trust_ineqs = [
        (F(1), F(0), F(0)),
        (F(-1), F(0), -t_cap),
        (F(0), F(1), -s_cap),
        (F(0), F(-1), -s_cap),
    ] + list(raw_ineqs[4:])
    cc = chebyshev_center_2d(trust_ineqs)
    if cc is not None:
        tc, sc, rad = cc
        if compute_regret_2d(a, feas_set, jt_phys, modes, lam, tc, sc)[0] == 0:
            return (tc, sc, rad)
    cx = sum(p[0] for p in raw_poly) / F(len(raw_poly))
    cy = sum(p[1] for p in raw_poly) / F(len(raw_poly))
    return (cx, cy, 0.0)


def point_margin_to_ineqs(pt: tuple, ineqs_nonbox: list) -> float:
    tf, sf = float(pt[0]), float(pt[1])
    if not ineqs_nonbox:
        return 1e6
    best = float("inf")
    for ac, bc, rhs in ineqs_nonbox:
        af, bf, rf = float(ac), float(bc), float(rhs)
        norm = math.hypot(af, bf)
        if norm < 1e-12:
            continue
        m = (af * tf + bf * sf - rf) / norm
        if m < best:
            best = m
    return best if math.isfinite(best) else 0.0


def _canonical_edge_line(p1, p2):
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    if dx == 0 and dy == 0:
        return None
    al, bl = -dy, dx
    rl = al * p1[0] + bl * p1[1]
    if al != 0:
        return (F(1), bl / al, rl / al)
    if bl != 0:
        return (F(0), F(1), rl / bl)
    return None


def _poly_to_shapely(poly: list):
    if len(poly) < 3:
        return None
    pts = [(float(x), float(y)) for x, y in poly]
    sp = ShapelyPolygon(pts)
    if not sp.is_valid:
        sp = sp.buffer(0)
    return sp if (not sp.is_empty and sp.area > 0.0) else None


class _VectorizedPolygonOracle:
    """Batch NumPy float64 containment pre-filter + 100% exact Fraction confirmation."""

    def __init__(self, active_keys: list, ineqs_map: dict, tau_max: F, sigma_max: F):
        self.active_keys = active_keys
        self.ineqs_exact = [ineqs_map[a][4:] for a in active_keys]
        self.tau_max = tau_max
        self.sigma_max = sigma_max
        self.n_polys = len(active_keys)

        a_list, b_list, r_list, p_idx_list = [], [], [], []
        self.has_ineqs = np.zeros(self.n_polys, dtype=bool)
        for p_idx, ex in enumerate(self.ineqs_exact):
            if ex:
                self.has_ineqs[p_idx] = True
                for ac, bc, rhs in ex:
                    a_list.append(float(ac))
                    b_list.append(float(bc))
                    r_list.append(float(rhs))
                    p_idx_list.append(p_idx)
        if a_list:
            self.A = np.column_stack([np.array(a_list, dtype=float), np.array(b_list, dtype=float)])
            self.rhs = np.array(r_list, dtype=float) - 1e-7
            self.poly_idx = np.array(p_idx_list, dtype=np.int32)
        else:
            self.A = np.zeros((0, 2), dtype=float)
            self.rhs = np.zeros(0, dtype=float)
            self.poly_idx = np.zeros(0, dtype=np.int32)

    def evaluate_batch(self, pts_list: list) -> dict:
        valid = [
            pt for pt in pts_list
            if F(0) <= pt[0] <= self.tau_max and -self.sigma_max <= pt[1] <= self.sigma_max
        ]
        if not valid or self.n_polys == 0:
            return {}

        P = np.array([[float(pt[0]), float(pt[1])] for pt in valid], dtype=float)
        out = {}
        chunk = 1024
        for start in range(0, len(valid), chunk):
            sub_pts = valid[start : start + chunk]
            P_c = P[start : start + chunk]
            C = len(sub_pts)
            pass_mat = np.ones((C, self.n_polys), dtype=bool)
            if len(self.rhs) > 0:
                vals = self.A @ P_c.T
                viols = vals < self.rhs[:, None]
                bad_m, bad_c = np.nonzero(viols)
                if len(bad_m) > 0:
                    pass_mat[bad_c, self.poly_idx[bad_m]] = False

            for local_i, pt in enumerate(sub_pts):
                cand_polys = np.nonzero(pass_mat[local_i])[0]
                if len(cand_polys) == 0:
                    continue
                t_val, s_val = pt
                eqs = []
                for p_idx in cand_polys:
                    ok = True
                    for ac, bc, rhs in self.ineqs_exact[p_idx]:
                        if ac * t_val + bc * s_val < rhs:
                            ok = False
                            break
                    if ok:
                        eqs.append(self.active_keys[p_idx])
                if eqs:
                    out[pt] = eqs
        return out


# ---------------------------------------------------------------------------
# Safe SymLP Center on Exact Unique Region U(a*) = P(a*) \ union_{b != a*} P(b)
# Fixes V10-S9; STRICTLY PROHIBITS AsymOwnLP!
# ---------------------------------------------------------------------------
def solve_unique_region_symlp(
    a_star: tuple,
    ch2d_u: dict,
    feas_set: set,
    jt_phys: dict,
    modes: list,
    lam: F,
    fallback_pt: tuple,
    max_cells: int = 4096,
    max_wall_s: float = None,
) -> dict:
    """
    Decompose U(a*) = P(a*) \\ union_{b != a*} P(b) inside the local trust box into maximal convex
    separating cells and solve the symmetric Chebyshev LP:
        max r  s.t.  d_own(tau, sigma) >= r,  d_rival(tau, sigma) >= r.
    Every accepted point is verified via exact Fraction oracle E_in(tau, sigma) == [a*].
    If max_cells or max_wall_s is hit (e.g. K=5 scalability), safely falls back to the best verified
    Phase-3 unique point (or best SymLP cell found so far) and reports symlp_truncated=True.
    """
    t0 = time.perf_counter()
    raw_poly = ch2d_u["polys"][a_star]
    raw_ineqs = ch2d_u["ineqs"][a_star]
    tau_max = ch2d_u["tau_max"]
    sigma_max = ch2d_u["sigma_max"]
    oracle = ch2d_u["oracle"]

    v_lb = min(raw_poly, key=lambda p: (p[0], abs(p[1])))
    rhs_vals = [abs(float(rhs)) / max(1.0, math.hypot(float(ac), float(bc))) for ac, bc, rhs in raw_ineqs[4:]]
    local_scale = max(4.0, max(rhs_vals, default=4.0), float(v_lb[0]) + 4.0, abs(float(v_lb[1])) + 4.0)
    t_cap = min(tau_max, F(int(math.ceil(local_scale * 2.0)) + 4))
    s_cap = min(sigma_max, F(int(math.ceil(local_scale * 2.0)) + 4))

    box_ineqs = [
        (F(1), F(0), F(0)),
        (F(-1), F(0), -t_cap),
        (F(0), F(1), -s_cap),
        (F(0), F(-1), -s_cap),
    ]
    own_nonbox = list(raw_ineqs[4:])
    trust_poly = [(F(0), -s_cap), (t_cap, -s_cap), (t_cap, s_cap), (F(0), s_cap)]
    for ac, bc, rhs in own_nonbox:
        trust_poly = clip_polygon_halfplane(trust_poly, ac, bc, rhs)
        if not trust_poly:
            trust_poly = list(raw_poly)
            box_ineqs = list(raw_ineqs[:4])
            t_cap, s_cap = tau_max, sigma_max
            break

    sp_a = _poly_to_shapely(trust_poly)
    overlapping_rivals = []
    if sp_a is not None:
        bb_a = sp_a.bounds
        for b, b_poly in ch2d_u["polys"].items():
            if b == a_star:
                continue
            sp_b = _poly_to_shapely(b_poly)
            if sp_b is None:
                continue
            bb_b = sp_b.bounds
            if bb_a[2] < bb_b[0] - 1e-9 or bb_b[2] < bb_a[0] - 1e-9 or bb_a[3] < bb_b[1] - 1e-9 or bb_b[3] < bb_a[1] - 1e-9:
                continue
            if sp_a.intersects(sp_b):
                overlapping_rivals.append((b, sp_b, ch2d_u["ineqs"][b][4:]))

    cells = []
    truncated = [False]

    def _branch(cur_poly, cur_rival_ineqs, rival_idx):
        if len(cells) >= max_cells or (max_wall_s is not None and (time.perf_counter() - t0) > max_wall_s):
            truncated[0] = True
            return
        if not cur_poly:
            return
        if rival_idx >= len(overlapping_rivals):
            cells.append((cur_poly, cur_rival_ineqs))
            return
        _, sp_b, b_ineqs = overlapping_rivals[rival_idx]
        sp_cur = _poly_to_shapely(cur_poly)
        if sp_cur is None:
            return
        if not sp_cur.intersects(sp_b):
            _branch(cur_poly, cur_rival_ineqs, rival_idx + 1)
            return
        for ac, bc, rhs in b_ineqs:
            if len(cells) >= max_cells or (max_wall_s is not None and (time.perf_counter() - t0) > max_wall_s):
                truncated[0] = True
                return
            sub_poly = clip_polygon_halfplane(cur_poly, -ac, -bc, -rhs)
            if len(sub_poly) >= 3:
                sp_sub = _poly_to_shapely(sub_poly)
                if sp_sub is not None and sp_sub.area > 1e-10:
                    _branch(sub_poly, cur_rival_ineqs + [(-ac, -bc, -rhs)], rival_idx + 1)

    _branch(trust_poly, [], 0)

    def _confirm_exact_unique(x_f: float, y_f: float):
        for den in (100000, 1000000):
            tx = F(x_f).limit_denominator(den)
            sy = F(y_f).limit_denominator(den)
            if F(0) <= tx <= tau_max and -sigma_max <= sy <= sigma_max:
                ev = oracle.evaluate_batch([(tx, sy)])
                if ev.get((tx, sy)) == [a_star]:
                    if compute_regret_2d(a_star, feas_set, jt_phys, modes, lam, tx, sy)[0] == 0:
                        return (tx, sy)
        return None

    best_r = -1.0
    best_pt = fallback_pt
    used_symlp = False

    if cells:
        for _, rival_ineqs in cells:
            if max_wall_s is not None and (time.perf_counter() - t0) > max_wall_s:
                truncated[0] = True
                break
            A_ub, b_ub = [], []
            for ac, bc, rhs in box_ineqs:
                A_ub.append([-float(ac), -float(bc), 0.0])
                b_ub.append(-float(rhs))
            for ac, bc, rhs in own_nonbox:
                af, bf, rf = float(ac), float(bc), float(rhs)
                norm = math.hypot(af, bf)
                if norm > 1e-12:
                    A_ub.append([-af, -bf, norm])
                    b_ub.append(-rf)
            for ac, bc, rhs in rival_ineqs:
                af, bf, rf = float(ac), float(bc), float(rhs)
                norm = math.hypot(af, bf)
                if norm > 1e-12:
                    A_ub.append([-af, -bf, norm])
                    b_ub.append(-rf)
            res_s = linprog(
                [0.0, 0.0, -1.0],
                A_ub=np.array(A_ub, dtype=float),
                b_ub=np.array(b_ub, dtype=float),
                bounds=[(0.0, float(t_cap)), (-float(s_cap), float(s_cap)), (0.0, None)],
                method="highs",
            )
            if res_s.success and float(res_s.x[2]) > max(1e-7, best_r):
                pt_ok = _confirm_exact_unique(float(res_s.x[0]), float(res_s.x[1]))
                if pt_ok is not None:
                    best_r = float(res_s.x[2])
                    best_pt = pt_ok
                    used_symlp = True

    # If truncated and no SymLP cell confirmed, safely keep verified Phase 3 fallback point
    own_margin = point_margin_to_ineqs(best_pt, own_nonbox)
    return {
        "pt": best_pt,
        "sym_radius": round(best_r, 5) if used_symlp else 0.0,
        "own_margin": round(own_margin, 5),
        "used_symlp": used_symlp,
        "symlp_truncated": bool(truncated[0]),
        "n_overlapping_rivals": len(overlapping_rivals),
        "n_sep_cells": len(cells),
    }


def solve_2d_chambers(
    feas_list: list,
    feas_set: set,
    jt_phys: dict,
    modes: list,
    lam: F,
    use_bbox_pruning: bool = True,
    j_sys_map: dict = None,
) -> dict:
    tau_max, sigma_max = adaptive_box_bounds(feas_list, jt_phys, lam)
    polys = {}
    ineqs_map = {}
    centers = {}
    poly_lines = {}
    seed_pts = {(F(0), F(0))}

    centroids = {}
    for a in feas_list:
        poly, ineqs = polygon_for_profile_2d(a, feas_set, jt_phys, modes, lam, tau_max=tau_max, sigma_max=sigma_max)
        if not poly:
            continue
        polys[a] = poly
        ineqs_map[a] = ineqs
        xs_p = [p[0] for p in poly]
        ys_p = [p[1] for p in poly]
        cx = sum(xs_p) / F(len(poly))
        cy = sum(ys_p) / F(len(poly))
        centroids[a] = (cx, cy)
        seed_pts.add((cx, cy))

        lines_a = set()
        n_p = len(poly)
        for idx, v in enumerate(poly):
            seed_pts.add(v)
            seed_pts.add(((v[0] * F(9) + cx) / F(10), (v[1] * F(9) + cy) / F(10)))
            p2 = poly[(idx + 1) % n_p]
            mid = ((v[0] + p2[0]) / F(2), (v[1] + p2[1]) / F(2))
            seed_pts.add(mid)
            seed_pts.add(((mid[0] * F(9) + cx) / F(10), (mid[1] * F(9) + cy) / F(10)))
            cl = _canonical_edge_line(v, p2)
            if cl is not None:
                lines_a.add(cl)
        poly_lines[a] = lines_a

    active_keys = list(polys.keys())
    if (not use_bbox_pruning) or (j_sys_map is None) or (len(active_keys) <= 80):
        cheb_targets = set(active_keys)
    else:
        cheb_targets = set(sorted(active_keys, key=lambda a: (j_sys_map[a], a))[:40])
    for a in active_keys:
        if a in cheb_targets:
            tc, sc, rad = operating_chebyshev_center_2d(a, feas_set, jt_phys, modes, lam, ineqs_map[a], polys[a])
            centers[a] = (tc, sc, rad)
            seed_pts.add((tc, sc))
        else:
            cx, cy = centroids[a]
            centers[a] = (cx, cy, point_margin_to_ineqs((cx, cy), ineqs_map[a][4:]))
    oracle = _VectorizedPolygonOracle(active_keys, ineqs_map, tau_max, sigma_max)

    eq_by_pt = oracle.evaluate_batch(list(seed_pts))

    extra_pts = set()
    if (not use_bbox_pruning) or (j_sys_map is None) or (len(active_keys) <= 35):
        all_lines = sorted({ln for lset in poly_lines.values() for ln in lset})
        nl = len(all_lines)
        arr_verts = set()
        for i1 in range(nl):
            a1, b1, r1 = all_lines[i1]
            for i2 in range(i1 + 1, nl):
                a2, b2, r2 = all_lines[i2]
                det = a1 * b2 - a2 * b1
                if det == 0:
                    continue
                tx = (r1 * b2 - r2 * b1) / det
                sy = (a1 * r2 - a2 * r1) / det
                if F(0) <= tx <= tau_max and -sigma_max <= sy <= sigma_max:
                    pt = (tx, sy)
                    arr_verts.add(pt)
                    extra_pts.add(pt)
        if arr_verts:
            ys = sorted({pt[1] for pt in arr_verts})
            xs = sorted({pt[0] for pt in arr_verts})
            x_probes = [F(0), tau_max / F(2)]
            if len(xs) >= 2:
                x_probes.append((xs[0] + xs[1]) / F(2))
                x_probes.append((xs[-2] + xs[-1]) / F(2))
                if len(xs) >= 4:
                    x_probes.append(xs[len(xs) // 2])
            y_indices = range(len(ys) - 1) if len(ys) <= 64 else [int(i * (len(ys) - 2) / 63) for i in range(64)]
            for iy in y_indices:
                ymid = (ys[iy] + ys[iy + 1]) / F(2)
                for xp in x_probes:
                    extra_pts.add((xp, ymid))
        new_eq = oracle.evaluate_batch(list(extra_pts - set(eq_by_pt.keys())))
        eq_by_pt.update(new_eq)
    else:
        best_pess = min((max(j_sys_map[a] for a in eqt) for eqt in eq_by_pt.values()), default=None)
        best_uniq = min((j_sys_map[eqt[0]] for eqt in eq_by_pt.values() if len(eqt) == 1), default=None)
        sorted_active = sorted(active_keys, key=lambda a: (j_sys_map[a], a))
        cutoff_j = best_pess
        if best_uniq is not None and (cutoff_j is None or best_uniq > cutoff_j):
            cutoff_j = best_uniq
        focus_polys = [a for a in sorted_active if cutoff_j is None or j_sys_map[a] <= cutoff_j][:30]
        focus_lines = set()
        for a in focus_polys:
            focus_lines.update(poly_lines[a])
            tc, sc, _ = centers[a]
            for b in eq_by_pt.get((tc, sc), []):
                focus_lines.update(poly_lines[b])
        fl_list = sorted(focus_lines)
        nfl = len(fl_list)
        for i1 in range(nfl):
            a1, b1, r1 = fl_list[i1]
            for i2 in range(i1 + 1, nfl):
                a2, b2, r2 = fl_list[i2]
                det = a1 * b2 - a2 * b1
                if det == 0:
                    continue
                tx = (r1 * b2 - r2 * b1) / det
                sy = (a1 * r2 - a2 * r1) / det
                if F(0) <= tx <= tau_max and -sigma_max <= sy <= sigma_max:
                    extra_pts.add((tx, sy))
        if extra_pts:
            eq_by_pt.update(oracle.evaluate_batch(list(extra_pts - set(eq_by_pt.keys()))))

    # Phase 3: Targeted facet-complement Chebyshev LP
    uniq_found = {eqs[0] for eqs in eq_by_pt.values() if len(eqs) == 1}
    best_uniq_val = min((j_sys_map[a] for a in uniq_found), default=None) if j_sys_map else None
    probe_order = sorted(active_keys, key=lambda a: (j_sys_map[a], a)) if j_sys_map else active_keys
    if use_bbox_pruning and j_sys_map is not None and len(active_keys) > 80:
        probe_order = probe_order[:25]
    max_lp_probes = 120 if (use_bbox_pruning and len(active_keys) > 80) else 100000
    lp_calls = 0
    facet_cands = []
    for a in probe_order:
        if lp_calls >= max_lp_probes:
            break
        if a in uniq_found:
            continue
        if best_uniq_val is not None and j_sys_map is not None and j_sys_map[a] >= best_uniq_val:
            break
        tc, sc, _ = centers[a]
        eq_c = eq_by_pt.get((tc, sc), [])
        if len(eq_c) <= 1:
            continue
        for b in eq_c:
            if b == a or lp_calls >= max_lp_probes:
                continue
            for ac, bc, rhs in ineqs_map[b][4:]:
                if lp_calls >= max_lp_probes:
                    break
                probe_ineqs = list(ineqs_map[a]) + [(-ac, -bc, -rhs + F(1, 100))]
                cc = chebyshev_center_2d(probe_ineqs)
                lp_calls += 1
                if cc is not None:
                    facet_cands.append((cc[0], cc[1]))
    if facet_cands:
        eq_by_pt.update(oracle.evaluate_batch(list(set(facet_cands) - set(eq_by_pt.keys()))))

    return {
        "tau_max": tau_max,
        "sigma_max": sigma_max,
        "polys": polys,
        "ineqs": ineqs_map,
        "centers": centers,
        "eq_by_pt": eq_by_pt,
        "oracle": oracle,
    }


# ---------------------------------------------------------------------------
# Clean 1D Tau Comparator (No Code 1, ZERO hidden lump-sum rebates)
# ---------------------------------------------------------------------------
def solve_1d_tau_chambers(feas_list: list, feas_set: set, jt_phys: dict, modes: list, lam: F) -> dict:
    k = len(modes)
    factor = F(1) + lam
    intervals = {}
    for a in feas_list:
        lb = F(0)
        ub = None
        ok = True
        for i in range(k):
            bi_a = int(modes[i][a[i]]["priority_boost"])
            for m_idx in range(len(modes[i])):
                if m_idx == a[i]:
                    continue
                b = a[:i] + (m_idx,) + a[i + 1 :]
                if b not in feas_set:
                    continue
                db = int(modes[i][m_idx]["priority_boost"]) - bi_a
                dj = jt_phys[b][i] - jt_phys[a][i]
                if db == 0:
                    if dj < 0:
                        ok = False
                        break
                elif db > 0:
                    req = (-dj) / (factor * db)
                    if req > lb:
                        lb = req
                else:
                    cap = dj / (factor * (-db))
                    if cap < 0:
                        ok = False
                        break
                    if ub is None or cap < ub:
                        ub = cap
            if not ok:
                break
        if ok and (ub is None or lb <= ub):
            intervals[a] = (lb, ub)

    bpts = {F(0)}
    for lb, ub in intervals.values():
        bpts.add(lb)
        if ub is not None:
            bpts.add(ub)
    bpts_sorted = sorted(bpts)
    cands = set(bpts_sorted)
    for idx in range(len(bpts_sorted) - 1):
        cands.add((bpts_sorted[idx] + bpts_sorted[idx + 1]) / F(2))
    cands.add(bpts_sorted[-1] + F(1))
    tau_candidates = sorted(cands)
    eq_by_tau = {
        tau: [
            a for a in feas_list
            if (a in intervals) and (intervals[a][0] <= tau) and (intervals[a][1] is None or tau <= intervals[a][1])
        ]
        for tau in tau_candidates
    }
    return {"intervals": intervals, "tau_candidates": tau_candidates, "eq_by_tau": eq_by_tau}


# ---------------------------------------------------------------------------
# Conditional Lump-Sum IR-Certified Rebate with Direct Leader IR Check under CVaR (V10-S6)
# ---------------------------------------------------------------------------
def compute_conditional_ir_rebate(
    is_unique: bool,
    jt_phys_a: tuple,
    transfers_a: tuple,
    j_sys_a: F,
    ref_jt: tuple,
    ref_j_sys: F,
    lam: F,
    leader_rho_a: F = None,
    leader_rho_ref: F = None,
    u_a: int = 0,
    fee: F = F(0),
) -> dict:
    """
    Compute fixed lump-sum rebates s_i ONLY when |E| == 1 AND authorized.
    Fixes V10-S6 (CVaR subadditivity Leader IR trap):
      Under coherent mean-CVaR (lam > 0), J_sys(ref) - J_sys(a*) >= 0 is NOT sufficient for
      Leader post-rebate Individual Rationality! When team gains < team harms (subsidy needed),
      we DIRECTLY check:
        delta_J_leader_post = (leader_rho_ref - leader_rho_a - (1+lam)*fee*u_a) - (1+lam)*subsidy_cash >= 0.
      NEVER certifies when Leader suffers a net post-rebate loss!
    """
    k = len(jt_phys_a)
    factor = F(1) + lam
    net_jt = tuple(jt_phys_a[i] + factor * transfers_a[i] for i in range(k))
    zeros = tuple(F(0) for _ in range(k))

    if ref_jt is None:
        return {
            "eligible": False,
            "budget_balance_mode": "strict_bb",
            "reason": "no_reference_profile",
            "lump_sum_offsets": zeros,
            "leader_lump_sum_offset": F(0),
            "worst_harm_raw": F(0),
            "worst_harm_after_rebate": F(0),
            "ir_cert_team_bb": False,
            "ir_cert_sys_surplus": False,
            "ir_cert_pareto": False,
            "leader_subsidy_used": F(0),
            "leader_post_gain": None,
            "total_individual_surplus": None,
            "wbb_pareto_feasible": None,
            "cvar_subadditivity_blocked": False,
        }

    harms = [max(F(0), net_jt[i] - ref_jt[i]) for i in range(k)]
    gains = [max(F(0), ref_jt[i] - net_jt[i]) for i in range(k)]
    worst_raw = max(harms)

    # Exact Leader pre-rebate coherent gain (when leader_rho_a/ref provided)
    leader_pre_gain = None
    total_ind_surplus = None
    wbb_feasible = None
    if leader_rho_a is not None and leader_rho_ref is not None:
        leader_pre_gain = (leader_rho_ref - leader_rho_a) - factor * fee * F(u_a)
        total_ind_surplus = sum(gains, F(0)) - sum(harms, F(0)) + leader_pre_gain
        wbb_feasible = (total_ind_surplus >= 0)

    if not is_unique:
        return {
            "eligible": False,
            "budget_balance_mode": "strict_bb",
            "reason": "not_unique_or_ir_disabled",
            "lump_sum_offsets": zeros,
            "leader_lump_sum_offset": F(0),
            "worst_harm_raw": worst_raw,
            "worst_harm_after_rebate": worst_raw,
            "ir_cert_team_bb": False,
            "ir_cert_sys_surplus": False,
            "ir_cert_pareto": False,
            "leader_subsidy_used": F(0),
            "leader_post_gain": leader_pre_gain,
            "total_individual_surplus": total_ind_surplus,
            "wbb_pareto_feasible": wbb_feasible,
            "cvar_subadditivity_blocked": False,
        }

    tot_h = sum(harms)
    tot_g = sum(gains)
    if tot_h == 0:
        pareto_ok = True if leader_pre_gain is None else (leader_pre_gain >= 0)
        reason_zero_h = "already_strictly_ir" if pareto_ok else "teams_ir_only_leader_pays_expansion"
        return {
            "eligible": True,
            "budget_balance_mode": "strict_bb",
            "reason": reason_zero_h,
            "lump_sum_offsets": zeros,
            "leader_lump_sum_offset": F(0),
            "worst_harm_raw": F(0),
            "worst_harm_after_rebate": F(0),
            "ir_cert_team_bb": True,
            "ir_cert_sys_surplus": pareto_ok,
            "ir_cert_pareto": pareto_ok,
            "leader_subsidy_used": F(0),
            "leader_post_gain": leader_pre_gain,
            "total_individual_surplus": total_ind_surplus,
            "wbb_pareto_feasible": wbb_feasible,
            "cvar_subadditivity_blocked": False,
        }

    if tot_g >= tot_h:
        offsets = []
        for i in range(k):
            if harms[i] > 0:
                offsets.append(-harms[i] / factor)
            elif gains[i] > 0:
                offsets.append((gains[i] * tot_h) / (tot_g * factor))
            else:
                offsets.append(F(0))
        if sum(offsets) != 0:
            raise ArithmeticError("Team-BB lump-sum rebate failed exact zero sum")
        net_after = [net_jt[i] + factor * offsets[i] for i in range(k)]
        if max(max(F(0), net_after[i] - ref_jt[i]) for i in range(k)) != 0:
            raise ArithmeticError("Team-BB IR rebate failed exact zero worst harm")
        pareto_ok = True if leader_pre_gain is None else (leader_pre_gain >= 0)
        reason_bb = "team_bb_pareto_ir_certified" if pareto_ok else "team_bb_team_ir_only_leader_pays_expansion"
        return {
            "eligible": True,
            "budget_balance_mode": "strict_bb",
            "reason": reason_bb,
            "lump_sum_offsets": tuple(offsets),
            "leader_lump_sum_offset": F(0),
            "worst_harm_raw": worst_raw,
            "worst_harm_after_rebate": F(0),
            "ir_cert_team_bb": True,
            "ir_cert_sys_surplus": pareto_ok,
            "ir_cert_pareto": pareto_ok,
            "leader_subsidy_used": F(0),
            "leader_post_gain": leader_pre_gain,
            "total_individual_surplus": total_ind_surplus,
            "wbb_pareto_feasible": wbb_feasible,
            "cvar_subadditivity_blocked": False,
        }

    # Need Leader subsidy from system surplus: DIRECT coherent Leader IR check!
    sys_surplus = ref_j_sys - j_sys_a
    shortfall = tot_h - tot_g
    subsidy_cash = shortfall / factor

    if sys_surplus >= 0:
        if leader_pre_gain is not None:
            leader_post_gain = leader_pre_gain - shortfall  # == leader_pre_gain - (1+lam)*subsidy_cash
        else:
            if lam != 0:
                raise ValueError("leader_rho_a and leader_rho_ref are REQUIRED for exact CVaR Leader IR check at lam > 0!")
            leader_post_gain = sys_surplus

        if leader_post_gain < 0:
            return {
                "eligible": True,
                "budget_balance_mode": "strict_bb",
                "reason": "cvar_subadditivity_leader_ir_violated",
                "lump_sum_offsets": zeros,
                "leader_lump_sum_offset": F(0),
                "worst_harm_raw": worst_raw,
                "worst_harm_after_rebate": worst_raw,
                "ir_cert_team_bb": False,
                "ir_cert_sys_surplus": False,
                "ir_cert_pareto": False,
                "leader_subsidy_used": F(0),
                "leader_post_gain": leader_post_gain,
                "hypothetical_subsidy_cash": subsidy_cash,
                "sys_surplus": sys_surplus,
                "total_individual_surplus": total_ind_surplus,
                "wbb_pareto_feasible": wbb_feasible,
                "cvar_subadditivity_blocked": True,
            }

        offsets = []
        for i in range(k):
            if harms[i] > 0:
                offsets.append(-harms[i] / factor)
            elif gains[i] > 0:
                offsets.append(gains[i] / factor)
            else:
                offsets.append(F(0))
        net_after = [net_jt[i] + factor * offsets[i] for i in range(k)]
        if max(max(F(0), net_after[i] - ref_jt[i]) for i in range(k)) != 0:
            raise ArithmeticError("Sys-surplus IR rebate failed exact zero worst harm")
        return {
            "eligible": True,
            "budget_balance_mode": "strict_bb",
            "reason": "pareto_sys_surplus_rebate_certified",
            "lump_sum_offsets": tuple(offsets),
            "leader_lump_sum_offset": -sum(offsets, F(0)),
            "worst_harm_raw": worst_raw,
            "worst_harm_after_rebate": F(0),
            "ir_cert_team_bb": False,
            "ir_cert_sys_surplus": True,
            "ir_cert_pareto": True,
            "leader_subsidy_used": subsidy_cash,
            "leader_post_gain": leader_post_gain,
            "total_individual_surplus": total_ind_surplus,
            "wbb_pareto_feasible": wbb_feasible,
            "cvar_subadditivity_blocked": False,
        }

    return {
        "eligible": True,
        "budget_balance_mode": "strict_bb",
        "reason": "negative_system_surplus_ir_impossible",
        "lump_sum_offsets": zeros,
        "leader_lump_sum_offset": F(0),
        "worst_harm_raw": worst_raw,
        "worst_harm_after_rebate": worst_raw,
        "ir_cert_team_bb": False,
        "ir_cert_sys_surplus": False,
        "ir_cert_pareto": False,
        "leader_subsidy_used": F(0),
        "leader_post_gain": leader_pre_gain,
        "total_individual_surplus": total_ind_surplus,
        "wbb_pareto_feasible": wbb_feasible,
        "cvar_subadditivity_blocked": False,
    }


def compute_wbb_ir_rebate(
    is_unique: bool,
    jt_phys_a: tuple,
    transfers_a: tuple,
    j_sys_a: F,
    ref_jt: tuple,
    ref_j_sys: F,
    lam: F,
    leader_rho_a: F = None,
    leader_rho_ref: F = None,
    u_a: int = 0,
    fee: F = F(0),
) -> dict:
    """
    Weak Budget Balance (WBB) Closed-System Cost-Sharing Pareto-IR Rebate (Closes V12-S2):
      - Strictly separated from Strict BB (`compute_conditional_ir_rebate`, sum_i t_i == 0).
      - Enforces exact closed-system balance across teams + Leader:
            sum_{i=1}^K s_i + s_L == 0   (ZERO outside funding).
      - Simultaneous Pareto-IR for all K teams AND Leader under coherent risk rho_lam is feasible
        iff total individual surplus S_ind = sum_i (g_i - h_i) + Delta_L^pre >= 0.
      - When S_ind >= 0 and H_all > 0, applies minimal proportional cost-sharing:
            s_p = -h_p / (1+lam) if h_p > 0;  +(g_p * H_all) / (G_all * (1+lam)) if g_p > 0.
        Because s_i are action-independent constants, E_in and E_OOS are 100% invariant.
    """
    k = len(jt_phys_a)
    factor = F(1) + lam
    net_jt = tuple(jt_phys_a[i] + factor * transfers_a[i] for i in range(k))
    zeros = tuple(F(0) for _ in range(k))

    if ref_jt is None or leader_rho_a is None or leader_rho_ref is None:
        return {
            "eligible": False,
            "budget_balance_mode": "weak_bb",
            "reason": "no_reference_profile",
            "lump_sum_offsets": zeros,
            "leader_lump_sum_offset": F(0),
            "team_contribution_to_leader": F(0),
            "worst_harm_raw": F(0),
            "worst_harm_after_rebate": F(0),
            "ir_cert_team_bb": False,
            "ir_cert_sys_surplus": False,
            "ir_cert_pareto": False,
            "leader_subsidy_used": F(0),
            "leader_post_gain": None,
            "total_individual_surplus": None,
            "wbb_pareto_feasible": None,
            "cvar_subadditivity_blocked": False,
        }

    harms = [max(F(0), net_jt[i] - ref_jt[i]) for i in range(k)]
    gains = [max(F(0), ref_jt[i] - net_jt[i]) for i in range(k)]
    worst_raw = max(harms)

    leader_pre_gain = (leader_rho_ref - leader_rho_a) - factor * fee * F(u_a)
    h_leader = max(F(0), -leader_pre_gain)
    g_leader = max(F(0), leader_pre_gain)

    h_all = sum(harms, F(0)) + h_leader
    g_all = sum(gains, F(0)) + g_leader
    total_ind_surplus = g_all - h_all
    wbb_feasible = (total_ind_surplus >= 0)

    if not is_unique:
        return {
            "eligible": False,
            "budget_balance_mode": "weak_bb",
            "reason": "not_unique_or_ir_disabled",
            "lump_sum_offsets": zeros,
            "leader_lump_sum_offset": F(0),
            "team_contribution_to_leader": F(0),
            "worst_harm_raw": worst_raw,
            "worst_harm_after_rebate": worst_raw,
            "ir_cert_team_bb": False,
            "ir_cert_sys_surplus": False,
            "ir_cert_pareto": False,
            "leader_subsidy_used": F(0),
            "leader_post_gain": leader_pre_gain,
            "total_individual_surplus": total_ind_surplus,
            "wbb_pareto_feasible": wbb_feasible,
            "cvar_subadditivity_blocked": False,
        }

    if h_all == 0:
        return {
            "eligible": True,
            "budget_balance_mode": "weak_bb",
            "reason": "wbb_already_strictly_ir",
            "lump_sum_offsets": zeros,
            "leader_lump_sum_offset": F(0),
            "team_contribution_to_leader": F(0),
            "worst_harm_raw": F(0),
            "worst_harm_after_rebate": F(0),
            "ir_cert_team_bb": True,
            "ir_cert_sys_surplus": True,
            "ir_cert_pareto": True,
            "leader_subsidy_used": F(0),
            "leader_post_gain": leader_pre_gain,
            "total_individual_surplus": total_ind_surplus,
            "wbb_pareto_feasible": True,
            "cvar_subadditivity_blocked": False,
        }

    if total_ind_surplus >= 0:
        offsets = []
        for i in range(k):
            if harms[i] > 0:
                offsets.append(-harms[i] / factor)
            elif gains[i] > 0:
                offsets.append((gains[i] * h_all) / (g_all * factor))
            else:
                offsets.append(F(0))
        if h_leader > 0:
            s_leader = -h_leader / factor
        elif g_leader > 0:
            s_leader = (g_leader * h_all) / (g_all * factor)
        else:
            s_leader = F(0)

        if sum(offsets, F(0)) + s_leader != F(0):
            raise ArithmeticError("WBB cost-sharing lump-sum offsets failed exact closed-system zero sum")
        net_after = [net_jt[i] + factor * offsets[i] for i in range(k)]
        if max(max(F(0), net_after[i] - ref_jt[i]) for i in range(k)) != F(0):
            raise ArithmeticError("WBB cost-sharing failed exact zero team harm")
        leader_post_gain = leader_pre_gain - factor * s_leader
        if leader_post_gain < F(0):
            raise ArithmeticError("WBB cost-sharing failed exact non-negative Leader post-rebate gain")

        team_to_leader = sum(offsets, F(0))  # == -s_leader; >0 means teams reimburse Leader's expansion fee
        return {
            "eligible": True,
            "budget_balance_mode": "weak_bb",
            "reason": "wbb_pareto_ir_certified",
            "lump_sum_offsets": tuple(offsets),
            "leader_lump_sum_offset": s_leader,
            "team_contribution_to_leader": team_to_leader,
            "worst_harm_raw": worst_raw,
            "worst_harm_after_rebate": F(0),
            "ir_cert_team_bb": (s_leader == F(0)),
            "ir_cert_sys_surplus": True,
            "ir_cert_pareto": True,
            "leader_subsidy_used": max(F(0), s_leader),
            "leader_post_gain": leader_post_gain,
            "total_individual_surplus": total_ind_surplus,
            "wbb_pareto_feasible": True,
            "cvar_subadditivity_blocked": False,
        }

    return {
        "eligible": True,
        "budget_balance_mode": "weak_bb",
        "reason": "wbb_negative_individual_surplus_ir_impossible",
        "lump_sum_offsets": zeros,
        "leader_lump_sum_offset": F(0),
        "team_contribution_to_leader": F(0),
        "worst_harm_raw": worst_raw,
        "worst_harm_after_rebate": worst_raw,
        "ir_cert_team_bb": False,
        "ir_cert_sys_surplus": False,
        "ir_cert_pareto": False,
        "leader_subsidy_used": F(0),
        "leader_post_gain": leader_pre_gain,
        "total_individual_surplus": total_ind_surplus,
        "wbb_pareto_feasible": False,
        "cvar_subadditivity_blocked": False,
    }


def solve_1d_and_2d_pricing(
    c: dict,
    profile_stats: dict,
    feas: dict,
    feas_sets: dict,
    lam: F,
    fee: F,
    ref_jt: tuple = None,
    ref_j_sys: F = None,
    ref_leader_rho: F = None,
    use_bbox_pruning: bool = True,
    symlp_max_cells: int = None,
    symlp_max_wall_s: float = None,
) -> dict:
    """
    Solve clean 1D (tau) and 2D (tau, sigma) mechanisms with Opt / Pess / Unique (|E|=1).
      - 1D_Tau_Unique strictly has enable_ir=False (ZERO hidden rebates, fixes V10-S8).
      - 2D_TauSigma_Unique uses safe SymLP center on exact unique separating cells (fixes V10-S9, NO AsymOwnLP!).
      - 2D_TauSigma_Unique_IR uses exact CVaR Leader IR check (fixes V10-S6).
    """
    t0 = time.perf_counter()
    modes = c["action_modes"]
    k = len(modes)
    cap_base, cap_add = int(c["cap_base"]), int(c["cap_add"])
    units_fn = lambda a: sum(int(modes[i][a[i]]["units"]) for i in range(k))
    jt_phys = team_jt_phys_map(feas[1], profile_stats, lam, k)
    l_rho = leader_rho_map(feas[1], profile_stats, lam)
    j_sys = lambda u, a: j_sys_exact(u, a, profile_stats, lam, fee)
    j_sys_maps = {u: {a: j_sys(u, a) for a in feas[u]} for u in (0, 1)}

    u_fb, a_fb = min(((u, a) for u in (0, 1) for a in feas[u]), key=lambda p: (j_sys_maps[p[0]][p[1]], p[0], p[1]))

    # --- 1D Tau Comparator ---
    ch1d = {u: solve_1d_tau_chambers(feas[u], feas_sets[u], jt_phys, modes, lam) for u in (0, 1)}
    c1_opt, c1_pess, c1_uniq = [], [], []
    for u in (0, 1):
        jm = j_sys_maps[u]
        for t in ch1d[u]["tau_candidates"]:
            eqt = ch1d[u]["eq_by_tau"][t]
            if not eqt:
                continue
            ao = min(eqt, key=lambda a: (jm[a], a))
            ap = max(eqt, key=lambda a: (jm[a], tuple(-v for v in a)))
            c1_opt.append((jm[ao], u, t, ao, len(eqt)))
            c1_pess.append((jm[ap], u, t, ap, len(eqt)))
            if len(eqt) == 1:
                c1_uniq.append((jm[eqt[0]], u, t, eqt[0], 1))

    # --- 2D (tau, sigma) Scale-Adaptive + Vectorized Oracle + SymLP ---
    t2_start = time.perf_counter()
    ch2d = {
        u: solve_2d_chambers(feas[u], feas_sets[u], jt_phys, modes, lam, use_bbox_pruning=use_bbox_pruning, j_sys_map=j_sys_maps[u])
        for u in (0, 1)
    }

    impl_2d_cands = []
    for u in (0, 1):
        jm = j_sys_maps[u]
        for a, (tc, sc, rad) in ch2d[u]["centers"].items():
            impl_2d_cands.append((jm[a], u, a, tc, sc, rad))
    best_2d_opt = min(impl_2d_cands, key=lambda x: (x[0], x[1], x[2])) if impl_2d_cands else None

    best_2d_pess = None
    uniq_points_by_ua = {}
    for u in (0, 1):
        jm = j_sys_maps[u]
        ineqs_u = ch2d[u]["ineqs"]
        for pt, eqt in ch2d[u]["eq_by_pt"].items():
            ap = max(eqt, key=lambda a: (jm[a], tuple(-v for v in a)))
            jp = jm[ap]
            margin_p = min(point_margin_to_ineqs(pt, ineqs_u[a][4:]) for a in eqt)
            cand_p = (jp, -margin_p, u, pt[0], pt[1], ap, len(eqt))
            if best_2d_pess is None or cand_p < best_2d_pess:
                best_2d_pess = cand_p
            if len(eqt) == 1:
                a_u = eqt[0]
                margin_u = point_margin_to_ineqs(pt, ineqs_u[a_u][4:])
                prev = uniq_points_by_ua.get((u, a_u))
                if prev is None or margin_u > prev[0]:
                    uniq_points_by_ua[(u, a_u)] = (margin_u, pt[0], pt[1])

    best_2d_uniq = None
    symlp_info = {"used_symlp": False, "symlp_truncated": False, "n_sep_cells": 0, "sym_radius": 0.0}
    if uniq_points_by_ua:
        (u_uq, a_uq) = min(uniq_points_by_ua.keys(), key=lambda ua: (j_sys_maps[ua[0]][ua[1]], ua[0], ua[1]))
        margin_p3, t_p3, s_p3 = uniq_points_by_ua[(u_uq, a_uq)]
        mc_lim = symlp_max_cells if symlp_max_cells is not None else (512 if k >= 5 else 4096)
        ws_lim = symlp_max_wall_s if symlp_max_wall_s is not None else (4.0 if k >= 5 else None)
        symlp_info = solve_unique_region_symlp(
            a_uq, ch2d[u_uq], feas_sets[u_uq], jt_phys, modes, lam, (t_p3, s_p3),
            max_cells=mc_lim, max_wall_s=ws_lim,
        )
        t_uq, s_uq = symlp_info["pt"]
        best_2d_uniq = (j_sys_maps[u_uq][a_uq], u_uq, t_uq, s_uq, a_uq, symlp_info["sym_radius"], symlp_info["own_margin"])

    t2_ms = (time.perf_counter() - t2_start) * 1000.0

    def _pack(status, u, tau, sigma, a, eq_count, cheb_margin=0.0, vertex_pt=None, enable_ir=False, extra_meta=None):
        if status != "OK" or a is None:
            return {"status": status, "u": 0, "tau": F(0), "sigma": F(0), "action": None, "eq_count": 0}
        rmax, vni, _, _ = compute_regret_2d(a, feas_sets[u], jt_phys, modes, lam, tau, sigma)
        if rmax != 0:
            raise AssertionError(f"Non-zero in-sample regret {rmax} for certified 1D/2D equilibrium {a}")
        trs = transfers_2d(modes, a, tau, sigma)
        ir_info = compute_conditional_ir_rebate(
            is_unique=(eq_count == 1) and enable_ir,
            jt_phys_a=jt_phys[a],
            transfers_a=trs,
            j_sys_a=j_sys_maps[u][a],
            ref_jt=ref_jt,
            ref_j_sys=ref_j_sys,
            lam=lam,
            leader_rho_a=l_rho[a],
            leader_rho_ref=ref_leader_rho,
            u_a=u,
            fee=fee,
        )
        out_d = {
            "status": "OK",
            "u": int(u),
            "tau": tau,
            "sigma": sigma,
            "action": list(a),
            "J_sys": j_sys_maps[u][a],
            "eq_count": int(eq_count),
            "is_unique": (eq_count == 1),
            "hits_full_cap": (units_fn(a) == cap_base + cap_add * u),
            "eps_max": rmax,
            "v_ni": vni,
            "chebyshev_margin": round(float(cheb_margin), 5),
            "vertex_lb": list(vertex_pt) if vertex_pt is not None else None,
            "transfers": list(trs),
            "lump_sum_offsets": list(ir_info["lump_sum_offsets"]),
            "leader_lump_sum_offset": ir_info.get("leader_lump_sum_offset", F(0)),
            "budget_balance_rule": "strict_team_budget_balance",
            "ir_in_sample": ir_info,
        }
        if extra_meta:
            out_d.update(extra_meta)
        return out_d

    res = {}
    res["1D_Tau_Opt"] = _pack("OK", min(c1_opt)[1], min(c1_opt)[2], F(0), min(c1_opt)[3], min(c1_opt)[4]) if c1_opt else _pack("NoPureGNE", 0, F(0), F(0), None, 0)
    res["1D_Tau_Pess"] = _pack("OK", min(c1_pess)[1], min(c1_pess)[2], F(0), min(c1_pess)[3], min(c1_pess)[4]) if c1_pess else _pack("NoPureGNE", 0, F(0), F(0), None, 0)
    # V10-S8 fix: 1D_Tau_Unique strictly has enable_ir=False (ZERO hidden rebates; lean catalog)
    res["1D_Tau_Unique"] = _pack("OK", min(c1_uniq)[1], min(c1_uniq)[2], F(0), min(c1_uniq)[3], 1, enable_ir=False) if c1_uniq else _pack("NoUniqueGNE", 0, F(0), F(0), None, 0)

    if best_2d_opt is not None:
        _, uo, ao, tco, sco, rado = best_2d_opt
        v_lb = min(ch2d[uo]["polys"][ao], key=lambda p: (p[0], abs(p[1])))
        eq_cnt_opt = len(ch2d[uo]["eq_by_pt"].get((tco, sco), [ao]))
        res["2D_TauSigma_Opt"] = _pack("OK", uo, tco, sco, ao, eq_cnt_opt, cheb_margin=rado, vertex_pt=v_lb)
    else:
        res["2D_TauSigma_Opt"] = _pack("NoPureGNE", 0, F(0), F(0), None, 0)

    if best_2d_pess is not None:
        _, neg_mp, up, tp, sp, ap, eq_cnt_p = best_2d_pess
        res["2D_TauSigma_Pess"] = _pack("OK", up, tp, sp, ap, eq_cnt_p, cheb_margin=-neg_mp)
    else:
        res["2D_TauSigma_Pess"] = _pack("NoPureGNE", 0, F(0), F(0), None, 0)

    if best_2d_uniq is not None:
        _, uu, tu, su, au, sym_rad, own_m = best_2d_uniq
        v_lb_u = min(ch2d[uu]["polys"][au], key=lambda p: (p[0], abs(p[1])))
        sym_meta = {
            "pricing_rule": "SymLP",
            "symlp_used": symlp_info["used_symlp"],
            "symlp_truncated": symlp_info["symlp_truncated"],
            "symlp_n_sep_cells": symlp_info["n_sep_cells"],
            "symlp_radius": sym_rad,
            "own_margin": own_m,
        }
        res["2D_TauSigma_Unique"] = _pack("OK", uu, tu, su, au, 1, cheb_margin=sym_rad, vertex_pt=v_lb_u, enable_ir=False, extra_meta=sym_meta)
        res["2D_TauSigma_Unique_IR"] = _pack("OK", uu, tu, su, au, 1, cheb_margin=sym_rad, vertex_pt=v_lb_u, enable_ir=True, extra_meta=sym_meta)
    else:
        res["2D_TauSigma_Unique"] = _pack("NoUniqueGNE", 0, F(0), F(0), None, 0)
        res["2D_TauSigma_Unique_IR"] = _pack("NoUniqueGNE", 0, F(0), F(0), None, 0)

    pou_2d = (
        res["2D_TauSigma_Unique"]["J_sys"] - res["2D_TauSigma_Opt"]["J_sys"]
        if (res["2D_TauSigma_Unique"]["status"] == "OK" and res["2D_TauSigma_Opt"]["status"] == "OK")
        else None
    )

    return {
        "mechanisms": res,
        "diagnostics": {
            "fb_impl_1d": a_fb in ch1d[u_fb]["intervals"],
            "fb_impl_2d": a_fb in ch2d[u_fb]["polys"],
            "n_impl_1d_u1": len(ch1d[1]["intervals"]),
            "n_impl_2d_u1": len(ch2d[1]["polys"]),
            "unique_1d_exists": len(c1_uniq) > 0,
            "unique_2d_exists": best_2d_uniq is not None,
            "unique_2d_hits_full_cap": res["2D_TauSigma_Unique"].get("hits_full_cap", False),
            "symlp_truncated": bool(symlp_info["symlp_truncated"]),
            "symlp_n_sep_cells": int(symlp_info["n_sep_cells"]),
            "pou_2d": pou_2d,
            "solver_2d_wall_ms": round(t2_ms, 2),
            "total_pricing_wall_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        },
    }
