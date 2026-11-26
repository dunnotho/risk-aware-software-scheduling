# redo/baseline/versions/v1_3/tests/test_v13_invariants.py
"""
Gate 0 & Post-Build Invariant Suite for v1.3 (24 Automated Tests).
Covers all 12 Contract Locks (i)-(xii), all v1.0..v1.2 regressions (test_01..test_18), AND explicit
mandatory tests for all 9/9 v1.2 audit findings (V12-S1..S4, V12-M1..M5):
  - test_19: NamedQuota_Only, NamedQuota_Plus_AdminBan & action-space shrinkage diagnostics (V12-S1)
  - test_20: WBB_IR exact closed-system budget balance sum(s_i)+s_L==0, refusal when S_ind<0, & EACGR C3 vs C3b separation (V12-S2)
  - test_21: Exact Wilcoxon p-value preserves full float precision (no 0.0 truncation / 0.00e+00) (V12-M1)
  - test_22: CLI --governed-charter on track_b_calibrated & holdout + --governed-out-dir + fast_lam0=True ir_oos parity (V12-M2)
  - test_23: Anti-Cherry-Picking 8-block config parity vs v1.2 & clean v1.3 module docstrings (V12-M5)
  - test_24: Post-build checks — WorstFeasFB coverage, 0 '0.00e+00', 0 zero-byte files, Zero-Mutation handoff (V12-S4, M1, M4, M5)

Runnable via:
  python research_tools/run_audited.py --timeout 300 --workers 6 \
      --log redo/baseline/versions/v1_3/logs/stage1_gate0_invariants.log \
      redo/baseline/versions/v1_3/tests/test_v13_invariants.py
"""
import ast
from fractions import Fraction as F
from pathlib import Path
import sys

import pytest

V13_DIR = Path(__file__).resolve().parents[1]
if str(V13_DIR) not in sys.path:
    sys.path.insert(0, str(V13_DIR))

from src.baselines_external import (
    _eval_2stage_scenario_fair,
    evaluate_b6b2_on_realized_scenario,
    solve_b6b2_reactive_2stage_policy,
    solve_external_and_trivial_baselines,
    unbiased_stage2_subbank,
)
from src.common_v13 import (
    ROOT,
    paired_comparison_stats,
    read_json,
    u64_from_seed,
    wilcoxon_signed_rank_exact,
    write_json,
)
from src.eacgr_live_gate import (
    DECENTRALIZED_MECHANISMS,
    MECHANISM_SPECS,
    assert_rebate_permission_compliance,
    canonical_governance_charters,
    export_kernel_8family_conformance,
    filter_mechanisms_4valued,
    load_eacgr_kernel,
    plan_governed_solver_groups,
)
from src.evaluator_v13 import evaluate_project_on_truth
from src.mslib_clean_adapter import (
    CLEAN_5_MODES,
    CleanScheduleBank,
    build_action_modes,
    build_clean_mslib_context,
    feasible_profiles,
    load_mslib_parsed,
    mslib5_filename_for_id,
)
_orig_load_mslib_parsed = load_mslib_parsed

def _load_mslib_or_skip(subset_zip_name: str, filename_inside_zip: str, mslib_dir=None):
    from src.common_v13 import resolve_mslib_dir
    mdir = resolve_mslib_dir(mslib_dir)
    if not (mdir / subset_zip_name).exists():
        pytest.skip(f"Raw MSLIB v2.2 archive {subset_zip_name} not found in {mdir}; see data/raw/README.md")
    return _orig_load_mslib_parsed(subset_zip_name, filename_inside_zip, mslib_dir=mslib_dir)
load_mslib_parsed = _load_mslib_or_skip
from src.solver_2d_chebyshev import (
    compute_conditional_ir_rebate,
    compute_wbb_ir_rebate,
    j_sys_exact,
    solve_1d_and_2d_pricing,
    transfers_2d,
)
from src.solver_named_quota import (
    solve_named_quota_perstax,
    transfers_personalized_2d,
)
from src.tawos_tier1_pipeline import (
    FORBIDDEN_DECISION_KEYS,
    classify_issue_link,
    compute_harmonic_wip_factors,
    compute_within_sprint_wip_integral,
    kahn_dag_check,
    laws_from_cond_bank,
)
from tools.build_v13_report_and_handoff import _fmt_p, validate_markdown_tables
import tools.run_track_a_tawos as run_ta
import tools.run_track_b_mslib as run_tb

CFG = read_json(V13_DIR / "config.json")
SHARED_CFG = CFG["shared_model_params"]


def _synthetic_cond_bank(n_tasks: int, n_draws: int = 32, seed: int = 12345, p0: float = 0.15, p1: float = 0.55) -> dict:
    bank = {}
    w = F(1, n_draws)
    for z in (0, 1):
        p_shock = p0 if z == 0 else p1
        rows = []
        for m in range(n_draws):
            vec = []
            for j in range(n_tasks):
                u = u64_from_seed("gate0_v13_bank", seed, z, j, m) / float(1 << 64)
                if u < p_shock:
                    q_int = 5 + (u64_from_seed("gate0_v13_mag", seed, z, j, m) % 16)
                    vec.append(F(q_int, 20))
                else:
                    vec.append(F(0))
            rows.append((tuple(vec), w))
        bank[z] = sorted(rows)
    return bank


# ---------------------------------------------------------------------------
# 1..18: Preserved Core v1.0..v1.2 Mathematical, Governance & Hygiene Invariants
# ---------------------------------------------------------------------------
def test_01_clean_5_modes_injective_and_exact_feasible_counts():
    for m in CLEAN_5_MODES:
        assert not (m["units"] == 0 and m["priority_boost"] > 0)
    assert len({(m["units"], m["priority_boost"]) for m in CLEAN_5_MODES}) == 5
    for k, exp_cnt in {2: 21, 3: 93, 4: 417}.items():
        cap_b = SHARED_CFG["cap_by_k"][str(k)]["cap_base"]
        cap_a = SHARED_CFG["cap_by_k"][str(k)]["cap_add"]
        feas, _ = feasible_profiles({"action_modes": build_action_modes(k), "cap_base": cap_b, "cap_add": cap_a})
        assert len(feas[1]) == exp_cnt
        if k == 3:
            assert len(feas[0]) == 25


def test_02_construction_set5_blocked_and_zero_orphan():
    for bad_id in (4, 5, 6):
        with pytest.raises(ValueError):
            mslib5_filename_for_id(bad_id)
        with pytest.raises(ValueError):
            load_mslib_parsed("MSLIB5.zip", f"MSLIB_Set5_{bad_id}.msrcp")

    parsed = load_mslib_parsed("MSLIB5.zip", "MSLIB_Set5_7.msrcp")
    ctx = build_clean_mslib_context("MSLIB_Set5_07", parsed, "Set5_Software_Orig", SHARED_CFG, k_teams=3)
    owned = [t for ts in ctx["team_tasks"] for t in ts]
    assert len(owned) == ctx["real_task_count"] == len(set(owned))
    assert "det_dyn_eq_cp" in ctx
    assert F(ctx["late_rates"][0]) == F(2, 5) * F(100, ctx["det_dynamic_makespan"])


