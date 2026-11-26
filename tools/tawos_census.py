# redo/baseline/versions/v1_4/tools/tawos_census.py
"""
v1.4 TAWOS eligibility census for Track A (X-M6 follow-up).

Question: can Track A be widened beyond the 3 projects that survived v1.3 (DM 9, MULE 6, XD 1 sprints)?

Method (eligibility only, NO mechanism outcome is computed anywhere in this tool):
  * Every v1.3 filter is applied unchanged by calling the v1.3 functions read-only from
    `v1_3/src/tawos_tier1_pipeline.py` (extract_tawos_clean_dataset, run_tier1_rolling_hierarchical_bayes,
    build_track_a_sprint_contexts). The only change is the project list: every Project_Key in TAWOS.sql
    except MDL (MDL stays excluded exactly as in v1.3 config `excluded_projects`).
  * The v1.3 module writes into `V13_DIR/data`. This tool re-points the module global `V13_DIR` to a private
    work directory, so nothing under `v1_3/` is written. The v1.3 module is imported with
    PYTHONDONTWRITEBYTECODE=1 so no `__pycache__` is created either.
  * Per-project issue-level filter funnel is recomputed by an independent Issue/Sprint scan that mirrors
    v1.3 lines 455-479; its global totals are asserted equal to the v1.3 extractor's own `trap_filter_counts`.
  * Track A sprint-level reasons (lt8 issues / lt2 components / lt2 devs) mirror v1.3 lines 1687-1729;
    the eligible set is asserted equal to the set returned by `build_track_a_sprint_contexts` without cap.
  * Tier 1 is run in three scopes:
      repro_v13     : real v1.3 data files (read-only), 5 v1.3 projects -> must reproduce DM 9, MULE 6, XD 1.
      five_new_extr : new all-project extraction restricted to the 5 v1.3 projects (checks that extracting
                      with more projects does not change the v1.3 projects; WIP watch set is wider).
      all_projects  : new extraction, all projects pooled in Tier 1 (this is what "widen Track A" would run).
    The pooled Tier 1 model and its `sprint_x_signal` depend on the project set, so x shares are reported
    per scope.

Stages (each heavy stage is run in a child process by `subprocess.run(..., timeout=...)`):
  python tawos_census.py                 # orchestrate all stages
  python tawos_census.py --stage extract | funnel | tier1 | report
"""
import argparse
import copy
import csv
import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
from collections import Counter, defaultdict
from pathlib import Path

os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
sys.dont_write_bytecode = True

V14_DIR = Path(__file__).resolve().parents[1]
V13_REAL = V14_DIR
if str(V13_REAL) not in sys.path:
    sys.path.insert(0, str(V13_REAL))

DEFAULT_WORK = Path(tempfile.gettempdir()) / "tawos_census_v1_4_work"
TABLE_OUT = V14_DIR / "tables" / "tawos_census_by_project.csv"
MD_OUT = V14_DIR / "docs" / "TAWOS_CENSUS.md"
V13_PROJECTS = ("DM", "STL", "XD", "MESOS", "MULE")
V13_EXPECTED = {"DM": 9, "MULE": 6, "XD": 1}
WIDEN_MIN_SPRINTS = 5
WIDEN_MIN_NEW_PROJECTS = 3


def _tp():
    import src.tawos_tier1_pipeline as tp  # v1.3 module, read-only
    return tp


def _load_cfg():
    with (V13_REAL / "config.json").open("r", encoding="utf-8") as f:
        return json.load(f)


def _write_json(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, sort_keys=True, default=str)


def _read_json(path: Path):
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _sql_path(cfg):
    tp = _tp()
    return tp.resolve_tawos_sql(cfg["track_a_tawos"]["sql_relpath"])


