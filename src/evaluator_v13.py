# redo/baseline/versions/v1_3/src/evaluator_v13.py
"""
Physically Separated Post-Decision Evaluator for v1.3 (Closes V12-S1, V12-S2, V12-S4, V12-M2):

Consumes sealed decision records (which NEVER see evaluator_only truth) and evaluates:
  1. ACTUAL DEPLOYED OUT-OF-SAMPLE EQUILIBRIUM `E_OOS(contract; 2H truth)` for ALL 24 decentralized mechanisms
     (including `NamedQuota_Only`, `NamedQuota_Plus_AdminBan`, and `NamedQuota_PersTax_NonNegTau_WBB_IR`):
       - Primary deployed metric: `J_sys_cond` == `Actual_EOOS_Pess` (alongside `J_sys_cond_opt` == `Actual_EOOS_Opt`).
       - Explicit empty pure-GNE rate (`|E_OOS| == 0`) NEVER silently dropped from denominator:
         reports `empty_eoos_branches`, `nonempty_jsys_weighted_sum / nonempty_prob_sum`,
         minimum-regret fallback `E_OOS^{min-eps}` (primary full-sample),
         AND conservative upper bound `J_sys_cond_worst_empty_fb` (`WorstFeasFB`, published on EVERY main table).
       - In-sample action `a*_train` preserved strictly as diagnostic column (`J_sys_cond_astar_train`).
  2. Centralized mechanisms (5: B0, B6a, B6b-1, B6b-2 x2) enforce (u*, a*) directly (`Actual_EOOS == a*_train`).
  3. Direct Realized-Sprint Evaluation on `track_a_sprint_realized.jsonl`.
  4. Unified VOI (1x & (1+lam)x) and OOS IR (Team, Leader & Joint Pareto-IR under CVaR for BOTH Strict BB and Weak BB,
     with explicit OOS IR Backfire and Equilibrium-Shift Backfire diagnostics; V12-S2).
  5. Fixes V12-M2: `fast_lam0=True` computes and exports COMPLETE `ir_oos[(lam_str, m)]` matching `fast_lam0=False`
     bit-for-bit (0.0 diff on both `metrics` and `ir_oos`).
  6. Stratum-wide EACGR v1.2.1 Governance Audit on all 29 REAL mechanisms across 6 charters (C1..C5 + C3b).
"""
from collections import defaultdict
from fractions import Fraction as F
from itertools import product
import statistics

from src.baselines_external import (
    evaluate_b6b2_on_realized_scenario,
    evaluate_b6b2_on_truth_pmf,
)
from src.common_v13 import dist_stats
from src.eacgr_live_gate import (
    DECENTRALIZED_MECHANISMS,
    assert_rebate_permission_compliance,
    canonical_governance_charters,
    filter_mechanisms_4valued,
)
from src.mslib_clean_adapter import (
    dispatch_dynamic,
    effective_priority,
    feasible_profiles,
    task_durations,
)
from src.solver_2d_chebyshev import compute_regret_2d, transfers_2d
from src.solver_named_quota import compute_regret_personalized, transfers_personalized_2d


def _resolve_deployed_oos_equilibria(
    m_name: str,
    dm: dict,
    feas: dict,
    feas_sets: dict,
    ban_feas: dict,
    ban_sets: dict,
    jt_oos: dict,
    jsys_oos_u: dict,
    modes: list,
    lam: F,
) -> dict:
    """
    Resolve exact out-of-sample deployed equilibrium set E_OOS for mechanism `m_name`
    under its deployed contract `dm` on OOS truth team risks `jt_oos`.
    For centralized mechanisms, directly returns the mandated action `a_tup`.
    """
    k = len(modes)
    a_tup = tuple(dm["action"])
    u_val = int(dm["u"])

    if m_name not in DECENTRALIZED_MECHANISMS:
        return {
            "decentralized": False,
            "a_pess": a_tup,
            "a_opt": a_tup,
            "a_worst_fb": a_tup,
            "a_worst_contract": a_tup,
            "contract_profs_count": 1,
            "n_eq_oos": 1,
            "eq_oos_empty": False,
            "eq_oos_singleton": True,
            "eq_oos_multi": False,
            "a_star_in_eq_oos": True,
            "exact_astar_unique_oos": True,
            "min_eps_oos": F(0),
            "regret_astar_operating": F(0),
            "v_ni_astar_operating": F(0),
            "actual_transfers_pess": tuple(F(0) for _ in range(k)),
        }

    # Determine deployed contract feasible set & exact regret oracle
    if m_name == "NamedModeCap":
        q_caps = dm["named_quota_caps"]
        b_caps = dm["named_beta_caps"]
        allowed_i = [
            [
                mi for mi, mod_d in enumerate(modes[i])
                if int(mod_d["units"]) <= q_caps[i] and int(mod_d["priority_boost"]) <= b_caps[i]
            ]
            for i in range(k)
        ]
        contract_profs = list(product(*allowed_i))
        contract_set = set(contract_profs)
        r_by_p = {
            p: compute_regret_2d(p, contract_set, jt_oos, modes, lam, F(0), F(0))[:2]
            for p in contract_profs
        }
        reg_astar, vni_astar = r_by_p[a_tup]
        tr_fn = lambda prof: tuple(F(0) for _ in range(k))
    elif m_name == "NamedQuota_Plus_AdminBan":
        q_caps = dm["named_quota_caps"]
        allowed_i = [
            [
                mi for mi, mod_d in enumerate(modes[i])
                if int(mod_d["units"]) <= q_caps[i] and int(mod_d["priority_boost"]) == 0
            ]
            for i in range(k)
        ]
        contract_profs = list(product(*allowed_i))
        contract_set = set(contract_profs)
        r_by_p = {
            p: compute_regret_2d(p, contract_set, jt_oos, modes, lam, F(0), F(0))[:2]
            for p in contract_profs
        }
        reg_astar, vni_astar = r_by_p[a_tup]
        tr_fn = lambda prof: tuple(F(0) for _ in range(k))
    elif m_name == "NamedQuota_Only":
        q_caps = dm["named_quota_caps"]
        allowed_i = [
            [mi for mi, mod_d in enumerate(modes[i]) if int(mod_d["units"]) <= q_caps[i]]
            for i in range(k)
        ]
        contract_profs = list(product(*allowed_i))
        contract_set = set(contract_profs)
        r_by_p = {
            p: compute_regret_2d(p, contract_set, jt_oos, modes, lam, F(0), F(0))[:2]
            for p in contract_profs
        }
        reg_astar, vni_astar = r_by_p[a_tup]
        tr_fn = lambda prof: tuple(F(0) for _ in range(k))
    elif m_name.startswith("NamedQuota_PersTax"):
        q_caps = dm["named_quota_caps"]
        allowed_i = [
            [mi for mi, mod_d in enumerate(modes[i]) if int(mod_d["units"]) <= q_caps[i]]
            for i in range(k)
        ]
        contract_profs = list(product(*allowed_i))
        contract_set = set(contract_profs)
        t_vec = tuple(F(v) for v in dm["tau_vec"])
        s_vec = tuple(F(v) for v in dm["sigma_vec"])
        r_by_p = {
            p: compute_regret_personalized(p, contract_set, jt_oos, modes, lam, t_vec, s_vec)
            for p in contract_profs
        }
        reg_astar, vni_astar = r_by_p[a_tup]
        tr_fn = lambda prof: transfers_personalized_2d(modes, prof, t_vec, s_vec)
    elif m_name.startswith("AdminBan") or m_name == "Focal_AdminBan_Opt":
        contract_profs = ban_feas[u_val]
        contract_set = ban_sets[u_val]
        r_by_p = {
            p: compute_regret_2d(p, contract_set, jt_oos, modes, lam, F(0), F(0))[:2]
            for p in contract_profs
        }
        reg_astar, vni_astar = r_by_p[a_tup]
        tr_fn = lambda prof: tuple(F(0) for _ in range(k))
    else:
        contract_profs = feas[u_val]
        contract_set = feas_sets[u_val]
        tau_op = F(dm.get("tau", 0))
        sig_op = F(dm.get("sigma", 0))
        r_by_p = {
            p: compute_regret_2d(p, contract_set, jt_oos, modes, lam, tau_op, sig_op)[:2]
            for p in contract_profs
        }
        reg_astar, vni_astar = r_by_p[a_tup]
        tr_fn = lambda prof: transfers_2d(modes, prof, tau_op, sig_op)

    eq_oos = [p for p in contract_profs if r_by_p[p][0] == 0]
    if eq_oos:
        a_pess = max(eq_oos, key=lambda p: (jsys_oos_u[p], tuple(-v for v in p)))
        a_opt = min(eq_oos, key=lambda p: (jsys_oos_u[p], p))
        if m_name.startswith("Focal_") and a_tup in eq_oos:
            # v1.4 X1b self-enforcing focal rule: announced a* is followed iff it is an OOS equilibrium.
            a_pess = a_tup
        a_worst_fb = a_pess
        min_eps = F(0)
    else:
        min_eps = min(r_by_p[p][0] for p in contract_profs)
        min_eps_set = [p for p in contract_profs if r_by_p[p][0] == min_eps]
        a_pess = max(min_eps_set, key=lambda p: (jsys_oos_u[p], tuple(-v for v in p)))
        a_opt = min(min_eps_set, key=lambda p: (jsys_oos_u[p], p))
        a_worst_fb = max(contract_profs, key=lambda p: (jsys_oos_u[p], tuple(-v for v in p)))

    # v1.4 X-m1: worst profile over the WHOLE deployed contract (independent of E_OOS emptiness).
    a_worst_contract = max(contract_profs, key=lambda p: (jsys_oos_u[p], tuple(-v for v in p)))
    return {
        "decentralized": True,
        "a_pess": a_pess,
        "a_worst_contract": a_worst_contract,
        "a_opt": a_opt,
        "a_worst_fb": a_worst_fb,
        "contract_profs_count": len(contract_profs),
        "n_eq_oos": len(eq_oos),
        "eq_oos_empty": len(eq_oos) == 0,
        "eq_oos_singleton": len(eq_oos) == 1,
        "eq_oos_multi": len(eq_oos) >= 2,
        "a_star_in_eq_oos": (a_tup in eq_oos),
        "exact_astar_unique_oos": (eq_oos == [a_tup]),
        "min_eps_oos": min_eps,
        "regret_astar_operating": reg_astar,
        "v_ni_astar_operating": vni_astar,
        "actual_transfers_pess": tr_fn(a_pess),
    }


