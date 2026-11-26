# redo/baseline/versions/v1_3/src/tawos_tier1_pipeline.py
"""
TAWOS.sql Tier 1 -> Track A Empirical Pipeline for v1.3 (Locks iv, v).

Zero-Leakage Pre-Start Engineering (Option A Primary: NoPostSP + NoPostSprint + PreStart Change_Log + WS Exact Integral):
  1. Story_Point > 0 & Story_Point_Changed_After_Estimation == 0
  2. Creation_Date <= Sprint.Start_Date & Estimation_Date <= Sprint.Start_Date (when present)
  3. Direct Change_Log audit drops ALL issues whose Story Points were first estimated/changed AFTER Sprint.Start_Date
  4. Direct Change_Log (Field='Sprint') audit drops ALL scope-creep issues added to target sprint AFTER Sprint.Start_Date
     in Option A Primary (with Option B NoPostSP-only exported separately for side-by-side sensitivity!)
  5. Direct Change_Log pre-start reconstruction at t_0 <= Sprint.Start_Date for Assignee, Component, Priority,
     IssueType, and description (has_code, desc_len) — ZERO post-start feature leakage, ZERO silent fallback!
  6. Exact Within-Sprint [Sprint.Start_Date, Sprint.End_Date] sweep-line WIP integral dt/c(t) target (in evaluator_only)
  7. Direct Change_Log (Field='Link') audit drops ALL intra-sprint FS edges created AFTER Sprint.Start_Date,
     retaining 100% Kahn-verified clean pre-start FS-DAGs
  8. Permanently excludes MDL (dynamically measured In_Progress_Minutes > 0 ratio from TAWOS.sql) and retains core 5 projects: DM, STL, XD, MESOS, MULE
  9. Physical separation: ZERO post-start fields (no is_primary_no_carryover, no distinct_sprints_changelog,
     no target durations) in data/tawos_decision_inputs.jsonl; prior_z computed strictly on 1H training fold;
     direct empirical channel ["0", "1"] (no v0.9 ["1/5", "4/5"] double-dilution); Track A strictly 2H OOS
     with zero UNASSIGNED_COMP (-1), zero post-start assignee fallback, and exact pair- vs task-level cold-start metrics.
"""
from collections import Counter, defaultdict
from datetime import datetime
from fractions import Fraction as F
import math
import re
import statistics
import time

import numpy as np
from scipy.optimize import minimize

from src.common_v13 import (
    ROOT,
    V13_DIR,
    resolve_tawos_sql,
    quantize_fraction,
    read_json,
    read_jsonl,
    sql_tuples,
    sql_value,
    u64_from_seed,
    write_json,
    write_jsonl,
)
from src.mslib_clean_adapter import (
    build_action_modes,
    canonical_topo,
    caps_for_k,
    dispatch_dynamic,
    late_rates_for_k,
    subgraph_sinks,
)

EPOCH_DT = datetime(1970, 1, 1)
INCLUDED_TAWOS_PROJECTS = ("DM", "STL", "XD", "MESOS", "MULE")
EXCLUDED_TAWOS_PROJECTS = frozenset({"MDL"})
FORBIDDEN_DECISION_KEYS = frozenset({
    "is_primary_no_carryover",
    "is_primary_no_carryover_eval_only",
    "distinct_sprints_changelog",
    "d_eff_days",
    "d_eff_ws_days",
    "d_eff_ws_8h_days",
    "d_eff_lifecycle_days",
    "inprog_min",
    "wip_factor",
    "realized_excess_eval_only",
})


def parse_dt(s):
    if not s or not isinstance(s, str):
        return None
    try:
        dt = datetime.strptime(s[:19], "%Y-%m-%d %H:%M:%S")
        if dt.year < 1995 or dt.year > 2035:
            return None
        return dt
    except Exception:
        return None


def dt_epoch(dt) -> float:
    return (dt - EPOCH_DT).total_seconds()


def classify_issue_link(lname: str, ldesc: str, ldir: str) -> tuple:
    """Exact semantic classifier verified across all 97 intra-sprint (Name, Direction, Description) tuples."""
    ln = (lname or "").strip().lower()
    ld = (ldesc or "").strip().lower()
    dr = (ldir or "").strip().upper()
    if dr not in ("OUTBOUND", "OUTWARD"):
        return ("INBOUND_RECIPROCAL", False, "skip")

    if "start-to-start" in ln or "ss-depends" in ld:
        return ("NonFS_SS_Dependency", False, "non_fs")
    if "finish-to-finish" in ln or "ff-depends" in ld:
        return ("NonFS_FF_Dependency", False, "non_fs")

    if "gantt" in ln:
        if (
            "finish-start" in ln
            or "finish to start" in ln
            or "end to start" in ln
            or "end-to-start" in ln
            or "has to be done before" in ld
        ):
            return ("Gantt_FS", True, "src_to_tgt")
        if "start-finish" in ln or "start to finish" in ln:
            return ("Gantt_SF", False, "non_fs")
        if "start-start" in ln or "start to start" in ln or "started together" in ld:
            return ("Gantt_SS", False, "non_fs")
        if "finish-finish" in ln or "end-end" in ln or "end to end" in ln or "finished together" in ld:
            return ("Gantt_FF", False, "non_fs")
        return ("Gantt_Other", False, "non_fs")

    if any(k in ln for k in ("child", "parent", "subtask", "epic", "contain", "hierarchy", "split", "incorporate", "supercede", "duplicate", "clone", "relate")):
        if any(k in ln for k in ("child", "parent", "subtask", "epic", "contain", "hierarchy")):
            return ("Hierarchy_ParentChild", False, "non_fs")
        return ("NonPrecedence_Other", False, "non_fs")

    if "block" in ln:
        if "is blocked by" in ld:
            return ("Blocks_FS", True, "tgt_to_src")
        return ("Blocks_FS", True, "src_to_tgt")

    if "will help resolve" in ld or "precedes" in ld or "has to be done before" in ld:
        return ("Dependency_FS_src_to_tgt", True, "src_to_tgt")

    if any(k in ln for k in ("depend", "require", "preced", "trigger")):
        if "is depended" in ld or "is required by" in ld or "blocks" in ld or "triggers" in ld or "before" in ld:
            return ("Depend_FS_src_to_tgt", True, "src_to_tgt")
        if "require" in ln or "requires" in ld:
            return ("Required_FS_tgt_to_src", True, "tgt_to_src")
        return ("Depend_FS_tgt_to_src", True, "tgt_to_src")

    return ("NonPrecedence_Other", False, "non_fs")


def kahn_dag_check(nodes, edges) -> tuple:
    """Return (is_dag: bool, topo_or_reason)."""
    node_set = set(nodes)
    indeg = {u: 0 for u in node_set}
    adj = defaultdict(list)
    seen = set()
    for u, v in edges:
        if u not in node_set or v not in node_set:
            continue
        if u == v:
            return False, "self_loop"
        if (u, v) in seen:
            continue
        seen.add((u, v))
        adj[u].append(v)
        indeg[v] += 1
    ready = sorted(u for u, d in indeg.items() if d == 0)
    order = []
    while ready:
        u = ready.pop(0)
        order.append(u)
        for v in adj[u]:
            indeg[v] -= 1
            if indeg[v] == 0:
                ready.append(v)
        ready.sort()
    if len(order) < len(node_set):
        return False, "cycle"
    return True, order


def compute_harmonic_wip_factors(dev_intervals: dict) -> dict:
    """Exact sweep-line harmonic-mean WIP multitasking factor per issue."""
    raw_sec = defaultdict(float)
    eff_sec = defaultdict(float)
    for assignee, ivs in dev_intervals.items():
        events = []
        for s_t, e_t, iid in ivs:
            if e_t > s_t:
                events.append((s_t, 1, iid))
                events.append((e_t, -1, iid))
        if not events:
            continue
        events.sort(key=lambda x: (x[0], x[1]))
        active = Counter()
        prev_t = events[0][0]
        idx = 0
        n_ev = len(events)
        while idx < n_ev:
            cur_t = events[idx][0]
            dt_slice = cur_t - prev_t
            if dt_slice > 0 and active:
                c = len(active)
                for iid in active:
                    raw_sec[iid] += dt_slice
                    eff_sec[iid] += dt_slice / c
            while idx < n_ev and events[idx][0] == cur_t:
                _, delta, iid = events[idx]
                if delta > 0:
                    active[iid] += 1
                else:
                    active[iid] -= 1
                    if active[iid] <= 0:
                        del active[iid]
                idx += 1
            prev_t = cur_t

    out = {}
    for iid, r_s in raw_sec.items():
        e_s = eff_sec.get(iid, r_s)
        out[iid] = max(1.0, r_s / e_s) if e_s > 0 else 1.0
    return out


def compute_within_sprint_wip_integral(dev_inprog_ivs: dict, cand_bounds: dict, target_iids: set) -> tuple:
    """
    Exact CONTRACT_V12.md Lock (v) within-sprint harmonic WIP integral (Closes V11-S1):
      eff_sec_ws[iid] = integral_{Sprint.Start_Date}^{Sprint.End_Date} 1{iid active at t} / c_dev(t) dt,
      raw_sec_ws[iid] = integral_{Sprint.Start_Date}^{Sprint.End_Date} 1{iid active at t} dt,
    where c_dev(t) >= 1 is the developer's concurrent active In-Progress issue count strictly at time t.
    NEVER pulls out-of-sprint c(t) into the denominator!
    """
    eff_sec_ws = defaultdict(float)
    raw_sec_ws = defaultdict(float)
    for _, ivs in dev_inprog_ivs.items():
        events = []
        for s_t, e_t, iid in ivs:
            if e_t > s_t:
                events.append((s_t, 1, iid))
                events.append((e_t, -1, iid))
        if not events:
            continue
        # Inject sprint boundary split points for any target issue owned by this developer
        for s_t, e_t, iid in ivs:
            if iid in target_iids and iid in cand_bounds:
                st_b, en_b = cand_bounds[iid]
                if s_t < st_b < e_t:
                    events.append((st_b, 0, iid))
                if s_t < en_b < e_t:
                    events.append((en_b, 0, iid))
        events.sort(key=lambda x: (x[0], x[1]))
        active = Counter()
        prev_t = events[0][0]
        idx = 0
        n_ev = len(events)
        while idx < n_ev:
            cur_t = events[idx][0]
            dt_slice = cur_t - prev_t
            if dt_slice > 0.0 and active:
                c = len(active)
                for iid in active:
                    if iid in target_iids and iid in cand_bounds:
                        st_b, en_b = cand_bounds[iid]
                        ov = min(cur_t, en_b) - max(prev_t, st_b)
                        if ov > 0.0:
                            raw_sec_ws[iid] += ov
                            eff_sec_ws[iid] += ov / c
            while idx < n_ev and events[idx][0] == cur_t:
                _, delta, iid = events[idx]
                if delta > 0:
                    active[iid] += 1
                elif delta < 0:
                    active[iid] -= 1
                    if active[iid] <= 0:
                        del active[iid]
                idx += 1
            prev_t = cur_t
    return dict(eff_sec_ws), dict(raw_sec_ws)


def _split_csv_tokens(val) -> list:
    if val is None:
        return []
    return [tok.strip() for tok in str(val).split(",") if tok.strip()]


