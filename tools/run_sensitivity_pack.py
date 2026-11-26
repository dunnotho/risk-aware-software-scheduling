# redo/baseline/versions/v1_3/tools/run_sensitivity_pack.py
"""
Stage 3B Runner — 7-Module Sensitivity & Counterfactual Ablation Pack for v1.3 (Closes V12-S3):
  --part core:
    1. NCU vs Raw_CU & Interior expansion_fee sweep (c_exp in {6,25,35,46,50,55} + leak-free 20% B0_train)
       under ACTUAL DEPLOYED E_OOS (bit-exact matched vs Track B).
    2. Stratified mc_draws in {16, 32, 64, 128, 256}: 2D_TauSigma_Opt (Prohibited) & 2D_TauSigma_Unique (SymLP).
    3. 3x3 Counterfactual Mitigation Sensitivity Grid (efficacy_discount x cost_mult) under Actual E_OOS.
    5. Fair B6b-2 Reactive 2-Stage Stability Trade-off (q in {0.50, 0.75, 0.90} + Proactive_SAA Stage 1 x kappa).
    6. Structural Ablations: TeamShare D_proj, B6a variants (z=1.282, Cut-and-Paste 50%), Recalibrated Binary 0.50d.
  --part goodhart_all30 (Closes V12-S3):
    4. Full-Cohort Goodhart Signal-Gaming Sensitivity (eta in {0.0, 0.15, 0.30, 0.50}) across ALL 30 CORE Track B
       projects (`All_30`, `Set1_14`, `Set5_16` + backward-diff `All_14`) for ALL 4 `(Tight, Calibrated) x (lam=0, 1/4)`
       regimes, exporting `CoinFlip_NetVOI (eta=0.50)`, `Information_Pure_NetVOI = NetVOI(0) - NetVOI(0.50)`,
       and per-project x=0 OOS shift dissection for `Calibrated lam=1/4 Set5_16`.
  --part optb_bridge (Closes V12-S3):
    7. Option A vs Option B (NoPostSP only) Bridge Counterfactual on Track B All_14 (`Tight & Calibrated`, `lam in {0, 1/4}`)
       evaluated at BOTH `eta=0.0` AND `eta=0.50` to export explicit `OptionB_Information_Pure_NetVOI` alongside Option A.

Executed via `research_tools/run_audited.py --timeout 1500 --workers 6`.
"""
import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as F
from pathlib import Path
import statistics
import sys
import time

V13_DIR = Path(__file__).resolve().parents[1]
if str(V13_DIR) not in sys.path:
    sys.path.insert(0, str(V13_DIR))

from src.baselines_external import (
    solve_b6b2_reactive_2stage_policy,
    solve_external_and_trivial_baselines,
)
from src.common_v13 import (
    get_workers,
    read_csv_rows,
    read_json,
    read_jsonl,
    u64_from_seed,
    write_csv_rows,
    write_json,
)
from src.evaluator_v13 import evaluate_project_on_truth
from src.mslib_clean_adapter import (
    CleanScheduleBank,
    build_action_modes,
    build_clean_mslib_context,
    load_mslib_parsed,
    mslib5_filename_for_id,
)
from src.solver_2d_chebyshev import (
    compute_regret_2d,
    j_sys_exact,
    solve_1d_and_2d_pricing,
    team_jt_phys_map,
)
from src.solver_named_quota import solve_named_quota_perstax
from src.tawos_tier1_pipeline import (
    build_empirical_cond_bank,
    laws_from_cond_bank,
    posterior_weights_for_signal,
)


def _pooled_truth_z_bank(groups, pools, eval_seeds, bpid, mode="empirical_bootstrap"):
    """Exact bit-matched Track B pooled-320 truth builder (tag == f'{bpid}_{mode}_b{bi}')."""
    bks = [
        build_empirical_cond_bank(groups, pools, 64, int(sd), f"{bpid}_{mode}_b{bi}", mode=mode)
        for bi, sd in enumerate(eval_seeds)
    ]
    pooled = {}
    for z in (0, 1):
        acc = defaultdict(lambda: F(0))
        for bk in bks:
            for y, py in bk[z]:
                acc[y] += py / F(len(bks))
        pooled[z] = sorted(acc.items())
    return pooled


def _binary_bank(groups, draws, seed, tag, p_z0=F(1, 5), p_z1=F(11, 20)):
    """Legacy binary 0.50d shock bank for backward continuity ablation."""
    bank = {}
    w = F(1, draws)
    scale = 1 << 64
    for z, pz in ((0, p_z0), (1, p_z1)):
        acc = defaultdict(lambda: F(0))
        for m in range(draws):
            vec = tuple(
                F(1) if F(u64_from_seed("bin_ablat", seed, tag, z, j, m), scale) < (pz + (F(1, 10) if g else F(0))) else F(0)
                for j, g in enumerate(groups)
            )
            acc[vec] += w
        bank[z] = sorted(acc.items())
    return bank


