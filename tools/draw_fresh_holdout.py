"""v1.4 — Draw the pre-registered fresh MSLIB holdout (decision inputs only, no outcomes).

Rule (sealed in PREREGISTRATION_V14.md):
  * Pools: MSLIB1 (excluding Set1_1..28 already used in v1.0-v1.3), MSLIB2, MSLIB3, MSLIB4.
  * Seeded permutation per set (seed = 2026112501 + set_index).
  * Walk the permutation; keep an instance iff its precedence graph hash (`pred`) is new,
    i.e. not equal to any network used in v1.3 (Set1_1..28, Set5 5 networks) nor to an
    instance already kept. Each kept instance is therefore its own independent cluster.
  * Primary list = first N_target kept; reserve list = next 20 kept (replacement in order
    if an instance fails context construction at run time; failures are logged, never silent).
"""
import hashlib
import json
import random
import re
import sys
import zipfile
from pathlib import Path

V14_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(V14_DIR))
from src.common_v13 import resolve_mslib_dir  # noqa: E402
from src.mslib_clean_adapter import parse_msrcp  # noqa: E402

ROOT = V14_DIR
MSLIB_DIR = resolve_mslib_dir()
BASE_SEED = 2026112501
TARGETS = {1: 60, 2: 30, 3: 30, 4: 30}
N_RESERVE = 20
USED_SET1 = set(range(1, 29))
USED_SET5 = [1, 2, 3, 7, 35]


def pred_hash(parsed: dict) -> str:
    return hashlib.sha256(repr(parsed["pred"]).encode()).hexdigest()


_ID_RE = re.compile(r"MSLIB_Set\d+_(\d+)\.msrcp$", re.IGNORECASE)


def instance_id(name: str):
    """Integer id, or None for non-canonical archive entries (e.g. 'MSLIB_Set2_3563 copy.msrcp')."""
    m = _ID_RE.search(name)
    return int(m.group(1)) if m else None


def main():
    used_hashes = set()
    with zipfile.ZipFile(MSLIB_DIR / "MSLIB1.zip") as z1:
        for i in USED_SET1:
            used_hashes.add(pred_hash(parse_msrcp(z1.read(f"MSLIB1/MSLIB_Set1_{i}.msrcp").decode("utf-8", "replace"))))
    with zipfile.ZipFile(MSLIB_DIR / "MSLIB5.zip") as z5:
        for i in USED_SET5:
            nm = [n for n in z5.namelist() if not n.startswith("__MACOSX") and n.lower().endswith(f"mslib_set5_{i}.msrcp")][0]
            used_hashes.add(pred_hash(parse_msrcp(z5.read(nm).decode("utf-8", "replace"))))

    spec = {"base_seed": BASE_SEED, "targets": TARGETS, "n_reserve": N_RESERVE, "sets": {}}
    for s, target in TARGETS.items():
        with zipfile.ZipFile(MSLIB_DIR / f"MSLIB{s}.zip") as z:
            all_names = [n for n in z.namelist() if not n.startswith("__MACOSX") and n.endswith(".msrcp")]
            non_canonical = sorted(n for n in all_names if instance_id(n) is None)
            names = sorted((n for n in all_names if instance_id(n) is not None), key=instance_id)
            if s == 1:
                names = [n for n in names if instance_id(n) not in USED_SET1]
            rng = random.Random(BASE_SEED + s)
            rng.shuffle(names)
            kept, scanned, dup = [], 0, 0
            for n in names:
                scanned += 1
                parsed = parse_msrcp(z.read(n).decode("utf-8", "replace"))
                h = pred_hash(parsed)
                if h in used_hashes:
                    dup += 1
                    continue
                used_hashes.add(h)
                kept.append({
                    "zip": f"MSLIB{s}.zip",
                    "filename": n.split("/")[-1],
                    "id": f"MSLIB_Set{s}_{instance_id(n):05d}",
                    "subset": f"Set{s}_Fresh",
                    "n_tasks": parsed["real_tasks"],
                    "n_workers": parsed["w"],
                    "n_skills": parsed["k"],
                    "pred_sha256_12": h[:12],
                })
                if len(kept) >= target + N_RESERVE:
                    break
        spec["sets"][f"Set{s}"] = {
            "primary": kept[:target],
            "reserve": kept[target:],
            "scanned": scanned,
            "skipped_duplicate_network": dup,
            "excluded_non_canonical_entries": non_canonical,
        }
        print(f"Set{s}: kept {len(kept)} (target {target}+{N_RESERVE}) after scanning {scanned}, duplicate networks skipped {dup}")
    out = V14_DIR / "data/fresh_holdout_spec.json"
    out.write_text(json.dumps(spec, indent=2), encoding="utf-8")
    print(f"-> {out}")


if __name__ == "__main__":
    main()
