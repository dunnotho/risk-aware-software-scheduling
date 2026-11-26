# redo/baseline/versions/v1_3/src/baselines_external.py
"""
Verified Open-Access External & Trivial Baselines for v1.3 (Lock viii):
  - B0_Det_MSRCPSP: Deterministic Dynamic MS-RCPSP ignoring risk signal X (Snauwaert & Vanhoucke 2023).
  - AdminBan (beta=0): Prohibits priority boosting (restricts modes to {0, 1, 3}), Opt / Pess / Unique.
  - Untolled GNE / Stackelberg & MinEps_GNE: Reports BOTH max_i (Duguet et al. 2025) & V_NI = sum_i (Harks & Schwarz 2025).
  - B6a_CCPM_RSEM: Critical Chain statistical buffer-sizing (z=1.645 default, plus z=1.282 & Cut-and-Paste 50%).
  - B6b1_Proactive_SAA (FirstBest): Centralized proactive stochastic scheduling over Omega(X).
  - B6b2_Reactive_2Stage (q=0.75 Stage 1) AND B6b2_Reactive_SAA_S1 (Proactive SAA Stage 1):
      * Stability shift measured strictly against unchanged Stage-1 action under the SAME
        scenario y: |st(a2, y) - st(a0, y)| -> EXACT 0.0000 NCU when a2 == a0 (matches Shen et al. 2016 p. 7 Eq. (7))!
      * Stage-2 scenario subsampling uses deterministic hash-shuffled unbiased draws.
      * Stage-1 deterministic q-quantile objective scales BOTH L_phys and fee*u0 by (1 + lam).
      * Direct 2-stage realized evaluator `evaluate_b6b2_on_realized_scenario` for Track A realized sprints!
"""
from fractions import Fraction as F
import math

from src.common_v13 import dist_stats, u64_from_seed
from src.mslib_clean_adapter import (
    dispatch_dynamic,
    dispatch_dynamic_2stage,
    effective_priority,
    task_durations,
)
from src.solver_2d_chebyshev import compute_regret_2d, j_sys_exact, leader_rho_map, team_jt_phys_map


def _pack_zero_toll(status: str, u: int, a: tuple, j_sys_fn, jt_phys: dict, feas_set: set, modes: list, lam: F, eq_count: int = 0) -> dict:
    k = len(modes)
    if status != "OK" or a is None:
        return {
            "status": status,
            "u": int(u),
            "tau": F(0),
            "sigma": F(0),
            "action": None,
            "J_sys": None,
            "eq_count": int(eq_count),
            "eps_max": None,
            "v_ni": None,
            "transfers": [F(0) for _ in range(k)],
            "lump_sum_offsets": [F(0) for _ in range(k)],
        }
    rmax, vni, _, _ = compute_regret_2d(a, feas_set, jt_phys, modes, lam, F(0), F(0))
    return {
        "status": "OK",
        "u": int(u),
        "tau": F(0),
        "sigma": F(0),
        "action": list(a),
        "J_sys": j_sys_fn(u, a),
        "eq_count": int(eq_count),
        "is_unique": (eq_count == 1),
        "eps_max": rmax,
        "v_ni": vni,
        "transfers": [F(0) for _ in range(k)],
        "lump_sum_offsets": [F(0) for _ in range(k)],
    }


def pick_b6a_ccpm_action(
    c: dict,
    task_dur_vars: list,
    cap_limit: int,
    z_alpha: float = 1.645,
    mode: str = "rsem",
) -> tuple:
    k = len(c["team_tasks"])
    deadlines = [float(F(v)) for v in c["deadlines"]]
    det_fins = [float(v) for v in c["det_team_finishes"]]
    team_deficits = []
    for i in range(k):
        if mode == "cut_and_paste":
            buf = 0.50 * sum(math.sqrt(max(0.0, task_dur_vars[j])) for j in c["team_tasks"][i])
        else:
            var_sum = sum(max(0.0, task_dur_vars[j]) for j in c["team_tasks"][i])
            buf = z_alpha * math.sqrt(var_sum)
        slack = max(0.0, deadlines[i] - det_fins[i])
        deficit = max(0.0, buf - slack)
        team_deficits.append((deficit, buf, i))

    units_choice = [0] * k
    rem = cap_limit
    for deficit, buf, i in sorted(team_deficits, reverse=True):
        if rem <= 0 or deficit <= 0:
            continue
        ratio = deficit / max(1e-6, buf)
        want = 2 if ratio > 0.55 else 1
        take = min(want, rem)
        units_choice[i] = take
        rem -= take
    u_to_mode = {0: 0, 1: 1, 2: 3}
    return tuple(u_to_mode[u] for u in units_choice)


