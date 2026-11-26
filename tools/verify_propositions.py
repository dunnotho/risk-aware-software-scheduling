"""v1.4 numerical checks of THEORY_V14.md propositions on the core-30 Track B decision banks (run via CPU queue).

Parts (`--part P2 | P4 | all`, default `P2` for backward compatibility with the queued `verify_P2` job):
  P2 (multiplicity from the shared cap) - for every project x regime x lambda x signal state x u:
    * n_gne           : number of pure GNE of the untolled game on feas[u]
    * pct_cap_exhaust : share of those GNE with sum_i w_i == B(u)
    * monotone_share  : share of (team i, rival profile a_-i, u) where i's feasible best response maximises own units
    * pess_minus_opt  : J_sys(pessimistic GNE) - J_sys(optimistic GNE), the selection gap that NamedQuota closes (X-M1)
    Output: tables/prop_P2_multiplicity.csv, tables/prop_P2_summary.csv.

  P4 / H6 (robust IR of static lump-sum transfers, exploratory; THEORY_V14.md Section 4 & PREREGISTRATION_V14.md H6):
    * Ambiguity set P6 = {1H train bank, 5 individual 2H eval banks (eval_seeds[0..4])}, plus P2_pool = {1H, 2H_pooled}.
    * Applies to IR branches (`NamedQuota_PersTax_NonNegTau_WBB_IR`, `2D_TauSigma_Unique_IR`,
      `NamedQuota_PersTax_NonNegTau_IR`, `NamedQuota_PersTax_Unconstrained_IR`) on core-30 Tight & Calibrated, lam in {0, 1/4}.
    * Computes exact Fraction per-party surpluses Delta_p(P), worst-case m_p = min_{P in P6} Delta_p(P),
      S_rob = sum_p m_p (P4), StrictBB condition (P4-b), code-rule robustness (Corollary P4.2),
      constructive s^rob check, and exact two-channel decomposition (Corollary P4.3: distribution shift vs eq shift).
    * Evaluates sensitivity/specificity/PPV/NPV for predicting OOS Joint Pareto-IR failure and OOS Team Backfire
      against exact pooled-2H OOS evaluation (cross-checked against track_b_ir_strict_vs_wbb_summary.csv).
    Output: tables/prop_P4_branch_detail.csv, tables/prop_P4_h6_summary.csv.
"""
import argparse
from collections import defaultdict
import csv
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as F
from pathlib import Path

V14_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(V14_DIR))

from src.baselines_external import solve_external_and_trivial_baselines  # noqa: E402
from src.common_v13 import get_workers, read_json, read_jsonl  # noqa: E402
from src.evaluator_v13 import _resolve_deployed_oos_equilibria  # noqa: E402
from src.mslib_clean_adapter import CleanScheduleBank  # noqa: E402
from src.solver_2d_chebyshev import (  # noqa: E402
    compute_regret_2d,
    j_sys_exact,
    leader_rho_map,
    solve_1d_and_2d_pricing,
    team_jt_phys_map,
)
from src.solver_named_quota import solve_named_quota_perstax  # noqa: E402
from src.tawos_tier1_pipeline import build_empirical_cond_bank, posterior_weights_for_signal  # noqa: E402

sys.path.insert(0, str(V14_DIR / "tools"))
from run_sensitivity_pack import _make_calibrated_context  # noqa: E402
from run_track_b_mslib import network_cluster_of  # noqa: E402


P4_MECHS = (
    ("NamedQuota_PersTax_NonNegTau_WBB_IR", "vo", "Weak_BB"),
    ("2D_TauSigma_Unique_IR", "po", "Strict_BB"),
    ("NamedQuota_PersTax_NonNegTau_IR", "vo", "Strict_BB"),
    ("NamedQuota_PersTax_Unconstrained_IR", "vo", "Strict_BB"),
)
IR_TOL = F(1, 100)
BF_TOL = F(1, 1000000)


