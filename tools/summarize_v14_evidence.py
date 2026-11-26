"""Read-only aggregator for v1.4 technical report & auditor handoff (zero solver calls, runs in <5s).

Computes directly from v1_4/tables/*.csv & prereg_seal.json:
  1. Preregistration seal integrity check + exact config diff vs sealed keys.
  2. Fresh_All_150 confirmatory & descriptive main tables (Pess, Opt, WorstFeasFB, J_worst_contract,
     mean/median/IQR, W/T/L, worst per-party IR, bootstrap 95% CI for PoA, Set1..Set4 breakdown).
  3. Cluster-level summaries for Core-30 (Set1_14, Set5 5 clusters), Holdout Set1_15..28, Track A (3 clusters).
  4. Factorization table: NQ_Only -> NQ+AdminBan -> NamedModeCap -> NQ+PersTax (+ Focal_* + 2D_Unique).
  5. Bayes-consistent VOI (X2 / H5) curve with 19-cluster bootstrap 95% CIs + signal-channel decomposition.
  6. S1 risk sweep & S3 construct-validity threshold tables (separated Set1_14 vs Set5 5 clusters).
  7. P2, P4/H6, and TAWOS Census summaries.

Writes:
  tables/v14_report_summary.json
  tables/sens_08_bayes_voi_cluster_summary.csv  (if sens_08_bayes_voi_raw.csv exists)
  tables/sens_09_risk_construct_summary.csv     (if sens_09_risk_and_construct_raw.csv exists)
"""
from collections import defaultdict
import csv
import hashlib
import json
import statistics
import sys
from pathlib import Path

import numpy as np

V14_DIR = Path(__file__).resolve().parents[1]
TABLES = V14_DIR / "tables"
sys.path.insert(0, str(V14_DIR))
sys.path.insert(0, str(V14_DIR / "tools"))

from src.common_v13 import read_json, sha256_file  # noqa: E402
from run_track_b_mslib import network_cluster_of  # noqa: E402

TOL = 1e-9
BOOT_SEED = 2026112502
BOOT_N = 10000

MAIN_MECHS = (
    "B0_Det_MSRCPSP",
    "B6a_CCPM_RSEM",
    "B6b1_Proactive_SAA",
    "B6b2_Reactive_SAA_S1",
    "Untolled_Stack_Pess",
    "AdminBan_Pess",
    "1D_Tau_Pess",
    "2D_TauSigma_Unique",
    "Focal_FirstBest",
    "Focal_Untolled_Stack_Opt",
    "Focal_AdminBan_Opt",
    "NamedQuota_Only",
    "NamedQuota_Plus_AdminBan",
    "NamedModeCap",
    "NamedQuota_PersTax_NonNegTau",
    "NamedQuota_PersTax_NonNegTau_WBB_IR",
)


def read_csv(path: Path):
    with path.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def write_csv(path: Path, rows: list):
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


def cluster_bootstrap_ci(vals_by_cluster: dict, seed: int = BOOT_SEED, n_boot: int = BOOT_N):
    """Cluster-level nonparametric bootstrap 95% CI on equal-weight cluster means."""
    cl_keys = sorted(vals_by_cluster.keys())
    k = len(cl_keys)
    cl_means = np.array([float(np.mean(vals_by_cluster[c])) for c in cl_keys], dtype=float)
    if k == 0:
        return {"k": 0, "mean": None, "median": None, "ci95_lo": None, "ci95_hi": None, "ci_excludes_zero": None}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(n_boot, k))
    boots = cl_means[idx].mean(axis=1)
    lo, hi = float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))
    return {
        "k": k,
        "mean": round(float(cl_means.mean()), 5),
        "median": round(float(np.median(cl_means)), 5),
        "ci95_lo": round(lo, 5),
        "ci95_hi": round(hi, 5),
        "ci_excludes_zero": bool(lo > 0.0 or hi < 0.0),
    }