def solve_external_and_trivial_baselines(
    c: dict,
    profile_stats: dict,
    task_dur_vars: list,
    feas: dict,
    feas_sets: dict,
    lam: F,
    fee: F,
    b6a_z: float = 1.645,
    b6a_mode: str = "rsem",
    include_gne_baselines: bool = True,
    include_centralized: bool = True,
) -> dict:
    """
    Solve Centralized baselines (B0, B6a, B6b-1) when include_centralized=True
    and GNE/AdminBan/MinEps baselines when include_gne_baselines=True.
    Always returns exact reference profile (Untolled_GNE_u0_Opt or fallback B0) including exact leader_rho.
    """
    modes = c["action_modes"]
    k = len(modes)
    cap_base, cap_add = int(c["cap_base"]), int(c["cap_add"])
    jt_phys = team_jt_phys_map(feas[1], profile_stats, lam, k)
    l_rho = leader_rho_map(feas[1], profile_stats, lam)
    j_sys = lambda u, a: j_sys_exact(u, a, profile_stats, lam, fee)

    out = {}
    a_b0 = tuple(0 for _ in range(k))

    if include_centralized:
        # 1. B0: Deterministic Dynamic MS-RCPSP (u=0, a=(0,...,0))
        out["B0_Det_MSRCPSP"] = _pack_zero_toll("OK", 0, a_b0, j_sys, jt_phys, feas_sets[0], modes, lam, eq_count=1)

        # 2. B6a: CCPM-RSEM buffer-guided mitigation
        a_b6a_u0 = pick_b6a_ccpm_action(c, task_dur_vars, cap_base, z_alpha=b6a_z, mode=b6a_mode)
        a_b6a_u1 = pick_b6a_ccpm_action(c, task_dur_vars, cap_base + cap_add, z_alpha=b6a_z, mode=b6a_mode)
        _, u_b6a, a_b6a = min([(j_sys(0, a_b6a_u0), 0, a_b6a_u0), (j_sys(1, a_b6a_u1), 1, a_b6a_u1)])
        out["B6a_CCPM_RSEM"] = _pack_zero_toll("OK", u_b6a, a_b6a, j_sys, jt_phys, feas_sets[u_b6a], modes, lam, eq_count=1)

        # 3. B6b-1: Centralized Proactive SAA (First-Best under unified J_sys)
        u_fb, a_fb = min(((u, a) for u in (0, 1) for a in feas[u]), key=lambda p: (j_sys(p[0], p[1]), p[0], p[1]))
        out["B6b1_Proactive_SAA"] = _pack_zero_toll("OK", u_fb, a_fb, j_sys, jt_phys, feas_sets[u_fb], modes, lam, eq_count=1)

    if not include_gne_baselines:
        return {
            "mechanisms": out,
            "reference": {
                "label": "B0_Det_MSRCPSP",
                "u": 0,
                "action": a_b0,
                "jt_phys": jt_phys[a_b0],
                "j_sys": j_sys(0, a_b0),
                "leader_rho": l_rho[a_b0],
            },
            "u0_pure_gne_exists": None,
        }

    # 4. Untolled GNE & MinEps_GNE
    reg_unt = {
        u: {a: compute_regret_2d(a, feas_sets[u], jt_phys, modes, lam, F(0), F(0))[:2] for a in feas[u]}
        for u in (0, 1)
    }
    eq_unt = {u: [a for a in feas[u] if reg_unt[u][a][0] == 0] for u in (0, 1)}

    if eq_unt[0]:
        ao0 = min(eq_unt[0], key=lambda a: (j_sys(0, a), a))
        ap0 = max(eq_unt[0], key=lambda a: (j_sys(0, a), tuple(-v for v in a)))
        out["Untolled_GNE_u0_Opt"] = _pack_zero_toll("OK", 0, ao0, j_sys, jt_phys, feas_sets[0], modes, lam, eq_count=len(eq_unt[0]))
        out["Untolled_GNE_u0_Pess"] = _pack_zero_toll("OK", 0, ap0, j_sys, jt_phys, feas_sets[0], modes, lam, eq_count=len(eq_unt[0]))
    else:
        out["Untolled_GNE_u0_Opt"] = _pack_zero_toll("NoPureGNE", 0, None, j_sys, jt_phys, feas_sets[0], modes, lam)
        out["Untolled_GNE_u0_Pess"] = _pack_zero_toll("NoPureGNE", 0, None, j_sys, jt_phys, feas_sets[0], modes, lam)

    for m_name, is_opt in (("Untolled_Stack_Opt", True), ("Untolled_Stack_Pess", False)):
        cands = []
        for u in (0, 1):
            if not eq_unt[u]:
                continue
            a_u = min(eq_unt[u], key=lambda a: (j_sys(u, a), a)) if is_opt else max(eq_unt[u], key=lambda a: (j_sys(u, a), tuple(-v for v in a)))
            cands.append((j_sys(u, a_u), u, a_u, len(eq_unt[u])))
        if cands:
            _, u_b, a_b, ec = min(cands)
            out[m_name] = _pack_zero_toll("OK", u_b, a_b, j_sys, jt_phys, feas_sets[u_b], modes, lam, eq_count=ec)
        else:
            out[m_name] = _pack_zero_toll("SubgameNoPureGNE", 0, None, j_sys, jt_phys, feas_sets[0], modes, lam)

    eps0_min = min(reg_unt[0][a][0] for a in feas[0])
    e0_min_set = [a for a in feas[0] if reg_unt[0][a][0] == eps0_min]
    out["MinEps_GNE_Lex"] = _pack_zero_toll("OK", 0, min(e0_min_set), j_sys, jt_phys, feas_sets[0], modes, lam, eq_count=len(e0_min_set))
    out["MinEps_GNE_Opt"] = _pack_zero_toll(
        "OK", 0, min(e0_min_set, key=lambda a: (j_sys(0, a), a)), j_sys, jt_phys, feas_sets[0], modes, lam, eq_count=len(e0_min_set)
    )

    eps_by_u = {u: min(reg_unt[u][a][0] for a in feas[u]) for u in (0, 1)}
    if eps_by_u[0] == 0 or eps_by_u[1] == 0:
        out["Stackelberg_MinEps_Opt"] = dict(out["Untolled_Stack_Opt"])
    else:
        st_me = []
        for u in (0, 1):
            eu = [a for a in feas[u] if reg_unt[u][a][0] == eps_by_u[u]]
            a_u = min(eu, key=lambda a: (j_sys(u, a), a))
            st_me.append((eps_by_u[u], j_sys(u, a_u), u, a_u, len(eu)))
        _, _, u_s, a_s, ec_s = min(st_me)
        out["Stackelberg_MinEps_Opt"] = _pack_zero_toll("OK", u_s, a_s, j_sys, jt_phys, feas_sets[u_s], modes, lam, eq_count=ec_s)

    # 5. AdminBan (beta = 0 -> modes {0, 1, 3})
    ban_feas = {u: [a for a in feas[u] if all(int(modes[i][a[i]]["priority_boost"]) == 0 for i in range(k))] for u in (0, 1)}
    ban_sets = {u: set(ban_feas[u]) for u in (0, 1)}
    ban_eq = {
        u: [a for a in ban_feas[u] if compute_regret_2d(a, ban_sets[u], jt_phys, modes, lam, F(0), F(0))[0] == 0]
        for u in (0, 1)
    }
    for m_name, mode_sel in (("AdminBan_Opt", "opt"), ("AdminBan_Pess", "pess"), ("AdminBan_Unique", "uniq")):
        cands = []
        for u in (0, 1):
            if not ban_eq[u]:
                continue
            if mode_sel == "uniq" and len(ban_eq[u]) != 1:
                continue
            if mode_sel in ("opt", "uniq"):
                a_u = min(ban_eq[u], key=lambda a: (j_sys(u, a), a))
            else:
                a_u = max(ban_eq[u], key=lambda a: (j_sys(u, a), tuple(-v for v in a)))
            cands.append((j_sys(u, a_u), u, a_u, len(ban_eq[u])))
        if cands:
            _, ub, ab, ec = min(cands)
            out[m_name] = _pack_zero_toll("OK", ub, ab, j_sys, jt_phys, ban_sets[ub], modes, lam, eq_count=ec)
        else:
            st_lbl = "NoUniqueGNE" if mode_sel == "uniq" else "SubgameNoPureGNE"
            out[m_name] = _pack_zero_toll(st_lbl, 0, None, j_sys, jt_phys, ban_sets[0], modes, lam)

    # 6. v1.4 X1b — Focal recommendations (Leader announces a* with NO caps and NO transfers beyond the
    #    underlying contract). Deployment rule (sealed in PREREGISTRATION_V14.md): teams coordinate on the
    #    announced a* iff a* is an equilibrium of the deployed contract; otherwise the pessimistic
    #    equilibrium applies (self-enforcing focal point). Evaluated OOS in evaluator_v13._resolve_deployed_oos_equilibria.
    def _focal_from(src_name: str, contract_eq: dict, contract_sets: dict) -> dict:
        src = out.get(src_name)
        if src is None or src.get("status") != "OK":
            return _pack_zero_toll("SubgameNoPureGNE", 0, None, j_sys, jt_phys, feas_sets[0], modes, lam)
        u_s, a_s = int(src["u"]), tuple(src["action"])
        rec = _pack_zero_toll("OK", u_s, a_s, j_sys, jt_phys, contract_sets[u_s], modes, lam, eq_count=len(contract_eq[u_s]))
        rec["focal_source"] = src_name
        rec["focal_self_enforcing_in_sample"] = (a_s in set(contract_eq[u_s]))
        return rec

    out["Focal_AdminBan_Opt"] = _focal_from("AdminBan_Opt", ban_eq, ban_sets)
    out["Focal_Untolled_Stack_Opt"] = _focal_from("Untolled_Stack_Opt", eq_unt, feas_sets)

    # Focal_FirstBest: Leader announces the first-best profile in the untolled contract.
    u_fb_f, a_fb_f = min(((u, a) for u in (0, 1) for a in feas[u]), key=lambda p: (j_sys(p[0], p[1]), p[0], p[1]))
    eq_fb_set = set(eq_unt[u_fb_f])
    if a_fb_f in eq_fb_set:
        rec_fb = _pack_zero_toll("OK", u_fb_f, a_fb_f, j_sys, jt_phys, feas_sets[u_fb_f], modes, lam, eq_count=len(eq_unt[u_fb_f]))
        rec_fb["focal_self_enforcing_in_sample"] = True
    elif eq_unt[u_fb_f]:
        rec_fb = _pack_zero_toll("OK", u_fb_f, a_fb_f, j_sys, jt_phys, feas_sets[u_fb_f], modes, lam, eq_count=len(eq_unt[u_fb_f]))
        a_p = max(eq_unt[u_fb_f], key=lambda a: (j_sys(u_fb_f, a), tuple(-v for v in a)))
        rec_fb["J_sys"] = j_sys(u_fb_f, a_p)  # in-sample self-enforcing value (a* not an equilibrium)
        rec_fb["focal_self_enforcing_in_sample"] = False
    else:
        rec_fb = _pack_zero_toll("SubgameNoPureGNE", 0, None, j_sys, jt_phys, feas_sets[0], modes, lam)
    rec_fb["focal_source"] = "B6b1_Proactive_SAA"
    out["Focal_FirstBest"] = rec_fb

    if out["Untolled_GNE_u0_Opt"]["status"] == "OK":
        a_ref = tuple(out["Untolled_GNE_u0_Opt"]["action"])
        ref_label = "Untolled_GNE_u0_Opt"
    else:
        a_ref = a_b0
        ref_label = "B0_Det_MSRCPSP"

    return {
        "mechanisms": out,
        "reference": {
            "label": ref_label,
            "u": 0,
            "action": a_ref,
            "jt_phys": jt_phys[a_ref],
            "j_sys": j_sys(0, a_ref),
            "leader_rho": l_rho[a_ref],
        },
        "u0_pure_gne_exists": len(eq_unt[0]) > 0,
    }