def test_03_transfers_exact_zero_sum_and_marginal_coef_one():
    for k in (2, 3, 4, 5):
        modes = build_action_modes(k)
        a = tuple(i % 5 for i in range(k))
        tau, sigma = F(7, 3), F(-5, 4)
        trs = transfers_2d(modes, a, tau, sigma)
        assert sum(trs) == 0
        for i in range(k):
            for m_new in range(5):
                b = a[:i] + (m_new,) + a[i + 1 :]
                db = int(modes[i][m_new]["priority_boost"]) - int(modes[i][a[i]]["priority_boost"])
                dw = int(modes[i][m_new]["units"]) - int(modes[i][a[i]]["units"])
                assert transfers_2d(modes, b, tau, sigma)[i] - trs[i] == tau * db - sigma * dw

        tau_vec = tuple(F(i + 1, 2) for i in range(k))
        sig_vec = tuple(F(i - 1, 3) for i in range(k))
        tp = transfers_personalized_2d(modes, a, tau_vec, sig_vec)
        assert sum(tp) == 0
        for i in range(k):
            for m_new in range(5):
                b = a[:i] + (m_new,) + a[i + 1 :]
                db = int(modes[i][m_new]["priority_boost"]) - int(modes[i][a[i]]["priority_boost"])
                dw = int(modes[i][m_new]["units"]) - int(modes[i][a[i]]["units"])
                assert transfers_personalized_2d(modes, b, tau_vec, sig_vec)[i] - tp[i] == tau_vec[i] * db - sig_vec[i] * dw


def test_04_unified_jsys_firstbest_voi_and_rebate_compliance():
    parsed = load_mslib_parsed("MSLIB1.zip", "MSLIB_Set1_1.msrcp")
    ctx = build_clean_mslib_context("MSLIB_Set1_01", parsed, "Set1_Synthetic", SHARED_CFG, k_teams=3)
    cbank = _synthetic_cond_bank(ctx["real_task_count"], n_draws=32, seed=99)
    sched = CleanScheduleBank(ctx, cbank)
    fee = F(ctx["expansion_fee"])
    weights = {"masked": (F(1, 2), F(1, 2)), "0": (F(1), F(0)), "1": (F(0), F(1))}

    for lam in (F(0), F(1, 4)):
        fb_by_state = {}
        for sk, (w0, w1) in weights.items():
            ps = sched.stats_for_weights(w0, w1)
            tv = sched.task_duration_variances(w0, w1)
            assert j_sys_exact(1, (0, 0, 0), ps, lam, fee) - j_sys_exact(0, (0, 0, 0), ps, lam, fee) == (F(1) + lam) * fee
            bo = solve_external_and_trivial_baselines(ctx, ps, tv, sched.feas, sched.feas_sets, lam, fee)
            ref = bo["reference"]
            po = solve_1d_and_2d_pricing(ctx, ps, sched.feas, sched.feas_sets, lam, fee, ref["jt_phys"], ref["j_sys"], ref["leader_rho"])
            vo = solve_named_quota_perstax(ctx, ps, sched.feas, lam, fee, ref["jt_phys"], ref["j_sys"], ref["leader_rho"], sched=sched, w0=w0, w1=w1)
            merged = {**bo["mechanisms"], **po["mechanisms"], **vo["mechanisms"]}
            assert_rebate_permission_compliance(merged)
            assert all(F(v) == 0 for v in merged["1D_Tau_Unique"]["lump_sum_offsets"])
            assert all(F(v) == 0 for v in merged["NamedQuota_PersTax_NonNegTau"]["lump_sum_offsets"])
            assert all(F(v) == 0 for v in merged["NamedQuota_Only"]["lump_sum_offsets"])
            assert all(F(v) == 0 for v in merged["NamedQuota_Plus_AdminBan"]["lump_sum_offsets"])
            j_fb = merged["B6b1_Proactive_SAA"]["J_sys"]
            fb_by_state[sk] = j_fb
            for m_name, m_sol in merged.items():
                if m_sol["status"] == "OK":
                    assert j_fb <= m_sol["J_sys"], f"FirstBest violated by {m_name}"
        gross_voi = fb_by_state["masked"] - (F(1, 2) * fb_by_state["0"] + F(1, 2) * fb_by_state["1"])
        assert gross_voi >= 0


def test_05_2d_bbox_pruning_and_symlp_exact_uniqueness():
    parsed = load_mslib_parsed("MSLIB1.zip", "MSLIB_Set1_1.msrcp")
    ctx = build_clean_mslib_context("MSLIB_Set1_01", parsed, "Set1_Synthetic", SHARED_CFG, k_teams=3)
    cbank = _synthetic_cond_bank(ctx["real_task_count"], n_draws=24, seed=77)
    sched = CleanScheduleBank(ctx, cbank)
    ps = sched.stats_for_weights(F(0), F(1))
    fee = F(ctx["expansion_fee"])

    pruned = solve_1d_and_2d_pricing(ctx, ps, sched.feas, sched.feas_sets, F(0), fee, use_bbox_pruning=True)
    brute = solve_1d_and_2d_pricing(ctx, ps, sched.feas, sched.feas_sets, F(0), fee, use_bbox_pruning=False)
    for m in ("2D_TauSigma_Opt", "2D_TauSigma_Pess", "2D_TauSigma_Unique"):
        assert pruned["mechanisms"][m]["status"] == brute["mechanisms"][m]["status"]
        if pruned["mechanisms"][m]["status"] == "OK":
            assert pruned["mechanisms"][m]["J_sys"] == brute["mechanisms"][m]["J_sys"]
    u2 = pruned["mechanisms"]["2D_TauSigma_Unique"]
    assert u2["status"] == "OK" and u2["eq_count"] == 1 and u2["is_unique"] is True
    assert u2["pricing_rule"] == "SymLP"


def test_06_named_quota_perstax_nonneg_tau_and_coherent_clarke_pivot():
    parsed = load_mslib_parsed("MSLIB5.zip", "MSLIB_SET5_31.msrcp")
    ctx = build_clean_mslib_context("MSLIB_SET5_31", parsed, "Set5_Software_Levels3", SHARED_CFG, k_teams=3)
    cbank = _synthetic_cond_bank(ctx["real_task_count"], n_draws=32, seed=2026)
    sched = CleanScheduleBank(ctx, cbank)
    fee = F(ctx["expansion_fee"])

    for lam in (F(0), F(1, 4)):
        ps = sched.stats_for_weights(F(0), F(1))
        tv = sched.task_duration_variances(F(0), F(1))
        bo = solve_external_and_trivial_baselines(ctx, ps, tv, sched.feas, sched.feas_sets, lam, fee)
        ref = bo["reference"]
        vo = solve_named_quota_perstax(ctx, ps, sched.feas, lam, fee, ref["jt_phys"], ref["j_sys"], ref["leader_rho"], sched=sched, w0=F(0), w1=F(1))
        nn = vo["mechanisms"]["NamedQuota_PersTax_NonNegTau"]
        assert nn["status"] == "OK" and nn["eq_count"] == 1
        assert all(F(t) >= 0 for t in nn["tau_vec"])
        assert nn["lp_objective"] == "min_L1_norm_with_euclidean_margin"
        assert len(nn["clarke_pivot_coherent_diagnostic"]) == 3
        assert all(F(p) >= 0 for p in nn["clarke_pivot_coherent_diagnostic"])
        assert all(F(v) == 0 for v in nn["lump_sum_offsets"])