# ---------------------------------------------------------------------------
# Stage: project list + independent issue-level funnel scan (mirrors v1.3 lines 349-479)
# ---------------------------------------------------------------------------
def stage_funnel(work: Path):
    tp = _tp()
    cfg = _load_cfg()
    sql_path = _sql_path(cfg)
    p_proj = b"INSERT INTO `Project` VALUES "
    p_sprint = b"INSERT INTO `Sprint` VALUES "
    p_issue = b"INSERT INTO `Issue` VALUES "
    projects, sprints, issues = {}, {}, []
    t0 = time.perf_counter()
    with sql_path.open("rb") as f:
        for line in f:
            if line.startswith(p_proj):
                for row in tp.sql_tuples(line[len(p_proj):], 9):
                    projects[tp.sql_value(row[0])] = str(tp.sql_value(row[1]) or "")
            elif line.startswith(p_sprint):
                for row in tp.sql_tuples(line[len(p_sprint):], 9):
                    st = tp.parse_dt(tp.sql_value(row[4]))
                    en = tp.parse_dt(tp.sql_value(row[5]))
                    act = tp.parse_dt(tp.sql_value(row[6]))
                    comp = tp.parse_dt(tp.sql_value(row[7]))
                    sprints[tp.sql_value(row[0])] = {
                        "pid": tp.sql_value(row[8]),
                        "start_dt": st or act,
                        "end_dt": en or comp,
                        "has_strict_dates": bool(st and en and en > st),
                    }
            elif line.startswith(p_issue):
                for row in tp.sql_tuples(line[len(p_issue):], 30):
                    sp = tp.sql_value(row[16])
                    inprog = tp.sql_value(row[18])
                    sp_chg = tp.sql_value(row[23])
                    issues.append((
                        tp.sql_value(row[28]),                       # pid
                        tp.sql_value(row[29]),                       # sid
                        float(sp) if sp is not None else 0.0,
                        float(inprog) if inprog is not None else 0.0,
                        int(sp_chg) if sp_chg is not None else 0,
                        tp.sql_value(row[27]),                       # assignee
                        tp.parse_dt(tp.sql_value(row[12])),          # c_dt
                        tp.parse_dt(tp.sql_value(row[13])),          # e_dt
                    ))
    excluded = set(cfg["track_a_tawos"]["excluded_projects"])
    all_keys = sorted({k for k in projects.values() if k and k not in excluded})

    issues_raw = Counter()
    issues_in_sprint = Counter()
    sprints_with_issue = defaultdict(set)
    base_fail = defaultdict(Counter)   # why an in-sprint issue fails the base candidate test (first failing test)
    cand = Counter()
    cand_sprints = defaultdict(set)
    traps = defaultdict(Counter)
    prelim = Counter()
    prelim_sprints = defaultdict(set)
    sprints_total = Counter(projects.get(s["pid"], "") for s in sprints.values())
    for pid, sid, sp, inprog, sp_chg, asg, c_dt, e_dt in issues:
        pkey = projects.get(pid, "")
        issues_raw[pkey] += 1
        if sid is None:
            continue
        issues_in_sprint[pkey] += 1
        sprints_with_issue[pkey].add(sid)
        # v1.3 base test: sid is None or sp <= 0 or assignee is None or inprog <= 0 -> skip silently
        if sp <= 0:
            base_fail[pkey]["sp_le0"] += 1
            continue
        if asg is None:
            base_fail[pkey]["no_assignee"] += 1
            continue
        if inprog <= 0:
            base_fail[pkey]["inprog_le0"] += 1
            continue
        cand[pkey] += 1
        cand_sprints[pkey].add(sid)
        sp_info = sprints.get(sid)
        if sp_info is None or not sp_info["has_strict_dates"]:
            traps[pkey]["drop_missing_sprint_dates"] += 1
            continue
        s_start, s_end = sp_info["start_dt"], sp_info["end_dt"]
        if max(1.0, (s_end - s_start).total_seconds() / 86400.0) > 60.0:
            traps[pkey]["drop_non_agile_sprint_gt60d"] += 1
            continue
        if sp_chg != 0:
            traps[pkey]["drop_sp_changed_after_est"] += 1
            continue
        if c_dt is None or c_dt > s_start:
            traps[pkey]["drop_creation_gt_sprint_start"] += 1
            continue
        if e_dt is not None and e_dt > s_start:
            traps[pkey]["drop_estimation_gt_sprint_start"] += 1
            continue
        prelim[pkey] += 1
        prelim_sprints[pkey].add(sid)

    out = {
        "scan_seconds": round(time.perf_counter() - t0, 1),
        "all_project_keys_ex_excluded": all_keys,
        "excluded_projects": sorted(excluded),
        "per_project": {},
    }
    for pkey in sorted(set(projects.values())):
        out["per_project"][pkey] = {
            "sprints_total": sprints_total.get(pkey, 0),
            "issues_raw": issues_raw.get(pkey, 0),
            "issues_in_sprint": issues_in_sprint.get(pkey, 0),
            "sprints_with_issue": len(sprints_with_issue.get(pkey, ())),
            "base_fail": dict(base_fail.get(pkey, {})),
            "base_candidates": cand.get(pkey, 0),
            "base_candidate_sprints": len(cand_sprints.get(pkey, ())),
            "trap_drops": dict(traps.get(pkey, {})),
            "prelim_issues": prelim.get(pkey, 0),
            "prelim_sprints": len(prelim_sprints.get(pkey, ())),
        }
    _write_json(work / "funnel_scan.json", out)
    print(f"[funnel] {len(all_keys)} projects (ex {sorted(excluded)}), scan {out['scan_seconds']}s", flush=True)