# ---------------------------------------------------------------------------
# Fair B6b-2: Non-Anticipative 2-Stage Reactive Online Rescheduling
# Fixes V10-F3 (Shen Eq. (7) zero spurious shift + unbiased hash-shuffled Stage-2 bank)
# & V10-M3 ((1+lam) Stage-1 scaling) + adds Proactive SAA Stage-1 variant!
# ---------------------------------------------------------------------------
def _quantile_shock_vector(cond_bank: dict, w0: F, w1: F, n_tasks: int, q: float) -> tuple:
    vals_by_task = [[] for _ in range(n_tasks)]
    for z, wz in ((0, w0), (1, w1)):
        wf = float(wz)
        if wf <= 0.0:
            continue
        for y, py in cond_bank[z]:
            p = wf * float(py)
            for j in range(n_tasks):
                vals_by_task[j].append((y[j], p))
    out = []
    for j in range(n_tasks):
        acc = 0.0
        chosen = F(0)
        for v, p in sorted(vals_by_task[j], key=lambda pair: pair[0]):
            acc += p
            chosen = v
            if acc >= q - 1e-12:
                break
        out.append(chosen)
    return tuple(out)


def unbiased_stage2_subbank(cond_bank: dict, n_draws_s2: int, tag_id: str = "s2") -> dict:
    """
    Deterministic hash-shuffled unbiased subsample of cond_bank[z] (fixes V10-F3 lex prefix bias [:32]!).
    Preserves exact probability normalization sum(p) == 1.
    """
    out = {}
    for z in (0, 1):
        rows_z = cond_bank[z]
        if n_draws_s2 is None or n_draws_s2 >= len(rows_z):
            out[z] = rows_z
        else:
            shuf_idx = sorted(range(len(rows_z)), key=lambda idx_i: u64_from_seed("v11_b6b2_unbiased_s2", tag_id, z, idx_i))
            sub = [rows_z[idx_i] for idx_i in shuf_idx[:n_draws_s2]]
            norm = sum(py for _, py in sub)
            out[z] = [(y, py / norm) for y, py in sub]
    return out


