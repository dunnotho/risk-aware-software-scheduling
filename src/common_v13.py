# redo/baseline/versions/v1_3/src/common_v13.py
"""Self-contained exact arithmetic, hashing, IO, SQL streaming parser, and statistical helpers for v1.3."""
import csv
from fractions import Fraction as F
import hashlib
import json
import math
import os
from pathlib import Path
import re
import statistics

import numpy as np
from scipy.stats import wilcoxon

REPO_ROOT = Path(__file__).resolve().parents[1]
V13_DIR = REPO_ROOT
ROOT = REPO_ROOT


def resolve_mslib_dir(explicit: Path | None = None) -> Path:
    """Resolve MSLIB v2.2 zip directory via arg, MSLIB_DIR env var, data/raw/MSLIB_v2_2, or workspace fallback."""
    if explicit is not None:
        return Path(explicit)
    env_dir = os.environ.get("MSLIB_DIR")
    if env_dir:
        return Path(env_dir)
    candidates = (
        REPO_ROOT / "data" / "raw" / "MSLIB_v2_2",
        REPO_ROOT / "data_generation" / "benchmarks" / "MSLIB_v2_2",
        REPO_ROOT.parent / "data_generation" / "benchmarks" / "MSLIB_v2_2",
    )
    for cand in candidates:
        if (cand / "MSLIB1.zip").exists():
            return cand
    return candidates[0]


def resolve_tawos_sql(relpath: str = "data/raw/TAWOS/TAWOS.sql/TAWOS.sql") -> Path:
    """Resolve raw TAWOS.sql path via TAWOS_SQL_PATH env var, data/raw/TAWOS, or workspace fallback."""
    env_path = os.environ.get("TAWOS_SQL_PATH")
    if env_path:
        return Path(env_path)
    candidates = (
        REPO_ROOT / "data" / "raw" / "TAWOS" / "TAWOS.sql" / "TAWOS.sql",
        REPO_ROOT / "data" / "raw" / "TAWOS" / "TAWOS.sql",
        REPO_ROOT / relpath,
        REPO_ROOT.parent / relpath,
        REPO_ROOT.parent / "data" / "TAWOS" / "TAWOS.sql" / "TAWOS.sql",
    )
    for cand in candidates:
        if cand.is_file():
            return cand
    return candidates[0]


def get_workers(default: int = 6) -> int:
    raw = os.environ.get("AUDIT_WORKERS", str(default))
    try:
        return max(1, min(int(raw), 12))
    except ValueError:
        return max(1, min(default, 12))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def u64_from_seed(*parts) -> int:
    """Deterministic 64-bit unsigned integer hash from arbitrary seed tuple."""
    h = hashlib.sha256()
    for p in parts:
        h.update(str(p).encode("utf-8"))
        h.update(b"\x1f")
    return int.from_bytes(h.digest()[:8], "big", signed=False)


def read_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path: Path, obj) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")


