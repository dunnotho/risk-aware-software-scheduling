"""Runner for v1_4_addendum supplementary exploratory analyses (C-M1 / A-m3).

Executes the two standalone addendum scripts sequentially via subprocess.run(..., timeout=...)
with PYTHONDONTWRITEBYTECODE=1 and -B, capturing stdout/stderr into logs/.
Strictly read-only on v1_3/, v1_4/, data/, and *_audit* directories.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
sys.dont_write_bytecode = True

ADDENDUM_DIR = Path(__file__).resolve().parent
TOOLS_DIR = ADDENDUM_DIR
LOGS_DIR = ADDENDUM_DIR / "logs"
LOGS_DIR.mkdir(parents=True, exist_ok=True)


def run_step(script_name: str, timeout_s: int) -> dict:
    script_path = TOOLS_DIR / script_name
    log_path = LOGS_DIR / f"{script_path.stem}.log"
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
    t0 = time.perf_counter()
    print(f"[run_addendum] Starting {script_name} (timeout={timeout_s}s)...", flush=True)
    proc = subprocess.run(
        [sys.executable, "-B", str(script_path)],
        cwd=str(ADDENDUM_DIR),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout_s,
    )
    elapsed = round(time.perf_counter() - t0, 2)
    log_content = (
        f"=== COMMAND ===\n{sys.executable} -B {script_path}\n"
        f"=== RETURN CODE ===\n{proc.returncode}\n"
        f"=== ELAPSED_S ===\n{elapsed}\n"
        f"=== STDOUT ===\n{proc.stdout}\n"
        f"=== STDERR ===\n{proc.stderr}\n"
    )
    log_path.write_text(log_content, encoding="utf-8")
    print(f"[run_addendum] Finished {script_name}: rc={proc.returncode}, elapsed={elapsed}s", flush=True)
    if proc.returncode != 0:
        raise RuntimeError(f"{script_name} failed with rc={proc.returncode}; see {log_path}")
    return {
        "script": script_name,
        "returncode": proc.returncode,
        "elapsed_s": elapsed,
        "log": str(log_path.relative_to(ADDENDUM_DIR)),
    }


def main() -> int:
    t_all = time.perf_counter()
    steps = [
        run_step("addendum_voi_rosen_softcap.py", timeout_s=1800),
        run_step("addendum_ir_ref_ablation.py", timeout_s=600),
    ]
    summary = {
        "total_elapsed_s": round(time.perf_counter() - t_all, 2),
        "steps": steps,
    }
    (LOGS_DIR / "run_addendum_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
