# redo/baseline/versions/v1_3/src/mslib_clean_adapter.py
"""
Clean-Physics Multi-Skill Scheduling Adapter & Exact Dynamic MS-RCPSP Engine for v1.3.
Enforces Locks (i), (ii), (vi), (x), (xi):
  - ZERO legacy first_lex matching: exact bitmask Kuhn augmenting-path Parallel SGS.
  - ZERO orphan tasks, ZERO milestone error, ZERO construction projects (Set5_{4,5,6} hard-blocked).
  - Exact per-scenario Leader physical risk stats in CleanScheduleBank (enables exact CVaR Leader IR & WBB).
  - Exact per-scenario coherent-risk L_{-i} helper (enables exact Clarke-Pivot diagnostic incl. q_proj).
  - Explicit det_dyn_eq_cp flag on every context (Set5 8/16 split transparency).
  - Supports flexible deadline_slack_ratio_override for parallel Regime A (1.05) vs Regime B (1.50).
"""
from bisect import insort
from fractions import Fraction as F
from itertools import product
import math
from pathlib import Path
import time
import zipfile

from src.common_v13 import ROOT, dist_stats, resolve_mslib_dir

EXCLUDED_CONSTRUCTION_SET5_IDS = frozenset({4, 5, 6})

# Clean 5 strictly injective modes in (w, beta): {(0,0), (1,0), (1,1), (2,0), (2,2)} — ZERO Code 1!
CLEAN_5_MODES = (
    {"code": "0", "name": "baseline",      "units": 0, "cost_scale": "0",     "efficacy": "0",   "priority_boost": 0},
    {"code": "1", "name": "shield_1",      "units": 1, "cost_scale": "1",     "efficacy": "1/2", "priority_boost": 0},
    {"code": "2", "name": "shield_prio_1", "units": 1, "cost_scale": "13/10", "efficacy": "1/2", "priority_boost": 1},
    {"code": "3", "name": "full_shield",   "units": 2, "cost_scale": "2",     "efficacy": "1",   "priority_boost": 0},
    {"code": "4", "name": "full_prio_2",   "units": 2, "cost_scale": "23/10", "efficacy": "1",   "priority_boost": 2},
)


def late_rates_for_k(k_teams: int, lo: F = F(2, 5), hi: F = F(3, 5)) -> list:
    if k_teams < 2:
        raise ValueError("team_count must be >= 2")
    if k_teams == 2:
        return [lo, hi]
    step = (hi - lo) / F(k_teams - 1)
    return [lo + step * i for i in range(k_teams)]