def paired_wtl(a_vals, b_vals):
    d = np.array(a_vals, dtype=float) - np.array(b_vals, dtype=float)
    w = int((d < -TOL).sum())
    t = int((np.abs(d) <= TOL).sum())
    l = int((d > TOL).sum())
    return {
        "n": len(d),
        "W/T/L": f"{w}/{t}/{l}",
        "mean_delta": round(float(d.mean()), 5),
        "median_delta": round(float(np.median(d)), 5),
        "worst_delta": round(float(d.max()), 5),
        "best_delta": round(float(d.min()), 5),
    }


def check_prereg_seal():
    seal_path = V14_DIR / "docs" / "prereg_seal.json"
    if not seal_path.exists():
        seal_path = V14_DIR / "prereg_seal.json"
    seal = read_json(seal_path)
    matched, changed = [], []
    for rel, exp_h in seal["files"].items():
        fp = V14_DIR / rel
        act_h = sha256_file(fp) if fp.exists() else None
        if act_h == exp_h:
            matched.append(rel)
        else:
            changed.append({"file": rel, "sealed": exp_h, "current": act_h})

    # Verify config.json diff against v1.3 + check exact post-seal keys
    cfg_v14 = read_json(V14_DIR / "config.json")
    cfg_v13 = read_json(V14_DIR / "tables" / "legacy_v13_ref" / "v13_config.json")
    v13_diff = {}
    for k, v in cfg_v13.items():
        if k == "sensitivity_pack":
            cur_sp = {sk: sv for sk, sv in cfg_v14[k].items() if sk != "bayes_voi_flip_rates"}
            if cur_sp != v:
                v13_diff[k] = "DRIFT"
        elif cfg_v14.get(k) != v:
            v13_diff[k] = "DRIFT"

    # Attempt exact hash reconstruction of pre-seal config.json by stripping ONLY exploratory S1/S3 additions
    cfg_re = json.loads(json.dumps(cfg_v14))
    for ek in ("risk_sweep_alphas", "risk_sweep_lambdas", "construct_efficacies", "construct_cost_mults"):
        cfg_re["v14"].pop(ek, None)
    cfg_re["v14_changes"] = [x for x in cfg_re["v14_changes"] if not x.startswith("S1/S3")]
    reconstructed_match = False
    for indent in (2,):
        for nl in ("\r\n", "\n"):
            for trail in ("", nl):
                s = json.dumps(cfg_re, indent=indent) + trail
                if nl == "\r\n":
                    s = s.replace("\n", "\r\n")
                h = hashlib.sha256(s.encode("utf-8")).hexdigest()
                if h == seal["files"]["config.json"]:
                    reconstructed_match = True
                    break
    return {
        "sealed_utc": seal["sealed_utc"],
        "matched_count": len(matched),
        "total_count": len(seal["files"]),
        "changed_files": changed,
        "v13_keys_drift": v13_diff,
        "config_preseal_exact_hash_reconstructed": reconstructed_match,
    }


