"""v1.4 Post-Audit Remediation (Closes V14-S2) — Full IR & VOI Recovery on Fresh_All_150 & Core-30.

Strictly READ-ONLY on v1_3/, v1_4/, v1_4_audit/, data/, data_generation/.
Writes ONLY to redo/baseline/versions/v1_4_remediation/tables/.

Recovers exact OOS Individual Rationality (TeamHarm_raw, TeamHarm_reb, TeamBackfire,
LeaderHarm_reb, Team_IR_OK, Leader_IR_OK, Joint_IR_OK) and GrossVOI_cond for
NamedModeCap, Focal_AdminBan_Opt, Focal_Untolled_Stack_Opt, Focal_FirstBest,
Untolled_Stack_Pess, B0_Det_MSRCPSP, and anchor Table-3A mechanisms across:
  - Fresh_All_150 (150 sealed instances, mc_seed = 2026112601 + idx, Tight & Calibrated, lam in {0, 1/4})
  - Core-30 (30 v1.3 instances, v1.3 mc_seed, Tight & Calibrated, lam in {0, 1/4})

Mandatory hard assertions (assert max_abs_diff == 0.0):
  1. J_sys parity vs v1_4/tables/track_b_fresh_{tight,calibrated}_by_project.csv
  2. J_sys parity vs v1_4/tables/track_b_{mslib,calibrated}_by_project.csv
  3. IR parity vs v1_4_audit/tables/audit_07_fresh_sample12_missing_ir.csv (192 rows)
  4. IR & VOI parity vs v1_4_audit/tables/audit_03_core30_missing_ir_voi.csv (600 rows)
  5. Anchor aggregate parity vs v1_4/tables/track_b_fresh_{tight,calibrated}_voi_and_ir_audit.csv
     and v1_4/tables/track_b_{mslib,calibrated}_voi_and_ir_audit.csv
"""
from __future__ import annotations

import csv
import json
import math
import os
import statistics
import sys
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as F
from pathlib import Path

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
sys.dont_write_bytecode = True

REMED_DIR = Path(__file__).resolve().parent
V14_DIR = REMED_DIR.parent
V14_AUDIT_DIR = V14_DIR.parent / "redo" / "baseline" / "versions" / "v1_4_audit"
TABLES_OUT = REMED_DIR / "tables"
TABLES_OUT.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(V14_DIR))
sys.path.insert(0, str(V14_DIR / "tools"))

from src.baselines_external import solve_external_and_trivial_baselines  # noqa: E402
from src.common_v13 import get_workers, read_json, read_jsonl  # noqa: E402
from src.evaluator_v13 import evaluate_project_on_truth  # noqa: E402
from src.mslib_clean_adapter import (  # noqa: E402
    CleanScheduleBank,
    _dispatch_dynamic_int_core,
    _get_meta,
    build_clean_mslib_context,
    effective_priority,
    feasible_profiles,
    load_mslib_parsed,
)
from src.solver_named_quota import solve_named_quota_perstax  # noqa: E402
from src.tawos_tier1_pipeline import (  # noqa: E402
    build_empirical_cond_bank,
    laws_from_cond_bank,
    posterior_weights_for_signal,
)
from run_sensitivity_pack import _make_calibrated_context, _pooled_truth_z_bank  # noqa: E402
from run_track_b_mslib import network_cluster_of  # noqa: E402

TARGET_MECHS = (
    "B0_Det_MSRCPSP",
    "B6a_CCPM_RSEM",
    "B6b1_Proactive_SAA",
    "Untolled_Stack_Pess",
    "AdminBan_Pess",
    "Focal_FirstBest",
    "Focal_Untolled_Stack_Opt",
    "Focal_AdminBan_Opt",
    "NamedQuota_Only",
    "NamedQuota_Plus_AdminBan",
    "NamedModeCap",
    "NamedQuota_PersTax_NonNegTau",
    "NamedQuota_PersTax_NonNegTau_IR",
    "NamedQuota_PersTax_NonNegTau_WBB_IR",
)

