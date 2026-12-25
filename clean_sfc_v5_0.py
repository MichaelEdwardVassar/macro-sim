"""
clean_sfc_v5_0.py
Closed-Economy Benchmark AB-SFC v5.0 Simulator (stdlib only).
Exposes modular underwriting, FDIC-check, and self-tooling hooks for v5.1/v5.2/v5.3.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple
import math
import random

SECTORS = (
    "FOOD", "RAW_MAT", "ENERGY", "CONSTRUCTION", "MACHINERY",
    "TEXTILES", "LUXURY", "MEDICINE", "FINANCE_BIZ"
)
VALID_MONETARY_REGIMES = (
    "fixed_rate",
    "ngdp_level",
    "ngdp_growth",
    "taylor_rule",
    "base_money_growth",
    "gold_standard",
)
VALID_GOLD_MINING_MODES = ("elastic", "fixed")
VALID_GOLD_SHOCK_MODES = ("none", "drain_1929", "discovery_boom")
VALID_HISTORICAL_ERA_MODES = (
    "endogenous",
    "era1_gold",
    "era2_bretton_woods",
    "era3_modern_fiat",
)
GUILDS = ("UNSKILLED", "MEDICAL", "ENG", "TRADES", "WHITE_COLLAR")

SECTOR_GUILD = {
    "FOOD": "UNSKILLED",
    "RAW_MAT": "UNSKILLED",
    "ENERGY": "ENG",
    "CONSTRUCTION": "TRADES",
    "MACHINERY": "ENG",
    "TEXTILES": "UNSKILLED",
    "LUXURY": "TRADES",
    "MEDICINE": "MEDICAL",
    "FINANCE_BIZ": "WHITE_COLLAR",
}
GUILD_HOME_SECTOR = {
    "MEDICAL": "MEDICINE",
    "ENG": "MACHINERY",
    "TRADES": "CONSTRUCTION",
    "WHITE_COLLAR": "FINANCE_BIZ",
}
GUILD_SECTORS: Dict[str, Tuple[str, ...]] = {
    "UNSKILLED": ("FOOD", "RAW_MAT", "TEXTILES", "CONSTRUCTION"),
    "MEDICAL": ("MEDICINE",),
    "ENG": ("MACHINERY", "ENERGY"),
    "TRADES": ("CONSTRUCTION", "LUXURY"),
    "WHITE_COLLAR": ("FINANCE_BIZ",),
}

SECTOR_INIT_PRICE_CENTS: Dict[str, int] = {
    "FOOD": 48_00,
    "RAW_MAT": 85_00,
    "ENERGY": 32_00,
    "CONSTRUCTION": 2_400_00,
    "MACHINERY": 175_00,
    "TEXTILES": 115_00,
    "LUXURY": 170_00,
    "MEDICINE": 220_00,
    "FINANCE_BIZ": 165_00,
}

# Physical-capacity production parameters: output = min(cap_l, cap_k)
# Calibrated at t=0 (structures=14, machinery=14) so initial firms start near balanced capacity & realistic unit costs.
SECTOR_LABOR_PROD: Dict[str, float] = {
    "FOOD": 8.00,
    "RAW_MAT": 3.80,
    "ENERGY": 20.00,
    "CONSTRUCTION": 0.65,
    "MACHINERY": 4.20,
    "TEXTILES": 3.20,
    "LUXURY": 4.60,
    "MEDICINE": 3.60,
    "FINANCE_BIZ": 4.40,
}
SECTOR_CAPITAL_PROD: Dict[str, float] = {
    "FOOD": 2.00,
    "RAW_MAT": 0.85,
    "ENERGY": 2.80,
    "CONSTRUCTION": 0.095,
    "MACHINERY": 0.90,
    "TEXTILES": 0.70,
    "LUXURY": 0.66,
    "MEDICINE": 0.52,
    "FINANCE_BIZ": 0.64,
}
# Legacy alias preserved for external scripts that import SECTOR_PROD_SCALE
SECTOR_PROD_SCALE: Dict[str, float] = dict(SECTOR_LABOR_PROD)

# Illness-driven exponential aging mortality constants (people die of illness/malnutrition/accidents, NOT raw age)
ILL_BASE = 0.0085
ILL_SLOPE = 0.068
SHOCK_BASE = 0.16
SHOCK_SLOPE = 0.032
MORT_ACCIDENT_Q = 0.00010
MORT_K_ILL = 0.14
MORT_P_ILL = 2.0
MORT_K_NUT = 0.12
MED_CURE_K = 0.85
MED_CURE_ALPHA = 0.85


def illness_age_params(age_yrs: float) -> Tuple[float, float, float, float]:
    """Returns (immune_decay, immune_clear, age_ill_rate, shock_mean) for adult age_yrs >= 18."""
    a = max(0.0, age_yrs - 18.0)
    imm_decay = 0.60 + 0.30 * (1.0 - math.exp(-0.024 * a))
    imm_clear = 0.045 * math.exp(-0.020 * a)
    ill_rate = ILL_BASE * math.exp(ILL_SLOPE * a)
    shock_mean = SHOCK_BASE * math.exp(SHOCK_SLOPE * a)
    return imm_decay, imm_clear, ill_rate, shock_mean


def med_cure_fraction(med_frontier_tfp: float, coverage: float) -> float:
    """Fraction of current illness burden suppressed by MEDICINE given frontier TFP and prescription coverage [0,1]."""
    cov = max(0.0, min(1.0, coverage))
    if cov <= 0.0:
        return 0.0
    return 1.0 - math.exp(-MED_CURE_K * (max(0.1, med_frontier_tfp) ** MED_CURE_ALPHA) * cov)


_STATIONARY_DEMO_CACHE: Dict[
    Tuple[float, float, int, int],
    Tuple[List[int], List[float], List[float], Dict[int, List[float]], float],
] = {}


def stationary_adult_age_illness_model(
    med_frontier_tfp: float = 1.0,
    med_coverage: float = 0.90,
    min_age_q: int = 72,
    max_age_q: int = 392,
) -> Tuple[List[int], List[float], List[float], Dict[int, List[float]], float]:
    """
    Computes the exact stationary adult survival CDF S(a) and age-conditional illness-severity CDFs
    over quarterly ages a in [min_age_q, max_age_q] directly from the model's illness-mortality
    Markov chain (MORT_ACCIDENT_Q, MORT_K_ILL, MORT_P_ILL, illness_age_params, med_cure_fraction).
    """
    cache_key = (round(med_frontier_tfp, 4), round(med_coverage, 4), int(min_age_q), int(max_age_q))
    cached = _STATIONARY_DEMO_CACHE.get(cache_key)
    if cached is not None:
        return cached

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

    cure_frac = med_cure_fraction(med_frontier_tfp, med_coverage)
    dist = [0.0] * n_grid
    dist[0] = 1.0

    ages_q: List[int] = list(range(min_age_q, max_age_q + 1))
    surv_weights: List[float] = []
    cond_ill_cdfs: Dict[int, List[float]] = {}

    for aq in ages_q:
        surv_tot = sum(dist)
        surv_weights.append(surv_tot)
        if surv_tot > 1e-12:
            acc = 0.0
            cdf_a: List[float] = []
            for p in dist:
                acc += p / surv_tot
                cdf_a.append(acc)
            cdf_a[-1] = 1.0
            cond_ill_cdfs[aq] = cdf_a
        else:
            cond_ill_cdfs[aq] = [1.0] * n_grid

        age_yrs = aq / 4.0
        imm_decay, imm_clear, age_ill_rate, shock_mean = illness_age_params(age_yrs)
        p_ill = 1.0 - math.exp(-max(0.002, age_ill_rate))
        nxt = [0.0] * n_grid
        for i, prob in enumerate(dist):
            if prob < 1e-12:
                continue
            s0 = max(0.0, s_grid[i] * imm_decay - imm_clear)
            s_no = s0 * (1.0 - cure_frac) if s0 > 0.02 else s0
            h_no = MORT_ACCIDENT_Q + MORT_K_ILL * (s_no ** MORT_P_ILL)
            _add_mass(nxt, s_no, prob * (1.0 - p_ill) * math.exp(-h_no))

            p_yes_each = prob * p_ill * (1.0 / 3.0)
            for mult in (0.72, 1.0, 1.28):
                s1 = s0 + mult * shock_mean
                s_yes = s1 * (1.0 - cure_frac) if s1 > 0.02 else s1
                h_yes = MORT_ACCIDENT_Q + MORT_K_ILL * (s_yes ** MORT_P_ILL)
                _add_mass(nxt, s_yes, p_yes_each * math.exp(-h_yes))
        dist = nxt

    sum_surv = max(1e-9, sum(surv_weights))
    surv_cdf: List[float] = []
    acc_s = 0.0
    for sw in surv_weights:
        acc_s += sw / sum_surv
        surv_cdf.append(acc_s)
    surv_cdf[-1] = 1.0

    res = (ages_q, surv_cdf, s_grid, cond_ill_cdfs, sum_surv)
    _STATIONARY_DEMO_CACHE[cache_key] = res
    return res

DEPR_HOUSING = 0.0125
DEPR_STRUCT = 0.0125
DEPR_MACH = 0.0400
DEPR_INFRA = 0.0200
DEPR_WARDROBE = 0.0800
DEPR_LUXURY = 0.0450
BEA_DEPR_HOUSING = 0.0040   # 1.59%/yr compounded (U.S. BEA residential structures 1.4%-1.7%/yr)
BEA_DEPR_STRUCT = 0.0065    # 2.57%/yr compounded (U.S. BEA nonresidential buildings 2.0%-3.2%/yr)
BEA_DEPR_MACH = 0.0290      # 11.1%/yr compounded (U.S. BEA industrial machinery 10%-13%/yr)
BEA_DEPR_INFRA = 0.0070     # 2.77%/yr compounded (U.S. BEA public highways/utilities 2.0%-3.5%/yr)
RD_FIXED_SCALE_NORM = 28.0  # t=0 baseline firm capital scale (14.0 structures + 14.0 machinery); non-rival fixed unit norm
SPOIL_FOOD_PERISH = 0.2500
SPOIL_FOOD_STAPLE = 0.0300

LAMBDA_INTRA = 0.100
CROSS_SECTOR_CAP = 0.50
LAMBDA_CROSS = LAMBDA_INTRA * 0.20


def sac_ar1_forecast(
    series: List[float],
    fallback: float,
    beta_min: float = -0.45,
    beta_max: float = 0.90,
    window: int = 8,
) -> float:
    """Hommes & Zhu (2014) / Poledna et al. (2023) 8-quarter rolling Sample Autocorrelation AR(1) learning rule."""
    if window > 0 and len(series) > window:
        series = series[-window:]
    n = len(series)
    if n == 0:
        return fallback
    if n < 4:
        return 0.65 * fallback + 0.35 * series[-1]
    mean_y = sum(series) / n
    var_num = sum((y - mean_y) ** 2 for y in series)
    if var_num < 1e-10:
        return mean_y
    cov_num = sum((series[t] - mean_y) * (series[t - 1] - mean_y) for t in range(1, n))
    beta = max(beta_min, min(beta_max, cov_num / var_num))
    return mean_y + beta * (series[-1] - mean_y)


class Ledger:
    """Zero-sum financial double-entry ledger in integer cents."""

    def __init__(self) -> None:
        self.tx_seq: int = 0
        self.balances: Dict[Tuple[str, str], int] = {}

    def get(self, entity: str, account: str) -> int:
        return self.balances.get((entity, account), 0)

    def post(self, legs: List[Tuple[str, str, int]]) -> int:
        if sum(d for _, _, d in legs) != 0:
            raise AssertionError(f"SFC Unbalanced transaction: {legs}")
        self.tx_seq += 1
        bal = self.balances
        for ent, acct, delta in legs:
            if delta:
                key = (ent, acct)
                new_val = bal.get(key, 0) + delta
                if new_val:
                    bal[key] = new_val
                else:
                    bal.pop(key, None)
        return self.tx_seq


@dataclass
class CitizenV5:
    hid: str
    bank: str
    age_qtrs: int
    parent_id: str | None = None
    equity_shares: float = 0.0
    is_landlord: bool = False
    land_parcels: float = 0.0
    housing_stock: float = 1.0
    extra_whole_homes: List[float] = field(default_factory=list)
    rental_housing_stock: float = 0.0
    living_with_parent_id: str | None = None
    renting_units: float = 0.0
    wardrobe_stock: float = 1.0
    luxury_goods_stock: float = 0.0
    last_luxury_service_u: float = 0.0
    work_hours_frac: float = 1.0
    literacy: float = 0.72
    guild: str = "UNSKILLED"
    guild_proficiency: float = 1.0
    qtrs_out_of_guild: int = 0
    apprentice_in: str | None = None
    apprentice_qtrs: int = 0
    dependents_qtrs: List[int] = field(default_factory=list)
    health: float = 1.0
    illness_severity: float = 0.0
    nutrition: float = 1.0
    pantry_perish: float = 0.0
    pantry_staple: float = 0.0
    alive: bool = True
    employed_at: str | None = None
    job_tenure_qtrs: int = 0
    last_gross_cents: int = 0
    last_net_cents: int = 0
    listed_dom_qtrs: int = 0
    listed_ask_unit_cents: int = 0
    vice_habit: float = 0.0
    vice_taste: float = 0.35
    last_vice_goods_u: float = 0.0
    last_vice_serv_buy_u: float = 0.0
    last_vice_goods_prov_u: float = 0.0
    last_vice_serv_prov_u: float = 0.0
    gold_coin_oz: float = 0.0
    carried_know_sec: Optional[str] = None
    carried_know_val: float = 0.0
    last_heirloom_u: float = 0.0
    # v6.3 Speculator Permissive Survival Loan Sub-Ledger (zero-sum bilateral loans/loan_liab)
    spec_unsec_debt_cents: int = 0
    spec_unsec_rate: float = 0.0
    spec_unsec_missed_q: int = 0
    spec_pawn_debt_cents: int = 0
    spec_pawn_rate: float = 0.0
    spec_pawn_missed_q: int = 0
    spec_loan_bank: Optional[str] = None
    repayment_track: Optional[str] = None
    criminal_record: float = 0.0
    formal_wage_paid_q: int = 0

    @property
    def retired(self) -> bool:
        return self.age_qtrs >= 260


@dataclass
class FirmV5:
    fid: str
    sector: str
    bank: str
    structures: float = 14.0
    machinery: float = 14.0
    land_owned: float = 0.0
    inventory: float = 5.0
    food_perish_inv: float = 0.0
    food_staple_inv: float = 0.0
    grain_stock: float = 0.0
    grain_avg_cost_cents: float = 0.0
    contracted_fwd_price_cents: int = 0
    contracted_fwd_qty_u: float = 0.0
    livestock_head: float = 0.0
    heirloom_share: float = 0.0
    heirloom_converted: bool = False
    heirloom_remediation_qtrs: int = 0
    heirloom_inv: float = 0.0
    heirloom_price_cents: int = 0
    price_cents: int = 12_00
    unskilled_wage_cents: int = 190_00
    guild_wage_cents: int = 400_00
    expected_demand: float = 16.0
    expected_roi: float = 0.09
    last_rd_intensity: float = 0.0
    open_vacancies: int = 0
    open_vacancies_unskilled: int = 0
    stocked_out_last_q: bool = False
    illiquid_streak: int = 0
    idle_streak: int = 0
    age_qtrs: int = 12
    demand_history: List[float] = field(default_factory=list)
    rev_history_40q: List[int] = field(default_factory=list)
    workers: List[str] = field(default_factory=list)
    intra_know: Dict[str, float] = field(default_factory=lambda: {s: 0.0 for s in SECTORS})
    cross_know: Dict[str, float] = field(default_factory=lambda: {s: 0.0 for s in SECTORS})

    def tfp(self, sector: str | None = None) -> float:
        s = sector or self.sector
        return 1.0 + self.intra_know[s] + self.cross_know[s]

    def sync_food_inv(self) -> None:
        if self.sector == "FOOD":
            self.food_perish_inv = max(0.0, self.food_perish_inv)
            self.food_staple_inv = max(0.0, self.food_staple_inv)
            self.inventory = self.food_perish_inv + self.food_staple_inv

    def add_food_production(self, out: float) -> None:
        """Splits fresh FOOD harvest 50/50 into high-spoilage perishable & low-spoilage grain/staple."""
        if out <= 0.0:
            return
        half = 0.50 * out
        self.food_perish_inv += half
        self.food_staple_inv += out - half
        self.sync_food_inv()

    def deduct_food(self, q: float, mode: str = "general") -> Tuple[float, float]:
        """
        Deducts up to `q` units from a FOOD firm while keeping `inventory == food_perish_inv + food_staple_inv`:
          - mode='perish': strictly from `food_perish_inv`
          - mode='staple': strictly from `food_staple_inv`
          - mode='general': pro-rata across perishable and staple (preserving 50/50 market balance & never wasting remaining stock)
        """
        if q <= 0.0 or self.sector != "FOOD":
            return 0.0, 0.0
        dp, ds = 0.0, 0.0
        if mode == "perish":
            dp = min(q, self.food_perish_inv)
            self.food_perish_inv = max(0.0, self.food_perish_inv - dp)
        elif mode == "staple":
            ds = min(q, self.food_staple_inv)
            self.food_staple_inv = max(0.0, self.food_staple_inv - ds)
        else:
            tot_f = self.food_perish_inv + self.food_staple_inv
            if tot_f > 1e-12:
                take = min(q, tot_f)
                share_p = self.food_perish_inv / tot_f
                dp = min(self.food_perish_inv, take * share_p)
                ds = min(self.food_staple_inv, take - dp)
                rem = take - (dp + ds)
                if rem > 1e-12:
                    ex_p = min(rem, max(0.0, self.food_perish_inv - dp))
                    dp += ex_p
                    rem -= ex_p
                    ex_s = min(rem, max(0.0, self.food_staple_inv - ds))
                    ds += ex_s
                self.food_perish_inv = max(0.0, self.food_perish_inv - dp)
                self.food_staple_inv = max(0.0, self.food_staple_inv - ds)
        self.sync_food_inv()
        return dp, ds

    def spoil_food(self, perish_rate: float = SPOIL_FOOD_PERISH) -> None:
        if self.sector == "FOOD":
            self.food_perish_inv *= (1.0 - perish_rate)
            self.food_staple_inv *= (1.0 - SPOIL_FOOD_STAPLE)
            if self.heirloom_inv > 0.0:
                self.heirloom_inv *= (1.0 - perish_rate)
                if self.heirloom_inv < 1e-6:
                    self.heirloom_inv = 0.0
            self.sync_food_inv()

    def switch_sector(
        self,
        new_sec: str,
        pub_intra: Dict[str, float],
        pub_cross: Dict[str, float],
        mkt_price_cents: int | None = None,
    ) -> None:
        if new_sec == self.sector:
            return
        self.sector = new_sec
        self.price_cents = mkt_price_cents if mkt_price_cents is not None else SECTOR_INIT_PRICE_CENTS[new_sec]
        # Physical structures and unsold machinery are preserved/repurposed (excess machinery is sold before calling switch_sector)
        self.inventory = 0.0
        self.food_perish_inv = 0.0
        self.food_staple_inv = 0.0
        if new_sec != "FOOD":
            self.livestock_head = 0.0
            self.heirloom_share = 0.0
            self.heirloom_converted = False
            self.heirloom_remediation_qtrs = 0
            self.heirloom_inv = 0.0
            self.heirloom_price_cents = 0
        if new_sec != "FINANCE_BIZ":
            self.grain_stock = 0.0
            self.grain_avg_cost_cents = 0.0
        self.contracted_fwd_price_cents = 0
        self.contracted_fwd_qty_u = 0.0
        eff_k = max(0.5, (max(0.1, self.structures) ** 0.40) * (max(0.1, self.machinery) ** 0.60))
        self.expected_demand = max(0.5, 0.85 * eff_k * SECTOR_CAPITAL_PROD[new_sec])
        self.demand_history.clear()
        self.last_rd_intensity = 0.0
        self.idle_streak = 0
        self.intra_know[new_sec] = max(self.intra_know[new_sec], pub_intra[new_sec] * 0.5)
        self.cross_know[new_sec] = max(self.cross_know[new_sec], pub_cross[new_sec] * 0.5)


class ClosedMacroEconomyV50:
    TOTAL_LAND = 1000.0
    TAX_BASE_BRACKET_RATES: Tuple[float, float, float, float] = (0.165, 0.240, 0.315, 0.380)
    TAX_PROGRESSIVITY_PIVOT: float = 0.250

    def __init__(
        self,
        world_seed: int = 42,
        nat_seed: int = 90042,
        market_clearing_treasury: bool = False,
        coupled_spending: bool = True,
        spending_coupling: Optional[float] = None,
        fed_backstop: bool = False,
        enable_vice_markets: bool = True,
        vice_legal: bool = False,
        pay_ior: bool = False,
        monetary_regime: str = "fixed_rate",
        monetary_target_pct: float = 4.0,
        sterilize_ior: bool = False,
        gold_cover_pct: float = 40.0,
        gold_mining_mode: str = "elastic",
        gold_hoarding_runs: bool = True,
        gold_shock_mode: str = "none",
        realistic_init_demographics: bool = False,
        staple_pantry_mult: float = 2.0,
        food_price_extrapolation: bool = False,
        tax_progressivity: float = 1.0,
        rd_divide_by_capital: bool = False,
        rd_speed_mult: Optional[float] = None,
        rd_power_mult: Optional[float] = None,
        use_bea_depreciation: bool = True,
        enable_grain_futures: bool = True,
        enable_deep_futures: bool = True,
        enable_going_concern_ma: bool = True,
        enable_dynamic_banking: bool = True,
        init_banks: Optional[int] = None,
        enable_smooth_fiscal_school: bool = True,
        enable_gig_clearing: bool = True,
        enable_organic_dynamics: bool = True,
        init_adults: int = 1000,
        init_merchant_grain_qtrs: float = 0.85,
        enable_v60_livestock: bool = True,
        enable_v60_heirloom: bool = True,
        enable_v60_cold_chain: bool = True,
        enable_v60_social_forage: bool = True,
        enable_targeted_food_relief: bool = False,
        enable_rent_tax_evasion: bool = False,
        enable_realistic_visibility: bool = True,
        enable_bank_audits: bool = False,
        enable_mkt_stats_bureau: bool = False,
        enable_active_survival: bool = True,
        enable_food_riots: bool = True,
        enable_historical_eras: bool = True,
        historical_era_mode: str = "endogenous",
        enable_speculator_banks: bool = True,
        usury_cap_pct: float = 36.0,
        enable_criminal_record: bool = True,
    ) -> None:
        if monetary_regime not in VALID_MONETARY_REGIMES:
            raise ValueError(
                f"Unknown monetary_regime={monetary_regime!r}; expected one of {VALID_MONETARY_REGIMES}"
            )
        if gold_mining_mode not in VALID_GOLD_MINING_MODES:
            raise ValueError(
                f"Unknown gold_mining_mode={gold_mining_mode!r}; expected one of {VALID_GOLD_MINING_MODES}"
            )
        if gold_shock_mode not in VALID_GOLD_SHOCK_MODES:
            raise ValueError(
                f"Unknown gold_shock_mode={gold_shock_mode!r}; expected one of {VALID_GOLD_SHOCK_MODES}"
            )
        if historical_era_mode not in VALID_HISTORICAL_ERA_MODES:
            raise ValueError(
                f"Unknown historical_era_mode={historical_era_mode!r}; expected one of {VALID_HISTORICAL_ERA_MODES}"
            )
        self.rng = random.Random(world_seed)
        self.nat_rng = random.Random(nat_seed)
        self.ledger = Ledger()
        self.quarter = 0
        self.init_adults: int = max(200, int(init_adults))
        self.town_scale: float = self.init_adults / 1000.0
        self.TOTAL_LAND: float = 1000.0 * self.town_scale
        self.cultivated_land: float = self.TOTAL_LAND
        self.market_clearing_treasury: bool = bool(market_clearing_treasury)
        if spending_coupling is None:
            self.spending_coupling: float = 1.0 if bool(coupled_spending) else 0.0
        else:
            self.spending_coupling = max(0.0, float(spending_coupling))
        self.coupled_spending: bool = (self.spending_coupling > 0.0)
        self.fed_backstop: bool = bool(fed_backstop)
        self.enable_vice_markets: bool = bool(enable_vice_markets)
        self.vice_legal: bool = bool(vice_legal)
        self.pay_ior: bool = bool(pay_ior)
        self.last_ior_paid_cents: int = 0
        self.monetary_regime: str = str(monetary_regime)
        self.monetary_target_pct: float = float(monetary_target_pct)
        self.sterilize_ior: bool = bool(sterilize_ior)
        self.gold_cover_pct: float = max(1.0, float(gold_cover_pct))
        self.gold_mining_mode: str = str(gold_mining_mode)
        self.gold_hoarding_runs: bool = bool(gold_hoarding_runs)
        self.gold_shock_mode: str = str(gold_shock_mode)
        self.realistic_init_demographics: bool = bool(realistic_init_demographics)
        self.staple_pantry_mult: float = max(0.0, float(staple_pantry_mult))
        self.food_price_extrapolation: bool = bool(food_price_extrapolation)
        self.tax_progressivity: float = max(-0.5, min(2.5, float(tax_progressivity)))
        self.rd_divide_by_capital: bool = bool(rd_divide_by_capital)
        if rd_speed_mult is not None:
            self.rd_speed_mult: float = max(0.0, min(6.0, float(rd_speed_mult)))
            self.rd_power_mult: float = self.rd_speed_mult / 4.0
        elif rd_power_mult is not None:
            self.rd_power_mult = max(0.0, min(3.0, float(rd_power_mult)))
            self.rd_speed_mult = 4.0 * self.rd_power_mult
        else:
            self.rd_speed_mult = 1.0
            self.rd_power_mult = 0.25
        self.use_bea_depreciation: bool = bool(use_bea_depreciation)
        self.enable_grain_futures: bool = bool(enable_grain_futures)
        self.enable_deep_futures: bool = bool(enable_deep_futures)
        self.enable_going_concern_ma: bool = bool(enable_going_concern_ma)
        self.enable_dynamic_banking: bool = bool(enable_dynamic_banking)
        if not self.enable_dynamic_banking:
            self.init_banks: int = 2
        elif init_banks is not None:
            self.init_banks = max(2, min(12, int(init_banks)))
        else:
            self.init_banks = max(2, min(12, 4 + max(0, int(round((self.init_adults - 1000) / 1000.0)))))
        self.enable_smooth_fiscal_school: bool = bool(enable_smooth_fiscal_school)
        self.enable_gig_clearing: bool = bool(enable_gig_clearing)
        self.enable_organic_dynamics: bool = bool(enable_organic_dynamics)
        self.init_merchant_grain_qtrs: float = max(0.0, float(init_merchant_grain_qtrs))
        self.enable_v60_livestock: bool = bool(enable_v60_livestock)
        self.enable_v60_heirloom: bool = bool(enable_v60_heirloom)
        self.enable_v60_cold_chain: bool = bool(enable_v60_cold_chain)
        self.enable_v60_social_forage: bool = bool(enable_v60_social_forage)
        self.enable_targeted_food_relief: bool = bool(enable_targeted_food_relief)
        self.enable_rent_tax_evasion: bool = bool(enable_rent_tax_evasion)
        self.enable_realistic_visibility: bool = bool(enable_realistic_visibility)
        self.enable_bank_audits: bool = bool(enable_bank_audits)
        self.enable_mkt_stats_bureau: bool = bool(enable_mkt_stats_bureau)
        self.enable_active_survival: bool = bool(enable_active_survival)
        self.enable_food_riots: bool = bool(enable_food_riots)
        self.enable_historical_eras: bool = bool(enable_historical_eras)
        self.historical_era_mode: str = str(historical_era_mode)
        self.enable_speculator_banks: bool = bool(enable_speculator_banks)
        self.usury_cap_pct: float = max(1.0, float(usury_cap_pct))
        self.enable_criminal_record: bool = bool(enable_criminal_record)
        self.spoil_food_perish_eff: float = SPOIL_FOOD_PERISH
        self._sync_depreciation_rates()
        self.gold_mint_price_cents: int = 20_67
        self.fed_gold_oz: float = 0.0
        self._gold_init_vault_oz: float = 0.0
        self._gold_base_cost_idx: float = 1.0
        self._gold_mining_rate_ema: float = 0.015
        self._gold_mining_labor_drag: float = 0.0
        self._gold_clearing_rate: float = 0.045
        self.last_gold_mined_oz: float = 0.0
        self.last_gold_mint_cents: int = 0
        self.last_gold_hoard_net_cents: int = 0
        self.last_gold_run_unmet_cents: int = 0
        self.gold_convertibility_suspended_qtrs: int = 0
        self.last_gold_wall_hits: int = 0
        self.last_gold_liquidity_shortfall_cents: int = 0
        self._recent_bank_crisis_qtrs: int = 0
        self._bank_gold_shortfall_q: Dict[str, int] = {}
        if self.monetary_regime == "gold_standard":
            # Gold physics strictly forbids Treasury monetization by the central bank
            self.fed_backstop = False
            self.market_clearing_treasury = True
        self.last_ior_sterilized_cents: int = 0
        self.last_fed_omo_cents: int = 0
        self.cum_fed_omo_cents: int = 0
        self._ngdp_q_history: List[int] = []
        self._ngdp_4q_history: List[float] = []
        self._cpi_q_history: List[float] = []
        self._ngdp_target_y0_cents: float | None = None
        self._ngdp_target_q0: int = 1
        self._base_money_r0_cents: float | None = None
        self._base_money_q0: int = 1
        self._base_money_k0: float = 1.0
        self._real_gdp_growth_ema: float = 0.02
        self._regime_i_star: float = max(0.02, self.monetary_target_pct / 100.0)
        self._regime_next_rate: float | None = None
        self._last_reserve_scarcity: float = 0.0
        self._last_cpi_yoy: float = 0.02
        self._last_ngdp_ann_cents: float = 0.0
        self._last_ngdp_target_ann_cents: float = 0.0
        self._last_ngdp_gap_log: float = 0.0
        self._last_ngdp_yoy_log: float = 0.0
        self._last_base_money_cents: int = 0
        self._last_base_money_target_cents: float = 0.0
        self._last_base_money_gap_log: float = 0.0

        self.policy_rate = round(self.nat_rng.uniform(0.025, 0.075), 4)
        self.tax_mult = round(self.nat_rng.uniform(0.80, 1.25), 3)
        self.gov_spend_mult: float = 1.0
        self.public_infra = (
            self.rng.uniform(1180.0, 1320.0)
            if self.init_adults == 1000
            else self.rng.uniform(1180.0, 1320.0) * self.town_scale
        )
        self.price_index = 100.0
        self.expected_infl = 0.02
        self.infl_history: List[float] = [0.02]
        self.house_price_growth_history: List[float] = [0.0]
        self.policy_rate_history: List[float] = [self.policy_rate]
        self.tax_mult_history: List[float] = [self.tax_mult]

        self.land_price_cents: int = 1_800_00
        self.house_price_cents: int = 2_500_00
        self.last_avg_rent_per_parcel_cents: int = 28_00

        self.intra_frontier: Dict[str, float] = {s: 0.0 for s in SECTORS}
        self.general_pool_contrib: Dict[str, float] = {s: 0.0 for s in SECTORS}
        self.pub_intra_base: Dict[str, float] = {s: 0.0 for s in SECTORS}
        self.pub_cross_base: Dict[str, float] = {s: 0.0 for s in SECTORS}
        self.last_rd_velocity: Dict[str, float] = {s: 0.0 for s in SECTORS}

        if not self.enable_dynamic_banking:
            self.banks = ["BankA", "BankB"]
            self._next_bank_seq: int = 3
        else:
            self.banks = [f"Bank{i}" for i in range(1, self.init_banks + 1)]
            self._next_bank_seq = self.init_banks + 1
        init_tb_y = max(0.01, self.policy_rate * 0.90)
        self.tbill_yield: float = init_tb_y
        self.bank_bond_yield: Dict[str, float] = {b: init_tb_y for b in self.banks}
        self.bank_mort_yield: Dict[str, float] = {b: self.policy_rate + 0.020 for b in self.banks}
        self.bank_loss_ema: Dict[str, float] = {b: 0.0025 for b in self.banks}
        self.bank_q_losses_cents: Dict[str, int] = {b: 0 for b in self.banks}
        self.bank_failures_total: Dict[str, int] = {b: 0 for b in self.banks}
        self.bank_receivership_qtrs: Dict[str, int] = {b: 0 for b in self.banks}
        self.bank_age_qtrs: Dict[str, int] = {b: 12 for b in self.banks}
        self._bank_start_eq_q: Dict[str, int] = {}
        self._bank_div_paid_q: Dict[str, int] = {}
        self._bank_recap_in_q: Dict[str, int] = {}
        self._pa_exit_candidates: set[str] = set()
        self.bank_roe_ema: float = 0.08
        self._bank_entry_cooldown_q: int = 0
        self.last_bank_entries: int = 0
        self.last_bank_exits: int = 0
        self.cum_bank_entries: int = 0
        self.cum_bank_exits: int = 0
        self.fdic_deficit_cents: int = 0
        self.last_fdic_assessments_cents: int = 0
        self.last_bail_in_cents: int = 0
        self.last_shareholder_levy_cents: int = 0
        self.last_bank_failures: int = 0
        self._failed_banks_this_q: set[str] = set()
        # v6.1 Epistemic Visibility & Modern State Bureaucracies State
        self.bank_reported_car: Dict[str, float] = {}
        self.bank_last_report_q: Dict[str, int] = {b: -(idx % 4) for idx, b in enumerate(self.banks)}
        self.bank_last_fail_q: Dict[str, int] = {b: -99 for b in self.banks}
        self._bank_pca_active: Dict[str, bool] = {b: False for b in self.banks}
        self._bank_pca_qtrs: Dict[str, int] = {b: 0 for b in self.banks}
        self.last_bank_pca_interventions: int = 0
        self.last_bank_car_report_rmse_pp: float = 0.0
        self.last_gov_audit_payroll_cents: int = 0
        self.last_gov_stats_payroll_cents: int = 0
        self.last_wage_signal_err_pct: float = 0.0
        self.last_roi_signal_err_pp: float = 0.0

        # Sovereign Bond Market & Fiscal Discipline Telemetry State
        self.last_tbill_auction_need_cents: int = 0
        self.last_tbill_auction_demand_cents: int = 0
        self.last_tbill_auction_issued_priv_cents: int = 0
        self.last_tbill_auction_shortfall_cents: int = 0
        self.last_treasury_austerity_mult: float = 1.0
        self.last_fed_monetized_cents: int = 0
        self.last_tbill_retired_cents: int = 0
        self.last_tbill_secondary_dealer_cents: int = 0
        self.cum_tbill_issued_priv_cents: int = 0
        self.cum_fed_monetized_cents: int = 0
        self.cum_tbill_shortfall_qtrs: int = 0
        self.cum_austerity_qtrs: int = 0
        self._treasury_austerity_state: float = 1.0
        self._tbill_stress_ema: float = 0.0
        self._tbill_monet_ema: float = 0.0
        self._tbill_infl_ema: float = 0.02
        self._last_pub_debt_gdp: float = 0.0
        self._last_q_non_interest_outlays_cents: int = 0
        self._last_q_mandatory_step6_cents: int = 20_000_00
        self._last_q_total_outlays_cents: int = 0
        self._last_natural_wage_est: int = 190_00
        self._in_treasury_auction: bool = False
        self._q_priv_auction_exhausted: bool = False
        self._tb_sec_buyer_pool: List[str] | None = None
        self.sovereign_loss_ema: float = 0.0
        self.last_sovereign_default_cents: int = 0
        self.cum_sovereign_default_cents: int = 0
        self.cum_sovereign_default_qtrs: int = 0
        self.last_ubi_cents: int = 0
        self.last_ubi_per_adult_cents: int = 0
        self.last_hh_service_cents: int = 0
        self.last_hh_service_providers: int = 0
        self.last_hh_serv_clear_price_cents: int = 85_00
        self.last_informal_gig_share: float = 0.0
        self.last_gig_crime_incidents: int = 0
        self.last_job_switch_know_transfers: int = 0
        self.last_school_quality: float = 0.85

        # Hazardous / Vice Luxury Markets State & Telemetry
        self.vice_goods_price_cents: int = 45_00 if self.vice_legal else 125_00
        self.vice_serv_price_cents: int = 90_00 if self.vice_legal else 250_00
        self.last_vice_goods_rev_cents: int = 0
        self.last_vice_serv_rev_cents: int = 0
        self.last_vice_goods_price_cents: int = 0
        self.last_vice_serv_price_cents: int = 0
        self.last_vice_goods_providers: int = 0
        self.last_vice_serv_providers: int = 0
        self.last_vice_consumers_cnt: int = 0
        self.last_vice_med_remissions_cnt: int = 0
        self.last_vice_seizures_cnt: int = 0
        self.last_vice_enforcement_incidents: int = 0
        self.last_vice_excise_tax_cents: int = 0
        self.last_vice_fines_cents: int = 0
        self.last_vice_goods_u: float = 0.0
        self.last_vice_serv_u: float = 0.0
        self.last_mean_vice_ill_q: float = 0.0

        # Corporate Bond Market State (10th exact bilateral SFC pair: corp_bonds / corp_bond_liab)
        self.corp_bond_yield: float = self.policy_rate + 0.025
        self.corp_bond_loss_ema: float = 0.0020
        self.last_corp_bond_issued_cents: int = 0
        self.last_corp_bond_default_cents: int = 0
        self.last_corp_bond_coupon_cents: int = 0
        self.last_corp_bond_amort_cents: int = 0

        # Broad Equity & Multi-Sector R&D / Health Telemetry State
        self.last_equity_div_yield: float = 0.045
        self.last_rd_earnings_by_guild: Dict[str, int] = {g: 0 for g in GUILDS}
        self.last_med_coverage: float = 1.0
        self.last_ghost_closures: int = 0

        # Commodity Storage, Real Food Price Benchmark, Pantry & Malthus Land-Clearing Telemetry State
        self.real_food_price_hist: List[float] = []
        self.food_price_growth_history: List[float] = []
        self._prev_food_price_cents: int | None = None
        self.last_exp_food_p_growth_q: float = 0.0
        self.last_merchant_grain_bought_u: float = 0.0
        self.last_merchant_grain_sold_u: float = 0.0
        self.last_merchant_grain_rev_cents: int = 0
        self.last_merchant_grain_cost_cents: int = 0
        self.last_pantry_drawn_u: float = 0.0
        self.last_pantry_restocked_u: float = 0.0
        self.last_max_land_clear_q: float = math.sqrt(max(1.0, self.cultivated_land))

        # Non-Perishable (Staple) Food & Housing Real Numéraire Anchors (read-only telemetry; set on Q1)
        self._init_staple_food_price_cents: int | None = None
        self._init_house_price_cents: int | None = None
        self._init_rent_price_cents: int | None = None

        # Grain Futures Market State & Telemetry (v5.8 Stage 1)
        self.open_futures: List[Dict[str, Any]] = []
        self.last_futures_contracts_cnt: int = 0
        self.last_futures_qty_u: float = 0.0
        self.last_futures_fwd_price_cents: int = 0
        self.last_futures_adv_cents: int = 0
        self.last_futures_deliv_u: float = 0.0

        # Going-Concern Distressed M&A & Multi-Buyer Liquidation Auction Telemetry (v5.8 Stage 1)
        self.last_going_concern_firm_acqs: int = 0
        self.last_going_concern_indiv_acqs: int = 0
        self.last_multi_buyer_liq_buyers: int = 0
        self.last_salvage_proceeds_cents: int = 0
        self.last_salvage_book_cents: int = 0
        self.last_salvage_recovery_pct: float = 0.0

        # v6.0 Natural Food-Resilience Agro-Ecosystem & Targeted Relief Telemetry
        self.last_livestock_milk_u: float = 0.0
        self.last_livestock_slaughter_meat_u: float = 0.0
        self.last_feed_grain_diverted_u: float = 0.0
        self.last_wool_rev_cents: int = 0
        self.last_heirloom_prod_u: float = 0.0
        self.last_heirloom_sold_u: float = 0.0
        self.last_heirloom_converted_farms: int = 0
        self.last_heirloom_remediating_farms: int = 0
        self.last_foraging_food_u: float = 0.0
        self.last_foraging_adults_cnt: int = 0
        self.last_ffw_food_u: float = 0.0
        self.last_ffw_workers_cnt: int = 0
        self.last_kin_food_transfers_cnt: int = 0
        self.last_private_charity_cents: int = 0
        self.last_targeted_food_relief_cents: int = 0

        # v6.2 Active Survival Economy & Endogenous Food Riots / Speculator Observation Hook
        self.last_gig_food_bought_u: float = 0.0
        self.last_wff_food_u: float = 0.0
        self.last_wff_helpers_cnt: int = 0
        self.last_wff_cash_cents: int = 0
        self.last_crime_food_stolen_u: float = 0.0
        self.last_crime_incidents_prev: int = 0
        self.riot_unrest_momentum: float = 0.0
        self.riot_chill_qtrs: int = 0
        self.last_riot_triggered: bool = False
        self.last_riot_risk_prob: float = 0.0
        self.last_riot_mob_cnt: int = 0
        self.last_riot_merch_seized_u: float = 0.0
        self.last_riot_farm_seized_u: float = 0.0
        self.last_riot_merch_loss_cents: int = 0
        self.last_riot_damage_cents: int = 0
        self.last_riot_casualties: int = 0
        self.last_riot_obs: Dict[str, Any] = {}
        self.speculator_riot_policy_fn: Optional[Callable[[Any, Dict[str, Any]], Any]] = None

        # v6.3 Three-Era Historical U.S. Fiscal-Monetary Regime State (100% passive when enable_historical_eras=False)
        self.current_era: int = 0
        self.era_tenure_qtrs: int = 0
        self.era_transition_history: List[Dict[str, Any]] = []
        self.last_era_transition: Optional[str] = None
        self._era_pol_noise_ar1: float = 0.0
        self._era_base_spending_coupling: float = self.spending_coupling
        self._era_roll_unemp: List[float] = []
        self._era_roll_cpi_yoy: List[float] = []
        self._era_roll_bank_fails: List[int] = []
        self._era_roll_riots: List[int] = []
        self._era_roll_famines: List[int] = []
        self._era_roll_real_gdp_g: List[float] = []
        self._era_roll_austerity: List[int] = []
        self._era_roll_gold_stress: List[int] = []
        self._era_roll_policy_rate: List[float] = []
        self._era_roll_tbill_yield: List[float] = []
        self._era_roll_deficit_gdp: List[float] = []
        self._era_gold_coin_settled_q: int = 0

        # v6.3 Speculator-Chartered Permissive Banks & Usury Cap State (100% passive when enable_speculator_banks=False)
        self.speculator_banks: set[str] = set()
        self.spec_bank_loss_ema: Dict[str, float] = {}
        self._unmet_survival_borrowers_prev: int = 0
        self._spec_bank_charter_cooldown_q: int = 0
        self.cum_spec_bank_entries: int = 0
        self.cum_spec_bank_failures: int = 0
        self.last_spec_bank_entries: int = 0
        self.last_spec_bank_failures: int = 0
        self.last_spec_unsec_issued_cents: int = 0
        self.last_spec_unsec_borrowers: int = 0
        self.last_spec_pawn_issued_cents: int = 0
        self.last_spec_pawn_borrowers: int = 0
        self.last_spec_food_bought_u: float = 0.0
        self.last_spec_garnished_cents: int = 0
        self.last_spec_unsec_defaults_cnt: int = 0
        self.last_spec_unsec_wo_cents: int = 0
        self.last_spec_pawn_foreclosures_cnt: int = 0
        self.last_spec_pawn_housing_seized_u: float = 0.0
        self.last_spec_pawn_wo_cents: int = 0
        self.last_spec_usury_cap_binding: bool = False
        self.last_spec_usury_rejected_cnt: int = 0
        self.last_spec_voluntary_dole_u: float = 0.0
        self.last_spec_voluntary_dole_qtrs_flag: bool = False
        self.last_spec_unsec_avg_rate_pct: float = 0.0
        self.last_spec_pawn_avg_rate_pct: float = 0.0

        self.citizens: Dict[str, CitizenV5] = {}
        self.next_hid_seq = 0
        self.firms: Dict[str, FirmV5] = {}
        self.next_fid_seq = 0
        self.history: List[Dict[str, Any]] = []
        self._pending_policy: Dict[str, float] | None = None
        self._forward_guidance_policy: Dict[str, float] | None = None

        if self.enable_historical_eras:
            self._init_historical_era_state()

        self._bootstrap()
        for b in self.banks:
            self.bank_reported_car[b] = self._bank_car(b)

    def _init_historical_era_state(self) -> None:
        """Initializes monetary, fiscal & banking parameters cleanly for the starting historical era."""
        mode = self.historical_era_mode
        if mode in ("endogenous", "era1_gold"):
            self.current_era = 1
            self.monetary_regime = "gold_standard"
            self.gold_cover_pct = 40.0
            self.monetary_target_pct = 4.0
            self.fed_backstop = False
            self.market_clearing_treasury = True
            self.pay_ior = False
            self.sterilize_ior = False
            self.spending_coupling = 0.50
            self.coupled_spending = True
            self.gov_spend_mult = 0.62
            self.tax_progressivity = 0.45
            self.tax_mult = 0.58
        elif mode == "era2_bretton_woods":
            self.current_era = 2
            self.monetary_regime = "taylor_rule"
            self.monetary_target_pct = 2.5
            self.fed_backstop = False
            self.market_clearing_treasury = True
            self.pay_ior = False
            self.sterilize_ior = False
            self.spending_coupling = 1.05
            self.coupled_spending = True
            self.gov_spend_mult = 0.96
            self.tax_progressivity = 1.75
            self.tax_mult = 1.04
        else:  # "era3_modern_fiat"
            self.current_era = 3
            self.monetary_regime = "taylor_rule"
            self.monetary_target_pct = 2.0
            self.fed_backstop = False
            self.market_clearing_treasury = True
            self.pay_ior = True
            self.sterilize_ior = True
            self.spending_coupling = 1.10
            self.coupled_spending = True
            self.gov_spend_mult = 1.02
            self.tax_progressivity = 0.85
            self.tax_mult = 0.94
        self._era_base_spending_coupling = self.spending_coupling
        self._regime_i_star = max(0.02, self.monetary_target_pct / 100.0)
        self.tax_mult_history = [self.tax_mult]
        init_tb_e = max(0.01, self.policy_rate * 0.90)
        self.tbill_yield = init_tb_e
        for b in self.banks:
            self.bank_bond_yield[b] = init_tb_e
            self.bank_mort_yield[b] = self.policy_rate + 0.020

    def _era_bank_div_target_car(self, bank: Optional[str] = None) -> float:
        if not self.enable_historical_eras:
            return 0.095
        if bank is not None and bank in self.speculator_banks:
            return 0.140 if self.current_era == 1 else 0.090
        if self.current_era == 1:
            return 0.200
        if self.current_era == 2:
            return 0.120
        return 0.095

    def _era_bank_leverage_floor(self, bank: Optional[str] = None) -> float:
        if not self.enable_historical_eras:
            return 0.035
        if bank is not None and bank in self.speculator_banks:
            return 0.080 if self.current_era == 1 else 0.035
        if self.current_era == 1:
            return 0.120
        if self.current_era == 2:
            return 0.050
        return 0.035

    def _era_bank_recap_target_car(self) -> float:
        if not self.enable_historical_eras:
            return 0.085
        if self.current_era == 1:
            return 0.180
        if self.current_era == 2:
            return 0.105
        return 0.085

    def _era_bank_tier1_clawback_frac(self) -> float:
        if self.enable_historical_eras and self.current_era == 1:
            return 0.38
        return 0.20

    def _era_deposit_passthrough(self) -> float:
        if not self.enable_historical_eras:
            return 0.58
        if self.current_era == 1:
            return 0.22
        if self.current_era == 2:
            return 0.45
        return 0.58

    def _crim_eff(self, c: CitizenV5) -> float:
        """Smooth criminal proficiency / formal-labor scarring index in [0, 1)."""
        if (not self.enable_criminal_record) or c.criminal_record <= 0.0:
            return 0.0
        return 1.0 - math.exp(-1.15 * c.criminal_record)

    def _bank_floor_scale(self) -> float:
        if (not self.enable_dynamic_banking) and self.init_adults == 1000:
            return 1.0
        return (2.0 * self.town_scale) / float(max(2, len(self.banks)))

    def _peer_banks(self, bank: str, sort_by_reserves: bool = True) -> List[str]:
        peers = [b for b in self.banks if b != bank]
        if len(peers) <= 1 or not sort_by_reserves:
            return peers
        peers.sort(key=lambda b: (self.ledger.get(b, "reserves"), b), reverse=True)
        return peers

    def _bootstrap(self) -> None:
        eq_buf = self.rng.randint(64_000_00, 82_000_00)
        n_init_b = max(1, len(self.banks))
        if (not self.enable_dynamic_banking) and self.init_adults == 1000 and n_init_b == 2:
            per_bank_res_base = 700_000_00
            per_bank_eq = eq_buf
        else:
            per_bank_res_base = int(round((1_400_000_00 * self.town_scale) / n_init_b))
            per_bank_eq = int(round((2 * eq_buf * self.town_scale) / n_init_b))
        if self.enable_historical_eras and self.current_era == 1:
            # 19th-century Classical Gold banks start with thicker initial capital (~22% CAR equivalent)
            per_bank_eq = int(round(per_bank_eq * 1.80))
        for b in self.banks:
            # Zero initial government debt (tbill_liab = 0, tbills = 0, tsa_fed = 0, tsa_liab = 0) across all modes:
            # commercial bank reserves and shareholder equity balance cleanly against Fed reserve_liab & Shareholders.
            self.ledger.post([
                (b, "reserves", +per_bank_res_base + per_bank_eq), ("Fed", "reserve_liab", -(per_bank_res_base + per_bank_eq)),
                (b, "bank_equity", -per_bank_eq), ("Shareholders", "bank_equity_asset", +per_bank_eq),
            ])

        n_adults_init = self.init_adults
        n_landlords_init = 50 if n_adults_init == 1000 else max(1, int(round(50 * self.town_scale)))
        parcels_per_ll = self.TOTAL_LAND / float(n_landlords_init)
        ret_cut_init = 830 if n_adults_init == 1000 else int(round(830 * self.town_scale))

        guild_quotas = [
            (g_name, cnt if n_adults_init == 1000 else int(round(cnt * self.town_scale)))
            for g_name, cnt in (("MEDICAL", 32), ("ENG", 110), ("TRADES", 72), ("WHITE_COLLAR", 36))
        ]
        assigned: List[str] = []
        for g_name, cnt in guild_quotas:
            assigned.extend([g_name] * cnt)
        while len(assigned) < n_adults_init:
            assigned.append("UNSKILLED")
        if len(assigned) > n_adults_init:
            del assigned[n_adults_init:]
        self.rng.shuffle(assigned)

        if not self.realistic_init_demographics:
            for i in range(n_adults_init):
                hid = f"H{self.next_hid_seq}"
                self.next_hid_seq += 1
                bank = self.banks[i % n_init_b]
                age_q = self.rng.randint(260, 320) if i >= ret_cut_init else self.rng.randint(72, 252)
                is_ll = i < n_landlords_init
                parcels = parcels_per_ll if is_ll else 0.0
                g = assigned[i]
                kids: List[int] = []
                if 80 <= age_q <= 180:
                    if self.rng.random() < 0.65:
                        kids.append(self.rng.randint(1, 71))
                    if self.rng.random() < 0.35:
                        kids.append(self.rng.randint(1, 71))
                init_house = (
                    2.20 if is_ll
                    else (1.85 if (age_q >= 176 and self.rng.random() < 0.30) else 1.05)
                )
                init_lux = (
                    2.10 if is_ll
                    else (0.95 if g != "UNSKILLED" else (0.45 if age_q >= 148 else 0.15))
                )
                init_fam_eq = 1.0 + 0.45 * len(kids)
                init_pantry_half = round(0.50 * 0.40 * 0.78 * init_fam_eq, 4)
                init_pantry_staple = (
                    init_pantry_half
                    if self.staple_pantry_mult == 1.0
                    else round(init_pantry_half * self.staple_pantry_mult, 4)
                )
                c = CitizenV5(
                    hid=hid, bank=bank, age_qtrs=age_q, is_landlord=is_ll,
                    land_parcels=parcels, housing_stock=init_house,
                    luxury_goods_stock=init_lux,
                    pantry_perish=init_pantry_half, pantry_staple=init_pantry_staple,
                    literacy=self.rng.uniform(0.60, 0.95), guild=g, dependents_qtrs=kids,
                    last_net_cents=180_00,
                    vice_habit=0.0,
                    vice_taste=round(self.rng.betavariate(1.75, 3.25), 4),
                )
                self.citizens[hid] = c
                if 72 <= age_q <= 140 and not is_ll:
                    self._create_mortgage(bank, hid, 1_100_00)
                else:
                    self._create_loan(bank, hid, 350_00)

            # Seed realistic multi-generational parent_id links across initial 1,000 citizens
            all_init = list(self.citizens.values())
            parent_child_counts: Dict[str, int] = {c.hid: 0 for c in all_init}
            for child_c in all_init:
                if child_c.age_qtrs <= 220:
                    cand_parents = [
                        p for p in all_init
                        if p.hid != child_c.hid
                        and 84 <= (p.age_qtrs - child_c.age_qtrs) <= 156
                        and parent_child_counts[p.hid] < 3
                    ]
                    if cand_parents:
                        chosen_p = self.rng.choice(cand_parents)
                        child_c.parent_id = chosen_p.hid
                        parent_child_counts[chosen_p.hid] += 1
        else:
            # Realistic Stationary Starting Population Pyramid (t=0):
            # Draw 1,000 adult quarterly ages [72..392] (ages 18-98) from the model's exact
            # stationary illness-mortality survival curve S(a), initialize illness_severity from
            # the age-conditional stationary distribution, and match 0-17 cohort density smoothly.
            ages_axis, surv_cdf, s_grid, cond_ill_cdfs, sum_surv = stationary_adult_age_illness_model(
                med_frontier_tfp=1.0,
                med_coverage=0.90,
                min_age_q=72,
                max_age_q=392,
            )

            def _invert_cdf(cdf_arr: List[float], u_val: float) -> int:
                lo_i, hi_i = 0, len(cdf_arr) - 1
                while lo_i < hi_i:
                    mid_i = (lo_i + hi_i) // 2
                    if cdf_arr[mid_i] < u_val:
                        lo_i = mid_i + 1
                    else:
                        hi_i = mid_i
                return lo_i

            sampled_ages: List[int] = []
            for k in range(n_adults_init):
                u_a = (k + self.rng.random()) / float(n_adults_init)
                sampled_ages.append(ages_axis[_invert_cdf(surv_cdf, u_a)])
            self.rng.shuffle(sampled_ages)

            # Assign landlords preferentially among older/established adults (exact TOTAL_LAND conservation)
            ll_keys: List[Tuple[float, int]] = []
            for i, aq in enumerate(sampled_ages):
                w_ll = max(0.10, ((aq - 120) / 40.0) ** 1.5) if aq >= 140 else 0.02
                u_ll = max(1e-12, self.rng.random())
                ll_keys.append((u_ll ** (1.0 / w_ll), i))
            ll_keys.sort(key=lambda pair: pair[0], reverse=True)
            landlord_idxs = {idx for _, idx in ll_keys[:n_landlords_init]}

            # Distribute dependent children (ages 1..71 qtrs) smoothly across parents aged 20-45 (80..180 qtrs)
            # calibrated to match the age-18 cohort density smoothly (true stationary population pyramid)
            density_18_per_q = float(n_adults_init) / sum_surv
            target_kids = max(1, int(round(72.0 * density_18_per_q)))
            kid_ages: List[int] = [
                max(1, min(71, 1 + int(((k + self.rng.random()) / float(target_kids)) * 71.0)))
                for k in range(target_kids)
            ]
            self.rng.shuffle(kid_ages)

            kids_by_idx: List[List[int]] = [[] for _ in range(n_adults_init)]
            parent_pool_idxs = [i for i, aq in enumerate(sampled_ages) if 80 <= aq <= 180]
            for ka in kid_ages:
                bio_cands = [
                    i for i in parent_pool_idxs
                    if (sampled_ages[i] - ka) >= 72 and len(kids_by_idx[i]) < 3
                ]
                if not bio_cands:
                    bio_cands = [i for i in parent_pool_idxs if len(kids_by_idx[i]) < 3]
                if bio_cands:
                    chosen_p_idx = self.rng.choice(bio_cands)
                    kids_by_idx[chosen_p_idx].append(ka)

            for i in range(n_adults_init):
                hid = f"H{self.next_hid_seq}"
                self.next_hid_seq += 1
                bank = self.banks[i % n_init_b]
                age_q = sampled_ages[i]
                is_ll = i in landlord_idxs
                parcels = parcels_per_ll if is_ll else 0.0
                g = assigned[i]
                kids = kids_by_idx[i]

                ill_idx = _invert_cdf(cond_ill_cdfs[age_q], self.rng.random())
                init_ill = 0.0 if ill_idx == 0 else round(s_grid[ill_idx], 4)
                init_health = 1.0 if init_ill <= 0.0 else round(max(0.35, min(1.0, 1.0 - 0.30 * init_ill)), 3)

                init_house = (
                    2.20 if is_ll
                    else (1.85 if (age_q >= 176 and self.rng.random() < 0.30) else 1.05)
                )
                init_lux = (
                    2.10 if is_ll
                    else (0.95 if g != "UNSKILLED" else (0.45 if age_q >= 148 else 0.15))
                )
                init_fam_eq = 1.0 + 0.45 * len(kids)
                init_pantry_half = round(0.50 * 0.40 * 0.78 * init_fam_eq, 4)
                init_pantry_staple = (
                    init_pantry_half
                    if self.staple_pantry_mult == 1.0
                    else round(init_pantry_half * self.staple_pantry_mult, 4)
                )
                c = CitizenV5(
                    hid=hid, bank=bank, age_qtrs=age_q, is_landlord=is_ll,
                    land_parcels=parcels, housing_stock=init_house,
                    luxury_goods_stock=init_lux,
                    pantry_perish=init_pantry_half, pantry_staple=init_pantry_staple,
                    literacy=self.rng.uniform(0.60, 0.95), guild=g, dependents_qtrs=kids,
                    health=init_health,
                    illness_severity=init_ill,
                    last_net_cents=180_00,
                    vice_habit=0.0,
                    vice_taste=round(self.rng.betavariate(1.75, 3.25), 4),
                )
                self.citizens[hid] = c
                if 72 <= age_q <= 140 and not is_ll:
                    self._create_mortgage(bank, hid, 1_100_00)
                else:
                    self._create_loan(bank, hid, 350_00)

            # Seed realistic multi-generational parent_id links across the full 18-98 pyramid
            all_init = list(self.citizens.values())
            parent_child_counts = {c.hid: 0 for c in all_init}
            for child_c in all_init:
                if child_c.age_qtrs <= 280:
                    cand_parents = [
                        p for p in all_init
                        if p.hid != child_c.hid
                        and 84 <= (p.age_qtrs - child_c.age_qtrs) <= 156
                        and parent_child_counts[p.hid] < 3
                    ]
                    if cand_parents:
                        chosen_p = self.rng.choice(cand_parents)
                        child_c.parent_id = chosen_p.hid
                        parent_child_counts[chosen_p.hid] += 1

        # Seed broad initial equity_shares (10,000 total) across starting savers, skilled workers & landholders
        eq_weights: List[Tuple[CitizenV5, float]] = []
        for c in all_init:
            w = 0.0
            if c.land_parcels > 0:
                w += 6.0
            if c.age_qtrs >= 160:
                w += 1.8 * ((c.age_qtrs - 140) / 100.0)
            if c.guild != "UNSKILLED":
                w += 1.6
            if c.housing_stock >= 1.5:
                w += 1.2
            if w > 0.0 and (c.land_parcels > 0 or c.guild != "UNSKILLED" or self.rng.random() < 0.65):
                eq_weights.append((c, w * self.rng.uniform(0.6, 1.5)))
        tot_eq_w = sum(w for _, w in eq_weights)
        if tot_eq_w > 0.0:
            for c, w in eq_weights:
                c.equity_shares = round(10_000.0 * (w / tot_eq_w), 4)

        base_counts = {
            "FOOD": 34, "RAW_MAT": 16, "ENERGY": 18, "CONSTRUCTION": 22,
            "MACHINERY": 20, "TEXTILES": 22, "LUXURY": 18, "MEDICINE": 16, "FINANCE_BIZ": 14,
        }
        init_dem_by_sec = {
            "FOOD": 35.0, "RAW_MAT": 10.0, "ENERGY": 26.0, "CONSTRUCTION": 1.2,
            "MACHINERY": 11.0, "TEXTILES": 8.0, "LUXURY": 8.0, "MEDICINE": 5.5, "FINANCE_BIZ": 7.5,
        }
        fid_idx = 0
        for sec, cnt in base_counts.items():
            sec_cnt = cnt if n_adults_init == 1000 else max(1, int(round(cnt * self.town_scale)))
            for _ in range(sec_cnt):
                fid = f"F{fid_idx}"
                fid_idx += 1
                bank = self.banks[fid_idx % n_init_b]
                init_p = SECTOR_INIT_PRICE_CENTS[sec]
                init_dem = init_dem_by_sec[sec]
                init_inv = 0.0 if sec == "ENERGY" else round(init_dem * 0.35, 2)
                init_fp = round(init_inv * 0.50, 4) if sec == "FOOD" else 0.0
                init_fs = round(init_inv - init_fp, 4) if sec == "FOOD" else 0.0
                self.firms[fid] = FirmV5(
                    fid=fid,
                    sector=sec,
                    bank=bank,
                    price_cents=init_p,
                    inventory=(init_fp + init_fs) if sec == "FOOD" else init_inv,
                    food_perish_inv=init_fp,
                    food_staple_inv=init_fs,
                    expected_demand=init_dem,
                )
                self._create_loan(bank, fid, 5_500_00)
        self.next_fid_seq = fid_idx
        # v6.0 Initial Commercial Grain Stock, Livestock Herds & Heirloom Gardens (ZERO RNG calls, exact $0.00 SFC!)
        if self.init_merchant_grain_qtrs > 0.0:
            fin_init = [f for f in self.firms.values() if f.sector == "FINANCE_BIZ"]
            if fin_init:
                init_town_sub_food_u = sum(
                    0.78 * (1.0 + 0.45 * len(c_s.dependents_qtrs))
                    for c_s in self.citizens.values()
                    if c_s.alive
                )
                per_fin_grain = (self.init_merchant_grain_qtrs * init_town_sub_food_u) / float(len(fin_init))
                init_food_p_f = float(SECTOR_INIT_PRICE_CENTS["FOOD"])
                for f_fin in fin_init:
                    f_fin.grain_stock = per_fin_grain
                    f_fin.grain_avg_cost_cents = init_food_p_f
        if self.enable_v60_livestock:
            food_init = [f for f in self.firms.values() if f.sector == "FOOD"]
            if food_init:
                n_alive_init = sum(1 for c_s in self.citizens.values() if c_s.alive)
                tot_init_herd = 0.55 * float(n_alive_init)
                leased_pf_init = self.TOTAL_LAND / float(len(food_init))
                avg_sq_init = self.average_soil_quality(self.cultivated_land)
                eff_lands_init = [max(0.25, (f_a.land_owned + leased_pf_init) * avg_sq_init) for f_a in food_init]
                tot_el_init = max(1e-6, sum(eff_lands_init))
                for f_a, el_a in zip(food_init, eff_lands_init):
                    max_h_a = 0.65 * el_a
                    f_a.livestock_head = min(max_h_a, tot_init_herd * (el_a / tot_el_init))
        if self.enable_v60_heirloom:
            init_heir_p = max(1, int(round(1.9 * SECTOR_INIT_PRICE_CENTS["FOOD"])))
            for f_a in self.firms.values():
                if f_a.sector == "FOOD":
                    f_a.heirloom_share = 0.18
                    f_a.heirloom_converted = False
                    f_a.heirloom_remediation_qtrs = 0
                    f_a.heirloom_inv = 0.0
                    f_a.heirloom_price_cents = init_heir_p
        if self.monetary_regime == "gold_standard":
            self._init_gold_standard_vault()

        self.validate_sfc()

    def _sync_depreciation_rates(self) -> None:
        if self.use_bea_depreciation:
            self.depr_housing: float = BEA_DEPR_HOUSING
            self.depr_struct: float = BEA_DEPR_STRUCT
            self.depr_mach: float = BEA_DEPR_MACH
            self.depr_infra: float = BEA_DEPR_INFRA
        else:
            self.depr_housing = DEPR_HOUSING
            self.depr_struct = DEPR_STRUCT
            self.depr_mach = DEPR_MACH
            self.depr_infra = DEPR_INFRA

    def _on_bank_loss_check(self, bank: str) -> int:
        return 0

    def _calc_mortgage_draw(self, hid: str, house_gap: float, p_con: int) -> int:
        c = self.citizens[hid]
        cur_m = -self.ledger.get(hid, "mortgage_liab")
        max_ltv_loan = int(0.80 * (c.housing_stock + house_gap) * self.house_price_cents) - cur_m
        spend_need = int(house_gap * p_con)
        if max_ltv_loan > 50_00:
            return min(max_ltv_loan, int(spend_need * 0.80))
        return 0

    def _allow_self_capex(self) -> bool:
        return False

    def _fed_monetary_liab_cents(self) -> int:
        """Total Fed monetary liabilities (commercial bank reserves + Treasury/FDIC TSA held at Fed)."""
        return max(0, -self.ledger.get("Fed", "reserve_liab")) + max(0, -self.ledger.get("Fed", "tsa_liab"))

    def _gold_cover_actual_ratio(self) -> float:
        """Actual Fed gold bullion backing ratio (fed_gold_value / total_fed_monetary_liab)."""
        if self.monetary_regime != "gold_standard":
            return 0.0
        liab = self._fed_monetary_liab_cents()
        if liab <= 0:
            return 10.0
        return (self.fed_gold_oz * float(self.gold_mint_price_cents)) / float(liab)

    def _gold_max_fed_liab_cents(self) -> int:
        """Hard statutory ceiling on total Fed monetary liabilities implied by gold bullion & gold_cover_pct."""
        if self.monetary_regime != "gold_standard":
            return 10**18
        gold_val = self.fed_gold_oz * float(self.gold_mint_price_cents)
        cover = max(0.01, self.gold_cover_pct / 100.0)
        return max(0, int(round(gold_val / cover)))

    def _gold_fed_headroom_cents(self) -> int:
        """Remaining Fed reserve-creation capacity before hitting the statutory gold-cover ceiling."""
        if self.monetary_regime != "gold_standard":
            return 10**18
        return max(0, self._gold_max_fed_liab_cents() - self._fed_monetary_liab_cents())

    def _gold_nominal_cost_index(self) -> float:
        """Prevailing nominal gold-mining extraction cost index (50% CPI + 35% natural wage + 15% energy)."""
        p_en = min((f.price_cents for f in self.firms.values() if f.sector == "ENERGY"), default=32_00)
        w_nat = max(1_00, getattr(self, "_last_natural_wage_est", 120_00))
        return max(0.01, 0.50 * (self.price_index / 100.0) + 0.35 * (w_nat / 120_00.0) + 0.15 * (p_en / 32_00.0))

    def _init_gold_standard_vault(self) -> None:
        """Initializes Fed gold bullion vault above statutory cover ratio & anchors baseline mining cost."""
        self.fed_backstop = False
        self.market_clearing_treasury = True
        liab_now = max(int(round(100_000_00 * self.town_scale)), self._fed_monetary_liab_cents())
        cover_frac = max(0.01, self.gold_cover_pct / 100.0)
        init_gold_val = max(
            liab_now * cover_frac * 1.15,
            float(liab_now) if self.gold_cover_pct >= 100.0 else 0.0,
        )
        self.fed_gold_oz = init_gold_val / float(self.gold_mint_price_cents)
        self._gold_init_vault_oz = self.fed_gold_oz
        self._gold_base_cost_idx = self._gold_nominal_cost_index()
        self._gold_mining_rate_ema = 0.015
        self._gold_mining_labor_drag = 0.0
        self._gold_clearing_rate = max(0.0, self.policy_rate)

    def _post_interbank_reserve_legs(self, from_b: str, to_b: str, amt: int) -> List[Tuple[str, str, int]]:
        """
        Interbank reserve settlement legs. Under gold_standard, if `from_b` exhausted its gold-backed
        reserves at the gold wall, settle the shortfall via exact zero-sum Clearinghouse Loan Certificates
        (`ib_asset` / `ib_liab`) without ever creating negative reserves or violating the gold ceiling.
        """
        if self.monetary_regime != "gold_standard":
            return [(from_b, "reserves", -amt), (to_b, "reserves", +amt)]
        have_res = max(0, self.ledger.get(from_b, "reserves"))
        if have_res >= amt:
            return [(from_b, "reserves", -amt), (to_b, "reserves", +amt)]
        ib_iou = amt - have_res
        legs: List[Tuple[str, str, int]] = [
            (to_b, "ib_asset", +ib_iou),
            (from_b, "ib_liab", -ib_iou),
        ]
        if have_res > 0:
            legs.extend([(from_b, "reserves", -have_res), (to_b, "reserves", +have_res)])
        return legs

    def _gold_credit_cap(self, bank: str, cents: int) -> int:
        """Caps endogenous bank credit expansion under gold_standard when reserves/gold backing bind."""
        if self.monetary_regime != "gold_standard" or self.quarter <= 0 or cents <= 0:
            return max(0, cents)
        rrr = max(0.05, getattr(self, "reserve_req_rate", 0.10))
        unborr_res = max(
            0,
            self.ledger.get(bank, "reserves")
            + self.ledger.get(bank, "fed_borrowing")
            + self.ledger.get(bank, "ib_liab"),
        )
        cur_dep = max(0, -self.ledger.get(bank, "deposit_liab"))
        max_tot_dep = int(unborr_res / rrr)
        headroom = max(0, max_tot_dep - cur_dep)
        if headroom >= cents:
            return cents
        if (
            self._gold_fed_headroom_cents() <= 0
            or self.ledger.get(bank, "fed_borrowing") < 0
            or self.ledger.get(bank, "ib_liab") < 0
            or rrr >= 0.999
        ):
            return headroom
        return headroom

    def _create_loan(self, bank: str, borrower: str, cents: int) -> int:
        if self.monetary_regime == "gold_standard" and self.quarter > 0:
            cents = self._gold_credit_cap(bank, cents)
        if self.enable_dynamic_banking and self.quarter > 0 and cents > 0:
            # Prudential single-borrower concentration limit (prevents one borrower from blowing up a small entrant bank)
            b_eq = max(0, -self.ledger.get(bank, "bank_equity"))
            cur_b_debt = -self.ledger.get(borrower, "loan_liab")
            conc_cap = max(2_000_00, int(0.35 * b_eq))
            cents = min(cents, max(0, conc_cap - cur_b_debt))
        if cents <= 0:
            return 0
        self.ledger.post([
            (borrower, "deposit", +cents), (bank, "deposit_liab", -cents),
            (bank, "loans", +cents), (borrower, "loan_liab", -cents),
        ])
        return cents

    def _create_mortgage(self, bank: str, hid: str, cents: int) -> int:
        if self.monetary_regime == "gold_standard" and self.quarter > 0:
            cents = self._gold_credit_cap(bank, cents)
        if cents <= 0:
            return 0
        self.ledger.post([
            (hid, "deposit", +cents), (bank, "deposit_liab", -cents),
            (bank, "mortgages", +cents), (hid, "mortgage_liab", -cents),
        ])
        return cents

    def marginal_soil_quality(self, land_total: float | None = None) -> float:
        """Ricardian natural fertility of the marginal cultivated parcel beyond prime 1,000 valley parcels."""
        L = self.cultivated_land if land_total is None else land_total
        return 1.0 if L <= self.TOTAL_LAND else (self.TOTAL_LAND / L) ** 0.45

    def average_soil_quality(self, land_total: float | None = None) -> float:
        """Exact integral average soil fertility across all currently cultivated parcels [0, L]."""
        L = self.cultivated_land if land_total is None else land_total
        if L <= self.TOTAL_LAND:
            return 1.0
        base = self.TOTAL_LAND
        return (base / L) + ((base ** 0.45) / (0.55 * L)) * ((L ** 0.55) - (base ** 0.55))

    def _bank_car(self, bank: str) -> float:
        risk_assets = max(
            1_00,
            self.ledger.get(bank, "loans") + int(0.50 * self.ledger.get(bank, "mortgages")),
        )
        eq = -self.ledger.get(bank, "bank_equity")
        if self.enable_dynamic_banking and eq > 0:
            denom = max(risk_assets, 2 * eq)
            return eq / denom
        return eq / risk_assets

    def _bank_leverage_ratio(self, bank: str) -> float:
        eq = -self.ledger.get(bank, "bank_equity")
        assets = max(
            1_00,
            self.ledger.get(bank, "reserves")
            + self.ledger.get(bank, "loans")
            + self.ledger.get(bank, "mortgages")
            + self.ledger.get(bank, "tbills"),
        )
        return eq / float(assets)

    def _bank_lending_car_floor(self, bank: str, base_car: float = 0.082, rec_car: float = 0.092) -> float:
        floor = rec_car if self.bank_receivership_qtrs.get(bank, 0) > 0 else base_car
        if self._bank_pca_active.get(bank, False):
            floor += 0.015
        return floor

    def _perceived_bank_car(self, bank: str) -> float:
        """
        Depositor/market perceived bank CAR:
          - enable_realistic_visibility=False -> exact true _bank_car(bank) (100% v6.0 parity).
          - enable_realistic_visibility=True  -> lagged/noisy reported CAR (4q without audits,
            1q with GOV_AUDIT), overridden downward immediately by live public failure/receivership
            events and live desperation deposit-rate spreads (> 150 bp above system median).
        """
        if not self.enable_realistic_visibility:
            return self._bank_car(bank)
        rep_car = float(self.bank_reported_car.get(bank, 0.10))
        # Live Public Failure / Receivership Signal (immediate visibility)
        if (
            self.bank_receivership_qtrs.get(bank, 0) > 0
            or self.bank_last_fail_q.get(bank, -99) >= self.quarter - 4
        ):
            rep_car = min(rep_car, max(0.0, self._bank_car(bank)))
        # Live Desperation Deposit-Rate Signal (> 150 bp above system median)
        if len(self.banks) >= 2:
            r_deps = sorted(self._deposit_rate(bk) for bk in self.banks)
            n_r = len(r_deps)
            med_r = r_deps[n_r // 2] if (n_r % 2 == 1) else 0.5 * (r_deps[n_r // 2 - 1] + r_deps[n_r // 2])
            r_b = self._deposit_rate(bank)
            if (r_b - med_r) > 0.015:
                rep_car = max(0.0, rep_car - 1.5 * (r_b - med_r - 0.015))
        return rep_car

    def _fdic_assessment_rate_q(self, bank: str) -> float:
        car = max(0.0, self._perceived_bank_car(bank))
        risk_surcharge = 0.015 * max(0.0, 0.10 - car)
        deficit_surcharge = 0.0012 if self.fdic_deficit_cents > 0 else 0.0
        return 0.00030 + risk_surcharge + deficit_surcharge

    def _spot_tbill_yield(self) -> float:
        return self.tbill_yield if self.market_clearing_treasury else max(0.01, self.policy_rate * 0.90)

    def _ior_rate(self) -> float:
        """Annualized Interest on Reserves (IORB) floor right below policy rate when pay_ior is enabled."""
        return max(0.0, self.policy_rate * 0.90) if self.pay_ior else 0.0

    def _loan_rate(self, bank: str) -> float:
        car = self._bank_car(bank)
        loss_markup = 4.0 * self.bank_loss_ema.get(bank, 0.0025) * 1.35
        fdic_pass = 4.0 * self._fdic_assessment_rate_q(bank)
        cap_scarcity = 0.045 * max(0.0, 0.105 - car) / 0.025
        rec_pen = 0.015 if self.bank_receivership_qtrs.get(bank, 0) > 0 else 0.0
        r_tbill_risk_adj = max(0.0, self.tbill_yield - 4.0 * self.sovereign_loss_ema)
        base_rate = max(self.policy_rate, r_tbill_risk_adj) if self.market_clearing_treasury else self.policy_rate
        return base_rate + 0.018 + loss_markup + fdic_pass + cap_scarcity + rec_pen

    def _mortgage_rate(self, bank: str) -> float:
        return max(0.001, self._loan_rate(bank) - 0.004)

    def _deposit_rate(self, bank: str | None = None) -> float:
        pass_through = self._era_deposit_passthrough()
        base = max(0.0, pass_through * self.policy_rate - 0.005)
        if self.enable_dynamic_banking:
            if bank is not None:
                dep_l = max(1_00, -self.ledger.get(bank, "deposit_liab"))
                res_b = self.ledger.get(bank, "reserves")
                res_r = res_b / dep_l
                earn_assets_b = (
                    self.ledger.get(bank, "loans")
                    + self.ledger.get(bank, "mortgages")
                    + self.ledger.get(bank, "tbills")
                    + (res_b if self.pay_ior else 0)
                )
                earn_ratio = min(1.0, max(0.0, earn_assets_b / float(dep_l)))
                eff_base = base * (0.08 + 0.92 * earn_ratio)
                if self.enable_realistic_visibility:
                    act_car_d = self._bank_car(bank)
                    act_lev_d = self._bank_leverage_ratio(bank)
                    rrr_d = float(getattr(self, "reserve_req_rate", 0.10))
                    is_bleeding = (
                        res_r < max(0.12, rrr_d + 0.02)
                        or self.ledger.get(bank, "fed_borrowing") < 0
                        or self.ledger.get(bank, "ib_liab") < 0
                    )
                    # Solvent-but-stressed banks (not under FDIC receivership rate cap) bid up deposit rates
                    if (
                        is_bleeding
                        and self.bank_receivership_qtrs.get(bank, 0) == 0
                        and act_car_d > 0.030
                        and (act_car_d < 0.075 or act_lev_d < 0.045)
                    ):
                        distress_s = min(
                            1.0,
                            max(
                                0.0,
                                (0.075 - act_car_d) / 0.045,
                                (0.045 - act_lev_d) / 0.025,
                            ),
                        )
                        return eff_base + 0.012 + 0.022 * distress_s
                if res_r < 0.16 and self._bank_car(bank) > 0.09:
                    return eff_base + 0.0035
                return eff_base
            tot_dep_all = max(1_00, sum(-self.ledger.get(b, "deposit_liab") for b in self.banks))
            tot_earn_all = sum(
                self.ledger.get(b, "loans")
                + self.ledger.get(b, "mortgages")
                + self.ledger.get(b, "tbills")
                + (self.ledger.get(b, "reserves") if self.pay_ior else 0)
                for b in self.banks
            )
            agg_earn_ratio = min(1.0, max(0.0, tot_earn_all / float(tot_dep_all)))
            return base * (0.08 + 0.92 * agg_earn_ratio)
        if bank is not None:
            dep_l = max(1_00, -self.ledger.get(bank, "deposit_liab"))
            res_r = self.ledger.get(bank, "reserves") / dep_l
            if self.enable_realistic_visibility:
                act_car_d = self._bank_car(bank)
                act_lev_d = self._bank_leverage_ratio(bank)
                rrr_d = float(getattr(self, "reserve_req_rate", 0.10))
                is_bleeding = (
                    res_r < max(0.12, rrr_d + 0.02)
                    or self.ledger.get(bank, "fed_borrowing") < 0
                    or self.ledger.get(bank, "ib_liab") < 0
                )
                if (
                    is_bleeding
                    and self.bank_receivership_qtrs.get(bank, 0) == 0
                    and act_car_d > 0.030
                    and (act_car_d < 0.075 or act_lev_d < 0.045)
                ):
                    distress_s = min(
                        1.0,
                        max(
                            0.0,
                            (0.075 - act_car_d) / 0.045,
                            (0.045 - act_lev_d) / 0.025,
                        ),
                    )
                    return base + 0.012 + 0.022 * distress_s
            if res_r < 0.16 and self._bank_car(bank) > 0.09:
                return base + 0.0035
        return base

    def set_forward_guidance(
        self,
        fed_rate_pct: float | None = None,
        tax_mult: float | None = None,
        top_tax_pct: float | None = None,
    ) -> None:
        """Sets explicit 1-quarter-ahead HANK forward guidance for micro-agent expectations."""
        if fed_rate_pct is None and tax_mult is None and top_tax_pct is None:
            self._forward_guidance_policy = None
            return
        fg_fed = round(float(fed_rate_pct), 2) if fed_rate_pct is not None else round(self.policy_rate * 100.0, 2)
        if tax_mult is not None:
            fg_mult = round(float(tax_mult), 3)
        elif top_tax_pct is not None:
            fg_mult = round(float(top_tax_pct) / 38.0, 3)
        else:
            fg_mult = round(self.tax_mult, 3)
        self._forward_guidance_policy = {
            "announced_fed_rate_pct": fg_fed,
            "announced_tax_mult": fg_mult,
            "top_bracket_4_pct": round(min(90.0, 38.0 * fg_mult), 2),
        }

    def _choose_bank_logit(self, beta_rate: float = 45.0, use_mortgage: bool = False) -> str:
        """Shift-invariant softmax bank choice preferring lower rates, stronger CAR, and non-receivership banks."""
        if (not self.enable_dynamic_banking) and len(self.banks) == 2:
            b0, b1 = self.banks[0], self.banks[1]
            r_a = self._mortgage_rate(b0) if use_mortgage else self._loan_rate(b0)
            r_b = self._mortgage_rate(b1) if use_mortgage else self._loan_rate(b1)
            car_a = self._perceived_bank_car(b0)
            car_b = self._perceived_bank_car(b1)
            rec_a = -0.90 if self.bank_receivership_qtrs.get(b0, 0) > 0 else 0.0
            rec_b = -0.90 if self.bank_receivership_qtrs.get(b1, 0) > 0 else 0.0
            u_a = -beta_rate * r_a + 4.0 * car_a + rec_a
            u_b = -beta_rate * r_b + 4.0 * car_b + rec_b
            m_u = max(u_a, u_b)
            wa = math.exp(u_a - m_u)
            wb = math.exp(u_b - m_u)
            return b0 if (self.rng.random() * (wa + wb)) < wa else b1
        if len(self.banks) == 1:
            return self.banks[0]
        utils: List[float] = []
        for b in self.banks:
            rb = self._mortgage_rate(b) if use_mortgage else self._loan_rate(b)
            carb = min(0.25, self._perceived_bank_car(b))
            recb = -0.90 if self.bank_receivership_qtrs.get(b, 0) > 0 else 0.0
            utils.append(-beta_rate * rb + 4.0 * carb + recb)
        m_u = max(utils)
        ws = [math.exp(u - m_u) for u in utils]
        tot_w = sum(ws)
        draw = self.rng.random() * tot_w
        acc = 0.0
        for b, w in zip(self.banks, ws):
            acc += w
            if draw < acc:
                return b
        return self.banks[-1]

    def _switch_entity_bank(self, entity_id: str, cur_bank: str, new_bank: str) -> str:
        """Switches a debt-free citizen or firm between commercial banks with zero-sum reserve settlement."""
        if cur_bank == new_bank:
            return cur_bank
        if self.ledger.get(entity_id, "loan_liab") != 0 or self.ledger.get(entity_id, "mortgage_liab") != 0:
            return cur_bank
        dep = self.ledger.get(entity_id, "deposit")
        if dep > 0:
            self._settle_reserves(cur_bank, dep)
            self.ledger.post([
                (cur_bank, "deposit_liab", +dep),
                (new_bank, "deposit_liab", -dep),
                *self._post_interbank_reserve_legs(cur_bank, new_bank, dep),
            ])
        return new_bank

    def _bank_reserve_floor_cents(self, bank: str) -> int:
        dep_liab = max(0, -self.ledger.get(bank, "deposit_liab"))
        rrr = getattr(self, "reserve_req_rate", 0.10)
        floor_ratio = max(0.12, max(rrr, min(0.98, rrr * 1.15)))
        min_floor = int(round(100_000_00 * self._bank_floor_scale()))
        if self.enable_dynamic_banking:
            # Scale liquidity floor smoothly to the bank's own balance sheet so small entrant banks can invest excess reserves in T-bills
            min_floor = min(min_floor, max(2_000_00, int(round(0.25 * dep_liab))))
        return max(min_floor, int(round(dep_liab * floor_ratio)))

    def _sovereign_risk_haircut(self) -> float:
        """Perceived annual fiscal/monetization risk drag on sovereign bonds when Debt/GDP > 200% or Fed monetizes."""
        if not self.market_clearing_treasury:
            return 0.0
        debt_over = max(0.0, self._last_pub_debt_gdp - 2.0)
        return 0.009 * math.log1p(debt_over) + 0.055 * self._tbill_monet_ema

    def _citizen_net_worth_cents(self, c: CitizenV5) -> int:
        fin = (
            self.ledger.get(c.hid, "deposit")
            + self.ledger.get(c.hid, "tbills")
            + self.ledger.get(c.hid, "corp_bonds")
            + self.ledger.get(c.hid, "loan_liab")
            + self.ledger.get(c.hid, "mortgage_liab")
        )
        real_est = int(
            round(
                (c.housing_stock + sum(c.extra_whole_homes) + getattr(c, "rental_housing_stock", 0.0))
                * self.house_price_cents
                + c.land_parcels * self.land_price_cents
            )
        )
        if getattr(c, "gold_coin_oz", 0.0) > 0.0:
            fin += int(round(c.gold_coin_oz * self.gold_mint_price_cents))
        return fin + real_est

    def _household_default_aversion(self, c: CitizenV5, natural_wage_cents: int | None = None) -> float:
        """Net-worth-rising default-risk aversion: moderate-wealth savers (~0.8-1.4x) vs ultra-wealthy (~2.5-4.0x)."""
        nat_w = max(1_00, self._last_natural_wage_est if natural_wage_cents is None else natural_wage_cents)
        nw_c = self._citizen_net_worth_cents(c)
        nw_ratio = max(0.0, nw_c / float(4 * nat_w))
        return 0.55 + 0.65 * math.log1p(nw_ratio)

    def _household_portfolio_shares(
        self,
        c: CitizenV5 | None = None,
        natural_wage_cents: int | None = None,
    ) -> Tuple[float, float, float]:
        """Returns (share_dep, share_tb, share_cb) with per-household net-worth-rising default-risk aversion."""
        r_dep = self._deposit_rate()
        r_tbill = self._spot_tbill_yield()
        aversion = self._household_default_aversion(c, natural_wage_cents) if c is not None else 1.25

        sov_loss_ann = 4.0 * self.sovereign_loss_ema
        sov_risk = sov_loss_ann + self._sovereign_risk_haircut()
        r_tbill_eff = r_tbill - aversion * sov_risk

        # Option C (fed_backstop=True): monetization erodes confidence in both nominal deposits & sovereign T-bills
        monet_drag = 0.0
        if self.market_clearing_treasury and self.fed_backstop and self._tbill_monet_ema > 0.01:
            monet_drag = 0.065 * min(1.0, self._tbill_monet_ema * 2.5)
        r_dep_eff = r_dep - monet_drag
        r_tbill_eff -= monet_drag

        corp_credit_risk = 4.0 * self.corp_bond_loss_ema + 0.008
        r_corp_eff = self.corp_bond_yield - aversion * corp_credit_risk

        beta_port = 45.0
        u_dep = beta_port * (r_dep_eff + 0.008)
        u_tb = beta_port * (r_tbill_eff + 0.004)
        cb_excess_spread = r_corp_eff - max(r_tbill_eff, r_dep_eff)
        if cb_excess_spread > 0.001:
            u_cb = beta_port * (r_corp_eff - 0.004)
            max_u_p = max(u_dep, u_tb, u_cb)
            w_dep_p = math.exp(u_dep - max_u_p)
            w_tb_p = math.exp(u_tb - max_u_p)
            w_cb_p = math.exp(u_cb - max_u_p) * min(1.0, cb_excess_spread / 0.010)
        else:
            max_u_p = max(u_dep, u_tb)
            w_dep_p = math.exp(u_dep - max_u_p)
            w_tb_p = math.exp(u_tb - max_u_p)
            w_cb_p = 0.0
        w_tot_p = w_dep_p + w_tb_p + w_cb_p
        return w_dep_p / w_tot_p, w_tb_p / w_tot_p, w_cb_p / w_tot_p

    def _liquidate_bank_tbills_mtm(self, needy: str, short: int) -> int:
        """Liquidates bank sovereign bond holdings to raise `short` reserves, realizing duration MTM losses if spot yield > coupon."""
        own_tb = self.ledger.get(needy, "tbills")
        if own_tb <= 0 or short <= 0:
            return 0
        spot_y = self._spot_tbill_yield()
        coup_y = self.bank_bond_yield.get(needy, spot_y)
        # ~3.5-year effective bond portfolio duration: selling low-coupon bonds in a high-rate regime realizes MTM discount loss
        price_ratio = 1.0 / (1.0 + 3.5 * max(0.0, spot_y - coup_y))
        need_face = min(own_tb, int(math.ceil(short / max(0.35, price_ratio))))
        if need_face <= 0:
            return 0
        cash_raised = 0
        # In market-clearing mode, try selling to peer commercial banks with excess reserves before Fed repo/dealer!
        # When pay_ior=True, peer bank only buys T-bills if spot yield strictly exceeds IOR + 20bp duration hurdle.
        if self.market_clearing_treasury and ((not self.pay_ior) or (spot_y > self._ior_rate() + 0.002)):
            for other in self._peer_banks(needy, sort_by_reserves=True):
                if need_face <= 0:
                    break
                other_ex = max(0, self.ledger.get(other, "reserves") - self._bank_reserve_floor_cents(other))
                if other_ex > 0 and self.ledger.get(other, "fed_borrowing") == 0:
                    max_face_peer = min(need_face, int(math.floor(other_ex / max(0.35, price_ratio))))
                    cash_peer = max(0, min(other_ex, max_face_peer, int(round(max_face_peer * price_ratio))))
                    if max_face_peer >= cash_peer > 0:
                        mtm_peer = max_face_peer - cash_peer
                        old_other_tb = max(0, self.ledger.get(other, "tbills"))
                        legs_peer: List[Tuple[str, str, int]] = [
                            (needy, "tbills", -max_face_peer), (other, "tbills", +max_face_peer),
                            (other, "reserves", -cash_peer), (needy, "reserves", +cash_peer),
                        ]
                        if mtm_peer > 0:
                            legs_peer.extend([
                                (needy, "bank_equity", +mtm_peer),
                                (other, "bank_equity", -mtm_peer),
                            ])
                            self.bank_q_losses_cents[needy] = self.bank_q_losses_cents.get(needy, 0) + mtm_peer
                        self.ledger.post(legs_peer)
                        self.bank_bond_yield[other] = (
                            (old_other_tb * self.bank_bond_yield.get(other, spot_y) + max_face_peer * spot_y)
                            / max(1, old_other_tb + max_face_peer)
                        )
                        need_face -= max_face_peer
                        cash_raised += cash_peer
        if need_face <= 0:
            return cash_raised
        if self.market_clearing_treasury and (not self.fed_backstop):
            # Strict zero-Fed-monetization mode: never transfer sovereign bonds onto the Fed balance sheet;
            # remaining bank reserve needs fall through to interbank lending or Fed discount-window loans.
            return cash_raised
        cash_proceeds = max(1, min(need_face, int(round(need_face * price_ratio))))
        mtm_loss = need_face - cash_proceeds
        self.ledger.post([
            (needy, "tbills", -need_face), ("Fed", "tbills", +need_face),
            (needy, "reserves", +need_face), ("Fed", "reserve_liab", -need_face),
        ])
        if mtm_loss > 0:
            self.ledger.post([
                (needy, "reserves", -mtm_loss), ("Fed", "reserve_liab", +mtm_loss),
                ("Treasury", "tsa_fed", +mtm_loss), ("Fed", "tsa_liab", -mtm_loss),
                (needy, "bank_equity", +mtm_loss), ("Shareholders", "bank_equity_asset", -mtm_loss),
            ])
            self.bank_q_losses_cents[needy] = self.bank_q_losses_cents.get(needy, 0) + mtm_loss
        if self.market_clearing_treasury:
            self.last_tbill_secondary_dealer_cents += need_face
        return cash_raised + cash_proceeds

    def _settle_reserves(self, needy: str, needed: int) -> None:
        have = self.ledger.get(needy, "reserves")
        if have >= needed:
            return
        short = needed - have
        # 1. Liquidate commercial bank bond holdings (at MTM secondary-market price!) before borrowing
        short -= self._liquidate_bank_tbills_mtm(needy, short)
        if short <= 0:
            return
        # 2. Interbank market across peer commercial banks
        ib_floor = int(round(80_000_00 * self._bank_floor_scale()))
        peers = self._peer_banks(needy, sort_by_reserves=True)
        for other in peers:
            if short <= 0:
                break
            excess = max(0, self.ledger.get(other, "reserves") - ib_floor)
            ib = min(short, excess)
            if ib > 0:
                self.ledger.post([
                    (other, "reserves", -ib), (needy, "reserves", +ib),
                    (other, "ib_asset", +ib), (needy, "ib_liab", -ib),
                ])
                short -= ib
        # 3. Central Bank discount window (strictly bounded by statutory gold ceiling under gold_standard!)
        if short > 0:
            if self.monetary_regime == "gold_standard":
                gold_hr = self._gold_fed_headroom_cents()
                dw_grant = min(short, gold_hr)
                if dw_grant > 0:
                    self.ledger.post([
                        ("Fed", "discount_loans", +dw_grant), (needy, "fed_borrowing", -dw_grant),
                        (needy, "reserves", +dw_grant), ("Fed", "reserve_liab", -dw_grant),
                    ])
                    short -= dw_grant
                if short > 0 and peers:
                    self._handle_gold_wall_shortfall(needy, peers[0], short)
            else:
                self.ledger.post([
                    ("Fed", "discount_loans", +short), (needy, "fed_borrowing", -short),
                    (needy, "reserves", +short), ("Fed", "reserve_liab", -short),
                ])

    def _handle_gold_wall_shortfall(self, needy: str, other: str, short: int) -> None:
        """
        Handles genuine liquidity shortage when a commercial bank hits the statutory gold ceiling:
          1. Fire-sale remaining T-bills at 12% distress discount to peer banks (realizing equity loss).
          2. Tap peer banks' emergency reserves above floor.
          3. Leave any remaining shortfall unprinted (no fake central-bank overdrafts!).
        """
        if short <= 0:
            return
        self.last_gold_wall_hits += 1
        self.last_gold_liquidity_shortfall_cents += short

        peers = [other] if len(self.banks) <= 2 else self._peer_banks(needy, sort_by_reserves=True)
        em_floor = int(round(15_000_00 * self._bank_floor_scale()))

        # 1. Distress fire-sale of needy's remaining T-bills to peer banks at 12% fire-sale haircut
        for pb in peers:
            if short <= 0:
                break
            own_tb = self.ledger.get(needy, "tbills")
            other_em = max(0, self.ledger.get(pb, "reserves") - em_floor)
            if own_tb > 0 and other_em > 0:
                face = min(own_tb, int(math.ceil(short / 0.88)))
                cash = max(0, min(other_em, face, int(round(face * 0.88))))
                if face >= cash > 0:
                    mtm_fire = face - cash
                    legs_fs: List[Tuple[str, str, int]] = [
                        (needy, "tbills", -face), (pb, "tbills", +face),
                        (pb, "reserves", -cash), (needy, "reserves", +cash),
                    ]
                    if mtm_fire > 0:
                        legs_fs.extend([
                            (needy, "bank_equity", +mtm_fire),
                            (pb, "bank_equity", -mtm_fire),
                        ])
                        self.bank_q_losses_cents[needy] = self.bank_q_losses_cents.get(needy, 0) + mtm_fire
                    self.ledger.post(legs_fs)
                    short -= cash

        # 2. Emergency interbank clearinghouse borrowing below peer's RRR floor
        for pb in peers:
            if short <= 0:
                break
            other_em2 = max(0, self.ledger.get(pb, "reserves") - em_floor)
            ib_em = min(short, other_em2)
            if ib_em > 0:
                self.ledger.post([
                    (pb, "reserves", -ib_em), (needy, "reserves", +ib_em),
                    (pb, "ib_asset", +ib_em), (needy, "ib_liab", -ib_em),
                ])
                short -= ib_em

        if short > 0:
            self._bank_gold_shortfall_q[needy] = self._bank_gold_shortfall_q.get(needy, 0) + short

    def _match_two_pointer_tbills_secondary(
        self,
        buyers: List[Tuple[str, str, int]],
        sellers: List[Tuple[str, str, int]],
    ) -> int:
        """O(N+M) exact zero-sum household-to-household secondary T-bill clearing at par."""
        if not buyers or not sellers:
            return 0
        total_cleared = 0
        i, j = 0, 0
        rem_b = buyers[0][2]
        rem_s = sellers[0][2]
        while i < len(buyers) and j < len(sellers):
            if rem_b <= 0:
                i += 1
                if i < len(buyers):
                    rem_b = buyers[i][2]
                continue
            if rem_s <= 0:
                j += 1
                if j < len(sellers):
                    rem_s = sellers[j][2]
                continue
            amt = min(rem_b, rem_s)
            b_id, b_bank, _ = buyers[i]
            s_id, s_bank, _ = sellers[j]
            if (
                b_id != s_id
                and amt > 0
                and self.ledger.get(b_id, "deposit") >= amt
                and self.ledger.get(s_id, "tbills") >= amt
            ):
                if b_bank == s_bank:
                    legs: List[Tuple[str, str, int]] = [
                        (b_id, "deposit", -amt),
                        (s_id, "deposit", +amt),
                        (b_id, "tbills", +amt),
                        (s_id, "tbills", -amt),
                    ]
                else:
                    self._settle_reserves(b_bank, amt)
                    legs = [
                        (b_id, "deposit", -amt),
                        (b_bank, "deposit_liab", +amt),
                        *self._post_interbank_reserve_legs(b_bank, s_bank, amt),
                        (s_bank, "deposit_liab", -amt),
                        (s_id, "deposit", +amt),
                        (b_id, "tbills", +amt),
                        (s_id, "tbills", -amt),
                    ]
                self.ledger.post(legs)
                total_cleared += amt
            rem_b -= amt
            rem_s -= amt
        return total_cleared

    def _bank_buy_citizen_tbills(self, hid: str, want_cents: int) -> int:
        """Commercial banks with excess reserves buy T-bills from a selling citizen in the secondary market."""
        if want_cents <= 0:
            return 0
        c = self.citizens[hid]
        rem = min(want_cents, self.ledger.get(hid, "tbills"))
        if rem <= 0:
            return 0
        bought = 0
        spot_y = self._spot_tbill_yield()
        if self.pay_ior and spot_y <= self._ior_rate() + 0.002:
            return 0
        ordered_b = [c.bank] + self._peer_banks(c.bank, sort_by_reserves=True)
        for b in ordered_b:
            if rem <= 0:
                break
            if self.ledger.get(b, "fed_borrowing") != 0:
                continue
            ex_res = max(0, self.ledger.get(b, "reserves") - self._bank_reserve_floor_cents(b))
            take = min(rem, ex_res)
            if take <= 0:
                continue
            old_tb = max(0, self.ledger.get(b, "tbills"))
            if b == c.bank:
                self.ledger.post([
                    (hid, "tbills", -take), (b, "tbills", +take),
                    (b, "deposit_liab", -take), (hid, "deposit", +take),
                ])
            else:
                self.ledger.post([
                    (hid, "tbills", -take), (b, "tbills", +take),
                    (b, "reserves", -take), (c.bank, "reserves", +take),
                    (c.bank, "deposit_liab", -take), (hid, "deposit", +take),
                ])
            self.bank_bond_yield[b] = (
                (old_tb * self.bank_bond_yield.get(b, spot_y) + take * spot_y) / max(1, old_tb + take)
            )
            rem -= take
            bought += take
        return bought

    def _bank_sell_tbills_to_citizen(self, hid: str, spend_cents: int, max_bank_frac: float = 0.35) -> int:
        """Commercial bank primary-dealer secondary sale of T-bills to a buying citizen at MTM yield."""
        if spend_cents <= 0:
            return 0
        c = self.citizens[hid]
        spend = min(spend_cents, self.ledger.get(hid, "deposit"))
        if spend <= 0:
            return 0
        bought_cash = 0
        spot_y = self._spot_tbill_yield()
        if self.pay_ior and spot_y <= self._ior_rate() + 0.002:
            return 0
        ordered_b = [c.bank] + [b for b in self.banks if b != c.bank]
        for b in ordered_b:
            if spend <= 0:
                break
            bank_tb = self.ledger.get(b, "tbills")
            if bank_tb <= 0:
                continue
            coup_y = self.bank_bond_yield.get(b, spot_y)
            price_ratio = 1.0 / (1.0 + 3.5 * max(0.0, spot_y - coup_y))
            max_face_b = int(round(bank_tb * max_bank_frac))
            face_amt = min(max_face_b, bank_tb, int(round(spend / max(0.35, price_ratio))))
            cash_paid = max(0, min(spend, face_amt, int(round(face_amt * price_ratio))))
            if self.enable_realistic_visibility and price_ratio < 0.999 and face_amt > cash_paid:
                # Voluntary dealer sales respect Held-to-Maturity (HTM) solvency: banks do not
                # voluntarily dump underwater T-bills to retail buyers at MTM losses that breach
                # capital buffers or deepen FDIC receivership / PCA distress (involuntary run
                # liquidations still occur via _liquidate_bank_tbills_mtm in _settle_reserves).
                cur_eq_s = -self.ledger.get(b, "bank_equity")
                rwa_s = max(1_00, self.ledger.get(b, "loans") + int(0.50 * self.ledger.get(b, "mortgages")))
                min_eq_s = max(int(0.065 * rwa_s), int(round(4_000_00 * self._bank_floor_scale())))
                if (
                    self.bank_receivership_qtrs.get(b, 0) > 0
                    or self._bank_pca_active.get(b, False)
                    or cur_eq_s <= min_eq_s
                ):
                    continue
                max_mtm_ok = cur_eq_s - min_eq_s
                if face_amt - cash_paid > max_mtm_ok:
                    loss_per_face = max(1e-6, 1.0 - price_ratio)
                    face_amt = min(face_amt, int(max_mtm_ok / loss_per_face))
                    cash_paid = max(0, min(spend, face_amt, int(round(face_amt * price_ratio))))
            if face_amt >= cash_paid > 0:
                mtm_loss = face_amt - cash_paid
                if b == c.bank:
                    self.ledger.post([
                        (hid, "deposit", -cash_paid), (b, "deposit_liab", +cash_paid),
                        (b, "tbills", -face_amt), (hid, "tbills", +face_amt),
                        (b, "bank_equity", +mtm_loss), ("Shareholders", "bank_equity_asset", -mtm_loss),
                    ])
                else:
                    self._settle_reserves(c.bank, cash_paid)
                    self.ledger.post([
                        (hid, "deposit", -cash_paid), (c.bank, "deposit_liab", +cash_paid),
                        *self._post_interbank_reserve_legs(c.bank, b, cash_paid),
                        (b, "tbills", -face_amt), (hid, "tbills", +face_amt),
                        (b, "bank_equity", +mtm_loss), ("Shareholders", "bank_equity_asset", -mtm_loss),
                    ])
                if mtm_loss > 0:
                    self.bank_q_losses_cents[b] = self.bank_q_losses_cents.get(b, 0) + mtm_loss
                bought_cash += cash_paid
                spend -= cash_paid
        return bought_cash

    def _auction_treasury_to_private(
        self,
        target_raise_cents: int,
        natural_wage_est: int | None = None,
        record_demand: bool = True,
    ) -> int:
        """
        Primary Treasury T-bill auction directly to private households & commercial banks (exact zero-sum SFC).
        No default Fed monetization: households bid from excess deposits toward their yield-sensitive target T-bill share,
        and commercial banks bid from excess reserves above statutory reserve & liquidity floors.
        """
        if self._in_treasury_auction:
            return 0
        self._in_treasury_auction = True
        try:
            nat_w = self._last_natural_wage_est if natural_wage_est is None else natural_wage_est
            liq_buf = int(1.60 * nat_w)
            spot_y = self._spot_tbill_yield()
            sov_loss_ann = 4.0 * self.sovereign_loss_ema
            hh_spread = max(0.0, (spot_y - sov_loss_ann) - self._deposit_rate())
            rebal_spd = min(0.90, 0.50 + 3.5 * hh_spread)

            hh_bids: List[Tuple[str, int]] = []
            tot_hh_bid = 0
            for c in self.citizens.values():
                if not c.alive:
                    continue
                dep_c = self.ledger.get(c.hid, "deposit")
                ex_dep = dep_c - liq_buf
                if ex_dep < 50_00:
                    continue
                _, share_tb_c, _ = self._household_portfolio_shares(c, nat_w)
                tb_c = self.ledger.get(c.hid, "tbills")
                cb_c = self.ledger.get(c.hid, "corp_bonds")
                target_tb = int(round((dep_c + tb_c + cb_c - liq_buf) * share_tb_c))
                gap_tb = target_tb - tb_c
                if gap_tb >= 50_00:
                    bid = min(ex_dep, int(round(rebal_spd * gap_tb)))
                    if bid >= 50_00:
                        hh_bids.append((c.hid, bid))
                        tot_hh_bid += bid

            bank_bids: Dict[str, int] = {}
            tot_bank_bid = 0
            r_ior_now = self._ior_rate()
            for b in self.banks:
                if self.pay_ior and spot_y <= r_ior_now + 0.002:
                    # Earning r_ior on zero-duration, zero-MTM-risk reserves dominates T-bills without a >20bp spread
                    continue
                res_floor_b = self._bank_reserve_floor_cents(b)
                ex_res = max(0, self.ledger.get(b, "reserves") - res_floor_b)
                if ex_res < 100_00:
                    continue
                fund_bench_b = max(self._deposit_rate(b), r_ior_now) if self.pay_ior else self._deposit_rate(b)
                tb_spread_b = (spot_y - 1.5 * sov_loss_ann - self._sovereign_risk_haircut()) - fund_bench_b
                if self.pay_ior and tb_spread_b <= 0.002:
                    continue
                if tb_spread_b < -0.015:
                    # Banks refuse primary auctions on actively defaulting / deeply negative-expected-return sovereigns
                    continue
                bid_frac = min(0.85, 0.25 + 4.0 * tb_spread_b) if tb_spread_b >= 0.0 else max(0.0, 0.10 * (1.0 + tb_spread_b / 0.015))
                if self.bank_receivership_qtrs.get(b, 0) > 0:
                    bid_frac *= 0.45
                b_bid = int(round(ex_res * bid_frac))
                if b_bid >= 100_00:
                    bank_bids[b] = b_bid
                    tot_bank_bid += b_bid

            tot_priv_demand = tot_hh_bid + tot_bank_bid
            if record_demand:
                self.last_tbill_auction_demand_cents += tot_priv_demand
            if target_raise_cents <= 0 or tot_priv_demand <= 0:
                return 0

            # Allocate pro-rata between households and banks; settle households first so bank reserve headroom is exact
            to_issue = min(target_raise_cents, tot_priv_demand)
            hh_target = (
                min(tot_hh_bid, int(round(to_issue * (tot_hh_bid / float(tot_priv_demand)))))
                if tot_hh_bid > 0
                else 0
            )
            issued_total = 0
            hh_filled_map: Dict[str, int] = {}

            if hh_target > 0 and hh_bids:
                hh_caps = dict(hh_bids)
                hh_alloc = self._pro_rata_shares(hh_target, [(h, float(a)) for h, a in hh_bids], caps=hh_caps)
                for hid, amt in hh_alloc:
                    c = self.citizens[hid]
                    act = min(amt, self.ledger.get(hid, "deposit"))
                    if act <= 0:
                        continue
                    self._settle_reserves(c.bank, act)
                    if self.monetary_regime == "gold_standard":
                        act = min(act, max(0, self.ledger.get(c.bank, "reserves")))
                        if act <= 0:
                            continue
                    self.ledger.post([
                        (hid, "deposit", -act), (c.bank, "deposit_liab", +act),
                        (c.bank, "reserves", -act), ("Fed", "reserve_liab", +act),
                        ("Treasury", "tsa_fed", +act), ("Fed", "tsa_liab", -act),
                        (hid, "tbills", +act), ("Treasury", "tbill_liab", -act),
                    ])
                    issued_total += act
                    hh_filled_map[hid] = act

            rem_need = max(0, target_raise_cents - issued_total)
            if rem_need > 0 and bank_bids:
                # Re-check each bank's genuine remaining excess reserves AFTER household deposit outflows
                eff_bank_bids: List[Tuple[str, int]] = []
                for b, orig_b in bank_bids.items():
                    rem_ex = max(0, self.ledger.get(b, "reserves") - self._bank_reserve_floor_cents(b))
                    cap_b = min(orig_b, rem_ex)
                    if cap_b >= 1_00:
                        eff_bank_bids.append((b, cap_b))
                tot_eff_b = sum(a for _, a in eff_bank_bids)
                bank_take = min(rem_need, tot_eff_b)
                if bank_take > 0:
                    b_alloc = self._pro_rata_shares(
                        bank_take, [(b, float(a)) for b, a in eff_bank_bids], caps=dict(eff_bank_bids)
                    )
                    for b, amt in b_alloc:
                        act_b = min(amt, max(0, self.ledger.get(b, "reserves") - self._bank_reserve_floor_cents(b)))
                        if act_b <= 0:
                            continue
                        old_tb = max(0, self.ledger.get(b, "tbills"))
                        self.ledger.post([
                            (b, "reserves", -act_b), ("Fed", "reserve_liab", +act_b),
                            ("Treasury", "tsa_fed", +act_b), ("Fed", "tsa_liab", -act_b),
                            (b, "tbills", +act_b), ("Treasury", "tbill_liab", -act_b),
                        ])
                        self.bank_bond_yield[b] = (
                            (old_tb * self.bank_bond_yield.get(b, spot_y) + act_b * spot_y) / max(1, old_tb + act_b)
                        )
                        issued_total += act_b

            # Second pass to unfilled household bids if bank capacity shrank after household deposit withdrawals
            rem_need2 = max(0, target_raise_cents - issued_total)
            if rem_need2 > 0 and hh_bids:
                rem_hh_bids = [
                    (h, min(orig_a - hh_filled_map.get(h, 0), self.ledger.get(h, "deposit")))
                    for h, orig_a in hh_bids
                ]
                rem_hh_bids = [(h, a) for h, a in rem_hh_bids if a >= 1_00]
                tot_rem_hh = sum(a for _, a in rem_hh_bids)
                take_hh2 = min(rem_need2, tot_rem_hh)
                if take_hh2 > 0:
                    hh_alloc2 = self._pro_rata_shares(
                        take_hh2, [(h, float(a)) for h, a in rem_hh_bids], caps=dict(rem_hh_bids)
                    )
                    for hid, amt in hh_alloc2:
                        c = self.citizens[hid]
                        act = min(amt, self.ledger.get(hid, "deposit"))
                        if act <= 0:
                            continue
                        self._settle_reserves(c.bank, act)
                        self.ledger.post([
                            (hid, "deposit", -act), (c.bank, "deposit_liab", +act),
                            (c.bank, "reserves", -act), ("Fed", "reserve_liab", +act),
                            ("Treasury", "tsa_fed", +act), ("Fed", "tsa_liab", -act),
                            (hid, "tbills", +act), ("Treasury", "tbill_liab", -act),
                        ])
                        issued_total += act

            self.last_tbill_auction_issued_priv_cents += issued_total
            self.cum_tbill_issued_priv_cents += issued_total
            return issued_total
        finally:
            self._in_treasury_auction = False

    def _retire_treasury_surplus(self, surplus_thresh_cents: int = 150_000_00) -> int:
        """Retires outstanding T-bills when TSA holds a fiscal surplus (Fed-held first, then pro-rata private)."""
        tsa = self.ledger.get("Treasury", "tsa_fed")
        excess = tsa - surplus_thresh_cents
        if excess <= 1_000_00:
            return 0
        retired_tot = 0

        # 1. Retire Fed-held T-bills first (reversing any past emergency monetization / shrinking Fed SOMA)
        fed_tb = self.ledger.get("Fed", "tbills")
        ret_fed = min(excess, fed_tb)
        if ret_fed > 0:
            self.ledger.post([
                ("Treasury", "tsa_fed", -ret_fed), ("Fed", "tsa_liab", +ret_fed),
                ("Treasury", "tbill_liab", +ret_fed), ("Fed", "tbills", -ret_fed),
            ])
            excess -= ret_fed
            retired_tot += ret_fed

        # 2. Retire remaining surplus pro-rata across commercial banks & living citizens
        if excess > 0:
            priv_holders: List[Tuple[Tuple[str, str], int]] = []
            for b in self.banks:
                btb = self.ledger.get(b, "tbills")
                if btb > 0:
                    priv_holders.append((("B", b), btb))
            for c in self.citizens.values():
                if c.alive:
                    htb = self.ledger.get(c.hid, "tbills")
                    if htb > 0:
                        priv_holders.append((("H", c.hid), htb))
            tot_priv = sum(a for _, a in priv_holders)
            ret_priv = min(excess, tot_priv)
            if ret_priv > 0:
                sh_ret = self._pro_rata_shares(
                    ret_priv, [(k, float(a)) for k, a in priv_holders], caps=dict(priv_holders)
                )
                for (kind, ent_id), amt in sh_ret:
                    if amt <= 0:
                        continue
                    if kind == "B":
                        self.ledger.post([
                            ("Treasury", "tsa_fed", -amt), ("Fed", "tsa_liab", +amt),
                            (ent_id, "reserves", +amt), ("Fed", "reserve_liab", -amt),
                            (ent_id, "tbills", -amt), ("Treasury", "tbill_liab", +amt),
                        ])
                    else:
                        cb = self.citizens[ent_id].bank
                        self.ledger.post([
                            ("Treasury", "tsa_fed", -amt), ("Fed", "tsa_liab", +amt),
                            (cb, "reserves", +amt), ("Fed", "reserve_liab", -amt),
                            (cb, "deposit_liab", -amt), (ent_id, "deposit", +amt),
                            (ent_id, "tbills", -amt), ("Treasury", "tbill_liab", +amt),
                        ])
                    retired_tot += amt

        self.last_tbill_retired_cents += retired_tot
        return retired_tot

    def _ensure_treasury_tsa(self, needed_cents: int, mandatory: bool = True) -> None:
        tsa = self.ledger.get("Treasury", "tsa_fed")
        if tsa >= needed_cents:
            return
        if not self.market_clearing_treasury:
            issue = needed_cents - tsa + 50_000_00
            self.ledger.post([
                ("Treasury", "tbill_liab", -issue), ("Fed", "tbills", +issue),
                ("Treasury", "tsa_fed", +issue), ("Fed", "tsa_liab", -issue),
            ])
            return

        # Market-clearing mode: first tap private primary auction (unless already exhausted this quarter)
        gap_exact = needed_cents - tsa
        if not self._q_priv_auction_exhausted:
            batch_buf = max(
                int(round(30_000_00 * self.town_scale)),
                int(0.25 * max(int(round(50_000_00 * self.town_scale)), self._last_q_total_outlays_cents)),
            )
            self.last_tbill_auction_need_cents += gap_exact
            issued_intra = self._auction_treasury_to_private(gap_exact + batch_buf, record_demand=False)
            if issued_intra < gap_exact:
                # Private primary capacity is exhausted for this spending wave; avoid re-scanning 1,000 citizens per coupon!
                self._q_priv_auction_exhausted = True
        else:
            self.last_tbill_auction_need_cents += gap_exact
        tsa_after = self.ledger.get("Treasury", "tsa_fed")
        if tsa_after >= needed_cents:
            return

        # Only strictly mandatory obligations WITH fed_backstop=True may invoke the Emergency Fed Backstop!
        # When fed_backstop=False (default market-clearing mode), NEVER monetize via Fed (last_fed_monetized_cents == 0).
        short_fed = needed_cents - tsa_after
        self.last_tbill_auction_shortfall_cents += short_fed
        if mandatory and self.fed_backstop and short_fed > 0:
            self.ledger.post([
                ("Treasury", "tbill_liab", -short_fed), ("Fed", "tbills", +short_fed),
                ("Treasury", "tsa_fed", +short_fed), ("Fed", "tsa_liab", -short_fed),
            ])
            self.last_fed_monetized_cents += short_fed
            self.cum_fed_monetized_cents += short_fed

    def _buy_citizen_tbills(self, hid: str, cents: int) -> int:
        if cents <= 0:
            return 0
        c = self.citizens[hid]
        dep = self.ledger.get(hid, "deposit")
        spend = min(cents, dep)
        if spend <= 0:
            return 0
        if self.market_clearing_treasury:
            # In market-clearing mode, citizens NEVER conjure T-bills from Fed SOMA; buy from bank dealer books at MTM
            return self._bank_sell_tbills_to_citizen(hid, spend, max_bank_frac=0.35)

        fed_tb = max(0, self.ledger.get("Fed", "tbills") - 20_000_00)
        from_fed = min(spend, fed_tb)
        bought_total = 0
        if from_fed > 0:
            self._settle_reserves(c.bank, from_fed)
            self.ledger.post([
                (hid, "deposit", -from_fed), (c.bank, "deposit_liab", +from_fed),
                (c.bank, "reserves", -from_fed), ("Fed", "reserve_liab", +from_fed),
                (hid, "tbills", +from_fed), ("Fed", "tbills", -from_fed),
            ])
            bought_total += from_fed
            spend -= from_fed
        # Secondary bond market: if Fed's open-market portfolio is tapped, savers buy bonds from commercial bank's book at MTM price!
        bank_tb = self.ledger.get(c.bank, "tbills")
        if spend > 0 and bank_tb > 0:
            spot_y = self._spot_tbill_yield()
            coup_y = self.bank_bond_yield.get(c.bank, spot_y)
            price_ratio = 1.0 / (1.0 + 3.5 * max(0.0, spot_y - coup_y))
            face_amt = min(bank_tb, int(round(spend / max(0.35, price_ratio))))
            cash_paid = max(1, min(spend, face_amt, int(round(face_amt * price_ratio))))
            if face_amt >= cash_paid > 0:
                mtm_loss = face_amt - cash_paid
                self.ledger.post([
                    (hid, "deposit", -cash_paid), (c.bank, "deposit_liab", +cash_paid),
                    (c.bank, "tbills", -face_amt), (hid, "tbills", +face_amt),
                    (c.bank, "bank_equity", +mtm_loss), ("Shareholders", "bank_equity_asset", -mtm_loss),
                ])
                if mtm_loss > 0:
                    self.bank_q_losses_cents[c.bank] = self.bank_q_losses_cents.get(c.bank, 0) + mtm_loss
                bought_total += cash_paid
        return bought_total

    def _redeem_citizen_tbills(self, hid: str, cents: int) -> int:
        if cents <= 0:
            return 0
        c = self.citizens[hid]
        tb_bal = self.ledger.get(hid, "tbills")
        amt = min(cents, tb_bal)
        if amt <= 0:
            return 0
        if not self.market_clearing_treasury:
            self.ledger.post([
                (hid, "tbills", -amt), ("Fed", "tbills", +amt),
                (c.bank, "reserves", +amt), ("Fed", "reserve_liab", -amt),
                (c.bank, "deposit_liab", -amt), (hid, "deposit", +amt),
            ])
            return amt

        # Market-clearing secondary T-bill liquidity:
        # 1. Sell to other liquid living households first (exact zero-sum private secondary market)
        rem = amt
        sold_tot = 0
        liq_floor = int(1.60 * self._last_natural_wage_est)
        pool = self._tb_sec_buyer_pool
        if pool is not None:
            while rem > 0 and pool:
                b_hid = pool[-1]
                bc = self.citizens.get(b_hid)
                if bc is None or (not bc.alive) or b_hid == hid:
                    pool.pop()
                    continue
                b_ex = self.ledger.get(b_hid, "deposit") - liq_floor
                if b_ex < 50_00:
                    pool.pop()
                    continue
                take = min(rem, b_ex // 2 if b_ex >= 100_00 else b_ex)
                if take <= 0:
                    pool.pop()
                    continue
                cleared = self._match_two_pointer_tbills_secondary(
                    [(b_hid, bc.bank, take)], [(hid, c.bank, take)]
                )
                if cleared > 0:
                    rem -= cleared
                    sold_tot += cleared
                else:
                    pool.pop()
        else:
            # Fast bounded scan outside Step 7 (e.g. mortgage, VC, estate settlement)
            checked = 0
            for bc in self.citizens.values():
                if rem <= 0 or checked >= 80:
                    break
                if (not bc.alive) or bc.hid == hid:
                    continue
                b_ex = self.ledger.get(bc.hid, "deposit") - liq_floor
                if b_ex < 100_00:
                    continue
                checked += 1
                take = min(rem, b_ex // 2)
                cleared = self._match_two_pointer_tbills_secondary(
                    [(bc.hid, bc.bank, take)], [(hid, c.bank, take)]
                )
                rem -= cleared
                sold_tot += cleared

        # 2. Sell any remaining amount to commercial banks holding excess reserves
        if rem > 0:
            bk_took = self._bank_buy_citizen_tbills(hid, rem)
            rem -= bk_took
            sold_tot += bk_took

        # 3. Redeem against Treasury surplus TSA if available above working buffer
        if rem > 0:
            tsa_surp = max(
                0,
                self.ledger.get("Treasury", "tsa_fed")
                - max(int(round(150_000_00 * self.town_scale)), self._last_q_total_outlays_cents),
            )
            tr_took = min(rem, tsa_surp)
            if tr_took > 0:
                self.ledger.post([
                    ("Treasury", "tsa_fed", -tr_took), ("Fed", "tsa_liab", +tr_took),
                    (c.bank, "reserves", +tr_took), ("Fed", "reserve_liab", -tr_took),
                    (c.bank, "deposit_liab", -tr_took), (hid, "deposit", +tr_took),
                    (hid, "tbills", -tr_took), ("Treasury", "tbill_liab", +tr_took),
                ])
                self.last_tbill_retired_cents += tr_took
                rem -= tr_took
                sold_tot += tr_took

        # 4. Last-resort Fed dealer liquidity (ONLY when fed_backstop=True; under fed_backstop=False the market is illiquid and yield rises!)
        if rem > 0:
            self.last_tbill_secondary_dealer_cents += rem
            if self.fed_backstop:
                self.ledger.post([
                    (hid, "tbills", -rem), ("Fed", "tbills", +rem),
                    (c.bank, "reserves", +rem), ("Fed", "reserve_liab", -rem),
                    (c.bank, "deposit_liab", -rem), (hid, "deposit", +rem),
                ])
                sold_tot += rem
        return sold_tot

    @staticmethod
    def _pro_rata_shares(
        total_cents: int,
        weighted_items: List[Tuple[Any, float]],
        caps: Dict[Any, int] | None = None,
    ) -> List[Tuple[Any, int]]:
        """Exact largest-remainder integer-cent pro-rata allocation respecting optional per-key caps."""
        if total_cents <= 0 or not weighted_items:
            return []
        active = [(k, float(w)) for k, w in weighted_items if w > 0.0]
        if not active:
            return []
        alloc: Dict[Any, int] = {k: 0 for k, _ in active}
        remaining = total_cents
        pool = list(active)
        while remaining > 0 and pool:
            tot_w = sum(w for _, w in pool)
            if tot_w <= 0.0:
                break
            fracs: List[Tuple[float, Any]] = []
            hit_cap = False
            next_pool: List[Tuple[Any, float]] = []
            step_alloc: Dict[Any, int] = {}
            for k, w in pool:
                exact = remaining * (w / tot_w)
                fl = int(math.floor(exact))
                cap_rem = (caps[k] - alloc[k]) if (caps is not None and k in caps) else remaining
                if cap_rem <= 0:
                    continue
                if fl >= cap_rem:
                    step_alloc[k] = cap_rem
                    hit_cap = True
                else:
                    step_alloc[k] = fl
                    fracs.append((exact - fl, k))
                    next_pool.append((k, w))
            assigned = sum(step_alloc.values())
            if assigned > remaining:
                # Guard against IEEE-754 float overshoot when total_cents exceeds 2^52 under hyperinflation
                over = assigned - remaining
                for k_ov in sorted(step_alloc.keys(), key=lambda kk: step_alloc[kk], reverse=True):
                    if over <= 0:
                        break
                    trim = min(over, step_alloc[k_ov])
                    step_alloc[k_ov] -= trim
                    over -= trim
                assigned = sum(step_alloc.values())
            for k, v in step_alloc.items():
                alloc[k] += v
            remaining -= assigned
            if remaining <= 0:
                break
            if hit_cap:
                pool = next_pool
                continue
            # Distribute leftover remainder cents to largest fractional remainders
            fracs.sort(key=lambda item: item[0], reverse=True)
            for _, k in fracs:
                if remaining <= 0:
                    break
                cap_rem = (caps[k] - alloc[k]) if (caps is not None and k in caps) else remaining
                if cap_rem > 0:
                    alloc[k] += 1
                    remaining -= 1
            if remaining > 0 and next_pool:
                # Exact conservation pass for ultra-large magnitudes (> 2^52 cents)
                for k_rem, _ in sorted(next_pool, key=lambda item: item[1], reverse=True):
                    if remaining <= 0:
                        break
                    cap_rem = (caps[k_rem] - alloc[k_rem]) if (caps is not None and k_rem in caps) else remaining
                    add_r = min(remaining, cap_rem)
                    if add_r > 0:
                        alloc[k_rem] += add_r
                        remaining -= add_r
            break
        return [(k, v) for k, v in alloc.items() if v > 0]

    def _match_two_pointer_transfers(
        self,
        payers: List[Tuple[str, str, int]],
        payees: List[Tuple[str, str, int]],
        credit_citizen_gross: bool = False,
    ) -> int:
        """O(N+M) exact zero-sum direct deposit transfers between payers and payees with matching totals."""
        if not payers or not payees:
            return 0
        total_sent = 0
        i, j = 0, 0
        rem_p = payers[0][2]
        rem_r = payees[0][2]
        while i < len(payers) and j < len(payees):
            if rem_p <= 0:
                i += 1
                if i < len(payers):
                    rem_p = payers[i][2]
                continue
            if rem_r <= 0:
                j += 1
                if j < len(payees):
                    rem_r = payees[j][2]
                continue
            amt = min(rem_p, rem_r)
            p_id, p_bank, _ = payers[i]
            r_id, r_bank, _ = payees[j]
            if self._transfer(p_id, p_bank, r_id, r_bank, amt):
                total_sent += amt
                if credit_citizen_gross and r_id in self.citizens:
                    self.citizens[r_id].last_gross_cents += amt
            rem_p -= amt
            rem_r -= amt
        return total_sent

    def _match_two_pointer_corp_bonds(
        self,
        mode: str,
        left: List[Tuple[str, str, int]],
        right: List[Tuple[str, str, int]],
    ) -> int:
        """
        O(N+M) exact zero-sum corporate bond clearing with cash settlement:
          - mode='issue':     left=buying households, right=issuing firms
          - mode='secondary': left=buying households, right=selling households
          - mode='amortize':  left=amortizing firms,  right=bondholder households
        """
        if not left or not right:
            return 0
        total_cleared = 0
        i, j = 0, 0
        rem_l = left[0][2]
        rem_r = right[0][2]
        while i < len(left) and j < len(right):
            if rem_l <= 0:
                i += 1
                if i < len(left):
                    rem_l = left[i][2]
                continue
            if rem_r <= 0:
                j += 1
                if j < len(right):
                    rem_r = right[j][2]
                continue
            amt = min(rem_l, rem_r)
            l_id, l_bank, _ = left[i]
            r_id, r_bank, _ = right[j]
            if l_id != r_id and amt > 0 and self.ledger.get(l_id, "deposit") >= amt:
                if l_bank == r_bank:
                    legs: List[Tuple[str, str, int]] = [
                        (l_id, "deposit", -amt),
                        (r_id, "deposit", +amt),
                    ]
                else:
                    self._settle_reserves(l_bank, amt)
                    legs = [
                        (l_id, "deposit", -amt),
                        (l_bank, "deposit_liab", +amt),
                        (l_bank, "reserves", -amt),
                        (r_bank, "reserves", +amt),
                        (r_bank, "deposit_liab", -amt),
                        (r_id, "deposit", +amt),
                    ]
                if mode == "issue":
                    legs.extend([(l_id, "corp_bonds", +amt), (r_id, "corp_bond_liab", -amt)])
                elif mode == "secondary":
                    legs.extend([(l_id, "corp_bonds", +amt), (r_id, "corp_bonds", -amt)])
                elif mode == "amortize":
                    legs.extend([(l_id, "corp_bond_liab", +amt), (r_id, "corp_bonds", -amt)])
                else:
                    raise ValueError(f"Unknown corp bond mode: {mode}")
                self.ledger.post(legs)
                total_cleared += amt
            rem_l -= amt
            rem_r -= amt
        return total_cleared

    def _liquidate_citizen_corp_bonds(self, hid: str, needed_cents: int, min_buyer_buf_cents: int = 800_00) -> int:
        """Sells a citizen's corporate bonds at par to liquid living households to raise cash."""
        have_cb = self.ledger.get(hid, "corp_bonds")
        want_sell = min(needed_cents, have_cb)
        if want_sell <= 0:
            return 0
        seller = self.citizens[hid]
        buyers_raw: List[Tuple[CitizenV5, int]] = []
        for c in self.citizens.values():
            if not c.alive or c.hid == hid:
                continue
            ex = self.ledger.get(c.hid, "deposit") - min_buyer_buf_cents
            if ex > 100_00:
                buyers_raw.append((c, ex // 2))
        if not buyers_raw:
            return 0
        buyers_raw.sort(key=lambda x: x[1], reverse=True)
        buy_list: List[Tuple[str, str, int]] = []
        acc = 0
        for bc, cap in buyers_raw:
            take = min(cap, want_sell - acc)
            if take > 0:
                buy_list.append((bc.hid, bc.bank, take))
                acc += take
            if acc >= want_sell:
                break
        if acc <= 0:
            return 0
        return self._match_two_pointer_corp_bonds("secondary", buy_list, [(seller.hid, seller.bank, acc)])

    def _write_off_corp_bonds(self, fid: str, wo_cents: int) -> int:
        """Writes down unpaid corp_bond_liab of firm `fid` pro-rata against all living bondholders with exact cent conservation."""
        if wo_cents <= 0:
            return 0
        holders = [
            (c.hid, self.ledger.get(c.hid, "corp_bonds"))
            for c in self.citizens.values()
            if c.alive and self.ledger.get(c.hid, "corp_bonds") > 0
        ]
        tot_held = sum(b for _, b in holders)
        actual_wo = min(wo_cents, tot_held)
        if actual_wo <= 0:
            return 0
        caps = {hid: b for hid, b in holders}
        shares = self._pro_rata_shares(actual_wo, [(hid, float(b)) for hid, b in holders], caps=caps)
        legs: List[Tuple[str, str, int]] = [(fid, "corp_bond_liab", +actual_wo)]
        for hid, s_amt in shares:
            legs.append((hid, "corp_bonds", -s_amt))
        self.ledger.post(legs)
        self.last_corp_bond_default_cents += actual_wo
        return actual_wo

    def _transfer(self, payer: str, p_bank: str, payee: str, r_bank: str, cents: int) -> bool:
        if cents <= 0:
            return True
        if self.ledger.get(payer, "deposit") < cents:
            return False
        if p_bank == r_bank:
            if payer != payee:
                self.ledger.post([(payer, "deposit", -cents), (payee, "deposit", +cents)])
        else:
            self._settle_reserves(p_bank, cents)
            self.ledger.post([
                (payer, "deposit", -cents), (p_bank, "deposit_liab", +cents),
                (payee, "deposit", +cents), (r_bank, "deposit_liab", -cents),
                *self._post_interbank_reserve_legs(p_bank, r_bank, cents),
            ])
        return True

    def _gov_pay(self, payee: str, r_bank: str, cents: int) -> int:
        if cents <= 0:
            return 0
        self._ensure_treasury_tsa(cents, mandatory=True)
        pay_c = cents
        if self.market_clearing_treasury and (not self.fed_backstop):
            pay_c = min(cents, max(0, self.ledger.get("Treasury", "tsa_fed")))
            if pay_c <= 0:
                return 0
        self.ledger.post([
            ("Treasury", "tsa_fed", -pay_c), ("Fed", "tsa_liab", +pay_c),
            (r_bank, "reserves", +pay_c), ("Fed", "reserve_liab", -pay_c),
            (r_bank, "deposit_liab", -pay_c), (payee, "deposit", +pay_c),
        ])
        return pay_c

    def _collect_tax(self, hid: str, cents: int) -> int:
        avail = min(cents, max(0, self.ledger.get(hid, "deposit")))
        if avail <= 0:
            return 0
        b = self.citizens[hid].bank
        self._settle_reserves(b, avail)
        if self.monetary_regime == "gold_standard":
            avail = min(avail, max(0, self.ledger.get(b, "reserves")))
            if avail <= 0:
                return 0
        self.ledger.post([
            (hid, "deposit", -avail), (b, "deposit_liab", +avail),
            (b, "reserves", -avail), ("Fed", "reserve_liab", +avail),
            ("Fed", "tsa_liab", -avail), ("Treasury", "tsa_fed", +avail),
        ])
        return avail

    @staticmethod
    def tax_bracket_rates(mult: float, progressivity: float = 1.0) -> Tuple[float, float, float, float]:
        if progressivity == 1.0:
            raw = (0.165 * mult, 0.240 * mult, 0.315 * mult, 0.380 * mult)
        else:
            piv = ClosedMacroEconomyV50.TAX_PROGRESSIVITY_PIVOT
            p = float(progressivity)
            raw = tuple(
                (piv + p * (b - piv)) * mult
                for b in ClosedMacroEconomyV50.TAX_BASE_BRACKET_RATES
            )
        return tuple(min(0.90, max(0.0, r)) for r in raw)  # type: ignore[return-value]

    @staticmethod
    def progressive_tax(
        gross_cents: int,
        mult: float,
        wage_ref_cents: int = 200_00,
        progressivity: float = 1.0,
    ) -> int:
        w = max(1_00, int(wage_ref_cents))
        if progressivity == 1.0:
            r1, r2, r3, r4 = 0.165 * mult, 0.240 * mult, 0.315 * mult, 0.380 * mult
        else:
            piv = ClosedMacroEconomyV50.TAX_PROGRESSIVITY_PIVOT
            p = float(progressivity)
            r1, r2, r3, r4 = (
                (piv + p * (b - piv)) * mult
                for b in ClosedMacroEconomyV50.TAX_BASE_BRACKET_RATES
            )
        brackets = [
            (int(round(0.62 * w)), r1),
            (int(round(1.70 * w)), r2),
            (int(round(3.50 * w)), r3),
            (max(gross_cents, 10**12), r4),
        ]
        tax, prev = 0.0, 0
        for cap, rate in brackets:
            if gross_cents <= prev:
                break
            tax += (min(gross_cents, cap) - prev) * min(0.90, max(0.0, rate))
            prev = cap
        return int(round(tax))

    def _record_within_firm_rd(self, f: FirmV5, rd_spend_cents: int, rd_unit_cost_cents: int) -> None:
        if rd_spend_cents <= 0:
            f.last_rd_intensity = 0.0
            return
        real_rd_units = rd_spend_cents / max(1, rd_unit_cost_cents)
        if getattr(self, "rd_divide_by_capital", False):
            scale_norm = max(12.0, f.structures + f.machinery)
            f.last_rd_intensity = real_rd_units / scale_norm
            s = f.sector
            # Jones (1995) smooth frontier difficulty: prevents explosive runaway while keeping steady century-scale TFP growth
            delta_rd = (0.020 * f.last_rd_intensity) / (1.0 + 0.45 * self.intra_frontier[s])
        else:
            scale_norm = RD_FIXED_SCALE_NORM
            f.last_rd_intensity = real_rd_units / scale_norm
            s = f.sector
            rd_sm = float(getattr(self, "rd_speed_mult", 4.0 * float(getattr(self, "rd_power_mult", 0.25))))
            # Calibrated v6.0 non-rival R&D baseline: rd_speed_mult=1.0 equals legacy rd_power_mult=0.25 (0.0050 base).
            # Preserves exact IEEE-754 legacy v5.10 parity when rd_speed_mult == 4.0 (legacy rd_power_mult == 1.0).
            if rd_sm == 4.0:
                delta_rd = (0.020 * f.last_rd_intensity) / (1.0 + 0.45 * self.intra_frontier[s])
            else:
                delta_rd = (0.0050 * rd_sm * f.last_rd_intensity) / (1.0 + 0.45 * self.intra_frontier[s])

        f.intra_know[s] += delta_rd
        if f.intra_know[s] > self.intra_frontier[s]:
            self.intra_frontier[s] = f.intra_know[s]
            self.general_pool_contrib[s] = CROSS_SECTOR_CAP * self.intra_frontier[s]

    def _diffuse_rd_absorptive(self, prev_frontiers: Dict[str, float]) -> None:
        for s in SECTORS:
            f_intra = self.intra_frontier[s]
            ext_pool = max((self.general_pool_contrib[k] for k in SECTORS if k != s), default=0.0)
            self.pub_intra_base[s] += 0.03 * max(0.0, f_intra - self.pub_intra_base[s])
            self.pub_cross_base[s] += 0.006 * max(0.0, ext_pool - self.pub_cross_base[s])
            self.last_rd_velocity[s] = max(0.0, (f_intra - prev_frontiers[s]) / (1.0 + prev_frontiers[s]))

        for f in self.firms.values():
            if f.last_rd_intensity <= 0.0:
                continue
            absorptive = f.last_rd_intensity / (f.last_rd_intensity + 0.035)
            s = f.sector
            f_intra = self.intra_frontier[s]
            ext_pool = max((self.general_pool_contrib[k] for k in SECTORS if k != s), default=0.0)
            f.intra_know[s] += (LAMBDA_INTRA * absorptive) * max(0.0, f_intra - f.intra_know[s])
            f.cross_know[s] += (LAMBDA_CROSS * absorptive) * max(0.0, ext_pool - f.cross_know[s])

    def _update_asset_valuations(self, p_const_cents: int) -> None:
        avg_r_loan = sum(self._loan_rate(b) for b in self.banks) / max(1, len(self.banks))
        cap_rate_land = max(0.015, avg_r_loan + 0.020 - 0.5 * self.expected_infl)
        target_land_p = max(1, int(round((4.0 * self.last_avg_rent_per_parcel_cents) / cap_rate_land)))
        self.land_price_cents = max(1, int(round(0.65 * self.land_price_cents + 0.35 * target_land_p)))

        cap_rate_house = max(0.020, (avg_r_loan - 0.004) + 0.050 - 0.5 * self.expected_infl)
        imputed_q_rent = max(1, int(round(p_const_cents * 0.065)))
        fin_house_val = max(1, int(round((4.0 * imputed_q_rent) / cap_rate_house)))
        replacement_cost = max(1, int(round(p_const_cents * 1.15)))
        target_house_p = max(1, int(round(0.45 * replacement_cost + 0.55 * fin_house_val)))
        self.house_price_cents = max(1, int(round(0.70 * self.house_price_cents + 0.30 * target_house_p)))

    def _unborrowed_reserves_cents(self) -> int:
        """Total unborrowed commercial bank reserves across all banks: sum_b max(0, reserves_b + fed_borrowing_b)."""
        return sum(
            max(0, self.ledger.get(b, "reserves") + self.ledger.get(b, "fed_borrowing"))
            for b in self.banks
        )

    def _ngdp_target_level_at(self, q: int) -> float:
        if self._ngdp_target_y0_cents is None:
            return 0.0
        g_ann = max(-0.50, self.monetary_target_pct / 100.0)
        return self._ngdp_target_y0_cents * ((1.0 + g_ann) ** ((q - self._ngdp_target_q0) / 4.0))

    def _base_money_target_at(self, q: int) -> float:
        if self._base_money_r0_cents is None:
            return 0.0
        k_ann = max(-0.50, self.monetary_target_pct / 100.0)
        return self._base_money_r0_cents * ((1.0 + k_ann) ** ((q - self._base_money_q0) / 4.0))

    def set_monetary_regime(
        self,
        monetary_regime: str | None = None,
        monetary_target_pct: float | None = None,
        sterilize_ior: bool | None = None,
        gold_cover_pct: float | None = None,
        gold_mining_mode: str | None = None,
        gold_hoarding_runs: bool | None = None,
        gold_shock_mode: str | None = None,
    ) -> None:
        """Cleanly switches or updates the monetary policy regime without discontinuous target jumps."""
        if gold_mining_mode is not None:
            if gold_mining_mode not in VALID_GOLD_MINING_MODES:
                raise ValueError(
                    f"Unknown gold_mining_mode={gold_mining_mode!r}; expected one of {VALID_GOLD_MINING_MODES}"
                )
            self.gold_mining_mode = str(gold_mining_mode)
        if gold_shock_mode is not None:
            if gold_shock_mode not in VALID_GOLD_SHOCK_MODES:
                raise ValueError(
                    f"Unknown gold_shock_mode={gold_shock_mode!r}; expected one of {VALID_GOLD_SHOCK_MODES}"
                )
            self.gold_shock_mode = str(gold_shock_mode)
        if gold_hoarding_runs is not None:
            self.gold_hoarding_runs = bool(gold_hoarding_runs)
        cover_changed = False
        if gold_cover_pct is not None:
            new_cov = max(1.0, float(gold_cover_pct))
            if abs(new_cov - self.gold_cover_pct) > 1e-9:
                cover_changed = True
            self.gold_cover_pct = new_cov
        if monetary_regime is not None:
            if monetary_regime not in VALID_MONETARY_REGIMES:
                raise ValueError(
                    f"Unknown monetary_regime={monetary_regime!r}; expected one of {VALID_MONETARY_REGIMES}"
                )
            if monetary_regime != self.monetary_regime:
                self.monetary_regime = str(monetary_regime)
                if self.quarter > 0:
                    self._ngdp_target_y0_cents = (
                        self._last_ngdp_ann_cents if self._last_ngdp_ann_cents > 0.0 else None
                    )
                    self._ngdp_target_q0 = self.quarter
                    cur_r = self._unborrowed_reserves_cents()
                    self._base_money_r0_cents = float(max(100_000_00, cur_r))
                    self._base_money_q0 = self.quarter
                    if self._last_ngdp_ann_cents > 0.0:
                        self._base_money_k0 = cur_r / self._last_ngdp_ann_cents
                    self._regime_i_star = max(0.01, self.policy_rate)
                    self._regime_next_rate = self.policy_rate
                else:
                    self._ngdp_target_y0_cents = None
                    self._base_money_r0_cents = None
                    self._regime_next_rate = None
                if self.monetary_regime == "gold_standard":
                    self._init_gold_standard_vault()
        if self.monetary_regime == "gold_standard":
            self.fed_backstop = False
            self.market_clearing_treasury = True
            if (self.quarter == 0 and cover_changed) or self.fed_gold_oz <= 0.0 and self._gold_init_vault_oz <= 0.0:
                self._init_gold_standard_vault()
        if monetary_target_pct is not None:
            new_t = float(monetary_target_pct)
            if self.quarter > 0 and abs(new_t - self.monetary_target_pct) > 1e-9:
                if self._ngdp_target_y0_cents is not None:
                    self._ngdp_target_y0_cents = self._ngdp_target_level_at(self.quarter)
                    self._ngdp_target_q0 = self.quarter
                if self._base_money_r0_cents is not None:
                    self._base_money_r0_cents = self._base_money_target_at(self.quarter)
                    self._base_money_q0 = self.quarter
            self.monetary_target_pct = new_t
            if self.quarter == 0:
                self._regime_i_star = max(0.02, self.monetary_target_pct / 100.0)
        if sterilize_ior is not None:
            self.sterilize_ior = bool(sterilize_ior)

    def _expected_next_policy_rate(self) -> float:
        """Regime-aware forward rate expectation (no artificial 0.16 upper cap under automatic regimes)."""
        reg = self.monetary_regime
        if self.quarter < 4:
            return max(0.0, self.policy_rate)
        if reg == "ngdp_level":
            g_tgt_log = math.log(max(0.5, 1.0 + self.monetary_target_pct / 100.0))
            e_gr = self._last_ngdp_yoy_log - g_tgt_log
            r_tgt = self._regime_i_star + 0.40 * self._last_ngdp_gap_log + 0.30 * e_gr
            return max(0.0, 0.80 * self.policy_rate + 0.20 * r_tgt)
        if reg == "ngdp_growth":
            g_tgt_log = math.log(max(0.5, 1.0 + self.monetary_target_pct / 100.0))
            e_gr = self._last_ngdp_yoy_log - g_tgt_log
            r_tgt = self._regime_i_star + 0.55 * e_gr
            return max(0.0, 0.80 * self.policy_rate + 0.20 * r_tgt)
        if reg == "taylor_rule":
            pi_t = self.monetary_target_pct / 100.0
            r_star = max(0.005, self._real_gdp_growth_ema)
            r_tgt = r_star + self.expected_infl + 0.75 * (self.expected_infl - pi_t)
            return max(0.0, 0.80 * self.policy_rate + 0.20 * r_tgt)
        if reg in ("base_money_growth", "gold_standard"):
            prev_r = self.policy_rate_history[-2] if len(self.policy_rate_history) >= 2 else self.policy_rate
            return max(0.0, self.policy_rate + 0.25 * (self.policy_rate - prev_r))
        return max(
            0.005,
            min(0.16, self.policy_rate + 0.12 * (0.045 - self.policy_rate) + 0.25 * (self.expected_infl - 0.02)),
        )

    def _fed_omo_buy_tbills(self, target_cents: int, allow_helicopter_fallback: bool = False) -> int:
        """
        Exact zero-sum SFC Fed Open-Market Purchase of T-bills from commercial banks & living households.
        When `allow_helicopter_fallback=True` (Friedman k% rule in a zero-debt world with $0 private T-bills),
        any remaining base-money expansion is distributed evenly across living adults as an exact 4-leg
        zero-sum Friedman monetary dividend (leaving bank equity untouched and all 10 SFC pairs exact).
        """
        rem = int(target_cents)
        if rem <= 0:
            return 0
        bought = 0

        priv_holders: List[Tuple[Tuple[str, str], int]] = []
        for b in self.banks:
            btb = self.ledger.get(b, "tbills")
            if btb > 0:
                priv_holders.append((("B", b), btb))
        for c in self.citizens.values():
            if c.alive:
                htb = self.ledger.get(c.hid, "tbills")
                if htb > 0:
                    priv_holders.append((("H", c.hid), htb))
        tot_priv = sum(a for _, a in priv_holders)
        take_priv = min(rem, tot_priv)
        if take_priv > 0:
            sh_buy = self._pro_rata_shares(
                take_priv, [(k, float(a)) for k, a in priv_holders], caps=dict(priv_holders)
            )
            for (kind, ent_id), amt in sh_buy:
                if amt <= 0:
                    continue
                if kind == "B":
                    self.ledger.post([
                        (ent_id, "tbills", -amt), ("Fed", "tbills", +amt),
                        (ent_id, "reserves", +amt), ("Fed", "reserve_liab", -amt),
                    ])
                else:
                    cb = self.citizens[ent_id].bank
                    self.ledger.post([
                        (ent_id, "tbills", -amt), ("Fed", "tbills", +amt),
                        (cb, "reserves", +amt), ("Fed", "reserve_liab", -amt),
                        (cb, "deposit_liab", -amt), (ent_id, "deposit", +amt),
                    ])
                rem -= amt
                bought += amt

        if allow_helicopter_fallback and rem > 0:
            alive_h = [c for c in self.citizens.values() if c.alive]
            if alive_h:
                n_h = len(alive_h)
                q_sh, r_sh = divmod(rem, n_h)
                for idx_h, c in enumerate(alive_h):
                    sh = q_sh + (1 if idx_h < r_sh else 0)
                    if sh > 0:
                        self.ledger.post([
                            (c.hid, "deposit", +sh), (c.bank, "deposit_liab", -sh),
                            (c.bank, "reserves", +sh), ("Fed", "reserve_liab", -sh),
                        ])
                        bought += sh
                        rem -= sh

        self.last_fed_omo_cents += bought
        self.cum_fed_omo_cents += bought
        return bought

    def _fed_omo_sell_tbills(self, target_cents: int) -> int:
        """Exact zero-sum SFC Fed Open-Market Sale of Fed-held T-bills to banks & liquid households."""
        fed_tb = self.ledger.get("Fed", "tbills")
        want = min(int(target_cents), fed_tb)
        if want <= 0:
            return 0
        sold = 0
        spot_y = self._spot_tbill_yield()
        rrr = getattr(self, "reserve_req_rate", 0.10)

        bank_caps: List[Tuple[str, int]] = []
        for b in self.banks:
            if self.ledger.get(b, "fed_borrowing") != 0:
                continue
            req_b = int(round(max(0, -self.ledger.get(b, "deposit_liab")) * rrr))
            ex_b = max(0, self.ledger.get(b, "reserves") - max(req_b, int(round(50_000_00 * self._bank_floor_scale()))))
            if ex_b > 0:
                bank_caps.append((b, ex_b))
        tot_bk = sum(a for _, a in bank_caps)
        take_bk = min(want, tot_bk)
        if take_bk > 0:
            sh_bk = self._pro_rata_shares(
                take_bk, [(b, float(a)) for b, a in bank_caps], caps=dict(bank_caps)
            )
            for b, amt in sh_bk:
                if amt <= 0:
                    continue
                old_tb = max(0, self.ledger.get(b, "tbills"))
                self.ledger.post([
                    (b, "reserves", -amt), ("Fed", "reserve_liab", +amt),
                    (b, "tbills", +amt), ("Fed", "tbills", -amt),
                ])
                self.bank_bond_yield[b] = (
                    (old_tb * self.bank_bond_yield.get(b, spot_y) + amt * spot_y) / max(1, old_tb + amt)
                )
                sold += amt
                want -= amt

        if want > 0:
            liq_buf = int(1.60 * self._last_natural_wage_est)
            hh_caps: List[Tuple[str, int]] = []
            for c in self.citizens.values():
                if not c.alive:
                    continue
                ex_d = self.ledger.get(c.hid, "deposit") - liq_buf
                if ex_d > 100_00:
                    hh_caps.append((c.hid, ex_d // 2))
            tot_hh = sum(a for _, a in hh_caps)
            take_hh = min(want, tot_hh)
            if take_hh > 0:
                sh_hh = self._pro_rata_shares(
                    take_hh, [(h, float(a)) for h, a in hh_caps], caps=dict(hh_caps)
                )
                for hid, amt in sh_hh:
                    c = self.citizens[hid]
                    act = min(amt, self.ledger.get(hid, "deposit"), self.ledger.get("Fed", "tbills"))
                    if act <= 0:
                        continue
                    self._settle_reserves(c.bank, act)
                    if self.monetary_regime == "gold_standard":
                        act = min(act, max(0, self.ledger.get(c.bank, "reserves")))
                        if act <= 0:
                            continue
                    self.ledger.post([
                        (hid, "deposit", -act), (c.bank, "deposit_liab", +act),
                        (c.bank, "reserves", -act), ("Fed", "reserve_liab", +act),
                        (hid, "tbills", +act), ("Fed", "tbills", -act),
                    ])
                    sold += act
                    want -= act

        self.last_fed_omo_cents -= sold
        self.cum_fed_omo_cents -= sold
        return sold

    def announce_next_policy(self) -> Dict[str, float]:
        if self._pending_policy is not None:
            return self._pending_policy
        if self.monetary_regime == "fixed_rate":
            shock = self.nat_rng.gauss(0.0, 0.0045)
            if self.nat_rng.random() < 0.10:
                shock += self.nat_rng.choice([-0.0275, +0.0325])
            next_fed = max(0.005, min(0.16, self.policy_rate + 0.12 * (0.045 - self.policy_rate) + shock))
        else:
            next_fed = max(0.0, self._regime_next_rate) if self._regime_next_rate is not None else max(0.0, self.policy_rate)

        if self.enable_historical_eras and self.current_era in (1, 2, 3):
            u_now = self._era_roll_unemp[-1] if self._era_roll_unemp else 0.06
            g_now = self._era_roll_real_gdp_g[-1] if self._era_roll_real_gdp_g else 0.02
            debt_gdp = self._last_pub_debt_gdp
            avg_def_gdp = (
                sum(self._era_roll_deficit_gdp[-4:]) / float(len(self._era_roll_deficit_gdp[-4:]))
                if self._era_roll_deficit_gdp
                else 0.0
            )
            if self.current_era == 1:
                # Era 1 — Pre-1933 Classical Balanced-Budget / Lean State
                self._era_pol_noise_ar1 = max(
                    -0.07,
                    min(0.07, 0.80 * self._era_pol_noise_ar1 + self.nat_rng.gauss(0.0, 0.025)),
                )
                if self.quarter >= 4 and (debt_gdp > 0.35 or avg_def_gdp > 0.015):
                    stress_b = max(0.0, debt_gdp - 0.35) * 0.45 + max(0.0, avg_def_gdp - 0.015) * 2.2
                    tgt_tax_m = min(0.86, 0.58 + min(0.24, stress_b)) + self._era_pol_noise_ar1
                    tgt_spend_m = max(0.45, 0.62 - min(0.16, 0.70 * stress_b))
                else:
                    tgt_tax_m = 0.58 + self._era_pol_noise_ar1
                    tgt_spend_m = 0.62
                next_mult = max(0.46, min(0.88, 0.75 * self.tax_mult + 0.25 * tgt_tax_m))
                self.gov_spend_mult = round(
                    max(0.45, min(0.75, 0.75 * self.gov_spend_mult + 0.25 * tgt_spend_m)), 4
                )
                self.spending_coupling = 0.50
            elif self.current_era == 2:
                # Era 2 — 1933-1970 New Deal / Bretton Woods Symmetric Countercyclical Stabilization
                self._era_pol_noise_ar1 = max(
                    -0.09,
                    min(0.09, 0.82 * self._era_pol_noise_ar1 + self.nat_rng.gauss(0.0, 0.030)),
                )
                if self.quarter >= 4 and (u_now > 0.07 or g_now < 0.0):
                    slump_s = min(1.0, max(0.0, (u_now - 0.07) / 0.12) + max(0.0, -g_now / 0.06))
                    tgt_tax_m = max(0.88, 1.04 - 0.12 * slump_s) + self._era_pol_noise_ar1
                    tgt_sc = min(1.25, 1.05 + 0.20 * slump_s)
                    tgt_spend_m = min(1.14, 0.96 + 0.16 * slump_s)
                elif self.quarter >= 4 and u_now < 0.06 and debt_gdp > 0.40:
                    paydown_s = min(1.0, (debt_gdp - 0.40) / 0.55)
                    tgt_tax_m = min(1.24, 1.04 + 0.16 * paydown_s) + self._era_pol_noise_ar1
                    tgt_sc = 1.05
                    tgt_spend_m = max(0.84, 0.96 - 0.12 * paydown_s)
                else:
                    tgt_tax_m = 1.04 + self._era_pol_noise_ar1
                    tgt_sc = 1.05
                    tgt_spend_m = 0.96
                next_mult = max(0.84, min(1.26, 0.75 * self.tax_mult + 0.25 * tgt_tax_m))
                self.spending_coupling = round(0.75 * self.spending_coupling + 0.25 * tgt_sc, 4)
                self.gov_spend_mult = round(0.75 * self.gov_spend_mult + 0.25 * tgt_spend_m, 4)
            else:
                # Era 3 — 1971+ Modern Pure Fiat & Asymmetric Political Deficit Ratchet
                self._era_pol_noise_ar1 = max(
                    -0.15,
                    min(0.15, 0.88 * self._era_pol_noise_ar1 + self.nat_rng.gauss(-0.002, 0.042)),
                )
                if self.quarter >= 4 and (u_now > 0.06 or g_now < 0.0):
                    slump_s = min(1.0, max(0.0, (u_now - 0.06) / 0.10) + max(0.0, -g_now / 0.05))
                    tgt_tax_m = max(0.78, 0.94 - 0.12 * slump_s) + self._era_pol_noise_ar1
                    tgt_sc = min(1.35, 1.10 + 0.25 * slump_s)
                    tgt_spend_m = min(1.22, 1.02 + 0.18 * slump_s)
                    w_r = 0.35
                else:
                    cons_s = min(1.0, max(0.0, (debt_gdp - 1.10) / 0.90))
                    tgt_tax_m = 0.94 + 0.08 * cons_s + self._era_pol_noise_ar1
                    tgt_sc = 1.10
                    tgt_spend_m = max(0.95, 1.02 - 0.07 * cons_s)
                    w_r = 0.10
                next_mult = max(0.72, min(1.16, 0.78 * self.tax_mult + 0.22 * tgt_tax_m))
                self.spending_coupling = round((1.0 - w_r) * self.spending_coupling + w_r * tgt_sc, 4)
                self.gov_spend_mult = round((1.0 - w_r) * self.gov_spend_mult + w_r * tgt_spend_m, 4)
            top_b4_pct = round(
                self.tax_bracket_rates(next_mult, self.tax_progressivity)[3] * 100.0, 2
            )
            self._pending_policy = {
                "announced_fed_rate_pct": round(next_fed * 100.0, 2) if self.monetary_regime == "fixed_rate" else round(next_fed * 100.0, 4),
                "announced_tax_mult": round(next_mult, 3),
                "top_bracket_4_pct": top_b4_pct,
            }
            return self._pending_policy

        next_mult = self.tax_mult
        if self.nat_rng.random() < 0.10:
            next_mult = max(0.65, min(1.45, next_mult + self.nat_rng.choice([-0.22, +0.22])))

        self._pending_policy = {
            "announced_fed_rate_pct": round(next_fed * 100.0, 2) if self.monetary_regime == "fixed_rate" else round(next_fed * 100.0, 4),
            "announced_tax_mult": round(next_mult, 3),
            "top_bracket_4_pct": round(min(90.0, 38.0 * next_mult), 2),
        }
        return self._pending_policy

    def _settle_estate_sfc(self, dec: CitizenV5) -> None:
        dec.alive = False
        dec.employed_at = None
        dec.job_tenure_qtrs = 0
        for c_sub in self.citizens.values():
            if c_sub.alive and getattr(c_sub, "living_with_parent_id", None) == dec.hid:
                c_sub.living_with_parent_id = None

        # Settle debts using cash first, redeeming T-bills / selling corporate bonds only as needed
        tot_debt = (-self.ledger.get(dec.hid, "loan_liab")) + (-self.ledger.get(dec.hid, "mortgage_liab"))
        cash = self.ledger.get(dec.hid, "deposit")
        if tot_debt > cash:
            dec_tb = self.ledger.get(dec.hid, "tbills")
            if dec_tb > 0:
                self._redeem_citizen_tbills(dec.hid, min(dec_tb, tot_debt - cash))
                cash = self.ledger.get(dec.hid, "deposit")
        if tot_debt > cash:
            dec_cb = self.ledger.get(dec.hid, "corp_bonds")
            if dec_cb > 0:
                self._liquidate_citizen_corp_bonds(dec.hid, min(dec_cb, tot_debt - cash))
                cash = self.ledger.get(dec.hid, "deposit")

        spec_lb = getattr(dec, "spec_loan_bank", None)
        cross_loan_bank = (
            spec_lb if (spec_lb is not None and spec_lb in self.banks and spec_lb != dec.bank) else None
        )
        for acct_asset, acct_liab in (("loans", "loan_liab"), ("mortgages", "mortgage_liab")):
            debt = -self.ledger.get(dec.hid, acct_liab)
            cred_bank = cross_loan_bank if (acct_liab == "loan_liab" and cross_loan_bank is not None) else dec.bank
            repay = min(cash, debt)
            if repay > 0:
                if cred_bank == dec.bank:
                    self.ledger.post([
                        (dec.hid, "deposit", -repay), (dec.bank, "deposit_liab", +repay),
                        (dec.bank, acct_asset, -repay), (dec.hid, acct_liab, +repay),
                    ])
                else:
                    self._settle_reserves(dec.bank, repay)
                    self.ledger.post([
                        (dec.hid, "deposit", -repay), (dec.bank, "deposit_liab", +repay),
                        *self._post_interbank_reserve_legs(dec.bank, cred_bank, repay),
                        (cred_bank, acct_asset, -repay), (dec.hid, acct_liab, +repay),
                    ])
                cash -= repay
                debt -= repay
            if debt > 0:
                if hasattr(self, "_write_off_bank_claim"):
                    self._write_off_bank_claim(cred_bank, dec.hid, acct_asset, acct_liab, debt)
                else:
                    self.ledger.post([
                        (cred_bank, acct_asset, -debt), (dec.hid, acct_liab, +debt),
                        (cred_bank, "bank_equity", +debt), ("Shareholders", "bank_equity_asset", -debt),
                    ])

        # Determine heirs: ALL living adult children, or if childless, 2 younger living citizens chosen uniformly at random
        heirs = [c for c in self.citizens.values() if c.alive and c.hid != dec.hid and c.parent_id == dec.hid]
        if not heirs:
            younger = [c for c in self.citizens.values() if c.alive and c.hid != dec.hid and c.age_qtrs < dec.age_qtrs]
            pool_h = younger if younger else [c for c in self.citizens.values() if c.alive and c.hid != dec.hid]
            if pool_h:
                heirs = self.rng.sample(pool_h, min(2, len(pool_h)))

        if heirs:
            self.rng.shuffle(heirs)
            n_heirs = len(heirs)
            # 15% estate tax on cash above $1,000
            cash = self.ledger.get(dec.hid, "deposit")
            if cash > 1_000_00:
                cash -= self._collect_tax(dec.hid, int((cash - 1_000_00) * 0.15))
            if cash > 0:
                q_cash, rem_c = divmod(cash, n_heirs)
                for idx_h, h in enumerate(heirs):
                    sh = q_cash + (1 if idx_h < rem_c else 0)
                    if sh > 0:
                        self._transfer(dec.hid, dec.bank, h.hid, h.bank, sh)

            # Transfer remaining T-bills evenly across heirs
            rem_tb = self.ledger.get(dec.hid, "tbills")
            if rem_tb > 0:
                q_tb, r_tb = divmod(rem_tb, n_heirs)
                tb_legs: List[Tuple[str, str, int]] = [(dec.hid, "tbills", -rem_tb)]
                for idx_h, h in enumerate(heirs):
                    sh = q_tb + (1 if idx_h < r_tb else 0)
                    if sh > 0:
                        tb_legs.append((h.hid, "tbills", +sh))
                self.ledger.post(tb_legs)

            # Transfer remaining corporate bonds evenly across heirs
            rem_cb = self.ledger.get(dec.hid, "corp_bonds")
            if rem_cb > 0:
                q_cb, r_cb = divmod(rem_cb, n_heirs)
                cb_legs: List[Tuple[str, str, int]] = [(dec.hid, "corp_bonds", -rem_cb)]
                for idx_h, h in enumerate(heirs):
                    sh = q_cb + (1 if idx_h < r_cb else 0)
                    if sh > 0:
                        cb_legs.append((h.hid, "corp_bonds", +sh))
                self.ledger.post(cb_legs)

            # Distribute intact whole homes one-by-one to heirs in order of fewest homes owned
            bequeathed_homes = (
                ([dec.housing_stock] if dec.housing_stock >= 0.20 else [])
                + [h_u for h_u in dec.extra_whole_homes if h_u >= 0.20]
            )
            bequeathed_homes.sort(reverse=True)
            for bh in bequeathed_homes:
                chosen_h = min(
                    heirs,
                    key=lambda x: ((1 if x.housing_stock >= 0.20 else 0) + len(x.extra_whole_homes), x.housing_stock),
                )
                if chosen_h.housing_stock < 0.20:
                    chosen_h.housing_stock = bh
                else:
                    chosen_h.extra_whole_homes.append(bh)
            if 0.0 < dec.housing_stock < 0.20:
                low_h = min(heirs, key=lambda x: x.housing_stock)
                low_h.housing_stock += dec.housing_stock

            # Divide land parcels, rental housing, luxury goods, equity_shares, gold coins, food pantries & minor dependents evenly
            each_land = dec.land_parcels / n_heirs
            each_rental = getattr(dec, "rental_housing_stock", 0.0) / n_heirs
            each_lux = dec.luxury_goods_stock / n_heirs
            each_eq = dec.equity_shares / n_heirs
            each_gold = getattr(dec, "gold_coin_oz", 0.0) / n_heirs
            each_pp = getattr(dec, "pantry_perish", 0.0) / n_heirs
            each_ps = getattr(dec, "pantry_staple", 0.0) / n_heirs
            for h in heirs:
                h.land_parcels += each_land
                h.rental_housing_stock = getattr(h, "rental_housing_stock", 0.0) + each_rental
                h.luxury_goods_stock += each_lux
                h.equity_shares += each_eq
                if each_gold > 0.0:
                    h.gold_coin_oz = getattr(h, "gold_coin_oz", 0.0) + each_gold
                h.pantry_perish = getattr(h, "pantry_perish", 0.0) + each_pp
                h.pantry_staple = getattr(h, "pantry_staple", 0.0) + each_ps
                h.is_landlord = (h.land_parcels > 0.01 or h.rental_housing_stock > 0.25)
            for idx_k, kid_age in enumerate(dec.dependents_qtrs):
                heirs[idx_k % n_heirs].dependents_qtrs.append(kid_age)
        else:
            # Extinction fallback: sweep remaining financial balances cleanly
            rem_tb = self.ledger.get(dec.hid, "tbills")
            if rem_tb > 0:
                if self.market_clearing_treasury and (not self.fed_backstop):
                    self.ledger.post([(dec.hid, "tbills", -rem_tb), ("Treasury", "tbill_liab", +rem_tb)])
                else:
                    self._redeem_citizen_tbills(dec.hid, rem_tb)
            rem_cb = self.ledger.get(dec.hid, "corp_bonds")
            if rem_cb > 0:
                firms_cb = [
                    (f.fid, -self.ledger.get(f.fid, "corp_bond_liab"))
                    for f in self.firms.values()
                    if self.ledger.get(f.fid, "corp_bond_liab") < 0
                ]
                caps_f = {fid: amt for fid, amt in firms_cb}
                sh_f = self._pro_rata_shares(rem_cb, [(fid, float(amt)) for fid, amt in firms_cb], caps=caps_f)
                if sh_f:
                    legs_ext: List[Tuple[str, str, int]] = [(dec.hid, "corp_bonds", -sum(a for _, a in sh_f))]
                    for fid, a in sh_f:
                        legs_ext.append((fid, "corp_bond_liab", +a))
                    self.ledger.post(legs_ext)
            rem_cash = self.ledger.get(dec.hid, "deposit")
            if rem_cash > 0:
                self._collect_tax(dec.hid, rem_cash)
            if getattr(dec, "gold_coin_oz", 0.0) > 0.0:
                self.fed_gold_oz += dec.gold_coin_oz

        dec.housing_stock = 0.0
        dec.extra_whole_homes.clear()
        dec.rental_housing_stock = 0.0
        dec.listed_dom_qtrs = 0
        dec.listed_ask_unit_cents = 0
        dec.luxury_goods_stock = 0.0
        dec.pantry_perish = 0.0
        dec.pantry_staple = 0.0
        dec.land_parcels = 0.0
        dec.equity_shares = 0.0
        dec.gold_coin_oz = 0.0
        dec.is_landlord = False
        dec.last_gross_cents = 0
        dec.vice_habit = 0.0
        dec.last_vice_goods_u = 0.0
        dec.last_vice_serv_buy_u = 0.0
        dec.last_vice_goods_prov_u = 0.0
        dec.last_vice_serv_prov_u = 0.0
        dec.last_heirloom_u = 0.0
        dec.spec_unsec_debt_cents = 0
        dec.spec_unsec_rate = 0.0
        dec.spec_unsec_missed_q = 0
        dec.spec_pawn_debt_cents = 0
        dec.spec_pawn_rate = 0.0
        dec.spec_pawn_missed_q = 0
        dec.spec_loan_bank = None
        dec.repayment_track = None
        dec.criminal_record = 0.0
        dec.formal_wage_paid_q = 0
        dec.dependents_qtrs.clear()

    def _graduate_child(self, parent: CitizenV5, school_quality: float) -> CitizenV5:
        hid = f"H{self.next_hid_seq}"
        self.next_hid_seq += 1
        bank = self.banks[self.next_hid_seq % max(1, len(self.banks))]
        lit = min(0.99, 0.35 + 0.45 * school_quality + 0.20 * parent.literacy)
        child = CitizenV5(
            hid=hid, bank=bank, age_qtrs=72, parent_id=parent.hid, literacy=round(lit, 2),
            housing_stock=0.45, last_net_cents=160_00,
            vice_habit=0.0,
            vice_taste=round(self.rng.betavariate(1.75, 3.25), 4),
        )
        self.citizens[hid] = child
        gift = int(self.ledger.get(parent.hid, "deposit") * 0.14)
        if gift > 0:
            self._transfer(parent.hid, parent.bank, child.hid, child.bank, gift)
        return child

    def validate_sfc(self) -> None:
        assert sum(self.ledger.balances.values()) == 0, "Global SFC net-zero violation!"
