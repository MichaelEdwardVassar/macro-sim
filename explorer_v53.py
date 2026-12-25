"""
explorer_v53.py
Multi-Branch Yearly-Checkpointing Telemetry Collector & Interactive HTML Explorer for AB-SFC v5.3+.

Features:
  - Automatic yearly state checkpoints (`results/checkpoints/<branch>/year_<Y>.pkl`) at the end of every year.
  - Rewind to ANY past year of ANY branch and fork a new counterfactual branch with different policy variables
    (`--fork-from <parent_branch>:<year> --branch <new_name> --fed ... --tax-top ... --reserve-req ... --gov-spend ...`).
  - Persistent multi-branch registry (`results/branches/*.json`) bundled into a single self-contained HTML explorer
    (`results/macro_explorer_v53.html`) with side-by-side branch comparison & overlaid counterfactual charts.
  - Deep micro-telemetry across Population & Constant-Exponential Life Expectancy, Food & Marginal Land Expansion,
    Housing & Luxury Estates, All 9 Sectors (Accrual ROI & Decoupled R&D), 5 Skill Guilds, and Bank Failures / FDIC Costs.

Usage Examples:
  # 1. Run 30-year baseline (saves checkpoints year_1..year_30 under results/checkpoints/baseline/)
  .venv/bin/python explorer_v53.py --branch baseline --years 30 --seed 42

  # 2. Go back to Year 10 and fork a tight-money Volcker shock branch
  .venv/bin/python explorer_v53.py --fork-from baseline:10 --branch volcker_y10 --years 30 --fed 16.5 --tax-top 46

  # 3. Go back to Year 10 and fork a low-rate growth & marginal-land expansion branch
  .venv/bin/python explorer_v53.py --fork-from baseline:10 --branch growth_boom_y10 --years 30 --fed 1.2 --tax-top 26 --gov-spend 1.25
"""
from __future__ import annotations
import argparse
import http.server
import json
import math
import pickle
import shutil
import socketserver
import statistics
import webbrowser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from clean_sfc_v5_0 import (
    SECTORS, GUILDS, GUILD_SECTORS, VALID_MONETARY_REGIMES,
    VALID_GOLD_MINING_MODES, VALID_GOLD_SHOCK_MODES,
    MORT_ACCIDENT_Q, MORT_K_ILL, MORT_P_ILL, MORT_K_NUT,
    illness_age_params, med_cure_fraction,
)
from manual_policy_sim_v53 import ControllableMacroEconomyV53, parse_policy_schedule

MONETARY_REGIME_LABELS: Dict[str, str] = {
    "fixed_rate": "Fixed Rate (Default — Off)",
    "ngdp_level": "NGDP Level Targeting",
    "ngdp_growth": "NGDP Growth Targeting",
    "taylor_rule": "Taylor Rule (Inflation)",
    "base_money_growth": "Base Money Growth (Friedman k%)",
    "gold_standard": "Gold Standard (Convertible Bullion)",
}


def compute_gini(values: List[float]) -> float:
    vals = sorted(max(0.0, float(v)) for v in values)
    n = len(vals)
    tot = sum(vals)
    if n == 0 or tot <= 1e-9:
        return 0.0
    cum = sum((i + 1) * v for i, v in enumerate(vals))
    return round((2.0 * cum) / (n * tot) - (n + 1.0) / n, 3)


def pctile(sorted_vals: List[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(round(p * (len(sorted_vals) - 1)))))
    return sorted_vals[idx]


def compute_period_life_expectancy_yrs(
    alive_citizens: List[Any],
    med_frontier_tfp: float = 1.0,
    med_coverage: float = 1.0,
    mean_vice_ill_q: float = 0.0,
) -> float:
    """
    Computes actuarial period life expectancy at age 18 (18 + e_18) in years by directly integrating
    the exact age-specific illness-and-mortality Markov chain given current `med_frontier_tfp`,
    realized `MEDICINE` prescription coverage, cross-sectional acute malnutrition, and working-age vice hazard.
    """
    if not alive_citizens:
        return 75.0
    mean_mal = sum(max(0.0, 0.60 - c.nutrition) for c in alive_citizens) / len(alive_citizens)
    cure_frac = med_cure_fraction(med_frontier_tfp, med_coverage)

    # Discretize unbounded illness_severity onto a fine non-linear grid [0, 6.0]
    n_grid = 56
    s_grid = [6.0 * ((i / (n_grid - 1)) ** 1.8) for i in range(n_grid)]
    s_max = s_grid[-1]

    def _add_mass(dist_arr: List[float], val: float, mass: float) -> None:
        if val <= 0.0:
            dist_arr[0] += mass
            return
        if val >= s_max:
            dist_arr[-1] += mass
            return
        lo, hi = 0, n_grid - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if s_grid[mid] <= val:
                lo = mid
            else:
                hi = mid
        w = (val - s_grid[lo]) / (s_grid[hi] - s_grid[lo])
        dist_arr[lo] += mass * (1.0 - w)
        dist_arr[hi] += mass * w

    dist = [0.0] * n_grid
    dist[0] = 1.0
    exp_qtrs_above_18 = 0.0
    mal_h = MORT_K_NUT * mean_mal

    for age_q in range(72, 600):
        surv_tot = sum(dist)
        if surv_tot < 1e-5:
            break
        exp_qtrs_above_18 += surv_tot
        age_yrs = age_q / 4.0
        imm_decay, imm_clear, age_ill_rate, shock_mean = illness_age_params(age_yrs)
        p_ill = 1.0 - math.exp(-max(0.002, age_ill_rate))
        vice_q_add = max(0.0, float(mean_vice_ill_q)) if age_q < 260 else 0.0
        nxt = [0.0] * n_grid
        for i, prob in enumerate(dist):
            if prob < 1e-12:
                continue
            s0 = max(0.0, s_grid[i] * imm_decay - imm_clear) + vice_q_add
            # Branch 1: no new illness shock this quarter
            s_no = s0 * (1.0 - cure_frac) if s0 > 0.02 else s0
            h_no = MORT_ACCIDENT_Q + MORT_K_ILL * (s_no ** MORT_P_ILL) + mal_h
            _add_mass(nxt, s_no, prob * (1.0 - p_ill) * math.exp(-h_no))
            # Branch 2: new illness shock ~ Uniform(0.65, 1.35) * shock_mean (3-point quadrature)
            p_yes_each = prob * p_ill * (1.0 / 3.0)
            for mult in (0.72, 1.0, 1.28):
                s1 = s0 + mult * shock_mean
                s_yes = s1 * (1.0 - cure_frac) if s1 > 0.02 else s1
                h_yes = MORT_ACCIDENT_Q + MORT_K_ILL * (s_yes ** MORT_P_ILL) + mal_h
                _add_mass(nxt, s_yes, p_yes_each * math.exp(-h_yes))
        dist = nxt

    return round(18.0 + exp_qtrs_above_18 / 4.0, 1)


def _format_policy_desc(
    parent_branch: Optional[str],
    fork_year: int,
    fed: Optional[float],
    tax_top: Optional[float],
    reserve_req: Optional[float],
    gov_spend: Optional[float],
    auto_policy: bool,
    schedule_spec: str,
    market_clearing_treasury: Optional[bool] = None,
    coupled_spending: Optional[bool] = None,
    spending_coupling: Optional[float] = None,
    fed_backstop: Optional[bool] = None,
    enable_vice_markets: Optional[bool] = None,
    vice_legal: Optional[bool] = None,
    pay_ior: Optional[bool] = None,
    monetary_regime: Optional[str] = None,
    monetary_target_pct: Optional[float] = None,
    sterilize_ior: Optional[bool] = None,
    gold_cover_pct: Optional[float] = None,
    gold_mining_mode: Optional[str] = None,
    gold_hoarding_runs: Optional[bool] = None,
    gold_shock_mode: Optional[str] = None,
    realistic_init_demographics: Optional[bool] = None,
    staple_pantry_mult: Optional[float] = None,
    food_price_extrapolation: Optional[bool] = None,
    tax_progressivity: Optional[float] = None,
    rd_divide_by_capital: Optional[bool] = None,
    rd_speed_mult: Optional[float] = None,
    rd_power_mult: Optional[float] = None,
    use_bea_depreciation: Optional[bool] = None,
    enable_grain_futures: Optional[bool] = None,
    enable_deep_futures: Optional[bool] = None,
    enable_going_concern_ma: Optional[bool] = None,
    enable_dynamic_banking: Optional[bool] = None,
    init_banks: Optional[int] = None,
    enable_smooth_fiscal_school: Optional[bool] = None,
    enable_gig_clearing: Optional[bool] = None,
    enable_organic_dynamics: Optional[bool] = None,
    init_adults: Optional[int] = None,
    init_merchant_grain_qtrs: Optional[float] = None,
    enable_v60_livestock: Optional[bool] = None,
    enable_v60_heirloom: Optional[bool] = None,
    enable_v60_cold_chain: Optional[bool] = None,
    enable_v60_social_forage: Optional[bool] = None,
    enable_targeted_food_relief: Optional[bool] = None,
    enable_rent_tax_evasion: Optional[bool] = None,
    enable_realistic_visibility: Optional[bool] = None,
    enable_bank_audits: Optional[bool] = None,
    enable_mkt_stats_bureau: Optional[bool] = None,
    enable_active_survival: Optional[bool] = None,
    enable_food_riots: Optional[bool] = None,
    enable_historical_eras: Optional[bool] = None,
    historical_era_mode: Optional[str] = None,
    enable_speculator_banks: Optional[bool] = None,
    usury_cap_pct: Optional[float] = None,
    enable_criminal_record: Optional[bool] = None,
) -> str:
    parts: List[str] = []
    reg_eff = monetary_regime or "fixed_rate"
    tgt_eff = 4.0 if monetary_target_pct is None else float(monetary_target_pct)
    if reg_eff == "gold_standard":
        cov_eff = 40.0 if gold_cover_pct is None else float(gold_cover_pct)
        gm_eff = gold_mining_mode or "elastic"
        gh_eff = True if gold_hoarding_runs is None else bool(gold_hoarding_runs)
        gs_eff = gold_shock_mode or "none"
        g_bits = [f"{cov_eff:.0f}% cov", f"fixed {tgt_eff:.1f}%" if gm_eff == "fixed" else "elastic"]
        if not gh_eff:
            g_bits.append("no-runs")
        if gs_eff != "none":
            g_bits.append(gs_eff)
        parts.append(f"Gold({', '.join(g_bits)})")
    elif reg_eff != "fixed_rate":
        reg_short = {
            "ngdp_level": f"NGDP-Lvl({tgt_eff:.1f}%)",
            "ngdp_growth": f"NGDP-Gr({tgt_eff:.1f}%)",
            "taylor_rule": f"Taylor({tgt_eff:.1f}%)",
            "base_money_growth": f"BaseMoney({tgt_eff:.1f}%)",
        }.get(reg_eff, f"{reg_eff}({tgt_eff:.1f}%)")
        parts.append(reg_short)
    if auto_policy:
        parts.append("Stochastic Policy")
    else:
        if fed is not None and reg_eff == "fixed_rate":
            parts.append(f"Fed={fed:.1f}%")
        if tax_top is not None:
            parts.append(f"Tax={tax_top:.1f}%")
        if reserve_req is not None:
            parts.append(f"RRR={reserve_req:.1f}%")
        if gov_spend is not None:
            parts.append(f"Gov={gov_spend:.2f}x")
    if market_clearing_treasury is True:
        parts.append("MktTreasury(OptC)" if fed_backstop else "MktTreasury(NoBackstop)")
    elif market_clearing_treasury is False:
        parts.append("FedTreasury")
    if spending_coupling is not None:
        sc_eff = max(0.0, float(spending_coupling))
        if sc_eff == 0.0:
            parts.append("Coupling=0.0×(Off)")
        elif abs(sc_eff - 1.0) > 1e-6:
            parts.append(f"Coupling={sc_eff:.2f}×")
    elif coupled_spending is False:
        parts.append("Coupling=0.0×(Off)")
    if enable_vice_markets is False:
        parts.append("Vice(Off)")
    elif vice_legal is True:
        parts.append("Vice(Legal 2x)")
    elif vice_legal is False:
        parts.append("Vice(Illegal 5x)")
    if pay_ior is True:
        parts.append("IOR(Sterilized)" if sterilize_ior else "IOR(On)")
    elif pay_ior is False:
        parts.append("IOR(Off)")
    if realistic_init_demographics is True:
        parts.append("RealPop(t=0)")
    if staple_pantry_mult is not None and abs(float(staple_pantry_mult) - 2.0) > 1e-6:
        parts.append(f"Pantry={float(staple_pantry_mult):.1f}×")
    if food_price_extrapolation is True:
        parts.append("FoodExtrap(1q)")
    if tax_progressivity is not None and abs(float(tax_progressivity) - 1.0) > 1e-6:
        tp_v = float(tax_progressivity)
        tp_tag = "Flat" if abs(tp_v) < 1e-6 else ("Regr" if tp_v < 0 else ("Postwar" if abs(tp_v - 2.0) < 1e-6 else ("Ultra" if tp_v >= 2.49 else "")))
        parts.append(f"TaxProg={tp_v:.2f}({tp_tag})" if tp_tag else f"TaxProg={tp_v:.2f}")
    rd_spd_eff = rd_speed_mult if rd_speed_mult is not None else (4.0 * float(rd_power_mult) if rd_power_mult is not None else None)
    if rd_divide_by_capital is True:
        parts.append("RD/K(Legacy)")
    elif rd_spd_eff is not None and abs(float(rd_spd_eff) - 1.0) > 1e-6:
        parts.append(f"R&D={float(rd_spd_eff):.2f}×")
    if use_bea_depreciation is False:
        parts.append("Depr(Legacy)")
    if enable_grain_futures is False:
        parts.append("Futures(Off)")
    elif enable_deep_futures is False:
        parts.append("Futures(Stage1)")
    if enable_going_concern_ma is False:
        parts.append("M&A(Off)")
    if enable_dynamic_banking is False:
        parts.append("Banks(2-Fixed)")
    elif init_banks is not None and init_banks != (6 if (init_adults or 1000) >= 2500 else 4):
        parts.append(f"InitBanks={int(init_banks)}")
    if enable_smooth_fiscal_school is False:
        parts.append("SchoolFisc(Legacy)")
    if enable_gig_clearing is False:
        parts.append("Gig(Legacy)")
    if enable_organic_dynamics is False:
        parts.append("Organic(Legacy)")
    if init_adults is not None and int(init_adults) != 1000:
        parts.append(f"Adults={int(init_adults):,}")
    if init_merchant_grain_qtrs is not None and abs(float(init_merchant_grain_qtrs) - 0.85) > 1e-6:
        parts.append(f"InitGrain={float(init_merchant_grain_qtrs):.2f}q")
    if enable_v60_livestock is False:
        parts.append("Livestock(Off)")
    if enable_v60_heirloom is False:
        parts.append("Heirloom(Off)")
    if enable_v60_cold_chain is False:
        parts.append("ColdChain(Off)")
    if enable_v60_social_forage is False:
        parts.append("SocialForage(Off)")
    if enable_targeted_food_relief is True:
        parts.append("FoodRelief(On)")
    if enable_rent_tax_evasion is True:
        parts.append("RentCheat(On)")
    if enable_realistic_visibility is False:
        parts.append("Visibility(Omniscient)")
    if enable_bank_audits is True:
        parts.append("BankAudits(On)")
    if enable_mkt_stats_bureau is True:
        parts.append("StatsBureau(On)")
    if enable_active_survival is False:
        parts.append("ActiveSurv(Off)")
    if enable_food_riots is False:
        parts.append("FoodRiots(Off)")
    if enable_historical_eras is False:
        parts.append("HistEras(Off)")
    elif enable_historical_eras is True:
        parts.append(f"HistEras({historical_era_mode or 'endogenous'})")
    if enable_speculator_banks is False:
        parts.append("SpecBanks(Off)")
    elif usury_cap_pct is not None and abs(float(usury_cap_pct) - 36.0) > 1e-6:
        parts.append(f"Usury={float(usury_cap_pct):.0f}%")
    if enable_criminal_record is False:
        parts.append("CrimRec(Off)")
    if schedule_spec:
        parts.append(f"Sched({schedule_spec})")
    pol_str = ", ".join(parts) if parts else "Stochastic Endogenous Policy"
    if parent_branch is not None and fork_year > 0:
        return f"Forked from {parent_branch} @ Yr {fork_year} ({pol_str})"
    return pol_str


def collect_simulation_telemetry(
    branch_name: str = "baseline",
    years: int = 30,
    seed: int = 42,
    fed: Optional[float] = None,
    tax_top: Optional[float] = None,
    reserve_req: Optional[float] = None,
    gov_spend: Optional[float] = None,
    auto_policy: bool = False,
    schedule_spec: str = "",
    fork_from: Optional[Tuple[str, int]] = None,
    checkpoints_root: Optional[Path] = None,
    market_clearing_treasury: Optional[bool] = None,
    coupled_spending: Optional[bool] = None,
    spending_coupling: Optional[float] = None,
    fed_backstop: Optional[bool] = None,
    enable_vice_markets: Optional[bool] = None,
    vice_legal: Optional[bool] = None,
    pay_ior: Optional[bool] = None,
    monetary_regime: Optional[str] = None,
    monetary_target_pct: Optional[float] = None,
    sterilize_ior: Optional[bool] = None,
    gold_cover_pct: Optional[float] = None,
    gold_mining_mode: Optional[str] = None,
    gold_hoarding_runs: Optional[bool] = None,
    gold_shock_mode: Optional[str] = None,
    realistic_init_demographics: Optional[bool] = None,
    staple_pantry_mult: Optional[float] = None,
    food_price_extrapolation: Optional[bool] = None,
    tax_progressivity: Optional[float] = None,
    rd_divide_by_capital: Optional[bool] = None,
    rd_speed_mult: Optional[float] = None,
    rd_power_mult: Optional[float] = None,
    use_bea_depreciation: Optional[bool] = None,
    enable_grain_futures: Optional[bool] = None,
    enable_deep_futures: Optional[bool] = None,
    enable_going_concern_ma: Optional[bool] = None,
    enable_dynamic_banking: Optional[bool] = None,
    init_banks: Optional[int] = None,
    enable_smooth_fiscal_school: Optional[bool] = None,
    enable_gig_clearing: Optional[bool] = None,
    enable_organic_dynamics: Optional[bool] = None,
    init_adults: Optional[int] = None,
    init_merchant_grain_qtrs: Optional[float] = None,
    enable_v60_livestock: Optional[bool] = None,
    enable_v60_heirloom: Optional[bool] = None,
    enable_v60_cold_chain: Optional[bool] = None,
    enable_v60_social_forage: Optional[bool] = None,
    enable_targeted_food_relief: Optional[bool] = None,
    enable_rent_tax_evasion: Optional[bool] = None,
    enable_realistic_visibility: Optional[bool] = None,
    enable_bank_audits: Optional[bool] = None,
    enable_mkt_stats_bureau: Optional[bool] = None,
    enable_active_survival: Optional[bool] = None,
    enable_food_riots: Optional[bool] = None,
    enable_historical_eras: Optional[bool] = None,
    historical_era_mode: Optional[str] = None,
    enable_speculator_banks: Optional[bool] = None,
    usury_cap_pct: Optional[float] = None,
    enable_criminal_record: Optional[bool] = None,
) -> Dict[str, Any]:
    total_quarters = years * 4
    parent_branch: Optional[str] = None
    fork_year: int = 0
    start_q: int = 0

    branch_ckpt_dir = (checkpoints_root / branch_name) if checkpoints_root is not None else None
    if branch_ckpt_dir is not None:
        branch_ckpt_dir.mkdir(parents=True, exist_ok=True)

    if fork_from is not None:
        parent_branch, fork_year = fork_from
        if checkpoints_root is None:
            raise ValueError("checkpoints_root is required when --fork-from is used.")
        ckpt_path = checkpoints_root / parent_branch / f"year_{fork_year}.pkl"
        if not ckpt_path.exists():
            raise FileNotFoundError(
                f"Checkpoint not found: {ckpt_path}. Run parent branch '{parent_branch}' up to Year {fork_year} first."
            )
        with ckpt_path.open("rb") as fh:
            snap = pickle.load(fh)
        sim: ControllableMacroEconomyV53 = snap["sim"]
        seed = int(snap.get("seed", seed))
        start_q = int(snap["quarter"])
        known_alive = set(snap["known_alive"])
        all_death_ages: List[float] = list(snap["all_death_ages"])
        rolling_deaths_window: List[List[float]] = [list(w) for w in snap["rolling_deaths_window"]]
        quarters_data: List[Dict[str, Any]] = list(snap["quarters_data"])

        if total_quarters <= start_q:
            raise ValueError(
                f"Target --years {years} (Q{total_quarters}) must exceed fork checkpoint Year {fork_year} (Q{start_q})."
            )

        # Copy inherited checkpoints (year_1 .. year_fork) so child branches can also be forked at any year
        if branch_ckpt_dir is not None and parent_branch != branch_name:
            parent_dir = checkpoints_root / parent_branch
            for y_prev in range(1, fork_year + 1):
                src_p = parent_dir / f"year_{y_prev}.pkl"
                if src_p.exists():
                    shutil.copy2(src_p, branch_ckpt_dir / f"year_{y_prev}.pkl")

        if auto_policy:
            sim.clear_manual_policy()
            if market_clearing_treasury is not None:
                sim.market_clearing_treasury = bool(market_clearing_treasury)
            if spending_coupling is not None:
                sim.spending_coupling = max(0.0, float(spending_coupling))
                sim.coupled_spending = sim.spending_coupling > 0.0
            elif coupled_spending is not None:
                sim.coupled_spending = bool(coupled_spending)
                sim.spending_coupling = 1.0 if sim.coupled_spending else 0.0
            if fed_backstop is not None:
                sim.fed_backstop = bool(fed_backstop)
            if enable_vice_markets is not None:
                sim.enable_vice_markets = bool(enable_vice_markets)
            if vice_legal is not None:
                sim.vice_legal = bool(vice_legal)
            if pay_ior is not None:
                sim.pay_ior = bool(pay_ior)
            if staple_pantry_mult is not None:
                sim.staple_pantry_mult = max(0.0, float(staple_pantry_mult))
            if food_price_extrapolation is not None:
                sim.food_price_extrapolation = bool(food_price_extrapolation)
            if tax_progressivity is not None:
                sim.tax_progressivity = max(-0.5, min(2.5, float(tax_progressivity)))
            if rd_divide_by_capital is not None:
                sim.rd_divide_by_capital = bool(rd_divide_by_capital)
            if rd_speed_mult is not None:
                sim.rd_speed_mult = max(0.0, min(12.0, float(rd_speed_mult)))
                sim.rd_power_mult = sim.rd_speed_mult / 4.0
            elif rd_power_mult is not None:
                sim.rd_power_mult = max(0.0, min(3.0, float(rd_power_mult)))
                sim.rd_speed_mult = 4.0 * sim.rd_power_mult
            if use_bea_depreciation is not None:
                sim.use_bea_depreciation = bool(use_bea_depreciation)
                sim._sync_depreciation_rates()
            if enable_grain_futures is not None:
                sim.enable_grain_futures = bool(enable_grain_futures)
            if enable_deep_futures is not None:
                sim.enable_deep_futures = bool(enable_deep_futures)
            if enable_going_concern_ma is not None:
                sim.enable_going_concern_ma = bool(enable_going_concern_ma)
            if enable_dynamic_banking is not None:
                sim.enable_dynamic_banking = bool(enable_dynamic_banking)
            if enable_smooth_fiscal_school is not None:
                sim.enable_smooth_fiscal_school = bool(enable_smooth_fiscal_school)
            if enable_gig_clearing is not None:
                sim.enable_gig_clearing = bool(enable_gig_clearing)
            if enable_organic_dynamics is not None:
                sim.enable_organic_dynamics = bool(enable_organic_dynamics)
            if enable_v60_livestock is not None:
                sim.enable_v60_livestock = bool(enable_v60_livestock)
            if enable_v60_heirloom is not None:
                sim.enable_v60_heirloom = bool(enable_v60_heirloom)
            if enable_v60_cold_chain is not None:
                sim.enable_v60_cold_chain = bool(enable_v60_cold_chain)
            if enable_v60_social_forage is not None:
                sim.enable_v60_social_forage = bool(enable_v60_social_forage)
            if enable_targeted_food_relief is not None:
                sim.enable_targeted_food_relief = bool(enable_targeted_food_relief)
            if enable_rent_tax_evasion is not None:
                sim.enable_rent_tax_evasion = bool(enable_rent_tax_evasion)
            if enable_realistic_visibility is not None:
                sim.enable_realistic_visibility = bool(enable_realistic_visibility)
            if enable_bank_audits is not None:
                sim.enable_bank_audits = bool(enable_bank_audits)
            if enable_mkt_stats_bureau is not None:
                sim.enable_mkt_stats_bureau = bool(enable_mkt_stats_bureau)
            if enable_active_survival is not None:
                sim.enable_active_survival = bool(enable_active_survival)
            if enable_food_riots is not None:
                sim.enable_food_riots = bool(enable_food_riots)
            if enable_historical_eras is not None:
                sim.enable_historical_eras = bool(enable_historical_eras)
            if historical_era_mode is not None:
                sim.historical_era_mode = str(historical_era_mode)
            if enable_speculator_banks is not None:
                sim.enable_speculator_banks = bool(enable_speculator_banks)
            if usury_cap_pct is not None:
                sim.usury_cap_pct = max(1.0, float(usury_cap_pct))
            if enable_criminal_record is not None:
                sim.enable_criminal_record = bool(enable_criminal_record)
            if any(
                v is not None
                for v in (
                    monetary_regime, monetary_target_pct, sterilize_ior,
                    gold_cover_pct, gold_mining_mode, gold_hoarding_runs, gold_shock_mode,
                )
            ):
                sim.set_monetary_regime(
                    monetary_regime=monetary_regime,
                    monetary_target_pct=monetary_target_pct,
                    sterilize_ior=sterilize_ior,
                    gold_cover_pct=gold_cover_pct,
                    gold_mining_mode=gold_mining_mode,
                    gold_hoarding_runs=gold_hoarding_runs,
                    gold_shock_mode=gold_shock_mode,
                )
        elif any(
            v is not None
            for v in (
                fed, tax_top, reserve_req, gov_spend, market_clearing_treasury, coupled_spending,
                spending_coupling, fed_backstop, enable_vice_markets, vice_legal, pay_ior,
                monetary_regime, monetary_target_pct, sterilize_ior,
                gold_cover_pct, gold_mining_mode, gold_hoarding_runs, gold_shock_mode,
                staple_pantry_mult, food_price_extrapolation, tax_progressivity,
                rd_divide_by_capital, rd_speed_mult, rd_power_mult, use_bea_depreciation, enable_grain_futures, enable_deep_futures, enable_going_concern_ma,
                enable_dynamic_banking, enable_smooth_fiscal_school, enable_gig_clearing, enable_organic_dynamics,
                enable_v60_livestock, enable_v60_heirloom, enable_v60_cold_chain, enable_v60_social_forage, enable_targeted_food_relief, enable_rent_tax_evasion,
                enable_realistic_visibility, enable_bank_audits, enable_mkt_stats_bureau,
                enable_active_survival, enable_food_riots,
                enable_historical_eras, historical_era_mode, enable_speculator_banks, usury_cap_pct, enable_criminal_record,
            )
        ):
            sim.set_manual_policy(
                fed_rate_pct=fed,
                top_tax_pct=tax_top,
                reserve_req_pct=reserve_req,
                gov_spend_mult=gov_spend,
                market_clearing_treasury=market_clearing_treasury,
                coupled_spending=coupled_spending,
                spending_coupling=spending_coupling,
                fed_backstop=fed_backstop,
                enable_vice_markets=enable_vice_markets,
                vice_legal=vice_legal,
                pay_ior=pay_ior,
                monetary_regime=monetary_regime,
                monetary_target_pct=monetary_target_pct,
                sterilize_ior=sterilize_ior,
                gold_cover_pct=gold_cover_pct,
                gold_mining_mode=gold_mining_mode,
                gold_hoarding_runs=gold_hoarding_runs,
                gold_shock_mode=gold_shock_mode,
                staple_pantry_mult=staple_pantry_mult,
                food_price_extrapolation=food_price_extrapolation,
                tax_progressivity=tax_progressivity,
                rd_divide_by_capital=rd_divide_by_capital,
                rd_speed_mult=rd_speed_mult,
                rd_power_mult=rd_power_mult,
                use_bea_depreciation=use_bea_depreciation,
                enable_grain_futures=enable_grain_futures,
                enable_deep_futures=enable_deep_futures,
                enable_going_concern_ma=enable_going_concern_ma,
                enable_dynamic_banking=enable_dynamic_banking,
                enable_smooth_fiscal_school=enable_smooth_fiscal_school,
                enable_gig_clearing=enable_gig_clearing,
                enable_organic_dynamics=enable_organic_dynamics,
                enable_v60_livestock=enable_v60_livestock,
                enable_v60_heirloom=enable_v60_heirloom,
                enable_v60_cold_chain=enable_v60_cold_chain,
                enable_v60_social_forage=enable_v60_social_forage,
                enable_targeted_food_relief=enable_targeted_food_relief,
                enable_rent_tax_evasion=enable_rent_tax_evasion,
                enable_realistic_visibility=enable_realistic_visibility,
                enable_bank_audits=enable_bank_audits,
                enable_mkt_stats_bureau=enable_mkt_stats_bureau,
                enable_active_survival=enable_active_survival,
                enable_food_riots=enable_food_riots,
                enable_historical_eras=enable_historical_eras,
                historical_era_mode=historical_era_mode,
                enable_speculator_banks=enable_speculator_banks,
                usury_cap_pct=usury_cap_pct,
                enable_criminal_record=enable_criminal_record,
            )
    else:
        init_rrr = 10.0 if reserve_req is None else reserve_req
        init_gov = 1.0 if gov_spend is None else gov_spend
        sim = ControllableMacroEconomyV53(
            world_seed=seed,
            nat_seed=seed + 90_000,
            init_reserve_req_pct=init_rrr,
            init_gov_spend_mult=init_gov,
            market_clearing_treasury=bool(market_clearing_treasury) if market_clearing_treasury is not None else False,
            coupled_spending=bool(coupled_spending) if coupled_spending is not None else True,
            spending_coupling=spending_coupling,
            fed_backstop=bool(fed_backstop) if fed_backstop is not None else False,
            enable_vice_markets=bool(enable_vice_markets) if enable_vice_markets is not None else True,
            vice_legal=bool(vice_legal) if vice_legal is not None else False,
            pay_ior=bool(pay_ior) if pay_ior is not None else False,
            monetary_regime=monetary_regime if monetary_regime is not None else "fixed_rate",
            monetary_target_pct=float(monetary_target_pct) if monetary_target_pct is not None else 4.0,
            sterilize_ior=bool(sterilize_ior) if sterilize_ior is not None else False,
            gold_cover_pct=float(gold_cover_pct) if gold_cover_pct is not None else 40.0,
            gold_mining_mode=gold_mining_mode if gold_mining_mode is not None else "elastic",
            gold_hoarding_runs=bool(gold_hoarding_runs) if gold_hoarding_runs is not None else True,
            gold_shock_mode=gold_shock_mode if gold_shock_mode is not None else "none",
            realistic_init_demographics=bool(realistic_init_demographics) if realistic_init_demographics is not None else False,
            staple_pantry_mult=max(0.0, float(staple_pantry_mult)) if staple_pantry_mult is not None else 2.0,
            food_price_extrapolation=bool(food_price_extrapolation) if food_price_extrapolation is not None else False,
            tax_progressivity=max(-0.5, min(2.5, float(tax_progressivity))) if tax_progressivity is not None else 1.0,
            rd_divide_by_capital=bool(rd_divide_by_capital) if rd_divide_by_capital is not None else False,
            rd_speed_mult=max(0.0, min(12.0, float(rd_speed_mult))) if rd_speed_mult is not None else None,
            rd_power_mult=max(0.0, min(3.0, float(rd_power_mult))) if (rd_speed_mult is None and rd_power_mult is not None) else None,
            use_bea_depreciation=bool(use_bea_depreciation) if use_bea_depreciation is not None else True,
            enable_grain_futures=bool(enable_grain_futures) if enable_grain_futures is not None else True,
            enable_deep_futures=bool(enable_deep_futures) if enable_deep_futures is not None else True,
            enable_going_concern_ma=bool(enable_going_concern_ma) if enable_going_concern_ma is not None else True,
            enable_dynamic_banking=bool(enable_dynamic_banking) if enable_dynamic_banking is not None else True,
            init_banks=int(init_banks) if init_banks is not None else None,
            enable_smooth_fiscal_school=bool(enable_smooth_fiscal_school) if enable_smooth_fiscal_school is not None else True,
            enable_gig_clearing=bool(enable_gig_clearing) if enable_gig_clearing is not None else True,
            enable_organic_dynamics=bool(enable_organic_dynamics) if enable_organic_dynamics is not None else True,
            init_adults=int(init_adults) if init_adults is not None else 1000,
            init_merchant_grain_qtrs=max(0.0, float(init_merchant_grain_qtrs)) if init_merchant_grain_qtrs is not None else 0.85,
            enable_v60_livestock=bool(enable_v60_livestock) if enable_v60_livestock is not None else True,
            enable_v60_heirloom=bool(enable_v60_heirloom) if enable_v60_heirloom is not None else True,
            enable_v60_cold_chain=bool(enable_v60_cold_chain) if enable_v60_cold_chain is not None else True,
            enable_v60_social_forage=bool(enable_v60_social_forage) if enable_v60_social_forage is not None else True,
            enable_targeted_food_relief=bool(enable_targeted_food_relief) if enable_targeted_food_relief is not None else False,
            enable_rent_tax_evasion=bool(enable_rent_tax_evasion) if enable_rent_tax_evasion is not None else False,
            enable_realistic_visibility=bool(enable_realistic_visibility) if enable_realistic_visibility is not None else True,
            enable_bank_audits=bool(enable_bank_audits) if enable_bank_audits is not None else False,
            enable_mkt_stats_bureau=bool(enable_mkt_stats_bureau) if enable_mkt_stats_bureau is not None else False,
            enable_active_survival=bool(enable_active_survival) if enable_active_survival is not None else True,
            enable_food_riots=bool(enable_food_riots) if enable_food_riots is not None else True,
            enable_historical_eras=bool(enable_historical_eras) if enable_historical_eras is not None else True,
            historical_era_mode=str(historical_era_mode) if historical_era_mode is not None else "endogenous",
            enable_speculator_banks=bool(enable_speculator_banks) if enable_speculator_banks is not None else True,
            usury_cap_pct=float(usury_cap_pct) if usury_cap_pct is not None else 36.0,
            enable_criminal_record=bool(enable_criminal_record) if enable_criminal_record is not None else True,
        )
        if auto_policy:
            sim.clear_manual_policy()
        elif any(v is not None for v in (fed, tax_top, reserve_req, gov_spend)):
            sim.set_manual_policy(
                fed_rate_pct=fed,
                top_tax_pct=tax_top,
                reserve_req_pct=reserve_req,
                gov_spend_mult=gov_spend,
            )
        known_alive = {k for k, c in sim.citizens.items() if c.alive}
        all_death_ages = []
        rolling_deaths_window = []
        quarters_data = []

    sched = parse_policy_schedule(schedule_spec)

    for q in range(start_q + 1, total_quarters + 1):
        if q in sched:
            sim.set_manual_policy(**sched[q])
        if (q + 1) in sched:
            nxt = sched[q + 1]
            sim.set_forward_guidance(
                fed_rate_pct=nxt.get("fed_rate_pct"),
                top_tax_pct=nxt.get("top_tax_pct"),
            )

        prev_kids = sum(len(sim.citizens[k].dependents_qtrs) for k in known_alive)
        state, diag = sim.step_town()

        cur_alive_ids = {k for k, c in sim.citizens.items() if c.alive}
        just_died = known_alive - cur_alive_ids
        just_graduated = cur_alive_ids - known_alive
        q_death_ages = [round(sim.citizens[hid].age_qtrs / 4.0, 2) for hid in just_died]
        all_death_ages.extend(q_death_ages)
        rolling_deaths_window.append(q_death_ages)
        if len(rolling_deaths_window) > 20:
            rolling_deaths_window.pop(0)
        known_alive = cur_alive_ids

        alive_c = [sim.citizens[hid] for hid in cur_alive_ids]
        n_adults = len(alive_c)
        n_kids = sum(len(c.dependents_qtrs) for c in alive_c)
        births_est = max(0, n_kids - (prev_kids - len(just_graduated)))
        n_retirees = sum(1 for c in alive_c if c.retired)
        n_working_age = n_adults - n_retirees
        n_landlords = sum(1 for c in alive_c if c.is_landlord)

        age_bins = {
            "0_17": n_kids,
            "18_29": sum(1 for c in alive_c if 72 <= c.age_qtrs < 120),
            "30_44": sum(1 for c in alive_c if 120 <= c.age_qtrs < 180),
            "45_64": sum(1 for c in alive_c if 180 <= c.age_qtrs < 260),
            "65_79": sum(1 for c in alive_c if 260 <= c.age_qtrs < 320),
            "80_plus": sum(1 for c in alive_c if c.age_qtrs >= 320),
        }
        adult_ages_yrs = sorted(c.age_qtrs / 4.0 for c in alive_c)
        recent_deaths = [a for sub in rolling_deaths_window for a in sub]
        recent_deaths_sorted = sorted(recent_deaths)
        period_le = compute_period_life_expectancy_yrs(
            alive_c,
            med_frontier_tfp=float(state.get("med_frontier_tfp", 1.0)),
            med_coverage=float(getattr(sim, "last_med_coverage", 1.0)),
            mean_vice_ill_q=float(diag.get("mean_vice_ill_q", 0.0)),
        )

        # Food, Marginal Land & Nutrition telemetry
        nutr_vals = [c.nutrition for c in alive_c]
        nutr_bands = {
            "severe_lt_70": sum(1 for x in nutr_vals if x < 0.70),
            "econ_70_85": sum(1 for x in nutr_vals if 0.70 <= x < 0.85),
            "healthy_85_98": sum(1 for x in nutr_vals if 0.85 <= x < 0.98),
            "gourmet_ge_98": sum(1 for x in nutr_vals if x >= 0.98),
        }
        food_firms = [f for f in sim.firms.values() if f.sector == "FOOD"]
        p_food_avg = round(
            (sum(f.price_cents for f in food_firms) / max(1, len(food_firms))) / 100.0, 2
        )
        food_inv = round(sum(f.inventory for f in food_firms), 1)
        farm_perish_inv = round(sum(getattr(f, "food_perish_inv", 0.0) for f in food_firms), 1)
        farm_staple_inv = round(sum(getattr(f, "food_staple_inv", 0.0) for f in food_firms), 1)
        food_workers = sum(len(f.workers) for f in food_firms)
        fin_firms_t = [f for f in sim.firms.values() if f.sector == "FINANCE_BIZ"]
        merchant_grain_stock = round(sum(getattr(f, "grain_stock", 0.0) for f in fin_firms_t), 1)
        hh_pantry_perish = round(sum(getattr(c, "pantry_perish", 0.0) for c in alive_c), 1)
        hh_pantry_staple = round(sum(getattr(c, "pantry_staple", 0.0) for c in alive_c), 1)
        hh_pantry_total = round(hh_pantry_perish + hh_pantry_staple, 1)

        # Housing & Luxury Estate Tiers
        owners = [c for c in alive_c if c.housing_stock >= 0.20]
        owner_stocks = sorted(c.housing_stock for c in owners)
        house_tiers = {
            "non_owners": n_adults - len(owners),
            "starter_lt_1_25": sum(1 for h in owner_stocks if h < 1.25),
            "comfort_1_25_1_5": sum(1 for h in owner_stocks if 1.25 <= h < 1.50),
            "spacious_1_5_2_0": sum(1 for h in owner_stocks if 1.50 <= h < 2.00),
            "luxury_2_0_3_0": sum(1 for h in owner_stocks if 2.00 <= h < 3.00),
            "mega_ge_3_0": sum(1 for h in owner_stocks if h >= 3.00),
        }
        tot_owner_u = round(sum(owner_stocks), 1)
        tot_extra_u = round(sum(sum(c.extra_whole_homes) for c in alive_c), 1)
        tot_rental_u = round(sum(c.rental_housing_stock for c in alive_c), 1)

        # Wealth Distributions (including deposits, T-bills, corporate bonds, real estate & land)
        deposits_usd = sorted(
            (
                sim.ledger.get(c.hid, "deposit")
                + sim.ledger.get(c.hid, "tbills")
                + sim.ledger.get(c.hid, "corp_bonds")
            ) / 100.0
            for c in alive_c
        )
        net_worths_usd = sorted(
            (
                sim.ledger.get(c.hid, "deposit")
                + sim.ledger.get(c.hid, "tbills")
                + sim.ledger.get(c.hid, "corp_bonds")
                + sim.ledger.get(c.hid, "loan_liab")
                + sim.ledger.get(c.hid, "mortgage_liab")
                + int((c.housing_stock + sum(c.extra_whole_homes) + c.rental_housing_stock) * sim.house_price_cents)
                + int(c.land_parcels * sim.land_price_cents)
            ) / 100.0
            for c in alive_c
        )
        pos_nw = [max(0.0, w) for w in net_worths_usd]
        tot_pos_nw = sum(pos_nw)
        top1_wealth_share_pct = round(100.0 * pos_nw[-1] / max(1.0, tot_pos_nw), 2) if pos_nw else 0.0
        n_top1pct = max(1, int(math.ceil(0.01 * len(pos_nw)))) if pos_nw else 1
        top1pct_wealth_share_pct = round(100.0 * sum(pos_nw[-n_top1pct:]) / max(1.0, tot_pos_nw), 2) if pos_nw else 0.0
        wealth_gini = compute_gini(net_worths_usd)
        equity_holders_count = sum(1 for c in alive_c if getattr(c, "equity_shares", 0.0) > 1e-6)
        corp_bond_holders_count = sum(1 for c in alive_c if sim.ledger.get(c.hid, "corp_bonds") > 0)

        # 9-Sector Cross-Section
        sector_rows: Dict[str, Dict[str, Any]] = {}
        for s in SECTORS:
            sf = [f for f in sim.firms.values() if f.sector == s]
            n_sf = len(sf)
            sector_rows[s] = {
                "firms": n_sf,
                "workers": sum(len(f.workers) for f in sf),
                "vacancies": sum(f.open_vacancies + f.open_vacancies_unskilled for f in sf),
                "avg_price": round((sum(f.price_cents for f in sf) / max(1, n_sf)) / 100.0, 2) if n_sf else 0.0,
                "inventory": round(sum(f.inventory for f in sf), 1),
                "mean_tfp": round(sum(f.tfp() for f in sf) / max(1, n_sf), 4) if n_sf else 1.0,
                "mean_roi_pct": round(100.0 * sum(f.expected_roi for f in sf) / max(1, n_sf), 1) if n_sf else 0.0,
            }

        # 5-Guild Labor Cross-Section (multi-sector wages across ALL hiring sectors in GUILD_SECTORS)
        guild_rows: Dict[str, Dict[str, Any]] = {}
        for g in GUILDS:
            gc = [c for c in alive_c if not c.retired and c.guild == g]
            emp_gc = sum(1 for c in gc if c.employed_at is not None)
            app_gc = sum(1 for c in alive_c if c.apprentice_in == g)
            unemp_gc = sum(1 for c in gc if c.employed_at is None and c.apprentice_in is None and c.health >= 0.45)
            w_usd = round(sim._guild_weighted_wage(g) / 100.0, 2)
            guild_rows[g] = {
                "members": len(gc),
                "employed": emp_gc,
                "unemployed": unemp_gc,
                "apprentices": app_gc,
                "wage_usd": w_usd,
            }

        # SFC Bank & FDIC Resolution Snapshot ($k USD)
        bal = sim.ledger.balances
        sfc_net_cents = sum(bal.values())
        banks_snap = {}
        for b in sim.banks:
            banks_snap[b] = {
                "deposits_k": round(-sim.ledger.get(b, "deposit_liab") / 100_000.0, 1),
                "loans_k": round(sim.ledger.get(b, "loans") / 100_000.0, 1),
                "mortgages_k": round(sim.ledger.get(b, "mortgages") / 100_000.0, 1),
                "reserves_k": round(sim.ledger.get(b, "reserves") / 100_000.0, 1),
                "tbills_k": round(sim.ledger.get(b, "tbills") / 100_000.0, 1),
                "equity_k": round(-sim.ledger.get(b, "bank_equity") / 100_000.0, 1),
                "car_pct": round(100.0 * sim._bank_car(b), 2),
                "loan_rate_pct": round(100.0 * sim._loan_rate(b), 2),
                "bond_yield_pct": round(100.0 * sim.bank_bond_yield.get(b, 0.04), 2),
                "receivership_qtrs": sim.bank_receivership_qtrs.get(b, 0),
                "failures_total": sim.bank_failures_total.get(b, 0),
            }

        quarters_data.append({
            "q": q,
            "year": round(q / 4.0, 2),
            "state": state,
            "diag": diag,
            "pop": {
                "adults": n_adults,
                "kids": n_kids,
                "total_souls": n_adults + n_kids,
                "working_age": n_working_age,
                "retirees": n_retirees,
                "landlords": n_landlords,
                "births": births_est,
                "deaths": len(q_death_ages),
                "graduated": len(just_graduated),
                "mean_adult_age": round(sum(adult_ages_yrs) / max(1, n_adults), 1),
                "max_adult_age": round(adult_ages_yrs[-1], 1) if adult_ages_yrs else 0.0,
                "mean_health": round(sum(c.health for c in alive_c) / max(1, n_adults), 3),
                "sick_share_pct": round(100.0 * sum(1 for c in alive_c if c.illness_severity > 0.05) / max(1, n_adults), 1),
                "period_life_exp_yrs": period_le,
                "rolling_death_age_mean": round(statistics.mean(recent_deaths_sorted), 1) if recent_deaths_sorted else None,
                "rolling_death_age_median": round(statistics.median(recent_deaths_sorted), 1) if recent_deaths_sorted else None,
                "rolling_death_age_p90": round(pctile(recent_deaths_sorted, 0.90), 1) if recent_deaths_sorted else None,
                "age_bins": age_bins,
            },
            "food": {
                "farms": len(food_firms),
                "farmworkers": food_workers,
                "avg_price_usd": p_food_avg,
                "end_inventory_u": food_inv,
                "farm_perish_inv": diag.get("farm_perish_inv", farm_perish_inv),
                "farm_staple_inv": diag.get("farm_staple_inv", farm_staple_inv),
                "merchant_grain_stock": diag.get("merchant_grain_stock", merchant_grain_stock),
                "merchant_grain_bought": diag.get("merchant_grain_bought", 0.0),
                "merchant_grain_sold": diag.get("merchant_grain_sold", 0.0),
                "household_pantry_total": diag.get("household_pantry_total", hh_pantry_total),
                "household_pantry_perish": diag.get("household_pantry_perish", hh_pantry_perish),
                "household_pantry_staple": diag.get("household_pantry_staple", hh_pantry_staple),
                "pantry_drawn_u": diag.get("pantry_drawn_u", 0.0),
                "pantry_restocked_u": diag.get("pantry_restocked_u", 0.0),
                "staple_pantry_mult": diag.get("staple_pantry_mult", round(float(getattr(sim, "staple_pantry_mult", 2.0)), 3)),
                "food_price_extrapolation": bool(diag.get("food_price_extrapolation", getattr(sim, "food_price_extrapolation", False))),
                "mean_pantry_staple_u": diag.get("mean_pantry_staple_u", round(hh_pantry_staple / max(1, n_adults), 4)),
                "mean_pantry_perish_u": diag.get("mean_pantry_perish_u", round(hh_pantry_perish / max(1, n_adults), 4)),
                "exp_food_p_growth_q_pct": diag.get("exp_food_p_growth_q_pct", 0.0),
                "enable_grain_futures": bool(diag.get("enable_grain_futures", getattr(sim, "enable_grain_futures", True))),
                "enable_deep_futures": bool(diag.get("enable_deep_futures", getattr(sim, "enable_deep_futures", True))),
                "futures_contracts_cnt": int(diag.get("futures_contracts_cnt", 0)),
                "futures_qty_u": diag.get("futures_qty_u", 0.0),
                "futures_fwd_price_usd": diag.get("futures_fwd_price_usd", 0.0),
                "futures_adv_k": diag.get("futures_adv_k", 0.0),
                "futures_deliv_u": diag.get("futures_deliv_u", 0.0),
                "merchant_grain_qtrs_cover": diag.get("merchant_grain_qtrs_cover", 0.0),
                "futures_open_backlog_u": diag.get("futures_open_backlog_u", 0.0),
                "merchant_grain_sell_markup": diag.get("merchant_grain_sell_markup", 0.0),
                "merchant_grain_profit_k": diag.get("merchant_grain_profit_k", 0.0),
                "supply_famine_flag": bool(diag.get("supply_famine_flag", False)),
                "entitlement_famine_flag": bool(diag.get("entitlement_famine_flag", False)),
                "spoil_food_perish_pct": diag.get("spoil_food_perish_pct", 25.0),
                "livestock_total_head": diag.get("livestock_total_head", 0.0),
                "livestock_milk_u": diag.get("livestock_milk_u", 0.0),
                "livestock_slaughter_meat_u": diag.get("livestock_slaughter_meat_u", 0.0),
                "feed_grain_diverted_u": diag.get("feed_grain_diverted_u", 0.0),
                "wool_rev_k": diag.get("wool_rev_k", 0.0),
                "heirloom_food_u": diag.get("heirloom_food_u", 0.0),
                "heirloom_price_usd": diag.get("heirloom_price_usd", 0.0),
                "heirloom_converted_farms": int(diag.get("heirloom_converted_farms", 0)),
                "heirloom_remediating_farms": int(diag.get("heirloom_remediating_farms", 0)),
                "foraging_food_u": diag.get("foraging_food_u", 0.0),
                "foraging_adults_cnt": int(diag.get("foraging_adults_cnt", 0)),
                "ffw_food_u": diag.get("ffw_food_u", 0.0),
                "ffw_workers_cnt": int(diag.get("ffw_workers_cnt", 0)),
                "kin_food_transfers_cnt": int(diag.get("kin_food_transfers_cnt", 0)),
                "private_charity_k": diag.get("private_charity_k", 0.0),
                "targeted_food_relief_k": diag.get("targeted_food_relief_k", 0.0),
                "max_land_clear_q": diag.get("max_land_clear_q", round(math.sqrt(max(1.0, sim.cultivated_land)), 2)),
                "mean_nutrition": round(sum(nutr_vals) / max(1, len(nutr_vals)), 3),
                "cultivated_land": diag.get("cultivated_land_parcels", round(sim.cultivated_land, 2)),
                "marginal_soil_q": diag.get("marginal_soil_quality", round(sim.marginal_soil_quality(), 4)),
                "farm_owned_land": diag.get("farm_owned_land_parcels", 0.0),
                "bands": nutr_bands,
            },
            "housing_detail": {
                "owners_count": len(owners),
                "tot_owner_u": tot_owner_u,
                "tot_extra_u": tot_extra_u,
                "tot_rental_u": tot_rental_u,
                "median_owner_u": round(pctile(owner_stocks, 0.50), 2),
                "p90_owner_u": round(pctile(owner_stocks, 0.90), 2),
                "max_owner_u": round(owner_stocks[-1], 2) if owner_stocks else 0.0,
                "luxury_15_plus": house_tiers["spacious_1_5_2_0"] + house_tiers["luxury_2_0_3_0"] + house_tiers["mega_ge_3_0"],
                "luxury_20_plus": house_tiers["luxury_2_0_3_0"] + house_tiers["mega_ge_3_0"],
                "tiers": house_tiers,
            },
            "wealth": {
                "liquid_p10": round(pctile(deposits_usd, 0.10), 1),
                "liquid_p50": round(pctile(deposits_usd, 0.50), 1),
                "liquid_p90": round(pctile(deposits_usd, 0.90), 1),
                "networth_p50": round(pctile(net_worths_usd, 0.50), 1),
                "networth_p90": round(pctile(net_worths_usd, 0.90), 1),
                "networth_gini": wealth_gini,
                "wealth_gini": wealth_gini,
                "top1_wealth_share_pct": top1_wealth_share_pct,
                "top1pct_wealth_share_pct": top1pct_wealth_share_pct,
                "equity_holders_count": equity_holders_count,
                "corp_bond_holders_count": corp_bond_holders_count,
            },
            "bonds": {
                "corp_bonds_k": diag.get("corp_bonds_k", 0.0),
                "corp_bond_yield_pct": diag.get("corp_bond_yield_pct", 0.0),
                "corp_bond_issued_k": diag.get("corp_bond_issued_k", 0.0),
                "corp_bond_defaults_k": diag.get("corp_bond_defaults_k", 0.0),
                "corp_bond_coupons_k": diag.get("corp_bond_coupons_k", 0.0),
                "corp_bond_amort_k": diag.get("corp_bond_amort_k", 0.0),
                "corp_bonds_mod_wealth_share_pct": diag.get("corp_bonds_mod_wealth_share_pct", 0.0),
            },
            "debt": {
                "pub_debt_gdp_pct": diag.get("pub_debt_gdp_pct", 0.0),
                "priv_debt_gdp_pct": diag.get("priv_debt_gdp_pct", 0.0),
                "firm_bank_loans_gdp_pct": diag.get("firm_bank_loans_gdp_pct", 0.0),
                "mortgages_gdp_pct": diag.get("mortgages_gdp_pct", 0.0),
                "corp_bonds_gdp_pct": diag.get("corp_bonds_gdp_pct", 0.0),
                "tbills_total_k": diag.get("tbills_total_k", 0.0),
                "firm_bank_loans_k": diag.get("firm_bank_loans_k", 0.0),
                "mortgages_k": diag.get("mortgages_k", 0.0),
                "corp_bonds_k": diag.get("corp_bonds_k", 0.0),
                "private_debt_total_k": diag.get("private_debt_total_k", 0.0),
                "tax_rev_gdp_pct": diag.get("tax_rev_gdp_pct", 0.0),
                "ubi_per_adult_usd": diag.get("ubi_per_adult_usd", 0.0),
                "sovereign_defaults_k": diag.get("sovereign_defaults_k", 0.0),
                "hh_service_rev_k": diag.get("hh_service_rev_k", 0.0),
                "spending_coupling": diag.get(
                    "spending_coupling",
                    round(float(getattr(sim, "spending_coupling", 1.0 if sim.coupled_spending else 0.0)), 3),
                ),
                "effective_fisc_scale": diag.get("effective_fisc_scale", 1.0),
                "tax_progressivity": diag.get("tax_progressivity", round(float(getattr(sim, "tax_progressivity", 1.0)), 3)),
                "marg_bot_bracket_pct": diag.get("marg_bot_bracket_pct", 0.0),
                "marg_top_bracket_pct": diag.get("marg_top_bracket_pct", 0.0),
                "eff_tax_q1_pct": diag.get("eff_tax_q1_pct", 0.0),
                "eff_tax_q5_pct": diag.get("eff_tax_q5_pct", 0.0),
                "tax_q5_minus_q1_pp": diag.get("tax_q5_minus_q1_pp", 0.0),
                "specialist_work_hours_avg": diag.get("specialist_work_hours_avg", 1.0),
                "enable_rent_tax_evasion": bool(diag.get("enable_rent_tax_evasion", getattr(sim, "enable_rent_tax_evasion", False))),
                "rent_total_k": diag.get("rent_total_k", 0.0),
                "rent_evaded_k": diag.get("rent_evaded_k", 0.0),
                "rent_evaded_share_pct": diag.get("rent_evaded_share_pct", 0.0),
                "rent_tax_lost_k": diag.get("rent_tax_lost_k", 0.0),
                "rent_evasion_fines_k": diag.get("rent_evasion_fines_k", 0.0),
                "rent_evasion_catches": int(diag.get("rent_evasion_catches", 0)),
                "landlord_marg_tax_avg_pct": diag.get("landlord_marg_tax_avg_pct", 0.0),
            },
            "vice": {
                "enable_vice_markets": diag.get("enable_vice_markets", True),
                "vice_legal": diag.get("vice_legal", False),
                "goods_rev_k": diag.get("vice_goods_rev_k", 0.0),
                "serv_rev_k": diag.get("vice_serv_rev_k", 0.0),
                "goods_price_usd": diag.get("vice_goods_price_usd", 0.0),
                "serv_price_usd": diag.get("vice_serv_price_usd", 0.0),
                "goods_u": diag.get("vice_goods_u", 0.0),
                "serv_u": diag.get("vice_serv_u", 0.0),
                "goods_providers": diag.get("vice_goods_providers", 0),
                "serv_providers": diag.get("vice_serv_providers", 0),
                "consumers_cnt": diag.get("vice_consumers_cnt", 0),
                "mean_vice_habit": diag.get("mean_vice_habit", 0.0),
                "addicted_adults_pct": diag.get("addicted_adults_pct", 0.0),
                "med_remissions_cnt": diag.get("vice_med_remissions_cnt", 0),
                "seizures_cnt": diag.get("vice_seizures_cnt", 0),
                "excise_tax_k": diag.get("vice_excise_tax_k", 0.0),
                "fines_k": diag.get("vice_fines_k", 0.0),
            },
            "monetary": {
                "regime": diag.get("monetary_regime", getattr(sim, "monetary_regime", "fixed_rate")),
                "target_pct": diag.get("monetary_target_pct", getattr(sim, "monetary_target_pct", 4.0)),
                "policy_rate_pct": diag.get("policy_rate_pct", state.get("fed_rate_pct", 0.0)),
                "pay_ior": bool(diag.get("pay_ior", getattr(sim, "pay_ior", False))),
                "sterilize_ior": bool(diag.get("sterilize_ior", getattr(sim, "sterilize_ior", False))),
                "ior_paid_k": diag.get("ior_paid_k", 0.0),
                "ior_sterilized_k": round(diag.get("ior_sterilized_cents", 0) / 100_000.0, 2),
                "ngdp_ann_k": diag.get("ngdp_ann_k", diag.get("va_gdp_ann_k", 0.0)),
                "ngdp_target_ann_k": diag.get("ngdp_target_ann_k", 0.0),
                "ngdp_gap_pct": diag.get("ngdp_gap_pct", 0.0),
                "ngdp_yoy_pct": diag.get("ngdp_yoy_pct", 0.0),
                "base_money_k": diag.get("base_money_k", 0.0),
                "base_money_target_k": diag.get("base_money_target_k", 0.0),
                "base_money_gap_pct": diag.get("base_money_gap_pct", 0.0),
                "fed_omo_k": round(diag.get("fed_omo_cents", 0) / 100_000.0, 2),
                "cpi": round(float(sim.price_index), 2),
                "gold_cover_pct": diag.get("gold_cover_pct", getattr(sim, "gold_cover_pct", 40.0)),
                "gold_cover_actual_pct": diag.get("gold_cover_actual_pct", 0.0),
                "fed_gold_oz": diag.get("fed_gold_oz", 0.0),
                "hh_gold_coin_oz": diag.get("hh_gold_coin_oz", 0.0),
                "gold_mined_oz_q": diag.get("gold_mined_oz_q", 0.0),
                "gold_mining_gdp_pct": diag.get("gold_mining_gdp_pct", 0.0),
                "gold_hoard_net_cents": diag.get("gold_hoard_net_cents", 0),
                "gold_run_unmet_cents": diag.get("gold_run_unmet_cents", 0),
                "gold_convertibility_suspended_qtrs": diag.get("gold_convertibility_suspended_qtrs", 0),
                "gold_wall_hits": diag.get("gold_wall_hits", 0),
                "gold_mining_mode": diag.get("gold_mining_mode", getattr(sim, "gold_mining_mode", "elastic")),
                "gold_hoarding_runs": bool(diag.get("gold_hoarding_runs", getattr(sim, "gold_hoarding_runs", True))),
                "gold_shock_mode": diag.get("gold_shock_mode", getattr(sim, "gold_shock_mode", "none")),
            },
            "purchasing_power": {
                "staple_food_price_usd": diag.get("staple_food_price_usd", p_food_avg),
                "house_price_usd": diag.get("house_price_usd", state.get("house_price_usd", 0.0)),
                "rent_price_ann_usd": diag.get("rent_price_ann_usd", round(4.0 * diag.get("market_rent_usd", 50.0), 2)),
                "nom_gdp_ann_k": diag.get("nom_gdp_ann_k", diag.get("va_gdp_ann_k", 0.0)),
                "nom_gdp_per_adult_usd": diag.get("nom_gdp_per_adult_usd", 0.0),
                "nom_inc_per_adult_usd": diag.get("nom_inc_per_adult_usd", 0.0),
                "cpi_real_gdp_per_adult_usd": diag.get("cpi_real_gdp_per_adult_usd", 0.0),
                "cpi_real_inc_per_adult_usd": diag.get("cpi_real_inc_per_adult_usd", 0.0),
                "gdp_in_staple_food_pa": diag.get("gdp_in_staple_food_pa", 0.0),
                "inc_in_staple_food_pa": diag.get("inc_in_staple_food_pa", 0.0),
                "gdp_in_homes_pa": diag.get("gdp_in_homes_pa", 0.0),
                "inc_in_homes_pa": diag.get("inc_in_homes_pa", 0.0),
                "gdp_in_rent_yrs_pa": diag.get("gdp_in_rent_yrs_pa", 0.0),
                "inc_in_rent_yrs_pa": diag.get("inc_in_rent_yrs_pa", 0.0),
                "essentials_price_idx": diag.get("essentials_price_idx", 100.0),
                "essentials_rent_idx": diag.get("essentials_rent_idx", 100.0),
                "real_gdp_essentials_pa": diag.get("real_gdp_essentials_pa", 0.0),
                "real_inc_essentials_pa": diag.get("real_inc_essentials_pa", 0.0),
                "real_gdp_essentials_rent_pa": diag.get("real_gdp_essentials_rent_pa", 0.0),
                "real_inc_essentials_rent_pa": diag.get("real_inc_essentials_rent_pa", 0.0),
            },
            "realism": {
                "rd_divide_by_capital": bool(diag.get("rd_divide_by_capital", getattr(sim, "rd_divide_by_capital", False))),
                "rd_speed_mult": round(float(diag.get("rd_speed_mult", getattr(sim, "rd_speed_mult", 1.0))), 4),
                "rd_power_mult": round(float(diag.get("rd_power_mult", getattr(sim, "rd_power_mult", 0.25))), 4),
                "use_bea_depreciation": bool(diag.get("use_bea_depreciation", getattr(sim, "use_bea_depreciation", True))),
                "enable_grain_futures": bool(diag.get("enable_grain_futures", getattr(sim, "enable_grain_futures", True))),
                "enable_deep_futures": bool(diag.get("enable_deep_futures", getattr(sim, "enable_deep_futures", True))),
                "enable_going_concern_ma": bool(diag.get("enable_going_concern_ma", getattr(sim, "enable_going_concern_ma", True))),
                "going_concern_firm_acqs": int(diag.get("going_concern_firm_acqs", 0)),
                "going_concern_indiv_acqs": int(diag.get("going_concern_indiv_acqs", 0)),
                "multi_buyer_liq_buyers": int(diag.get("multi_buyer_liq_buyers", 0)),
                "salvage_recovery_pct": diag.get("salvage_recovery_pct", 0.0),
                "enable_dynamic_banking": bool(diag.get("enable_dynamic_banking", getattr(sim, "enable_dynamic_banking", True))),
                "init_banks": int(diag.get("init_banks", getattr(sim, "init_banks", len(sim.banks)))),
                "enable_smooth_fiscal_school": bool(diag.get("enable_smooth_fiscal_school", getattr(sim, "enable_smooth_fiscal_school", True))),
                "enable_gig_clearing": bool(diag.get("enable_gig_clearing", getattr(sim, "enable_gig_clearing", True))),
                "enable_organic_dynamics": bool(diag.get("enable_organic_dynamics", getattr(sim, "enable_organic_dynamics", True))),
                "init_adults": int(diag.get("init_adults", getattr(sim, "init_adults", 1000))),
                "init_merchant_grain_qtrs": round(float(diag.get("init_merchant_grain_qtrs", getattr(sim, "init_merchant_grain_qtrs", 0.85))), 3),
                "enable_v60_livestock": bool(diag.get("enable_v60_livestock", getattr(sim, "enable_v60_livestock", True))),
                "enable_v60_heirloom": bool(diag.get("enable_v60_heirloom", getattr(sim, "enable_v60_heirloom", True))),
                "enable_v60_cold_chain": bool(diag.get("enable_v60_cold_chain", getattr(sim, "enable_v60_cold_chain", True))),
                "enable_v60_social_forage": bool(diag.get("enable_v60_social_forage", getattr(sim, "enable_v60_social_forage", True))),
                "enable_targeted_food_relief": bool(diag.get("enable_targeted_food_relief", getattr(sim, "enable_targeted_food_relief", False))),
                "enable_rent_tax_evasion": bool(diag.get("enable_rent_tax_evasion", getattr(sim, "enable_rent_tax_evasion", False))),
                "enable_realistic_visibility": bool(diag.get("enable_realistic_visibility", getattr(sim, "enable_realistic_visibility", True))),
                "enable_bank_audits": bool(diag.get("enable_bank_audits", getattr(sim, "enable_bank_audits", False))),
                "enable_mkt_stats_bureau": bool(diag.get("enable_mkt_stats_bureau", getattr(sim, "enable_mkt_stats_bureau", False))),
                "enable_active_survival": bool(diag.get("enable_active_survival", getattr(sim, "enable_active_survival", True))),
                "enable_food_riots": bool(diag.get("enable_food_riots", getattr(sim, "enable_food_riots", True))),
                "enable_historical_eras": bool(diag.get("enable_historical_eras", getattr(sim, "enable_historical_eras", True))),
                "historical_era_mode": str(diag.get("historical_era_mode", getattr(sim, "historical_era_mode", "endogenous"))),
                "current_era": int(diag.get("current_era", getattr(sim, "current_era", 0))),
                "era_tenure_qtrs": int(diag.get("era_tenure_qtrs", getattr(sim, "era_tenure_qtrs", 0))),
                "era_transition_event": diag.get("era_transition_event", None),
                "era_transitions_cum": int(diag.get("era_transitions_cum", 0)),
                "enable_speculator_banks": bool(diag.get("enable_speculator_banks", getattr(sim, "enable_speculator_banks", True))),
                "usury_cap_pct": round(float(diag.get("usury_cap_pct", getattr(sim, "usury_cap_pct", 36.0))), 2),
                "speculator_banks_cnt": int(diag.get("speculator_banks_cnt", 0)),
                "spec_bank_entries_cum": int(diag.get("spec_bank_entries_cum", 0)),
                "spec_bank_failures_cum": int(diag.get("spec_bank_failures_cum", 0)),
                "spec_unsec_issued_k": diag.get("spec_unsec_issued_k", 0.0),
                "spec_pawn_issued_k": diag.get("spec_pawn_issued_k", 0.0),
                "spec_food_bought_u": diag.get("spec_food_bought_u", 0.0),
                "spec_garnished_k": diag.get("spec_garnished_k", 0.0),
                "spec_unsec_defaults_cnt": int(diag.get("spec_unsec_defaults_cnt", 0)),
                "spec_pawn_foreclosures_cnt": int(diag.get("spec_pawn_foreclosures_cnt", 0)),
                "spec_usury_cap_binding": bool(diag.get("spec_usury_cap_binding", False)),
                "spec_voluntary_dole_u": diag.get("spec_voluntary_dole_u", 0.0),
                "enable_criminal_record": bool(diag.get("enable_criminal_record", getattr(sim, "enable_criminal_record", True))),
                "repay_intended_cnt": int(diag.get("repay_intended_cnt", 0)),
                "repay_unintended_cnt": int(diag.get("repay_unintended_cnt", 0)),
                "avg_criminal_record": diag.get("avg_criminal_record", 0.0),
                "high_crim_record_cnt": int(diag.get("high_crim_record_cnt", 0)),
                "crime_rev_to_dmg_ratio": diag.get("crime_rev_to_dmg_ratio", 0.0),
                "gig_food_bought_u": diag.get("gig_food_bought_u", 0.0),
                "wff_food_u": diag.get("wff_food_u", 0.0),
                "wff_helpers_cnt": int(diag.get("wff_helpers_cnt", 0)),
                "wff_cash_k": diag.get("wff_cash_k", 0.0),
                "crime_food_stolen_u": diag.get("crime_food_stolen_u", 0.0),
                "riot_triggered": bool(diag.get("riot_triggered", False)),
                "riot_risk_prob": diag.get("riot_risk_prob", 0.0),
                "riot_mob_cnt": int(diag.get("riot_mob_cnt", 0)),
                "riot_merch_seized_u": diag.get("riot_merch_seized_u", 0.0),
                "riot_farm_seized_u": diag.get("riot_farm_seized_u", 0.0),
                "riot_merch_loss_k": diag.get("riot_merch_loss_k", 0.0),
                "riot_damage_k": diag.get("riot_damage_k", 0.0),
                "riot_casualties": int(diag.get("riot_casualties", 0)),
                "riot_unrest_momentum": diag.get("riot_unrest_momentum", 0.0),
                "riot_chill_qtrs": int(diag.get("riot_chill_qtrs", 0)),
                "gov_auditors_cnt": int(diag.get("gov_auditors_cnt", 0)),
                "gov_audit_payroll_k": diag.get("gov_audit_payroll_k", 0.0),
                "bank_car_report_rmse_pp": diag.get("bank_car_report_rmse_pp", 0.0),
                "bank_pca_interventions_q": int(diag.get("bank_pca_interventions_q", 0)),
                "gov_stats_cnt": int(diag.get("gov_stats_cnt", 0)),
                "gov_stats_payroll_k": diag.get("gov_stats_payroll_k", 0.0),
                "wage_signal_err_pct": diag.get("wage_signal_err_pct", 0.0),
                "roi_signal_err_pp": diag.get("roi_signal_err_pp", 0.0),
                "active_banks_cnt": int(diag.get("active_banks_cnt", len(sim.banks))),
                "bank_entries_q": int(diag.get("bank_entries_q", 0)),
                "bank_exits_q": int(diag.get("bank_exits_q", 0)),
                "bank_entries_cum": int(diag.get("bank_entries_cum", 0)),
                "bank_exits_cum": int(diag.get("bank_exits_cum", 0)),
                "school_quality": diag.get("school_quality", 0.85),
                "hh_serv_clear_price_usd": diag.get("hh_serv_clear_price_usd", 0.0),
                "mean_guild_proficiency": diag.get("mean_guild_proficiency", 1.0),
                "informal_gig_share_pct": diag.get("informal_gig_share_pct", 0.0),
                "gig_crime_incidents": int(diag.get("gig_crime_incidents", 0)),
                "job_switch_know_transfers_q": int(diag.get("job_switch_know_transfers_q", 0)),
                "large_families_4plus_cnt": int(diag.get("large_families_4plus_cnt", 0)),
            },
            "sectors": sector_rows,
            "guilds": guild_rows,
            "banks": banks_snap,
            "sfc_net_cents": sfc_net_cents,
        })

        # Save exact yearly state checkpoint at the end of every simulated year
        if branch_ckpt_dir is not None and (q % 4 == 0):
            yr_num = q // 4
            ckpt_file = branch_ckpt_dir / f"year_{yr_num}.pkl"
            with ckpt_file.open("wb") as fh:
                pickle.dump(
                    {
                        "branch": branch_name,
                        "seed": seed,
                        "year": yr_num,
                        "quarter": q,
                        "sim": sim,
                        "known_alive": set(known_alive),
                        "all_death_ages": list(all_death_ages),
                        "rolling_deaths_window": [list(w) for w in rolling_deaths_window],
                        "quarters_data": list(quarters_data),
                    },
                    fh,
                    protocol=pickle.HIGHEST_PROTOCOL,
                )

    all_d_sorted = sorted(all_death_ages)
    sc_live = round(float(getattr(sim, "spending_coupling", 1.0 if sim.coupled_spending else 0.0)), 3)
    policy_desc = _format_policy_desc(
        parent_branch,
        fork_year,
        fed,
        tax_top,
        reserve_req,
        gov_spend,
        auto_policy,
        schedule_spec,
        market_clearing_treasury=market_clearing_treasury,
        coupled_spending=sim.coupled_spending,
        spending_coupling=sc_live,
        fed_backstop=fed_backstop,
        enable_vice_markets=enable_vice_markets,
        vice_legal=vice_legal,
        pay_ior=pay_ior,
        monetary_regime=sim.monetary_regime,
        monetary_target_pct=sim.monetary_target_pct,
        sterilize_ior=sim.sterilize_ior,
        gold_cover_pct=sim.gold_cover_pct,
        gold_mining_mode=sim.gold_mining_mode,
        gold_hoarding_runs=sim.gold_hoarding_runs,
        gold_shock_mode=sim.gold_shock_mode,
        realistic_init_demographics=bool(getattr(sim, "realistic_init_demographics", False)),
        staple_pantry_mult=round(float(getattr(sim, "staple_pantry_mult", 2.0)), 3),
        food_price_extrapolation=bool(getattr(sim, "food_price_extrapolation", False)),
        tax_progressivity=round(float(getattr(sim, "tax_progressivity", 1.0)), 3),
        rd_divide_by_capital=bool(getattr(sim, "rd_divide_by_capital", False)),
        rd_speed_mult=round(float(getattr(sim, "rd_speed_mult", 1.0)), 4),
        rd_power_mult=round(float(getattr(sim, "rd_power_mult", 0.25)), 4),
        use_bea_depreciation=bool(getattr(sim, "use_bea_depreciation", True)),
        enable_grain_futures=bool(getattr(sim, "enable_grain_futures", True)),
        enable_deep_futures=bool(getattr(sim, "enable_deep_futures", True)),
        enable_going_concern_ma=bool(getattr(sim, "enable_going_concern_ma", True)),
        enable_dynamic_banking=bool(getattr(sim, "enable_dynamic_banking", True)),
        init_banks=int(getattr(sim, "init_banks", len(sim.banks))),
        enable_smooth_fiscal_school=bool(getattr(sim, "enable_smooth_fiscal_school", True)),
        enable_gig_clearing=bool(getattr(sim, "enable_gig_clearing", True)),
        enable_organic_dynamics=bool(getattr(sim, "enable_organic_dynamics", True)),
        init_adults=int(getattr(sim, "init_adults", 1000)),
        init_merchant_grain_qtrs=round(float(getattr(sim, "init_merchant_grain_qtrs", 0.85)), 3),
        enable_v60_livestock=bool(getattr(sim, "enable_v60_livestock", True)),
        enable_v60_heirloom=bool(getattr(sim, "enable_v60_heirloom", True)),
        enable_v60_cold_chain=bool(getattr(sim, "enable_v60_cold_chain", True)),
        enable_v60_social_forage=bool(getattr(sim, "enable_v60_social_forage", True)),
        enable_targeted_food_relief=bool(getattr(sim, "enable_targeted_food_relief", False)),
        enable_rent_tax_evasion=bool(getattr(sim, "enable_rent_tax_evasion", False)),
        enable_realistic_visibility=bool(getattr(sim, "enable_realistic_visibility", True)),
        enable_bank_audits=bool(getattr(sim, "enable_bank_audits", False)),
        enable_mkt_stats_bureau=bool(getattr(sim, "enable_mkt_stats_bureau", False)),
        enable_active_survival=bool(getattr(sim, "enable_active_survival", True)),
        enable_food_riots=bool(getattr(sim, "enable_food_riots", True)),
        enable_historical_eras=bool(getattr(sim, "enable_historical_eras", True)),
        historical_era_mode=str(getattr(sim, "historical_era_mode", "endogenous")),
        enable_speculator_banks=bool(getattr(sim, "enable_speculator_banks", True)),
        usury_cap_pct=round(float(getattr(sim, "usury_cap_pct", 36.0)), 2),
        enable_criminal_record=bool(getattr(sim, "enable_criminal_record", True)),
    )
    branch_meta = {
        "name": branch_name,
        "parent_branch": parent_branch,
        "fork_year": fork_year,
        "fork_quarter": start_q,
        "policy_desc": policy_desc,
        "coupled_spending": bool(sim.coupled_spending),
        "spending_coupling": sc_live,
        "monetary_regime": sim.monetary_regime,
        "monetary_target_pct": round(sim.monetary_target_pct, 3),
        "pay_ior": bool(sim.pay_ior),
        "sterilize_ior": bool(sim.sterilize_ior),
        "gold_cover_pct": round(sim.gold_cover_pct, 2),
        "gold_mining_mode": sim.gold_mining_mode,
        "gold_hoarding_runs": bool(sim.gold_hoarding_runs),
        "gold_shock_mode": sim.gold_shock_mode,
        "realistic_init_demographics": bool(getattr(sim, "realistic_init_demographics", False)),
        "staple_pantry_mult": round(float(getattr(sim, "staple_pantry_mult", 2.0)), 3),
        "food_price_extrapolation": bool(getattr(sim, "food_price_extrapolation", False)),
        "tax_progressivity": round(float(getattr(sim, "tax_progressivity", 1.0)), 3),
        "rd_divide_by_capital": bool(getattr(sim, "rd_divide_by_capital", False)),
        "rd_speed_mult": round(float(getattr(sim, "rd_speed_mult", 1.0)), 4),
        "rd_power_mult": round(float(getattr(sim, "rd_power_mult", 0.25)), 4),
        "use_bea_depreciation": bool(getattr(sim, "use_bea_depreciation", True)),
        "enable_grain_futures": bool(getattr(sim, "enable_grain_futures", True)),
        "enable_deep_futures": bool(getattr(sim, "enable_deep_futures", True)),
        "enable_going_concern_ma": bool(getattr(sim, "enable_going_concern_ma", True)),
        "enable_dynamic_banking": bool(getattr(sim, "enable_dynamic_banking", True)),
        "init_banks": int(getattr(sim, "init_banks", len(sim.banks))),
        "enable_smooth_fiscal_school": bool(getattr(sim, "enable_smooth_fiscal_school", True)),
        "enable_gig_clearing": bool(getattr(sim, "enable_gig_clearing", True)),
        "enable_organic_dynamics": bool(getattr(sim, "enable_organic_dynamics", True)),
        "init_adults": int(getattr(sim, "init_adults", 1000)),
        "init_merchant_grain_qtrs": round(float(getattr(sim, "init_merchant_grain_qtrs", 0.85)), 3),
        "enable_v60_livestock": bool(getattr(sim, "enable_v60_livestock", True)),
        "enable_v60_heirloom": bool(getattr(sim, "enable_v60_heirloom", True)),
        "enable_v60_cold_chain": bool(getattr(sim, "enable_v60_cold_chain", True)),
        "enable_v60_social_forage": bool(getattr(sim, "enable_v60_social_forage", True)),
        "enable_targeted_food_relief": bool(getattr(sim, "enable_targeted_food_relief", False)),
        "enable_rent_tax_evasion": bool(getattr(sim, "enable_rent_tax_evasion", False)),
        "enable_realistic_visibility": bool(getattr(sim, "enable_realistic_visibility", True)),
        "enable_bank_audits": bool(getattr(sim, "enable_bank_audits", False)),
        "enable_mkt_stats_bureau": bool(getattr(sim, "enable_mkt_stats_bureau", False)),
        "enable_active_survival": bool(getattr(sim, "enable_active_survival", True)),
        "enable_food_riots": bool(getattr(sim, "enable_food_riots", True)),
        "enable_historical_eras": bool(getattr(sim, "enable_historical_eras", True)),
        "historical_era_mode": str(getattr(sim, "historical_era_mode", "endogenous")),
        "enable_speculator_banks": bool(getattr(sim, "enable_speculator_banks", True)),
        "usury_cap_pct": round(float(getattr(sim, "usury_cap_pct", 36.0)), 2),
        "enable_criminal_record": bool(getattr(sim, "enable_criminal_record", True)),
    }
    summary = {
        "branch": branch_name,
        "seed": seed,
        "years": years,
        "total_quarters": total_quarters,
        "total_tx": sim.ledger.tx_seq,
        "total_deaths": len(all_d_sorted),
        "all_deaths_mean_yrs": round(statistics.mean(all_d_sorted), 1) if all_d_sorted else 0.0,
        "all_deaths_median_yrs": round(statistics.median(all_d_sorted), 1) if all_d_sorted else 0.0,
        "all_deaths_p90_yrs": round(pctile(all_d_sorted, 0.90), 1) if all_d_sorted else 0.0,
        "all_deaths_max_yrs": round(all_d_sorted[-1], 1) if all_d_sorted else 0.0,
        "bank_failures_total": sum(sim.bank_failures_total.values()),
        "terminal_cultivated_land": round(sim.cultivated_land, 2),
        "cum_merchant_grain_bought": round(sum(q_row["food"].get("merchant_grain_bought", 0.0) for q_row in quarters_data), 1),
        "cum_merchant_grain_sold": round(sum(q_row["food"].get("merchant_grain_sold", 0.0) for q_row in quarters_data), 1),
        "peak_merchant_grain_stock": round(max((q_row["food"].get("merchant_grain_stock", 0.0) for q_row in quarters_data), default=0.0), 1),
    }
    return {"branch_meta": branch_meta, "summary": summary, "quarters": quarters_data}


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>AB-SFC v6.1 Multi-Branch Macro & Micro Explorer</title>
  <script src="https://www.gstatic.com/antigravity/web/dev/tailwindcss.min.js"></script>
  __GLOSSARY_CSS__
</head>
<body class="bg-[var(--background)] text-[var(--foreground)] antialiased p-3 sm:p-5 m-0">
  <div class="max-w-7xl mx-auto space-y-3.5 min-w-0">
    <!-- Header, Branch Switcher & Quarter Scrubber -->
    <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-3.5 sm:p-4 space-y-3">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <div class="min-w-0">
          <div class="flex items-center gap-2 flex-wrap">
            <h1 class="text-base sm:text-lg font-semibold tracking-tight">AB-SFC v6.1 Multi-Branch Explorer</h1>
            <span id="sfcBadge" class="text-xs px-2 py-0.5 rounded-full font-mono bg-[var(--secondary)] text-[var(--success)]">SFC $0.00</span>
            <button id="explorerGlossaryBtn" type="button" onclick="if(window.MacroSimGlossary)window.MacroSimGlossary.open()" class="text-xs px-2.5 py-0.5 rounded-full font-medium border border-[var(--border)] bg-[var(--secondary)] hover:border-[var(--primary)] text-[var(--foreground)] cursor-pointer transition-colors" title="Browse & search interactive economics glossary (68 terms)">Glossary</button>
          </div>
          <p id="subHeader" class="text-xs text-[var(--muted-foreground)] mt-0.5"></p>
        </div>
        <div class="flex items-center gap-1.5 flex-wrap text-xs" id="quickJumps"></div>
      </div>

      <!-- Branch Pills & Overlay Toggle -->
      <div class="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-[var(--border)]">
        <div class="flex items-center gap-1.5 flex-wrap" id="branchBar"></div>
        <button id="overlayBtn" class="px-2.5 py-1 rounded-lg text-xs font-medium border border-[var(--border)]"></button>
      </div>

      <!-- Unified Monetary Policy Regime Menu (Default = Fixed Rate Off) -->
      <div class="pt-2.5 border-t border-[var(--border)] space-y-2" id="monetaryMenu">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="flex items-center gap-2">
            <span class="text-xs font-semibold tracking-tight">Monetary Policy Regime</span>
            <span id="regimeLiveBadge" class="text-[11px] font-mono px-2 py-0.5 rounded-full bg-[var(--secondary)] text-[var(--muted-foreground)]">Fixed Rate (Off)</span>
          </div>
          <span id="apiStatusMsg" class="text-[11px] font-mono text-[var(--muted-foreground)]"></span>
        </div>
        <div class="flex flex-wrap items-center gap-2.5 text-xs">
          <label class="inline-flex items-center gap-1.5">
            <span class="text-[var(--muted-foreground)]">Regime</span>
            <select id="monRegimeSelect" class="px-2 py-1 rounded-lg border border-[var(--border)] bg-[var(--secondary)] text-[var(--foreground)] text-xs font-medium">
              <option value="fixed_rate" selected>Fixed Rate (Default — Off)</option>
              <option value="ngdp_level">NGDP Level Targeting</option>
              <option value="ngdp_growth">NGDP Growth Targeting</option>
              <option value="taylor_rule">Taylor Rule (Inflation)</option>
              <option value="base_money_growth">Base Money Growth (Friedman k%)</option>
              <option value="gold_standard">Gold Standard (Convertible Bullion)</option>
            </select>
          </label>
          <label class="inline-flex items-center gap-1.5" id="monTargetWrap">
            <span class="text-[var(--muted-foreground)]">Target %/yr</span>
            <input id="monTargetInput" type="number" step="0.5" value="4.0" class="w-16 px-2 py-1 rounded-lg border border-[var(--border)] bg-[var(--secondary)] text-[var(--foreground)] font-mono text-xs" />
          </label>
          <label class="inline-flex items-center gap-1.5" id="fedRateWrap">
            <span class="text-[var(--muted-foreground)]">Fed %</span>
            <input id="fedRateInput" type="number" step="0.5" min="0" value="4.5" class="w-16 px-2 py-1 rounded-lg border border-[var(--border)] bg-[var(--secondary)] text-[var(--foreground)] font-mono text-xs" />
          </label>
          <label class="inline-flex items-center gap-1.5">
            <span class="text-[var(--muted-foreground)]">Top Tax %</span>
            <input id="taxTopInput" type="number" step="1" min="0" max="90" value="35" class="w-16 px-2 py-1 rounded-lg border border-[var(--border)] bg-[var(--secondary)] text-[var(--foreground)] font-mono text-xs" />
          </label>
          <label class="inline-flex items-center gap-1.5">
            <span class="text-[var(--muted-foreground)]">RRR %</span>
            <input id="rrrInput" type="number" step="1" min="0" max="100" value="10" class="w-14 px-2 py-1 rounded-lg border border-[var(--border)] bg-[var(--secondary)] text-[var(--foreground)] font-mono text-xs" />
          </label>
          <label class="inline-flex items-center gap-1.5 cursor-pointer select-none px-2 py-1 rounded-lg border border-[var(--border)] bg-[var(--secondary)]/60">
            <input id="payIorToggle" type="checkbox" class="accent-[var(--primary)]" />
            <span>Pay IOR</span>
          </label>
          <label class="inline-flex items-center gap-1.5 cursor-pointer select-none px-2 py-1 rounded-lg border border-[var(--border)] bg-[var(--secondary)]/60" id="sterilizeIorWrap">
            <input id="sterilizeIorToggle" type="checkbox" class="accent-[var(--primary)]" />
            <span>Sterilize IOR via Treasury</span>
          </label>
          <div class="flex items-center gap-1.5 ml-auto flex-wrap">
            <input id="newBranchInput" type="text" placeholder="branch_name" class="w-28 px-2 py-1 rounded-lg border border-[var(--border)] bg-[var(--secondary)] text-[var(--foreground)] font-mono text-xs" />
            <input id="stepQInput" type="number" min="1" max="80" value="4" title="Quarters to advance" class="w-12 px-1.5 py-1 rounded-lg border border-[var(--border)] bg-[var(--secondary)] text-[var(--foreground)] font-mono text-xs" />
            <button id="apiStepBtn" class="px-2.5 py-1 rounded-lg font-medium bg-[var(--primary)] text-[var(--primary-foreground)]">Step</button>
            <button id="apiBranchBtn" class="px-2.5 py-1 rounded-lg font-medium border border-[var(--border)] bg-[var(--secondary)] text-[var(--foreground)]">Fork Branch</button>
            <button id="apiResetBtn" class="px-2.5 py-1 rounded-lg font-medium border border-[var(--border)] bg-[var(--card)] text-[var(--muted-foreground)]">Reset</button>
          </div>
        </div>
        <!-- Continuous Spending Coupling Slider (0.00 to 3.00) + Quick-Preset Pills + Live Formula Preview -->
        <div class="flex flex-wrap items-center gap-2.5 text-xs pt-1.5 border-t border-[var(--border)]/60" id="spendingCouplingBar">
          <span class="font-semibold text-[var(--muted-foreground)] shrink-0">Spending Coupling:</span>
          <input id="spendingCouplingSlider" type="range" min="0" max="3" step="0.25" value="1.00" class="w-32 sm:w-40 accent-[var(--primary)] cursor-pointer" />
          <span id="spendingCouplingVal" class="font-mono font-semibold tabular-nums px-2 py-0.5 rounded-md bg-[var(--secondary)] border border-[var(--border)]">1.00×</span>
          <div class="inline-flex flex-wrap items-center gap-1" id="spendingCouplingPresets">
            <button type="button" data-sc="0" class="sc-preset px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)] text-[11px] font-medium cursor-pointer">0.0 Off</button>
            <button type="button" data-sc="0.5" class="sc-preset px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)] text-[11px] font-medium cursor-pointer">0.5 Mild</button>
            <button type="button" data-sc="1" class="sc-preset px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)] text-[11px] font-medium cursor-pointer">1.0 Standard</button>
            <button type="button" data-sc="1.5" class="sc-preset px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)] text-[11px] font-medium cursor-pointer">1.5 Strong</button>
            <button type="button" data-sc="2" class="sc-preset px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)] text-[11px] font-medium cursor-pointer">2.0 High</button>
            <button type="button" data-sc="3" class="sc-preset px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)] text-[11px] font-medium cursor-pointer">3.0 Full</button>
          </div>
          <span id="spendingCouplingFormula" class="font-mono text-[11px] text-[var(--muted-foreground)] ml-auto">1.00× → 0.72 + 0.28·tax_mult</span>
          <label class="inline-flex items-center gap-1.5 cursor-pointer select-none px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)]/60" title="Initialize t=0 adults along the model's exact stationary illness-mortality survival curve (ages 18-98) with matching 0-17 cohort density; applies on Reset or t=0 branch fork (default OFF)">
            <input id="realisticDemoToggle" type="checkbox" class="accent-[var(--primary)]" />
            <span>Realistic Age Pyramid (t=0)</span>
          </label>
        </div>
        <!-- Continuous Revenue-Pivoted Tax Progressivity (-0.50 Regressive to 2.50 Ultra) + 7 Presets + Live 4-Bracket Preview -->
        <div class="flex flex-wrap items-center gap-2.5 text-xs pt-1.5 border-t border-[var(--border)]/60" id="taxProgBar">
          <span class="font-semibold text-[var(--muted-foreground)] shrink-0">Tax Progressivity:</span>
          <input id="taxProgSlider" type="range" min="-0.5" max="2.5" step="0.25" value="1.00" class="w-32 sm:w-40 accent-[var(--primary)] cursor-pointer" />
          <span id="taxProgVal" class="font-mono font-semibold tabular-nums px-2 py-0.5 rounded-md bg-[var(--secondary)] border border-[var(--border)]">1.00 Std</span>
          <div class="inline-flex flex-wrap items-center gap-1" id="taxProgPresets">
            <button type="button" data-tp="-0.5" class="tp-preset px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)] text-[11px] font-medium cursor-pointer">-0.5 Regr</button>
            <button type="button" data-tp="0" class="tp-preset px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)] text-[11px] font-medium cursor-pointer">0.0 Flat</button>
            <button type="button" data-tp="0.5" class="tp-preset px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)] text-[11px] font-medium cursor-pointer">0.5 Mild</button>
            <button type="button" data-tp="1" class="tp-preset px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)] text-[11px] font-medium cursor-pointer">1.0 Std</button>
            <button type="button" data-tp="1.5" class="tp-preset px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)] text-[11px] font-medium cursor-pointer">1.5 Steep</button>
            <button type="button" data-tp="2" class="tp-preset px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)] text-[11px] font-medium cursor-pointer">2.0 Postwar</button>
            <button type="button" data-tp="2.5" class="tp-preset px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)] text-[11px] font-medium cursor-pointer">2.5 Ultra</button>
          </div>
          <span id="taxProgBrackets" class="font-mono text-[11px] text-[var(--muted-foreground)] ml-auto">B1 15.2% / B2 22.1% / B3 29.0% / B4 35.0%</span>
          <label class="inline-flex items-center gap-1.5 cursor-pointer select-none px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)]/60" title="Endogenous Tenant-Landlord Rent Tax Cheating (default OFF): landlords compare exact marginal bracket tax rate against expected audit penalty (2.5× tax, p_audit=min(22%, 4%+8%·police_ratio)) + 6% collusion cost; when profitable, tenant receives up to an 18% cash-under-the-table rent discount and the rent stays off the books ($0.00 SFC).">
            <input id="rentEvasionToggle" type="checkbox" class="accent-[var(--primary)]" />
            <span>Rent Tax Cheating</span>
          </label>
        </div>
        <!-- Household Non-Perishable Pantry Holdings (default 2.0×) & Toggleable 1-Quarter Food-Price Trend Extrapolation -->
        <div class="flex flex-wrap items-center gap-2.5 text-xs pt-1.5 border-t border-[var(--border)]/60" id="foodPantryBar">
          <span class="font-semibold text-[var(--muted-foreground)] shrink-0">Staple Pantry Mult:</span>
          <input id="staplePantrySlider" type="range" min="0.5" max="4.0" step="0.5" value="2.0" class="w-28 sm:w-36 accent-[var(--primary)] cursor-pointer" />
          <span id="staplePantryVal" class="font-mono font-semibold tabular-nums px-2 py-0.5 rounded-md bg-[var(--secondary)] border border-[var(--border)]">2.0×</span>
          <div class="inline-flex flex-wrap items-center gap-1" id="staplePantryPresets">
            <button type="button" data-sp="1" class="sp-preset px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)] text-[11px] font-medium cursor-pointer">1.0× Legacy</button>
            <button type="button" data-sp="2" class="sp-preset px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)] text-[11px] font-medium cursor-pointer">2.0× Default</button>
            <button type="button" data-sp="3" class="sp-preset px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)] text-[11px] font-medium cursor-pointer">3.0× Deep</button>
          </div>
          <label class="inline-flex items-center gap-1.5 cursor-pointer select-none px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)]/60 ml-auto" title="Extrapolate 1-quarter food-price AR(1) log growth vs. storage carry cost (~4%/qtr): conserve & stockpile non-perishable staples when expected growth beats carry, draw down & defer restocking when food prices are falling (default OFF)">
            <input id="foodExtrapToggle" type="checkbox" class="accent-[var(--primary)]" />
            <span>Food Price Extrapolation (1q)</span>
          </label>
        </div>
        <!-- v5.8 / v6.0 Core Realism Upgrades (Deep Multi-Quarter Grain Futures built-in ON by default) -->
        <div class="flex flex-wrap items-center gap-2 text-xs pt-1.5 border-t border-[var(--border)]/60" id="realismStage1Bar">
          <span class="font-semibold text-[var(--muted-foreground)] shrink-0">Core Realism:</span>
          <label class="inline-flex items-center gap-1.5 cursor-pointer select-none px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)]/60" title="Non-rival R&D: stop dividing real researcher effort by firm capital stock (structures + machinery). Uncheck to reproduce legacy capital-divided R&D.">
            <input id="rdFixedToggle" type="checkbox" checked class="accent-[var(--primary)]" />
            <span>Non-Rival R&amp;D</span>
          </label>
          <label class="inline-flex items-center gap-1.5 cursor-pointer select-none px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)]/60" title="Empirical U.S. BEA Fixed Assets geometric depreciation: Housing 0.40%/q, Structures 0.65%/q, Infra 0.70%/q, Machinery 2.90%/q.">
            <input id="beaDeprToggle" type="checkbox" checked class="accent-[var(--primary)]" />
            <span>BEA Depreciation</span>
          </label>
          <label class="inline-flex items-center gap-1.5 cursor-pointer select-none px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)]/60" title="Distressed Going-Concern M&A (peer firm absorption or individual Sec. 363 turnaround at max(50% book, 35% 10y rev)) + Multi-Buyer Liquidation Auction.">
            <input id="goingConcernMaToggle" type="checkbox" checked class="accent-[var(--primary)]" />
            <span>Going-Concern M&amp;A</span>
          </label>
          <label class="inline-flex items-center gap-1.5 cursor-pointer select-none px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)]/60" title="v6.1 Epistemic Visibility (Default ON): 4q lagged/noisy bank CAR + live stress signals (desperation deposit rates &amp; public failures) and ZERO-lag local K=4 current-quarter wage/vacancy/ROI sampling. Uncheck to restore v6.0 omniscient parity.">
            <input id="realisticVisToggle" type="checkbox" checked class="accent-[var(--primary)]" />
            <span>Realistic Visibility (Lagged CAR / Local Sampling)</span>
          </label>
          <span class="text-[11px] font-mono px-2 py-0.5 rounded-md bg-[var(--secondary)]/80 text-[var(--muted-foreground)]" title="Joseph-in-Egypt Deep Multi-Quarter (1–4q) Uncapped Grain Futures & 3q leveraged warehouses are now a permanent built-in v6.0 feature (overrideable via CLI for legacy scripts)">Deep Grain Futures: Built-In (3q, 1–4q Fwd)</span>
          <div class="inline-flex items-center gap-1 ml-auto">
            <button type="button" id="realismV63Btn" class="px-2 py-0.5 rounded-md border border-transparent bg-[var(--primary)] text-[var(--primary-foreground)] text-[11px] font-medium cursor-pointer">v6.3 Default</button>
            <button type="button" id="realismV60Btn" class="px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)] text-[11px] font-medium cursor-pointer">v6.2</button>
            <button type="button" id="realismV61Btn" class="px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)] text-[11px] font-medium cursor-pointer">v6.1</button>
            <button type="button" id="realismV59Btn" class="px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)] text-[11px] font-medium cursor-pointer">v5.9</button>
            <button type="button" id="realismV58Btn" class="px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)] text-[11px] font-medium cursor-pointer">v5.8</button>
            <button type="button" id="realismLegacyBtn" class="px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--card)] text-[var(--muted-foreground)] text-[11px] font-medium cursor-pointer">v5.7 Legacy</button>
          </div>
        </div>
        <!-- Calibrated Non-Rival R&D Speed Multiplier (1.0× Default = old 25% power) + Presets (0.5×, 1.0×, 1.5×, 2.0×) -->
        <div class="flex flex-wrap items-center gap-2 text-xs pt-1.5 border-t border-[var(--border)]/60" id="rdSpeedBar">
          <span class="font-semibold text-[var(--muted-foreground)] shrink-0">R&amp;D Speed:</span>
          <input id="rdSpeedSlider" type="range" min="0.25" max="4.00" step="0.25" value="1.00" class="w-28 sm:w-36 accent-[var(--primary)] cursor-pointer" />
          <span id="rdSpeedVal" class="font-mono font-semibold tabular-nums px-2 py-0.5 rounded-md bg-[var(--secondary)] border border-[var(--border)]">1.0×</span>
          <div class="inline-flex flex-wrap items-center gap-1" id="rdSpeedPresets">
            <button type="button" data-rds="0.50" class="rds-preset px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)] text-[11px] font-medium cursor-pointer">0.5× Half</button>
            <button type="button" data-rds="1.00" class="rds-preset px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)] text-[11px] font-medium cursor-pointer">1.0× Default</button>
            <button type="button" data-rds="1.50" class="rds-preset px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)] text-[11px] font-medium cursor-pointer">1.5×</button>
            <button type="button" data-rds="2.00" class="rds-preset px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)] text-[11px] font-medium cursor-pointer">2.0×</button>
          </div>
          <span id="rdSpeedHint" class="font-mono text-[11px] text-[var(--muted-foreground)] ml-auto">v6.0 calibrated 1.00× (= legacy 25% power)</span>
        </div>
        <!-- v6.0 Natural Food-Resilience Ecosystem & Toggleable Targeted Public Food Relief -->
        <div class="flex flex-wrap items-center gap-2 text-xs pt-1.5 border-t border-[var(--border)]/60" id="v60FoodResilienceBar">
          <span class="font-semibold text-[var(--muted-foreground)] shrink-0">v6.0 Food Resilience:</span>
          <label class="inline-flex items-center gap-1.5 cursor-pointer select-none px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)]/60" title="Livestock herds (milk, wool B2B, grain feeding) with drought feed-grain/vice diversion and emergency meat slaughter above 25% breeding nucleus.">
            <input id="v60LivestockToggle" type="checkbox" checked class="accent-[var(--primary)]" />
            <span>Livestock Buffer</span>
          </label>
          <label class="inline-flex items-center gap-1.5 cursor-pointer select-none px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)]/60" title="Heirloom gardens (18% farm share, 2× labor cost, no FarmTFP): dual food + luxury + health bonus in normal times; converts to market calories during price spikes (>=1.28×) with 1q remediation back.">
            <input id="v60HeirloomToggle" type="checkbox" checked class="accent-[var(--primary)]" />
            <span>Heirloom Gardens</span>
          </label>
          <label class="inline-flex items-center gap-1.5 cursor-pointer select-none px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)]/60" title="Consumer-durables &amp; engineering R&amp;D gently lowers perishable food spoilage from 25%/qtr down toward 12%/qtr (refrigeration &amp; canning; halved R&amp;D slope).">
            <input id="v60ColdChainToggle" type="checkbox" checked class="accent-[var(--primary)]" />
            <span>Cold-Chain Spoilage</span>
          </label>
          <label class="inline-flex items-center gap-1.5 cursor-pointer select-none px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)]/60" title="High-correlation (ρ=0.82) farm weather shocks, extended-family kin food/cash sharing, wild foraging commons, seasonal food-for-work, and 0.85q initial merchant grain stock.">
            <input id="v60SocialForageToggle" type="checkbox" checked class="accent-[var(--primary)]" />
            <span>Kin / Forage / FFW / 0.85q Stock</span>
          </label>
        </div>
        <!-- v6.2 Organic Survival & Civil Unrest (Default ON — first-principles human survival & collective food riots, NOT Modern State) -->
        <div class="flex flex-wrap items-center gap-2 text-xs pt-1.5 border-t border-[var(--border)]/60" id="v62SurvivalUnrestBar">
          <span class="font-semibold text-[var(--muted-foreground)] shrink-0">v6.2 Survival &amp; Civil Unrest:</span>
          <label class="inline-flex items-center gap-1.5 cursor-pointer select-none px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)]/60" title="v6.2 Active Survival Economy (default ON): same-quarter gig-to-food emergency spend, wider desperate gig participation down to health >= 0.30, direct household work-for-food domestic barter, and edible pre-mortality food pilfering (85% calories / 15% spoilage).">
            <input id="activeSurvivalToggle" type="checkbox" checked class="accent-[var(--primary)]" />
            <span>Active Survival</span>
          </label>
          <label class="inline-flex items-center gap-1.5 cursor-pointer select-none px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)]/60" title="v6.2 Endogenous Food Riots &amp; Granary Storming (default ON): collective hunger tipping point gated by policing &amp; visible hoards, storming FINANCE_BIZ warehouses then FOOD farms, collateral damage, clashes, and 3q CapEx/loan chill (+150 bp).">
            <input id="foodRiotsToggle" type="checkbox" checked class="accent-[var(--primary)]" />
            <span>Food Riots &amp; Granary Storming</span>
          </label>
        </div>
        <!-- v6.3 Historical U.S. Eras, Speculator Permissive Banks, Usury Cap & Criminal Record Scarring (Default ON) -->
        <div class="flex flex-wrap items-center gap-2 text-xs pt-1.5 border-t border-[var(--border)]/60" id="v63ErasSpecBar">
          <span class="font-semibold text-[var(--muted-foreground)] shrink-0">v6.3 Eras &amp; Credit:</span>
          <label class="inline-flex items-center gap-1.5 cursor-pointer select-none px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)]/60" title="v6.3 Three-Era Endogenous Historical U.S. Fiscal-Monetary Regimes (default ON): Era 1 Classical Gold -> Era 2 Bretton Woods -> Era 3 Modern Fiat via rolling 8q structural crisis triggers (no hardcoded dates).">
            <input id="historicalErasToggle" type="checkbox" checked class="accent-[var(--primary)]" />
            <span>Historical Eras</span>
          </label>
          <select id="historicalEraModeSelect" class="px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)] text-[var(--foreground)] text-xs font-mono" title="Endogenous condition-driven transitions or lock to a specific historical era">
            <option value="endogenous" selected>Endogenous (1→2→3)</option>
            <option value="era1_gold">Era 1: Classical Gold</option>
            <option value="era2_bretton_woods">Era 2: Bretton Woods</option>
            <option value="era3_modern_fiat">Era 3: Modern Fiat</option>
          </select>
          <label class="inline-flex items-center gap-1.5 cursor-pointer select-none px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)]/60" title="v6.3 Speculator-Chartered Permissive Banks (default ON): unsecured formal-wage-garnished &amp; home-pawn survival loans, irreversible borrower repayment tracks, and voluntary bread-dole fallback.">
            <input id="speculatorBanksToggle" type="checkbox" checked class="accent-[var(--primary)]" />
            <span>Speculator Banks</span>
          </label>
          <label class="inline-flex items-center gap-1" title="External statutory APR ceiling on permissive survival loans (default 36%)">
            <span class="text-[var(--muted-foreground)]">Usury Cap</span>
            <input id="usuryCapSlider" type="range" min="10" max="100" step="1" value="36" class="w-20 accent-[var(--primary)] cursor-pointer" />
            <span id="usuryCapVal" class="font-mono font-semibold tabular-nums px-1.5 py-0.5 rounded bg-[var(--secondary)] border border-[var(--border)]">36%</span>
          </label>
          <div class="inline-flex items-center gap-1">
            <button type="button" data-uc="15" class="uc-preset px-1.5 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)] text-[11px] font-medium cursor-pointer">15%</button>
            <button type="button" data-uc="24" class="uc-preset px-1.5 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)] text-[11px] font-medium cursor-pointer">24%</button>
            <button type="button" data-uc="36" class="uc-preset px-1.5 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)] text-[11px] font-medium cursor-pointer">36%</button>
            <button type="button" data-uc="100" class="uc-preset px-1.5 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)] text-[11px] font-medium cursor-pointer">100%</button>
          </div>
          <label class="inline-flex items-center gap-1.5 cursor-pointer select-none px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)]/60" title="v6.3 Criminal Record Scarring &amp; Crime Proficiency (default ON): illegal vice &amp; property crime accumulate criminal_record, cutting formal-hiring odds while raising crime revenue-to-damage ratio.">
            <input id="criminalRecordToggle" type="checkbox" checked class="accent-[var(--primary)]" />
            <span>Criminal Record</span>
          </label>
        </div>
        <!-- Modern State Features (All Default OFF — policies requiring standing state bureaucracies or individual-need reporting/surveillance) -->
        <details class="text-xs pt-1.5 border-t border-[var(--border)]/60" id="modernStateSection">
          <summary class="cursor-pointer select-none font-semibold text-[var(--muted-foreground)] hover:text-[var(--foreground)]">
            Modern State Features <span class="font-normal opacity-80">(Default: Off — bureaucratic / individual-reporting policies)</span>
          </summary>
          <div class="flex flex-wrap items-center gap-2 pt-1.5 pl-2">
            <label class="inline-flex items-center gap-1.5 cursor-pointer select-none px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)]/60" title="Modern State Feature (default OFF): means-tested Treasury emergency food vouchers strictly for households below 0.80 nutrition after markets, foraging, and extended-family kin sharing (requires real-time individual need tracking; hard-budget TSA, $0.00 SFC).">
              <input id="v60FoodReliefToggle" type="checkbox" class="accent-[var(--primary)]" />
              <span>Targeted Emergency Food Relief</span>
            </label>
            <label class="inline-flex items-center gap-1.5 cursor-pointer select-none px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)]/60" title="Modern State Feature (default OFF): standing civil-service bank examiners (GOV_AUDIT, 1.35x wage, hard-budget TSA, $0.00 SFC) providing quarterly bank audits (lag 4q->1q, unbiased ~0.4pp error) and early Prompt Corrective Action (PCA: dividend freeze + +1.5pp CAR floor).">
              <input id="bankAuditsToggle" type="checkbox" class="accent-[var(--primary)]" />
              <span>Bank Audits (GOV_AUDIT)</span>
            </label>
            <label class="inline-flex items-center gap-1.5 cursor-pointer select-none px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)]/60" title="Modern State Feature (default OFF): standing civil-service Labor &amp; Industry Statistical Bureau (GOV_STATS, 1.25x wage, hard-budget TSA, $0.00 SFC) publishing current-quarter town-wide wage/vacancy/ROI surveys (~1% wage / ~0.5pp ROI residual error).">
              <input id="statsBureauToggle" type="checkbox" class="accent-[var(--primary)]" />
              <span>Labor &amp; Industry Stats Bureau (GOV_STATS)</span>
            </label>
          </div>
        </details>
        <!-- v5.9 Stage 2 First-Principles Structural Realism & Town Scale (Default ON; toggleable to reproduce v5.8 bit-for-bit) -->
        <div class="flex flex-wrap items-center gap-2 text-xs pt-1.5 border-t border-[var(--border)]/60" id="realismStage2Bar">
          <span class="font-semibold text-[var(--muted-foreground)] shrink-0">v5.9 Stage 2:</span>
          <label class="inline-flex items-center gap-1.5 cursor-pointer select-none px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)]/60" title="Dynamic multi-bank system (Bank1..BankN) with citizen-syndicate ROE entry and insolvent P&amp;A merger exit. Uncheck for fixed BankA/BankB.">
            <input id="dynBanksToggle" type="checkbox" checked class="accent-[var(--primary)]" />
            <span>Dynamic Banks</span>
          </label>
          <label class="inline-flex items-center gap-1" title="Initial number of commercial banks (default 4 at 1,000 adults; 6 at 3,000 adults)">
            <span class="text-[var(--muted-foreground)]">Init Banks</span>
            <input id="initBanksInput" type="number" step="1" min="2" max="12" value="4" class="w-12 px-1.5 py-0.5 rounded border border-[var(--border)] bg-[var(--secondary)] font-mono text-xs" />
          </label>
          <label class="inline-flex items-center gap-1.5 cursor-pointer select-none px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)]/60" title="Smooth concave school_quality (0.35 floor, anchored to actual school-age children) + low-schooling crime penalty + uncapped fisc_scale.">
            <input id="smoothFiscSchoolToggle" type="checkbox" checked class="accent-[var(--primary)]" />
            <span>Smooth School &amp; Fiscal</span>
          </label>
          <label class="inline-flex items-center gap-1.5 cursor-pointer select-none px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)]/60" title="Walrasian market-clearing household gig services + out-of-guild skill scarring (guild_proficiency) + 45% informal tax leakage &amp; policing-sensitive dispute friction.">
            <input id="gigClearingToggle" type="checkbox" checked class="accent-[var(--primary)]" />
            <span>Gig Clearing &amp; Scarring</span>
          </label>
          <label class="inline-flex items-center gap-1.5 cursor-pointer select-none px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)]/60" title="Smooth CapEx utilization scaling + biological fertility curve (ages 18-46) + luxury-housing 4+ child families + job-switching specialist knowledge spillovers.">
            <input id="organicDynToggle" type="checkbox" checked class="accent-[var(--primary)]" />
            <span>Organic Dynamics</span>
          </label>
          <label class="inline-flex items-center gap-1 ml-auto" title="Starting adult population size (t=0, scales land, firms, infra, and initial banks proportionally)">
            <span class="text-[var(--muted-foreground)]">Town Size</span>
            <select id="initAdultsSelect" class="px-2 py-0.5 rounded-md border border-[var(--border)] bg-[var(--secondary)] text-[var(--foreground)] text-xs font-mono">
              <option value="1000" selected>1,000 Adults</option>
              <option value="2000">2,000 Adults</option>
              <option value="3000">3,000 Adults</option>
            </select>
          </label>
        </div>
        <!-- Contextual Gold Standard Controls (shown only when Gold Standard regime is selected) -->
        <div class="hidden flex-wrap items-center gap-2.5 text-xs pt-1.5 border-t border-[var(--border)]/60" id="goldControlsBar">
          <span class="font-semibold text-[var(--muted-foreground)]">Gold Standard Physics:</span>
          <label class="inline-flex items-center gap-1.5">
            <span class="text-[var(--muted-foreground)]">Gold Cover %</span>
            <select id="goldCoverSelect" class="px-2 py-1 rounded-lg border border-[var(--border)] bg-[var(--secondary)] text-[var(--foreground)] text-xs font-mono">
              <option value="40" selected>40% (Classical Fractional)</option>
              <option value="100">100% (Full Backing)</option>
            </select>
          </label>
          <label class="inline-flex items-center gap-1.5">
            <span class="text-[var(--muted-foreground)]">Mining</span>
            <select id="goldMiningSelect" class="px-2 py-1 rounded-lg border border-[var(--border)] bg-[var(--secondary)] text-[var(--foreground)] text-xs">
              <option value="elastic" selected>Elastic (Price-Responsive)</option>
              <option value="fixed">Fixed %/yr</option>
            </select>
          </label>
          <label class="inline-flex items-center gap-1.5 cursor-pointer select-none px-2 py-1 rounded-lg border border-[var(--border)] bg-[var(--secondary)]/60">
            <input id="goldHoardingToggle" type="checkbox" checked class="accent-[var(--primary)]" />
            <span>Coin Hoarding Runs</span>
          </label>
          <label class="inline-flex items-center gap-1.5">
            <span class="text-[var(--muted-foreground)]">External Shock</span>
            <select id="goldShockSelect" class="px-2 py-1 rounded-lg border border-[var(--border)] bg-[var(--secondary)] text-[var(--foreground)] text-xs">
              <option value="none" selected>None</option>
              <option value="drain_1929">1929 External Drain (Q160–167)</option>
              <option value="discovery_boom">Discovery Boom 3× (Q160–175)</option>
            </select>
          </label>
        </div>
      </div>

      <!-- Fork CLI Helper & Quarter Slider -->
      <div class="flex flex-wrap sm:flex-nowrap items-center gap-3 pt-2 border-t border-[var(--border)]">
        <button id="playBtn" class="px-3 py-1.5 rounded-lg text-xs font-medium bg-[var(--primary)] text-[var(--primary-foreground)] shrink-0">Play</button>
        <input id="qSlider" type="range" min="1" max="120" value="120" class="w-full accent-[var(--primary)] cursor-pointer" />
        <span id="qReadout" class="font-mono text-xs sm:text-sm font-semibold tabular-nums shrink-0">Q120 (Yr 30.0)</span>
      </div>
      <div id="forkHint" class="text-xs font-mono text-[var(--muted-foreground)] bg-[var(--secondary)]/60 rounded-lg px-2.5 py-1.5 overflow-x-auto whitespace-nowrap"></div>
    </div>

    <!-- Multi-Branch Comparison Table at Selected Quarter (shown when >=2 branches exist) -->
    <div id="branchCompareBox"></div>

    <!-- Top KPI Strip for Active Branch & Selected Quarter -->
    <div id="kpiGrid" class="grid grid-cols-2 sm:grid-cols-4 gap-2.5"></div>

    <!-- Navigation Tabs -->
    <div class="flex items-center gap-1.5 overflow-x-auto whitespace-nowrap pb-1 border-b border-[var(--border)] text-xs font-medium" id="tabBar">
      <button data-tab="overview" class="tab-btn px-3 py-1.5 rounded-lg">1. Macro & Cycles</button>
      <button data-tab="pop" class="tab-btn px-3 py-1.5 rounded-lg">2. Population, Life Exp &amp; Vice</button>
      <button data-tab="food" class="tab-btn px-3 py-1.5 rounded-lg">3. Food & Marginal Land</button>
      <button data-tab="housing" class="tab-btn px-3 py-1.5 rounded-lg">4. Housing & Luxury Estates</button>
      <button data-tab="firms" class="tab-btn px-3 py-1.5 rounded-lg">5. Sectors, ROI & Guilds</button>
      <button data-tab="sfc" class="tab-btn px-3 py-1.5 rounded-lg">6. Banks, FDIC & SFC Ledger</button>
    </div>

    <!-- Tab Panels -->
    <div id="tabContent" class="space-y-4 min-w-0"></div>
  </div>

  <script>
    let RAW = __TELEMETRY_JSON__;
    let BRANCHES = RAW.branches ? RAW.branches : [RAW];
    let activeBranchIdx = Math.max(0, BRANCHES.findIndex(b => (b.branch_meta && b.branch_meta.name) === RAW.active_branch));
    if (activeBranchIdx < 0) activeBranchIdx = 0;
    let overlayBranches = BRANCHES.length > 1;
    let curQ = BRANCHES[activeBranchIdx].quarters[BRANCHES[activeBranchIdx].quarters.length - 1].q;
    let activeTab = 'overview';
    let playTimer = null;
    let monTargetUserEdited = false;

    const REGIME_LABELS = {
      fixed_rate: 'Fixed Rate (Off)',
      ngdp_level: 'NGDP Level',
      ngdp_growth: 'NGDP Growth',
      taylor_rule: 'Taylor Rule',
      base_money_growth: 'Base Money k%',
      gold_standard: 'Gold Standard',
    };

    function cssVar(name, fallback) {
      const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
      return v || fallback;
    }

    function palette() {
      return [
        cssVar('--chart-1', '#3b82f6'),
        cssVar('--chart-2', '#10b981'),
        cssVar('--chart-3', '#f59e0b'),
        cssVar('--chart-4', '#ef4444'),
        cssVar('--chart-5', '#8b5cf6'),
        cssVar('--chart-6', '#06b6d4'),
      ];
    }

    function fmtNum(v, d = 1) {
      if (v === null || v === undefined || Number.isNaN(v)) return '—';
      return Number(v).toLocaleString(undefined, { minimumFractionDigits: d, maximumFractionDigits: d });
    }

    function bName(b, i) {
      return (b.branch_meta && b.branch_meta.name) || (b.summary && b.summary.branch) || ('branch_' + (i + 1));
    }

    function findQ(branch, qNum) {
      const qs = branch.quarters;
      if (!qs.length) return null;
      let best = qs[0], bestDist = Math.abs(qs[0].q - qNum);
      for (let i = 1; i < qs.length; i++) {
        const dist = Math.abs(qs[i].q - qNum);
        if (dist < bestDist) { best = qs[i]; bestDist = dist; }
      }
      return best;
    }

    function allQuarterTicks() {
      const set = new Set();
      for (const b of BRANCHES) for (const x of b.quarters) set.add(x.q);
      return Array.from(set).sort((a, b) => a - b);
    }

    function makeSvgChart({ series, branchMetricFn = null, height = 185, yFmt = (v) => fmtNum(v, 1), stacked = false }) {
      const W = 640, H = height;
      const padL = 50, padR = 14, padT = 14, padB = 24;
      const plotW = W - padL - padR, plotH = H - padT - padB;
      const fg = cssVar('--muted-foreground', '#888');
      const gridC = cssVar('--border', '#333');
      const markerC = cssVar('--primary', '#3b82f6');
      const pal = palette();

      const useOverlay = overlayBranches && BRANCHES.length > 1 && branchMetricFn !== null;
      const activeB = BRANCHES[activeBranchIdx];
      const qTicks = useOverlay ? allQuarterTicks() : activeB.quarters.map(x => x.q);
      const minQ = qTicks[0] || 1, maxQ = qTicks[qTicks.length - 1] || 120;
      const spanQ = Math.max(1, maxQ - minQ);
      const xAtQ = (qVal) => padL + ((qVal - minQ) / spanQ) * plotW;

      let effSeries = series;
      if (useOverlay) {
        effSeries = BRANCHES.map((b, bi) => ({
          label: bName(b, bi),
          color: pal[bi % pal.length],
          isActive: bi === activeBranchIdx,
          forkQ: (b.branch_meta && b.branch_meta.fork_quarter) || 0,
          pts: b.quarters.map(qd => ({ q: qd.q, v: branchMetricFn(qd) })),
        }));
      } else {
        effSeries = series.map(sr => ({
          label: sr.label,
          color: sr.color,
          isActive: true,
          forkQ: 0,
          pts: activeB.quarters.map((qd, idx) => ({ q: qd.q, v: sr.values[idx] })),
        }));
      }

      let minY = Infinity, maxY = -Infinity;
      if (stacked && !useOverlay) {
        minY = 0;
        for (let i = 0; i < activeB.quarters.length; i++) {
          let s = 0;
          for (const sr of effSeries) s += (sr.pts[i].v || 0);
          if (s > maxY) maxY = s;
        }
      } else {
        for (const sr of effSeries) {
          for (const p of sr.pts) {
            if (p.v !== null && p.v !== undefined && Number.isFinite(p.v)) {
              if (p.v < minY) minY = p.v;
              if (p.v > maxY) maxY = p.v;
            }
          }
        }
      }
      if (!Number.isFinite(minY)) { minY = 0; maxY = 1; }
      if (Math.abs(maxY - minY) < 1e-6) { maxY = minY + 1; }
      const spanY = maxY - minY;
      const yAt = (v) => padT + plotH - ((v - minY) / spanY) * plotH;

      let gridHtml = '';
      for (let g = 0; g <= 3; g++) {
        const val = minY + (spanY * g) / 3;
        const y = yAt(val).toFixed(1);
        gridHtml += `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="${gridC}" stroke-dasharray="3,3" stroke-width="0.8" />`;
        gridHtml += `<text x="${padL - 5}" y="${Number(y) + 3.5}" text-anchor="end" fill="${fg}" font-size="12">${yFmt(val)}</text>`;
      }
      const tickQs = [minQ, Math.round(minQ + spanQ / 3), Math.round(minQ + (2 * spanQ) / 3), maxQ];
      for (const tq of tickQs) {
        const x = xAtQ(tq).toFixed(1);
        gridHtml += `<text x="${x}" y="${H - 5}" text-anchor="middle" fill="${fg}" font-size="12">Q${tq}</text>`;
      }

      let pathsHtml = '';
      if (stacked && !useOverlay) {
        const nPts = activeB.quarters.length;
        const cum = new Array(nPts).fill(0);
        for (const sr of effSeries) {
          const topPts = [], botPts = [];
          for (let i = 0; i < nPts; i++) {
            const qv = sr.pts[i].q;
            const y0 = cum[i];
            const y1 = y0 + (sr.pts[i].v || 0);
            cum[i] = y1;
            topPts.push(`${xAtQ(qv).toFixed(1)},${yAt(y1).toFixed(1)}`);
            botPts.unshift(`${xAtQ(qv).toFixed(1)},${yAt(y0).toFixed(1)}`);
          }
          pathsHtml += `<path d="M ${topPts.join(' L ')} L ${botPts.join(' L ')} Z" fill="${sr.color}" fill-opacity="0.55" stroke="${sr.color}" stroke-width="1.3" />`;
        }
      } else {
        const drawnForks = new Set();
        for (const sr of effSeries) {
          if (useOverlay && sr.forkQ > minQ && !drawnForks.has(sr.forkQ)) {
            drawnForks.add(sr.forkQ);
            const fx = xAtQ(sr.forkQ).toFixed(1);
            pathsHtml += `<line x1="${fx}" y1="${padT}" x2="${fx}" y2="${padT + plotH}" stroke="${fg}" stroke-width="1.1" stroke-dasharray="2,3" />`;
            pathsHtml += `<text x="${Number(fx) + 3}" y="${padT + 11}" fill="${fg}" font-size="12">Fork Y${(sr.forkQ / 4).toFixed(0)}</text>`;
          }
          const dPts = [];
          let curPt = null;
          let bestDist = Infinity;
          for (const p of sr.pts) {
            if (p.v !== null && p.v !== undefined && Number.isFinite(p.v)) {
              dPts.push(`${dPts.length === 0 ? 'M' : 'L'} ${xAtQ(p.q).toFixed(1)} ${yAt(p.v).toFixed(1)}`);
              const dist = Math.abs(p.q - curQ);
              if (dist < bestDist) { bestDist = dist; curPt = p; }
            }
          }
          const sw = sr.isActive ? '2.4' : '1.7';
          const op = (!useOverlay || sr.isActive) ? '1.0' : '0.78';
          pathsHtml += `<path d="${dPts.join(' ')}" fill="none" stroke="${sr.color}" stroke-width="${sw}" stroke-opacity="${op}" />`;
          if (curPt) {
            pathsHtml += `<circle cx="${xAtQ(curPt.q).toFixed(1)}" cy="${yAt(curPt.v).toFixed(1)}" r="${sr.isActive ? 4.0 : 3.0}" fill="${sr.color}" />`;
          }
        }
      }

      const mx = xAtQ(Math.max(minQ, Math.min(maxQ, curQ))).toFixed(1);
      const markerHtml = `<line x1="${mx}" y1="${padT}" x2="${mx}" y2="${padT + plotH}" stroke="${markerC}" stroke-width="1.4" stroke-dasharray="4,2" />`;

      const legendHtml = effSeries.map(sr => {
        let bestP = null, bestD = Infinity;
        for (const p of sr.pts) {
          const d = Math.abs(p.q - curQ);
          if (d < bestD) { bestD = d; bestP = p; }
        }
        const cv = bestP ? bestP.v : null;
        return `<span class="inline-flex items-center gap-1.5 text-xs"><span class="w-2.5 h-2.5 rounded-sm inline-block" style="background:${sr.color}"></span><span class="text-[var(--muted-foreground)]">${sr.label}:</span><span class="font-mono font-medium">${cv !== null && cv !== undefined ? yFmt(cv) : '—'}</span></span>`;
      }).join('');

      return `
        <div class="space-y-1.5">
          <div class="flex flex-wrap items-center gap-x-3 gap-y-1">${legendHtml}</div>
          <svg viewBox="0 0 ${W} ${H}" data-minq="${minQ}" data-maxq="${maxQ}" class="w-full h-auto select-none cursor-crosshair chart-svg">
            ${gridHtml}
            ${pathsHtml}
            ${markerHtml}
          </svg>
        </div>`;
    }

    function hBarList(items, maxVal, fmtFn = (v) => v) {
      const m = Math.max(1e-6, maxVal);
      return items.map(it => {
        const pct = Math.min(100, Math.max(0, (it.value / m) * 100)).toFixed(1);
        return `
          <div class="space-y-1">
            <div class="flex justify-between text-xs">
              <span class="text-[var(--muted-foreground)]">${it.label}</span>
              <span class="font-mono tabular-nums font-medium">${fmtFn(it.value)}${it.sub ? ` <span class="text-[var(--muted-foreground)]">(${it.sub})</span>` : ''}</span>
            </div>
            <div class="w-full h-2.5 rounded-full bg-[var(--secondary)] overflow-hidden">
              <div class="h-full rounded-full" style="width:${pct}%; background:${it.color}"></div>
            </div>
          </div>`;
      }).join('');
    }

    function card(title, bodyHtml, subtitle = '') {
      return `
        <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-3.5 space-y-2.5 min-w-0">
          <div class="flex items-baseline justify-between gap-2">
            <h3 class="text-xs sm:text-sm font-semibold">${title}</h3>
            ${subtitle ? `<span class="text-xs text-[var(--muted-foreground)] font-mono">${subtitle}</span>` : ''}
          </div>
          ${bodyHtml}
        </div>`;
    }

    function renderBranchCompare() {
      const box = document.getElementById('branchCompareBox');
      if (BRANCHES.length <= 1) {
        box.innerHTML = '';
        return;
      }
      const pal = palette();
      const rows = BRANCHES.map((b, bi) => {
        const d = findQ(b, curQ);
        const nm = bName(b, bi);
        const pol = (b.branch_meta && b.branch_meta.policy_desc) || '—';
        const isAct = bi === activeBranchIdx;
        const mon = d.monetary || {};
        const regKeyR = mon.regime || (b.branch_meta && b.branch_meta.monetary_regime) || d.diag.monetary_regime || 'fixed_rate';
        const regStr = REGIME_LABELS[regKeyR] || 'Fixed Rate';
        const tgtVal = mon.target_pct !== undefined ? mon.target_pct : (d.diag.monetary_target_pct || 4.0);
        const regDetail = regKeyR === 'gold_standard'
          ? ` (${fmtNum(mon.gold_cover_pct ?? d.diag.gold_cover_pct ?? 40, 0)}% cov, act ${fmtNum(mon.gold_cover_actual_pct ?? d.diag.gold_cover_actual_pct ?? 0, 1)}%)`
          : (regKeyR !== 'fixed_rate' ? ` (${fmtNum(tgtVal, 1)}%)` : '');
        const gapVal = mon.ngdp_gap_pct !== undefined ? mon.ngdp_gap_pct : (d.diag.ngdp_gap_pct || 0.0);
        const fedVal = mon.policy_rate_pct !== undefined ? mon.policy_rate_pct : (d.diag.policy_rate_pct !== undefined ? d.diag.policy_rate_pct : d.state.fed_rate_pct);
        return `
          <tr data-bidx="${bi}" class="branch-row cursor-pointer border-b border-[var(--border)]/50 ${isAct ? 'bg-[var(--secondary)]/70 font-semibold' : ''}">
            <td class="py-1.5 pr-2 font-sans"><span class="inline-block w-2.5 h-2.5 rounded-full mr-1.5" style="background:${pal[bi % pal.length]}"></span>${nm}</td>
            <td class="py-1.5 px-2 font-sans text-[var(--muted-foreground)] truncate max-w-[200px]" title="${pol}">${regStr}${regDetail}</td>
            <td class="py-1.5 px-2 text-right">${fmtNum(fedVal, 2)}%</td>
            <td class="py-1.5 px-2 text-right">${gapVal >= 0 ? '+' : ''}${fmtNum(gapVal, 1)}%</td>
            <td class="py-1.5 px-2 text-right">${d.pop.total_souls}</td>
            <td class="py-1.5 px-2 text-right">${fmtNum(d.pop.period_life_exp_yrs, 1)}y</td>
            <td class="py-1.5 px-2 text-right">$${fmtNum(d.state.house_price_usd, 0)}</td>
            <td class="py-1.5 px-2 text-right">${fmtNum(d.state.economy_mean_tfp, 4)}</td>
            <td class="py-1.5 pl-2 text-right">${d.diag.bank_failures_cum || 0} / $${fmtNum(d.diag.fdic_deficit_k || 0, 1)}k</td>
          </tr>`;
      }).join('');

      let diffStrip = '';
      if (BRANCHES.length >= 2) {
        const baseB = BRANCHES[0];
        const actB = BRANCHES[activeBranchIdx === 0 ? 1 : activeBranchIdx];
        const dBase = findQ(baseB, curQ);
        const dAct = findQ(actB, curQ);
        const dFed = (dAct.diag.policy_rate_pct ?? dAct.state.fed_rate_pct) - (dBase.diag.policy_rate_pct ?? dBase.state.fed_rate_pct);
        const dGap = (dAct.diag.ngdp_gap_pct ?? 0) - (dBase.diag.ngdp_gap_pct ?? 0);
        const dTfp = dAct.state.economy_mean_tfp - dBase.state.economy_mean_tfp;
        const dSouls = dAct.pop.total_souls - dBase.pop.total_souls;
        const dLe = dAct.pop.period_life_exp_yrs - dBase.pop.period_life_exp_yrs;
        const dFails = (dAct.diag.bank_failures_cum || 0) - (dBase.diag.bank_failures_cum || 0);
        const dFisc = (dAct.diag.effective_fisc_scale ?? 1.0) - (dBase.diag.effective_fisc_scale ?? 1.0);
        const actSc = dAct.diag.spending_coupling !== undefined ? dAct.diag.spending_coupling : ((actB.branch_meta && actB.branch_meta.spending_coupling !== undefined) ? actB.branch_meta.spending_coupling : 1.0);
        const baseSc = dBase.diag.spending_coupling !== undefined ? dBase.diag.spending_coupling : ((baseB.branch_meta && baseB.branch_meta.spending_coupling !== undefined) ? baseB.branch_meta.spending_coupling : 1.0);
        const sgn = (v, d = 1) => `${v >= 0 ? '+' : ''}${fmtNum(v, d)}`;
        const actGold = ((dAct.monetary && dAct.monetary.regime) || dAct.diag.monetary_regime) === 'gold_standard';
        const baseGold = ((dBase.monetary && dBase.monetary.regime) || dBase.diag.monetary_regime) === 'gold_standard';
        const actRealDemo = Boolean((dAct.diag && dAct.diag.realistic_init_demographics) || (actB.branch_meta && actB.branch_meta.realistic_init_demographics));
        const baseRealDemo = Boolean((dBase.diag && dBase.diag.realistic_init_demographics) || (baseB.branch_meta && baseB.branch_meta.realistic_init_demographics));
        const actSp = (dAct.diag && dAct.diag.staple_pantry_mult !== undefined) ? dAct.diag.staple_pantry_mult : ((actB.branch_meta && actB.branch_meta.staple_pantry_mult !== undefined) ? actB.branch_meta.staple_pantry_mult : 2.0);
        const baseSp = (dBase.diag && dBase.diag.staple_pantry_mult !== undefined) ? dBase.diag.staple_pantry_mult : ((baseB.branch_meta && baseB.branch_meta.staple_pantry_mult !== undefined) ? baseB.branch_meta.staple_pantry_mult : 2.0);
        const actFe = Boolean((dAct.diag && dAct.diag.food_price_extrapolation) || (actB.branch_meta && actB.branch_meta.food_price_extrapolation));
        const baseFe = Boolean((dBase.diag && dBase.diag.food_price_extrapolation) || (baseB.branch_meta && baseB.branch_meta.food_price_extrapolation));
        const actTp = (dAct.diag && dAct.diag.tax_progressivity !== undefined) ? dAct.diag.tax_progressivity : ((actB.branch_meta && actB.branch_meta.tax_progressivity !== undefined) ? actB.branch_meta.tax_progressivity : 1.0);
        const baseTp = (dBase.diag && dBase.diag.tax_progressivity !== undefined) ? dBase.diag.tax_progressivity : ((baseB.branch_meta && baseB.branch_meta.tax_progressivity !== undefined) ? baseB.branch_meta.tax_progressivity : 1.0);
        const actRdLeg = Boolean((dAct.diag && dAct.diag.rd_divide_by_capital !== undefined) ? dAct.diag.rd_divide_by_capital : (actB.branch_meta && actB.branch_meta.rd_divide_by_capital));
        const baseRdLeg = Boolean((dBase.diag && dBase.diag.rd_divide_by_capital !== undefined) ? dBase.diag.rd_divide_by_capital : (baseB.branch_meta && baseB.branch_meta.rd_divide_by_capital));
        const actRdSpd = (dAct.diag && dAct.diag.rd_speed_mult !== undefined) ? Number(dAct.diag.rd_speed_mult) : ((actB.branch_meta && actB.branch_meta.rd_speed_mult !== undefined) ? Number(actB.branch_meta.rd_speed_mult) : 1.0);
        const baseRdSpd = (dBase.diag && dBase.diag.rd_speed_mult !== undefined) ? Number(dBase.diag.rd_speed_mult) : ((baseB.branch_meta && baseB.branch_meta.rd_speed_mult !== undefined) ? Number(baseB.branch_meta.rd_speed_mult) : 1.0);
        const actBea = (dAct.diag && dAct.diag.use_bea_depreciation !== undefined) ? Boolean(dAct.diag.use_bea_depreciation) : ((actB.branch_meta && actB.branch_meta.use_bea_depreciation !== undefined) ? Boolean(actB.branch_meta.use_bea_depreciation) : true);
        const baseBea = (dBase.diag && dBase.diag.use_bea_depreciation !== undefined) ? Boolean(dBase.diag.use_bea_depreciation) : ((baseB.branch_meta && baseB.branch_meta.use_bea_depreciation !== undefined) ? Boolean(baseB.branch_meta.use_bea_depreciation) : true);
        const actFut = (dAct.diag && dAct.diag.enable_grain_futures !== undefined) ? Boolean(dAct.diag.enable_grain_futures) : ((actB.branch_meta && actB.branch_meta.enable_grain_futures !== undefined) ? Boolean(actB.branch_meta.enable_grain_futures) : true);
        const baseFut = (dBase.diag && dBase.diag.enable_grain_futures !== undefined) ? Boolean(dBase.diag.enable_grain_futures) : ((baseB.branch_meta && baseB.branch_meta.enable_grain_futures !== undefined) ? Boolean(baseB.branch_meta.enable_grain_futures) : true);
        const actDeepFut = (dAct.diag && dAct.diag.enable_deep_futures !== undefined) ? Boolean(dAct.diag.enable_deep_futures) : ((actB.branch_meta && actB.branch_meta.enable_deep_futures !== undefined) ? Boolean(actB.branch_meta.enable_deep_futures) : true);
        const baseDeepFut = (dBase.diag && dBase.diag.enable_deep_futures !== undefined) ? Boolean(dBase.diag.enable_deep_futures) : ((baseB.branch_meta && baseB.branch_meta.enable_deep_futures !== undefined) ? Boolean(baseB.branch_meta.enable_deep_futures) : true);
        const actMa = (dAct.diag && dAct.diag.enable_going_concern_ma !== undefined) ? Boolean(dAct.diag.enable_going_concern_ma) : ((actB.branch_meta && actB.branch_meta.enable_going_concern_ma !== undefined) ? Boolean(actB.branch_meta.enable_going_concern_ma) : true);
        const baseMa = (dBase.diag && dBase.diag.enable_going_concern_ma !== undefined) ? Boolean(dBase.diag.enable_going_concern_ma) : ((baseB.branch_meta && baseB.branch_meta.enable_going_concern_ma !== undefined) ? Boolean(baseB.branch_meta.enable_going_concern_ma) : true);
        const actDynB = (dAct.diag && dAct.diag.enable_dynamic_banking !== undefined) ? Boolean(dAct.diag.enable_dynamic_banking) : ((actB.branch_meta && actB.branch_meta.enable_dynamic_banking !== undefined) ? Boolean(actB.branch_meta.enable_dynamic_banking) : true);
        const baseDynB = (dBase.diag && dBase.diag.enable_dynamic_banking !== undefined) ? Boolean(dBase.diag.enable_dynamic_banking) : ((baseB.branch_meta && baseB.branch_meta.enable_dynamic_banking !== undefined) ? Boolean(baseB.branch_meta.enable_dynamic_banking) : true);
        const actSch = (dAct.diag && dAct.diag.enable_smooth_fiscal_school !== undefined) ? Boolean(dAct.diag.enable_smooth_fiscal_school) : ((actB.branch_meta && actB.branch_meta.enable_smooth_fiscal_school !== undefined) ? Boolean(actB.branch_meta.enable_smooth_fiscal_school) : true);
        const baseSch = (dBase.diag && dBase.diag.enable_smooth_fiscal_school !== undefined) ? Boolean(dBase.diag.enable_smooth_fiscal_school) : ((baseB.branch_meta && baseB.branch_meta.enable_smooth_fiscal_school !== undefined) ? Boolean(baseB.branch_meta.enable_smooth_fiscal_school) : true);
        const actGig = (dAct.diag && dAct.diag.enable_gig_clearing !== undefined) ? Boolean(dAct.diag.enable_gig_clearing) : ((actB.branch_meta && actB.branch_meta.enable_gig_clearing !== undefined) ? Boolean(actB.branch_meta.enable_gig_clearing) : true);
        const baseGig = (dBase.diag && dBase.diag.enable_gig_clearing !== undefined) ? Boolean(dBase.diag.enable_gig_clearing) : ((baseB.branch_meta && baseB.branch_meta.enable_gig_clearing !== undefined) ? Boolean(baseB.branch_meta.enable_gig_clearing) : true);
        const actOrg = (dAct.diag && dAct.diag.enable_organic_dynamics !== undefined) ? Boolean(dAct.diag.enable_organic_dynamics) : ((actB.branch_meta && actB.branch_meta.enable_organic_dynamics !== undefined) ? Boolean(actB.branch_meta.enable_organic_dynamics) : true);
        const baseOrg = (dBase.diag && dBase.diag.enable_organic_dynamics !== undefined) ? Boolean(dBase.diag.enable_organic_dynamics) : ((baseB.branch_meta && baseB.branch_meta.enable_organic_dynamics !== undefined) ? Boolean(baseB.branch_meta.enable_organic_dynamics) : true);
        const actAd0 = (dAct.diag && dAct.diag.init_adults) || (actB.branch_meta && actB.branch_meta.init_adults) || 1000;
        const baseAd0 = (dBase.diag && dBase.diag.init_adults) || (baseB.branch_meta && baseB.branch_meta.init_adults) || 1000;
        const actLiv = (dAct.diag && dAct.diag.enable_v60_livestock !== undefined) ? Boolean(dAct.diag.enable_v60_livestock) : ((actB.branch_meta && actB.branch_meta.enable_v60_livestock !== undefined) ? Boolean(actB.branch_meta.enable_v60_livestock) : true);
        const baseLiv = (dBase.diag && dBase.diag.enable_v60_livestock !== undefined) ? Boolean(dBase.diag.enable_v60_livestock) : ((baseB.branch_meta && baseB.branch_meta.enable_v60_livestock !== undefined) ? Boolean(baseB.branch_meta.enable_v60_livestock) : true);
        const actHeir = (dAct.diag && dAct.diag.enable_v60_heirloom !== undefined) ? Boolean(dAct.diag.enable_v60_heirloom) : ((actB.branch_meta && actB.branch_meta.enable_v60_heirloom !== undefined) ? Boolean(actB.branch_meta.enable_v60_heirloom) : true);
        const baseHeir = (dBase.diag && dBase.diag.enable_v60_heirloom !== undefined) ? Boolean(dBase.diag.enable_v60_heirloom) : ((baseB.branch_meta && baseB.branch_meta.enable_v60_heirloom !== undefined) ? Boolean(baseB.branch_meta.enable_v60_heirloom) : true);
        const actCold = (dAct.diag && dAct.diag.enable_v60_cold_chain !== undefined) ? Boolean(dAct.diag.enable_v60_cold_chain) : ((actB.branch_meta && actB.branch_meta.enable_v60_cold_chain !== undefined) ? Boolean(actB.branch_meta.enable_v60_cold_chain) : true);
        const baseCold = (dBase.diag && dBase.diag.enable_v60_cold_chain !== undefined) ? Boolean(dBase.diag.enable_v60_cold_chain) : ((baseB.branch_meta && baseB.branch_meta.enable_v60_cold_chain !== undefined) ? Boolean(baseB.branch_meta.enable_v60_cold_chain) : true);
        const actSoc = (dAct.diag && dAct.diag.enable_v60_social_forage !== undefined) ? Boolean(dAct.diag.enable_v60_social_forage) : ((actB.branch_meta && actB.branch_meta.enable_v60_social_forage !== undefined) ? Boolean(actB.branch_meta.enable_v60_social_forage) : true);
        const baseSoc = (dBase.diag && dBase.diag.enable_v60_social_forage !== undefined) ? Boolean(dBase.diag.enable_v60_social_forage) : ((baseB.branch_meta && baseB.branch_meta.enable_v60_social_forage !== undefined) ? Boolean(baseB.branch_meta.enable_v60_social_forage) : true);
        const actRel = Boolean((dAct.diag && dAct.diag.enable_targeted_food_relief !== undefined) ? dAct.diag.enable_targeted_food_relief : (actB.branch_meta && actB.branch_meta.enable_targeted_food_relief));
        const baseRel = Boolean((dBase.diag && dBase.diag.enable_targeted_food_relief !== undefined) ? dBase.diag.enable_targeted_food_relief : (baseB.branch_meta && baseB.branch_meta.enable_targeted_food_relief));
        const actRentEv = Boolean((dAct.diag && dAct.diag.enable_rent_tax_evasion !== undefined) ? dAct.diag.enable_rent_tax_evasion : (actB.branch_meta && actB.branch_meta.enable_rent_tax_evasion));
        const baseRentEv = Boolean((dBase.diag && dBase.diag.enable_rent_tax_evasion !== undefined) ? dBase.diag.enable_rent_tax_evasion : (baseB.branch_meta && baseB.branch_meta.enable_rent_tax_evasion));
        const actVis = (dAct.diag && dAct.diag.enable_realistic_visibility !== undefined) ? Boolean(dAct.diag.enable_realistic_visibility) : ((actB.branch_meta && actB.branch_meta.enable_realistic_visibility !== undefined) ? Boolean(actB.branch_meta.enable_realistic_visibility) : true);
        const baseVis = (dBase.diag && dBase.diag.enable_realistic_visibility !== undefined) ? Boolean(dBase.diag.enable_realistic_visibility) : ((baseB.branch_meta && baseB.branch_meta.enable_realistic_visibility !== undefined) ? Boolean(baseB.branch_meta.enable_realistic_visibility) : true);
        const actAud = Boolean((dAct.diag && dAct.diag.enable_bank_audits !== undefined) ? dAct.diag.enable_bank_audits : (actB.branch_meta && actB.branch_meta.enable_bank_audits));
        const baseAud = Boolean((dBase.diag && dBase.diag.enable_bank_audits !== undefined) ? dBase.diag.enable_bank_audits : (baseB.branch_meta && baseB.branch_meta.enable_bank_audits));
        const actSts = Boolean((dAct.diag && dAct.diag.enable_mkt_stats_bureau !== undefined) ? dAct.diag.enable_mkt_stats_bureau : (actB.branch_meta && actB.branch_meta.enable_mkt_stats_bureau));
        const baseSts = Boolean((dBase.diag && dBase.diag.enable_mkt_stats_bureau !== undefined) ? dBase.diag.enable_mkt_stats_bureau : (baseB.branch_meta && baseB.branch_meta.enable_mkt_stats_bureau));
        const actSurv = (dAct.diag && dAct.diag.enable_active_survival !== undefined) ? Boolean(dAct.diag.enable_active_survival) : ((actB.branch_meta && actB.branch_meta.enable_active_survival !== undefined) ? Boolean(actB.branch_meta.enable_active_survival) : true);
        const baseSurv = (dBase.diag && dBase.diag.enable_active_survival !== undefined) ? Boolean(dBase.diag.enable_active_survival) : ((baseB.branch_meta && baseB.branch_meta.enable_active_survival !== undefined) ? Boolean(baseB.branch_meta.enable_active_survival) : true);
        const actRiot = (dAct.diag && dAct.diag.enable_food_riots !== undefined) ? Boolean(dAct.diag.enable_food_riots) : ((actB.branch_meta && actB.branch_meta.enable_food_riots !== undefined) ? Boolean(actB.branch_meta.enable_food_riots) : true);
        const baseRiot = (dBase.diag && dBase.diag.enable_food_riots !== undefined) ? Boolean(dBase.diag.enable_food_riots) : ((baseB.branch_meta && baseB.branch_meta.enable_food_riots !== undefined) ? Boolean(baseB.branch_meta.enable_food_riots) : true);
        const actEras = (dAct.diag && dAct.diag.enable_historical_eras !== undefined) ? Boolean(dAct.diag.enable_historical_eras) : ((actB.branch_meta && actB.branch_meta.enable_historical_eras !== undefined) ? Boolean(actB.branch_meta.enable_historical_eras) : true);
        const baseEras = (dBase.diag && dBase.diag.enable_historical_eras !== undefined) ? Boolean(dBase.diag.enable_historical_eras) : ((baseB.branch_meta && baseB.branch_meta.enable_historical_eras !== undefined) ? Boolean(baseB.branch_meta.enable_historical_eras) : true);
        const actSpecB = (dAct.diag && dAct.diag.enable_speculator_banks !== undefined) ? Boolean(dAct.diag.enable_speculator_banks) : ((actB.branch_meta && actB.branch_meta.enable_speculator_banks !== undefined) ? Boolean(actB.branch_meta.enable_speculator_banks) : true);
        const baseSpecB = (dBase.diag && dBase.diag.enable_speculator_banks !== undefined) ? Boolean(dBase.diag.enable_speculator_banks) : ((baseB.branch_meta && baseB.branch_meta.enable_speculator_banks !== undefined) ? Boolean(baseB.branch_meta.enable_speculator_banks) : true);
        const actUsury = (dAct.diag && dAct.diag.usury_cap_pct !== undefined) ? Number(dAct.diag.usury_cap_pct) : ((actB.branch_meta && actB.branch_meta.usury_cap_pct !== undefined) ? Number(actB.branch_meta.usury_cap_pct) : 36.0);
        const baseUsury = (dBase.diag && dBase.diag.usury_cap_pct !== undefined) ? Number(dBase.diag.usury_cap_pct) : ((baseB.branch_meta && baseB.branch_meta.usury_cap_pct !== undefined) ? Number(baseB.branch_meta.usury_cap_pct) : 36.0);
        const actCrim = (dAct.diag && dAct.diag.enable_criminal_record !== undefined) ? Boolean(dAct.diag.enable_criminal_record) : ((actB.branch_meta && actB.branch_meta.enable_criminal_record !== undefined) ? Boolean(actB.branch_meta.enable_criminal_record) : true);
        const baseCrim = (dBase.diag && dBase.diag.enable_criminal_record !== undefined) ? Boolean(dBase.diag.enable_criminal_record) : ((baseB.branch_meta && baseB.branch_meta.enable_criminal_record !== undefined) ? Boolean(baseB.branch_meta.enable_criminal_record) : true);
        const rDiffParts = [];
        if (actRdLeg !== baseRdLeg) rDiffParts.push(`R&D ${actRdLeg ? 'Legacy/K' : 'Non-Rival'}`);
        if (Math.abs(actRdSpd - baseRdSpd) > 1e-6) rDiffParts.push(`R&D Speed ${fmtNum(actRdSpd, 2)}× vs ${fmtNum(baseRdSpd, 2)}×`);
        if (actBea !== baseBea) rDiffParts.push(`BEA ${actBea ? 'ON' : 'OFF'}`);
        if (actFut !== baseFut) rDiffParts.push(`Futures ${actFut ? 'ON' : 'OFF'}`);
        if (actDeepFut !== baseDeepFut) rDiffParts.push(`DeepFut ${actDeepFut ? 'ON' : 'Stage1'}`);
        if (actMa !== baseMa) rDiffParts.push(`M&A ${actMa ? 'ON' : 'OFF'}`);
        if (actDynB !== baseDynB) rDiffParts.push(`DynBanks ${actDynB ? 'ON' : 'OFF'}`);
        if (actSch !== baseSch) rDiffParts.push(`SchoolFisc ${actSch ? 'ON' : 'OFF'}`);
        if (actGig !== baseGig) rDiffParts.push(`GigClear ${actGig ? 'ON' : 'OFF'}`);
        if (actOrg !== baseOrg) rDiffParts.push(`Organic ${actOrg ? 'ON' : 'OFF'}`);
        if (actLiv !== baseLiv) rDiffParts.push(`Livestock ${actLiv ? 'ON' : 'OFF'}`);
        if (actHeir !== baseHeir) rDiffParts.push(`Heirloom ${actHeir ? 'ON' : 'OFF'}`);
        if (actCold !== baseCold) rDiffParts.push(`ColdChain ${actCold ? 'ON' : 'OFF'}`);
        if (actSoc !== baseSoc) rDiffParts.push(`KinForageFFW ${actSoc ? 'ON' : 'OFF'}`);
        if (actRel !== baseRel) rDiffParts.push(`FoodRelief ${actRel ? 'ON' : 'OFF'}`);
        if (actRentEv !== baseRentEv) rDiffParts.push(`RentCheat ${actRentEv ? 'ON' : 'OFF'}`);
        if (actVis !== baseVis) rDiffParts.push(`Visibility ${actVis ? 'Realistic' : 'Omniscient'}`);
        if (actAud !== baseAud) rDiffParts.push(`BankAudits ${actAud ? 'ON' : 'OFF'}`);
        if (actSts !== baseSts) rDiffParts.push(`StatsBureau ${actSts ? 'ON' : 'OFF'}`);
        if (actSurv !== baseSurv) rDiffParts.push(`ActiveSurv ${actSurv ? 'ON' : 'OFF'}`);
        if (actRiot !== baseRiot) rDiffParts.push(`FoodRiots ${actRiot ? 'ON' : 'OFF'}`);
        if (actEras !== baseEras) rDiffParts.push(`HistEras ${actEras ? 'ON' : 'OFF'}`);
        if (actSpecB !== baseSpecB) rDiffParts.push(`SpecBanks ${actSpecB ? 'ON' : 'OFF'}`);
        if (Math.abs(actUsury - baseUsury) > 1e-6) rDiffParts.push(`UsuryCap ${fmtNum(actUsury, 0)}% vs ${fmtNum(baseUsury, 0)}%`);
        if (actCrim !== baseCrim) rDiffParts.push(`CrimRec ${actCrim ? 'ON' : 'OFF'}`);
        if (actAd0 !== baseAd0) rDiffParts.push(`InitAdults ${actAd0} vs ${baseAd0}`);
        const realismDiffBit = rDiffParts.length ? `<span>Realism: ${rDiffParts.join(' • ')}</span>` : '';
        const actQ5Q1 = (dAct.diag && dAct.diag.tax_q5_minus_q1_pp !== undefined) ? dAct.diag.tax_q5_minus_q1_pp : ((dAct.debt && dAct.debt.tax_q5_minus_q1_pp) || 0);
        const baseQ5Q1 = (dBase.diag && dBase.diag.tax_q5_minus_q1_pp !== undefined) ? dBase.diag.tax_q5_minus_q1_pp : ((dBase.debt && dBase.debt.tax_q5_minus_q1_pp) || 0);
        const tpDiffBit = (Math.abs(actTp - baseTp) > 1e-6 || Math.abs(actQ5Q1 - baseQ5Q1) > 0.05)
          ? `<span>TaxProg ${fmtNum(actTp, 2)} vs ${fmtNum(baseTp, 2)} (Q5−Q1 ${sgn(actQ5Q1, 1)}pp vs ${sgn(baseQ5Q1, 1)}pp)</span>`
          : '';
        const actMeanSp = (dAct.food && dAct.food.mean_pantry_staple_u !== undefined) ? dAct.food.mean_pantry_staple_u : ((dAct.diag && dAct.diag.mean_pantry_staple_u) || 0);
        const baseMeanSp = (dBase.food && dBase.food.mean_pantry_staple_u !== undefined) ? dBase.food.mean_pantry_staple_u : ((dBase.diag && dBase.diag.mean_pantry_staple_u) || 0);
        const dMeanSp = actMeanSp - baseMeanSp;
        const actEssGdp = (dAct.purchasing_power && dAct.purchasing_power.real_gdp_essentials_pa) ?? (dAct.diag && dAct.diag.real_gdp_essentials_pa) ?? 0;
        const baseEssGdp = (dBase.purchasing_power && dBase.purchasing_power.real_gdp_essentials_pa) ?? (dBase.diag && dBase.diag.real_gdp_essentials_pa) ?? 0;
        const dEssGdp = actEssGdp - baseEssGdp;
        const demoDiffBit = (actRealDemo !== baseRealDemo)
          ? `<span>PopInit ${actRealDemo ? 'Realistic(t=0)' : 'Legacy(t=0)'} vs ${baseRealDemo ? 'Realistic(t=0)' : 'Legacy(t=0)'}</span>`
          : '';
        const pantryDiffBit = (Math.abs(actSp - baseSp) > 1e-6 || actFe !== baseFe)
          ? `<span>Pantry ${fmtNum(actSp, 1)}× vs ${fmtNum(baseSp, 1)}× (ΔStaple/ad ${sgn(dMeanSp, 2)}u${actFe !== baseFe ? `, Extrap1q ${actFe ? 'ON' : 'OFF'} vs ${baseFe ? 'ON' : 'OFF'}` : ''})</span>`
          : '';
        const essDiffBit = (actEssGdp > 0 || baseEssGdp > 0)
          ? `<span>ΔRealGDP(Food+Home) ${dEssGdp >= 0 ? '+$' : '-$'}${fmtNum(Math.abs(dEssGdp), 0)}/ad</span>`
          : '';
        const scDiffBit = (Math.abs(actSc - baseSc) > 1e-6 || Math.abs(dFisc) > 1e-4)
          ? `<span>Coupling ${fmtNum(actSc, 2)}× vs ${fmtNum(baseSc, 2)}× (ΔFisc ${sgn(dFisc, 3)})</span>`
          : '';
        const goldDiffBits = (actGold || baseGold)
          ? `<span>GoldCov ${fmtNum(dAct.diag.gold_cover_actual_pct || 0, 1)}%</span>
             <span>Vault ${fmtNum(dAct.diag.fed_gold_oz || 0, 0)}oz</span>
             <span>Hoard ${fmtNum(dAct.diag.hh_gold_coin_oz || 0, 0)}oz</span>
             <span>SuspQ ${dAct.diag.gold_convertibility_suspended_qtrs || 0}</span>`
          : '';
        diffStrip = `<div class="text-xs font-mono bg-[var(--secondary)]/60 rounded-lg px-2.5 py-1.5 flex flex-wrap gap-x-4 gap-y-1">
          <span class="font-sans font-semibold">Diff (${bName(actB, activeBranchIdx === 0 ? 1 : activeBranchIdx)} − ${bName(baseB, 0)}):</span>
          <span>ΔFed ${sgn(dFed, 2)}pp</span>
          <span>ΔNGDP Gap ${sgn(dGap, 1)}pp</span>
          <span>ΔTFP ${sgn(dTfp, 4)}</span>
          <span>ΔSouls ${sgn(dSouls, 0)}</span>
          <span>ΔLifeExp ${sgn(dLe, 1)}y</span>
          <span>ΔBankFails ${sgn(dFails, 0)}</span>
          ${essDiffBit}
          ${tpDiffBit}
          ${realismDiffBit}
          ${demoDiffBit}
          ${pantryDiffBit}
          ${scDiffBit}
          ${goldDiffBits}
        </div>`;
      }

      box.innerHTML = card(
        `Multi-Branch Counterfactual Comparison at Q${curQ} (Year ${fmtNum(curQ / 4, 2)})`,
        `${diffStrip}<div class="overflow-x-auto">
          <table class="w-full text-xs text-left border-collapse font-mono tabular-nums">
            <thead>
              <tr class="border-b border-[var(--border)] text-[var(--muted-foreground)] font-sans">
                <th class="py-1.5 pr-2">Branch</th>
                <th class="py-1.5 px-2">Monetary Regime</th>
                <th class="py-1.5 px-2 text-right">Fed%</th>
                <th class="py-1.5 px-2 text-right">NGDP Gap</th>
                <th class="py-1.5 px-2 text-right">Souls</th>
                <th class="py-1.5 px-2 text-right">LifeExp</th>
                <th class="py-1.5 px-2 text-right">House$</th>
                <th class="py-1.5 px-2 text-right">Mean TFP</th>
                <th class="py-1.5 pl-2 text-right">BankFails / FDIC Def</th>
              </tr>
            </thead>
            <tbody>${rows}</tbody>
          </table>
        </div>`,
        'Click any row to inspect micro-tables'
      );
      document.querySelectorAll('.branch-row').forEach(tr => {
        tr.addEventListener('click', () => {
          activeBranchIdx = Number(tr.dataset.bidx);
          renderAll();
        });
      });
    }

    function renderKpis(d) {
      const fails = d.diag.bank_failures_cum || 0;
      const fdicFund = d.diag.fdic_fund_k !== undefined ? d.diag.fdic_fund_k : 0;
      const fdicDef = d.diag.fdic_deficit_k || 0;
      const mon = d.monetary || {};
      const regKey = mon.regime || d.diag.monetary_regime || 'fixed_rate';
      const regLbl = REGIME_LABELS[regKey] || regKey;
      const polRate = mon.policy_rate_pct !== undefined ? mon.policy_rate_pct : (d.diag.policy_rate_pct !== undefined ? d.diag.policy_rate_pct : d.state.fed_rate_pct);
      const ngdpGap = mon.ngdp_gap_pct !== undefined ? mon.ngdp_gap_pct : (d.diag.ngdp_gap_pct || 0);
      const ngdpYoy = mon.ngdp_yoy_pct !== undefined ? mon.ngdp_yoy_pct : (d.diag.ngdp_yoy_pct || 0);
      const iorLbl = (mon.pay_ior || d.diag.pay_ior) ? ((mon.sterilize_ior || d.diag.sterilize_ior) ? 'IOR Steril.' : 'IOR On') : 'IOR Off';
      const goldSub = regKey === 'gold_standard'
        ? `Cov ${fmtNum(mon.gold_cover_actual_pct ?? d.diag.gold_cover_actual_pct ?? 0, 1)}%/${fmtNum(mon.gold_cover_pct ?? d.diag.gold_cover_pct ?? 40, 0)}% | Vault ${fmtNum(mon.fed_gold_oz ?? d.diag.fed_gold_oz ?? 0, 0)}oz | Hoard ${fmtNum(mon.hh_gold_coin_oz ?? d.diag.hh_gold_coin_oz ?? 0, 0)}oz | Mine ${fmtNum(mon.gold_mining_gdp_pct ?? d.diag.gold_mining_gdp_pct ?? 0, 2)}% GDP | Susp ${mon.gold_convertibility_suspended_qtrs ?? d.diag.gold_convertibility_suspended_qtrs ?? 0}q`
        : `NGDP ${ngdpGap >= 0 ? '+' : ''}${fmtNum(ngdpGap, 1)}% (${fmtNum(ngdpYoy, 1)}% YoY) | ${iorLbl}`;
      const pp = d.purchasing_power || d.diag || {};
      const essGdp = pp.real_gdp_essentials_pa ?? d.diag.real_gdp_essentials_pa ?? 0;
      const essInc = pp.real_inc_essentials_pa ?? d.diag.real_inc_essentials_pa ?? 0;
      const stFoodU = pp.gdp_in_staple_food_pa ?? d.diag.gdp_in_staple_food_pa ?? 0;
      const homesPa = pp.gdp_in_homes_pa ?? d.diag.gdp_in_homes_pa ?? 0;
      const rentYrsPa = pp.gdp_in_rent_yrs_pa ?? d.diag.gdp_in_rent_yrs_pa ?? 0;
      const kpis = [
        { label: `Monetary: ${regLbl}`, val: `${fmtNum(polRate, 2)}% Fed`, sub: goldSub },
        { label: 'Real GDP / Inc (Food+Home)', val: `$${fmtNum(essGdp, 0)} / $${fmtNum(essInc, 0)}`, sub: `Staple ${fmtNum(stFoodU, 1)}u | ${fmtNum(homesPa, 2)} homes | ${fmtNum(rentYrsPa, 1)} rent-yr` },
        { label: 'Total Population', val: `${d.pop.total_souls.toLocaleString()}`, sub: `${d.pop.adults} adults + ${d.pop.kids} kids` },
        { label: 'Life Expectancy (e18)', val: `${fmtNum(d.pop.period_life_exp_yrs, 1)} yrs`, sub: `MedTFP ${fmtNum(d.state.med_frontier_tfp, 3)} | MedCov ${fmtNum(d.diag.med_coverage_pct || 100, 0)}%` },
        { label: 'Cultivated Land & Food', val: `${fmtNum(d.food.cultivated_land, 1)} p`, sub: `q_marg=${fmtNum(d.food.marginal_soil_q, 3)} | Staple $${fmtNum(pp.staple_food_price_usd ?? d.food.avg_price_usd, 2)}` },
        { label: 'House Price / Rent', val: `$${fmtNum(d.state.house_price_usd, 0)}`, sub: `Rent $${fmtNum(d.diag.market_rent_usd, 2)}/q | Own ${d.diag.homeownership_pct}%` },
        { label: 'MACHINERY ROI & TFP', val: `${fmtNum(d.sectors.MACHINERY.mean_roi_pct, 1)}%`, sub: `TFP ${fmtNum(d.state.economy_mean_tfp, 4)} (${d.diag.rd_active_firms} R&D firms)` },
        { label: 'Banks & FDIC Fund', val: `${fails} fails`, sub: fdicDef > 0 ? `FDIC Deficit -$${fmtNum(fdicDef, 1)}k` : `FDIC Fund $${fmtNum(fdicFund, 1)}k | CAR ${fmtNum(d.state.bank_car_pct, 1)}%` },
      ];
      document.getElementById('kpiGrid').innerHTML = kpis.map(k => `
        <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-2.5 sm:p-3 min-w-0">
          <div class="text-xs text-[var(--muted-foreground)] truncate">${k.label}</div>
          <div class="text-sm sm:text-base font-semibold font-mono tabular-nums mt-0.5">${k.val}</div>
          <div class="text-xs text-[var(--muted-foreground)] truncate mt-0.5">${k.sub}</div>
        </div>`).join('');
    }

    function bindChartClicks() {
      document.querySelectorAll('.chart-svg').forEach(svg => {
        svg.addEventListener('click', (ev) => {
          const rect = svg.getBoundingClientRect();
          const minQ = Number(svg.dataset.minq || 1);
          const maxQ = Number(svg.dataset.maxq || 120);
          const relX = ((ev.clientX - rect.left) / Math.max(1, rect.width)) * 640;
          const frac = Math.min(1, Math.max(0, (relX - 50) / (640 - 50 - 14)));
          curQ = Math.max(minQ, Math.min(maxQ, Math.round(minQ + frac * (maxQ - minQ))));
          document.getElementById('qSlider').value = curQ;
          renderAll();
        });
      });
    }

    function renderTabContent(activeB, d) {
      const Q = activeB.quarters;
      const [c1, c2, c3, c4, c5, c6] = palette();
      const el = document.getElementById('tabContent');

      if (activeTab === 'overview') {
        const ppVal = (row, k) => ((row.purchasing_power && row.purchasing_power[k] !== undefined) ? row.purchasing_power[k] : (row.diag && row.diag[k] !== undefined ? row.diag[k] : 0));
        const ppStripHtml = `
          <div class="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs font-mono tabular-nums">
            <div class="rounded-lg bg-[var(--secondary)]/70 border border-[var(--border)] px-2.5 py-1.5">
              <div class="font-sans text-[11px] text-[var(--muted-foreground)]">Nominal GDP / Inc</div>
              <div class="font-semibold">$${fmtNum(ppVal(d, 'nom_gdp_per_adult_usd'), 0)} / $${fmtNum(ppVal(d, 'nom_inc_per_adult_usd'), 0)}</div>
            </div>
            <div class="rounded-lg bg-[var(--secondary)]/70 border border-[var(--border)] px-2.5 py-1.5">
              <div class="font-sans text-[11px] text-[var(--muted-foreground)]">CPI-Real GDP / Inc</div>
              <div class="font-semibold">$${fmtNum(ppVal(d, 'cpi_real_gdp_per_adult_usd'), 0)} / $${fmtNum(ppVal(d, 'cpi_real_inc_per_adult_usd'), 0)}</div>
            </div>
            <div class="rounded-lg bg-[var(--secondary)]/70 border border-[var(--border)] px-2.5 py-1.5">
              <div class="font-sans text-[11px] text-[var(--muted-foreground)]">50/50 Food+Home Real</div>
              <div class="font-semibold">$${fmtNum(ppVal(d, 'real_gdp_essentials_pa'), 0)} / $${fmtNum(ppVal(d, 'real_inc_essentials_pa'), 0)}</div>
            </div>
            <div class="rounded-lg bg-[var(--secondary)]/70 border border-[var(--border)] px-2.5 py-1.5">
              <div class="font-sans text-[11px] text-[var(--muted-foreground)]">50/50 Food+Rent Real</div>
              <div class="font-semibold">$${fmtNum(ppVal(d, 'real_gdp_essentials_rent_pa'), 0)} / $${fmtNum(ppVal(d, 'real_inc_essentials_rent_pa'), 0)}</div>
            </div>
          </div>`;
        const physPpBody = `
          <div class="space-y-2.5">
            ${makeSvgChart({
              height: 125,
              series: [
                { label: 'GDP in Staple Food (u/ad)', values: Q.map(x => ppVal(x, 'gdp_in_staple_food_pa')), color: c2 },
                { label: 'HH Income in Staple Food (u/ad)', values: Q.map(x => ppVal(x, 'inc_in_staple_food_pa')), color: c1 }
              ],
              branchMetricFn: x => ppVal(x, 'gdp_in_staple_food_pa'),
              yFmt: v => fmtNum(v, 1) + 'u'
            })}
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5 pt-1 border-t border-[var(--border)]/60">
              ${makeSvgChart({
                height: 118,
                series: [
                  { label: 'GDP Homes/ad/yr', values: Q.map(x => ppVal(x, 'gdp_in_homes_pa')), color: c5 },
                  { label: 'Inc Homes/ad/yr', values: Q.map(x => ppVal(x, 'inc_in_homes_pa')), color: c3 }
                ],
                branchMetricFn: x => ppVal(x, 'gdp_in_homes_pa'),
                yFmt: v => fmtNum(v, 2)
              })}
              ${makeSvgChart({
                height: 118,
                series: [
                  { label: 'GDP Rent-Yrs/ad', values: Q.map(x => ppVal(x, 'gdp_in_rent_yrs_pa')), color: c6 },
                  { label: 'Inc Rent-Yrs/ad', values: Q.map(x => ppVal(x, 'inc_in_rent_yrs_pa')), color: c4 }
                ],
                branchMetricFn: x => ppVal(x, 'gdp_in_rent_yrs_pa'),
                yFmt: v => fmtNum(v, 1) + 'y'
              })}
            </div>
          </div>`;
        el.innerHTML = `
          <div class="grid grid-cols-1 lg:grid-cols-2 gap-3.5">
            ${card('Purchasing Power: Non-Perishable Food & Housing Real vs. Nominal GDP & Income ($/adult/yr)', `${ppStripHtml}${makeSvgChart({
              series: [
                { label: 'Nominal GDP/ad', values: Q.map(x => ppVal(x, 'nom_gdp_per_adult_usd')), color: c1 },
                { label: 'CPI-Real GDP/ad', values: Q.map(x => ppVal(x, 'cpi_real_gdp_per_adult_usd')), color: c6 },
                { label: '50/50 Food+Home Real GDP', values: Q.map(x => ppVal(x, 'real_gdp_essentials_pa')), color: c2 },
                { label: '50/50 Food+Rent Real GDP', values: Q.map(x => ppVal(x, 'real_gdp_essentials_rent_pa')), color: c5 },
                { label: '50/50 Food+Home Real Inc', values: Q.map(x => ppVal(x, 'real_inc_essentials_pa')), color: c3 },
                { label: 'Nominal HH Inc/ad', values: Q.map(x => ppVal(x, 'nom_inc_per_adult_usd')), color: c4 }
              ],
              branchMetricFn: x => ppVal(x, 'real_gdp_essentials_pa'),
              yFmt: v => '$' + fmtNum(v, 0)
            })}`, `EssIdx(Home) ${fmtNum(ppVal(d, 'essentials_price_idx'), 1)} | EssIdx(Rent) ${fmtNum(ppVal(d, 'essentials_rent_idx'), 1)} | Staple $${fmtNum(ppVal(d, 'staple_food_price_usd'), 2)}`)}
            ${card('Physical Purchasing Power: Staple Food Units, Whole Homes & Rent-Years per Adult', physPpBody, `Staple $${fmtNum(ppVal(d, 'staple_food_price_usd'), 2)} | Home $${fmtNum(ppVal(d, 'house_price_usd'), 0)} | Rent $${fmtNum(ppVal(d, 'rent_price_ann_usd'), 0)}/yr`)}
            ${card('Monetary & Fiscal Policy Path (Fed Rate %)', makeSvgChart({
              series: [
                { label: 'Fed Rate %', values: Q.map(x => x.diag.policy_rate_pct !== undefined ? x.diag.policy_rate_pct : x.state.fed_rate_pct), color: c1 },
                { label: 'Top Tax %', values: Q.map(x => x.state.top_tax_pct), color: c3 },
                { label: 'Annual CPI Infl %', values: Q.map(x => x.state.inflation_ann_pct), color: c4 }
              ],
              branchMetricFn: x => x.diag.policy_rate_pct !== undefined ? x.diag.policy_rate_pct : x.state.fed_rate_pct,
              yFmt: v => fmtNum(v, 1) + '%'
            }), 'Click any chart to scrub quarter')}
            ${card('NGDP Path vs. Target ($k) & Level Gap (%)', makeSvgChart({
              series: [
                { label: 'Actual NGDP ($k)', values: Q.map(x => (x.monetary ? x.monetary.ngdp_ann_k : (x.diag.ngdp_ann_k || x.diag.va_gdp_ann_k || 0))), color: c1 },
                { label: 'Target NGDP ($k)', values: Q.map(x => (x.monetary ? x.monetary.ngdp_target_ann_k : (x.diag.ngdp_target_ann_k || 0))), color: c3 }
              ],
              branchMetricFn: x => (x.monetary ? x.monetary.ngdp_gap_pct : (x.diag.ngdp_gap_pct || 0)),
              yFmt: v => overlayBranches && BRANCHES.length > 1 ? fmtNum(v, 1) + '%' : '$' + fmtNum(v, 0) + 'k'
            }), `Gap: ${(d.diag.ngdp_gap_pct || 0) >= 0 ? '+' : ''}${fmtNum(d.diag.ngdp_gap_pct || 0, 2)}% | YoY: ${fmtNum(d.diag.ngdp_yoy_pct || 0, 2)}% | Base: $${fmtNum(d.diag.base_money_k || 0, 0)}k (OMO $${fmtNum((d.diag.fed_omo_cents || 0) / 100000, 1)}k)`)}
            ${Q.some(x => (x.diag && x.diag.monetary_regime) === 'gold_standard') ? card('Gold Standard: Vault Cover (%) & Physical Bullion vs. Hoarded Coin (oz)', makeSvgChart({
              series: [
                { label: 'Actual Cover %', values: Q.map(x => x.diag.gold_cover_actual_pct || 0), color: c3 },
                { label: 'Statutory Min %', values: Q.map(x => x.diag.gold_cover_pct || 40), color: c4 }
              ],
              branchMetricFn: x => x.diag.gold_cover_actual_pct || 0,
              yFmt: v => fmtNum(v, 1) + '%'
            }), `Vault ${fmtNum(d.diag.fed_gold_oz || 0, 0)}oz | Hoard ${fmtNum(d.diag.hh_gold_coin_oz || 0, 0)}oz | Mine ${fmtNum(d.diag.gold_mining_gdp_pct || 0, 2)}% GDP | Susp ${d.diag.gold_convertibility_suspended_qtrs || 0}q`) : ''}
            ${card('Unclamped House Price vs. Agricultural Land ($ USD)', makeSvgChart({
              series: [
                { label: 'House Price $', values: Q.map(x => x.state.house_price_usd), color: c2 },
                { label: 'Land Parcel $', values: Q.map(x => x.state.land_price_usd), color: c5 }
              ],
              branchMetricFn: x => x.state.house_price_usd,
              yFmt: v => '$' + fmtNum(v, 0)
            }), `Rent $${fmtNum(d.diag.market_rent_usd, 2)}/q`)}
            ${card('Beveridge Dynamics: Unemployed vs. Unfilled Vacancies', makeSvgChart({
              series: [
                { label: 'Unemployed', values: Q.map(x => x.state.unemployed), color: c4 },
                { label: 'Unfilled Vacancies', values: Q.map(x => x.state.unfilled_vacancies), color: c1 },
                { label: 'Choosing Leisure', values: Q.map(x => x.diag.leisure_reducers), color: c2 }
              ],
              branchMetricFn: x => x.state.unemployed,
              yFmt: v => fmtNum(v, 0)
            }), `Avg work hours: ${d.diag.avg_work_hours_pct}%`)}
            ${card('Decoupled Absorptive R&D Productivity (Mean TFP)', makeSvgChart({
              series: [
                { label: 'Economy Mean TFP', values: Q.map(x => x.state.economy_mean_tfp), color: c2 },
                { label: 'Medicine Frontier TFP', values: Q.map(x => x.state.med_frontier_tfp), color: c5 }
              ],
              branchMetricFn: x => x.state.economy_mean_tfp,
              yFmt: v => fmtNum(v, 4)
            }), `${d.diag.rd_active_firms} R&D-active firms`)}
            ${card('Government vs. Private Debt (% of GDP)', makeSvgChart({
              series: [
                { label: 'Public Debt / GDP %', values: Q.map(x => (x.debt ? x.debt.pub_debt_gdp_pct : (x.diag.pub_debt_gdp_pct || 0))), color: c4 },
                { label: 'Total Private Debt / GDP %', values: Q.map(x => (x.debt ? x.debt.priv_debt_gdp_pct : (x.diag.priv_debt_gdp_pct || 0))), color: c1 },
                { label: 'Firm Bank Loans / GDP %', values: Q.map(x => (x.debt ? x.debt.firm_bank_loans_gdp_pct : (x.diag.firm_bank_loans_gdp_pct || 0))), color: c2 },
                { label: 'Mortgages / GDP %', values: Q.map(x => (x.debt ? x.debt.mortgages_gdp_pct : (x.diag.mortgages_gdp_pct || 0))), color: c3 },
                { label: 'Corp Bonds / GDP %', values: Q.map(x => (x.debt ? x.debt.corp_bonds_gdp_pct : (x.diag.corp_bonds_gdp_pct || 0))), color: c5 }
              ],
              branchMetricFn: x => (x.debt ? x.debt.pub_debt_gdp_pct : (x.diag.pub_debt_gdp_pct || 0)),
              yFmt: v => fmtNum(v, 1) + '%'
            }), `Tax/GDP ${fmtNum(d.diag.tax_rev_gdp_pct || 0, 1)}% | UBI $${fmtNum(d.diag.ubi_per_adult_usd || 0, 1)}/ad | Pub $${fmtNum(d.diag.tbills_total_k || 0, 0)}k vs Priv $${fmtNum(d.diag.private_debt_total_k || 0, 0)}k`)}
            ${card('Fiscal Flows, Zero-Debt UBI & Direct Household Personal Services ($k/qtr)', makeSvgChart({
              series: [
                { label: 'Tax Revenue ($k)', values: Q.map(x => x.diag.tax_rev_k || 0), color: c2 },
                { label: 'Gov Outlays ($k)', values: Q.map(x => x.diag.gov_outlays_k || 0), color: c4 },
                { label: 'Direct HH Services ($k)', values: Q.map(x => x.diag.hh_service_rev_k || 0), color: c5 },
                { label: 'Zero-Debt UBI ($k)', values: Q.map(x => x.diag.ubi_k || 0), color: c6 }
              ],
              branchMetricFn: x => x.diag.tax_rev_k || 0,
              yFmt: v => '$' + fmtNum(v, 0) + 'k'
            }), `HH Svc Prov: ${d.diag.hh_service_providers_cnt || 0} @ $${fmtNum(d.diag.hh_serv_clear_price_usd || 0, 1)} | Gig Share: ${fmtNum(d.diag.informal_gig_share_pct || 0, 1)}% | Guild Prof: ${fmtNum(d.diag.mean_guild_proficiency ?? 1.0, 3)} | SchoolQ: ${fmtNum(d.diag.school_quality ?? 0.85, 3)}`)}
          </div>`;
      } else if (activeTab === 'pop') {
        const ab = d.pop.age_bins;
        const maxBin = Math.max(ab['0_17'], ab['18_29'], ab['30_44'], ab['45_64'], ab['65_79'], ab['80_plus'], 1);
        const pyramid = hBarList([
          { label: 'Children (<18 yrs, co-residing dependents)', value: ab['0_17'], sub: `${fmtNum(100 * ab['0_17'] / d.pop.total_souls, 1)}%`, color: c6 },
          { label: 'Young Adults (18–29 yrs)', value: ab['18_29'], sub: `${fmtNum(100 * ab['18_29'] / d.pop.total_souls, 1)}%`, color: c1 },
          { label: 'Prime Working (30–44 yrs)', value: ab['30_44'], sub: `${fmtNum(100 * ab['30_44'] / d.pop.total_souls, 1)}%`, color: c2 },
          { label: 'Mature Working (45–64 yrs)', value: ab['45_64'], sub: `${fmtNum(100 * ab['45_64'] / d.pop.total_souls, 1)}%`, color: c3 },
          { label: 'Retirees (65–79 yrs)', value: ab['65_79'], sub: `${fmtNum(100 * ab['65_79'] / d.pop.total_souls, 1)}%`, color: c5 },
          { label: 'Elderly (80+ yrs, max ' + fmtNum(d.pop.max_adult_age, 1) + 'y)', value: ab['80_plus'], sub: `${fmtNum(100 * ab['80_plus'] / d.pop.total_souls, 1)}%`, color: c4 },
        ], maxBin);

        el.innerHTML = `
          <div class="grid grid-cols-1 lg:grid-cols-2 gap-3.5">
            ${card('Total Population Trajectory (Souls)', makeSvgChart({
              stacked: true,
              series: [
                { label: 'Working-Age (18–64)', values: Q.map(x => x.pop.working_age), color: c1 },
                { label: 'Retirees (65+)', values: Q.map(x => x.pop.retirees), color: c5 },
                { label: 'Dependent Kids (<18)', values: Q.map(x => x.pop.kids), color: c6 }
              ],
              branchMetricFn: x => x.pop.total_souls,
              yFmt: v => fmtNum(v, 0)
            }), `Q${d.q}: ${d.pop.total_souls} total souls`)}
            ${card('Illness-Driven Exponential Aging Life Expectancy (Years)', makeSvgChart({
              series: [
                { label: 'Period Life Exp (18 + e18)', values: Q.map(x => x.pop.period_life_exp_yrs), color: c2 },
                { label: 'Rolling 5yr Median Death Age', values: Q.map(x => x.pop.rolling_death_age_median), color: c3 },
                { label: 'Rolling 5yr p90 Death Age', values: Q.map(x => x.pop.rolling_death_age_p90), color: c5 },
                { label: 'Mean Living Adult Age', values: Q.map(x => x.pop.mean_adult_age), color: c1 }
              ],
              branchMetricFn: x => x.pop.period_life_exp_yrs,
              yFmt: v => fmtNum(v, 1) + 'y'
            }), `MedTFP ${fmtNum(d.state.med_frontier_tfp, 3)} | MedCov ${fmtNum(d.diag.med_coverage_pct || 100, 1)}% | Max death: ${activeB.summary.all_deaths_max_yrs}y`)}
            ${card(`Age Distribution Pyramid at Q${d.q} (${bName(activeB, activeBranchIdx)})`, `<div class="space-y-2.5">${pyramid}</div>`, `Mean adult age: ${d.pop.mean_adult_age}y`)}
            ${card('Quarterly Births, Age-18 Graduations & Deaths', makeSvgChart({
              series: [
                { label: 'Births / qtr', values: Q.map(x => x.pop.births), color: c2 },
                { label: 'Turned 18 / qtr', values: Q.map(x => x.pop.graduated), color: c1 },
                { label: 'Deaths / qtr', values: Q.map(x => x.pop.deaths), color: c4 }
              ],
              yFmt: v => fmtNum(v, 0)
            }), `Mean health: ${fmtNum(d.pop.mean_health * 100, 1)}% | Sick (>5%): ${d.pop.sick_share_pct}% | Large Families (4+ kids): ${d.diag.large_families_4plus_cnt || 0} | Job-Switch Know: ${d.diag.job_switch_know_transfers_q || 0}/q`)}
            ${card('Vice Markets: Street Prices ($), Revenue ($k) & Providers', makeSvgChart({
              series: [
                { label: 'Intoxicants Price ($)', values: Q.map(x => (x.vice ? x.vice.goods_price_usd : (x.diag.vice_goods_price_usd || 0))), color: c3 },
                { label: 'Hazardous Svc Price ($)', values: Q.map(x => (x.vice ? x.vice.serv_price_usd : (x.diag.vice_serv_price_usd || 0))), color: c4 },
                { label: 'Total Vice Rev ($100/q)', values: Q.map(x => ((x.diag.vice_goods_rev_k || 0) + (x.diag.vice_serv_rev_k || 0)) * 10), color: c5 },
                { label: 'Active Providers (G+S)', values: Q.map(x => (x.diag.vice_goods_providers || 0) + (x.diag.vice_serv_providers || 0)), color: c1 }
              ],
              branchMetricFn: x => (x.diag.vice_goods_rev_k || 0) + (x.diag.vice_serv_rev_k || 0),
              yFmt: v => fmtNum(v, 1)
            }), `${d.diag.enable_vice_markets === false ? 'OFF' : (d.diag.vice_legal ? 'LEGAL 2x' : 'ILLEGAL 5x')} | Prov G/S: ${d.diag.vice_goods_providers || 0}/${d.diag.vice_serv_providers || 0} | Cons: ${d.diag.vice_consumers_cnt || 0} | Excise $${fmtNum(d.diag.vice_excise_tax_k || 0, 2)}k`)}
            ${card('Vice Addiction, Medical Remissions (MedTFP) & Enforcement', makeSvgChart({
              series: [
                { label: 'Addicted Adults (%)', values: Q.map(x => x.diag.addicted_adults_pct || 0), color: c4 },
                { label: 'Mean Habit (x100)', values: Q.map(x => (x.diag.mean_vice_habit || 0) * 100), color: c3 },
                { label: 'Med Remissions / qtr', values: Q.map(x => x.diag.vice_med_remissions_cnt || 0), color: c2 },
                { label: 'Police Seizures / qtr', values: Q.map(x => x.diag.vice_seizures_cnt || 0), color: c5 }
              ],
              branchMetricFn: x => x.diag.addicted_adults_pct || 0,
              yFmt: v => fmtNum(v, 1)
            }), `Addicted: ${fmtNum(d.diag.addicted_adults_pct || 0, 1)}% | MedTFP: ${fmtNum(d.state.med_frontier_tfp, 3)} | Seizures: ${d.diag.vice_seizures_cnt || 0} | Fines $${fmtNum(d.diag.vice_fines_k || 0, 2)}k`)}
          </div>`;
      } else if (activeTab === 'food') {
        const nb = d.food.bands;
        const totA = Math.max(1, d.pop.adults);
        const nutrBars = hBarList([
          { label: 'Full Gourmet Nutrition (>= 0.98)', value: nb.gourmet_ge_98, sub: `${fmtNum(100 * nb.gourmet_ge_98 / totA, 1)}%`, color: c2 },
          { label: 'Healthy Comfort Nutrition (0.85 – 0.98)', value: nb.healthy_85_98, sub: `${fmtNum(100 * nb.healthy_85_98 / totA, 1)}%`, color: c1 },
          { label: 'CES Subsistence Economizing (0.70 – 0.85)', value: nb.econ_70_85, sub: `${fmtNum(100 * nb.econ_70_85 / totA, 1)}%`, color: c3 },
          { label: 'Acute Malnutrition (< 0.70, elevated hazard)', value: nb.severe_lt_70, sub: `${fmtNum(100 * nb.severe_lt_70 / totA, 1)}%`, color: c4 },
        ], totA);

        el.innerHTML = `
          <div class="grid grid-cols-1 lg:grid-cols-2 gap-3.5">
            ${card('Cultivated Land & Malthus sqrt(L) Frontier Expansion (Parcels)', makeSvgChart({
              series: [
                { label: 'Total Cultivated Parcels', values: Q.map(x => x.food.cultivated_land), color: c2 },
                { label: 'Marginal Soil Fertility (x1000)', values: Q.map(x => x.food.marginal_soil_q * 1000), color: c3 },
                { label: 'Prime Valley Base (1,000)', values: Q.map(() => 1000), color: c5 }
              ],
              branchMetricFn: x => x.food.cultivated_land,
              yFmt: v => fmtNum(v, 0)
            }), `Malthus cap: ${fmtNum(d.food.max_land_clear_q || Math.sqrt(d.food.cultivated_land), 1)}p/q | Farm-owned: ${fmtNum(d.food.farm_owned_land, 1)}p | q_marg=${fmtNum(d.food.marginal_soil_q, 3)}`)}
            ${card('Unclamped Food Price ($/unit) & Mean Nutrition Index', makeSvgChart({
              series: [
                { label: 'Food Price ($)', values: Q.map(x => x.food.avg_price_usd), color: c3 },
                { label: 'Mean Nutrition (x100)', values: Q.map(x => x.food.mean_nutrition * 100), color: c2 }
              ],
              branchMetricFn: x => x.food.avg_price_usd,
              yFmt: v => fmtNum(v, 1)
            }), `FOOD ROI: ${fmtNum(d.sectors.FOOD.mean_roi_pct, 1)}% | TFP: ${fmtNum(d.sectors.FOOD.mean_tfp, 4)}`)}
            ${card('Grain Storage & Household Pantries (50/50 Perish 25% vs Staple 3%)', makeSvgChart({
              series: [
                { label: 'FINANCE_BIZ Merchant Grain (3%)', values: Q.map(x => x.food.merchant_grain_stock || 0), color: c5 },
                { label: 'HH Pantry Staple (3%)', values: Q.map(x => x.food.household_pantry_staple || 0), color: c2 },
                { label: 'HH Pantry Perish (25%)', values: Q.map(x => x.food.household_pantry_perish || 0), color: c3 },
                { label: 'Farm Staple Inv (3%)', values: Q.map(x => x.food.farm_staple_inv || 0), color: c1 },
                { label: 'Farm Perish Inv (25%)', values: Q.map(x => x.food.farm_perish_inv || 0), color: c6 }
              ],
              branchMetricFn: x => (x.food.merchant_grain_stock || 0) + (x.food.household_pantry_total || 0),
              yFmt: v => fmtNum(v, 0)
            }), `Q${d.q}: Merchant=${fmtNum(d.food.merchant_grain_stock || 0, 1)}u | Pantry=${fmtNum(d.food.household_pantry_total || 0, 1)}u (P:${fmtNum(d.food.household_pantry_perish || 0, 0)} / S:${fmtNum(d.food.household_pantry_staple || 0, 0)}, ${fmtNum(d.food.mean_pantry_staple_u ?? (d.diag && d.diag.mean_pantry_staple_u) ?? 0, 2)}u/ad @ ${fmtNum(d.food.staple_pantry_mult ?? (d.diag && d.diag.staple_pantry_mult) ?? 2.0, 1)}×)`)}
            ${card('Merchant Grain Arbitrage & Pantry Cushion Flows (u/qtr)', makeSvgChart({
              series: [
                { label: 'Merchant Bought (Staple)', values: Q.map(x => x.food.merchant_grain_bought || 0), color: c1 },
                { label: 'Merchant Sold (Arbitrage)', values: Q.map(x => x.food.merchant_grain_sold || 0), color: c4 },
                { label: 'HH Pantry Drawn', values: Q.map(x => x.food.pantry_drawn_u || 0), color: c3 },
                { label: 'HH Pantry Restocked', values: Q.map(x => x.food.pantry_restocked_u || 0), color: c2 }
              ],
              branchMetricFn: x => x.food.merchant_grain_sold || 0,
              yFmt: v => fmtNum(v, 0)
            }), `Q${d.q}: Buy=${fmtNum(d.food.merchant_grain_bought || 0, 1)}u | Sell=${fmtNum(d.food.merchant_grain_sold || 0, 1)}u | Cover=${fmtNum(d.food.merchant_grain_qtrs_cover ?? (d.diag && d.diag.merchant_grain_qtrs_cover) ?? 0, 2)}q | Backlog=${fmtNum(d.food.futures_open_backlog_u ?? (d.diag && d.diag.futures_open_backlog_u) ?? 0, 0)}u | Mkup=${fmtNum(d.food.merchant_grain_sell_markup ?? (d.diag && d.diag.merchant_grain_sell_markup) ?? 0, 2)}× | GrainP&L=$${fmtNum(d.food.merchant_grain_profit_k ?? (d.diag && d.diag.merchant_grain_profit_k) ?? 0, 1)}k`)}
            ${card('Warehouse Strategic Cover (Quarters), Multi-Qtr Backlog & Scarcity Markup', makeSvgChart({
              series: [
                { label: 'Warehouse Cover (qtrs)', values: Q.map(x => x.food.merchant_grain_qtrs_cover ?? (x.diag && x.diag.merchant_grain_qtrs_cover) ?? 0), color: c2 },
                { label: 'Scarcity Clearing Markup (×)', values: Q.map(x => x.food.merchant_grain_sell_markup ?? (x.diag && x.diag.merchant_grain_sell_markup) ?? 0), color: c4 }
              ],
              branchMetricFn: x => x.food.merchant_grain_qtrs_cover ?? (x.diag && x.diag.merchant_grain_qtrs_cover) ?? 0,
              yFmt: v => fmtNum(v, 2)
            }), `Mode: ${(d.food.enable_deep_futures ?? (d.diag && d.diag.enable_deep_futures) ?? true) ? 'Deep Uncapped (3q, 1–4q Fwd)' : ((d.food.enable_grain_futures ?? true) ? 'Stage-1 (1q, Cap 1.04×)' : 'No Futures')} | SupplyFamine=${(d.food.supply_famine_flag || (d.diag && d.diag.supply_famine_flag)) ? 'YES' : 'no'} | EntitlementFamine=${(d.food.entitlement_famine_flag || (d.diag && d.diag.entitlement_famine_flag)) ? 'YES' : 'no'}`)}
            ${card('Food Resilience & Agro-Ecosystem (v6.0 Natural Buffers)', `
              <div class="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
                <div class="rounded-lg bg-[var(--secondary)]/60 p-2">
                  <div class="text-[var(--muted-foreground)] text-[11px]">Livestock Herd / Milk / Meat</div>
                  <div class="font-mono font-semibold">${fmtNum(d.food.livestock_total_head ?? (d.diag && d.diag.livestock_total_head) ?? 0, 0)} hd</div>
                  <div class="font-mono text-[11px] text-[var(--muted-foreground)]">Milk ${fmtNum(d.food.livestock_milk_u ?? (d.diag && d.diag.livestock_milk_u) ?? 0, 1)}u · Meat ${fmtNum(d.food.livestock_slaughter_meat_u ?? (d.diag && d.diag.livestock_slaughter_meat_u) ?? 0, 1)}u</div>
                </div>
                <div class="rounded-lg bg-[var(--secondary)]/60 p-2">
                  <div class="text-[var(--muted-foreground)] text-[11px]">Heirloom Gardens &amp; Conv</div>
                  <div class="font-mono font-semibold">${fmtNum(d.food.heirloom_food_u ?? (d.diag && d.diag.heirloom_food_u) ?? 0, 1)}u @ $${fmtNum(d.food.heirloom_price_usd ?? (d.diag && d.diag.heirloom_price_usd) ?? 0, 1)}</div>
                  <div class="font-mono text-[11px] text-[var(--muted-foreground)]">Conv ${d.food.heirloom_converted_farms ?? (d.diag && d.diag.heirloom_converted_farms) ?? 0} · Rem ${d.food.heirloom_remediating_farms ?? (d.diag && d.diag.heirloom_remediating_farms) ?? 0} farms</div>
                </div>
                <div class="rounded-lg bg-[var(--secondary)]/60 p-2">
                  <div class="text-[var(--muted-foreground)] text-[11px]">Cold-Chain Perish Spoilage</div>
                  <div class="font-mono font-semibold">${fmtNum(d.food.spoil_food_perish_pct ?? (d.diag && d.diag.spoil_food_perish_pct) ?? 25.0, 1)}%/q</div>
                  <div class="font-mono text-[11px] text-[var(--muted-foreground)]">Whse Cover ${fmtNum(d.food.merchant_grain_qtrs_cover ?? (d.diag && d.diag.merchant_grain_qtrs_cover) ?? 0, 2)}q · FeedDiv ${fmtNum(d.food.feed_grain_diverted_u ?? (d.diag && d.diag.feed_grain_diverted_u) ?? 0, 1)}u</div>
                </div>
                <div class="rounded-lg bg-[var(--secondary)]/60 p-2">
                  <div class="text-[var(--muted-foreground)] text-[11px]">Kin / Forage / FFW / Relief</div>
                  <div class="font-mono font-semibold">For ${fmtNum(d.food.foraging_food_u ?? (d.diag && d.diag.foraging_food_u) ?? 0, 1)}u · FFW ${fmtNum(d.food.ffw_food_u ?? (d.diag && d.diag.ffw_food_u) ?? 0, 1)}u</div>
                  <div class="font-mono text-[11px] text-[var(--muted-foreground)]">Kin ${d.food.kin_food_transfers_cnt ?? (d.diag && d.diag.kin_food_transfers_cnt) ?? 0} · Rel $${fmtNum(d.food.targeted_food_relief_k ?? (d.diag && d.diag.targeted_food_relief_k) ?? 0, 2)}k</div>
                </div>
              </div>
              ${makeSvgChart({
                series: [
                  { label: 'Livestock Herd (hd)', values: Q.map(x => x.food.livestock_total_head ?? (x.diag && x.diag.livestock_total_head) ?? 0), color: c2 },
                  { label: 'Heirloom Output (u)', values: Q.map(x => x.food.heirloom_food_u ?? (x.diag && x.diag.heirloom_food_u) ?? 0), color: c5 },
                  { label: 'Slaughter Meat (u)', values: Q.map(x => x.food.livestock_slaughter_meat_u ?? (x.diag && x.diag.livestock_slaughter_meat_u) ?? 0), color: c4 },
                  { label: 'Forage + FFW (u)', values: Q.map(x => (x.food.foraging_food_u ?? (x.diag && x.diag.foraging_food_u) ?? 0) + (x.food.ffw_food_u ?? (x.diag && x.diag.ffw_food_u) ?? 0)), color: c3 },
                  { label: 'Perish Spoilage (%×10)', values: Q.map(x => (x.food.spoil_food_perish_pct ?? (x.diag && x.diag.spoil_food_perish_pct) ?? 25.0) * 10), color: c6 }
                ],
                branchMetricFn: x => x.food.spoil_food_perish_pct ?? (x.diag && x.diag.spoil_food_perish_pct) ?? 25.0,
                yFmt: v => fmtNum(v, 0)
              })}
            `, `Wool $${fmtNum(d.food.wool_rev_k ?? (d.diag && d.diag.wool_rev_k) ?? 0, 2)}k | Foragers ${d.food.foraging_adults_cnt ?? (d.diag && d.diag.foraging_adults_cnt) ?? 0} | FFW ${d.food.ffw_workers_cnt ?? (d.diag && d.diag.ffw_workers_cnt) ?? 0}`)}
            ${card(`Nutrition Distribution at Q${d.q} (${d.pop.adults} Adults)`, `<div class="space-y-2.5">${nutrBars}</div>`, `${d.food.farms} active farms | Farm Inv P:${fmtNum(d.food.farm_perish_inv || 0, 0)} / S:${fmtNum(d.food.farm_staple_inv || 0, 0)}`)}
            ${card('Farm Labor, Food Buffer Inventory & Farm Count', makeSvgChart({
              series: [
                { label: 'Farmworkers Employed', values: Q.map(x => x.food.farmworkers), color: c1 },
                { label: 'Ending Food Buffer (units)', values: Q.map(x => x.food.end_inventory_u), color: c6 },
                { label: 'Active FOOD Firms', values: Q.map(x => x.food.farms), color: c5 }
              ],
              yFmt: v => fmtNum(v, 0)
            }), `Farm CapEx: Tractors + Irrigation/Barns + R&D`)}
          </div>`;
      } else if (activeTab === 'housing') {
        const ht = d.housing_detail.tiers;
        const totA = Math.max(1, d.pop.adults);
        const hBars = hBarList([
          { label: 'Non-Owners (Tenants: ' + d.diag.active_tenants + ', Co-Residing: ' + d.diag.co_residing_young_adults + ')', value: ht.non_owners, sub: `${fmtNum(100 * ht.non_owners / totA, 1)}%`, color: c4 },
          { label: 'Starter Homes (< 1.25u)', value: ht.starter_lt_1_25, sub: `${fmtNum(100 * ht.starter_lt_1_25 / totA, 1)}%`, color: c1 },
          { label: 'Comfort Family Homes (1.25u – 1.50u)', value: ht.comfort_1_25_1_5, sub: `${fmtNum(100 * ht.comfort_1_25_1_5 / totA, 1)}%`, color: c6 },
          { label: 'Spacious Homes (1.50u – 2.00u)', value: ht.spacious_1_5_2_0, sub: `${fmtNum(100 * ht.spacious_1_5_2_0 / totA, 1)}%`, color: c2 },
          { label: 'Luxury Estates (2.00u – 3.00u)', value: ht.luxury_2_0_3_0, sub: `${fmtNum(100 * ht.luxury_2_0_3_0 / totA, 1)}%`, color: c3 },
          { label: 'Mega-Estates (>= 3.00u, max ' + fmtNum(d.housing_detail.max_owner_u, 2) + 'u)', value: ht.mega_ge_3_0, sub: `${fmtNum(100 * ht.mega_ge_3_0 / totA, 1)}%`, color: c5 },
        ], totA);

        el.innerHTML = `
          <div class="grid grid-cols-1 lg:grid-cols-2 gap-3.5">
            ${card('Physical Housing Stock Accumulation (Units)', makeSvgChart({
              stacked: true,
              series: [
                { label: 'Owner-Occupied Stock (u)', values: Q.map(x => x.housing_detail.tot_owner_u), color: c2 },
                { label: 'Landlord BTL Rental Stock (u)', values: Q.map(x => x.housing_detail.tot_rental_u), color: c1 },
                { label: 'Listed Extra Whole Homes (u)', values: Q.map(x => x.housing_detail.tot_extra_u), color: c3 }
              ],
              branchMetricFn: x => x.housing_detail.tot_owner_u + x.housing_detail.tot_rental_u,
              yFmt: v => fmtNum(v, 0) + 'u'
            }), `Median owner: ${d.housing_detail.median_owner_u}u | p90: ${d.housing_detail.p90_owner_u}u`)}
            ${card('Accumulation of Luxury Housing (Owners >= 1.5u)', makeSvgChart({
              series: [
                { label: 'Spacious+ (>= 1.5u)', values: Q.map(x => x.housing_detail.luxury_15_plus), color: c2 },
                { label: 'Luxury Estates (>= 2.0u)', values: Q.map(x => x.housing_detail.luxury_20_plus), color: c5 },
                { label: 'Mega-Estates (>= 3.0u)', values: Q.map(x => x.housing_detail.tiers.mega_ge_3_0), color: c3 }
              ],
              branchMetricFn: x => x.housing_detail.luxury_15_plus,
              yFmt: v => fmtNum(v, 0)
            }), `Mean durable luxury goods: ${d.diag.mean_luxury_goods_stock}u`)}
            ${card(`Housing & Luxury Estate Ladder at Q${d.q}`, `<div class="space-y-2.5">${hBars}</div>`, `Unsold: ${d.diag.unsold_home_listings} @ ${d.diag.avg_listing_dom_qtrs}q DOM`)}
            ${card('Order-Book Activity, Rent-vs.-Buy Deferrals & BTL Fire-Sales', makeSvgChart({
              series: [
                { label: '1st-Time Buyers', values: Q.map(x => x.diag.first_time_homebuyers), color: c2 },
                { label: 'Whole-Home Resales', values: Q.map(x => x.diag.whole_homes_resold), color: c1 },
                { label: 'Rent-vs-Buy Deferrals', values: Q.map(x => x.diag.rent_vs_buy_deferrals), color: c3 },
                { label: 'BTL Fire-Sale Listings', values: Q.map(x => x.diag.btl_fire_sale_listings), color: c4 }
              ],
              yFmt: v => fmtNum(v, 0)
            }), `Vacancy: ${d.diag.rental_vacancy_pct}% | Unclamped Rent: $${fmtNum(d.diag.market_rent_usd, 2)}${d.diag.enable_rent_tax_evasion ? ` | Evaded: ${fmtNum(d.diag.rent_evaded_share_pct || 0, 1)}% (Lost $${fmtNum(d.diag.rent_tax_lost_k || 0, 2)}k, Fines $${fmtNum(d.diag.rent_evasion_fines_k || 0, 2)}k, LL MargTax ${fmtNum(d.diag.landlord_marg_tax_avg_pct || 0, 1)}%)` : ''}`)}
          </div>`;
      } else if (activeTab === 'firms') {
        const secOrder = Object.keys(d.sectors);
        const secTable = `
          <div class="overflow-x-auto">
            <table class="w-full text-xs text-left border-collapse">
              <thead>
                <tr class="border-b border-[var(--border)] text-[var(--muted-foreground)]">
                  <th class="py-1.5 pr-2">Sector</th>
                  <th class="py-1.5 px-2 text-right">Firms</th>
                  <th class="py-1.5 px-2 text-right">Workers</th>
                  <th class="py-1.5 px-2 text-right">Vac</th>
                  <th class="py-1.5 px-2 text-right">Unclamped $</th>
                  <th class="py-1.5 px-2 text-right">End Inv</th>
                  <th class="py-1.5 px-2 text-right">TFP</th>
                  <th class="py-1.5 pl-2 text-right">Full ROI%</th>
                </tr>
              </thead>
              <tbody class="font-mono tabular-nums">
                ${secOrder.map(s => {
                  const r = d.sectors[s];
                  return `<tr class="border-b border-[var(--border)]/50">
                    <td class="py-1.5 pr-2 font-sans font-medium">${s}</td>
                    <td class="py-1.5 px-2 text-right">${r.firms}</td>
                    <td class="py-1.5 px-2 text-right">${r.workers}</td>
                    <td class="py-1.5 px-2 text-right">${r.vacancies}</td>
                    <td class="py-1.5 px-2 text-right">$${fmtNum(r.avg_price, 2)}</td>
                    <td class="py-1.5 px-2 text-right">${fmtNum(r.inventory, 1)}</td>
                    <td class="py-1.5 px-2 text-right">${fmtNum(r.mean_tfp, 4)}</td>
                    <td class="py-1.5 pl-2 text-right">${fmtNum(r.mean_roi_pct, 1)}%</td>
                  </tr>`;
                }).join('')}
              </tbody>
            </table>
          </div>`;

        const gOrder = Object.keys(d.guilds);
        const gTable = `
          <div class="overflow-x-auto">
            <table class="w-full text-xs text-left border-collapse">
              <thead>
                <tr class="border-b border-[var(--border)] text-[var(--muted-foreground)]">
                  <th class="py-1.5 pr-2">Skill Guild</th>
                  <th class="py-1.5 px-2 text-right">Adults</th>
                  <th class="py-1.5 px-2 text-right">Employed</th>
                  <th class="py-1.5 px-2 text-right">Unemp</th>
                  <th class="py-1.5 px-2 text-right">Apprentices</th>
                  <th class="py-1.5 pl-2 text-right">Mkt Wage/q</th>
                </tr>
              </thead>
              <tbody class="font-mono tabular-nums">
                ${gOrder.map(g => {
                  const r = d.guilds[g];
                  return `<tr class="border-b border-[var(--border)]/50">
                    <td class="py-1.5 pr-2 font-sans font-medium">${g}</td>
                    <td class="py-1.5 px-2 text-right">${r.members}</td>
                    <td class="py-1.5 px-2 text-right">${r.employed}</td>
                    <td class="py-1.5 px-2 text-right">${r.unemployed}</td>
                    <td class="py-1.5 px-2 text-right">${r.apprentices}</td>
                    <td class="py-1.5 pl-2 text-right">$${fmtNum(r.wage_usd, 2)}</td>
                  </tr>`;
                }).join('')}
                <tr class="text-[var(--muted-foreground)]">
                  <td class="py-1.5 pr-2 font-sans">Public Civil Service</td>
                  <td class="py-1.5 px-2 text-right" colspan="5">Police: ${d.diag.gov_police} | Teachers: ${d.diag.gov_teachers} | Bank Auditors: ${d.diag.gov_auditors_cnt || 0} ($${fmtNum(d.diag.gov_audit_payroll_k || 0, 2)}k) | Stats Bureau: ${d.diag.gov_stats_cnt || 0} ($${fmtNum(d.diag.gov_stats_payroll_k || 0, 2)}k)</td>
                </tr>
              </tbody>
            </table>
          </div>`;

        el.innerHTML = `
          <div class="grid grid-cols-1 lg:grid-cols-2 gap-3.5">
            ${card(`9-Sector Physical-Capacity ROI & Pricing at Q${d.q}`, secTable, `${d.diag.active_firms} active | ${d.diag.ghost_zombies_active || 0} ghost zombies`)}
            ${card(`5-Guild Multi-Sector Labor & Apprenticeships at Q${d.q}`, gTable, `Poaches: ${d.diag.poached_switches} | Edu quits: ${d.diag.edu_quits}`)}
            ${card('MACHINERY vs. FOOD vs. FINANCE_BIZ Accrual ROI (%)', makeSvgChart({
              series: [
                { label: 'MACHINERY ROI%', values: Q.map(x => x.sectors.MACHINERY.mean_roi_pct), color: c1 },
                { label: 'FOOD Farm ROI%', values: Q.map(x => x.sectors.FOOD.mean_roi_pct), color: c2 },
                { label: 'FINANCE_BIZ ROI%', values: Q.map(x => x.sectors.FINANCE_BIZ.mean_roi_pct), color: c5 }
              ],
              branchMetricFn: x => x.sectors.MACHINERY.mean_roi_pct,
              yFmt: v => fmtNum(v, 0) + '%'
            }), 'Physical-capacity min(L,K) + working-capital ROI')}
            ${card('CapEx + Direct Doctor/Engineer R&D ($k/qtr) & Firm Churn', makeSvgChart({
              series: [
                { label: 'CapEx + R&D ($k)', values: Q.map(x => x.state.capex_rd_k), color: c2 },
                { label: 'Firm Closures (x10)', values: Q.map(x => x.diag.firm_liquidations * 10), color: c4 },
                { label: 'VC Entrants (x10)', values: Q.map(x => x.diag.firm_entrants * 10), color: c1 }
              ],
              branchMetricFn: x => x.state.capex_rd_k,
              yFmt: v => fmtNum(v, 1)
            }), `Ghost closures Q${d.q}: ${d.diag.ghost_closures || 0}`)}
          </div>`;
      } else if (activeTab === 'sfc') {
        const bankEntries = Object.entries(d.banks || {});
        const bankTable = `
          <div class="overflow-x-auto">
            <table class="w-full text-xs text-left border-collapse">
              <thead>
                <tr class="border-b border-[var(--border)] text-[var(--muted-foreground)]">
                  <th class="py-1.5 pr-2">Bank</th>
                  <th class="py-1.5 px-2 text-right">Deposits</th>
                  <th class="py-1.5 px-2 text-right">Loans+Mort</th>
                  <th class="py-1.5 px-2 text-right">Bonds (Yield)</th>
                  <th class="py-1.5 px-2 text-right">Equity</th>
                  <th class="py-1.5 px-2 text-right">CAR / Loan%</th>
                  <th class="py-1.5 pl-2 text-right">Fails / Status</th>
                </tr>
              </thead>
              <tbody class="font-mono tabular-nums">
                ${bankEntries.map(([nm, b]) => `
                  <tr class="border-b border-[var(--border)]/50">
                    <td class="py-1.5 pr-2 font-sans font-medium">${nm}</td>
                    <td class="py-1.5 px-2 text-right">$${fmtNum(b.deposits_k, 1)}k</td>
                    <td class="py-1.5 px-2 text-right">$${fmtNum(b.loans_k + b.mortgages_k, 1)}k</td>
                    <td class="py-1.5 px-2 text-right">$${fmtNum(b.tbills_k, 1)}k (${fmtNum(b.bond_yield_pct || 4.0, 1)}%)</td>
                    <td class="py-1.5 px-2 text-right">$${fmtNum(b.equity_k, 1)}k</td>
                    <td class="py-1.5 px-2 text-right">${fmtNum(b.car_pct, 1)}% @ ${fmtNum(b.loan_rate_pct, 1)}%</td>
                    <td class="py-1.5 pl-2 text-right">${b.failures_total || 0} (${(b.receivership_qtrs || 0) > 0 ? 'FDIC Rec ' + b.receivership_qtrs + 'q' : 'Healthy'})</td>
                  </tr>`).join('')}
              </tbody>
            </table>
          </div>`;

        el.innerHTML = `
          <div class="grid grid-cols-1 lg:grid-cols-2 gap-3.5">
            ${card(`Commercial Banking System (${bankEntries.length} Active · +${d.diag.bank_entries_cum || 0}/−${d.diag.bank_exits_cum || 0} Entry/Exit) at Q${d.q}`, bankTable, `Global Ledger NetSum = ${d.sfc_net_cents} cents | Bank ROE EMA: ${fmtNum(d.diag.bank_roe_ema_pct || 0, 1)}% | CAR Err: ${fmtNum(d.diag.bank_car_report_rmse_pp || 0, 2)}pp | PCA: ${d.diag.bank_pca_interventions_q || 0}`)}
            ${card('Epistemic Visibility & Modern State Bureaucracies (v6.1)', `
              <div class="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs mb-2">
                <div class="rounded-lg bg-[var(--secondary)]/60 p-2">
                  <div class="text-[var(--muted-foreground)] text-[11px]">Bank CAR Error (RMSE)</div>
                  <div class="font-mono font-semibold">${fmtNum(d.diag.bank_car_report_rmse_pp || 0, 2)} pp</div>
                  <div class="font-mono text-[11px] text-[var(--muted-foreground)]">PCA Active: ${d.diag.bank_pca_interventions_q || 0} banks</div>
                </div>
                <div class="rounded-lg bg-[var(--secondary)]/60 p-2">
                  <div class="text-[var(--muted-foreground)] text-[11px]">GOV_AUDIT Examiners</div>
                  <div class="font-mono font-semibold">${d.diag.gov_auditors_cnt || 0} staff</div>
                  <div class="font-mono text-[11px] text-[var(--muted-foreground)]">Payroll: $${fmtNum(d.diag.gov_audit_payroll_k || 0, 2)}k/q</div>
                </div>
                <div class="rounded-lg bg-[var(--secondary)]/60 p-2">
                  <div class="text-[var(--muted-foreground)] text-[11px]">GOV_STATS Bureau</div>
                  <div class="font-mono font-semibold">${d.diag.gov_stats_cnt || 0} staff</div>
                  <div class="font-mono text-[11px] text-[var(--muted-foreground)]">Payroll: $${fmtNum(d.diag.gov_stats_payroll_k || 0, 2)}k/q</div>
                </div>
                <div class="rounded-lg bg-[var(--secondary)]/60 p-2">
                  <div class="text-[var(--muted-foreground)] text-[11px]">Wage / ROI Signal Err</div>
                  <div class="font-mono font-semibold">${fmtNum(d.diag.wage_signal_err_pct || 0, 2)}% / ${fmtNum(d.diag.roi_signal_err_pp || 0, 2)}pp</div>
                  <div class="font-mono text-[11px] text-[var(--muted-foreground)]">${d.diag.enable_realistic_visibility === false ? 'Omniscient (v6.0)' : 'Zero-Lag Local / Survey'}</div>
                </div>
              </div>
              ${makeSvgChart({
                series: [
                  { label: 'Bank CAR Err (pp)', values: Q.map(x => x.diag.bank_car_report_rmse_pp || 0), color: c4 },
                  { label: 'Wage Signal Err (%)', values: Q.map(x => x.diag.wage_signal_err_pct || 0), color: c3 },
                  { label: 'ROI Signal Err (pp)', values: Q.map(x => x.diag.roi_signal_err_pp || 0), color: c5 },
                  { label: 'PCA Interventions', values: Q.map(x => x.diag.bank_pca_interventions_q || 0), color: c2 }
                ],
                branchMetricFn: x => x.diag.bank_car_report_rmse_pp || 0,
                yFmt: v => fmtNum(v, 1)
              })}
            `, `Audits: ${d.diag.enable_bank_audits ? 'ON' : 'OFF'} | Stats Bureau: ${d.diag.enable_mkt_stats_bureau ? 'ON' : 'OFF'} | Bureau Payroll: $${fmtNum((d.diag.gov_audit_payroll_k || 0) + (d.diag.gov_stats_payroll_k || 0), 2)}k/q`)}
            ${card('Corporate Bond Market: Stock ($k), Yield (%) & Defaults ($k)', makeSvgChart({
              series: [
                { label: 'Corp Bonds ($10k)', values: Q.map(x => (x.diag.corp_bonds_k || 0) / 10), color: c1 },
                { label: 'Corp Bond Yield (%)', values: Q.map(x => x.diag.corp_bond_yield_pct || 0), color: c3 },
                { label: 'Quarterly Issuance ($k)', values: Q.map(x => x.diag.corp_bond_issued_k || 0), color: c2 },
                { label: 'Bond Defaults ($k)', values: Q.map(x => x.diag.corp_bond_defaults_k || 0), color: c4 }
              ],
              branchMetricFn: x => x.diag.corp_bonds_k || 0,
              yFmt: v => fmtNum(v, 1)
            }), `Q${d.q}: $${fmtNum(d.diag.corp_bonds_k || 0, 1)}k @ ${fmtNum(d.diag.corp_bond_yield_pct || 0, 2)}% | Iss $${fmtNum(d.diag.corp_bond_issued_k || 0, 1)}k`)}
            ${card('FDIC Insurance Fund, Emergency Deficit & Bail-In Costs ($k)', makeSvgChart({
              series: [
                { label: 'FDIC Insurance Fund ($k)', values: Q.map(x => x.diag.fdic_fund_k || 0), color: c2 },
                { label: 'Unpaid FDIC Deficit ($k)', values: Q.map(x => x.diag.fdic_deficit_k || 0), color: c4 },
                { label: 'Uninsured Bail-In + Levy ($k)', values: Q.map(x => (x.diag.bail_in_haircut_k || 0) + (x.diag.shareholder_levy_k || 0)), color: c3 }
              ],
              branchMetricFn: x => (x.diag.fdic_fund_k || 0) - (x.diag.fdic_deficit_k || 0),
              yFmt: v => '$' + fmtNum(v, 1) + 'k'
            }), `Q${d.q} FDIC Assessments: $${fmtNum(d.diag.fdic_assessments_k || 0, 2)}k | Cum Fails: ${d.diag.bank_failures_cum || 0}`)}
            ${card('Wealth Distribution, Multi-Heir Concentration & Equity Holders', makeSvgChart({
              series: [
                { label: 'Wealth Gini (x100)', values: Q.map(x => (x.wealth.wealth_gini !== undefined ? x.wealth.wealth_gini : x.wealth.networth_gini) * 100), color: c5 },
                { label: 'Top-1 Richest Share (%)', values: Q.map(x => x.wealth.top1_wealth_share_pct || 0), color: c4 },
                { label: 'Equity Holders (x0.1)', values: Q.map(x => (x.wealth.equity_holders_count || 0) / 10), color: c2 }
              ],
              branchMetricFn: x => x.wealth.top1_wealth_share_pct || 0,
              yFmt: v => fmtNum(v, 1)
            }), `Gini: ${fmtNum(d.wealth.networth_gini, 3)} | Top-1: ${fmtNum(d.wealth.top1_wealth_share_pct || 0, 2)}% | EqHolders: ${d.wealth.equity_holders_count || 0}`)}
            ${card('Government vs. Private Debt ($k Breakdown: T-Bills, Firm Loans, Mortgages, Corp Bonds)', makeSvgChart({
              series: [
                { label: 'Public T-Bills ($k)', values: Q.map(x => x.diag.tbills_total_k || 0), color: c4 },
                { label: 'Total Private Debt ($k)', values: Q.map(x => x.diag.private_debt_total_k || 0), color: c1 },
                { label: 'Firm Bank Loans ($k)', values: Q.map(x => x.diag.firm_bank_loans_k || 0), color: c2 },
                { label: 'HH Mortgages ($k)', values: Q.map(x => x.diag.mortgages_k || 0), color: c3 },
                { label: 'Corp Bonds ($k)', values: Q.map(x => x.diag.corp_bonds_k || 0), color: c5 }
              ],
              branchMetricFn: x => x.diag.private_debt_total_k || 0,
              yFmt: v => '$' + fmtNum(v, 0) + 'k'
            }), `Pub ${fmtNum(d.diag.pub_debt_gdp_pct || 0, 1)}% GDP | Priv ${fmtNum(d.diag.priv_debt_gdp_pct || 0, 1)}% GDP | SovDef $${fmtNum(d.diag.sovereign_defaults_cum_k || 0, 0)}k`)}
            ${card('Bank Capital Adequacy Ratio (CAR %) & Sovereign T-Bills', makeSvgChart({
              series: [
                { label: 'Mean Bank CAR (%)', values: Q.map(x => x.state.bank_car_pct), color: c1 },
                { label: 'Private T-Bills ($100k)', values: Q.map(x => x.diag.tbills_private_k / 100), color: c5 }
              ],
              branchMetricFn: x => x.state.bank_car_pct,
              yFmt: v => fmtNum(v, 1)
            }), `Total Treasury T-Bills: $${fmtNum(d.diag.tbills_total_k, 0)}k`)}
            ${card('Household Net Worth ($100) & Endogenous Crime', makeSvgChart({
              series: [
                { label: 'p90 Net Worth ($100)', values: Q.map(x => x.wealth.networth_p90 / 100), color: c5 },
                { label: 'Median Net Worth ($100)', values: Q.map(x => x.wealth.networth_p50 / 100), color: c2 },
                { label: 'Crime Incidents', values: Q.map(x => x.diag.crime_incidents), color: c4 }
              ],
              branchMetricFn: x => x.wealth.networth_p50,
              yFmt: v => fmtNum(v, 1)
            }), `Police: ${d.diag.gov_police} | CorpBond Holders: ${d.wealth.corp_bond_holders_count || 0}`)}
          </div>`;
      }
      bindChartClicks();
    }

    function renderAll() {
      const activeB = BRANCHES[activeBranchIdx];
      const pal = palette();
      const d = findQ(activeB, curQ);
      curQ = d.q;

      const allQs = allQuarterTicks();
      const slider = document.getElementById('qSlider');
      slider.min = allQs[0] || 1;
      slider.max = allQs[allQs.length - 1] || 120;
      slider.value = curQ;

      document.getElementById('qReadout').textContent = `Q${d.q} (Yr ${fmtNum(d.year, 2)})`;
      document.getElementById('sfcBadge').textContent = `SFC Net = $${fmtNum(d.sfc_net_cents / 100, 2)}`;
      const actName = bName(activeB, activeBranchIdx);
      const polDesc = (activeB.branch_meta && activeB.branch_meta.policy_desc) || 'Stochastic Baseline';
      document.getElementById('subHeader').textContent =
        `Active Branch: ${actName} (${polDesc}) • Seed ${activeB.summary.seed} • ${activeB.summary.total_tx.toLocaleString()} Zero-Sum Transactions`;

      const selYear = Math.max(1, Math.floor(curQ / 4));
      const regKey = (d.diag && d.diag.monetary_regime) || 'fixed_rate';
      const tgtPct = (d.diag && d.diag.monetary_target_pct !== undefined) ? d.diag.monetary_target_pct : 4.0;
      const iorFlag = Boolean(d.diag && d.diag.pay_ior);
      const siorFlag = Boolean(d.diag && d.diag.sterilize_ior);
      const regBadgeExtra = regKey === 'gold_standard'
        ? ` (${fmtNum(d.diag.gold_cover_pct || 40, 0)}% min • act ${fmtNum(d.diag.gold_cover_actual_pct || 0, 1)}% • ${d.diag.gold_mining_mode || 'elastic'})`
        : (regKey !== 'fixed_rate' ? ` @ ${fmtNum(tgtPct, 1)}%` : '');
      const scDisp = d.diag && d.diag.spending_coupling !== undefined
        ? d.diag.spending_coupling
        : (activeB.branch_meta && activeB.branch_meta.spending_coupling !== undefined ? activeB.branch_meta.spending_coupling : (d.diag && d.diag.coupled_spending === false ? 0.0 : 1.0));
      const realDemoDisp = Boolean((d.diag && d.diag.realistic_init_demographics) || (activeB.branch_meta && activeB.branch_meta.realistic_init_demographics));
      const spDisp = (d.diag && d.diag.staple_pantry_mult !== undefined)
        ? d.diag.staple_pantry_mult
        : (activeB.branch_meta && activeB.branch_meta.staple_pantry_mult !== undefined ? activeB.branch_meta.staple_pantry_mult : 2.0);
      const feDisp = Boolean((d.diag && d.diag.food_price_extrapolation) || (activeB.branch_meta && activeB.branch_meta.food_price_extrapolation));
      const tpDisp = (d.diag && d.diag.tax_progressivity !== undefined)
        ? d.diag.tax_progressivity
        : (activeB.branch_meta && activeB.branch_meta.tax_progressivity !== undefined ? activeB.branch_meta.tax_progressivity : 1.0);
      const tpQ5Q1Disp = (d.diag && d.diag.tax_q5_minus_q1_pp !== undefined) ? d.diag.tax_q5_minus_q1_pp : null;
      const tpBadgeStr = Math.abs(tpDisp - 1.0) > 1e-6 || tpQ5Q1Disp !== null
        ? ` • TaxProg ${fmtNum(tpDisp, 2)}${tpQ5Q1Disp !== null ? ` (Q5−Q1 ${tpQ5Q1Disp >= 0 ? '+' : ''}${fmtNum(tpQ5Q1Disp, 1)}pp)` : ''}`
        : '';
      const rdLegDisp = Boolean((d.diag && d.diag.rd_divide_by_capital !== undefined) ? d.diag.rd_divide_by_capital : (activeB.branch_meta && activeB.branch_meta.rd_divide_by_capital));
      const rdSpdDisp = (d.diag && d.diag.rd_speed_mult !== undefined) ? Number(d.diag.rd_speed_mult) : ((activeB.branch_meta && activeB.branch_meta.rd_speed_mult !== undefined) ? Number(activeB.branch_meta.rd_speed_mult) : 1.0);
      const beaDisp = (d.diag && d.diag.use_bea_depreciation !== undefined) ? Boolean(d.diag.use_bea_depreciation) : ((activeB.branch_meta && activeB.branch_meta.use_bea_depreciation !== undefined) ? Boolean(activeB.branch_meta.use_bea_depreciation) : true);
      const futDisp = (d.diag && d.diag.enable_grain_futures !== undefined) ? Boolean(d.diag.enable_grain_futures) : ((activeB.branch_meta && activeB.branch_meta.enable_grain_futures !== undefined) ? Boolean(activeB.branch_meta.enable_grain_futures) : true);
      const deepFutDisp = (d.diag && d.diag.enable_deep_futures !== undefined) ? Boolean(d.diag.enable_deep_futures) : ((activeB.branch_meta && activeB.branch_meta.enable_deep_futures !== undefined) ? Boolean(activeB.branch_meta.enable_deep_futures) : true);
      const maDisp = (d.diag && d.diag.enable_going_concern_ma !== undefined) ? Boolean(d.diag.enable_going_concern_ma) : ((activeB.branch_meta && activeB.branch_meta.enable_going_concern_ma !== undefined) ? Boolean(activeB.branch_meta.enable_going_concern_ma) : true);
      const dynBDisp = (d.diag && d.diag.enable_dynamic_banking !== undefined) ? Boolean(d.diag.enable_dynamic_banking) : ((activeB.branch_meta && activeB.branch_meta.enable_dynamic_banking !== undefined) ? Boolean(activeB.branch_meta.enable_dynamic_banking) : true);
      const schDisp = (d.diag && d.diag.enable_smooth_fiscal_school !== undefined) ? Boolean(d.diag.enable_smooth_fiscal_school) : ((activeB.branch_meta && activeB.branch_meta.enable_smooth_fiscal_school !== undefined) ? Boolean(activeB.branch_meta.enable_smooth_fiscal_school) : true);
      const gigDisp = (d.diag && d.diag.enable_gig_clearing !== undefined) ? Boolean(d.diag.enable_gig_clearing) : ((activeB.branch_meta && activeB.branch_meta.enable_gig_clearing !== undefined) ? Boolean(activeB.branch_meta.enable_gig_clearing) : true);
      const orgDisp = (d.diag && d.diag.enable_organic_dynamics !== undefined) ? Boolean(d.diag.enable_organic_dynamics) : ((activeB.branch_meta && activeB.branch_meta.enable_organic_dynamics !== undefined) ? Boolean(activeB.branch_meta.enable_organic_dynamics) : true);
      const livDisp = (d.diag && d.diag.enable_v60_livestock !== undefined) ? Boolean(d.diag.enable_v60_livestock) : ((activeB.branch_meta && activeB.branch_meta.enable_v60_livestock !== undefined) ? Boolean(activeB.branch_meta.enable_v60_livestock) : true);
      const heirDisp = (d.diag && d.diag.enable_v60_heirloom !== undefined) ? Boolean(d.diag.enable_v60_heirloom) : ((activeB.branch_meta && activeB.branch_meta.enable_v60_heirloom !== undefined) ? Boolean(activeB.branch_meta.enable_v60_heirloom) : true);
      const coldDisp = (d.diag && d.diag.enable_v60_cold_chain !== undefined) ? Boolean(d.diag.enable_v60_cold_chain) : ((activeB.branch_meta && activeB.branch_meta.enable_v60_cold_chain !== undefined) ? Boolean(activeB.branch_meta.enable_v60_cold_chain) : true);
      const socDisp = (d.diag && d.diag.enable_v60_social_forage !== undefined) ? Boolean(d.diag.enable_v60_social_forage) : ((activeB.branch_meta && activeB.branch_meta.enable_v60_social_forage !== undefined) ? Boolean(activeB.branch_meta.enable_v60_social_forage) : true);
      const relDisp = Boolean((d.diag && d.diag.enable_targeted_food_relief !== undefined) ? d.diag.enable_targeted_food_relief : (activeB.branch_meta && activeB.branch_meta.enable_targeted_food_relief));
      const rentEvDisp = Boolean((d.diag && d.diag.enable_rent_tax_evasion !== undefined) ? d.diag.enable_rent_tax_evasion : (activeB.branch_meta && activeB.branch_meta.enable_rent_tax_evasion));
      const visDisp = (d.diag && d.diag.enable_realistic_visibility !== undefined) ? Boolean(d.diag.enable_realistic_visibility) : ((activeB.branch_meta && activeB.branch_meta.enable_realistic_visibility !== undefined) ? Boolean(activeB.branch_meta.enable_realistic_visibility) : true);
      const audDisp = Boolean((d.diag && d.diag.enable_bank_audits !== undefined) ? d.diag.enable_bank_audits : (activeB.branch_meta && activeB.branch_meta.enable_bank_audits));
      const stsDisp = Boolean((d.diag && d.diag.enable_mkt_stats_bureau !== undefined) ? d.diag.enable_mkt_stats_bureau : (activeB.branch_meta && activeB.branch_meta.enable_mkt_stats_bureau));
      const survDisp = (d.diag && d.diag.enable_active_survival !== undefined) ? Boolean(d.diag.enable_active_survival) : ((activeB.branch_meta && activeB.branch_meta.enable_active_survival !== undefined) ? Boolean(activeB.branch_meta.enable_active_survival) : true);
      const riotDisp = (d.diag && d.diag.enable_food_riots !== undefined) ? Boolean(d.diag.enable_food_riots) : ((activeB.branch_meta && activeB.branch_meta.enable_food_riots !== undefined) ? Boolean(activeB.branch_meta.enable_food_riots) : true);
      const erasDisp = (d.diag && d.diag.enable_historical_eras !== undefined) ? Boolean(d.diag.enable_historical_eras) : ((activeB.branch_meta && activeB.branch_meta.enable_historical_eras !== undefined) ? Boolean(activeB.branch_meta.enable_historical_eras) : true);
      const curEraDisp = (d.diag && d.diag.current_era) ? Number(d.diag.current_era) : 0;
      const specBDisp = (d.diag && d.diag.enable_speculator_banks !== undefined) ? Boolean(d.diag.enable_speculator_banks) : ((activeB.branch_meta && activeB.branch_meta.enable_speculator_banks !== undefined) ? Boolean(activeB.branch_meta.enable_speculator_banks) : true);
      const usuryDisp = (d.diag && d.diag.usury_cap_pct !== undefined) ? Number(d.diag.usury_cap_pct) : ((activeB.branch_meta && activeB.branch_meta.usury_cap_pct !== undefined) ? Number(activeB.branch_meta.usury_cap_pct) : 36.0);
      const crimDisp = (d.diag && d.diag.enable_criminal_record !== undefined) ? Boolean(d.diag.enable_criminal_record) : ((activeB.branch_meta && activeB.branch_meta.enable_criminal_record !== undefined) ? Boolean(activeB.branch_meta.enable_criminal_record) : true);
      const ad0Disp = (d.diag && d.diag.init_adults) || (activeB.branch_meta && activeB.branch_meta.init_adults) || 1000;
      const actBanksNow = (d.diag && d.diag.active_banks_cnt) || Object.keys(d.banks || {}).length || 2;
      const legTags = [];
      if (rdLegDisp) legTags.push('RD/K');
      if (!beaDisp) legTags.push('OldDepr');
      if (!futDisp) legTags.push('NoFut');
      else if (!deepFutDisp) legTags.push('Stage1Fut');
      if (!maDisp) legTags.push('NoMA');
      if (!dynBDisp) legTags.push('2Banks');
      if (!schDisp) legTags.push('OldSch');
      if (!gigDisp) legTags.push('OldGig');
      if (!orgDisp) legTags.push('OldOrg');
      const v60OffTags = [];
      if (!livDisp) v60OffTags.push('NoLiv');
      if (!heirDisp) v60OffTags.push('NoHeir');
      if (!coldDisp) v60OffTags.push('NoCold');
      if (!socDisp) v60OffTags.push('NoSoc');
      const v62OffTags = [];
      if (!survDisp) v62OffTags.push('NoSurv');
      if (!riotDisp) v62OffTags.push('NoRiots');
      const rdSpdTag = (!rdLegDisp && Math.abs(rdSpdDisp - 1.0) > 1e-6) ? ` • R&D ${fmtNum(rdSpdDisp, 2)}×` : '';
      const relTag = relDisp ? ' • FoodRelief' : '';
      const rentEvTag = rentEvDisp ? ` • RentCheat(${fmtNum((d.diag && d.diag.rent_evaded_share_pct) || 0, 0)}%)` : '';
      const visTag = !visDisp ? ' • Omniscient' : '';
      const audTag = audDisp ? ' • BankAudits' : '';
      const stsTag = stsDisp ? ' • StatsBureau' : '';
      const eraTag = erasDisp ? ` • Era ${curEraDisp || 1}` : '';
      const specTag = specBDisp ? ` • SpecBanks(${fmtNum(usuryDisp, 0)}% cap)` : '';
      const crimTag = !crimDisp ? ' • NoCrimRec' : '';
      const verTag = (erasDisp || specBDisp || crimDisp)
        ? (visDisp ? 'v6.3' : 'v6.3-Omni')
        : ((survDisp && riotDisp) ? (visDisp ? 'v6.2' : 'v6.2-Omni') : (visDisp ? 'v6.1' : 'v6.0'));
      const offAll = v60OffTags.concat((survDisp || riotDisp) ? v62OffTags : []);
      const v60BadgeStr = (legTags.length === 0 && offAll.length === 0
        ? ` • ${verTag} (${actBanksNow} Banks${ad0Disp !== 1000 ? `, ${ad0Disp}ad` : ''})`
        : (legTags.length === 0 && offAll.length > 0
          ? ` • ${verTag}(${offAll.join(',')})`
          : ((!dynBDisp && !schDisp && !gigDisp && !orgDisp && !rdLegDisp && beaDisp && futDisp && maDisp)
            ? ' • v5.8 Realism'
            : ` • Legacy(${legTags.concat(v60OffTags).join(',')})`))) + eraTag + specTag + crimTag + rdSpdTag + visTag + relTag + audTag + stsTag + rentEvTag;
      document.getElementById('regimeLiveBadge').textContent =
        `${REGIME_LABELS[regKey] || regKey}${regBadgeExtra} • ${iorFlag ? (siorFlag ? 'IOR Sterilized' : 'IOR On') : 'IOR Off'} • Coupling ${fmtNum(scDisp, 2)}×${tpBadgeStr} • Pantry ${fmtNum(spDisp, 1)}×${feDisp ? ' • FoodExtrap(1q)' : ''}${realDemoDisp ? ' • RealPop(t=0)' : ''}${v60BadgeStr}`;
      updateForkHint(actName, selYear, activeB.summary.years);

      document.getElementById('branchBar').innerHTML = BRANCHES.map((b, bi) => {
        const isAct = bi === activeBranchIdx;
        const col = pal[bi % pal.length];
        return `<button data-bidx="${bi}" class="b-pill px-2.5 py-1 rounded-lg text-xs font-medium inline-flex items-center gap-1.5 border ${isAct ? 'bg-[var(--primary)] text-[var(--primary-foreground)] border-transparent' : 'bg-[var(--secondary)] text-[var(--foreground)] border-[var(--border)]'}"><span class="w-2 h-2 rounded-full" style="background:${col}"></span>${bName(b, bi)}</button>`;
      }).join('');
      document.querySelectorAll('.b-pill').forEach(btn => {
        btn.addEventListener('click', () => {
          activeBranchIdx = Number(btn.dataset.bidx);
          renderAll();
        });
      });

      const ovBtn = document.getElementById('overlayBtn');
      if (BRANCHES.length > 1) {
        ovBtn.style.display = '';
        ovBtn.textContent = overlayBranches ? 'Charts: Comparing All Branches' : 'Charts: Single-Branch Breakdown';
        ovBtn.className = 'px-2.5 py-1 rounded-lg text-xs font-medium border ' + (
          overlayBranches
            ? 'bg-[var(--primary)] text-[var(--primary-foreground)] border-transparent'
            : 'bg-[var(--card)] text-[var(--muted-foreground)] border-[var(--border)]'
        );
      } else {
        ovBtn.style.display = 'none';
      }

      document.querySelectorAll('.tab-btn').forEach(btn => {
        const active = btn.dataset.tab === activeTab;
        btn.className = 'tab-btn px-3 py-1.5 rounded-lg transition-colors ' + (
          active
            ? 'bg-[var(--primary)] text-[var(--primary-foreground)]'
            : 'bg-[var(--card)] text-[var(--muted-foreground)] border border-[var(--border)]'
        );
      });

      renderBranchCompare();
      renderKpis(d);
      renderTabContent(activeB, d);
      if (window.MacroSimGlossary && typeof window.MacroSimGlossary.annotate === 'function') {
        window.MacroSimGlossary.annotate(document.body);
      }
    }

    document.getElementById('qSlider').addEventListener('input', (ev) => {
      curQ = Number(ev.target.value);
      renderAll();
    });

    document.getElementById('overlayBtn').addEventListener('click', () => {
      overlayBranches = !overlayBranches;
      renderAll();
    });

    const maxQInit = Math.max(...BRANCHES.map(b => b.quarters[b.quarters.length - 1].q));
    const jumps = maxQInit > 120
      ? [1, 40, 120, 240, 360, 480, maxQInit].filter((q, idx, arr) => q <= maxQInit && arr.indexOf(q) === idx)
      : [1, 20, 40, 60, 80, 100, 120].filter(q => q <= maxQInit);
    document.getElementById('quickJumps').innerHTML = jumps.map(jq =>
      `<button data-jq="${jq}" class="jump-btn px-2 py-1 rounded-md border border-[var(--border)] bg-[var(--secondary)] text-[var(--foreground)] font-mono">Q${jq}</button>`
    ).join('');
    document.querySelectorAll('.jump-btn').forEach(b => {
      b.addEventListener('click', () => {
        curQ = Number(b.dataset.jq);
        renderAll();
      });
    });

    document.querySelectorAll('.tab-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        activeTab = btn.dataset.tab;
        renderAll();
      });
    });

    const playBtn = document.getElementById('playBtn');
    playBtn.addEventListener('click', () => {
      if (playTimer) {
        clearInterval(playTimer);
        playTimer = null;
        playBtn.textContent = 'Play';
      } else {
        const ticks = allQuarterTicks();
        let idx = Math.max(0, ticks.findIndex(q => q >= curQ));
        if (idx >= ticks.length - 1) idx = 0;
        playBtn.textContent = 'Pause';
        playTimer = setInterval(() => {
          idx++;
          if (idx >= ticks.length) {
            idx = ticks.length - 1;
            clearInterval(playTimer);
            playTimer = null;
            playBtn.textContent = 'Play';
          }
          curQ = ticks[idx];
          renderAll();
        }, 140);
      }
    });

    function getMenuPayload() {
      const reg = document.getElementById('monRegimeSelect').value;
      const tgt = parseFloat(document.getElementById('monTargetInput').value);
      const fed = parseFloat(document.getElementById('fedRateInput').value);
      const tax = parseFloat(document.getElementById('taxTopInput').value);
      const rrr = parseFloat(document.getElementById('rrrInput').value);
      const scRaw = parseFloat(document.getElementById('spendingCouplingSlider').value);
      const scVal = Number.isFinite(scRaw) ? Math.max(0.0, scRaw) : 1.0;
      const payIor = document.getElementById('payIorToggle').checked;
      const sterilizeIor = payIor && document.getElementById('sterilizeIorToggle').checked;
      const goldCover = parseFloat(document.getElementById('goldCoverSelect').value);
      const goldMining = document.getElementById('goldMiningSelect').value;
      const goldHoarding = document.getElementById('goldHoardingToggle').checked;
      const goldShock = document.getElementById('goldShockSelect').value;
      const realisticDemo = document.getElementById('realisticDemoToggle').checked;
      const spRaw = parseFloat(document.getElementById('staplePantrySlider').value);
      const spVal = Number.isFinite(spRaw) ? Math.max(0.0, spRaw) : 2.0;
      const foodExtrap = document.getElementById('foodExtrapToggle').checked;
      const tpRaw = parseFloat(document.getElementById('taxProgSlider').value);
      const tpVal = Number.isFinite(tpRaw) ? Math.max(-0.5, Math.min(2.5, tpRaw)) : 1.0;
      const rdDivCap = !document.getElementById('rdFixedToggle').checked;
      const rdSpdRaw = parseFloat(document.getElementById('rdSpeedSlider').value);
      const rdSpdVal = Number.isFinite(rdSpdRaw) ? Math.max(0.25, Math.min(4.00, rdSpdRaw)) : 1.0;
      const useBeaDepr = document.getElementById('beaDeprToggle').checked;
      const enableMa = document.getElementById('goingConcernMaToggle').checked;
      const enableDynBanks = document.getElementById('dynBanksToggle').checked;
      const initBanksRaw = parseInt(document.getElementById('initBanksInput').value || '4', 10);
      const initBanksVal = Number.isFinite(initBanksRaw) ? Math.max(2, Math.min(12, initBanksRaw)) : 4;
      const enableSmoothSch = document.getElementById('smoothFiscSchoolToggle').checked;
      const enableGig = document.getElementById('gigClearingToggle').checked;
      const enableOrg = document.getElementById('organicDynToggle').checked;
      const initAdultsRaw = parseInt(document.getElementById('initAdultsSelect').value || '1000', 10);
      const initAdultsVal = Number.isFinite(initAdultsRaw) ? Math.max(200, initAdultsRaw) : 1000;
      const enableV60Liv = document.getElementById('v60LivestockToggle').checked;
      const enableV60Heir = document.getElementById('v60HeirloomToggle').checked;
      const enableV60Cold = document.getElementById('v60ColdChainToggle').checked;
      const enableV60Soc = document.getElementById('v60SocialForageToggle').checked;
      const enableFoodRel = document.getElementById('v60FoodReliefToggle').checked;
      const enableRentEv = document.getElementById('rentEvasionToggle').checked;
      const enableRealVis = document.getElementById('realisticVisToggle').checked;
      const enableBankAud = document.getElementById('bankAuditsToggle').checked;
      const enableStatsBur = document.getElementById('statsBureauToggle').checked;
      const enableActSurv = document.getElementById('activeSurvivalToggle').checked;
      const enableFoodRiots = document.getElementById('foodRiotsToggle').checked;
      const enableHistEras = document.getElementById('historicalErasToggle').checked;
      const histEraMode = document.getElementById('historicalEraModeSelect').value || 'endogenous';
      const enableSpecBanks = document.getElementById('speculatorBanksToggle').checked;
      const usuryRaw = parseFloat(document.getElementById('usuryCapSlider').value);
      const usuryCapVal = Number.isFinite(usuryRaw) ? Math.max(1.0, usuryRaw) : 36.0;
      const enableCrimRec = document.getElementById('criminalRecordToggle').checked;
      const initGrainQtrs = enableV60Soc ? 0.85 : 0.0;
      const defTgt = reg === 'taylor_rule' ? 2.0 : (reg === 'gold_standard' ? 1.5 : 4.0);
      return {
        monetary_regime: reg,
        monetary_target_pct: Number.isFinite(tgt) ? tgt : defTgt,
        fed: Number.isFinite(fed) ? fed : 4.5,
        tax_top: Number.isFinite(tax) ? tax : 35.0,
        reserve_req: Number.isFinite(rrr) ? rrr : 10.0,
        spending_coupling: scVal,
        coupled_spending: scVal > 0.0,
        pay_ior: payIor,
        sterilize_ior: sterilizeIor,
        gold_cover_pct: Number.isFinite(goldCover) ? goldCover : 40.0,
        gold_mining_mode: goldMining || 'elastic',
        gold_hoarding_runs: goldHoarding,
        gold_shock_mode: goldShock || 'none',
        realistic_init_demographics: realisticDemo,
        staple_pantry_mult: spVal,
        food_price_extrapolation: foodExtrap,
        tax_progressivity: tpVal,
        rd_divide_by_capital: rdDivCap,
        rd_speed_mult: rdSpdVal,
        use_bea_depreciation: useBeaDepr,
        enable_grain_futures: true,
        enable_deep_futures: true,
        enable_going_concern_ma: enableMa,
        enable_dynamic_banking: enableDynBanks,
        init_banks: initBanksVal,
        enable_smooth_fiscal_school: enableSmoothSch,
        enable_gig_clearing: enableGig,
        enable_organic_dynamics: enableOrg,
        init_adults: initAdultsVal,
        init_merchant_grain_qtrs: initGrainQtrs,
        enable_v60_livestock: enableV60Liv,
        enable_v60_heirloom: enableV60Heir,
        enable_v60_cold_chain: enableV60Cold,
        enable_v60_social_forage: enableV60Soc,
        enable_targeted_food_relief: enableFoodRel,
        enable_rent_tax_evasion: enableRentEv,
        enable_realistic_visibility: enableRealVis,
        enable_bank_audits: enableBankAud,
        enable_mkt_stats_bureau: enableStatsBur,
        enable_active_survival: enableActSurv,
        enable_food_riots: enableFoodRiots,
        enable_historical_eras: enableHistEras,
        historical_era_mode: histEraMode,
        enable_speculator_banks: enableSpecBanks,
        usury_cap_pct: usuryCapVal,
        enable_criminal_record: enableCrimRec,
      };
    }

    function updateSpendingCouplingUI() {
      const slider = document.getElementById('spendingCouplingSlider');
      const sc = Math.max(0.0, parseFloat(slider.value) || 0.0);
      const taxTop = parseFloat(document.getElementById('taxTopInput').value);
      const taxEff = Number.isFinite(taxTop) ? taxTop : 35.0;
      const taxMult = taxEff / 38.0;
      let baseFisc = 1.0;
      let formulaStr = '';
      if (sc === 0.0) {
        baseFisc = 1.0;
        formulaStr = `0.00× → base_fisc = 1.00 (Decoupled)`;
      } else if (Math.abs(sc - 1.0) < 1e-6) {
        baseFisc = 0.72 + 0.28 * taxMult;
        formulaStr = `1.00× → 0.72 + 0.28·tax_mult (base_fisc ${baseFisc.toFixed(2)}× @ Tax ${taxEff.toFixed(0)}%)`;
      } else {
        baseFisc = Math.max(0.10, 1.0 + sc * 0.28 * (taxMult - 1.0));
        formulaStr = `${sc.toFixed(2)}× → 1 + ${sc.toFixed(2)}·0.28·(tax_mult−1) (base_fisc ${baseFisc.toFixed(2)}× @ Tax ${taxEff.toFixed(0)}%)`;
      }
      document.getElementById('spendingCouplingVal').textContent = `${sc.toFixed(2)}×`;
      document.getElementById('spendingCouplingFormula').textContent = formulaStr;
      document.querySelectorAll('.sc-preset').forEach(btn => {
        const pv = parseFloat(btn.dataset.sc);
        const isOn = Math.abs(pv - sc) < 1e-6;
        btn.className = 'sc-preset px-2 py-0.5 rounded-md border text-[11px] font-medium cursor-pointer ' + (
          isOn
            ? 'bg-[var(--primary)] text-[var(--primary-foreground)] border-transparent'
            : 'border-[var(--border)] bg-[var(--secondary)] text-[var(--foreground)]'
        );
      });
    }

    function updateTaxProgUI() {
      const tpSlider = document.getElementById('taxProgSlider');
      const tpRaw = parseFloat(tpSlider.value);
      const tp = Number.isFinite(tpRaw) ? Math.max(-0.5, Math.min(2.5, tpRaw)) : 1.0;
      const taxTop = parseFloat(document.getElementById('taxTopInput').value);
      const taxEff = Number.isFinite(taxTop) ? taxTop : 35.0;
      const mult = taxEff / 38.0;
      const base = [0.165, 0.240, 0.315, 0.380];
      const piv = 0.250;
      const rates = base.map(b => {
        const raw = Math.abs(tp - 1.0) < 1e-9 ? (b * mult) : ((piv + tp * (b - piv)) * mult);
        return Math.min(90.0, Math.max(0.0, raw * 100.0));
      });
      let lbl = '';
      if (tp < -0.01) lbl = 'Regr';
      else if (Math.abs(tp) < 1e-6) lbl = 'Flat';
      else if (Math.abs(tp - 0.5) < 1e-6) lbl = 'Mild';
      else if (Math.abs(tp - 1.0) < 1e-6) lbl = 'Std';
      else if (Math.abs(tp - 1.5) < 1e-6) lbl = 'Steep';
      else if (Math.abs(tp - 2.0) < 1e-6) lbl = 'Postwar';
      else if (tp >= 2.49) lbl = 'Ultra';
      document.getElementById('taxProgVal').textContent = lbl ? `${tp.toFixed(2)} ${lbl}` : tp.toFixed(2);
      document.getElementById('taxProgBrackets').textContent =
        `B1 ${rates[0].toFixed(1)}% / B2 ${rates[1].toFixed(1)}% / B3 ${rates[2].toFixed(1)}% / B4 ${rates[3].toFixed(1)}%`;
      document.querySelectorAll('.tp-preset').forEach(btn => {
        const pv = parseFloat(btn.dataset.tp);
        const isOn = Math.abs(pv - tp) < 1e-6;
        btn.className = 'tp-preset px-2 py-0.5 rounded-md border text-[11px] font-medium cursor-pointer ' + (
          isOn
            ? 'bg-[var(--primary)] text-[var(--primary-foreground)] border-transparent'
            : 'border-[var(--border)] bg-[var(--secondary)] text-[var(--foreground)]'
        );
      });
    }

    function updateStaplePantryUI() {
      const spSlider = document.getElementById('staplePantrySlider');
      const sp = Math.max(0.0, parseFloat(spSlider.value) || 2.0);
      document.getElementById('staplePantryVal').textContent = `${sp.toFixed(1)}×`;
      document.querySelectorAll('.sp-preset').forEach(btn => {
        const pv = parseFloat(btn.dataset.sp);
        const isOn = Math.abs(pv - sp) < 1e-6;
        btn.className = 'sp-preset px-2 py-0.5 rounded-md border text-[11px] font-medium cursor-pointer ' + (
          isOn
            ? 'bg-[var(--primary)] text-[var(--primary-foreground)] border-transparent'
            : 'border-[var(--border)] bg-[var(--secondary)] text-[var(--foreground)]'
        );
      });
    }

    function updateRdSpeedUI() {
      const sl = document.getElementById('rdSpeedSlider');
      const raw = parseFloat(sl.value);
      const rds = Number.isFinite(raw) ? Math.max(0.25, Math.min(4.00, raw)) : 1.0;
      const rdFixedOn = document.getElementById('rdFixedToggle').checked;
      sl.disabled = !rdFixedOn;
      document.getElementById('rdSpeedBar').style.opacity = rdFixedOn ? '1.0' : '0.45';
      document.getElementById('rdSpeedVal').textContent = `${rds.toFixed(rds % 0.5 === 0 ? 1 : 2)}×`;
      document.getElementById('rdSpeedHint').textContent = rdFixedOn
        ? `v6.0 calibrated ${rds.toFixed(2)}× (= legacy ${Math.round(rds * 25)}% power)${Math.abs(rds - 1.0) < 1e-6 ? ' — Default' : ''}`
        : 'Disabled while Legacy R&D/K is active';
      document.querySelectorAll('.rds-preset').forEach(btn => {
        const pv = parseFloat(btn.dataset.rds);
        const isOn = Math.abs(pv - rds) < 1e-6;
        btn.className = 'rds-preset px-2 py-0.5 rounded-md border text-[11px] font-medium cursor-pointer ' + (
          isOn
            ? 'bg-[var(--primary)] text-[var(--primary-foreground)] border-transparent'
            : 'border-[var(--border)] bg-[var(--secondary)] text-[var(--foreground)]'
        );
      });
    }

    function syncMenuControlsUI() {
      const reg = document.getElementById('monRegimeSelect').value;
      const payIor = document.getElementById('payIorToggle').checked;
      const isGold = reg === 'gold_standard';
      const goldMining = document.getElementById('goldMiningSelect').value;
      const goldBar = document.getElementById('goldControlsBar');
      if (isGold) {
        goldBar.classList.remove('hidden');
        goldBar.classList.add('flex');
      } else {
        goldBar.classList.add('hidden');
        goldBar.classList.remove('flex');
      }
      document.getElementById('monTargetWrap').style.opacity = (reg === 'fixed_rate' || (isGold && goldMining === 'elastic')) ? '0.45' : '1.0';
      document.getElementById('fedRateWrap').style.opacity = reg === 'fixed_rate' ? '1.0' : '0.55';
      const sToggle = document.getElementById('sterilizeIorToggle');
      sToggle.disabled = !payIor;
      if (!payIor) sToggle.checked = false;
      document.getElementById('sterilizeIorWrap').style.opacity = payIor ? '1.0' : '0.45';
      updateSpendingCouplingUI();
      updateTaxProgUI();
      updateStaplePantryUI();
      updateRdSpeedUI();
      const ucVal = parseFloat(document.getElementById('usuryCapSlider').value) || 36.0;
      document.getElementById('usuryCapVal').textContent = `${Math.round(ucVal)}%`;
      document.getElementById('historicalEraModeSelect').disabled = !document.getElementById('historicalErasToggle').checked;
      document.getElementById('usuryCapSlider').disabled = !document.getElementById('speculatorBanksToggle').checked;
      document.querySelectorAll('.uc-preset').forEach(btn => {
        const pv = parseFloat(btn.dataset.uc);
        const isOn = Math.abs(pv - ucVal) < 1e-6;
        btn.className = 'uc-preset px-1.5 py-0.5 rounded-md border text-[11px] font-medium cursor-pointer ' + (
          isOn
            ? 'bg-[var(--primary)] text-[var(--primary-foreground)] border-transparent'
            : 'border-[var(--border)] bg-[var(--secondary)] text-[var(--foreground)]'
        );
      });
      const activeB = BRANCHES[activeBranchIdx];
      const actName = bName(activeB, activeBranchIdx);
      updateForkHint(actName, Math.max(1, Math.floor(curQ / 4)), activeB.summary.years);
    }

    function updateForkHint(actName, selYear, years) {
      const p = getMenuPayload();
      const bOut = (document.getElementById('newBranchInput').value || '').trim() || `branch_y${selYear}`;
      let regFlags = `--fed ${p.fed}`;
      if (p.monetary_regime === 'gold_standard') {
        const hoardFlag = p.gold_hoarding_runs ? '--gold-hoarding-runs' : '--no-gold-hoarding-runs';
        const shockFlag = p.gold_shock_mode !== 'none' ? ` --gold-shock-mode ${p.gold_shock_mode}` : '';
        const tgtFlag = p.gold_mining_mode === 'fixed' ? ` --monetary-target-pct ${p.monetary_target_pct}` : '';
        regFlags = `--monetary-regime gold_standard --gold-cover-pct ${p.gold_cover_pct} --gold-mining-mode ${p.gold_mining_mode} ${hoardFlag}${shockFlag}${tgtFlag}`;
      } else if (p.monetary_regime !== 'fixed_rate') {
        regFlags = `--monetary-regime ${p.monetary_regime} --monetary-target-pct ${p.monetary_target_pct}`;
      }
      const iorFlags = p.pay_ior ? (p.sterilize_ior ? ' --pay-ior --sterilize-ior' : ' --pay-ior') : '';
      const scFlag = Math.abs(p.spending_coupling - 1.0) > 1e-6 ? ` --spending-coupling ${p.spending_coupling.toFixed(2)}` : '';
      const demoFlag = p.realistic_init_demographics ? ' --realistic-init-demographics' : '';
      const spFlag = Math.abs(p.staple_pantry_mult - 2.0) > 1e-6 ? ` --staple-pantry-mult ${p.staple_pantry_mult.toFixed(1)}` : '';
      const feFlag = p.food_price_extrapolation ? ' --food-price-extrapolation' : '';
      const tpFlag = Math.abs(p.tax_progressivity - 1.0) > 1e-6 ? ` --tax-progressivity ${p.tax_progressivity.toFixed(2)}` : '';
      const rdFlag = p.rd_divide_by_capital
        ? ' --rd-divide-by-capital'
        : (Math.abs(p.rd_speed_mult - 1.0) > 1e-6 ? ` --rd-speed-mult ${p.rd_speed_mult.toFixed(2)}` : '');
      const beaFlag = !p.use_bea_depreciation ? ' --no-use-bea-depreciation' : '';
      const maFlag = !p.enable_going_concern_ma ? ' --no-enable-going-concern-ma' : '';
      const dynBFlag = !p.enable_dynamic_banking ? ' --no-enable-dynamic-banking' : (p.init_banks !== (p.init_adults >= 2500 ? 6 : 4) ? ` --init-banks ${p.init_banks}` : '');
      const schFlag = !p.enable_smooth_fiscal_school ? ' --no-enable-smooth-fiscal-school' : '';
      const gigFlag = !p.enable_gig_clearing ? ' --no-enable-gig-clearing' : '';
      const orgFlag = !p.enable_organic_dynamics ? ' --no-enable-organic-dynamics' : '';
      const adFlag = p.init_adults !== 1000 ? ` --init-adults ${p.init_adults}` : '';
      const livFlag = !p.enable_v60_livestock ? ' --no-enable-v60-livestock' : '';
      const heirFlag = !p.enable_v60_heirloom ? ' --no-enable-v60-heirloom' : '';
      const coldFlag = !p.enable_v60_cold_chain ? ' --no-enable-v60-cold-chain' : '';
      const socFlag = !p.enable_v60_social_forage ? ' --no-enable-v60-social-forage --init-merchant-grain-qtrs 0.0' : '';
      const relFlag = p.enable_targeted_food_relief ? ' --enable-targeted-food-relief' : '';
      const rentEvFlag = p.enable_rent_tax_evasion ? ' --rent-tax-evasion' : '';
      const visFlag = !p.enable_realistic_visibility ? ' --no-enable-realistic-visibility' : '';
      const audFlag = p.enable_bank_audits ? ' --enable-bank-audits' : '';
      const stsFlag = p.enable_mkt_stats_bureau ? ' --enable-mkt-stats-bureau' : '';
      const survFlag = !p.enable_active_survival ? ' --no-enable-active-survival' : '';
      const riotFlag = !p.enable_food_riots ? ' --no-enable-food-riots' : '';
      const erasFlag = !p.enable_historical_eras ? ' --no-enable-historical-eras' : (p.historical_era_mode !== 'endogenous' ? ` --historical-era-mode ${p.historical_era_mode}` : '');
      const specFlag = !p.enable_speculator_banks ? ' --no-enable-speculator-banks' : (Math.abs(p.usury_cap_pct - 36.0) > 1e-6 ? ` --usury-cap-pct ${p.usury_cap_pct}` : '');
      const crimFlag = !p.enable_criminal_record ? ' --no-enable-criminal-record' : '';
      document.getElementById('forkHint').textContent =
        `CLI Fork @ Yr ${selYear}:  .venv/bin/python explorer_v53.py --fork-from ${actName}:${selYear} --branch ${bOut} --years ${years} ${regFlags} --tax-top ${p.tax_top}${tpFlag} --reserve-req ${p.reserve_req}${scFlag}${iorFlags}${demoFlag}${spFlag}${feFlag}${rdFlag}${beaFlag}${maFlag}${dynBFlag}${schFlag}${gigFlag}${orgFlag}${adFlag}${livFlag}${heirFlag}${coldFlag}${socFlag}${visFlag}${survFlag}${riotFlag}${erasFlag}${specFlag}${crimFlag}${relFlag}${audFlag}${stsFlag}${rentEvFlag}`;
    }

    async function callLiveApi(endpoint, body) {
      const msgEl = document.getElementById('apiStatusMsg');
      msgEl.textContent = `Running ${endpoint}...`;
      try {
        const resp = await fetch(endpoint, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body),
        });
        const data = await resp.json();
        if (!resp.ok || data.error) {
          msgEl.textContent = `Error: ${data.error || resp.statusText}`;
          return;
        }
        RAW = data;
        BRANCHES = RAW.branches ? RAW.branches : [RAW];
        activeBranchIdx = Math.max(0, BRANCHES.findIndex(b => (b.branch_meta && b.branch_meta.name) === RAW.active_branch));
        if (activeBranchIdx < 0) activeBranchIdx = 0;
        const qs = BRANCHES[activeBranchIdx].quarters;
        if (qs && qs.length) curQ = qs[qs.length - 1].q;
        overlayBranches = BRANCHES.length > 1;
        msgEl.textContent = `Updated (${BRANCHES.length} branch${BRANCHES.length === 1 ? '' : 'es'}, Q${curQ})`;
        renderAll();
      } catch (err) {
        msgEl.textContent = 'Offline static HTML — run explorer_v53.py --serve for live /api controls';
      }
    }

    document.getElementById('monRegimeSelect').addEventListener('change', (ev) => {
      const reg = ev.target.value;
      const tgtEl = document.getElementById('monTargetInput');
      if (!monTargetUserEdited) {
        tgtEl.value = reg === 'taylor_rule' ? '2.0' : (reg === 'gold_standard' ? '1.5' : '4.0');
      } else if (reg === 'taylor_rule' && (parseFloat(tgtEl.value) === 4.0 || parseFloat(tgtEl.value) === 1.5)) {
        tgtEl.value = '2.0';
      } else if (reg === 'gold_standard' && (parseFloat(tgtEl.value) === 4.0 || parseFloat(tgtEl.value) === 2.0)) {
        tgtEl.value = '1.5';
      } else if (reg !== 'taylor_rule' && reg !== 'fixed_rate' && reg !== 'gold_standard' && (parseFloat(tgtEl.value) === 2.0 || parseFloat(tgtEl.value) === 1.5)) {
        tgtEl.value = '4.0';
      }
      syncMenuControlsUI();
    });
    document.getElementById('monTargetInput').addEventListener('input', () => { monTargetUserEdited = true; syncMenuControlsUI(); });
    ['fedRateInput', 'taxTopInput', 'rrrInput', 'spendingCouplingSlider', 'taxProgSlider', 'rentEvasionToggle', 'payIorToggle', 'sterilizeIorToggle', 'newBranchInput', 'goldCoverSelect', 'goldMiningSelect', 'goldHoardingToggle', 'goldShockSelect', 'realisticDemoToggle', 'staplePantrySlider', 'foodExtrapToggle', 'rdFixedToggle', 'rdSpeedSlider', 'beaDeprToggle', 'goingConcernMaToggle', 'realisticVisToggle', 'dynBanksToggle', 'initBanksInput', 'smoothFiscSchoolToggle', 'gigClearingToggle', 'organicDynToggle', 'initAdultsSelect', 'v60LivestockToggle', 'v60HeirloomToggle', 'v60ColdChainToggle', 'v60SocialForageToggle', 'activeSurvivalToggle', 'foodRiotsToggle', 'historicalErasToggle', 'historicalEraModeSelect', 'speculatorBanksToggle', 'usuryCapSlider', 'criminalRecordToggle', 'v60FoodReliefToggle', 'bankAuditsToggle', 'statsBureauToggle'].forEach(id => {
      document.getElementById(id).addEventListener('change', syncMenuControlsUI);
      document.getElementById(id).addEventListener('input', syncMenuControlsUI);
    });
    document.getElementById('initAdultsSelect').addEventListener('change', (ev) => {
      const ad = parseInt(ev.target.value || '1000', 10);
      if (document.getElementById('dynBanksToggle').checked) {
        document.getElementById('initBanksInput').value = ad >= 2500 ? '6' : (ad >= 1800 ? '5' : '4');
      }
      syncMenuControlsUI();
    });
    document.getElementById('realismV63Btn').addEventListener('click', () => {
      document.getElementById('rdFixedToggle').checked = true;
      document.getElementById('rdSpeedSlider').value = '1.00';
      document.getElementById('beaDeprToggle').checked = true;
      document.getElementById('goingConcernMaToggle').checked = true;
      document.getElementById('dynBanksToggle').checked = true;
      document.getElementById('smoothFiscSchoolToggle').checked = true;
      document.getElementById('gigClearingToggle').checked = true;
      document.getElementById('organicDynToggle').checked = true;
      document.getElementById('v60LivestockToggle').checked = true;
      document.getElementById('v60HeirloomToggle').checked = true;
      document.getElementById('v60ColdChainToggle').checked = true;
      document.getElementById('v60SocialForageToggle').checked = true;
      document.getElementById('realisticVisToggle').checked = true;
      document.getElementById('activeSurvivalToggle').checked = true;
      document.getElementById('foodRiotsToggle').checked = true;
      document.getElementById('historicalErasToggle').checked = true;
      document.getElementById('historicalEraModeSelect').value = 'endogenous';
      document.getElementById('speculatorBanksToggle').checked = true;
      document.getElementById('usuryCapSlider').value = '36';
      document.getElementById('criminalRecordToggle').checked = true;
      document.getElementById('v60FoodReliefToggle').checked = false;
      document.getElementById('bankAuditsToggle').checked = false;
      document.getElementById('statsBureauToggle').checked = false;
      syncMenuControlsUI();
    });
    document.getElementById('realismV60Btn').addEventListener('click', () => {
      document.getElementById('rdFixedToggle').checked = true;
      document.getElementById('rdSpeedSlider').value = '1.00';
      document.getElementById('beaDeprToggle').checked = true;
      document.getElementById('goingConcernMaToggle').checked = true;
      document.getElementById('dynBanksToggle').checked = true;
      document.getElementById('smoothFiscSchoolToggle').checked = true;
      document.getElementById('gigClearingToggle').checked = true;
      document.getElementById('organicDynToggle').checked = true;
      document.getElementById('v60LivestockToggle').checked = true;
      document.getElementById('v60HeirloomToggle').checked = true;
      document.getElementById('v60ColdChainToggle').checked = true;
      document.getElementById('v60SocialForageToggle').checked = true;
      document.getElementById('realisticVisToggle').checked = true;
      document.getElementById('activeSurvivalToggle').checked = true;
      document.getElementById('foodRiotsToggle').checked = true;
      document.getElementById('historicalErasToggle').checked = false;
      document.getElementById('speculatorBanksToggle').checked = false;
      document.getElementById('criminalRecordToggle').checked = false;
      document.getElementById('v60FoodReliefToggle').checked = false;
      document.getElementById('bankAuditsToggle').checked = false;
      document.getElementById('statsBureauToggle').checked = false;
      syncMenuControlsUI();
    });
    document.getElementById('realismV61Btn').addEventListener('click', () => {
      document.getElementById('rdFixedToggle').checked = true;
      document.getElementById('rdSpeedSlider').value = '1.00';
      document.getElementById('beaDeprToggle').checked = true;
      document.getElementById('goingConcernMaToggle').checked = true;
      document.getElementById('dynBanksToggle').checked = true;
      document.getElementById('smoothFiscSchoolToggle').checked = true;
      document.getElementById('gigClearingToggle').checked = true;
      document.getElementById('organicDynToggle').checked = true;
      document.getElementById('v60LivestockToggle').checked = true;
      document.getElementById('v60HeirloomToggle').checked = true;
      document.getElementById('v60ColdChainToggle').checked = true;
      document.getElementById('v60SocialForageToggle').checked = true;
      document.getElementById('realisticVisToggle').checked = true;
      document.getElementById('activeSurvivalToggle').checked = false;
      document.getElementById('foodRiotsToggle').checked = false;
      document.getElementById('historicalErasToggle').checked = false;
      document.getElementById('speculatorBanksToggle').checked = false;
      document.getElementById('criminalRecordToggle').checked = false;
      document.getElementById('v60FoodReliefToggle').checked = false;
      document.getElementById('bankAuditsToggle').checked = false;
      document.getElementById('statsBureauToggle').checked = false;
      syncMenuControlsUI();
    });
    document.getElementById('realismV59Btn').addEventListener('click', () => {
      document.getElementById('rdFixedToggle').checked = true;
      document.getElementById('rdSpeedSlider').value = '4.00';
      document.getElementById('beaDeprToggle').checked = true;
      document.getElementById('goingConcernMaToggle').checked = true;
      document.getElementById('dynBanksToggle').checked = true;
      document.getElementById('smoothFiscSchoolToggle').checked = true;
      document.getElementById('gigClearingToggle').checked = true;
      document.getElementById('organicDynToggle').checked = true;
      document.getElementById('v60LivestockToggle').checked = false;
      document.getElementById('v60HeirloomToggle').checked = false;
      document.getElementById('v60ColdChainToggle').checked = false;
      document.getElementById('v60SocialForageToggle').checked = false;
      document.getElementById('realisticVisToggle').checked = false;
      document.getElementById('activeSurvivalToggle').checked = false;
      document.getElementById('foodRiotsToggle').checked = false;
      document.getElementById('historicalErasToggle').checked = false;
      document.getElementById('speculatorBanksToggle').checked = false;
      document.getElementById('criminalRecordToggle').checked = false;
      document.getElementById('v60FoodReliefToggle').checked = false;
      document.getElementById('bankAuditsToggle').checked = false;
      document.getElementById('statsBureauToggle').checked = false;
      syncMenuControlsUI();
    });
    document.getElementById('realismV58Btn').addEventListener('click', () => {
      document.getElementById('rdFixedToggle').checked = true;
      document.getElementById('rdSpeedSlider').value = '4.00';
      document.getElementById('beaDeprToggle').checked = true;
      document.getElementById('goingConcernMaToggle').checked = true;
      document.getElementById('dynBanksToggle').checked = false;
      document.getElementById('smoothFiscSchoolToggle').checked = false;
      document.getElementById('gigClearingToggle').checked = false;
      document.getElementById('organicDynToggle').checked = false;
      document.getElementById('v60LivestockToggle').checked = false;
      document.getElementById('v60HeirloomToggle').checked = false;
      document.getElementById('v60ColdChainToggle').checked = false;
      document.getElementById('v60SocialForageToggle').checked = false;
      document.getElementById('realisticVisToggle').checked = false;
      document.getElementById('activeSurvivalToggle').checked = false;
      document.getElementById('foodRiotsToggle').checked = false;
      document.getElementById('historicalErasToggle').checked = false;
      document.getElementById('speculatorBanksToggle').checked = false;
      document.getElementById('criminalRecordToggle').checked = false;
      document.getElementById('v60FoodReliefToggle').checked = false;
      document.getElementById('bankAuditsToggle').checked = false;
      document.getElementById('statsBureauToggle').checked = false;
      syncMenuControlsUI();
    });
    document.getElementById('realismLegacyBtn').addEventListener('click', () => {
      document.getElementById('rdFixedToggle').checked = false;
      document.getElementById('rdSpeedSlider').value = '4.00';
      document.getElementById('beaDeprToggle').checked = false;
      document.getElementById('goingConcernMaToggle').checked = false;
      document.getElementById('dynBanksToggle').checked = false;
      document.getElementById('smoothFiscSchoolToggle').checked = false;
      document.getElementById('gigClearingToggle').checked = false;
      document.getElementById('organicDynToggle').checked = false;
      document.getElementById('v60LivestockToggle').checked = false;
      document.getElementById('v60HeirloomToggle').checked = false;
      document.getElementById('v60ColdChainToggle').checked = false;
      document.getElementById('v60SocialForageToggle').checked = false;
      document.getElementById('realisticVisToggle').checked = false;
      document.getElementById('activeSurvivalToggle').checked = false;
      document.getElementById('foodRiotsToggle').checked = false;
      document.getElementById('historicalErasToggle').checked = false;
      document.getElementById('speculatorBanksToggle').checked = false;
      document.getElementById('criminalRecordToggle').checked = false;
      document.getElementById('v60FoodReliefToggle').checked = false;
      document.getElementById('bankAuditsToggle').checked = false;
      document.getElementById('statsBureauToggle').checked = false;
      syncMenuControlsUI();
    });
    document.querySelectorAll('.tp-preset').forEach(btn => {
      btn.addEventListener('click', () => {
        document.getElementById('taxProgSlider').value = btn.dataset.tp;
        syncMenuControlsUI();
      });
    });
    document.querySelectorAll('.uc-preset').forEach(btn => {
      btn.addEventListener('click', () => {
        document.getElementById('usuryCapSlider').value = btn.dataset.uc;
        syncMenuControlsUI();
      });
    });
    document.querySelectorAll('.sc-preset').forEach(btn => {
      btn.addEventListener('click', () => {
        document.getElementById('spendingCouplingSlider').value = btn.dataset.sc;
        syncMenuControlsUI();
      });
    });
    document.querySelectorAll('.sp-preset').forEach(btn => {
      btn.addEventListener('click', () => {
        document.getElementById('staplePantrySlider').value = btn.dataset.sp;
        syncMenuControlsUI();
      });
    });
    document.querySelectorAll('.rds-preset').forEach(btn => {
      btn.addEventListener('click', () => {
        document.getElementById('rdFixedToggle').checked = true;
        document.getElementById('rdSpeedSlider').value = btn.dataset.rds;
        syncMenuControlsUI();
      });
    });
    (() => {
      const initB = BRANCHES[activeBranchIdx];
      const initSc = (initB && initB.branch_meta && initB.branch_meta.spending_coupling !== undefined)
        ? initB.branch_meta.spending_coupling
        : (initB && initB.quarters && initB.quarters.length && initB.quarters[initB.quarters.length - 1].diag && initB.quarters[initB.quarters.length - 1].diag.spending_coupling !== undefined
          ? initB.quarters[initB.quarters.length - 1].diag.spending_coupling
          : 1.0);
      document.getElementById('spendingCouplingSlider').value = String(initSc);
      const initRealDemo = Boolean(
        (initB && initB.branch_meta && initB.branch_meta.realistic_init_demographics)
        || (initB && initB.quarters && initB.quarters.length && initB.quarters[initB.quarters.length - 1].diag && initB.quarters[initB.quarters.length - 1].diag.realistic_init_demographics)
      );
      document.getElementById('realisticDemoToggle').checked = initRealDemo;
      const initSp = (initB && initB.branch_meta && initB.branch_meta.staple_pantry_mult !== undefined)
        ? initB.branch_meta.staple_pantry_mult
        : (initB && initB.quarters && initB.quarters.length && initB.quarters[initB.quarters.length - 1].diag && initB.quarters[initB.quarters.length - 1].diag.staple_pantry_mult !== undefined
          ? initB.quarters[initB.quarters.length - 1].diag.staple_pantry_mult
          : 2.0);
      document.getElementById('staplePantrySlider').value = String(initSp);
      const initFe = Boolean(
        (initB && initB.branch_meta && initB.branch_meta.food_price_extrapolation)
        || (initB && initB.quarters && initB.quarters.length && initB.quarters[initB.quarters.length - 1].diag && initB.quarters[initB.quarters.length - 1].diag.food_price_extrapolation)
      );
      document.getElementById('foodExtrapToggle').checked = initFe;
      const initTp = (initB && initB.branch_meta && initB.branch_meta.tax_progressivity !== undefined)
        ? initB.branch_meta.tax_progressivity
        : (initB && initB.quarters && initB.quarters.length && initB.quarters[initB.quarters.length - 1].diag && initB.quarters[initB.quarters.length - 1].diag.tax_progressivity !== undefined
          ? initB.quarters[initB.quarters.length - 1].diag.tax_progressivity
          : 1.0);
      document.getElementById('taxProgSlider').value = String(initTp);
      const lastDInit = (initB && initB.quarters && initB.quarters.length && initB.quarters[initB.quarters.length - 1].diag) ? initB.quarters[initB.quarters.length - 1].diag : {};
      const initRdDiv = (initB && initB.branch_meta && initB.branch_meta.rd_divide_by_capital !== undefined)
        ? Boolean(initB.branch_meta.rd_divide_by_capital)
        : Boolean(lastDInit.rd_divide_by_capital);
      const initRdSpd = (initB && initB.branch_meta && initB.branch_meta.rd_speed_mult !== undefined)
        ? Number(initB.branch_meta.rd_speed_mult)
        : (lastDInit.rd_speed_mult !== undefined ? Number(lastDInit.rd_speed_mult) : 1.0);
      const initBea = (initB && initB.branch_meta && initB.branch_meta.use_bea_depreciation !== undefined)
        ? Boolean(initB.branch_meta.use_bea_depreciation)
        : (lastDInit.use_bea_depreciation !== undefined ? Boolean(lastDInit.use_bea_depreciation) : true);
      const initMa = (initB && initB.branch_meta && initB.branch_meta.enable_going_concern_ma !== undefined)
        ? Boolean(initB.branch_meta.enable_going_concern_ma)
        : (lastDInit.enable_going_concern_ma !== undefined ? Boolean(lastDInit.enable_going_concern_ma) : true);
      document.getElementById('rdFixedToggle').checked = !initRdDiv;
      document.getElementById('rdSpeedSlider').value = String(initRdSpd.toFixed(2));
      document.getElementById('beaDeprToggle').checked = initBea;
      document.getElementById('goingConcernMaToggle').checked = initMa;
      const initLiv = (initB && initB.branch_meta && initB.branch_meta.enable_v60_livestock !== undefined)
        ? Boolean(initB.branch_meta.enable_v60_livestock)
        : (lastDInit.enable_v60_livestock !== undefined ? Boolean(lastDInit.enable_v60_livestock) : true);
      const initHeir = (initB && initB.branch_meta && initB.branch_meta.enable_v60_heirloom !== undefined)
        ? Boolean(initB.branch_meta.enable_v60_heirloom)
        : (lastDInit.enable_v60_heirloom !== undefined ? Boolean(lastDInit.enable_v60_heirloom) : true);
      const initCold = (initB && initB.branch_meta && initB.branch_meta.enable_v60_cold_chain !== undefined)
        ? Boolean(initB.branch_meta.enable_v60_cold_chain)
        : (lastDInit.enable_v60_cold_chain !== undefined ? Boolean(lastDInit.enable_v60_cold_chain) : true);
      const initSoc = (initB && initB.branch_meta && initB.branch_meta.enable_v60_social_forage !== undefined)
        ? Boolean(initB.branch_meta.enable_v60_social_forage)
        : (lastDInit.enable_v60_social_forage !== undefined ? Boolean(lastDInit.enable_v60_social_forage) : true);
      const initRel = Boolean(
        (initB && initB.branch_meta && initB.branch_meta.enable_targeted_food_relief)
        || lastDInit.enable_targeted_food_relief
      );
      const initRentEv = Boolean(
        (initB && initB.branch_meta && initB.branch_meta.enable_rent_tax_evasion)
        || lastDInit.enable_rent_tax_evasion
      );
      const initVis = (initB && initB.branch_meta && initB.branch_meta.enable_realistic_visibility !== undefined)
        ? Boolean(initB.branch_meta.enable_realistic_visibility)
        : (lastDInit.enable_realistic_visibility !== undefined ? Boolean(lastDInit.enable_realistic_visibility) : true);
      const initAud = Boolean(
        (initB && initB.branch_meta && initB.branch_meta.enable_bank_audits)
        || lastDInit.enable_bank_audits
      );
      const initSts = Boolean(
        (initB && initB.branch_meta && initB.branch_meta.enable_mkt_stats_bureau)
        || lastDInit.enable_mkt_stats_bureau
      );
      const initSurv = (initB && initB.branch_meta && initB.branch_meta.enable_active_survival !== undefined)
        ? Boolean(initB.branch_meta.enable_active_survival)
        : (lastDInit.enable_active_survival !== undefined ? Boolean(lastDInit.enable_active_survival) : true);
      const initRiot = (initB && initB.branch_meta && initB.branch_meta.enable_food_riots !== undefined)
        ? Boolean(initB.branch_meta.enable_food_riots)
        : (lastDInit.enable_food_riots !== undefined ? Boolean(lastDInit.enable_food_riots) : true);
      const initEras = (initB && initB.branch_meta && initB.branch_meta.enable_historical_eras !== undefined)
        ? Boolean(initB.branch_meta.enable_historical_eras)
        : (lastDInit.enable_historical_eras !== undefined ? Boolean(lastDInit.enable_historical_eras) : true);
      const initEraMode = (initB && initB.branch_meta && initB.branch_meta.historical_era_mode)
        || lastDInit.historical_era_mode || 'endogenous';
      const initSpecB = (initB && initB.branch_meta && initB.branch_meta.enable_speculator_banks !== undefined)
        ? Boolean(initB.branch_meta.enable_speculator_banks)
        : (lastDInit.enable_speculator_banks !== undefined ? Boolean(lastDInit.enable_speculator_banks) : true);
      const initUsury = (initB && initB.branch_meta && initB.branch_meta.usury_cap_pct !== undefined)
        ? initB.branch_meta.usury_cap_pct
        : (lastDInit.usury_cap_pct !== undefined ? lastDInit.usury_cap_pct : 36.0);
      const initCrim = (initB && initB.branch_meta && initB.branch_meta.enable_criminal_record !== undefined)
        ? Boolean(initB.branch_meta.enable_criminal_record)
        : (lastDInit.enable_criminal_record !== undefined ? Boolean(lastDInit.enable_criminal_record) : true);
      document.getElementById('v60LivestockToggle').checked = initLiv;
      document.getElementById('v60HeirloomToggle').checked = initHeir;
      document.getElementById('v60ColdChainToggle').checked = initCold;
      document.getElementById('v60SocialForageToggle').checked = initSoc;
      document.getElementById('v60FoodReliefToggle').checked = initRel;
      document.getElementById('rentEvasionToggle').checked = initRentEv;
      document.getElementById('realisticVisToggle').checked = initVis;
      document.getElementById('bankAuditsToggle').checked = initAud;
      document.getElementById('statsBureauToggle').checked = initSts;
      document.getElementById('activeSurvivalToggle').checked = initSurv;
      document.getElementById('foodRiotsToggle').checked = initRiot;
      document.getElementById('historicalErasToggle').checked = initEras;
      document.getElementById('historicalEraModeSelect').value = String(initEraMode);
      document.getElementById('speculatorBanksToggle').checked = initSpecB;
      document.getElementById('usuryCapSlider').value = String(initUsury);
      document.getElementById('criminalRecordToggle').checked = initCrim;
      const initDynB = (initB && initB.branch_meta && initB.branch_meta.enable_dynamic_banking !== undefined)
        ? Boolean(initB.branch_meta.enable_dynamic_banking)
        : (lastDInit.enable_dynamic_banking !== undefined ? Boolean(lastDInit.enable_dynamic_banking) : true);
      const initBanks0 = (initB && initB.branch_meta && initB.branch_meta.init_banks !== undefined)
        ? initB.branch_meta.init_banks
        : (lastDInit.init_banks !== undefined ? lastDInit.init_banks : 4);
      const initSch = (initB && initB.branch_meta && initB.branch_meta.enable_smooth_fiscal_school !== undefined)
        ? Boolean(initB.branch_meta.enable_smooth_fiscal_school)
        : (lastDInit.enable_smooth_fiscal_school !== undefined ? Boolean(lastDInit.enable_smooth_fiscal_school) : true);
      const initGig = (initB && initB.branch_meta && initB.branch_meta.enable_gig_clearing !== undefined)
        ? Boolean(initB.branch_meta.enable_gig_clearing)
        : (lastDInit.enable_gig_clearing !== undefined ? Boolean(lastDInit.enable_gig_clearing) : true);
      const initOrg = (initB && initB.branch_meta && initB.branch_meta.enable_organic_dynamics !== undefined)
        ? Boolean(initB.branch_meta.enable_organic_dynamics)
        : (lastDInit.enable_organic_dynamics !== undefined ? Boolean(lastDInit.enable_organic_dynamics) : true);
      const initAd0 = (initB && initB.branch_meta && initB.branch_meta.init_adults !== undefined)
        ? initB.branch_meta.init_adults
        : (lastDInit.init_adults !== undefined ? lastDInit.init_adults : 1000);
      document.getElementById('dynBanksToggle').checked = initDynB;
      document.getElementById('initBanksInput').value = String(initBanks0);
      document.getElementById('smoothFiscSchoolToggle').checked = initSch;
      document.getElementById('gigClearingToggle').checked = initGig;
      document.getElementById('organicDynToggle').checked = initOrg;
      document.getElementById('initAdultsSelect').value = String(initAd0);
    })();
    document.getElementById('apiStepBtn').addEventListener('click', () => {
      const activeB = BRANCHES[activeBranchIdx];
      const qStep = Math.max(1, parseInt(document.getElementById('stepQInput').value || '4', 10));
      callLiveApi('/api/step', { branch: bName(activeB, activeBranchIdx), quarters: qStep, ...getMenuPayload() });
    });
    document.getElementById('apiBranchBtn').addEventListener('click', () => {
      const activeB = BRANCHES[activeBranchIdx];
      const parentName = bName(activeB, activeBranchIdx);
      const forkYr = Math.max(1, Math.floor(curQ / 4));
      const newName = (document.getElementById('newBranchInput').value || '').trim() || `fork_${getMenuPayload().monetary_regime}_y${forkYr}`;
      callLiveApi('/api/branch', {
        branch: newName,
        fork_from_branch: parentName,
        fork_year: forkYr,
        years: Math.max(forkYr + 5, activeB.summary.years || 30),
        ...getMenuPayload(),
      });
    });
    document.getElementById('apiResetBtn').addEventListener('click', () => {
      const activeB = BRANCHES[activeBranchIdx];
      callLiveApi('/api/reset', {
        branch: 'baseline',
        seed: (activeB && activeB.summary && activeB.summary.seed) || 42,
        years: 10,
        ...getMenuPayload(),
      });
    });

    window.addEventListener('themechange', renderAll);
    syncMenuControlsUI();
    renderAll();
  </script>
  __GLOSSARY_JS__
</body>
</html>
"""


def load_all_saved_branches(branches_dir: Path) -> List[Dict[str, Any]]:
    if not branches_dir.exists():
        return []
    loaded: List[Dict[str, Any]] = []
    for jf in sorted(branches_dir.glob("*.json")):
        try:
            data = json.loads(jf.read_text(encoding="utf-8"))
            if "quarters" in data and "summary" in data:
                loaded.append(data)
        except Exception:
            continue
    loaded.sort(
        key=lambda b: (
            0 if (b.get("branch_meta", {}).get("name") == "baseline") else 1,
            b.get("branch_meta", {}).get("fork_year", 0),
            b.get("branch_meta", {}).get("name", ""),
        )
    )
    return loaded


def build_explorer_html(bundle: Dict[str, Any], out_html: Path) -> None:
    out_html.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(bundle, separators=(",", ":"))
    repo_root = Path(__file__).resolve().parent
    gloss_css_p = repo_root / "docs" / "assets" / "glossary.css"
    gloss_js_p = repo_root / "docs" / "assets" / "glossary.js"
    gloss_css_tag = (
        f"<style>\n{gloss_css_p.read_text(encoding='utf-8')}\n</style>"
        if gloss_css_p.exists()
        else ""
    )
    gloss_js_tag = (
        "<script>window.__MACRO_SIM_GLOSSARY_BASE__='https://michaeledwardvassar.github.io/macro-sim/';</script>\n"
        f"<script>\n{gloss_js_p.read_text(encoding='utf-8')}\n</script>"
        if gloss_js_p.exists()
        else ""
    )
    html = (
        HTML_TEMPLATE.replace("__TELEMETRY_JSON__", payload)
        .replace("__GLOSSARY_CSS__", gloss_css_tag)
        .replace("__GLOSSARY_JS__", gloss_js_tag)
    )
    out_html.write_text(html, encoding="utf-8")


def _parse_fork_spec(spec: str) -> Tuple[str, int]:
    if ":" not in spec:
        raise ValueError(f"--fork-from must have format '<parent_branch>:<year>' (e.g. 'baseline:10'), got '{spec}'")
    b_str, y_str = spec.rsplit(":", 1)
    return b_str.strip(), int(y_str.strip())


def main() -> None:
    parser = argparse.ArgumentParser(description="Multi-Branch Checkpointing Explorer for AB-SFC v5.3+")
    parser.add_argument("--branch", type=str, default="baseline", help="Branch name (default: baseline)")
    parser.add_argument(
        "--fork-from",
        type=str,
        default=None,
        help="Rewind to a saved year checkpoint and fork: '<parent_branch>:<year>' (e.g. 'baseline:10')",
    )
    parser.add_argument("--years", type=int, default=30, help="Total horizon in years (default: 30 = 120 quarters)")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--fed", type=float, default=None, help="Lock Fed interest rate %% on this branch")
    parser.add_argument("--tax-top", type=float, default=None, help="Lock top income tax bracket %% on this branch")
    parser.add_argument("--reserve-req", type=float, default=None, help="Lock Reserve Requirement %% on this branch")
    parser.add_argument("--gov-spend", type=float, default=None, help="Lock Government spending multiplier on this branch")
    parser.add_argument(
        "--market-clearing-treasury",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Toggle market-clearing sovereign bond auctions & endogenous T-bill yields",
    )
    parser.add_argument(
        "--fed-backstop",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Toggle Emergency Fed Monetization + Option C real-asset flight under market-clearing Treasury",
    )
    parser.add_argument(
        "--coupled-spending",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Toggle coupled (0.72+0.28*tax_mult) vs decoupled (1.0) real government spending",
    )
    parser.add_argument(
        "--decoupled-spending",
        action="store_true",
        help="Alias for --no-coupled-spending (fixes base_fisc=1.0 independent of tax_mult)",
    )
    parser.add_argument(
        "--spending-coupling",
        type=float,
        default=None,
        help="Continuous tax->spending coupling strength in [0.0, 3.0] (0.0=Off, 1.0=Standard, 3.0=Full)",
    )
    parser.add_argument(
        "--vice-markets",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Toggle adult-only Hazardous / Vice Luxury Markets",
    )
    vice_leg_grp = parser.add_mutually_exclusive_group()
    vice_leg_grp.add_argument(
        "--vice-legal",
        dest="vice_legal",
        action="store_true",
        default=None,
        help="Legalize vice markets (2x aversion, taxed, zero seizures)",
    )
    vice_leg_grp.add_argument(
        "--vice-illegal",
        "--no-vice-legal",
        dest="vice_legal",
        action="store_false",
        help="Prohibit vice markets (5x aversion, untaxed, police seizures)",
    )
    parser.add_argument(
        "--pay-ior",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Toggle Central Bank Interest on Reserves (IORB = 0.90 * policy_rate) on this branch",
    )
    parser.add_argument(
        "--sterilize-ior",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Fund IOR out of Treasury TSA instead of unsterilized reserve printing (default: False)",
    )
    parser.add_argument(
        "--monetary-regime",
        type=str,
        choices=list(VALID_MONETARY_REGIMES),
        default=None,
        help="Unified Monetary Policy Regime (default: fixed_rate = Off)",
    )
    parser.add_argument(
        "--monetary-target-pct",
        type=float,
        default=None,
        help="Annual target %% for active automatic monetary regime (default: 4.0; Taylor Rule suggests 2.0)",
    )
    parser.add_argument(
        "--gold-cover-pct",
        type=float,
        default=None,
        help="Minimum statutory gold reserve backing ratio %% under gold_standard (default: 40.0; 100.0 = full backing)",
    )
    parser.add_argument(
        "--gold-mining-mode",
        type=str,
        choices=list(VALID_GOLD_MINING_MODES),
        default=None,
        help="Gold mining supply mode under gold_standard: elastic or fixed (default: elastic)",
    )
    parser.add_argument(
        "--gold-hoarding-runs",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Toggle household physical gold-coin convertibility & hoarding runs under gold_standard (default: True)",
    )
    parser.add_argument(
        "--gold-shock-mode",
        type=str,
        choices=list(VALID_GOLD_SHOCK_MODES),
        default=None,
        help="Optional historical external gold shock under gold_standard: none, drain_1929, discovery_boom",
    )
    parser.add_argument(
        "--realistic-init-demographics",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Start t=0 adults on exact stationary illness-mortality survival curve (ages 18-98) with matching 0-17 cohort density (default: False)",
    )
    parser.add_argument(
        "--staple-pantry-mult",
        type=float,
        default=None,
        help="Multiplier on household non-perishable staple food pantry holdings & restocking target (default: 2.0 on fresh runs; inherited on fork)",
    )
    parser.add_argument(
        "--food-price-extrapolation",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Enable 1-quarter food-price AR(1) trend extrapolation for household staple pantry drawdown & restocking (default: False on fresh runs; inherited on fork)",
    )
    parser.add_argument(
        "--tax-progressivity",
        type=float,
        default=None,
        help="Continuous revenue-pivoted income tax bracket slope in [-0.5, 2.5] (-0.5=Regressive, 0.0=Flat, 1.0=Standard [Default], 2.0=Postwar, 2.5=Ultra; inherited on fork)",
    )
    parser.add_argument(
        "--rd-divide-by-capital",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Legacy R&D scaling dividing researcher effort by firm capital stock (default: False on fresh runs; inherited on fork)",
    )
    parser.add_argument(
        "--use-bea-depreciation",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Use empirical U.S. BEA geometric depreciation rates (default: True on fresh runs; inherited on fork)",
    )
    parser.add_argument(
        "--enable-grain-futures",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Enable pre-harvest agricultural grain futures contracting & 50%% advances (default: True on fresh runs; inherited on fork)",
    )
    parser.add_argument(
        "--rd-speed-mult",
        type=float,
        default=None,
        help="v6.0 calibrated non-rival R&D speed multiplier (default: 1.0 = old 25%% power; presets: 0.5, 1.0, 1.5, 2.0; 4.0 = legacy 100%%)",
    )
    parser.add_argument(
        "--rd-power-mult",
        type=float,
        default=None,
        help="Legacy alias for non-rival R&D power (mapped cleanly via rd_speed_mult = 4.0 * rd_power_mult when --rd-speed-mult is omitted)",
    )
    parser.add_argument(
        "--enable-deep-futures",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Enable upgraded 'Joseph-in-Egypt' deep multi-quarter (1-4q) uncapped grain futures & 3q leveraged warehouses (default: True in v6.0; inherited on fork)",
    )
    parser.add_argument(
        "--init-merchant-grain-qtrs",
        type=float,
        default=None,
        help="Initial commercial merchant grain stock at t=0 in quarters of town food demand (default: 0.85 in v6.0; 0.0 legacy)",
    )
    parser.add_argument(
        "--enable-v60-livestock",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Enable v6.0 livestock herds, milk/wool production, feed/vice diversion, and drought emergency slaughter (default: True)",
    )
    parser.add_argument(
        "--enable-v60-heirloom",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Enable v6.0 heirloom gardens (2x labor, no FarmTFP, dual food+luxury+health, emergency conversion & 1q remediation) (default: True)",
    )
    parser.add_argument(
        "--enable-v60-cold-chain",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Enable v6.0 consumer-durables R&D perishable spoilage reduction (25%% down toward 6%%/qtr) (default: True)",
    )
    parser.add_argument(
        "--enable-v60-social-forage",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Enable v6.0 ρ=0.82 correlated farm shocks, extended-family kin food/cash sharing, wild foraging, and food-for-work (default: True)",
    )
    parser.add_argument(
        "--enable-targeted-food-relief",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Enable optional means-tested Treasury emergency food vouchers for residual malnourished households (default: False)",
    )
    parser.add_argument(
        "--rent-tax-evasion",
        "--enable-rent-tax-evasion",
        dest="enable_rent_tax_evasion",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Enable endogenous tenant-landlord cash-under-the-table rent tax cheating & stochastic audits (default: False; inherited on fork)",
    )
    parser.add_argument(
        "--enable-realistic-visibility",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Enable v6.1 epistemic visibility (4q lagged/noisy bank CAR + live stress signals & zero-lag local K=4 sampling; default: True on fresh runs; inherited on fork)",
    )
    parser.add_argument(
        "--enable-bank-audits",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Modern State Feature (default: False): hire standing GOV_AUDIT bank examiners for quarterly audits & early PCA",
    )
    parser.add_argument(
        "--enable-mkt-stats-bureau",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Modern State Feature (default: False): hire standing GOV_STATS civil-service bureau for town-wide wage/vacancy/ROI surveys",
    )
    parser.add_argument(
        "--enable-active-survival",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Enable v6.2 Active Survival Economy (same-quarter gig-to-food spend, health>=0.30 desperate gigs, work-for-food barter, edible food pilfering; default: True on fresh runs; inherited on fork)",
    )
    parser.add_argument(
        "--enable-food-riots",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Enable v6.2 Endogenous Food Riots & Granary Storming (collective hunger tipping point, warehouse seizure, collateral damage, 3q chill; default: True on fresh runs; inherited on fork)",
    )
    parser.add_argument(
        "--enable-historical-eras",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Enable v6.3 Three-Era Endogenous Historical U.S. Fiscal-Monetary Regimes (default: True on fresh runs; inherited on fork)",
    )
    parser.add_argument(
        "--historical-era-mode",
        type=str,
        default=None,
        choices=("endogenous", "era1_gold", "era2_bretton_woods", "era3_modern_fiat"),
        help="v6.3 historical era mode: endogenous or locked to era1_gold / era2_bretton_woods / era3_modern_fiat",
    )
    parser.add_argument(
        "--enable-speculator-banks",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Enable v6.3 Speculator-Chartered Permissive Banks (unsecured garnished & home-pawn survival loans, irreversible repayment tracks; default: True)",
    )
    parser.add_argument(
        "--usury-cap-pct",
        type=float,
        default=None,
        help="External statutory APR ceiling (%) on permissive survival loans (default: 36.0)",
    )
    parser.add_argument(
        "--enable-criminal-record",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Enable v6.3 criminal record accumulation from illegal vice & property crime (default: True)",
    )
    parser.add_argument(
        "--enable-going-concern-ma",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Enable distressed going-concern M&A + multi-buyer liquidation auction (default: True on fresh runs; inherited on fork)",
    )
    parser.add_argument(
        "--enable-dynamic-banking",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Enable dynamic multi-bank system (Bank1..BankN) with ROE entry & P&A exit (default: True on fresh runs; inherited on fork)",
    )
    parser.add_argument(
        "--init-banks",
        type=int,
        default=None,
        help="Initial commercial bank count when dynamic banking is enabled (default: 4 at 1,000 adults, 6 at 3,000 adults)",
    )
    parser.add_argument(
        "--enable-smooth-fiscal-school",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Enable smooth concave school_quality (0.35 floor) + low-schooling crime penalty + uncapped fisc_scale (default: True)",
    )
    parser.add_argument(
        "--enable-gig-clearing",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Enable Walrasian gig market clearing + guild_proficiency scarring + informal tax/crime friction (default: True)",
    )
    parser.add_argument(
        "--enable-organic-dynamics",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Enable smooth CapEx + biological fertility (18-46) + luxury-housing 4+ kids + job-switch knowledge spillovers (default: True)",
    )
    parser.add_argument(
        "--init-adults",
        type=int,
        default=None,
        help="Initial adult population size at t=0 (default: 1000; 3000 cleanly supported)",
    )
    parser.add_argument("--auto-policy", action="store_true", help="Release any inherited manual policy overrides")
    parser.add_argument("--schedule", type=str, default="")
    parser.add_argument("--checkpoints-dir", type=str, default="results/checkpoints")
    parser.add_argument("--branches-dir", type=str, default="results/branches")
    parser.add_argument("--reset-branches", action="store_true", help="Clear previously saved branches & checkpoints first")
    parser.add_argument("--delete-branch", type=str, default=None, help="Delete a specific saved branch and rebuild HTML")
    parser.add_argument("--list-branches", action="store_true", help="List all saved branches and yearly checkpoints")
    parser.add_argument("--out-json", type=str, default="results/explorer_telemetry.json")
    parser.add_argument("--out-html", type=str, default="results/macro_explorer_v53.html")
    parser.add_argument("--serve", action="store_true", help="Serve dashboard locally over HTTP and open in browser")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()

    ckpt_root = Path(args.checkpoints_dir)
    branches_dir = Path(args.branches_dir)

    if args.list_branches:
        saved = load_all_saved_branches(branches_dir)
        if not saved:
            print("No saved branches found.")
            return
        print(f"Saved branches in {branches_dir}:")
        for b in saved:
            bm = b.get("branch_meta", {})
            sm = b.get("summary", {})
            nm = bm.get("name", sm.get("branch", "?"))
            ckpts = sorted((ckpt_root / nm).glob("year_*.pkl")) if (ckpt_root / nm).exists() else []
            print(
                f"  - {nm:<22} | {bm.get('policy_desc', ''):<48} | "
                f"Yr 1..{sm.get('years')} ({len(ckpts)} yearly checkpoints)"
            )
        return

    if args.reset_branches:
        if branches_dir.exists():
            shutil.rmtree(branches_dir)
        if ckpt_root.exists():
            shutil.rmtree(ckpt_root)

    if args.delete_branch:
        target_j = branches_dir / f"{args.delete_branch}.json"
        if target_j.exists():
            target_j.unlink()
        if (ckpt_root / args.delete_branch).exists():
            shutil.rmtree(ckpt_root / args.delete_branch)
        remaining = load_all_saved_branches(branches_dir)
        if remaining:
            build_explorer_html(
                {"active_branch": remaining[0]["branch_meta"]["name"], "branches": remaining},
                Path(args.out_html),
            )
        print(f"Deleted branch '{args.delete_branch}'. Remaining branches: {len(remaining)}")
        return

    fork_spec = _parse_fork_spec(args.fork_from) if args.fork_from else None
    if fork_spec:
        print(
            f"Forking branch '{args.branch}' from {fork_spec[0]} @ Year {fork_spec[1]} -> simulating through Year {args.years}..."
        )
    else:
        print(
            f"Simulating branch '{args.branch}' for {args.years} years ({args.years * 4} quarters, seed={args.seed}) with yearly checkpoints..."
        )

    if args.spending_coupling is not None:
        sc_arg: Optional[float] = max(0.0, float(args.spending_coupling))
        coupled_arg: Optional[bool] = sc_arg > 0.0
    elif args.decoupled_spending:
        sc_arg = 0.0
        coupled_arg = False
    elif args.coupled_spending is not None:
        coupled_arg = bool(args.coupled_spending)
        sc_arg = 1.0 if coupled_arg else 0.0
    else:
        coupled_arg = None
        sc_arg = None
    telemetry = collect_simulation_telemetry(
        branch_name=args.branch,
        years=args.years,
        seed=args.seed,
        fed=args.fed,
        tax_top=args.tax_top,
        reserve_req=args.reserve_req,
        gov_spend=args.gov_spend,
        auto_policy=args.auto_policy,
        schedule_spec=args.schedule,
        fork_from=fork_spec,
        checkpoints_root=ckpt_root,
        market_clearing_treasury=args.market_clearing_treasury,
        coupled_spending=coupled_arg,
        spending_coupling=sc_arg,
        fed_backstop=args.fed_backstop,
        enable_vice_markets=args.vice_markets,
        vice_legal=args.vice_legal,
        pay_ior=args.pay_ior,
        monetary_regime=args.monetary_regime,
        monetary_target_pct=args.monetary_target_pct,
        sterilize_ior=args.sterilize_ior,
        gold_cover_pct=args.gold_cover_pct,
        gold_mining_mode=args.gold_mining_mode,
        gold_hoarding_runs=args.gold_hoarding_runs,
        gold_shock_mode=args.gold_shock_mode,
        realistic_init_demographics=args.realistic_init_demographics,
        staple_pantry_mult=args.staple_pantry_mult,
        food_price_extrapolation=args.food_price_extrapolation,
        tax_progressivity=args.tax_progressivity,
        rd_divide_by_capital=args.rd_divide_by_capital,
        rd_speed_mult=args.rd_speed_mult,
        rd_power_mult=args.rd_power_mult,
        use_bea_depreciation=args.use_bea_depreciation,
        enable_grain_futures=args.enable_grain_futures,
        enable_deep_futures=args.enable_deep_futures,
        enable_going_concern_ma=args.enable_going_concern_ma,
        enable_dynamic_banking=args.enable_dynamic_banking,
        init_banks=args.init_banks,
        enable_smooth_fiscal_school=args.enable_smooth_fiscal_school,
        enable_gig_clearing=args.enable_gig_clearing,
        enable_organic_dynamics=args.enable_organic_dynamics,
        init_adults=args.init_adults,
        init_merchant_grain_qtrs=args.init_merchant_grain_qtrs,
        enable_v60_livestock=args.enable_v60_livestock,
        enable_v60_heirloom=args.enable_v60_heirloom,
        enable_v60_cold_chain=args.enable_v60_cold_chain,
        enable_v60_social_forage=args.enable_v60_social_forage,
        enable_targeted_food_relief=args.enable_targeted_food_relief,
        enable_rent_tax_evasion=args.enable_rent_tax_evasion,
        enable_realistic_visibility=args.enable_realistic_visibility,
        enable_bank_audits=args.enable_bank_audits,
        enable_mkt_stats_bureau=args.enable_mkt_stats_bureau,
        enable_active_survival=args.enable_active_survival,
        enable_food_riots=args.enable_food_riots,
        enable_historical_eras=args.enable_historical_eras,
        historical_era_mode=args.historical_era_mode,
        enable_speculator_banks=args.enable_speculator_banks,
        usury_cap_pct=args.usury_cap_pct,
        enable_criminal_record=args.enable_criminal_record,
    )

    branches_dir.mkdir(parents=True, exist_ok=True)
    branch_json_path = branches_dir / f"{args.branch}.json"
    branch_json_path.write_text(json.dumps(telemetry, indent=2), encoding="utf-8")

    out_j = Path(args.out_json)
    out_j.parent.mkdir(parents=True, exist_ok=True)
    out_j.write_text(json.dumps(telemetry, indent=2), encoding="utf-8")

    all_branches = load_all_saved_branches(branches_dir)
    bundle = {"active_branch": args.branch, "branches": all_branches}
    out_h = Path(args.out_html)
    build_explorer_html(bundle, out_h)

    q_last = telemetry["quarters"][-1]
    print(
        f"Saved branch '{args.branch}' ({branch_json_path}) + checkpoints ({ckpt_root / args.branch})\n"
        f"Bundled {len(all_branches)} branch(es) into interactive HTML explorer ({out_h}, {out_h.stat().st_size:,} bytes)\n"
        f"Terminal Q{q_last['q']}: Souls={q_last['pop']['total_souls']} ({q_last['pop']['adults']} adults + {q_last['pop']['kids']} kids) | "
        f"LifeExp={q_last['pop']['period_life_exp_yrs']}y | Land={q_last['food']['cultivated_land']}p (q_marg={q_last['food']['marginal_soil_q']}) | "
        f"MACH ROI={q_last['sectors']['MACHINERY']['mean_roi_pct']}% | BankFails={q_last['diag'].get('bank_failures_cum', 0)}"
    )

    if args.serve:
        directory = str(out_h.parent.resolve())
        filename = out_h.name

        def _bundle_response(active_name: str) -> Dict[str, Any]:
            saved_b = load_all_saved_branches(branches_dir)
            b_out = {"active_branch": active_name, "branches": saved_b}
            build_explorer_html(b_out, out_h)
            return b_out

        class LiveExplorerHandler(http.server.SimpleHTTPRequestHandler):
            def __init__(self, *a: Any, **kw: Any) -> None:
                super().__init__(*a, directory=directory, **kw)

            def _send_json(self, payload: Dict[str, Any], code: int = 200) -> None:
                raw = json.dumps(payload).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self) -> None:
                if self.path == "/api/state":
                    saved_b = load_all_saved_branches(branches_dir)
                    act = saved_b[0]["branch_meta"]["name"] if saved_b else args.branch
                    self._send_json({"active_branch": act, "branches": saved_b})
                    return
                super().do_GET()

            def _req_sc(self, req: Dict[str, Any], default: Optional[float] = None) -> Tuple[Optional[bool], Optional[float]]:
                if req.get("spending_coupling") is not None:
                    sc_v = max(0.0, float(req["spending_coupling"]))
                    return (sc_v > 0.0), sc_v
                if req.get("coupled_spending") is not None:
                    cs_b = bool(req["coupled_spending"])
                    return cs_b, (1.0 if cs_b else 0.0)
                if default is not None:
                    return (default > 0.0), default
                return None, None

            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length", "0"))
                raw_body = self.rfile.read(length) if length > 0 else b"{}"
                try:
                    req = json.loads(raw_body.decode("utf-8") or "{}")
                except Exception as exc:
                    self._send_json({"error": f"Invalid JSON: {exc}"}, code=400)
                    return

                try:
                    if self.path == "/api/step":
                        b_name = str(req.get("branch") or args.branch)
                        q_step = max(1, int(req.get("quarters", 4)))
                        b_dir = ckpt_root / b_name
                        ckpts = sorted(b_dir.glob("year_*.pkl"), key=lambda p: int(p.stem.split("_")[1])) if b_dir.exists() else []
                        if not ckpts:
                            raise FileNotFoundError(f"No yearly checkpoint for branch '{b_name}'")
                        last_yr = int(ckpts[-1].stem.split("_")[1])
                        add_yrs = max(1, math.ceil(q_step / 4.0))
                        cs_req, sc_req = self._req_sc(req, default=None)
                        tel = collect_simulation_telemetry(
                            branch_name=b_name,
                            years=last_yr + add_yrs,
                            fed=req.get("fed"),
                            tax_top=req.get("tax_top"),
                            reserve_req=req.get("reserve_req"),
                            gov_spend=req.get("gov_spend"),
                            fork_from=(b_name, last_yr),
                            checkpoints_root=ckpt_root,
                            market_clearing_treasury=req.get("market_clearing_treasury"),
                            coupled_spending=cs_req,
                            spending_coupling=sc_req,
                            fed_backstop=req.get("fed_backstop"),
                            enable_vice_markets=req.get("enable_vice_markets"),
                            vice_legal=req.get("vice_legal"),
                            pay_ior=req.get("pay_ior"),
                            monetary_regime=req.get("monetary_regime"),
                            monetary_target_pct=req.get("monetary_target_pct"),
                            sterilize_ior=req.get("sterilize_ior"),
                            gold_cover_pct=req.get("gold_cover_pct"),
                            gold_mining_mode=req.get("gold_mining_mode"),
                            gold_hoarding_runs=req.get("gold_hoarding_runs"),
                            gold_shock_mode=req.get("gold_shock_mode"),
                            realistic_init_demographics=req.get("realistic_init_demographics"),
                            staple_pantry_mult=req.get("staple_pantry_mult"),
                            food_price_extrapolation=req.get("food_price_extrapolation"),
                            tax_progressivity=req.get("tax_progressivity"),
                            rd_divide_by_capital=req.get("rd_divide_by_capital"),
                            rd_speed_mult=req.get("rd_speed_mult"),
                            rd_power_mult=req.get("rd_power_mult"),
                            use_bea_depreciation=req.get("use_bea_depreciation"),
                            enable_grain_futures=req.get("enable_grain_futures"),
                            enable_deep_futures=req.get("enable_deep_futures"),
                            enable_going_concern_ma=req.get("enable_going_concern_ma"),
                            enable_dynamic_banking=req.get("enable_dynamic_banking"),
                            init_banks=req.get("init_banks"),
                            enable_smooth_fiscal_school=req.get("enable_smooth_fiscal_school"),
                            enable_gig_clearing=req.get("enable_gig_clearing"),
                            enable_organic_dynamics=req.get("enable_organic_dynamics"),
                            init_adults=req.get("init_adults"),
                            init_merchant_grain_qtrs=req.get("init_merchant_grain_qtrs"),
                            enable_v60_livestock=req.get("enable_v60_livestock"),
                            enable_v60_heirloom=req.get("enable_v60_heirloom"),
                            enable_v60_cold_chain=req.get("enable_v60_cold_chain"),
                            enable_v60_social_forage=req.get("enable_v60_social_forage"),
                            enable_targeted_food_relief=req.get("enable_targeted_food_relief"),
                            enable_rent_tax_evasion=req.get("enable_rent_tax_evasion"),
                            enable_realistic_visibility=req.get("enable_realistic_visibility"),
                            enable_bank_audits=req.get("enable_bank_audits"),
                            enable_mkt_stats_bureau=req.get("enable_mkt_stats_bureau"),
                            enable_active_survival=req.get("enable_active_survival"),
                            enable_food_riots=req.get("enable_food_riots"),
                            enable_historical_eras=req.get("enable_historical_eras"),
                            historical_era_mode=req.get("historical_era_mode"),
                            enable_speculator_banks=req.get("enable_speculator_banks"),
                            usury_cap_pct=req.get("usury_cap_pct"),
                            enable_criminal_record=req.get("enable_criminal_record"),
                        )
                        (branches_dir / f"{b_name}.json").write_text(json.dumps(tel, indent=2), encoding="utf-8")
                        self._send_json(_bundle_response(b_name))
                    elif self.path == "/api/branch":
                        b_name = str(req.get("branch") or "fork_branch").strip()
                        parent_b = str(req.get("fork_from_branch") or args.branch)
                        raw_fork_yr = int(req.get("fork_year", 1))
                        cs_req, sc_req = self._req_sc(req, default=None)
                        req_real_demo = req.get("realistic_init_demographics")
                        req_init_adults = req.get("init_adults")
                        parent_seed = int(req.get("seed", args.seed))
                        parent_real_demo: Optional[bool] = None
                        parent_init_adults: Optional[int] = None
                        parent_json_p = branches_dir / f"{parent_b}.json"
                        if parent_json_p.exists():
                            try:
                                p_meta_doc = json.loads(parent_json_p.read_text(encoding="utf-8"))
                                parent_seed = int(p_meta_doc.get("summary", {}).get("seed", parent_seed))
                                parent_real_demo = bool(
                                    p_meta_doc.get("branch_meta", {}).get("realistic_init_demographics", False)
                                )
                                parent_init_adults = int(
                                    p_meta_doc.get("branch_meta", {}).get("init_adults", 1000)
                                )
                            except Exception:
                                pass
                        # If fork_year == 0 or caller toggled t=0 structural init (demographics or town size),
                        # run a paired t=0 counterfactual from the parent's exact seed!
                        do_fresh_t0 = (
                            raw_fork_yr <= 0
                            or (
                                req_real_demo is not None
                                and parent_real_demo is not None
                                and bool(req_real_demo) != parent_real_demo
                            )
                            or (
                                req_init_adults is not None
                                and parent_init_adults is not None
                                and int(req_init_adults) != parent_init_adults
                            )
                        )
                        if do_fresh_t0:
                            target_yrs = max(1, int(req.get("years", 10)))
                            tel = collect_simulation_telemetry(
                                branch_name=b_name,
                                years=target_yrs,
                                seed=parent_seed,
                                fed=req.get("fed"),
                                tax_top=req.get("tax_top"),
                                reserve_req=req.get("reserve_req"),
                                gov_spend=req.get("gov_spend"),
                                fork_from=None,
                                checkpoints_root=ckpt_root,
                                market_clearing_treasury=req.get("market_clearing_treasury"),
                                coupled_spending=cs_req,
                                spending_coupling=sc_req,
                                fed_backstop=req.get("fed_backstop"),
                                enable_vice_markets=req.get("enable_vice_markets"),
                                vice_legal=req.get("vice_legal"),
                                pay_ior=req.get("pay_ior"),
                                monetary_regime=req.get("monetary_regime"),
                                monetary_target_pct=req.get("monetary_target_pct"),
                                sterilize_ior=req.get("sterilize_ior"),
                                gold_cover_pct=req.get("gold_cover_pct"),
                                gold_mining_mode=req.get("gold_mining_mode"),
                                gold_hoarding_runs=req.get("gold_hoarding_runs"),
                                gold_shock_mode=req.get("gold_shock_mode"),
                                realistic_init_demographics=bool(req_real_demo) if req_real_demo is not None else False,
                                staple_pantry_mult=req.get("staple_pantry_mult"),
                                food_price_extrapolation=req.get("food_price_extrapolation"),
                                tax_progressivity=req.get("tax_progressivity"),
                                rd_divide_by_capital=req.get("rd_divide_by_capital"),
                                rd_speed_mult=req.get("rd_speed_mult"),
                                rd_power_mult=req.get("rd_power_mult"),
                                use_bea_depreciation=req.get("use_bea_depreciation"),
                                enable_grain_futures=req.get("enable_grain_futures"),
                                enable_deep_futures=req.get("enable_deep_futures"),
                                enable_going_concern_ma=req.get("enable_going_concern_ma"),
                                enable_dynamic_banking=req.get("enable_dynamic_banking"),
                                init_banks=req.get("init_banks"),
                                enable_smooth_fiscal_school=req.get("enable_smooth_fiscal_school"),
                                enable_gig_clearing=req.get("enable_gig_clearing"),
                                enable_organic_dynamics=req.get("enable_organic_dynamics"),
                                init_adults=req.get("init_adults"),
                                init_merchant_grain_qtrs=req.get("init_merchant_grain_qtrs"),
                                enable_v60_livestock=req.get("enable_v60_livestock"),
                                enable_v60_heirloom=req.get("enable_v60_heirloom"),
                                enable_v60_cold_chain=req.get("enable_v60_cold_chain"),
                                enable_v60_social_forage=req.get("enable_v60_social_forage"),
                                enable_targeted_food_relief=req.get("enable_targeted_food_relief"),
                                enable_rent_tax_evasion=req.get("enable_rent_tax_evasion"),
                                enable_realistic_visibility=req.get("enable_realistic_visibility"),
                                enable_bank_audits=req.get("enable_bank_audits"),
                                enable_mkt_stats_bureau=req.get("enable_mkt_stats_bureau"),
                                enable_active_survival=req.get("enable_active_survival"),
                                enable_food_riots=req.get("enable_food_riots"),
                                enable_historical_eras=req.get("enable_historical_eras"),
                                historical_era_mode=req.get("historical_era_mode"),
                                enable_speculator_banks=req.get("enable_speculator_banks"),
                                usury_cap_pct=req.get("usury_cap_pct"),
                                enable_criminal_record=req.get("enable_criminal_record"),
                            )
                        else:
                            fork_yr = max(1, raw_fork_yr)
                            target_yrs = max(fork_yr + 1, int(req.get("years", fork_yr + 10)))
                            tel = collect_simulation_telemetry(
                                branch_name=b_name,
                                years=target_yrs,
                                fed=req.get("fed"),
                                tax_top=req.get("tax_top"),
                                reserve_req=req.get("reserve_req"),
                                gov_spend=req.get("gov_spend"),
                                fork_from=(parent_b, fork_yr),
                                checkpoints_root=ckpt_root,
                                market_clearing_treasury=req.get("market_clearing_treasury"),
                                coupled_spending=cs_req,
                                spending_coupling=sc_req,
                                fed_backstop=req.get("fed_backstop"),
                                enable_vice_markets=req.get("enable_vice_markets"),
                                vice_legal=req.get("vice_legal"),
                                pay_ior=req.get("pay_ior"),
                                monetary_regime=req.get("monetary_regime"),
                                monetary_target_pct=req.get("monetary_target_pct"),
                                sterilize_ior=req.get("sterilize_ior"),
                                gold_cover_pct=req.get("gold_cover_pct"),
                                gold_mining_mode=req.get("gold_mining_mode"),
                                gold_hoarding_runs=req.get("gold_hoarding_runs"),
                                gold_shock_mode=req.get("gold_shock_mode"),
                                realistic_init_demographics=req_real_demo,
                                staple_pantry_mult=req.get("staple_pantry_mult"),
                                food_price_extrapolation=req.get("food_price_extrapolation"),
                                tax_progressivity=req.get("tax_progressivity"),
                                rd_divide_by_capital=req.get("rd_divide_by_capital"),
                                rd_speed_mult=req.get("rd_speed_mult"),
                                rd_power_mult=req.get("rd_power_mult"),
                                use_bea_depreciation=req.get("use_bea_depreciation"),
                                enable_grain_futures=req.get("enable_grain_futures"),
                                enable_deep_futures=req.get("enable_deep_futures"),
                                enable_going_concern_ma=req.get("enable_going_concern_ma"),
                                enable_dynamic_banking=req.get("enable_dynamic_banking"),
                                init_banks=req.get("init_banks"),
                                enable_smooth_fiscal_school=req.get("enable_smooth_fiscal_school"),
                                enable_gig_clearing=req.get("enable_gig_clearing"),
                                enable_organic_dynamics=req.get("enable_organic_dynamics"),
                                init_adults=req.get("init_adults"),
                                init_merchant_grain_qtrs=req.get("init_merchant_grain_qtrs"),
                                enable_v60_livestock=req.get("enable_v60_livestock"),
                                enable_v60_heirloom=req.get("enable_v60_heirloom"),
                                enable_v60_cold_chain=req.get("enable_v60_cold_chain"),
                                enable_v60_social_forage=req.get("enable_v60_social_forage"),
                                enable_targeted_food_relief=req.get("enable_targeted_food_relief"),
                                enable_rent_tax_evasion=req.get("enable_rent_tax_evasion"),
                                enable_realistic_visibility=req.get("enable_realistic_visibility"),
                                enable_bank_audits=req.get("enable_bank_audits"),
                                enable_mkt_stats_bureau=req.get("enable_mkt_stats_bureau"),
                                enable_active_survival=req.get("enable_active_survival"),
                                enable_food_riots=req.get("enable_food_riots"),
                                enable_historical_eras=req.get("enable_historical_eras"),
                                historical_era_mode=req.get("historical_era_mode"),
                                enable_speculator_banks=req.get("enable_speculator_banks"),
                                usury_cap_pct=req.get("usury_cap_pct"),
                                enable_criminal_record=req.get("enable_criminal_record"),
                            )
                        branches_dir.mkdir(parents=True, exist_ok=True)
                        (branches_dir / f"{b_name}.json").write_text(json.dumps(tel, indent=2), encoding="utf-8")
                        self._send_json(_bundle_response(b_name))
                    elif self.path == "/api/reset":
                        if branches_dir.exists():
                            shutil.rmtree(branches_dir)
                        if ckpt_root.exists():
                            shutil.rmtree(ckpt_root)
                        b_name = str(req.get("branch") or "baseline")
                        cs_req, sc_req = self._req_sc(req, default=1.0)
                        tel = collect_simulation_telemetry(
                            branch_name=b_name,
                            years=max(1, int(req.get("years", 10))),
                            seed=int(req.get("seed", args.seed)),
                            fed=req.get("fed"),
                            tax_top=req.get("tax_top"),
                            reserve_req=req.get("reserve_req"),
                            gov_spend=req.get("gov_spend"),
                            checkpoints_root=ckpt_root,
                            market_clearing_treasury=req.get("market_clearing_treasury", True),
                            coupled_spending=cs_req,
                            spending_coupling=sc_req,
                            fed_backstop=req.get("fed_backstop", False),
                            enable_vice_markets=req.get("enable_vice_markets", True),
                            vice_legal=req.get("vice_legal", False),
                            pay_ior=req.get("pay_ior", False),
                            monetary_regime=req.get("monetary_regime", "fixed_rate"),
                            monetary_target_pct=req.get("monetary_target_pct", 4.0),
                            sterilize_ior=req.get("sterilize_ior", False),
                            gold_cover_pct=req.get("gold_cover_pct", 40.0),
                            gold_mining_mode=req.get("gold_mining_mode", "elastic"),
                            gold_hoarding_runs=req.get("gold_hoarding_runs", True),
                            gold_shock_mode=req.get("gold_shock_mode", "none"),
                            realistic_init_demographics=bool(req.get("realistic_init_demographics", False)),
                            staple_pantry_mult=float(req.get("staple_pantry_mult", 2.0)) if req.get("staple_pantry_mult") is not None else 2.0,
                            food_price_extrapolation=bool(req.get("food_price_extrapolation", False)),
                            tax_progressivity=float(req.get("tax_progressivity", 1.0)) if req.get("tax_progressivity") is not None else 1.0,
                            rd_divide_by_capital=bool(req.get("rd_divide_by_capital", False)),
                            rd_speed_mult=float(req["rd_speed_mult"]) if req.get("rd_speed_mult") is not None else None,
                            rd_power_mult=float(req["rd_power_mult"]) if (req.get("rd_speed_mult") is None and req.get("rd_power_mult") is not None) else None,
                            use_bea_depreciation=bool(req.get("use_bea_depreciation", True)),
                            enable_grain_futures=bool(req.get("enable_grain_futures", True)),
                            enable_deep_futures=bool(req.get("enable_deep_futures", True)),
                            enable_going_concern_ma=bool(req.get("enable_going_concern_ma", True)),
                            enable_dynamic_banking=bool(req.get("enable_dynamic_banking", True)),
                            init_banks=int(req["init_banks"]) if req.get("init_banks") is not None else None,
                            enable_smooth_fiscal_school=bool(req.get("enable_smooth_fiscal_school", True)),
                            enable_gig_clearing=bool(req.get("enable_gig_clearing", True)),
                            enable_organic_dynamics=bool(req.get("enable_organic_dynamics", True)),
                            init_adults=int(req.get("init_adults", 1000)),
                            init_merchant_grain_qtrs=float(req["init_merchant_grain_qtrs"]) if req.get("init_merchant_grain_qtrs") is not None else 0.85,
                            enable_v60_livestock=bool(req.get("enable_v60_livestock", True)),
                            enable_v60_heirloom=bool(req.get("enable_v60_heirloom", True)),
                            enable_v60_cold_chain=bool(req.get("enable_v60_cold_chain", True)),
                            enable_v60_social_forage=bool(req.get("enable_v60_social_forage", True)),
                            enable_targeted_food_relief=bool(req.get("enable_targeted_food_relief", False)),
                            enable_rent_tax_evasion=bool(req.get("enable_rent_tax_evasion", False)),
                            enable_realistic_visibility=bool(req.get("enable_realistic_visibility", True)),
                            enable_bank_audits=bool(req.get("enable_bank_audits", False)),
                            enable_mkt_stats_bureau=bool(req.get("enable_mkt_stats_bureau", False)),
                            enable_active_survival=bool(req.get("enable_active_survival", True)),
                            enable_food_riots=bool(req.get("enable_food_riots", True)),
                            enable_historical_eras=bool(req.get("enable_historical_eras", True)),
                            historical_era_mode=str(req.get("historical_era_mode", "endogenous")),
                            enable_speculator_banks=bool(req.get("enable_speculator_banks", True)),
                            usury_cap_pct=float(req.get("usury_cap_pct", 36.0)) if req.get("usury_cap_pct") is not None else 36.0,
                            enable_criminal_record=bool(req.get("enable_criminal_record", True)),
                        )
                        branches_dir.mkdir(parents=True, exist_ok=True)
                        (branches_dir / f"{b_name}.json").write_text(json.dumps(tel, indent=2), encoding="utf-8")
                        self._send_json(_bundle_response(b_name))
                    else:
                        self._send_json({"error": f"Unknown endpoint: {self.path}"}, code=404)
                except Exception as exc:
                    self._send_json({"error": repr(exc)}, code=500)

        with socketserver.TCPServer(("127.0.0.1", args.port), LiveExplorerHandler) as httpd:
            url = f"http://127.0.0.1:{args.port}/{filename}"
            print(f"Serving interactive multi-branch explorer at {url} (live /api/step, /api/branch, /api/reset; Ctrl+C to stop)...")
            webbrowser.open(url)
            httpd.serve_forever()


if __name__ == "__main__":
    main()
