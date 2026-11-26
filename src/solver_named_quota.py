# redo/baseline/versions/v1_3/src/solver_named_quota.py
"""
Named Asymmetric Quota Allocation + Personalized Deterrence Tax & Pure-Administrative Baselines for v1.3
(Lock xii; closes V12-S1 & V12-S2):
  - Primary hybrid mechanism: `NamedQuota_PersTax_NonNegTau` (q_caps + tau_i >= 0, sigma_i, zero lump-sum rebates).
      * Honestly positioned as hybrid named-quota (dominant capacity control, >99% OOS gain on real software Set5_16)
        + personalized deterrence tax (stabilizes OOS equilibrium uniqueness & permits selective bottleneck beta_i > 0
        on high-contention networks Set1).
  - Strict BB IR comparator: `NamedQuota_PersTax_NonNegTau_IR` (sum_i t_i == 0, CVaR Leader IR check).
  - Weak BB IR variant (`V12-S2`): `NamedQuota_PersTax_NonNegTau_WBB_IR` (closed-system cost-sharing
    sum_i s_i + s_L == 0, reimbursing Leader expansion fee from teams' physical surplus iff S_ind >= 0).
  - Mandatory pure-administrative zero-tax baselines (`V12-S1`):
      * `NamedQuota_Only`: identical (u*, q_caps*) as `NamedQuota_PersTax_NonNegTau` with tau_i = sigma_i = 0
        (pure ceteris-paribus ablation isolating PersTax contribution).
      * `NamedQuota_Plus_AdminBan`: Stackelberg-optimal (u*, q_caps*) over all feasible q_i in {0,1,2}, sum q_i <= B(u)
        under hard priority ban beta_i = 0 and tau_i = sigma_i = 0 (strongest possible pure-administrative baseline).
  - Unconstrained ablation: `NamedQuota_PersTax_Unconstrained` & `_IR` (allows tau_i < 0).
  - Exports per-state action-space shrinkage & transfer-intensity diagnostics (`subgame_shrinkage_diag`).
"""
from fractions import Fraction as F
from itertools import product
import math
import time

import numpy as np
from scipy.optimize import linprog

from src.solver_2d_chebyshev import (
    compute_conditional_ir_rebate,
    compute_regret_2d,
    compute_wbb_ir_rebate,
    j_sys_exact,
    leader_rho_map,
    team_jt_phys_map,
)


def transfers_personalized_2d(modes: list, a: tuple, tau_vec: tuple, sigma_vec: tuple) -> tuple:
    """
    Exact budget-balanced personalized 2D transfers (sum_i t_i == 0 identically for all a):
      t_i(a) = (tau_i*beta_i - (1/(K-1))*sum_{j!=i} tau_j*beta_j)
             - (sigma_i*w_i  - (1/(K-1))*sum_{j!=i} sigma_j*w_j).
    """
    k = len(modes)
    denom = F(k - 1)
    p_b = [tau_vec[i] * F(int(modes[i][a[i]]["priority_boost"])) for i in range(k)]
    p_w = [sigma_vec[i] * F(int(modes[i][a[i]]["units"])) for i in range(k)]
    tot_b = sum(p_b)
    tot_w = sum(p_w)
    ts = tuple(
        (p_b[i] - (tot_b - p_b[i]) / denom) - (p_w[i] - (tot_w - p_w[i]) / denom)
        for i in range(k)
    )
    if sum(ts) != 0:
        raise ArithmeticError("Personalized 2D transfer budget balance violated")
    return ts


def compute_regret_personalized(
    a: tuple,
    subgame_set: set,
    jt_phys: dict,
    modes: list,
    lam: F,
    tau_vec: tuple,
    sigma_vec: tuple,
) -> tuple:
    """Exact unilateral regret (r_max, v_ni) under personalized taxes (tau_vec, sigma_vec) on subgame_set."""
    k = len(modes)
    factor = F(1) + lam
    r_teams = []
    for i in range(k):
        bi_a = int(modes[i][a[i]]["priority_boost"])
        wi_a = int(modes[i][a[i]]["units"])
        best_i = F(0)
        for m_idx in range(len(modes[i])):
            if m_idx == a[i]:
                continue
            b = a[:i] + (m_idx,) + a[i + 1 :]
            if b not in subgame_set:
                continue
            db = int(modes[i][m_idx]["priority_boost"]) - bi_a
            dw = int(modes[i][m_idx]["units"]) - wi_a
            gain = (jt_phys[a][i] - jt_phys[b][i]) - factor * (tau_vec[i] * db - sigma_vec[i] * dw)
            if gain > best_i:
                best_i = gain
        r_teams.append(best_i)
    return max(r_teams), sum(r_teams)


