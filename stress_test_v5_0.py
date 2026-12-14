"""
stress_test_v5_0.py
Exports `HardenedMacroEconomyV51 = MacroEconomyV53` across the entire pipeline
and executes the 50-Seed Adversarial ZLB (0.5%) / Volcker (16.0%) Stress Gate.
"""
from __future__ import annotations
from concurrent.futures import ProcessPoolExecutor
import math
import os
import time
from typing import Any, Dict, Tuple
from clean_sfc_v5_0 import ClosedMacroEconomyV50
from clean_sfc_v5_3 import MacroEconomyV53

HardenedMacroEconomyV51 = MacroEconomyV53


def inject_adversarial_policy(sim: ClosedMacroEconomyV50, seed_idx: int, q: int) -> None:
    if 1 <= seed_idx <= 15:
        fed, mult = 0.50, 0.65
    elif 16 <= seed_idx <= 30:
        fed, mult = 16.00, 1.45
    elif 31 <= seed_idx <= 45:
        fed = 0.50 if (q % 60) < 35 else 16.00
        mult = 0.70 if (q % 60) < 35 else 1.40
    else:
        fed = 0.50 if ((q // 6) % 2 == 0) else 16.00
        mult = 1.45 if ((q // 8) % 2 == 0) else 0.65

    sim._pending_policy = {
        "announced_fed_rate_pct": fed,
        "announced_tax_mult": mult,
        "top_bracket_4_pct": round(min(65.0, 38.0 * mult), 2),
    }


def _stress_seed_worker(args: Tuple[Any, int, int, bool, bool]) -> Dict[str, Any]:
    cls, s, quarters, mkt_treasury, coupled_spend = args
    r_key = (
        "A_ZLB_0.5%" if s <= 15
        else "B_VOLCKER_16%" if s <= 30
        else "C_WHIPSAW_CRASH" if s <= 45
        else "D_RAPID_TOGGLE"
    )
    sim = cls(
        world_seed=s * 137,
        nat_seed=s * 997,
        market_clearing_treasury=mkt_treasury,
        coupled_spending=coupled_spend,
    )
    nan_flags, zombie_banks, ghost_zombies, max_drift = 0, 0, 0, 0
    try:
        last_state, last_diag = {}, {}
        for q in range(1, quarters + 1):
            inject_adversarial_policy(sim, s, q)
            last_state, last_diag = sim.step_town()
            drift = abs(sum(sim.ledger.balances.values()))
            if drift > max_drift:
                max_drift = drift
            for v in last_state.values():
                if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
                    nan_flags += 1
            for v in last_diag.values():
                if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
                    nan_flags += 1
            if last_state["bank_car_pct"] <= 0.01:
                zombie_banks += 1
            if last_diag.get("ghost_zombies_active", 0) > 0:
                ghost_zombies += 1
        return {
            "ok": True,
            "seed": s,
            "r_key": r_key,
            "tx": sim.ledger.tx_seq,
            "nan_flags": nan_flags,
            "zombie_banks": zombie_banks,
            "ghost_zombies": ghost_zombies,
            "max_drift": max_drift,
            "last_state": last_state,
            "last_diag": last_diag,
        }
    except Exception as exc:
        return {
            "ok": False,
            "seed": s,
            "r_key": r_key,
            "quarter": sim.quarter,
            "err": repr(exc),
        }


def run_50_seed_stress_suite(
    cls=MacroEconomyV53,
    quarters: int = 120,
    market_clearing_treasury: bool = False,
    coupled_spending: bool = True,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    crashes, zombie_banks, nan_flags, ghost_zombies, total_tx, max_drift = 0, 0, 0, 0, 0, 0
    regime_stats = {
        "A_ZLB_0.5%": {"rent": [], "own_pct": [], "house_p": [], "tenants": [], "cores": [], "cb_k": [], "cb_y": [], "tb_y": [], "priv_sh": []},
        "B_VOLCKER_16%": {"rent": [], "own_pct": [], "house_p": [], "tenants": [], "cores": [], "cb_k": [], "cb_y": [], "tb_y": [], "priv_sh": []},
        "C_WHIPSAW_CRASH": {"rent": [], "own_pct": [], "house_p": [], "tenants": [], "cores": [], "cb_k": [], "cb_y": [], "tb_y": [], "priv_sh": []},
        "D_RAPID_TOGGLE": {"rent": [], "own_pct": [], "house_p": [], "tenants": [], "cores": [], "cb_k": [], "cb_y": [], "tb_y": [], "priv_sh": []},
    }
    workers = min(max(1, (os.cpu_count() or 4)), 10)
    tasks = [(cls, s, quarters, market_clearing_treasury, coupled_spending) for s in range(1, 51)]

    with ProcessPoolExecutor(max_workers=workers) as pool:
        for res in pool.map(_stress_seed_worker, tasks, chunksize=2):
            if not res["ok"]:
                crashes += 1
                print(f"[FAIL] Seed {res['seed']} ({res['r_key']}) crashed at Q{res['quarter']}: {res['err']}")
                continue
            r_key = res["r_key"]
            total_tx += res["tx"]
            nan_flags += res["nan_flags"]
            zombie_banks += res["zombie_banks"]
            ghost_zombies += res.get("ghost_zombies", 0)
            max_drift = max(max_drift, int(res.get("max_drift", 0)))
            last_state, last_diag = res["last_state"], res["last_diag"]
            if "market_rent_usd" in last_diag:
                regime_stats[r_key]["rent"].append(last_diag["market_rent_usd"])
                regime_stats[r_key]["own_pct"].append(last_diag["homeownership_pct"])
                regime_stats[r_key]["house_p"].append(last_state["house_price_usd"])
                regime_stats[r_key]["tenants"].append(last_diag["active_tenants"])
                regime_stats[r_key]["cores"].append(last_diag["co_residing_young_adults"])
                regime_stats[r_key]["cb_k"].append(last_diag.get("corp_bonds_k", 0.0))
                regime_stats[r_key]["cb_y"].append(last_diag.get("corp_bond_yield_pct", 0.0))
                regime_stats[r_key]["tb_y"].append(last_diag.get("tbill_yield_pct", 0.0))
                regime_stats[r_key]["priv_sh"].append(last_diag.get("priv_tbill_share_pct", 0.0))

    dt = time.perf_counter() - t0
    mode_tag = f"mkt={market_clearing_treasury},coupled={coupled_spending}"
    print(
        f"[{cls.__name__} | {mode_tag}] 50 extreme worlds x {quarters}q ({total_tx:,} tx, workers={workers}) in {dt:.2f}s | "
        f"Crashes: {crashes} | NaN/Inf: {nan_flags} | MaxDrift: ${max_drift / 100.0:.2f} | "
        f"Zombie-Bank Qtrs: {zombie_banks} | Ghost-Zombie Qtrs: {ghost_zombies}"
    )
    for rk, st in regime_stats.items():
        if st["rent"]:
            n = len(st["rent"])
            print(
                f" -> {rk:<16} | House=${sum(st['house_p'])/n:6.1f} | "
                f"Rent=${sum(st['rent'])/n:6.2f}/q | Own={sum(st['own_pct'])/n:4.1f}% | "
                f"TBillY={sum(st['tb_y'])/n:5.2f}% (Priv={sum(st['priv_sh'])/n:4.1f}%) | "
                f"CorpBonds=${sum(st['cb_k'])/n:6.1f}k @{sum(st['cb_y'])/n:4.1f}%"
            )
    if crashes > 0 or nan_flags > 0 or zombie_banks > 0 or ghost_zombies > 0 or max_drift != 0:
        raise SystemExit(1)
    return regime_stats


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="50-Seed Extreme Policy Stress Gate for AB-SFC v5.3+")
    parser.add_argument("--quarters", type=int, default=120)
    parser.add_argument("--market-clearing-treasury", action=argparse.BooleanOptionalAction, default=False)
    parser.add_argument("--coupled-spending", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--both-treasury-modes", action="store_true", help="Run 50-seed gate on BOTH Fed and Market-Clearing Treasury")
    args = parser.parse_args()
    if args.both_treasury_modes:
        run_50_seed_stress_suite(MacroEconomyV53, quarters=args.quarters, market_clearing_treasury=False, coupled_spending=args.coupled_spending)
        run_50_seed_stress_suite(MacroEconomyV53, quarters=args.quarters, market_clearing_treasury=True, coupled_spending=args.coupled_spending)
    else:
        run_50_seed_stress_suite(
            MacroEconomyV53,
            quarters=args.quarters,
            market_clearing_treasury=bool(args.market_clearing_treasury),
            coupled_spending=bool(args.coupled_spending),
        )