# ---------------------------------------------------------------------------
# Stage: v1.3 extractor on all projects (output re-pointed to work dir)
# ---------------------------------------------------------------------------
def _cfg_for(keys):
    cfg = _load_cfg()
    cfg = copy.deepcopy(cfg)
    cfg["track_a_tawos"]["included_projects"] = list(keys)
    return cfg


def stage_extract(work: Path):
    tp = _tp()
    keys = _read_json(work / "funnel_scan.json")["all_project_keys_ex_excluded"]
    out_dir = work / "all_projects"
    (out_dir / "data" / "evaluator_only").mkdir(parents=True, exist_ok=True)
    (out_dir / "tables").mkdir(parents=True, exist_ok=True)
    tp.V13_DIR = out_dir
    tp.INCLUDED_TAWOS_PROJECTS = tuple(keys)
    hyg = tp.extract_tawos_clean_dataset(_cfg_for(keys), force=True)
    print(f"[extract] done: option A issues={hyg['option_a_clean_issues']}", flush=True)


def _make_five_subset(work: Path):
    """Restrict the all-project extraction to the 5 v1.3 projects (decision, truth, metadata)."""
    tp = _tp()
    src = work / "all_projects" / "data"
    dst_root = work / "five_new_extr"
    dst = dst_root / "data"
    (dst / "evaluator_only").mkdir(parents=True, exist_ok=True)
    keep = set(V13_PROJECTS)
    for rel in ("tawos_decision_inputs.jsonl", "evaluator_only/tawos_truth.jsonl",
                "tawos_option_b_sensitivity_inputs.jsonl", "evaluator_only/tawos_option_b_sensitivity_truth.jsonl"):
        rows = [r for r in tp.read_jsonl(src / rel) if r["project_key"] in keep]
        tp.write_jsonl(dst / rel, rows)
    meta = tp.read_json(src / "tawos_sprint_metadata.json")
    for k in ("clean_dag_sprints", "clean_dag_sprints_option_b"):
        meta[k] = {sid: v for sid, v in meta[k].items() if v["project_key"] in keep}
    tp.write_json(dst / "tawos_sprint_metadata.json", meta)
    return dst_root