def summarize_fresh_150():
    br_dec = read_json(V14_DIR / "data/tawos_empirical_risk_bridge.json")
    prior = [float(eval(v)) for v in br_dec["prior_z"]]
    chan = [float(eval(v)) for v in br_dec["signal_channel_p_x1_given_z"]]
    p_x1 = sum(prior[z] * chan[z] for z in range(len(prior)))
    p_x = {"0": 1.0 - p_x1, "1": p_x1}

    out = {"p_x": p_x, "main_tables": {}, "poa_ci": {}, "factorization_pairs": {}}
    for reg in ("tight", "calibrated"):
        s_rows = read_csv(TABLES / f"track_b_fresh_{reg}_stratified_summary.csv")
        v_rows = read_csv(TABLES / f"track_b_fresh_{reg}_voi_and_ir_audit.csv")
        u_rows = read_csv(TABLES / f"track_b_fresh_{reg}_2d_unique_oos_audit.csv")
        b_rows = read_csv(TABLES / f"track_b_fresh_{reg}_branch_raw.csv")
        p_rows = read_csv(TABLES / f"track_b_fresh_{reg}_by_project.csv")

        s_map = {(r["stratum"], r["lambda"], r["mechanism"]): r for r in s_rows}
        v_map = {(r["stratum"], r["lambda"], r["mechanism"]): r for r in v_rows}
        u_map = {(r["stratum"], r["lambda"], r["mechanism"]): r for r in u_rows}

        # Aggregate J_worst_contract from branch_raw weighted by p_x (matches stratified_summary)
        wc_by_lm_m = defaultdict(lambda: defaultdict(float))
        for r in b_rows:
            px = p_x[r["signal_x"]]
            wc_by_lm_m[(r["lambda"], r["mechanism"])][r["project"]] += px * float(r["J_worst_contract"])

        stratum = f"Fresh_All_150_{'Tight' if reg == 'tight' else 'Calibrated'}"
        for lm in ("0", "1/4"):
            key = f"{reg}_lam{lm}"
            tbl = []
            for m in MAIN_MECHS:
                sr = s_map.get((stratum, lm, m))
                if not sr:
                    continue
                vr = v_map.get((stratum, lm, m), {})
                ur = u_map.get((stratum, lm, m), {})
                wc_map = wc_by_lm_m.get((lm, m), {})
                wc_mean = round(statistics.mean(wc_map.values()), 5) if wc_map else float(sr["J_sys_mean"])
                tbl.append({
                    "mechanism": m,
                    "avail": sr["avail"],
                    "Pess_mean": float(sr["J_sys_mean"]),
                    "Pess_median": float(sr["J_sys_median"]),
                    "Pess_iqr": float(sr["J_sys_iqr"]),
                    "Opt_mean": float(sr["Actual_EOOS_Opt_mean"]),
                    "WorstFeasFB_mean": float(sr["Actual_EOOS_WorstFeasFB_mean"]),
                    "J_worst_contract_mean": wc_mean,
                    "InSample_astar_mean": float(sr["InSample_astar_Jsys_mean"]),
                    "pct_eq_oos_eq0": float(sr["pct_eq_oos_eq0"]),
                    "pct_astar_in_eq_oos": float(ur["pct_astar_in_eq_oos"]) if ur.get("pct_astar_in_eq_oos") else None,
                    "pct_exact_astar_unique_oos": float(ur["pct_exact_astar_unique_oos"]) if ur.get("pct_exact_astar_unique_oos") else None,
                    "TeamHarm_raw_mean": float(vr["OOS_WorstHarm_raw_mean"]) if vr.get("OOS_WorstHarm_raw_mean") else None,
                    "TeamHarm_reb_mean": float(vr["OOS_WorstHarm_reb_mean"]) if vr.get("OOS_WorstHarm_reb_mean") else None,
                    "LeaderHarm_reb_mean": float(vr["OOS_WorstLeaderHarm_reb_mean"]) if vr.get("OOS_WorstLeaderHarm_reb_mean") else None,
                    "Joint_IR_OK": vr.get("OOS_Joint_Pareto_IR_ok_evid"),
                    "Backfired": vr.get("OOS_Projects_Backfired"),
                })
            out["main_tables"][key] = tbl

            # Bootstrap 95% CIs on Fresh_All_150 (150 independent clusters)
            sub_p = [r for r in p_rows if r["lambda"] == lm]
            poa_rec = {}
            for m_prop, m_comp, lbl in (
                ("NamedQuota_PersTax_NonNegTau", "B6b1_Proactive_SAA", "PoA_PersTax_vs_B6b1"),
                ("NamedModeCap", "B6b1_Proactive_SAA", "PoA_NamedModeCap_vs_B6b1"),
                ("NamedQuota_Plus_AdminBan", "B6b1_Proactive_SAA", "PoA_NQAdminBan_vs_B6b1"),
                ("NamedModeCap", "NamedQuota_Plus_AdminBan", "NMC_vs_NQAdminBan"),
                ("NamedQuota_Plus_AdminBan", "NamedQuota_Only", "NQAdminBan_vs_NQOnly"),
                ("NamedQuota_PersTax_NonNegTau", "NamedModeCap", "PersTax_vs_NMC"),
                ("NamedModeCap", "2D_TauSigma_Unique", "NMC_vs_2DUnique"),
                ("NamedModeCap", "B6b2_Reactive_SAA_S1", "NMC_vs_B6b2SAAS1"),
                ("NamedQuota_PersTax_NonNegTau", "B6b2_Reactive_SAA_S1", "PersTax_vs_B6b2SAAS1"),
                ("NamedModeCap", "B6a_CCPM_RSEM", "NMC_vs_B6a"),
            ):
                pairs = [
                    (r["project"], float(r[m_prop + "_Jsys"]), float(r[m_comp + "_Jsys"]))
                    for r in sub_p
                    if r.get(m_prop + "_Jsys") not in (None, "") and r.get(m_comp + "_Jsys") not in (None, "")
                ]
                by_c = {p: [a - b] for p, a, b in pairs}
                ci = cluster_bootstrap_ci(by_c)
                wtl = paired_wtl([a for _, a, _ in pairs], [b for _, _, b in pairs])
                pct_of_comp = round(100.0 * wtl["mean_delta"] / statistics.mean(b for _, _, b in pairs), 3)
                poa_rec[lbl] = {**wtl, **ci, "pct_of_comp_mean": pct_of_comp}
            out["poa_ci"][key] = poa_rec
    return out


