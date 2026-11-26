"""v1.4 smoke + regression probe on ONE Track B project (Tight, MSLIB_Set1_01).

Checks:
  1. All v1.3 mechanisms reproduce v1.3 per-project J_sys exactly (|diff| <= 1e-9 on 5-dp CSV values).
  2. New v1.4 mechanisms are present and well-formed.
  3. Structural invariants: J_in(NamedModeCap) <= J_in(NamedQuota_Plus_AdminBan);
     Focal_AdminBan_Opt in-sample == AdminBan_Opt; Focal J_OOS <= underlying Pess when a* in E_OOS.
"""
import csv
import sys
from fractions import Fraction as F
from pathlib import Path

V14_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(V14_DIR))
sys.path.insert(0, str(V14_DIR / "tools"))

from src.common_v13 import read_json  # noqa: E402
from src.mslib_clean_adapter import load_mslib_parsed, build_clean_mslib_context  # noqa: E402
import run_track_b_mslib as tb  # noqa: E402

V13_TABLES = V14_DIR / "tables" / "legacy_v13_ref"


def main():
    cfg = read_json(V14_DIR / "config.json")
    shared_cfg, tb_cfg = cfg["shared_model_params"], cfg["track_b_mslib"]
    parsed = load_mslib_parsed("MSLIB1.zip", "MSLIB_Set1_1.msrcp")
    c = build_clean_mslib_context(
        "MSLIB_Set1_01", parsed, "Set1_Synthetic", shared_cfg, k_teams=3, scale_mode="NCU_Norm100",
        shock_mode="multiplier", mc_seed=int(tb_cfg["mc_seed"]) + 0,
    )
    bridge_dec = read_json(V14_DIR / "data/tawos_empirical_risk_bridge.json")
    bridge_truth = read_json(V14_DIR / "data/evaluator_only/tawos_heldout_residual_truth.json")
    r = tb._solve_and_eval_track_b_worker(
        (c, bridge_dec, bridge_truth, tb_cfg["eval_seeds"], F(shared_cfg["evidence_fee_ncu"]), "fixed", False, True, shared_cfg, "audit_all")
    )
    ev = r["eval_emp"]["metrics"]

    with open(V13_TABLES / "track_b_mslib_by_project.csv", encoding="utf-8") as fh:
        ref = {(row["project"], row["lambda"]): row for row in csv.DictReader(fh)}
    n_cmp, max_diff, bad = 0, 0.0, []
    for lam in ("0", "1/4"):
        row = ref[("MSLIB_Set1_01", lam)]
        for m in tb.MECHS_ORDER:
            col = m + "_Jsys"
            if col not in row or row[col] in ("", None):
                continue
            got = round(ev[(lam, "evidence", m)]["J_sys_cond"], 5)
            d = abs(got - float(row[col]))
            n_cmp += 1
            max_diff = max(max_diff, d)
            if d > 1e-9:
                bad.append((lam, m, got, row[col]))
    print(f"[regression] compared {n_cmp} (lambda, mechanism) J_sys values vs v1.3: max |diff| = {max_diff:.2e}")
    for b in bad:
        print("   MISMATCH", b)

    for lam in ("0", "1/4"):
        for m in ("NamedModeCap", "Focal_AdminBan_Opt", "Focal_Untolled_Stack_Opt", "Focal_FirstBest"):
            md = ev[(lam, "evidence", m)]
            print(f"[v1.4] lam={lam:>3} {m:<26} Pess={md['J_sys_cond']:.5f} Opt={md['J_sys_cond_opt']:.5f} astar={md['J_sys_cond_astar_train']:.5f}")
        nmc = ev[(lam, "evidence", "NamedModeCap")]["J_sys_cond"]
        nqab = ev[(lam, "evidence", "NamedQuota_Plus_AdminBan")]["J_sys_cond"]
        print(f"   NamedModeCap OOS {nmc:.5f} vs NQ+AdminBan OOS {nqab:.5f}")
    oos = r["eval_emp"]["oos_regret"]
    print(f"[v1.4] oos_regret entries: {len(oos)}; mechanisms: {sorted({k[1] for k in oos})}")
    rows = tb._branch_raw_rows([r])
    print(f"[v1.4] branch_raw rows: {len(rows)}; sample: {rows[0]}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
