"""Adversarial Audit v1.4 — Axis 5 (X2 Bayes-VOI 3-Channel Dissection & S3 Construct Validity / NoPureGNE)
+ Axis 6 (THEORY_V14 P1-P5 Proofs, Exact A2.1 Monotonicity, P2b Rosen vGNE / Soft-Cap Counterfactual on M^K,
P4 Leak-Free Ex-Ante Ambiguity Counterfactual, and TAWOS Census Verification).

Strictly read-only on v1_3/, v1_4/, data/, data_generation/. Writes ONLY to redo/baseline/versions/v1_4_audit/.
"""
from __future__ import annotations

import copy
import csv
import json
import math
import os
import statistics
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as F
from itertools import product
from pathlib import Path

import numpy as np

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
sys.dont_write_bytecode = True

ADDENDUM_DIR = Path(__file__).resolve().parent
V14_DIR = ADDENDUM_DIR.parent
V13_DIR = V14_DIR
TABLES_OUT = ADDENDUM_DIR / "tables"
TABLES_OUT.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(V14_DIR))
sys.path.insert(0, str(V14_DIR / "tools"))

from src.baselines_external import solve_external_and_trivial_baselines  # noqa: E402
from src.common_v13 import dist_stats, get_workers, read_json, read_jsonl  # noqa: E402
from src.evaluator_v13 import _resolve_deployed_oos_equilibria, evaluate_project_on_truth  # noqa: E402
from src.mslib_clean_adapter import (  # noqa: E402
    CleanScheduleBank,
    build_action_modes,
    dispatch_dynamic,
    effective_priority,
    task_durations,
)
from src.solver_2d_chebyshev import (  # noqa: E402
    compute_regret_2d,
    j_sys_exact,
    leader_rho_map,
    solve_1d_and_2d_pricing,
    team_jt_phys_map,
)
from src.solver_named_quota import solve_named_quota_perstax  # noqa: E402
from src.tawos_tier1_pipeline import build_empirical_cond_bank, laws_from_cond_bank, posterior_weights_for_signal  # noqa: E402
from run_sensitivity_pack import _make_calibrated_context, _pooled_truth_z_bank  # noqa: E402
from run_track_b_mslib import network_cluster_of  # noqa: E402


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    keys = []
    for r in rows:
        for k in r:
            if k not in keys:
                keys.append(k)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


# ---------------------------------------------------------------------------
# Axis 5A: Bayes-VOI Invariants + Exact Telescopic 3-Channel Decomposition
# ---------------------------------------------------------------------------
def _voi_decomp_worker(bundle):
    c_tight, cfg, br_dec, br_tr = bundle
    bpid = c_tight["base_project_id"]
    stag = c_tight["subset_tag"]
    shared = cfg["shared_model_params"]
    eval_seeds = cfg["track_b_mslib"]["eval_seeds"]
    ev_fee = F(shared["evidence_fee_ncu"])
    prior = [F(v) for v in br_dec["prior_z"]]
    chan = [F(v) for v in br_dec["signal_channel_p_x1_given_z"]]
    wmap = {
        "masked": posterior_weights_for_signal(prior, chan, None),
        "0": posterior_weights_for_signal(prior, chan, 0),
        "1": posterior_weights_for_signal(prior, chan, 1),
    }
    cbank = build_empirical_cond_bank(c_tight["groups"], br_dec["pools"], 128, int(c_tight["mc_seed"]), bpid)
    pooled_z = _pooled_truth_z_bank(c_tight["groups"], br_tr["pools"], eval_seeds, bpid)
    laws = laws_from_cond_bank(pooled_z, prior, chan)
    c_cal = _make_calibrated_context(c_tight, shared["calibrated_regime"]["deadline_slack_ratio"])
    sig_cache = {}
    eval_cache = {}
    out_rows = []

    for reg, c_src in (("tight", c_tight), ("calibrated", c_cal)):
        c = dict(c_src)
        sched = CleanScheduleBank(c, cbank, shared_sig_cache=sig_cache)
        ps_map = {sk: sched.stats_for_weights(*wmap[sk]) for sk in wmap}
        tv_map = {sk: sched.task_duration_variances(*wmap[sk]) for sk in wmap}
        if reg == "calibrated":
            b0_tr = float(ps_map["masked"][(0, 0, 0)]["total"]["mean"])
            fee = F(max(1, int(round(0.20 * b0_tr * 4.0))), 4)
            c["expansion_fee"] = str(fee)
        else:
            fee = F(c["expansion_fee"])

        decs_true = {}
        decs_fixed_leader = {}
        for lm in ("0", "1/4"):
            lam = F(lm)
            decs_true[lm] = {}
            for sk in ("masked", "0", "1"):
                bo = solve_external_and_trivial_baselines(c, ps_map[sk], tv_map[sk], sched.feas, sched.feas_sets, lam, fee)
                ref = bo["reference"]
                po = solve_1d_and_2d_pricing(c, ps_map[sk], sched.feas, sched.feas_sets, lam, fee,
                                             ref["jt_phys"], ref["j_sys"], ref["leader_rho"], symlp_max_cells=4096)
                vo = solve_named_quota_perstax(c, ps_map[sk], sched.feas, lam, fee,
                                               ref["jt_phys"], ref["j_sys"], ref["leader_rho"],
                                               sched=sched, w0=wmap[sk][0], w1=wmap[sk][1], solve_unconstrained_ablation=False)
                decs_true[lm][sk] = {
                    "2D_TauSigma_Unique": po["mechanisms"]["2D_TauSigma_Unique"],
                    "AdminBan_Pess": bo["mechanisms"]["AdminBan_Pess"],
                    "NamedModeCap": vo["mechanisms"]["NamedModeCap"],
                    "NamedQuota_PersTax_NonNegTau": vo["mechanisms"]["NamedQuota_PersTax_NonNegTau"],
                    "B6b1_Proactive_SAA": bo["mechanisms"]["B6b1_Proactive_SAA"],
                }
            # Counterfactual where Leader's contract is FROZEN at masked across x=0 and x=1, while Followers observe x!
            decs_fixed_leader[lm] = {
                "masked": decs_true[lm]["masked"],
                "0": copy.deepcopy(decs_true[lm]["masked"]),
                "1": copy.deepcopy(decs_true[lm]["masked"]),
            }

        ev_true = evaluate_project_on_truth(c, decs_true, {}, laws, ev_fee, compute_oos_regret=False,
                                            compute_oos_uniqueness=False, shared_eval_sig_cache=eval_cache, run_eacgr=False)
        ev_fix = evaluate_project_on_truth(c, decs_fixed_leader, {}, laws, ev_fee, compute_oos_regret=False,
                                           compute_oos_uniqueness=False, shared_eval_sig_cache=eval_cache, run_eacgr=False)

        for lm in ("0", "1/4"):
            for m in ("2D_TauSigma_Unique", "AdminBan_Pess", "NamedModeCap", "NamedQuota_PersTax_NonNegTau", "B6b1_Proactive_SAA"):
                dm_m = decs_true[lm]["masked"][m]
                dm_0 = decs_true[lm]["0"][m]
                dm_1 = decs_true[lm]["1"][m]
                if any(d.get("status") != "OK" for d in (dm_m, dm_0, dm_1)):
                    continue
                same_ua = ((dm_0["u"], dm_0["action"]) == (dm_m["u"], dm_m["action"]) == (dm_1["u"], dm_1["action"]))
                if m == "2D_TauSigma_Unique":
                    same_contract = same_ua and (
                        (F(dm_0["tau"]), F(dm_0["sigma"])) == (F(dm_m["tau"]), F(dm_m["sigma"])) == (F(dm_1["tau"]), F(dm_1["sigma"]))
                    )
                elif m == "NamedModeCap":
                    same_contract = same_ua and (
                        (dm_0["named_quota_caps"], dm_0["named_beta_caps"])
                        == (dm_m["named_quota_caps"], dm_m["named_beta_caps"])
                        == (dm_1["named_quota_caps"], dm_1["named_beta_caps"])
                    )
                elif m == "NamedQuota_PersTax_NonNegTau":
                    same_contract = same_ua and (
                        ([F(v) for v in dm_0["tau_vec"]], [F(v) for v in dm_0["sigma_vec"]])
                        == ([F(v) for v in dm_m["tau_vec"]], [F(v) for v in dm_m["sigma_vec"]])
                        == ([F(v) for v in dm_1["tau_vec"]], [F(v) for v in dm_1["sigma_vec"]])
                    )
                else:
                    same_contract = same_ua

                j_mask = ev_true["metrics"][(lm, "masked", m)]["J_sys_cond"]
                j_evid = ev_true["metrics"][(lm, "evidence", m)]["J_sys_cond"]
                j_fix_evid = ev_fix["metrics"][(lm, "evidence", m)]["J_sys_cond"]
                # Telescopic identity: GrossVOI = (J_mask - J_fix_evid) + (J_fix_evid - J_evid)
                ch_follower = j_mask - j_fix_evid
                ch_leader = j_fix_evid - j_evid
                out_rows.append({
                    "project": bpid, "subset": stag, "cluster": network_cluster_of(bpid),
                    "regime": reg, "lambda": lm, "mechanism": m,
                    "same_ua": same_ua,
                    "same_full_contract": same_contract,
                    "tax_changed_while_ua_same": bool(same_ua and not same_contract),
                    "J_masked": round(j_mask, 6),
                    "J_fixed_leader_evid": round(j_fix_evid, 6),
                    "J_true_evid": round(j_evid, 6),
                    "GrossVOI_oos": round(j_mask - j_evid, 6),
                    "Ch_Follower_Info_Nonlin": round(ch_follower, 6),
                    "Ch_Leader_Contract_Change": round(ch_leader, 6),
                })
    return out_rows