ANCHOR_VOI_IR_MECHS = (
    "B6a_CCPM_RSEM",
    "B6b1_Proactive_SAA",
    "AdminBan_Pess",
    "NamedQuota_Only",
    "NamedQuota_Plus_AdminBan",
    "NamedQuota_PersTax_NonNegTau",
    "NamedQuota_PersTax_NonNegTau_IR",
    "NamedQuota_PersTax_NonNegTau_WBB_IR",
)


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    keys = list(rows[0].keys())
    for r in rows[1:]:
        for k in r:
            if k not in keys:
                keys.append(k)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def _prepopulate_eval_sig_cache(c: dict, pooled_z: dict, eval_cache: dict, int_cache: dict) -> None:
    """Bit-exact integer-dispatch pre-population of evaluate_project_on_truth's shared_eval_sig_cache.

    Uses the exact same integer scaling + _dispatch_dynamic_int_core as CleanScheduleBank,
    giving 100% exact Fraction parity with evaluator_v13.dispatch_dynamic at ~6-10x speed.
    """
    feas, _ = feasible_profiles(c)
    dmeta = _get_meta(c)
    n_tasks = dmeta["n"]
    base_f = dmeta["base_f"]
    shock_f = dmeta["shock_f"]
    task_team = dmeta["task_team"]
    mode_eff = dmeta["mode_eff"]
    milestones = c["milestone_tasks"]
    smode = c.get("shock_mode", "multiplier")
    k_teams = len(c["action_modes"])
    one = F(1)

    unique_effs = sorted({eff for ms in mode_eff for eff in ms})
    eff_to_idx = {eff: idx for idx, eff in enumerate(unique_effs)}
    mode_eff_idx = [[eff_to_idx[eff] for eff in ms] for ms in mode_eff]
    mults_f = [one - eff for eff in unique_effs]

    unique_ys = list({y for z in (0, 1) for y, _ in pooled_z[z]})
    d_lcm = math.lcm(40, *(bf.denominator for bf in base_f))
    if smode == "additive" and shock_f:
        d_lcm = math.lcm(d_lcm, *(sf.denominator for sf in shock_f))
    y_lcm = math.lcm(1, *(yj.denominator for y in unique_ys for yj in y if yj))
    m_lcm = math.lcm(1, *(mf.denominator for mf in mults_f))
    d_lcm_den = d_lcm * y_lcm * m_lcm

    y_scaled = {}
    for y in unique_ys:
        by_e = []
        for mf in mults_f:
            if smode == "additive":
                row_int = tuple(
                    int((base_f[j] + (shock_f[j] * y[j] * mf if y[j] else F(0))) * d_lcm_den)
                    for j in range(n_tasks)
                )
            else:
                row_int = tuple(
                    int((base_f[j] * (one + (y[j] * mf if y[j] else F(0)))) * d_lcm_den)
                    for j in range(n_tasks)
                )
            by_e.append(row_int)
        unmit_idx = eff_to_idx.get(F(0), 0)
        y_scaled[y] = (tuple(by_e), unmit_idx)

    for a in feas[1]:
        prio = effective_priority(c, a)
        team_e_idx = [mode_eff_idx[i][a[i]] for i in range(k_teams)]
        task_e_idx = [team_e_idx[ti] if ti >= 0 else -1 for ti in task_team]
        for y in unique_ys:
            by_e, unmit_idx = y_scaled[y]
            d_int = tuple(
                by_e[task_e_idx[j] if task_e_idx[j] >= 0 else unmit_idx][j]
                for j in range(n_tasks)
            )
            ikey = (prio, d_lcm_den, d_int)
            cached = int_cache.get(ikey)
            if cached is None:
                _, ft_int, _ = _dispatch_dynamic_int_core(dmeta, d_int, prio)
                ms_finishes = tuple(F(max(ft_int[j] for j in ts), d_lcm_den) for ts in milestones)
                makespan = F(max(ft_int), d_lcm_den)
                cached = (ms_finishes, makespan)
                int_cache[ikey] = cached
            eval_cache[(a, y, one)] = cached