def evaluate_project_on_truth(
    c: dict,
    decisions_by_lam: dict,
    b6b2_by_lam: dict,
    laws_pooled: list,
    ev_fee: F,
    efficacy_discount: F = F(1),
    alpha: F = F(9, 10),
    compute_oos_regret: bool = True,
    compute_oos_uniqueness: bool = True,
    shared_eval_sig_cache: dict = None,
    shared_b6b2_cache: dict = None,
    run_eacgr: bool = True,
    fast_lam0: bool = False,
    b6b2_saa_by_lam: dict = None,
) -> dict:
    """
    Evaluate all sealed real mechanisms on evaluator_only pooled truth laws [(P(X=0), pmf0), (P(X=1), pmf1)].
    ALL decentralized mechanisms are evaluated directly on their actual deployed OOS equilibrium set E_OOS.
    Closes V12-M2: `fast_lam0=True` computes and exports COMPLETE `ir_oos[(lam_str, m)]` matching `fast_lam0=False`.
    """
    modes = c["action_modes"]
    k = len(modes)
    deadlines = [F(v) for v in c["deadlines"]]
    proj_deadline = F(c["project_deadline"])
    late_rates = [F(v) for v in c["late_rates"]]
    q_proj = F(c["q_proj"])
    q_proj_mode = c.get("q_proj_mode", "leader_only")
    milestones = c["milestone_tasks"]
    fee = F(c["expansion_fee"])
    feas, feas_sets = feasible_profiles(c)
    ban_feas = {
        u: [a for a in feas[u] if all(int(modes[i][a[i]]["priority_boost"]) == 0 for i in range(k))]
        for u in (0, 1)
    }
    ban_sets = {u: set(ban_feas[u]) for u in (0, 1)}

    sig_cache = shared_eval_sig_cache if shared_eval_sig_cache is not None else {}
    pmf_uid_map = sig_cache.setdefault("__pmf_uid_map__", {})
    lam0_means_cache = sig_cache.setdefault("__lam0_means_cache__", {})
    pmf_uid_by_x = {}
    for x_idx, (_, pmf) in enumerate(laws_pooled):
        ptup = tuple(pmf)
        uid = pmf_uid_map.get(ptup)
        if uid is None:
            uid = len(pmf_uid_map)
            pmf_uid_map[ptup] = uid
        pmf_uid_by_x[x_idx] = uid

    dl_key = tuple(deadlines)
    lr_key = tuple(late_rates)
    ms_key = tuple(tuple(ts) for ts in milestones)
    prof_x_cache = {}

    def _eval_profile_on_pmf(a_tup: tuple, pmf: list) -> list:
        prio = None
        costs = [F(modes[i][a_tup[i]]["cost"]) for i in range(k)]
        rows = []
        for y, py in pmf:
            akey = (a_tup, y, efficacy_discount)
            cached = sig_cache.get(akey)
            if cached is None:
                if prio is None:
                    prio = effective_priority(c, a_tup)
                d = task_durations(c, y, a_tup, efficacy_discount)
                dkey = (prio, d)
                cached = sig_cache.get(dkey)
                if cached is None:
                    _, ft = dispatch_dynamic(c, d, prio)
                    cached = (tuple(max(ft[j] for j in ts) for ts in milestones), max(ft))
                    sig_cache[dkey] = cached
                sig_cache[akey] = cached
            ms_f, mk = cached
            proj_pen = q_proj * max(F(0), mk - proj_deadline)
            if q_proj_mode == "team_share":
                share = proj_pen / F(k)
                losses = tuple(costs[i] + late_rates[i] * max(F(0), ms_f[i] - deadlines[i]) + share for i in range(k))
                tot_phys = sum(losses)
                leader_phys = F(0)
            else:
                losses = tuple(costs[i] + late_rates[i] * max(F(0), ms_f[i] - deadlines[i]) for i in range(k))
                tot_phys = sum(losses) + proj_pen
                leader_phys = proj_pen
            rows.append({
                "p": py,
                "losses": losses,
                "leader_phys": leader_phys,
                "total_phys": tot_phys,
                "makespan": mk,
                "deadline_miss": F(1) if mk > proj_deadline else F(0),
            })
        return rows

    def _eval_profile_lam0_means(a_tup: tuple, x_idx: int, pmf: list) -> tuple:
        """Exact Fraction mean lateness/makespan/miss cached across fee, cost_mult, and B6a sweeps."""
        mkey = (a_tup, pmf_uid_by_x[x_idx], efficacy_discount, dl_key, proj_deadline, lr_key, q_proj, ms_key)
        res = lam0_means_cache.get(mkey)
        if res is None:
            prio = None
            late_acc = [F(0)] * k
            proj_acc = F(0)
            mk_acc = F(0)
            miss_acc = F(0)
            p_acc = F(0)
            zero = F(0)
            for y, py in pmf:
                akey = (a_tup, y, efficacy_discount)
                cached = sig_cache.get(akey)
                if cached is None:
                    if prio is None:
                        prio = effective_priority(c, a_tup)
                    d = task_durations(c, y, a_tup, efficacy_discount)
                    dkey = (prio, d)
                    cached = sig_cache.get(dkey)
                    if cached is None:
                        _, ft = dispatch_dynamic(c, d, prio)
                        cached = (tuple(max(ft[j] for j in ts) for ts in milestones), max(ft))
                        sig_cache[dkey] = cached
                    sig_cache[akey] = cached
                ms_f, mk = cached
                p_acc += py
                mk_acc += py * mk
                if mk > proj_deadline:
                    proj_acc += py * q_proj * (mk - proj_deadline)
                    miss_acc += py
                for i in range(k):
                    over = ms_f[i] - deadlines[i]
                    if over > zero:
                        late_acc[i] += py * late_rates[i] * over
            res = (tuple(late_acc), proj_acc, mk_acc, miss_acc, p_acc)
            lam0_means_cache[mkey] = res
        return res

    def _lam0_components(a_tup: tuple, x_idx: int, pmf: list) -> tuple:
        late_acc, proj_acc, mk_acc, miss_acc, p_acc = _eval_profile_lam0_means(a_tup, x_idx, pmf)
        costs_p = [F(modes[i][a_tup[i]]["cost"]) * p_acc for i in range(k)]
        if q_proj_mode == "team_share":
            share = proj_acc / F(k)
            jt_p = tuple(costs_p[i] + late_acc[i] + share for i in range(k))
            tot_p = sum(jt_p, F(0))
            lr_p = F(0)
        else:
            jt_p = tuple(costs_p[i] + late_acc[i] for i in range(k))
            tot_p = sum(jt_p, F(0)) + proj_acc
            lr_p = proj_acc
        return jt_p, lr_p, tot_p, mk_acc, miss_acc

    def eval_profile_x(a_tup: tuple, x_idx: int, pmf: list) -> list:
        ck = (a_tup, x_idx)
        res = prof_x_cache.get(ck)
        if res is None:
            res = _eval_profile_on_pmf(a_tup, pmf)
            prof_x_cache[ck] = res
        return res

    def _team_jt_from_rows(rows: list, lam: F) -> tuple:
        out_j = []
        for i in range(k):
            if lam == 0:
                out_j.append(sum((r["losses"][i] * r["p"] for r in rows), F(0)))
            else:
                st = dist_stats([(r["losses"][i], r["p"]) for r in rows], alpha=alpha)
                out_j.append(st["mean"] + lam * st["cvar"])
        return tuple(out_j)

    def _jsys_from_rows(u_val: int, rows: list, lam: F) -> F:
        factor = F(1) + lam
        if lam == 0:
            return fee * F(u_val) + sum((r["total_phys"] * r["p"] for r in rows), F(0))
        st = dist_stats([(r["total_phys"], r["p"]) for r in rows], alpha=alpha)
        return factor * fee * F(u_val) + st["mean"] + lam * st["cvar"]

    def _leader_rho_from_rows(rows: list, lam: F) -> F:
        if lam == 0:
            return sum((r["leader_phys"] * r["p"] for r in rows), F(0))
        st = dist_stats([(r["leader_phys"], r["p"]) for r in rows], alpha=alpha)
        return st["mean"] + lam * st["cvar"]

    metrics = {}
    voi = {}
    ir_oos = {}
    oos_regret = {}
    deployed_actions = {}

    b6b2_variants = []
    if b6b2_by_lam:
        b6b2_variants.append(("B6b2_Reactive_2Stage", b6b2_by_lam))
    if b6b2_saa_by_lam:
        b6b2_variants.append(("B6b2_Reactive_SAA_S1", b6b2_saa_by_lam))

    for lam_str, dec_by_state in decisions_by_lam.items():
        lam = F(lam_str)
        factor = F(1) + lam
        for _, dm_dict in dec_by_state.items():
            assert_rebate_permission_compliance(dm_dict)
        mech_names = list(dec_by_state["masked"].keys())
        use_fast_mean = (lam == 0) and fast_lam0
        has_any_decentralized = any(m in DECENTRALIZED_MECHANISMS for m in mech_names)

        # Precompute exact OOS team risks & J_sys across feas[1] ONCE per (x_idx, lam) and masked!
        jt_full_x = {}
        jsys_full_x = {}
        lrho_full_x = {}
        jt_full_masked = {}
        jsys_cond_masked = {}

        if has_any_decentralized:
            for x_idx, (_, pmf) in enumerate(laws_pooled):
                jt_x = {}
                lr_x = {}
                j_u0 = {}
                j_u1 = {}
                if use_fast_mean:
                    for p in feas[1]:
                        jt_p, lr_p, tot_p, _, _ = _lam0_components(p, x_idx, pmf)
                        jt_x[p] = jt_p
                        lr_x[p] = lr_p
                        j_u1[p] = fee + tot_p
                        if p in feas_sets[0]:
                            j_u0[p] = tot_p
                else:
                    for p in feas[1]:
                        r_p = eval_profile_x(p, x_idx, pmf)
                        jt_x[p] = _team_jt_from_rows(r_p, lam)
                        lr_x[p] = _leader_rho_from_rows(r_p, lam)
                        j1 = _jsys_from_rows(1, r_p, lam)
                        j_u1[p] = j1
                        if p in feas_sets[0]:
                            j_u0[p] = j1 - factor * fee
                jt_full_x[x_idx] = jt_x
                lrho_full_x[x_idx] = lr_x
                jsys_full_x[(x_idx, 0)] = j_u0
                jsys_full_x[(x_idx, 1)] = j_u1

            if lam == 0:
                for p in feas[1]:
                    jt_full_masked[p] = tuple(
                        sum((px * jt_full_x[x_idx][p][i] for x_idx, (px, _) in enumerate(laws_pooled)), F(0))
                        for i in range(k)
                    )
            else:
                for p in feas[1]:
                    out_j = []
                    for i in range(k):
                        vp_mix = [
                            (r["losses"][i], px * r["p"])
                            for x_idx, (px, _) in enumerate(laws_pooled)
                            for r in prof_x_cache[(p, x_idx)]
                        ]
                        st = dist_stats(vp_mix, alpha=alpha)
                        out_j.append(st["mean"] + lam * st["cvar"])
                    jt_full_masked[p] = tuple(out_j)
            for u_v in (0, 1):
                jsys_cond_masked[u_v] = {
                    p: sum((px * jsys_full_x[(x_idx, u_v)][p] for x_idx, (px, _) in enumerate(laws_pooled)), F(0))
                    for p in feas[u_v]
                }

        # Resolve exact deployed OOS equilibria for every (state, mechanism) ONCE
        resolved_evid = {}   # (m, x_idx) -> res dict
        resolved_masked = {} # m -> res dict
        for m in mech_names:
            dm_m = dec_by_state["masked"][m]
            if dm_m["status"] == "OK":
                if m in DECENTRALIZED_MECHANISMS:
                    resolved_masked[m] = _resolve_deployed_oos_equilibria(
                        m, dm_m, feas, feas_sets, ban_feas, ban_sets,
                        jt_full_masked, jsys_cond_masked[int(dm_m["u"])], modes, lam,
                    )
                else:
                    a_m = tuple(dm_m["action"])
                    resolved_masked[m] = {
                        "decentralized": False, "a_pess": a_m, "a_opt": a_m, "a_worst_fb": a_m, "a_worst_contract": a_m,
                        "contract_profs_count": 1,
                        "n_eq_oos": 1, "eq_oos_empty": False, "eq_oos_singleton": True, "eq_oos_multi": False,
                        "a_star_in_eq_oos": True, "exact_astar_unique_oos": True,
                        "min_eps_oos": F(0), "regret_astar_operating": F(0), "v_ni_astar_operating": F(0),
                        "actual_transfers_pess": tuple(F(0) for _ in range(k)),
                    }
                deployed_actions[(lam_str, "masked", m, "masked")] = {
                    "u": int(dm_m["u"]),
                    "a_pess": resolved_masked[m]["a_pess"],
                    "a_opt": resolved_masked[m]["a_opt"],
                    "a_worst_fb": resolved_masked[m]["a_worst_fb"],
                    "a_astar_train": tuple(dm_m["action"]),
                    "eq_oos_empty": resolved_masked[m]["eq_oos_empty"],
                }

            for x_idx, _ in enumerate(laws_pooled):
                dm_x = dec_by_state[str(x_idx)][m]
                if dm_x["status"] == "OK":
                    if m in DECENTRALIZED_MECHANISMS:
                        resolved_evid[(m, x_idx)] = _resolve_deployed_oos_equilibria(
                            m, dm_x, feas, feas_sets, ban_feas, ban_sets,
                            jt_full_x[x_idx], jsys_full_x[(x_idx, int(dm_x["u"]))], modes, lam,
                        )
                    else:
                        a_x = tuple(dm_x["action"])
                        resolved_evid[(m, x_idx)] = {
                            "decentralized": False, "a_pess": a_x, "a_opt": a_x, "a_worst_fb": a_x, "a_worst_contract": a_x,
                            "contract_profs_count": 1,
                            "n_eq_oos": 1, "eq_oos_empty": False, "eq_oos_singleton": True, "eq_oos_multi": False,
                            "a_star_in_eq_oos": True, "exact_astar_unique_oos": True,
                            "min_eps_oos": F(0), "regret_astar_operating": F(0), "v_ni_astar_operating": F(0),
                            "actual_transfers_pess": tuple(F(0) for _ in range(k)),
                        }
                    deployed_actions[(lam_str, "evidence", m, str(x_idx))] = {
                        "u": int(dm_x["u"]),
                        "a_pess": resolved_evid[(m, x_idx)]["a_pess"],
                        "a_opt": resolved_evid[(m, x_idx)]["a_opt"],
                        "a_worst_fb": resolved_evid[(m, x_idx)]["a_worst_fb"],
                        "a_astar_train": tuple(dm_x["action"]),
                        "eq_oos_empty": resolved_evid[(m, x_idx)]["eq_oos_empty"],
                    }

        # Reference profile for OOS IR — ALWAYS computed (both fast_lam0=True and False; closes V12-M2!)
        ref_jt_oos_by_x = {}
        ref_jsys_oos_by_x = {}
        ref_lrho_oos_by_x = {}
        for x_idx, (_, pmf) in enumerate(laws_pooled):
            d_ref = dec_by_state[str(x_idx)].get("Untolled_GNE_u0_Opt")
            if d_ref is not None and d_ref["status"] == "OK" and ("Untolled_GNE_u0_Opt", x_idx) in resolved_evid:
                a_ref = resolved_evid[("Untolled_GNE_u0_Opt", x_idx)]["a_pess"]
            else:
                d_ref = dec_by_state[str(x_idx)].get("B0_Det_MSRCPSP")
                a_ref = tuple(d_ref["action"]) if (d_ref and d_ref["status"] == "OK") else tuple(0 for _ in range(k))
            if has_any_decentralized:
                ref_jt_oos_by_x[x_idx] = jt_full_x[x_idx][a_ref]
                ref_jsys_oos_by_x[x_idx] = jsys_full_x[(x_idx, 0)][a_ref]
                ref_lrho_oos_by_x[x_idx] = lrho_full_x[x_idx][a_ref]
            elif use_fast_mean:
                jt_r, lr_r, tot_r, _, _ = _lam0_components(a_ref, x_idx, pmf)
                ref_jt_oos_by_x[x_idx] = jt_r
                ref_jsys_oos_by_x[x_idx] = tot_r
                ref_lrho_oos_by_x[x_idx] = lr_r
            else:
                r_ref = eval_profile_x(a_ref, x_idx, pmf)
                ref_jt_oos_by_x[x_idx] = _team_jt_from_rows(r_ref, lam)
                ref_jsys_oos_by_x[x_idx] = _jsys_from_rows(0, r_ref, lam)
                ref_lrho_oos_by_x[x_idx] = _leader_rho_from_rows(r_ref, lam)

        # Evaluate EVERY mechanism in both masked and evidence modes
        for info_mode in ("masked", "evidence"):
            for m in mech_names:
                ok = True
                mix_tot_pairs = []
                mix_tot_pairs_astar = []
                mix_mk_pairs = []
                cond_jsys_pess = F(0)
                cond_jsys_opt = F(0)
                cond_jsys_astar = F(0)
                cond_jsys_worst_fb = F(0)
                nonempty_jsys_wsum = F(0)
                nonempty_prob_sum = F(0)
                exp_u = F(0)
                miss_rate = F(0)
                exp_mk_fast = 0.0
                worst_harm_raw_ev = F(0)
                worst_harm_reb_ev = F(0)
                worst_leader_harm_reb_ev = F(0)
                ir_oos_team_bb_cnt = 0
                ir_oos_sys_surp_cnt = 0
                ir_oos_rebate_zero_cnt = 0
                ir_oos_leader_ok_cnt = 0
                ir_oos_joint_pareto_ok_cnt = 0
                any_eq_shift_ev = False
                full_cap_cnt = 0
                uniq_cnt = 0
                empty_cnt = 0
                in_sample_ir_reasons = []

                if info_mode == "masked":
                    dm_m = dec_by_state["masked"][m]
                    if dm_m["status"] != "OK":
                        continue
                    res_m = resolved_masked[m]
                    empty_cnt = 1 if res_m["eq_oos_empty"] else 0
                    total_branches = 1
                else:
                    total_branches = len(laws_pooled)

                for x_idx, (px, pmf) in enumerate(laws_pooled):
                    ik = "masked" if info_mode == "masked" else str(x_idx)
                    dm = dec_by_state[ik][m]
                    if dm["status"] != "OK":
                        ok = False
                        break
                    a_astar = tuple(dm["action"])
                    u_val = int(dm["u"])
                    if dm.get("is_unique"):
                        uniq_cnt += 1
                    if dm.get("hits_full_cap"):
                        full_cap_cnt += 1

                    res_d = resolved_masked[m] if info_mode == "masked" else resolved_evid[(m, x_idx)]
                    a_pess = res_d["a_pess"]
                    a_opt = res_d["a_opt"]
                    a_wfb = res_d["a_worst_fb"]
                    if info_mode == "evidence" and res_d["eq_oos_empty"]:
                        empty_cnt += 1

                    # Exact J_sys for pess, opt, worst_fb, astar_train on branch x_idx
                    if use_fast_mean:
                        if has_any_decentralized:
                            jx_pess = jsys_full_x[(x_idx, u_val)][a_pess]
                            jx_opt = jsys_full_x[(x_idx, u_val)][a_opt]
                            jx_wfb = jsys_full_x[(x_idx, u_val)][a_wfb]
                            jx_astar = jsys_full_x[(x_idx, u_val)][a_astar]
                            jt_x = jt_full_x[x_idx][a_pess]
                            lrho_x = lrho_full_x[x_idx][a_pess]
                            _, _, mk_acc, miss_acc, _ = _eval_profile_lam0_means(a_pess, x_idx, pmf)
                        else:
                            jt_x, lrho_x, tot_p, mk_acc, miss_acc = _lam0_components(a_pess, x_idx, pmf)
                            jx_pess = fee * F(u_val) + tot_p
                            jx_opt = jx_pess
                            jx_wfb = jx_pess
                            jx_astar = jx_pess
                        exp_mk_fast += float(px) * float(mk_acc)
                        miss_rate += px * miss_acc
                    else:
                        if has_any_decentralized:
                            jx_pess = jsys_full_x[(x_idx, u_val)][a_pess]
                            jx_opt = jsys_full_x[(x_idx, u_val)][a_opt]
                            jx_wfb = jsys_full_x[(x_idx, u_val)][a_wfb]
                            jx_astar = jsys_full_x[(x_idx, u_val)][a_astar]
                            rows_pess = eval_profile_x(a_pess, x_idx, pmf)
                            rows_astar = rows_pess if a_astar == a_pess else eval_profile_x(a_astar, x_idx, pmf)
                            jt_x = jt_full_x[x_idx][a_pess]
                            lrho_x = lrho_full_x[x_idx][a_pess]
                        else:
                            rows_pess = eval_profile_x(a_pess, x_idx, pmf)
                            rows_astar = rows_pess
                            jx_pess = _jsys_from_rows(u_val, rows_pess, lam)
                            jx_opt = jx_pess
                            jx_wfb = jx_pess
                            jx_astar = jx_pess
                            jt_x = _team_jt_from_rows(rows_pess, lam)
                            lrho_x = _leader_rho_from_rows(rows_pess, lam)
                        miss_rate += px * sum((r["deadline_miss"] * r["p"] for r in rows_pess), F(0))
                        for r in rows_pess:
                            mix_tot_pairs.append((r["total_phys"] + fee * F(u_val), px * r["p"]))
                            mix_mk_pairs.append((r["makespan"], px * r["p"]))
                        for r in rows_astar:
                            mix_tot_pairs_astar.append((r["total_phys"] + fee * F(u_val), px * r["p"]))

                    cond_jsys_pess += px * jx_pess
                    cond_jsys_opt += px * jx_opt
                    cond_jsys_astar += px * jx_astar
                    cond_jsys_worst_fb += px * jx_wfb
                    if not res_d["eq_oos_empty"]:
                        nonempty_jsys_wsum += px * jx_pess
                        nonempty_prob_sum += px
                    exp_u += px * F(u_val)

                    # OOS IR & Backfire accounting — ALWAYS executed for BOTH fast_lam0=True and False (V12-S2, V12-M2!)
                    if info_mode == "evidence":
                        if a_pess != a_astar:
                            any_eq_shift_ev = True
                        trs = res_d["actual_transfers_pess"]
                        lump = tuple(F(v) for v in dm.get("lump_sum_offsets", [0] * k))
                        ref_jt_x = ref_jt_oos_by_x[x_idx]
                        net_raw = [jt_x[i] + factor * trs[i] for i in range(k)]
                        net_reb = [jt_x[i] + factor * (trs[i] + lump[i]) for i in range(k)]
                        h_raw = [max(F(0), net_raw[i] - ref_jt_x[i]) for i in range(k)]
                        g_raw = [max(F(0), ref_jt_x[i] - net_raw[i]) for i in range(k)]
                        h_reb = [max(F(0), net_reb[i] - ref_jt_x[i]) for i in range(k)]
                        worst_harm_raw_ev = max(worst_harm_raw_ev, max(h_raw))
                        worst_harm_reb_ev = max(worst_harm_reb_ev, max(h_reb))

                        # Closed-system Leader post-rebate risk:
                        #   Under Strict BB: sum(trs)==0, sum(lump)<=0 -> -sum(lump) >= 0 (Leader pays subsidy)
                        #   Under Weak BB:   sum(trs)==0, s_L = -sum(lump) -> Leader receives team cost-sharing!
                        leader_net_reb = lrho_x + factor * (fee * F(u_val) - sum(trs, F(0)) - sum(lump, F(0)))
                        l_harm = max(F(0), leader_net_reb - ref_lrho_oos_by_x[x_idx])
                        worst_leader_harm_reb_ev = max(worst_leader_harm_reb_ev, l_harm)
                        team_ok = (max(h_reb) <= F(1, 100))
                        leader_ok = (l_harm <= F(1, 100))
                        if leader_ok:
                            ir_oos_leader_ok_cnt += 1
                        if team_ok:
                            ir_oos_rebate_zero_cnt += 1
                        if team_ok and leader_ok:
                            ir_oos_joint_pareto_ok_cnt += 1
                        if sum(g_raw, F(0)) >= sum(h_raw, F(0)):
                            ir_oos_team_bb_cnt += 1
                        if sum(g_raw, F(0)) >= sum(h_raw, F(0)) or jx_pess <= ref_jsys_oos_by_x[x_idx]:
                            ir_oos_sys_surp_cnt += 1
                        ir_ins = dm.get("ir_in_sample", {})
                        if ir_ins:
                            in_sample_ir_reasons.append(ir_ins.get("reason", ""))

                if not ok:
                    continue

                nonempty_cnt = total_branches - empty_cnt
                nonempty_mean = (
                    float(nonempty_jsys_wsum / nonempty_prob_sum)
                    if nonempty_prob_sum > 0 else None
                )
                if use_fast_mean:
                    metrics[(lam_str, info_mode, m)] = {
                        "expected_loss": float(cond_jsys_pess),
                        "cvar90_loss": None,
                        "J_sys_cond": float(cond_jsys_pess),
                        "J_sys_cond_opt": float(cond_jsys_opt),
                        "J_sys_cond_astar_train": float(cond_jsys_astar),
                        "J_sys_cond_worst_empty_fb": float(cond_jsys_worst_fb),
                        "J_sys_cond_nonempty_only": nonempty_mean,
                        "nonempty_jsys_weighted_sum": float(nonempty_jsys_wsum),
                        "nonempty_prob_sum": float(nonempty_prob_sum),
                        "empty_eoos_branches": int(empty_cnt),
                        "nonempty_eoos_branches": int(nonempty_cnt),
                        "total_eoos_branches": int(total_branches),
                        "deploy_gap_pess_minus_astar": float(cond_jsys_pess - cond_jsys_astar),
                        "J_sys_mix": float(cond_jsys_pess),
                        "J_sys_mix_astar_train": float(cond_jsys_astar),
                        "expected_makespan": exp_mk_fast,
                        "proj_deadline_miss_rate": float(miss_rate),
                        "expansion_prob": float(exp_u),
                        "unique_states_of2": uniq_cnt,
                        "full_cap_states_of2": full_cap_cnt,
                    }
                else:
                    mix_st = dist_stats(mix_tot_pairs, alpha=alpha)
                    mix_st_astar = dist_stats(mix_tot_pairs_astar, alpha=alpha)
                    mk_st = dist_stats(mix_mk_pairs, alpha=alpha)
                    metrics[(lam_str, info_mode, m)] = {
                        "expected_loss": float(mix_st["mean"]),
                        "cvar90_loss": float(mix_st["cvar"]),
                        "J_sys_cond": float(cond_jsys_pess),
                        "J_sys_cond_opt": float(cond_jsys_opt),
                        "J_sys_cond_astar_train": float(cond_jsys_astar),
                        "J_sys_cond_worst_empty_fb": float(cond_jsys_worst_fb),
                        "J_sys_cond_nonempty_only": nonempty_mean,
                        "nonempty_jsys_weighted_sum": float(nonempty_jsys_wsum),
                        "nonempty_prob_sum": float(nonempty_prob_sum),
                        "empty_eoos_branches": int(empty_cnt),
                        "nonempty_eoos_branches": int(nonempty_cnt),
                        "total_eoos_branches": int(total_branches),
                        "deploy_gap_pess_minus_astar": float(cond_jsys_pess - cond_jsys_astar),
                        "J_sys_mix": float(mix_st["mean"] + lam * mix_st["cvar"]),
                        "J_sys_mix_astar_train": float(mix_st_astar["mean"] + lam * mix_st_astar["cvar"]),
                        "expected_makespan": float(mk_st["mean"]),
                        "proj_deadline_miss_rate": float(miss_rate),
                        "expansion_prob": float(exp_u),
                        "unique_states_of2": uniq_cnt,
                        "full_cap_states_of2": full_cap_cnt,
                    }

                if info_mode == "evidence":
                    proj_bf = bool(worst_harm_reb_ev > worst_harm_raw_ev + F(1, 1000000))
                    ir_oos[(lam_str, m)] = {
                        "worst_team_harm_raw": float(worst_harm_raw_ev),
                        "worst_team_harm_after_rebate": float(worst_harm_reb_ev),
                        "team_backfire_reb_minus_raw": float(worst_harm_reb_ev - worst_harm_raw_ev),
                        "project_backfired": proj_bf,
                        "project_backfired_with_eq_shift": bool(proj_bf and any_eq_shift_ev),
                        "any_eq_shift_evid": bool(any_eq_shift_ev),
                        "worst_leader_harm_after_rebate": float(worst_leader_harm_reb_ev),
                        "oos_ir_team_bb_of2": ir_oos_team_bb_cnt,
                        "oos_ir_any_surplus_of2": ir_oos_sys_surp_cnt,
                        "oos_rebate_nearzero_of2": ir_oos_rebate_zero_cnt,
                        "oos_leader_ir_nearzero_of2": ir_oos_leader_ok_cnt,
                        "oos_joint_pareto_ir_nearzero_of2": ir_oos_joint_pareto_ok_cnt,
                        "in_sample_ir_reasons": in_sample_ir_reasons,
                    }

        # Evaluate BOTH fair B6b-2 variants (Centralized 2-stage -> Actual_EOOS == mandated)
        for b2_name, b2_map in b6b2_variants:
            if lam_str in b2_map and b2_map[lam_str].get("status") == "OK":
                pol = b2_map[lam_str]
                for info_mode in ("masked", "evidence"):
                    mix_tot_pairs = []
                    mix_mk_pairs = []
                    cond_jsys = F(0)
                    exp_u = F(0)
                    miss_rate = F(0)
                    stab_mean = F(0)
                    for x_idx, (px, pmf) in enumerate(laws_pooled):
                        if info_mode == "masked":
                            pol_use = dict(pol)
                            pol_use["stage2_by_x"] = {str(x_idx): {"u2": pol["u0"], "a2": pol["a0"]}}
                        else:
                            pol_use = pol
                        r_rows = evaluate_b6b2_on_truth_pmf(
                            c, pol_use, str(x_idx), pmf, lam, fee,
                            efficacy_discount=efficacy_discount,
                            dispatch_2stage_cache=shared_b6b2_cache,
                        )
                        st_x = dist_stats([(r["total_phys"], r["p"]) for r in r_rows], alpha=alpha)
                        u_x = r_rows[0]["u"]
                        jsys_x = factor * fee * F(u_x) + st_x["mean"] + lam * st_x["cvar"]
                        cond_jsys += px * jsys_x
                        exp_u += px * F(u_x)
                        miss_rate += px * sum((r["deadline_miss"] * r["p"] for r in r_rows), F(0))
                        stab_mean += px * sum((r["stab_cost"] * r["p"] for r in r_rows), F(0))
                        for r in r_rows:
                            mix_tot_pairs.append((r["total"], px * r["p"]))
                            mix_mk_pairs.append((r["makespan"], px * r["p"]))
                    mix_st = dist_stats(mix_tot_pairs, alpha=alpha)
                    mk_st = dist_stats(mix_mk_pairs, alpha=alpha)
                    n_br = 1 if info_mode == "masked" else len(laws_pooled)
                    metrics[(lam_str, info_mode, b2_name)] = {
                        "expected_loss": float(mix_st["mean"]),
                        "cvar90_loss": float(mix_st["cvar"]),
                        "J_sys_cond": float(cond_jsys),
                        "J_sys_cond_opt": float(cond_jsys),
                        "J_sys_cond_astar_train": float(cond_jsys),
                        "J_sys_cond_worst_empty_fb": float(cond_jsys),
                        "J_sys_cond_nonempty_only": float(cond_jsys),
                        "nonempty_jsys_weighted_sum": float(cond_jsys),
                        "nonempty_prob_sum": 1.0,
                        "empty_eoos_branches": 0,
                        "nonempty_eoos_branches": n_br,
                        "total_eoos_branches": n_br,
                        "deploy_gap_pess_minus_astar": 0.0,
                        "J_sys_mix": float(mix_st["mean"] + lam * mix_st["cvar"]),
                        "J_sys_mix_astar_train": float(mix_st["mean"] + lam * mix_st["cvar"]),
                        "expected_makespan": float(mk_st["mean"]),
                        "proj_deadline_miss_rate": float(miss_rate),
                        "expansion_prob": float(exp_u),
                        "mean_stability_cost": float(stab_mean),
                    }

        # VOI strictly on J_sys (PRIMARY on Actual_EOOS_Pess + diagnostic on a*_train!)
        all_eval_mechs = list(mech_names) + [
            bn for bn, _ in b6b2_variants if (lam_str, "evidence", bn) in metrics
        ]
        ev_1x = float(ev_fee)
        ev_scaled = float(factor * ev_fee)
        for m in all_eval_mechs:
            if (lam_str, "masked", m) in metrics and (lam_str, "evidence", m) in metrics:
                rm = metrics[(lam_str, "masked", m)]
                re = metrics[(lam_str, "evidence", m)]
                g_cond = rm["J_sys_cond"] - re["J_sys_cond"]
                g_mix = rm["J_sys_mix"] - re["J_sys_mix"]
                g_cond_astar = rm["J_sys_cond_astar_train"] - re["J_sys_cond_astar_train"]
                g_mix_astar = rm["J_sys_mix_astar_train"] - re["J_sys_mix_astar_train"]
                voi[(lam_str, m)] = {
                    "gross_voi_cond_jsys": round(g_cond, 6),
                    "net_voi_cond_1x": round(g_cond - ev_1x, 6),
                    "net_voi_cond_1pluslam": round(g_cond - ev_scaled, 6),
                    "gross_voi_mix_jsys": round(g_mix, 6),
                    "net_voi_mix_1x": round(g_mix - ev_1x, 6),
                    "net_voi_mix_1pluslam": round(g_mix - ev_scaled, 6),
                    "breakeven_ev_fee_1x": round(g_cond, 6),
                    "gross_voi_cond_astar_jsys": round(g_cond_astar, 6),
                    "net_voi_cond_astar_1x": round(g_cond_astar - ev_1x, 6),
                    "net_voi_cond_astar_1pluslam": round(g_cond_astar - ev_scaled, 6),
                    "gross_voi_mix_astar_jsys": round(g_mix_astar, 6),
                    "net_voi_mix_astar_1x": round(g_mix_astar - ev_1x, 6),
                }

        # Full OOS Regret & 5+ Metric OOS Uniqueness Diagnostics (includes NamedQuota_Only & NamedQuota_Plus_AdminBan!)
        if compute_oos_regret and has_any_decentralized:
            for x_idx, _ in enumerate(laws_pooled):
                # v1.4 X1b: export OOS self-enforcement diagnostics for EVERY decentralized mechanism
                # (v1.3 exported only 2D_* and NamedQuota_*), in a deterministic order.
                for m_reg in sorted(m for m in mech_names if m in DECENTRALIZED_MECHANISMS):
                    dm = dec_by_state[str(x_idx)].get(m_reg)
                    if dm is None or dm["status"] != "OK" or (m_reg, x_idx) not in resolved_evid:
                        continue
                    res_d = resolved_evid[(m_reg, x_idx)]
                    a_tup = tuple(dm["action"])
                    u_val = int(dm["u"])
                    ja_oos = jsys_full_x[(x_idx, u_val)][a_tup]
                    jp_oos = jsys_full_x[(x_idx, u_val)][res_d["a_pess"]]
                    jo_oos = jsys_full_x[(x_idx, u_val)][res_d["a_opt"]]
                    jw_oos = jsys_full_x[(x_idx, u_val)][res_d["a_worst_fb"]]
                    jwc_oos = jsys_full_x[(x_idx, u_val)][res_d["a_worst_contract"]]
                    pess_exc_nonempty = float(jp_oos - ja_oos) if not res_d["eq_oos_empty"] else None
                    pess_exc_full_mineps = float(jp_oos - ja_oos)
                    pess_exc_full_worst = float(jw_oos - ja_oos)

                    rmax_vert = None
                    if not m_reg.startswith("NamedQuota"):
                        v_lb = dm.get("vertex_lb")
                        if v_lb is not None:
                            rmax_vert, _, _, _ = compute_regret_2d(
                                a_tup, feas_sets[u_val], jt_full_x[x_idx], modes, lam, F(v_lb[0]), F(v_lb[1])
                            )

                    oos_regret[(lam_str, m_reg, x_idx)] = {
                        "u": u_val,
                        "a_star": list(a_tup),
                        "a_pess": list(res_d["a_pess"]),
                        "a_worst_fb": list(res_d["a_worst_fb"]),
                        "q_caps": list(dm["named_quota_caps"]) if "named_quota_caps" in dm else None,
                        "contract_profs_count": res_d["contract_profs_count"],
                        "tau_vec": [round(float(F(v)), 4) for v in dm["tau_vec"]] if "tau_vec" in dm else None,
                        "sigma_vec": [round(float(F(v)), 4) for v in dm["sigma_vec"]] if "sigma_vec" in dm else None,
                        "regret_operating": float(res_d["regret_astar_operating"]),
                        "v_ni_operating": float(res_d["v_ni_astar_operating"]),
                        "regret_vertex_lb": float(rmax_vert) if rmax_vert is not None else None,
                        "n_eq_oos": res_d["n_eq_oos"],
                        "eq_oos_empty": res_d["eq_oos_empty"],
                        "eq_oos_singleton": res_d["eq_oos_singleton"],
                        "eq_oos_multi": res_d["eq_oos_multi"],
                        "a_star_in_eq_oos": res_d["a_star_in_eq_oos"],
                        "exact_astar_unique_oos": res_d["exact_astar_unique_oos"],
                        "oos_pess_excess": pess_exc_nonempty,
                        "oos_pess_excess_full_mineps_fb": pess_exc_full_mineps,
                        "oos_pess_excess_full_worst_fb": pess_exc_full_worst,
                        "actual_eoos_pess_jsys": float(jp_oos),
                        "actual_eoos_opt_jsys": float(jo_oos),
                        "actual_eoos_worst_fb_jsys": float(jw_oos),
                        "actual_worst_contract_jsys": float(jwc_oos),
                        "named_beta_caps": list(dm["named_beta_caps"]) if "named_beta_caps" in dm else None,
                        "astar_train_jsys": float(ja_oos),
                        "min_eps_oos": float(res_d["min_eps_oos"]),
                        "symlp_truncated": bool(dm.get("symlp_truncated", False)),
                    }

    # Live EACGR v1.2.1 4-Valued Governance Audit on all REAL mechanisms (primary on Actual_EOOS_Pess!)
    eacgr_live = {}
    if run_eacgr and "0" in decisions_by_lam:
        charters = canonical_governance_charters(team_count=k)
        real_eval_mechs = list(decisions_by_lam["0"]["masked"].keys())
        for bn, _ in b6b2_variants:
            if ("0", "evidence", bn) in metrics and bn not in real_eval_mechs:
                real_eval_mechs.append(bn)

        for cid, charter in charters.items():
            filt = filter_mechanisms_4valued(charter, mechanisms=real_eval_mechs, team_count=k)
            adm_losses = [
                (metrics[("0", "evidence", m)]["J_sys_cond"], m)
                for m in filt["Admissible"] if ("0", "evidence", m) in metrics
            ]
            proh_losses = [
                (metrics[("0", "evidence", m)]["J_sys_cond"], m)
                for m in filt["Prohibited"] if ("0", "evidence", m) in metrics
            ]
            adm_losses_astar = [
                (metrics[("0", "evidence", m)]["J_sys_cond_astar_train"], m)
                for m in filt["Admissible"] if ("0", "evidence", m) in metrics
            ]
            proh_losses_astar = [
                (metrics[("0", "evidence", m)]["J_sys_cond_astar_train"], m)
                for m in filt["Prohibited"] if ("0", "evidence", m) in metrics
            ]
            best_adm = min(adm_losses) if adm_losses else None
            best_proh = min(proh_losses) if proh_losses else None
            best_adm_a = min(adm_losses_astar) if adm_losses_astar else None
            best_proh_a = min(proh_losses_astar) if proh_losses_astar else None
            gov_gap = (best_adm[0] - best_proh[0]) if (best_adm is not None and best_proh is not None) else None
            gov_gap_a = (best_adm_a[0] - best_proh_a[0]) if (best_adm_a is not None and best_proh_a is not None) else None
            eacgr_live[cid] = {
                "counts": filt["counts"],
                "admissible_mechs": filt["Admissible"],
                "prohibited_mechs": filt["Prohibited"],
                "best_admissible_mech": best_adm[1] if best_adm else None,
                "best_admissible_J_sys": round(best_adm[0], 5) if best_adm else None,
                "best_prohibited_mech": best_proh[1] if best_proh else None,
                "best_prohibited_J_sys": round(best_proh[0], 5) if best_proh else None,
                "governance_violation_temptation_gap": round(gov_gap, 5) if gov_gap is not None else None,
                "governance_violation_temptation_gap_astar": round(gov_gap_a, 5) if gov_gap_a is not None else None,
            }

    return {
        "metrics": metrics,
        "voi": voi,
        "ir_oos": ir_oos,
        "oos_regret": oos_regret,
        "deployed_actions": deployed_actions,
        "eacgr_live": eacgr_live,
    }