def read_jsonl(path: Path):
    rows = []
    with Path(path).open("r", encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            if s:
                rows.append(json.loads(s))
    return rows


def write_jsonl(path: Path, rows) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")


def write_csv_rows(path: Path, rows) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        p.write_text("", encoding="utf-8")
        return
    fieldnames = list(dict.fromkeys(k for r in rows for k in r))
    with p.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def read_csv_rows(path: Path):
    with Path(path).open("r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------------------
# Exact Rational Coherent Risk Statistics (Mean + CVaR_alpha)
# ---------------------------------------------------------------------------
def exact_cvar(pairs, alpha: F = F(9, 10)) -> F:
    """Exact discrete upper-tail CVaR_alpha over (value: Fraction, prob: Fraction) pairs."""
    rem = F(1) - alpha
    if rem <= 0:
        raise ValueError("alpha must be strictly less than 1")
    tail = F(0)
    for val, prob in sorted(pairs, key=lambda x: x[0], reverse=True):
        if prob <= 0:
            continue
        take = rem if rem < prob else prob
        tail += val * take
        rem -= take
        if rem == 0:
            break
    return tail / (F(1) - alpha)


def dist_stats(pairs, alpha: F = F(9, 10)) -> dict:
    mean_v = sum(v * p for v, p in pairs)
    cvar_v = exact_cvar(pairs, alpha=alpha)
    return {"mean": mean_v, "cvar": cvar_v}


def coherent_risk(pairs, lam: F, alpha: F = F(9, 10)) -> F:
    """rho_lam(Z) = E[Z] + lam * CVaR_alpha(Z)."""
    mean_v = sum(v * p for v, p in pairs)
    if lam == 0:
        return mean_v
    return mean_v + lam * exact_cvar(pairs, alpha=alpha)


def quantize_fraction(val: float, step_den: int = 20, lo: float = 0.0, hi: float = 3.0) -> F:
    clamped = min(hi, max(lo, float(val)))
    q = int(round(clamped * step_den))
    return F(q, step_den)


# ---------------------------------------------------------------------------
# Stratified Non-Parametric Statistical Testing (Wilcoxon + Win/Tie/Lose)
# Closes V12-M1: NEVER truncates exact p-values to 0.0 via round(p, 6)!
# ---------------------------------------------------------------------------
def wilcoxon_signed_rank_exact(nz, tol: float = 1e-9) -> tuple:
    """Return exact (w_stat, p_two_sided, p_one_sided_less) preserving full IEEE-754 precision (V12-M1)."""
    arr = np.asarray(nz, dtype=float)
    arr = arr[np.abs(arr) > tol]
    if len(arr) == 0:
        return 0.0, 1.0, 0.5
    res_two = wilcoxon(arr, alternative="two-sided", zero_method="wilcox")
    res_less = wilcoxon(arr, alternative="less", zero_method="wilcox")
    return float(res_two.statistic), float(res_two.pvalue), float(res_less.pvalue)


def paired_comparison_stats(vals_a, vals_b, tol: float = 1e-9) -> dict:
    """
    Compare mechanism A (lower loss is better) against baseline B across paired instances.
    Returns Mean, Median, Win/Tie/Lose (A < B is Win), relative % reduction, and unrounded exact Wilcoxon p-values.
    """
    pairs = [(float(a), float(b)) for a, b in zip(vals_a, vals_b) if a is not None and b is not None]
    n = len(pairs)
    if n == 0:
        return {"n": 0}
    arr_a = np.array([p[0] for p in pairs], dtype=float)
    arr_b = np.array([p[1] for p in pairs], dtype=float)
    diffs = arr_a - arr_b  # negative => A beats B (lower loss)

    wins = int(np.sum(diffs < -tol))
    ties = int(np.sum(np.abs(diffs) <= tol))
    losses = int(np.sum(diffs > tol))

    w_stat, p_two, p_less = wilcoxon_signed_rank_exact(diffs, tol=tol)

    mean_a = float(np.mean(arr_a))
    mean_b = float(np.mean(arr_b))
    med_a = float(np.median(arr_a))
    med_b = float(np.median(arr_b))
    rel_mean_pct = (100.0 * (mean_a - mean_b) / abs(mean_b)) if abs(mean_b) > 1e-12 else 0.0
    rel_med_pct = (100.0 * (med_a - med_b) / abs(med_b)) if abs(med_b) > 1e-12 else 0.0

    return {
        "n": n,
        "mean_a": round(mean_a, 5),
        "mean_b": round(mean_b, 5),
        "median_a": round(med_a, 5),
        "median_b": round(med_b, 5),
        "mean_diff_a_minus_b": round(float(np.mean(diffs)), 5),
        "median_diff_a_minus_b": round(float(np.median(diffs)), 5),
        "rel_mean_change_pct": round(rel_mean_pct, 2),
        "rel_median_change_pct": round(rel_med_pct, 2),
        "win_tie_lose": f"{wins}/{ties}/{losses}",
        "wins": wins,
        "ties": ties,
        "losses": losses,
        "wilcoxon_stat": round(w_stat, 4),
        "wilcoxon_p_two_sided": p_two,
        "wilcoxon_p_one_sided_a_better": p_less,
    }


def summary_distribution(vals) -> dict:
    clean = [float(v) for v in vals if v is not None]
    if not clean:
        return {"n": 0, "mean": None, "median": None, "iqr": None, "min": None, "max": None}
    arr = np.array(clean, dtype=float)
    q25, q75 = np.percentile(arr, [25, 75])
    return {
        "n": len(clean),
        "mean": round(float(np.mean(arr)), 5),
        "median": round(float(np.median(arr)), 5),
        "iqr": round(float(q75 - q25), 5),
        "min": round(float(np.min(arr)), 5),
        "max": round(float(np.max(arr)), 5),
    }


# ---------------------------------------------------------------------------
# Self-Contained MySQL Extended INSERT Streaming Parser
# ---------------------------------------------------------------------------
_SQL_TOKEN_RE = re.compile(rb"'(?:[^'\\]|\\.)*'|NULL|[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?|[(),;]")
_SQL_ESCAPES = {ord("0"): 0, ord("n"): 10, ord("r"): 13, ord("t"): 9, ord("b"): 8, ord("Z"): 26}


def sql_tuples(data: bytes, width: int):
    row = None
    end = 0
    for m in _SQL_TOKEN_RE.finditer(data):
        if data[end : m.start()].strip():
            raise ValueError("Unparsed SQL token in INSERT stream")
        end = m.end()
        tok = m.group()
        if tok == b"(":
            if row is not None:
                raise ValueError("Nested SQL tuple")
            row = []
        elif tok == b")":
            if row is None or len(row) != width:
                raise ValueError(f"Wrong SQL tuple width: expected {width}, got {None if row is None else len(row)}")
            yield row
            row = None
        elif tok not in (b",", b";"):
            if row is None:
                raise ValueError("SQL value outside tuple")
            row.append(tok)
    if data[end:].strip() or row is not None:
        raise ValueError("Incomplete SQL INSERT tuple")


def sql_value(token: bytes):
    if token == b"NULL":
        return None
    if token.startswith(b"'"):
        raw = token[1:-1]
        out = bytearray()
        i = 0
        n = len(raw)
        while i < n:
            if raw[i] == 92:
                i += 1
                if i == n:
                    raise ValueError("Dangling SQL escape")
                out.append(_SQL_ESCAPES.get(raw[i], raw[i]))
            else:
                out.append(raw[i])
            i += 1
        return out.decode("utf-8", errors="replace")
    s = token.decode("ascii")
    return float(s) if any(ch in s for ch in ".eE") else int(s)