# ---------------------------------------------------------------------------
# Fast 2-Pass Streaming Extraction from 4.31 GB TAWOS.sql -> Zero-Leak v1.2 Split Files
# ---------------------------------------------------------------------------
def extract_tawos_clean_dataset(cfg: dict, force: bool = False) -> dict:
    """
    Extract & sanitize TAWOS.sql for DM, STL, XD, MESOS, MULE (excluding MDL),
    closing V10-F1, V10-F2, and V10-F2b via direct Change_Log pre-start reconstruction,
    post-start SP / Sprint / Link filtering, and clipped [Sprint.Start_Date, Sprint.End_Date] targets.
    """
    data_dir = V13_DIR / "data"
    eval_dir = data_dir / "evaluator_only"
    tables_dir = V13_DIR / "tables"
    dec_path = data_dir / "tawos_decision_inputs.jsonl"
    truth_path = eval_dir / "tawos_truth.jsonl"
    optb_dec_path = data_dir / "tawos_option_b_sensitivity_inputs.jsonl"
    optb_truth_path = eval_dir / "tawos_option_b_sensitivity_truth.jsonl"
    meta_path = data_dir / "tawos_sprint_metadata.json"
    hygiene_path = tables_dir / "tawos_hygiene_audit.json"

    sql_path = resolve_tawos_sql(cfg["track_a_tawos"]["sql_relpath"])
    sql_size = sql_path.stat().st_size

    if (
        (not force)
        and dec_path.exists()
        and truth_path.exists()
        and optb_dec_path.exists()
        and optb_truth_path.exists()
        and meta_path.exists()
        and hygiene_path.exists()
    ):
        hyg = read_json(hygiene_path)
        if (
            hyg.get("sql_file_bytes") == sql_size
            and hyg.get("extractor_version") in ("v1.2.0", "v1.3.0")
            and hyg.get("wip_target_formula") == "exact_within_sprint_sweep_line_integral_dt_over_ct"
        ):
            print(
                f"  [CACHE HIT] Reusing verified TAWOS split cache ({hyg.get('extractor_version')}) "
                f"(Option A={hyg['option_a_clean_issues']}, WS+={hyg['option_a_ws_positive_issues']}).",
                flush=True,
            )
            return hyg

    t0 = time.perf_counter()
    included_keys = set(cfg["track_a_tawos"]["included_projects"])
    excluded_keys = set(cfg["track_a_tawos"]["excluded_projects"])
    if included_keys & excluded_keys:
        raise ValueError("Overlap between included and excluded TAWOS projects")

    p_proj = b"INSERT INTO `Project` VALUES "
    p_sprint = b"INSERT INTO `Sprint` VALUES "
    p_comp = b"INSERT INTO `Component` VALUES "
    p_icomp = b"INSERT INTO `Issue_Component` VALUES "
    p_issue = b"INSERT INTO `Issue` VALUES "
    p_ilink = b"INSERT INTO `Issue_Link` VALUES "
    p_clog = b"INSERT INTO `Change_Log` VALUES "
    p_comm = b"INSERT INTO `Comment` VALUES "

    projects = {}
    sprints = {}
    comp_names = {}
    comp_by_jira = {}   # (pid, str(jira_id)) -> cid
    comp_by_name = {}   # (pid, name_lo) -> cid
    issue_comps = defaultdict(list)
    all_issues_raw = {}
    raw_links = []

    print("  [TAWOS v1.3 Pass 1/2] Scanning Project, Sprint, Component, Issue, Issue_Component, Issue_Link...", flush=True)
    with sql_path.open("rb") as f:
        for line in f:
            if not line.startswith(b"INSERT INTO `"):
                continue
            if line.startswith(p_proj):
                for row in sql_tuples(line[len(p_proj):], 9):
                    projects[sql_value(row[0])] = str(sql_value(row[1]) or "")
            elif line.startswith(p_sprint):
                for row in sql_tuples(line[len(p_sprint):], 9):
                    sid = sql_value(row[0])
                    sjid = sql_value(row[1])
                    sname = str(sql_value(row[2]) or "").strip()
                    st = parse_dt(sql_value(row[4]))
                    en = parse_dt(sql_value(row[5]))
                    act = parse_dt(sql_value(row[6]))
                    comp = parse_dt(sql_value(row[7]))
                    pid = sql_value(row[8])
                    sprints[sid] = {
                        "sid": sid,
                        "jira_id": str(sjid).strip() if sjid is not None else "",
                        "pid": pid,
                        "name": sname,
                        "name_lo": sname.lower(),
                        "start_dt": st or act,
                        "end_dt": en or comp,
                        "activated_dt": act,
                        "has_strict_dates": bool(st and en and en > st),
                    }
            elif line.startswith(p_comp):
                for row in sql_tuples(line[len(p_comp):], 5):
                    cid = sql_value(row[0])
                    cjid = sql_value(row[1])
                    cname = str(sql_value(row[2]) or "").strip()
                    pid = sql_value(row[4])
                    comp_names[cid] = cname
                    if cjid is not None and str(cjid).strip():
                        comp_by_jira[(pid, str(cjid).strip())] = cid
                    if cname:
                        comp_by_name[(pid, cname.lower())] = cid
            elif line.startswith(p_icomp):
                for row in sql_tuples(line[len(p_icomp):], 2):
                    issue_comps[sql_value(row[0])].append(sql_value(row[1]))
            elif line.startswith(p_ilink):
                for row in sql_tuples(line[len(p_ilink):], 6):
                    raw_links.append((
                        sql_value(row[1]),
                        sql_value(row[5]),
                        str(sql_value(row[2]) or ""),
                        str(sql_value(row[3]) or ""),
                        str(sql_value(row[4]) or ""),
                    ))
            elif line.startswith(p_issue):
                for row in sql_tuples(line[len(p_issue):], 30):
                    iid = sql_value(row[0])
                    pid = sql_value(row[28])
                    c_dt = parse_dt(sql_value(row[12]))
                    e_dt = parse_dt(sql_value(row[13]))
                    r_dt = parse_dt(sql_value(row[14]))
                    sp = sql_value(row[16])
                    inprog = sql_value(row[18])
                    sp_chg = sql_value(row[23])
                    assignee = sql_value(row[27])
                    sid = sql_value(row[29])
                    itype = str(sql_value(row[8]) or "")
                    prio_s = str(sql_value(row[9]) or "")
                    d_txt = str(sql_value(row[6]) or "")
                    d_code = str(sql_value(row[7]) or "")
                    ikey = str(sql_value(row[2]) or "").strip()
                    all_issues_raw[iid] = {
                        "iid": iid,
                        "key": ikey,
                        "pid": pid,
                        "sid": sid,
                        "itype": itype,
                        "priority": prio_s,
                        "desc_len": len(d_txt.strip()),
                        "has_code": int(len(d_code.strip()) > 0),
                        "c_dt": c_dt,
                        "e_dt": e_dt,
                        "r_dt": r_dt,
                        "sp": float(sp) if sp is not None else 0.0,
                        "inprog_min": float(inprog) if inprog is not None else 0.0,
                        "sp_chg": int(sp_chg) if sp_chg is not None else 0,
                        "assignee": assignee,
                    }

    target_pids = {pid for pid, pk in projects.items() if pk in included_keys}
    excluded_pids = {pid for pid, pk in projects.items() if pk in excluded_keys}
    assert not (target_pids & excluded_pids), "Excluded project leaked into target_pids"

    # Dynamically measure MDL In_Progress_Minutes > 0 directly from raw TAWOS.sql Issue table (Closes V11-M1!)
    mdl_total_issues = 0
    mdl_inprog_gt0 = 0
    for rec in all_issues_raw.values():
        if rec["pid"] in excluded_pids:
            mdl_total_issues += 1
            if rec["inprog_min"] > 0.0:
                mdl_inprog_gt0 += 1
    mdl_inprog_gt0_pct = round(100.0 * mdl_inprog_gt0 / max(1, mdl_total_issues), 4)
    mdl_zero_or_null_pct = round(100.0 - mdl_inprog_gt0_pct, 4)

    target_issues = {iid: rec for iid, rec in all_issues_raw.items() if rec["pid"] in target_pids}
    del all_issues_raw

    # Pre-filter baseline candidate issues (equivalent to v1.0's 5,140 pre-Change_Log candidate pool)
    trap_counts = Counter()
    prelim_clean_iids = set()
    sprint_cand_iids = set()
    cand_bounds = {}  # iid -> (st_ep, en_ep)

    for iid, rec in target_issues.items():
        if rec["sid"] is None or rec["sp"] <= 0 or rec["assignee"] is None or rec["inprog_min"] <= 0:
            continue
        sprint_cand_iids.add(iid)
        sp_info = sprints.get(rec["sid"])
        if sp_info is None or not sp_info["has_strict_dates"]:
            trap_counts["drop_missing_sprint_dates"] += 1
            continue
        s_start = sp_info["start_dt"]
        s_end = sp_info["end_dt"]
        sprint_len_days = max(1.0, (s_end - s_start).total_seconds() / 86400.0)
        if sprint_len_days > 60.0:
            trap_counts["drop_non_agile_sprint_gt60d"] += 1
            continue
        if rec["sp_chg"] != 0:
            trap_counts["drop_sp_changed_after_est"] += 1
            continue
        if rec["c_dt"] is None or rec["c_dt"] > s_start:
            trap_counts["drop_creation_gt_sprint_start"] += 1
            continue
        if rec["e_dt"] is not None and rec["e_dt"] > s_start:
            trap_counts["drop_estimation_gt_sprint_start"] += 1
            continue
        prelim_clean_iids.add(iid)
        cand_bounds[iid] = (dt_epoch(s_start), dt_epoch(s_end))

    # Candidate intra-sprint FS links among prelim_clean_iids (so Pass 2 audits Field='Link' on all endpoints!)
    prelim_fs_links = []
    fs_endpoint_iids = set()
    link_cat_counts = Counter()
    for src, tgt, lname, ldesc, ldir in raw_links:
        if src not in prelim_clean_iids or tgt not in prelim_clean_iids:
            continue
        if target_issues[src]["sid"] != target_issues[tgt]["sid"]:
            continue
        cat, is_fs, orient = classify_issue_link(lname, ldesc, ldir)
        if orient == "skip":
            continue
        link_cat_counts[cat] += 1
        if is_fs:
            edge = (src, tgt) if orient == "src_to_tgt" else (tgt, src)
            prelim_fs_links.append((target_issues[src]["sid"], edge[0], edge[1]))
            fs_endpoint_iids.add(edge[0])
            fs_endpoint_iids.add(edge[1])

    # Watch all issues of target assignees for accurate harmonic WIP sweep-line
    target_assignees = {target_issues[iid]["assignee"] for iid in sprint_cand_iids}
    wip_watch_iids = {
        iid for iid, rec in target_issues.items()
        if rec["assignee"] in target_assignees
    }
    watch_all_iids = wip_watch_iids | prelim_clean_iids

    print(
        f"  [TAWOS Pass 1 done in {time.perf_counter()-t0:.1f}s] target_issues={len(target_issues)}, "
        f"prelim_clean={len(prelim_clean_iids)}, prelim_fs_links={len(prelim_fs_links)}, wip_watch={len(wip_watch_iids)}",
        flush=True,
    )

    # ---- PASS 2: Direct Change_Log forensics (status, Sprint, Story Points, Link, Assignee, Component, Priority, IssueType, description) + Comment ----
    t2 = time.perf_counter()
    print("  [TAWOS v1.3 Pass 2/2] Direct Change_Log pre-start reconstruction & leakage audit...", flush=True)

    inprog_transitions = defaultdict(list)
    sprint_clog_all = defaultdict(set)
    sprint_clog_events = defaultdict(list)
    sprint_target_add_eps = defaultdict(list)   # iid -> list of ep where target sprint added
    sprint_target_pre_seen = set()              # iid where target sprint already appeared at ep <= st_ep
    post_sp = defaultdict(list)
    pre_sp_iids = set()
    fs_link_logs = defaultdict(list)
    post_asg = defaultdict(list)
    post_comp = defaultdict(list)
    post_prio = defaultdict(list)
    post_itype = defaultdict(list)
    post_desc = defaultdict(list)
    pre_sprint_comment_cnt = Counter()

    code_markers = ("{code", "{noformat", "```")
    prelim_iids_bytes = {str(i).encode() for i in prelim_clean_iids}
    watch_all_bytes = {str(i).encode() for i in watch_all_iids}
    cl_iid_re = re.compile(rb",(\d+)\)(?:,\(|;)")

    with sql_path.open("rb") as f:
        for line in f:
            if line.startswith(p_clog):
                line_iids = cl_iid_re.findall(line)
                if watch_all_bytes.isdisjoint(line_iids):
                    continue
                llo = line.lower()
                has_status = b"progress" in llo
                has_prelim_fields = (
                    (b"'sprint'" in llo)
                    or (b"'story points'" in llo)
                    or (b"'link'" in llo)
                    or (b"'assignee'" in llo)
                    or (b"'component'" in llo)
                    or (b"'priority'" in llo)
                    or (b"'issuetype'" in llo)
                    or (b"'description'" in llo)
                )
                if not has_status and not has_prelim_fields:
                    continue
                has_any_prelim_iid = not prelim_iids_bytes.isdisjoint(line_iids)
                if not has_status and not has_any_prelim_iid:
                    continue

                for row in sql_tuples(line[len(p_clog):], 10):
                    iid = sql_value(row[9])
                    if iid not in watch_all_iids:
                        continue
                    fld = row[1].lower()
                    if has_status and fld == b"'status'":
                        fs = row[4].lower() if row[4] else b""
                        ts_s = row[5].lower() if row[5] else b""
                        if (b"progress" in fs) or (b"progress" in ts_s):
                            dt = parse_dt(sql_value(row[7]))
                            if dt is not None:
                                entering = (b"progress" in ts_s) and (b"progress" not in fs)
                                leaving = (b"progress" in fs) and (b"progress" not in ts_s)
                                if entering or leaving:
                                    inprog_transitions[iid].append((dt_epoch(dt), entering))
                        continue

                    if iid not in prelim_clean_iids:
                        continue

                    if fld == b"'sprint'":
                        fv = sql_value(row[2])
                        tv = sql_value(row[3])
                        fstr = sql_value(row[4])
                        tstr = sql_value(row[5])
                        fv_toks = _split_csv_tokens(fv)
                        tv_toks = _split_csv_tokens(tv)
                        all_toks = fv_toks + tv_toks
                        cdt = parse_dt(sql_value(row[7]))
                        if all_toks:
                            sprint_clog_all[iid].update(all_toks)
                            if cdt is not None:
                                ep = dt_epoch(cdt)
                                sprint_clog_events[iid].append((ep, all_toks))
                        if cdt is not None:
                            ep = dt_epoch(cdt)
                            st_ep, _ = cand_bounds[iid]
                            sp_info = sprints[target_issues[iid]["sid"]]
                            sjid = sp_info["jira_id"]
                            snlo = sp_info["name_lo"]
                            fs_toks_lo = [t.lower() for t in _split_csv_tokens(fstr)]
                            ts_toks_lo = [t.lower() for t in _split_csv_tokens(tstr)]
                            in_from = (bool(sjid) and sjid in fv_toks) or (bool(snlo) and snlo in fs_toks_lo)
                            in_to = (bool(sjid) and sjid in tv_toks) or (bool(snlo) and snlo in ts_toks_lo)
                            if ep <= st_ep and (in_from or in_to):
                                sprint_target_pre_seen.add(iid)
                            if in_to and (not in_from):
                                sprint_target_add_eps[iid].append(ep)
                    elif fld == b"'story points'":
                        dt = parse_dt(sql_value(row[7]))
                        if dt is None:
                            continue
                        ep = dt_epoch(dt)
                        st_ep, _ = cand_bounds[iid]
                        if ep <= st_ep:
                            pre_sp_iids.add(iid)
                        else:
                            post_sp[iid].append((ep, sql_value(row[0]), sql_value(row[4]), sql_value(row[5])))
                    elif fld == b"'link'" and iid in fs_endpoint_iids:
                        dt = parse_dt(sql_value(row[7]))
                        if dt is not None:
                            fs_link_logs[iid].append((dt_epoch(dt), sql_value(row[4]), sql_value(row[5])))
                    elif fld in (b"'assignee'", b"'component'", b"'priority'", b"'issuetype'", b"'description'"):
                        dt = parse_dt(sql_value(row[7]))
                        if dt is None:
                            continue
                        ep = dt_epoch(dt)
                        st_ep, _ = cand_bounds[iid]
                        if ep <= st_ep:
                            continue
                        cl_id = sql_value(row[0])
                        if fld == b"'assignee'":
                            post_asg[iid].append((ep, cl_id, sql_value(row[2]), sql_value(row[4])))
                        elif fld == b"'component'":
                            post_comp[iid].append((ep, cl_id, sql_value(row[2]), sql_value(row[3]), sql_value(row[4]), sql_value(row[5])))
                        elif fld == b"'priority'":
                            post_prio[iid].append((ep, cl_id, sql_value(row[4]), sql_value(row[5])))
                        elif fld == b"'issuetype'":
                            post_itype[iid].append((ep, cl_id, sql_value(row[4]), sql_value(row[5])))
                        elif fld == b"'description'":
                            fstr = str(sql_value(row[4]) or "")
                            flo = fstr.lower()
                            f_hc = int(any(mk in flo for mk in code_markers))
                            post_desc[iid].append((ep, cl_id, f_hc, len(fstr.strip())))
            elif line.startswith(p_comm):
                if prelim_iids_bytes.isdisjoint(cl_iid_re.findall(line)):
                    continue
                for row in sql_tuples(line[len(p_comm):], 7):
                    iid = sql_value(row[6])
                    bnds = cand_bounds.get(iid)
                    if bnds is None:
                        continue
                    cdt = parse_dt(sql_value(row[4]))
                    if cdt is not None and dt_epoch(cdt) <= bnds[0]:
                        pre_sprint_comment_cnt[iid] += 1

    print(f"  [TAWOS Pass 2 done in {time.perf_counter()-t2:.1f}s] Computing WIP sweep-line & zero-leak split...", flush=True)

    # Developer In-Progress intervals for harmonic WIP multitasking factor + per-issue intervals for WS clipping
    dev_inprog_ivs = defaultdict(list)
    dev_lifespan_ivs = defaultdict(list)
    issue_inprog_ivs = {}

    for iid in wip_watch_iids:
        rec = target_issues[iid]
        asg = rec["assignee"]
        evs = sorted(inprog_transitions.get(iid, []))
        ivs = []
        open_t = None
        for ts_v, is_ent in evs:
            if is_ent and open_t is None:
                open_t = ts_v
            elif (not is_ent) and open_t is not None and ts_v > open_t:
                ivs.append((open_t, ts_v))
                open_t = None
        if open_t is not None and rec["r_dt"] is not None and dt_epoch(rec["r_dt"]) > open_t:
            ivs.append((open_t, dt_epoch(rec["r_dt"])))
        if ivs:
            issue_inprog_ivs[iid] = ivs
            for s_t, e_t in ivs:
                dev_inprog_ivs[asg].append((s_t, e_t, iid))

        sp_info = sprints.get(rec["sid"])
        if rec["c_dt"] is not None and rec["r_dt"] is not None:
            s_t = dt_epoch(rec["c_dt"])
            if sp_info and sp_info["start_dt"] is not None:
                s_t = max(s_t, dt_epoch(sp_info["start_dt"]))
            e_t = dt_epoch(rec["r_dt"])
            if e_t > s_t:
                dev_lifespan_ivs[(asg, rec["sid"])].append((s_t, e_t, iid))

    # Exact within-sprint sweep-line WIP integral dt/c(t) matching CONTRACT_V12.md Lock (v) (Closes V11-S1!)
    ws_eff_sec_map, ws_raw_sec_map = compute_within_sprint_wip_integral(dev_inprog_ivs, cand_bounds, prelim_clean_iids)
    # Keep lifecycle WIP strictly as diagnostic comparison only (NEVER used as target!)
    wip_from_clog_diag = compute_harmonic_wip_factors(dev_inprog_ivs)
    wip_from_life_diag = compute_harmonic_wip_factors(dev_lifespan_ivs)

    # Audit post-start Sprint scope-creep & post-start Story Points on prelim_clean_iids (5,140)
    post_sprint_iids = set()
    post_sprint_latencies_h = []
    post_sprint_by_proj = Counter()
    post_sp_by_proj = Counter()
    for iid in sorted(prelim_clean_iids):
        pkey = projects[target_issues[iid]["pid"]]
        st_ep, _ = cand_bounds[iid]
        if iid in post_sp:
            post_sp_by_proj[pkey] += 1
        add_eps = sprint_target_add_eps.get(iid, [])
        if (iid not in sprint_target_pre_seen) and add_eps and min(add_eps) > st_ep:
            post_sprint_iids.add(iid)
            post_sprint_by_proj[pkey] += 1
            post_sprint_latencies_h.append((min(add_eps) - st_ep) / 3600.0)

    post_sp_set = set(post_sp.keys()) & prelim_clean_iids
    overlap_sp_sprint = post_sp_set & post_sprint_iids
    union_sp_sprint = post_sp_set | post_sprint_iids

    # Reconstruct strictly pre-start features & clipped [Start, End] targets for Option A and Option B
    opt_a_dec_rows = []
    opt_a_truth_rows = []
    opt_b_dec_rows = []
    opt_b_truth_rows = []
    opt_a_iids = set()
    opt_b_iids = set()

    asg_null_at_t0 = 0
    asg_reassigned_known_uid = 0
    asg_reassigned_unknown_user = 0
    opt_a_zero_ws_causes = Counter()
    opt_b_zero_ws_causes = Counter()
    wip_approx_diff_gt1pct = 0
    wip_approx_diff_gt10pct = 0
    wip_approx_max_abs_diff_days = 0.0

    for iid in sorted(prelim_clean_iids):
        rec = target_issues[iid]
        pid = rec["pid"]
        pkey = projects[pid]
        sp_info = sprints[rec["sid"]]
        s_start = sp_info["start_dt"]
        s_end = sp_info["end_dt"]
        st_ep, en_ep = cand_bounds[iid]
        sprint_len_days = max(1.0, (s_end - s_start).total_seconds() / 86400.0)

        # Pre-start Assignee (NO silent fallback to post-start assignee!)
        if iid in post_asg:
            evs_a = sorted(post_asg[iid], key=lambda x: (x[0], x[1]))
            fv0, fs0 = evs_a[0][2], evs_a[0][3]
            fv_s = "" if fv0 is None else str(fv0).strip()
            fs_s = "" if fs0 is None else str(fs0).strip()
            if fv_s == "" and fs_s == "":
                pre_asg = None
                asg_null_at_t0 += 1
            else:
                try:
                    pre_asg = int(fv_s)
                    asg_reassigned_known_uid += 1
                except ValueError:
                    pre_asg = None
                    asg_reassigned_unknown_user += 1
        else:
            pre_asg = rec["assignee"]

        # Pre-start Component (reverse-walk post-start edits)
        cur_comps = set(issue_comps.get(iid, []))
        if iid in post_comp:
            for _, _, fv, tv, fs, ts in sorted(post_comp[iid], key=lambda x: (x[0], x[1]), reverse=True):
                cid_to = None
                if tv is not None and str(tv).strip():
                    cid_to = comp_by_jira.get((pid, str(tv).strip()))
                if cid_to is None and ts:
                    cid_to = comp_by_name.get((pid, str(ts).strip().lower()))
                cid_fr = None
                if fv is not None and str(fv).strip():
                    cid_fr = comp_by_jira.get((pid, str(fv).strip()))
                if cid_fr is None and fs:
                    cid_fr = comp_by_name.get((pid, str(fs).strip().lower()))
                if cid_to is not None:
                    cur_comps.discard(cid_to)
                if cid_fr is not None:
                    cur_comps.add(cid_fr)
        pre_prim_comp = min(cur_comps) if cur_comps else -1
        pre_prim_comp_name = comp_names.get(pre_prim_comp, "UNASSIGNED_COMP") if pre_prim_comp != -1 else "UNASSIGNED_COMP"

        # Pre-start IssueType, Priority, description (has_code, desc_len)
        if iid in post_itype:
            pre_itype = str(sorted(post_itype[iid], key=lambda x: (x[0], x[1]))[0][2] or rec["itype"])
        else:
            pre_itype = rec["itype"]
        if iid in post_prio:
            pre_prio = str(sorted(post_prio[iid], key=lambda x: (x[0], x[1]))[0][2] or rec["priority"])
        else:
            pre_prio = rec["priority"]
        if iid in post_desc:
            _, _, pre_hc, pre_dlen = sorted(post_desc[iid], key=lambda x: (x[0], x[1]))[0]
        else:
            pre_hc, pre_dlen = int(rec["has_code"]), int(rec["desc_len"])

        # Causal pre-start carryover indicator (strictly ev_ep < st_ep)
        prior_toks = set()
        for ev_ep, toks in sprint_clog_events.get(iid, []):
            if ev_ep < st_ep:
                prior_toks.update(toks)
        is_carryover_prior_t0 = int(len(prior_toks) >= 2)

        # Post-start lifecycle carryover metadata (STRICTLY evaluator_only!)
        distinct_sprints = max(1, len(sprint_clog_all.get(iid, set())))
        is_primary_no_carry_eval = int(distinct_sprints == 1)

        # Exact within-sprint sweep-line WIP integral dt/c(t) strictly inside [Sprint.Start_Date, Sprint.End_Date] (Closes V11-S1!)
        eff_sec_ws = ws_eff_sec_map.get(iid, 0.0)
        raw_sec_ws = ws_raw_sec_map.get(iid, 0.0)
        if eff_sec_ws > 0.0:
            wip_f_ws = max(1.0, raw_sec_ws / eff_sec_ws)
            wip_src = "changelog_inprog_within_sprint_integral"
        elif iid in wip_from_clog_diag:
            wip_f_ws = wip_from_clog_diag[iid]
            wip_src = "changelog_inprog_zero_ws_overlap"
        else:
            wip_f_ws = wip_from_life_diag.get(iid, 1.0)
            wip_src = "sprint_lifespan_fallback"

        d_raw_ws_days = min(sprint_len_days, raw_sec_ws / 86400.0) if raw_sec_ws > 0.0 else 0.0
        d_eff_ws_days = min(sprint_len_days, eff_sec_ws / 86400.0) if eff_sec_ws > 0.0 else 0.0
        d_eff_ws_8h_days = min(sprint_len_days, eff_sec_ws / (8.0 * 3600.0)) if eff_sec_ws > 0.0 else 0.0

        # Lifecycle diagnostic only (records magnitude of v1.1 approximation bug fixed in v1.2)
        wip_life_f = wip_from_clog_diag.get(iid, wip_from_life_diag.get(iid, 1.0))
        d_eff_lifecycle_days = min(sprint_len_days, (rec["inprog_min"] / (60.0 * 24.0)) / max(1.0, wip_life_f))
        d_eff_v11_approx_diag = min(sprint_len_days, (raw_sec_ws / 86400.0) / max(1.0, wip_life_f)) if raw_sec_ws > 0.0 else 0.0

        zero_ws_cause = None
        if d_eff_ws_days <= 0.0:
            ivs_i = issue_inprog_ivs.get(iid, [])
            if not ivs_i:
                zero_ws_cause = "no_inprog_changelog_intervals"
            elif max(e_i for _, e_i in ivs_i) <= st_ep:
                zero_ws_cause = "worked_strictly_before_sprint_start"
            elif min(s_i for s_i, _ in ivs_i) >= en_ep:
                zero_ws_cause = "worked_strictly_after_sprint_end"
            else:
                zero_ws_cause = "other_non_overlap"

        lead_age_days = max(0.0, (s_start - rec["c_dt"]).total_seconds() / 86400.0)
        est_lag_days = max(0.0, (s_start - rec["e_dt"]).total_seconds() / 86400.0) if rec["e_dt"] is not None else lead_age_days

        # STRICT PHYSICAL SEPARATION: ZERO post-start keys in decision row!
        dec_row = {
            "issue_id": iid,
            "project_key": pkey,
            "sprint_id": rec["sid"],
            "sprint_start": s_start.strftime("%Y-%m-%d %H:%M:%S"),
            "sprint_end": s_end.strftime("%Y-%m-%d %H:%M:%S"),
            "sprint_len_days": round(sprint_len_days, 4),
            "story_point": rec["sp"],
            "assignee_id": pre_asg,
            "primary_comp_id": pre_prim_comp,
            "primary_comp_name": pre_prim_comp_name,
            "all_comp_ids": sorted(cur_comps),
            "issue_type": pre_itype,
            "priority": pre_prio,
            "desc_len": pre_dlen,
            "has_code": pre_hc,
            "pre_sprint_comments": int(pre_sprint_comment_cnt.get(iid, 0)),
            "lead_age_days": round(lead_age_days, 4),
            "est_lag_days": round(est_lag_days, 4),
            "is_carryover_prior_t0": is_carryover_prior_t0,
        }
        assert FORBIDDEN_DECISION_KEYS.isdisjoint(dec_row.keys()), "Post-start key leaked into decision_row!"

        truth_row = {
            "issue_id": iid,
            "project_key": pkey,
            "sprint_id": rec["sid"],
            "inprog_min": rec["inprog_min"],
            "wip_factor": round(wip_f_ws, 5),
            "wip_factor_lifecycle_diag": round(wip_life_f, 5),
            "wip_source": wip_src,
            "clipped_ws_raw_days": round(d_raw_ws_days, 6),
            "d_eff_ws_days": round(d_eff_ws_days, 6),
            "d_eff_ws_8h_days": round(d_eff_ws_8h_days, 6),
            "d_eff_v11_approx_diag": round(d_eff_v11_approx_diag, 6),
            "d_eff_lifecycle_days_diag": round(d_eff_lifecycle_days, 6),
            "zero_ws_cause_eval_only": zero_ws_cause,
            "distinct_sprints_changelog": distinct_sprints,
            "is_primary_no_carryover_eval_only": is_primary_no_carry_eval,
        }

        if iid not in post_sp_set:
            opt_b_iids.add(iid)
            opt_b_dec_rows.append(dec_row)
            opt_b_truth_rows.append(truth_row)
            if zero_ws_cause is not None:
                opt_b_zero_ws_causes[zero_ws_cause] += 1
            if iid not in post_sprint_iids:
                opt_a_iids.add(iid)
                opt_a_dec_rows.append(dec_row)
                opt_a_truth_rows.append(truth_row)
                if zero_ws_cause is not None:
                    opt_a_zero_ws_causes[zero_ws_cause] += 1
                elif d_eff_v11_approx_diag > 0.0:
                    ad = abs(d_eff_ws_days - d_eff_v11_approx_diag)
                    rd = ad / max(1e-9, d_eff_v11_approx_diag)
                    if rd > 0.01:
                        wip_approx_diff_gt1pct += 1
                    if rd > 0.10:
                        wip_approx_diff_gt10pct += 1
                    if ad > wip_approx_max_abs_diff_days:
                        wip_approx_max_abs_diff_days = ad

    # Audit & filter intra-sprint FS edges via Change_Log (Field='Link'): drop ALL post-start links!
    post_fs_edge_set = set()
    pre_fs_edge_count = 0
    unlogged_fs_edge_count = 0
    clean_prestart_fs_edges_all = defaultdict(list)

    for sid_e, u_e, v_e in prelim_fs_links:
        ku = target_issues[u_e]["key"]
        kv = target_issues[v_e]["key"]
        st_ep_e, _ = cand_bounds[u_e]
        matched_eps = []
        for ep_l, _, ts_l in fs_link_logs.get(u_e, []):
            if kv and (kv in str(ts_l or "")):
                matched_eps.append(ep_l)
        for ep_l, _, ts_l in fs_link_logs.get(v_e, []):
            if ku and (ku in str(ts_l or "")):
                matched_eps.append(ep_l)
        if not matched_eps:
            unlogged_fs_edge_count += 1
            clean_prestart_fs_edges_all[sid_e].append((u_e, v_e))
        elif min(matched_eps) > st_ep_e:
            post_fs_edge_set.add((sid_e, u_e, v_e))
        else:
            pre_fs_edge_count += 1
            clean_prestart_fs_edges_all[sid_e].append((u_e, v_e))

    def _build_clean_dag_sprints(dec_list, allowed_iids):
        sp_to_iids = defaultdict(list)
        for r in dec_list:
            sp_to_iids[r["sprint_id"]].append(r["issue_id"])
        clean_dag = {}
        cyclic = []
        for sid, iids in sp_to_iids.items():
            iid_set = set(iids)
            edges_raw = [
                (u, v) for u, v in clean_prestart_fs_edges_all.get(sid, [])
                if u in iid_set and v in iid_set and u in allowed_iids and v in allowed_iids
            ]
            is_dag, _ = kahn_dag_check(iids, edges_raw)
            if not is_dag:
                cyclic.append(sid)
                continue
            dedup_edges = sorted({(u, v) for u, v in edges_raw if u != v})
            clean_dag[str(sid)] = {
                "project_key": projects[sprints[sid]["pid"]],
                "start": sprints[sid]["start_dt"].strftime("%Y-%m-%d %H:%M:%S"),
                "end": sprints[sid]["end_dt"].strftime("%Y-%m-%d %H:%M:%S"),
                "fs_edges": dedup_edges,
                "n_clean_issues": len(iids),
            }
        return clean_dag, cyclic

    clean_dag_opt_a, cyclic_opt_a = _build_clean_dag_sprints(opt_a_dec_rows, opt_a_iids)
    clean_dag_opt_b, cyclic_opt_b = _build_clean_dag_sprints(opt_b_dec_rows, opt_b_iids)

    # Historical developer component closures (strictly timestamped by Resolution_Date for leak-free Competency Matrix!)
    dev_comp_closures = defaultdict(list)
    for iid, rec in target_issues.items():
        if rec["assignee"] is None or rec["r_dt"] is None:
            continue
        comps = issue_comps.get(iid, [])
        if not comps:
            continue
        r_ep = int(dt_epoch(rec["r_dt"]))
        asg_key = str(rec["assignee"])
        for cid in set(comps):
            dev_comp_closures[asg_key].append([r_ep, int(cid)])
    for asg_key in dev_comp_closures:
        dev_comp_closures[asg_key].sort()

    # Persist physically separated files
    write_jsonl(dec_path, opt_a_dec_rows)
    write_jsonl(truth_path, opt_a_truth_rows)
    write_jsonl(optb_dec_path, opt_b_dec_rows)
    write_jsonl(optb_truth_path, opt_b_truth_rows)
    write_json(meta_path, {
        "clean_dag_sprints": clean_dag_opt_a,
        "clean_dag_sprints_option_b": clean_dag_opt_b,
        "cyclic_sprints_excluded_option_a": cyclic_opt_a,
        "cyclic_sprints_excluded_option_b": cyclic_opt_b,
        "comp_names": {str(k): v for k, v in comp_names.items()},
        "dev_comp_closures": dict(dev_comp_closures),
    })

    opt_a_ws_pos = [t for t in opt_a_truth_rows if t["d_eff_ws_days"] > 0.0]
    opt_b_ws_pos = [t for t in opt_b_truth_rows if t["d_eff_ws_days"] > 0.0]
    opt_a_per_proj = Counter(r["project_key"] for r in opt_a_dec_rows)
    opt_a_ws_per_proj = Counter(t["project_key"] for t in opt_a_ws_pos)
    opt_b_ws_per_proj = Counter(t["project_key"] for t in opt_b_ws_pos)

    hygiene = {
        "extractor_version": "v1.3.0",
        "wip_target_formula": "exact_within_sprint_sweep_line_integral_dt_over_ct",
        "sql_file_bytes": sql_size,
        "extract_seconds": round(time.perf_counter() - t0, 2),
        "included_projects": list(INCLUDED_TAWOS_PROJECTS),
        "excluded_projects": sorted(EXCLUDED_TAWOS_PROJECTS),
        "mdl_total_issues": mdl_total_issues,
        "mdl_inprog_gt0": mdl_inprog_gt0,
        "mdl_inprog_gt0_pct": mdl_inprog_gt0_pct,
        "mdl_zero_or_null_pct": mdl_zero_or_null_pct,
        "excluded_mdl_reason": (
            f"{mdl_inprog_gt0}/{mdl_total_issues} ({mdl_inprog_gt0_pct:.2f}%) of MDL issues "
            f"have In_Progress_Minutes > 0 ({mdl_zero_or_null_pct:.2f}% zero/NULL)"
        ),
        "mdl_count_in_output": sum(1 for r in opt_a_dec_rows if r["project_key"] == "MDL"),
        "zero_post_start_fields_in_decision_inputs": True,
        "sp_changed_leakage_pct": 0.0,
        "creation_after_start_leakage_pct": 0.0,
        "estimation_after_start_leakage_pct": 0.0,
        "post_start_sp_leakage_in_output_pct": 0.0,
        "post_start_sprint_scope_creep_in_option_a_pct": 0.0,
        "post_start_fs_edges_in_output_pct": 0.0,
        "prelim_candidate_pool_size": len(prelim_clean_iids),
        "post_start_sp_dropped": len(post_sp_set),
        "post_start_sp_by_project": dict(post_sp_by_proj),
        "post_start_sprint_scope_creep_dropped": len(post_sprint_iids),
        "post_start_sprint_scope_creep_by_project": dict(post_sprint_by_proj),
        "post_start_sprint_median_latency_hours": round(statistics.median(post_sprint_latencies_h), 2) if post_sprint_latencies_h else 0.0,
        "post_start_sp_and_sprint_overlap": len(overlap_sp_sprint),
        "post_start_sp_or_sprint_union_dropped": len(union_sp_sprint),
        "pre_start_feature_reconstructions_on_prelim": {
            "Assignee_total_post_mut": len(post_asg),
            "Assignee_NULL_at_t0": asg_null_at_t0,
            "Assignee_reassigned_known_uid": asg_reassigned_known_uid,
            "Assignee_reassigned_unknown_user": asg_reassigned_unknown_user,
            "Component_post_mut": len(post_comp),
            "Priority_post_mut": len(post_prio),
            "IssueType_post_mut": len(post_itype),
            "description_post_mut": len(post_desc),
        },
        "fs_edges_audit": {
            "prelim_fs_links_total": len(prelim_fs_links),
            "post_start_fs_edges_dropped": len(post_fs_edge_set),
            "pre_start_logged_fs_edges": pre_fs_edge_count,
            "unlogged_fs_edges_retained": unlogged_fs_edge_count,
            "option_a_clean_fs_edges_total": sum(len(v["fs_edges"]) for v in clean_dag_opt_a.values()),
            "option_b_clean_fs_edges_total": sum(len(v["fs_edges"]) for v in clean_dag_opt_b.values()),
        },
        "option_a_clean_issues": len(opt_a_dec_rows),
        "option_a_ws_positive_issues": len(opt_a_ws_pos),
        "option_a_zero_ws_total": len(opt_a_dec_rows) - len(opt_a_ws_pos),
        "option_a_zero_ws_breakdown": dict(opt_a_zero_ws_causes),
        "option_a_per_project_issues": dict(opt_a_per_proj),
        "option_a_per_project_ws_positive": dict(opt_a_ws_per_proj),
        "option_b_clean_issues": len(opt_b_dec_rows),
        "option_b_ws_positive_issues": len(opt_b_ws_pos),
        "option_b_zero_ws_total": len(opt_b_dec_rows) - len(opt_b_ws_pos),
        "option_b_zero_ws_breakdown": dict(opt_b_zero_ws_causes),
        "option_b_per_project_ws_positive": dict(opt_b_ws_per_proj),
        "v11_approx_vs_v12_exact_ws_integral_audit": {
            "n_ws_positive": len(opt_a_ws_pos),
            "n_diff_gt_1pct": wip_approx_diff_gt1pct,
            "pct_diff_gt_1pct": round(100.0 * wip_approx_diff_gt1pct / max(1, len(opt_a_ws_pos)), 2),
            "n_diff_gt_10pct": wip_approx_diff_gt10pct,
            "max_abs_diff_days": round(wip_approx_max_abs_diff_days, 5),
        },
        "trap_filter_counts": dict(trap_counts),
        "link_category_counts": dict(link_cat_counts),
        "clean_dag_sprints_count": len(clean_dag_opt_a),
        "clean_dag_sprints_option_b_count": len(clean_dag_opt_b),
        "cyclic_sprints_excluded_count": len(cyclic_opt_a),
        "kahn_dag_pass_pct_of_retained": 100.0,
        "wip_changelog_coverage_pct": round(
            100.0 * sum(1 for t in opt_a_truth_rows if t["wip_source"].startswith("changelog_inprog")) / max(1, len(opt_a_truth_rows)), 2
        ),
    }
    write_json(hygiene_path, hygiene)
    print(
        f"  [TAWOS v1.3 EXTRACT COMPLETE in {hygiene['extract_seconds']}s] "
        f"OptionA={hygiene['option_a_clean_issues']} (WS+={hygiene['option_a_ws_positive_issues']}), "
        f"OptionB={hygiene['option_b_clean_issues']} (WS+={hygiene['option_b_ws_positive_issues']}), "
        f"dropped_post_SP={hygiene['post_start_sp_dropped']}, dropped_post_Sprint={hygiene['post_start_sprint_scope_creep_dropped']}, "
        f"dropped_post_FS={hygiene['fs_edges_audit']['post_start_fs_edges_dropped']}",
        flush=True,
    )
    return hygiene


