"""Generate or verify MANIFEST_SHA256.json for the standalone GitHub release.

Usage:
    python -B tools/verify_manifest.py           # verify existing MANIFEST_SHA256.json
    python -B tools/verify_manifest.py --write   # regenerate MANIFEST_SHA256.json

Note: SHA-256 hashes verify technical file integrity only, not scientific claims.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
MANIFEST = REPO_ROOT / "MANIFEST_SHA256.json"

SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".venv", "venv", "logs", "queue", "tmp"}
SKIP_SUFFIXES = {".pyc", ".pyo", ".lock"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def iter_release_files() -> list[Path]:
    out: list[Path] = []
    for p in sorted(REPO_ROOT.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(REPO_ROOT)
        if rel.name == MANIFEST.name:
            continue
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if p.suffix.lower() in SKIP_SUFFIXES:
            continue
        # Skip raw third-party binaries if a user downloaded them into data/raw/
        if len(rel.parts) >= 3 and rel.parts[0] == "data" and rel.parts[1] == "raw" and rel.name != "README.md":
            continue
        out.append(p)
    return out


def write_manifest() -> int:
    entries = {}
    total_bytes = 0
    for p in iter_release_files():
        rel = p.relative_to(REPO_ROOT).as_posix()
        sz = p.stat().st_size
        total_bytes += sz
        entries[rel] = {"bytes": sz, "sha256": sha256_file(p)}
    payload = {
        "package": "risk-aware-software-scheduling",
        "version": "1.4.0-thesis-final",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "note": "Technical file integrity ledger only; SHA-256 hashes are not scientific proof.",
        "file_count": len(entries),
        "total_bytes": total_bytes,
        "files": entries,
    }
    MANIFEST.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"[OK] Wrote {MANIFEST.name}: {len(entries)} files ({total_bytes / (1024 * 1024):.2f} MB)")
    return 0


def verify_manifest() -> int:
    if not MANIFEST.exists():
        print(f"[FAIL] {MANIFEST} does not exist. Run with --write first.", file=sys.stderr)
        return 1
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    expected = data["files"]
    actual_paths = {p.relative_to(REPO_ROOT).as_posix() for p in iter_release_files()}
    missing = sorted(set(expected) - actual_paths)
    extra = sorted(actual_paths - set(expected))
    mismatched = []
    for rel, meta in sorted(expected.items()):
        p = REPO_ROOT / rel
        if p.is_file():
            got = sha256_file(p)
            if got != meta["sha256"]:
                mismatched.append((rel, meta["sha256"][:12], got[:12]))
    if missing or extra or mismatched:
        print(f"[FAIL] Manifest mismatch: missing={len(missing)}, extra={len(extra)}, mismatched={len(mismatched)}")
        for label, items in (("missing", missing), ("extra", extra), ("mismatched", mismatched)):
            for it in items[:10]:
                print(f"  {label}: {it}")
        return 1
    print(f"[PASS] Verified {len(expected)}/{len(expected)} files against {MANIFEST.name} (0 mismatches).")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="regenerate MANIFEST_SHA256.json")
    args = ap.parse_args()
    return write_manifest() if args.write else verify_manifest()


if __name__ == "__main__":
    raise SystemExit(main())