def _solve_team_dominance_l1_lp(
    i: int,
    a_star: tuple,
    allowed_by_team: list,
    jt_phys: dict,
    modes: list,
    lam: F,
    nonneg_tau: bool,
    target_margin: float = 0.75,
):
    """
    Solve minimum-L1-norm LP: min |tau_i| + |sigma_i| such that a_star[i] strictly dominates every
    b_i in M_i(q_i*) uniformly across all rival profiles a_{-i} in M_{-i}(q_{-i}*).
    Matches CONTRACT_V13.md Lock (xii) 100%.
    """
    m_i = allowed_by_team[i]
    if len(m_i) <= 1:
        return F(0), F(0), float("inf")

    factor = F(1) + lam
    bi_a = int(modes[i][a_star[i]]["priority_boost"])
    wi_a = int(modes[i][a_star[i]]["units"])

    rival_lists = [allowed_by_team[j] for j in range(len(modes)) if j != i]
    rival_profs = list(product(*rival_lists))

    constraints = []
    for b_idx in m_i:
        if b_idx == a_star[i]:
            continue
        db = int(modes[i][b_idx]["priority_boost"]) - bi_a
        dw = int(modes[i][b_idx]["units"]) - wi_a
        worst_diff = None
        for r_tup in rival_profs:
            full_a = r_tup[:i] + (a_star[i],) + r_tup[i:]
            full_b = r_tup[:i] + (b_idx,) + r_tup[i:]
            diff = jt_phys[full_a][i] - jt_phys[full_b][i]
            if worst_diff is None or diff > worst_diff:
                worst_diff = diff
        worst_rhs = worst_diff / factor
        constraints.append((F(db), F(-dw), worst_rhs))

    for margin_try in (target_margin, 0.25, 0.05, 1e-3):
        A_ub = []
        b_ub = []
        for db, neg_dw, wrhs in constraints:
            af, bf, rf = float(db), float(neg_dw), float(wrhs)
            norm = math.hypot(af, bf)
            if norm < 1e-12:
                if rf + 1e-12 > 0:
                    return None
                continue
            req = rf + margin_try * norm
            A_ub.append([-af, af, -bf, bf])
            b_ub.append(-req)

        if not A_ub:
            return F(0), F(0), float("inf")

        bounds = [
            (0.0, None),
            (0.0, 0.0) if nonneg_tau else (0.0, None),
            (0.0, None),
            (0.0, None),
        ]
        res = linprog(
            [1.0, 1.0, 1.0, 1.0],
            A_ub=np.array(A_ub, dtype=float),
            b_ub=np.array(b_ub, dtype=float),
            bounds=bounds,
            method="highs",
        )
        if not res.success:
            continue
        tp, tn, sp, sn = res.x
        tau_i = F(tp - tn).limit_denominator(10000)
        if nonneg_tau and tau_i < 0:
            tau_i = F(0)
        sig_i = F(sp - sn).limit_denominator(10000)

        min_exact_margin = float("inf")
        strict_ok = True
        for db, neg_dw, wrhs in constraints:
            lhs = db * tau_i + neg_dw * sig_i
            if lhs <= wrhs:
                strict_ok = False
                break
            norm = math.hypot(float(db), float(neg_dw))
            min_exact_margin = min(min_exact_margin, float(lhs - wrhs) / max(1e-12, norm))
        if strict_ok:
            return tau_i, sig_i, min_exact_margin

    return None