def caps_for_k(k_teams: int, shared_cfg: dict = None) -> tuple:
    if shared_cfg and "cap_by_k" in shared_cfg and str(k_teams) in shared_cfg["cap_by_k"]:
        d = shared_cfg["cap_by_k"][str(k_teams)]
        return int(d["cap_base"]), int(d["cap_add"])
    defaults = {2: (1, 2), 3: (2, 2), 4: (3, 2), 5: (3, 3)}
    if k_teams in defaults:
        return defaults[k_teams]
    return max(1, k_teams - 1), max(2, (k_teams + 1) // 2)


def build_action_modes(k_teams: int, unit_mitigation_cost: F = F(6, 5), cost_mult: F = F(1)) -> list:
    uc = unit_mitigation_cost * cost_mult
    out = []
    for _ in range(k_teams):
        out.append([
            {
                "code": m["code"],
                "name": m["name"],
                "units": int(m["units"]),
                "cost": str(uc * F(m["cost_scale"])),
                "efficacy": str(F(m["efficacy"])),
                "priority_boost": int(m["priority_boost"]),
            }
            for m in CLEAN_5_MODES
        ])
    return out


# ---------------------------------------------------------------------------
# MSLIB v2.2 Parser & Graph Verification
# ---------------------------------------------------------------------------
def cpm_check(tasks: list) -> dict:
    n = len(tasks)
    done = set()
    es = [0] * n
    ef = [0] * n
    order = []
    while len(order) < n:
        ready = sorted(t["id"] for t in tasks if t["id"] not in done and set(t["predecessors"]) <= done)
        if not ready:
            raise ValueError("Precedence graph contains a cycle")
        for j in ready:
            preds = tasks[j]["predecessors"]
            es[j] = max((ef[p] for p in preds), default=0)
            ef[j] = es[j] + tasks[j]["duration"]
            done.add(j)
            order.append(j)
    return {"makespan": max(ef, default=0), "ES": es, "EF": ef, "topo_order": order}


def canonical_topo(predecessors: list) -> list:
    n = len(predecessors)
    indeg = [len(ps) for ps in predecessors]
    succs = [[] for _ in range(n)]
    for j, ps in enumerate(predecessors):
        for p in ps:
            succs[p].append(j)
    ready = sorted(j for j in range(n) if indeg[j] == 0)
    order = []
    while ready:
        u = ready.pop(0)
        order.append(u)
        for s in succs[u]:
            indeg[s] -= 1
            if indeg[s] == 0:
                ready.append(s)
        ready.sort()
    if len(order) != n:
        raise ValueError("Precedence graph contains a cycle (canonical_topo failed)")
    return order


def parse_msrcp(text: str) -> dict:
    sections = {}
    current = None
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if line.startswith("\\*"):
            current = line.strip("\\* ").strip()
            sections[current] = []
        elif line and current:
            sections[current].append(line)

    to_ints = lambda s: list(map(int, s.split()))
    proj = sections["Project Module"]
    n, w, k, levels = to_ints(proj[0])
    if len(proj) != n + 3:
        raise ValueError("MSLIB Project Module row count mismatch")
    jobs = [to_ints(row) for row in proj[3:]]
    workforce = [to_ints(row) for row in sections["Workforce Module"]]
    req = [to_ints(row) for row in sections["Skill Requirements Module"]]

    if levels > 0:
        wl = [to_ints(row) for row in sections["Workforce Module with Skill Levels"]]
        sl = [to_ints(row) for row in sections["Skill Level Requirements Module"]]
    else:
        wl = [list(row) for row in workforce]
        sl = [[-1] if sum(req[i]) == 0 else [1] * sum(req[i]) for i in range(n)]

    slots = []
    for i in range(n):
        lev_list = [] if sl[i] == [-1] else sl[i]
        sk_list = [s for s, count in enumerate(req[i]) for _ in range(count)]
        slots.append(list(zip(sk_list, lev_list)))

    pred = [[] for _ in range(n)]
    for i, row in enumerate(jobs):
        for succ in row[2:]:
            pred[succ - 1].append(i)

    tasks = [{"id": i, "duration": row[0], "predecessors": pred[i]} for i, row in enumerate(jobs)]
    cp = cpm_check(tasks)
    return {
        "n": n,
        "real_tasks": n - 2,
        "w": w,
        "k": k,
        "levels": levels,
        "jobs": jobs,
        "pred": pred,
        "slots": slots,
        "worker_levels": wl,
        "CP": cp["makespan"],
    }


def mslib5_filename_for_id(set5_id: int) -> str:
    if set5_id in EXCLUDED_CONSTRUCTION_SET5_IDS:
        raise ValueError(f"MSLIB Set5_{set5_id} is a Construction project and permanently excluded in v1.3!")
    if set5_id >= 23:
        return f"MSLIB_SET5_{set5_id}.msrcp"
    return f"MSLIB_Set5_{set5_id}.msrcp"


def load_mslib_parsed(subset_zip_name: str, filename_inside_zip: str, mslib_dir: Path = None) -> dict:
    if "set5" in subset_zip_name.lower() or "set5" in filename_inside_zip.lower():
        for bad_id in EXCLUDED_CONSTRUCTION_SET5_IDS:
            if filename_inside_zip.lower() in (f"mslib_set5_{bad_id}.msrcp",):
                raise ValueError(f"Blocked construction instance {filename_inside_zip}!")

    mdir = resolve_mslib_dir(mslib_dir)
    zpath = mdir / subset_zip_name
    with zipfile.ZipFile(zpath) as zf:
        target_low = filename_inside_zip.lower()
        matches = [
            n for n in zf.namelist()
            if not n.startswith("__MACOSX/") and (n.lower().endswith("/" + target_low) or n.lower() == target_low)
        ]
        if not matches:
            raise FileNotFoundError(f"{filename_inside_zip} not found in {zpath}")
        raw = zf.read(matches[0]).decode("utf-8", errors="replace")
    return parse_msrcp(raw)


# ---------------------------------------------------------------------------
# 100% Ownership Skill-Cluster Partition & Exact Subgraph Sinks
# ---------------------------------------------------------------------------
def assign_teams_100pct_skill_cluster(n_real: int, topo: list, slots_real: list, base_durs: list, k_teams: int = 3) -> list:
    if k_teams < 2 or k_teams > n_real:
        raise ValueError(f"Invalid k_teams={k_teams} for n_real={n_real}")
    dom_skills = [max(s, key=lambda p: (p[1], -p[0]))[0] if s else 0 for s in slots_real]
    topo_rank = {t: r for r, t in enumerate(topo)}
    ordered = sorted(range(n_real), key=lambda t: (dom_skills[t], topo_rank[t]))
    total_dur = sum(float(d) for d in base_durs)
    target = total_dur / k_teams

    teams = [[] for _ in range(k_teams)]
    cur_t = 0
    cur_load = 0.0
    for idx, t in enumerate(ordered):
        remaining_tasks = n_real - idx
        remaining_teams = k_teams - 1 - cur_t
        if cur_t < k_teams - 1 and cur_load >= target and remaining_tasks > remaining_teams and len(teams[cur_t]) > 0:
            cur_t += 1
            cur_load = 0.0
        teams[cur_t].append(t)
        cur_load += float(base_durs[t])

    for ts in teams:
        ts.sort()
    if sum(len(ts) for ts in teams) != n_real:
        raise AssertionError("Team partition violated 100% task ownership")
    if any(len(ts) == 0 for ts in teams):
        raise AssertionError("Team partition produced an empty team")
    return teams


def subgraph_sinks(team_tasks_i: list, pred_real: list) -> list:
    tset = set(team_tasks_i)
    has_internal_succ = set()
    for v in team_tasks_i:
        for p in pred_real[v]:
            if p in tset:
                has_internal_succ.add(p)
    sinks = sorted(v for v in team_tasks_i if v not in has_internal_succ)
    return sinks if sinks else sorted(team_tasks_i)


# ---------------------------------------------------------------------------
# Dynamic MS-RCPSP Bitmask Kuhn Parallel SGS (1-Stage & Non-Anticipative 2-Stage)
# ---------------------------------------------------------------------------
def prepare_dynamic_meta(c: dict) -> dict:
    n = len(c["predecessors"])
    preds = tuple(tuple(ps) for ps in c["predecessors"])
    indeg = tuple(len(ps) for ps in preds)
    succs_list = [[] for _ in range(n)]
    for j, ps in enumerate(preds):
        for p in ps:
            succs_list[p].append(j)
    succs = tuple(tuple(s) for s in succs_list)

    wl = c["worker_levels"]
    w_count = len(wl)
    versatility = [sum(1 for lv in row if lv > 0) for row in wl]
    task_slot_cands = []
    for t_slots in c["task_slots_real"]:
        slot_entries = []
        union_mask = 0
        for sk, min_lv in t_slots:
            cands = [w for w in range(w_count) if wl[w][sk] >= min_lv]
            cands.sort(key=lambda w: (versatility[w], w))
            emask = 0
            wbits = []
            for w in cands:
                b = 1 << w
                emask |= b
                wbits.append(b)
            union_mask |= emask
            slot_entries.append((emask, tuple(wbits)))
        slot_entries.sort(key=lambda pair: len(pair[1]))
        task_slot_cands.append((union_mask, tuple(slot_entries)))

    task_team = [-1] * n
    for ti, ts in enumerate(c.get("team_tasks", ())):
        for t in ts:
            task_team[t] = ti
    prio = tuple(c["priority"])
    base_pos = {t: idx for idx, t in enumerate(prio)}
    modes = c.get("action_modes", ())

    return {
        "n": n,
        "preds": preds,
        "indeg": indeg,
        "succs": succs,
        "w_count": w_count,
        "all_free_mask": (1 << w_count) - 1,
        "task_slot_cands": tuple(task_slot_cands),
        "prio": prio,
        "base_pos": base_pos,
        "task_team": tuple(task_team),
        "base_f": tuple(F(x) for x in c["base"]) if "base" in c else (),
        "shock_f": tuple(F(x) for x in c["shock_add"]) if "shock_add" in c else (),
        "mode_eff": tuple(tuple(F(m["efficacy"]) for m in ms) for ms in modes),
        "mode_boost": tuple(tuple(int(m["priority_boost"]) for m in ms) for ms in modes),
        "has_zero_slot": any(len(sc[1]) == 0 for sc in task_slot_cands),
        "prio_cache": {},
        "prio_pos_cache": {},
    }


def _get_meta(c: dict) -> dict:
    meta = c.get("_v12_meta")
    if meta is None:
        meta = prepare_dynamic_meta(c)
        c["_v12_meta"] = meta
    return meta


def _match_dynamic_slots(slot_pack, free_mask: int) -> int:
    union_mask, slot_entries = slot_pack
    m = len(slot_entries)
    if m == 0:
        return 0
    if (union_mask & free_mask).bit_count() < m:
        return -1
    if m == 1:
        emask, wbits = slot_entries[0]
        avail = emask & free_mask
        if not avail:
            return -1
        for b in wbits:
            if avail & b:
                return b
        return -1

    avails = []
    for emask, wbits in slot_entries:
        av = emask & free_mask
        cnt = av.bit_count()
        if cnt == 0:
            return -1
        avails.append((cnt, av, wbits))
    avails.sort(key=lambda x: x[0])

    match_w = {}
    matched_mask = 0
    for s_idx in range(m):
        _, av_s, wbits_s = avails[s_idx]
        unmatched = av_s & ~matched_mask
        if unmatched:
            for b in wbits_s:
                if unmatched & b:
                    match_w[b] = s_idx
                    matched_mask |= b
                    break
            continue

        vis_slots = 0

        def aug(u):
            nonlocal vis_slots, matched_mask
            vis_slots |= 1 << u
            _, av_u, wbits_u = avails[u]
            free_u = av_u & ~matched_mask
            if free_u:
                for b in wbits_u:
                    if free_u & b:
                        match_w[b] = u
                        matched_mask |= b
                        return True
            for b in wbits_u:
                if av_u & b:
                    nxt = match_w[b]
                    if not (vis_slots & (1 << nxt)):
                        if aug(nxt):
                            match_w[b] = u
                            return True
            return False

        if not aug(s_idx):
            return -1
    return matched_mask


def effective_priority(c: dict, action: tuple) -> tuple:
    meta = _get_meta(c)
    a_tup = tuple(action)
    cached = meta["prio_cache"].get(a_tup)
    if cached is not None:
        return cached

    mode_boost = meta["mode_boost"]
    team_boosts = [mode_boost[i][a_tup[i]] for i in range(len(mode_boost))]
    if not any(team_boosts):
        res = meta["prio"]
        meta["prio_cache"][a_tup] = res
        return res

    task_team = meta["task_team"]
    boosts = [team_boosts[ti] if ti >= 0 else 0 for ti in task_team]
    base_pos = meta["base_pos"]
    n = meta["n"]
    rem = list(meta["indeg"])
    succs = meta["succs"]
    ready = [j for j in range(n) if rem[j] == 0]
    order = []
    while len(order) < n:
        chosen = min(ready, key=lambda j: (-boosts[j], base_pos[j]))
        ready.remove(chosen)
        order.append(chosen)
        for s in succs[chosen]:
            rem[s] -= 1
            if rem[s] == 0:
                ready.append(s)
    res = tuple(order)
    meta["prio_cache"][a_tup] = res
    return res


def _dispatch_dynamic_int_core(dmeta: dict, d_int, prio: tuple):
    n = dmeta["n"]
    succs = dmeta["succs"]
    rem_preds = list(dmeta["indeg"])
    slot_cands_all = dmeta["task_slot_cands"]
    free_mask = dmeta["all_free_mask"]
    no_zero_slot = not dmeta["has_zero_slot"]

    prio_pos = dmeta["prio_pos_cache"].get(prio)
    if prio_pos is None:
        prio_pos = [0] * n
        for idx, t in enumerate(prio):
            prio_pos[t] = idx
        dmeta["prio_pos_cache"][prio] = prio_pos

    ready = [pos for pos, j in enumerate(prio) if rem_preds[j] == 0]
    starts_int = [None] * n
    finishes_int = [None] * n
    end_map = {}
    assigned_mask_map = {}
    ever_used_mask = 0
    now_int = 0
    done_cnt = 0

    while done_cnt < n:
        idx = 0
        r_len = len(ready)
        next_ready = []
        while idx < r_len:
            if no_zero_slot and free_mask == 0:
                next_ready.extend(ready[idx:])
                break
            pos = ready[idx]
            idx += 1
            j = prio[pos]
            matched_mask = _match_dynamic_slots(slot_cands_all[j], free_mask)
            if matched_mask == -1:
                next_ready.append(pos)
                continue
            starts_int[j] = now_int
            dj = d_int[j]
            if dj == 0:
                finishes_int[j] = now_int
                done_cnt += 1
                for s in succs[j]:
                    rem_preds[s] -= 1
                    if rem_preds[s] == 0:
                        insort(ready, prio_pos[s], lo=idx)
                        r_len += 1
            else:
                free_mask ^= matched_mask
                ever_used_mask |= matched_mask
                assigned_mask_map[j] = matched_mask
                end_map[j] = now_int + dj
        ready = next_ready

        if done_cnt >= n:
            break
        if not end_map:
            if ready:
                continue
            raise ValueError("Dynamic MS-RCPSP dispatcher deadlock")
        now_int = min(end_map.values())
        completed = [t for t, end_t in end_map.items() if end_t == now_int]
        for j in completed:
            del end_map[j]
            finishes_int[j] = now_int
            done_cnt += 1
            free_mask |= assigned_mask_map.pop(j)
            for s in succs[j]:
                rem_preds[s] -= 1
                if rem_preds[s] == 0:
                    insort(ready, prio_pos[s])
    return starts_int, finishes_int, ever_used_mask


def dispatch_dynamic(c: dict, durations, priority_override=None, track_workers: bool = False):
    dmeta = _get_meta(c)
    n = dmeta["n"]
    prio = dmeta["prio"] if priority_override is None else priority_override
    lcm_den = math.lcm(*(d.denominator for d in durations)) if n else 1
    d_int = [d.numerator * (lcm_den // d.denominator) for d in durations]
    starts_int, finishes_int, ever_used_mask = _dispatch_dynamic_int_core(dmeta, d_int, prio)

    if lcm_den == 1:
        st_f = [F(t) for t in starts_int]
        ft_f = [F(t) for t in finishes_int]
    else:
        st_f = [F(t, lcm_den) for t in starts_int]
        ft_f = [F(t, lcm_den) for t in finishes_int]
    if track_workers:
        return st_f, ft_f, ever_used_mask.bit_count()
    return st_f, ft_f


def dispatch_dynamic_2stage(c: dict, durations_s1, durations_s2, prio_s1, prio_s2, t_mid: F):
    """Strictly non-anticipative 2-stage Parallel SGS Dynamic MS-RCPSP execution."""
    dmeta = _get_meta(c)
    n = dmeta["n"]
    succs = dmeta["succs"]
    rem_preds = list(dmeta["indeg"])
    slot_cands_all = dmeta["task_slot_cands"]
    free_mask = dmeta["all_free_mask"]

    lcm_den = math.lcm(
        t_mid.denominator,
        *(d.denominator for d in durations_s1),
        *(d.denominator for d in durations_s2),
    ) if n else 1
    t_mid_int = t_mid.numerator * (lcm_den // t_mid.denominator)
    d1_int = [d.numerator * (lcm_den // d.denominator) for d in durations_s1]
    d2_int = [d.numerator * (lcm_den // d.denominator) for d in durations_s2]

    starts_int = [None] * n
    finishes_int = [None] * n
    frozen_s1 = [False] * n
    end_map = {}
    assigned_mask_map = {}
    now_int = 0
    done_cnt = 0

    while done_cnt < n:
        in_stage1 = now_int < t_mid_int
        active_prio = prio_s1 if in_stage1 else prio_s2
        active_durs = d1_int if in_stage1 else d2_int

        for j in active_prio:
            if starts_int[j] is not None or rem_preds[j] != 0:
                continue
            matched_mask = _match_dynamic_slots(slot_cands_all[j], free_mask)
            if matched_mask == -1:
                continue
            starts_int[j] = now_int
            frozen_s1[j] = in_stage1
            if active_durs[j] == 0:
                finishes_int[j] = now_int
                done_cnt += 1
                for s in succs[j]:
                    rem_preds[s] -= 1
            else:
                free_mask ^= matched_mask
                assigned_mask_map[j] = matched_mask
                end_map[j] = now_int + active_durs[j]

        if done_cnt >= n:
            break
        if not end_map:
            if any(starts_int[j] is None and rem_preds[j] == 0 for j in active_prio):
                continue
            raise ValueError("Dynamic 2-stage MS-RCPSP dispatcher deadlock")
        now_int = min(end_map.values())
        completed = [t for t, end_t in end_map.items() if end_t == now_int]
        for j in completed:
            del end_map[j]
            finishes_int[j] = now_int
            done_cnt += 1
            free_mask |= assigned_mask_map.pop(j)
            for s in succs[j]:
                rem_preds[s] -= 1

    if lcm_den == 1:
        return [F(t) for t in starts_int], [F(t) for t in finishes_int], frozen_s1
    return [F(t, lcm_den) for t in starts_int], [F(t, lcm_den) for t in finishes_int], frozen_s1


def task_durations(c: dict, y, action: tuple, efficacy_discount: F = F(1)) -> tuple:
    meta = _get_meta(c)
    base_f = meta["base_f"]
    task_team = meta["task_team"]
    mode_eff = meta["mode_eff"]
    one = F(1)
    team_mult = [one - efficacy_discount * mode_eff[i][action[i]] for i in range(len(mode_eff))]
    smode = c.get("shock_mode", "multiplier")
    if smode == "additive":
        shock_f = meta["shock_f"]
        return tuple(
            base_f[j] + (shock_f[j] * y[j] * (team_mult[task_team[j]] if task_team[j] >= 0 else one) if y[j] else F(0))
            for j in range(meta["n"])
        )
    return tuple(
        base_f[j] * (one + (y[j] * (team_mult[task_team[j]] if task_team[j] >= 0 else one) if y[j] else F(0)))
        for j in range(meta["n"])
    )


def feasible_profiles(c: dict) -> tuple:
    modes = c["action_modes"]
    k = len(modes)
    cap_base = int(c["cap_base"])
    cap_add = int(c["cap_add"])
    cap_u1 = cap_base + cap_add
    all_a = list(product(*(range(len(m)) for m in modes)))
    feas_u0 = []
    feas_u1 = []
    for a in all_a:
        w_sum = sum(int(modes[i][a[i]]["units"]) for i in range(k))
        if w_sum <= cap_u1:
            feas_u1.append(a)
            if w_sum <= cap_base:
                feas_u0.append(a)
    return {0: feas_u0, 1: feas_u1}, {0: set(feas_u0), 1: set(feas_u1)}


# ---------------------------------------------------------------------------
# Clean Context Builder for Track B (MSLIB Set1 + Software Set5 ONLY)
# ---------------------------------------------------------------------------
def build_clean_mslib_context(
    base_pid: str,
    parsed: dict,
    subset_tag: str,
    shared_cfg: dict,
    k_teams: int = 3,
    scale_mode: str = "NCU_Norm100",
    shock_mode: str = "multiplier",
    q_proj_mode: str = None,
    expansion_fee_override: F = None,
    deadline_slack_ratio_override: F = None,
    cost_mult: F = F(1),
    mc_seed: int = 2026122001,
) -> dict:
    """Build a verified clean-physics v1.3 MSLIB project context (0 orphans, 0 milestone error, NCU scaled)."""
    n_real = parsed["real_tasks"]
    pred_real = [[p - 1 for p in parsed["pred"][i] if p != 0] for i in range(1, parsed["n"] - 1)]
    topo = canonical_topo(pred_real)
    base_durs = [parsed["jobs"][i][0] for i in range(1, parsed["n"] - 1)]
    slots_real = parsed["slots"][1:-1]
    median_dur = sorted(base_durs)[n_real // 2]
    groups = [1 if d > median_dur else 0 for d in base_durs]
    shock_add = [max(1, (d + 1) // 2) for d in base_durs]

    team_tasks = assign_teams_100pct_skill_cluster(n_real, topo, slots_real, base_durs, k_teams=k_teams)
    milestones = [subgraph_sinks(ts, pred_real) for ts in team_tasks]

    dyn_ctx = {
        "predecessors": pred_real,
        "worker_levels": parsed["worker_levels"],
        "task_slots_real": slots_real,
        "priority": topo,
    }
    _, det_ft, used_workers = dispatch_dynamic(dyn_ctx, [F(v) for v in base_durs], tuple(topo), track_workers=True)

    det_team_finishes = []
    for i in range(k_teams):
        true_fin = max(det_ft[j] for j in team_tasks[i])
        ms_fin = max(det_ft[j] for j in milestones[i])
        if true_fin != ms_fin:
            raise AssertionError(f"Milestone mismatch on {base_pid} team {i}: {true_fin} != {ms_fin}")
        det_team_finishes.append(int(ms_fin))
    det_mk = int(max(det_ft))

    slack_ratio = F(deadline_slack_ratio_override) if deadline_slack_ratio_override is not None else F(shared_cfg["deadline_slack_ratio"])
    team_deadlines = [str(int((F(fin) * slack_ratio) // 1)) for fin in det_team_finishes]
    proj_deadline = str(int((F(det_mk) * slack_ratio) // 1))

    base_lr = late_rates_for_k(
        k_teams,
        lo=F(shared_cfg.get("late_rate_range", ["2/5", "3/5"])[0]),
        hi=F(shared_cfg.get("late_rate_range", ["2/5", "3/5"])[1]),
    )
    base_qp = F(shared_cfg["q_proj_base"])
    if scale_mode == "NCU_Norm100":
        ncu_scale = F(int(shared_cfg.get("ncu_scale", 100)), det_mk)
        late_rates = [v * ncu_scale for v in base_lr]
        q_proj = base_qp * ncu_scale
    elif scale_mode == "Raw_CU":
        late_rates = base_lr
        q_proj = base_qp
    else:
        raise ValueError(f"Unknown scale_mode: {scale_mode}")

    cap_base, cap_add = caps_for_k(k_teams, shared_cfg)
    exp_fee = expansion_fee_override if expansion_fee_override is not None else F(shared_cfg["expansion_fee_ncu"])
    action_modes = build_action_modes(k_teams, F(shared_cfg["unit_mitigation_cost"]), cost_mult=cost_mult)

    return {
        "project_id": f"v12__{subset_tag}__{base_pid}__K{k_teams}",
        "base_project_id": base_pid,
        "subset_tag": subset_tag,
        "scale_mode": scale_mode,
        "shock_mode": shock_mode,
        "deadline_slack_ratio": str(slack_ratio),
        "q_proj_mode": q_proj_mode or shared_cfg.get("q_proj_mode", "leader_only"),
        "team_count": k_teams,
        "real_task_count": n_real,
        "workforce_count": int(parsed["w"]),
        "used_workers_det": int(used_workers),
        "skill_count": int(parsed["k"]),
        "skill_levels": int(parsed["levels"]),
        "cp_makespan": int(parsed["CP"]),
        "det_dynamic_makespan": det_mk,
        "det_dyn_eq_cp": bool(det_mk == int(parsed["CP"])),
        "det_team_finishes": det_team_finishes,
        "predecessors": pred_real,
        "worker_levels": parsed["worker_levels"],
        "task_slots_real": slots_real,
        "groups": groups,
        "base": [str(v) for v in base_durs],
        "shock_add": [str(v) for v in shock_add],
        "team_tasks": team_tasks,
        "milestone_tasks": milestones,
        "deadlines": team_deadlines,
        "project_deadline": proj_deadline,
        "late_rates": [str(v) for v in late_rates],
        "q_proj": str(q_proj),
        "action_modes": action_modes,
        "cap_base": cap_base,
        "cap_add": cap_add,
        "mc_draws": int(shared_cfg["mc_draws"]),
        "mc_seed": int(mc_seed),
        "expansion_fee": str(exp_fee),
        "priority": topo,
    }


# ---------------------------------------------------------------------------
# Pre-Filtered Schedule Bank (ZERO Infeasible Profiles, Exact Leader + Coherent Helpers)
# ---------------------------------------------------------------------------
class CleanScheduleBank:
    """
    Evaluates physical Dynamic MS-RCPSP schedules ONLY for feasible profiles at u=1
    across conditional scenario bank z in {0, 1}, using exact (prio, d) caching.
    """

    def __init__(self, c: dict, cond_bank: dict, efficacy_discount: F = F(1), alpha: F = F(9, 10), shared_sig_cache: dict = None):
        t0 = time.perf_counter()
        self.c = c
        self.modes = c["action_modes"]
        self.team_count = len(self.modes)
        self.alpha = alpha
        self.efficacy_discount = efficacy_discount
        self.feas, self.feas_sets = feasible_profiles(c)
        self.deadlines = [F(v) for v in c["deadlines"]]
        self.proj_deadline = F(c["project_deadline"])
        self.late_rates = [F(v) for v in c["late_rates"]]
        self.q_proj = F(c["q_proj"])
        self.q_proj_mode = c.get("q_proj_mode", "leader_only")
        self.milestones = c["milestone_tasks"]

        sig_cache = shared_sig_cache if shared_sig_cache is not None else {}
        rcpsp_dispatches = 0
        sig_lookups = 0
        sig_hits = 0

        dmeta = _get_meta(c)
        n_tasks = dmeta["n"]
        base_f = dmeta["base_f"]
        shock_f = dmeta["shock_f"]
        task_team = dmeta["task_team"]
        mode_eff = dmeta["mode_eff"]
        smode = c.get("shock_mode", "multiplier")
        one = F(1)

        unique_effs = sorted({eff for ms in mode_eff for eff in ms})
        eff_to_idx = {eff: idx for idx, eff in enumerate(unique_effs)}
        mode_eff_idx = [[eff_to_idx[eff] for eff in ms] for ms in mode_eff]
        mults_f = [one - efficacy_discount * eff for eff in unique_effs]

        unique_ys = list({y for z in (0, 1) for y, _ in cond_bank[z]})
        d_lcm = math.lcm(40, *(bf.denominator for bf in base_f))
        if smode == "additive" and shock_f:
            d_lcm = math.lcm(d_lcm, *(sf.denominator for sf in shock_f))
        y_lcm = math.lcm(1, *(yj.denominator for y in unique_ys for yj in y if yj))
        m_lcm = math.lcm(1, *(mf.denominator for mf in mults_f))
        d_lcm_den = d_lcm * y_lcm * m_lcm

        y_scaled = {}
        for y in unique_ys:
            by_e = []
            for mf in mults_f:
                if smode == "additive":
                    row_int = tuple(
                        int((base_f[j] + (shock_f[j] * y[j] * mf if y[j] else F(0))) * d_lcm_den)
                        for j in range(n_tasks)
                    )
                else:
                    row_int = tuple(
                        int((base_f[j] * (one + (y[j] * mf if y[j] else F(0)))) * d_lcm_den)
                        for j in range(n_tasks)
                    )
                by_e.append(row_int)
            unmit_idx = eff_to_idx.get(F(0), 0)
            y_scaled[y] = (tuple(by_e), unmit_idx)

        self.by_profile_z = {}
        for a in self.feas[1]:
            prio = effective_priority(c, a)
            costs = [F(self.modes[i][a[i]]["cost"]) for i in range(self.team_count)]
            team_e_idx = [mode_eff_idx[i][a[i]] for i in range(self.team_count)]
            task_e_idx = [team_e_idx[ti] if ti >= 0 else -1 for ti in task_team]
            z_map = {}
            for z in (0, 1):
                rows_z = []
                for y, py in cond_bank[z]:
                    by_e, unmit_idx = y_scaled[y]
                    d_int = tuple(
                        by_e[task_e_idx[j] if task_e_idx[j] >= 0 else unmit_idx][j]
                        for j in range(n_tasks)
                    )
                    sig_lookups += 1
                    key = (prio, d_lcm_den, d_int)
                    cached = sig_cache.get(key)
                    if cached is not None:
                        sig_hits += 1
                        ms_finishes, makespan = cached
                    else:
                        _, ft_int, _ = _dispatch_dynamic_int_core(dmeta, d_int, prio)
                        rcpsp_dispatches += 1
                        ms_finishes = tuple(F(max(ft_int[j] for j in ts), d_lcm_den) for ts in self.milestones)
                        makespan = F(max(ft_int), d_lcm_den)
                        sig_cache[key] = (ms_finishes, makespan)
                    proj_pen = self.q_proj * max(F(0), makespan - self.proj_deadline)
                    if self.q_proj_mode == "team_share":
                        share = proj_pen / F(self.team_count)
                        losses = tuple(
                            costs[i] + self.late_rates[i] * max(F(0), ms_finishes[i] - self.deadlines[i]) + share
                            for i in range(self.team_count)
                        )
                        tot_phys = sum(losses)
                    else:
                        losses = tuple(
                            costs[i] + self.late_rates[i] * max(F(0), ms_finishes[i] - self.deadlines[i])
                            for i in range(self.team_count)
                        )
                        tot_phys = sum(losses) + proj_pen
                    rows_z.append((losses, tot_phys, makespan, py))
                z_map[z] = rows_z
            self.by_profile_z[a] = z_map

        self.base_task_durs_z = {}
        a0 = tuple(0 for _ in range(self.team_count))
        for z in (0, 1):
            self.base_task_durs_z[z] = [(task_durations(c, y, a0, F(1)), py) for y, py in cond_bank[z]]

        self.sig_cache = sig_cache
        self.ledger = {
            "feasible_u0": len(self.feas[0]),
            "feasible_u1": len(self.feas[1]),
            "rcpsp_dispatches": rcpsp_dispatches,
            "sig_lookups": sig_lookups,
            "sig_hits": sig_hits,
            "cache_hit_pct": round(100.0 * sig_hits / sig_lookups, 2) if sig_lookups else 0.0,
            "precompute_wall_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    def stats_for_weights(self, w0: F, w1: F) -> dict:
        out = {}
        k = self.team_count
        for a in self.feas[1]:
            z_map = self.by_profile_z[a]
            team_pairs = [[] for _ in range(k)]
            lead_pairs = []
            tot_pairs = []
            mk_pairs = []
            for z, wz in ((0, w0), (1, w1)):
                if wz == 0:
                    continue
                for losses, tot_l, mk, py in z_map[z]:
                    p = wz * py
                    for i in range(k):
                        team_pairs[i].append((losses[i], p))
                    lead_pairs.append((tot_l - sum(losses), p))
                    tot_pairs.append((tot_l, p))
                    mk_pairs.append((mk, p))
            out[a] = {
                "team": [dist_stats(team_pairs[i], alpha=self.alpha) for i in range(k)],
                "leader": dist_stats(lead_pairs, alpha=self.alpha),
                "total": dist_stats(tot_pairs, alpha=self.alpha),
                "makespan": dist_stats(mk_pairs, alpha=self.alpha),
            }
        return out

    def profile_rho_minus_i(self, a: tuple, i: int, w0: F, w1: F, lam: F) -> F:
        """Exact per-scenario coherent risk rho_lam(L_phys(a) - l_i(a)) including Leader q_proj (V10-S1)."""
        pairs = []
        z_map = self.by_profile_z[a]
        for z, wz in ((0, w0), (1, w1)):
            if wz == 0:
                continue
            for losses, tot_phys, _, py in z_map[z]:
                pairs.append((tot_phys - losses[i], wz * py))
        if lam == 0:
            return sum(v * p for v, p in pairs)
        st = dist_stats(pairs, alpha=self.alpha)
        return st["mean"] + lam * st["cvar"]

    def task_duration_variances(self, w0: F, w1: F) -> list:
        n = len(self.c["base"])
        mean_d = [0.0] * n
        mean_d2 = [0.0] * n
        for z, wz in ((0, w0), (1, w1)):
            wf = float(wz)
            if wf <= 0.0:
                continue
            for d_vec, py in self.base_task_durs_z[z]:
                p = wf * float(py)
                for j in range(n):
                    dj = float(d_vec[j])
                    mean_d[j] += p * dj
                    mean_d2[j] += p * dj * dj
        return [max(0.0, mean_d2[j] - mean_d[j] * mean_d[j]) for j in range(n)]