def _eval_2stage_scenario_fair(
    c: dict,
    a0: tuple,
    a2: tuple,
    y: tuple,
    t_mid: F,
    kappa: F,
    efficacy_discount: F,
    d2_cache: dict,
) -> dict:
    """
    Exact single-scenario evaluation of 2-stage reactive rescheduling (Shen et al. 2016 Eq. (7)):
      - Stability shift compares st(a2, y) against st(a0, y) under the SAME realized scenario y!
      - Guarantees stab_cost == F(0) identically whenever a2 == a0!
    """
    modes = c["action_modes"]
    k = len(modes)
    deadlines = [F(v) for v in c["deadlines"]]
    proj_deadline = F(c["project_deadline"])
    late_rates = [F(v) for v in c["late_rates"]]
    q_proj = F(c["q_proj"])
    milestones = c["milestone_tasks"]
    det_mk = max(1, int(c["det_dynamic_makespan"]))

    def _run(a_cur: tuple):
        ck = (a0, a_cur, y, t_mid, efficacy_discount)
        res = d2_cache.get(ck)
        if res is None:
            prio_s1 = effective_priority(c, a0)
            prio_s2 = prio_s1 if a_cur == a0 else effective_priority(c, a_cur)
            d1 = task_durations(c, y, a0, efficacy_discount)
            d2 = d1 if a_cur == a0 else task_durations(c, y, a_cur, efficacy_discount)
            st_r, ft_r, frozen = dispatch_dynamic_2stage(c, d1, d2, prio_s1, prio_s2, t_mid)
            ms_f = tuple(max(ft_r[j] for j in ts) for ts in milestones)
            mk = max(ft_r)
            res = (st_r, ms_f, mk, frozen)
            d2_cache[ck] = res
        return res

    st_r, ms_f, mk, frozen = _run(a2)
    ref_st = st_r if a2 == a0 else _run(a0)[0]

    costs_s1 = [F(modes[i][a0[i]]["cost"]) for i in range(k)]
    costs_s2 = [F(modes[i][a2[i]]["cost"]) for i in range(k)]

    team_losses = []
    stab_total = F(0)
    for i in range(k):
        tasks_i = c["team_tasks"][i]
        n_i = len(tasks_i)
        n_frz = sum(1 for j in tasks_i if frozen[j])
        n_rem = n_i - n_frz
        mit_c = max(costs_s1[i], costs_s2[i]) if n_frz > 0 else costs_s2[i]
        mode_switch = F(1) if (n_rem > 0 and a2[i] != a0[i]) else F(0)
        if n_rem > 0 and a2 != a0:
            shift_i = sum(abs(st_r[j] - ref_st[j]) for j in tasks_i if not frozen[j]) / (F(n_rem) * F(det_mk, 10))
        else:
            shift_i = F(0)
        stab_i = kappa * (mode_switch + shift_i)
        stab_total += stab_i
        late_i = late_rates[i] * max(F(0), ms_f[i] - deadlines[i])
        team_losses.append(mit_c + late_i + stab_i)

    proj_pen = q_proj * max(F(0), mk - proj_deadline)
    tot_phys = sum(team_losses) + proj_pen
    return {
        "losses": tuple(team_losses),
        "total_phys": tot_phys,
        "stab_cost": stab_total,
        "makespan": mk,
        "deadline_miss": F(1) if mk > proj_deadline else F(0),
    }