def summarize_core_and_track_a():
    out = {}
    # Core 30 Set1_14 vs Set5_16 (5 clusters!)
    for reg, fname in (("tight", "track_b_mslib_by_project.csv"), ("calibrated", "track_b_calibrated_by_project.csv")):
        rows = read_csv(TABLES / fname)
        for lm in ("0", "1/4"):
            for grp, pred in (
                ("Set1_14", lambda r: r["subset"].startswith("Set1")),
                ("Set5_5clusters", lambda r: r["subset"].startswith("Set5")),
            ):
                sub = [r for r in rows if r["lambda"] == lm and pred(r)]
                m_res = {}
                for m in (
                    "B0_Det_MSRCPSP", "B6a_CCPM_RSEM", "B6b1_Proactive_SAA", "B6b2_Reactive_SAA_S1",
                    "AdminBan_Pess", "1D_Tau_Pess", "2D_TauSigma_Unique",
                    "Focal_AdminBan_Opt", "Focal_Untolled_Stack_Opt", "Focal_FirstBest",
                    "NamedQuota_Only", "NamedQuota_Plus_AdminBan", "NamedModeCap", "NamedQuota_PersTax_NonNegTau",
                ):
                    by_cl = defaultdict(list)
                    raw_vals = []
                    for r in sub:
                        v = r.get(m + "_Jsys")
                        if v not in (None, ""):
                            fv = float(v)
                            by_cl[network_cluster_of(r["project"])].append(fv)
                            raw_vals.append(fv)
                    cl_means = [statistics.mean(vs) for vs in by_cl.values()]
                    m_res[m] = {
                        "n_proj": len(raw_vals),
                        "n_clusters": len(cl_means),
                        "cluster_mean": round(statistics.mean(cl_means), 5),
                        "cluster_median": round(statistics.median(cl_means), 5),
                        "proj_mean": round(statistics.mean(raw_vals), 5),
                    }
                out[f"core_{reg}_lam{lm}_{grp}"] = m_res

    # Holdout Set1_15..28 (14 independent graphs)
    h_rows = read_csv(TABLES / "track_b_holdout_set1_15_28_summary.csv")
    h_map = {}
    for r in h_rows:
        if r["mechanism"] in (
            "B6a_CCPM_RSEM", "B6b1_Proactive_SAA", "B6b2_Reactive_SAA_S1", "AdminBan_Pess", "1D_Tau_Pess",
            "2D_TauSigma_Unique", "Focal_AdminBan_Opt", "Focal_Untolled_Stack_Opt", "Focal_FirstBest",
            "NamedQuota_Only", "NamedQuota_Plus_AdminBan", "NamedModeCap", "NamedQuota_PersTax_NonNegTau",
        ):
            h_map.setdefault(f"{r['stratum']}_lam{r['lambda']}", {})[r["mechanism"]] = {
                "Pess_mean": float(r["J_sys_mean"]),
                "Pess_median": float(r["J_sys_median"]),
                "Opt_mean": float(r["Actual_EOOS_Opt_mean"]),
                "WorstFeasFB_mean": float(r["Actual_EOOS_WorstFeasFB_mean"]),
                "pct_eq_oos_eq0": float(r["pct_eq_oos_eq0"]),
            }
    out["holdout_set1_15_28"] = h_map

    # Track A (3 clusters DM, MULE, XD; Held and Realized)
    ta_p = TABLES / "track_a_tawos_by_sprint.csv"
    if ta_p.exists():
        ta_rows = read_csv(ta_p)
        ta_out = {}
        for lm in ("0", "1/4"):
            sub = [r for r in ta_rows if r["lambda"] == lm]
            for branch in ("held", "real"):
                m_res = {}
                for m in (
                    "B0_Det_MSRCPSP", "B6a_CCPM_RSEM", "B6b1_Proactive_SAA", "B6b2_Reactive_SAA_S1",
                    "AdminBan_Pess", "1D_Tau_Pess", "2D_TauSigma_Unique",
                    "Focal_AdminBan_Opt", "Focal_Untolled_Stack_Opt", "Focal_FirstBest",
                    "NamedQuota_Only", "NamedQuota_Plus_AdminBan", "NamedModeCap", "NamedQuota_PersTax_NonNegTau",
                ):
                    col = f"{m}_Jsys_{branch}"
                    by_cl = defaultdict(list)
                    vals = []
                    for r in sub:
                        v = r.get(col)
                        if v not in (None, ""):
                            fv = float(v)
                            by_cl[r["project_key"]].append(fv)
                            vals.append(fv)
                    cl_means = [statistics.mean(vs) for vs in by_cl.values()]
                    m_res[m] = {
                        "n_sprints": len(vals),
                        "n_clusters": len(cl_means),
                        "sprint_mean": round(statistics.mean(vals), 5),
                        "sprint_median": round(statistics.median(vals), 5),
                        "cluster_mean": round(statistics.mean(cl_means), 5),
                        "by_project_mean": {k: round(statistics.mean(v), 5) for k, v in sorted(by_cl.items())},
                    }
                ta_out[f"TrackA_{branch}_lam{lm}"] = m_res
        out["track_a"] = ta_out
    return out


