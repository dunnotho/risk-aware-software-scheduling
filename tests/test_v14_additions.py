"""v1.4 structural invariants for mechanisms added after CROSS_MODEL_OPUS_REVIEW.md (run via the CPU queue).

Uses one small Track B project (MSLIB_Set1_01, Tight regime, masked prior state) and exact Fraction arithmetic.
"""
import sys
from fractions import Fraction as F
from pathlib import Path

import pytest

V14_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(V14_DIR))

from src.baselines_external import solve_external_and_trivial_baselines  # noqa: E402
from src.common_v13 import read_json  # noqa: E402
from src.eacgr_live_gate import MECHANISM_SPECS, DECENTRALIZED_MECHANISMS, canonical_governance_charters  # noqa: E402
from src.mslib_clean_adapter import CleanScheduleBank, build_clean_mslib_context, load_mslib_parsed  # noqa: E402
_orig_load_mslib_parsed = load_mslib_parsed

def _load_mslib_or_skip(subset_zip_name: str, filename_inside_zip: str, mslib_dir=None):
    from src.common_v13 import resolve_mslib_dir
    mdir = resolve_mslib_dir(mslib_dir)
    if not (mdir / subset_zip_name).exists():
        pytest.skip(f"Raw MSLIB v2.2 archive {subset_zip_name} not found in {mdir}; see data/raw/README.md")
    return _orig_load_mslib_parsed(subset_zip_name, filename_inside_zip, mslib_dir=mslib_dir)
load_mslib_parsed = _load_mslib_or_skip
from src.solver_2d_chebyshev import compute_regret_2d, j_sys_exact, team_jt_phys_map  # noqa: E402
from src.solver_named_quota import solve_named_quota_perstax  # noqa: E402
from src.tawos_tier1_pipeline import build_empirical_cond_bank, posterior_weights_for_signal  # noqa: E402

CFG = read_json(V14_DIR / "config.json")
NEW_MECHS = ("NamedModeCap", "Focal_AdminBan_Opt", "Focal_Untolled_Stack_Opt", "Focal_FirstBest")


@pytest.fixture(scope="module")
def solved():
    shared, tb = CFG["shared_model_params"], CFG["track_b_mslib"]
    parsed = load_mslib_parsed("MSLIB1.zip", "MSLIB_Set1_1.msrcp")
    c = build_clean_mslib_context("MSLIB_Set1_01", parsed, "Set1_Synthetic", shared, k_teams=3,
                                  scale_mode="NCU_Norm100", shock_mode="multiplier", mc_seed=int(tb["mc_seed"]))
    br = read_json(V14_DIR / "data/tawos_empirical_risk_bridge.json")
    bank = build_empirical_cond_bank(c["groups"], br["pools"], 128, int(c["mc_seed"]), c["base_project_id"])
    sched = CleanScheduleBank(c, bank)
    prior = [F(v) for v in br["prior_z"]]
    chan = [F(v) for v in br["signal_channel_p_x1_given_z"]]
    w0, w1 = posterior_weights_for_signal(prior, chan, None)
    ps = sched.stats_for_weights(w0, w1)
    tv = sched.task_duration_variances(w0, w1)
    fee = F(c["expansion_fee"])
    out = {}
    for lam in (F(0), F(1, 4)):
        bo = solve_external_and_trivial_baselines(c, ps, tv, sched.feas, sched.feas_sets, lam, fee)
        ref = bo["reference"]
        vo = solve_named_quota_perstax(c, ps, sched.feas, lam, fee, ref["jt_phys"], ref["j_sys"], ref["leader_rho"],
                                       sched=sched, w0=w0, w1=w1, solve_unconstrained_ablation=False)
        out[lam] = {**bo["mechanisms"], **vo["mechanisms"]}
    return c, sched, ps, fee, out


def test_registry_counts_and_flags():
    assert len(MECHANISM_SPECS) == 33
    for m in NEW_MECHS:
        assert m in DECENTRALIZED_MECHANISMS
    ch = canonical_governance_charters(team_count=3)
    assert "C3m_Autonomous_NamedQuota_MonotoneFocal" in ch


def test_namedmodecap_nests_admin_ban(solved):
    _, _, _, _, out = solved
    for lam, mm in out.items():
        assert mm["NamedModeCap"]["status"] == "OK"
        assert F(mm["NamedModeCap"]["J_sys"]) <= F(mm["NamedQuota_Plus_AdminBan"]["J_sys"]), lam
        assert len(mm["NamedModeCap"]["named_beta_caps"]) == 3


def test_namedmodecap_action_is_equilibrium_of_its_contract(solved):
    c, sched, ps, _, out = solved
    modes = c["action_modes"]
    for lam, mm in out.items():
        d = mm["NamedModeCap"]
        allowed = [[mi for mi, m in enumerate(modes[i]) if int(m["units"]) <= d["named_quota_caps"][i]
                    and int(m["priority_boost"]) <= d["named_beta_caps"][i]] for i in range(3)]
        from itertools import product
        prof = list(product(*allowed))
        jt = team_jt_phys_map(sched.feas[1], ps, lam, 3)
        assert compute_regret_2d(tuple(d["action"]), set(prof), jt, modes, lam, F(0), F(0))[0] == 0


def test_focal_records(solved):
    c, _, ps, fee, out = solved
    for lam, mm in out.items():
        assert mm["Focal_AdminBan_Opt"]["action"] == mm["AdminBan_Opt"]["action"]
        assert mm["Focal_AdminBan_Opt"]["J_sys"] == mm["AdminBan_Opt"]["J_sys"]
        assert mm["Focal_Untolled_Stack_Opt"]["action"] == mm["Untolled_Stack_Opt"]["action"]
        fb = mm["Focal_FirstBest"]
        assert fb["action"] == mm["B6b1_Proactive_SAA"]["action"]
        if fb["focal_self_enforcing_in_sample"]:
            assert fb["J_sys"] == mm["B6b1_Proactive_SAA"]["J_sys"]
        else:
            assert F(fb["J_sys"]) >= F(mm["B6b1_Proactive_SAA"]["J_sys"])


def test_bayes_posterior_at_half_equals_prior():
    br = read_json(V14_DIR / "data/tawos_empirical_risk_bridge.json")
    prior = [F(v) for v in br["prior_z"]]
    chan = [F(v) for v in br["signal_channel_p_x1_given_z"]]
    eta = F(1, 2)
    deg = [(1 - eta) * ch + eta * (1 - ch) for ch in chan]
    for x in (0, 1):
        assert posterior_weights_for_signal(prior, deg, x) == tuple(prior)