def audit_bayes_voi_and_s3() -> dict:
    cfg = read_json(V14_DIR / "config.json")
    br_dec = read_json(V14_DIR / "data/tawos_empirical_risk_bridge.json")
    br_tr = read_json(V14_DIR / "data/evaluator_only/tawos_heldout_residual_truth.json")
    ctxs = sorted(read_jsonl(V14_DIR / "data/mslib_decision_inputs.jsonl"), key=lambda x: -int(x["real_task_count"]))

    # 1. Check invariants on sens_08_bayes_voi_raw.csv
    bv_rows = read_csv(V14_DIR / "tables/sens_08_bayes_voi_raw.csv")
    eta_order = ["0", "1/20", "3/20", "3/10", "9/20", "1/2"]
    eta_half_bad = [
        r for r in bv_rows
        if r["eta"] == "1/2" and r["decisions_all_ok"] == "True"
        and (r["decisions_identical_across_x"] != "True" or F(r["GrossVOI_in_sample_exact"]) != 0 or abs(float(r["GrossVOI_oos"])) > 1e-9)
    ]
    # Check B6b1 exact Blackwell monotonicity across all 120 trajectories
    b6b1_trajs = defaultdict(dict)
    for r in bv_rows:
        if r["mechanism"] == "B6b1_Proactive_SAA":
            b6b1_trajs[(r["project"], r["regime"], r["lambda"])][r["eta"]] = F(r["GrossVOI_in_sample_exact"])
    b6b1_mono_viol = 0
    for k_tr, emap in b6b1_trajs.items():
        seq = [emap[e] for e in eta_order]
        if any(seq[i] < seq[i + 1] for i in range(len(seq) - 1)) or seq[-1] != 0 or any(v < 0 for v in seq):
            b6b1_mono_viol += 1

    # 2. Run 3-channel telescopic decomposition at eta=0 across Core-30
    with ProcessPoolExecutor(max_workers=get_workers()) as pool:
        decomp_rows = [r for o in pool.map(_voi_decomp_worker, [(c, cfg, br_dec, br_tr) for c in ctxs]) for r in o]
    write_csv(TABLES_OUT / "addendum_05_voi_telescopic_decomp.csv", decomp_rows)

    decomp_summ = {}
    for reg in ("tight", "calibrated"):
        for lm in ("0", "1/4"):
            for m in ("2D_TauSigma_Unique", "AdminBan_Pess", "NamedModeCap", "NamedQuota_PersTax_NonNegTau", "B6b1_Proactive_SAA"):
                sub = [r for r in decomp_rows if r["regime"] == reg and r["lambda"] == lm and r["mechanism"] == m]
                if not sub:
                    continue
                same_ua_sub = [r for r in sub if r["same_ua"]]
                tax_chg_sub = [r for r in sub if r["tax_changed_while_ua_same"]]
                decomp_summ[f"{reg}_lam{lm}_{m}"] = {
                    "n_proj": len(sub),
                    "pct_same_ua": round(100.0 * len(same_ua_sub) / len(sub), 2),
                    "pct_same_full_contract": round(100.0 * sum(1 for r in sub if r["same_full_contract"]) / len(sub), 2),
                    "pct_tax_changed_while_ua_same": round(100.0 * len(tax_chg_sub) / len(sub), 2),
                    "mean_GrossVOI_oos": round(statistics.mean(r["GrossVOI_oos"] for r in sub), 4),
                    "mean_Ch_Follower_Info": round(statistics.mean(r["Ch_Follower_Info_Nonlin"] for r in sub), 4),
                    "mean_Ch_Leader_Contract": round(statistics.mean(r["Ch_Leader_Contract_Change"] for r in sub), 4),
                    "when_same_ua_GrossVOI": round(statistics.mean(r["GrossVOI_oos"] for r in same_ua_sub), 4) if same_ua_sub else None,
                    "when_same_ua_Ch_Follower": round(statistics.mean(r["Ch_Follower_Info_Nonlin"] for r in same_ua_sub), 4) if same_ua_sub else None,
                    "when_same_ua_Ch_Leader_TaxOnly": round(statistics.mean(r["Ch_Leader_Contract_Change"] for r in same_ua_sub), 4) if same_ua_sub else None,
                }

    # 3. S3 NoPureGNE / D10 Missingness Audit
    rc_rows = read_csv(V14_DIR / "tables/sens_09_risk_and_construct_raw.csv")
    missing_cells = []
    for r in rc_rows:
        for k_col, val in r.items():
            if k_col.endswith("_Jsys") and val == "":
                missing_cells.append({"project": r["project"], "sweep": r["sweep"], "eff": r["efficacy_discount"], "cost_mult": r["cost_mult"], "col": k_col})

    # Re-evaluate the exact Set1_14 cells where AdminBan_Pess is missing (eff=1 cost=8 on Set1_10; eff=1/2 cost=4 on Set1_06)
    # with MinEps fallback vs B0 fallback to measure paired bias!
    ctx_by_id = {c["base_project_id"]: c for c in ctxs}
    shared = cfg["shared_model_params"]
    eval_seeds = cfg["track_b_mslib"]["eval_seeds"]
    ev_fee = F(shared["evidence_fee_ncu"])
    prior = [F(v) for v in br_dec["prior_z"]]
    chan = [F(v) for v in br_dec["signal_channel_p_x1_given_z"]]
    wmap = {
        "masked": posterior_weights_for_signal(prior, chan, None),
        "0": posterior_weights_for_signal(prior, chan, 0),
        "1": posterior_weights_for_signal(prior, chan, 1),
    }

    s3_imputations = []
    for ef_s, cm_s in (("1", "8"), ("1/2", "4")):
        s1_sub = [r for r in rc_rows if r["sweep"] == "S3_construct" and r["subset"] == "Set1_Synthetic" and r["efficacy_discount"] == ef_s and r["cost_mult"] == cm_s]
        # Find missing project(s)
        miss_projs = [r["project"] for r in s1_sub if r["AdminBan_Pess_Jsys"] == ""]
        mineps_ab_by_p = {}
        for pid in miss_projs:
            c_use = dict(ctx_by_id[pid])
            c_use["action_modes"] = build_action_modes(3, F(shared["unit_mitigation_cost"]), cost_mult=F(cm_s))
            c_use.pop("_v12_meta", None)
            cbank = build_empirical_cond_bank(c_use["groups"], br_dec["pools"], 128, int(c_use["mc_seed"]), pid)
            sched = CleanScheduleBank(c_use, cbank, efficacy_discount=F(ef_s))
            pooled_z = _pooled_truth_z_bank(c_use["groups"], br_tr["pools"], eval_seeds, pid)
            laws = laws_from_cond_bank(pooled_z, prior, chan)
            fee = F(c_use["expansion_fee"])
            modes = c_use["action_modes"]
            ban_feas = {u: [a for a in sched.feas[u] if all(int(modes[i][a[i]]["priority_boost"]) == 0 for i in range(3))] for u in (0, 1)}
            ban_sets = {u: set(ban_feas[u]) for u in (0, 1)}
            decs = {"0": {}}
            for sk in ("masked", "0", "1"):
                ps = sched.stats_for_weights(*wmap[sk])
                jt = team_jt_phys_map(sched.feas[1], ps, F(0), 3)
                # Min-eps pessimistic AdminBan when pure GNE is empty in both u=0 and u=1
                cands = []
                for u in (0, 1):
                    regs = {a: compute_regret_2d(a, ban_sets[u], jt, modes, F(0), F(0), F(0))[0] for a in ban_feas[u]}
                    me = min(regs.values())
                    eq_me = [a for a in ban_feas[u] if regs[a] == me]
                    ap = max(eq_me, key=lambda a: (j_sys_exact(u, a, ps, F(0), fee), tuple(-v for v in a)))
                    cands.append((me, j_sys_exact(u, ap, ps, F(0), fee), u, ap))
                _, jv, ub, ab = min(cands)
                decs["0"][sk] = {
                    "AdminBan_Pess": {
                        "status": "OK", "u": ub, "action": list(ab), "J_sys": jv,
                        "tau": F(0), "sigma": F(0), "transfers": [F(0)] * 3, "lump_sum_offsets": [F(0)] * 3,
                    }
                }
            ev = evaluate_project_on_truth(c_use, decs, {}, laws, ev_fee, efficacy_discount=F(ef_s), run_eacgr=False, fast_lam0=True)
            mineps_ab_by_p[pid] = ev["metrics"][("0", "evidence", "AdminBan_Pess")]["J_sys_cond"]

        # Compare Before (13/14) vs After (14/14 with MinEps fallback and with B0 fallback)
        d_13 = [float(r["NamedQuota_Plus_AdminBan_Jsys"]) - float(r["AdminBan_Pess_Jsys"]) for r in s1_sub if r["AdminBan_Pess_Jsys"] != ""]
        d_14_mineps = [
            float(r["NamedQuota_Plus_AdminBan_Jsys"]) - (float(r["AdminBan_Pess_Jsys"]) if r["AdminBan_Pess_Jsys"] != "" else mineps_ab_by_p[r["project"]])
            for r in s1_sub
        ]
        d_14_b0fb = [
            float(r["NamedQuota_Plus_AdminBan_Jsys"]) - (float(r["AdminBan_Pess_Jsys"]) if r["AdminBan_Pess_Jsys"] != "" else float(r["B0_Det_MSRCPSP_Jsys"]))
            for r in s1_sub
        ]
        d_nmc_13 = [float(r["NamedModeCap_Jsys"]) - float(r["AdminBan_Pess_Jsys"]) for r in s1_sub if r["AdminBan_Pess_Jsys"] != ""]
        d_nmc_14_mineps = [
            float(r["NamedModeCap_Jsys"]) - (float(r["AdminBan_Pess_Jsys"]) if r["AdminBan_Pess_Jsys"] != "" else mineps_ab_by_p[r["project"]])
            for r in s1_sub
        ]
        s3_imputations.append({
            "efficacy": ef_s,
            "cost_mult": cm_s,
            "missing_projects": miss_projs,
            "imputed_mineps_AdminBan_Jsys": mineps_ab_by_p,
            "missing_proj_NQAB_Jsys": {r["project"]: float(r["NamedQuota_Plus_AdminBan_Jsys"]) for r in s1_sub if r["project"] in miss_projs},
            "missing_proj_NMC_Jsys": {r["project"]: float(r["NamedModeCap_Jsys"]) for r in s1_sub if r["project"] in miss_projs},
            "missing_proj_B0_Jsys": {r["project"]: float(r["B0_Det_MSRCPSP_Jsys"]) for r in s1_sub if r["project"] in miss_projs},
            "d_NQAB_minus_AB_before_13of14": round(statistics.mean(d_13), 4),
            "d_NQAB_minus_AB_after_14of14_mineps": round(statistics.mean(d_14_mineps), 4),
            "d_NQAB_minus_AB_after_14of14_B0fb": round(statistics.mean(d_14_b0fb), 4),
            "d_NMC_minus_AB_before_13of14": round(statistics.mean(d_nmc_13), 4),
            "d_NMC_minus_AB_after_14of14_mineps": round(statistics.mean(d_nmc_14_mineps), 4),
        })

    return {
        "bayes_voi_eta_half_violations": len(eta_half_bad),
        "b6b1_blackwell_monotonicity_violations_of_120": b6b1_mono_viol,
        "voi_3channel_telescopic_summary": decomp_summ,
        "s3_missing_cells_total": len(missing_cells),
        "s3_missing_cells": missing_cells,
        "s3_nopuregne_before_vs_after": s3_imputations,
    }


