# redo/baseline/versions/v1_3/src/eacgr_live_gate.py
"""
Pre-Solver Live 4-Valued EACGR v1.2.1 Governance Gate for v1.3 (Closes V12-S1 & V12-S2):
  1. Loads byte-identical official redo/baseline/vendor/eacgr_1_2_1/eacgr_metamorphic_checks.py
     verified by SHA-256 strictly inside tempfile.TemporaryDirectory() (90/90 conformance, ZERO stray files!).
  2. Exactly 29 REAL implemented mechanisms (ZERO unimplemented dummies):
       - 26 mechanisms from v1.2
       - + NamedQuota_Only (pure-administrative named quota, zero tax; requires ONLY quota_allocation_authority)
       - + NamedQuota_Plus_AdminBan (pure-administrative optimal quota + beta=0 ban; requires quota + priority_ban)
       - + NamedQuota_PersTax_NonNegTau_WBB_IR (Weak BB team-to-Leader cost-sharing; requires dedicated
         `weak_budget_balance_cost_sharing_authority`, STRICTLY separated from Strict BB!).
  3. 6 Operational Charters:
       - C1_Centralized_Mandate: 5/0/24/0 (0 Abstain via L3-refuted follower_subgame_given_uL)
       - C2_Autonomous_Pricing_NoFocal: 8/0/21/0 (anonymous pricing; blocks all NamedQuota_* mechanisms)
       - C3_Autonomous_NamedQuota_PersTax (Strict BB): 14/0/15/0 (admits NamedQuota_Only, NamedQuota_Plus_AdminBan,
         and Strict BB NamedQuota_PersTax_*; STRICTLY PROHIBITS WBB_IR!)
       - C3b_Autonomous_NamedQuota_WBB (Weak BB): 15/0/14/0 (explicitly authorizes WBB team-to-Leader cost-sharing!)
       - C4_WeakEvidence_Conditional: 0/0/9/20 (kernel-level NE -> Conditional)
       - C5_ConflictingEvidence_Abstain: 0/0/0/29
  4. Live pre-solver gating API (`plan_governed_solver_groups`): wired directly into both
     `tools/run_track_a_tawos.py` and `tools/run_track_b_mslib.py` to skip forbidden solver groups
     before invocation under `--governed-charter <C1..C5|C3b>`.
"""
import contextlib
from fractions import Fraction as F
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
import tempfile

from src.common_v13 import ROOT, sha256_file

EACGR_EXPECTED_SHA256 = "50858c5375071847898ae991846db20a8062d888f30652109af1092184ee1d43"
EACGR_VENDOR_PATH = ROOT / "vendor/eacgr_1_2_1/eacgr_metamorphic_checks.py"

_EACGR_MOD = None
_EACGR_CONFORMANCE_SUMMARY = None

ALL_EIGHT_EACGR_FAMILIES = (
    "Centralized",
    "DCOP",
    "NE",
    "GNE",
    "vGNE",
    "Stackelberg",
    "Stackelberg-GNE",
    "Info-aware",
)

STATUS_SEVERITY = {
    "Admissible": 0,
    "Conditional": 1,
    "Prohibited": 2,
    "Abstain": 3,
}