def summarize_bayes_voi():
    p = TABLES / "sens_08_bayes_voi_raw.csv"
    if not p.exists():
        return None
    rows = read_csv(p)
    # Invariant checks (PREREG H5)
    eta_half_viol = [
        r for r in rows
        if r["eta"] == "1/2" and r["decisions_all_ok"] == "True"
        and (r["decisions_identical_across_x"] != "True" or abs(float(r["GrossVOI_in_sample"])) > 1e-12)
    ]
    b6b1_neg_in = [
        r for r in rows
        if r["mechanism"] == "B6b1_Proactive_SAA" and r["GrossVOI_in_sample"] not in (None, "")
        and float(r["GrossVOI_in_sample"]) < -1e-12
    ]

    summary_rows = []
    strata = (
        ("All_30", lambda r: True),
        ("Set1_14", lambda r: r["subset"].startswith("Set1")),
        ("Set5_16", lambda r: r["subset"].startswith("Set5")),
    )
    mechs = sorted({r["mechanism"] for r in rows})
    etas = ("0", "1/20", "3/20", "3/10", "9/20", "1/2")
    for reg in ("tight", "calibrated"):
        for lm in ("0", "1/4"):
            for st_lbl, pred in strata:
                for m in mechs:
                    for eta in etas:
                        sub = [
                            r for r in rows
                            if r["regime"] == reg and r["lambda"] == lm and r["mechanism"] == m
                            and r["eta"] == eta and pred(r) and r["GrossVOI_oos"] not in (None, "")
                        ]
                        if not sub:
                            continue
                        by_cl_gross = defaultdict(list)
                        by_cl_net = defaultdict(list)
                        by_cl_in = defaultdict(list)
                        same_cnt = 0
                        for r in sub:
                            cl = network_cluster_of(r["project"])
                            by_cl_gross[cl].append(float(r["GrossVOI_oos"]))
                            by_cl_net[cl].append(float(r["NetVOI_oos_1x"]))
                            if r["GrossVOI_in_sample"] not in (None, ""):
                                by_cl_in[cl].append(float(r["GrossVOI_in_sample"]))
                            if r["decisions_identical_across_x"] == "True":
                                same_cnt += 1
                        ci_g = cluster_bootstrap_ci(by_cl_gross)
                        ci_n = cluster_bootstrap_ci(by_cl_net)
                        in_mean = round(statistics.mean(statistics.mean(vs) for vs in by_cl_in.values()), 5) if by_cl_in else None
                        # Split OOS GrossVOI by whether decision actually changed across x (Risk #8)
                        g_same = [float(r["GrossVOI_oos"]) for r in sub if r["decisions_identical_across_x"] == "True"]
                        g_diff = [float(r["GrossVOI_oos"]) for r in sub if r["decisions_identical_across_x"] != "True"]
                        summary_rows.append({
                            "regime": reg, "lambda": lm, "stratum": st_lbl, "mechanism": m, "eta": eta,
                            "n_proj": len(sub), "n_clusters": ci_g["k"],
                            "pct_same_decision_across_x": round(100.0 * same_cnt / len(sub), 2),
                            "GrossVOI_in_cluster_mean": in_mean,
                            "GrossVOI_oos_cluster_mean": ci_g["mean"],
                            "GrossVOI_oos_ci95_lo": ci_g["ci95_lo"],
                            "GrossVOI_oos_ci95_hi": ci_g["ci95_hi"],
                            "GrossVOI_oos_ci_excl0": ci_g["ci_excludes_zero"],
                            "NetVOI_oos_cluster_mean": ci_n["mean"],
                            "NetVOI_oos_ci95_lo": ci_n["ci95_lo"],
                            "NetVOI_oos_ci95_hi": ci_n["ci95_hi"],
                            "NetVOI_oos_ci_excl0": ci_n["ci_excludes_zero"],
                            "GrossVOI_oos_when_same_dec": round(statistics.mean(g_same), 5) if g_same else None,
                            "GrossVOI_oos_when_diff_dec": round(statistics.mean(g_diff), 5) if g_diff else None,
                        })
    write_csv(TABLES / "sens_08_bayes_voi_cluster_summary.csv", summary_rows)
    neg_sig = [
        r for r in summary_rows
        if r["stratum"] == "All_30" and r["mechanism"] != "B6b1_Proactive_SAA"
        and r["GrossVOI_oos_ci95_hi"] is not None and r["GrossVOI_oos_ci95_hi"] < 0
    ]
    return {
        "raw_rows": len(rows),
        "eta_half_violations": len(eta_half_viol),
        "b6b1_neg_insample_violations": len(b6b1_neg_in),
        "decentralized_all30_neg_gross_voi_ci_excl0": neg_sig,
    }


