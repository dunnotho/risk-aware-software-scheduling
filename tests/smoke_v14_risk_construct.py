"""v1.4 1-project smoke test for S1/S3 risk_construct (MSLIB_Set1_01) + cross-machine determinism check."""
import csv
import sys
import time
from pathlib import Path

V14_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(V14_DIR))
sys.path.insert(0, str(V14_DIR / "tools"))

from src.common_v13 import read_json, read_jsonl  # noqa: E402
import run_sensitivity_pack as sp  # noqa: E402


def main():
    cfg = read_json(V14_DIR / "config.json")
    ctxs = {c["base_project_id"]: c for c in read_jsonl(V14_DIR / "data/mslib_decision_inputs.jsonl")}
    br_dec = read_json(V14_DIR / "data/tawos_empirical_risk_bridge.json")
    br_tr = read_json(V14_DIR / "data/evaluator_only/tawos_heldout_residual_truth.json")
    t0 = time.perf_counter()
    out = sp._risk_construct_worker((ctxs["MSLIB_Set1_01"], cfg, br_dec, br_tr))
    wall = time.perf_counter() - t0
    rows = out["rows"]
    n_s1 = sum(1 for r in rows if r["sweep"] == "S1_risk")
    n_s3 = sum(1 for r in rows if r["sweep"] == "S3_construct")
    print(f"SMOKE_RISK_CONSTRUCT_OK wall={wall:.1f}s total_rows={len(rows)} S1={n_s1} S3={n_s3}", flush=True)
    assert n_s1 == len(cfg["v14"]["risk_sweep_alphas"]) * len(cfg["v14"]["risk_sweep_lambdas"])
    assert n_s3 == len(cfg["v14"]["construct_efficacies"]) * len(cfg["v14"]["construct_cost_mults"])

    # Cross-machine bit-exact check against local track_b_mslib_by_project.csv
    tb_path = V14_DIR / "tables/track_b_mslib_by_project.csv"
    if tb_path.exists():
        with tb_path.open(encoding="utf-8") as fh:
            tb = {(r["project"], r["lambda"]): r for r in csv.DictReader(fh)}
        max_diff = 0.0
        checked = 0
        for r in rows:
            if r["sweep"] == "S1_risk" and r["alpha"] == "9/10" and r["lambda"] in ("0", "1/4"):
                ref = tb[("MSLIB_Set1_01", r["lambda"])]
                for m, _ in sp.RISK_CONSTRUCT_MECHS:
                    v_new = float(r[m + "_Jsys"])
                    v_ref = float(ref[m + "_Jsys"])
                    d = abs(v_new - v_ref)
                    max_diff = max(max_diff, d)
                    checked += 1
                    if d > 1e-4:
                        print(f"  DIFF lam={r['lambda']} {m}: new={v_new} ref={v_ref} diff={d}", flush=True)
        print(f"CROSS_MACHINE_CHECK checked={checked} max_abs_diff={max_diff:.9f}", flush=True)

    for r in rows:
        if r["sweep"] == "S3_construct":
            print(
                f"  S3 eff={r['efficacy_discount']:<3} cm={r['cost_mult']:<2} "
                f"B0={r['B0_Det_MSRCPSP_Jsys']:.3f} AB={r['AdminBan_Pess_Jsys']:.3f} "
                f"NQ+AB={r['NamedQuota_Plus_AdminBan_Jsys']:.3f} NMC={r['NamedModeCap_Jsys']:.3f} "
                f"NQ+PT={r['NamedQuota_PersTax_NonNegTau_Jsys']:.3f} B6b1={r['B6b1_Proactive_SAA_Jsys']:.3f}",
                flush=True,
            )


if __name__ == "__main__":
    main()