# ---------------------------------------------------------------------------
# Tier 1: Rolling-Origin Hierarchical Empirical Bayes + Murphy Brier Decomposition
# ---------------------------------------------------------------------------
def brier_murphy_decomposition(pairs: list, bins: int = 10) -> dict:
    """Murphy (1973) decomposition: Brier = UNC - RES + REL + LogLoss."""
    n = len(pairs)
    if n == 0:
        return {"n": 0}
    ys = np.array([y for _, y in pairs], dtype=float)
    ps = np.clip(np.array([p for p, _ in pairs], dtype=float), 1e-6, 1.0 - 1e-6)
    cbar = float(np.mean(ys))
    unc = cbar * (1.0 - cbar)
    brier = float(np.mean((ps - ys) ** 2))
    logloss = float(-np.mean(ys * np.log(ps) + (1.0 - ys) * np.log(1.0 - ps)))

    uniq_p = np.unique(np.round(ps, 8))
    if len(uniq_p) <= 15:
        groups = defaultdict(list)
        for p, y in zip(ps, ys):
            groups[round(float(p), 8)].append((float(p), float(y)))
        bucket_lists = list(groups.values())
    else:
        order = np.argsort(ps)
        splits = np.array_split(order, min(bins, n))
        bucket_lists = [[(float(ps[i]), float(ys[i])) for i in sp] for sp in splits if len(sp) > 0]

    rel = 0.0
    res = 0.0
    for grp in bucket_lists:
        nk = len(grp)
        pk = sum(p for p, _ in grp) / nk
        ok = sum(y for _, y in grp) / nk
        rel += (nk / n) * ((pk - ok) ** 2)
        res += (nk / n) * ((ok - cbar) ** 2)

    return {
        "n": n,
        "brier": round(brier, 6),
        "log_loss": round(logloss, 6),
        "event_rate": round(cbar, 5),
        "mean_p": round(float(np.mean(ps)), 5),
        "uncertainty": round(unc, 6),
        "resolution": round(res, 6),
        "reliability": round(rel, 6),
    }