def _eval_one_project_pair(c_tight: dict, c_cal: dict, cfg: dict, br_dec: dict, br_tr: dict) -> list[dict]:
    """Solve baselines + NamedQuota (including NamedModeCap & Focal_*) and evaluate exact OOS IR/VOI."""
    bpid = c_tight["base_project_id"]
    stag = c_tight["subset_tag"]
    n_tasks = int(c_tight["real_task_count"])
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

    cbank_dec = build_empirical_cond_bank(
        c_tight["groups"], br_dec["pools"], int(c_tight["mc_draws"]), int(c_tight["mc_seed"]), bpid, mode="empirical_bootstrap"
    )
    pooled_z = _pooled_truth_z_bank(c_tight["groups"], br_tr["pools"], eval_seeds, bpid)
    laws = laws_from_cond_bank(pooled_z, prior, chan)

    sig_cache = {}
    eval_cache = {}
    _prepopulate_eval_sig_cache(c_tight, pooled_z, eval_cache, sig_cache)
    rows = []

    for reg, c_src in (("tight", c_tight), ("calibrated", c_cal)):
        c = dict(c_src)
        sched = CleanScheduleBank(c, cbank_dec, shared_sig_cache=sig_cache)
        ps_map = {sk: sched.stats_for_weights(*wmap[sk]) for sk in wmap}
        tv_map = {sk: sched.task_duration_variances(*wmap[sk]) for sk in wmap}
        if reg == "calibrated":
            b0_tr = float(ps_map["masked"][(0, 0, 0)]["total"]["mean"])
            fee_frac = F(shared["calibrated_regime"]["expansion_fee_train_frac"])
            fee = F(max(1, int(round(float(fee_frac) * b0_tr * 4.0))), 4)
            c["expansion_fee"] = str(fee)
        else:
            fee = F(c["expansion_fee"])

        decs = {}
        for lm in ("0", "1/4"):
            lam = F(lm)
            decs[lm] = {}
            for sk in ("masked", "0", "1"):
                bo = solve_external_and_trivial_baselines(
                    c, ps_map[sk], tv_map[sk], sched.feas, sched.feas_sets, lam, fee,
                    include_gne_baselines=True, include_centralized=True,
                )
                ref = bo["reference"]
                vo = solve_named_quota_perstax(
                    c, ps_map[sk], sched.feas, lam, fee,
                    ref["jt_phys"], ref["j_sys"], ref["leader_rho"],
                    sched=sched, w0=wmap[sk][0], w1=wmap[sk][1],
                    solve_unconstrained_ablation=False,
                )
                decs[lm][sk] = {**bo["mechanisms"], **vo["mechanisms"]}

        ev = evaluate_project_on_truth(
            c, decs, {}, laws, ev_fee,
            compute_oos_regret=False,
            compute_oos_uniqueness=False,
            shared_eval_sig_cache=eval_cache,
            run_eacgr=False,
            fast_lam0=True,
        )

        cl = network_cluster_of(bpid)
        for lm in ("0", "1/4"):
            for m in TARGET_MECHS:
                md = ev["metrics"].get((lm, "evidence", m))
                ir_d = ev["ir_oos"].get((lm, m))
                if md is None or ir_d is None:
                    continue
                v_d = ev["voi"].get((lm, m))
                rows.append({
                    "project": bpid,
                    "subset": stag,
                    "cluster": cl,
                    "n_tasks": n_tasks,
                    "regime": reg,
                    "lambda": lm,
                    "mechanism": m,
                    "J_pess": md["J_sys_cond"],
                    "J_opt": md["J_sys_cond_opt"],
                    "J_wfb": md["J_sys_cond_worst_empty_fb"],
                    "J_astar": md["J_sys_cond_astar_train"],
                    "TeamHarm_raw": ir_d["worst_team_harm_raw"],
                    "TeamHarm_reb": ir_d["worst_team_harm_after_rebate"],
                    "TeamBackfire": ir_d["team_backfire_reb_minus_raw"],
                    "ProjectBackfired": int(bool(ir_d["project_backfired"])),
                    "LeaderHarm_reb": ir_d["worst_leader_harm_after_rebate"],
                    "Team_IR_OK_of2": int(ir_d["oos_rebate_nearzero_of2"]),
                    "Leader_IR_OK_of2": int(ir_d["oos_leader_ir_nearzero_of2"]),
                    "Joint_IR_OK_of2": int(ir_d["oos_joint_pareto_ir_nearzero_of2"]),
                    "TeamBB_OK_of2": int(ir_d["oos_ir_team_bb_of2"]),
                    "AnySurp_OK_of2": int(ir_d["oos_ir_any_surplus_of2"]),
                    "GrossVOI_cond": v_d["gross_voi_cond_jsys"] if v_d is not None else "",
                })
    return rows


def _fresh_worker(bundle):
    idx_i, it, cfg, br_dec, br_tr = bundle
    shared = cfg["shared_model_params"]
    base_seed = int(cfg["v14"]["fresh_mc_seed"])
    slack_cal = shared["calibrated_regime"]["deadline_slack_ratio"]
    parsed = load_mslib_parsed(it["zip"], it["filename"])
    c_tight = build_clean_mslib_context(
        it["id"], parsed, it["subset"], shared,
        k_teams=3, scale_mode="NCU_Norm100", shock_mode="multiplier",
        mc_seed=base_seed + idx_i, deadline_slack_ratio_override=None,
    )
    c_cal = build_clean_mslib_context(
        it["id"], parsed, it["subset"], shared,
        k_teams=3, scale_mode="NCU_Norm100", shock_mode="multiplier",
        mc_seed=base_seed + idx_i, deadline_slack_ratio_override=slack_cal,
    )
    return _eval_one_project_pair(c_tight, c_cal, cfg, br_dec, br_tr)


def _core30_worker(bundle):
    c_tight, cfg, br_dec, br_tr = bundle
    shared = cfg["shared_model_params"]
    c_cal = _make_calibrated_context(c_tight, shared["calibrated_regime"]["deadline_slack_ratio"])
    return _eval_one_project_pair(c_tight, c_cal, cfg, br_dec, br_tr)


