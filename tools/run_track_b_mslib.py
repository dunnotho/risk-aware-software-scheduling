# redo/baseline/versions/v1_3/tools/run_track_b_mslib.py
"""
Stage 3A Runner — Track B: MSLIB v2.2 Clean Benchmark (v1.3 Journal-Grade Release):
  - Closes V12-S1: runs `NamedQuota_Only` and `NamedQuota_Plus_AdminBan` across Tight, Calibrated, and Holdout
    with full Actual_EOOS Pess/Opt/WorstFeasFB + Wilcoxon + action-space shrinkage CSV (`track_b_named_quota_shrinkage.csv`).
  - Closes V12-S2: runs `NamedQuota_PersTax_NonNegTau_WBB_IR` (Weak BB) alongside Strict BB IR mechanisms across
    Tight, Calibrated, and Holdout; exports `track_b_ir_strict_vs_wbb_summary.csv` and `track_b_holdout_set1_15_28_voi_and_ir_audit.csv`.
  - Closes V12-S4: exports `Actual_EOOS_WorstFeasFB_mean_NCU` in all OOS uniqueness CSVs and programmatic
    dissection of NamedQuota's empty E_OOS branch(es) (`named_quota_empty_eoos_dissection`) in headline JSON.
  - Closes V12-M2: adds early-return `--governed-charter` guards for `track_b_calibrated` & `holdout_set1_15_28`
    and optional `--governed-out-dir` flag for strictly Zero-Mutation CLI verification.

Executed strictly via `research_tools/run_audited.py --timeout 1200 --workers 6`.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
import ctypes
from fractions import Fraction as F
import os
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
    read_csv_rows,
    read_json,
    summary_distribution,
    write_csv_rows,
    write_json,
    write_jsonl,
)
from src.eacgr_live_gate import (
    assert_rebate_permission_compliance,
    canonical_governance_charters,
    plan_governed_solver_groups,
)
from src.evaluator_v13 import (
    aggregate_eacgr_stratum_governance,
    evaluate_project_on_truth,
)
from src.mslib_clean_adapter import (
    CleanScheduleBank,
    build_clean_mslib_context,
    load_mslib_parsed,
    mslib5_filename_for_id,
)
from src.solver_2d_chebyshev import solve_1d_and_2d_pricing
from src.solver_named_quota import solve_named_quota_perstax
from src.tawos_tier1_pipeline import (
    build_empirical_cond_bank,
    laws_from_cond_bank,
    posterior_weights_for_signal,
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

MECHS_ORDER = [
    "B0_Det_MSRCPSP",
    "B6a_CCPM_RSEM",
    "Untolled_GNE_u0_Opt",
    "Untolled_GNE_u0_Pess",
    "Untolled_Stack_Opt",
    "Untolled_Stack_Pess",
    "MinEps_GNE_Lex",
    "MinEps_GNE_Opt",
    "Stackelberg_MinEps_Opt",
    "AdminBan_Opt",
    "AdminBan_Pess",
    "AdminBan_Unique",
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

IR_MECHS_TRACKED = (
    "2D_TauSigma_Unique_IR",
    "NamedQuota_PersTax_NonNegTau_IR",
    "NamedQuota_PersTax_NonNegTau_WBB_IR",
    "NamedQuota_PersTax_Unconstrained_IR",
)


def solve_track_b_state_governed(
    c: dict,
    sched: CleanScheduleBank,
    pstats_by_state: dict,
    tvars_by_state: dict,
    weights_map: dict,
    cbank_dec: dict,
    lam_str: str,
    fee: F,
    symlp_max_cells: int,
    nd_s2: int,
    governed_charter: str = "audit_all",
    shared_d2_cache: dict = None,
) -> tuple:
    """
    Live Pre-Solver EACGR Gate Dispatcher for Track B (v1.3):
      - Under `--governed-charter <C1..C5|C3b>`, calls `plan_governed_solver_groups` BEFORE solving,
        genuinely skips prohibited/abstained solver groups, records `solver_calls_executed` and
        `solver_calls_skipped`, and returns strictly `allowed_mechanisms`.
    """
    k_teams = int(c["team_count"])
    lam = F(lam_str)
    solver_calls_executed = Counter()
    solver_calls_skipped = Counter()

    if governed_charter == "audit_all":
        sg = {
            "run_centralized": True,
            "run_gne_baselines": True,
            "run_pricing_1d_2d": True,
            "run_named_quota": True,
            "run_b6b2": True,
        }
        allowed_set = None
    else:
        charters = canonical_governance_charters(team_count=k_teams)
        if governed_charter not in charters:
            raise ValueError(f"Unknown governed charter: {governed_charter}")
        gov_plan = plan_governed_solver_groups(charters[governed_charter], team_count=k_teams)
        sg = dict(gov_plan["solver_groups"])
        allowed_set = set(gov_plan["allowed_mechanisms"])

    dec_by_state = {}
    diag_by_state = {}
    cvar_ir_records = []
    shrink_records = []
    cp_l1_diffs = []
    neg_tau_uncon_count = 0

    for sk in ("masked", "0", "1"):
        w0, w1 = weights_map[sk]
        ps = pstats_by_state[sk]
        tv = tvars_by_state[sk]
        merged = {}
        diag_sk = {}
        ref = {"jt_phys": None, "j_sys": None, "leader_rho": None}

        if sg["run_centralized"] or sg["run_gne_baselines"]:
            b_out = solve_external_and_trivial_baselines(
                c, ps, tv, sched.feas, sched.feas_sets, lam, fee,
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
            if "MinEps_GNE_Opt" in b_out["mechanisms"] and b_out["mechanisms"]["MinEps_GNE_Opt"]["status"] == "OK":
                diag_sk["mineps_max_u0"] = float(b_out["mechanisms"]["MinEps_GNE_Opt"]["eps_max"])
                diag_sk["mineps_vni_u0"] = float(b_out["mechanisms"]["MinEps_GNE_Opt"]["v_ni"])
        else:
            solver_calls_skipped["centralized"] += 1
            solver_calls_skipped["gne_baselines"] += 1

        if sg["run_pricing_1d_2d"]:
            p_out = solve_1d_and_2d_pricing(
                c, ps, sched.feas, sched.feas_sets, lam, fee,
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
                c, ps, sched.feas, lam, fee,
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
                cvar_ir_records.append({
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
        if nq_nn.get("status") == "OK":
            if "clarke_pivot_coherent_diagnostic" in nq_nn:
                trs = nq_nn["transfers"]
                cps = nq_nn["clarke_pivot_coherent_diagnostic"]
                cp_l1_diffs.append((lam_str, float(sum(abs(F(a) - F(b)) for a, b in zip(trs, cps)))))
            if "subgame_shrinkage_diag" in nq_nn:
                shrink_records.append({
                    "lambda": lam_str,
                    "state": sk,
                    "team_count": k_teams,
                    **nq_nn["subgame_shrinkage_diag"],
                })
        nq_uc = merged.get("NamedQuota_PersTax_Unconstrained", {})
        if nq_uc.get("status") == "OK" and nq_uc.get("has_neg_tau_subsidy"):
            neg_tau_uncon_count += 1

    b6b2_q = None
    b6b2_saa = None
    if sg["run_b6b2"]:
        b6b2_q = solve_b6b2_reactive_2stage_policy(
            c, cbank_dec, weights_map["masked"], {"0": weights_map["0"], "1": weights_map["1"]},
            sched.feas, lam, fee, efficacy_discount=F(1),
            stage1_mode="quantile", pstats_by_state=pstats_by_state,
            n_draws_s2=nd_s2, dispatch_2stage_cache=shared_d2_cache,
        )
        b6b2_saa = solve_b6b2_reactive_2stage_policy(
            c, cbank_dec, weights_map["masked"], {"0": weights_map["0"], "1": weights_map["1"]},
            sched.feas, lam, fee, efficacy_discount=F(1),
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
    return dec_by_state, b6b2_q, b6b2_saa, diag_by_state, cvar_ir_records, shrink_records, cp_l1_diffs, neg_tau_uncon_count, gate_receipt


def _solve_and_eval_track_b_worker(bundle):
    """Solve & evaluate one Track B MSLIB project on Heldout Empirical (+ optional Lognormal) truth."""
    (
        c_in,
        bridge_dec,
        bridge_truth,
        eval_seeds,
        ev_fee,
        fee_mode,
        run_lognormal,
        compute_uniqueness,
        shared_cfg,
        governed_charter,
    ) = bundle
    t0 = time.perf_counter()
    c = dict(c_in)
    bpid = c["base_project_id"]
    prior_z = [F(v) for v in bridge_dec["prior_z"]]
    chan = [F(v) for v in bridge_dec["signal_channel_p_x1_given_z"]]

    cbank_dec = build_empirical_cond_bank(
        c["groups"], bridge_dec["pools"], int(c["mc_draws"]), int(c["mc_seed"]), bpid, mode="empirical_bootstrap"
    )
    sched = CleanScheduleBank(c, cbank_dec, efficacy_discount=F(1))
    weights_map = {
        "masked": posterior_weights_for_signal(prior_z, chan, None),
        "0": posterior_weights_for_signal(prior_z, chan, 0),
        "1": posterior_weights_for_signal(prior_z, chan, 1),
    }
    pstats_by_state = {sk: sched.stats_for_weights(w0, w1) for sk, (w0, w1) in weights_map.items()}
    tvars_by_state = {sk: sched.task_duration_variances(w0, w1) for sk, (w0, w1) in weights_map.items()}

    # Leak-free fee determination (Regime B reads ONLY masked training-bank B0_train!)
    b0_train_mean = float(pstats_by_state["masked"][tuple(0 for _ in range(int(c["team_count"])))]["total"]["mean"])
    if fee_mode == "20pct_b0_train":
        fee_frac = F(shared_cfg["calibrated_regime"]["expansion_fee_train_frac"])
        fee = F(max(1, int(round(float(fee_frac) * b0_train_mean * 4.0))), 4)
        c["expansion_fee"] = str(fee)
    else:
        fee = F(c["expansion_fee"])

    nd_s2 = (
        int(shared_cfg["b6b2_stage2_unbiased_draws_large"])
        if (int(c["real_task_count"]) >= 90 or int(c["workforce_count"]) >= 40)
        else int(shared_cfg["b6b2_stage2_unbiased_draws"])
    )
    symlp_max_cells = int(shared_cfg["symlp_max_cells_k_le_4"])

    decisions_by_lam = {}
    b6b2_by_lam = {}
    b6b2_saa_by_lam = {}
    diag_by_lam = {}
    shared_d2_cache = {}
    cvar_ir_records = []
    shrink_records = []
    cp_l1_diffs = []
    neg_tau_uncon_count = 0
    gate_receipts = {}

    for lam_str in ("0", "1/4"):
        d_st, bq, bs, dg_st, ir_r, sh_r, cp_d, neg_cnt, g_rcpt = solve_track_b_state_governed(
            c, sched, pstats_by_state, tvars_by_state, weights_map, cbank_dec,
            lam_str, fee, symlp_max_cells, nd_s2,
            governed_charter=governed_charter, shared_d2_cache=shared_d2_cache,
        )
        decisions_by_lam[lam_str] = d_st
        if bq is not None:
            b6b2_by_lam[lam_str] = bq
        if bs is not None:
            b6b2_saa_by_lam[lam_str] = bs
        diag_by_lam[lam_str] = dg_st
        cvar_ir_records.extend(ir_r)
        shrink_records.extend(sh_r)
        cp_l1_diffs.extend(cp_d)
        neg_tau_uncon_count += neg_cnt
        gate_receipts[lam_str] = g_rcpt

    def _build_pooled_truth(mode_name):
        bks = [
            build_empirical_cond_bank(c["groups"], bridge_truth["pools"], 64, int(sd), f"{bpid}_{mode_name}_b{bi}", mode=mode_name)
            for bi, sd in enumerate(eval_seeds)
        ]
        pooled = {}
        for z in (0, 1):
            acc = defaultdict(lambda: F(0))
            for bk in bks:
                for y, py in bk[z]:
                    acc[y] += py / F(len(bks))
            pooled[z] = sorted(acc.items())
        return laws_from_cond_bank(pooled, prior_z, chan)

    laws_emp = _build_pooled_truth("empirical_bootstrap")
    ev_sig_cache = {}
    ev_b2_cache = {}
    ev_emp = evaluate_project_on_truth(
        c, decisions_by_lam, b6b2_by_lam, laws_emp, ev_fee,
        compute_oos_regret=(governed_charter == "audit_all"),
        compute_oos_uniqueness=(compute_uniqueness and governed_charter == "audit_all"),
        shared_eval_sig_cache=ev_sig_cache,
        shared_b6b2_cache=ev_b2_cache,
        run_eacgr=(governed_charter == "audit_all"),
        b6b2_saa_by_lam=b6b2_saa_by_lam,
    )

    ev_ln = None
    if run_lognormal and governed_charter == "audit_all":
        laws_ln = _build_pooled_truth("lognormal_continuous")
        ev_ln = evaluate_project_on_truth(
            c, {"0": decisions_by_lam["0"]}, {"0": b6b2_by_lam["0"]}, laws_ln, ev_fee,
            compute_oos_regret=False, compute_oos_uniqueness=False,
            shared_eval_sig_cache=ev_sig_cache, shared_b6b2_cache=ev_b2_cache,
            run_eacgr=False, b6b2_saa_by_lam={"0": b6b2_saa_by_lam["0"]},
        )

    return {
        "project_id": c["project_id"],
        "base_project_id": bpid,
        "subset_tag": c["subset_tag"],
        "n_tasks": c["real_task_count"],
        "workforce": c["workforce_count"],
        "skill_levels": c["skill_levels"],
        "CP": c["cp_makespan"],
        "det_mk": c["det_dynamic_makespan"],
        "det_dyn_eq_cp": bool(c.get("det_dyn_eq_cp", c["det_dynamic_makespan"] == c["cp_makespan"])),
        "b0_train_mean": round(b0_train_mean, 4),
        "expansion_fee": float(fee),
        "ledger": sched.ledger,
        "diag": diag_by_lam,
        "cvar_ir_records": cvar_ir_records,
        "shrink_records": shrink_records,
        "cp_l1_diffs": cp_l1_diffs,
        "neg_tau_uncon_count": neg_tau_uncon_count,
        "gate_receipts": gate_receipts,
        "eval_emp": ev_emp,
        "eval_ln": ev_ln,
        "wall_s": round(time.perf_counter() - t0, 2),
    }


def _run_live_governed_proof_track_b(c_sample: dict, bridge_dec: dict, shared_cfg: dict) -> dict:
    """Execute live pre-solver EACGR gate across C1..C5+C3b on a real Track B project (K=3)."""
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
        _, _, _, _, _, _, _, _, rcpt = solve_track_b_state_governed(
            c_sample, sched, pstats_by_state, tvars_by_state, weights_map, cbank_dec,
            "0", fee, int(shared_cfg["symlp_max_cells_k_le_4"]), 16,
            governed_charter=cid, shared_d2_cache={},
        )
        proofs[cid] = rcpt
    return {
        "runner": "tools/run_track_b_mslib.py",
        "sample_project_id": c_sample["base_project_id"],
        "team_count": int(c_sample["team_count"]),
        "by_charter": proofs,
    }


def _process_rss_mb() -> tuple:
    if os.name == "nt":
        class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("cb", ctypes.c_ulong),
                ("PageFaultCount", ctypes.c_ulong),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]
        k32 = ctypes.windll.kernel32
        k32.GetCurrentProcess.restype = ctypes.c_void_p
        psapi = ctypes.windll.psapi
        psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong]
        pmc = PROCESS_MEMORY_COUNTERS()
        pmc.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)
        if psapi.GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb):
            return round(pmc.WorkingSetSize / (1024.0 * 1024.0), 2), round(pmc.PeakWorkingSetSize / (1024.0 * 1024.0), 2)
        return 0.0, 0.0
    import resource
    pk = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0, 2)
    return pk, pk


def _scalability_worker(bundle):
    """Gate 4 Scalability Worker (K in {2,3,4,5}, n <= 207) with safe K=5 SymLP fallback & symlp_truncated logging."""
    zname, fname, bpid, subset_tag, k_teams, shared_cfg, bridge_dec, mc_seed = bundle
    t_total = time.perf_counter()

    parsed = load_mslib_parsed(zname, fname)
    mc_use = 128 if k_teams <= 4 else (64 if parsed["real_tasks"] < 100 else 32)
    c = build_clean_mslib_context(bpid, parsed, subset_tag, shared_cfg, k_teams=k_teams, mc_seed=mc_seed)
    c["mc_draws"] = mc_use

    prior_z = [F(v) for v in bridge_dec["prior_z"]]
    chan = [F(v) for v in bridge_dec["signal_channel_p_x1_given_z"]]
    fee = F(c["expansion_fee"])
    w0, w1 = posterior_weights_for_signal(prior_z, chan, 1)

    cbank = build_empirical_cond_bank(c["groups"], bridge_dec["pools"], mc_use, mc_seed + k_teams, f"scale_{bpid}_K{k_teams}")
    t_pre0 = time.perf_counter()
    sched = CleanScheduleBank(c, cbank)
    pre_ms = (time.perf_counter() - t_pre0) * 1000.0
    rss_pre, pk_pre = _process_rss_mb()
    pstats = sched.stats_for_weights(w0, w1)
    tvars = sched.task_duration_variances(w0, w1)

    t_base0 = time.perf_counter()
    b_out = solve_external_and_trivial_baselines(c, pstats, tvars, sched.feas, sched.feas_sets, F(0), fee)
    base_ms = (time.perf_counter() - t_base0) * 1000.0
    ref = b_out["reference"]

    max_cells = int(shared_cfg["symlp_max_cells_k_ge_5"]) if k_teams >= 5 else int(shared_cfg["symlp_max_cells_k_le_4"])
    max_wall_s = float(shared_cfg["symlp_max_wall_s_k_ge_5"]) if k_teams >= 5 else 20.0

    t_2d0 = time.perf_counter()
    p_out = solve_1d_and_2d_pricing(
        c, pstats, sched.feas, sched.feas_sets, F(0), fee,
        ref["jt_phys"], ref["j_sys"], ref["leader_rho"],
        use_bbox_pruning=True, symlp_max_cells=max_cells, symlp_max_wall_s=max_wall_s,
    )
    s2d_ms = (time.perf_counter() - t_2d0) * 1000.0

    t_nq0 = time.perf_counter()
    v_out = solve_named_quota_perstax(
        c, pstats, sched.feas, F(0), fee,
        ref["jt_phys"], ref["j_sys"], ref["leader_rho"],
        sched=sched, w0=w0, w1=w1, solve_unconstrained_ablation=False,
    )
    nq_ms = (time.perf_counter() - t_nq0) * 1000.0

    rss_end, pk_end = _process_rss_mb()
    u2_rec = p_out["mechanisms"]["2D_TauSigma_Unique"]
    nq_rec = v_out["mechanisms"]["NamedQuota_PersTax_NonNegTau"]

    return {
        "project": bpid,
        "subset": subset_tag,
        "n_tasks": c["real_task_count"],
        "workforce": c["workforce_count"],
        "K_teams": k_teams,
        "cap_u0": c["cap_base"],
        "cap_u1": c["cap_base"] + c["cap_add"],
        "mc_draws": mc_use,
        "feasible_u0": sched.ledger["feasible_u0"],
        "feasible_u1": sched.ledger["feasible_u1"],
        "rcpsp_dispatches": sched.ledger["rcpsp_dispatches"],
        "cache_hit_pct": sched.ledger["cache_hit_pct"],
        "precompute_ms": round(pre_ms, 2),
        "baselines_ms": round(base_ms, 2),
        "solver_2d_ms": round(s2d_ms, 2),
        "solver_named_quota_ms": round(nq_ms, 2),
        "total_wall_ms": round((time.perf_counter() - t_total) * 1000.0, 2),
        "peak_mem_MB": round(max(rss_pre, rss_end), 2),
        "proc_highwater_MB": round(max(pk_pre, pk_end), 2),
        "2D_Unique_OK": u2_rec["status"] == "OK",
        "symlp_truncated": bool(p_out["diagnostics"].get("symlp_truncated", False)),
        "NamedQuota_NonNegTau_OK": nq_rec["status"] == "OK",
        "NamedQuota_NonNegTau_PoU": float(nq_rec["PoU_vs_FirstBest"]) if nq_rec["status"] == "OK" else None,
    }


def _summarize_shrinkage_rows(results: list, cohort_label: str) -> dict:
    recs = [rec for r in results for rec in r["shrink_records"]]
    n = len(recs)
    if n == 0:
        return {}
    cprofs = [r["contract_profs_count"] for r in recs]
    feas_u = [r["feas_u_count"] for r in recs]
    ratios = [100.0 * r["shrink_ratio"] for r in recs]
    n_sing = [r["n_singleton_teams"] for r in recs]
    max_tau = [r["max_tau"] for r in recs]
    max_sig = [r["max_sig"] for r in recs]
    max_tr = [r["max_abs_transfer"] for r in recs]
    return {
        "cohort": cohort_label,
        "team_count": recs[0]["team_count"],
        "n_states": n,
        "mean_contract_profs": round(float(np.mean(cprofs)), 2),
        "median_contract_profs": round(float(np.median(cprofs)), 1),
        "mean_feas_u": round(float(np.mean(feas_u)), 2),
        "mean_shrink_ratio_pct": round(float(np.mean(ratios)), 2),
        "pct_pure_singleton_contract_eq1": round(100.0 * sum(1 for x in cprofs if x == 1) / n, 2),
        "pct_ge1_singleton_team": round(100.0 * sum(1 for x in n_sing if x >= 1) / n, 2),
        "pct_ge2_singleton_teams": round(100.0 * sum(1 for x in n_sing if x >= 2) / n, 2),
        "mean_singleton_teams": round(float(np.mean(n_sing)), 3),
        "pct_action_has_beta_gt0": round(100.0 * sum(1 for r in recs if r["has_beta_gt0"]) / n, 2),
        "median_max_tau": round(float(np.median(max_tau)), 4),
        "p95_max_tau": round(float(np.percentile(max_tau, 95)), 4),
        "median_max_sig": round(float(np.median(max_sig)), 4),
        "p95_max_sig": round(float(np.percentile(max_sig, 95)), 4),
        "median_max_abs_transfer": round(float(np.median(max_tr)), 4),
        "p95_max_abs_transfer": round(float(np.percentile(max_tr, 95)), 4),
    }


def _upsert_csv_by_key(csv_path: Path, new_rows: list, key_cols: tuple) -> None:
    existing = read_csv_rows(csv_path) if csv_path.exists() else []
    new_keys = {tuple(str(r[k]) for k in key_cols) for r in new_rows}
    kept = [r for r in existing if tuple(str(r.get(k, "")) for k in key_cols) not in new_keys]
    write_csv_rows(csv_path, kept + new_rows)


def _build_ir_strict_vs_wbb_rows(results: list, cohort_label: str) -> list:
    rows = []
    n_proj = len(results)
    for lam_str in ("0", "1/4"):
        for m in IR_MECHS_TRACKED:
            ins = [rec for r in results for rec in r["cvar_ir_records"] if rec["lambda"] == lam_str and rec["mechanism"] == m]
            oos = [r["eval_emp"]["ir_oos"][(lam_str, m)] for r in results if (lam_str, m) in r["eval_emp"]["ir_oos"]]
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


def _collect_nq_empty_eoos_cases(results: list, cohort_label: str) -> list:
    """Programmatically dissect every empty E_OOS branch of NamedQuota_PersTax_NonNegTau (Closes V12-S4)."""
    cases = []
    for r in results:
        for lam_str in ("0", "1/4"):
            for x in (0, 1):
                entry = r["eval_emp"]["oos_regret"].get((lam_str, "NamedQuota_PersTax_NonNegTau", x))
                if entry and entry.get("eq_oos_empty"):
                    cases.append({
                        "cohort": cohort_label,
                        "project": r["base_project_id"],
                        "subset": r["subset_tag"],
                        "lambda": lam_str,
                        "x": x,
                        "u": entry["u"],
                        "a_star": entry["a_star"],
                        "q_caps": entry["q_caps"],
                        "contract_profs": entry["contract_profs_count"],
                        "tau_vec": entry["tau_vec"],
                        "sigma_vec": entry["sigma_vec"],
                        "a_pess_mineps": entry["a_pess"],
                        "a_worst_fb": entry["a_worst_fb"],
                        "min_eps_oos": round(entry["min_eps_oos"], 5),
                        "J_astar": round(entry["astar_train_jsys"], 4),
                        "J_mineps_pess": round(entry["actual_eoos_pess_jsys"], 4),
                        "J_worst_fb": round(entry["actual_eoos_worst_fb_jsys"], 4),
                        "delta_worst_minus_mineps": round(entry["actual_eoos_worst_fb_jsys"] - entry["actual_eoos_pess_jsys"], 4),
                    })
    return cases


OOS_AUDIT_MECHS = (
    # v1.3 audit set (order preserved for diffability)
    "2D_TauSigma_Unique", "2D_TauSigma_Opt",
    "NamedQuota_Only", "NamedQuota_Plus_AdminBan",
    "NamedQuota_PersTax_NonNegTau", "NamedQuota_PersTax_Unconstrained",
    # v1.4 X1b: self-enforcement diagnostics for every Stackelberg/administrative comparator
    "AdminBan_Opt", "AdminBan_Pess", "AdminBan_Unique",
    "Untolled_Stack_Opt", "Untolled_Stack_Pess", "Untolled_GNE_u0_Opt",
    "1D_Tau_Opt", "1D_Tau_Pess", "1D_Tau_Unique", "2D_TauSigma_Pess",
    "NamedModeCap", "Focal_AdminBan_Opt", "Focal_Untolled_Stack_Opt", "Focal_FirstBest",
)

SET5_NETWORK_CLUSTER = {
    # v1.4 X-S1: Set5 instances sharing an identical precedence network (verified by `pred` hash).
    **{i: "Set5_net_A_ETCS_L28" for i in (1, 8, 9, 10, 11, 20, 23, 24, 25, 26)},
    **{i: "Set5_net_B_ETCS_L10" for i in (2, 12, 13, 14, 15, 21, 27, 28, 29, 30)},
    **{i: "Set5_net_C_ETCS_L12" for i in (3, 16, 17, 18, 19, 22, 31, 32, 33, 34)},
    7: "Set5_net_D_PayMotor",
    **{i: "Set5_net_E_n207" for i in (35, 36, 37, 38, 39)},
}


def network_cluster_of(project_id: str) -> str:
    """Independent inference unit: identical-network Set5 variants share one cluster; others are singletons."""
    if project_id.startswith("MSLIB_Set5_"):
        return SET5_NETWORK_CLUSTER[int(project_id.rsplit("_", 1)[1])]
    return project_id


def _branch_raw_rows(results: list) -> list:
    rows = []
    for r in results:
        oos = r["eval_emp"].get("oos_regret", {})
        for (lam_str, m_name, x_idx), e in sorted(oos.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2])):
            rows.append({
                "subset": r["subset_tag"],
                "project": r["base_project_id"],
                "network_cluster": network_cluster_of(r["base_project_id"]),
                "lambda": lam_str,
                "signal_x": x_idx,
                "mechanism": m_name,
                "u": e["u"],
                "a_star": "".join(str(v) for v in e["a_star"]),
                "a_pess": "".join(str(v) for v in e["a_pess"]),
                "q_caps": e["q_caps"],
                "beta_caps": e.get("named_beta_caps"),
                "contract_profs_count": e["contract_profs_count"],
                "n_eq_oos": e["n_eq_oos"],
                "eq_oos_empty": e["eq_oos_empty"],
                "a_star_in_eq_oos": e["a_star_in_eq_oos"],
                "exact_astar_unique_oos": e["exact_astar_unique_oos"],
                "J_pess": round(e["actual_eoos_pess_jsys"], 6),
                "J_opt": round(e["actual_eoos_opt_jsys"], 6),
                "J_worst_fb": round(e["actual_eoos_worst_fb_jsys"], 6),
                "J_worst_contract": round(e["actual_worst_contract_jsys"], 6),
                "J_astar_followed": round(e["astar_train_jsys"], 6),
                "regret_astar_operating": round(e["regret_operating"], 6),
            })
    return rows


def _export_cohort_tables(results: list, strata: list, prefix: str, tables_dir: Path, include_lognormal: bool = False):
    """Export per-project, stratified summary, Wilcoxon, VOI/IR, and OOS uniqueness CSVs under Actual E_OOS."""
    proj_rows = []
    for r in results:
        for lam_str in ("0", "1/4"):
            ev = r["eval_emp"]
            b0_v = ev["metrics"][(lam_str, "evidence", "B0_Det_MSRCPSP")]["J_sys_cond"]
            row = {
                "subset": r["subset_tag"],
                "project": r["base_project_id"],
                "n_tasks": r["n_tasks"],
                "workforce": r["workforce"],
                "skill_levels": r["skill_levels"],
                "CP": r["CP"],
                "det_dyn_mk": r["det_mk"],
                "det_dyn_eq_cp": r["det_dyn_eq_cp"],
                "lambda": lam_str,
                "b0_train_mean": r["b0_train_mean"],
                "expansion_fee": r["expansion_fee"],
                "exp_fee_pct_of_B0_oos": round(100.0 * r["expansion_fee"] / max(1e-9, b0_v), 2),
                "u0_pure_gne_states": sum(1 for sk in ("masked", "0", "1") if r["diag"][lam_str][sk].get("u0_pure_gne_exists")),
                "fb_impl_1d_states": sum(1 for sk in ("masked", "0", "1") if r["diag"][lam_str][sk].get("fb_impl_1d")),
                "fb_impl_2d_states": sum(1 for sk in ("masked", "0", "1") if r["diag"][lam_str][sk].get("fb_impl_2d")),
                "uniq_1d_states": sum(1 for sk in ("masked", "0", "1") if r["diag"][lam_str][sk].get("unique_1d_exists")),
                "uniq_2d_states": sum(1 for sk in ("masked", "0", "1") if r["diag"][lam_str][sk].get("unique_2d_exists")),
                "uniq_2d_full_cap_states": sum(1 for sk in ("masked", "0", "1") if r["diag"][lam_str][sk].get("unique_2d_hits_full_cap")),
                "symlp_trunc_states": sum(1 for sk in ("masked", "0", "1") if r["diag"][lam_str][sk].get("symlp_truncated")),
            }
            for m in MECHS_ORDER:
                md = ev["metrics"].get((lam_str, "evidence", m))
                row[m + "_Jsys"] = round(md["J_sys_cond"], 5) if md else None
                row[m + "_Jsys_opt"] = round(md["J_sys_cond_opt"], 5) if md else None
                row[m + "_Jsys_wfb"] = round(md["J_sys_cond_worst_empty_fb"], 5) if md else None
                row[m + "_Jsys_astar"] = round(md["J_sys_cond_astar_train"], 5) if md else None
                row[m + "_empty_eoos_br"] = md["empty_eoos_branches"] if md else None
                row[m + "_Mk"] = round(md["expected_makespan"], 3) if md else None
            o2 = ev["metrics"].get((lam_str, "evidence", "2D_TauSigma_Opt"))
            u2 = ev["metrics"].get((lam_str, "evidence", "2D_TauSigma_Unique"))
            nq = ev["metrics"].get((lam_str, "evidence", "NamedQuota_PersTax_NonNegTau"))
            fb = ev["metrics"].get((lam_str, "evidence", "B6b1_Proactive_SAA"))
            row["PoU_2D_NCU"] = round(u2["J_sys_cond"] - o2["J_sys_cond"], 5) if (u2 and o2) else None
            row["PoU_NamedQuota_NonNegTau_vs_FB_NCU"] = round(nq["J_sys_cond"] - fb["J_sys_cond"], 5) if (nq and fb) else None
            row["exp_prob_2D_Unique"] = round(u2["expansion_prob"], 4) if u2 else None
            row["exp_prob_NamedQuota_NonNegTau"] = round(nq["expansion_prob"], 4) if nq else None
            if include_lognormal and lam_str == "0" and r["eval_ln"] is not None:
                row["Lognormal_2D_Unique_Jsys"] = round(r["eval_ln"]["metrics"].get(("0", "evidence", "2D_TauSigma_Unique"), {}).get("J_sys_cond", 0.0), 5)
                row["Lognormal_NamedQuota_NonNegTau_Jsys"] = round(r["eval_ln"]["metrics"].get(("0", "evidence", "NamedQuota_PersTax_NonNegTau"), {}).get("J_sys_cond", 0.0), 5)
                row["Lognormal_B6a_Jsys"] = round(r["eval_ln"]["metrics"].get(("0", "evidence", "B6a_CCPM_RSEM"), {}).get("J_sys_cond", 0.0), 5)
            proj_rows.append(row)
    write_csv_rows(tables_dir / f"{prefix}_by_project.csv", proj_rows)
    # v1.4: raw per-(project, lambda, signal branch, mechanism) OOS rows for cluster-level inference.
    write_csv_rows(tables_dir / f"{prefix}_branch_raw.csv", _branch_raw_rows(results))

    strat_rows = []
    wilcox_rows = []
    voi_ir_rows = []
    oos_uniq_rows = []

    for sname, sub in strata:
        if not sub:
            continue
        for lam_str in ("0", "1/4"):
            n_ev = 2 * len(sub)
            for m in MECHS_ORDER:
                ms_list = [r["eval_emp"]["metrics"][(lam_str, "evidence", m)] for r in sub if (lam_str, "evidence", m) in r["eval_emp"]["metrics"]]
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
                miss_vals = [x["proj_deadline_miss_rate"] for x in ms_list]
                sd_j = summary_distribution(j_vals)
                sd_mk = summary_distribution(mk_vals)
                strat_rows.append({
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
                    "Deadline_Miss_Rate": round(statistics.mean(miss_vals), 4) if miss_vals else None,
                    "Expansion_Prob": round(statistics.mean(u_vals), 4) if u_vals else None,
                })

                if m in (
                    "2D_TauSigma_Opt", "2D_TauSigma_Pess", "2D_TauSigma_Unique", "2D_TauSigma_Unique_IR",
                    "NamedQuota_Only", "NamedQuota_Plus_AdminBan",
                    "NamedQuota_PersTax_NonNegTau", "NamedQuota_PersTax_NonNegTau_IR",
                    "NamedQuota_PersTax_NonNegTau_WBB_IR",
                    "NamedQuota_PersTax_Unconstrained", "NamedQuota_PersTax_Unconstrained_IR",
                    "1D_Tau_Pess", "AdminBan_Pess", "B6a_CCPM_RSEM",
                    "B6b2_Reactive_2Stage", "B6b2_Reactive_SAA_S1", "B6b1_Proactive_SAA",
                ):
                    v_list = [r["eval_emp"]["voi"][(lam_str, m)] for r in sub if (lam_str, m) in r["eval_emp"]["voi"]]
                    ir_list = [r["eval_emp"]["ir_oos"][(lam_str, m)] for r in sub if (lam_str, m) in r["eval_emp"]["ir_oos"]]
                    reg_entries = [r["eval_emp"]["oos_regret"][(lam_str, m, x)] for r in sub for x in (0, 1) if (lam_str, m, x) in r["eval_emp"]["oos_regret"]]
                    reg_op = [e["regret_operating"] for e in reg_entries]
                    reg_vt = [e["regret_vertex_lb"] for e in reg_entries if e["regret_vertex_lb"] is not None]
                    voi_ir_rows.append({
                        "stratum": sname,
                        "lambda": lam_str,
                        "mechanism": m,
                        "GrossVOI_cond_mean": round(statistics.mean(v["gross_voi_cond_jsys"] for v in v_list), 5) if v_list else None,
                        "NetVOI_cond_1x_mean": round(statistics.mean(v["net_voi_cond_1x"] for v in v_list), 5) if v_list else None,
                        "NetVOI_cond_1pluslam_mean": round(statistics.mean(v["net_voi_cond_1pluslam"] for v in v_list), 5) if v_list else None,
                        "NetVOI_mix_1pluslam_mean": round(statistics.mean(v["net_voi_mix_1pluslam"] for v in v_list), 5) if v_list else None,
                        "NetVOI_astar_1x_mean": round(statistics.mean(v["net_voi_cond_astar_1x"] for v in v_list), 5) if v_list else None,
                        "Breakeven_EvFee_median": round(statistics.median(v["breakeven_ev_fee_1x"] for v in v_list), 5) if v_list else None,
                        "OOS_IR_team_bb_evid": f"{sum(x['oos_ir_team_bb_of2'] for x in ir_list)}/{n_ev}" if ir_list else None,
                        "OOS_IR_any_surp_evid": f"{sum(x['oos_ir_any_surplus_of2'] for x in ir_list)}/{n_ev}" if ir_list else None,
                        "OOS_Leader_IR_ok_evid": f"{sum(x['oos_leader_ir_nearzero_of2'] for x in ir_list)}/{n_ev}" if ir_list else None,
                        "OOS_Joint_Pareto_IR_ok_evid": f"{sum(x['oos_joint_pareto_ir_nearzero_of2'] for x in ir_list)}/{n_ev}" if ir_list else None,
                        "OOS_WorstHarm_raw_mean": round(statistics.mean(x["worst_team_harm_raw"] for x in ir_list), 5) if ir_list else None,
                        "OOS_WorstHarm_reb_mean": round(statistics.mean(x["worst_team_harm_after_rebate"] for x in ir_list), 5) if ir_list else None,
                        "OOS_TeamBackfire_mean": round(statistics.mean(x["team_backfire_reb_minus_raw"] for x in ir_list), 5) if ir_list else None,
                        "OOS_Projects_Backfired": f"{sum(1 for x in ir_list if x['project_backfired'])}/{len(ir_list)}" if ir_list else None,
                        "OOS_WorstLeaderHarm_reb_mean": round(statistics.mean(x["worst_leader_harm_after_rebate"] for x in ir_list), 5) if ir_list else None,
                        "OOS_Regret_operating_mean": round(statistics.mean(reg_op), 5) if reg_op else None,
                        "OOS_Regret_vertex_lb_mean": round(statistics.mean(reg_vt), 5) if reg_vt else None,
                    })

            for m_u in OOS_AUDIT_MECHS:
                entries = [
                    r["eval_emp"]["oos_regret"][(lam_str, m_u, x)]
                    for r in sub for x in (0, 1)
                    if (lam_str, m_u, x) in r["eval_emp"]["oos_regret"]
                    and r["eval_emp"]["oos_regret"][(lam_str, m_u, x)]["n_eq_oos"] is not None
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

            if sname in ("All_30", "Set1_Synthetic_14", "Set5_Software_All_16", "Holdout_Set1_15_28_Tight", "Holdout_Set1_15_28_Calibrated") or sname.startswith("Fresh_"):
                props = (
                    "2D_TauSigma_Opt", "2D_TauSigma_Pess", "2D_TauSigma_Unique",
                    "NamedQuota_Only", "NamedQuota_Plus_AdminBan",
                    "NamedQuota_PersTax_NonNegTau", "NamedQuota_PersTax_Unconstrained",
                    # v1.4 additions
                    "NamedModeCap", "Focal_AdminBan_Opt", "Focal_Untolled_Stack_Opt", "Focal_FirstBest",
                )
                comps = (
                    "B0_Det_MSRCPSP", "B6a_CCPM_RSEM", "AdminBan_Pess", "Untolled_Stack_Pess",
                    "1D_Tau_Pess", "NamedQuota_Only", "NamedQuota_Plus_AdminBan",
                    "B6b2_Reactive_2Stage", "B6b2_Reactive_SAA_S1", "B6b1_Proactive_SAA",
                    # v1.4 additions
                    "NamedModeCap", "Focal_AdminBan_Opt", "2D_TauSigma_Unique",
                )
                for prop in props:
                    for comp in comps:
                        if prop == comp:
                            continue
                        va = [r["eval_emp"]["metrics"].get((lam_str, "evidence", prop), {}).get("J_sys_cond") for r in sub]
                        vb = [r["eval_emp"]["metrics"].get((lam_str, "evidence", comp), {}).get("J_sys_cond") for r in sub]
                        va_ast = [r["eval_emp"]["metrics"].get((lam_str, "evidence", prop), {}).get("J_sys_cond_astar_train") for r in sub]
                        vb_ast = [r["eval_emp"]["metrics"].get((lam_str, "evidence", comp), {}).get("J_sys_cond_astar_train") for r in sub]
                        st_ast = paired_comparison_stats(va_ast, vb_ast)
                        wilcox_rows.append({
                            "stratum": sname, "lambda": lam_str, "proposed": prop, "comparator": comp,
                            **paired_comparison_stats(va, vb),
                            "astar_diag_wtl": st_ast.get("win_tie_lose"),
                            "astar_diag_mean_diff": st_ast.get("mean_diff_a_minus_b"),
                            "astar_diag_p_two_sided": st_ast.get("wilcoxon_p_two_sided"),
                        })

    write_csv_rows(tables_dir / f"{prefix}_stratified_summary.csv", strat_rows)
    write_csv_rows(tables_dir / f"{prefix}_wilcoxon_comparisons.csv", wilcox_rows)
    write_csv_rows(tables_dir / f"{prefix}_voi_and_ir_audit.csv", voi_ir_rows)
    if oos_uniq_rows:
        write_csv_rows(tables_dir / f"{prefix}_2d_unique_oos_audit.csv", oos_uniq_rows)

    return strat_rows, wilcox_rows, voi_ir_rows, oos_uniq_rows


def _summarize_leader_ir(results: list) -> dict:
    all_ir = [rec for r in results for rec in r["cvar_ir_records"]]
    sbb_ir = [x for x in all_ir if x["budget_balance_mode"] == "strict_bb"]
    wbb_ir = [x for x in all_ir if x["budget_balance_mode"] == "weak_bb"]
    sbb_reason_cnt = Counter((x["lambda"], x["mechanism"], x["reason"]) for x in sbb_ir)
    wbb_reason_cnt = Counter((x["lambda"], x["mechanism"], x["reason"]) for x in wbb_ir)
    sbb_viol = sum(1 for x in sbb_ir if x["leader_ir_violated"])
    wbb_viol = sum(1 for x in wbb_ir if x["leader_ir_violated"])
    wbb_ok = sum(1 for x in wbb_ir if x["ir_cert_pareto"])
    return {
        "total_ir_states": len(sbb_ir),
        "leader_ir_violated_states": sbb_viol,
        "leader_ir_violated_pct": round(100.0 * sbb_viol / max(1, len(sbb_ir)), 2),
        "reason_counts": {f"{lm}__{m}__{rs}": cnt for (lm, m, rs), cnt in sorted(sbb_reason_cnt.items())},
        "weak_bb_summary": {
            "total_ir_states": len(wbb_ir),
            "pareto_ir_certified_states": wbb_ok,
            "pareto_ir_certified_pct": round(100.0 * wbb_ok / max(1, len(wbb_ir)), 2),
            "leader_ir_violated_states": wbb_viol,
            "leader_ir_violated_pct": round(100.0 * wbb_viol / max(1, len(wbb_ir)), 2),
            "reason_counts": {f"{lm}__{m}__{rs}": cnt for (lm, m, rs), cnt in sorted(wbb_reason_cnt.items())},
        },
    }


def _build_30_core_contexts(tb_cfg: dict, shared_cfg: dict, slack_override: str = None) -> list:
    cohort_specs = []
    for i in tb_cfg["set1_ids"]:
        cohort_specs.append(("MSLIB1.zip", f"MSLIB_Set1_{i}.msrcp", f"MSLIB_Set1_{i:02d}", "Set1_Synthetic"))
    for stag, id_list in tb_cfg["set5_software_strata"].items():
        for sid in id_list:
            fname = mslib5_filename_for_id(sid)
            cohort_specs.append(("MSLIB5.zip", fname, f"MSLIB_Set5_{sid:02d}", stag))

    contexts = []
    for idx, (zname, fname, bpid, stag) in enumerate(cohort_specs):
        parsed = load_mslib_parsed(zname, fname)
        c = build_clean_mslib_context(
            bpid, parsed, stag, shared_cfg, k_teams=3, scale_mode="NCU_Norm100",
            shock_mode="multiplier", mc_seed=int(tb_cfg["mc_seed"]) + idx,
            deadline_slack_ratio_override=slack_override,
        )
        contexts.append(c)
    return contexts


def main():
    parser = argparse.ArgumentParser(description="Track B MSLIB Clean Benchmark (v1.3 Journal-Grade).")
    parser.add_argument(
        "--mode",
        choices=["track_b_tight", "track_b_calibrated", "holdout_set1_15_28", "scalability_only", "fresh_holdout"],
        required=True,
    )
    parser.add_argument(
        "--governed-charter",
        choices=CHARTER_CHOICES,
        default="audit_all",
        help="Run with live pre-solver EACGR charter enforcement (C1..C5/C3b) or audit_all for counterfactual Gap tables.",
    )
    parser.add_argument(
        "--governed-out-dir",
        default=None,
        help="Optional output directory for governed charter receipt JSON (Zero-Mutation safe CLI verification; V12-M2).",
    )
    args = parser.parse_args()

    t0 = time.perf_counter()
    cfg = read_json(V13_DIR / "config.json")
    shared_cfg = cfg["shared_model_params"]
    tb_cfg = cfg["track_b_mslib"]
    gate_cfg = cfg["meta_audit_gate_thresholds"]
    data_dir = V13_DIR / "data"
    eval_dir = data_dir / "evaluator_only"
    tables_dir = V13_DIR / "tables"
    gov_out_dir = Path(args.governed_out_dir) if args.governed_out_dir else tables_dir
    if args.governed_charter == "audit_all":
        tables_dir.mkdir(parents=True, exist_ok=True)
    else:
        gov_out_dir.mkdir(parents=True, exist_ok=True)

    bridge_dec = read_json(data_dir / "tawos_empirical_risk_bridge.json")
    bridge_truth = read_json(eval_dir / "tawos_heldout_residual_truth.json")
    ev_fee = F(shared_cfg["evidence_fee_ncu"])
    eval_seeds = tb_cfg["eval_seeds"]

    summary_path = tables_dir / "track_b_headline_summary.json"
    summary_json = read_json(summary_path) if summary_path.exists() else {}

    if args.mode == "track_b_tight":
        contexts = _build_30_core_contexts(tb_cfg, shared_cfg, slack_override=None)
        if args.governed_charter == "audit_all":
            write_jsonl(data_dir / "mslib_decision_inputs.jsonl", contexts)
            write_jsonl(eval_dir / "mslib_truth.jsonl", [
                {
                    "project_id": c["project_id"],
                    "base_project_id": c["base_project_id"],
                    "subset_tag": c["subset_tag"],
                    "eval_seeds": eval_seeds,
                    "truth_bridge": "tawos_heldout_residual_truth.json",
                }
                for c in contexts
            ])
            gov_proof_path = tables_dir / "eacgr_governed_execution_proof.json"
            gov_proof_json = read_json(gov_proof_path) if gov_proof_path.exists() else {}
            gov_proof_json["track_b_mslib"] = _run_live_governed_proof_track_b(contexts[0], bridge_dec, shared_cfg)
            write_json(gov_proof_path, gov_proof_json)

        bundles = [
            (c, bridge_dec, bridge_truth, eval_seeds, ev_fee, "fixed", True, True, shared_cfg, args.governed_charter)
            for c in sorted(contexts, key=lambda x: -x["real_task_count"])
        ]
        print(
            f"[STAGE 3A — TIGHT] Running 30 core MSLIB projects "
            f"(slack=1.05, fee=46, charter={args.governed_charter}, 29 mechs, Actual_EOOS, {get_workers()} workers)...",
            flush=True,
        )
        with ProcessPoolExecutor(max_workers=get_workers()) as pool:
            results = list(pool.map(_solve_and_eval_track_b_worker, bundles))
        results.sort(key=lambda r: (r["subset_tag"], r["base_project_id"]))

        if args.governed_charter != "audit_all":
            out_p = gov_out_dir / f"track_b_tight_governed_{args.governed_charter}.json"
            write_json(out_p, {
                "mode": "track_b_tight",
                "governed_charter": args.governed_charter,
                "n_projects": len(results),
                "per_project_receipts": [
                    {"project": r["base_project_id"], "gate_receipts": r["gate_receipts"]}
                    for r in results
                ],
            })
            print(f"[STAGE 3A — TIGHT GOVERNED {args.governed_charter} DONE in {time.perf_counter() - t0:.2f}s] -> {out_p}", flush=True)
            return

        set1_res = [r for r in results if r["subset_tag"] == "Set1_Synthetic"]
        set5_res = [r for r in results if r["subset_tag"].startswith("Set5_")]
        strata = [
            ("Set1_Synthetic_14", set1_res),
            ("Set5_Software_All_16", set5_res),
            ("Set5_Software_Orig_4", [r for r in set5_res if r["subset_tag"] == "Set5_Software_Orig"]),
            ("Set5_Software_Scarce_6", [r for r in set5_res if r["subset_tag"] == "Set5_Software_Scarce"]),
            ("Set5_Software_Levels3_6", [r for r in set5_res if r["subset_tag"] == "Set5_Software_Levels3"]),
            ("Set5_det_eq_CP", [r for r in set5_res if r["det_dyn_eq_cp"]]),
            ("Set5_det_gt_CP", [r for r in set5_res if not r["det_dyn_eq_cp"]]),
            ("All_30", results),
        ]
        _export_cohort_tables(results, strata, "track_b_mslib", tables_dir, include_lognormal=True)

        # Action-space shrinkage & Strict vs Weak BB IR summaries (V12-S1, V12-S2)
        shrink_rows = [
            _summarize_shrinkage_rows(results, "TrackB_Tight_All_30"),
            _summarize_shrinkage_rows(set1_res, "TrackB_Tight_Set1_14"),
            _summarize_shrinkage_rows(set5_res, "TrackB_Tight_Set5_16"),
        ]
        _upsert_csv_by_key(tables_dir / "track_b_named_quota_shrinkage.csv", shrink_rows, ("cohort",))

        ir_cmp_rows = (
            _build_ir_strict_vs_wbb_rows(results, "Tight_All_30")
            + _build_ir_strict_vs_wbb_rows(set1_res, "Tight_Set1_14")
            + _build_ir_strict_vs_wbb_rows(set5_res, "Tight_Set5_16")
        )
        _upsert_csv_by_key(tables_dir / "track_b_ir_strict_vs_wbb_summary.csv", ir_cmp_rows, ("cohort", "lambda", "mechanism"))

        eacgr_rows = (
            aggregate_eacgr_stratum_governance([r["eval_emp"] for r in set1_res], "Set1_Synthetic_14", team_count=3, lam_str="0")
            + aggregate_eacgr_stratum_governance([r["eval_emp"] for r in set5_res], "Set5_Software_All_16", team_count=3, lam_str="0")
        )
        write_csv_rows(tables_dir / "track_b_eacgr_live_governance.csv", eacgr_rows)

        s1_fb_impl = sum(1 for r in set1_res for lm in ("0", "1/4") for sk in ("masked", "0", "1") if r["diag"][lm][sk].get("fb_impl_2d"))
        s1_tot_st = len(set1_res) * 6
        s1_fb_pct = round(100.0 * s1_fb_impl / s1_tot_st, 2)

        all_reg_op = [r["eval_emp"]["oos_regret"][(lm, "2D_TauSigma_Unique", x)]["regret_operating"] for r in results for lm in ("0", "1/4") for x in (0, 1) if (lm, "2D_TauSigma_Unique", x) in r["eval_emp"]["oos_regret"]]
        all_reg_vt = [r["eval_emp"]["oos_regret"][(lm, "2D_TauSigma_Unique", x)]["regret_vertex_lb"] for r in results for lm in ("0", "1/4") for x in (0, 1) if (lm, "2D_TauSigma_Unique", x) in r["eval_emp"]["oos_regret"] and r["eval_emp"]["oos_regret"][(lm, "2D_TauSigma_Unique", x)]["regret_vertex_lb"] is not None]
        reg_red_2d_uniq = round(100.0 * (statistics.mean(all_reg_vt) - statistics.mean(all_reg_op)) / max(1e-12, statistics.mean(all_reg_vt)), 2) if all_reg_vt else 0.0

        ir_tight_sum = _summarize_leader_ir(results)
        cp_diffs_0 = [d for r in results for (lm, d) in r["cp_l1_diffs"] if lm == "0"]
        cp_diffs_q = [d for r in results for (lm, d) in r["cp_l1_diffs"] if lm == "1/4"]

        summary_json["track_b_tight"] = {
            "wall_s": round(time.perf_counter() - t0, 2),
            "n_projects": len(results),
            "n_set1": len(set1_res),
            "n_set5_software": len(set5_res),
            "n_set5_det_eq_cp": sum(1 for r in set5_res if r["det_dyn_eq_cp"]),
            "n_set5_det_gt_cp": sum(1 for r in set5_res if not r["det_dyn_eq_cp"]),
            "n_set5_construction_excluded": 3,
            "set1_fb_impl_2d_pct": s1_fb_pct,
            "2d_unique_symlp_oos_regret_reduction_pct": reg_red_2d_uniq,
            "gate2_original_thresholds": {
                "set1_fb_impl_min_pct": gate_cfg["gate2_set1_fb_impl_min_pct"],
                "2d_unique_oos_regret_red_min_pct": gate_cfg["gate2_2d_unique_oos_regret_red_min_pct"],
                "wilcoxon_alpha": gate_cfg["gate2_wilcoxon_alpha"],
            },
            "gate2_2d_unique_regret_threshold_met": reg_red_2d_uniq >= float(gate_cfg["gate2_2d_unique_oos_regret_red_min_pct"]),
            "leader_ir_in_sample_audit": ir_tight_sum,
            "named_quota_empty_eoos_dissection": _collect_nq_empty_eoos_cases(results, "Tight_All_30"),
            "named_quota_neg_tau_subsidy_states_in_unconstrained": sum(r["neg_tau_uncon_count"] for r in results),
            "clarke_pivot_l1_divergence_lam0_mean": round(statistics.mean(cp_diffs_0), 4) if cp_diffs_0 else None,
            "clarke_pivot_l1_divergence_lam1_4_mean": round(statistics.mean(cp_diffs_q), 4) if cp_diffs_q else None,
        }
        write_json(summary_path, summary_json)
        print(
            f"[STAGE 3A — TIGHT DONE in {summary_json['track_b_tight']['wall_s']}s] "
            f"Set1_FB_2D={s1_fb_pct}%, 2D_Unique_SymLP_RegretRed={reg_red_2d_uniq}%, "
            f"StrictBB LeaderIR_viol={ir_tight_sum['leader_ir_violated_states']}/{ir_tight_sum['total_ir_states']}, "
            f"WBB ParetoIR={ir_tight_sum['weak_bb_summary']['pareto_ir_certified_states']}/{ir_tight_sum['weak_bb_summary']['total_ir_states']}",
            flush=True,
        )

    elif args.mode == "track_b_calibrated":
        slack_cal = shared_cfg["calibrated_regime"]["deadline_slack_ratio"]
        contexts = _build_30_core_contexts(tb_cfg, shared_cfg, slack_override=slack_cal)
        bundles = [
            (c, bridge_dec, bridge_truth, eval_seeds, ev_fee, "20pct_b0_train", False, True, shared_cfg, args.governed_charter)
            for c in sorted(contexts, key=lambda x: -x["real_task_count"])
        ]
        print(
            f"[STAGE 3A — CALIBRATED] Running 30 core MSLIB projects "
            f"(slack={slack_cal}, fee=20% B0_train leak-free, charter={args.governed_charter}, Actual_EOOS, {get_workers()} workers)...",
            flush=True,
        )
        with ProcessPoolExecutor(max_workers=get_workers()) as pool:
            results = list(pool.map(_solve_and_eval_track_b_worker, bundles))
        results.sort(key=lambda r: (r["subset_tag"], r["base_project_id"]))

        # Closes V12-M2: early-return guard prevents KeyError under C2..C5 and prevents CSV overwrite under C1!
        if args.governed_charter != "audit_all":
            out_p = gov_out_dir / f"track_b_calibrated_governed_{args.governed_charter}.json"
            write_json(out_p, {
                "mode": "track_b_calibrated",
                "governed_charter": args.governed_charter,
                "n_projects": len(results),
                "per_project_receipts": [
                    {"project": r["base_project_id"], "gate_receipts": r["gate_receipts"]}
                    for r in results
                ],
            })
            print(f"[STAGE 3A — CALIBRATED GOVERNED {args.governed_charter} DONE in {time.perf_counter() - t0:.2f}s] -> {out_p}", flush=True)
            return

        set1_res = [r for r in results if r["subset_tag"] == "Set1_Synthetic"]
        set5_res = [r for r in results if r["subset_tag"].startswith("Set5_")]
        strata = [
            ("Set1_Synthetic_14", set1_res),
            ("Set5_Software_All_16", set5_res),
            ("Set5_det_eq_CP", [r for r in set5_res if r["det_dyn_eq_cp"]]),
            ("Set5_det_gt_CP", [r for r in set5_res if not r["det_dyn_eq_cp"]]),
            ("All_30", results),
        ]
        _export_cohort_tables(results, strata, "track_b_calibrated", tables_dir, include_lognormal=False)

        shrink_rows = [
            _summarize_shrinkage_rows(results, "TrackB_Calibrated_All_30"),
            _summarize_shrinkage_rows(set1_res, "TrackB_Calibrated_Set1_14"),
            _summarize_shrinkage_rows(set5_res, "TrackB_Calibrated_Set5_16"),
        ]
        _upsert_csv_by_key(tables_dir / "track_b_named_quota_shrinkage.csv", shrink_rows, ("cohort",))

        ir_cmp_rows = (
            _build_ir_strict_vs_wbb_rows(results, "Calibrated_All_30")
            + _build_ir_strict_vs_wbb_rows(set1_res, "Calibrated_Set1_14")
            + _build_ir_strict_vs_wbb_rows(set5_res, "Calibrated_Set5_16")
        )
        _upsert_csv_by_key(tables_dir / "track_b_ir_strict_vs_wbb_summary.csv", ir_cmp_rows, ("cohort", "lambda", "mechanism"))

        ir_cal_sum = _summarize_leader_ir(results)
        summary_json["track_b_calibrated"] = {
            "wall_s": round(time.perf_counter() - t0, 2),
            "slack_ratio": slack_cal,
            "fee_mode": "20pct_b0_train_strictly_leak_free",
            "mean_fee_ncu_all30": round(statistics.mean(r["expansion_fee"] for r in results), 3),
            "mean_fee_ncu_set1": round(statistics.mean(r["expansion_fee"] for r in set1_res), 3),
            "mean_fee_ncu_set5": round(statistics.mean(r["expansion_fee"] for r in set5_res), 3),
            "mean_B0_miss_rate_set1": round(statistics.mean(r["eval_emp"]["metrics"][("0", "evidence", "B0_Det_MSRCPSP")]["proj_deadline_miss_rate"] for r in set1_res), 4),
            "mean_B0_miss_rate_set5": round(statistics.mean(r["eval_emp"]["metrics"][("0", "evidence", "B0_Det_MSRCPSP")]["proj_deadline_miss_rate"] for r in set5_res), 4),
            "leader_ir_in_sample_audit": ir_cal_sum,
            "named_quota_empty_eoos_dissection": _collect_nq_empty_eoos_cases(results, "Calibrated_All_30"),
        }
        if "track_b_tight" in summary_json and "leader_ir_in_sample_audit" in summary_json["track_b_tight"]:
            t_ir = summary_json["track_b_tight"]["leader_ir_in_sample_audit"]
            tot_st = t_ir["total_ir_states"] + ir_cal_sum["total_ir_states"]
            tot_v = t_ir["leader_ir_violated_states"] + ir_cal_sum["leader_ir_violated_states"]
            w_st = t_ir["weak_bb_summary"]["total_ir_states"] + ir_cal_sum["weak_bb_summary"]["total_ir_states"]
            w_ok = t_ir["weak_bb_summary"]["pareto_ir_certified_states"] + ir_cal_sum["weak_bb_summary"]["pareto_ir_certified_states"]
            summary_json["track_b_combined_leader_ir_audit"] = {
                "total_ir_states": tot_st,
                "leader_ir_violated_states": tot_v,
                "leader_ir_violated_pct": round(100.0 * tot_v / max(1, tot_st), 2),
                "wbb_total_ir_states": w_st,
                "wbb_pareto_ir_certified_states": w_ok,
                "wbb_pareto_ir_certified_pct": round(100.0 * w_ok / max(1, w_st), 2),
            }
        write_json(summary_path, summary_json)
        print(
            f"[STAGE 3A — CALIBRATED DONE in {summary_json['track_b_calibrated']['wall_s']}s] "
            f"mean_fee={summary_json['track_b_calibrated']['mean_fee_ncu_all30']} NCU, "
            f"StrictBB LeaderIR_viol={ir_cal_sum['leader_ir_violated_states']}/{ir_cal_sum['total_ir_states']}, "
            f"WBB ParetoIR={ir_cal_sum['weak_bb_summary']['pareto_ir_certified_states']}/{ir_cal_sum['weak_bb_summary']['total_ir_states']}, "
            f"NQ_empty_cases={len(summary_json['track_b_calibrated']['named_quota_empty_eoos_dissection'])}",
            flush=True,
        )

    elif args.mode == "holdout_set1_15_28":
        holdout_ids = tb_cfg["holdout_set1_ids"]
        slack_cal = shared_cfg["calibrated_regime"]["deadline_slack_ratio"]

        def _build_holdout(slack_ov):
            ctxs = []
            for idx, i in enumerate(holdout_ids):
                parsed = load_mslib_parsed("MSLIB1.zip", f"MSLIB_Set1_{i}.msrcp")
                ctxs.append(build_clean_mslib_context(
                    f"MSLIB_Set1_{i:02d}", parsed, "Set1_Holdout_15_28", shared_cfg,
                    k_teams=3, scale_mode="NCU_Norm100", shock_mode="multiplier",
                    mc_seed=int(tb_cfg["holdout_mc_seed"]) + idx,
                    deadline_slack_ratio_override=slack_ov,
                ))
            return ctxs

        ctxs_tight = _build_holdout(None)
        ctxs_cal = _build_holdout(slack_cal)
        print(
            f"[STAGE 3A — HOLDOUT Set1_15..28] Running 14 legacy holdout projects under Regime A & Regime B "
            f"(charter={args.governed_charter}, Actual_EOOS, {get_workers()} workers)...",
            flush=True,
        )
        with ProcessPoolExecutor(max_workers=get_workers()) as pool:
            res_tight = list(pool.map(_solve_and_eval_track_b_worker, [
                (c, bridge_dec, bridge_truth, eval_seeds, ev_fee, "fixed", False, True, shared_cfg, args.governed_charter)
                for c in ctxs_tight
            ]))
            res_cal = list(pool.map(_solve_and_eval_track_b_worker, [
                (c, bridge_dec, bridge_truth, eval_seeds, ev_fee, "20pct_b0_train", False, True, shared_cfg, args.governed_charter)
                for c in ctxs_cal
            ]))

        # Closes V12-M2: clean governed-charter handling for holdout mode too!
        if args.governed_charter != "audit_all":
            out_p = gov_out_dir / f"holdout_set1_15_28_governed_{args.governed_charter}.json"
            write_json(out_p, {
                "mode": "holdout_set1_15_28",
                "governed_charter": args.governed_charter,
                "n_projects": len(holdout_ids),
                "tight_receipts": [{"project": r["base_project_id"], "gate_receipts": r["gate_receipts"]} for r in res_tight],
                "calibrated_receipts": [{"project": r["base_project_id"], "gate_receipts": r["gate_receipts"]} for r in res_cal],
            })
            print(f"[STAGE 3A — HOLDOUT GOVERNED {args.governed_charter} DONE in {time.perf_counter() - t0:.2f}s] -> {out_p}", flush=True)
            return

        strat_ho, wilcox_ho, voi_ir_ho, oos_ho = _export_cohort_tables(
            res_tight, [("Holdout_Set1_15_28_Tight", res_tight)], "track_b_holdout_tight_tmp", tables_dir, include_lognormal=False
        )
        strat_ho_c, wilcox_ho_c, voi_ir_ho_c, oos_ho_c = _export_cohort_tables(
            res_cal, [("Holdout_Set1_15_28_Calibrated", res_cal)], "track_b_holdout_cal_tmp", tables_dir, include_lognormal=False
        )
        write_csv_rows(tables_dir / "track_b_holdout_set1_15_28_summary.csv", strat_ho + strat_ho_c)
        write_csv_rows(tables_dir / "track_b_holdout_set1_15_28_wilcoxon.csv", wilcox_ho + wilcox_ho_c)
        write_csv_rows(tables_dir / "track_b_holdout_set1_15_28_voi_and_ir_audit.csv", voi_ir_ho + voi_ir_ho_c)
        write_csv_rows(tables_dir / "track_b_holdout_set1_15_28_oos_uniqueness.csv", oos_ho + oos_ho_c)
        for tmp_p in tables_dir.glob("track_b_holdout_*_tmp_*.csv"):
            tmp_p.unlink(missing_ok=True)

        shrink_rows = [
            _summarize_shrinkage_rows(res_tight, "Holdout_Tight_14"),
            _summarize_shrinkage_rows(res_cal, "Holdout_Calibrated_14"),
        ]
        _upsert_csv_by_key(tables_dir / "track_b_named_quota_shrinkage.csv", shrink_rows, ("cohort",))

        ir_cmp_rows = (
            _build_ir_strict_vs_wbb_rows(res_tight, "Holdout_Tight_14")
            + _build_ir_strict_vs_wbb_rows(res_cal, "Holdout_Calibrated_14")
        )
        _upsert_csv_by_key(tables_dir / "track_b_ir_strict_vs_wbb_summary.csv", ir_cmp_rows, ("cohort", "lambda", "mechanism"))

        summary_json["holdout_set1_15_28"] = {
            "wall_s": round(time.perf_counter() - t0, 2),
            "n_projects": len(holdout_ids),
            "tight_fee_ncu": float(F(shared_cfg["expansion_fee_ncu"])),
            "calibrated_mean_fee_ncu": round(statistics.mean(r["expansion_fee"] for r in res_cal), 3),
            "leader_ir_in_sample_tight": _summarize_leader_ir(res_tight),
            "leader_ir_in_sample_calibrated": _summarize_leader_ir(res_cal),
            "named_quota_empty_eoos_dissection": (
                _collect_nq_empty_eoos_cases(res_tight, "Holdout_Tight_14")
                + _collect_nq_empty_eoos_cases(res_cal, "Holdout_Calibrated_14")
            ),
        }
        write_json(summary_path, summary_json)
        print(f"[STAGE 3A — HOLDOUT DONE in {summary_json['holdout_set1_15_28']['wall_s']}s]", flush=True)

    elif args.mode == "fresh_holdout":
        # v1.4 pre-registered fresh MSLIB holdout (PREREGISTRATION_V14.md; spec sealed in prereg_seal.json).
        spec = read_json(data_dir / "fresh_holdout_spec.json")
        v14 = cfg["v14"]
        slack_cal = shared_cfg["calibrated_regime"]["deadline_slack_ratio"]
        build_log = []

        def _build_fresh(slack_ov):
            ctxs = []
            idx = 0
            for set_key in sorted(spec["sets"]):
                entry = spec["sets"][set_key]
                need = len(entry["primary"])
                queue_specs = list(entry["primary"]) + list(entry["reserve"])
                kept = 0
                for it in queue_specs:
                    if kept >= need:
                        break
                    try:
                        parsed = load_mslib_parsed(it["zip"], it["filename"])
                        c = build_clean_mslib_context(
                            it["id"], parsed, it["subset"], shared_cfg,
                            k_teams=3, scale_mode="NCU_Norm100", shock_mode="multiplier",
                            mc_seed=int(v14["fresh_mc_seed"]) + idx,
                            deadline_slack_ratio_override=slack_ov,
                        )
                    except Exception as exc:  # pre-registered replacement rule: log, take next reserve in order
                        build_log.append({"id": it["id"], "set": set_key, "slack_override": slack_ov, "error": repr(exc)})
                        idx += 1
                        continue
                    ctxs.append(c)
                    kept += 1
                    idx += 1
                if kept < need:
                    raise RuntimeError(f"{set_key}: only {kept}/{need} buildable instances after reserve exhausted")
            return ctxs

        ctxs_tight = _build_fresh(None)
        ctxs_cal = _build_fresh(slack_cal)
        print(
            f"[STAGE V14 FRESH HOLDOUT] {len(ctxs_tight)} pre-registered fresh MSLIB instances under Regime A & B "
            f"(build failures replaced from reserve: {len(build_log)}; charter={args.governed_charter}, {get_workers()} workers)...",
            flush=True,
        )
        order_t = sorted(range(len(ctxs_tight)), key=lambda i: -int(ctxs_tight[i].get("real_task_count", 0)))
        with ProcessPoolExecutor(max_workers=get_workers()) as pool:
            res_tight_o = list(pool.map(_solve_and_eval_track_b_worker, [
                (ctxs_tight[i], bridge_dec, bridge_truth, eval_seeds, ev_fee, "fixed", False, True, shared_cfg, args.governed_charter)
                for i in order_t
            ]))
            res_cal_o = list(pool.map(_solve_and_eval_track_b_worker, [
                (ctxs_cal[i], bridge_dec, bridge_truth, eval_seeds, ev_fee, "20pct_b0_train", False, True, shared_cfg, args.governed_charter)
                for i in order_t
            ]))
        res_tight = sorted(res_tight_o, key=lambda r: r["base_project_id"])
        res_cal = sorted(res_cal_o, key=lambda r: r["base_project_id"])

        def _fresh_strata(res, regime):
            out = [(f"Fresh_All_{len(res)}_{regime}", res)]
            for set_key in sorted(spec["sets"]):
                sub = [r for r in res if r["subset_tag"] == f"{set_key}_Fresh"]
                out.append((f"Fresh_{set_key}_{len(sub)}_{regime}", sub))
            return out

        strat_t, wil_t, voi_t, oos_t = _export_cohort_tables(res_tight, _fresh_strata(res_tight, "Tight"), "track_b_fresh_tight", tables_dir)
        strat_c, wil_c, voi_c, oos_c = _export_cohort_tables(res_cal, _fresh_strata(res_cal, "Calibrated"), "track_b_fresh_calibrated", tables_dir)
        _upsert_csv_by_key(
            tables_dir / "track_b_ir_strict_vs_wbb_summary.csv",
            _build_ir_strict_vs_wbb_rows(res_tight, "Fresh_Tight") + _build_ir_strict_vs_wbb_rows(res_cal, "Fresh_Calibrated"),
            ("cohort", "lambda", "mechanism"),
        )
        summary_json["fresh_holdout_v14"] = {
            "wall_s": round(time.perf_counter() - t0, 2),
            "n_instances": len(res_tight),
            "build_failures_replaced": build_log,
            "calibrated_mean_fee_ncu": round(statistics.mean(r["expansion_fee"] for r in res_cal), 3),
            "leader_ir_in_sample_tight": _summarize_leader_ir(res_tight),
            "leader_ir_in_sample_calibrated": _summarize_leader_ir(res_cal),
        }
        write_json(summary_path, summary_json)
        print(f"[STAGE V14 FRESH HOLDOUT DONE in {summary_json['fresh_holdout_v14']['wall_s']}s]", flush=True)

    elif args.mode == "scalability_only":
        scale_jobs = []
        for idx, sp in enumerate(tb_cfg["scalability_projects"]):
            for k_val in tb_cfg["scalability_k_values"]:
                scale_jobs.append((
                    sp["zip"], sp["filename"], sp["id"], sp["subset"], int(k_val),
                    shared_cfg, bridge_dec, int(tb_cfg["mc_seed"]) + 500 + idx,
                ))
        scale_jobs.sort(key=lambda x: (-x[4], -1 if "36" in x[2] else 0))
        print(f"[STAGE 3A — SCALABILITY] Running {len(scale_jobs)} Gate 4 jobs (K in 2..5, n<=207, {get_workers()} workers)...", flush=True)
        with ProcessPoolExecutor(max_workers=get_workers()) as pool:
            scale_rows = list(pool.map(_scalability_worker, scale_jobs))
        scale_rows.sort(key=lambda r: (r["K_teams"], r["n_tasks"], r["project"]))
        write_csv_rows(tables_dir / "track_b_scalability_k2_to_k5.csv", scale_rows)

        summary_json["gate4_scalability"] = {
            "wall_s": round(time.perf_counter() - t0, 2),
            "jobs_completed": len(scale_rows),
            "max_K": max(r["K_teams"] for r in scale_rows),
            "max_n_tasks": max(r["n_tasks"] for r in scale_rows),
            "max_wall_ms": max(r["total_wall_ms"] for r in scale_rows),
            "max_peak_mem_MB": max(r["peak_mem_MB"] for r in scale_rows),
            "symlp_truncated_jobs": sum(1 for r in scale_rows if r["symlp_truncated"]),
            "named_quota_ok_jobs": sum(1 for r in scale_rows if r["NamedQuota_NonNegTau_OK"]),
        }
        write_json(summary_path, summary_json)
        print(
            f"[STAGE 3A — SCALABILITY DONE in {summary_json['gate4_scalability']['wall_s']}s] "
            f"jobs={len(scale_rows)}, max_wall_ms={summary_json['gate4_scalability']['max_wall_ms']}, "
            f"symlp_truncated={summary_json['gate4_scalability']['symlp_truncated_jobs']}",
            flush=True,
        )


if __name__ == "__main__":
    main()
