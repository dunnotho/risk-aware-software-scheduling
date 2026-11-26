"""v1.4 single-lane CPU job queue (user rule 2026-11-25: the machine runs ONE heavy compute process at a time).

Every CPU-heavy Python command of every v1.4 session (pipelines, holdout, census, reanalysis, pytest)
MUST be submitted here instead of being run directly. Only the main v1.4 Builder session runs the worker.

  Submit (light, any session):
    python redo/baseline/versions/v1_4/tools/job_queue.py submit --name tawos_census \
        --timeout 3600 -- redo/baseline/versions/v1_4/tools/tawos_census.py --flag value
  Status (light, any session):
    python redo/baseline/versions/v1_4/tools/job_queue.py status
  Worker (main session only):
    python redo/baseline/versions/v1_4/tools/job_queue.py worker [--idle-exit-s 120]

Jobs are executed strictly FIFO (by submission timestamp) through research_tools/run_audited.py, one at a time.
State lives in v1_4/queue/{pending,running,done,failed}/<job>.json; logs in v1_4/logs/queue_<job>.log.
A worker lock file (queue/worker.lock, holding the worker PID) prevents a second worker.
"""
import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

V14_DIR = Path(__file__).resolve().parents[1]
ROOT = V14_DIR
QDIR = V14_DIR / "queue"
STATES = ("pending", "running", "done", "failed")
RUNNER = ROOT / "research_tools" / "run_audited.py"


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")


def _ensure_dirs():
    for st in STATES:
        (QDIR / st).mkdir(parents=True, exist_ok=True)


def cmd_submit(args):
    _ensure_dirs()
    if not args.script:
        sys.exit("submit: missing script path after --")
    job_id = f"{_now()}_{args.name}"
    job = {
        "job_id": job_id,
        "name": args.name,
        "submitted_utc": _now(),
        "submitted_by": args.by,
        "script": args.script[0],
        "script_args": args.script[1:],
        "timeout_s": int(args.timeout),
        "workers": int(args.workers),
        "log": str((V14_DIR / "logs" / f"queue_{args.name}.log").relative_to(ROOT)).replace("\\", "/"),
    }
    (QDIR / "pending" / f"{job_id}.json").write_text(json.dumps(job, indent=2), encoding="utf-8")
    print(f"queued {job_id} -> log {job['log']}")


def cmd_status(_args):
    _ensure_dirs()
    for st in STATES:
        jobs = sorted((QDIR / st).glob("*.json"))
        print(f"[{st}] {len(jobs)}")
        for p in jobs[-15:]:
            j = json.loads(p.read_text(encoding="utf-8"))
            extra = ""
            if "exit_code" in j:
                extra = f" exit={j['exit_code']} wall={j.get('wall_s')}s"
            print(f"   {j['job_id']}  ({j.get('submitted_by', '?')}){extra}  log={j['log']}")
    lock = QDIR / "worker.lock"
    print(f"worker lock: {lock.read_text().strip() if lock.exists() else 'none'}")


def _pid_alive(pid: int) -> bool:
    if os.name == "nt":
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}"], capture_output=True, text=True).stdout
        return str(pid) in out
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def cmd_worker(args):
    _ensure_dirs()
    lock = QDIR / "worker.lock"
    if lock.exists():
        try:
            old = int(lock.read_text().split()[0])
        except ValueError:
            old = -1
        if old > 0 and _pid_alive(old):
            sys.exit(f"worker already running (pid {old})")
    lock.write_text(f"{os.getpid()} {_now()}", encoding="utf-8")
    # A job left in running/ by a crashed worker is moved back to pending (re-run from scratch, logged).
    for p in (QDIR / "running").glob("*.json"):
        p.rename(QDIR / "pending" / p.name)
    idle_since = time.time()
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
    try:
        while True:
            pend = sorted((QDIR / "pending").glob("*.json"))
            if not pend:
                if time.time() - idle_since > args.idle_exit_s:
                    print("queue empty, worker exiting", flush=True)
                    return
                time.sleep(5)
                continue
            p = pend[0]
            job = json.loads(p.read_text(encoding="utf-8"))
            run_p = QDIR / "running" / p.name
            p.rename(run_p)
            job["started_utc"] = _now()
            run_p.write_text(json.dumps(job, indent=2), encoding="utf-8")
            print(f"[queue] START {job['job_id']}", flush=True)
            t0 = time.time()
            cmd = [
                sys.executable, str(RUNNER), "--timeout", str(job["timeout_s"]), "--workers", str(job["workers"]),
                "--log", job["log"],
            ]
            if job["script_args"]:
                cmd += ["--script-args", " ".join(job["script_args"])]
            cmd.append(job["script"])
            rc = subprocess.run(cmd, cwd=str(ROOT), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode
            job["exit_code"] = rc
            job["wall_s"] = round(time.time() - t0, 1)
            job["finished_utc"] = _now()
            dest = QDIR / ("done" if rc == 0 else "failed") / p.name
            dest.write_text(json.dumps(job, indent=2), encoding="utf-8")
            run_p.unlink(missing_ok=True)
            print(f"[queue] END {job['job_id']} exit={rc} wall={job['wall_s']}s", flush=True)
            idle_since = time.time()
    finally:
        lock.unlink(missing_ok=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("submit")
    s.add_argument("--name", required=True)
    s.add_argument("--by", default="main")
    s.add_argument("--timeout", default=3600)
    s.add_argument("--workers", default=6)
    s.add_argument("script", nargs=argparse.REMAINDER)
    sub.add_parser("status")
    w = sub.add_parser("worker")
    w.add_argument("--idle-exit-s", type=float, default=120.0)
    args = ap.parse_args()
    if args.cmd == "submit" and args.script and args.script[0] == "--":
        args.script = args.script[1:]
    {"submit": cmd_submit, "status": cmd_status, "worker": cmd_worker}[args.cmd](args)


if __name__ == "__main__":
    main()
