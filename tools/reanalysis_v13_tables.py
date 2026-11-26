#!/usr/bin/env python3
"""
v1.4 zero-CPU reanalysis (R1 / R2 / R3) of the sealed v1.3 result tables.

Scope (from CROSS_MODEL_OPUS_REVIEW.md, findings X-S1, X-M5, X-M7):
  R1  Cluster-level re-analysis. Set5_16 holds only 5 distinct project networks
      (pred-hash verified in the review), so project-level Wilcoxon on 16 rows is
      pseudo-replicated. Cluster = network for Set5, = instance for Set1 / Holdout,
      = Jira project (DM, MULE, XD) for Track A.
  R2  TOST equivalence of NamedQuota mechanisms vs the two SAA schedulers
      (price of autonomy), with two pre-declared margins.
  R3  Global Holm-Bonferroni over the whole family, contrasted with per-stratum Holm.

Inputs : ONLY CSV files in redo/baseline/versions/v1_3/tables/ (read-only).
Outputs: redo/baseline/versions/v1_4/tables/reanalysis_*.csv|json.
No solver is called. No file outside v1_4/tables/reanalysis_* is written.

Sign convention: delta = J_sys(proposed) - J_sys(comparator), in NCU.
J_sys is a loss, so delta < 0 means the proposed mechanism is better ("win").
Track B column `<m>_Jsys` is the Actual_EOOS_Pess (J_sys_cond) value used by the
v1.3 Wilcoxon tables. Track A uses `<m>_Jsys_held` (held-out 2H, evidence model,
same as track_a_wilcoxon_comparisons.csv) and `<m>_Jsys_real` (realized,
same as track_a_realized_wilcoxon.csv).
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
from collections import OrderedDict, defaultdict
from pathlib import Path

import numpy as np
from scipy import optimize, stats

# ---------------------------------------------------------------------------
# Pre-declared constants (fixed before any v1.4 number was computed).
# ---------------------------------------------------------------------------
HERE = Path(__file__).resolve().parent
V14_DIR = HERE.parent
V13_TABLES = V14_DIR / "tables" / "legacy_v13_ref"
OUT_DIR = V14_DIR / "tables"

SEED = 2026112502
N_BOOT = 10000
ALPHA = 0.05
TOL = 1e-9  # same tie tolerance as v1_3/src/common_v13.py::paired_comparison_stats

PROPOSED = ("NamedQuota_PersTax_NonNegTau", "NamedQuota_Plus_AdminBan")
TOST_COMPARATORS = ("B6b2_Reactive_SAA_S1", "B6b1_Proactive_SAA")
TOST_MARGIN_ABS_NCU = 1.0     # margin A: +-1 NCU absolute
TOST_MARGIN_REL = 0.02        # margin B: +-2% of comparator mean J_sys (project level, same stratum)

# Set5 project id -> network cluster (from X-S1: identical `pred` + duration vectors).
SET5_NETWORKS = {
    "Set5_net_1_8_9_23": (1, 8, 9, 23),       # CP 439
    "Set5_net_2_12_13_27": (2, 12, 13, 27),   # CP 378
    "Set5_net_3_16_17_31": (3, 16, 17, 31),   # CP 515
    "Set5_net_7": (7,),                       # CP 126
    "Set5_net_35_36_39": (35, 36, 39),        # n = 207
}
SET5_ID_TO_CLUSTER = {pid: name for name, ids in SET5_NETWORKS.items() for pid in ids}

INPUT_FILES = {
    "tight_by_project": "track_b_mslib_by_project.csv",
    "calibrated_by_project": "track_b_calibrated_by_project.csv",
    "tawos_by_sprint": "track_a_tawos_by_sprint.csv",
    "holdout_wilcoxon": "track_b_holdout_set1_15_28_wilcoxon.csv",
    "tight_wilcoxon": "track_b_mslib_wilcoxon_comparisons.csv",
    "calibrated_wilcoxon": "track_b_calibrated_wilcoxon_comparisons.csv",
    "track_a_held_wilcoxon": "track_a_wilcoxon_comparisons.csv",
    "track_a_realized_wilcoxon": "track_a_realized_wilcoxon.csv",
}
# Comparator set declared by v1.3 itself (v1_3/tools/run_track_b_mslib.py and run_track_a_tawos.py `comps`).
# Used for a second, narrower global family so the effect of family size on Holm is visible.
V13_COMPARATOR_SET = (
    "B0_Det_MSRCPSP", "B6a_CCPM_RSEM", "AdminBan_Pess", "Untolled_Stack_Pess",
    "1D_Tau_Pess", "NamedQuota_Only", "NamedQuota_Plus_AdminBan",
    "B6b2_Reactive_2Stage", "B6b2_Reactive_SAA_S1", "B6b1_Proactive_SAA",
)
V13_STRATUM_NAME = {"Set1_14": "Set1_Synthetic_14", "Set5_16": "Set5_Software_All_16",
                    "All_30": "All_30", "TrackA_2H_ALL": "TrackA_2H_ALL"}


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------
def read_csv(name: str) -> list[dict]:
    with open(V13_TABLES / name, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def to_float(x):
    if x is None:
        return None
    x = str(x).strip()
    if x in ("", "None", "nan", "NaN"):
        return None
    return float(x)


def write_csv(path: Path, rows: list[dict]) -> None:
    keys: list[str] = []
    for r in rows:
        for k in r:
            if k not in keys:
                keys.append(k)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        for r in rows:
            w.writerow({k: fmt(r.get(k)) for k in keys})


def fmt(v):
    if v is None:
        return ""
    if isinstance(v, (bool, np.bool_)):
        return str(bool(v))
    if isinstance(v, (float, np.floating)):
        v = float(v)
        if math.isnan(v):
            return ""
        return repr(v)
    return v


def r6(x):
    return None if x is None else round(float(x), 6)


# ---------------------------------------------------------------------------
# Statistics helpers
# ---------------------------------------------------------------------------
def wtl(d: np.ndarray, tol: float = TOL) -> tuple[int, int, int]:
    return int(np.sum(d < -tol)), int(np.sum(np.abs(d) <= tol)), int(np.sum(d > tol))


def wilcoxon_two_sided(d: np.ndarray, tol: float = TOL) -> tuple[float, int]:
    """Identical rule to v1_3 common_v13.wilcoxon_signed_rank_exact (zeros dropped, scipy auto)."""
    arr = np.asarray(d, dtype=float)
    arr = arr[np.abs(arr) > tol]
    if len(arr) == 0:
        return 1.0, 0
    return float(stats.wilcoxon(arr, alternative="two-sided", zero_method="wilcox").pvalue), int(len(arr))


def min_achievable_two_sided_p(n_nonzero: int) -> float:
    """Smallest exact two-sided signed-rank p with n nonzero pairs: 2 / 2^n (capped at 1)."""
    if n_nonzero <= 0:
        return 1.0
    return min(1.0, 2.0 / (2 ** n_nonzero))


def cluster_means(d: np.ndarray, clusters: list[str]) -> tuple[list[str], np.ndarray, np.ndarray]:
    order: "OrderedDict[str, list[float]]" = OrderedDict()
    for v, c in zip(d, clusters):
        order.setdefault(c, []).append(float(v))
    names = list(order)
    means = np.array([np.mean(order[c]) for c in names], dtype=float)
    sizes = np.array([len(order[c]) for c in names], dtype=int)
    return names, means, sizes


def cluster_bootstrap_ci(cmeans: np.ndarray, n_boot: int = N_BOOT, seed: int = SEED) -> tuple[float, float, int]:
    """Percentile CI of the cluster-mean effect; clusters resampled with replacement.

    One generator seeded with SEED per comparison (common random numbers across rows with
    equal cluster count), so each row is reproducible independently of evaluation order.
    Returns (lo, hi, n_distinct_resamples_possible) - the last value shows how coarse the
    bootstrap distribution is for small k (k=5 -> 126 multisets).
    """
    k = len(cmeans)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(n_boot, k))
    boot = cmeans[idx].mean(axis=1)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    n_multisets = math.comb(2 * k - 1, k)
    return float(lo), float(hi), int(n_multisets)


def reml_random_intercept(y: np.ndarray, groups: list[str]) -> dict:
    """REML fit of y_ij = mu + u_i + e_ij, u_i ~ N(0, s_u^2), e_ij ~ N(0, s_e^2).

    Analytic profile-REML equivalent of statsmodels
    `MixedLM(y, ones, groups).fit(reml=True)` for the intercept-only model.
    gamma = s_u^2 / s_e^2 is optimised on [0, inf) (boundary gamma = 0 checked explicitly).
    """
    y = np.asarray(y, dtype=float)
    names = list(OrderedDict.fromkeys(groups))
    idx = {g: i for i, g in enumerate(names)}
    gi = np.array([idx[g] for g in groups])
    k = len(names)
    N = len(y)
    n_i = np.bincount(gi, minlength=k).astype(float)
    if k < 3 or n_i.max() <= 1 or N <= k:
        return {"status": "not_identifiable_singleton_or_too_few_clusters"}
    if np.allclose(y, y[0], atol=TOL):
        return {"status": "degenerate_zero_variance", "mu": float(y[0])}
    sum_i = np.bincount(gi, weights=y, minlength=k)
    ybar_i = sum_i / n_i

    def parts(gam: float):
        w = n_i / (1.0 + gam * n_i)
        xthx = float(w.sum())
        mu = float((w * ybar_i).sum() / xthx)
        r = y - mu
        rs_i = np.bincount(gi, weights=r, minlength=k)
        rhr = float((r ** 2).sum() - (gam / (1.0 + gam * n_i) * rs_i ** 2).sum())
        logdet = float(np.log1p(gam * n_i).sum())
        s2 = rhr / (N - 1)
        nll = 0.5 * ((N - 1) * math.log(s2) + logdet + math.log(xthx))
        return nll, mu, s2, xthx

    res = optimize.minimize_scalar(lambda t: parts(math.exp(t))[0], bounds=(-25.0, 15.0), method="bounded",
                                   options={"xatol": 1e-10, "maxiter": 2000})
    cand = [(parts(0.0)[0], 0.0), (float(res.fun), math.exp(float(res.x)))]
    nll, gam = min(cand, key=lambda c: c[0])
    _, mu, s2, xthx = parts(gam)
    se = math.sqrt(s2 / xthx)
    zval = mu / se if se > 0 else float("inf")
    p_z = float(2 * stats.norm.sf(abs(zval)))
    p_t = float(2 * stats.t.sf(abs(zval), df=k - 1))
    su2 = gam * s2
    return {
        "status": "ok",
        "mu": mu,
        "se": se,
        "p_z": p_z,          # what statsmodels MixedLM reports (Wald z); anti-conservative for small k
        "p_t_df_k_minus_1": p_t,
        "sigma_u2": su2,
        "sigma_e2": s2,
        "icc": su2 / (su2 + s2) if (su2 + s2) > 0 else None,
        "boundary_gamma0": gam < 1e-8,
        "converged": bool(res.success) or gam == 0.0,
    }


def reml_self_test() -> dict:
    """Balanced one-way design: REML equals the ANOVA estimator when MSB > MSW."""
    y = np.array([1.0, 2.0, 3.0, 6.0, 7.0, 9.0, -2.0, -1.0, 0.5, 4.0, 4.5, 6.5])
    g = [f"c{i // 3}" for i in range(12)]
    k, m = 4, 3
    grp = y.reshape(k, m)
    msw = float(((grp - grp.mean(axis=1, keepdims=True)) ** 2).sum() / (k * (m - 1)))
    msb = float(m * ((grp.mean(axis=1) - y.mean()) ** 2).sum() / (k - 1))
    su2_anova = (msb - msw) / m
    se_anova = math.sqrt(msb / (k * m))  # balanced: Var(mu_hat) = (s_e^2 + m s_u^2)/(k m) = MSB/(k m)
    fit = reml_random_intercept(y, g)
    ok = (abs(fit["sigma_e2"] - msw) < 1e-6 and abs(fit["sigma_u2"] - su2_anova) < 1e-6
          and abs(fit["mu"] - y.mean()) < 1e-9 and abs(fit["se"] - se_anova) < 1e-6)
    return {"passed": bool(ok), "anova_sigma_e2": msw, "anova_sigma_u2": su2_anova, "anova_se_mu": se_anova,
            "reml_sigma_e2": fit["sigma_e2"], "reml_sigma_u2": fit["sigma_u2"], "reml_se_mu": fit["se"]}


def try_statsmodels(y: np.ndarray, groups: list[str]):
    try:
        import statsmodels.api as sm  # noqa: F401
        from statsmodels.regression.mixed_linear_model import MixedLM
    except Exception:
        return None
    try:
        m = MixedLM(np.asarray(y, float), np.ones((len(y), 1)), groups=np.asarray(groups)).fit(reml=True)
        return {"mu": float(m.params[0]), "se": float(m.bse[0]), "p_z": float(m.pvalues[0])}
    except Exception as exc:  # pragma: no cover - only if statsmodels exists
        return {"error": repr(exc)}


def tost_paired_t(d: np.ndarray, margin: float) -> dict:
    """Two one-sided paired t-tests, H0: |mu| >= margin. Equivalent iff p_tost < ALPHA."""
    n = len(d)
    m = float(np.mean(d))
    if n < 2:
        return {"p_tost_t": None, "ci90_lo": None, "ci90_hi": None, "note": "n<2"}
    sd = float(np.std(d, ddof=1))
    se = sd / math.sqrt(n)
    df = n - 1
    if se <= TOL:
        p = 0.0 if abs(m) < margin else 1.0
        return {"p_tost_t": p, "p_lower": p, "p_upper": p, "ci90_lo": m, "ci90_hi": m, "note": "zero_variance"}
    p_lower = float(stats.t.sf((m + margin) / se, df))   # H0: mu <= -margin
    p_upper = float(stats.t.cdf((m - margin) / se, df))  # H0: mu >= +margin
    q = float(stats.t.ppf(1 - ALPHA, df))
    return {"p_tost_t": max(p_lower, p_upper), "p_lower": p_lower, "p_upper": p_upper,
            "ci90_lo": m - q * se, "ci90_hi": m + q * se, "note": ""}


def tost_wilcoxon(d: np.ndarray, margin: float) -> float | None:
    """Non-parametric TOST via two one-sided signed-rank tests on shifted differences."""
    d = np.asarray(d, float)
    lo = d + margin
    hi = d - margin
    lo = lo[np.abs(lo) > TOL]
    hi = hi[np.abs(hi) > TOL]
    if len(lo) == 0 or len(hi) == 0:
        return None
    p_lower = float(stats.wilcoxon(lo, alternative="greater", zero_method="wilcox").pvalue)
    p_upper = float(stats.wilcoxon(hi, alternative="less", zero_method="wilcox").pvalue)
    return max(p_lower, p_upper)


def holm(pvals: list[float]) -> list[float]:
    """Holm step-down adjusted p-values (valid under arbitrary dependence)."""
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    adj = [0.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvals[i]))
        adj[i] = running
    return adj


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------
def track_b_units(rows: list[dict], regime: str) -> list[dict]:
    """Return per-(lambda, stratum) units: projects, clusters, mechanism -> value vector."""
    mechs = [c[: -len("_Jsys")] for c in rows[0] if c.endswith("_Jsys")]
    units = []
    for lam in ("0", "1/4"):
        lam_rows = [r for r in rows if r["lambda"] == lam]
        for stratum in ("Set1_14", "Set5_16", "All_30"):
            if stratum == "Set1_14":
                sub = [r for r in lam_rows if r["subset"] == "Set1_Synthetic"]
            elif stratum == "Set5_16":
                sub = [r for r in lam_rows if r["subset"].startswith("Set5_")]
            else:
                sub = list(lam_rows)
            projects, clusters = [], []
            for r in sub:
                p = r["project"]
                projects.append(p)
                if r["subset"].startswith("Set5_"):
                    pid = int(p.rsplit("_", 1)[1])
                    if pid not in SET5_ID_TO_CLUSTER:
                        raise SystemExit(f"Set5 project {p} not in cluster map")
                    clusters.append(SET5_ID_TO_CLUSTER[pid])
                else:
                    clusters.append(p)
            vals = {m: [to_float(r[f"{m}_Jsys"]) for r in sub] for m in mechs}
            units.append({"track": "B", "regime": regime, "lambda": lam, "stratum": stratum,
                          "projects": projects, "clusters": clusters, "vals": vals})
    return units


def track_a_units(rows: list[dict]) -> list[dict]:
    units = []
    for suffix, regime in (("_Jsys_held", "TrackA_Held"), ("_Jsys_real", "TrackA_Realized")):
        mechs = [c[: -len(suffix)] for c in rows[0] if c.endswith(suffix)]
        for lam in ("0", "1/4"):
            sub = [r for r in rows if r["lambda"] == lam]
            units.append({"track": "A", "regime": regime, "lambda": lam, "stratum": "TrackA_2H_ALL",
                          "projects": [r["project_id"] for r in sub],
                          "clusters": [r["project_key"] for r in sub],
                          "vals": {m: [to_float(r[f"{m}{suffix}"]) for r in sub] for m in mechs}})
    return units


# ---------------------------------------------------------------------------
# R1
# ---------------------------------------------------------------------------
def r1_row(unit: dict, prop: str, comp: str) -> dict | None:
    va, vb = unit["vals"].get(prop), unit["vals"].get(comp)
    if va is None or vb is None:
        return None
    keep = [i for i, (a, b) in enumerate(zip(va, vb)) if a is not None and b is not None]
    if not keep:
        return None
    a = np.array([va[i] for i in keep]); b = np.array([vb[i] for i in keep])
    cl = [unit["clusters"][i] for i in keep]
    d = a - b
    w, t, l = wtl(d)
    p_proj, nz_proj = wilcoxon_two_sided(d)
    names, cm, sizes = cluster_means(d, cl)
    cw, ct, clo = wtl(cm)
    p_cl, nz_cl = wilcoxon_two_sided(cm)
    lo, hi, n_ms = cluster_bootstrap_ci(cm)
    mlm = reml_random_intercept(d, cl)
    sm = try_statsmodels(d, cl) if mlm.get("status") == "ok" else None
    worst_cluster = names[int(np.argmax(cm))]
    row = {
        "track": unit["track"], "regime": unit["regime"], "lambda": unit["lambda"], "stratum": unit["stratum"],
        "proposed": prop, "comparator": comp,
        "n_projects": len(d), "n_clusters": len(names),
        "cluster_sizes": ";".join(f"{n}:{s}" for n, s in zip(names, sizes)),
        "proj_mean_delta": r6(d.mean()), "proj_median_delta": r6(np.median(d)),
        "proj_wtl": f"{w}/{t}/{l}", "proj_wilcoxon_p": p_proj,
        "proj_min_achievable_p": min_achievable_two_sided_p(nz_proj),
        "cluster_mean_effect": r6(cm.mean()), "cluster_median_effect": r6(np.median(cm)),
        "cluster_wtl": f"{cw}/{ct}/{clo}", "cluster_wins": cw, "cluster_ties": ct, "cluster_losses": clo,
        "cluster_wilcoxon_p": p_cl, "cluster_min_achievable_p": min_achievable_two_sided_p(len(names)),
        "cluster_boot_ci95_lo": r6(lo), "cluster_boot_ci95_hi": r6(hi),
        "cluster_boot_ci_excludes_0": bool(hi < 0 or lo > 0), "cluster_boot_distinct_resamples": n_ms,
        "worst_cluster": worst_cluster, "worst_cluster_mean_delta": r6(cm.max()),
        "mixedlm_status": mlm.get("status"),
        "mixedlm_mu": r6(mlm.get("mu")), "mixedlm_se": r6(mlm.get("se")),
        "mixedlm_p_z": mlm.get("p_z"), "mixedlm_p_t_df_k_minus_1": mlm.get("p_t_df_k_minus_1"),
        "mixedlm_sigma_u2": r6(mlm.get("sigma_u2")), "mixedlm_sigma_e2": r6(mlm.get("sigma_e2")),
        "mixedlm_icc": r6(mlm.get("icc")), "mixedlm_boundary_gamma0": mlm.get("boundary_gamma0"),
        "statsmodels_crosscheck": json.dumps(sm) if sm else "",
        "cluster_level_source": "per_project_csv",
    }
    return row


def holdout_rows(rows: list[dict]) -> list[dict]:
    """Holdout Set1_15..28: v1_3/tables has only aggregate Wilcoxon rows (no per-instance values).

    Clusters are singleton instances, so cluster-level W/T/L and p equal project level.
    Bootstrap, MixedLM and TOST are not computable from these tables.
    """
    out = []
    for r in rows:
        if r["proposed"] not in PROPOSED:
            continue
        regime = "Tight" if r["stratum"].endswith("_Tight") else "Calibrated"
        n = int(r["n"]); w, t, l = int(r["wins"]), int(r["ties"]), int(r["losses"])
        p = float(r["wilcoxon_p_two_sided"])
        out.append({
            "track": "B", "regime": regime, "lambda": r["lambda"], "stratum": "Holdout_Set1_15_28",
            "proposed": r["proposed"], "comparator": r["comparator"],
            "n_projects": n, "n_clusters": n, "cluster_sizes": "all_singleton",
            "proj_mean_delta": to_float(r["mean_diff_a_minus_b"]), "proj_median_delta": to_float(r["median_diff_a_minus_b"]),
            "proj_wtl": f"{w}/{t}/{l}", "proj_wilcoxon_p": p,
            "proj_min_achievable_p": min_achievable_two_sided_p(w + l),
            "cluster_mean_effect": to_float(r["mean_diff_a_minus_b"]),
            "cluster_median_effect": to_float(r["median_diff_a_minus_b"]),
            "cluster_wtl": f"{w}/{t}/{l}", "cluster_wins": w, "cluster_ties": t, "cluster_losses": l,
            "cluster_wilcoxon_p": p, "cluster_min_achievable_p": min_achievable_two_sided_p(n),
            "mixedlm_status": "not_identifiable_singleton_or_too_few_clusters",
            "cluster_level_source": "v13_aggregate_wilcoxon_row_singleton_clusters_no_bootstrap",
        })
    return out


# ---------------------------------------------------------------------------
# R2
# ---------------------------------------------------------------------------
def r2_rows(unit: dict, prop: str, comp: str) -> list[dict]:
    va, vb = unit["vals"].get(prop), unit["vals"].get(comp)
    if va is None or vb is None:
        return []
    keep = [i for i, (a, b) in enumerate(zip(va, vb)) if a is not None and b is not None]
    a = np.array([va[i] for i in keep]); b = np.array([vb[i] for i in keep])
    cl = [unit["clusters"][i] for i in keep]
    d = a - b
    _, cm, _ = cluster_means(d, cl)
    comp_mean = float(b.mean())
    out = []
    for margin_name, margin in (("abs_1NCU", TOST_MARGIN_ABS_NCU), ("rel_2pct", TOST_MARGIN_REL * abs(comp_mean))):
        for level, x in (("project", d), ("cluster", cm)):
            tt = tost_paired_t(x, margin)
            pw = tost_wilcoxon(x, margin)
            p_sup, _ = wilcoxon_two_sided(x)
            out.append({
                "track": unit["track"], "regime": unit["regime"], "lambda": unit["lambda"],
                "stratum": unit["stratum"], "proposed": prop, "comparator": comp,
                "level": level, "n_units": len(x), "margin_type": margin_name, "margin_ncu": r6(margin),
                "comparator_mean_jsys": r6(comp_mean), "mean_delta": r6(x.mean()), "median_delta": r6(np.median(x)),
                "wtl": "%d/%d/%d" % wtl(x),
                "ci90_lo": r6(tt["ci90_lo"]), "ci90_hi": r6(tt["ci90_hi"]),
                "p_tost_t": tt["p_tost_t"], "p_tost_t_lower": tt.get("p_lower"), "p_tost_t_upper": tt.get("p_upper"),
                "p_tost_wilcoxon": pw, "superiority_wilcoxon_p": p_sup,
                "equivalent_t_unadjusted": (tt["p_tost_t"] is not None and tt["p_tost_t"] < ALPHA),
                "equivalent_wilcoxon_unadjusted": (pw is not None and pw < ALPHA),
                "tost_note": tt.get("note", ""),
            })
    return out


def classify_tost(row: dict) -> str:
    eq = row.get("equivalent_t_holm_global")
    if eq:
        return "equivalent"
    if row["superiority_wilcoxon_p"] is not None and row["superiority_wilcoxon_p"] < ALPHA:
        return "different_unadjusted"
    return "inconclusive"


# ---------------------------------------------------------------------------
# Reproduction check against v1.3 Wilcoxon tables
# ---------------------------------------------------------------------------
def reproduction_check(r1: list[dict]) -> dict:
    index = {(r["regime"], r["lambda"], V13_STRATUM_NAME.get(r["stratum"]), r["proposed"], r["comparator"]): r
             for r in r1 if r["stratum"] != "Holdout_Set1_15_28"}
    checked = mismatched = 0
    examples = []
    for key, regime in (("tight_wilcoxon", "Tight"), ("calibrated_wilcoxon", "Calibrated"),
                        ("track_a_held_wilcoxon", "TrackA_Held"), ("track_a_realized_wilcoxon", "TrackA_Realized")):
        for v in read_csv(INPUT_FILES[key]):
            if v["proposed"] not in PROPOSED:
                continue
            ours = index.get((regime, v["lambda"], v["stratum"], v["proposed"], v["comparator"]))
            if ours is None:
                continue
            checked += 1
            ok = (int(v["n"]) == ours["n_projects"] and v["win_tie_lose"] == ours["proj_wtl"]
                  and abs(float(v["wilcoxon_p_two_sided"]) - ours["proj_wilcoxon_p"]) < 1e-12
                  and abs(float(v["mean_diff_a_minus_b"]) - ours["proj_mean_delta"]) < 1e-4)
            if not ok:
                mismatched += 1
                if len(examples) < 10:
                    examples.append({"key": [regime, v["lambda"], v["stratum"], v["proposed"], v["comparator"]],
                                     "v13": [v["n"], v["win_tie_lose"], v["wilcoxon_p_two_sided"], v["mean_diff_a_minus_b"]],
                                     "ours": [ours["n_projects"], ours["proj_wtl"], ours["proj_wilcoxon_p"], ours["proj_mean_delta"]]})
    return {"rows_checked": checked, "rows_mismatched": mismatched, "mismatch_examples": examples}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    input_hashes = {name: sha256_file(V13_TABLES / name) for name in INPUT_FILES.values()}

    units = (track_b_units(read_csv(INPUT_FILES["tight_by_project"]), "Tight")
             + track_b_units(read_csv(INPUT_FILES["calibrated_by_project"]), "Calibrated")
             + track_a_units(read_csv(INPUT_FILES["tawos_by_sprint"])))

    # Shape assertions (guard against silent filter drift vs v1.3).
    for u in units:
        expected = {"Set1_14": 14, "Set5_16": 16, "All_30": 30, "TrackA_2H_ALL": 16}[u["stratum"]]
        if len(u["projects"]) != expected:
            raise SystemExit(f"Unexpected stratum size {u['regime']} {u['lambda']} {u['stratum']}: {len(u['projects'])}")

    cluster_map = []
    seen = set()
    for u in units:
        for p, c in zip(u["projects"], u["clusters"]):
            if (u["track"], p) not in seen:
                seen.add((u["track"], p))
                cluster_map.append({"track": u["track"], "project": p, "cluster": c})

    # ---- R1
    r1, skipped = [], []
    for u in units:
        for prop in PROPOSED:
            for comp in u["vals"]:
                if comp == prop:
                    continue
                row = r1_row(u, prop, comp)
                if row is None:
                    skipped.append(f"{u['regime']}|{u['lambda']}|{u['stratum']}|{prop}|{comp}")
                else:
                    r1.append(row)
    r1 += holdout_rows(read_csv(INPUT_FILES["holdout_wilcoxon"]))

    # ---- R3 (Holm) on the R1 superiority family.
    # Global family "all": every (regime, lambda, stratum, proposed, comparator) row in R1.
    # Global family "v13set": only comparators in V13_COMPARATOR_SET (v1.3's own declared set).
    # Per-stratum family: rows sharing (regime, lambda, stratum, proposed), within each global family.
    for r in r1:
        r["in_v13_comparator_set"] = r["comparator"] in V13_COMPARATOR_SET
    for fam, members in (("all", list(range(len(r1)))),
                         ("v13set", [i for i, r in enumerate(r1) if r["in_v13_comparator_set"]])):
        for col_p, col_out in (("proj_wilcoxon_p", "proj"), ("cluster_wilcoxon_p", "cluster")):
            adj = holm([r1[i][col_p] for i in members])
            for i, a in zip(members, adj):
                r1[i][f"{col_out}_p_holm_global_{fam}"] = a
                r1[i][f"holm_global_{fam}_family_size"] = len(members)
            groups = defaultdict(list)
            for i in members:
                r = r1[i]
                groups[(r["regime"], r["lambda"], r["stratum"], r["proposed"])].append(i)
            for idxs in groups.values():
                adj = holm([r1[i][col_p] for i in idxs])
                for i, a in zip(idxs, adj):
                    r1[i][f"{col_out}_p_holm_per_stratum_{fam}"] = a
                    r1[i][f"holm_per_stratum_{fam}_family_size"] = len(idxs)
    for r in r1:
        r["sig_proj_raw"] = r["proj_wilcoxon_p"] < ALPHA
        r["sig_cluster_raw"] = r["cluster_wilcoxon_p"] < ALPHA
        for fam in ("all", "v13set"):
            for lvl in ("proj", "cluster"):
                for scope in ("per_stratum", "global"):
                    p = r.get(f"{lvl}_p_holm_{scope}_{fam}")
                    r[f"sig_{lvl}_holm_{scope}_{fam}"] = None if p is None else p < ALPHA

    # ---- R2
    r2 = []
    for u in units:
        for prop in PROPOSED:
            for comp in TOST_COMPARATORS:
                r2 += r2_rows(u, prop, comp)
    groups = defaultdict(list)
    for i, r in enumerate(r2):
        groups[(r["level"], r["margin_type"])].append(i)
    for idxs in groups.values():
        adj = holm([r2[i]["p_tost_t"] if r2[i]["p_tost_t"] is not None else 1.0 for i in idxs])
        for i, a in zip(idxs, adj):
            r2[i]["p_tost_t_holm_global"] = a
            r2[i]["holm_global_family_size"] = len(idxs)
            r2[i]["equivalent_t_holm_global"] = a < ALPHA
    for r in r2:
        r["verdict"] = classify_tost(r)

    # ---- R3 summary: significance counts per stratum under each correction
    r3 = []
    for fam in ("all", "v13set"):
        summ = defaultdict(lambda: defaultdict(int))
        for r in r1:
            if fam == "v13set" and not r["in_v13_comparator_set"]:
                continue
            k = (r["regime"], r["lambda"], r["stratum"], r["proposed"])
            s = summ[k]
            pb, cb = r["proj_mean_delta"] < 0, r["cluster_mean_effect"] < 0
            s["n_comparisons"] += 1
            s["proj_beats_raw"] += int(r["sig_proj_raw"] and pb)
            s["proj_beats_holm_per_stratum"] += int(r[f"sig_proj_holm_per_stratum_{fam}"] and pb)
            s["proj_beats_holm_global"] += int(r[f"sig_proj_holm_global_{fam}"] and pb)
            s["cluster_beats_raw"] += int(r["sig_cluster_raw"] and cb)
            s["cluster_beats_holm_per_stratum"] += int(r[f"sig_cluster_holm_per_stratum_{fam}"] and cb)
            s["cluster_beats_holm_global"] += int(r[f"sig_cluster_holm_global_{fam}"] and cb)
            s["proj_loses_raw"] += int(r["sig_proj_raw"] and r["proj_mean_delta"] > 0)
            s["cluster_loses_raw"] += int(r["sig_cluster_raw"] and r["cluster_mean_effect"] > 0)
            s["cluster_boot_ci_below_0"] += int(r.get("cluster_boot_ci95_hi") is not None and r["cluster_boot_ci95_hi"] < 0)
            s["n_clusters"] = r["n_clusters"]
            s["cluster_min_achievable_p"] = r["cluster_min_achievable_p"]
        fam_size = sum(1 for r in r1 if fam == "all" or r["in_v13_comparator_set"])
        r3 += [{"family": fam, "global_family_size": fam_size, "regime": k[0], "lambda": k[1], "stratum": k[2],
                "proposed": k[3], **dict(v)} for k, v in summ.items()]

    # ---- Sanity checks requested by the task brief / review X-S1
    def find(regime, lam, stratum, prop, comp):
        for r in r1:
            if (r["regime"], r["lambda"], r["stratum"], r["proposed"], r["comparator"]) == (regime, lam, stratum, prop, comp):
                return r
        return None
    s1 = find("Tight", "0", "Set5_16", "NamedQuota_PersTax_NonNegTau", "B6a_CCPM_RSEM")
    s2 = find("Tight", "0", "Set5_16", "NamedQuota_PersTax_NonNegTau", "AdminBan_Pess")
    sanity = {
        "set5_tight_lam0_nqpt_vs_b6a": {
            "n_projects": s1["n_projects"], "proj_p": s1["proj_wilcoxon_p"],
            "n_clusters": s1["n_clusters"], "cluster_p": s1["cluster_wilcoxon_p"],
            "cluster_wtl": s1["cluster_wtl"], "worst_cluster": s1["worst_cluster"],
            "worst_cluster_mean_delta": s1["worst_cluster_mean_delta"],
            "passed": (s1["n_projects"] == 16 and abs(s1["proj_wilcoxon_p"] - 0.00762939453125) < 1e-12
                       and s1["n_clusters"] == 5 and abs(s1["cluster_wilcoxon_p"] - 0.125) < 1e-12
                       and s1["cluster_losses"] == 1),
        },
        "set5_tight_lam0_nqpt_vs_adminban_pess": {
            "proj_p": s2["proj_wilcoxon_p"], "cluster_p": s2["cluster_wilcoxon_p"],
            "passed": s2["proj_wilcoxon_p"] < 1e-4 and abs(s2["cluster_wilcoxon_p"] - 0.0625) < 1e-12,
        },
    }
    repro = reproduction_check(r1)
    selftest = reml_self_test()
    try:
        import statsmodels  # noqa: F401
        sm_status = f"available {statsmodels.__version__}"
    except Exception:
        sm_status = "not installed in this interpreter; analytic profile-REML used (validated by reml_self_test)"

    write_csv(OUT_DIR / "reanalysis_r1_cluster_level.csv", r1)
    write_csv(OUT_DIR / "reanalysis_r2_tost.csv", r2)
    write_csv(OUT_DIR / "reanalysis_r3_holm_summary.csv", r3)
    write_csv(OUT_DIR / "reanalysis_cluster_map.csv", cluster_map)

    receipt = {
        "tool": "v1_4/tools/reanalysis_v13_tables.py",
        "python": sys.version.split()[0], "numpy": np.__version__, "scipy": __import__("scipy").__version__,
        "statsmodels": sm_status,
        "inputs_dir": "redo/baseline/versions/v1_3/tables (read-only)",
        "input_sha256": input_hashes,
        "predeclared": {"seed": SEED, "n_boot": N_BOOT, "alpha": ALPHA, "tie_tol": TOL,
                        "proposed": PROPOSED, "tost_comparators": TOST_COMPARATORS,
                        "tost_margin_abs_ncu": TOST_MARGIN_ABS_NCU, "tost_margin_rel_of_comparator_mean": TOST_MARGIN_REL,
                        "set5_networks": SET5_NETWORKS},
        "family_sizes": {"r1_superiority_rows": len(r1),
                         "r1_v13_comparator_set_rows": sum(1 for r in r1 if r["in_v13_comparator_set"]),
                         "r2_tost_rows": len(r2),
                         "r2_holm_family_per_level_margin": len(r2) // 4 if r2 else 0},
        "skipped_comparisons_no_data": skipped,
        "sanity": sanity, "reproduction_vs_v13_wilcoxon_tables": repro, "reml_self_test": selftest,
        "limitations": [
            "Holdout Set1_15..28 has no per-instance CSV in v1_3/tables: cluster level = project level "
            "(singleton clusters), bootstrap / MixedLM / TOST not computable for Holdout.",
            "Set5 cluster map is taken from review X-S1 (pred-hash); this tool does not re-hash MSLIB.",
            "Track A has 3 clusters (DM 9, MULE 6, XD 1): min exact two-sided Wilcoxon p = 0.25.",
            "Holm is valid under arbitrary dependence; Tight/Calibrated and lambda strata reuse the same projects.",
            "TOST margins were fixed in the task brief after v1.3 results were public; they are pre-declared "
            "for v1.4 only, not pre-registered before v1.3.",
        ],
    }
    with open(OUT_DIR / "reanalysis_run_receipt.json", "w", encoding="utf-8") as fh:
        json.dump(receipt, fh, indent=2, default=str)

    print(json.dumps({"r1_rows": len(r1), "r2_rows": len(r2), "sanity": sanity,
                      "reproduction": {k: repro[k] for k in ("rows_checked", "rows_mismatched")},
                      "reml_self_test_passed": selftest["passed"], "statsmodels": sm_status}, indent=2, default=str))
    ok = sanity["set5_tight_lam0_nqpt_vs_b6a"]["passed"] and selftest["passed"] and repro["rows_mismatched"] == 0
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