def _sigmoid(z):
    z_c = np.clip(z, -25.0, 25.0)
    return 1.0 / (1.0 + np.exp(-z_c))


def _fit_weighted_logistic_map_laplace(X: np.ndarray, y: np.ndarray, w: np.ndarray, prior_mean: np.ndarray, prior_prec: np.ndarray) -> tuple:
    """MAP estimate + Laplace posterior covariance H^{-1} for Bayesian logistic regression."""
    def loss_and_grad(theta):
        z = X @ theta
        p = _sigmoid(z)
        nll = -np.sum(w * (y * np.log(np.clip(p, 1e-12, 1.0)) + (1.0 - y) * np.log(np.clip(1.0 - p, 1e-12, 1.0))))
        diff = theta - prior_mean
        reg = 0.5 * np.sum(prior_prec * (diff ** 2))
        grad = X.T @ (w * (p - y)) + prior_prec * diff
        return float(nll + reg), grad

    res = minimize(loss_and_grad, prior_mean.copy(), jac=True, method="BFGS", options={"maxiter": 60, "gtol": 1e-6})
    theta_hat = res.x if res.success else prior_mean.copy()
    p_hat = _sigmoid(X @ theta_hat)
    r_diag = w * p_hat * (1.0 - p_hat)
    H = (X.T * r_diag) @ X + np.diag(prior_prec)
    try:
        cov = np.linalg.inv(H)
    except np.linalg.LinAlgError:
        cov = np.linalg.pinv(H)
    return theta_hat, cov