# ---------------------------------------------------------------------------
# Stage: Tier 1 + Track A eligibility (no mechanism, no outcome)
# ---------------------------------------------------------------------------
def _trackA_replica(tp, cfg, data_root: Path, tier1_res, keys):
    """Mirror v1.3 lines 1687-1729 to attribute sprint-level rejection reasons per project."""
    dec_rows = tp.read_jsonl(data_root / "data" / "tawos_decision_inputs.jsonl")
    meta = tp.read_json(data_root / "data" / "tawos_sprint_metadata.json")
    clean = meta["clean_dag_sprints"]
    scored = tier1_res["scored_sprints"]
    scored_2h = {sid: sd for sid, sd in scored.items() if sd.get("half_tag") == "2H"}
    scored_ids = {sid: {x["issue_id"] for x in sd["issues"]} for sid, sd in scored_2h.items()}
    min_issues = int(cfg["track_a_tawos"]["min_clean_issues_per_sprint"])
    by_sprint = defaultdict(list)
    drops = defaultdict(Counter)
    for r in dec_rows:
        sid = r["sprint_id"]
        if str(sid) not in clean or sid not in scored_2h:
            continue
        pk = r["project_key"]
        if r["issue_id"] not in scored_ids[sid]:
            drops[pk]["drop_zero_clipped_ws"] += 1
            continue
        if r["primary_comp_id"] == -1:
            drops[pk]["drop_unassigned_comp_m1"] += 1
            continue
        if r["assignee_id"] is None:
            drops[pk]["drop_unknown_prestart_assignee"] += 1
            continue
        by_sprint[sid].append(r)
    reasons = defaultdict(Counter)
    eligible = defaultdict(list)
    for sid, sd in scored_2h.items():
        pk = sd["project_key"]
        srows = by_sprint.get(sid, [])
        if not srows:
            reasons[pk]["no_rows_after_issue_drops"] += 1
            continue
        if len(srows) < min_issues:
            reasons[pk]["lt_min_clean_issues"] += 1
            continue
        if len(Counter(r["primary_comp_id"] for r in srows)) < 2:
            reasons[pk]["lt2_components"] += 1
            continue
        if len({r["assignee_id"] for r in srows}) < 2:
            reasons[pk]["lt2_devs"] += 1
            continue
        eligible[pk].append(sid)
    comps_by_sid = {sid: sorted({r["primary_comp_id"] for r in srows}) for sid, srows in by_sprint.items()}
    return ({k: dict(v) for k, v in drops.items()}, {k: dict(v) for k, v in reasons.items()},
            {k: sorted(v) for k, v in eligible.items()}, comps_by_sid)


def _summ_contexts(contexts, comps_by_sid):
    by_p = defaultdict(list)
    for c in contexts:
        by_p[c["project_key"]].append(c)
    out = {}
    for pk, cs in by_p.items():
        sids = [int(c["sprint_id"]) for c in cs]
        # real pre-start components (teams) of the retained Track A tasks (UNASSIGNED -1 already dropped)
        comps = set()
        for sid in sids:
            comps.update(comps_by_sid[sid])
        out[pk] = {
            "sprints": len(cs),
            "issues": sum(int(c["real_task_count"]) for c in cs),
            "sprint_ids": sorted(sids),
            "k_teams_dist": dict(Counter(str(c["team_count"]) for c in cs)),
            "distinct_components_in_eligible": len(comps),
            "median_components_per_sprint": statistics.median(len(comps_by_sid[s]) for s in sids),
            "fs_ge1_sprints": sum(1 for c in cs if int(c["fs_edge_count"]) > 0),
            "fs_edges_total": sum(int(c["fs_edge_count"]) for c in cs),
            "x1_sprints": sum(1 for c in cs if int(c["observed_sprint_x_signal"]) == 1),
            "median_devs": statistics.median(int(c["workforce_count"]) for c in cs),
        }
    return out


def _patch_empty_brier(tp):
    """v1.3 brier_murphy_decomposition returns {"n": 0} for an empty list, and the v1.3 Gate-1
    block then indexes hb["brier"] -> KeyError for any included project with zero scored issues
    (never happened with the 5 v1.3 projects). This only affects post-scoring gate statistics,
    not scoring, x signal, half tags or any filter; empty input now yields NaN metrics."""
    if getattr(tp, "_census_brier_patched", False):
        return
    orig = tp.brier_murphy_decomposition

    def safe(pairs, bins=10):
        st = orig(pairs, bins)
        if st.get("n", 0) == 0:
            nan = float("nan")
            st = {"n": 0, "brier": nan, "log_loss": nan, "event_rate": nan, "mean_p": nan,
                  "uncertainty": nan, "resolution": nan, "reliability": nan}
        return st

    tp.brier_murphy_decomposition = safe
    tp._census_brier_patched = True