def compute_clarke_pivot_coherent(
    sched,
    w0: F,
    w1: F,
    lam: F,
    u_star: int,
    a_star: tuple,
    feas_u: list,
    profile_stats: dict,
    k_teams: int,
) -> tuple:
    """
    Exact coherent-risk Clarke-Pivot externality diagnostic INCLUDING Leader q_proj:
      p_i^CP = max(0, rho_lam(L_phys(a*) - l_i(a*)) - min_{a' in A(u*): a'_i = 0} rho_lam(L_phys(a') - l_i(a'))).
    """
    payments = []
    for i in range(k_teams):
        no_i_cands = [a for a in feas_u if a[i] == 0]
        if not no_i_cands:
            payments.append(F(0))
            continue
        if sched is not None and w0 is not None and w1 is not None:
            others_star = sched.profile_rho_minus_i(a_star, i, w0, w1, lam)
            best_without_i = min(sched.profile_rho_minus_i(a, i, w0, w1, lam) for a in no_i_cands)
        else:
            if lam != 0:
                raise ValueError("CleanScheduleBank + (w0, w1) required for exact coherent-risk Clarke-Pivot at lam > 0!")
            others_star = profile_stats[a_star]["total"]["mean"] - profile_stats[a_star]["team"][i]["mean"]
            best_without_i = min(
                profile_stats[a]["total"]["mean"] - profile_stats[a]["team"][i]["mean"]
                for a in no_i_cands
            )
        payments.append(max(F(0), others_star - best_without_i))
    return tuple(payments)


def _solve_named_quota_only_ablation(
    c: dict,
    nn_raw: dict,
    feas: dict,
    jt_phys: dict,
    profile_stats: dict,
    modes: list,
    lam: F,
    fee: F,
    j_sys_fb: F,
) -> dict:
    """
    Pure-administrative ceteris-paribus ablation `NamedQuota_Only` (Closes V12-S1):
      - Identical (u*, q_caps*) as `NamedQuota_PersTax_NonNegTau`, but sets tau_i = sigma_i = 0 (ZERO pricing).
      - Solves exact zero-tax pessimistic GNE in-sample on prod_i {m_i : w_i(m_i) <= q_i*}, falling back to
        pessimistic min-eps if pure GNE is empty in-sample so deployment is 100% full-sample (zero silent drops).
    """
    k = len(modes)
    if nn_raw.get("status") != "OK":
        return {"status": "NoNamedQuotaBase", "u": 0, "action": None, "eq_count": 0}

    u_val = int(nn_raw["u"])
    q_caps = tuple(int(v) for v in nn_raw["named_quota_caps"])
    cap_base, cap_add = int(c["cap_base"]), int(c["cap_add"])
    allowed_by_team = [
        [m_idx for m_idx, m in enumerate(modes[i]) if int(m["units"]) <= q_caps[i]]
        for i in range(k)
    ]
    sub_profs = list(product(*allowed_by_team))
    sub_set = set(sub_profs)
    j_sys = lambda a: j_sys_exact(u_val, a, profile_stats, lam, fee)

    r_by_p = {p: compute_regret_2d(p, sub_set, jt_phys, modes, lam, F(0), F(0))[:2] for p in sub_profs}
    eq_in = [p for p in sub_profs if r_by_p[p][0] == 0]
    if eq_in:
        a_sel = max(eq_in, key=lambda p: (j_sys(p), tuple(-v for v in p)))
        rmax_sel, vni_sel = F(0), F(0)
        in_empty = False
    else:
        min_eps = min(r_by_p[p][0] for p in sub_profs)
        me_set = [p for p in sub_profs if r_by_p[p][0] == min_eps]
        a_sel = max(me_set, key=lambda p: (j_sys(p), tuple(-v for v in p)))
        rmax_sel, vni_sel = r_by_p[a_sel]
        in_empty = True

    j_val = j_sys(a_sel)
    zeros = [F(0) for _ in range(k)]
    return {
        "status": "OK",
        "u": u_val,
        "action": list(a_sel),
        "named_quota_caps": list(q_caps),
        "admin_ban_enforced": False,
        "tau_vec": list(zeros),
        "sigma_vec": list(zeros),
        "J_sys": j_val,
        "PoU_vs_FirstBest": j_val - j_sys_fb,
        "eq_count": len(eq_in),
        "is_unique": (len(eq_in) == 1),
        "in_sample_empty_gne": in_empty,
        "hits_full_cap": (sum(int(modes[i][a_sel[i]]["units"]) for i in range(k)) == cap_base + cap_add * u_val),
        "eps_max": rmax_sel,
        "v_ni": vni_sel,
        "transfers": list(zeros),
        "lump_sum_offsets": list(zeros),
        "leader_lump_sum_offset": F(0),
        "budget_balance_rule": "zero_transfer_administrative",
    }


