"""Fast Before/After Counterfactual Ablation Script (AGENTS.md compliant, <30s):
Uses a single CleanScheduleBank per (1H, 2H) with shared sig_cache to avoid redundant SGS calls.
Ablation 1 (IR Reference Profile Mismatch):
  Compares OOS TeamHarm_reb, LeaderHarm_reb, and Joint IR when the status-quo reference profile
  for Untolled_GNE_u0 is:
    - Code default: a_pess of Untolled_GNE_u0 OOS (mismatched with 1H Untolled_GNE_u0_Opt!)
    - Consistent:   a_opt  of Untolled_GNE_u0 OOS (matching 1H Untolled_GNE_u0_Opt!)
Ablation 2 (Soft-Cap Physical Cap Violation):
  Checks whether Soft-Cap (pi_over=15 < c_exp=46) achieves its apparent advantage over NMC on Tight
  by VIOLATING physical capacity B(u) (sum w_i > B(u)).
Read-only on redo/. Writes only to thesis_antigr_v2_audit_r3/.
"""
import os
import statistics
import sys
import time
from fractions import Fraction as F
from pathlib import Path

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
sys.dont_write_bytecode = True

V14 = Path(__file__).resolve().parents[1]
ROOT = V14
sys.path.insert(0, str(V14))

from src.common_v13 import read_json, read_jsonl
from src.mslib_clean_adapter import CleanScheduleBank
from src.solver_2d_chebyshev import j_sys_exact, leader_rho_map, team_jt_phys_map
from src.tawos_tier1_pipeline import (
    build_empirical_cond_bank,
    posterior_weights_for_signal,
)
from src.baselines_external import solve_external_and_trivial_baselines
from src.solver_named_quota import solve_named_quota_perstax
from src.evaluator_v13 import _resolve_deployed_oos_equilibria

OUT = Path(__file__).resolve().parent / "tables" / "addendum_ir_ref_ablation.txt"
OUT.parent.mkdir(parents=True, exist_ok=True)