def test_07_cvar_subadditivity_leader_ir_refusal():
    res = compute_conditional_ir_rebate(
        is_unique=True,
        jt_phys_a=(F(15), F(10), F(10)),
        transfers_a=(F(0), F(0), F(0)),
        j_sys_a=F(50),
        ref_jt=(F(10), F(10), F(10)),
        ref_j_sys=F(52),
        lam=F(1, 4),
        leader_rho_a=F(18),
        leader_rho_ref=F(20),
        u_a=0,
        fee=F(0),
    )
    assert res["reason"] == "cvar_subadditivity_leader_ir_violated"
    assert res["cvar_subadditivity_blocked"] is True
    assert res["ir_cert_pareto"] is False
    assert all(v == 0 for v in res["lump_sum_offsets"])


def test_08_eacgr_v121_zero_dummies_presolver_and_6charter_permissions():
    _, conf = load_eacgr_kernel()
    assert conf["passed_checks"] == conf["total_checks"] == 90
    assert not (ROOT / "eacgr_metamorphic_results.json").exists()
    assert len(MECHANISM_SPECS) == 33  # v1.4: +NamedModeCap, +3 Focal_*
    assert len(DECENTRALIZED_MECHANISMS) == 28  # v1.4: +NamedModeCap, +3 Focal_*
    for dummy in ("DCOP_Cooperative", "NE_Uncoupled", "vGNE_Variational", "Stackelberg_Uncoupled", "InfoAware_PrivateSignal"):
        assert dummy not in MECHANISM_SPECS

    charters = canonical_governance_charters(team_count=3)
    assert len(charters) == 7  # v1.4: +C3m permission-monotone charter
    p_c2 = plan_governed_solver_groups(charters["C2_Autonomous_Pricing_NoFocal"], team_count=3)
    assert p_c2["counts"] == {"Admissible": 8, "Conditional": 0, "Prohibited": 25, "Abstain": 0}
    assert p_c2["solver_groups"]["run_pricing_1d_2d"] is True
    assert p_c2["solver_groups"]["run_named_quota"] is False
    assert "personalized_pricing_authority" in p_c2["details"]["NamedQuota_PersTax_NonNegTau"]["missing_permissions"]
    assert "quota_allocation_authority" in p_c2["details"]["NamedQuota_Only"]["missing_permissions"]

    p_c3 = plan_governed_solver_groups(charters["C3_Autonomous_NamedQuota_PersTax"], team_count=3)
    assert p_c3["counts"] == {"Admissible": 15, "Conditional": 0, "Prohibited": 18, "Abstain": 0}
    assert p_c3["solver_groups"]["run_named_quota"] is True
    assert p_c3["details"]["NamedQuota_PersTax_NonNegTau"]["status"] == "Admissible"
    assert p_c3["details"]["NamedQuota_Only"]["status"] == "Admissible"
    assert p_c3["details"]["NamedQuota_Plus_AdminBan"]["status"] == "Admissible"
    assert p_c3["details"]["NamedModeCap"]["status"] == "Admissible"
    assert p_c3["details"]["NamedQuota_PersTax_NonNegTau_WBB_IR"]["status"] == "Prohibited"

    p_c3b = plan_governed_solver_groups(charters["C3b_Autonomous_NamedQuota_WBB"], team_count=3)
    assert p_c3b["counts"] == {"Admissible": 16, "Conditional": 0, "Prohibited": 17, "Abstain": 0}
    assert p_c3b["details"]["NamedQuota_PersTax_NonNegTau_WBB_IR"]["status"] == "Admissible"

    p_c5 = plan_governed_solver_groups(charters["C5_ConflictingEvidence_Abstain"], team_count=3)
    assert p_c5["counts"]["Admissible"] == 0 and p_c5["counts"]["Abstain"] == len(MECHANISM_SPECS)

    k8 = export_kernel_8family_conformance(team_count=3)
    assert k8["dummy_mechanisms_count"] == 0
    assert k8["abstract_8family_gamma_by_charter"]["C4_WeakEvidence_Conditional"]["NE"] == "Conditional"