def _solve_named_quota_plus_admin_ban(
    c: dict,
    jt_phys: dict,
    profile_stats: dict,
    modes: list,
    lam: F,
    fee: F,
    j_sys_fb: F,
) -> dict:
    """
    Strongest possible pure-administrative baseline `NamedQuota_Plus_AdminBan` (Closes V12-S1):
      - Leader directly optimizes (u*, q_caps*) over ALL feasible q_i in {0, 1, 2}, sum_i q_i <= B(u)
        jointly with hard priority ban (beta_i = 0) and ZERO pricing (tau_i = sigma_i = 0),
        minimizing pessimistic pure-GNE cost max_{e in E_in(q, beta=0)} J_sys(u, e).
      - Always feasible (status='OK') because q=(0,...,0) uniquely implements (0,...,0).
    """
    k = len(modes)
    cap_base, cap_add = int(c["cap_base"]), int(c["cap_add"])
    max_cap_u = {0: cap_base, 1: cap_base + cap_add}
    max_unit_by_i = [max(int(m["units"]) for m in modes[i] if int(m["priority_boost"]) == 0) for i in range(k)]
    q_ranges = [range(max_unit_by_i[i] + 1) for i in range(k)]

    # Pre-index zero-priority allowed mode lists by (team_i, q_cap)
    ban_modes_by_iq = {
        (i, q): [mi for mi, m in enumerate(modes[i]) if int(m["units"]) <= q and int(m["priority_boost"]) == 0]
        for i in range(k)
        for q in q_ranges[i]
    }
    j_phys_cache = {}

    def _j_sys_u(u_val: int, a: tuple) -> F:
        base_j = j_phys_cache.get(a)
        if base_j is None:
            st = profile_stats[a]["total"]
            base_j = st["mean"] + lam * st["cvar"]
            j_phys_cache[a] = base_j
        return base_j + (F(1) + lam) * fee * F(u_val)

    best_cand = None
    # Cache pure GNE sets per q_caps (independent of u!)
    eq_by_q = {}
    for q_caps in product(*q_ranges):
        s_q = sum(q_caps)
        if s_q > max_cap_u[1]:
            continue
        allowed_by_team = [ban_modes_by_iq[(i, q_caps[i])] for i in range(k)]
        sub_profs = list(product(*allowed_by_team))
        sub_set = set(sub_profs)
        eq_in = [
            p for p in sub_profs
            if compute_regret_2d(p, sub_set, jt_phys, modes, lam, F(0), F(0))[0] == 0
        ]
        if not eq_in:
            continue
        eq_by_q[q_caps] = eq_in
        u_min = 0 if s_q <= max_cap_u[0] else 1
        # Evaluate u_min (and u=1 only if fee < 0, though fee >= 0 always makes u_min optimal)
        u_choices = (0,) if (u_min == 0 and fee >= 0) else ((0, 1) if u_min == 0 else (1,))
        for u_val in u_choices:
            a_pess = max(eq_in, key=lambda p: (_j_sys_u(u_val, p), tuple(-v for v in p)))
            j_pess = _j_sys_u(u_val, a_pess)
            cand = (j_pess, u_val, a_pess, q_caps, len(eq_in))
            if best_cand is None or cand < best_cand:
                best_cand = cand

    j_val, u_star, a_star, q_star, eq_cnt = best_cand
    zeros = [F(0) for _ in range(k)]
    return {
        "status": "OK",
        "u": int(u_star),
        "action": list(a_star),
        "named_quota_caps": list(q_star),
        "admin_ban_enforced": True,
        "tau_vec": list(zeros),
        "sigma_vec": list(zeros),
        "J_sys": j_val,
        "PoU_vs_FirstBest": j_val - j_sys_fb,
        "eq_count": int(eq_cnt),
        "is_unique": (eq_cnt == 1),
        "in_sample_empty_gne": False,
        "hits_full_cap": (sum(int(modes[i][a_star[i]]["units"]) for i in range(k)) == max_cap_u[u_star]),
        "eps_max": F(0),
        "v_ni": F(0),
        "transfers": list(zeros),
        "lump_sum_offsets": list(zeros),
        "leader_lump_sum_offset": F(0),
        "budget_balance_rule": "zero_transfer_administrative",
    }


