# Risk-Aware Software Project Scheduling under Uncertainty

> **Vietnamese Thesis Title:** *Lập lịch dự án phần mềm có xét rủi ro dưới bất định: Khung lý thuyết trò chơi phân cấp dựa trên bằng chứng và cơ chế giới hạn năng lực theo đội*
>
> **Author:** Đặng Thanh Long (`11236145`, CNTT65C) — **Advisor:** TS. Nguyễn Ngọc Tuấn
>
> **Institution:** Faculty of Information Technology (FIT), School of Technology, National Economics University (NEU), Hanoi, Vietnam (Academic Term `2026-2027.1`).

[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B%20(tested%203.14)-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

This repository is the standardized, self-contained release of the final research codebase (`v1.4` + `v1_4_remediation` + `v1_4_addendum`) accompanying the undergraduate thesis above. All solver implementations, exact rational risk evaluations (`fractions.Fraction`), statistical inference scripts, pre-extracted leak-free datasets, frozen experiment tables, and final vector figures are included without altering any algorithmic logic from the frozen thesis build.

---

## 1. Research Overview

When autonomous software development teams share a finite pool of risk-mitigation capacity under schedule-overrun uncertainty, anonymous linear priority/capacity pricing can induce **multi-equilibrium coordination failures** (Propositions **P1–P2**). This codebase implements and evaluates:

- **Exact coherent risk modeling (`Mean + λ·CVaR_0.9`)** using exact rational arithmetic (`fractions.Fraction`) to avoid floating-point equilibrium tie flips.
- **Strict physical separation between decision inputs (`1H`) and held-out evaluation truth (`2H`)** across `data/` and `data/evaluator_only/`.
- **Mechanism families:**
  - Proposed **Named Mode Cap (`NamedModeCap` / `NMC`, Algorithm 3.1)**, `NamedQuota_Plus_AdminBan`, `NamedQuota_Only`, and team-specific linear pricing (`PersTax`, WBB static rebates).
  - Anonymous `1D` / `2D` Chebyshev LP pricing (`solver_2d_chebyshev.py`) and optimistic focal-point variants (`Focal-*`).
  - Trivial and external baselines (`B0_Det_MSRCPSP`, `B6a_CCPM_RSEM`, `B6b1_Proactive_SAA`, `B6b2_Reactive_SAA_S1`, `AdminBan`, `Untolled_Stack`), reporting both pessimistic (`Pess`) and optimistic (`Opt`) equilibrium branches, Individual Rationality (`TeamHarm`, `LeaderHarm`, `Joint IR`), and both Value-of-Information metrics (`GrossVOI_cond`, `GrossVOI_mix`).
- **Benchmarks & Empirical Tracks:**
  - **Track B Confirmatory (`F150`):** 150 pre-registered fresh MSLIB1–4 instances (`0` precedence-graph hash overlap with the development set; see `docs/PREREGISTRATION_V14.md` and `docs/prereg_seal.json`), evaluated under `Tight` and `Calibrated` regimes for $\lambda \in \{0, 1/4\}$ with 24 pre-registered tests (Wilcoxon, TOST, Holm at $\alpha_{\text{FW}} = 0.01$).
  - **Track B Exploratory (`Core-30` & `Holdout Set1_15..28`):** 14 synthetic `MSLIB Set1` + 16 empirical software `MSLIB Set5` instances (5 network clusters; construction instances `Set5_{4,5,6}` permanently excluded).
  - **Track A Feasibility Case Study (`TAWOS`):** Anti-leakage *Option A* extraction from 39 Jira repositories in `TAWOS.sql` (exact sweep-line WIP integral, Kahn DAG check, Hierarchical Bayes rolling-origin calibration; `16` eligible 2H sprints from `3` project clusters — reported transparently as an exploratory feasibility study).

---

## 2. Repository Structure (Mapped to Thesis Appendix B, Table B.2)

```text
risk-aware-software-scheduling/
├── config.json                     # Frozen v1.4 experiment configuration & seeds
├── pyproject.toml                  # PEP 621 metadata & pytest configuration
├── requirements.txt                # Core & dev Python dependencies
├── MANIFEST_SHA256.json            # SHA-256 technical integrity manifest
├── CITATION.cff                    # Citation metadata
├── LICENSE                         # MIT License (code); third-party data noted
│
├── src/                            # Core solvers, adapters, evaluator & EACGR gate
│   ├── common_v13.py               # Exact Fraction Mean+λ·CVaR, deterministic seeds, path resolvers
│   ├── mslib_clean_adapter.py      # MSLIB v2.2 parser, Kahn DAG, 100% skill-cluster partition, SGS
│   ├── tawos_tier1_pipeline.py     # TAWOS Option A extractor, sweep-line WIP, Hierarchical Bayes
│   ├── evaluator_v13.py            # Out-of-sample 2H evaluator (Pess/Opt, Regret, IR, VOI)
│   ├── baselines_external.py       # B0, B6a, B6b1, B6b2, AdminBan, Untolled baselines
│   ├── solver_2d_chebyshev.py      # 1D/2D symmetric LP, Shapely trust-region Chebyshev, Focal-*
│   ├── solver_named_quota.py       # Proposed NamedModeCap (Algorithm 3.1), PersTax, WBB rebates
│   └── eacgr_live_gate.py          # Reference EACGR authority-conformance gate
│
├── tools/                          # Experiment runners & confirmatory statistical pipelines
│   ├── draw_fresh_holdout.py       # Pre-registered F150 fresh holdout sampler (0 graph overlap)
│   ├── run_track_a_tawos.py        # Track A empirical feasibility runner (TAWOS)
│   ├── run_track_b_mslib.py        # Track B MSLIB runner (Core-30, Set1_15..28, F150)
│   ├── run_sensitivity_pack.py     # S1 risk sweeps, S3 construct validity grid, X2 Bayes VOI
│   ├── verify_propositions.py      # Computational verification of Propositions P1–P5
│   ├── analyze_v14_confirmatory.py # 24 confirmatory tests (Wilcoxon, TOST, Holm α_FW=0.01)
│   ├── reanalysis_v13_tables.py    # Cluster-level REML, TOST, and Holm re-analysis (R1–R3)
│   ├── summarize_v14_evidence.py   # Aggregated evidence ledger generator
│   ├── tawos_census.py             # 39-project TAWOS Option A eligibility census
│   ├── job_queue.py                # Deterministic multi-worker queue helper
│   └── verify_manifest.py          # SHA-256 package integrity verifier
│
├── addendum/                       # Reproducible exploratory addendum (from v1_4_addendum)
│   ├── README.md                   # Provenance, runtimes, parity check & technical notes
│   ├── addendum_voi_rosen_softcap.py  # Rosen vGNE/Soft-Cap counterfactuals, 2-ch VOI (74.1%), S3 min-eps
│   ├── addendum_ir_ref_ablation.py # IR reference ablation (a_pess vs a_opt)
│   ├── run_addendum.py             # Subprocess timeout runner
│   └── tables/                     # Precomputed addendum CSV/JSON/TXT outputs
│
├── remediation/                    # Full F150 & Core-30 IR/VOI recovery (from v1_4_remediation)
│   ├── recover_missing_ir_voi_fresh150.py
│   └── tables/                     # remed_01_fresh150_ir_voi_*.csv, core30, parity receipt
│
├── tests/                          # Automated invariant & smoke test suite (29 pytest tests)
│   ├── test_v13_invariants.py      # 24 core invariants (P1 equivariance, 1H/2H split, EACGR, MSLIB)
│   ├── test_v14_additions.py       # 5 v1.4 invariants (VOI(1/2)=0, NMC, Bayes VOI)
│   ├── run_pytest_v14.py           # Standard pytest entrypoint
│   ├── smoke_v14_one_project.py    # Single-project Track B regression probe
│   ├── smoke_v14_bayes_voi.py      # Single-project Bayes-consistent VOI smoke test
│   └── smoke_v14_risk_construct.py # Single-project S1/S3 risk construct smoke test
│
├── data/                           # Clean pre-extracted datasets (physically separated 1H vs 2H)
│   ├── fresh_holdout_spec.json     # Frozen F150 + 80 holdout manifest
│   ├── mslib_decision_inputs.jsonl # Core-30 decision inputs (no held-out truth)
│   ├── tawos_decision_inputs.jsonl # Sanitized Option A TAWOS decision inputs
│   ├── tawos_empirical_risk_bridge.json
│   ├── tawos_option_b_empirical_risk_bridge.json
│   ├── tawos_option_b_sensitivity_inputs.jsonl
│   ├── tawos_sprint_metadata.json
│   ├── track_a_sprint_decision_inputs.jsonl
│   ├── evaluator_only/             # Physically isolated 2H evaluation truth (6 files)
│   └── raw/README.md               # Official upstream download & checksum instructions
│
├── tables/                         # Frozen v1.4 experiment tables (72 CSV/JSON files)
│   └── legacy_v13_ref/             # v1.3 reference tables (scalability k=2..5, sens_01..07, reanalysis inputs)
│
├── figures/                        # Final 8 publication vector SVG + 300-DPI PNG figures
├── vendor/eacgr_1_2_1/             # Vendored MIT-licensed EACGR v1.2.1 reference kernel (SHA-256 verified)
└── docs/                           # Frozen preregistration, contracts, proofs & technical reports
```

---

## 3. Quickstart & Environment Setup

Tested on **Python 3.14** (compatible with Python `>= 3.11`) on Windows/Linux/macOS with zero bytecode pollution (`PYTHONDONTWRITEBYTECODE=1`).

```bash
# 1. Create and activate a virtual environment
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Verify package integrity (SHA-256 check)
PYTHONDONTWRITEBYTECODE=1 python -B tools/verify_manifest.py

# 4. Run the automated invariant test suite (29 tests)
PYTHONDONTWRITEBYTECODE=1 python -B tests/run_pytest_v14.py
```

> **Raw dataset note:** Pre-extracted clean datasets (`data/`, 9.3 MB) and all frozen result tables (`tables/`, `remediation/tables/`, `addendum/tables/`) are already bundled so you can immediately run confirmatory analysis, addendum scripts, smoke tests, and non-raw-zip unit tests (`16` tests pass out of the box; `13` MSLIB-archive tests skip cleanly until raw zips are present). To re-run all `29/29` tests or full `Track B F150` / `TAWOS.sql` re-extraction from scratch, follow [`data/raw/README.md`](data/raw/README.md) and set `MSLIB_DIR` / `TAWOS_SQL_PATH` (or place archives under `data/raw/`).

---

## 4. Five-Step Reproduction Pipeline (Thesis Appendix B.2)

All commands below assume execution from the repository root with `PYTHONDONTWRITEBYTECODE=1` and `PYTHONIOENCODING=utf-8` (in PowerShell: `$env:PYTHONDONTWRITEBYTECODE='1'; $env:PYTHONIOENCODING='utf-8'`).

### Step 1 — Automated Invariants & Smoke Probes
```bash
python -B tests/run_pytest_v14.py
python -B tests/smoke_v14_bayes_voi.py
python -B tests/smoke_v14_risk_construct.py
# Requires MSLIB v2.2 (see data/raw/README.md):
python -B tests/smoke_v14_one_project.py
```

### Step 2 — Data Bridge & Pre-Registered Holdout *(optional; pre-extracted outputs already in `data/`)*
```bash
# Requires raw TAWOS.sql (~4.11 GB uncompressed) and MSLIB v2.2 archives:
python -B tools/tawos_census.py
python -B tools/draw_fresh_holdout.py
```

### Step 3 — Out-of-Sample Evaluation, Sensitivity Pack & Proposition Verification
```bash
# Track A (TAWOS feasibility case study — runs directly on bundled data/)
python -B tools/run_track_a_tawos.py

# Track B (Core-30, Set1_15..28, and F150 — requires MSLIB v2.2 archives)
python -B tools/run_track_b_mslib.py --help

# Sensitivity pack (S1 risk sweeps, S3 construct validity, X2 Bayes-consistent VOI)
python -B tools/run_sensitivity_pack.py --help

# Computational verification of Propositions P1–P5 (runs on bundled data/)
python -B tools/verify_propositions.py
```

### Step 4 — Confirmatory Statistical Inference & Cluster-Level Re-Analysis
Runs directly on bundled CSV tables in `tables/` (completes in a few seconds):
```bash
python -B tools/analyze_v14_confirmatory.py
python -B tools/reanalysis_v13_tables.py
python -B tools/summarize_v14_evidence.py
```

### Step 5 — Exploratory Addendum & Full `F150` IR/VOI Recovery
```bash
# Exploratory addendum: Rosen vGNE / Soft-Cap counterfactuals, 2-ch VOI (74.1%),
# S3 min-eps imputation, and IR reference ablation (~25.5 min total on 6 workers)
python -B addendum/run_addendum.py

# Full IR & VOI recovery on F150 + Core-30 (requires MSLIB v2.2 archives)
python -B remediation/recover_missing_ir_voi_fresh150.py
```

---

## 5. Known Technical Notes & Limitations (Disclosed in Thesis)

For full scientific transparency, three frozen `v1.4` technical debt items (not modified in `v1.4` to preserve preregistered comparability; see `addendum/README.md` §5 and Thesis Chapter 4 / Appendix C) are documented explicitly:

1. **TAWOS schema hygiene (`C-m12`):** `src/tawos_tier1_pipeline.py` attaches `d_eff_days` to sprint records; `extract_raw_features` strictly reads only pre-sprint predictors so there is **no actual leakage**, but a future refactor (`v1.5`) should add an explicit `FORBIDDEN_DECISION_KEYS` assertion on `X_test`.
2. **H2 verdict counter under majority ties (`A-m4a`):** In `tools/analyze_v14_confirmatory.py`, `cells_NamedModeCap_better` checks the sign of `median_delta`; in the Tight $\lambda = 1/4$ cell (`127/150` ties), `median_delta = 0` despite `mean_delta = +0.45` NCU (`p_Holm = 0.00245`). The thesis reports the reversal accurately in Table 4.3 / Table A.2.
3. **IR reference equilibrium label (`A-m4b`):** `src/evaluator_v13.py` uses out-of-sample pessimistic equilibrium `a_pess` of `Untolled_GNE_u0` as the IR reference profile (whereas 1H calibration uses `a_opt`). Sensitivity under `a_opt` is quantified in `addendum/addendum_ir_ref_ablation.py` and reported in Thesis §4.1.3, §4.5.3, and Appendix C.3.

Additionally, note that **SHA-256 hashes (`MANIFEST_SHA256.json`, `docs/prereg_seal.json`) and passing unit tests are necessary conditions for technical integrity, not standalone proof of scientific validity.** Empirical claims remain bounded by sample size (`Set5 = 5` clusters; `TAWOS = 3` clusters), finite action grids, and the risk-bridge assumptions detailed in `docs/V1_4_MANUSCRIPT_READY_REPORT.md`.

---

## 6. Third-Party Datasets & Licenses

- **Original code in this repository:** Released under the [MIT License](LICENSE).
- **TAWOS dataset:** Vali Tawosi, Afnan Al-Subaihin, Rebecca Moussa, and Federica Sarro (MSR 2022), available at [UCL Research Data Repository (`21308124`)](https://rdr.ucl.ac.uk/articles/dataset/The_TAWOS_dataset/21308124) and [SOLAR-group/TAWOS](https://github.com/SOLAR-group/TAWOS). Raw `TAWOS.sql` (~4.11 GB) is not redistributed here.
- **MSLIB v2.2 benchmark:** Jakob Snauwaert and Mario Vanhoucke (*Computers & Industrial Engineering* 2022; *European Journal of Operational Research* 2023), available at [UGent OR-AS Research Data](https://www.projectmanagement.ugent.be/research/data). Raw `MSLIB1–5.zip` archives are not redistributed here; see [`data/raw/README.md`](data/raw/README.md).

---

## 7. Citation

If you use this codebase or its benchmark artifacts, please cite the thesis (or use GitHub's **"Cite this repository"** button powered by [`CITATION.cff`](CITATION.cff)):

```bibtex
@thesis{dang2026riskaware,
  author      = {Đặng, Thanh Long},
  title       = {Lập lịch dự án phần mềm có xét rủi ro dưới bất định: Khung lý thuyết trò chơi phân cấp dựa trên bằng chứng và cơ chế giới hạn năng lực theo đội},
  type        = {Bachelor's Thesis},
  institution = {Faculty of Information Technology, School of Technology, National Economics University (FIT-NEU)},
  address     = {Hanoi, Vietnam},
  year        = {2026},
  month       = {11},
  note        = {Advisor: TS. Nguyễn Ngọc Tuấn}
}
```