def test_09_b6b2_zero_spurious_stability_unbiased_stage2_and_saa_s1():
    parsed = load_mslib_parsed("MSLIB1.zip", "MSLIB_Set1_2.msrcp")
    ctx = build_clean_mslib_context("MSLIB_Set1_02", parsed, "Set1_Synthetic", SHARED_CFG, k_teams=3)
    n = ctx["real_task_count"]
    t_mid = F(int((F(ctx["det_dynamic_makespan"]) * F(9, 20)) // 1))

    y_stoch = tuple(F(1) if j % 2 == 0 else F(1, 2) for j in range(n))
    sc_same = _eval_2stage_scenario_fair(ctx, (1, 0, 1), (1, 0, 1), y_stoch, t_mid, F(2), F(1), {})
    assert sc_same["stab_cost"] == F(0)

    cbank = _synthetic_cond_bank(n, n_draws=64, seed=2026)
    sub_b = unbiased_stage2_subbank(cbank, n_draws_s2=32, tag_id="test_unbiased")
    assert sum(y[0] * p for y, p in cbank[1]) > 0 and sum(y[0] * p for y, p in sub_b[1]) > 0

    sched = CleanScheduleBank(ctx, cbank)
    wmap = {"masked": (F(1, 2), F(1, 2)), "0": (F(1), F(0)), "1": (F(0), F(1))}
    pstats = {sk: sched.stats_for_weights(w0, w1) for sk, (w0, w1) in wmap.items()}
    fee = F(ctx["expansion_fee"])
    for mode_s1 in ("quantile", "proactive_saa"):
        pol = solve_b6b2_reactive_2stage_policy(
            ctx, cbank, wmap["masked"], {"0": wmap["0"], "1": wmap["1"]},
            sched.feas, F(1, 4), fee, stage1_mode=mode_s1, pstats_by_state=pstats, n_draws_s2=16,
        )
        assert pol["status"] == "OK" and pol["stage2_by_x"]["0"]["u2"] >= pol["u0"]
        ev_r = evaluate_b6b2_on_realized_scenario(ctx, pol, "1", y_stoch, F(1, 4), fee)
        assert ev_r["J_sys_realized"] > 0


def test_10_tawos_link_kahn_wip_and_forbidden_keys():
    assert classify_issue_link("Depend", "depends on", "OUTBOUND") == ("Depend_FS_tgt_to_src", True, "tgt_to_src")
    assert classify_issue_link("Required", "requires", "OUTBOUND") == ("Required_FS_tgt_to_src", True, "tgt_to_src")
    assert classify_issue_link("Blocks", "blocks", "OUTBOUND") == ("Blocks_FS", True, "src_to_tgt")
    assert classify_issue_link("Child-Issue", "is parent task of", "OUTBOUND")[1] is False
    ok_dag, topo = kahn_dag_check([1, 2, 3], [(1, 2), (2, 3)])
    assert ok_dag and topo == [1, 2, 3]
    assert not kahn_dag_check([1, 2, 3], [(1, 2), (2, 3), (3, 1)])[0]
    wip = compute_harmonic_wip_factors({99: [(0.0, 10.0, 1), (0.0, 10.0, 2), (10.0, 20.0, 1)]})
    assert abs(wip[1] - (20.0 / 15.0)) < 1e-9 and abs(wip[2] - 2.0) < 1e-9
    assert "is_primary_no_carryover" in FORBIDDEN_DECISION_KEYS


def test_11_verified_citation_and_unmodified_gate_thresholds():
    contract_txt = (V13_DIR / "docs" / "CONTRACT_V13.md").read_text(encoding="utf-8")
    assert "Discover Computing" in contract_txt
    assert "29:686" in contract_txt
    assert "10.1007/s10791-026-10651-7" in contract_txt
    assert "Computers & Operations Research" not in contract_txt

    gates = CFG["meta_audit_gate_thresholds"]
    assert gates["gate1_min_projects_pass_of_5"] == 4
    assert float(gates["gate2_set1_fb_impl_min_pct"]) == 95.0
    assert float(gates["gate2_2d_unique_oos_regret_red_min_pct"]) == 90.0
    assert CFG["shared_model_params"]["signal_channel_p_x1_given_z"] == ["0", "1"]


def test_12_within_sprint_wip_integral_exact():
    dev_ivs = {
        42: [
            (0.0, 30.0, 1),
            (15.0, 20.0, 2),
            (0.0, 10.0, 3), (0.0, 10.0, 4), (0.0, 10.0, 5), (0.0, 10.0, 6),
            (20.0, 30.0, 7), (20.0, 30.0, 8), (20.0, 30.0, 9), (20.0, 30.0, 10),
        ]
    }
    cand_bounds = {1: (10.0, 20.0)}
    eff_ws, raw_ws = compute_within_sprint_wip_integral(dev_ivs, cand_bounds, {1})
    assert abs(raw_ws[1] - 10.0) < 1e-9
    assert abs(eff_ws[1] - 7.5) < 1e-9
    wip_life = compute_harmonic_wip_factors(dev_ivs)[1]
    assert abs(10.0 / wip_life - 7.5) > 2.0


def test_13_actual_eoos_evaluation_and_empty_fallback():
    parsed = load_mslib_parsed("MSLIB5.zip", "MSLIB_Set5_2.msrcp")
    ctx = build_clean_mslib_context("MSLIB_Set5_02", parsed, "Set5_Software_Orig", SHARED_CFG, k_teams=3)
    cbank_train = _synthetic_cond_bank(ctx["real_task_count"], n_draws=32, seed=101, p0=0.45, p1=0.75)
    cbank_truth = _synthetic_cond_bank(ctx["real_task_count"], n_draws=32, seed=202, p0=0.05, p1=0.20)
    sched = CleanScheduleBank(ctx, cbank_train)
    fee = F(ctx["expansion_fee"])
    wmap = {"masked": (F(1, 2), F(1, 2)), "0": (F(1), F(0)), "1": (F(0), F(1))}

    decs = {"0": {}}
    for sk, (w0, w1) in wmap.items():
        ps = sched.stats_for_weights(w0, w1)
        tv = sched.task_duration_variances(w0, w1)
        bo = solve_external_and_trivial_baselines(ctx, ps, tv, sched.feas, sched.feas_sets, F(0), fee)
        ref = bo["reference"]
        po = solve_1d_and_2d_pricing(ctx, ps, sched.feas, sched.feas_sets, F(0), fee, ref["jt_phys"], ref["j_sys"], ref["leader_rho"])
        vo = solve_named_quota_perstax(ctx, ps, sched.feas, F(0), fee, ref["jt_phys"], ref["j_sys"], ref["leader_rho"], sched=sched, w0=w0, w1=w1)
        decs["0"][sk] = {**bo["mechanisms"], **po["mechanisms"], **vo["mechanisms"]}

    laws_truth = laws_from_cond_bank(cbank_truth, [F(1, 2), F(1, 2)], [F(0), F(1)])
    ev_exact = evaluate_project_on_truth(ctx, decs, {}, laws_truth, F(1, 10), fast_lam0=False, run_eacgr=True)
    m_u2 = ev_exact["metrics"][("0", "evidence", "2D_TauSigma_Unique")]
    for req_k in (
        "J_sys_cond", "J_sys_cond_opt", "J_sys_cond_astar_train", "J_sys_cond_worst_empty_fb",
        "empty_eoos_branches", "nonempty_eoos_branches", "total_eoos_branches",
    ):
        assert req_k in m_u2
    m_b0 = ev_exact["metrics"][("0", "evidence", "B0_Det_MSRCPSP")]
    assert m_b0["J_sys_cond"] == m_b0["J_sys_cond_astar_train"] and m_b0["empty_eoos_branches"] == 0

    decs_forced = {"0": {sk: dict(dm) for sk, dm in decs["0"].items()}}
    for sk in ("masked", "0", "1"):
        dm_f = dict(decs_forced["0"][sk]["2D_TauSigma_Unique"])
        dm_f["action"] = [2, 2, 0]
        dm_f["u"] = 1
        dm_f["tau"] = F(1000)
        dm_f["sigma"] = F(-1000)
        dm_f["lump_sum_offsets"] = [F(0), F(0), F(0)]
        decs_forced["0"][sk]["2D_TauSigma_Unique"] = dm_f
    ev_forced = evaluate_project_on_truth(ctx, decs_forced, {}, laws_truth, F(1, 10), fast_lam0=True, run_eacgr=False)
    mf = ev_forced["metrics"][("0", "evidence", "2D_TauSigma_Unique")]
    assert ev_forced["deployed_actions"][("0", "evidence", "2D_TauSigma_Unique", "0")]["a_pess"] == (0, 0, 0)
    assert abs(mf["J_sys_cond"] - mf["J_sys_cond_astar_train"]) > 1.0


def test_14_eacgr_c1_prohibited_no_abstain_and_k4():
    for k in (3, 4):
        ch = canonical_governance_charters(team_count=k)["C1_Centralized_Mandate"]
        assert "follower_subgame_given_uL" in ch
        flt = filter_mechanisms_4valued(ch, team_count=k)
        assert flt["counts"]["Admissible"] == 5
        assert flt["counts"]["Conditional"] == 0
        assert flt["counts"]["Prohibited"] == 28  # v1.4: +4 decentralized mechanisms
        assert flt["counts"]["Abstain"] == 0
        for m in DECENTRALIZED_MECHANISMS:
            assert flt["details"][m]["status"] == "Prohibited"


def test_15_presolver_gate_runtime_blocking_and_ast(monkeypatch):
    for rpath in (V13_DIR / "tools/run_track_a_tawos.py", V13_DIR / "tools/run_track_b_mslib.py"):
        src = rpath.read_text(encoding="utf-8")
        tree = ast.parse(src)
        has_import = any(
            isinstance(n, ast.ImportFrom) and any(a.name == "plan_governed_solver_groups" for a in n.names)
            for n in ast.walk(tree)
        )
        has_call = any(
            isinstance(n, ast.Call)
            and ((isinstance(n.func, ast.Name) and n.func.id == "plan_governed_solver_groups")
                 or (isinstance(n.func, ast.Attribute) and n.func.attr == "plan_governed_solver_groups"))
            for n in ast.walk(tree)
        )
        assert has_import and has_call
        for flag_k in ("run_centralized", "run_gne_baselines", "run_pricing_1d_2d", "run_named_quota", "run_b6b2"):
            assert flag_k in src

    parsed = load_mslib_parsed("MSLIB1.zip", "MSLIB_Set1_1.msrcp")
    ctx = build_clean_mslib_context("MSLIB_Set1_01", parsed, "Set1_Synthetic", SHARED_CFG, k_teams=3)
    cbank = _synthetic_cond_bank(ctx["real_task_count"], n_draws=16, seed=55)
    sched = CleanScheduleBank(ctx, cbank)
    wmap = {"masked": (F(1, 2), F(1, 2)), "0": (F(1), F(0)), "1": (F(0), F(1))}
    pstats = {sk: sched.stats_for_weights(w0, w1) for sk, (w0, w1) in wmap.items()}
    tvars = {sk: sched.task_duration_variances(w0, w1) for sk, (w0, w1) in wmap.items()}
    fee = F(ctx["expansion_fee"])

    def _boom(*args, **kwargs):
        raise RuntimeError("FORBIDDEN SOLVER WAS INVOKED DESPITE EACGR GATE!")

    monkeypatch.setattr(run_tb, "solve_1d_and_2d_pricing", _boom)
    monkeypatch.setattr(run_tb, "solve_named_quota_perstax", _boom)
    monkeypatch.setattr(run_ta, "solve_1d_and_2d_pricing", _boom)
    monkeypatch.setattr(run_ta, "solve_named_quota_perstax", _boom)

    _, _, _, _, _, _, _, _, rc_tb_c1 = run_tb.solve_track_b_state_governed(
        ctx, sched, pstats, tvars, wmap, cbank, "0", fee, 4096, 8, governed_charter="C1_Centralized_Mandate"
    )
    assert rc_tb_c1["solver_calls_skipped"]["pricing_1d_2d"] == 3
    assert rc_tb_c1["solver_calls_skipped"]["named_quota"] == 3
    assert rc_tb_c1["solver_calls_executed"]["centralized"] == 3

    _, _, _, _, _, _, rc_ta_c1 = run_ta.solve_track_a_state_governed(
        ctx, sched, pstats, tvars, wmap, cbank, "0", fee, F(1), 4096, 8, True, governed_charter="C1_Centralized_Mandate"
    )
    assert rc_ta_c1["solver_calls_skipped"]["pricing_1d_2d"] == 3
    assert rc_ta_c1["solver_calls_skipped"]["named_quota"] == 3

    monkeypatch.setattr(run_tb, "solve_external_and_trivial_baselines", _boom)
    monkeypatch.setattr(run_tb, "solve_b6b2_reactive_2stage_policy", _boom)
    _, bq5, bs5, _, _, _, _, _, rc_tb_c5 = run_tb.solve_track_b_state_governed(
        ctx, sched, pstats, tvars, wmap, cbank, "0", fee, 4096, 8, governed_charter="C5_ConflictingEvidence_Abstain"
    )
    assert bq5 is None and bs5 is None
    assert sum(rc_tb_c5["solver_calls_executed"].values()) == 0
    assert rc_tb_c5["returned_mechanisms"] == []


def test_16_ir_diagnostic_label_teams_ir_only_leader_pays():
    res_leader_loss = compute_conditional_ir_rebate(
        is_unique=True,
        jt_phys_a=(F(8), F(8), F(8)),
        transfers_a=(F(0), F(0), F(0)),
        j_sys_a=F(70),
        ref_jt=(F(10), F(10), F(10)),
        ref_j_sys=F(80),
        lam=F(0),
        leader_rho_a=F(0),
        leader_rho_ref=F(5),
        u_a=1,
        fee=F(46),
    )
    assert res_leader_loss["reason"] == "teams_ir_only_leader_pays_expansion"
    assert res_leader_loss["ir_cert_pareto"] is False
    assert res_leader_loss["leader_post_gain"] == F(-41)

    res_all_gain = compute_conditional_ir_rebate(
        is_unique=True,
        jt_phys_a=(F(8), F(8), F(8)),
        transfers_a=(F(0), F(0), F(0)),
        j_sys_a=F(24),
        ref_jt=(F(10), F(10), F(10)),
        ref_j_sys=F(40),
        lam=F(0),
        leader_rho_a=F(0),
        leader_rho_ref=F(10),
        u_a=0,
        fee=F(46),
    )
    assert res_all_gain["reason"] == "already_strictly_ir"
    assert res_all_gain["ir_cert_pareto"] is True


def test_17_config_hygiene_and_zero_stale_literals():
    cfg_txt = (V13_DIR / "config.json").read_text(encoding="utf-8")
    assert "1283" not in cfg_txt
    assert "0.09%" not in cfg_txt
    assert CFG["version"] == "v1.3.0"


def test_18_gfm_tables_and_zero_hardcoded_prose_after_build():
    con_txt = (V13_DIR / "docs" / "CONTRACT_V13.md").read_text(encoding="utf-8")
    assert validate_markdown_tables(con_txt, "CONTRACT_V13.md") >= 1
    assert "0,09%" not in con_txt and "0.09%" not in con_txt

    rep_p = V13_DIR / "V1_3_TECHNICAL_REPORT.md"
    ho_p = V13_DIR / "HANDOFF_FOR_AUDITOR_V13.md"
    if rep_p.exists():
        rep_txt = rep_p.read_text(encoding="utf-8")
        assert validate_markdown_tables(rep_txt, "V1_3_TECHNICAL_REPORT.md") >= 20
        assert "0,09%" not in rep_txt and "0.09%" not in rep_txt
        assert "100.0%` `E_OOS == {a*}`, `0.0000` OOS regret" not in rep_txt
    if ho_p.exists():
        ho_txt = ho_p.read_text(encoding="utf-8")
        assert validate_markdown_tables(ho_txt, "HANDOFF_FOR_AUDITOR_V13.md") >= 1


# ---------------------------------------------------------------------------
# 19..24: Mandatory v1.3 Audit-Closure Tests (V12-S1..S4, V12-M1..M5)
# ---------------------------------------------------------------------------
def test_19_named_quota_admin_baselines_and_shrinkage():
    """Closes V12-S1: verify NamedQuota_Only, NamedQuota_Plus_AdminBan, E_OOS eval & shrinkage diagnostics."""
    parsed = load_mslib_parsed("MSLIB1.zip", "MSLIB_Set1_1.msrcp")
    ctx = build_clean_mslib_context("MSLIB_Set1_01", parsed, "Set1_Synthetic", SHARED_CFG, k_teams=3)
    cbank_tr = _synthetic_cond_bank(ctx["real_task_count"], n_draws=24, seed=303, p0=0.20, p1=0.60)
    cbank_ev = _synthetic_cond_bank(ctx["real_task_count"], n_draws=24, seed=404, p0=0.10, p1=0.40)
    sched = CleanScheduleBank(ctx, cbank_tr)
    fee = F(ctx["expansion_fee"])
    wmap = {"masked": (F(1, 2), F(1, 2)), "0": (F(1), F(0)), "1": (F(0), F(1))}
    modes = ctx["action_modes"]

    decs = {"0": {}}
    for sk, (w0, w1) in wmap.items():
        ps = sched.stats_for_weights(w0, w1)
        tv = sched.task_duration_variances(w0, w1)
        bo = solve_external_and_trivial_baselines(ctx, ps, tv, sched.feas, sched.feas_sets, F(0), fee)
        ref = bo["reference"]
        vo = solve_named_quota_perstax(ctx, ps, sched.feas, F(0), fee, ref["jt_phys"], ref["j_sys"], ref["leader_rho"], sched=sched, w0=w0, w1=w1)

        nq_full = vo["mechanisms"]["NamedQuota_PersTax_NonNegTau"]
        nq_only = vo["mechanisms"]["NamedQuota_Only"]
        nq_ban = vo["mechanisms"]["NamedQuota_Plus_AdminBan"]

        # NamedQuota_Only: exact ceteris-paribus ablation (same u & named_quota_caps, zero taxes & transfers)
        assert nq_only["status"] == "OK"
        assert nq_only["u"] == nq_full["u"]
        assert nq_only["named_quota_caps"] == nq_full["named_quota_caps"]
        assert all(F(x) == 0 for x in nq_only["tau_vec"])
        assert all(F(x) == 0 for x in nq_only["sigma_vec"])
        assert all(F(x) == 0 for x in nq_only["transfers"])
        assert all(F(x) == 0 for x in nq_only["lump_sum_offsets"])

        # NamedQuota_Plus_AdminBan: pure administrative optimal (u, named_quota_caps) under beta_i = 0, zero taxes
        assert nq_ban["status"] == "OK"
        b_cap = int(ctx["cap_base"]) + int(ctx["cap_add"]) * int(nq_ban["u"])
        assert sum(nq_ban["named_quota_caps"]) <= b_cap
        assert all(F(x) == 0 for x in nq_ban["tau_vec"])
        assert all(F(x) == 0 for x in nq_ban["sigma_vec"])
        assert all(int(modes[i][nq_ban["action"][i]]["priority_boost"]) == 0 for i in range(3))

        # Action-space shrinkage diagnostic sanity
        sd = nq_full["subgame_shrinkage_diag"]
        assert 1 <= sd["contract_profs_count"] <= sd["feas_u_count"]
        assert 0.0 < sd["shrink_ratio"] <= 1.0
        assert 0 <= sd["n_singleton_teams"] <= 3
        assert sd["max_tau"] >= 0.0 and sd["max_abs_transfer"] >= 0.0

        decs["0"][sk] = {**bo["mechanisms"], **vo["mechanisms"]}

    laws_ev = laws_from_cond_bank(cbank_ev, [F(1, 2), F(1, 2)], [F(0), F(1)])
    ev = evaluate_project_on_truth(ctx, decs, {}, laws_ev, F(1, 10), compute_oos_regret=True, compute_oos_uniqueness=True, run_eacgr=False)
    for m in ("NamedQuota_Only", "NamedQuota_Plus_AdminBan", "NamedQuota_PersTax_NonNegTau"):
        assert ("0", "evidence", m) in ev["metrics"]
        assert ("0", m, 0) in ev["oos_regret"]
        assert ("0", m, 1) in ev["oos_regret"]
        assert ev["metrics"][("0", "evidence", m)]["J_sys_cond_worst_empty_fb"] >= ev["metrics"][("0", "evidence", m)]["J_sys_cond"] - 1e-9


def test_20_wbb_ir_exact_budget_balance_and_eacgr_separation():
    """Closes V12-S2: exact closed-system WBB balance sum(s_i)+s_L==0, S_ind<0 refusal, and C3 vs C3b separation."""
    # Case 1: Teams gain strongly (+30 each = +90), Leader pays expansion fee (-41) -> S_ind = +49 >= 0!
    for lam in (F(0), F(1, 4)):
        res = compute_wbb_ir_rebate(
            is_unique=True,
            jt_phys_a=(F(10), F(10), F(10)),
            transfers_a=(F(0), F(0), F(0)),
            j_sys_a=F(76),
            ref_jt=(F(40), F(40), F(40)),
            ref_j_sys=F(125),
            lam=lam,
            leader_rho_a=F(0),
            leader_rho_ref=F(5),
            u_a=1,
            fee=F(46),
        )
        assert res["budget_balance_mode"] == "weak_bb"
        assert res["ir_cert_pareto"] is True
        assert res["reason"] == "wbb_pareto_ir_certified"
        assert sum(res["lump_sum_offsets"], F(0)) + res["leader_lump_sum_offset"] == F(0)
        assert res["leader_lump_sum_offset"] < 0  # Teams reimburse Leader!
        assert res["worst_harm_after_rebate"] == F(0)
        assert res["leader_post_gain"] >= F(0)

    # Case 2: Total individual surplus S_ind < 0 -> MUST refuse cleanly with zero offsets!
    res_neg = compute_wbb_ir_rebate(
        is_unique=True,
        jt_phys_a=(F(35), F(35), F(35)),
        transfers_a=(F(0), F(0), F(0)),
        j_sys_a=F(151),
        ref_jt=(F(40), F(40), F(40)),
        ref_j_sys=F(125),
        lam=F(1, 4),
        leader_rho_a=F(0),
        leader_rho_ref=F(5),
        u_a=1,
        fee=F(46),
    )
    assert res_neg["ir_cert_pareto"] is False
    assert res_neg["reason"] == "wbb_negative_individual_surplus_ir_impossible"
    assert res_neg["lump_sum_offsets"] == (F(0), F(0), F(0))
    assert res_neg["leader_lump_sum_offset"] == F(0)

    # Case 3: End-to-end E_OOS invariance & EACGR C3 (Strict BB) vs C3b (Weak BB) separation
    parsed = load_mslib_parsed("MSLIB1.zip", "MSLIB_Set1_1.msrcp")
    ctx = build_clean_mslib_context("MSLIB_Set1_01", parsed, "Set1_Synthetic", SHARED_CFG, k_teams=3)
    cbank = _synthetic_cond_bank(ctx["real_task_count"], n_draws=24, seed=707, p0=0.25, p1=0.65)
    sched = CleanScheduleBank(ctx, cbank)
    fee = F(ctx["expansion_fee"])
    ps = sched.stats_for_weights(F(0), F(1))
    tv = sched.task_duration_variances(F(0), F(1))
    bo = solve_external_and_trivial_baselines(ctx, ps, tv, sched.feas, sched.feas_sets, F(0), fee)
    ref = bo["reference"]
    vo = solve_named_quota_perstax(ctx, ps, sched.feas, F(0), fee, ref["jt_phys"], ref["j_sys"], ref["leader_rho"], sched=sched, w0=F(0), w1=F(1))
    assert_rebate_permission_compliance(vo["mechanisms"])
    wbb = vo["mechanisms"]["NamedQuota_PersTax_NonNegTau_WBB_IR"]
    base = vo["mechanisms"]["NamedQuota_PersTax_NonNegTau"]
    assert wbb["J_sys"] == base["J_sys"]
    assert sum(F(v) for v in wbb["lump_sum_offsets"]) + F(wbb["leader_lump_sum_offset"]) == F(0)

    ch = canonical_governance_charters(team_count=3)
    f_c3 = filter_mechanisms_4valued(ch["C3_Autonomous_NamedQuota_PersTax"], team_count=3)
    f_c3b = filter_mechanisms_4valued(ch["C3b_Autonomous_NamedQuota_WBB"], team_count=3)
    assert f_c3["details"]["NamedQuota_PersTax_NonNegTau_WBB_IR"]["status"] == "Prohibited"
    assert "weak_budget_balance_cost_sharing_authority" in f_c3["details"]["NamedQuota_PersTax_NonNegTau_WBB_IR"]["missing_permissions"]
    assert f_c3b["details"]["NamedQuota_PersTax_NonNegTau_WBB_IR"]["status"] == "Admissible"


def test_21_wilcoxon_exact_pvalue_no_zero_truncation():
    """Closes V12-M1: exact Wilcoxon p-value for n=30 all-negative diffs MUST NOT round to 0.0."""
    diffs = [-float(i + 1) for i in range(30)]
    w_stat, p_two, p_less = wilcoxon_signed_rank_exact(diffs)
    assert w_stat == 0.0
    assert abs(p_two - 2.0 * (0.5 ** 30)) < 1e-18
    assert abs(p_less - (0.5 ** 30)) < 1e-18
    assert p_two > 0.0
    st = paired_comparison_stats([0.0] * 30, [float(i + 1) for i in range(30)])
    assert st["wilcoxon_p_two_sided"] > 0.0
    assert abs(st["wilcoxon_p_two_sided"] - 2.0 * (0.5 ** 30)) < 1e-18
    assert _fmt_p(st["wilcoxon_p_two_sided"]) == "1.86e-09"
    assert _fmt_p(st["wilcoxon_p_two_sided"]) != "0.00e+00"
    with pytest.raises(ValueError):
        _fmt_p(0.0)


def test_22_cli_governed_calibrated_holdout_and_fastlam0_ir_parity(tmp_path, monkeypatch):
    """Closes V12-M2: fast_lam0=True exports exact ir_oos AND calibrated/holdout --governed-charter never crashes or mutates tables/."""
    # Part A: fast_lam0=True vs fast_lam0=False exact parity on BOTH metrics AND ir_oos
    parsed = load_mslib_parsed("MSLIB5.zip", "MSLIB_Set5_2.msrcp")
    ctx = build_clean_mslib_context("MSLIB_Set5_02", parsed, "Set5_Software_Orig", SHARED_CFG, k_teams=3)
    cbank_tr = _synthetic_cond_bank(ctx["real_task_count"], n_draws=24, seed=111, p0=0.40, p1=0.75)
    cbank_ev = _synthetic_cond_bank(ctx["real_task_count"], n_draws=24, seed=222, p0=0.10, p1=0.25)
    sched = CleanScheduleBank(ctx, cbank_tr)
    fee = F(ctx["expansion_fee"])
    wmap = {"masked": (F(1, 2), F(1, 2)), "0": (F(1), F(0)), "1": (F(0), F(1))}

    decs = {"0": {}}
    for sk, (w0, w1) in wmap.items():
        ps = sched.stats_for_weights(w0, w1)
        tv = sched.task_duration_variances(w0, w1)
        bo = solve_external_and_trivial_baselines(ctx, ps, tv, sched.feas, sched.feas_sets, F(0), fee)
        ref = bo["reference"]
        po = solve_1d_and_2d_pricing(ctx, ps, sched.feas, sched.feas_sets, F(0), fee, ref["jt_phys"], ref["j_sys"], ref["leader_rho"])
        vo = solve_named_quota_perstax(ctx, ps, sched.feas, F(0), fee, ref["jt_phys"], ref["j_sys"], ref["leader_rho"], sched=sched, w0=w0, w1=w1)
        decs["0"][sk] = {**bo["mechanisms"], **po["mechanisms"], **vo["mechanisms"]}

    laws_ev = laws_from_cond_bank(cbank_ev, [F(1, 2), F(1, 2)], [F(0), F(1)])
    ev_exact = evaluate_project_on_truth(ctx, decs, {}, laws_ev, F(1, 10), fast_lam0=False, run_eacgr=False)
    ev_fast = evaluate_project_on_truth(ctx, decs, {}, laws_ev, F(1, 10), fast_lam0=True, run_eacgr=False)

    assert set(ev_exact["ir_oos"].keys()) == set(ev_fast["ir_oos"].keys())
    for ir_m in (
        "2D_TauSigma_Unique_IR",
        "NamedQuota_PersTax_NonNegTau_IR",
        "NamedQuota_PersTax_NonNegTau_WBB_IR",
        "NamedQuota_PersTax_Unconstrained_IR",
    ):
        a = ev_exact["ir_oos"][("0", ir_m)]
        b = ev_fast["ir_oos"][("0", ir_m)]
        for k_num in (
            "worst_team_harm_raw", "worst_team_harm_after_rebate",
            "team_backfire_reb_minus_raw", "worst_leader_harm_after_rebate",
        ):
            assert abs(a[k_num] - b[k_num]) < 1e-9, f"fast_lam0 ir_oos mismatch on {ir_m}.{k_num}: {a[k_num]} vs {b[k_num]}"
        for k_eq in ("oos_leader_ir_nearzero_of2", "oos_joint_pareto_ir_nearzero_of2", "project_backfired"):
            assert a[k_eq] == b[k_eq], f"fast_lam0 ir_oos flag mismatch on {ir_m}.{k_eq}"

    # Part B: CLI --governed-charter on track_b_calibrated (C1, C2) & holdout (C2) into isolated tmp_path!
    fake_v13 = tmp_path / "fake_v13"
    (fake_v13 / "data/evaluator_only").mkdir(parents=True)
    (fake_v13 / "tables").mkdir(parents=True)
    cfg_mini = read_json(V13_DIR / "config.json")
    cfg_mini["track_b_mslib"]["set1_ids"] = [1]
    cfg_mini["track_b_mslib"]["set5_software_strata"] = {}
    cfg_mini["track_b_mslib"]["holdout_set1_ids"] = [15]
    cfg_mini["track_b_mslib"]["eval_seeds"] = [101]
    cfg_mini["shared_model_params"]["mc_draws_default"] = 16
    cfg_mini["shared_model_params"]["b6b2_stage2_unbiased_draws"] = 8
    write_json(fake_v13 / "config.json", cfg_mini)

    mini_pools = {
        "x0_g0": {"quantized_pool": ["0", "0", "1/4", "1/2"]},
        "x1_g0": {"quantized_pool": ["0", "1/2", "1", "3/2"]},
        "x0_g1": {"quantized_pool": ["0", "1/4", "1/2", "1"]},
        "x1_g1": {"quantized_pool": ["1/2", "1", "3/2", "2"]},
    }
    mini_bridge = {"prior_z": ["1/2", "1/2"], "signal_channel_p_x1_given_z": ["0", "1"], "pools": mini_pools}
    write_json(fake_v13 / "data/tawos_empirical_risk_bridge.json", mini_bridge)
    write_json(fake_v13 / "data/evaluator_only/tawos_heldout_residual_truth.json", mini_bridge)

    gov_out = tmp_path / "gov_receipts"
    monkeypatch.setattr(run_tb, "V13_DIR", fake_v13)
    monkeypatch.setenv("AUDIT_WORKERS", "1")

    for mode_arg, ch_arg, expect_file, expect_skipped_key in (
        ("track_b_calibrated", "C1_Centralized_Mandate", "track_b_calibrated_governed_C1_Centralized_Mandate.json", "named_quota"),
        ("track_b_calibrated", "C2_Autonomous_Pricing_NoFocal", "track_b_calibrated_governed_C2_Autonomous_Pricing_NoFocal.json", "named_quota"),
        ("holdout_set1_15_28", "C2_Autonomous_Pricing_NoFocal", "holdout_set1_15_28_governed_C2_Autonomous_Pricing_NoFocal.json", "named_quota"),
    ):
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_track_b_mslib.py",
                "--mode", mode_arg,
                "--governed-charter", ch_arg,
                "--governed-out-dir", str(gov_out),
            ],
        )
        run_tb.main()
        rcpt_p = gov_out / expect_file
        assert rcpt_p.exists(), f"Missing governed receipt: {rcpt_p}"
        rcpt = read_json(rcpt_p)
        assert rcpt["governed_charter"] == ch_arg
        recs = rcpt["per_project_receipts"] if "per_project_receipts" in rcpt else rcpt["tight_receipts"]
        assert recs[0]["gate_receipts"]["0"]["solver_calls_skipped"][expect_skipped_key] == 3

    # Verify ZERO files were written into fake_v13/tables/ (strict Zero-Mutation guarantee!)
    assert list((fake_v13 / "tables").iterdir()) == []