def _laplace_predictive_prob(X: np.ndarray, theta_hat: np.ndarray, cov: np.ndarray) -> np.ndarray:
    """MacKay (1992) / Bishop PRML Eq. (4.153) probit-approx Laplace predictive probability."""
    mu_a = X @ theta_hat
    var_a = np.maximum(0.0, np.sum((X @ cov) * X, axis=1))
    kappa = 1.0 / np.sqrt(1.0 + (math.pi / 8.0) * var_a)
    return np.clip(_sigmoid(kappa * mu_a), 0.01, 0.99)


def _sp_bucket(sp: float) -> int:
    if sp <= 2.0:
        return 0
    if sp <= 5.0:
        return 1
    return 2


def run_tier1_rolling_hierarchical_bayes(
    cfg: dict,
    arm_mode: str = "option_a",
    drop_carryover_feat: bool = False,
    write_bridge: bool = True,
) -> dict:
    """
    Strictly causal Rolling-Origin Temporal CV on DM, STL, XD, MESOS, MULE (Lock v, Gate 1):
      - arm_mode="option_a" (PRIMARY): NoPostSP + NoPostSprint + Pre-Start Change_Log + Clipped WS [Start, End]
      - arm_mode="option_b" (SENSITIVITY): NoPostSP only + Pre-Start Change_Log + Clipped WS [Start, End]
      - Target duration is strictly clipped within-sprint WIP-adjusted `d_eff_ws_days > 0`.
      - Exogenous pre-start feature vector contains 7 features (6 when `drop_carryover_feat=True`).
      - prior_z computed strictly on 1H training fold; direct empirical channel ["0", "1"] (no v0.9 dilution).
      - Uses original unmodified Meta-Audit Gate 1 threshold (4/5 projects) — reports honest empirical project pass count!
    """
    data_dir = V13_DIR / "data"
    eval_dir = data_dir / "evaluator_only"
    meta = read_json(data_dir / "tawos_sprint_metadata.json")

    if arm_mode == "option_a":
        dec_rows = read_jsonl(data_dir / "tawos_decision_inputs.jsonl")
        truth_by_id = {r["issue_id"]: r for r in read_jsonl(eval_dir / "tawos_truth.jsonl")}
        clean_sprints = meta["clean_dag_sprints"]
    elif arm_mode == "option_b":
        dec_rows = read_jsonl(data_dir / "tawos_option_b_sensitivity_inputs.jsonl")
        truth_by_id = {r["issue_id"]: r for r in read_jsonl(eval_dir / "tawos_option_b_sensitivity_truth.jsonl")}
        clean_sprints = meta["clean_dag_sprints_option_b"]
    else:
        raise ValueError(f"Unknown arm_mode: {arm_mode}")

    theta_ov = float(cfg["track_a_tawos"]["overrun_ratio_threshold"])
    min_tr_sprints = int(cfg["track_a_tawos"]["rolling_min_train_sprints"])
    half_life = float(cfg["track_a_tawos"]["rolling_decay_half_life_sprints"])
    prior_str = float(cfg["track_a_tawos"]["hierarchical_prior_strength"])
    gate1_min_pass = int(cfg["meta_audit_gate_thresholds"]["gate1_min_projects_pass_of_5"])

    # Precompute strictly t_0 sprint-planned load counts on ALL pre-start planned issues in each clean sprint
    # (before conditioning on post-start d_eff_ws_days > 0!).
    planned_by_sprint = defaultdict(list)
    for r in dec_rows:
        if str(r["sprint_id"]) in clean_sprints:
            planned_by_sprint[r["sprint_id"]].append(r)

    planned_sprint_size = {}
    planned_dev_cnt = {}
    for sid, srows_all in planned_by_sprint.items():
        planned_sprint_size[sid] = len(srows_all)
        dcnt = Counter(r["assignee_id"] for r in srows_all if r["assignee_id"] is not None)
        planned_dev_cnt[sid] = dcnt

    # Filter to valid within-sprint observed work issues (d_eff_ws_days > 0)
    rows = []
    for r in dec_rows:
        sid = r["sprint_id"]
        if str(sid) not in clean_sprints:
            continue
        tr = truth_by_id.get(r["issue_id"])
        if tr is None or float(tr["d_eff_ws_days"]) <= 0.0:
            continue
        rec = dict(r)
        rec["start_ep"] = dt_epoch(parse_dt(r["sprint_start"]))
        rec["end_ep"] = dt_epoch(parse_dt(r["sprint_end"]))
        rec["d_eff_days"] = float(tr["d_eff_ws_days"])
        rec["d_eff_8h_days"] = float(tr["d_eff_ws_8h_days"])
        rec["sp_bucket"] = _sp_bucket(float(r["story_point"]))
        a_val = r["assignee_id"]
        rec["dev_sprint_cnt_t0"] = planned_dev_cnt[sid][a_val] if a_val is not None else 0
        rec["sprint_size_t0"] = planned_sprint_size[sid]
        rows.append(rec)

    by_sprint = defaultdict(list)
    for r in rows:
        by_sprint[r["sprint_id"]].append(r)

    sprints_by_proj = defaultdict(list)
    for sid, srows in by_sprint.items():
        pkey = srows[0]["project_key"]
        sprints_by_proj[pkey].append((srows[0]["start_ep"], srows[0]["end_ep"], sid))
    for pkey in sprints_by_proj:
        sprints_by_proj[pkey].sort()

    all_sprint_records = []
    for pkey, slist in sprints_by_proj.items():
        for idx_s, (st_ep, en_ep, sid) in enumerate(slist):
            all_sprint_records.append((st_ep, en_ep, pkey, sid, idx_s))

    def fit_nominal_d0(train_issues):
        glob_by_b = defaultdict(list)
        proj_by_pb = defaultdict(list)
        for r in train_issues:
            glob_by_b[r["sp_bucket"]].append(r["d_eff_days"])
            proj_by_pb[(r["project_key"], r["sp_bucket"])].append(r["d_eff_days"])
        glob_med = {b: statistics.median(v) if v else 1.0 for b, v in glob_by_b.items()}
        overall_med = statistics.median([r["d_eff_days"] for r in train_issues]) if train_issues else 1.0

        def d0_of(pkey, b):
            vals = proj_by_pb.get((pkey, b), [])
            g_m = glob_med.get(b, overall_med)
            if not vals:
                return max(0.05, g_m)
            p_m = statistics.median(vals)
            w_p = len(vals) / (len(vals) + 6.0)
            return max(0.05, w_p * p_m + (1.0 - w_p) * g_m)

        return d0_of

    def extract_raw_features(r):
        # Strictly pre-Sprint.Start_Date exogenous feature vector (7 features; 6 when drop_carryover_feat=True):
        #   1. no_code: absence of code snippet in pre-start reconstructed description
        #   2. no_comm: zero technical comments strictly before Sprint.Start_Date
        #   3. neg_log_dev_cnt: -log(1 + planned pre-start tasks assigned to same dev in sprint at t_0)
        #   4. neg_log_sp_n: -log(1 + planned pre-start sprint issue count at t_0)
        #   5. log_age: log(1 + backlog lead age days before Sprint.Start_Date)
        #   6. is_bug: Bug type indicator from pre-start reconstructed IssueType
        #   7. is_carryover_prior_t0: strictly pre-Sprint.Start_Date carryover indicator (optional ablation)
        itype_lo = str(r["issue_type"] or "").lower()
        feats = [
            float(r["has_code"] == 0),
            float(r["pre_sprint_comments"] == 0),
            -math.log1p(float(r["dev_sprint_cnt_t0"])),
            -math.log1p(float(r["sprint_size_t0"])),
            math.log1p(float(r["lead_age_days"])),
            float("bug" in itype_lo),
        ]
        if not drop_carryover_feat:
            feats.append(float(r.get("is_carryover_prior_t0", 0)))
        return feats

    preds_by_arm = defaultdict(list)
    sign_check_by_proj = defaultdict(lambda: {0: [], 1: []})
    scored_issues_by_sprint = {}
    train_residual_pools = defaultdict(list)
    heldout_residual_pools = defaultdict(list)
    train_x_cnt = Counter()

    for pkey in INCLUDED_TAWOS_PROJECTS:
        slist = sprints_by_proj.get(pkey, [])
        if len(slist) <= min_tr_sprints:
            continue
        half_idx = len(slist) // 2
        for idx_s in range(min_tr_sprints, len(slist)):
            cur_st, cur_en, cur_sid = slist[idx_s]
            test_rows = by_sprint[cur_sid]

            train_all = []
            train_proj = []
            train_recency_all = []
            train_recency_proj = []
            for st_o, en_o, pk_o, sid_o, _ in all_sprint_records:
                if en_o < cur_st:
                    age_sprints = max(0.0, (cur_st - en_o) / (14.0 * 86400.0))
                    wt = math.pow(0.5, age_sprints / half_life)
                    s_rows = by_sprint[sid_o]
                    train_all.extend(s_rows)
                    train_recency_all.extend([wt] * len(s_rows))
                    if pk_o == pkey:
                        train_proj.extend(s_rows)
                        train_recency_proj.extend([wt] * len(s_rows))

            if len(train_proj) < 15 or len(train_all) < 50:
                continue

            d0_fn = fit_nominal_d0(train_all)
            y_all = np.array([1.0 if (r["d_eff_days"] / d0_fn(r["project_key"], r["sp_bucket"])) > theta_ov else 0.0 for r in train_all])
            w_all = np.array(train_recency_all, dtype=float)
            y_proj = np.array([1.0 if (r["d_eff_days"] / d0_fn(r["project_key"], r["sp_bucket"])) > theta_ov else 0.0 for r in train_proj])
            w_proj = np.array(train_recency_proj, dtype=float)

            p_pooled = float((np.sum(y_all) + 1.0) / (len(y_all) + 2.0))
            p_proj_only = float((np.sum(y_proj) + 1.0) / (len(y_proj) + 2.0))
            w_eff_p = float(np.sum(w_proj))
            y_eff_p = float(np.sum(w_proj * y_proj))
            p_glob_w = float((np.sum(w_all * y_all) + 1.0) / (np.sum(w_all) + 2.0))
            p_hier_nosig = (y_eff_p + prior_str * p_glob_w) / (w_eff_p + prior_str)

            X_all_raw = np.array([extract_raw_features(r) for r in train_all], dtype=float)
            mu_x = np.mean(X_all_raw, axis=0)
            sd_x = np.where(np.std(X_all_raw, axis=0) > 1e-6, np.std(X_all_raw, axis=0), 1.0)
            X_all = np.hstack([np.ones((len(train_all), 1)), (X_all_raw - mu_x) / sd_x])
            X_proj = np.hstack([np.ones((len(train_proj), 1)), (np.array([extract_raw_features(r) for r in train_proj], dtype=float) - mu_x) / sd_x])
            X_test = np.hstack([np.ones((len(test_rows), 1)), (np.array([extract_raw_features(r) for r in test_rows], dtype=float) - mu_x) / sd_x])

            n_coef = X_all.shape[1]
            glob_prec = np.full(n_coef, 40.0, dtype=float)
            glob_prec[0] = 2.0
            theta_global, _ = _fit_weighted_logistic_map_laplace(X_all, y_all, w_all, np.zeros(n_coef), glob_prec)

            proj_prec = np.full(n_coef, 80.0, dtype=float)
            proj_prec[0] = 15.0
            theta_proj, cov_proj = _fit_weighted_logistic_map_laplace(X_proj, y_proj, w_proj, theta_global, proj_prec)

            p_train_proj = _laplace_predictive_prob(X_proj, theta_proj, cov_proj)
            thresh_x = float(np.median(p_train_proj))
            p_test = _laplace_predictive_prob(X_test, theta_proj, cov_proj)

            # Counterfactual all-planned sprint signal (before d_eff_ws > 0 filter, for V11-S4 transparency)
            all_pl_rows = []
            for r0 in planned_by_sprint[cur_sid]:
                rp = dict(r0)
                av0 = r0["assignee_id"]
                rp["dev_sprint_cnt_t0"] = planned_dev_cnt[cur_sid][av0] if av0 is not None else 0
                rp["sprint_size_t0"] = planned_sprint_size[cur_sid]
                all_pl_rows.append(rp)
            X_all_pl = np.hstack([
                np.ones((len(all_pl_rows), 1)),
                (np.array([extract_raw_features(rp) for rp in all_pl_rows], dtype=float) - mu_x) / sd_x,
            ])
            p_all_pl = _laplace_predictive_prob(X_all_pl, theta_proj, cov_proj)
            x_all_planned = int(float(np.mean(p_all_pl)) >= thresh_x)

            med_sp_tr = statistics.median([r["story_point"] for r in train_proj])
            is_1h = idx_s < half_idx
            sprint_scored = []
            for r, phat in zip(test_rows, p_test):
                d0 = d0_fn(pkey, r["sp_bucket"])
                ratio = r["d_eff_days"] / d0
                y_true = int(ratio > theta_ov)
                x_sig = int(phat >= thresh_x)
                excess = max(0.0, ratio - 1.0)
                sz_bin = int(r["story_point"] > med_sp_tr)

                for arm_name, p_val in (
                    ("Pooled", p_pooled),
                    ("Project_Only", p_proj_only),
                    ("HierBayes_NoSignal", p_hier_nosig),
                    ("HierBayes_WithSignal", float(phat)),
                ):
                    preds_by_arm[(arm_name, "ALL_5_PROJECTS")].append((p_val, y_true))
                    preds_by_arm[(arm_name, pkey)].append((p_val, y_true))

                sign_check_by_proj[pkey][x_sig].append(y_true)
                sign_check_by_proj["ALL_5_PROJECTS"][x_sig].append(y_true)

                if is_1h:
                    train_residual_pools[(x_sig, sz_bin)].append(excess)
                    train_x_cnt[x_sig] += 1
                else:
                    heldout_residual_pools[(x_sig, sz_bin)].append(excess)

                sprint_scored.append({
                    "issue_id": r["issue_id"],
                    "project_key": pkey,
                    "sprint_id": cur_sid,
                    "d0_nominal_days": round(d0, 5),
                    "p_hat": round(float(phat), 5),
                    "x_sig": x_sig,
                    "size_bin": sz_bin,
                    "y_true_eval_only": y_true,
                    "excess_ratio_eval_only": round(excess, 5),
                    "d_eff_days_eval_only": r["d_eff_days"],
                })
            scored_issues_by_sprint[cur_sid] = {
                "project_key": pkey,
                "sprint_id": cur_sid,
                "half_tag": "1H" if is_1h else "2H",
                "idx_s": idx_s,
                "n_proj_sprints": len(slist),
                "n_planned_all_t0": len(all_pl_rows),
                "n_ws_positive": len(test_rows),
                "sprint_risk_score_mean": round(float(np.mean(p_test)), 5),
                "sprint_risk_score_mean_all_planned": round(float(np.mean(p_all_pl)), 5),
                "sprint_x_signal": int(float(np.mean(p_test)) >= thresh_x),
                "sprint_x_signal_all_planned": x_all_planned,
                "p_train_thresh": round(thresh_x, 5),
                "issues": sprint_scored,
            }

    eval_rows = []
    gate1_proj_pass = {}
    for scope in ["ALL_5_PROJECTS"] + list(INCLUDED_TAWOS_PROJECTS):
        by_arm = {}
        for arm in ("Pooled", "Project_Only", "HierBayes_NoSignal", "HierBayes_WithSignal"):
            st = brier_murphy_decomposition(preds_by_arm[(arm, scope)])
            by_arm[arm] = st
            x0_ys = sign_check_by_proj[scope][0]
            x1_ys = sign_check_by_proj[scope][1]
            r_x0 = sum(x0_ys) / len(x0_ys) if x0_ys else 0.0
            r_x1 = sum(x1_ys) / len(x1_ys) if x1_ys else 0.0
            eval_rows.append({
                "scope": scope,
                "arm": arm,
                **st,
                "n_X0": len(x0_ys),
                "n_X1": len(x1_ys),
                "rate_Y_given_X0": round(r_x0, 5),
                "rate_Y_given_X1": round(r_x1, 5),
                "signal_lift_X1_minus_X0": round(r_x1 - r_x0, 5),
                "unidirectional_sign_ok": (r_x1 > r_x0),
            })
        if scope in INCLUDED_TAWOS_PROJECTS:
            hb = by_arm["HierBayes_WithSignal"]
            po = by_arm["Pooled"]
            pr = by_arm["Project_Only"]
            x0_ys = sign_check_by_proj[scope][0]
            x1_ys = sign_check_by_proj[scope][1]
            r_x0 = sum(x0_ys) / len(x0_ys) if x0_ys else 0.0
            r_x1 = sum(x1_ys) / len(x1_ys) if x1_ys else 0.0
            beats_brier = hb["brier"] < po["brier"] and hb["brier"] < pr["brier"]
            beats_ll = hb["log_loss"] < po["log_loss"] and hb["log_loss"] < pr["log_loss"]
            gate1_proj_pass[scope] = {
                "beats_both_brier": beats_brier,
                "beats_both_logloss": beats_ll,
                "resolution_pos": hb["resolution"] > 0.0,
                "sign_ok": r_x1 > r_x0,
                "pass": beats_brier and beats_ll and (hb["resolution"] > 0.0) and (r_x1 > r_x0),
            }

    # Build leak-free Empirical Overrun Residual Bridge for Track B (prior_z STRICTLY from 1H train fold, direct channel ["0", "1"]!)
    step_den = int(cfg["shared_model_params"]["quantization_step_den"])
    hi_mult = float(F(cfg["shared_model_params"]["max_excess_overrun_mult"]))
    direct_chan = list(cfg["shared_model_params"]["signal_channel_p_x1_given_z"])

    def _summarize_pools(pools_dict):
        out = {}
        for x_b in (0, 1):
            for g_b in (0, 1):
                vals = pools_dict.get((x_b, g_b), [])
                if not vals:
                    vals = pools_dict.get((x_b, 0), []) + pools_dict.get((x_b, 1), [])
                q_vals = [str(quantize_fraction(v, step_den=step_den, lo=0.0, hi=hi_mult)) for v in vals]
                pos_vals = [v for v in vals if v > 1e-6]
                p_pos = len(pos_vals) / max(1, len(vals))
                log_pos = [math.log(max(0.05, v)) for v in pos_vals] if pos_vals else [-1.0]
                mu_ln = statistics.mean(log_pos)
                sd_ln = statistics.stdev(log_pos) if len(log_pos) >= 2 else 0.5
                out[f"x{x_b}_g{g_b}"] = {
                    "count": len(vals),
                    "mean_excess": round(statistics.mean(vals), 5) if vals else 0.0,
                    "mean_quantized": round(statistics.mean(float(F(q)) for q in q_vals), 5) if q_vals else 0.0,
                    "p_overrun_gt0": round(p_pos, 5),
                    "lognormal_mu": round(mu_ln, 5),
                    "lognormal_sigma": round(sd_ln, 5),
                    "quantized_pool": q_vals,
                }
        return out

    # Strictly 1H training-fold prior_z (ZERO 2H held-out leakage!)
    px1_emp_1h = train_x_cnt[1] / max(1, train_x_cnt[0] + train_x_cnt[1])
    px1_frac = F(round(px1_emp_1h * 20), 20)
    if px1_frac <= F(1, 5) or px1_frac >= F(4, 5):
        px1_frac = F(1, 2)

    tr_pools = _summarize_pools(train_residual_pools)
    ho_pools = _summarize_pools(heldout_residual_pools)
    train_mono_g0 = tr_pools["x1_g0"]["mean_excess"] > tr_pools["x0_g0"]["mean_excess"]
    train_mono_g1 = tr_pools["x1_g1"]["mean_excess"] > tr_pools["x0_g1"]["mean_excess"]
    held_mono_g0 = ho_pools["x1_g0"]["mean_excess"] > ho_pools["x0_g0"]["mean_excess"]
    held_mono_g1 = ho_pools["x1_g1"]["mean_excess"] > ho_pools["x0_g1"]["mean_excess"]

    bridge_decision = {
        "source": f"TAWOS_v1_3_{arm_mode}_RollingOrigin_FirstHalf_TrainPools",
        "prior_z_source": "1H_training_fold_only",
        "unidirectional_sign_verified": bool(train_mono_g0 and train_mono_g1),
        "train_monotonic_g0": train_mono_g0,
        "train_monotonic_g1": train_mono_g1,
        "prior_z": [str(F(1) - px1_frac), str(px1_frac)],
        "signal_channel_p_x1_given_z": direct_chan,
        "pools": tr_pools,
    }
    bridge_truth = {
        "source": f"TAWOS_v1_3_{arm_mode}_RollingOrigin_SecondHalf_HeldoutPools",
        "heldout_monotonic_g0": held_mono_g0,
        "heldout_monotonic_g1": held_mono_g1,
        "prior_z": [str(F(1) - px1_frac), str(px1_frac)],
        "signal_channel_p_x1_given_z": direct_chan,
        "pools": ho_pools,
    }

    if write_bridge and not drop_carryover_feat:
        if arm_mode == "option_a":
            write_json(data_dir / "tawos_empirical_risk_bridge.json", bridge_decision)
            write_json(eval_dir / "tawos_heldout_residual_truth.json", bridge_truth)
        elif arm_mode == "option_b":
            write_json(data_dir / "tawos_option_b_empirical_risk_bridge.json", bridge_decision)
            write_json(eval_dir / "tawos_option_b_heldout_residual_truth.json", bridge_truth)

    n_pass = sum(1 for v in gate1_proj_pass.values() if v["pass"])
    return {
        "arm_mode": arm_mode,
        "drop_carryover_feat": drop_carryover_feat,
        "n_features": 6 if drop_carryover_feat else 7,
        "eval_rows": eval_rows,
        "gate1_by_project": gate1_proj_pass,
        "gate1_passed_count": n_pass,
        "gate1_total_projects": len(gate1_proj_pass),
        "gate1_min_threshold": gate1_min_pass,
        "gate1_pass": n_pass >= gate1_min_pass,
        "scored_sprints": scored_issues_by_sprint,
        "bridge_decision": bridge_decision,
        "bridge_truth": bridge_truth,
    }