def main():
    t0 = time.perf_counter()
    cfg = read_json(V14 / "config.json")
    br_dec = read_json(V14 / "data/tawos_empirical_risk_bridge.json")
    br_tr = read_json(V14 / "data/evaluator_only/tawos_heldout_residual_truth.json")
    ctxs = {c["base_project_id"]: c for c in read_jsonl(V14 / "data/mslib_decision_inputs.jsonl")}

    # 3 representative 30-task projects (includes Set1_06 & Set1_10 where Soft-Cap beat NMC on Tight!)
    sample_ids = ["MSLIB_Set1_01", "MSLIB_Set1_06", "MSLIB_Set1_10"]
    shared = cfg["shared_model_params"]
    eval_seeds = cfg["track_b_mslib"]["eval_seeds"]
    prior = [F(v) for v in br_dec["prior_z"]]
    chan = [F(v) for v in br_dec["signal_channel_p_x1_given_z"]]
    wmap = {
        "masked": posterior_weights_for_signal(prior, chan, None),
        "0": posterior_weights_for_signal(prior, chan, 0),
        "1": posterior_weights_for_signal(prior, chan, 1),
    }
    ir_tol = F(1, 100)

    ir_rows = []
    sc_rows = []

    for bpid in sample_ids:
        tp = time.perf_counter()
        c_tight = ctxs[bpid]
        cbank_1h = build_empirical_cond_bank(c_tight["groups"], br_dec["pools"], 128, int(c_tight["mc_seed"]), bpid)
        # Single 2H bank (first eval seed = 64 draws/z for fast <15s audit; or pooled 5 seeds? Let's use pooled 5 seeds with 1 shared CleanScheduleBank!)
        eval_banks = [
            build_empirical_cond_bank(c_tight["groups"], br_tr["pools"], 64, int(sd), f"{bpid}_empirical_bootstrap_b{bi}")
            for bi, sd in enumerate(eval_seeds)
        ]
        pooled_2h = {}
        for z in (0, 1):
            acc = {}
            for bk in eval_banks:
                for y, py in bk[z]:
                    acc[y] = acc.get(y, F(0)) + py / F(len(eval_banks))
            pooled_2h[z] = sorted(acc.items())

        sig_cache = {}
        # Pre-build tight full-125 banks ONCE (shares sig_cache for both tight & calibrated!)
        c_t_full = dict(c_tight)
        c_t_full["cap_add"] = 6 - int(c_tight["cap_base"])
        sched_1h_t_full = CleanScheduleBank(c_t_full, cbank_1h, shared_sig_cache=sig_cache)
        sched_2h_t_full = CleanScheduleBank(c_t_full, pooled_2h, shared_sig_cache=sig_cache)
        all_125 = sched_1h_t_full.feas[1]

        c_cal = dict(c_tight)
        c_cal["deadline_slack_ratio"] = shared["calibrated_regime"]["deadline_slack_ratio"]

        for reg, c_src in (("tight", c_tight), ("calibrated", c_cal)):
            c = dict(c_src)
            modes = c["action_modes"]
            k = len(modes)
            sched_1h = CleanScheduleBank(c, cbank_1h, shared_sig_cache=sig_cache)
            sched_2h = CleanScheduleBank(c, pooled_2h, shared_sig_cache=sig_cache)
            feas, feas_sets = sched_1h.feas, sched_1h.feas_sets
            ban_feas = {u: [a for a in feas[u] if all(int(modes[i][a[i]]["priority_boost"]) == 0 for i in range(k))] for u in (0, 1)}
            ban_sets = {u: set(ban_feas[u]) for u in (0, 1)}

            ps_mask = sched_1h.stats_for_weights(*wmap["masked"])
            if reg == "calibrated":
                b0_tr = float(ps_mask[(0, 0, 0)]["total"]["mean"])
                fee = F(max(1, int(round(0.20 * b0_tr * 4.0))), 4)
                c["expansion_fee"] = str(fee)
            else:
                fee = F(c["expansion_fee"])

            for lm in ("0", "1/4"):
                lam = F(lm)
                gamma = F(1) + lam
                for sk in ("0", "1"):
                    ps_in = sched_1h.stats_for_weights(*wmap[sk])
                    tv_in = sched_1h.task_duration_variances(*wmap[sk])
                    bo = solve_external_and_trivial_baselines(c, ps_in, tv_in, feas, feas_sets, lam, fee)
                    ref_in = bo["reference"]
                    vo = solve_named_quota_perstax(
                        c, ps_in, feas, lam, fee, ref_in["jt_phys"], ref_in["j_sys"], ref_in["leader_rho"],
                        sched=sched_1h, w0=wmap[sk][0], w1=wmap[sk][1], solve_unconstrained_ablation=False
                    )
                    ps_o = sched_2h.stats_for_weights(*wmap[sk])
                    jt_o = team_jt_phys_map(feas[1], ps_o, lam, k)
                    lr_o = leader_rho_map(feas[1], ps_o, lam)
                    js_o = {u_v: {a: j_sys_exact(u_v, a, ps_o, lam, fee) for a in feas[u_v]} for u_v in (0, 1)}

                    d_ref = bo["mechanisms"]["Untolled_GNE_u0_Opt"]
                    res_ref = _resolve_deployed_oos_equilibria(
                        "Untolled_GNE_u0_Opt", d_ref, feas, feas_sets, ban_feas, ban_sets, jt_o, js_o[0], modes, lam
                    )
                    a_ref_pess, a_ref_opt = res_ref["a_pess"], res_ref["a_opt"]

                    for mname in ("NamedModeCap", "NamedQuota_Plus_AdminBan", "NamedQuota_PersTax_NonNegTau_WBB_IR"):
                        dm = vo["mechanisms"][mname]
                        u_v = int(dm["u"])
                        res_m = _resolve_deployed_oos_equilibria(
                            mname, dm, feas, feas_sets, ban_feas, ban_sets, jt_o, js_o[u_v], modes, lam
                        )
                        ab = res_m["a_pess"]
                        trs = res_m["actual_transfers_pess"]
                        lumps = [F(v) for v in dm.get("lump_sum_offsets", ["0"] * k)] if "lump_sum_offsets" in dm else [F(0)] * k
                        sum_trs = sum(trs, F(0))
                        sum_lumps = sum(lumps, F(0))

                        for ref_tag, a_ref in (("code_a_pess", a_ref_pess), ("consistent_a_opt", a_ref_opt)):
                            reb_th = max(F(0), max((jt_o[ab][i] + gamma * (trs[i] + lumps[i])) - jt_o[a_ref][i] for i in range(k)))
                            reb_lh = max(F(0), (lr_o[ab] + gamma * (fee * F(u_v) - sum_trs - sum_lumps)) - lr_o[a_ref])
                            joint_ok = (reb_th <= ir_tol and reb_lh <= ir_tol)
                            ir_rows.append({
                                "project": bpid, "regime": reg, "lambda": lm, "x": sk, "mechanism": mname, "ref": ref_tag,
                                "TeamHarm_reb": float(reb_th), "LeaderHarm_reb": float(reb_lh), "Joint_IR_OK": int(joint_ok),
                            })

                    # Soft-Cap capacity violation check (Tight lam=0)
                    if reg == "tight" and lm == "0":
                        pi_over = F(15)
                        caps = {0: int(c["cap_base"]), 1: int(c["cap_base"]) + int(c["cap_add"])}
                        ps_in_f = sched_1h_t_full.stats_for_weights(*wmap[sk])
                        ps_o_f = sched_2h_t_full.stats_for_weights(*wmap[sk])
                        jt_in_f = team_jt_phys_map(all_125, ps_in_f, lam, k)
                        js_in_f = {u_v: {a: j_sys_exact(u_v, a, ps_in_f, lam, fee) for a in all_125} for u_v in (0, 1)}
                        jt_o_f = team_jt_phys_map(all_125, ps_o_f, lam, k)
                        js_o_f = {u_v: {a: j_sys_exact(u_v, a, ps_o_f, lam, fee) for a in all_125} for u_v in (0, 1)}
                        best_sf = None
                        for u_v in (0, 1):
                            b_cap = caps[u_v]
                            jt_sf = {}
                            for a in all_125:
                                ws = [int(modes[i][a[i]]["units"]) for i in range(k)]
                                tw = sum(ws)
                                exc = max(0, tw - b_cap)
                                jt_sf[a] = tuple(jt_in_f[a][i] + (gamma * pi_over * F(exc * ws[i], tw) if exc > 0 else F(0)) for i in range(k))
                            eq_in = [a for a in all_125 if all(jt_sf[a][i] <= jt_sf[a[:i] + (mi,) + a[i + 1:]][i] for i in range(k) for mi in range(len(modes[i])))]
                            if eq_in:
                                ap = max(eq_in, key=lambda a: js_in_f[u_v][a] + gamma * pi_over * F(max(0, sum(int(modes[i][a[i]]["units"]) for i in range(k)) - b_cap)))
                                jv = js_in_f[u_v][ap] + gamma * pi_over * F(max(0, sum(int(modes[i][ap[i]]["units"]) for i in range(k)) - b_cap))
                                if best_sf is None or jv < best_sf[0]:
                                    best_sf = (jv, u_v)
                        if best_sf is not None:
                            _, u_sf = best_sf
                            b_cap = caps[u_sf]
                            jt_sf_o = {}
                            for a in all_125:
                                ws = [int(modes[i][a[i]]["units"]) for i in range(k)]
                                tw = sum(ws)
                                exc = max(0, tw - b_cap)
                                jt_sf_o[a] = tuple(jt_o_f[a][i] + (gamma * pi_over * F(exc * ws[i], tw) if exc > 0 else F(0)) for i in range(k))
                            eq_o = [a for a in all_125 if all(jt_sf_o[a][i] <= jt_sf_o[a[:i] + (mi,) + a[i + 1:]][i] for i in range(k) for mi in range(len(modes[i])))]
                            if not eq_o:
                                regs = {a: max(jt_sf_o[a][i] - jt_sf_o[a[:i] + (mi,) + a[i + 1:]][i] for i in range(k) for mi in range(len(modes[i]))) for a in all_125}
                                me = min(regs.values())
                                eq_o = [a for a in all_125 if regs[a] == me]
                            ap_o = max(eq_o, key=lambda a: js_o_f[u_sf][a] + gamma * pi_over * F(max(0, sum(int(modes[i][a[i]]["units"]) for i in range(k)) - b_cap)))
                            tw_o = sum(int(modes[i][ap_o[i]]["units"]) for i in range(k))
                            exc_o = max(0, tw_o - b_cap)
                            j_sf_o = float(js_o_f[u_sf][ap_o] + gamma * pi_over * F(exc_o))
                            dm_nmc = vo["mechanisms"]["NamedModeCap"]
                            u_nmc = int(dm_nmc["u"])
                            res_nmc = _resolve_deployed_oos_equilibria("NamedModeCap", dm_nmc, feas, feas_sets, ban_feas, ban_sets, jt_o, js_o[u_nmc], modes, lam)
                            j_nmc_o = float(js_o[u_nmc][res_nmc["a_pess"]])
                            sc_rows.append({
                                "project": bpid, "x": sk, "u_sf": u_sf, "B(u_sf)": b_cap, "sum_w_sf": tw_o, "excess": exc_o,
                                "u_nmc": u_nmc, "J_sf": j_sf_o, "J_nmc": j_nmc_o, "SC_minus_NMC": j_sf_o - j_nmc_o,
                            })
        print(f"  done {bpid} in {time.perf_counter()-tp:.1f}s", flush=True)

    n_br = 2 * len(sample_ids)
    lines = [
        f"Elapsed: {time.perf_counter()-t0:.1f}s",
        "=== ABLATION 1: OOS IR UNDER Untolled_GNE_u0 a_pess (CODE) vs a_opt (CONSISTENT WITH 1H) ===",
        f"Sample: {len(sample_ids)} representative projects ({', '.join(sample_ids)}), {n_br} branches per (regime, lambda)",
    ]
    for reg in ("tight", "calibrated"):
        for lm in ("0", "1/4"):
            lines.append(f"\n-- {reg} lam={lm} --")
            for mname in ("NamedModeCap", "NamedQuota_Plus_AdminBan", "NamedQuota_PersTax_NonNegTau_WBB_IR"):
                pess_r = [r for r in ir_rows if r["regime"] == reg and r["lambda"] == lm and r["mechanism"] == mname and r["ref"] == "code_a_pess"]
                opt_r = [r for r in ir_rows if r["regime"] == reg and r["lambda"] == lm and r["mechanism"] == mname and r["ref"] == "consistent_a_opt"]
                lines.append(
                    f"  {mname:<36} | Code(a_pess): JointIR={sum(r['Joint_IR_OK'] for r in pess_r):2d}/{n_br}, "
                    f"TH_reb={statistics.mean(r['TeamHarm_reb'] for r in pess_r):5.2f}, LH_reb={statistics.mean(r['LeaderHarm_reb'] for r in pess_r):5.2f} "
                    f"|| Consistent(a_opt): JointIR={sum(r['Joint_IR_OK'] for r in opt_r):2d}/{n_br}, "
                    f"TH_reb={statistics.mean(r['TeamHarm_reb'] for r in opt_r):5.2f}, LH_reb={statistics.mean(r['LeaderHarm_reb'] for r in opt_r):5.2f}"
                )

    lines.append("\n=== ABLATION 2: SOFT-CAP (pi_over=15 < c_exp=46) PHYSICAL CAP VIOLATION CHECK (Tight lam=0) ===")
    for r in sc_rows:
        lines.append(
            f"  {r['project']} x={r['x']}: u_sf={r['u_sf']} B={r['B(u_sf)']} sum_w={r['sum_w_sf']} EXCESS={r['excess']} "
            f"| u_nmc={r['u_nmc']} | J_sf={r['J_sf']:.2f} vs J_nmc={r['J_nmc']:.2f} (diff={r['SC_minus_NMC']:+.2f})"
        )
    beats = [r for r in sc_rows if r["SC_minus_NMC"] < -1e-6]
    beats_viol = [r for r in beats if r["excess"] > 0]
    lines.append(
        f"  Summary: Soft-Cap beats NMC on {len(beats)}/{len(sc_rows)} available Tight lam=0 branches; "
        f"of those, {len(beats_viol)}/{len(beats)} VIOLATE physical capacity B(u) (excess > 0 with u_sf=0, paying pi_over=15 instead of c_exp=46)!"
    )

    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