def test_23_config_parity_vs_v12_and_clean_v13_docstrings():
    """Anti-Cherry-Picking + V12-M5: exact 8-block parity vs v1.2 config and zero stale 'for v1.1/v1.2' docstrings."""
    v12_cfg = read_json(V13_DIR / "tables" / "legacy_v13_ref" / "v12_config.json")
    for preserved_key in (
        "alpha", "lambdas", "clean_5_modes", "shared_model_params",
        "track_a_tawos", "track_b_mslib", "meta_audit_gate_thresholds",
    ):
        assert CFG[preserved_key] == v12_cfg[preserved_key], f"Config drift vs v1.2 in {preserved_key}!"
    # v1.4 adds only `bayes_voi_flip_rates` inside sensitivity_pack; all v1.2/v1.3 keys stay identical.
    sp_v14_legacy = {k: v for k, v in CFG["sensitivity_pack"].items() if k != "bayes_voi_flip_rates"}
    assert sp_v14_legacy == v12_cfg["sensitivity_pack"], "Config drift vs v1.2 in sensitivity_pack legacy keys!"

    for folder in (V13_DIR / "src", V13_DIR / "tools"):
        for py_file in sorted(folder.glob("*.py")):
            tree = ast.parse(py_file.read_text(encoding="utf-8"))
            doc = ast.get_docstring(tree) or ""
            assert "for v1.1" not in doc, f"Stale 'for v1.1' in module docstring of {py_file.name}"
            assert "for v1.2" not in doc, f"Stale 'for v1.2' in module docstring of {py_file.name}"