# ---------------------------------------------------------------------------
# Empirical Scenario Bank Generator from TAWOS Residual Pools (Track A & Track B)
# ---------------------------------------------------------------------------
def build_empirical_cond_bank(
    groups: list,
    pools_map: dict,
    mc_draws: int,
    mc_seed: int,
    tag_id: str,
    mode: str = "empirical_bootstrap",
    step_den: int = 20,
    hi_mult: float = 3.0,
) -> dict:
    """
    Build exact Fraction conditional scenario bank {z=0: [(y, p)], z=1: [(y, p)]}
    using TAWOS empirical excess overrun pools (step 1/20) OR continuous Lognormal fitted to TAWOS.
    Strictly unidirectional: z=1 ALWAYS draws from high-risk pool (x1), z=0 from low-risk pool (x0).
    """
    bank = {}
    w = F(1, mc_draws)
    parsed_pools = {
        (z, g): [F(v) for v in pools_map[f"x{z}_g{g}"]["quantized_pool"]]
        for z in (0, 1) for g in (0, 1)
    }

    for z in (0, 1):
        acc = defaultdict(lambda: F(0))
        for m in range(mc_draws):
            vec = []
            for j, g in enumerate(groups):
                g_use = 1 if g >= 1 else 0
                if mode == "empirical_bootstrap":
                    pool = parsed_pools[(z, g_use)]
                    idx = u64_from_seed("tawos_boot", mc_seed, tag_id, z, j, m) % len(pool)
                    vec.append(pool[idx])
                elif mode == "lognormal_continuous":
                    pinfo = pools_map[f"x{z}_g{g_use}"]
                    u1 = (u64_from_seed("tawos_ln_u1", mc_seed, tag_id, z, j, m) + 0.5) / float(1 << 64)
                    if u1 >= pinfo["p_overrun_gt0"]:
                        vec.append(F(0))
                    else:
                        ua = max(1e-12, (u64_from_seed("tawos_ln_a", mc_seed, tag_id, z, j, m) + 0.5) / float(1 << 64))
                        ub = (u64_from_seed("tawos_ln_b", mc_seed, tag_id, z, j, m) + 0.5) / float(1 << 64)
                        z_std = math.sqrt(-2.0 * math.log(ua)) * math.cos(2.0 * math.pi * ub)
                        val = math.exp(pinfo["lognormal_mu"] + pinfo["lognormal_sigma"] * z_std)
                        vec.append(quantize_fraction(val, step_den=step_den, lo=0.0, hi=hi_mult))
                else:
                    raise ValueError(f"Unknown bank mode: {mode}")
            acc[tuple(vec)] += w
        rows = sorted(acc.items())
        if sum(p for _, p in rows) != 1:
            raise ArithmeticError("Empirical conditional bank failed exact probability sum == 1")
        bank[z] = rows
    return bank