def evaluate_track_a_realized_sprint(
    c: dict,
    decisions_by_lam: dict,
    b6b2_by_lam: dict,
    b6b2_saa_by_lam: dict,
    y_realized: tuple,
    observed_x: int,
    fee: F,
    efficacy_discount: F = F(1),
    shared_b6b2_cache: dict = None,
    deployed_actions: dict = None,
) -> dict:
    """
    Directly evaluate EVERY real mechanism AND BOTH B6b-2 2-stage variants on the realized
    Jira sprint duration overrun vector `y_realized` at `observed_x`.
    """
    modes = c["action_modes"]
    k = len(modes)
    deadlines = [F(v) for v in c["deadlines"]]
    proj_deadline = F(c["project_deadline"])
    late_rates = [F(v) for v in c["late_rates"]]
    q_proj = F(c["q_proj"])
    milestones = c["milestone_tasks"]
    x_key = str(int(observed_x))
    out = {}
    eval_1stage_cache = {}

    def _eval_1stage(u_val: int, a_tup: tuple, lam: F) -> dict:
        ck = (u_val, a_tup, lam)
        if ck in eval_1stage_cache:
            return eval_1stage_cache[ck]
        prio = effective_priority(c, a_tup)
        d = task_durations(c, y_realized, a_tup, efficacy_discount)
        _, ft = dispatch_dynamic(c, d, prio)
        ms_f = [max(ft[j] for j in ts) for ts in milestones]
        mk = max(ft)
        l_phys = q_proj * max(F(0), mk - proj_deadline) + sum(
            (F(modes[i][a_tup[i]]["cost"]) + late_rates[i] * max(F(0), ms_f[i] - deadlines[i]) for i in range(k)),
            F(0),
        )
        j_real = (F(1) + lam) * (fee * F(u_val) + l_phys)
        rec = {
            "J_sys_realized": float(j_real),
            "makespan": float(mk),
            "deadline_miss": 1.0 if mk > proj_deadline else 0.0,
            "u": int(u_val),
        }
        eval_1stage_cache[ck] = rec
        return rec

    for lam_str, dec_by_state in decisions_by_lam.items():
        lam = F(lam_str)
        for info_mode in ("masked", "evidence"):
            ik = "masked" if info_mode == "masked" else x_key
            for m, dm in dec_by_state[ik].items():
                if dm["status"] != "OK":
                    continue
                u_val = int(dm["u"])
                a_astar = tuple(dm["action"])
                dep = (
                    deployed_actions.get((lam_str, info_mode, m, ik))
                    if deployed_actions is not None else None
                )
                a_pess = dep["a_pess"] if dep is not None else a_astar
                a_opt = dep["a_opt"] if dep is not None else a_astar
                a_wfb = dep["a_worst_fb"] if dep is not None else a_astar
                eq_empty = bool(dep["eq_oos_empty"]) if dep is not None else False

                r_pess = _eval_1stage(u_val, a_pess, lam)
                r_opt = _eval_1stage(u_val, a_opt, lam)
                r_wfb = _eval_1stage(u_val, a_wfb, lam)
                r_astar = _eval_1stage(u_val, a_astar, lam)
                out[(lam_str, info_mode, m)] = {
                    "J_sys_realized": r_pess["J_sys_realized"],
                    "J_sys_realized_opt": r_opt["J_sys_realized"],
                    "J_sys_realized_worst_empty_fb": r_wfb["J_sys_realized"],
                    "J_sys_realized_astar_train": r_astar["J_sys_realized"],
                    "makespan": r_pess["makespan"],
                    "deadline_miss": r_pess["deadline_miss"],
                    "u": u_val,
                    "eoos_empty_at_obs_x": eq_empty,
                }

        for b2_name, b2_map in (
            ("B6b2_Reactive_2Stage", b6b2_by_lam),
            ("B6b2_Reactive_SAA_S1", b6b2_saa_by_lam),
        ):
            if b2_map and lam_str in b2_map and b2_map[lam_str].get("status") == "OK":
                pol = b2_map[lam_str]
                for info_mode in ("masked", "evidence"):
                    if info_mode == "masked":
                        pol_use = dict(pol)
                        pol_use["stage2_by_x"] = {x_key: {"u2": pol["u0"], "a2": pol["a0"]}}
                    else:
                        pol_use = pol
                    rb = evaluate_b6b2_on_realized_scenario(
                        c, pol_use, x_key, y_realized, lam, fee,
                        efficacy_discount=efficacy_discount,
                        dispatch_2stage_cache=shared_b6b2_cache,
                    )
                    out[(lam_str, info_mode, b2_name)] = {
                        **rb,
                        "J_sys_realized_opt": rb["J_sys_realized"],
                        "J_sys_realized_worst_empty_fb": rb["J_sys_realized"],
                        "J_sys_realized_astar_train": rb["J_sys_realized"],
                        "eoos_empty_at_obs_x": False,
                    }

    return out


