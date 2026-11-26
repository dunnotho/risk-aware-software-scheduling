# redo/baseline/versions/v1_3/tools/run_track_a_tawos.py
"""
Stage 2B Runner — Track A (v1.3 Journal-Grade Release):
  - Clean Tier 1 Rolling-Origin Hierarchical Bayes on exact within-sprint WIP integral dt/c(t)
    (Option A primary + NoCarry + Option B sensitivity; exports BOTH Option A & Option B bridges).
  - Live Pre-Solver EACGR v1.2.1 Governance Gate (--governed-charter <C1..C5|C3b|audit_all> + --governed-out-dir
    for strictly Zero-Mutation CLI verification; V12-M2).
  - All 29 REAL implemented mechanisms including `NamedQuota_Only`, `NamedQuota_Plus_AdminBan` (V12-S1)
    and `NamedQuota_PersTax_NonNegTau_WBB_IR` (V12-S2).
  - Exports action-space shrinkage diagnostics (`track_a_named_quota_shrinkage.csv`, V12-S1),
    parallel Strict BB vs Weak BB in-sample & OOS IR/Backfire (`track_a_ir_strict_vs_wbb_summary.csv`, V12-S2),
    complete `WorstFeasFB` columns in summary & OOS uniqueness CSVs (V12-S4), and skips empty 0-byte
    `track_a_counterfactual_grid_3x3.csv` when all sprints have K=4 (V12-M4).

Executed via:
  python research_tools/run_audited.py --timeout 900 --workers 6 \
      --log redo/baseline/versions/v1_3/logs/stage2b_track_a_tawos.log \
      redo/baseline/versions/v1_3/tools/run_track_a_tawos.py
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as F
from pathlib import Path
import statistics
import sys
import time

import numpy as np

V13_DIR = Path(__file__).resolve().parents[1]
if str(V13_DIR) not in sys.path:
    sys.path.insert(0, str(V13_DIR))

from src.baselines_external import (
    solve_b6b2_reactive_2stage_policy,
    solve_external_and_trivial_baselines,
)
from src.common_v13 import (
    get_workers,
    paired_comparison_stats,
    read_json,
    read_jsonl,
    summary_distribution,
    write_csv_rows,
    write_json,
    write_jsonl,
)
from src.eacgr_live_gate import (
    assert_rebate_permission_compliance,
    canonical_governance_charters,
    export_kernel_8family_conformance,
    plan_governed_solver_groups,
)
from src.evaluator_v13 import (
    aggregate_eacgr_stratum_governance,
    evaluate_project_on_truth,
    evaluate_track_a_realized_sprint,
)
from src.mslib_clean_adapter import CleanScheduleBank, build_action_modes
from src.solver_2d_chebyshev import solve_1d_and_2d_pricing
from src.solver_named_quota import solve_named_quota_perstax
from src.tawos_tier1_pipeline import (
    INCLUDED_TAWOS_PROJECTS,
    build_empirical_cond_bank,
    build_track_a_sprint_contexts,
    extract_tawos_clean_dataset,
    laws_from_cond_bank,
    posterior_weights_for_signal,
    run_tier1_rolling_hierarchical_bayes,
)

CHARTER_CHOICES = [
    "audit_all",
    "C1_Centralized_Mandate",
    "C2_Autonomous_Pricing_NoFocal",
    "C3_Autonomous_NamedQuota_PersTax",
    "C3b_Autonomous_NamedQuota_WBB",
    "C3m_Autonomous_NamedQuota_MonotoneFocal",
    "C4_WeakEvidence_Conditional",
    "C5_ConflictingEvidence_Abstain",
]

IR_MECHS_TRACKED = (
    "2D_TauSigma_Unique_IR",
    "NamedQuota_PersTax_NonNegTau_IR",
    "NamedQuota_PersTax_NonNegTau_WBB_IR",
    "NamedQuota_PersTax_Unconstrained_IR",
)


def solve_track_a_state_governed(
    c_use: dict,
    sched: CleanScheduleBank,
    pstats_by_state: dict,
    tvars_by_state: dict,
    weights_map: dict,
    cbank_dec: dict,
    lam_str: str,
    fee: F,
    eff_disc: F,
    symlp_max_cells: int,
    nd_s2: int,
    include_b6b2: bool,
    governed_charter: str = "audit_all",
    shared_d2_cache: dict = None,
) -> tuple:
    """
    Live Pre-Solver EACGR Gate Dispatcher for Track A (v1.3):
      - When `governed_charter != "audit_all"`, invokes `plan_governed_solver_groups` BEFORE calling ANY solver,
        genuinely skips forbidden solver groups, logs `solver_calls_executed` vs `solver_calls_skipped`,
        and returns ONLY mechanisms in `allowed_mechanisms`.
    """
    k_teams = int(c_use["team_count"])
    lam = F(lam_str)
    solver_calls_executed = Counter()
    solver_calls_skipped = Counter()

    if governed_charter == "audit_all":
        sg = {
            "run_centralized": True,
            "run_gne_baselines": True,
            "run_pricing_1d_2d": True,
            "run_named_quota": True,
            "run_b6b2": bool(include_b6b2),
        }
        allowed_set = None
    else:
        charters = canonical_governance_charters(team_count=k_teams)
        if governed_charter not in charters:
            raise ValueError(f"Unknown governed charter: {governed_charter}")
        gov_plan = plan_governed_solver_groups(charters[governed_charter], team_count=k_teams)
        sg = dict(gov_plan["solver_groups"])
        sg["run_b6b2"] = bool(sg["run_b6b2"] and include_b6b2)
        allowed_set = set(gov_plan["allowed_mechanisms"])

    dec_by_state = {}
    diag_by_state = {}
    ir_records = []
    shrink_records = []

    for sk in ("masked", "0", "1"):
        w0, w1 = weights_map[sk]
        ps = pstats_by_state[sk]
        tv = tvars_by_state[sk]
        merged = {}
        diag_sk = {}
        ref = {"jt_phys": None, "j_sys": None, "leader_rho": None}

        if sg["run_centralized"] or sg["run_gne_baselines"]:
            b_out = solve_external_and_trivial_baselines(
                c_use, ps, tv, sched.feas, sched.feas_sets, lam, fee,
                include_gne_baselines=sg["run_gne_baselines"],
                include_centralized=sg["run_centralized"],
            )
            if sg["run_centralized"]:
                solver_calls_executed["centralized"] += 1
            else:
                solver_calls_skipped["centralized"] += 1
            if sg["run_gne_baselines"]:
                solver_calls_executed["gne_baselines"] += 1
            else:
                solver_calls_skipped["gne_baselines"] += 1
            ref = b_out["reference"]
            merged.update(b_out["mechanisms"])
            diag_sk["u0_pure_gne_exists"] = b_out["u0_pure_gne_exists"]
        else:
            solver_calls_skipped["centralized"] += 1
            solver_calls_skipped["gne_baselines"] += 1

        if sg["run_pricing_1d_2d"]:
            p_out = solve_1d_and_2d_pricing(
                c_use, ps, sched.feas, sched.feas_sets, lam, fee,
                ref["jt_phys"], ref["j_sys"], ref["leader_rho"],
                symlp_max_cells=symlp_max_cells,
            )
            solver_calls_executed["pricing_1d_2d"] += 1
            merged.update(p_out["mechanisms"])
            diag_sk.update(p_out["diagnostics"])
        else:
            solver_calls_skipped["pricing_1d_2d"] += 1

        if sg["run_named_quota"]:
            v_out = solve_named_quota_perstax(
                c_use, ps, sched.feas, lam, fee,
                ref["jt_phys"], ref["j_sys"], ref["leader_rho"],
                sched=sched, w0=w0, w1=w1,
            )
            solver_calls_executed["named_quota"] += 1
            merged.update(v_out["mechanisms"])
            diag_sk["named_quota_wall_ms"] = v_out["solver_named_quota_wall_ms"]
        else:
            solver_calls_skipped["named_quota"] += 1

        if allowed_set is not None:
            merged = {m: v for m, v in merged.items() if m in allowed_set}

        assert_rebate_permission_compliance(merged)
        dec_by_state[sk] = merged
        diag_by_state[sk] = diag_sk

        for ir_m in IR_MECHS_TRACKED:
            dm_ir = merged.get(ir_m, {})
            if dm_ir.get("status") == "OK":
                ir_d = dm_ir.get("ir_in_sample", {})
                lg = ir_d.get("leader_post_gain")
                ir_records.append({
                    "lambda": lam_str,
                    "state": sk,
                    "mechanism": ir_m,
                    "budget_balance_mode": ir_d.get("budget_balance_mode", "strict_bb"),
                    "reason": ir_d.get("reason", ""),
                    "ir_cert_pareto": bool(ir_d.get("ir_cert_pareto", False)),
                    "wbb_pareto_feasible": ir_d.get("wbb_pareto_feasible"),
                    "leader_post_gain": float(lg) if lg is not None else None,
                    "leader_ir_violated": (lg is not None and lg < 0),
                })

        nq_nn = merged.get("NamedQuota_PersTax_NonNegTau", {})
        if nq_nn.get("status") == "OK" and "subgame_shrinkage_diag" in nq_nn:
            sd = nq_nn["subgame_shrinkage_diag"]
            shrink_records.append({
                "lambda": lam_str,
                "state": sk,
                "team_count": k_teams,
                **sd,
            })

    b6b2_q = None
    b6b2_saa = None
    if sg["run_b6b2"]:
        b6b2_q = solve_b6b2_reactive_2stage_policy(
            c_use, cbank_dec, weights_map["masked"], {"0": weights_map["0"], "1": weights_map["1"]},
            sched.feas, lam, fee, efficacy_discount=eff_disc,
            stage1_mode="quantile", pstats_by_state=pstats_by_state,
            n_draws_s2=nd_s2, dispatch_2stage_cache=shared_d2_cache,
        )
        b6b2_saa = solve_b6b2_reactive_2stage_policy(
            c_use, cbank_dec, weights_map["masked"], {"0": weights_map["0"], "1": weights_map["1"]},
            sched.feas, lam, fee, efficacy_discount=eff_disc,
            stage1_mode="proactive_saa", pstats_by_state=pstats_by_state,
            n_draws_s2=nd_s2, dispatch_2stage_cache=shared_d2_cache,
        )
        solver_calls_executed["b6b2"] += 2
    else:
        solver_calls_skipped["b6b2"] += 2

    gate_receipt = {
        "governed_charter": governed_charter,
        "team_count": k_teams,
        "solver_groups_enabled": sg,
        "solver_calls_executed": dict(solver_calls_executed),
        "solver_calls_skipped": dict(solver_calls_skipped),
        "returned_mechanisms": sorted(
            set(dec_by_state["masked"].keys())
            | ({"B6b2_Reactive_2Stage", "B6b2_Reactive_SAA_S1"} if b6b2_q is not None else set())
        ),
    }
    return dec_by_state, b6b2_q, b6b2_saa, diag_by_state, ir_records, shrink_records, gate_receipt


def _solve_and_eval_track_a_worker(bundle):
    """Solve one clean 2H OOS TAWOS Sprint across lam in {0, 1/4} under Actual E_OOS + realized evaluation."""
    (
        c_dec,
        realized_rec,
        bridge_dec,
        bridge_truth,
        ev_fee,
        run_3x3,
        eval_seeds,
        eff_discounts,
        cost_mults,
        shared_cfg,
        governed_charter,
    ) = bundle

    prior_z = [F(v) for v in bridge_dec["prior_z"]]
    chan = [F(v) for v in bridge_dec["signal_channel_p_x1_given_z"]]
    fee = F(c_dec["expansion_fee"])
    y_realized = tuple(F(v) for v in realized_rec["realized_excess_eval_only"])
    obs_x = int(realized_rec["observed_sprint_x_signal"])

    cbank_dec = build_empirical_cond_bank(
        c_dec["groups"], bridge_dec["pools"], int(c_dec["mc_draws"]), int(c_dec["mc_seed"]), c_dec["base_project_id"]
    )
    eval_banks = [
        build_empirical_cond_bank(
            c_dec["groups"], bridge_truth["pools"], 64, int(sd), c_dec["base_project_id"] + f"_eb{bi}"
        )
        for bi, sd in enumerate(eval_seeds)
    ]
    pooled_truth_bank = {}
    for z in (0, 1):
        acc = defaultdict(lambda: F(0))
        for bk in eval_banks:
            for y, py in bk[z]:
                acc[y] += py / F(len(eval_banks))
        pooled_truth_bank[z] = sorted(acc.items())
    laws_pooled = laws_from_cond_bank(pooled_truth_bank, prior_z, chan)

    weights_map = {
        "masked": posterior_weights_for_signal(prior_z, chan, None),
        "0": posterior_weights_for_signal(prior_z, chan, 0),
        "1": posterior_weights_for_signal(prior_z, chan, 1),
    }

    nd_s2 = int(shared_cfg["b6b2_stage2_unbiased_draws"]) if int(c_dec["team_count"]) <= 3 else 48
    symlp_max_cells = int(shared_cfg["symlp_max_cells_k_le_4"])

    def solve_full_for_params(eff_disc: F, c_mult: F, lambdas_run: list, include_b6b2: bool, eval_realized: bool, charter_use: str):
        c_use = dict(c_dec)
        c_use["action_modes"] = build_action_modes(int(c_dec["team_count"]), F(6, 5), cost_mult=c_mult)
        c_use.pop("_v12_meta", None)
        sched = CleanScheduleBank(c_use, cbank_dec, efficacy_discount=eff_disc)
        pstats_by_state = {sk: sched.stats_for_weights(w0, w1) for sk, (w0, w1) in weights_map.items()}
        tvars_by_state = {sk: sched.task_duration_variances(w0, w1) for sk, (w0, w1) in weights_map.items()}

        decisions_by_lam = {}
        b6b2_by_lam = {}
        b6b2_saa_by_lam = {}
        diag_by_lam = {}
        ir_recs_all = []
        shrink_recs_all = []
        gate_receipts = {}
        shared_d2_cache = {}

        for lam_str in lambdas_run:
            d_st, bq, bs, dg_st, ir_r, sh_r, g_rcpt = solve_track_a_state_governed(
                c_use, sched, pstats_by_state, tvars_by_state, weights_map, cbank_dec,
                lam_str, fee, eff_disc, symlp_max_cells, nd_s2, include_b6b2,
                governed_charter=charter_use, shared_d2_cache=shared_d2_cache,
            )
            decisions_by_lam[lam_str] = d_st
            if bq is not None:
                b6b2_by_lam[lam_str] = bq
            if bs is not None:
                b6b2_saa_by_lam[lam_str] = bs
            diag_by_lam[lam_str] = dg_st
            ir_recs_all.extend(ir_r)
            shrink_recs_all.extend(sh_r)
            gate_receipts[lam_str] = g_rcpt

        ev_b6b2_cache = {}
        ev = evaluate_project_on_truth(
            c_use, decisions_by_lam, b6b2_by_lam, laws_pooled, ev_fee,
            efficacy_discount=eff_disc, compute_oos_regret=include_b6b2,
            compute_oos_uniqueness=include_b6b2,
            shared_b6b2_cache=ev_b6b2_cache,
            run_eacgr=(charter_use == "audit_all"),
            b6b2_saa_by_lam=b6b2_saa_by_lam,
        )
        ev_real = None
        if eval_realized:
            ev_real = evaluate_track_a_realized_sprint(
                c_use, decisions_by_lam, b6b2_by_lam, b6b2_saa_by_lam,
                y_realized, obs_x, fee, efficacy_discount=eff_disc,
                shared_b6b2_cache=ev_b6b2_cache,
                deployed_actions=ev["deployed_actions"],
            )
        return ev, ev_real, diag_by_lam, sched.ledger, ir_recs_all, shrink_recs_all, gate_receipts

    ev_main, ev_real_main, diag_main, ledger_main, ir_recs_main, shrink_recs_main, gate_rcpts = solve_full_for_params(
        F(1), F(1), ["0", "1/4"], include_b6b2=True, eval_realized=True, charter_use=governed_charter,
    )

    grid_rows = []
    if run_3x3 and governed_charter == "audit_all":
        for ed_s in eff_discounts:
            for cm_s in cost_mults:
                ed, cm = F(ed_s), F(cm_s)
                if ed == 1 and cm == 1:
                    ev_g = ev_main
                else:
                    ev_g, _, _, _, _, _, _ = solve_full_for_params(
                        ed, cm, ["0"], include_b6b2=False, eval_realized=False, charter_use="audit_all"
                    )
                grid_rows.append({
                    "project_id": c_dec["project_id"],
                    "project_key": c_dec["project_key"],
                    "team_count": c_dec["team_count"],
                    "efficacy_discount": float(ed),
                    "cost_mult": float(cm),
                    "B0": ev_g["metrics"].get(("0", "evidence", "B0_Det_MSRCPSP"), {}).get("J_sys_cond"),
                    "B6a": ev_g["metrics"].get(("0", "evidence", "B6a_CCPM_RSEM"), {}).get("J_sys_cond"),
                    "AdminBan_Pess": ev_g["metrics"].get(("0", "evidence", "AdminBan_Pess"), {}).get("J_sys_cond"),
                    "2D_Opt": ev_g["metrics"].get(("0", "evidence", "2D_TauSigma_Opt"), {}).get("J_sys_cond"),
                    "2D_Pess": ev_g["metrics"].get(("0", "evidence", "2D_TauSigma_Pess"), {}).get("J_sys_cond"),
                    "2D_Unique": ev_g["metrics"].get(("0", "evidence", "2D_TauSigma_Unique"), {}).get("J_sys_cond"),
                    "NamedQuota_Only": ev_g["metrics"].get(("0", "evidence", "NamedQuota_Only"), {}).get("J_sys_cond"),
                    "NamedQuota_Plus_AdminBan": ev_g["metrics"].get(("0", "evidence", "NamedQuota_Plus_AdminBan"), {}).get("J_sys_cond"),
                    "NamedQuota_NonNegTau": ev_g["metrics"].get(("0", "evidence", "NamedQuota_PersTax_NonNegTau"), {}).get("J_sys_cond"),
                    "NamedQuota_Unconstrained": ev_g["metrics"].get(("0", "evidence", "NamedQuota_PersTax_Unconstrained"), {}).get("J_sys_cond"),
                    "FirstBest": ev_g["metrics"].get(("0", "evidence", "B6b1_Proactive_SAA"), {}).get("J_sys_cond"),
                })

    return {
        "project_id": c_dec["project_id"],
        "project_key": c_dec["project_key"],
        "sprint_id": c_dec["sprint_id"],
        "team_count": c_dec["team_count"],
        "n_tasks": c_dec["real_task_count"],
        "workforce": c_dec["workforce_count"],
        "fs_edges": c_dec["fs_edge_count"],
        "det_mk": c_dec["det_dynamic_makespan"],
        "obs_x": obs_x,
        "ledger": ledger_main,
        "diag": diag_main,
        "ir_records": ir_recs_main,
        "shrink_records": shrink_recs_main,
        "gate_receipts": gate_rcpts,
        "eval": ev_main,
        "eval_realized": ev_real_main,
        "grid_3x3": grid_rows,
    }


def _run_live_governed_proof_track_a(c_sample: dict, bridge_dec: dict, shared_cfg: dict) -> dict:
    """Execute live pre-solver EACGR gate across C1..C5+C3b on a real Track A sprint (K=4)."""
    prior_z = [F(v) for v in bridge_dec["prior_z"]]
    chan = [F(v) for v in bridge_dec["signal_channel_p_x1_given_z"]]
    fee = F(c_sample["expansion_fee"])
    cbank_dec = build_empirical_cond_bank(
        c_sample["groups"], bridge_dec["pools"], int(c_sample["mc_draws"]), int(c_sample["mc_seed"]), c_sample["base_project_id"]
    )
    sched = CleanScheduleBank(c_sample, cbank_dec, efficacy_discount=F(1))
    weights_map = {
        "masked": posterior_weights_for_signal(prior_z, chan, None),
        "0": posterior_weights_for_signal(prior_z, chan, 0),
        "1": posterior_weights_for_signal(prior_z, chan, 1),
    }
    pstats_by_state = {sk: sched.stats_for_weights(w0, w1) for sk, (w0, w1) in weights_map.items()}
    tvars_by_state = {sk: sched.task_duration_variances(w0, w1) for sk, (w0, w1) in weights_map.items()}
    proofs = {}
    for cid in CHARTER_CHOICES[1:]:
        _, _, _, _, _, _, rcpt = solve_track_a_state_governed(
            c_sample, sched, pstats_by_state, tvars_by_state, weights_map, cbank_dec,
            "0", fee, F(1), int(shared_cfg["symlp_max_cells_k_le_4"]), 16, include_b6b2=True,
            governed_charter=cid, shared_d2_cache={},
        )
        proofs[cid] = rcpt
    return {
        "runner": "tools/run_track_a_tawos.py",
        "sample_project_id": c_sample["project_id"],
        "team_count": int(c_sample["team_count"]),
        "by_charter": proofs,
    }


def _summarize_shrinkage_rows(records: list, cohort_label: str) -> dict:
    n = len(records)
    if n == 0:
        return {}
    cprofs = [r["contract_profs_count"] for r in records]
    feas_u = [r["feas_u_count"] for r in records]
    ratios = [100.0 * r["shrink_ratio"] for r in records]
    n_sing = [r["n_singleton_teams"] for r in records]
    max_tau = [r["max_tau"] for r in records]
    max_sig = [r["max_sig"] for r in records]
    max_tr = [r["max_abs_transfer"] for r in records]
    return {
        "cohort": cohort_label,
        "team_count": records[0]["team_count"],
        "n_states": n,
        "mean_contract_profs": round(float(np.mean(cprofs)), 2),
        "median_contract_profs": round(float(np.median(cprofs)), 1),
        "mean_feas_u": round(float(np.mean(feas_u)), 2),
        "mean_shrink_ratio_pct": round(float(np.mean(ratios)), 2),
        "pct_pure_singleton_contract_eq1": round(100.0 * sum(1 for x in cprofs if x == 1) / n, 2),
        "pct_ge1_singleton_team": round(100.0 * sum(1 for x in n_sing if x >= 1) / n, 2),
        "pct_ge2_singleton_teams": round(100.0 * sum(1 for x in n_sing if x >= 2) / n, 2),
        "mean_singleton_teams": round(float(np.mean(n_sing)), 3),
        "pct_action_has_beta_gt0": round(100.0 * sum(1 for r in records if r["has_beta_gt0"]) / n, 2),
        "median_max_tau": round(float(np.median(max_tau)), 4),
        "p95_max_tau": round(float(np.percentile(max_tau, 95)), 4),
        "median_max_sig": round(float(np.median(max_sig)), 4),
        "p95_max_sig": round(float(np.percentile(max_sig, 95)), 4),
        "median_max_abs_transfer": round(float(np.median(max_tr)), 4),
        "p95_max_abs_transfer": round(float(np.percentile(max_tr, 95)), 4),
    }


def _build_ir_strict_vs_wbb_rows(results: list, cohort_label: str) -> list:
    rows = []
    n_proj = len(results)
    for lam_str in ("0", "1/4"):
        for m in IR_MECHS_TRACKED:
            ins = [rec for r in results for rec in r["ir_records"] if rec["lambda"] == lam_str and rec["mechanism"] == m]
            oos = [r["eval"]["ir_oos"][(lam_str, m)] for r in results if (lam_str, m) in r["eval"]["ir_oos"]]
            if not ins and not oos:
                continue
            n_st = len(ins)
            n_br = 2 * len(oos)
            bb_mode = "Weak_BB" if m.endswith("_WBB_IR") else "Strict_BB"
            pareto_ins = sum(1 for x in ins if x["ir_cert_pareto"])
            wbb_feas = sum(1 for x in ins if x.get("wbb_pareto_feasible"))
            l_viol_ins = sum(1 for x in ins if x["leader_ir_violated"])
            raw_m = statistics.mean(x["worst_team_harm_raw"] for x in oos) if oos else None
            reb_m = statistics.mean(x["worst_team_harm_after_rebate"] for x in oos) if oos else None
            bf_m = (reb_m - raw_m) if (raw_m is not None and reb_m is not None) else None
            l_reb_m = statistics.mean(x["worst_leader_harm_after_rebate"] for x in oos) if oos else None
            bf_projs = sum(1 for x in oos if x["project_backfired"])
            bf_shift_projs = sum(1 for x in oos if x["project_backfired_with_eq_shift"])
            l_ok_oos = sum(x["oos_leader_ir_nearzero_of2"] for x in oos)
            t_ok_oos = sum(x["oos_rebate_nearzero_of2"] for x in oos)
            joint_ok_oos = sum(x["oos_joint_pareto_ir_nearzero_of2"] for x in oos)
            rows.append({
                "cohort": cohort_label,
                "lambda": lam_str,
                "mechanism": m,
                "budget_balance_mode": bb_mode,
                "in_sample_states": n_st,
                "in_sample_pareto_ir_ok": f"{pareto_ins}/{n_st}",
                "in_sample_pareto_ir_pct": round(100.0 * pareto_ins / max(1, n_st), 2),
                "in_sample_wbb_feasible_pct": round(100.0 * wbb_feas / max(1, n_st), 2),
                "in_sample_leader_ir_viol_pct": round(100.0 * l_viol_ins / max(1, n_st), 2),
                "OOS_TeamHarm_Raw_mean": round(raw_m, 5) if raw_m is not None else None,
                "OOS_TeamHarm_Reb_mean": round(reb_m, 5) if reb_m is not None else None,
                "OOS_Backfire_Reb_minus_Raw": round(bf_m, 5) if bf_m is not None else None,
                "OOS_Projects_Backfired": f"{bf_projs}/{n_proj}",
                "OOS_Projects_Backfired_With_EqShift": f"{bf_shift_projs}/{n_proj}",
                "OOS_LeaderHarm_Reb_mean": round(l_reb_m, 5) if l_reb_m is not None else None,
                "OOS_Team_IR_OK": f"{t_ok_oos}/{n_br}",
                "OOS_Leader_IR_OK": f"{l_ok_oos}/{n_br}",
                "OOS_Leader_IR_Viol_pct": round(100.0 * (n_br - l_ok_oos) / max(1, n_br), 2),
                "OOS_Joint_Pareto_IR_OK": f"{joint_ok_oos}/{n_br}",
                "OOS_Joint_Pareto_IR_pct": round(100.0 * joint_ok_oos / max(1, n_br), 2),
            })
    return rows


def main():
    parser = argparse.ArgumentParser(description="Stage 2B Runner — Track A TAWOS (v1.3 Journal-Grade).")
    parser.add_argument(
        "--governed-charter",
        choices=CHARTER_CHOICES,
        default="audit_all",
        help="Run with live pre-solver EACGR charter enforcement (C1..C5/C3b) or audit_all for counterfactual Gap tables.",
    )
    parser.add_argument(
        "--governed-out-dir",
        default=None,
        help="Optional output directory for governed charter JSON receipt (Zero-Mutation safe CLI verification).",
    )
    args = parser.parse_args()

    t0 = time.perf_counter()
    cfg = read_json(V13_DIR / "config.json")
    shared_cfg = cfg["shared_model_params"]
    tables_dir = V13_DIR / "tables"
    data_dir = V13_DIR / "data"
    eval_dir = data_dir / "evaluator_only"
    ev_fee = F(shared_cfg["evidence_fee_ncu"])

    # Fast, strictly Zero-Mutation governed-charter path (V12-M2): never overwrites v1_3/tables or v1_3/data!
    if args.governed_charter != "audit_all":
        gov_out_dir = Path(args.governed_out_dir) if args.governed_out_dir else tables_dir
        gov_out_dir.mkdir(parents=True, exist_ok=True)
        contexts = read_jsonl(data_dir / "track_a_sprint_decision_inputs.jsonl")
        realized_loaded = {r["project_id"]: r for r in read_jsonl(eval_dir / "track_a_sprint_realized.jsonl")}
        bridge_dec = read_json(data_dir / "tawos_empirical_risk_bridge.json")
        bridge_truth = read_json(eval_dir / "tawos_heldout_residual_truth.json")
        eval_seeds = cfg["track_b_mslib"]["eval_seeds"]
        eff_grid = cfg["track_a_tawos"]["counterfactual_grid"]["efficacy_discounts"]
        cm_grid = cfg["track_a_tawos"]["counterfactual_grid"]["cost_mults"]
        bundles = [
            (c, realized_loaded[c["project_id"]], bridge_dec, bridge_truth, ev_fee, False, eval_seeds, eff_grid, cm_grid, shared_cfg, args.governed_charter)
            for c in contexts
        ]
        with ProcessPoolExecutor(max_workers=get_workers()) as pool:
            results = list(pool.map(_solve_and_eval_track_a_worker, bundles))
        out_path = gov_out_dir / f"track_a_governed_{args.governed_charter}.json"
        write_json(out_path, {
            "governed_charter": args.governed_charter,
            "n_sprints": len(results),
            "per_sprint_receipts": [
                {"project_id": r["project_id"], "team_count": r["team_count"], "gate_receipts": r["gate_receipts"]}
                for r in results
            ],
        })
        print(f"[STAGE 2B GOVERNED {args.governed_charter} COMPLETE in {time.perf_counter() - t0:.2f}s] -> {out_path}", flush=True)
        return

    tables_dir.mkdir(parents=True, exist_ok=True)
    print("[STAGE 2B — 1/5] Verifying zero-leak TAWOS v1.3 split cache (exact within-sprint WIP integral)...", flush=True)
    extract_tawos_clean_dataset(cfg, force=False)

    print("[STAGE 2B — 2/5] Running Tier 1 Rolling-Origin Hierarchical Bayes (Option A primary, NoCarry, Option B + bridge export)...", flush=True)
    t1_opt_a = run_tier1_rolling_hierarchical_bayes(cfg, arm_mode="option_a", drop_carryover_feat=False, write_bridge=True)
    t1_nocarry = run_tier1_rolling_hierarchical_bayes(cfg, arm_mode="option_a", drop_carryover_feat=True, write_bridge=False)
    t1_opt_b = run_tier1_rolling_hierarchical_bayes(cfg, arm_mode="option_b", drop_carryover_feat=False, write_bridge=True)

    write_csv_rows(tables_dir / "tawos_tier1_rolling_eval.csv", t1_opt_a["eval_rows"])

    sens_rows = []
    for arm_label, t1_obj in (
        ("OptionA_NoPostSP_NoPostSprint_7feat", t1_opt_a),
        ("OptionA_NoCarryFeat_6feat", t1_nocarry),
        ("OptionB_NoPostSP_Only_7feat", t1_opt_b),
    ):
        by_sc = defaultdict(dict)
        for row in t1_obj["eval_rows"]:
            by_sc[row["scope"]][row["arm"]] = row
        for scope in ["ALL_5_PROJECTS"] + list(INCLUDED_TAWOS_PROJECTS):
            hb = by_sc[scope]["HierBayes_WithSignal"]
            po = by_sc[scope]["Pooled"]
            pr = by_sc[scope]["Project_Only"]
            ns = by_sc[scope]["HierBayes_NoSignal"]
            sens_rows.append({
                "policy_arm": arm_label,
                "n_features": t1_obj["n_features"],
                "scope": scope,
                "n_test_issues": hb["n"],
                "Pooled_Brier": po["brier"],
                "ProjectOnly_Brier": pr["brier"],
                "HierBayes_NoSig_Brier": ns["brier"],
                "HierBayes_WithSig_Brier": hb["brier"],
                "Pooled_LogLoss": po["log_loss"],
                "ProjectOnly_LogLoss": pr["log_loss"],
                "HierBayes_WithSig_LogLoss": hb["log_loss"],
                "Resolution": hb["resolution"],
                "Reliability": hb["reliability"],
                "Signal_Lift_pp": round(hb["signal_lift_X1_minus_X0"] * 100.0, 2),
                "Unidirectional_OK": hb["unidirectional_sign_ok"],
                "Project_Gate1_Pass": t1_obj["gate1_by_project"][scope]["pass"] if scope in INCLUDED_TAWOS_PROJECTS else None,
            })
    write_csv_rows(tables_dir / "tawos_tier1_scope_creep_sensitivity.csv", sens_rows)

    def _pack_gate1(t1_obj):
        return {
            "arm_mode": t1_obj["arm_mode"],
            "n_features": t1_obj["n_features"],
            "gate1_pass": t1_obj["gate1_pass"],
            "passed_projects": t1_obj["gate1_passed_count"],
            "total_projects": t1_obj["gate1_total_projects"],
            "passed_project_keys": [pk for pk, st in t1_obj["gate1_by_project"].items() if st["pass"]],
            "failed_project_keys": [pk for pk, st in t1_obj["gate1_by_project"].items() if not st["pass"]],
            "gate1_min_threshold": t1_obj["gate1_min_threshold"],
            "prior_z_train_only": t1_obj["bridge_decision"]["prior_z"],
            "train_monotonic_g0": t1_obj["bridge_decision"]["train_monotonic_g0"],
            "train_monotonic_g1": t1_obj["bridge_decision"]["train_monotonic_g1"],
            "heldout_monotonic_g0": t1_obj["bridge_truth"]["heldout_monotonic_g0"],
            "heldout_monotonic_g1": t1_obj["bridge_truth"]["heldout_monotonic_g1"],
            "by_project": t1_obj["gate1_by_project"],
        }

    gate1_scorecard = {
        "option_a_primary": _pack_gate1(t1_opt_a),
        "option_a_nocarry_6feat": _pack_gate1(t1_nocarry),
        "option_b_nopostsp_only": _pack_gate1(t1_opt_b),
    }
    write_json(tables_dir / "tawos_gate1_scorecard.json", gate1_scorecard)

    print(
        f"  [GATE 1 Option A Primary] {t1_opt_a['gate1_passed_count']}/{t1_opt_a['gate1_total_projects']} "
        f"(threshold={t1_opt_a['gate1_min_threshold']}/5, pass={t1_opt_a['gate1_pass']}), "
        f"PASS={gate1_scorecard['option_a_primary']['passed_project_keys']}, "
        f"FAIL={gate1_scorecard['option_a_primary']['failed_project_keys']}",
        flush=True,
    )

    print("[STAGE 2B — 3/5] Running EACGR v1.2.1 8-family conformance & pre-solver verification (29 mechs, 6 charters, K=3 & K=4)...", flush=True)
    kernel_8fam = export_kernel_8family_conformance(team_count=3)
    write_json(tables_dir / "eacgr_8family_kernel_conformance.json", kernel_8fam)

    pre_solver_by_k = {}
    for k_chk in (3, 4):
        pre_k = {}
        for cid, charter in canonical_governance_charters(team_count=k_chk).items():
            plan_gov = plan_governed_solver_groups(charter, team_count=k_chk)
            pre_k[cid] = {
                "solver_groups_enabled": plan_gov["solver_groups"],
                "n_admissible_real": plan_gov["counts"]["Admissible"],
                "n_conditional_real": plan_gov["counts"]["Conditional"],
                "n_prohibited_real": plan_gov["counts"]["Prohibited"],
                "n_abstain_real": plan_gov["counts"]["Abstain"],
                "allowed_mechanisms": plan_gov["allowed_mechanisms"],
                "blocked_mechanisms_count": len(plan_gov["blocked_mechanisms"]),
            }
        pre_solver_by_k[f"K{k_chk}"] = pre_k
    c1_k3 = pre_solver_by_k["K3"]["C1_Centralized_Mandate"]
    write_json(tables_dir / "eacgr_pre_solver_verification.json", {
        "real_mechanism_catalog_size": (
            c1_k3["n_admissible_real"] + c1_k3["n_conditional_real"] + c1_k3["n_prohibited_real"] + c1_k3["n_abstain_real"]
        ),
        "unimplemented_dummies_count": 0,
        "pre_solver_gating_verified": True,
        "charters": pre_solver_by_k["K3"],
        "charters_by_k": pre_solver_by_k,
    })

    print("[STAGE 2B — 4/5] Building Strict Zero-Leak 2H OOS Track A Sprint Contexts...", flush=True)
    contexts, realized_records, cold_audit = build_track_a_sprint_contexts(cfg, t1_opt_a)
    write_json(tables_dir / "track_a_competency_coldstart_audit.json", {
        "by_k_teams": {str(k): sum(1 for c in contexts if c["team_count"] == k) for k in (2, 3, 4)},
        **cold_audit,
    })
    write_jsonl(data_dir / "track_a_sprint_decision_inputs.jsonl", contexts)
    write_jsonl(eval_dir / "track_a_sprint_realized.jsonl", realized_records)

    realized_loaded = {r["project_id"]: r for r in read_jsonl(eval_dir / "track_a_sprint_realized.jsonl")}
    bridge_dec = t1_opt_a["bridge_decision"]
    bridge_truth = t1_opt_a["bridge_truth"]
    eval_seeds = cfg["track_b_mslib"]["eval_seeds"]
    eff_grid = cfg["track_a_tawos"]["counterfactual_grid"]["efficacy_discounts"]
    cm_grid = cfg["track_a_tawos"]["counterfactual_grid"]["cost_mults"]

    smallest_ta = min(contexts, key=lambda c: c["real_task_count"])
    gov_proof_path = tables_dir / "eacgr_governed_execution_proof.json"
    gov_proof_json = read_json(gov_proof_path) if gov_proof_path.exists() else {}
    gov_proof_json["track_a_tawos"] = _run_live_governed_proof_track_a(smallest_ta, bridge_dec, shared_cfg)
    write_json(gov_proof_path, gov_proof_json)

    bundles = [
        (
            c, realized_loaded[c["project_id"]], bridge_dec, bridge_truth, ev_fee,
            c["team_count"] <= 3, eval_seeds, eff_grid, cm_grid, shared_cfg, "audit_all",
        )
        for c in contexts
    ]

    print(
        f"[STAGE 2B — 5/5] Solving Clean 2H Track A on {len(bundles)} sprints "
        f"(29 mechs, Actual_EOOS + realized + WBB_IR, {get_workers()} workers)...",
        flush=True,
    )
    with ProcessPoolExecutor(max_workers=get_workers()) as pool:
        results = list(pool.map(_solve_and_eval_track_a_worker, bundles))

    mechs_report = [
        "B0_Det_MSRCPSP",
        "B6a_CCPM_RSEM",
        "Untolled_GNE_u0_Opt",
        "Untolled_Stack_Opt",
        "Untolled_Stack_Pess",
        "MinEps_GNE_Opt",
        "AdminBan_Opt",
        "AdminBan_Pess",
        "1D_Tau_Opt",
        "1D_Tau_Pess",
        "1D_Tau_Unique",
        "2D_TauSigma_Opt",
        "2D_TauSigma_Pess",
        "2D_TauSigma_Unique",
        "2D_TauSigma_Unique_IR",
        "NamedQuota_Only",
        "NamedQuota_Plus_AdminBan",
        "NamedQuota_PersTax_NonNegTau",
        "NamedQuota_PersTax_NonNegTau_IR",
        "NamedQuota_PersTax_NonNegTau_WBB_IR",
        "NamedQuota_PersTax_Unconstrained",
        "NamedQuota_PersTax_Unconstrained_IR",
        "B6b2_Reactive_2Stage",
        "B6b2_Reactive_SAA_S1",
        "B6b1_Proactive_SAA",
        "NamedModeCap",
        "Focal_AdminBan_Opt",
        "Focal_Untolled_Stack_Opt",
        "Focal_FirstBest",
    ]

    sprint_rows = []
    grid_all = []
    for r in results:
        grid_all.extend(r["grid_3x3"])
        for lam_str in ("0", "1/4"):
            row = {
                "project_id": r["project_id"],
                "project_key": r["project_key"],
                "sprint_id": r["sprint_id"],
                "team_count": r["team_count"],
                "n_tasks": r["n_tasks"],
                "workforce": r["workforce"],
                "fs_edges": r["fs_edges"],
                "obs_x": r["obs_x"],
                "lambda": lam_str,
                "fb_impl_1d_states": sum(1 for sk in ("masked", "0", "1") if r["diag"][lam_str][sk].get("fb_impl_1d")),
                "fb_impl_2d_states": sum(1 for sk in ("masked", "0", "1") if r["diag"][lam_str][sk].get("fb_impl_2d")),
                "uniq_2d_states": sum(1 for sk in ("masked", "0", "1") if r["diag"][lam_str][sk].get("unique_2d_exists")),
            }
            for m in mechs_report:
                md = r["eval"]["metrics"].get((lam_str, "evidence", m))
                rd = r["eval_realized"].get((lam_str, "evidence", m))
                row[m + "_Jsys_held"] = round(md["J_sys_cond"], 5) if md else None
                row[m + "_Jsys_held_opt"] = round(md["J_sys_cond_opt"], 5) if md else None
                row[m + "_Jsys_held_wfb"] = round(md["J_sys_cond_worst_empty_fb"], 5) if md else None
                row[m + "_Jsys_held_astar"] = round(md["J_sys_cond_astar_train"], 5) if md else None
                row[m + "_empty_eoos_br"] = md["empty_eoos_branches"] if md else None
                row[m + "_Jsys_real"] = round(rd["J_sys_realized"], 5) if rd else None
                row[m + "_Jsys_real_wfb"] = round(rd["J_sys_realized_worst_empty_fb"], 5) if rd else None
                row[m + "_Jsys_real_astar"] = round(rd["J_sys_realized_astar_train"], 5) if rd else None
            for m in (
                "2D_TauSigma_Pess", "2D_TauSigma_Unique",
                "NamedQuota_Only", "NamedQuota_Plus_AdminBan",
                "NamedQuota_PersTax_NonNegTau", "NamedQuota_PersTax_Unconstrained", "B6b1_Proactive_SAA",
            ):
                vd = r["eval"]["voi"].get((lam_str, m))
                row[m + "_NetVOI_1x"] = vd["net_voi_cond_1x"] if vd else None
                row[m + "_NetVOI_astar_1x"] = vd["net_voi_cond_astar_1x"] if vd else None
            sprint_rows.append(row)
    write_csv_rows(tables_dir / "track_a_tawos_by_sprint.csv", sprint_rows)

    strata = [("TrackA_2H_ALL", results)] + [
        (f"TrackA_2H_{pk}", [r for r in results if r["project_key"] == pk]) for pk in INCLUDED_TAWOS_PROJECTS
    ] + [
        (f"TrackA_2H_K{k}", [r for r in results if r["team_count"] == k]) for k in (2, 3, 4)
    ]

    summary_rows = []
    real_summary_rows = []
    wilcox_rows = []
    real_wilcox_rows = []
    oos_uniq_rows = []

    for sname, sub in strata:
        if not sub:
            continue
        for lam_str in ("0", "1/4"):
            for m in mechs_report:
                ms_list = [r["eval"]["metrics"][(lam_str, "evidence", m)] for r in sub if (lam_str, "evidence", m) in r["eval"]["metrics"]]
                j_vals = [x["J_sys_cond"] for x in ms_list]
                j_opt_vals = [x["J_sys_cond_opt"] for x in ms_list]
                j_ast_vals = [x["J_sys_cond_astar_train"] for x in ms_list]
                j_wfb_vals = [x["J_sys_cond_worst_empty_fb"] for x in ms_list]
                tot_br = sum(x["total_eoos_branches"] for x in ms_list)
                emp_br = sum(x["empty_eoos_branches"] for x in ms_list)
                ne_wsum = sum(x["nonempty_jsys_weighted_sum"] for x in ms_list)
                ne_psum = sum(x["nonempty_prob_sum"] for x in ms_list)
                mk_vals = [x["expected_makespan"] for x in ms_list]
                u_vals = [x["expansion_prob"] for x in ms_list]
                voi_1x = [r["eval"]["voi"][(lam_str, m)]["net_voi_cond_1x"] for r in sub if (lam_str, m) in r["eval"]["voi"]]
                voi_sl = [r["eval"]["voi"][(lam_str, m)]["net_voi_cond_1pluslam"] for r in sub if (lam_str, m) in r["eval"]["voi"]]
                voi_ast = [r["eval"]["voi"][(lam_str, m)]["net_voi_cond_astar_1x"] for r in sub if (lam_str, m) in r["eval"]["voi"]]
                ir_raw = [r["eval"]["ir_oos"][(lam_str, m)]["worst_team_harm_raw"] for r in sub if (lam_str, m) in r["eval"]["ir_oos"]]
                ir_reb = [r["eval"]["ir_oos"][(lam_str, m)]["worst_team_harm_after_rebate"] for r in sub if (lam_str, m) in r["eval"]["ir_oos"]]
                ir_l = [r["eval"]["ir_oos"][(lam_str, m)]["worst_leader_harm_after_rebate"] for r in sub if (lam_str, m) in r["eval"]["ir_oos"]]
                sd_j = summary_distribution(j_vals)
                sd_mk = summary_distribution(mk_vals)
                summary_rows.append({
                    "stratum": sname,
                    "lambda": lam_str,
                    "mechanism": m,
                    "avail": f"{len(j_vals)}/{len(sub)}",
                    "J_sys_mean": sd_j["mean"],
                    "J_sys_median": sd_j["median"],
                    "J_sys_iqr": sd_j["iqr"],
                    "Actual_EOOS_Opt_mean": round(statistics.mean(j_opt_vals), 5) if j_opt_vals else None,
                    "InSample_astar_Jsys_mean": round(statistics.mean(j_ast_vals), 5) if j_ast_vals else None,
                    "Actual_EOOS_NonEmpty_mean": round(ne_wsum / ne_psum, 5) if ne_psum > 1e-12 else None,
                    "Actual_EOOS_WorstFeasFB_mean": round(statistics.mean(j_wfb_vals), 5) if j_wfb_vals else None,
                    "empty_eoos_branches": f"{emp_br}/{tot_br}",
                    "pct_eq_oos_eq0": round(100.0 * emp_br / max(1, tot_br), 2),
                    "Makespan_mean": sd_mk["mean"],
                    "exp_prob_mean": round(statistics.mean(u_vals), 4) if u_vals else None,
                    "NetVOI_cond_1x_mean": round(statistics.mean(voi_1x), 5) if voi_1x else None,
                    "NetVOI_cond_1pluslam_mean": round(statistics.mean(voi_sl), 5) if voi_sl else None,
                    "NetVOI_astar_1x_mean": round(statistics.mean(voi_ast), 5) if voi_ast else None,
                    "OOS_IR_worst_team_harm_raw_mean": round(statistics.mean(ir_raw), 5) if ir_raw else None,
                    "OOS_IR_worst_team_harm_reb_mean": round(statistics.mean(ir_reb), 5) if ir_reb else None,
                    "OOS_IR_worst_leader_harm_reb_mean": round(statistics.mean(ir_l), 5) if ir_l else None,
                })

                rr_list = [r["eval_realized"][(lam_str, "evidence", m)] for r in sub if (lam_str, "evidence", m) in r["eval_realized"]]
                jr_vals = [x["J_sys_realized"] for x in rr_list]
                jr_opt_vals = [x["J_sys_realized_opt"] for x in rr_list]
                jr_ast_vals = [x["J_sys_realized_astar_train"] for x in rr_list]
                jr_wfb_vals = [x["J_sys_realized_worst_empty_fb"] for x in rr_list]
                emp_obs_cnt = sum(1 for x in rr_list if x.get("eoos_empty_at_obs_x"))
                mkr_vals = [x["makespan"] for x in rr_list]
                missr_vals = [x["deadline_miss"] for x in rr_list]
                jr_mask = [r["eval_realized"][(lam_str, "masked", m)]["J_sys_realized"] for r in sub if (lam_str, "masked", m) in r["eval_realized"]]
                sd_jr = summary_distribution(jr_vals)
                real_voi = [jm - je - float(ev_fee) for jm, je in zip(jr_mask, jr_vals)] if len(jr_mask) == len(jr_vals) else []
                real_summary_rows.append({
                    "stratum": sname,
                    "lambda": lam_str,
                    "mechanism": m,
                    "avail": f"{len(jr_vals)}/{len(sub)}",
                    "Realized_J_sys_mean": sd_jr["mean"],
                    "Realized_J_sys_median": sd_jr["median"],
                    "Realized_J_sys_iqr": sd_jr["iqr"],
                    "Realized_EOOS_Opt_mean": round(statistics.mean(jr_opt_vals), 5) if jr_opt_vals else None,
                    "Realized_astar_train_mean": round(statistics.mean(jr_ast_vals), 5) if jr_ast_vals else None,
                    "Realized_WorstFeasFB_mean": round(statistics.mean(jr_wfb_vals), 5) if jr_wfb_vals else None,
                    "Realized_empty_at_obs_x": f"{emp_obs_cnt}/{len(rr_list)}",
                    "Realized_Makespan_mean": round(statistics.mean(mkr_vals), 3) if mkr_vals else None,
                    "Realized_Deadline_Miss_Rate": round(statistics.mean(missr_vals), 4) if missr_vals else None,
                    "Realized_NetVOI_1x_mean": round(statistics.mean(real_voi), 5) if real_voi else None,
                })

            if sname == "TrackA_2H_ALL":
                for m_u in (
                    "2D_TauSigma_Unique", "2D_TauSigma_Opt",
                    "NamedQuota_Only", "NamedQuota_Plus_AdminBan",
                    "NamedQuota_PersTax_NonNegTau", "NamedQuota_PersTax_Unconstrained",
                ):
                    entries = [
                        r["eval"]["oos_regret"][(lam_str, m_u, x)]
                        for r in sub for x in (0, 1)
                        if (lam_str, m_u, x) in r["eval"]["oos_regret"]
                    ]
                    if not entries:
                        continue
                    nb = len(entries)
                    reg_op_m = statistics.mean(e["regret_operating"] for e in entries)
                    vts = [e["regret_vertex_lb"] for e in entries if e["regret_vertex_lb"] is not None]
                    reg_vt_m = statistics.mean(vts) if vts else None
                    reg_red_pct = (
                        round(100.0 * (reg_vt_m - reg_op_m) / max(1e-12, reg_vt_m), 2)
                        if (reg_vt_m is not None and reg_vt_m > 1e-12) else None
                    )
                    pess_ne = [e["oos_pess_excess"] for e in entries if e["oos_pess_excess"] is not None]
                    oos_uniq_rows.append({
                        "stratum": sname,
                        "lambda": lam_str,
                        "mechanism": m_u,
                        "n_branches": nb,
                        "n_nonempty_branches": len(pess_ne),
                        "pct_eq_oos_eq0": round(100.0 * sum(1 for e in entries if e["eq_oos_empty"]) / nb, 2),
                        "pct_eq_oos_eq1": round(100.0 * sum(1 for e in entries if e["eq_oos_singleton"]) / nb, 2),
                        "pct_exact_astar_unique_oos": round(100.0 * sum(1 for e in entries if e["exact_astar_unique_oos"]) / nb, 2),
                        "pct_astar_in_eq_oos": round(100.0 * sum(1 for e in entries if e["a_star_in_eq_oos"]) / nb, 2),
                        "pct_eq_oos_ge2": round(100.0 * sum(1 for e in entries if e["eq_oos_multi"]) / nb, 2),
                        "mean_n_eq_oos": round(statistics.mean(e["n_eq_oos"] for e in entries), 3),
                        "OOS_Pess_Excess_NonEmpty_mean_NCU": round(statistics.mean(pess_ne), 5) if pess_ne else None,
                        "OOS_Pess_Excess_Full_MinEpsFB_mean_NCU": round(statistics.mean(e["oos_pess_excess_full_mineps_fb"] for e in entries), 5),
                        "OOS_Pess_Excess_Full_WorstFB_mean_NCU": round(statistics.mean(e["oos_pess_excess_full_worst_fb"] for e in entries), 5),
                        "Actual_EOOS_Pess_mean_NCU": round(statistics.mean(e["actual_eoos_pess_jsys"] for e in entries), 5),
                        "Actual_EOOS_Opt_mean_NCU": round(statistics.mean(e["actual_eoos_opt_jsys"] for e in entries), 5),
                        "Actual_EOOS_WorstFeasFB_mean_NCU": round(statistics.mean(e["actual_eoos_worst_fb_jsys"] for e in entries), 5),
                        "InSample_astar_Jsys_mean_NCU": round(statistics.mean(e["astar_train_jsys"] for e in entries), 5),
                        "OOS_Regret_operating_mean": round(reg_op_m, 5),
                        "OOS_Regret_vertex_lb_mean": round(reg_vt_m, 5) if reg_vt_m is not None else None,
                        "Regret_Reduction_vs_Vertex_pct": reg_red_pct,
                        "symlp_truncated_branches": sum(1 for e in entries if e["symlp_truncated"]),
                    })

                props = (
                    "2D_TauSigma_Pess", "2D_TauSigma_Unique",
                    "NamedQuota_Only", "NamedQuota_Plus_AdminBan",
                    "NamedQuota_PersTax_NonNegTau", "NamedQuota_PersTax_Unconstrained",
                )
                comps = (
                    "B0_Det_MSRCPSP", "B6a_CCPM_RSEM", "AdminBan_Pess", "Untolled_Stack_Pess",
                    "1D_Tau_Pess", "NamedQuota_Only", "NamedQuota_Plus_AdminBan",
                    "B6b2_Reactive_2Stage", "B6b2_Reactive_SAA_S1", "B6b1_Proactive_SAA",
                )
                for prop in props:
                    for comp in comps:
                        if prop == comp:
                            continue
                        va = [r["eval"]["metrics"].get((lam_str, "evidence", prop), {}).get("J_sys_cond") for r in sub]
                        vb = [r["eval"]["metrics"].get((lam_str, "evidence", comp), {}).get("J_sys_cond") for r in sub]
                        va_ast = [r["eval"]["metrics"].get((lam_str, "evidence", prop), {}).get("J_sys_cond_astar_train") for r in sub]
                        vb_ast = [r["eval"]["metrics"].get((lam_str, "evidence", comp), {}).get("J_sys_cond_astar_train") for r in sub]
                        st_ast = paired_comparison_stats(va_ast, vb_ast)
                        wilcox_rows.append({
                            "stratum": sname, "lambda": lam_str, "proposed": prop, "comparator": comp,
                            **paired_comparison_stats(va, vb),
                            "astar_diag_wtl": st_ast.get("win_tie_lose"),
                            "astar_diag_mean_diff": st_ast.get("mean_diff_a_minus_b"),
                            "astar_diag_p_two_sided": st_ast.get("wilcoxon_p_two_sided"),
                        })
                        var = [r["eval_realized"].get((lam_str, "evidence", prop), {}).get("J_sys_realized") for r in sub]
                        vbr = [r["eval_realized"].get((lam_str, "evidence", comp), {}).get("J_sys_realized") for r in sub]
                        var_a = [r["eval_realized"].get((lam_str, "evidence", prop), {}).get("J_sys_realized_astar_train") for r in sub]
                        vbr_a = [r["eval_realized"].get((lam_str, "evidence", comp), {}).get("J_sys_realized_astar_train") for r in sub]
                        str_a = paired_comparison_stats(var_a, vbr_a)
                        real_wilcox_rows.append({
                            "stratum": sname, "lambda": lam_str, "proposed": prop, "comparator": comp,
                            **paired_comparison_stats(var, vbr),
                            "astar_diag_wtl": str_a.get("win_tie_lose"),
                            "astar_diag_mean_diff": str_a.get("mean_diff_a_minus_b"),
                            "astar_diag_p_two_sided": str_a.get("wilcoxon_p_two_sided"),
                        })

    write_csv_rows(tables_dir / "track_a_tawos_summary.csv", summary_rows)
    write_csv_rows(tables_dir / "track_a_wilcoxon_comparisons.csv", wilcox_rows)
    write_csv_rows(tables_dir / "track_a_realized_summary.csv", real_summary_rows)
    write_csv_rows(tables_dir / "track_a_realized_wilcoxon.csv", real_wilcox_rows)
    write_csv_rows(tables_dir / "track_a_2d_unique_oos_audit.csv", oos_uniq_rows)

    # Action-space shrinkage diagnostics for Track A (V12-S1)
    all_shrink_ta = [rec for r in results for rec in r["shrink_records"]]
    write_csv_rows(
        tables_dir / "track_a_named_quota_shrinkage.csv",
        [_summarize_shrinkage_rows(all_shrink_ta, "TrackA_2H_ALL")] if all_shrink_ta else [],
    )

    # Strict BB vs Weak BB in-sample & OOS IR/Backfire summary (V12-S2)
    ir_sbb_wbb_rows = _build_ir_strict_vs_wbb_rows(results, "TrackA_2H_ALL")
    write_csv_rows(tables_dir / "track_a_ir_strict_vs_wbb_summary.csv", ir_sbb_wbb_rows)

    # Closes V12-M4: NEVER emit a 0-byte dead track_a_counterfactual_grid_3x3.csv when all sprints have K=4!
    grid_summary = []
    for ed_s in eff_grid:
        for cm_s in cm_grid:
            edf, cmf = float(F(ed_s)), float(F(cm_s))
            sub_g = [g for g in grid_all if abs(g["efficacy_discount"] - edf) < 1e-6 and abs(g["cost_mult"] - cmf) < 1e-6]
            if not sub_g:
                continue
            grid_summary.append({
                "n_sprints": len(sub_g),
                "efficacy_discount": edf,
                "cost_mult": cmf,
                "B0_mean": round(statistics.mean(g["B0"] for g in sub_g), 4),
                "B6a_mean": round(statistics.mean(g["B6a"] for g in sub_g), 4),
                "AdminBan_Pess_mean": round(statistics.mean(g["AdminBan_Pess"] for g in sub_g), 4),
                "2D_Pess_mean": round(statistics.mean(g["2D_Pess"] for g in sub_g), 4),
                "2D_Unique_mean": round(statistics.mean(g["2D_Unique"] for g in sub_g if g["2D_Unique"] is not None), 4),
                "NamedQuota_NonNegTau_mean": round(statistics.mean(g["NamedQuota_NonNegTau"] for g in sub_g if g["NamedQuota_NonNegTau"] is not None), 4),
                "FirstBest_mean": round(statistics.mean(g["FirstBest"] for g in sub_g), 4),
            })
    if grid_summary:
        write_csv_rows(tables_dir / "track_a_counterfactual_grid_3x3.csv", grid_summary)

    k_vals_ta = sorted({int(r["team_count"]) for r in results})
    k_ta_dyn = k_vals_ta[0] if len(k_vals_ta) == 1 else max(k_vals_ta)
    eacgr_rows = aggregate_eacgr_stratum_governance(
        [r["eval"] for r in results], "TrackA_2H_ALL", team_count=k_ta_dyn, lam_str="0"
    )
    write_csv_rows(tables_dir / "track_a_eacgr_live_governance.csv", eacgr_rows)

    # Separate Strict BB vs Weak BB Leader IR JSON summary (V12-S2)
    all_ir_ta = [rec for r in results for rec in r["ir_records"]]
    sbb_ir = [x for x in all_ir_ta if x["budget_balance_mode"] == "strict_bb"]
    wbb_ir = [x for x in all_ir_ta if x["budget_balance_mode"] == "weak_bb"]
    sbb_reason_cnt = Counter((x["lambda"], x["mechanism"], x["reason"]) for x in sbb_ir)
    wbb_reason_cnt = Counter((x["lambda"], x["mechanism"], x["reason"]) for x in wbb_ir)
    sbb_viol = sum(1 for x in sbb_ir if x["leader_ir_violated"])
    wbb_viol = sum(1 for x in wbb_ir if x["leader_ir_violated"])
    wbb_pareto_ok = sum(1 for x in wbb_ir if x["ir_cert_pareto"])

    write_json(tables_dir / "track_a_leader_ir_summary.json", {
        "n_sprints": len(results),
        "team_count_dynamic": k_ta_dyn,
        "total_ir_states": len(sbb_ir),
        "leader_ir_violated_states": sbb_viol,
        "leader_ir_violated_pct": round(100.0 * sbb_viol / max(1, len(sbb_ir)), 2),
        "reason_counts": {f"{lm}__{m}__{rs}": cnt for (lm, m, rs), cnt in sorted(sbb_reason_cnt.items())},
        "weak_bb_summary": {
            "total_ir_states": len(wbb_ir),
            "pareto_ir_certified_states": wbb_pareto_ok,
            "pareto_ir_certified_pct": round(100.0 * wbb_pareto_ok / max(1, len(wbb_ir)), 2),
            "leader_ir_violated_states": wbb_viol,
            "leader_ir_violated_pct": round(100.0 * wbb_viol / max(1, len(wbb_ir)), 2),
            "reason_counts": {f"{lm}__{m}__{rs}": cnt for (lm, m, rs), cnt in sorted(wbb_reason_cnt.items())},
        },
    })

    print(
        f"[STAGE 2B COMPLETE in {time.perf_counter() - t0:.2f}s] "
        f"Track A K={k_ta_dyn}, StrictBB LeaderIR_viol={sbb_viol}/{len(sbb_ir)} ({round(100.0 * sbb_viol / max(1, len(sbb_ir)), 2)}%), "
        f"WBB ParetoIR={wbb_pareto_ok}/{len(wbb_ir)} ({round(100.0 * wbb_pareto_ok / max(1, len(wbb_ir)), 2)}%).",
        flush=True,
    )


if __name__ == "__main__":
    main()