def test_24_postbuild_report_worstfeas_no_zero_sci_no_zero_bytes():
    """Closes V12-S4, V12-M1, V12-M4, V12-M5 after Stage 4 report generation."""
    rep_p = V13_DIR / "V1_3_TECHNICAL_REPORT.md"
    ho_p = V13_DIR / "HANDOFF_FOR_AUDITOR_V13.md"
    if not rep_p.exists():
        return
    rep_txt = rep_p.read_text(encoding="utf-8")
    ho_txt = ho_p.read_text(encoding="utf-8")

    # V12-M1: zero '0.00e+00' truncated p-values
    assert "0.00e+00" not in rep_txt, "Found forbidden '0.00e+00' in V1_3_TECHNICAL_REPORT.md"
    assert "0.00e+00" not in ho_txt, "Found forbidden '0.00e+00' in HANDOFF_FOR_AUDITOR_V13.md"

    # V12-S1, S2, S3, S4 presence checks
    assert "NamedQuota_Only" in rep_txt
    assert "NamedQuota_Plus_AdminBan" in rep_txt
    assert "NamedQuota_PersTax_NonNegTau_WBB_IR" in rep_txt
    assert "All_30" in rep_txt
    assert rep_txt.count("WorstFeasFB") >= 10, "WorstFeasFB missing from one or more primary tables!"

    # V12-M5: Zero-Mutation Auditor commands
    assert "--governed-out-dir" in ho_txt

    # V12-M4: zero 0-byte files in tables/ and data/
    for sub in (V13_DIR / "tables", V13_DIR / "data"):
        if sub.exists():
            for p in sub.rglob("*"):
                if p.is_file():
                    assert p.stat().st_size > 0, f"Zero-byte dead file detected (V12-M4): {p}"


if __name__ == "__main__":
    extra_args = sys.argv[1:]
    base_args = [__file__] if ("-v" in extra_args or "--verbose" in extra_args) else [__file__, "-v"]
    sys.exit(pytest.main(base_args + extra_args))