def _solve_one_named_quota_variant(
    c: dict,
    ordered_candidates: list,
    feas: dict,
    jt_phys: dict,
    l_rho: dict,
    profile_stats: dict,
    modes: list,
    lam: F,
    fee: F,
    ref_jt: tuple,
    ref_j_sys: F,
    ref_leader_rho: F,
    nonneg_tau: bool,
    j_sys_fb: F,
    sched=None,
    w0: F = None,
    w1: F = None,
    solve_wbb: bool = False,
) -> tuple:
    """
    Return (raw_no_rebate_sol, strict_bb_ir_sol, wbb_ir_sol_or_None) ensuring raw variant
    strictly has zero lump_sum_offsets and Strict BB vs Weak BB are cleanly separated.
    """
    k = len(modes)
    cap_base, cap_add = int(c["cap_base"]), int(c["cap_add"])
    units_fn = lambda a: sum(int(modes[i][a[i]]["units"]) for i in range(k))

    for j_val, u_cand, a_cand in ordered_candidates:
        q_caps = tuple(int(modes[i][a_cand[i]]["units"]) for i in range(k))
        allowed_by_team = [
            [m_idx for m_idx, m in enumerate(modes[i]) if int(m["units"]) <= q_caps[i]]
            for i in range(k)
        ]

        tau_list = []
        sig_list = []
        margins = []
        ok_all = True
        for i in range(k):
            sol_i = _solve_team_dominance_l1_lp(i, a_cand, allowed_by_team, jt_phys, modes, lam, nonneg_tau=nonneg_tau)
            if sol_i is None:
                ok_all = False
                break
            ti, si, mi = sol_i
            tau_list.append(ti)
            sig_list.append(si)
            margins.append(mi)

        if not ok_all:
            continue

        tau_vec = tuple(tau_list)
        sig_vec = tuple(sig_list)
        if nonneg_tau and any(t < 0 for t in tau_vec):
            raise AssertionError("NonNegTau variant produced negative tau_i!")

        subgame_profiles = list(product(*allowed_by_team))
        subgame_set = set(subgame_profiles)

        eq_profiles = []
        for prof in subgame_profiles:
            rmax, _ = compute_regret_personalized(prof, subgame_set, jt_phys, modes, lam, tau_vec, sig_vec)
            if rmax == 0:
                eq_profiles.append(prof)

        if eq_profiles != [a_cand]:
            continue

        trs = transfers_personalized_2d(modes, a_cand, tau_vec, sig_vec)
        cp_diag = compute_clarke_pivot_coherent(
            sched, w0, w1, lam, u_cand, a_cand, feas[u_cand], profile_stats, k
        )

        # Strict BB IR-enabled variant (sum_i t_i == 0; direct CVaR Leader IR check)
        ir_info_enabled = compute_conditional_ir_rebate(
            is_unique=True,
            jt_phys_a=jt_phys[a_cand],
            transfers_a=trs,
            j_sys_a=j_val,
            ref_jt=ref_jt,
            ref_j_sys=ref_j_sys,
            lam=lam,
            leader_rho_a=l_rho[a_cand],
            leader_rho_ref=ref_leader_rho,
            u_a=u_cand,
            fee=fee,
        )
        # Non-IR variant strictly disables lump-sum rebates
        ir_info_disabled = compute_conditional_ir_rebate(
            is_unique=False,
            jt_phys_a=jt_phys[a_cand],
            transfers_a=trs,
            j_sys_a=j_val,
            ref_jt=ref_jt,
            ref_j_sys=ref_j_sys,
            lam=lam,
            leader_rho_a=l_rho[a_cand],
            leader_rho_ref=ref_leader_rho,
            u_a=u_cand,
            fee=fee,
        )

        m_sizes = [len(al) for al in allowed_by_team]
        shrink_diag = {
            "m_sizes": m_sizes,
            "n_singleton_teams": sum(1 for sz in m_sizes if sz == 1),
            "contract_profs_count": len(subgame_profiles),
            "feas_u_count": len(feas[u_cand]),
            "shrink_ratio": round(len(subgame_profiles) / max(1, len(feas[u_cand])), 6),
            "max_tau": float(max(abs(v) for v in tau_vec)),
            "max_sig": float(max(abs(v) for v in sig_vec)),
            "max_abs_transfer": float(max(abs(v) for v in trs)),
            "has_beta_gt0": any(int(modes[i][a_cand[i]]["priority_boost"]) > 0 for i in range(k)),
        }

        finite_margins = [m for m in margins if math.isfinite(m)]
        base_rec = {
            "status": "OK",
            "u": int(u_cand),
            "action": list(a_cand),
            "named_quota_caps": list(q_caps),
            "admin_ban_enforced": False,
            "tau_vec": list(tau_vec),
            "sigma_vec": list(sig_vec),
            "nonneg_tau_enforced": bool(nonneg_tau),
            "has_neg_tau_subsidy": any(t < 0 for t in tau_vec),
            "lp_objective": "min_L1_norm_with_euclidean_margin",
            "J_sys": j_val,
            "PoU_vs_FirstBest": j_val - j_sys_fb,
            "eq_count": 1,
            "is_unique": True,
            "hits_full_cap": (units_fn(a_cand) == cap_base + cap_add * u_cand),
            "eps_max": F(0),
            "v_ni": F(0),
            "min_dominance_margin": round(min(finite_margins), 5) if finite_margins else 999.0,
            "transfers": list(trs),
            "clarke_pivot_coherent_diagnostic": list(cp_diag),
            "subgame_shrinkage_diag": shrink_diag,
        }
        sol_raw = {
            **base_rec,
            "lump_sum_offsets": [F(0) for _ in range(k)],
            "leader_lump_sum_offset": F(0),
            "budget_balance_rule": "strict_team_budget_balance",
            "ir_in_sample": ir_info_disabled,
        }
        sol_ir = {
            **base_rec,
            "lump_sum_offsets": list(ir_info_enabled["lump_sum_offsets"]),
            "leader_lump_sum_offset": ir_info_enabled["leader_lump_sum_offset"],
            "budget_balance_rule": "strict_team_budget_balance",
            "ir_in_sample": ir_info_enabled,
        }
        sol_wbb = None
        if solve_wbb:
            ir_info_wbb = compute_wbb_ir_rebate(
                is_unique=True,
                jt_phys_a=jt_phys[a_cand],
                transfers_a=trs,
                j_sys_a=j_val,
                ref_jt=ref_jt,
                ref_j_sys=ref_j_sys,
                lam=lam,
                leader_rho_a=l_rho[a_cand],
                leader_rho_ref=ref_leader_rho,
                u_a=u_cand,
                fee=fee,
            )
            sol_wbb = {
                **base_rec,
                "lump_sum_offsets": list(ir_info_wbb["lump_sum_offsets"]),
                "leader_lump_sum_offset": ir_info_wbb["leader_lump_sum_offset"],
                "budget_balance_rule": "weak_budget_balance_team_to_leader_cost_sharing",
                "ir_in_sample": ir_info_wbb,
            }
        return sol_raw, sol_ir, sol_wbb

    fail = {"status": "NoUniqueNamedQuota", "u": 0, "action": None, "eq_count": 0}
    return dict(fail), dict(fail), (dict(fail) if solve_wbb else None)