# ---------------------------------------------------------------------------
# Axis 6A: Exact A2.1 Monotonicity Check vs verify_propositions.py + P2b Rosen vGNE / Soft-Cap Counterfactual
# ---------------------------------------------------------------------------
def _p2_and_p2b_worker(bundle):
    c_tight, cfg, br_dec, br_tr, run_p2b_full125 = bundle
    bpid = c_tight["base_project_id"]
    stag = c_tight["subset_tag"]
    shared = cfg["shared_model_params"]
    eval_seeds = cfg["track_b_mslib"]["eval_seeds"]
    prior = [F(v) for v in br_dec["prior_z"]]
    chan = [F(v) for v in br_dec["signal_channel_p_x1_given_z"]]
    wmap = {
        "masked": posterior_weights_for_signal(prior, chan, None),
        "0": posterior_weights_for_signal(prior, chan, 0),
        "1": posterior_weights_for_signal(prior, chan, 1),
    }
    cbank = build_empirical_cond_bank(c_tight["groups"], br_dec["pools"], 128, int(c_tight["mc_seed"]), bpid)
    c_cal = _make_calibrated_context(c_tight, shared["calibrated_regime"]["deadline_slack_ratio"])
    sig_cache = {}

    a21_rows = []
    p2b_rows = []

    pooled_z = _pooled_truth_z_bank(c_tight["groups"], br_tr["pools"], eval_seeds, bpid) if run_p2b_full125 else None
    laws = laws_from_cond_bank(pooled_z, prior, chan) if run_p2b_full125 else None

    for reg, c_src in (("tight", c_tight), ("calibrated", c_cal)):
        c = dict(c_src)
        sched = CleanScheduleBank(c, cbank, shared_sig_cache=sig_cache)
        modes = c["action_modes"]
        k = len(modes)
        caps = {0: int(c["cap_base"]), 1: int(c["cap_base"]) + int(c["cap_add"])}
        ps_masked = sched.stats_for_weights(*wmap["masked"])
        if reg == "calibrated":
            b0_tr = float(ps_masked[(0, 0, 0)]["total"]["mean"])
            fee = F(max(1, int(round(0.20 * b0_tr * 4.0))), 4)
            c["expansion_fee"] = str(fee)
        else:
            fee = F(c["expansion_fee"])

        # Exact A2.1 check vs verify_propositions.py metric
        for sk in ("masked", "0", "1"):
            ps = sched.stats_for_weights(*wmap[sk])
            for lm in ("0", "1/4"):
                lam = F(lm)
                jt = team_jt_phys_map(sched.feas[1], ps, lam, k)
                for u in (0, 1):
                    feas, fset = sched.feas[u], sched.feas_sets[u]
                    # Builder's metric (includes max_w==0 trivial singletons, weighted by |opts|, weak any)
                    b_hits = b_tot = 0
                    for a in feas:
                        for i in range(k):
                            opts = [a[:i] + (m,) + a[i + 1:] for m in range(len(modes[i])) if (a[:i] + (m,) + a[i + 1:]) in fset]
                            best = min(jt[b][i] for b in opts)
                            br_set = [b for b in opts if jt[b][i] == best]
                            max_w = max(int(modes[i][b[i]]["units"]) for b in opts)
                            b_tot += 1
                            b_hits += int(any(int(modes[i][b[i]]["units"]) == max_w for b in br_set))

                    # Exact THEORY_V14 A2.1: unique (i, a_-i) with max_w >= 1, strict psi_i(w+1) < psi_i(w) for all reachable w+1!
                    seen_ami = set()
                    ex_hits = ex_tot = 0
                    state_holds_all = True
                    for a in feas:
                        for i in range(k):
                            ami = a[:i] + (-1,) + a[i + 1:]
                            if ami in seen_ami:
                                continue
                            seen_ami.add(ami)
                            opts = [a[:i] + (m,) + a[i + 1:] for m in range(len(modes[i])) if (a[:i] + (m,) + a[i + 1:]) in fset]
                            max_w = max(int(modes[i][b[i]]["units"]) for b in opts)
                            if max_w == 0:
                                continue  # A2.1 has zero hypotheses when w+1=1 is unreachable!
                            psi = {}
                            for w_lv in range(max_w + 1):
                                psi[w_lv] = min(jt[b][i] for b in opts if int(modes[i][b[i]]["units"]) == w_lv)
                            ok_steps = all(psi[w_lv + 1] < psi[w_lv] for w_lv in range(max_w))
                            ex_tot += 1
                            ex_hits += int(ok_steps)
                            if not ok_steps:
                                state_holds_all = False

                    a21_rows.append({
                        "project": bpid, "subset": stag, "regime": reg, "lambda": lm, "state": sk, "u": u,
                        "builder_monotone_share": round(b_hits / b_tot, 5),
                        "exact_A21_pair_share": round(ex_hits / ex_tot, 5) if ex_tot else None,
                        "exact_A21_state_holds_100pct": state_holds_all,
                    })

        # P2b Counterfactual on full M^K = 125 profiles (by setting temporary cap_add = 6 - cap_base so feas[1] == M^K!)
        if run_p2b_full125:
            c_full = dict(c)
            c_full["cap_add"] = 6 - int(c["cap_base"])
            sched_full = CleanScheduleBank(c_full, cbank, shared_sig_cache=sig_cache)
            all_125 = sched_full.feas[1]  # all 5^3 = 125 profiles!
            assert len(all_125) == 125

            # Precompute OOS truth stats on all 125 profiles for x=0 and x=1
            ps_oos_x = {}
            for x_idx, (_, pmf_x) in enumerate(laws):
                sc_oos = CleanScheduleBank(c_full, {0: pmf_x, 1: pmf_x}, shared_sig_cache=sig_cache)
                ps_oos_x[str(x_idx)] = sc_oos.stats_for_weights(F(1), F(0))

            for lm in ("0", "1/4"):
                lam = F(lm)
                gamma = F(1) + lam
                jt_oos_by_x = {sk: team_jt_phys_map(all_125, ps_oos_x[sk], lam, k) for sk in ("0", "1")}
                jsys_oos_by_xu = {
                    (sk, u_v): {a: j_sys_exact(u_v, a, ps_oos_x[sk], lam, fee) for a in all_125}
                    for sk in ("0", "1") for u_v in (0, 1)
                }

                for x_idx, (px, _) in enumerate(laws):
                    sk = str(x_idx)
                    ps_in = sched_full.stats_for_weights(*wmap[sk])
                    jt_in = team_jt_phys_map(all_125, ps_in, lam, k)
                    jsys_in_u = {u_v: {a: j_sys_exact(u_v, a, ps_in, lam, fee) for a in all_125} for u_v in (0, 1)}

                    # Baseline NamedModeCap & 2D_Unique on true physical cap sched
                    ps_phys = sched.stats_for_weights(*wmap[sk])
                    tv_phys = sched.task_duration_variances(*wmap[sk])
                    bo = solve_external_and_trivial_baselines(c, ps_phys, tv_phys, sched.feas, sched.feas_sets, lam, fee)
                    ref = bo["reference"]
                    po = solve_1d_and_2d_pricing(c, ps_phys, sched.feas, sched.feas_sets, lam, fee,
                                                 ref["jt_phys"], ref["j_sys"], ref["leader_rho"], symlp_max_cells=4096)
                    vo = solve_named_quota_perstax(c, ps_phys, sched.feas, lam, fee,
                                                   ref["jt_phys"], ref["j_sys"], ref["leader_rho"],
                                                   sched=sched, w0=wmap[sk][0], w1=wmap[sk][1], solve_unconstrained_ablation=False)
                    ban_feas = {u_v: [a for a in sched.feas[u_v] if all(int(modes[i][a[i]]["priority_boost"]) == 0 for i in range(k))] for u_v in (0, 1)}
                    ban_sets = {u_v: set(ban_feas[u_v]) for u_v in (0, 1)}
                    res_nmc = _resolve_deployed_oos_equilibria("NamedModeCap", vo["mechanisms"]["NamedModeCap"],
                                                               sched.feas, sched.feas_sets, ban_feas, ban_sets,
                                                               jt_oos_by_x[sk], jsys_oos_by_xu[(sk, int(vo["mechanisms"]["NamedModeCap"]["u"]))], modes, lam)
                    j_nmc_oos = float(jsys_oos_by_xu[(sk, int(vo["mechanisms"]["NamedModeCap"]["u"]))][res_nmc["a_pess"]])
                    if po["mechanisms"]["2D_TauSigma_Unique"]["status"] == "OK":
                        res_2d = _resolve_deployed_oos_equilibria("2D_TauSigma_Unique", po["mechanisms"]["2D_TauSigma_Unique"],
                                                                  sched.feas, sched.feas_sets, ban_feas, ban_sets,
                                                                  jt_oos_by_x[sk], jsys_oos_by_xu[(sk, int(po["mechanisms"]["2D_TauSigma_Unique"]["u"]))], modes, lam)
                        j_2d_oos = float(jsys_oos_by_xu[(sk, int(po["mechanisms"]["2D_TauSigma_Unique"]["u"]))][res_2d["a_pess"]])
                    else:
                        j_2d_oos = None

                    # Counterfactual P2b-1: Exact Discrete Rosen vGNE R_M(u, 0) on full deviation domain D_i = M!
                    # Profile a in A(u) is in R_M(u, 0) iff there exists mu >= 0 with:
                    #   (1) mu * (B(u) - sum_i w(a_i)) == 0
                    #   (2) For all i and all x in M: jt_in[a][i] + gamma*mu*w(a_i) <= jt_in[(x, a_-i)][i] + gamma*mu*w(x)
                    # Equivalent interval for mu:
                    #   - If w(x) == w(a_i): requires jt_in[a][i] <= jt_in[b][i]
                    #   - If w(x) > w(a_i):  mu >= (jt_in[a][i] - jt_in[b][i]) / (gamma * (w(x) - w(a_i)))
                    #   - If w(x) < w(a_i):  mu <= (jt_in[b][i] - jt_in[a][i]) / (gamma * (w(a_i) - w(x)))
                    rosen_cands = []
                    rosen_total_u0 = 0
                    rosen_total_u1 = 0
                    for u_v in (0, 1):
                        b_cap = caps[u_v]
                        r_u = []
                        for a in sched.feas[u_v]:
                            w_sum = sum(int(modes[i][a[i]]["units"]) for i in range(k))
                            mu_lo = F(0)
                            mu_hi = F(0) if w_sum < b_cap else F(10**9)
                            ok_a = True
                            for i in range(k):
                                wi = int(modes[i][a[i]]["units"])
                                for m_idx in range(len(modes[i])):
                                    if m_idx == a[i]:
                                        continue
                                    b = a[:i] + (m_idx,) + a[i + 1:]
                                    wj = int(modes[i][m_idx]["units"])
                                    if wj == wi:
                                        if jt_in[a][i] > jt_in[b][i]:
                                            ok_a = False
                                            break
                                    elif wj > wi:
                                        bound = (jt_in[a][i] - jt_in[b][i]) / (gamma * F(wj - wi))
                                        if bound > mu_lo:
                                            mu_lo = bound
                                    else:
                                        bound = (jt_in[b][i] - jt_in[a][i]) / (gamma * F(wi - wj))
                                        if bound < mu_hi:
                                            mu_hi = bound
                                if not ok_a or mu_lo > mu_hi:
                                    ok_a = False
                                    break
                            if ok_a and mu_lo <= mu_hi:
                                mu_mid = (mu_lo + mu_hi) / F(2) if mu_hi < F(10**8) else (mu_lo + F(1))
                                r_u.append((a, mu_lo, mu_hi, mu_mid))
                        if u_v == 0:
                            rosen_total_u0 = len(r_u)
                        else:
                            rosen_total_u1 = len(r_u)
                        if r_u:
                            # Leader picks mu_mid of best Rosen candidate, evaluated pessimistically under that mu_mid!
                            for a_r, mlo, mhi, mmid in r_u:
                                # Under anonymous shadow price sigma = -mmid (so team pays +gamma*mmid*w_i, budget-balanced) on M^K:
                                eq_in_mu = [
                                    p for p in all_125
                                    if compute_regret_2d(p, set(all_125), jt_in, modes, lam, F(0), -mmid)[0] == 0
                                ]
                                if eq_in_mu:
                                    ap_in = max(eq_in_mu, key=lambda p: jsys_in_u[u_v][p])
                                    rosen_cands.append((jsys_in_u[u_v][ap_in], u_v, mmid, len(eq_in_mu)))

                    if rosen_cands:
                        _, u_ros, mu_ros, eq_cnt_ros = min(rosen_cands, key=lambda z: (z[0], z[1]))
                        # Evaluate deployed anonymous shadow price sigma = -mu_ros OOS on M^K (with physical cap or soft penalty pi=15 for excess)
                        # On physical cap feas[u_ros]:
                        eq_oos_phys = [
                            p for p in sched.feas[u_ros]
                            if compute_regret_2d(p, sched.feas_sets[u_ros], jt_oos_by_x[sk], modes, lam, F(0), -mu_ros)[0] == 0
                        ]
                        if not eq_oos_phys:
                            regs_p = {p: compute_regret_2d(p, sched.feas_sets[u_ros], jt_oos_by_x[sk], modes, lam, F(0), -mu_ros)[0] for p in sched.feas[u_ros]}
                            me_p = min(regs_p.values())
                            eq_oos_phys = [p for p in sched.feas[u_ros] if regs_p[p] == me_p]
                        ap_ros_phys = max(eq_oos_phys, key=lambda p: jsys_oos_by_xu[(sk, u_ros)][p])
                        j_ros_phys_oos = float(jsys_oos_by_xu[(sk, u_ros)][ap_ros_phys])
                        rosen_exists = True
                    else:
                        rosen_exists = False
                        eq_cnt_ros = 0
                        j_ros_phys_oos = None

                    # Counterfactual P2b-2: Soft-cap linear penalty game (pi_over = 15 NCU per excess unit above B(u))!
                    # Any profile a in M^K is allowed; if sum w > B(u), each excess unit incurs penalty pi_over on system AND on teams using w_i > 0
                    pi_over = F(15)
                    best_soft = None
                    for u_v in (0, 1):
                        b_cap = caps[u_v]
                        jt_soft_in = {}
                        for a in all_125:
                            ws = [int(modes[i][a[i]]["units"]) for i in range(k)]
                            tot_w = sum(ws)
                            exc = max(0, tot_w - b_cap)
                            # proportional or marginal surcharge: team i pays pi_over * exc * (w_i / tot_w)
                            jt_soft_in[a] = tuple(
                                jt_in[a][i] + (gamma * pi_over * F(exc * ws[i], tot_w) if exc > 0 else F(0))
                                for i in range(k)
                            )
                        eq_s_in = [
                            a for a in all_125
                            if all(jt_soft_in[a][i] <= jt_soft_in[a[:i] + (m_i,) + a[i + 1:]][i] for i in range(k) for m_i in range(len(modes[i])))
                        ]
                        if eq_s_in:
                            ap_s = max(eq_s_in, key=lambda a: jsys_in_u[u_v][a] + gamma * pi_over * F(max(0, sum(int(modes[i][a[i]]["units"]) for i in range(k)) - b_cap)))
                            jv_s = jsys_in_u[u_v][ap_s] + gamma * pi_over * F(max(0, sum(int(modes[i][ap_s[i]]["units"]) for i in range(k)) - b_cap))
                            if best_soft is None or jv_s < best_soft[0]:
                                best_soft = (jv_s, u_v, len(eq_s_in))

                    if best_soft is not None:
                        _, u_sf, n_eq_sf_in = best_soft
                        b_cap = caps[u_sf]
                        jt_soft_oos = {}
                        for a in all_125:
                            ws = [int(modes[i][a[i]]["units"]) for i in range(k)]
                            tot_w = sum(ws)
                            exc = max(0, tot_w - b_cap)
                            jt_soft_oos[a] = tuple(
                                jt_oos_by_x[sk][a][i] + (gamma * pi_over * F(exc * ws[i], tot_w) if exc > 0 else F(0))
                                for i in range(k)
                            )
                        eq_s_oos = [
                            a for a in all_125
                            if all(jt_soft_oos[a][i] <= jt_soft_oos[a[:i] + (m_i,) + a[i + 1:]][i] for i in range(k) for m_i in range(len(modes[i])))
                        ]
                        if not eq_s_oos:
                            # min-eps fallback
                            regs_sf = {
                                a: max(jt_soft_oos[a][i] - jt_soft_oos[a[:i] + (m_i,) + a[i + 1:]][i] for i in range(k) for m_i in range(len(modes[i])))
                                for a in all_125
                            }
                            me_sf = min(regs_sf.values())
                            eq_s_oos = [a for a in all_125 if regs_sf[a] == me_sf]
                        ap_sf_oos = max(eq_s_oos, key=lambda a: jsys_oos_by_xu[(sk, u_sf)][a] + gamma * pi_over * F(max(0, sum(int(modes[i][a[i]]["units"]) for i in range(k)) - b_cap)))
                        j_soft_oos = float(jsys_oos_by_xu[(sk, u_sf)][ap_sf_oos] + gamma * pi_over * F(max(0, sum(int(modes[i][ap_sf_oos[i]]["units"]) for i in range(k)) - b_cap)))
                        n_eq_sf_oos = len(eq_s_oos)
                    else:
                        j_soft_oos = None
                        n_eq_sf_in = 0
                        n_eq_sf_oos = 0

                    p2b_rows.append({
                        "project": bpid, "subset": stag, "cluster": network_cluster_of(bpid),
                        "regime": reg, "lambda": lm, "x": x_idx, "px": float(px),
                        "rosen_R_M_count_u0": rosen_total_u0,
                        "rosen_R_M_count_u1": rosen_total_u1,
                        "rosen_exists": rosen_exists,
                        "rosen_eq_count_under_mu_in": eq_cnt_ros,
                        "J_rosen_shadow_oos": j_ros_phys_oos,
                        "softcap_pi15_eq_in": n_eq_sf_in,
                        "softcap_pi15_eq_oos": n_eq_sf_oos,
                        "J_softcap_pi15_oos": j_soft_oos,
                        "J_2D_Unique_oos": j_2d_oos,
                        "J_NamedModeCap_oos": j_nmc_oos,
                    })

    return a21_rows, p2b_rows


