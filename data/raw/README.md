# Raw Third-Party Datasets (Not Bundled)

To keep this GitHub repository lightweight (~26 MB) and respect third-party dataset ownership/redistribution terms, the raw upstream archives (`TAWOS.sql` at ~4.11 GB uncompressed and `MSLIB v2.2` at ~48.4 MB compressed) are **not committed** to Git.

Note that **clean, pre-extracted decision inputs and physically separated held-out truth** are already committed in [`data/`](../) (`9.26 MB`), so you can run the confirmatory analyses, addendum experiments, Track A runner, proposition verifier, and non-MSLIB-zip unit tests immediately without downloading raw archives.

---

## 1. MSLIB v2.2 (Multi-Skill RCPSP Benchmark — Track B)

Required only if you wish to re-run raw `.msrcp` parsing tests (`tests/test_v13_invariants.py`, `tests/test_v14_additions.py`), `tools/draw_fresh_holdout.py`, `tools/run_track_b_mslib.py`, or `remediation/recover_missing_ir_voi_fresh150.py`.

- **Source:** Operations Research & Scheduling Group (OR-AS), Ghent University — <https://www.projectmanagement.ugent.be/research/data>
- **References:**
  - Snauwaert, J., & Vanhoucke, M. (2022). *Mathematical formulations for project scheduling problems with categorical and hierarchical skills.* Computers & Industrial Engineering, 169, 108147.
  - Snauwaert, J., & Vanhoucke, M. (2023). *A classification and new benchmark instances for the multi-skilled resource-constrained project scheduling problem.* European Journal of Operational Research, 307(1), 1–19.
- **Expected placement:** Place `MSLIB1.zip`, `MSLIB2.zip`, `MSLIB3.zip`, `MSLIB4.zip`, and `MSLIB5.zip` inside:
  ```text
  data/raw/MSLIB_v2_2/
  ```
  Alternatively, point to an existing local copy via the environment variable:
  ```bash
  export MSLIB_DIR="/path/to/MSLIB_v2_2"
  # Windows PowerShell:
  # $env:MSLIB_DIR = "C:\path\to\MSLIB_v2_2"
  ```
- **Hygiene rule enforced in code:** Construction instances `MSLIB_Set5_{4,5,6}` are hard-blocked by `src/mslib_clean_adapter.py`.

---

## 2. TAWOS (`TAWOS.sql` — Track A Empirical Risk Bridge)

Required only if you wish to re-run raw SQL extraction (`src/tawos_tier1_pipeline.py`) or the 39-project eligibility census (`tools/tawos_census.py`) from scratch.

- **Source:** UCL Research Data Repository (Figshare) — <https://rdr.ucl.ac.uk/articles/dataset/The_TAWOS_dataset/21308124>
- **Direct archive (`TAWOS.sql.zip`, 637,550,449 bytes):** `https://ndownloader.figshare.com/files/37806375`
  - Upstream MD5 (`TAWOS.sql.zip`): `e9c5ecc7649d55f0cf2fb4efb5664494`
- **Upstream repository:** <https://github.com/SOLAR-group/TAWOS>
- **Reference:**
  - Tawosi, V., Al-Subaihin, A., Moussa, R., & Sarro, F. (2022). *A Versatile Dataset of Agile Open Source Software Projects.* Proc. 19th International Conference on Mining Software Repositories (MSR 2022).
- **Expected placement:** Unzip `TAWOS.sql` (~4.11 GB) into:
  ```text
  data/raw/TAWOS/TAWOS.sql/TAWOS.sql
  ```
  Alternatively, set:
  ```bash
  export TAWOS_SQL_PATH="/path/to/TAWOS.sql"
  # Windows PowerShell:
  # $env:TAWOS_SQL_PATH = "C:\path\to\TAWOS.sql"
  ```
