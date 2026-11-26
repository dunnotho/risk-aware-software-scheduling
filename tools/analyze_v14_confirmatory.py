"""v1.4 confirmatory analysis exactly as sealed in PREREGISTRATION_V14.md (Sections 2-3).

Reads ONLY tables/track_b_fresh_{tight,calibrated}_by_project.csv (+ _2d_unique_oos_audit.csv for the descriptive
focal self-enforcement rates) and writes:
  tables/v14_confirmatory_tests.csv      one row per (hypothesis, regime, lambda) with raw and Holm p-values
  tables/v14_confirmatory_by_set.csv     secondary heterogeneity (Set1..Set4 Fresh), never used to rescue H*
  tables/v14_confirmatory_focal.csv      descriptive pct_astar_in_eq_oos for focal mechanisms
  tables/v14_confirmatory_verdicts.json  per-hypothesis verdict against the sealed success rule
Sign convention: delta = J(proposed) - J(comparator); delta < 0 means proposed is better.
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np
from scipy import stats

V14_DIR = Path(__file__).resolve().parents[1]
TABLES = V14_DIR / "tables"
ALPHA_FW = 0.01
TOL = 1e-9
DELTA_ABS = 1.0
DELTA_REL = 0.02
REGIMES = ("tight", "calibrated")
LAMBDAS = ("0", "1/4")

# (code, proposed, comparator, test) ; test in {"less", "two-sided", "tost"}
WILCOXON_FAMILY = (
    ("H1a", "NamedQuota_Plus_AdminBan", "2D_TauSigma_Unique", "less"),
    ("H1b", "NamedQuota_Plus_AdminBan", "1D_Tau_Pess", "less"),
    ("H2", "NamedQuota_PersTax_NonNegTau", "NamedModeCap", "two-sided"),
    ("H3", "NamedQuota_Plus_AdminBan", "Focal_AdminBan_Opt", "less"),
)
TOST_FAMILY = (
    ("H4", "NamedQuota_PersTax_NonNegTau", "B6b1_Proactive_SAA"),
    ("H2-TOST", "NamedQuota_PersTax_NonNegTau", "NamedModeCap"),
)
FOCAL_MECHS = ("Focal_AdminBan_Opt", "Focal_Untolled_Stack_Opt", "Focal_FirstBest", "NamedQuota_Plus_AdminBan", "NamedModeCap")


def read_rows(name):
    with open(TABLES / name, encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def holm(pvals):
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    adj, running = [0.0] * m, 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvals[i]))
        adj[i] = running
    return adj


def wilcoxon_p(d, alternative):
    nz = d[np.abs(d) > TOL]
    if len(nz) == 0:
        return 1.0
    return float(stats.wilcoxon(nz, alternative=alternative, zero_method="wilcox").pvalue)


def tost_wilcoxon(d, margin):
    p_lo = wilcoxon_p(d + margin, "greater")  # H0: median <= -margin
    p_hi = wilcoxon_p(d - margin, "less")     # H0: median >= +margin
    return max(p_lo, p_hi)


def paired(rows, prop, comp):
    pairs = [(float(r[prop + "_Jsys"]), float(r[comp + "_Jsys"])) for r in rows
             if r.get(prop + "_Jsys") not in (None, "") and r.get(comp + "_Jsys") not in (None, "")]
    a = np.array([p[0] for p in pairs])
    b = np.array([p[1] for p in pairs])
    return a, b, a - b


def describe(a, b, d):
    return {
        "n": len(d),
        "mean_prop": round(float(a.mean()), 5), "mean_comp": round(float(b.mean()), 5),
        "mean_delta": round(float(d.mean()), 5), "median_delta": round(float(np.median(d)), 5),
        "worst_delta": round(float(d.max()), 5),
        "W/T/L": f"{int((d < -TOL).sum())}/{int((np.abs(d) <= TOL).sum())}/{int((d > TOL).sum())}",
    }


def main():
    cells = {}
    for reg in REGIMES:
        rows = read_rows(f"track_b_fresh_{reg}_by_project.csv")
        for lam in LAMBDAS:
            cells[(reg, lam)] = [r for r in rows if r["lambda"] == lam]

    tests = []
    for code, prop, comp, alt in WILCOXON_FAMILY:
        for (reg, lam), rows in cells.items():
            a, b, d = paired(rows, prop, comp)
            tests.append({"family": "wilcoxon", "hypothesis": code, "regime": reg, "lambda": lam,
                          "proposed": prop, "comparator": comp, "test": alt, **describe(a, b, d),
                          "p_raw": wilcoxon_p(d, alt)})
    for code, prop, comp in TOST_FAMILY:
        for (reg, lam), rows in cells.items():
            a, b, d = paired(rows, prop, comp)
            rel = DELTA_REL * float(b.mean())
            p_abs, p_rel = tost_wilcoxon(d, DELTA_ABS), tost_wilcoxon(d, rel)
            tests.append({"family": "tost", "hypothesis": code, "regime": reg, "lambda": lam,
                          "proposed": prop, "comparator": comp, "test": "tost_both_margins", **describe(a, b, d),
                          "margin_abs": DELTA_ABS, "margin_rel_ncu": round(rel, 5),
                          "p_tost_abs": p_abs, "p_tost_rel": p_rel, "p_raw": max(p_abs, p_rel)})
    for fam in ("wilcoxon", "tost"):
        idx = [i for i, t in enumerate(tests) if t["family"] == fam]
        for i, p in zip(idx, holm([tests[i]["p_raw"] for i in idx])):
            tests[i]["p_holm"] = p
            tests[i]["significant_fw_0.01"] = p < ALPHA_FW

    verdicts = {}
    for code in [w[0] for w in WILCOXON_FAMILY] + [t[0] for t in TOST_FAMILY]:
        rows = [t for t in tests if t["hypothesis"] == code]
        if code == "H2":
            better = sum(1 for t in rows if t["significant_fw_0.01"] and t["median_delta"] < 0)
            worse = sum(1 for t in rows if t["significant_fw_0.01"] and t["median_delta"] > 0)
            verdicts[code] = {"cells_PersTax_better": better, "cells_NamedModeCap_better": worse,
                              "success": better >= 3}
        else:
            ok = sum(1 for t in rows if t["significant_fw_0.01"])
            verdicts[code] = {"cells_passing": ok, "of": len(rows), "success": ok >= 3}

    by_set = []
    for reg in REGIMES:
        rows_all = read_rows(f"track_b_fresh_{reg}_by_project.csv")
        for sub in sorted({r["subset"] for r in rows_all}):
            for lam in LAMBDAS:
                rows = [r for r in rows_all if r["subset"] == sub and r["lambda"] == lam]
                for code, prop, comp, alt in WILCOXON_FAMILY:
                    a, b, d = paired(rows, prop, comp)
                    by_set.append({"regime": reg, "subset": sub, "lambda": lam, "hypothesis": code,
                                   **describe(a, b, d), "p_raw_uncorrected": wilcoxon_p(d, alt)})

    focal = []
    for reg in REGIMES:
        p = TABLES / f"track_b_fresh_{reg}_2d_unique_oos_audit.csv"
        if not p.exists():
            continue
        for r in read_rows(p.name):
            if r["mechanism"] in FOCAL_MECHS and r["stratum"].startswith("Fresh_All"):
                focal.append({"regime": reg, **{k: r[k] for k in ("stratum", "lambda", "mechanism", "n_branches",
                              "pct_astar_in_eq_oos", "pct_exact_astar_unique_oos", "pct_eq_oos_eq0",
                              "Actual_EOOS_Pess_mean_NCU", "InSample_astar_Jsys_mean_NCU")}})

    def dump(name, rows):
        keys = []
        for r in rows:
            keys += [k for k in r if k not in keys]
        with open(TABLES / name, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=keys)
            w.writeheader()
            w.writerows(rows)

    dump("v14_confirmatory_tests.csv", tests)
    dump("v14_confirmatory_by_set.csv", by_set)
    dump("v14_confirmatory_focal.csv", focal)
    (TABLES / "v14_confirmatory_verdicts.json").write_text(json.dumps(verdicts, indent=2), encoding="utf-8")
    for t in tests:
        print(f"{t['hypothesis']:<8} {t['regime']:<10} lam={t['lambda']:<3} n={t['n']:<3} W/T/L={t['W/T/L']:<9} "
              f"meanD={t['mean_delta']:>9} medD={t['median_delta']:>9} p={t['p_raw']:.3g} p_holm={t['p_holm']:.3g}")
    print(json.dumps(verdicts, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