# ---------------------------------------------------------------------------
# Axis 6B: P4 Leak-Free Ex-Ante 1H-Bootstrap Ambiguity Set Counterfactual
# ---------------------------------------------------------------------------
def _p4_exante_worker(bundle):
    c_tight, cfg, br_dec, br_tr = bundle
    bpid = c_tight["base_project_id"]
    stag = c_tight["subset_tag"]
    shared = cfg["shared_model_params"]
    eval_seeds = cfg["track_b_mslib"]["eval_seeds"]
    prior = [F(v) for v in br_dec["prior_z"]]
    chan = [F(v) for v in br_dec["signal_channel_p_x1_given_z"]]
    wmap = {
        "masked": posterior_weights_for_signal(prior, chan, None),
        "0": posterior_weights_for_signal(prior, chan, 0),
        "1": posterior_weights_for_signal(prior, chan, 1),
    }
    cbank_1h = build_empirical_cond_bank(c_tight["groups"], br_dec["pools"], 128, int(c_tight["mc_seed"]), bpid)
    # 5 LEAK-FREE ex-ante bootstrap banks drawn strictly from br_dec["pools"] (1H training data ONLY!)
    exante_1h_banks = [
        build_empirical_cond_bank(c_tight["groups"], br_dec["pools"], 64, 20269901 + bi, f"{bpid}_exante1h_b{bi}")
        for bi in range(5)
    ]
    eval_2h_banks = [
        build_empirical_cond_bank(c_tight["groups"], br_tr["pools"], 64, int(sd), f"{bpid}_empirical_bootstrap_b{bi}")
        for bi, sd in enumerate(eval_seeds)
    ]
    pooled_2h = {}
    for z in (0, 1):
        acc = defaultdict(lambda: F(0))
        for bk in eval_2h_banks:
            for y, py in bk[z]:
                acc[y] += py / F(len(eval_2h_banks))
        pooled_2h[z] = sorted(acc.items())

    dist_banks = [("1H", cbank_1h)] + [(f"1H_b{i}", bk) for i, bk in enumerate(exante_1h_banks)] + [("2H_pool", pooled_2h)]
    exante_names = ("1H", "1H_b0", "1H_b1", "1H_b2", "1H_b3", "1H_b4")
    c_cal = _make_calibrated_context(c_tight, shared["calibrated_regime"]["deadline_slack_ratio"])
    sig_cache = {}
    rows = []
    ir_tol = F(1, 100)

    for reg, c_src in (("tight", c_tight), ("calibrated", c_cal)):
        c = dict(c_src)
        modes = c["action_modes"]
        k = len(modes)
        n_parties = k + 1
        scheds = {dn: CleanScheduleBank(c, bk, shared_sig_cache=sig_cache) for dn, bk in dist_banks}
        feas, feas_sets = scheds["1H"].feas, scheds["1H"].feas_sets
        ban_feas = {u: [a for a in feas[u] if all(int(modes[i][a[i]]["priority_boost"]) == 0 for i in range(k))] for u in (0, 1)}
        ban_sets = {u: set(ban_feas[u]) for u in (0, 1)}
        ps_mask = scheds["1H"].stats_for_weights(*wmap["masked"])
        if reg == "calibrated":
            b0_tr = float(ps_mask[(0, 0, 0)]["total"]["mean"])
            fee = F(max(1, int(round(0.20 * b0_tr * 4.0))), 4)
            c["expansion_fee"] = str(fee)
        else:
            fee = F(c["expansion_fee"])

        ps_dx = {(dn, sk): scheds[dn].stats_for_weights(*wmap[sk]) for dn, _ in dist_banks for sk in ("0", "1")}
        tv_1h = {sk: scheds["1H"].task_duration_variances(*wmap[sk]) for sk in ("0", "1")}

        for lm in ("0", "1/4"):
            lam = F(lm)
            gamma = F(1) + lam
            jt_dx = {(dn, sk): team_jt_phys_map(feas[1], ps_dx[(dn, sk)], lam, k) for dn, _ in dist_banks for sk in ("0", "1")}
            lrho_dx = {(dn, sk): leader_rho_map(feas[1], ps_dx[(dn, sk)], lam) for dn, _ in dist_banks for sk in ("0", "1")}
            jsys_dxu = {(dn, sk, u_v): {a: j_sys_exact(u_v, a, ps_dx[(dn, sk)], lam, fee) for a in feas[u_v]}
                        for dn, _ in dist_banks for sk in ("0", "1") for u_v in (0, 1)}

            for sk in ("0", "1"):
                bo = solve_external_and_trivial_baselines(c, ps_dx[("1H", sk)], tv_1h[sk], feas, feas_sets, lam, fee)
                ref_in = bo["reference"]
                vo = solve_named_quota_perstax(c, ps_dx[("1H", sk)], feas, lam, fee,
                                               ref_in["jt_phys"], ref_in["j_sys"], ref_in["leader_rho"],
                                               sched=scheds["1H"], w0=wmap[sk][0], w1=wmap[sk][1], solve_unconstrained_ablation=False)
                dm = vo["mechanisms"]["NamedQuota_PersTax_NonNegTau_WBB_IR"]
                if dm.get("status") != "OK":
                    continue
                u_v = int(dm["u"])
                s_code = [F(v) for v in dm["lump_sum_offsets"]] + [-sum(F(v) for v in dm["lump_sum_offsets"])]

                d_ref_u0 = bo["mechanisms"].get("Untolled_GNE_u0_Opt")
                d_b0 = bo["mechanisms"].get("B0_Det_MSRCPSP")
                deltas = {}
                for dn, _ in dist_banks:
                    if d_ref_u0 is not None and d_ref_u0["status"] == "OK":
                        a_ref = _resolve_deployed_oos_equilibria("Untolled_GNE_u0_Opt", d_ref_u0, feas, feas_sets, ban_feas, ban_sets,
                                                                 jt_dx[(dn, sk)], jsys_dxu[(dn, sk, 0)], modes, lam)["a_pess"]
                    else:
                        a_ref = tuple(d_b0["action"])
                    res_d = _resolve_deployed_oos_equilibria("NamedQuota_PersTax_NonNegTau_WBB_IR", dm, feas, feas_sets, ban_feas, ban_sets,
                                                             jt_dx[(dn, sk)], jsys_dxu[(dn, sk, u_v)], modes, lam)
                    ab = res_d["a_pess"]
                    trs = res_d["actual_transfers_pess"]
                    r_jt, r_lr = jt_dx[(dn, sk)][a_ref], lrho_dx[(dn, sk)][a_ref]
                    d_t = [r_jt[i] - (jt_dx[(dn, sk)][ab][i] + gamma * trs[i]) for i in range(k)]
                    d_l = r_lr - (lrho_dx[(dn, sk)][ab] + gamma * (fee * F(u_v) - sum(trs, F(0))))
                    deltas[dn] = tuple(d_t + [d_l])

                m_ex = tuple(min(deltas[dn][p] for dn in exante_names) for p in range(n_parties))
                s_rob_ex = sum(m_ex, F(0))
                exante_feas = (s_rob_ex >= F(0))
                d2h = deltas["2H_pool"]
                scode_ok_2h = all(d2h[p] - gamma * s_code[p] >= -ir_tol for p in range(n_parties))
                if exante_feas:
                    s_vec_ex = [(m_ex[p] - s_rob_ex / F(n_parties)) / gamma for p in range(n_parties)]
                    srob_ex_ok_2h = all(d2h[p] - gamma * s_vec_ex[p] >= -ir_tol for p in range(n_parties))
                else:
                    # fallback to s_code when ex-ante P4 infeasible
                    srob_ex_ok_2h = scode_ok_2h

                rows.append({
                    "project": bpid, "subset": stag, "regime": reg, "lambda": lm, "x": sk,
                    "scode_oos_joint_ok": scode_ok_2h,
                    "exante_1h_boot_feasible": exante_feas,
                    "exante_srob_oos_joint_ok": srob_ex_ok_2h,
                })
    return rows