def _run_scope(tp, scope, data_root: Path, keys):
    _patch_empty_brier(tp)
    cfg = _cfg_for(keys)
    tp.V13_DIR = data_root
    tp.INCLUDED_TAWOS_PROJECTS = tuple(keys)
    t0 = time.perf_counter()
    t1 = tp.run_tier1_rolling_hierarchical_bayes(cfg, arm_mode="option_a", drop_carryover_feat=False, write_bridge=False)
    t_tier1 = time.perf_counter() - t0
    ctx_cap, _realized_discarded, _ = tp.build_track_a_sprint_contexts(cfg, t1)
    del _realized_discarded  # evaluator-only vectors are never inspected or persisted by the census
    cfg_nocap = copy.deepcopy(cfg)
    cfg_nocap["track_a_tawos"]["max_sprints_per_project_track_a"] = 10 ** 9  # reporting only: pre-cap count
    ctx_nocap, _r2, _ = tp.build_track_a_sprint_contexts(cfg_nocap, t1)
    del _r2
    drops, reasons, elig, comps_by_sid = _trackA_replica(tp, cfg, data_root, t1, keys)
    nocap_set = {(c["project_key"], int(c["sprint_id"])) for c in ctx_nocap}
    rep_set = {(pk, int(s)) for pk, sids in elig.items() for s in sids}
    assert nocap_set == rep_set, f"[{scope}] Track A replica disagrees with v1.3 builder: {len(nocap_set ^ rep_set)} sprints"

    # Tier 1 per-project sprint stages (eligibility only)
    dec_rows = tp.read_jsonl(data_root / "data" / "tawos_decision_inputs.jsonl")
    truth = {r["issue_id"]: float(r["d_eff_ws_days"]) for r in tp.read_jsonl(data_root / "data" / "evaluator_only" / "tawos_truth.jsonl")}
    meta = tp.read_json(data_root / "data" / "tawos_sprint_metadata.json")
    clean = meta["clean_dag_sprints"]
    optA_sprints = defaultdict(set)
    dag_sprints = defaultdict(set)
    ws_sprints = defaultdict(set)
    ws_issues = Counter()
    optA_issues = Counter()
    for r in dec_rows:
        pk = r["project_key"]
        optA_sprints[pk].add(r["sprint_id"])
        optA_issues[pk] += 1
        if str(r["sprint_id"]) in clean:
            dag_sprints[pk].add(r["sprint_id"])
            if truth.get(r["issue_id"], 0.0) > 0.0:
                ws_sprints[pk].add(r["sprint_id"])
                ws_issues[pk] += 1
    scored = t1["scored_sprints"]
    s1h, s2h = Counter(), Counter()
    for sd in scored.values():
        (s1h if sd["half_tag"] == "1H" else s2h)[sd["project_key"]] += 1
    per = {}
    for pk in keys:
        per[pk] = {
            "optA_issues": optA_issues.get(pk, 0),
            "optA_sprints": len(optA_sprints.get(pk, ())),
            "clean_dag_sprints": len(dag_sprints.get(pk, ())),
            "ws_pos_issues": ws_issues.get(pk, 0),
            "ws_pos_sprints": len(ws_sprints.get(pk, ())),
            "tier1_scored_1H": s1h.get(pk, 0),
            "tier1_scored_2H": s2h.get(pk, 0),
            "trackA_issue_drops_2H": drops.get(pk, {}),
            "trackA_sprint_reject_2H": reasons.get(pk, {}),
        }
    return {
        "scope": scope,
        "projects": list(keys),
        "tier1_seconds": round(t_tier1, 1),
        "n_scored_sprints": len(scored),
        "per_project_stages": per,
        "eligible_capped": _summ_contexts(ctx_cap, comps_by_sid),
        "eligible_nocap": _summ_contexts(ctx_nocap, comps_by_sid),
    }