def aggregate_eacgr_stratum_governance(
    results_list: list,
    stratum_label: str,
    team_count: int = 3,
    lam_str: str = "0",
) -> list:
    """
    Stratum-wide EACGR v1.2.1 Governance Audit on REAL coupled mechanisms (29 mechanisms, 6 charters C1..C5+C3b):
      - Primary evaluation strictly on deployed `Actual_EOOS_Pess` (`J_sys_cond`),
        with parallel diagnostic columns on in-sample `a*_train` (`J_sys_cond_astar_train`).
    """
    if not results_list:
        return []
    charters = canonical_governance_charters(team_count=team_count)
    common_mechs = None
    for res in results_list:
        ms = {m for (lm, im, m) in res["metrics"].keys() if lm == lam_str and im == "evidence"}
        common_mechs = ms if common_mechs is None else (common_mechs & ms)
    real_mechs = sorted(common_mechs or [])

    rows = []
    for cid, charter in charters.items():
        filt = filter_mechanisms_4valued(charter, mechanisms=real_mechs, team_count=team_count)
        adm_mechs = filt["Admissible"]
        proh_mechs = filt["Prohibited"]

        adm_means = [
            (statistics.mean(r["metrics"][(lam_str, "evidence", m)]["J_sys_cond"] for r in results_list), m)
            for m in adm_mechs
        ]
        proh_means = [
            (statistics.mean(r["metrics"][(lam_str, "evidence", m)]["J_sys_cond"] for r in results_list), m)
            for m in proh_mechs
        ]
        adm_means_a = [
            (statistics.mean(r["metrics"][(lam_str, "evidence", m)]["J_sys_cond_astar_train"] for r in results_list), m)
            for m in adm_mechs
        ]
        proh_means_a = [
            (statistics.mean(r["metrics"][(lam_str, "evidence", m)]["J_sys_cond_astar_train"] for r in results_list), m)
            for m in proh_mechs
        ]
        best_adm = min(adm_means) if adm_means else None
        best_proh = min(proh_means) if proh_means else None
        best_adm_a = min(adm_means_a) if adm_means_a else None
        best_proh_a = min(proh_means_a) if proh_means_a else None
        stratum_gap = (best_adm[0] - best_proh[0]) if (best_adm is not None and best_proh is not None) else None
        stratum_gap_a = (best_adm_a[0] - best_proh_a[0]) if (best_adm_a is not None and best_proh_a is not None) else None

        per_proj_gaps = []
        for r in results_list:
            eg = r.get("eacgr_live", {}).get(cid, {}).get("governance_violation_temptation_gap")
            if eg is not None:
                per_proj_gaps.append(eg)
        per_proj_gap_mean = statistics.mean(per_proj_gaps) if per_proj_gaps else None

        rows.append({
            "stratum": stratum_label,
            "team_count": int(team_count),
            "n_projects": len(results_list),
            "charter": cid,
            "n_real_mechanisms_evaluated": len(real_mechs),
            "n_Admissible": filt["counts"]["Admissible"],
            "n_Conditional": filt["counts"]["Conditional"],
            "n_Prohibited": filt["counts"]["Prohibited"],
            "n_Abstain": filt["counts"]["Abstain"],
            "Best_Admissible_Mech": best_adm[1] if best_adm else "—",
            "Best_Admissible_Mean_J_sys": round(best_adm[0], 5) if best_adm else None,
            "Best_Prohibited_Mech": best_proh[1] if best_proh else "—",
            "Best_Prohibited_Mean_J_sys": round(best_proh[0], 5) if best_proh else None,
            "Stratum_Mean_Temptation_Gap_NCU": round(stratum_gap, 5) if stratum_gap is not None else None,
            "Per_Project_Mean_Temptation_Gap_NCU": round(per_proj_gap_mean, 5) if per_proj_gap_mean is not None else None,
            "Best_Admissible_astar_Mech": best_adm_a[1] if best_adm_a else "—",
            "Best_Admissible_astar_Mean_J_sys": round(best_adm_a[0], 5) if best_adm_a else None,
            "Best_Prohibited_astar_Mech": best_proh_a[1] if best_proh_a else "—",
            "Best_Prohibited_astar_Mean_J_sys": round(best_proh_a[0], 5) if best_proh_a else None,
            "Stratum_Mean_Gap_astar_NCU": round(stratum_gap_a, 5) if stratum_gap_a is not None else None,
        })
    return rows