def _p2_worker(bundle):
    c_tight, cfg, br = bundle
    shared = cfg["shared_model_params"]
    prior = [F(v) for v in br["prior_z"]]
    chan = [F(v) for v in br["signal_channel_p_x1_given_z"]]
    bank = build_empirical_cond_bank(c_tight["groups"], br["pools"], 128, int(c_tight["mc_seed"]), c_tight["base_project_id"])
    rows = []
    for regime, c in (("tight", c_tight), ("calibrated", _make_calibrated_context(c_tight, shared["calibrated_regime"]["deadline_slack_ratio"]))):
        sched = CleanScheduleBank(c, bank)
        modes = c["action_modes"]
        k = len(modes)
        caps = {0: int(c["cap_base"]), 1: int(c["cap_base"]) + int(c["cap_add"])}
        units = lambda a: sum(int(modes[i][a[i]]["units"]) for i in range(k))
        for sk, sig in (("masked", None), ("0", 0), ("1", 1)):
            w0, w1 = posterior_weights_for_signal(prior, chan, sig)
            ps = sched.stats_for_weights(w0, w1)
            if regime == "calibrated":
                b0 = float(sched.stats_for_weights(*posterior_weights_for_signal(prior, chan, None))[(0,) * k]["total"]["mean"])
                fee = F(max(1, int(round(0.20 * b0 * 4.0))), 4)
            else:
                fee = F(c["expansion_fee"])
            for lm in ("0", "1/4"):
                lam = F(lm)
                jt = team_jt_phys_map(sched.feas[1], ps, lam, k)
                for u in (0, 1):
                    feas, fset = sched.feas[u], sched.feas_sets[u]
                    eq = [a for a in feas if compute_regret_2d(a, fset, jt, modes, lam, F(0), F(0))[0] == 0]
                    mono_hits = mono_tot = 0
                    for a in feas:
                        for i in range(k):
                            opts = [a[:i] + (m,) + a[i + 1:] for m in range(len(modes[i]))]
                            opts = [b for b in opts if b in fset]
                            best = min(jt[b][i] for b in opts)
                            br_set = [b for b in opts if jt[b][i] == best]
                            max_w = max(int(modes[i][b[i]]["units"]) for b in opts)
                            mono_tot += 1
                            mono_hits += int(any(int(modes[i][b[i]]["units"]) == max_w for b in br_set))
                    js = [j_sys_exact(u, a, ps, lam, fee) for a in eq]
                    rows.append({
                        "project": c["base_project_id"], "subset": c["subset_tag"], "regime": regime, "lambda": lm,
                        "state": sk, "u": u, "cap": caps[u], "n_feasible": len(feas), "n_gne": len(eq),
                        "multi_gne": len(eq) >= 2,
                        "pct_cap_exhaust": round(100.0 * sum(1 for a in eq if units(a) == caps[u]) / len(eq), 2) if eq else None,
                        "monotone_share": round(mono_hits / mono_tot, 4),
                        "pess_minus_opt": round(float(max(js) - min(js)), 5) if js else None,
                    })
    print(f"  [P2] {c_tight['base_project_id']} done", flush=True)
    return rows