def stage_tier1(work: Path, scopes):
    tp = _tp()
    for scope in scopes:
        if scope == "repro_v13":
            r = _run_scope(tp, scope, V13_REAL, V13_PROJECTS)   # read-only: write_bridge=False, builder writes nothing
        elif scope == "five_new_extr":
            r = _run_scope(tp, scope, _make_five_subset(work), V13_PROJECTS)
        elif scope == "all_projects":
            keys_all = _read_json(work / "funnel_scan.json")["all_project_keys_ex_excluded"]
            r = _run_scope(tp, scope, work / "all_projects", keys_all)
        else:
            raise ValueError(scope)
        _write_json(work / f"scope_{scope}.json", r)
        print(f"[tier1:{scope}] scored={r['n_scored_sprints']} tier1={r['tier1_seconds']}s "
              f"eligible={ {k: v['sprints'] for k, v in r['eligible_capped'].items()} }", flush=True)
    if "repro_v13" in scopes:
        got = {k: v["sprints"] for k, v in _read_json(work / "scope_repro_v13.json")["eligible_capped"].items()}
        assert got == V13_EXPECTED, f"v1.3 reproduction failed: {got} != {V13_EXPECTED}"
        print("[tier1] v1.3 reproduction OK (DM 9, MULE 6, XD 1)", flush=True)


# ---------------------------------------------------------------------------
# Stage: report (CSV + markdown)
# ---------------------------------------------------------------------------
def _extraction_diff_vs_v13(work: Path):
    """Compare the 5 v1.3 projects in the all-project extraction against the real v1.3 files."""
    tp = _tp()
    new_dir = work / "all_projects" / "data"
    keep = set(V13_PROJECTS)
    a_old = {r["issue_id"]: r for r in tp.read_jsonl(V13_REAL / "data" / "tawos_decision_inputs.jsonl")}
    a_new = {r["issue_id"]: r for r in tp.read_jsonl(new_dir / "tawos_decision_inputs.jsonl") if r["project_key"] in keep}
    t_old = {r["issue_id"]: r for r in tp.read_jsonl(V13_REAL / "data" / "evaluator_only" / "tawos_truth.jsonl")}
    t_new = {r["issue_id"]: r for r in tp.read_jsonl(new_dir / "evaluator_only" / "tawos_truth.jsonl") if r["project_key"] in keep}
    common = set(a_old) & set(a_new)
    dec_diff = sum(1 for i in common if a_old[i] != a_new[i])
    ws_zero_flip = sum(1 for i in common if (float(t_old[i]["d_eff_ws_days"]) > 0) != (float(t_new[i]["d_eff_ws_days"]) > 0))
    deff_changed = sum(1 for i in common if abs(float(t_old[i]["d_eff_ws_days"]) - float(t_new[i]["d_eff_ws_days"])) > 1e-9)
    return {
        "v13_optA_issues": len(a_old),
        "new_optA_issues_5proj": len(a_new),
        "only_in_v13": len(set(a_old) - set(a_new)),
        "only_in_new": len(set(a_new) - set(a_old)),
        "decision_rows_differing": dec_diff,
        "ws_positive_flips": ws_zero_flip,
        "d_eff_ws_changed": deff_changed,
    }


def _first_zero_stage(row):
    """Name the first funnel stage at which the project's sprint count drops to zero."""
    order = [
        ("sprints_with_issue", "no issue linked to any sprint"),
        ("base_candidate_sprints", "base test (SP>0, assignee, In_Progress_Minutes>0)"),
        ("prelim_sprints", "hygiene traps (dates, >60d, SP changed, created/estimated after start)"),
        ("optA_sprints", "Change_Log audit (post-start SP / post-start sprint add)"),
        ("clean_dag_sprints", "cyclic FS-DAG exclusion"),
        ("ws_pos_sprints", "zero within-sprint In-Progress overlap (d_eff_ws=0)"),
        ("tier1_scored_total", "Tier 1 rolling-origin gates (>3 sprints, >=15 project / >=50 pooled train issues)"),
        ("tier1_scored_2H", "2H out-of-sample half (no 2H sprint scored)"),
        ("eligible_nocap", "Track A sprint filters (>=8 clean issues, >=2 components, >=2 devs after comp/assignee drops)"),
    ]
    for col, why in order:
        if int(row.get(col, 0)) == 0:
            return why
    return ""