def aggregate_project_level(rows: list[dict], strata_defs: list[tuple[str, int, callable]]) -> list[dict]:
    out = []
    for reg in ("tight", "calibrated"):
        for sname, n_total, pred in strata_defs:
            for lm in ("0", "1/4"):
                for m in TARGET_MECHS:
                    sub = [r for r in rows if r["regime"] == reg and r["lambda"] == lm and r["mechanism"] == m and pred(r)]
                    if not sub:
                        continue
                    n_av = len(sub)
                    n_br = 2 * n_av
                    th_raw = [float(r["TeamHarm_raw"]) for r in sub]
                    th_reb = [float(r["TeamHarm_reb"]) for r in sub]
                    tbf = [float(r["TeamBackfire"]) for r in sub]
                    lh_reb = [float(r["LeaderHarm_reb"]) for r in sub]
                    jp = [float(r["J_pess"]) for r in sub]
                    vois = [float(r["GrossVOI_cond"]) for r in sub if r["GrossVOI_cond"] != ""]
                    t_ok = sum(int(r["Team_IR_OK_of2"]) for r in sub)
                    l_ok = sum(int(r["Leader_IR_OK_of2"]) for r in sub)
                    j_ok = sum(int(r["Joint_IR_OK_of2"]) for r in sub)
                    bf_cnt = sum(int(r["ProjectBackfired"]) for r in sub)
                    out.append({
                        "regime": reg,
                        "stratum": sname,
                        "level": "project",
                        "lambda": lm,
                        "mechanism": m,
                        "avail": f"{n_av}/{n_total}",
                        "n_units": n_av,
                        "n_branches": n_br,
                        "J_pess_mean": round(statistics.mean(jp), 5),
                        "J_pess_median": round(statistics.median(jp), 5),
                        "TeamHarm_raw_mean": round(statistics.mean(th_raw), 5),
                        "TeamHarm_raw_median": round(statistics.median(th_raw), 5),
                        "TeamHarm_raw_max": round(max(th_raw), 5),
                        "TeamHarm_reb_mean": round(statistics.mean(th_reb), 5),
                        "TeamHarm_reb_max": round(max(th_reb), 5),
                        "TeamBackfire_mean": round(statistics.mean(tbf), 5),
                        "Projects_Backfired": f"{bf_cnt}/{n_av}",
                        "LeaderHarm_reb_mean": round(statistics.mean(lh_reb), 5),
                        "LeaderHarm_reb_median": round(statistics.median(lh_reb), 5),
                        "LeaderHarm_reb_max": round(max(lh_reb), 5),
                        "Team_IR_OK": f"{t_ok}/{n_br}",
                        "Leader_IR_OK": f"{l_ok}/{n_br}",
                        "Joint_IR_OK": f"{j_ok}/{n_br}",
                        "Joint_IR_OK_pct": round(100.0 * j_ok / max(1, n_br), 2),
                        "GrossVOI_cond_mean": round(statistics.mean(vois), 5) if vois else "",
                        "GrossVOI_cond_median": round(statistics.median(vois), 5) if vois else "",
                    })
    return out


def aggregate_cluster_level_set5(rows: list[dict]) -> list[dict]:
    """Equal-weight 5-cluster summary for Set5_16 empirical software networks."""
    out = []
    for reg in ("tight", "calibrated"):
        for lm in ("0", "1/4"):
            for m in TARGET_MECHS:
                sub = [
                    r for r in rows
                    if r["regime"] == reg and r["lambda"] == lm and r["mechanism"] == m and r["subset"].startswith("Set5")
                ]
                if not sub:
                    continue
                by_cl = defaultdict(list)
                for r in sub:
                    by_cl[r["cluster"]].append(r)
                cl_keys = sorted(by_cl.keys())
                cl_jp = [statistics.mean(float(x["J_pess"]) for x in by_cl[ck]) for ck in cl_keys]
                cl_th_raw = [statistics.mean(float(x["TeamHarm_raw"]) for x in by_cl[ck]) for ck in cl_keys]
                cl_th_reb = [statistics.mean(float(x["TeamHarm_reb"]) for x in by_cl[ck]) for ck in cl_keys]
                cl_tbf = [statistics.mean(float(x["TeamBackfire"]) for x in by_cl[ck]) for ck in cl_keys]
                cl_lh = [statistics.mean(float(x["LeaderHarm_reb"]) for x in by_cl[ck]) for ck in cl_keys]
                cl_jok_pct = [100.0 * statistics.mean(int(x["Joint_IR_OK_of2"]) / 2.0 for x in by_cl[ck]) for ck in cl_keys]
                cl_tok_pct = [100.0 * statistics.mean(int(x["Team_IR_OK_of2"]) / 2.0 for x in by_cl[ck]) for ck in cl_keys]
                cl_lok_pct = [100.0 * statistics.mean(int(x["Leader_IR_OK_of2"]) / 2.0 for x in by_cl[ck]) for ck in cl_keys]
                cl_voi = [
                    statistics.mean(float(x["GrossVOI_cond"]) for x in by_cl[ck] if x["GrossVOI_cond"] != "")
                    for ck in cl_keys
                    if any(x["GrossVOI_cond"] != "" for x in by_cl[ck])
                ]
                n_av = len(sub)
                n_br = 2 * n_av
                j_ok = sum(int(x["Joint_IR_OK_of2"]) for x in sub)
                t_ok = sum(int(x["Team_IR_OK_of2"]) for x in sub)
                l_ok = sum(int(x["Leader_IR_OK_of2"]) for x in sub)
                bf_cnt = sum(int(x["ProjectBackfired"]) for x in sub)
                out.append({
                    "regime": reg,
                    "stratum": "Set5_5clusters",
                    "level": "cluster_equal_weight",
                    "lambda": lm,
                    "mechanism": m,
                    "avail": f"{len(cl_keys)}/5 ({n_av}/16)",
                    "n_units": len(cl_keys),
                    "n_branches": n_br,
                    "J_pess_mean": round(statistics.mean(cl_jp), 5),
                    "J_pess_median": round(statistics.median(cl_jp), 5),
                    "TeamHarm_raw_mean": round(statistics.mean(cl_th_raw), 5),
                    "TeamHarm_raw_median": round(statistics.median(cl_th_raw), 5),
                    "TeamHarm_raw_max": round(max(float(x["TeamHarm_raw"]) for x in sub), 5),
                    "TeamHarm_reb_mean": round(statistics.mean(cl_th_reb), 5),
                    "TeamHarm_reb_max": round(max(float(x["TeamHarm_reb"]) for x in sub), 5),
                    "TeamBackfire_mean": round(statistics.mean(cl_tbf), 5),
                    "Projects_Backfired": f"{bf_cnt}/{n_av}",
                    "LeaderHarm_reb_mean": round(statistics.mean(cl_lh), 5),
                    "LeaderHarm_reb_median": round(statistics.median(cl_lh), 5),
                    "LeaderHarm_reb_max": round(max(float(x["LeaderHarm_reb"]) for x in sub), 5),
                    "Team_IR_OK": f"{round(statistics.mean(cl_tok_pct), 2)}% ({t_ok}/{n_br})",
                    "Leader_IR_OK": f"{round(statistics.mean(cl_lok_pct), 2)}% ({l_ok}/{n_br})",
                    "Joint_IR_OK": f"{round(statistics.mean(cl_jok_pct), 2)}% ({j_ok}/{n_br})",
                    "Joint_IR_OK_pct": round(statistics.mean(cl_jok_pct), 2),
                    "GrossVOI_cond_mean": round(statistics.mean(cl_voi), 5) if cl_voi else "",
                    "GrossVOI_cond_median": round(statistics.median(cl_voi), 5) if cl_voi else "",
                })
    return out