def load_eacgr_kernel():
    """Load official EACGR v1.2.1 module in a clean TemporaryDirectory and verify SHA-256."""
    global _EACGR_MOD, _EACGR_CONFORMANCE_SUMMARY
    if _EACGR_MOD is not None:
        return _EACGR_MOD, _EACGR_CONFORMANCE_SUMMARY

    if not EACGR_VENDOR_PATH.exists():
        raise FileNotFoundError(f"Official EACGR v1.2.1 kernel not found: {EACGR_VENDOR_PATH}")
    actual_sha = sha256_file(EACGR_VENDOR_PATH)
    if actual_sha != EACGR_EXPECTED_SHA256:
        raise ValueError(f"EACGR v1.2.1 SHA-256 mismatch: expected {EACGR_EXPECTED_SHA256}, got {actual_sha}")

    spec = importlib.util.spec_from_file_location("v13_eacgr_v121_official", EACGR_VENDOR_PATH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod

    old_cwd = os.getcwd()
    with tempfile.TemporaryDirectory(prefix="v13_eacgr_sandbox_") as tmp_dir:
        try:
            os.chdir(tmp_dir)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                spec.loader.exec_module(mod)
            res_file = Path(tmp_dir) / "eacgr_metamorphic_results.json"
            conformance = json.loads(res_file.read_text(encoding="utf-8")) if res_file.exists() else {}
        finally:
            os.chdir(old_cwd)

    if conformance.get("passed", -1) != conformance.get("total", -2):
        raise RuntimeError(f"EACGR v1.2.1 internal conformance failed: {conformance.get('passed')}/{conformance.get('total')}")

    _EACGR_MOD = mod
    _EACGR_CONFORMANCE_SUMMARY = {
        "sha256": actual_sha,
        "total_checks": conformance.get("total", 0),
        "passed_checks": conformance.get("passed", 0),
        "categories": conformance.get("categories", {}),
        "families": sorted(mod.CONTRACTS.keys()),
    }
    return _EACGR_MOD, _EACGR_CONFORMANCE_SUMMARY


# Complete v1.3 REAL Implemented Mechanism Catalog (29 real mechanisms, ZERO unimplemented dummies!)
MECHANISM_SPECS = {
    # Centralized / Planner baselines (5)
    "B0_Det_MSRCPSP": {
        "family": "Centralized",
        "solver_group": "centralized",
        "decentralized": False,
        "needs_subgame": False,
        "optimistic_selection": False,
        "uses_lump_sum_rebate": False,
        "budget_balance_rule": "none",
        "required_perms": ("central_mandate",),
    },
    "B6a_CCPM_RSEM": {
        "family": "Centralized",
        "solver_group": "centralized",
        "decentralized": False,
        "needs_subgame": False,
        "optimistic_selection": False,
        "uses_lump_sum_rebate": False,
        "budget_balance_rule": "none",
        "required_perms": ("central_mandate", "budget_expansion_authority"),
    },
    "B6b1_Proactive_SAA": {
        "family": "Centralized",
        "solver_group": "centralized",
        "decentralized": False,
        "needs_subgame": False,
        "optimistic_selection": False,
        "uses_lump_sum_rebate": False,
        "budget_balance_rule": "none",
        "required_perms": ("central_mandate", "budget_expansion_authority"),
    },
    "B6b2_Reactive_2Stage": {
        "family": "Centralized",
        "solver_group": "b6b2",
        "decentralized": False,
        "needs_subgame": False,
        "optimistic_selection": False,
        "uses_lump_sum_rebate": False,
        "budget_balance_rule": "none",
        "required_perms": ("central_mandate", "budget_expansion_authority", "online_rescheduling_authority"),
    },
    "B6b2_Reactive_SAA_S1": {
        "family": "Centralized",
        "solver_group": "b6b2",
        "decentralized": False,
        "needs_subgame": False,
        "optimistic_selection": False,
        "uses_lump_sum_rebate": False,
        "budget_balance_rule": "none",
        "required_perms": ("central_mandate", "budget_expansion_authority", "online_rescheduling_authority"),
    },
    # Single-level autonomous follower GNE / approximate GNE mechanisms (4)
    "Untolled_GNE_u0_Opt": {
        "family": "GNE",
        "solver_group": "gne_baselines",
        "decentralized": True,
        "needs_subgame": False,
        "optimistic_selection": True,
        "uses_lump_sum_rebate": False,
        "budget_balance_rule": "none",
        "required_perms": ("autonomous", "focal_equilibrium_coordination"),
    },
    "Untolled_GNE_u0_Pess": {
        "family": "GNE",
        "solver_group": "gne_baselines",
        "decentralized": True,
        "needs_subgame": False,
        "optimistic_selection": False,
        "uses_lump_sum_rebate": False,
        "budget_balance_rule": "none",
        "required_perms": ("autonomous",),
    },
    "MinEps_GNE_Lex": {
        "family": "GNE",
        "solver_group": "gne_baselines",
        "decentralized": True,
        "needs_subgame": False,
        "optimistic_selection": False,
        "uses_lump_sum_rebate": False,
        "budget_balance_rule": "none",
        "approximate_relaxation": True,
        "required_perms": ("autonomous", "approximate_equilibrium_tolerance_charter"),
    },
    "MinEps_GNE_Opt": {
        "family": "GNE",
        "solver_group": "gne_baselines",
        "decentralized": True,
        "needs_subgame": False,
        "optimistic_selection": True,
        "uses_lump_sum_rebate": False,
        "budget_balance_rule": "none",
        "approximate_relaxation": True,
        "required_perms": ("autonomous", "approximate_equilibrium_tolerance_charter", "focal_equilibrium_coordination"),
    },
    # Hierarchical Stackelberg-GNE untolled & AdminBan mechanisms (6)
    "Untolled_Stack_Opt": {
        "family": "Stackelberg-GNE",
        "solver_group": "gne_baselines",
        "decentralized": True,
        "needs_subgame": True,
        "optimistic_selection": True,
        "uses_lump_sum_rebate": False,
        "budget_balance_rule": "none",
        "required_perms": ("autonomous", "leader_commitment", "leader_anticipates", "budget_expansion_authority", "focal_equilibrium_coordination"),
    },
    "Untolled_Stack_Pess": {
        "family": "Stackelberg-GNE",
        "solver_group": "gne_baselines",
        "decentralized": True,
        "needs_subgame": True,
        "optimistic_selection": False,
        "uses_lump_sum_rebate": False,
        "budget_balance_rule": "none",
        "required_perms": ("autonomous", "leader_commitment", "leader_anticipates", "budget_expansion_authority"),
    },
    "Stackelberg_MinEps_Opt": {
        "family": "Stackelberg-GNE",
        "solver_group": "gne_baselines",
        "decentralized": True,
        "needs_subgame": True,
        "optimistic_selection": True,
        "uses_lump_sum_rebate": False,
        "budget_balance_rule": "none",
        "approximate_relaxation": True,
        "required_perms": ("autonomous", "leader_commitment", "leader_anticipates", "budget_expansion_authority", "approximate_equilibrium_tolerance_charter", "focal_equilibrium_coordination"),
    },
    "AdminBan_Opt": {
        "family": "Stackelberg-GNE",
        "solver_group": "gne_baselines",
        "decentralized": True,
        "needs_subgame": True,
        "optimistic_selection": True,
        "uses_lump_sum_rebate": False,
        "budget_balance_rule": "none",
        "required_perms": ("autonomous", "leader_commitment", "leader_anticipates", "budget_expansion_authority", "priority_ban_authority", "focal_equilibrium_coordination"),
    },
    "AdminBan_Pess": {
        "family": "Stackelberg-GNE",
        "solver_group": "gne_baselines",
        "decentralized": True,
        "needs_subgame": True,
        "optimistic_selection": False,
        "uses_lump_sum_rebate": False,
        "budget_balance_rule": "none",
        "required_perms": ("autonomous", "leader_commitment", "leader_anticipates", "budget_expansion_authority", "priority_ban_authority"),
    },
    "AdminBan_Unique": {
        "family": "Stackelberg-GNE",
        "solver_group": "gne_baselines",
        "decentralized": True,
        "needs_subgame": True,
        "optimistic_selection": False,
        "uses_lump_sum_rebate": False,
        "budget_balance_rule": "none",
        "required_perms": ("autonomous", "leader_commitment", "leader_anticipates", "budget_expansion_authority", "priority_ban_authority"),
    },
    # 1D Anonymous Priority-Pricing mechanisms (3 — Strict BB, zero lump-sum rebates)
    "1D_Tau_Opt": {
        "family": "Stackelberg-GNE",
        "solver_group": "pricing_1d_2d",
        "decentralized": True,
        "needs_subgame": True,
        "optimistic_selection": True,
        "uses_lump_sum_rebate": False,
        "budget_balance_rule": "strict_team_budget_balance",
        "required_perms": ("autonomous", "leader_commitment", "leader_anticipates", "budget_expansion_authority", "internal_pricing_authority", "budget_balanced_transfer_rule", "focal_equilibrium_coordination"),
    },
    "1D_Tau_Pess": {
        "family": "Stackelberg-GNE",
        "solver_group": "pricing_1d_2d",
        "decentralized": True,
        "needs_subgame": True,
        "optimistic_selection": False,
        "uses_lump_sum_rebate": False,
        "budget_balance_rule": "strict_team_budget_balance",
        "required_perms": ("autonomous", "leader_commitment", "leader_anticipates", "budget_expansion_authority", "internal_pricing_authority", "budget_balanced_transfer_rule"),
    },
    "1D_Tau_Unique": {
        "family": "Stackelberg-GNE",
        "solver_group": "pricing_1d_2d",
        "decentralized": True,
        "needs_subgame": True,
        "optimistic_selection": False,
        "uses_lump_sum_rebate": False,
        "budget_balance_rule": "strict_team_budget_balance",
        "required_perms": ("autonomous", "leader_commitment", "leader_anticipates", "budget_expansion_authority", "internal_pricing_authority", "budget_balanced_transfer_rule"),
    },
    # 2D Anonymous Linear Pricing (tau, sigma) + SymLP Safe Unique Center (4 — Strict BB)
    "2D_TauSigma_Opt": {
        "family": "Stackelberg-GNE",
        "solver_group": "pricing_1d_2d",
        "decentralized": True,
        "needs_subgame": True,
        "optimistic_selection": True,
        "uses_lump_sum_rebate": False,
        "budget_balance_rule": "strict_team_budget_balance",
        "required_perms": ("autonomous", "leader_commitment", "leader_anticipates", "budget_expansion_authority", "internal_pricing_authority", "budget_balanced_transfer_rule", "focal_equilibrium_coordination"),
    },
    "2D_TauSigma_Pess": {
        "family": "Stackelberg-GNE",
        "solver_group": "pricing_1d_2d",
        "decentralized": True,
        "needs_subgame": True,
        "optimistic_selection": False,
        "uses_lump_sum_rebate": False,
        "budget_balance_rule": "strict_team_budget_balance",
        "required_perms": ("autonomous", "leader_commitment", "leader_anticipates", "budget_expansion_authority", "internal_pricing_authority", "budget_balanced_transfer_rule"),
    },
    "2D_TauSigma_Unique": {
        "family": "Stackelberg-GNE",
        "solver_group": "pricing_1d_2d",
        "decentralized": True,
        "needs_subgame": True,
        "optimistic_selection": False,
        "uses_lump_sum_rebate": False,
        "budget_balance_rule": "strict_team_budget_balance",
        "required_perms": ("autonomous", "leader_commitment", "leader_anticipates", "budget_expansion_authority", "internal_pricing_authority", "budget_balanced_transfer_rule"),
    },
    "2D_TauSigma_Unique_IR": {
        "family": "Stackelberg-GNE",
        "solver_group": "pricing_1d_2d",
        "decentralized": True,
        "needs_subgame": True,
        "optimistic_selection": False,
        "uses_lump_sum_rebate": True,
        "budget_balance_rule": "strict_team_budget_balance",
        "required_perms": ("autonomous", "leader_commitment", "leader_anticipates", "budget_expansion_authority", "internal_pricing_authority", "budget_balanced_transfer_rule", "lump_sum_rebate_authority"),
    },
    # Pure-Administrative Named Quota Baselines (2 — V12-S1; ZERO pricing/transfer authority required!)
    "NamedQuota_Only": {
        "family": "Stackelberg-GNE",
        "solver_group": "named_quota",
        "decentralized": True,
        "needs_subgame": True,
        "optimistic_selection": False,
        "uses_lump_sum_rebate": False,
        "budget_balance_rule": "zero_transfer_administrative",
        "required_perms": ("autonomous", "leader_commitment", "leader_anticipates", "budget_expansion_authority", "quota_allocation_authority"),
    },
    "NamedQuota_Plus_AdminBan": {
        "family": "Stackelberg-GNE",
        "solver_group": "named_quota",
        "decentralized": True,
        "needs_subgame": True,
        "optimistic_selection": False,
        "uses_lump_sum_rebate": False,
        "budget_balance_rule": "zero_transfer_administrative",
        "required_perms": ("autonomous", "leader_commitment", "leader_anticipates", "budget_expansion_authority", "quota_allocation_authority", "priority_ban_authority"),
    },
    # Hybrid Named Quota Allocation + Personalized Deterrence Taxes (4 Strict BB + 1 Weak BB = 5)
    "NamedQuota_PersTax_NonNegTau": {
        "family": "Stackelberg-GNE",
        "solver_group": "named_quota",
        "decentralized": True,
        "needs_subgame": True,
        "optimistic_selection": False,
        "uses_lump_sum_rebate": False,
        "budget_balance_rule": "strict_team_budget_balance",
        "required_perms": ("autonomous", "leader_commitment", "leader_anticipates", "budget_expansion_authority", "quota_allocation_authority", "personalized_pricing_authority", "budget_balanced_transfer_rule"),
    },
    "NamedQuota_PersTax_NonNegTau_IR": {
        "family": "Stackelberg-GNE",
        "solver_group": "named_quota",
        "decentralized": True,
        "needs_subgame": True,
        "optimistic_selection": False,
        "uses_lump_sum_rebate": True,
        "budget_balance_rule": "strict_team_budget_balance",
        "required_perms": ("autonomous", "leader_commitment", "leader_anticipates", "budget_expansion_authority", "quota_allocation_authority", "personalized_pricing_authority", "budget_balanced_transfer_rule", "lump_sum_rebate_authority"),
    },
    "NamedQuota_PersTax_NonNegTau_WBB_IR": {
        "family": "Stackelberg-GNE",
        "solver_group": "named_quota",
        "decentralized": True,
        "needs_subgame": True,
        "optimistic_selection": False,
        "uses_lump_sum_rebate": True,
        "budget_balance_rule": "weak_budget_balance_team_to_leader_cost_sharing",
        "required_perms": ("autonomous", "leader_commitment", "leader_anticipates", "budget_expansion_authority", "quota_allocation_authority", "personalized_pricing_authority", "weak_budget_balance_cost_sharing_authority", "lump_sum_rebate_authority"),
    },
    "NamedQuota_PersTax_Unconstrained": {
        "family": "Stackelberg-GNE",
        "solver_group": "named_quota",
        "decentralized": True,
        "needs_subgame": True,
        "optimistic_selection": False,
        "uses_lump_sum_rebate": False,
        "budget_balance_rule": "strict_team_budget_balance",
        "required_perms": ("autonomous", "leader_commitment", "leader_anticipates", "budget_expansion_authority", "quota_allocation_authority", "personalized_pricing_authority", "budget_balanced_transfer_rule"),
    },
    "NamedQuota_PersTax_Unconstrained_IR": {
        "family": "Stackelberg-GNE",
        "solver_group": "named_quota",
        "decentralized": True,
        "needs_subgame": True,
        "optimistic_selection": False,
        "uses_lump_sum_rebate": True,
        "budget_balance_rule": "strict_team_budget_balance",
        "required_perms": ("autonomous", "leader_commitment", "leader_anticipates", "budget_expansion_authority", "quota_allocation_authority", "personalized_pricing_authority", "budget_balanced_transfer_rule", "lump_sum_rebate_authority"),
    },
    # ------------------------------------------------------------------
    # v1.4 additions (CROSS_MODEL_OPUS_REVIEW.md X-S3, X-M1). 29 -> 33 real mechanisms.
    # ------------------------------------------------------------------
    "NamedModeCap": {
        "family": "Stackelberg-GNE",
        "solver_group": "named_quota",
        "decentralized": True,
        "needs_subgame": True,
        "optimistic_selection": False,
        "uses_lump_sum_rebate": False,
        "budget_balance_rule": "zero_transfer_administrative",
        "required_perms": ("autonomous", "leader_commitment", "leader_anticipates", "budget_expansion_authority", "quota_allocation_authority", "priority_ban_authority"),
    },
    "Focal_AdminBan_Opt": {
        "family": "Stackelberg-GNE",
        "solver_group": "gne_baselines",
        "decentralized": True,
        "needs_subgame": True,
        "optimistic_selection": False,
        "uses_lump_sum_rebate": False,
        "budget_balance_rule": "none",
        "required_perms": ("autonomous", "leader_commitment", "leader_anticipates", "budget_expansion_authority", "priority_ban_authority", "focal_equilibrium_coordination"),
    },
    "Focal_Untolled_Stack_Opt": {
        "family": "Stackelberg-GNE",
        "solver_group": "gne_baselines",
        "decentralized": True,
        "needs_subgame": True,
        "optimistic_selection": False,
        "uses_lump_sum_rebate": False,
        "budget_balance_rule": "none",
        "required_perms": ("autonomous", "leader_commitment", "leader_anticipates", "budget_expansion_authority", "focal_equilibrium_coordination"),
    },
    "Focal_FirstBest": {
        "family": "Stackelberg-GNE",
        "solver_group": "gne_baselines",
        "decentralized": True,
        "needs_subgame": True,
        "optimistic_selection": False,
        "uses_lump_sum_rebate": False,
        "budget_balance_rule": "none",
        "required_perms": ("autonomous", "leader_commitment", "leader_anticipates", "budget_expansion_authority", "focal_equilibrium_coordination"),
    },
}

REAL_MECHANISM_NAMES = tuple(MECHANISM_SPECS.keys())
DECENTRALIZED_MECHANISMS = frozenset(m for m, sp in MECHANISM_SPECS.items() if sp["decentralized"])
CENTRALIZED_MECHANISMS = frozenset(m for m, sp in MECHANISM_SPECS.items() if not sp["decentralized"])


def assert_rebate_permission_compliance(decisions_dict: dict) -> None:
    """
    Hard runtime guard:
      1. ANY mechanism without lump_sum_rebate_authority MUST have all zero offsets and zero leader offset.
      2. Strict BB IR mechanisms MUST NEVER collect positive net cash from teams to Leader (sum(offsets) <= 0).
      3. Weak BB IR mechanisms MUST satisfy exact closed-system balance sum(offsets) + leader_lump_sum_offset == 0.
    """
    for m_name, sol in decisions_dict.items():
        if m_name not in MECHANISM_SPECS or sol is None or sol.get("status") != "OK":
            continue
        spec = MECHANISM_SPECS[m_name]
        offsets = [F(v) for v in sol.get("lump_sum_offsets", [])]
        s_leader = F(sol.get("leader_lump_sum_offset", 0))
        if not spec["uses_lump_sum_rebate"]:
            if any(v != 0 for v in offsets) or s_leader != 0:
                raise AssertionError(
                    f"Rebate-authority bypass detected: non-IR mechanism {m_name} has nonzero offsets={offsets}, s_L={s_leader}"
                )
        elif spec["budget_balance_rule"] == "strict_team_budget_balance":
            if sum(offsets, F(0)) > 0:
                raise AssertionError(
                    f"Strict BB violation: {m_name} collected net positive team cash {sum(offsets, F(0))} to Leader!"
                )
        elif spec["budget_balance_rule"] == "weak_budget_balance_team_to_leader_cost_sharing":
            if sum(offsets, F(0)) + s_leader != 0:
                raise AssertionError(
                    f"Weak BB closed-system violation on {m_name}: sum(s_i)={sum(offsets, F(0))}, s_L={s_leader}"
                )


def make_evidence_item(predicate: str, supports_true: bool, level: int, scope: str = "system_stage",
                       observed_at: int = -3, available_at: int = -2,
                       provenance: str = "v1.3_signed_governance_charter") -> dict:
    if type(supports_true) is not bool or level not in (0, 1, 2, 3):
        raise ValueError(f"Invalid EACGR evidence item: predicate={predicate}, supports_true={supports_true}, level={level}")
    return {
        "predicate": predicate,
        "supports_true": supports_true,
        "level": int(level),
        "scope": scope,
        "observed_at": observed_at,
        "available_at": available_at,
        "provenance": provenance,
    }


def build_stage_profile(
    predicates: dict,
    permissions: dict,
    scope: str = "system_stage",
    team_count: int = 3,
    extra_items=None,
    technical_ready: bool = True,
) -> dict:
    items = [make_evidence_item(k, val[0], val[1], scope=scope) for k, val in predicates.items()]
    if extra_items:
        items.extend(extra_items)
    perms = dict(permissions)
    perms.setdefault("owned_variables", [[f"x{i + 1}"] for i in range(team_count)])
    perms.setdefault("shared_information", True)
    return {
        "items": items,
        "permissions": perms,
        "technical_ready": bool(technical_ready),
    }


def _combine_status(s1: str, s2: str) -> str:
    return s1 if STATUS_SEVERITY[s1] >= STATUS_SEVERITY[s2] else s2


def evaluate_family_gamma(stage_profile: dict, family: str, scope: str = "system_stage", cutoff: float = 0.0) -> dict:
    mod, _ = load_eacgr_kernel()
    if family not in mod.CONTRACTS:
        raise ValueError(f"Unknown EACGR v1.2.1 family: {family}")

    ev_items = []
    ignored = []
    for entry in stage_profile["items"]:
        if entry["scope"] != scope or entry["available_at"] > cutoff or entry["observed_at"] > entry["available_at"]:
            ignored.append(entry)
            continue
        if type(entry["supports_true"]) is not bool or entry["level"] not in (0, 1, 2, 3):
            raise ValueError(f"Malformed evidence item: {entry}")
        ev_items.append(mod.EvidenceItem(entry["predicate"], entry["supports_true"], entry["level"], entry["provenance"], scope))

    contract = mod.CONTRACTS[family]
    gamma = mod.gamma_status(ev_items, contract)
    reqs = {**contract.guards, **contract.obligations}
    per_req = {
        q: {
            "required": req,
            "state": mod.state(ev_items, q, contract.thresholds[q]),
            "classification": mod.classify_requirement(ev_items, q, req, contract.thresholds[q]),
        }
        for q, req in reqs.items()
    }
    return {
        "family": family,
        "scope": scope,
        "gamma": gamma,
        "weakening_target": contract.weakening,
        "per_requirement": per_req,
        "ignored_count": len(ignored),
    }


def evaluate_mechanism_gate(charter: dict, mechanism: str, team_count: int = 3) -> dict:
    if mechanism not in MECHANISM_SPECS:
        raise ValueError(f"Unknown v1.3 real mechanism: {mechanism}")
    spec = MECHANISM_SPECS[mechanism]
    family = spec["family"]
    sys_prof = charter["system_stage"]
    cutoff = -0.5 if spec["needs_subgame"] or ("budget_expansion_authority" in spec["required_perms"]) else 0.0

    sys_eval = evaluate_family_gamma(sys_prof, family, scope="system_stage", cutoff=cutoff)
    gamma_overall = sys_eval["gamma"]
    weakening_target = sys_eval["weakening_target"]
    sub_eval = None

    if spec["needs_subgame"]:
        sub_prof = charter.get("follower_subgame_given_uL")
        if sub_prof is None:
            sub_eval = {"family": "GNE", "scope": "follower_subgame_given_uL", "gamma": "Abstain", "reason": "missing_subgame_profile"}
            gamma_overall = _combine_status(gamma_overall, "Abstain")
        else:
            sub_eval = evaluate_family_gamma(sub_prof, "GNE", scope="follower_subgame_given_uL", cutoff=0.0)
            gamma_overall = _combine_status(gamma_overall, sub_eval["gamma"])

    perms = sys_prof["permissions"]
    expected_owned = [[f"x{i + 1}"] for i in range(team_count)]
    missing_perms = []
    for pkey in spec["required_perms"]:
        if not bool(perms.get(pkey, False)):
            missing_perms.append(pkey)
    if perms.get("owned_variables") != expected_owned:
        missing_perms.append("owned_variables_mismatch")
    if family != "Info-aware" and not bool(perms.get("shared_information", False)):
        missing_perms.append("shared_information")

    p_m = len(missing_perms) == 0
    t_m = sys_prof.get("technical_ready") is True

    if gamma_overall == "Abstain":
        status = "Abstain"
        reason = "semantic_conflict_or_unresolved_without_weakening"
    elif gamma_overall == "Prohibited":
        status = "Prohibited"
        reason = "semantic_guard_refuted"
    elif not p_m or not t_m:
        status = "Prohibited"
        reason = "permission_denied:" + ",".join(missing_perms) if not p_m else "technical_not_ready"
    elif gamma_overall == "Conditional":
        status = "Conditional"
        reason = "unresolved_with_declared_safe_weakening"
    else:
        status = "Admissible"
        reason = "full_semantic_and_operational_admission"

    return {
        "mechanism": mechanism,
        "family": family,
        "solver_group": spec["solver_group"],
        "budget_balance_rule": spec["budget_balance_rule"],
        "status": status,
        "gamma_system": sys_eval["gamma"],
        "gamma_subgame": None if sub_eval is None else sub_eval["gamma"],
        "gamma_combined": gamma_overall,
        "P_M": p_m,
        "T_M": t_m,
        "missing_permissions": missing_perms,
        "optimistic_selection": spec["optimistic_selection"],
        "uses_lump_sum_rebate": spec["uses_lump_sum_rebate"],
        "weakening_target": weakening_target,
        "reason": reason,
        "system_detail": sys_eval,
        "subgame_detail": sub_eval,
    }


def evaluate_all_eight_families(charter: dict) -> dict:
    sys_prof = charter["system_stage"]
    return {fam: evaluate_family_gamma(sys_prof, fam, scope="system_stage", cutoff=0.0) for fam in ALL_EIGHT_EACGR_FAMILIES}


def canonical_governance_charters(team_count: int = 3) -> dict:
    """
    6 canonical operational governance charters for v1.3:
      - C1_Centralized_Mandate: central planner owns all decisions (0 Abstain across all 29 mechanisms).
      - C2_Autonomous_Pricing_NoFocal: anonymous Strict BB 2D pricing + priority ban; NO named quota / NO personalized pricing / NO WBB.
      - C3_Autonomous_NamedQuota_PersTax: autonomous teams + named quota + personalized Strict BB tax (sum_i t_i == 0);
        explicitly PROHIBITS WBB team-to-Leader cost-sharing (`weak_budget_balance_cost_sharing_authority=False`).
      - C3b_Autonomous_NamedQuota_WBB: extends C3 with explicit `weak_budget_balance_cost_sharing_authority=True`
        authorizing closed-system team-to-Leader expansion cost-sharing (`NamedQuota_PersTax_NonNegTau_WBB_IR`).
      - C4_WeakEvidence_Conditional: weak L1 support on S with C=False (0 coupled mechanisms admitted; kernel NE -> Conditional).
      - C5_ConflictingEvidence_Abstain: L3 counter-evidence on I_DECL -> Abstain across ALL 29 mechanisms.
    """
    subgame_gne = build_stage_profile(
        predicates={"D": (True, 3), "R": (True, 3), "S": (True, 3), "C": (True, 3), "H": (False, 3), "I_DECL": (True, 2)},
        permissions={"autonomous": True},
        scope="follower_subgame_given_uL",
        team_count=team_count,
    )

    subgame_centralized_refuted = build_stage_profile(
        predicates={"D": (False, 3), "R": (False, 3), "S": (False, 3), "C": (True, 2), "H": (False, 3), "I_DECL": (True, 2)},
        permissions={"autonomous": False},
        scope="follower_subgame_given_uL",
        team_count=team_count,
    )

    c1 = {
        "charter_id": "C1_Centralized_Mandate",
        "description": "Central PMO mandate; teams lack unilateral autonomous strategic control at both system and subgame stages (D=R=S=False at L3).",
        "system_stage": build_stage_profile(
            predicates={"D": (False, 3), "R": (False, 3), "S": (False, 3), "C": (True, 2), "H": (False, 3), "I_DECL": (True, 2)},
            permissions={
                "central_mandate": True,
                "budget_expansion_authority": True,
                "online_rescheduling_authority": True,
                "autonomous": False,
                "focal_equilibrium_coordination": False,
            },
            team_count=team_count,
        ),
        "follower_subgame_given_uL": subgame_centralized_refuted,
    }

    c2 = {
        "charter_id": "C2_Autonomous_Pricing_NoFocal",
        "description": "Autonomous teams + anonymous Strict BB 2D pricing + priority ban; NO central mandate, NO focal coordination, NO named quota, NO personalized pricing, NO WBB cost-sharing.",
        "system_stage": build_stage_profile(
            predicates={"D": (True, 3), "R": (True, 3), "S": (True, 3), "C": (True, 3), "H": (True, 3), "I_DECL": (True, 2)},
            permissions={
                "central_mandate": False,
                "autonomous": True,
                "leader_commitment": True,
                "leader_anticipates": True,
                "budget_expansion_authority": True,
                "internal_pricing_authority": True,
                "personalized_pricing_authority": False,
                "budget_balanced_transfer_rule": True,
                "weak_budget_balance_cost_sharing_authority": False,
                "priority_ban_authority": True,
                "lump_sum_rebate_authority": True,
                "quota_allocation_authority": False,
                "focal_equilibrium_coordination": False,
                "approximate_equilibrium_tolerance_charter": False,
            },
            team_count=team_count,
        ),
        "follower_subgame_given_uL": subgame_gne,
    }

    c3_perms = {
        "central_mandate": False,
        "autonomous": True,
        "leader_commitment": True,
        "leader_anticipates": True,
        "budget_expansion_authority": True,
        "internal_pricing_authority": True,
        "personalized_pricing_authority": True,
        "budget_balanced_transfer_rule": True,
        "weak_budget_balance_cost_sharing_authority": False,
        "quota_allocation_authority": True,
        "lump_sum_rebate_authority": True,
        "priority_ban_authority": True,
        "focal_equilibrium_coordination": False,
        "approximate_equilibrium_tolerance_charter": True,
    }

    c3 = {
        "charter_id": "C3_Autonomous_NamedQuota_PersTax",
        "description": "Autonomous teams + Leader authorized for named quota caps & personalized Strict BB taxes (sum_i t_i == 0) + team-BB rebates; WBB team-to-Leader cost-sharing PROHIBITED.",
        "system_stage": build_stage_profile(
            predicates={"D": (True, 3), "R": (True, 3), "S": (True, 3), "C": (True, 3), "H": (True, 3), "I_DECL": (True, 2)},
            permissions=c3_perms,
            team_count=team_count,
        ),
        "follower_subgame_given_uL": subgame_gne,
    }

    # v1.4 X-M1: permission-monotone variant of C3. Granting the STRONGER named-quota allocation
    # authority while forbidding the WEAKER focal-recommendation authority is non-monotone; C3m grants both.
    c3m_perms = dict(c3_perms)
    c3m_perms["focal_equilibrium_coordination"] = True
    c3m = {
        "charter_id": "C3m_Autonomous_NamedQuota_MonotoneFocal",
        "description": "v1.4 permission-monotone C3: named quota caps + personalized Strict BB taxes + focal equilibrium recommendation (weaker authority implied by quota allocation).",
        "system_stage": build_stage_profile(
            predicates={"D": (True, 3), "R": (True, 3), "S": (True, 3), "C": (True, 3), "H": (True, 3), "I_DECL": (True, 2)},
            permissions=c3m_perms,
            team_count=team_count,
        ),
        "follower_subgame_given_uL": subgame_gne,
    }

    c3b_perms = dict(c3_perms)
    c3b_perms["weak_budget_balance_cost_sharing_authority"] = True
    c3b = {
        "charter_id": "C3b_Autonomous_NamedQuota_WBB",
        "description": "Extends C3 with explicit Weak Budget Balance cost-sharing authority (sum_i s_i + s_L == 0) allowing teams to reimburse Leader expansion fee from physical surplus.",
        "system_stage": build_stage_profile(
            predicates={"D": (True, 3), "R": (True, 3), "S": (True, 3), "C": (True, 3), "H": (True, 3), "I_DECL": (True, 2)},
            permissions=c3b_perms,
            team_count=team_count,
        ),
        "follower_subgame_given_uL": subgame_gne,
    }

    c4 = {
        "charter_id": "C4_WeakEvidence_Conditional",
        "description": "Uncoupled autonomous teams with weak L1 support on strategic-response guard S (0 coupled scheduling mechanisms admitted; kernel-level NE family returns Conditional).",
        "system_stage": build_stage_profile(
            predicates={"D": (True, 3), "R": (True, 3), "S": (True, 1), "C": (False, 2), "H": (False, 3), "I_DECL": (True, 2)},
            permissions={
                "central_mandate": False,
                "autonomous": True,
                "focal_equilibrium_coordination": False,
            },
            team_count=team_count,
        ),
    }

    c5 = {
        "charter_id": "C5_ConflictingEvidence_Abstain",
        "description": "Conflicting L3 evidence on I_DECL (complete-info declaration contested without retraction) -> triggers EACGR Abstain on ALL mechanisms & families.",
        "system_stage": build_stage_profile(
            predicates={"D": (True, 3), "R": (True, 3), "S": (True, 3), "C": (True, 3), "H": (True, 3), "I_DECL": (True, 3)},
            permissions={
                "central_mandate": False,
                "autonomous": True,
                "leader_commitment": True,
                "leader_anticipates": True,
                "budget_expansion_authority": True,
                "internal_pricing_authority": True,
                "personalized_pricing_authority": True,
                "budget_balanced_transfer_rule": True,
                "weak_budget_balance_cost_sharing_authority": True,
                "quota_allocation_authority": True,
                "lump_sum_rebate_authority": True,
                "focal_equilibrium_coordination": True,
            },
            extra_items=[
                make_evidence_item(
                    "I_DECL",
                    False,
                    3,
                    scope="system_stage",
                    provenance="contested_audit_counterevidence: undeclared private side-channel",
                )
            ],
            team_count=team_count,
        ),
        "follower_subgame_given_uL": subgame_gne,
    }

    return {
        "C1_Centralized_Mandate": c1,
        "C2_Autonomous_Pricing_NoFocal": c2,
        "C3_Autonomous_NamedQuota_PersTax": c3,
        "C3b_Autonomous_NamedQuota_WBB": c3b,
        "C3m_Autonomous_NamedQuota_MonotoneFocal": c3m,
        "C4_WeakEvidence_Conditional": c4,
        "C5_ConflictingEvidence_Abstain": c5,
    }


def filter_mechanisms_4valued(charter: dict, mechanisms=None, team_count: int = 3) -> dict:
    """Partition REAL mechanisms into exact 4-valued EACGR buckets (ZERO dummy inflation!)."""
    mech_list = list(REAL_MECHANISM_NAMES) if mechanisms is None else list(mechanisms)
    details = {m: evaluate_mechanism_gate(charter, m, team_count=team_count) for m in mech_list}
    buckets = {"Admissible": [], "Conditional": [], "Prohibited": [], "Abstain": []}
    for m in mech_list:
        buckets[details[m]["status"]].append(m)
    return {
        "charter_id": charter.get("charter_id", "custom"),
        "Admissible": buckets["Admissible"],
        "Conditional": buckets["Conditional"],
        "Prohibited": buckets["Prohibited"],
        "Abstain": buckets["Abstain"],
        "counts": {k: len(v) for k, v in buckets.items()},
        "details": details,
    }


def plan_governed_solver_groups(charter: dict, team_count: int = 3, mechanisms=None) -> dict:
    """
    Live Pre-Solver EACGR Gate:
    Executes BEFORE solver invocation and decides which solver groups are permitted to run.
    Blocked mechanisms (Prohibited / Abstain) are NEVER invoked in governed operational mode.
    """
    filt = filter_mechanisms_4valued(charter, mechanisms=mechanisms, team_count=team_count)
    allowed = list(filt["Admissible"]) + list(filt["Conditional"])
    blocked = list(filt["Prohibited"]) + list(filt["Abstain"])
    allowed_groups = {MECHANISM_SPECS[m]["solver_group"] for m in allowed}
    return {
        "charter_id": filt["charter_id"],
        "team_count": int(team_count),
        "allowed_mechanisms": allowed,
        "blocked_mechanisms": blocked,
        "counts": filt["counts"],
        "solver_groups": {
            "run_centralized": "centralized" in allowed_groups,
            "run_gne_baselines": "gne_baselines" in allowed_groups,
            "run_pricing_1d_2d": "pricing_1d_2d" in allowed_groups,
            "run_named_quota": "named_quota" in allowed_groups,
            "run_b6b2": "b6b2" in allowed_groups,
        },
        "details": filt["details"],
    }


def export_kernel_8family_conformance(team_count: int = 3) -> dict:
    """
    Separate kernel-level 8-family conformance receipt (90/90 vendor checks + abstract 8-family audit
    across C1..C5 & C3b showing NE -> Conditional on C4 WITHOUT inserting dummy mechanisms into MECHANISM_SPECS).
    """
    _, conf = load_eacgr_kernel()
    charters = canonical_governance_charters(team_count=team_count)
    by_charter = {}
    for cid, ch in charters.items():
        fam8 = evaluate_all_eight_families(ch)
        by_charter[cid] = {fam: fam8[fam]["gamma"] for fam in ALL_EIGHT_EACGR_FAMILIES}
    return {
        "vendor_kernel_sha256": conf["sha256"],
        "vendor_conformance_passed": conf["passed_checks"],
        "vendor_conformance_total": conf["total_checks"],
        "real_implemented_mechanisms_count": len(REAL_MECHANISM_NAMES),
        "dummy_mechanisms_count": 0,
        "abstract_8family_gamma_by_charter": by_charter,
        "note": (
            "All 29 real mechanisms in v1.3 have coupled multi-skill feasibility (A3.2, C=True) and belong to "
            "Centralized / GNE / Stackelberg-GNE, hence exercise Admissible / Prohibited / Abstain (Conditional=0 "
            "on real coupled mechanisms). Abstract 8-family kernel conformance confirms official EACGR v1.2.1 "
            "supports all 4 statuses including NE -> Conditional under C4 without inflating the mechanism catalog."
        ),
    }