def solve_b6b2_reactive_2stage_policy(
    c: dict,
    cond_bank: dict,
    masked_weights: tuple,
    evid_weights_by_x: dict,
    feas: dict,
    lam: F,
    fee: F,
    mid_fraction: F = F(9, 20),
    quantile_q: float = 0.75,
    kappa: F = F(1, 2),
    efficacy_discount: F = F(1),
    stage1_mode: str = "quantile",
    pstats_by_state: dict = None,
    n_draws_s2: int = 64,
    stage1_override: tuple = None,
    dispatch_2stage_cache: dict = None,
) -> dict:
    """
    Fair non-anticipative 2-stage reactive policy (Shen et al. 2016 Eq. (7) + van den Houten et al. 2024):
      - stage1_mode == 'quantile': conservative q-quantile masked duration vector with consistent (1+lam) scaling.
      - stage1_mode == 'proactive_saa': optimal 1-stage Proactive SAA action on masked distribution (requires pstats_by_state['masked']).
      - Stage 2: freezes tasks started before t_mid, enforces u2 >= u0 and cumulative quota conservation
        sum_i max(w_i(a0), w_i(a2)) <= B(u2), optimizes on UNBIASED hash-shuffled cond_bank with exact
        Shen Eq. (7) stability |st(a2, y) - st(a0, y)| (0.0000 when a2 == a0).
    """
    modes = c["action_modes"]
    k = len(modes)
    n = len(c["base"])
    deadlines = [F(v) for v in c["deadlines"]]
    proj_deadline = F(c["project_deadline"])
    late_rates = [F(v) for v in c["late_rates"]]
    q_proj = F(c["q_proj"])
    milestones = c["milestone_tasks"]
    det_mk = max(1, int(c["det_dynamic_makespan"]))
    t_mid = F(int((F(det_mk) * mid_fraction) // 1))
    factor = F(1) + lam

    # Stage 1 (strictly non-anticipative: uses ONLY masked distribution!)
    if stage1_override is not None:
        u0_star, a0_star = stage1_override[0], tuple(stage1_override[1])
    elif stage1_mode == "proactive_saa":
        if pstats_by_state is None or "masked" not in pstats_by_state:
            raise ValueError("stage1_mode='proactive_saa' requires pstats_by_state['masked']")
        ps_m = pstats_by_state["masked"]
        u0_star, a0_star = min(
            ((u0, a0) for u0 in (0, 1) for a0 in feas[u0]),
            key=lambda p: (j_sys_exact(p[0], p[1], ps_m, lam, fee), p[0], p[1]),
        )
    elif stage1_mode == "quantile":
        y_q = _quantile_shock_vector(cond_bank, masked_weights[0], masked_weights[1], n, quantile_q)
        best_s1 = None
        for u0 in (0, 1):
            for a0 in feas[u0]:
                prio0 = effective_priority(c, a0)
                d0 = task_durations(c, y_q, a0, efficacy_discount)
                _, ft0 = dispatch_dynamic(c, d0, prio0)
                costs0 = [F(modes[i][a0[i]]["cost"]) for i in range(k)]
                ms_f0 = [max(ft0[j] for j in ts) for ts in milestones]
                mk0 = max(ft0)
                l_phys0 = sum(costs0[i] + late_rates[i] * max(F(0), ms_f0[i] - deadlines[i]) for i in range(k))
                l_phys0 += q_proj * max(F(0), mk0 - proj_deadline)
                # V10-M3 fix: consistent coherent risk rho_lam(L_phys + fee*u0) = (1+lam)*(L_phys + fee*u0)
                tot0 = factor * (l_phys0 + fee * F(u0))
                cand = (tot0, u0, a0)
                if best_s1 is None or cand < best_s1:
                    best_s1 = cand
        _, u0_star, a0_star = best_s1
    else:
        raise ValueError(f"Unknown stage1_mode: {stage1_mode}")

    d2_cache = dispatch_2stage_cache if dispatch_2stage_cache is not None else {}
    s2_banks = unbiased_stage2_subbank(cond_bank, n_draws_s2, tag_id=str(c.get("base_project_id", "proj")))

    def eval_stage2_on_weights(u2: int, a2: tuple, w0: F, w1: F) -> F:
        tot_pairs = []
        for z, wz in ((0, w0), (1, w1)):
            if wz == 0:
                continue
            for y, py in s2_banks[z]:
                sc = _eval_2stage_scenario_fair(c, a0_star, a2, y, t_mid, kappa, efficacy_discount, d2_cache)
                tot_pairs.append((sc["total_phys"], wz * py))
        if lam == 0:
            return fee * F(u2) + sum((v * p for v, p in tot_pairs), F(0))
        st_tot = dist_stats(tot_pairs)
        return factor * fee * F(u2) + st_tot["mean"] + lam * st_tot["cvar"]

    stage2_by_x = {}
    w_s1 = [int(modes[i][a0_star[i]]["units"]) for i in range(k)]
    for x_key, (wx0, wx1) in evid_weights_by_x.items():
        best_s2 = None
        for u2 in range(u0_star, 2):
            cap_u2 = int(c["cap_base"]) + int(c["cap_add"]) * u2
            cand_as = [
                a for a in feas[u2]
                if sum(max(w_s1[i], int(modes[i][a[i]]["units"])) for i in range(k)) <= cap_u2
            ]
            if not cand_as:
                cand_as = [a0_star]
            if len(cand_as) > 100:
                if pstats_by_state is not None and str(x_key) in pstats_by_state:
                    ps_x = pstats_by_state[str(x_key)]
                    cand_as = sorted(cand_as, key=lambda a: (j_sys_exact(u2, a, ps_x, lam, fee), a))[:100]
                else:
                    cand_set = {a0_star}
                    cand_ok = set(cand_as)
                    for m_idx in range(len(modes[0])):
                        prof_u = tuple(m_idx for _ in range(k))
                        if prof_u in cand_ok:
                            cand_set.add(prof_u)
                    for i in range(k):
                        for m_idx in range(len(modes[i])):
                            alt = a0_star[:i] + (m_idx,) + a0_star[i + 1 :]
                            if alt in cand_ok:
                                cand_set.add(alt)
                    cand_as = sorted(cand_set)
                if a0_star not in cand_as:
                    cand_as.append(a0_star)
            for a2 in cand_as:
                val = eval_stage2_on_weights(u2, a2, wx0, wx1)
                if best_s2 is None or (val, u2, a2) < best_s2:
                    best_s2 = (val, u2, a2)
        stage2_by_x[str(x_key)] = {"u2": int(best_s2[1]), "a2": list(best_s2[2]), "pred_J_sys": best_s2[0]}

    return {
        "status": "OK",
        "stage1_mode": stage1_mode,
        "t_mid": t_mid,
        "quantile_q": quantile_q if stage1_mode == "quantile" else None,
        "kappa": kappa,
        "n_draws_s2": int(min(n_draws_s2, len(cond_bank[0]))) if n_draws_s2 else len(cond_bank[0]),
        "u0": int(u0_star),
        "a0": list(a0_star),
        "stage2_by_x": stage2_by_x,
    }


def evaluate_b6b2_on_truth_pmf(
    c: dict,
    policy: dict,
    x_key: str,
    pmf: list,
    lam: F,
    fee: F,
    efficacy_discount: F = F(1),
    dispatch_2stage_cache: dict = None,
) -> list:
    """Evaluate a sealed fair B6b-2 2-stage policy on an evaluator_only truth PMF."""
    t_mid = F(policy["t_mid"])
    kappa = F(policy["kappa"])
    a0 = tuple(policy["a0"])
    st2 = policy["stage2_by_x"][str(x_key)]
    u2 = int(st2["u2"])
    a2 = tuple(st2["a2"])
    d2_cache = dispatch_2stage_cache if dispatch_2stage_cache is not None else {}

    rows = []
    for y, py in pmf:
        sc = _eval_2stage_scenario_fair(c, a0, a2, y, t_mid, kappa, efficacy_discount, d2_cache)
        rows.append({
            "p": py,
            "losses": sc["losses"],
            "total": sc["total_phys"] + fee * F(u2),
            "total_phys": sc["total_phys"],
            "stab_cost": sc["stab_cost"],
            "makespan": sc["makespan"],
            "deadline_miss": sc["deadline_miss"],
            "u": u2,
        })
    return rows


def evaluate_b6b2_on_realized_scenario(
    c: dict,
    policy: dict,
    x_key: str,
    y_realized: tuple,
    lam: F,
    fee: F,
    efficacy_discount: F = F(1),
    dispatch_2stage_cache: dict = None,
) -> dict:
    """
    Evaluate a sealed fair B6b-2 policy directly on ONE realized sprint shock vector y_realized
    using exact 2-stage rules at t_mid = floor(0.45 * det_mk) and Shen Eq. (7) stability penalty
    (0.0000 when a2 == a0). On a single scenario, rho_lam(L + fee*u2) = (1+lam)*(L + fee*u2).
    """
    t_mid = F(policy["t_mid"])
    kappa = F(policy["kappa"])
    a0 = tuple(policy["a0"])
    st2 = policy["stage2_by_x"][str(x_key)]
    u2 = int(st2["u2"])
    a2 = tuple(st2["a2"])
    d2_cache = dispatch_2stage_cache if dispatch_2stage_cache is not None else {}

    sc = _eval_2stage_scenario_fair(c, a0, a2, y_realized, t_mid, kappa, efficacy_discount, d2_cache)
    j_real = (F(1) + lam) * (sc["total_phys"] + fee * F(u2))
    return {
        "J_sys_realized": float(j_real),
        "total_phys": float(sc["total_phys"]),
        "stab_cost": float(sc["stab_cost"]),
        "makespan": float(sc["makespan"]),
        "deadline_miss": float(sc["deadline_miss"]),
        "u2": u2,
        "a0": list(a0),
        "a2": list(a2),
    }