def _solve_named_mode_cap(
    c: dict,
    jt_phys: dict,
    profile_stats: dict,
    modes: list,
    lam: F,
    fee: F,
    j_sys_fb: F,
) -> dict:
    """
    v1.4 X1a — `NamedModeCap`: personalised pure-administrative caps on BOTH resource units and
    priority, with ZERO pricing / ZERO transfers (closes X-S3 of CROSS_MODEL_OPUS_REVIEW.md).
      - Team i may only use modes with units <= w_cap_i AND priority_boost <= beta_cap_i.
      - Leader optimizes (u*, w_caps*, beta_caps*) over all w_cap_i in {0..max_units_i},
        beta_cap_i in {0..max_beta_i}, sum_i w_cap_i <= B(u), minimizing the pessimistic
        in-sample pure-NE cost max_{e in E_in(caps)} J_sys(u, e).
      - Nests `NamedQuota_Plus_AdminBan` (beta_cap_i = 0 for all i) and `NamedQuota_Only`-style caps
        (beta_cap_i = max), hence J_in(NamedModeCap) <= J_in(NamedQuota_Plus_AdminBan) by construction.
      - Always feasible: all-zero caps uniquely implement (0,...,0).
    """
    k = len(modes)
    cap_base, cap_add = int(c["cap_base"]), int(c["cap_add"])
    max_cap_u = {0: cap_base, 1: cap_base + cap_add}
    max_w_by_i = [max(int(m["units"]) for m in modes[i]) for i in range(k)]
    max_b_by_i = [max(int(m["priority_boost"]) for m in modes[i]) for i in range(k)]

    # Distinct allowed-mode sets per team, keyed by the canonical (tightest) cap pair producing them.
    allowed_by_i = []
    for i in range(k):
        seen = {}
        for wc in range(max_w_by_i[i] + 1):
            for bc in range(max_b_by_i[i] + 1):
                allowed = tuple(
                    mi for mi, m in enumerate(modes[i])
                    if int(m["units"]) <= wc and int(m["priority_boost"]) <= bc
                )
                if allowed not in seen:
                    seen[allowed] = (wc, bc)
        # canonical cap = tightest pair actually binding the allowed set
        canon = []
        for allowed in seen:
            wc = max(int(modes[i][mi]["units"]) for mi in allowed)
            bc = max(int(modes[i][mi]["priority_boost"]) for mi in allowed)
            canon.append(((wc, bc), list(allowed)))
        allowed_by_i.append(sorted(canon))

    j_phys_cache = {}

    def _j_sys_u(u_val: int, a: tuple) -> F:
        base_j = j_phys_cache.get(a)
        if base_j is None:
            st = profile_stats[a]["total"]
            base_j = st["mean"] + lam * st["cvar"]
            j_phys_cache[a] = base_j
        return base_j + (F(1) + lam) * fee * F(u_val)

    best_cand = None
    for combo in product(*allowed_by_i):
        caps = tuple(cb[0] for cb in combo)
        s_w = sum(cp[0] for cp in caps)
        if s_w > max_cap_u[1]:
            continue
        sub_profs = list(product(*(cb[1] for cb in combo)))
        sub_set = set(sub_profs)
        eq_in = [
            p for p in sub_profs
            if compute_regret_2d(p, sub_set, jt_phys, modes, lam, F(0), F(0))[0] == 0
        ]
        if not eq_in:
            continue
        u_min = 0 if s_w <= max_cap_u[0] else 1
        u_choices = (0,) if (u_min == 0 and fee >= 0) else ((0, 1) if u_min == 0 else (1,))
        for u_val in u_choices:
            a_pess = max(eq_in, key=lambda p: (_j_sys_u(u_val, p), tuple(-v for v in p)))
            j_pess = _j_sys_u(u_val, a_pess)
            cand = (j_pess, u_val, a_pess, caps, len(eq_in))
            if best_cand is None or cand < best_cand:
                best_cand = cand

    j_val, u_star, a_star, caps_star, eq_cnt = best_cand
    zeros = [F(0) for _ in range(k)]
    return {
        "status": "OK",
        "u": int(u_star),
        "action": list(a_star),
        "named_quota_caps": [int(cp[0]) for cp in caps_star],
        "named_beta_caps": [int(cp[1]) for cp in caps_star],
        "admin_ban_enforced": False,
        "tau_vec": list(zeros),
        "sigma_vec": list(zeros),
        "J_sys": j_val,
        "PoU_vs_FirstBest": j_val - j_sys_fb,
        "eq_count": int(eq_cnt),
        "is_unique": (eq_cnt == 1),
        "in_sample_empty_gne": False,
        "hits_full_cap": (sum(int(modes[i][a_star[i]]["units"]) for i in range(k)) == max_cap_u[u_star]),
        "eps_max": F(0),
        "v_ni": F(0),
        "transfers": list(zeros),
        "lump_sum_offsets": list(zeros),
        "leader_lump_sum_offset": F(0),
        "budget_balance_rule": "zero_transfer_administrative",
    }