def audit_theory_and_tawos() -> dict:
    cfg = read_json(V14_DIR / "config.json")
    br_dec = read_json(V14_DIR / "data/tawos_empirical_risk_bridge.json")
    br_tr = read_json(V14_DIR / "data/evaluator_only/tawos_heldout_residual_truth.json")
    ctxs = sorted(read_jsonl(V14_DIR / "data/mslib_decision_inputs.jsonl"), key=lambda x: -int(x["real_task_count"]))

    # 1. Exact P1 numerical check on arbitrary distribution + constant transfer
    vp_sample = [(F(3, 2), F(1, 5)), (F(7, 1), F(2, 5)), (F(19, 2), F(3, 10)), (F(25, 1), F(1, 10))]
    c_const = F(-17, 6)
    lam_p1 = F(1, 4)
    st_raw = dist_stats(vp_sample, alpha=F(9, 10))
    st_shift = dist_stats([(v + c_const, p) for v, p in vp_sample], alpha=F(9, 10))
    p1_exact_diff = float(abs((st_shift["mean"] + lam_p1 * st_shift["cvar"]) - ((st_raw["mean"] + lam_p1 * st_raw["cvar"]) + (F(1) + lam_p1) * c_const)))

    # 2. Run A2.1 exact check on all 30 projects + P2b Rosen/Soft-Cap counterfactual on 12 representative projects
    rep12_ids = {
        "MSLIB_Set1_01", "MSLIB_Set1_02", "MSLIB_Set1_03", "MSLIB_Set1_06", "MSLIB_Set1_10", "MSLIB_Set1_14",
        "MSLIB_Set5_01", "MSLIB_Set5_02", "MSLIB_Set5_03", "MSLIB_Set5_07", "MSLIB_Set5_12", "MSLIB_Set5_35",
    }
    bundles_p2 = [(c, cfg, br_dec, br_tr, c["base_project_id"] in rep12_ids) for c in ctxs]
    with ProcessPoolExecutor(max_workers=get_workers()) as pool:
        p2_outs = list(pool.map(_p2_and_p2b_worker, bundles_p2))
    a21_rows = [r for o in p2_outs for r in o[0]]
    p2b_rows = [r for o in p2_outs for r in o[1]]
    write_csv(TABLES_OUT / "addendum_06_p2b_rosen_softcap_counterfactual.csv", p2b_rows)

    a21_summ = {}
    for reg in ("tight", "calibrated"):
        for lm in ("0", "1/4"):
            for grp, pred in (("Set1_14", lambda r: r["subset"].startswith("Set1")), ("Set5_16", lambda r: r["subset"].startswith("Set5"))):
                sub = [r for r in a21_rows if r["regime"] == reg and r["lambda"] == lm and pred(r)]
                a21_summ[f"{reg}_lam{lm}_{grp}"] = {
                    "n_state_u": len(sub),
                    "builder_monotone_share_mean": round(statistics.mean(r["builder_monotone_share"] for r in sub), 4),
                    "exact_A21_pair_share_mean": round(statistics.mean(r["exact_A21_pair_share"] for r in sub if r["exact_A21_pair_share"] is not None), 4),
                    "pct_states_satisfying_A21_100pct": round(100.0 * sum(1 for r in sub if r["exact_A21_state_holds_100pct"]) / len(sub), 2),
                }

    p2b_summ = {}
    for reg in ("tight", "calibrated"):
        for lm in ("0", "1/4"):
            sub = [r for r in p2b_rows if r["regime"] == reg and r["lambda"] == lm]
            by_p = defaultdict(lambda: defaultdict(float))
            ros_ok_projs = set()
            for r in sub:
                p = r["project"]
                by_p[p]["nmc"] += r["px"] * r["J_NamedModeCap_oos"]
                if r["J_2D_Unique_oos"] is not None:
                    by_p[p]["2d"] += r["px"] * r["J_2D_Unique_oos"]
                    by_p[p]["2d_w"] += r["px"]
                if r["J_softcap_pi15_oos"] is not None:
                    by_p[p]["soft"] += r["px"] * r["J_softcap_pi15_oos"]
                    by_p[p]["soft_w"] += r["px"]
                if r["rosen_exists"]:
                    by_p[p]["ros"] += r["px"] * r["J_rosen_shadow_oos"]
                    by_p[p]["ros_w"] += r["px"]
            full_ros = [p for p, d in by_p.items() if abs(d["ros_w"] - 1.0) < 1e-6]
            full_2d = [p for p, d in by_p.items() if abs(d["2d_w"] - 1.0) < 1e-6]
            full_soft = [p for p, d in by_p.items() if abs(d["soft_w"] - 1.0) < 1e-6]
            p2b_summ[f"{reg}_lam{lm}"] = {
                "n_branches": len(sub),
                "pct_rosen_R_M_nonempty": round(100.0 * sum(1 for r in sub if r["rosen_exists"]) / len(sub), 2),
                "pct_rosen_u0_nonempty": round(100.0 * sum(1 for r in sub if r["rosen_R_M_count_u0"] > 0) / len(sub), 2),
                "pct_rosen_u1_nonempty": round(100.0 * sum(1 for r in sub if r["rosen_R_M_count_u1"] > 0) / len(sub), 2),
                "mean_rosen_eq_count_under_mu": round(statistics.mean(r["rosen_eq_count_under_mu_in"] for r in sub if r["rosen_exists"]), 3) if any(r["rosen_exists"] for r in sub) else None,
                "n_projects_full_rosen": len(full_ros),
                "mean_J_rosen_on_avail": round(statistics.mean(by_p[p]["ros"] for p in full_ros), 4) if full_ros else None,
                "mean_J_NMC_on_rosen_avail": round(statistics.mean(by_p[p]["nmc"] for p in full_ros), 4) if full_ros else None,
                "mean_J_softcap_pi15_all12": round(statistics.mean(by_p[p]["soft"] for p in full_soft), 4) if full_soft else None,
                "mean_J_2D_Unique_all12": round(statistics.mean(by_p[p]["2d"] for p in full_2d), 4) if full_2d else None,
                "mean_J_NamedModeCap_all12": round(statistics.mean(d["nmc"] for d in by_p.values()), 4),
                "mean_softcap_eq_oos_count": round(statistics.mean(r["softcap_pi15_eq_oos"] for r in sub), 3),
            }

    # 3. Run P4 Leak-Free Ex-Ante 1H-Bootstrap Ambiguity Set Counterfactual on all 30 core projects
    with ProcessPoolExecutor(max_workers=get_workers()) as pool:
        p4_ex_rows = [r for o in pool.map(_p4_exante_worker, [(c, cfg, br_dec, br_tr) for c in ctxs]) for r in o]

    p4_oracle_rows = [
        r for r in read_csv(V14_DIR / "tables/prop_P4_branch_detail.csv")
        if r["mechanism"] == "NamedQuota_PersTax_NonNegTau_WBB_IR"
    ]
    p4_cf_summ = {}
    for reg in ("tight", "calibrated"):
        for lm in ("0", "1/4"):
            sub_ex = [r for r in p4_ex_rows if r["regime"] == reg and r["lambda"] == lm]
            sub_or = [r for r in p4_oracle_rows if r["regime"] == reg and r["lambda"] == lm]
            p4_cf_summ[f"{reg}_lam{lm}"] = {
                "n_branches": len(sub_ex),
                "pct_scode_oos_joint_ok": round(100.0 * sum(1 for r in sub_ex if r["scode_oos_joint_ok"]) / len(sub_ex), 2),
                "pct_exante_1h_boot_feasible": round(100.0 * sum(1 for r in sub_ex if r["exante_1h_boot_feasible"]) / len(sub_ex), 2),
                "pct_exante_srob_oos_joint_ok": round(100.0 * sum(1 for r in sub_ex if r["exante_srob_oos_joint_ok"]) / len(sub_ex), 2),
                "pct_oracle_P6_2H_srob_oos_joint_ok": round(
                    100.0 * sum(1 for r in sub_or if r["srob_oos_joint_ok"] == "True" or (r["p4_p6_exact"] != "True" and r["oos_joint_ok"] == "True")) / len(sub_or),
                    2,
                ),
                "oracle_P6_rescued_branches": sum(1 for r in sub_or if r["srob_oos_joint_ok"] == "True" and r["oos_joint_ok"] != "True"),
                "leakfree_exante_rescued_branches": sum(1 for r in sub_ex if r["exante_srob_oos_joint_ok"] and not r["scode_oos_joint_ok"]),
                "leakfree_exante_newly_broken_branches": sum(1 for r in sub_ex if (not r["exante_srob_oos_joint_ok"]) and r["scode_oos_joint_ok"]),
            }

    # 4. Audit TAWOS Census CSV accounting & counterfactual filter relaxation on 5 v1.3 projects
    census = read_csv(V14_DIR / "tables/tawos_census_by_project.csv")
    accounting_bad = []
    for r in census:
        if int(r["excluded_by_v13_config"]) == 1:
            continue
        s2h = int(r["tier1_scored_2H"])
        rej_sum = (
            int(r["trackA_reject_no_rows_2H"]) + int(r["trackA_reject_lt8_issues_2H"])
            + int(r["trackA_reject_lt2_comps_2H"]) + int(r["trackA_reject_lt2_devs_2H"])
            + int(r["eligible_nocap"])
        )
        if s2h != rej_sum:
            accounting_bad.append({"project": r["project_key"], "scored_2H": s2h, "sum_outcomes": rej_sum})

    new_widen = [r["project_key"] for r in census if int(r["widen_candidate"]) == 1]
    new_any_elig = [(r["project_key"], int(r["eligible_sprints"])) for r in census if int(r["in_v13_track_a_scope"]) == 0 and int(r["eligible_sprints"]) > 0]

    return {
        "p1_exact_translation_diff": p1_exact_diff,
        "a21_monotonicity_before_vs_after": a21_summ,
        "p2b_rosen_and_softcap_counterfactual": p2b_summ,
        "p4_oracle_vs_leakfree_exante_counterfactual": p4_cf_summ,
        "tawos_census_audit": {
            "total_projects_rows": len(census),
            "2H_accounting_mismatches": accounting_bad,
            "new_projects_ge5_sprints": new_widen,
            "new_projects_ge1_sprint": new_any_elig,
        },
    }