def _make_calibrated_context(c_tight: dict, slack_cal: str) -> dict:
    c_cal = dict(c_tight)
    sr = F(slack_cal)
    c_cal["deadline_slack_ratio"] = str(sr)
    c_cal["deadlines"] = [str(int((F(fin) * sr) // 1)) for fin in c_cal["det_team_finishes"]]
    c_cal["project_deadline"] = str(int((F(c_cal["det_dynamic_makespan"]) * sr) // 1))
    c_cal.pop("_v12_meta", None)
    return c_cal


# ---------------------------------------------------------------------------
# PART 1: Core Modules 1, 2, 3, 5, 6 (Actual E_OOS + bit-exact vs Track B)
# ---------------------------------------------------------------------------
def _core_project_worker(bundle):
    t_w = time.perf_counter()
    c_ncu, zname, fname, cfg, bridge_dec, bridge_truth = bundle
    bpid = c_ncu["base_project_id"]
    stag = c_ncu["subset_tag"]
    shared_cfg = cfg["shared_model_params"]
    sp_cfg = cfg["sensitivity_pack"]
    eval_seeds = cfg["track_b_mslib"]["eval_seeds"]
    ev_fee = F(shared_cfg["evidence_fee_ncu"])
    prior_z = [F(v) for v in bridge_dec["prior_z"]]
    chan = [F(v) for v in bridge_dec["signal_channel_p_x1_given_z"]]
    symlp_max_cells = int(shared_cfg["symlp_max_cells_k_le_4"])

    parsed = load_mslib_parsed(zname, fname)

    cbank128 = build_empirical_cond_bank(c_ncu["groups"], bridge_dec["pools"], 128, int(c_ncu["mc_seed"]), bpid)
    pooled_z_bank = _pooled_truth_z_bank(c_ncu["groups"], bridge_truth["pools"], eval_seeds, bpid)
    laws_emp = laws_from_cond_bank(pooled_z_bank, prior_z, chan)

    weights_map = {
        "masked": posterior_weights_for_signal(prior_z, chan, None),
        "0": posterior_weights_for_signal(prior_z, chan, 0),
        "1": posterior_weights_for_signal(prior_z, chan, 1),
    }

    sched_ncu = CleanScheduleBank(c_ncu, cbank128)
    pstats_ncu = {sk: sched_ncu.stats_for_weights(w0, w1) for sk, (w0, w1) in weights_map.items()}
    tvars_ncu = {sk: sched_ncu.task_duration_variances(w0, w1) for sk, (w0, w1) in weights_map.items()}

    eval_sig_cache = {}
    eval_b6b2_cache = {}

    SENS_MECHS_KEEP = (
        "B0_Det_MSRCPSP", "B6a_CCPM_RSEM", "AdminBan_Pess",
        "2D_TauSigma_Opt", "2D_TauSigma_Pess", "2D_TauSigma_Unique",
        "NamedQuota_Only", "NamedQuota_Plus_AdminBan",
        "NamedQuota_PersTax_NonNegTau", "NamedQuota_PersTax_Unconstrained",
        "B6b1_Proactive_SAA",
    )

    def quick_solve_eval(
        c_ctx, sched_obj, pstats_map, tvars_map, fee_val, eff_disc=F(1), laws_use=None,
        b6a_z=1.645, b6a_mode="rsem", include_nq=True, use_shared_eval_cache=True,
    ):
        c_tmp = dict(c_ctx)
        c_tmp["expansion_fee"] = str(fee_val)
        decs = {"0": {}}
        for sk in ("masked", "0", "1"):
            w0, w1 = weights_map[sk]
            b_o = solve_external_and_trivial_baselines(
                c_tmp, pstats_map[sk], tvars_map[sk], sched_obj.feas, sched_obj.feas_sets, F(0), fee_val,
                b6a_z=b6a_z, b6a_mode=b6a_mode,
            )
            ref = b_o["reference"]
            p_o = solve_1d_and_2d_pricing(
                c_tmp, pstats_map[sk], sched_obj.feas, sched_obj.feas_sets, F(0), fee_val,
                ref["jt_phys"], ref["j_sys"], ref["leader_rho"], symlp_max_cells=symlp_max_cells,
            )
            merged = {**b_o["mechanisms"], **p_o["mechanisms"]}
            if include_nq:
                v_o = solve_named_quota_perstax(
                    c_tmp, pstats_map[sk], sched_obj.feas, F(0), fee_val,
                    ref["jt_phys"], ref["j_sys"], ref["leader_rho"],
                    sched=sched_obj, w0=w0, w1=w1, solve_unconstrained_ablation=True,
                )
                merged.update(v_o["mechanisms"])
            decs["0"][sk] = {mk: merged[mk] for mk in SENS_MECHS_KEEP if mk in merged}
        return decs, evaluate_project_on_truth(
            c_tmp, decs, {}, laws_use or laws_emp, ev_fee, efficacy_discount=eff_disc,
            compute_oos_regret=False, compute_oos_uniqueness=False,
            shared_eval_sig_cache=eval_sig_cache if use_shared_eval_cache else None,
            run_eacgr=False, fast_lam0=True,
        )

    # --- MODULE 1: NCU vs Raw_CU + expansion_fee sweep ---
    mod1_rows = []
    fee_default = F(shared_cfg["expansion_fee_ncu"])
    b0_train_ncu = float(pstats_ncu["masked"][(0, 0, 0)]["total"]["mean"])
    fee_20pct_train = F(max(1, int(round(0.20 * b0_train_ncu * 4.0))), 4)

    base_decs = None
    ev_ref0 = None
    for fee_lbl, fee_v in [(s, F(s)) for s in sp_cfg["expansion_fee_grid_ncu"]] + [("20pct_B0_train", fee_20pct_train)]:
        decs_f, ev_f = quick_solve_eval(c_ncu, sched_ncu, pstats_ncu, tvars_ncu, fee_v, include_nq=True)
        if fee_lbl == str(shared_cfg["expansion_fee_ncu"]):
            base_decs = decs_f
            ev_ref0 = ev_f
        b0_oos = ev_f["metrics"][("0", "evidence", "B0_Det_MSRCPSP")]["J_sys_cond"]
        mod1_rows.append({
            "scale_mode": "NCU_Norm100",
            "subset": stag,
            "project": bpid,
            "fee_label": fee_lbl,
            "expansion_fee": float(fee_v),
            "b0_train": round(b0_train_ncu, 4),
            "fee_pct_B0_oos": round(100.0 * float(fee_v) / max(1e-9, b0_oos), 2),
            "B0": b0_oos,
            "B6a": ev_f["metrics"][("0", "evidence", "B6a_CCPM_RSEM")]["J_sys_cond"],
            "2D_Opt": ev_f["metrics"][("0", "evidence", "2D_TauSigma_Opt")]["J_sys_cond"],
            "2D_Pess": ev_f["metrics"][("0", "evidence", "2D_TauSigma_Pess")]["J_sys_cond"],
            "2D_Unique": ev_f["metrics"][("0", "evidence", "2D_TauSigma_Unique")]["J_sys_cond"],
            "2D_Unique_astar": ev_f["metrics"][("0", "evidence", "2D_TauSigma_Unique")]["J_sys_cond_astar_train"],
            "NamedQuota_Only": ev_f["metrics"][("0", "evidence", "NamedQuota_Only")]["J_sys_cond"],
            "NamedQuota_Plus_AdminBan": ev_f["metrics"][("0", "evidence", "NamedQuota_Plus_AdminBan")]["J_sys_cond"],
            "NamedQuota_NonNegTau": ev_f["metrics"][("0", "evidence", "NamedQuota_PersTax_NonNegTau")]["J_sys_cond"],
            "NamedQuota_NonNegTau_astar": ev_f["metrics"][("0", "evidence", "NamedQuota_PersTax_NonNegTau")]["J_sys_cond_astar_train"],
            "NamedQuota_Unconstrained": ev_f["metrics"][("0", "evidence", "NamedQuota_PersTax_Unconstrained")]["J_sys_cond"],
            "exp_prob_2D_Unique": ev_f["metrics"][("0", "evidence", "2D_TauSigma_Unique")]["expansion_prob"],
            "exp_prob_NamedQuota_NonNegTau": ev_f["metrics"][("0", "evidence", "NamedQuota_PersTax_NonNegTau")]["expansion_prob"],
            "NetVOI_2D_Pess": ev_f["voi"][("0", "2D_TauSigma_Pess")]["net_voi_cond_1x"],
            "NetVOI_2D_Unique": ev_f["voi"][("0", "2D_TauSigma_Unique")]["net_voi_cond_1x"],
            "NetVOI_NamedQuota_NonNegTau": ev_f["voi"][("0", "NamedQuota_PersTax_NonNegTau")]["net_voi_cond_1x"],
        })

    c_raw = build_clean_mslib_context(bpid, parsed, stag, shared_cfg, k_teams=3, scale_mode="Raw_CU", mc_seed=int(c_ncu["mc_seed"]))
    sched_raw = CleanScheduleBank(c_raw, cbank128, shared_sig_cache=sched_ncu.sig_cache)
    pstats_raw = {sk: sched_raw.stats_for_weights(w0, w1) for sk, (w0, w1) in weights_map.items()}
    tvars_raw = {sk: sched_raw.task_duration_variances(w0, w1) for sk, (w0, w1) in weights_map.items()}
    _, ev_raw = quick_solve_eval(c_raw, sched_raw, pstats_raw, tvars_raw, F(1), include_nq=False)
    b0_raw = ev_raw["metrics"][("0", "evidence", "B0_Det_MSRCPSP")]["J_sys_cond"]
    mod1_rows.append({
        "scale_mode": "Raw_CU",
        "subset": stag,
        "project": bpid,
        "fee_label": "1_Raw",
        "expansion_fee": 1.0,
        "b0_train": round(float(pstats_raw["masked"][(0, 0, 0)]["total"]["mean"]), 4),
        "fee_pct_B0_oos": round(100.0 / max(1e-9, b0_raw), 2),
        "B0": b0_raw,
        "B6a": ev_raw["metrics"][("0", "evidence", "B6a_CCPM_RSEM")]["J_sys_cond"],
        "2D_Opt": ev_raw["metrics"][("0", "evidence", "2D_TauSigma_Opt")]["J_sys_cond"],
        "2D_Pess": ev_raw["metrics"][("0", "evidence", "2D_TauSigma_Pess")]["J_sys_cond"],
        "2D_Unique": ev_raw["metrics"][("0", "evidence", "2D_TauSigma_Unique")]["J_sys_cond"],
        "2D_Unique_astar": ev_raw["metrics"][("0", "evidence", "2D_TauSigma_Unique")]["J_sys_cond_astar_train"],
        "NamedQuota_Only": None,
        "NamedQuota_Plus_AdminBan": None,
        "NamedQuota_NonNegTau": None,
        "NamedQuota_NonNegTau_astar": None,
        "NamedQuota_Unconstrained": None,
        "exp_prob_2D_Unique": ev_raw["metrics"][("0", "evidence", "2D_TauSigma_Unique")]["expansion_prob"],
        "exp_prob_NamedQuota_NonNegTau": None,
        "NetVOI_2D_Pess": ev_raw["voi"][("0", "2D_TauSigma_Pess")]["net_voi_cond_1x"],
        "NetVOI_2D_Unique": ev_raw["voi"][("0", "2D_TauSigma_Unique")]["net_voi_cond_1x"],
        "NetVOI_NamedQuota_NonNegTau": None,
    })

    # --- MODULE 2: Stratified mc_draws in {16, 32, 64, 128, 256} ---
    mod2_rows = []
    sched_truth_0 = CleanScheduleBank(c_ncu, {0: laws_emp[0][1], 1: laws_emp[1][1]}, shared_sig_cache=sched_ncu.sig_cache)
    true_ps_x = {
        0: sched_truth_0.stats_for_weights(F(1), F(0)),
        1: sched_truth_0.stats_for_weights(F(0), F(1)),
    }
    true_jt_x = {
        0: team_jt_phys_map(sched_ncu.feas[1], true_ps_x[0], F(0), 3),
        1: team_jt_phys_map(sched_ncu.feas[1], true_ps_x[1], F(0), 3),
    }
    modes = c_ncu["action_modes"]
    for n_mc in sp_cfg["mc_draws_grid"]:
        cb_mc = cbank128 if n_mc == 128 else build_empirical_cond_bank(c_ncu["groups"], bridge_dec["pools"], int(n_mc), int(c_ncu["mc_seed"]) + 100, bpid)
        sch_mc = sched_ncu if n_mc == 128 else CleanScheduleBank(c_ncu, cb_mc, shared_sig_cache=sched_ncu.sig_cache)
        for x in (0, 1):
            w0, w1 = weights_map[str(x)]
            ps_m = sch_mc.stats_for_weights(w0, w1)
            p_o = solve_1d_and_2d_pricing(
                c_ncu, ps_m, sch_mc.feas, sch_mc.feas_sets, F(0), fee_default,
                symlp_max_cells=symlp_max_cells,
            )
            for m_lbl, gov_tag in (("2D_TauSigma_Opt", "Prohibited_Optimistic"), ("2D_TauSigma_Unique", "Admissible_SymLP")):
                dm = p_o["mechanisms"][m_lbl]
                if dm["status"] != "OK":
                    continue
                u_s = int(dm["u"])
                a_s = tuple(dm["action"])
                tau_op, sig_op = F(dm["tau"]), F(dm["sigma"])
                v_lb = dm["vertex_lb"]
                r_by_p = {
                    p: compute_regret_2d(p, sch_mc.feas_sets[u_s], true_jt_x[x], modes, F(0), tau_op, sig_op)[0]
                    for p in sch_mc.feas[u_s]
                }
                reg_op = float(r_by_p[a_s])
                reg_vt = float(compute_regret_2d(a_s, sch_mc.feas_sets[u_s], true_jt_x[x], modes, F(0), F(v_lb[0]), F(v_lb[1]))[0])
                eq_oos = [p for p in sch_mc.feas[u_s] if r_by_p[p] == 0]
                ja_oos = j_sys_exact(u_s, a_s, true_ps_x[x], F(0), fee_default)
                if eq_oos:
                    jp_oos = max(j_sys_exact(u_s, e, true_ps_x[x], F(0), fee_default) for e in eq_oos)
                    pess_exc_ne = float(jp_oos - ja_oos)
                else:
                    min_e = min(r_by_p.values())
                    me_set = [p for p in sch_mc.feas[u_s] if r_by_p[p] == min_e]
                    jp_oos = max(j_sys_exact(u_s, e, true_ps_x[x], F(0), fee_default) for e in me_set)
                    pess_exc_ne = None
                mod2_rows.append({
                    "subset": stag,
                    "project": bpid,
                    "mc_draws": int(n_mc),
                    "signal": x,
                    "mechanism": m_lbl,
                    "governance_label": gov_tag,
                    "operating_radius": round(float(dm.get("chebyshev_margin", 0.0)), 4),
                    "regret_vertex_lb": reg_vt,
                    "regret_operating": reg_op,
                    "n_eq_oos": len(eq_oos),
                    "eq_oos_empty": len(eq_oos) == 0,
                    "exact_astar_unique_oos": (eq_oos == [a_s]),
                    "eq_oos_multi": (len(eq_oos) >= 2),
                    "oos_pess_excess_nonempty": pess_exc_ne,
                    "oos_pess_excess_full_mineps": float(jp_oos - ja_oos),
                    "actual_eoos_pess": float(jp_oos),
                })

    # --- MODULE 3: 3x3 Counterfactual Mitigation Sensitivity Grid ---
    mod3_rows = []
    for ed_s in sp_cfg["efficacy_discounts"]:
        ed = F(ed_s)
        sch_ed = sched_ncu if ed == 1 else CleanScheduleBank(c_ncu, cbank128, efficacy_discount=ed, shared_sig_cache=sched_ncu.sig_cache)
        tv_ed = tvars_ncu if ed == 1 else {sk: sch_ed.task_duration_variances(w0, w1) for sk, (w0, w1) in weights_map.items()}
        for cm_s in sp_cfg["cost_mults"]:
            cm = F(cm_s)
            c_cm = dict(c_ncu)
            c_cm["action_modes"] = build_action_modes(3, F(shared_cfg["unit_mitigation_cost"]), cost_mult=cm)
            c_cm.pop("_v12_meta", None)
            sch_use = sch_ed if cm == 1 else CleanScheduleBank(c_cm, cbank128, efficacy_discount=ed, shared_sig_cache=sch_ed.sig_cache)
            ps_use = {sk: sch_use.stats_for_weights(w0, w1) for sk, (w0, w1) in weights_map.items()}
            _, ev_g = quick_solve_eval(c_cm, sch_use, ps_use, tv_ed, fee_default, eff_disc=ed, include_nq=True)
            mod3_rows.append({
                "subset": stag,
                "project": bpid,
                "efficacy_discount": float(ed),
                "cost_mult": float(cm),
                "B0": ev_g["metrics"][("0", "evidence", "B0_Det_MSRCPSP")]["J_sys_cond"],
                "B6a": ev_g["metrics"][("0", "evidence", "B6a_CCPM_RSEM")]["J_sys_cond"],
                "AdminBan_Pess": ev_g["metrics"][("0", "evidence", "AdminBan_Pess")]["J_sys_cond"],
                "2D_Pess": ev_g["metrics"][("0", "evidence", "2D_TauSigma_Pess")]["J_sys_cond"],
                "2D_Unique": ev_g["metrics"][("0", "evidence", "2D_TauSigma_Unique")]["J_sys_cond"],
                "2D_Unique_astar": ev_g["metrics"][("0", "evidence", "2D_TauSigma_Unique")]["J_sys_cond_astar_train"],
                "NamedQuota_NonNegTau": ev_g["metrics"][("0", "evidence", "NamedQuota_PersTax_NonNegTau")]["J_sys_cond"],
                "FirstBest": ev_g["metrics"][("0", "evidence", "B6b1_Proactive_SAA")]["J_sys_cond"],
            })

    # --- MODULE 5: Fair B6b-2 Reactive 2-Stage Stability Trade-off ---
    mod5_rows = []
    ref_2d_pess = ev_ref0["metrics"][("0", "evidence", "2D_TauSigma_Pess")]["J_sys_cond"]
    ref_2d_uniq = ev_ref0["metrics"][("0", "evidence", "2D_TauSigma_Unique")]["J_sys_cond"]
    ref_2d_uniq_ast = ev_ref0["metrics"][("0", "evidence", "2D_TauSigma_Unique")]["J_sys_cond_astar_train"]
    ref_nq = ev_ref0["metrics"][("0", "evidence", "NamedQuota_PersTax_NonNegTau")]["J_sys_cond"]
    ref_fb = ev_ref0["metrics"][("0", "evidence", "B6b1_Proactive_SAA")]["J_sys_cond"]
    nd_s2 = (
        int(shared_cfg["b6b2_stage2_unbiased_draws_large"])
        if (int(c_ncu["real_task_count"]) >= 90 or int(c_ncu["workforce_count"]) >= 40)
        else int(shared_cfg["b6b2_stage2_unbiased_draws"])
    )
    b0_stub = {
        "0": {sk: {"B0_Det_MSRCPSP": base_decs["0"][sk]["B0_Det_MSRCPSP"]} for sk in ("masked", "0", "1")}
    }
    stage1_configs = [(f"q={float(qv):.2f}", "quantile", float(qv)) for qv in sp_cfg["reactive_quantiles"]] + [
        ("Proactive_SAA", "proactive_saa", None)
    ]
    for s1_lbl, s1_mode, q_val in stage1_configs:
        s1_override = None
        d2_cache_local = {}
        for kap_s in sp_cfg["reactive_kappas"]:
            kap = F(kap_s)
            pol = solve_b6b2_reactive_2stage_policy(
                c_ncu, cbank128, weights_map["masked"], {"0": weights_map["0"], "1": weights_map["1"]},
                sched_ncu.feas, F(0), fee_default,
                quantile_q=q_val if q_val is not None else 0.75,
                kappa=kap, stage1_mode=s1_mode, pstats_by_state=pstats_ncu,
                n_draws_s2=nd_s2, stage1_override=s1_override, dispatch_2stage_cache=d2_cache_local,
            )
            if s1_override is None:
                s1_override = (pol["u0"], tuple(pol["a0"]))
            ev_b2 = evaluate_project_on_truth(
                c_ncu, b0_stub, {"0": pol}, laws_emp, ev_fee,
                compute_oos_regret=False, compute_oos_uniqueness=False,
                shared_eval_sig_cache=eval_sig_cache, shared_b6b2_cache=eval_b6b2_cache,
                run_eacgr=False, fast_lam0=True,
            )
            m_b2 = ev_b2["metrics"][("0", "evidence", "B6b2_Reactive_2Stage")]
            mod5_rows.append({
                "subset": stag,
                "project": bpid,
                "stage1_spec": s1_lbl,
                "kappa": float(kap),
                "B6b2_Jsys": m_b2["J_sys_cond"],
                "B6b2_Makespan": m_b2["expected_makespan"],
                "B6b2_Stability_Cost": m_b2["mean_stability_cost"],
                "Proactive_2D_Pess_Jsys": ref_2d_pess,
                "Proactive_2D_Unique_Jsys": ref_2d_uniq,
                "Proactive_2D_Unique_astar_Jsys": ref_2d_uniq_ast,
                "Proactive_NamedQuota_NonNegTau_Jsys": ref_nq,
                "Proactive_B6b1_SAA_Jsys": ref_fb,
                "Proactive_2D_Unique_beats_B6b2": ref_2d_uniq < m_b2["J_sys_cond"],
                "Proactive_NamedQuota_beats_B6b2": ref_nq < m_b2["J_sys_cond"],
            })

    # --- MODULE 6: Structural Ablations ---
    mod6_rows = []
    c_ts = build_clean_mslib_context(bpid, parsed, stag, shared_cfg, k_teams=3, scale_mode="NCU_Norm100", q_proj_mode="team_share", mc_seed=int(c_ncu["mc_seed"]))
    sch_ts = CleanScheduleBank(c_ts, cbank128, shared_sig_cache=sched_ncu.sig_cache)
    ps_ts = {sk: sch_ts.stats_for_weights(w0, w1) for sk, (w0, w1) in weights_map.items()}
    tv_ts = {sk: sch_ts.task_duration_variances(w0, w1) for sk, (w0, w1) in weights_map.items()}
    _, ev_ts = quick_solve_eval(c_ts, sch_ts, ps_ts, tv_ts, fee_default, include_nq=True)
    mod6_rows.append({
        "ablation": "D_proj_TeamShare_q0.5",
        "subset": stag,
        "project": bpid,
        "fee_ncu": float(fee_default),
        "B0": ev_ts["metrics"][("0", "evidence", "B0_Det_MSRCPSP")]["J_sys_cond"],
        "B6a": ev_ts["metrics"][("0", "evidence", "B6a_CCPM_RSEM")]["J_sys_cond"],
        "2D_Pess": ev_ts["metrics"][("0", "evidence", "2D_TauSigma_Pess")]["J_sys_cond"],
        "2D_Unique": ev_ts["metrics"][("0", "evidence", "2D_TauSigma_Unique")]["J_sys_cond"],
        "2D_Unique_astar": ev_ts["metrics"][("0", "evidence", "2D_TauSigma_Unique")]["J_sys_cond_astar_train"],
        "NamedQuota_NonNegTau": ev_ts["metrics"][("0", "evidence", "NamedQuota_PersTax_NonNegTau")]["J_sys_cond"],
        "FirstBest": ev_ts["metrics"][("0", "evidence", "B6b1_Proactive_SAA")]["J_sys_cond"],
        "ExpProb_2D_Unique": ev_ts["metrics"][("0", "evidence", "2D_TauSigma_Unique")]["expansion_prob"],
        "ExpProb_NamedQuota": ev_ts["metrics"][("0", "evidence", "NamedQuota_PersTax_NonNegTau")]["expansion_prob"],
    })
    for lbl, bz, bm in (("B6a_RSEM_z1.282", 1.282, "rsem"), ("B6a_CutAndPaste_50pct", 1.645, "cut_and_paste")):
        _, ev_b6 = quick_solve_eval(c_ncu, sched_ncu, pstats_ncu, tvars_ncu, fee_default, b6a_z=bz, b6a_mode=bm, include_nq=False)
        mod6_rows.append({
            "ablation": lbl,
            "subset": stag,
            "project": bpid,
            "fee_ncu": float(fee_default),
            "B0": ev_b6["metrics"][("0", "evidence", "B0_Det_MSRCPSP")]["J_sys_cond"],
            "B6a": ev_b6["metrics"][("0", "evidence", "B6a_CCPM_RSEM")]["J_sys_cond"],
            "2D_Pess": ref_2d_pess,
            "2D_Unique": ref_2d_uniq,
            "2D_Unique_astar": ref_2d_uniq_ast,
            "NamedQuota_NonNegTau": ref_nq,
            "FirstBest": ref_fb,
            "ExpProb_2D_Unique": ev_ref0["metrics"][("0", "evidence", "2D_TauSigma_Unique")]["expansion_prob"],
            "ExpProb_NamedQuota": ev_ref0["metrics"][("0", "evidence", "NamedQuota_PersTax_NonNegTau")]["expansion_prob"],
        })

    c_bin = build_clean_mslib_context(bpid, parsed, stag, shared_cfg, k_teams=3, scale_mode="NCU_Norm100", shock_mode="additive", mc_seed=int(c_ncu["mc_seed"]))
    cb_bin = _binary_bank(c_bin["groups"], 128, int(c_bin["mc_seed"]), bpid)
    sch_bin = CleanScheduleBank(c_bin, cb_bin)
    ps_bin = {sk: sch_bin.stats_for_weights(w0, w1) for sk, (w0, w1) in weights_map.items()}
    tv_bin = {sk: sch_bin.task_duration_variances(w0, w1) for sk, (w0, w1) in weights_map.items()}
    b0_train_bin = float(ps_bin["masked"][(0, 0, 0)]["total"]["mean"])
    fee_bin_20pct = F(max(1, int(round(0.20 * b0_train_bin * 4.0))), 4)
    eval_bin_bk = _binary_bank(c_bin["groups"], 256, int(eval_seeds[0]), bpid + "_truth")
    laws_bin = laws_from_cond_bank(eval_bin_bk, prior_z, chan)
    _, ev_bin = quick_solve_eval(c_bin, sch_bin, ps_bin, tv_bin, fee_bin_20pct, laws_use=laws_bin, include_nq=True, use_shared_eval_cache=False)
    mod6_rows.append({
        "ablation": "Binary_0.50d_Shock_Recalibrated_20pctB0train",
        "subset": stag,
        "project": bpid,
        "fee_ncu": float(fee_bin_20pct),
        "B0": ev_bin["metrics"][("0", "evidence", "B0_Det_MSRCPSP")]["J_sys_cond"],
        "B6a": ev_bin["metrics"][("0", "evidence", "B6a_CCPM_RSEM")]["J_sys_cond"],
        "2D_Pess": ev_bin["metrics"][("0", "evidence", "2D_TauSigma_Pess")]["J_sys_cond"],
        "2D_Unique": ev_bin["metrics"][("0", "evidence", "2D_TauSigma_Unique")]["J_sys_cond"],
        "2D_Unique_astar": ev_bin["metrics"][("0", "evidence", "2D_TauSigma_Unique")]["J_sys_cond_astar_train"],
        "NamedQuota_NonNegTau": ev_bin["metrics"][("0", "evidence", "NamedQuota_PersTax_NonNegTau")]["J_sys_cond"],
        "FirstBest": ev_bin["metrics"][("0", "evidence", "B6b1_Proactive_SAA")]["J_sys_cond"],
        "ExpProb_2D_Unique": ev_bin["metrics"][("0", "evidence", "2D_TauSigma_Unique")]["expansion_prob"],
        "ExpProb_NamedQuota": ev_bin["metrics"][("0", "evidence", "NamedQuota_PersTax_NonNegTau")]["expansion_prob"],
    })

    print(f"  [sens core v1.3] {bpid} ({stag}) done in {time.perf_counter() - t_w:.1f}s", flush=True)
    return {"project": bpid, "mod1": mod1_rows, "mod2": mod2_rows, "mod3": mod3_rows, "mod5": mod5_rows, "mod6": mod6_rows}


# ---------------------------------------------------------------------------
# PART 2A: Full All_30 Goodhart Signal-Gaming Sensitivity (Closes V12-S3!)
# ---------------------------------------------------------------------------
def _goodhart_all30_worker(bundle):
    t_w = time.perf_counter()
    c_tight, in_all14, cfg, br_dec, br_tr = bundle
    bpid = c_tight["base_project_id"]
    stag = c_tight["subset_tag"]
    shared_cfg = cfg["shared_model_params"]
    sp_cfg = cfg["sensitivity_pack"]
    eval_seeds = cfg["track_b_mslib"]["eval_seeds"]
    ev_fee = F(shared_cfg["evidence_fee_ncu"])
    slack_cal = shared_cfg["calibrated_regime"]["deadline_slack_ratio"]
    symlp_max_cells = int(shared_cfg["symlp_max_cells_k_le_4"])

    c_cal = _make_calibrated_context(c_tight, slack_cal)
    prior_z = [F(v) for v in br_dec["prior_z"]]
    chan = [F(v) for v in br_dec["signal_channel_p_x1_given_z"]]
    wmap = {
        "masked": posterior_weights_for_signal(prior_z, chan, None),
        "0": posterior_weights_for_signal(prior_z, chan, 0),
        "1": posterior_weights_for_signal(prior_z, chan, 1),
    }
    cbank_dec = build_empirical_cond_bank(c_tight["groups"], br_dec["pools"], 128, int(c_tight["mc_seed"]), bpid)
    pooled_z = _pooled_truth_z_bank(c_tight["groups"], br_tr["pools"], eval_seeds, bpid)
    sched_shared_sig = {}
    eval_sig_cache = {}
    mod4_rows = []
    shift_diag_rows = []

    for regime_tag, c_src in (("tight", c_tight), ("calibrated", c_cal)):
        c_use = dict(c_src)
        sched = CleanScheduleBank(c_use, cbank_dec, shared_sig_cache=sched_shared_sig)
        ps_map = {sk: sched.stats_for_weights(w0, w1) for sk, (w0, w1) in wmap.items()}
        tv_map = {sk: sched.task_duration_variances(w0, w1) for sk, (w0, w1) in wmap.items()}
        if regime_tag == "calibrated":
            b0_tr = float(ps_map["masked"][(0, 0, 0)]["total"]["mean"])
            fee = F(max(1, int(round(0.20 * b0_tr * 4.0))), 4)
            c_use["expansion_fee"] = str(fee)
        else:
            fee = F(c_use["expansion_fee"])

        decs = {}
        for lm in ("0", "1/4"):
            lam = F(lm)
            decs[lm] = {}
            for sk in ("masked", "0", "1"):
                w0, w1 = wmap[sk]
                bo = solve_external_and_trivial_baselines(c_use, ps_map[sk], tv_map[sk], sched.feas, sched.feas_sets, lam, fee)
                ref = bo["reference"]
                po = solve_1d_and_2d_pricing(
                    c_use, ps_map[sk], sched.feas, sched.feas_sets, lam, fee,
                    ref["jt_phys"], ref["j_sys"], ref["leader_rho"], symlp_max_cells=symlp_max_cells,
                )
                vo = solve_named_quota_perstax(
                    c_use, ps_map[sk], sched.feas, lam, fee,
                    ref["jt_phys"], ref["j_sys"], ref["leader_rho"],
                    sched=sched, w0=w0, w1=w1, solve_unconstrained_ablation=False, solve_admin_baselines=False,
                )
                decs[lm][sk] = {
                    "2D_TauSigma_Pess": po["mechanisms"]["2D_TauSigma_Pess"],
                    "2D_TauSigma_Unique": po["mechanisms"]["2D_TauSigma_Unique"],
                    "NamedQuota_PersTax_NonNegTau": vo["mechanisms"]["NamedQuota_PersTax_NonNegTau"],
                    "B6b1_Proactive_SAA": bo["mechanisms"]["B6b1_Proactive_SAA"],
                }

        for eta_f in sp_cfg["goodhart_flip_rates"]:
            eta = F(round(float(eta_f) * 100), 100)
            deg_ch = [(F(1) - eta) * ch + eta * (F(1) - ch) for ch in chan]
            laws_gh = laws_from_cond_bank(pooled_z, prior_z, deg_ch)
            ev_gh = evaluate_project_on_truth(
                c_use, decs, {}, laws_gh, ev_fee,
                compute_oos_regret=False, compute_oos_uniqueness=False,
                shared_eval_sig_cache=eval_sig_cache, run_eacgr=False,
            )
            for lm in ("0", "1/4"):
                dep_x0 = ev_gh["deployed_actions"][(lm, "evidence", "NamedQuota_PersTax_NonNegTau", "0")]
                dep_x1 = ev_gh["deployed_actions"][(lm, "evidence", "NamedQuota_PersTax_NonNegTau", "1")]
                dep_mk = ev_gh["deployed_actions"][(lm, "masked", "NamedQuota_PersTax_NonNegTau", "masked")]
                shift_x0 = (dep_x0["a_pess"] != dep_x0["a_astar_train"])
                shift_x1 = (dep_x1["a_pess"] != dep_x1["a_astar_train"])
                shift_mk = (dep_mk["a_pess"] != dep_mk["a_astar_train"])
                mod4_rows.append({
                    "regime": regime_tag,
                    "lambda": lm,
                    "subset": stag,
                    "project": bpid,
                    "in_all14": bool(in_all14),
                    "goodhart_flip_eta": float(eta_f),
                    "2D_Pess_Jsys": ev_gh["metrics"][(lm, "evidence", "2D_TauSigma_Pess")]["J_sys_cond"],
                    "2D_Unique_Jsys": ev_gh["metrics"][(lm, "evidence", "2D_TauSigma_Unique")]["J_sys_cond"],
                    "2D_Unique_astar_Jsys": ev_gh["metrics"][(lm, "evidence", "2D_TauSigma_Unique")]["J_sys_cond_astar_train"],
                    "NamedQuota_NonNegTau_Jsys": ev_gh["metrics"][(lm, "evidence", "NamedQuota_PersTax_NonNegTau")]["J_sys_cond"],
                    "FirstBest_Jsys": ev_gh["metrics"][(lm, "evidence", "B6b1_Proactive_SAA")]["J_sys_cond"],
                    "NetVOI_2D_Pess": ev_gh["voi"][(lm, "2D_TauSigma_Pess")]["net_voi_cond_1x"],
                    "NetVOI_2D_Unique": ev_gh["voi"][(lm, "2D_TauSigma_Unique")]["net_voi_cond_1x"],
                    "NetVOI_2D_Unique_astar": ev_gh["voi"][(lm, "2D_TauSigma_Unique")]["net_voi_cond_astar_1x"],
                    "NetVOI_NamedQuota_NonNegTau": ev_gh["voi"][(lm, "NamedQuota_PersTax_NonNegTau")]["net_voi_cond_1x"],
                    "NetVOI_NamedQuota_astar": ev_gh["voi"][(lm, "NamedQuota_PersTax_NonNegTau")]["net_voi_cond_astar_1x"],
                    "NetVOI_FirstBest": ev_gh["voi"][(lm, "B6b1_Proactive_SAA")]["net_voi_cond_1x"],
                    "NQ_evid_shift_x0": shift_x0,
                    "NQ_evid_shift_x1": shift_x1,
                    "NQ_masked_shift": shift_mk,
                })
                if regime_tag == "calibrated" and lm == "1/4" and stag.startswith("Set5_"):
                    shift_diag_rows.append({
                        "project": bpid,
                        "eta": float(eta_f),
                        "NQ_NetVOI": ev_gh["voi"][(lm, "NamedQuota_PersTax_NonNegTau")]["net_voi_cond_1x"],
                        "NQ_NetVOI_astar": ev_gh["voi"][(lm, "NamedQuota_PersTax_NonNegTau")]["net_voi_cond_astar_1x"],
                        "FB_NetVOI": ev_gh["voi"][(lm, "B6b1_Proactive_SAA")]["net_voi_cond_1x"],
                        "shift_x0": shift_x0,
                        "shift_x1": shift_x1,
                        "shift_masked": shift_mk,
                    })

    print(f"  [sens goodhart All_30 v1.3] {bpid} ({stag}) done in {time.perf_counter() - t_w:.1f}s", flush=True)
    return {"project": bpid, "mod4": mod4_rows, "shift_diag": shift_diag_rows}


# ---------------------------------------------------------------------------
# PART 2B: Option A vs Option B Bridge Counterfactual WITH OptionB Info-Pure NetVOI (V12-S3!)
# ---------------------------------------------------------------------------
def _optb_bridge_worker(bundle):
    t_w = time.perf_counter()
    c_tight, cfg, br_a_dec, br_a_tr, br_b_dec, br_b_tr = bundle
    bpid = c_tight["base_project_id"]
    stag = c_tight["subset_tag"]
    shared_cfg = cfg["shared_model_params"]
    eval_seeds = cfg["track_b_mslib"]["eval_seeds"]
    ev_fee = F(shared_cfg["evidence_fee_ncu"])
    slack_cal = shared_cfg["calibrated_regime"]["deadline_slack_ratio"]
    symlp_max_cells = int(shared_cfg["symlp_max_cells_k_le_4"])

    c_cal = _make_calibrated_context(c_tight, slack_cal)
    eval_sig_cache = {}
    mod7_rows = []

    for arm_name, br_dec, br_tr in (
        ("OptionA_Primary", br_a_dec, br_a_tr),
        ("OptionB_NoPostSP_Only", br_b_dec, br_b_tr),
    ):
        prior_z = [F(v) for v in br_dec["prior_z"]]
        chan = [F(v) for v in br_dec["signal_channel_p_x1_given_z"]]
        wmap = {
            "masked": posterior_weights_for_signal(prior_z, chan, None),
            "0": posterior_weights_for_signal(prior_z, chan, 0),
            "1": posterior_weights_for_signal(prior_z, chan, 1),
        }
        cbank_dec = build_empirical_cond_bank(c_tight["groups"], br_dec["pools"], 128, int(c_tight["mc_seed"]), bpid)
        pooled_z = _pooled_truth_z_bank(c_tight["groups"], br_tr["pools"], eval_seeds, bpid)
        laws_0 = laws_from_cond_bank(pooled_z, prior_z, chan)
        deg_50 = [F(1, 2) for _ in chan]
        laws_50 = laws_from_cond_bank(pooled_z, prior_z, deg_50)
        sched_shared_sig = {}

        for regime_tag, c_src in (("tight", c_tight), ("calibrated", c_cal)):
            c_use = dict(c_src)
            sched = CleanScheduleBank(c_use, cbank_dec, shared_sig_cache=sched_shared_sig)
            ps_map = {sk: sched.stats_for_weights(w0, w1) for sk, (w0, w1) in wmap.items()}
            tv_map = {sk: sched.task_duration_variances(w0, w1) for sk, (w0, w1) in wmap.items()}
            if regime_tag == "calibrated":
                b0_tr = float(ps_map["masked"][(0, 0, 0)]["total"]["mean"])
                fee = F(max(1, int(round(0.20 * b0_tr * 4.0))), 4)
                c_use["expansion_fee"] = str(fee)
            else:
                fee = F(c_use["expansion_fee"])

            decs = {}
            for lm in ("0", "1/4"):
                lam = F(lm)
                decs[lm] = {}
                for sk in ("masked", "0", "1"):
                    w0, w1 = wmap[sk]
                    bo = solve_external_and_trivial_baselines(c_use, ps_map[sk], tv_map[sk], sched.feas, sched.feas_sets, lam, fee)
                    ref = bo["reference"]
                    po = solve_1d_and_2d_pricing(
                        c_use, ps_map[sk], sched.feas, sched.feas_sets, lam, fee,
                        ref["jt_phys"], ref["j_sys"], ref["leader_rho"], symlp_max_cells=symlp_max_cells,
                    )
                    vo = solve_named_quota_perstax(
                        c_use, ps_map[sk], sched.feas, lam, fee,
                        ref["jt_phys"], ref["j_sys"], ref["leader_rho"],
                        sched=sched, w0=w0, w1=w1, solve_unconstrained_ablation=False, solve_admin_baselines=False,
                    )
                    decs[lm][sk] = {
                        "B0_Det_MSRCPSP": bo["mechanisms"]["B0_Det_MSRCPSP"],
                        "B6a_CCPM_RSEM": bo["mechanisms"]["B6a_CCPM_RSEM"],
                        "AdminBan_Pess": bo["mechanisms"]["AdminBan_Pess"],
                        "2D_TauSigma_Pess": po["mechanisms"]["2D_TauSigma_Pess"],
                        "2D_TauSigma_Unique": po["mechanisms"]["2D_TauSigma_Unique"],
                        "NamedQuota_PersTax_NonNegTau": vo["mechanisms"]["NamedQuota_PersTax_NonNegTau"],
                        "B6b1_Proactive_SAA": bo["mechanisms"]["B6b1_Proactive_SAA"],
                    }

            ev0 = evaluate_project_on_truth(
                c_use, decs, {}, laws_0, ev_fee,
                compute_oos_regret=True, compute_oos_uniqueness=True,
                shared_eval_sig_cache=eval_sig_cache, run_eacgr=False,
            )
            ev50 = evaluate_project_on_truth(
                c_use, decs, {}, laws_50, ev_fee,
                compute_oos_regret=False, compute_oos_uniqueness=False,
                shared_eval_sig_cache=eval_sig_cache, run_eacgr=False,
            )
            for lm in ("0", "1/4"):
                u2_es = [ev0["oos_regret"][(lm, "2D_TauSigma_Unique", x)] for x in (0, 1)]
                nq_es = [ev0["oos_regret"][(lm, "NamedQuota_PersTax_NonNegTau", x)] for x in (0, 1)]
                voi_nq_0 = ev0["voi"][(lm, "NamedQuota_PersTax_NonNegTau")]["net_voi_cond_1x"]
                voi_nq_50 = ev50["voi"][(lm, "NamedQuota_PersTax_NonNegTau")]["net_voi_cond_1x"]
                voi_fb_0 = ev0["voi"][(lm, "B6b1_Proactive_SAA")]["net_voi_cond_1x"]
                voi_fb_50 = ev50["voi"][(lm, "B6b1_Proactive_SAA")]["net_voi_cond_1x"]
                voi_2d_0 = ev0["voi"][(lm, "2D_TauSigma_Unique")]["net_voi_cond_1x"]
                voi_2d_50 = ev50["voi"][(lm, "2D_TauSigma_Unique")]["net_voi_cond_1x"]
                mod7_rows.append({
                    "policy_arm": arm_name,
                    "regime": regime_tag,
                    "lambda": lm,
                    "subset": stag,
                    "project": bpid,
                    "B0": ev0["metrics"][(lm, "evidence", "B0_Det_MSRCPSP")]["J_sys_cond"],
                    "B6a": ev0["metrics"][(lm, "evidence", "B6a_CCPM_RSEM")]["J_sys_cond"],
                    "AdminBan_Pess": ev0["metrics"][(lm, "evidence", "AdminBan_Pess")]["J_sys_cond"],
                    "2D_Unique_EOOS": ev0["metrics"][(lm, "evidence", "2D_TauSigma_Unique")]["J_sys_cond"],
                    "2D_Unique_WorstFeasFB": ev0["metrics"][(lm, "evidence", "2D_TauSigma_Unique")]["J_sys_cond_worst_empty_fb"],
                    "2D_Unique_astar": ev0["metrics"][(lm, "evidence", "2D_TauSigma_Unique")]["J_sys_cond_astar_train"],
                    "NamedQuota_EOOS": ev0["metrics"][(lm, "evidence", "NamedQuota_PersTax_NonNegTau")]["J_sys_cond"],
                    "NamedQuota_WorstFeasFB": ev0["metrics"][(lm, "evidence", "NamedQuota_PersTax_NonNegTau")]["J_sys_cond_worst_empty_fb"],
                    "NamedQuota_astar": ev0["metrics"][(lm, "evidence", "NamedQuota_PersTax_NonNegTau")]["J_sys_cond_astar_train"],
                    "FirstBest": ev0["metrics"][(lm, "evidence", "B6b1_Proactive_SAA")]["J_sys_cond"],
                    "NetVOI_2D_Unique_EOOS": voi_2d_0,
                    "CoinFlip_NetVOI_2D_Unique_EOOS": voi_2d_50,
                    "InfoPure_NetVOI_2D_Unique_EOOS": voi_2d_0 - voi_2d_50,
                    "NetVOI_2D_Unique_astar": ev0["voi"][(lm, "2D_TauSigma_Unique")]["net_voi_cond_astar_1x"],
                    "NetVOI_NamedQuota_EOOS": voi_nq_0,
                    "CoinFlip_NetVOI_NamedQuota_EOOS": voi_nq_50,
                    "InfoPure_NetVOI_NamedQuota_EOOS": voi_nq_0 - voi_nq_50,
                    "NetVOI_NamedQuota_astar": ev0["voi"][(lm, "NamedQuota_PersTax_NonNegTau")]["net_voi_cond_astar_1x"],
                    "NetVOI_FirstBest": voi_fb_0,
                    "CoinFlip_NetVOI_FirstBest": voi_fb_50,
                    "InfoPure_NetVOI_FirstBest": voi_fb_0 - voi_fb_50,
                    "2D_exact_astar_of2": sum(1 for e in u2_es if e["exact_astar_unique_oos"]),
                    "2D_empty_eoos_of2": sum(1 for e in u2_es if e["eq_oos_empty"]),
                    "NQ_exact_astar_of2": sum(1 for e in nq_es if e["exact_astar_unique_oos"]),
                })

    print(f"  [sens optB bridge v1.3] {bpid} ({stag}) done in {time.perf_counter() - t_w:.1f}s", flush=True)
    return {"project": bpid, "mod7": mod7_rows}


BAYES_VOI_MECHS = (
    # single Bayesian decision maker (centralized first-best): Blackwell monotonicity applies
    ("B6b1_Proactive_SAA", "bo"),
    # decentralized / administrative mechanisms: VOI may be negative (Hirshleifer 1971; Neyman 1991)
    ("AdminBan_Pess", "bo"),
    ("Focal_AdminBan_Opt", "bo"),
    ("2D_TauSigma_Pess", "po"),
    ("2D_TauSigma_Unique", "po"),
    ("NamedQuota_PersTax_NonNegTau", "vo"),
    ("NamedQuota_Plus_AdminBan", "vo"),
    ("NamedModeCap", "vo"),
)


def _bayes_voi_worker(bundle):
    """
    v1.4 X2 - Bayes-consistent signal-garbling VOI (replaces the misspecified-belief `Information-Pure NetVOI`).
    For every garbling level eta the decision maker KNOWS the garbled channel deg_ch(eta) and re-solves every
    decision with the matching posterior P(z | x; eta); decisions and OOS evaluation use the SAME channel.
    Invariant (checked here, exact Fraction): at eta = 1/2 every posterior equals the prior, so the x=0, x=1 and
    masked decisions coincide and in-sample Gross VOI = 0 exactly.
    """
    t_w = time.perf_counter()
    c_tight, in_all14, cfg, br_dec, br_tr = bundle
    bpid = c_tight["base_project_id"]
    stag = c_tight["subset_tag"]
    shared_cfg = cfg["shared_model_params"]
    sp_cfg = cfg["sensitivity_pack"]
    eval_seeds = cfg["track_b_mslib"]["eval_seeds"]
    ev_fee = F(shared_cfg["evidence_fee_ncu"])
    slack_cal = shared_cfg["calibrated_regime"]["deadline_slack_ratio"]
    symlp_max_cells = int(shared_cfg["symlp_max_cells_k_le_4"])

    c_cal = _make_calibrated_context(c_tight, slack_cal)
    prior_z = [F(v) for v in br_dec["prior_z"]]
    chan = [F(v) for v in br_dec["signal_channel_p_x1_given_z"]]
    cbank_dec = build_empirical_cond_bank(c_tight["groups"], br_dec["pools"], 128, int(c_tight["mc_seed"]), bpid)
    pooled_z = _pooled_truth_z_bank(c_tight["groups"], br_tr["pools"], eval_seeds, bpid)
    sched_shared_sig = {}
    eval_sig_cache = {}
    rows = []

    for regime_tag, c_src in (("tight", c_tight), ("calibrated", c_cal)):
        c_use = dict(c_src)
        sched = CleanScheduleBank(c_use, cbank_dec, shared_sig_cache=sched_shared_sig)
        # Fee is a regime property fixed from the PRIOR (masked) belief, identical to v1.3, so it does not vary with eta.
        if regime_tag == "calibrated":
            w0p, w1p = posterior_weights_for_signal(prior_z, chan, None)
            b0_tr = float(sched.stats_for_weights(w0p, w1p)[(0, 0, 0)]["total"]["mean"])
            fee = F(max(1, int(round(0.20 * b0_tr * 4.0))), 4)
            c_use["expansion_fee"] = str(fee)
        else:
            fee = F(c_use["expansion_fee"])

        for eta_f in sp_cfg["bayes_voi_flip_rates"]:
            eta = F(eta_f)
            deg_ch = [(F(1) - eta) * ch + eta * (F(1) - ch) for ch in chan]
            wmap = {
                "masked": posterior_weights_for_signal(prior_z, deg_ch, None),
                "0": posterior_weights_for_signal(prior_z, deg_ch, 0),
                "1": posterior_weights_for_signal(prior_z, deg_ch, 1),
            }
            p_x1 = sum(prior_z[z] * deg_ch[z] for z in range(len(prior_z)))
            p_x = {"0": F(1) - p_x1, "1": p_x1}
            ps_map = {sk: sched.stats_for_weights(w0, w1) for sk, (w0, w1) in wmap.items()}
            tv_map = {sk: sched.task_duration_variances(w0, w1) for sk, (w0, w1) in wmap.items()}

            decs = {}
            for lm in ("0", "1/4"):
                lam = F(lm)
                decs[lm] = {}
                for sk in ("masked", "0", "1"):
                    w0, w1 = wmap[sk]
                    bo = solve_external_and_trivial_baselines(c_use, ps_map[sk], tv_map[sk], sched.feas, sched.feas_sets, lam, fee)
                    ref = bo["reference"]
                    po = solve_1d_and_2d_pricing(
                        c_use, ps_map[sk], sched.feas, sched.feas_sets, lam, fee,
                        ref["jt_phys"], ref["j_sys"], ref["leader_rho"], symlp_max_cells=symlp_max_cells,
                    )
                    vo = solve_named_quota_perstax(
                        c_use, ps_map[sk], sched.feas, lam, fee,
                        ref["jt_phys"], ref["j_sys"], ref["leader_rho"],
                        sched=sched, w0=w0, w1=w1, solve_unconstrained_ablation=False, solve_admin_baselines=True,
                    )
                    src = {"bo": bo["mechanisms"], "po": po["mechanisms"], "vo": vo["mechanisms"]}
                    decs[lm][sk] = {m: src[g][m] for m, g in BAYES_VOI_MECHS}

            laws_gh = laws_from_cond_bank(pooled_z, prior_z, deg_ch)
            ev_gh = evaluate_project_on_truth(
                c_use, decs, {}, laws_gh, ev_fee,
                compute_oos_regret=False, compute_oos_uniqueness=False,
                shared_eval_sig_cache=eval_sig_cache, run_eacgr=False,
            )
            for lm in ("0", "1/4"):
                for m, _ in BAYES_VOI_MECHS:
                    d_m, d0, d1 = decs[lm]["masked"][m], decs[lm]["0"][m], decs[lm]["1"][m]
                    ok = all(d.get("status") == "OK" and d.get("J_sys") is not None for d in (d_m, d0, d1))
                    same_dec = ok and all(
                        (int(d["u"]), tuple(d["action"])) == (int(d_m["u"]), tuple(d_m["action"])) for d in (d0, d1)
                    )
                    gross_in = (F(d_m["J_sys"]) - p_x["0"] * F(d0["J_sys"]) - p_x["1"] * F(d1["J_sys"])) if ok else None
                    v = ev_gh["voi"].get((lm, m))
                    rows.append({
                        "regime": regime_tag,
                        "lambda": lm,
                        "subset": stag,
                        "project": bpid,
                        "in_all14": bool(in_all14),
                        "eta": str(eta),
                        "mechanism": m,
                        "decision_maker": "single_bayesian" if m == "B6b1_Proactive_SAA" else "decentralized",
                        "decisions_all_ok": ok,
                        "decisions_identical_across_x": same_dec,
                        "GrossVOI_in_sample_exact": str(gross_in) if gross_in is not None else None,
                        "GrossVOI_in_sample": float(gross_in) if gross_in is not None else None,
                        "GrossVOI_oos": v["gross_voi_cond_jsys"] if v else None,
                        "NetVOI_oos_1x": v["net_voi_cond_1x"] if v else None,
                        "J_masked_oos": ev_gh["metrics"][(lm, "masked", m)]["J_sys_cond"] if (lm, "masked", m) in ev_gh["metrics"] else None,
                        "J_evidence_oos": ev_gh["metrics"][(lm, "evidence", m)]["J_sys_cond"] if (lm, "evidence", m) in ev_gh["metrics"] else None,
                    })
            if eta == F(1, 2):
                bad = [
                    r for r in rows
                    if r["eta"] == "1/2" and r["regime"] == regime_tag and r["decisions_all_ok"]
                    and (not r["decisions_identical_across_x"] or F(r["GrossVOI_in_sample_exact"]) != 0)
                ]
                if bad:
                    raise AssertionError(f"Bayes VOI invariant violated at eta=1/2 for {bpid}/{regime_tag}: {bad[:2]}")

    print(f"  [sens bayes VOI v1.4] {bpid} ({stag}) done in {time.perf_counter() - t_w:.1f}s", flush=True)
    return {"project": bpid, "rows": rows}

RISK_CONSTRUCT_MECHS = (
    ("B0_Det_MSRCPSP", "bo"), ("B6a_CCPM_RSEM", "bo"), ("B6b1_Proactive_SAA", "bo"),
    ("AdminBan_Pess", "bo"), ("Focal_AdminBan_Opt", "bo"),
    ("1D_Tau_Pess", "po"), ("2D_TauSigma_Unique", "po"),
    ("NamedQuota_PersTax_NonNegTau", "vo"), ("NamedQuota_Plus_AdminBan", "vo"), ("NamedModeCap", "vo"),
)


def _risk_construct_worker(bundle):
    """
    v1.4 exploratory sweeps on the core-30 Tight regime (PREREGISTRATION_V14.md Section 4, S1 and S3):
      S1 risk sweep:      alpha_CVaR in risk_sweep_alphas x lambda in risk_sweep_lambdas (efficacy 1, cost x1).
      S3 construct grid:  efficacy_discount in construct_efficacies x mitigation cost_mult in construct_cost_mults
                          (alpha 9/10, lambda 0) - locates where shared-cap conflict and the NamedQuota edge vanish.
    Decisions use the v1.3 clean channel posterior; evaluation is Actual_EOOS on the 2H truth law (same as Track B).
    """
    t_w = time.perf_counter()
    c_tight, cfg, br_dec, br_tr = bundle
    bpid = c_tight["base_project_id"]
    stag = c_tight["subset_tag"]
    shared_cfg = cfg["shared_model_params"]
    v14 = cfg["v14"]
    eval_seeds = cfg["track_b_mslib"]["eval_seeds"]
    ev_fee = F(shared_cfg["evidence_fee_ncu"])
    symlp_max_cells = int(shared_cfg["symlp_max_cells_k_le_4"])
    prior_z = [F(v) for v in br_dec["prior_z"]]
    chan = [F(v) for v in br_dec["signal_channel_p_x1_given_z"]]
    wmap = {
        "masked": posterior_weights_for_signal(prior_z, chan, None),
        "0": posterior_weights_for_signal(prior_z, chan, 0),
        "1": posterior_weights_for_signal(prior_z, chan, 1),
    }
    cbank = build_empirical_cond_bank(c_tight["groups"], br_dec["pools"], 128, int(c_tight["mc_seed"]), bpid)
    pooled_z = _pooled_truth_z_bank(c_tight["groups"], br_tr["pools"], eval_seeds, bpid)
    laws = laws_from_cond_bank(pooled_z, prior_z, chan)
    fee = F(c_tight["expansion_fee"])
    sig_cache = {}
    eval_sig_cache = {}
    rows = []

    def _solve_eval(c_use, sched, lams, alpha, eff):
        ps_map = {sk: sched.stats_for_weights(w0, w1) for sk, (w0, w1) in wmap.items()}
        tv_map = {sk: sched.task_duration_variances(w0, w1) for sk, (w0, w1) in wmap.items()}
        decs = {}
        for lm in lams:
            lam = F(lm)
            decs[lm] = {}
            for sk in ("masked", "0", "1"):
                w0, w1 = wmap[sk]
                bo = solve_external_and_trivial_baselines(c_use, ps_map[sk], tv_map[sk], sched.feas, sched.feas_sets, lam, fee)
                ref = bo["reference"]
                po = solve_1d_and_2d_pricing(c_use, ps_map[sk], sched.feas, sched.feas_sets, lam, fee,
                                             ref["jt_phys"], ref["j_sys"], ref["leader_rho"], symlp_max_cells=symlp_max_cells)
                vo = solve_named_quota_perstax(c_use, ps_map[sk], sched.feas, lam, fee, ref["jt_phys"], ref["j_sys"],
                                               ref["leader_rho"], sched=sched, w0=w0, w1=w1,
                                               solve_unconstrained_ablation=False, solve_admin_baselines=True)
                src = {"bo": bo["mechanisms"], "po": po["mechanisms"], "vo": vo["mechanisms"]}
                decs[lm][sk] = {m: src[g][m] for m, g in RISK_CONSTRUCT_MECHS}
        ev = evaluate_project_on_truth(c_use, decs, {}, laws, ev_fee, alpha=alpha, efficacy_discount=eff,
                                       compute_oos_regret=False, compute_oos_uniqueness=False,
                                       shared_eval_sig_cache=eval_sig_cache, run_eacgr=False,
                                       fast_lam0=(tuple(lams) == ("0",)))
        return ev

    # S1: risk sweep
    for a_s in v14["risk_sweep_alphas"]:
        alpha = F(a_s)
        c_use = dict(c_tight)
        sched = CleanScheduleBank(c_use, cbank, alpha=alpha, shared_sig_cache=sig_cache)
        ev = _solve_eval(c_use, sched, tuple(v14["risk_sweep_lambdas"]), alpha, F(1))
        for lm in v14["risk_sweep_lambdas"]:
            row = {"sweep": "S1_risk", "subset": stag, "project": bpid, "alpha": a_s, "lambda": lm,
                   "efficacy_discount": "1", "cost_mult": "1"}
            for m, _ in RISK_CONSTRUCT_MECHS:
                md = ev["metrics"].get((lm, "evidence", m))
                row[m + "_Jsys"] = md["J_sys_cond"] if md is not None else None
            rows.append(row)

    # S3: construct-validity grid
    for e_s in v14["construct_efficacies"]:
        eff = F(e_s)
        for cm_s in v14["construct_cost_mults"]:
            cm = F(cm_s)
            c_use = dict(c_tight)
            c_use["action_modes"] = build_action_modes(3, F(shared_cfg["unit_mitigation_cost"]), cost_mult=cm)
            c_use.pop("_v12_meta", None)
            sched = CleanScheduleBank(c_use, cbank, efficacy_discount=eff, shared_sig_cache=sig_cache)
            ev = _solve_eval(c_use, sched, ("0",), F(9, 10), eff)
            row = {"sweep": "S3_construct", "subset": stag, "project": bpid, "alpha": "9/10", "lambda": "0",
                   "efficacy_discount": e_s, "cost_mult": cm_s}
            for m, _ in RISK_CONSTRUCT_MECHS:
                md = ev["metrics"].get(("0", "evidence", m))
                row[m + "_Jsys"] = md["J_sys_cond"] if md is not None else None
            rows.append(row)

    print(f"  [sens risk/construct v1.4] {bpid} ({stag}) done in {time.perf_counter() - t_w:.1f}s", flush=True)
    return {"project": bpid, "rows": rows}

def main():
    parser = argparse.ArgumentParser(description="Stage 3B Runner — 7-Module Sensitivity Pack (v1.3).")
    parser.add_argument(
        "--part",
        choices=["core", "goodhart_all30", "optb_bridge", "goodhart_optb", "all", "bayes_voi", "risk_construct"],
        default="all",
    )
    parser.add_argument(
        "--rc-subset",
        choices=["all", "set1", "set5"],
        default="all",
        help="Optional project shard for exploratory --part risk_construct (all=30, set1=14, set5=16).",
    )
    args = parser.parse_args()

    t0 = time.perf_counter()
    cfg = read_json(V13_DIR / "config.json")
    sp_cfg = cfg["sensitivity_pack"]
    data_dir = V13_DIR / "data"
    eval_dir = data_dir / "evaluator_only"
    tables_dir = V13_DIR / "tables"
    tables_dir.mkdir(parents=True, exist_ok=True)

    bridge_dec = read_json(data_dir / "tawos_empirical_risk_bridge.json")
    bridge_truth = read_json(eval_dir / "tawos_heldout_residual_truth.json")
    all30_contexts = read_jsonl(data_dir / "mslib_decision_inputs.jsonl")
    mslib_by_id = {c["base_project_id"]: c for c in all30_contexts}

    specs = [("MSLIB1.zip", f"MSLIB_Set1_{i}.msrcp", f"MSLIB_Set1_{i:02d}") for i in sp_cfg["representative_set1_ids"]]
    for sid in sp_cfg["representative_set5_ids"]:
        specs.append(("MSLIB5.zip", mslib5_filename_for_id(sid), f"MSLIB_Set5_{sid:02d}"))
    specs.sort(key=lambda s: -1 if "36" in s[2] else (-0.5 if "31" in s[2] else 0))
    all14_ids = {s[2] for s in specs}

    sum_path = tables_dir / "sensitivity_pack_summary.json"
    summary_json = read_json(sum_path) if sum_path.exists() else {}

    strata_14 = (
        ("All_14", lambda r: True),
        ("Set1_6", lambda r: r["subset"] == "Set1_Synthetic"),
        ("Set5_8", lambda r: r["subset"].startswith("Set5_")),
    )
    strata_30 = (
        ("All_30", lambda r: True),
        ("Set1_14", lambda r: r["subset"] == "Set1_Synthetic"),
        ("Set5_16", lambda r: r["subset"].startswith("Set5_")),
        ("All_14", lambda r: bool(r.get("in_all14"))),
    )

    if args.part in ("core", "all"):
        t_c = time.perf_counter()
        bundles = [(mslib_by_id[bpid], zn, fn, cfg, bridge_dec, bridge_truth) for zn, fn, bpid in specs]
        print(f"[STAGE 3B CORE v1.3] Running Modules 1,2,3,5,6 across {len(bundles)} projects (Actual_EOOS, {get_workers()} workers)...", flush=True)
        with ProcessPoolExecutor(max_workers=get_workers()) as pool:
            outs = list(pool.map(_core_project_worker, bundles))

        mod1_all = [r for o in outs for r in o["mod1"]]
        mod2_all = [r for o in outs for r in o["mod2"]]
        mod3_all = [r for o in outs for r in o["mod3"]]
        mod5_all = [r for o in outs for r in o["mod5"]]
        mod6_all = [r for o in outs for r in o["mod6"]]

        m1_agg = []
        for sm, fl in sorted({(r["scale_mode"], r["fee_label"]) for r in mod1_all}):
            for slbl, pred in strata_14:
                sub = [r for r in mod1_all if r["scale_mode"] == sm and r["fee_label"] == fl and pred(r)]
                if not sub:
                    continue
                nq_v = [r["NamedQuota_NonNegTau"] for r in sub if r["NamedQuota_NonNegTau"] is not None]
                nq_o = [r["NamedQuota_Only"] for r in sub if r["NamedQuota_Only"] is not None]
                nq_b = [r["NamedQuota_Plus_AdminBan"] for r in sub if r["NamedQuota_Plus_AdminBan"] is not None]
                nq_voi = [r["NetVOI_NamedQuota_NonNegTau"] for r in sub if r["NetVOI_NamedQuota_NonNegTau"] is not None]
                m1_agg.append({
                    "stratum": slbl, "scale_mode": sm, "fee_label": fl,
                    "fee_mean": round(statistics.mean(r["expansion_fee"] for r in sub), 3),
                    "fee_pct_B0_oos_mean": round(statistics.mean(r["fee_pct_B0_oos"] for r in sub), 2),
                    "B0_mean": round(statistics.mean(r["B0"] for r in sub), 4),
                    "B6a_mean": round(statistics.mean(r["B6a"] for r in sub), 4),
                    "2D_Opt_mean": round(statistics.mean(r["2D_Opt"] for r in sub), 4),
                    "2D_Pess_mean": round(statistics.mean(r["2D_Pess"] for r in sub), 4),
                    "2D_Unique_mean": round(statistics.mean(r["2D_Unique"] for r in sub), 4),
                    "2D_Unique_astar_mean": round(statistics.mean(r["2D_Unique_astar"] for r in sub), 4),
                    "NamedQuota_Only_mean": round(statistics.mean(nq_o), 4) if nq_o else None,
                    "NamedQuota_Plus_AdminBan_mean": round(statistics.mean(nq_b), 4) if nq_b else None,
                    "NamedQuota_NonNegTau_mean": round(statistics.mean(nq_v), 4) if nq_v else None,
                    "ExpProb_2D_Unique": round(statistics.mean(r["exp_prob_2D_Unique"] for r in sub), 4),
                    "NetVOI_2D_Pess_mean": round(statistics.mean(r["NetVOI_2D_Pess"] for r in sub), 4),
                    "NetVOI_2D_Unique_mean": round(statistics.mean(r["NetVOI_2D_Unique"] for r in sub), 4),
                    "NetVOI_NamedQuota_mean": round(statistics.mean(nq_voi), 4) if nq_voi else None,
                })
        write_csv_rows(tables_dir / "sens_01_ncu_and_fee_sweep.csv", m1_agg)

        m2_agg = []
        for mech_m2 in ("2D_TauSigma_Unique", "2D_TauSigma_Opt"):
            for n_mc in sp_cfg["mc_draws_grid"]:
                for slbl, pred in strata_14:
                    sub = [r for r in mod2_all if r["mechanism"] == mech_m2 and r["mc_draws"] == int(n_mc) and pred(r)]
                    if not sub:
                        continue
                    rv = statistics.mean(r["regret_vertex_lb"] for r in sub)
                    ro = statistics.mean(r["regret_operating"] for r in sub)
                    pess_ne = [r["oos_pess_excess_nonempty"] for r in sub if r["oos_pess_excess_nonempty"] is not None]
                    m2_agg.append({
                        "mechanism": mech_m2, "governance_label": sub[0]["governance_label"],
                        "stratum": slbl, "mc_draws": int(n_mc), "n_branches": len(sub),
                        "n_nonempty_branches": len(pess_ne),
                        "pct_eq_oos_eq0": round(100.0 * sum(1 for r in sub if r["eq_oos_empty"]) / len(sub), 2),
                        "operating_radius_mean": round(statistics.mean(r["operating_radius"] for r in sub), 4),
                        "regret_vertex_lb_mean": round(rv, 5),
                        "regret_operating_mean": round(ro, 5),
                        "regret_reduction_pct": round(100.0 * (rv - ro) / max(1e-12, rv), 2) if rv > 1e-12 else 0.0,
                        "pct_exact_astar_unique_oos": round(100.0 * sum(1 for r in sub if r["exact_astar_unique_oos"]) / len(sub), 2),
                        "pct_eq_oos_ge2": round(100.0 * sum(1 for r in sub if r["eq_oos_multi"]) / len(sub), 2),
                        "oos_pess_excess_nonempty_mean": round(statistics.mean(pess_ne), 5) if pess_ne else None,
                        "oos_pess_excess_full_mineps_mean": round(statistics.mean(r["oos_pess_excess_full_mineps"] for r in sub), 5),
                        "actual_eoos_pess_mean": round(statistics.mean(r["actual_eoos_pess"] for r in sub), 5),
                    })
        write_csv_rows(tables_dir / "sens_02_mc_draws_oos_regret.csv", m2_agg)

        m3_agg = []
        for ed_s in sp_cfg["efficacy_discounts"]:
            for cm_s in sp_cfg["cost_mults"]:
                edf, cmf = float(F(ed_s)), float(F(cm_s))
                for slbl, pred in strata_14:
                    sub = [r for r in mod3_all if abs(r["efficacy_discount"] - edf) < 1e-6 and abs(r["cost_mult"] - cmf) < 1e-6 and pred(r)]
                    if not sub:
                        continue
                    m3_agg.append({
                        "stratum": slbl, "efficacy_discount": edf, "cost_mult": cmf,
                        "B0_mean": round(statistics.mean(r["B0"] for r in sub), 4),
                        "B6a_mean": round(statistics.mean(r["B6a"] for r in sub), 4),
                        "AdminBan_Pess_mean": round(statistics.mean(r["AdminBan_Pess"] for r in sub), 4),
                        "2D_Pess_mean": round(statistics.mean(r["2D_Pess"] for r in sub), 4),
                        "2D_Unique_mean": round(statistics.mean(r["2D_Unique"] for r in sub), 4),
                        "2D_Unique_astar_mean": round(statistics.mean(r["2D_Unique_astar"] for r in sub), 4),
                        "NamedQuota_NonNegTau_mean": round(statistics.mean(r["NamedQuota_NonNegTau"] for r in sub), 4),
                        "FirstBest_mean": round(statistics.mean(r["FirstBest"] for r in sub), 4),
                    })
        write_csv_rows(tables_dir / "sens_03_counterfactual_grid_3x3.csv", m3_agg)

        m5_agg = []
        for s1_lbl in [f"q={float(qv):.2f}" for qv in sp_cfg["reactive_quantiles"]] + ["Proactive_SAA"]:
            for kap_s in sp_cfg["reactive_kappas"]:
                kf = float(F(kap_s))
                for slbl, pred in strata_14:
                    sub = [r for r in mod5_all if r["stage1_spec"] == s1_lbl and abs(r["kappa"] - kf) < 1e-6 and pred(r)]
                    if not sub:
                        continue
                    m5_agg.append({
                        "stratum": slbl, "stage1_spec": s1_lbl, "kappa": kf,
                        "B6b2_Jsys_mean": round(statistics.mean(r["B6b2_Jsys"] for r in sub), 4),
                        "B6b2_Stability_Cost_mean": round(statistics.mean(r["B6b2_Stability_Cost"] for r in sub), 4),
                        "Proactive_2D_Pess_mean": round(statistics.mean(r["Proactive_2D_Pess_Jsys"] for r in sub), 4),
                        "Proactive_2D_Unique_mean": round(statistics.mean(r["Proactive_2D_Unique_Jsys"] for r in sub), 4),
                        "Proactive_2D_Unique_astar_mean": round(statistics.mean(r["Proactive_2D_Unique_astar_Jsys"] for r in sub), 4),
                        "Proactive_NamedQuota_mean": round(statistics.mean(r["Proactive_NamedQuota_NonNegTau_Jsys"] for r in sub), 4),
                        "Proactive_B6b1_SAA_mean": round(statistics.mean(r["Proactive_B6b1_SAA_Jsys"] for r in sub), 4),
                        "WinRate_2D_Unique_vs_B6b2": f"{sum(1 for r in sub if r['Proactive_2D_Unique_beats_B6b2'])}/{len(sub)}",
                        "WinRate_NamedQuota_vs_B6b2": f"{sum(1 for r in sub if r['Proactive_NamedQuota_beats_B6b2'])}/{len(sub)}",
                    })
        write_csv_rows(tables_dir / "sens_05_reactive_b6b2_stability.csv", m5_agg)

        m6_agg = []
        for abl in sorted({r["ablation"] for r in mod6_all}):
            for slbl, pred in strata_14:
                sub = [r for r in mod6_all if r["ablation"] == abl and pred(r)]
                if not sub:
                    continue
                m6_agg.append({
                    "stratum": slbl, "ablation": abl,
                    "fee_mean": round(statistics.mean(r["fee_ncu"] for r in sub), 3),
                    "B0_mean": round(statistics.mean(r["B0"] for r in sub), 4),
                    "B6a_mean": round(statistics.mean(r["B6a"] for r in sub), 4),
                    "2D_Pess_mean": round(statistics.mean(r["2D_Pess"] for r in sub), 4),
                    "2D_Unique_mean": round(statistics.mean(r["2D_Unique"] for r in sub), 4),
                    "2D_Unique_astar_mean": round(statistics.mean(r["2D_Unique_astar"] for r in sub), 4),
                    "NamedQuota_NonNegTau_mean": round(statistics.mean(r["NamedQuota_NonNegTau"] for r in sub), 4),
                    "FirstBest_mean": round(statistics.mean(r["FirstBest"] for r in sub), 4),
                    "ExpProb_2D_Unique": round(statistics.mean(r["ExpProb_2D_Unique"] for r in sub), 4),
                    "ExpProb_NamedQuota": round(statistics.mean(r["ExpProb_NamedQuota"] for r in sub), 4),
                })
        write_csv_rows(tables_dir / "sens_06_structural_ablations.csv", m6_agg)

        tb_match_max_diff = None
        tb_csv = tables_dir / "track_b_mslib_by_project.csv"
        if tb_csv.exists():
            tb_rows = {r["project"]: r for r in read_csv_rows(tb_csv) if r["lambda"] == "0"}
            diffs = []
            for r in mod1_all:
                if r["scale_mode"] == "NCU_Norm100" and r["fee_label"] == str(cfg["shared_model_params"]["expansion_fee_ncu"]):
                    tb_r = tb_rows.get(r["project"])
                    if tb_r:
                        for k_s, k_t in (
                            ("B0", "B0_Det_MSRCPSP_Jsys"),
                            ("2D_Unique", "2D_TauSigma_Unique_Jsys"),
                            ("2D_Unique_astar", "2D_TauSigma_Unique_Jsys_astar"),
                            ("NamedQuota_Only", "NamedQuota_Only_Jsys"),
                            ("NamedQuota_Plus_AdminBan", "NamedQuota_Plus_AdminBan_Jsys"),
                            ("NamedQuota_NonNegTau", "NamedQuota_PersTax_NonNegTau_Jsys"),
                            ("NamedQuota_NonNegTau_astar", "NamedQuota_PersTax_NonNegTau_Jsys_astar"),
                        ):
                            diffs.append(abs(float(r[k_s]) - float(tb_r[k_t])))
            if diffs:
                tb_match_max_diff = round(max(diffs), 6)

        summary_json.update({
            "core_wall_s": round(time.perf_counter() - t_c, 2),
            "n_projects": len(bundles),
            "bit_exact_max_diff_vs_track_b": tb_match_max_diff,
            "binary_050d_recalibrated_exp_prob_all14": next(
                (r["ExpProb_NamedQuota"] for r in m6_agg if r["stratum"] == "All_14" and r["ablation"] == "Binary_0.50d_Shock_Recalibrated_20pctB0train"),
                None,
            ),
        })
        write_json(sum_path, summary_json)
        print(f"[STAGE 3B CORE DONE in {summary_json['core_wall_s']}s] max_diff_vs_TrackB={tb_match_max_diff}", flush=True)

    if args.part == "risk_construct":
        t_r = time.perf_counter()
        ordered_30 = sorted(all30_contexts, key=lambda c: -int(c["real_task_count"]))
        if args.rc_subset == "set1":
            ordered_30 = [c for c in ordered_30 if c["subset_tag"].startswith("Set1")]
        elif args.rc_subset == "set5":
            ordered_30 = [c for c in ordered_30 if c["subset_tag"].startswith("Set5")]
        bundles_rc = [(c, cfg, bridge_dec, bridge_truth) for c in ordered_30]
        print(f"[STAGE V14 S1/S3 RISK+CONSTRUCT ({args.rc_subset})] {len(bundles_rc)} core projects (Tight) ({get_workers()} workers)...", flush=True)
        with ProcessPoolExecutor(max_workers=get_workers()) as pool:
            outs_rc = list(pool.map(_risk_construct_worker, bundles_rc))
        rows_rc = [r for o in outs_rc for r in o["rows"]]
        out_name = "sens_09_risk_and_construct_raw.csv" if args.rc_subset == "all" else f"sens_09_risk_and_construct_raw_{args.rc_subset}.csv"
        write_csv_rows(tables_dir / out_name, rows_rc)
        summary_json[f"risk_construct_{args.rc_subset}_wall_s"] = round(time.perf_counter() - t_r, 2)
        if args.rc_subset == "all":
            summary_json["risk_construct_wall_s"] = summary_json["risk_construct_all_wall_s"]
        write_json(sum_path, summary_json)
        print(f"[STAGE V14 S1/S3 ({args.rc_subset}) DONE in {round(time.perf_counter() - t_r, 2)}s] rows={len(rows_rc)}", flush=True)
        return

    if args.part == "bayes_voi":
        t_b = time.perf_counter()
        ordered_30 = sorted(all30_contexts, key=lambda c: -int(c["real_task_count"]))
        bundles_bv = [(c, c["base_project_id"] in all14_ids, cfg, bridge_dec, bridge_truth) for c in ordered_30]
        print(
            f"[STAGE V14 X2 BAYES VOI] {len(bundles_bv)} core projects x 2 regimes x 2 lam x eta={sp_cfg['bayes_voi_flip_rates']} "
            f"({get_workers()} workers)...",
            flush=True,
        )
        with ProcessPoolExecutor(max_workers=get_workers()) as pool:
            outs_bv = list(pool.map(_bayes_voi_worker, bundles_bv))
        rows_bv = [r for o in outs_bv for r in o["rows"]]
        write_csv_rows(tables_dir / "sens_08_bayes_voi_raw.csv", rows_bv)
        summary_json["bayes_voi_wall_s"] = round(time.perf_counter() - t_b, 2)
        summary_json["bayes_voi_rows"] = len(rows_bv)
        write_json(sum_path, summary_json)
        print(f"[STAGE V14 X2 BAYES VOI DONE in {summary_json['bayes_voi_wall_s']}s] rows={len(rows_bv)}", flush=True)
        return

    if args.part in ("goodhart_all30", "goodhart_optb", "all"):
        t_g = time.perf_counter()
        ordered_30 = sorted(all30_contexts, key=lambda c: -int(c["real_task_count"]))
        bundles_gh = [(c, c["base_project_id"] in all14_ids, cfg, bridge_dec, bridge_truth) for c in ordered_30]
        print(
            f"[STAGE 3B GOODHART ALL_30 v1.3] Running Module 4 Goodhart (4 regime x lam x 4 eta) across ALL {len(bundles_gh)} core projects ({get_workers()} workers)...",
            flush=True,
        )
        with ProcessPoolExecutor(max_workers=get_workers()) as pool:
            outs_gh = list(pool.map(_goodhart_all30_worker, bundles_gh))

        mod4_all = [r for o in outs_gh for r in o["mod4"]]
        shift_diag_all = [r for o in outs_gh for r in o["shift_diag"]]

        m4_agg = []
        m4_pure_summary = []
        goodhart_mono_checks = {}
        for reg in ("tight", "calibrated"):
            for lm in ("0", "1/4"):
                for slbl, pred in strata_30:
                    seq_2d, seq_2d_a, seq_nq, seq_nq_a, seq_fb = [], [], [], [], []
                    eta_rows = {}
                    for ef in sp_cfg["goodhart_flip_rates"]:
                        sub = [
                            r for r in mod4_all
                            if r["regime"] == reg and r["lambda"] == lm and abs(r["goodhart_flip_eta"] - float(ef)) < 1e-6 and pred(r)
                        ]
                        if not sub:
                            continue
                        row_e = {
                            "regime": reg, "lambda": lm, "stratum": slbl, "n_projects": len(sub), "goodhart_flip_eta": float(ef),
                            "2D_Pess_Jsys": round(statistics.mean(r["2D_Pess_Jsys"] for r in sub), 4),
                            "2D_Unique_Jsys": round(statistics.mean(r["2D_Unique_Jsys"] for r in sub), 4),
                            "2D_Unique_astar_Jsys": round(statistics.mean(r["2D_Unique_astar_Jsys"] for r in sub), 4),
                            "NamedQuota_NonNegTau_Jsys": round(statistics.mean(r["NamedQuota_NonNegTau_Jsys"] for r in sub), 4),
                            "FirstBest_Jsys": round(statistics.mean(r["FirstBest_Jsys"] for r in sub), 4),
                            "NetVOI_2D_Pess": round(statistics.mean(r["NetVOI_2D_Pess"] for r in sub), 4),
                            "NetVOI_2D_Unique": round(statistics.mean(r["NetVOI_2D_Unique"] for r in sub), 4),
                            "NetVOI_2D_Unique_astar": round(statistics.mean(r["NetVOI_2D_Unique_astar"] for r in sub), 4),
                            "NetVOI_NamedQuota_NonNegTau": round(statistics.mean(r["NetVOI_NamedQuota_NonNegTau"] for r in sub), 4),
                            "NetVOI_NamedQuota_astar": round(statistics.mean(r["NetVOI_NamedQuota_astar"] for r in sub), 4),
                            "NetVOI_FirstBest": round(statistics.mean(r["NetVOI_FirstBest"] for r in sub), 4),
                        }
                        eta_rows[float(ef)] = row_e
                        seq_2d.append(row_e["NetVOI_2D_Unique"])
                        seq_2d_a.append(row_e["NetVOI_2D_Unique_astar"])
                        seq_nq.append(row_e["NetVOI_NamedQuota_NonNegTau"])
                        seq_nq_a.append(row_e["NetVOI_NamedQuota_astar"])
                        seq_fb.append(row_e["NetVOI_FirstBest"])

                    r0 = eta_rows[0.0]
                    r50 = eta_rows[0.5]
                    for ef in sp_cfg["goodhart_flip_rates"]:
                        re_cur = eta_rows[float(ef)]
                        re_cur["CoinFlip_NetVOI_2D_Unique_eta050"] = r50["NetVOI_2D_Unique"]
                        re_cur["InfoPure_NetVOI_2D_Unique"] = round(r0["NetVOI_2D_Unique"] - r50["NetVOI_2D_Unique"], 4)
                        re_cur["CoinFlip_NetVOI_NamedQuota_eta050"] = r50["NetVOI_NamedQuota_NonNegTau"]
                        re_cur["InfoPure_NetVOI_NamedQuota"] = round(r0["NetVOI_NamedQuota_NonNegTau"] - r50["NetVOI_NamedQuota_NonNegTau"], 4)
                        re_cur["CoinFlip_NetVOI_FirstBest_eta050"] = r50["NetVOI_FirstBest"]
                        re_cur["InfoPure_NetVOI_FirstBest"] = round(r0["NetVOI_FirstBest"] - r50["NetVOI_FirstBest"], 4)
                        m4_agg.append(re_cur)

                    mono_2d = all(seq_2d[i] >= seq_2d[i + 1] - 1e-4 for i in range(len(seq_2d) - 1))
                    mono_2d_a = all(seq_2d_a[i] >= seq_2d_a[i + 1] - 1e-4 for i in range(len(seq_2d_a) - 1))
                    mono_nq = all(seq_nq[i] >= seq_nq[i + 1] - 1e-4 for i in range(len(seq_nq) - 1))
                    mono_fb = all(seq_fb[i] >= seq_fb[i + 1] - 1e-4 for i in range(len(seq_fb) - 1))

                    goodhart_mono_checks[f"{reg}__lam{lm}__{slbl}"] = {
                        "n_projects": r0["n_projects"],
                        "2D_Unique_EOOS_nonincreasing": mono_2d,
                        "2D_Unique_astar_nonincreasing": mono_2d_a,
                        "NamedQuota_EOOS_nonincreasing": mono_nq,
                        "FirstBest_nonincreasing": mono_fb,
                        "2D_Unique_EOOS_seq": seq_2d,
                        "NamedQuota_EOOS_seq": seq_nq,
                        "CoinFlip_2D_Unique_EOOS": r50["NetVOI_2D_Unique"],
                        "InfoPure_2D_Unique_EOOS": round(r0["NetVOI_2D_Unique"] - r50["NetVOI_2D_Unique"], 4),
                        "CoinFlip_NamedQuota_EOOS": r50["NetVOI_NamedQuota_NonNegTau"],
                        "InfoPure_NamedQuota_EOOS": round(r0["NetVOI_NamedQuota_NonNegTau"] - r50["NetVOI_NamedQuota_NonNegTau"], 4),
                        "CoinFlip_FirstBest": r50["NetVOI_FirstBest"],
                        "InfoPure_FirstBest": round(r0["NetVOI_FirstBest"] - r50["NetVOI_FirstBest"], 4),
                    }

                    for mlbl, s_seq, s_ast, mono_f in (
                        ("2D_TauSigma_Unique", seq_2d, seq_2d_a, mono_2d),
                        ("NamedQuota_PersTax_NonNegTau", seq_nq, seq_nq_a, mono_nq),
                        ("B6b1_Proactive_SAA", seq_fb, seq_fb, mono_fb),
                    ):
                        m4_pure_summary.append({
                            "regime": reg, "lambda": lm, "stratum": slbl, "n_projects": r0["n_projects"], "mechanism": mlbl,
                            "Raw_NetVOI_eta0": s_seq[0],
                            "NetVOI_eta015": s_seq[1],
                            "NetVOI_eta030": s_seq[2],
                            "CoinFlip_NetVOI_eta050": s_seq[3],
                            "Information_Pure_NetVOI": round(s_seq[0] - s_seq[3], 4),
                            "Monotone_NonIncreasing": mono_f,
                            "Raw_NetVOI_astar_eta0": s_ast[0],
                            "CoinFlip_NetVOI_astar_eta050": s_ast[3],
                            "Information_Pure_NetVOI_astar": round(s_ast[0] - s_ast[3], 4),
                        })

        write_csv_rows(tables_dir / "sens_04_goodhart_signal_gaming.csv", m4_agg)
        write_csv_rows(tables_dir / "sens_04b_goodhart_info_pure_summary.csv", m4_pure_summary)

        # Programmatic Set5_16 Calibrated lam=1/4 x=0 OOS shift dissection (V12-S3)
        by_p_s5 = defaultdict(dict)
        for d in shift_diag_all:
            by_p_s5[d["project"]][d["eta"]] = d
        s5_dissect = []
        for pid in sorted(by_p_s5.keys()):
            d0, d50 = by_p_s5[pid][0.0], by_p_s5[pid][0.5]
            s5_dissect.append({
                "project": pid,
                "NQ_InfoPure": round(d0["NQ_NetVOI"] - d50["NQ_NetVOI"], 4),
                "NQ_astar_InfoPure": round(d0["NQ_NetVOI_astar"] - d50["NQ_NetVOI_astar"], 4),
                "FB_InfoPure": round(d0["FB_NetVOI"] - d50["FB_NetVOI"], 4),
                "shift_x0_at_eta0": bool(d0["shift_x0"]),
                "shift_x0_at_eta50": bool(d50["shift_x0"]),
                "shift_masked": bool(d0["shift_masked"]),
            })

        summary_json["goodhart_all30_wall_s"] = round(time.perf_counter() - t_g, 2)
        summary_json["goodhart_n_projects"] = len(bundles_gh)
        summary_json["goodhart_monotonicity_extended"] = goodhart_mono_checks
        summary_json["calibrated_lam1_4_set5_16_goodhart_dissection"] = s5_dissect
        write_json(sum_path, summary_json)
        print(f"[STAGE 3B GOODHART ALL_30 DONE in {summary_json['goodhart_all30_wall_s']}s]", flush=True)

    if args.part in ("optb_bridge", "goodhart_optb", "all"):
        t_ob = time.perf_counter()
        br_b_dec = read_json(data_dir / "tawos_option_b_empirical_risk_bridge.json")
        br_b_tr = read_json(eval_dir / "tawos_option_b_heldout_residual_truth.json")
        bundles_ob = [(mslib_by_id[bpid], cfg, bridge_dec, bridge_truth, br_b_dec, br_b_tr) for _, _, bpid in specs]
        print(
            f"[STAGE 3B OPTION A vs B BRIDGE v1.3] Running Module 7 (eta=0 & eta=0.50 -> OptionB Info-Pure NetVOI) across {len(bundles_ob)} projects ({get_workers()} workers)...",
            flush=True,
        )
        with ProcessPoolExecutor(max_workers=get_workers()) as pool:
            outs_ob = list(pool.map(_optb_bridge_worker, bundles_ob))

        mod7_all = [r for o in outs_ob for r in o["mod7"]]
        m7_agg = []
        for reg in ("tight", "calibrated"):
            for lm in ("0", "1/4"):
                for arm_name in ("OptionA_Primary", "OptionB_NoPostSP_Only"):
                    for slbl, pred in strata_14:
                        sub = [
                            r for r in mod7_all
                            if r["policy_arm"] == arm_name and r["regime"] == reg and r["lambda"] == lm and pred(r)
                        ]
                        if not sub:
                            continue
                        nb = 2 * len(sub)
                        m7_agg.append({
                            "regime": reg, "lambda": lm, "stratum": slbl, "policy_arm": arm_name,
                            "n_projects": len(sub),
                            "B0_mean": round(statistics.mean(r["B0"] for r in sub), 4),
                            "B6a_mean": round(statistics.mean(r["B6a"] for r in sub), 4),
                            "AdminBan_Pess_mean": round(statistics.mean(r["AdminBan_Pess"] for r in sub), 4),
                            "2D_Unique_ActualEOOS_mean": round(statistics.mean(r["2D_Unique_EOOS"] for r in sub), 4),
                            "2D_Unique_WorstFeasFB_mean": round(statistics.mean(r["2D_Unique_WorstFeasFB"] for r in sub), 4),
                            "2D_Unique_astar_mean": round(statistics.mean(r["2D_Unique_astar"] for r in sub), 4),
                            "NamedQuota_ActualEOOS_mean": round(statistics.mean(r["NamedQuota_EOOS"] for r in sub), 4),
                            "NamedQuota_WorstFeasFB_mean": round(statistics.mean(r["NamedQuota_WorstFeasFB"] for r in sub), 4),
                            "NamedQuota_astar_mean": round(statistics.mean(r["NamedQuota_astar"] for r in sub), 4),
                            "FirstBest_mean": round(statistics.mean(r["FirstBest"] for r in sub), 4),
                            "NetVOI_2D_Unique_EOOS": round(statistics.mean(r["NetVOI_2D_Unique_EOOS"] for r in sub), 4),
                            "InfoPure_NetVOI_2D_Unique_EOOS": round(statistics.mean(r["InfoPure_NetVOI_2D_Unique_EOOS"] for r in sub), 4),
                            "NetVOI_2D_Unique_astar": round(statistics.mean(r["NetVOI_2D_Unique_astar"] for r in sub), 4),
                            "NetVOI_NamedQuota_EOOS": round(statistics.mean(r["NetVOI_NamedQuota_EOOS"] for r in sub), 4),
                            "CoinFlip_NetVOI_NamedQuota_EOOS": round(statistics.mean(r["CoinFlip_NetVOI_NamedQuota_EOOS"] for r in sub), 4),
                            "InfoPure_NetVOI_NamedQuota_EOOS": round(statistics.mean(r["InfoPure_NetVOI_NamedQuota_EOOS"] for r in sub), 4),
                            "NetVOI_NamedQuota_astar": round(statistics.mean(r["NetVOI_NamedQuota_astar"] for r in sub), 4),
                            "NetVOI_FirstBest": round(statistics.mean(r["NetVOI_FirstBest"] for r in sub), 4),
                            "InfoPure_NetVOI_FirstBest": round(statistics.mean(r["InfoPure_NetVOI_FirstBest"] for r in sub), 4),
                            "2D_exact_astar_pct": round(100.0 * sum(r["2D_exact_astar_of2"] for r in sub) / nb, 2),
                            "2D_empty_eoos_pct": round(100.0 * sum(r["2D_empty_eoos_of2"] for r in sub) / nb, 2),
                            "NamedQuota_exact_astar_pct": round(100.0 * sum(r["NQ_exact_astar_of2"] for r in sub) / nb, 2),
                        })
        write_csv_rows(tables_dir / "sens_07_option_a_vs_option_b_bridge.csv", m7_agg)

        summary_json["optb_bridge_wall_s"] = round(time.perf_counter() - t_ob, 2)
        write_json(sum_path, summary_json)
        print(f"[STAGE 3B OPTION A vs B BRIDGE DONE in {summary_json['optb_bridge_wall_s']}s]", flush=True)

    print(f"[STAGE 3B ({args.part}) COMPLETE in {time.perf_counter() - t0:.2f}s]", flush=True)


if __name__ == "__main__":
    main()