def stage_report(work: Path):
    funnel = _read_json(work / "funnel_scan.json")
    hyg = _read_json(work / "all_projects" / "tables" / "tawos_hygiene_audit.json")
    scopes = {s: _read_json(work / f"scope_{s}.json") for s in ("repro_v13", "five_new_extr", "all_projects")}
    allp = scopes["all_projects"]
    keys = funnel["all_project_keys_ex_excluded"]

    # Cross-check independent funnel against v1.3 extractor totals.
    tot_trap = Counter()
    for pk in keys:
        tot_trap.update(funnel["per_project"][pk]["trap_drops"])
    assert dict(tot_trap) == hyg["trap_filter_counts"], f"funnel traps {dict(tot_trap)} != extractor {hyg['trap_filter_counts']}"
    assert sum(funnel["per_project"][pk]["prelim_issues"] for pk in keys) == hyg["prelim_candidate_pool_size"]

    rows = []
    for pk in sorted(funnel["per_project"]):
        fp = funnel["per_project"][pk]
        st = allp["per_project_stages"].get(pk, {})
        ec = allp["eligible_capped"].get(pk, {})
        en = allp["eligible_nocap"].get(pk, {})
        rv = scopes["repro_v13"]["eligible_capped"].get(pk, {})
        n_e = int(ec.get("sprints", 0))
        row = {
            "project_key": pk,
            "in_v13_track_a_scope": int(pk in V13_PROJECTS),
            "excluded_by_v13_config": int(pk in funnel["excluded_projects"]),
            "sprints_total": fp["sprints_total"],
            "issues_raw": fp["issues_raw"],
            "issues_in_sprint": fp["issues_in_sprint"],
            "sprints_with_issue": fp["sprints_with_issue"],
            "base_fail_sp_le0": fp["base_fail"].get("sp_le0", 0),
            "base_fail_no_assignee": fp["base_fail"].get("no_assignee", 0),
            "base_fail_inprog_le0": fp["base_fail"].get("inprog_le0", 0),
            "base_candidates": fp["base_candidates"],
            "base_candidate_sprints": fp["base_candidate_sprints"],
            "drop_missing_sprint_dates": fp["trap_drops"].get("drop_missing_sprint_dates", 0),
            "drop_non_agile_sprint_gt60d": fp["trap_drops"].get("drop_non_agile_sprint_gt60d", 0),
            "drop_sp_changed_after_est": fp["trap_drops"].get("drop_sp_changed_after_est", 0),
            "drop_creation_gt_sprint_start": fp["trap_drops"].get("drop_creation_gt_sprint_start", 0),
            "drop_estimation_gt_sprint_start": fp["trap_drops"].get("drop_estimation_gt_sprint_start", 0),
            "prelim_issues": fp["prelim_issues"],
            "prelim_sprints": fp["prelim_sprints"],
            "drop_post_start_sp": hyg["post_start_sp_by_project"].get(pk, 0),
            "drop_post_start_sprint_add": hyg["post_start_sprint_scope_creep_by_project"].get(pk, 0),
            "optA_issues": st.get("optA_issues", 0),
            "optA_sprints": st.get("optA_sprints", 0),
            "clean_dag_sprints": st.get("clean_dag_sprints", 0),
            "ws_pos_issues": st.get("ws_pos_issues", 0),
            "ws_pos_sprints": st.get("ws_pos_sprints", 0),
            "tier1_scored_1H": st.get("tier1_scored_1H", 0),
            "tier1_scored_2H": st.get("tier1_scored_2H", 0),
            "trackA_drop_zero_clipped_ws_2H": st.get("trackA_issue_drops_2H", {}).get("drop_zero_clipped_ws", 0),
            "trackA_drop_unassigned_comp_2H": st.get("trackA_issue_drops_2H", {}).get("drop_unassigned_comp_m1", 0),
            "trackA_drop_unknown_assignee_2H": st.get("trackA_issue_drops_2H", {}).get("drop_unknown_prestart_assignee", 0),
            "trackA_reject_no_rows_2H": st.get("trackA_sprint_reject_2H", {}).get("no_rows_after_issue_drops", 0),
            "trackA_reject_lt8_issues_2H": st.get("trackA_sprint_reject_2H", {}).get("lt_min_clean_issues", 0),
            "trackA_reject_lt2_comps_2H": st.get("trackA_sprint_reject_2H", {}).get("lt2_components", 0),
            "trackA_reject_lt2_devs_2H": st.get("trackA_sprint_reject_2H", {}).get("lt2_devs", 0),
            "eligible_nocap": int(en.get("sprints", 0)),
            "eligible_sprints": n_e,
            "eligible_issues": int(ec.get("issues", 0)),
            "components_teams_distinct": int(ec.get("distinct_components_in_eligible", 0)),
            "k_teams_dist": json.dumps(ec.get("k_teams_dist", {}), sort_keys=True) if ec else "",
            "median_components_per_sprint": ec.get("median_components_per_sprint", ""),
            "median_devs_per_sprint": ec.get("median_devs", ""),
            "share_fs_ge1": round(ec["fs_ge1_sprints"] / n_e, 4) if n_e else "",
            "fs_edges_total": int(ec.get("fs_edges_total", 0)),
            "share_x1_pooled_all": round(ec["x1_sprints"] / n_e, 4) if n_e else "",
            "v13_repro_eligible_sprints": int(rv.get("sprints", 0)) if pk in V13_PROJECTS else "",
            "v13_repro_share_x1": round(rv["x1_sprints"] / rv["sprints"], 4) if rv else "",
        }
        row["tier1_scored_total"] = row["tier1_scored_1H"] + row["tier1_scored_2H"]
        row["zero_at_stage"] = "" if n_e or row["excluded_by_v13_config"] else _first_zero_stage(row)
        row["widen_candidate"] = int(pk not in V13_PROJECTS and not row["excluded_by_v13_config"] and n_e >= WIDEN_MIN_SPRINTS)
        rows.append(row)

    TABLE_OUT.parent.mkdir(parents=True, exist_ok=True)
    cols = list(rows[0].keys())
    with TABLE_OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)

    diff = _extraction_diff_vs_v13(work)
    _write_json(work / "report_inputs.json", {"rows": rows, "extraction_diff": diff})
    print(json.dumps({"extraction_diff_vs_v13": diff}, indent=1), flush=True)
    print(f"[report] wrote {TABLE_OUT}", flush=True)