def main() -> int:
    t0 = time.perf_counter()
    print("[Axis 5] Auditing Bayes-VOI invariants, 3-channel telescopic decomposition & S3 NoPureGNE...", flush=True)
    a5 = audit_bayes_voi_and_s3()

    print("[Axis 6] Auditing THEORY_V14 (P1, exact A2.1, P2b Rosen/SoftCap on M^K, P4 leak-free ex-ante, TAWOS)...", flush=True)
    a6 = audit_theory_and_tawos()

    out = {"elapsed_s": round(time.perf_counter() - t0, 2), "axis5": a5, "axis6": a6}
    (TABLES_OUT / "addendum_05_06_summary.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps({
        "elapsed_s": out["elapsed_s"],
        "bv_eta_half_viol": a5["bayes_voi_eta_half_violations"],
        "b6b1_mono_viol": a5["b6b1_blackwell_monotonicity_violations_of_120"],
        "cal_lam14_2D_decomp": a5["voi_3channel_telescopic_summary"].get("calibrated_lam1/4_2D_TauSigma_Unique"),
        "s3_imputations": a5["s3_nopuregne_before_vs_after"],
        "a21_before_after": a6["a21_monotonicity_before_vs_after"],
        "p2b_counterfactual": a6["p2b_rosen_and_softcap_counterfactual"],
        "p4_oracle_vs_exante": a6["p4_oracle_vs_leakfree_exante_counterfactual"],
        "tawos_accounting_bad": len(a6["tawos_census_audit"]["2H_accounting_mismatches"]),
    }, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