def run_p2(cfg, br_dec, ctxs):
    with ProcessPoolExecutor(max_workers=get_workers()) as pool:
        rows = [r for out in pool.map(_p2_worker, [(c, cfg, br_dec) for c in ctxs]) for r in out]
    tables = V14_DIR / "tables"
    keys = list(rows[0].keys())
    with open(tables / "prop_P2_multiplicity.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    summ = []
    for reg in ("tight", "calibrated"):
        for lm in ("0", "1/4"):
            for grp, pred in (("Set1_14", lambda r: r["subset"].startswith("Set1")), ("Set5_16", lambda r: r["subset"].startswith("Set5"))):
                sub = [r for r in rows if r["regime"] == reg and r["lambda"] == lm and pred(r)]
                with_eq = [r for r in sub if r["n_gne"] > 0]
                summ.append({
                    "regime": reg, "lambda": lm, "stratum": grp, "n_state_u": len(sub),
                    "pct_no_pure_gne": round(100.0 * sum(1 for r in sub if r["n_gne"] == 0) / len(sub), 2),
                    "pct_multi_gne": round(100.0 * sum(1 for r in sub if r["multi_gne"]) / len(sub), 2),
                    "mean_n_gne": round(statistics.mean(r["n_gne"] for r in sub), 3),
                    "mean_pct_cap_exhaust": round(statistics.mean(r["pct_cap_exhaust"] for r in with_eq), 2) if with_eq else None,
                    "mean_monotone_share": round(statistics.mean(r["monotone_share"] for r in sub), 4),
                    "mean_pess_minus_opt": round(statistics.mean(r["pess_minus_opt"] for r in with_eq), 4) if with_eq else None,
                })
    with open(tables / "prop_P2_summary.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(summ[0].keys()))
        w.writeheader()
        w.writerows(summ)
    for s in summ:
        print(s, flush=True)


# ---------------------------------------------------------------------------
# P4 / H6: Robust IR of Static Lump-Sum Transfers (THEORY_V14.md Section 4)
# ---------------------------------------------------------------------------
def _pool_cond_banks(banks: list) -> dict:
    pooled = {}
    n_b = F(len(banks))
    for z in (0, 1):
        acc = defaultdict(lambda: F(0))
        for bk in banks:
            for y, py in bk[z]:
                acc[y] += py / n_b
        pooled[z] = sorted(acc.items())
    return pooled


def _p4_worker(bundle):
    t0 = time.perf_counter()
    c_tight, cfg, br_dec, br_tr = bundle
    bpid = c_tight["base_project_id"]
    stag = c_tight["subset_tag"]
    cluster = network_cluster_of(bpid)
    shared = cfg["shared_model_params"]
    eval_seeds = cfg["track_b_mslib"]["eval_seeds"]
    symlp_max_cells = int(shared["symlp_max_cells_k_le_4"])
    prior = [F(v) for v in br_dec["prior_z"]]
    chan = [F(v) for v in br_dec["signal_channel_p_x1_given_z"]]

    wmap = {
        "masked": posterior_weights_for_signal(prior, chan, None),
        "0": posterior_weights_for_signal(prior, chan, 0),
        "1": posterior_weights_for_signal(prior, chan, 1),
    }

    # Build 1H training bank, 5 individual 2H eval banks, and pooled 2H eval bank (exact run_track_b_mslib.py seeds)
    cbank_1h = build_empirical_cond_bank(
        c_tight["groups"], br_dec["pools"], int(c_tight["mc_draws"]), int(c_tight["mc_seed"]), bpid, mode="empirical_bootstrap"
    )
    eval_banks = [
        build_empirical_cond_bank(
            c_tight["groups"], br_tr["pools"], 64, int(sd), f"{bpid}_empirical_bootstrap_b{bi}", mode="empirical_bootstrap"
        )
        for bi, sd in enumerate(eval_seeds)
    ]
    cbank_2h_pool = _pool_cond_banks(eval_banks)

    dist_banks = [("1H", cbank_1h)] + [(f"2H_b{bi}", bk) for bi, bk in enumerate(eval_banks)] + [("2H_pool", cbank_2h_pool)]
    p6_names = ("1H", "2H_b0", "2H_b1", "2H_b2", "2H_b3", "2H_b4")
    p2_names = ("1H", "2H_pool")

    c_cal = _make_calibrated_context(c_tight, shared["calibrated_regime"]["deadline_slack_ratio"])
    sig_cache = {}
    rows = []

    for regime, c_src in (("tight", c_tight), ("calibrated", c_cal)):
        c = dict(c_src)
        modes = c["action_modes"]
        k = len(modes)
        n_parties = k + 1

        # Build CleanScheduleBank for every distribution P (reusing sig_cache across banks & regimes!)
        scheds = {dname: CleanScheduleBank(c, bk, efficacy_discount=F(1), shared_sig_cache=sig_cache) for dname, bk in dist_banks}
        sched_1h = scheds["1H"]
        feas, feas_sets = sched_1h.feas, sched_1h.feas_sets
        ban_feas = {u: [a for a in feas[u] if all(int(modes[i][a[i]]["priority_boost"]) == 0 for i in range(k))] for u in (0, 1)}
        ban_sets = {u: set(ban_feas[u]) for u in (0, 1)}

        # Leak-free fee determination matching run_track_b_mslib.py:336-342
        ps_1h_masked = sched_1h.stats_for_weights(*wmap["masked"])
        b0_train_mean = float(ps_1h_masked[tuple(0 for _ in range(k))]["total"]["mean"])
        if regime == "calibrated":
            fee_frac = F(shared["calibrated_regime"]["expansion_fee_train_frac"])
            fee = F(max(1, int(round(float(fee_frac) * b0_train_mean * 4.0))), 4)
            c["expansion_fee"] = str(fee)
        else:
            fee = F(c["expansion_fee"])

        # Precompute stats for x in ("0", "1") across all 7 distributions
        ps_by_dx = {
            (dname, sk): scheds[dname].stats_for_weights(*wmap[sk])
            for dname, _ in dist_banks
            for sk in ("0", "1")
        }
        tv_1h = {sk: sched_1h.task_duration_variances(*wmap[sk]) for sk in ("0", "1")}

        for lam_str in ("0", "1/4"):
            lam = F(lam_str)
            gamma = F(1) + lam

            # Precompute jt, lrho, jsys for every (dname, sk)
            jt_dx = {}
            lrho_dx = {}
            jsys_dxu = {}
            for dname, _ in dist_banks:
                for sk in ("0", "1"):
                    ps = ps_by_dx[(dname, sk)]
                    jt_dx[(dname, sk)] = team_jt_phys_map(feas[1], ps, lam, k)
                    lrho_dx[(dname, sk)] = leader_rho_map(feas[1], ps, lam)
                    for u_val in (0, 1):
                        jsys_dxu[(dname, sk, u_val)] = {a: j_sys_exact(u_val, a, ps, lam, fee) for a in feas[u_val]}

            for sk in ("0", "1"):
                w0, w1 = wmap[sk]
                ps1 = ps_by_dx[("1H", sk)]
                bo = solve_external_and_trivial_baselines(c, ps1, tv_1h[sk], feas, feas_sets, lam, fee)
                ref_in = bo["reference"]
                po = solve_1d_and_2d_pricing(
                    c, ps1, feas, feas_sets, lam, fee,
                    ref_in["jt_phys"], ref_in["j_sys"], ref_in["leader_rho"],
                    symlp_max_cells=symlp_max_cells,
                )
                vo = solve_named_quota_perstax(
                    c, ps1, feas, lam, fee,
                    ref_in["jt_phys"], ref_in["j_sys"], ref_in["leader_rho"],
                    sched=sched_1h, w0=w0, w1=w1,
                )
                src_map = {"bo": bo["mechanisms"], "po": po["mechanisms"], "vo": vo["mechanisms"]}

                # Resolve status-quo reference profile under each distribution P (exact evaluator_v13.py:534-543)
                d_ref_u0 = bo["mechanisms"].get("Untolled_GNE_u0_Opt")
                d_b0 = bo["mechanisms"].get("B0_Det_MSRCPSP")
                ref_costs_by_d = {}
                for dname, _ in dist_banks:
                    if d_ref_u0 is not None and d_ref_u0["status"] == "OK":
                        res_ref = _resolve_deployed_oos_equilibria(
                            "Untolled_GNE_u0_Opt", d_ref_u0, feas, feas_sets, ban_feas, ban_sets,
                            jt_dx[(dname, sk)], jsys_dxu[(dname, sk, 0)], modes, lam,
                        )
                        a_ref = res_ref["a_pess"]
                    else:
                        a_ref = tuple(d_b0["action"]) if (d_b0 and d_b0["status"] == "OK") else tuple(0 for _ in range(k))
                    ref_costs_by_d[dname] = (jt_dx[(dname, sk)][a_ref], lrho_dx[(dname, sk)][a_ref])

                for m_name, grp_key, bb_mode in P4_MECHS:
                    dm = src_map[grp_key].get(m_name, {})
                    if dm.get("status") != "OK":
                        continue
                    u_val = int(dm["u"])
                    a_star = tuple(dm["action"])
                    lump_teams = tuple(F(v) for v in dm.get("lump_sum_offsets", [0] * k))
                    s_code = list(lump_teams) + [-sum(lump_teams, F(0))]  # [s_0, s_1, s_2, s_L], exact sum == 0
                    assert sum(s_code, F(0)) == F(0)
                    ir_in = dm.get("ir_in_sample", {})

                    # Compute exact Delta_p(P) for every P in dist_banks
                    deltas_by_d = {}
                    res_by_d = {}
                    for dname, _ in dist_banks:
                        res_d = _resolve_deployed_oos_equilibria(
                            m_name, dm, feas, feas_sets, ban_feas, ban_sets,
                            jt_dx[(dname, sk)], jsys_dxu[(dname, sk, u_val)], modes, lam,
                        )
                        res_by_d[dname] = res_d
                        a_bar = res_d["a_pess"]
                        trs = res_d["actual_transfers_pess"]
                        ref_jt_d, ref_lrho_d = ref_costs_by_d[dname]
                        jt_bar = jt_dx[(dname, sk)][a_bar]
                        lrho_bar = lrho_dx[(dname, sk)][a_bar]
                        d_teams = [ref_jt_d[i] - (jt_bar[i] + gamma * trs[i]) for i in range(k)]
                        d_lead = ref_lrho_d - (lrho_bar + gamma * (fee * F(u_val) - sum(trs, F(0))))
                        deltas_by_d[dname] = tuple(d_teams + [d_lead])

                    # Compute Delta_p(a_star; 2H_pool) for Corollary P4.3 two-channel decomposition
                    # Under fixed a_star, use the transfers at a_star (dm["transfers"])
                    trs_astar = tuple(F(v) for v in dm.get("transfers", [0] * k))
                    ref_jt_2h, ref_lrho_2h = ref_costs_by_d["2H_pool"]
                    jt_ast_2h = jt_dx[("2H_pool", sk)][a_star]
                    lrho_ast_2h = lrho_dx[("2H_pool", sk)][a_star]
                    delta_astar_2h = tuple(
                        [ref_jt_2h[i] - (jt_ast_2h[i] + gamma * trs_astar[i]) for i in range(k)]
                        + [ref_lrho_2h - (lrho_ast_2h + gamma * (fee * F(u_val) - sum(trs_astar, F(0))))]
                    )
                    delta_1h = deltas_by_d["1H"]
                    delta_2h = deltas_by_d["2H_pool"]
                    ch1_dist = tuple(delta_astar_2h[p] - delta_1h[p] for p in range(n_parties))
                    ch2_eq = tuple(delta_2h[p] - delta_astar_2h[p] for p in range(n_parties))
                    for p in range(n_parties):
                        assert ch1_dist[p] + ch2_eq[p] == delta_2h[p] - delta_1h[p]

                    # P4 over ambiguity set P6 = {1H, 5 eval banks 2H}
                    m_p6 = tuple(min(deltas_by_d[dn][p] for dn in p6_names) for p in range(n_parties))
                    s_rob_p6 = sum(m_p6, F(0))
                    p4_p6_exact = (s_rob_p6 >= F(0))
                    p4_p6_tol = (s_rob_p6 >= -F(n_parties) * IR_TOL)
                    p4b_p6_exact = p4_p6_exact and (m_p6[k] >= F(0))
                    p4b_p6_tol = p4_p6_tol and (m_p6[k] >= -IR_TOL)

                    # P4 over P2 = {1H, 2H_pool}
                    m_p2 = tuple(min(deltas_by_d[dn][p] for dn in p2_names) for p in range(n_parties))
                    s_rob_p2 = sum(m_p2, F(0))
                    p4_p2_exact = (s_rob_p2 >= F(0))
                    p4_p2_tol = (s_rob_p2 >= -F(n_parties) * IR_TOL)

                    # Corollary P4.2: does s^code satisfy robust IR on P6?
                    scode_margin_p6 = tuple(m_p6[p] - gamma * s_code[p] for p in range(n_parties))
                    scode_robust_p6_exact = all(v >= F(0) for v in scode_margin_p6)
                    scode_robust_p6_tol = all(v >= -IR_TOL for v in scode_margin_p6)

                    # Constructive s^rob check on P6 and on 2H_pool
                    srob_oos_joint_ok = None
                    if p4_p6_exact:
                        s_rob_vec = [(m_p6[p] - s_rob_p6 / F(n_parties)) / gamma for p in range(n_parties)]
                        assert sum(s_rob_vec, F(0)) == F(0)
                        for dn in p6_names:
                            for p in range(n_parties):
                                assert deltas_by_d[dn][p] - gamma * s_rob_vec[p] >= F(0)
                        srob_2h_harms = [max(F(0), -(delta_2h[p] - gamma * s_rob_vec[p])) for p in range(n_parties)]
                        srob_oos_joint_ok = all(h <= IR_TOL for h in srob_2h_harms)

                    # Ground-truth pooled 2H OOS outcomes (exact match to evaluator_v13.py:675-696)
                    team_harms_raw = [max(F(0), -delta_2h[i]) for i in range(k)]
                    team_harms_reb = [max(F(0), -(delta_2h[i] - gamma * s_code[i])) for i in range(k)]
                    leader_harm_reb = max(F(0), -(delta_2h[k] - gamma * s_code[k]))
                    worst_team_raw = max(team_harms_raw)
                    worst_team_reb = max(team_harms_reb)
                    oos_team_ok = (worst_team_reb <= IR_TOL)
                    oos_leader_ok = (leader_harm_reb <= IR_TOL)
                    oos_joint_ok = (oos_team_ok and oos_leader_ok)
                    oos_backfire = (worst_team_reb > worst_team_raw + BF_TOL)
                    eq_shift_2h = (res_by_d["2H_pool"]["a_pess"] != a_star)

                    rows.append({
                        "project": bpid,
                        "subset": stag,
                        "cluster": cluster,
                        "regime": regime,
                        "lambda": lam_str,
                        "x": sk,
                        "mechanism": m_name,
                        "bb_mode": bb_mode,
                        "in_sample_ir_ok": bool(ir_in.get("ir_cert_pareto", False)),
                        "in_sample_S_ind": round(float(sum(delta_1h, F(0))), 6),
                        "2h_pool_S_ind": round(float(sum(delta_2h, F(0))), 6),
                        "m0_p6": round(float(m_p6[0]), 6),
                        "m1_p6": round(float(m_p6[1]), 6),
                        "m2_p6": round(float(m_p6[2]), 6),
                        "mL_p6": round(float(m_p6[3]), 6),
                        "S_rob_p6": round(float(s_rob_p6), 6),
                        "S_rob_p2": round(float(s_rob_p2), 6),
                        "p4_p6_exact": p4_p6_exact,
                        "p4_p6_tol": p4_p6_tol,
                        "p4b_p6_exact": p4b_p6_exact,
                        "p4b_p6_tol": p4b_p6_tol,
                        "p4_p2_exact": p4_p2_exact,
                        "p4_p2_tol": p4_p2_tol,
                        "scode_robust_p6_exact": scode_robust_p6_exact,
                        "scode_robust_p6_tol": scode_robust_p6_tol,
                        "min_scode_margin_p6": round(float(min(scode_margin_p6)), 6),
                        "srob_oos_joint_ok": srob_oos_joint_ok,
                        "exists_srob_but_scode_fails_oos": bool(p4_p6_exact and not oos_joint_ok),
                        "eq_shift_2h": eq_shift_2h,
                        "ch1_worst_party": round(float(min(ch1_dist)), 6),
                        "ch2_worst_party": round(float(min(ch2_eq)), 6),
                        "ch1_sum": round(float(sum(ch1_dist, F(0))), 6),
                        "ch2_sum": round(float(sum(ch2_eq, F(0))), 6),
                        "oos_team_harm_raw": round(float(worst_team_raw), 6),
                        "oos_team_harm_reb": round(float(worst_team_reb), 6),
                        "oos_leader_harm_reb": round(float(leader_harm_reb), 6),
                        "oos_team_ok": oos_team_ok,
                        "oos_leader_ok": oos_leader_ok,
                        "oos_joint_ok": oos_joint_ok,
                        "oos_backfire": oos_backfire,
                    })

    print(f"  [P4] {bpid} ({stag}) done in {time.perf_counter() - t0:.1f}s ({len(rows)} rows)", flush=True)
    return rows


def _confusion(preds: list, actuals: list) -> dict:
    tp = sum(1 for p, a in zip(preds, actuals) if p and a)
    fp = sum(1 for p, a in zip(preds, actuals) if p and not a)
    tn = sum(1 for p, a in zip(preds, actuals) if not p and not a)
    fn = sum(1 for p, a in zip(preds, actuals) if not p and a)
    sens = round(tp / (tp + fn), 4) if (tp + fn) else None
    spec = round(tn / (tn + fp), 4) if (tn + fp) else None
    ppv = round(tp / (tp + fp), 4) if (tp + fp) else None
    npv = round(tn / (tn + fn), 4) if (tn + fn) else None
    acc = round((tp + tn) / max(1, len(preds)), 4)
    return {"n": len(preds), "pos": tp + fn, "neg": tn + fp, "TP": tp, "FP": fp, "TN": tn, "FN": fn,
            "sensitivity": sens, "specificity": spec, "PPV": ppv, "NPV": npv, "accuracy": acc}


def _crosscheck_vs_track_b_summary(rows: list, tables: Path):
    """Verify exact numerical consistency against track_b_ir_strict_vs_wbb_summary.csv."""
    ref_path = tables / "track_b_ir_strict_vs_wbb_summary.csv"
    if not ref_path.exists():
        print("[P4] WARNING: track_b_ir_strict_vs_wbb_summary.csv not found; skipping cross-check.", flush=True)
        return
    with ref_path.open(encoding="utf-8") as fh:
        ref_rows = {(r["cohort"], r["lambda"], r["mechanism"]): r for r in csv.DictReader(fh)}
    max_diff = 0.0
    checked = 0
    for reg, reg_lbl in (("tight", "Tight"), ("calibrated", "Calibrated")):
        for lm in ("0", "1/4"):
            for m_name, _, _ in P4_MECHS:
                for st_lbl, pred in (
                    ("All_30", lambda r: True),
                    ("Set1_14", lambda r: r["subset"].startswith("Set1")),
                    ("Set5_16", lambda r: r["subset"].startswith("Set5")),
                ):
                    key = (f"{reg_lbl}_{st_lbl}", lm, m_name)
                    if key not in ref_rows:
                        continue
                    ref = ref_rows[key]
                    sub = [r for r in rows if r["regime"] == reg and r["lambda"] == lm and r["mechanism"] == m_name and pred(r)]
                    by_proj = defaultdict(list)
                    for r in sub:
                        by_proj[r["project"]].append(r)
                    # Match evaluator_v13.py project-level max across x in {0,1}
                    raw_p = [max(x["oos_team_harm_raw"] for x in xs) for xs in by_proj.values()]
                    reb_p = [max(x["oos_team_harm_reb"] for x in xs) for xs in by_proj.values()]
                    lead_p = [max(x["oos_leader_harm_reb"] for x in xs) for xs in by_proj.values()]
                    bf_cnt = sum(1 for r_w, b_w in zip(raw_p, reb_p) if b_w > r_w + 1e-6)
                    jp_cnt = sum(1 for r in sub if r["oos_joint_ok"])
                    for got, exp_s in (
                        (statistics.mean(raw_p), ref["OOS_TeamHarm_Raw_mean"]),
                        (statistics.mean(reb_p), ref["OOS_TeamHarm_Reb_mean"]),
                        (statistics.mean(lead_p), ref["OOS_LeaderHarm_Reb_mean"]),
                    ):
                        d = abs(got - float(exp_s))
                        max_diff = max(max_diff, d)
                        checked += 1
                    exp_jp = int(ref["OOS_Joint_Pareto_IR_OK"].split("/")[0])
                    exp_bf = int(ref["OOS_Projects_Backfired"].split("/")[0])
                    if jp_cnt != exp_jp or bf_cnt != exp_bf:
                        raise AssertionError(
                            f"[P4 cross-check mismatch] {key}: jp={jp_cnt} vs {exp_jp}, bf={bf_cnt} vs {exp_bf}"
                        )
    print(f"[P4] Cross-check vs track_b_ir_strict_vs_wbb_summary.csv PASS: checked={checked} max_diff={max_diff:.7f}", flush=True)


def run_p4(cfg, br_dec, br_tr, ctxs):
    t0 = time.perf_counter()
    with ProcessPoolExecutor(max_workers=get_workers()) as pool:
        rows = [r for out in pool.map(_p4_worker, [(c, cfg, br_dec, br_tr) for c in ctxs]) for r in out]
    tables = V14_DIR / "tables"
    with open(tables / "prop_P4_branch_detail.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    _crosscheck_vs_track_b_summary(rows, tables)

    summ = []
    strata = (
        ("All_30", lambda r: True),
        ("Set1_14", lambda r: r["subset"].startswith("Set1")),
        ("Set5_16", lambda r: r["subset"].startswith("Set5")),
    )
    for reg in ("tight", "calibrated"):
        for lm in ("0", "1/4"):
            for m_name, _, bb_mode in P4_MECHS:
                for st_lbl, pred in strata:
                    sub = [r for r in rows if r["regime"] == reg and r["lambda"] == lm and r["mechanism"] == m_name and pred(r)]
                    if not sub:
                        continue
                    # Branch-level predictors vs outcomes
                    pred_p4_fail = [not r["p4_p6_tol"] for r in sub]
                    pred_p4b_fail = [not r["p4b_p6_tol"] for r in sub]
                    pred_p2_fail = [not r["p4_p2_tol"] for r in sub]
                    pred_scode_fail = [not r["scode_robust_p6_tol"] for r in sub]
                    act_joint_fail = [not r["oos_joint_ok"] for r in sub]
                    act_backfire = [bool(r["oos_backfire"]) for r in sub]

                    # Project-level aggregation (matching track_b_ir_strict_vs_wbb_summary.csv)
                    by_p = defaultdict(list)
                    for r in sub:
                        by_p[r["project"]].append(r)
                    p_pred_p4 = [any(not x["p4_p6_tol"] for x in xs) for xs in by_p.values()]
                    p_pred_scode = [any(not x["scode_robust_p6_tol"] for x in xs) for xs in by_p.values()]
                    p_act_jfail = [any(not x["oos_joint_ok"] for x in xs) for xs in by_p.values()]
                    p_act_bf = [
                        max(x["oos_team_harm_reb"] for x in xs) > max(x["oos_team_harm_raw"] for x in xs) + 1e-6
                        for xs in by_p.values()
                    ]

                    # Helper to record each (unit, predictor, outcome) diagnostic
                    c_p4_jfail = _confusion(pred_p4_fail, act_joint_fail)
                    c_p4b_jfail = _confusion(pred_p4b_fail, act_joint_fail)
                    c_p2_jfail = _confusion(pred_p2_fail, act_joint_fail)
                    c_sc_jfail = _confusion(pred_scode_fail, act_joint_fail)
                    c_p4_bf = _confusion(pred_p4_fail, act_backfire)
                    c_sc_bf = _confusion(pred_scode_fail, act_backfire)
                    cp_p4_bf = _confusion(p_pred_p4, p_act_bf)
                    cp_sc_bf = _confusion(p_pred_scode, p_act_bf)
                    cp_p4_jf = _confusion(p_pred_p4, p_act_jfail)

                    # Cluster-level Set5 summary (5 unique networks)
                    n_clusters = len({r["cluster"] for r in sub})
                    srob_ok_sub = [r for r in sub if r["p4_p6_exact"]]
                    srob_rescues = sum(1 for r in srob_ok_sub if r["srob_oos_joint_ok"] and not r["oos_joint_ok"])

                    summ.append({
                        "regime": reg,
                        "lambda": lm,
                        "mechanism": m_name,
                        "bb_mode": bb_mode,
                        "stratum": st_lbl,
                        "n_branches": len(sub),
                        "n_projects": len(by_p),
                        "n_clusters": n_clusters,
                        "pct_in_sample_ir_ok": round(100.0 * sum(r["in_sample_ir_ok"] for r in sub) / len(sub), 2),
                        "pct_p4_p6_exact": round(100.0 * sum(r["p4_p6_exact"] for r in sub) / len(sub), 2),
                        "pct_p4_p6_tol": round(100.0 * sum(r["p4_p6_tol"] for r in sub) / len(sub), 2),
                        "pct_p4b_p6_tol": round(100.0 * sum(r["p4b_p6_tol"] for r in sub) / len(sub), 2),
                        "pct_scode_robust_p6_tol": round(100.0 * sum(r["scode_robust_p6_tol"] for r in sub) / len(sub), 2),
                        "pct_oos_joint_ok": round(100.0 * sum(r["oos_joint_ok"] for r in sub) / len(sub), 2),
                        "pct_oos_branch_backfire": round(100.0 * sum(act_backfire) / len(sub), 2),
                        "pct_oos_proj_backfire": round(100.0 * sum(p_act_bf) / len(by_p), 2),
                        "pct_eq_shift_2h": round(100.0 * sum(r["eq_shift_2h"] for r in sub) / len(sub), 2),
                        "mean_S_rob_p6": round(statistics.mean(r["S_rob_p6"] for r in sub), 4),
                        "median_S_rob_p6": round(statistics.median(r["S_rob_p6"] for r in sub), 4),
                        "mean_ch1_worst_party": round(statistics.mean(r["ch1_worst_party"] for r in sub), 4),
                        "mean_ch2_worst_party": round(statistics.mean(r["ch2_worst_party"] for r in sub), 4),
                        "exists_srob_but_scode_fails_cnt": sum(r["exists_srob_but_scode_fails_oos"] for r in sub),
                        "srob_rescues_oos_joint_cnt": srob_rescues,
                        "srob_oos_joint_ok_of_feasible": (
                            f"{sum(1 for r in srob_ok_sub if r['srob_oos_joint_ok'])}/{len(srob_ok_sub)}"
                        ),
                        # Branch-level P4(S_rob<0) -> OOS Joint IR Failure
                        "br_P4_to_JFail_sens": c_p4_jfail["sensitivity"],
                        "br_P4_to_JFail_spec": c_p4_jfail["specificity"],
                        "br_P4_to_JFail_PPV": c_p4_jfail["PPV"],
                        "br_P4_to_JFail_NPV": c_p4_jfail["NPV"],
                        # Branch-level P4b -> OOS Joint IR Failure (relevant for StrictBB)
                        "br_P4b_to_JFail_sens": c_p4b_jfail["sensitivity"],
                        "br_P4b_to_JFail_spec": c_p4b_jfail["specificity"],
                        # Branch-level P4_P2({1H,2H_pool}) -> OOS Joint IR Failure
                        "br_P4P2_to_JFail_sens": c_p2_jfail["sensitivity"],
                        "br_P4P2_to_JFail_spec": c_p2_jfail["specificity"],
                        # Branch-level Corollary P4.2 (s_code not robust on P6) -> OOS Joint IR Failure
                        "br_P42_to_JFail_sens": c_sc_jfail["sensitivity"],
                        "br_P42_to_JFail_spec": c_sc_jfail["specificity"],
                        # Branch-level P4 -> OOS Backfire
                        "br_P4_to_BF_sens": c_p4_bf["sensitivity"],
                        "br_P4_to_BF_spec": c_p4_bf["specificity"],
                        # Branch-level P4.2 -> OOS Backfire
                        "br_P42_to_BF_sens": c_sc_bf["sensitivity"],
                        "br_P42_to_BF_spec": c_sc_bf["specificity"],
                        # Project-level P4 & P4.2 -> OOS Project Backfire & Joint IR Failure
                        "proj_P4_to_BF_sens": cp_p4_bf["sensitivity"],
                        "proj_P4_to_BF_spec": cp_p4_bf["specificity"],
                        "proj_P42_to_BF_sens": cp_sc_bf["sensitivity"],
                        "proj_P42_to_BF_spec": cp_sc_bf["specificity"],
                        "proj_P4_to_JFail_sens": cp_p4_jf["sensitivity"],
                        "proj_P4_to_JFail_spec": cp_p4_jf["specificity"],
                    })

    with open(tables / "prop_P4_h6_summary.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(summ[0].keys()))
        w.writeheader()
        w.writerows(summ)
    print(f"[P4] DONE in {time.perf_counter() - t0:.1f}s -> prop_P4_branch_detail.csv ({len(rows)} rows), prop_P4_h6_summary.csv ({len(summ)} rows)", flush=True)
    for s in summ:
        if s["stratum"] == "All_30" and s["mechanism"] in ("NamedQuota_PersTax_NonNegTau_WBB_IR", "2D_TauSigma_Unique_IR"):
            print(
                f"  {s['regime']:<10} lam={s['lambda']:<3} {s['mechanism']:<36} "
                f"P4_ok={s['pct_p4_p6_tol']:>5.1f}% JOK={s['pct_oos_joint_ok']:>5.1f}% "
                f"br_P4->JF(sens={s['br_P4_to_JFail_sens']},spec={s['br_P4_to_JFail_spec']}) "
                f"br_P4.2->JF(sens={s['br_P42_to_JFail_sens']},spec={s['br_P42_to_JFail_spec']}) "
                f"srob_rescue={s['srob_rescues_oos_joint_cnt']}",
                flush=True,
            )


def main():
    ap = argparse.ArgumentParser(description="v1.4 numerical verification of THEORY_V14.md propositions (P2 and P4/H6).")
    ap.add_argument("--part", choices=["P2", "P4", "all"], default="P2")
    args = ap.parse_args()
    cfg = read_json(V14_DIR / "config.json")
    br_dec = read_json(V14_DIR / "data/tawos_empirical_risk_bridge.json")
    ctxs = sorted(read_jsonl(V14_DIR / "data/mslib_decision_inputs.jsonl"), key=lambda c: -int(c["real_task_count"]))
    if args.part in ("P2", "all"):
        run_p2(cfg, br_dec, ctxs)
    if args.part in ("P4", "all"):
        br_tr = read_json(V14_DIR / "data/evaluator_only/tawos_heldout_residual_truth.json")
        run_p4(cfg, br_dec, br_tr, ctxs)


if __name__ == "__main__":
    main()