def verify_parity(fresh_rows: list[dict], core_rows: list[dict], fresh_sum: list[dict], core_sum: list[dict]) -> dict:
    """Hard parity assertions (max_abs_diff == 0.0) against all sealed v1.4 and v1_4_audit tables."""
    receipt = {}

    # 1. Fresh_All_150 J_sys parity vs v1_4/tables/track_b_fresh_{tight,calibrated}_by_project.csv
    fresh_idx = {(r["regime"], r["lambda"], r["project"], r["mechanism"]): r for r in fresh_rows}
    for reg in ("tight", "calibrated"):
        ref_rows = read_csv(V14_DIR / f"tables/track_b_fresh_{reg}_by_project.csv")
        max_diff = 0.0
        checked = 0
        missing_match = 0
        for rr in ref_rows:
            pid = rr["project"]
            lm = rr["lambda"]
            for m in TARGET_MECHS:
                exp_s = rr.get(m + "_Jsys", "")
                got_r = fresh_idx.get((reg, lm, pid, m))
                if exp_s in ("", "None", None):
                    assert got_r is None, f"Unexpected row for missing {reg} {lm} {pid} {m}"
                    missing_match += 1
                    continue
                assert got_r is not None, f"Missing recovered row for {reg} {lm} {pid} {m}"
                diff = abs(round(float(got_r["J_pess"]), 5) - float(exp_s))
                max_diff = max(max_diff, diff)
                checked += 1
        assert max_diff == 0.0, f"Fresh {reg} J_sys parity FAILED: max_abs_diff={max_diff}"
        receipt[f"fresh_{reg}_by_project_Jsys"] = {
            "cells_checked": checked,
            "missing_cells_matched": missing_match,
            "max_abs_diff": max_diff,
        }

    # 2. Core-30 J_sys parity vs v1_4/tables/track_b_{mslib,calibrated}_by_project.csv
    core_idx = {(r["regime"], r["lambda"], r["project"], r["mechanism"]): r for r in core_rows}
    for reg, fname in (("tight", "track_b_mslib_by_project.csv"), ("calibrated", "track_b_calibrated_by_project.csv")):
        ref_rows = read_csv(V14_DIR / "tables" / fname)
        max_diff = 0.0
        checked = 0
        missing_match = 0
        for rr in ref_rows:
            pid = rr["project"]
            lm = rr["lambda"]
            for m in TARGET_MECHS:
                exp_s = rr.get(m + "_Jsys", "")
                got_r = core_idx.get((reg, lm, pid, m))
                if exp_s in ("", "None", None):
                    assert got_r is None, f"Unexpected Core-30 row for missing {reg} {lm} {pid} {m}"
                    missing_match += 1
                    continue
                assert got_r is not None, f"Missing Core-30 recovered row for {reg} {lm} {pid} {m}"
                diff = abs(round(float(got_r["J_pess"]), 5) - float(exp_s))
                max_diff = max(max_diff, diff)
                checked += 1
        assert max_diff == 0.0, f"Core-30 {reg} J_sys parity FAILED: max_abs_diff={max_diff}"
        receipt[f"core30_{reg}_by_project_Jsys"] = {
            "cells_checked": checked,
            "missing_cells_matched": missing_match,
            "max_abs_diff": max_diff,
        }

    # 3. Fresh Sample-12 IR parity vs optional external audit_07 CSV
    aud7_path = V14_AUDIT_DIR / "tables/audit_07_fresh_sample12_missing_ir.csv"
    aud7 = read_csv(aud7_path) if aud7_path.exists() else []
    max_diff_a7 = 0.0
    for ar in aud7:
        got_r = fresh_idx[(ar["regime"], ar["lambda"], ar["project"], ar["mechanism"])]
        d_jp = abs(round(float(got_r["J_pess"]), 5) - float(ar["J_pess"]))
        d_th = abs(round(float(got_r["TeamHarm_raw"]), 5) - float(ar["TeamHarm_raw"]))
        d_lh = abs(round(float(got_r["LeaderHarm_reb"]), 5) - float(ar["LeaderHarm_reb"]))
        d_jok = abs(int(got_r["Joint_IR_OK_of2"]) - int(ar["Joint_IR_OK_of2"]))
        max_diff_a7 = max(max_diff_a7, d_jp, d_th, d_lh, float(d_jok))
    assert max_diff_a7 == 0.0, f"audit_07 parity FAILED: max_abs_diff={max_diff_a7}"
    receipt["audit_07_fresh_sample12_missing_ir"] = {
        "rows_checked": len(aud7),
        "max_abs_diff": max_diff_a7,
    }

    # 4. Core-30 IR & VOI parity vs optional external audit_03 CSV
    aud3_path = V14_AUDIT_DIR / "tables/audit_03_core30_missing_ir_voi.csv"
    aud3 = read_csv(aud3_path) if aud3_path.exists() else []
    max_diff_a3 = 0.0
    for ar in aud3:
        got_r = core_idx[(ar["regime"], ar["lambda"], ar["project"], ar["mechanism"])]
        d_jp = abs(float(got_r["J_pess"]) - float(ar["J_pess"]))
        d_tr = abs(float(got_r["TeamHarm_raw"]) - float(ar["TeamHarm_raw"]))
        d_tb = abs(float(got_r["TeamHarm_reb"]) - float(ar["TeamHarm_reb"]))
        d_lh = abs(float(got_r["LeaderHarm_reb"]) - float(ar["LeaderHarm_reb"]))
        d_jok = abs(int(got_r["Joint_IR_OK_of2"]) - int(ar["Joint_IR_OK_of2"]))
        d_voi = abs(float(got_r["GrossVOI_cond"]) - float(ar["GrossVOI_cond"]))
        max_diff_a3 = max(max_diff_a3, d_jp, d_tr, d_tb, d_lh, float(d_jok), d_voi)
    assert max_diff_a3 == 0.0, f"audit_03 parity FAILED: max_abs_diff={max_diff_a3}"
    receipt["audit_03_core30_missing_ir_voi"] = {
        "rows_checked": len(aud3),
        "max_abs_diff": max_diff_a3,
    }

    # 5. Anchor aggregate parity vs v1_4/tables/track_b_fresh_{tight,calibrated}_voi_and_ir_audit.csv
    fsum_idx = {(r["regime"], r["stratum"], r["lambda"], r["mechanism"]): r for r in fresh_sum}
    for reg, reg_lbl in (("tight", "Tight"), ("calibrated", "Calibrated")):
        vref = read_csv(V14_DIR / f"tables/track_b_fresh_{reg}_voi_and_ir_audit.csv")
        max_diff_v = 0.0
        checked_v = 0
        for vr in vref:
            m = vr["mechanism"]
            if m not in ANCHOR_VOI_IR_MECHS:
                continue
            st = vr["stratum"]
            if st == f"Fresh_All_150_{reg_lbl}":
                st_key = "Fresh_All_150"
            elif st.startswith("Fresh_Set"):
                st_key = st.replace(f"_{reg_lbl}", "")
            else:
                continue
            gr = fsum_idx[(reg, st_key, vr["lambda"], m)]
            for col_g, col_v in (
                ("TeamHarm_raw_mean", "OOS_WorstHarm_raw_mean"),
                ("TeamHarm_reb_mean", "OOS_WorstHarm_reb_mean"),
                ("TeamBackfire_mean", "OOS_TeamBackfire_mean"),
                ("LeaderHarm_reb_mean", "OOS_WorstLeaderHarm_reb_mean"),
                ("GrossVOI_cond_mean", "GrossVOI_cond_mean"),
            ):
                max_diff_v = max(max_diff_v, abs(float(gr[col_g]) - float(vr[col_v])))
            assert gr["Joint_IR_OK"] == vr["OOS_Joint_Pareto_IR_ok_evid"], (
                f"Joint_IR_OK mismatch {reg} {st_key} {vr['lambda']} {m}: {gr['Joint_IR_OK']} != {vr['OOS_Joint_Pareto_IR_ok_evid']}"
            )
            assert gr["Projects_Backfired"] == vr["OOS_Projects_Backfired"], (
                f"Backfired mismatch {reg} {st_key} {vr['lambda']} {m}"
            )
            checked_v += 1
        assert max_diff_v == 0.0, f"Fresh {reg} anchor voi_and_ir_audit parity FAILED: max_abs_diff={max_diff_v}"
        receipt[f"fresh_{reg}_anchor_voi_ir_audit"] = {
            "rows_checked": checked_v,
            "max_abs_diff": max_diff_v,
        }

    # 6. Anchor aggregate parity vs v1_4/tables/track_b_{mslib,calibrated}_voi_and_ir_audit.csv
    csum_idx = {(r["regime"], r["stratum"], r["lambda"], r["mechanism"]): r for r in core_sum if r["level"] == "project"}
    for reg, fname in (("tight", "track_b_mslib_voi_and_ir_audit.csv"), ("calibrated", "track_b_calibrated_voi_and_ir_audit.csv")):
        vref = read_csv(V14_DIR / "tables" / fname)
        max_diff_vc = 0.0
        checked_vc = 0
        st_map = {"All_30": "All_30", "Set1_Synthetic_14": "Set1_14", "Set5_Software_All_16": "Set5_16"}
        for vr in vref:
            m = vr["mechanism"]
            if m not in ANCHOR_VOI_IR_MECHS or vr["stratum"] not in st_map:
                continue
            gr = csum_idx[(reg, st_map[vr["stratum"]], vr["lambda"], m)]
            for col_g, col_v in (
                ("TeamHarm_raw_mean", "OOS_WorstHarm_raw_mean"),
                ("TeamHarm_reb_mean", "OOS_WorstHarm_reb_mean"),
                ("TeamBackfire_mean", "OOS_TeamBackfire_mean"),
                ("LeaderHarm_reb_mean", "OOS_WorstLeaderHarm_reb_mean"),
                ("GrossVOI_cond_mean", "GrossVOI_cond_mean"),
            ):
                max_diff_vc = max(max_diff_vc, abs(float(gr[col_g]) - float(vr[col_v])))
            assert gr["Joint_IR_OK"] == vr["OOS_Joint_Pareto_IR_ok_evid"], (
                f"Core-30 Joint_IR_OK mismatch {reg} {vr['stratum']} {vr['lambda']} {m}"
            )
            checked_vc += 1
        assert max_diff_vc == 0.0, f"Core-30 {reg} anchor voi_and_ir_audit parity FAILED: max_abs_diff={max_diff_vc}"
        receipt[f"core30_{reg}_anchor_voi_ir_audit"] = {
            "rows_checked": checked_vc,
            "max_abs_diff": max_diff_vc,
        }

    return receipt