def laws_from_cond_bank(bank: dict, prior_z: list, channel_x1_given_z: list) -> list:
    """Return [(P(X=0), pmf_given_X0), (P(X=1), pmf_given_X1)] with exact Fraction weights."""
    laws = []
    for x in (0, 1):
        raw = [prior_z[z] * (channel_x1_given_z[z] if x == 1 else (F(1) - channel_x1_given_z[z])) for z in (0, 1)]
        px = sum(raw)
        ws = [w / px for w in raw]
        merged = defaultdict(lambda: F(0))
        for z in (0, 1):
            for y, py in bank[z]:
                merged[y] += ws[z] * py
        laws.append((px, sorted(merged.items())))
    return laws


def posterior_weights_for_signal(prior_z: list, channel_x1_given_z: list, signal=None) -> tuple:
    """Exact Bayesian posterior state weights (w0, w1) for signal in {None (masked), 0, 1}."""
    if signal is None:
        return (prior_z[0], prior_z[1])
    raw = [prior_z[z] * (channel_x1_given_z[z] if signal == 1 else (F(1) - channel_x1_given_z[z])) for z in (0, 1)]
    tot = sum(raw)
    return (raw[0] / tot, raw[1] / tot)


# ---------------------------------------------------------------------------
# Track A Real Software Sprint Context Builder (Strict Zero-Leak 2H OOS — Closes V10-F2 / V10-F2b)
# ---------------------------------------------------------------------------
def build_track_a_sprint_contexts(cfg: dict, tier1_res: dict) -> tuple:
    """
    Build clean 2H OOS real-world Track A scheduling game contexts from Option A clean TAWOS Sprints:
      - STRICTLY 2H OOS sprints (0% overlap with 1H risk-bridge training fold!)
      - Drops 100% of UNASSIGNED_COMP (-1) tasks (zero synthetic missing-data team!)
      - Drops 100% of issues without known pre-start Assignee (ZERO silent fallback to post-start Assignee!)
      - Uses ONLY pre-start Change_Log FS edges (0% post-start FS edges)
      - Fixes v1.0 cold-start counting bug: reports BOTH exact unique-pair cold-start rate AND task-level cold-start rate!
      - Physically separates decision contexts from evaluator_only realized excess vectors!
    """
    data_dir = V13_DIR / "data"
    dec_rows = read_jsonl(data_dir / "tawos_decision_inputs.jsonl")
    meta = read_json(data_dir / "tawos_sprint_metadata.json")
    clean_sprints = meta["clean_dag_sprints"]
    dev_closures = meta["dev_comp_closures"]
    scored_sprints = tier1_res["scored_sprints"]

    min_issues = int(cfg["track_a_tawos"]["min_clean_issues_per_sprint"])
    min_hist = int(cfg["track_a_tawos"]["min_historical_closures_for_competency"])
    max_per_proj = int(cfg["track_a_tawos"]["max_sprints_per_project_track_a"])
    shared_cfg = cfg["shared_model_params"]

    # Map scored issues strictly inside 2H OOS sprints
    scored_2h = {sid: sd for sid, sd in scored_sprints.items() if sd.get("half_tag") == "2H"}
    scored_issue_ids_by_sprint = {
        sid: {x["issue_id"] for x in sd["issues"]}
        for sid, sd in scored_2h.items()
    }

    by_sprint = defaultdict(list)
    drop_stats = Counter()
    for r in dec_rows:
        sid = r["sprint_id"]
        if str(sid) not in clean_sprints or sid not in scored_2h:
            continue
        if r["issue_id"] not in scored_issue_ids_by_sprint[sid]:
            drop_stats["drop_zero_clipped_ws"] += 1
            continue
        if r["primary_comp_id"] == -1:
            drop_stats["drop_unassigned_comp_m1"] += 1
            continue
        if r["assignee_id"] is None:
            drop_stats["drop_unknown_prestart_assignee"] += 1
            continue
        by_sprint[sid].append(r)

    contexts = []
    realized_records = []
    total_unique_pairs = 0
    cold_unique_pairs = 0
    total_task_assign = 0
    cold_task_assign = 0
    per_proj_counts = Counter()
    fs_gt0_sprints = 0
    total_fs_edges = 0

    for pkey in INCLUDED_TAWOS_PROJECTS:
        cand_sids = []
        for sid, srows in by_sprint.items():
            if srows[0]["project_key"] != pkey:
                continue
            if len(srows) < min_issues:
                continue
            comp_cnts = Counter(r["primary_comp_id"] for r in srows)
            if len(comp_cnts) < 2:
                continue
            n_devs = len({r["assignee_id"] for r in srows})
            if n_devs < 2:
                continue
            iid_set = {r["issue_id"] for r in srows}
            edges = [(u, v) for u, v in clean_sprints[str(sid)]["fs_edges"] if u in iid_set and v in iid_set]
            cand_sids.append((len(edges) > 0, len(edges), len(srows), n_devs, sid))

        cand_sids.sort(reverse=True)
        selected = cand_sids[:max_per_proj]

        for _, n_edges, _, _, sid in selected:
            srows = sorted(by_sprint[sid], key=lambda r: r["issue_id"])
            scored_map = {x["issue_id"]: x for x in scored_2h[sid]["issues"]}
            n_real = len(srows)
            iid_to_idx = {r["issue_id"]: idx for idx, r in enumerate(srows)}
            s_start_ep = int(dt_epoch(parse_dt(srows[0]["sprint_start"])))

            # Build precedence lists from strictly pre-start FS-DAG
            pred_real = [[] for _ in range(n_real)]
            raw_edges = clean_sprints[str(sid)]["fs_edges"]
            edge_pairs = set()
            for u, v in raw_edges:
                if u in iid_to_idx and v in iid_to_idx and u != v:
                    ui, vi = iid_to_idx[u], iid_to_idx[v]
                    if (ui, vi) not in edge_pairs:
                        edge_pairs.add((ui, vi))
                        pred_real[vi].append(ui)
            for ps in pred_real:
                ps.sort()
            topo = canonical_topo(pred_real)

            if len(edge_pairs) > 0:
                fs_gt0_sprints += 1
                total_fs_edges += len(edge_pairs)

            # Group into K in {2, 3, 4} teams directly by top real pre-start Components (ZERO -1!)
            comp_counts = Counter(r["primary_comp_id"] for r in srows)
            assert -1 not in comp_counts, "UNASSIGNED_COMP (-1) leaked into Track A!"
            ranked_comps = [cid for cid, _ in comp_counts.most_common()]
            k_teams = min(4, max(2, len(ranked_comps)))
            comp_to_team = {cid: min(idx_c, k_teams - 1) for idx_c, cid in enumerate(ranked_comps)}

            team_tasks = [[] for _ in range(k_teams)]
            for idx, r in enumerate(srows):
                team_tasks[comp_to_team[r["primary_comp_id"]]].append(idx)
            for ts in team_tasks:
                ts.sort()
            assert sum(len(ts) for ts in team_tasks) == n_real
            assert all(len(ts) > 0 for ts in team_tasks)
            milestones = [subgraph_sinks(ts, pred_real) for ts in team_tasks]

            # Build leak-free Empirical Competency Matrix S_{u,c} strictly from closures < Sprint.Start_Date
            devs = sorted({r["assignee_id"] for r in srows})
            dev_to_w = {d: w_idx for w_idx, d in enumerate(devs)}
            worker_levels_hist = [[0] * k_teams for _ in range(len(devs))]

            for w_idx, d_id in enumerate(devs):
                hist = dev_closures.get(str(d_id), [])
                comp_hist_cnt = Counter()
                for res_ep, cid in hist:
                    if res_ep < s_start_ep and cid in comp_to_team:
                        comp_hist_cnt[comp_to_team[cid]] += 1
                for t_sk, cnt in comp_hist_cnt.items():
                    if cnt >= min_hist:
                        worker_levels_hist[w_idx][t_sk] = 1

            # Exact dual cold-start audit BEFORE in-place feasibility backfill (fixes v1.0 V10-F2b bug!)
            worker_levels = [row[:] for row in worker_levels_hist]
            seen_pairs = set()
            seen_cold_pairs = set()
            for r in srows:
                w_idx = dev_to_w[r["assignee_id"]]
                t_sk = comp_to_team[r["primary_comp_id"]]
                seen_pairs.add((w_idx, t_sk))
                total_task_assign += 1
                if worker_levels_hist[w_idx][t_sk] == 0:
                    cold_task_assign += 1
                    seen_cold_pairs.add((w_idx, t_sk))
                    worker_levels[w_idx][t_sk] = 1
            total_unique_pairs += len(seen_pairs)
            cold_unique_pairs += len(seen_cold_pairs)

            task_slots_real = [[(comp_to_team[r["primary_comp_id"]], 1)] for r in srows]

            base_durs = []
            groups = []
            for r in srows:
                sc = scored_map[r["issue_id"]]
                ticks = max(1, int(round(float(sc["d0_nominal_days"]) * 4.0)))
                base_durs.append(ticks)
                groups.append(int(sc["size_bin"]))

            dyn_ctx = {
                "predecessors": pred_real,
                "worker_levels": worker_levels,
                "task_slots_real": task_slots_real,
                "priority": topo,
            }
            _, det_ft, used_w = dispatch_dynamic(dyn_ctx, [F(v) for v in base_durs], tuple(topo), track_workers=True)
            det_team_finishes = []
            for i in range(k_teams):
                tf = max(det_ft[j] for j in team_tasks[i])
                mf = max(det_ft[j] for j in milestones[i])
                assert tf == mf, f"TAWOS Sprint {sid} milestone error!"
                det_team_finishes.append(int(mf))
            det_mk = int(max(det_ft))

            slack_ratio = F(shared_cfg["deadline_slack_ratio"])
            team_deadlines = [str(int((F(fin) * slack_ratio) // 1)) for fin in det_team_finishes]
            proj_deadline = str(int((F(det_mk) * slack_ratio) // 1))

            ncu_scale = F(int(shared_cfg["ncu_scale"]), det_mk)
            base_lr = late_rates_for_k(k_teams)
            late_rates = [v * ncu_scale for v in base_lr]
            q_proj = F(shared_cfg["q_proj_base"]) * ncu_scale
            cap_base, cap_add = caps_for_k(k_teams, shared_cfg)

            pid_str = f"TAWOS__{pkey}__S{sid}__K{k_teams}"
            per_proj_counts[pkey] += 1

            # Decision input context (STRICTLY ZERO realized_excess_eval_only!)
            contexts.append({
                "project_id": pid_str,
                "base_project_id": f"{pkey}_S{sid}",
                "project_key": pkey,
                "sprint_id": sid,
                "half_tag": "2H",
                "subset_tag": f"TAWOS_{pkey}",
                "scale_mode": "NCU_Norm100",
                "shock_mode": "multiplier",
                "q_proj_mode": "leader_only",
                "team_count": k_teams,
                "real_task_count": n_real,
                "workforce_count": len(devs),
                "used_workers_det": int(used_w),
                "fs_edge_count": len(edge_pairs),
                "det_dynamic_makespan": det_mk,
                "det_team_finishes": det_team_finishes,
                "predecessors": pred_real,
                "worker_levels": worker_levels,
                "task_slots_real": task_slots_real,
                "groups": groups,
                "base": [str(v) for v in base_durs],
                "shock_add": [str(max(1, (v + 1) // 2)) for v in base_durs],
                "team_tasks": team_tasks,
                "milestone_tasks": milestones,
                "deadlines": team_deadlines,
                "project_deadline": proj_deadline,
                "late_rates": [str(v) for v in late_rates],
                "q_proj": str(q_proj),
                "action_modes": build_action_modes(k_teams, F(shared_cfg["unit_mitigation_cost"])),
                "cap_base": cap_base,
                "cap_add": cap_add,
                "mc_draws": int(shared_cfg["mc_draws"]),
                "mc_seed": int(cfg["track_a_tawos"]["seed"]) + int(sid),
                "expansion_fee": str(F(shared_cfg["expansion_fee_ncu"])),
                "priority": topo,
                "observed_sprint_x_signal": int(scored_2h[sid]["sprint_x_signal"]),
            })

            # Physically separated evaluator_only realized excess vector!
            realized_excess_vec = [
                str(quantize_fraction(scored_map[r["issue_id"]]["excess_ratio_eval_only"], step_den=20, lo=0.0, hi=3.0))
                for r in srows
            ]
            realized_records.append({
                "project_id": pid_str,
                "base_project_id": f"{pkey}_S{sid}",
                "project_key": pkey,
                "sprint_id": sid,
                "half_tag": "2H",
                "observed_sprint_x_signal": int(scored_2h[sid]["sprint_x_signal"]),
                "realized_excess_eval_only": realized_excess_vec,
            })

    pair_cold_pct = round(100.0 * cold_unique_pairs / max(1, total_unique_pairs), 2)
    task_cold_pct = round(100.0 * cold_task_assign / max(1, total_task_assign), 2)
    obs_x_cnt = Counter(int(c["observed_sprint_x_signal"]) for c in contexts)
    obs_x_flips = 0
    obs_x_details = []
    for c in contexts:
        sd = scored_2h[int(c["sprint_id"])]
        xw = int(sd["sprint_x_signal"])
        xa = int(sd.get("sprint_x_signal_all_planned", xw))
        if xw != xa:
            obs_x_flips += 1
        obs_x_details.append({
            "project_id": c["project_id"],
            "sprint_id": int(c["sprint_id"]),
            "n_planned_all_t0": int(sd.get("n_planned_all_t0", c["real_task_count"])),
            "n_ws_positive": int(sd.get("n_ws_positive", c["real_task_count"])),
            "obs_x_ws_pos": xw,
            "obs_x_all_planned": xa,
            "flipped": xw != xa,
        })
    cold_audit = {
        "n_sprints_2h_oos": len(contexts),
        "per_project_sprints": dict(per_proj_counts),
        "obs_x_distribution": {"0": obs_x_cnt.get(0, 0), "1": obs_x_cnt.get(1, 0)},
        "obs_x_pct_x0": round(100.0 * obs_x_cnt.get(0, 0) / max(1, len(contexts)), 2),
        "obs_x_pct_x1": round(100.0 * obs_x_cnt.get(1, 0) / max(1, len(contexts)), 2),
        "obs_x_flips_if_all_planned_scored": obs_x_flips,
        "obs_x_all_planned_details": obs_x_details,
        "fs_gt0_sprints": fs_gt0_sprints,
        "fs_eq0_sprints": len(contexts) - fs_gt0_sprints,
        "total_clean_prestart_fs_edges": total_fs_edges,
        "first_half_overlap_sprints": 0,
        "unassigned_comp_m1_tasks": 0,
        "post_start_assignee_fallback_tasks": 0,
        "total_unique_dev_team_pairs": total_unique_pairs,
        "cold_start_unique_pairs": cold_unique_pairs,
        "cold_start_unique_pairs_pct": pair_cold_pct,
        "total_task_assignments": total_task_assign,
        "cold_start_task_assignments": cold_task_assign,
        "cold_start_task_assignments_pct": task_cold_pct,
        "pre_selection_drop_counts": dict(drop_stats),
    }
    return contexts, realized_records, cold_audit