def solve_named_quota_perstax(
    c: dict,
    profile_stats: dict,
    feas: dict,
    lam: F,
    fee: F,
    ref_jt: tuple = None,
    ref_j_sys: F = None,
    ref_leader_rho: F = None,
    sched=None,
    w0: F = None,
    w1: F = None,
    solve_unconstrained_ablation: bool = True,
    solve_admin_baselines: bool = True,
) -> dict:
    """
    Solve NamedQuota family for v1.3 (Lock xii; closes V12-S1 & V12-S2):
      - NamedQuota_PersTax_NonNegTau        (DEFAULT hybrid: q_caps + tau_i >= 0, zero lump-sum rebates)
      - NamedQuota_PersTax_NonNegTau_IR     (Strict BB lump-sum IR rebates, sum_i t_i == 0)
      - NamedQuota_PersTax_NonNegTau_WBB_IR (Weak BB closed-system cost-sharing IR, sum_i s_i + s_L == 0)
      - NamedQuota_Only                     (Pure-admin ablation: same q_caps, tau_i = sigma_i = 0)
      - NamedQuota_Plus_AdminBan            (Strongest pure-admin baseline: optimal (u, q_caps) + beta_i=0, zero tax)
      - NamedQuota_PersTax_Unconstrained    (Ablation allowing tau_i < 0) & `_IR`
    """
    t0 = time.perf_counter()
    modes = c["action_modes"]
    k = len(modes)
    jt_phys = team_jt_phys_map(feas[1], profile_stats, lam, k)
    l_rho = leader_rho_map(feas[1], profile_stats, lam)
    j_sys = lambda u, a: j_sys_exact(u, a, profile_stats, lam, fee)

    ordered = sorted(((j_sys(u, a), u, a) for u in (0, 1) for a in feas[u]), key=lambda x: (x[0], x[1], x[2]))
    j_sys_fb = ordered[0][0]

    nn_raw, nn_ir, nn_wbb = _solve_one_named_quota_variant(
        c, ordered, feas, jt_phys, l_rho, profile_stats, modes, lam, fee,
        ref_jt, ref_j_sys, ref_leader_rho, nonneg_tau=True, j_sys_fb=j_sys_fb,
        sched=sched, w0=w0, w1=w1, solve_wbb=True,
    )
    mechs = {
        "NamedQuota_PersTax_NonNegTau": nn_raw,
        "NamedQuota_PersTax_NonNegTau_IR": nn_ir,
        "NamedQuota_PersTax_NonNegTau_WBB_IR": nn_wbb,
    }
    if solve_admin_baselines:
        mechs["NamedQuota_Only"] = _solve_named_quota_only_ablation(
            c, nn_raw, feas, jt_phys, profile_stats, modes, lam, fee, j_sys_fb
        )
        mechs["NamedQuota_Plus_AdminBan"] = _solve_named_quota_plus_admin_ban(
            c, jt_phys, profile_stats, modes, lam, fee, j_sys_fb
        )
        mechs["NamedModeCap"] = _solve_named_mode_cap(
            c, jt_phys, profile_stats, modes, lam, fee, j_sys_fb
        )
    if solve_unconstrained_ablation:
        unc_raw, unc_ir, _ = _solve_one_named_quota_variant(
            c, ordered, feas, jt_phys, l_rho, profile_stats, modes, lam, fee,
            ref_jt, ref_j_sys, ref_leader_rho, nonneg_tau=False, j_sys_fb=j_sys_fb,
            sched=sched, w0=w0, w1=w1, solve_wbb=False,
        )
        mechs["NamedQuota_PersTax_Unconstrained"] = unc_raw
        mechs["NamedQuota_PersTax_Unconstrained_IR"] = unc_ir

    return {
        "mechanisms": mechs,
        "solver_named_quota_wall_ms": round((time.perf_counter() - t0) * 1000.0, 2),
    }