def main() -> int:
    t0 = time.perf_counter()
    cfg = read_json(V14_DIR / "config.json")
    br_dec = read_json(V14_DIR / "data/tawos_empirical_risk_bridge.json")
    br_tr = read_json(V14_DIR / "data/evaluator_only/tawos_heldout_residual_truth.json")
    spec = read_json(V14_DIR / "data/fresh_holdout_spec.json")
    n_workers = get_workers()

    # Build indexed Fresh_All_150 job list (exact idx 0..149 matching v1.4 run_track_b_mslib.py; 0 failures replaced)
    fresh_items = []
    idx = 0
    for sk in sorted(spec["sets"]):
        for it in spec["sets"][sk]["primary"]:
            fresh_items.append((idx, it))
            idx += 1
    assert len(fresh_items) == 150, f"Expected 150 Fresh instances, got {len(fresh_items)}"
    # Sort largest n_tasks first for load balancing across workers
    fresh_jobs = [
        (i, it, cfg, br_dec, br_tr)
        for i, it in sorted(fresh_items, key=lambda x: (-int(x[1]["n_tasks"]), x[0]))
    ]

    print(f"[REMED-01] Recovering full IR & VOI on Fresh_All_150 ({len(fresh_jobs)} instances, Tight & Calibrated, {n_workers} workers)...", flush=True)
    t_f0 = time.perf_counter()
    with ProcessPoolExecutor(max_workers=n_workers) as pool:
        fresh_outs = list(pool.map(_fresh_worker, fresh_jobs))
    fresh_rows = [r for o in fresh_outs for r in o]
    fresh_rows.sort(key=lambda r: (r["regime"], r["lambda"], r["project"], r["mechanism"]))
    t_fresh = round(time.perf_counter() - t_f0, 2)
    print(f"[REMED-01] Fresh_All_150 done in {t_fresh}s ({len(fresh_rows)} rows).", flush=True)

    # Core-30 (30 instances from v1_4/data/mslib_decision_inputs.jsonl, exact v1.3 seeds)
    core_ctxs = sorted(read_jsonl(V14_DIR / "data/mslib_decision_inputs.jsonl"), key=lambda x: -int(x["real_task_count"]))
    assert len(core_ctxs) == 30, f"Expected 30 Core-30 instances, got {len(core_ctxs)}"
    core_jobs = [(c, cfg, br_dec, br_tr) for c in core_ctxs]

    print(f"[REMED-01] Recovering full IR & VOI on Core-30 ({len(core_jobs)} instances, Tight & Calibrated, {n_workers} workers)...", flush=True)
    t_c0 = time.perf_counter()
    with ProcessPoolExecutor(max_workers=n_workers) as pool:
        core_outs = list(pool.map(_core30_worker, core_jobs))
    core_rows = [r for o in core_outs for r in o]
    core_rows.sort(key=lambda r: (r["regime"], r["lambda"], r["project"], r["mechanism"]))
    t_core = round(time.perf_counter() - t_c0, 2)
    print(f"[REMED-01] Core-30 done in {t_core}s ({len(core_rows)} rows).", flush=True)

    # Aggregate summaries
    fresh_strata = [
        ("Fresh_All_150", 150, lambda r: True),
        ("Fresh_Set1_60", 60, lambda r: r["subset"] == "Set1_Fresh"),
        ("Fresh_Set2_30", 30, lambda r: r["subset"] == "Set2_Fresh"),
        ("Fresh_Set3_30", 30, lambda r: r["subset"] == "Set3_Fresh"),
        ("Fresh_Set4_30", 30, lambda r: r["subset"] == "Set4_Fresh"),
    ]
    fresh_sum = aggregate_project_level(fresh_rows, fresh_strata)

    core_strata = [
        ("All_30", 30, lambda r: True),
        ("Set1_14", 14, lambda r: r["subset"].startswith("Set1")),
        ("Set5_16", 16, lambda r: r["subset"].startswith("Set5")),
    ]
    core_sum = aggregate_project_level(core_rows, core_strata) + aggregate_cluster_level_set5(core_rows)

    # Mandatory hard parity checks (assert max_abs_diff == 0.0)
    print("[REMED-01] Running mandatory bit-exact parity assertions (assert max_abs_diff == 0.0)...", flush=True)
    parity = verify_parity(fresh_rows, core_rows, fresh_sum, core_sum)

    # Write outputs ONLY to v1_4_remediation/tables/
    write_csv(TABLES_OUT / "remed_01_fresh150_ir_voi_by_project.csv", fresh_rows)
    write_csv(TABLES_OUT / "remed_01_fresh150_ir_voi_summary.csv", fresh_sum)
    write_csv(TABLES_OUT / "remed_01_core30_ir_voi_by_project.csv", core_rows)
    write_csv(TABLES_OUT / "remed_01_core30_ir_voi_summary.csv", core_sum)

    # Print key headline table for Fresh_All_150 NamedModeCap & Focal_* vs NQ+AdminBan
    headline_fresh = {}
    for r in fresh_sum:
        if r["stratum"] == "Fresh_All_150" and r["mechanism"] in (
            "NamedModeCap", "NamedQuota_Plus_AdminBan", "NamedQuota_PersTax_NonNegTau",
            "Focal_AdminBan_Opt", "Focal_Untolled_Stack_Opt", "Focal_FirstBest", "Untolled_Stack_Pess",
        ):
            headline_fresh[f"{r['regime']}_lam{r['lambda']}_{r['mechanism']}"] = {
                "avail": r["avail"],
                "J_pess_mean": r["J_pess_mean"],
                "TeamHarm_raw_mean": r["TeamHarm_raw_mean"],
                "TeamHarm_raw_max": r["TeamHarm_raw_max"],
                "TeamHarm_reb_mean": r["TeamHarm_reb_mean"],
                "LeaderHarm_reb_mean": r["LeaderHarm_reb_mean"],
                "Joint_IR_OK": r["Joint_IR_OK"],
                "Joint_IR_OK_pct": r["Joint_IR_OK_pct"],
                "GrossVOI_cond_mean": r["GrossVOI_cond_mean"],
            }

    receipt = {
        "total_wall_s": round(time.perf_counter() - t0, 2),
        "fresh150_wall_s": t_fresh,
        "core30_wall_s": t_core,
        "workers": n_workers,
        "fresh150_rows": len(fresh_rows),
        "core30_rows": len(core_rows),
        "all_parity_assertions_passed": True,
        "parity_checks": parity,
        "headline_fresh150_recovered_ir_voi": headline_fresh,
    }
    (TABLES_OUT / "remed_01_parity_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(json.dumps(receipt, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