# ---------------------------------------------------------------------------
def _child(stage, work, timeout_s, extra=()):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
    cmd = [sys.executable, "-u", str(Path(__file__).resolve()), "--stage", stage, "--work", str(work), *extra]
    t0 = time.perf_counter()
    proc = subprocess.run(cmd, env=env, timeout=timeout_s, cwd=str(V14_DIR))
    if proc.returncode != 0:
        raise SystemExit(f"stage {stage} failed with code {proc.returncode}")
    print(f"[orchestrator] stage {stage} ok in {time.perf_counter() - t0:.0f}s", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["all", "funnel", "extract", "tier1", "report", "resume_tier1"], default="all")
    ap.add_argument("--work", default=str(DEFAULT_WORK))
    ap.add_argument("--scopes", default="repro_v13,five_new_extr,all_projects")
    ap.add_argument("--timeout", type=int, default=7200)
    a = ap.parse_args()
    work = Path(a.work)
    work.mkdir(parents=True, exist_ok=True)
    if a.stage == "funnel":
        stage_funnel(work)
    elif a.stage == "extract":
        stage_extract(work)
    elif a.stage == "tier1":
        stage_tier1(work, a.scopes.split(","))
    elif a.stage == "report":
        stage_report(work)
    elif a.stage == "resume_tier1":  # reuse finished funnel + extract outputs in --work
        _child("tier1", work, a.timeout, ("--scopes", a.scopes))
        _child("report", work, a.timeout)
    else:
        _child("funnel", work, a.timeout)
        _child("extract", work, a.timeout)
        _child("tier1", work, a.timeout, ("--scopes", a.scopes))
        _child("report", work, a.timeout)


if __name__ == "__main__":
    main()