def summarize_risk_construct():
    p = TABLES / "sens_09_risk_and_construct_raw.csv"
    if not p.exists():
        return None
    rows = read_csv(p)
    out_rows = []
    strata = (
        ("Set1_14", lambda r: r["subset"].startswith("Set1")),
        ("Set5_5clusters", lambda r: r["subset"].startswith("Set5")),
    )
    mechs = (
        "B0_Det_MSRCPSP", "B6a_CCPM_RSEM", "B6b1_Proactive_SAA", "AdminBan_Pess",
        "Focal_AdminBan_Opt", "1D_Tau_Pess", "2D_TauSigma_Unique",
        "NamedQuota_Plus_AdminBan", "NamedModeCap", "NamedQuota_PersTax_NonNegTau",
    )
    keys = sorted({(r["sweep"], r["alpha"], r["lambda"], r["efficacy_discount"], r["cost_mult"]) for r in rows})
    for sw, al, lm, ef, cm in keys:
        for st_lbl, pred in strata:
            sub = [
                r for r in rows
                if r["sweep"] == sw and r["alpha"] == al and r["lambda"] == lm
                and r["efficacy_discount"] == ef and r["cost_mult"] == cm and pred(r)
            ]
            if not sub:
                continue
            rec = {"sweep": sw, "stratum": st_lbl, "alpha": al, "lambda": lm, "efficacy": ef, "cost_mult": cm, "n_proj": len(sub)}
            cl_vals = {m: defaultdict(list) for m in mechs}
            for r in sub:
                cl = network_cluster_of(r["project"])
                for m in mechs:
                    val = r.get(m + "_Jsys")
                    if val not in (None, ""):
                        cl_vals[m][cl].append(float(val))
            cl_keys = sorted(cl_vals["B0_Det_MSRCPSP"].keys())
            rec["n_clusters"] = len(cl_keys)
            for m in mechs:
                avail_cl = [c for c in cl_keys if cl_vals[m][c]]
                rec[m + "_avail"] = f"{sum(len(cl_vals[m][c]) for c in avail_cl)}/{len(sub)}"
                rec[m + "_cl_mean"] = round(statistics.mean(statistics.mean(cl_vals[m][c]) for c in avail_cl), 4) if avail_cl else None
            # Key deltas at cluster level (paired on clusters where both mechanisms are available)
            for a_m, b_m, dlbl in (
                ("NamedModeCap", "2D_TauSigma_Unique", "d_NMC_minus_2D"),
                ("NamedQuota_PersTax_NonNegTau", "NamedModeCap", "d_PT_minus_NMC"),
                ("NamedModeCap", "B6b1_Proactive_SAA", "d_NMC_minus_B6b1"),
                ("NamedQuota_Plus_AdminBan", "AdminBan_Pess", "d_NQAB_minus_AB"),
                ("AdminBan_Pess", "B0_Det_MSRCPSP", "d_AB_minus_B0"),
            ):
                common_cl = [c for c in cl_keys if cl_vals[a_m][c] and cl_vals[b_m][c]]
                da = [statistics.mean(cl_vals[a_m][c]) - statistics.mean(cl_vals[b_m][c]) for c in common_cl]
                rec[dlbl + "_mean"] = round(statistics.mean(da), 4) if da else None
                rec[dlbl + "_wtl"] = f"{sum(x < -TOL for x in da)}/{sum(abs(x) <= TOL for x in da)}/{sum(x > TOL for x in da)}" if da else ""
            out_rows.append(rec)
    write_csv(TABLES / "sens_09_risk_construct_summary.csv", out_rows)
    return {"raw_rows": len(rows), "summary_rows": len(out_rows)}


def main():
    summary = {
        "prereg_seal_check": check_prereg_seal(),
        "fresh_150": summarize_fresh_150(),
        "core_and_track_a": summarize_core_and_track_a(),
        "bayes_voi": summarize_bayes_voi(),
        "risk_construct": summarize_risk_construct(),
    }
    for name in ("prop_P2_summary.csv", "prop_P4_h6_summary.csv", "tawos_census_by_project.csv"):
        p = TABLES / name
        if p.exists():
            summary[name.replace(".csv", "")] = read_csv(p)
    out_p = TABLES / "v14_report_summary.json"
    out_p.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Wrote {out_p} ({out_p.stat().st_size} bytes)", flush=True)
    ps = summary["prereg_seal_check"]
    print(f"Prereg seal: {ps['matched_count']}/{ps['total_count']} unchanged; v13_drift={ps['v13_keys_drift']}; config_reconstructed={ps['config_preseal_exact_hash_reconstructed']}")
    if summary["bayes_voi"]:
        print("Bayes VOI:", json.dumps(summary["bayes_voi"], indent=2))
    if summary["risk_construct"]:
        print("Risk/Construct:", summary["risk_construct"])


if __name__ == "__main__":
    main()
