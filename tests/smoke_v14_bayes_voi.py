"""v1.4 smoke for X2 Bayes-consistent VOI on one project (MSLIB_Set1_01)."""
import sys
import time
from pathlib import Path

V14_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(V14_DIR))
sys.path.insert(0, str(V14_DIR / "tools"))
from src.common_v13 import read_json, read_jsonl  # noqa: E402
import run_sensitivity_pack as sp  # noqa: E402

cfg = read_json(V14_DIR / "config.json")
ctxs = {c["base_project_id"]: c for c in read_jsonl(V14_DIR / "data/mslib_decision_inputs.jsonl")}
t0 = time.perf_counter()
out = sp._bayes_voi_worker((ctxs["MSLIB_Set1_01"], True, cfg,
                            read_json(V14_DIR / "data/tawos_empirical_risk_bridge.json"),
                            read_json(V14_DIR / "data/evaluator_only/tawos_heldout_residual_truth.json")))
print(f"wall {time.perf_counter() - t0:.1f}s rows {len(out['rows'])}")
for r in out["rows"]:
    if r["regime"] == "tight" and r["lambda"] == "0" and r["mechanism"] in ("B6b1_Proactive_SAA", "NamedQuota_Plus_AdminBan", "2D_TauSigma_Unique"):
        print(r["eta"], r["mechanism"], "in", r["GrossVOI_in_sample"], "oos", r["GrossVOI_oos"], "same", r["decisions_identical_across_x"])
neg_fb = [r for r in out["rows"] if r["decision_maker"] == "single_bayesian" and r["GrossVOI_in_sample"] is not None and r["GrossVOI_in_sample"] < 0]
print("single-Bayesian in-sample VOI < 0 rows:", len(neg_fb))
