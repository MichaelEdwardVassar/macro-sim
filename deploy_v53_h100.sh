#!/usr/bin/env bash
# ==============================================================================
# deploy_v53_h100.sh
# Single-file self-extracting cloud GPU deployment bundle for:
#   AB-SFC v5.3+ Closed-Economy Simulator + Magistral-24B 3-Stage RLVR Pipeline
# ==============================================================================
set -euo pipefail

MODE="${1:-full_gpu}"
echo "[Deploy] Unpacking 15 verified AB-SFC v5.3+ project files into $(pwd)..."

cat > requirements.txt <<'__EOF_AB_SFC_V53_PAYLOAD__'
vllm==0.34.0
mistral-common==1.9.1
bitsandbytes==0.50.2
peft==0.18.1
accelerate==1.16.0
trl==1.19.0
transformers==5.5.4
tokenizers==0.22.2
datasets==4.5.0
safetensors==0.5.3
unsloth==2026.12.3
unsloth_zoo==2026.12.2
huggingface_hub==0.36.0
hf_transfer==0.1.9
numpy==2.2.6
scipy==1.16.2
psutil==7.0.0
packaging==25.0
protobuf==5.29.4
sentencepiece==0.2.1
tqdm==4.67.1
__EOF_AB_SFC_V53_PAYLOAD__

cat > DECISION_RULES.md <<'__EOF_AB_SFC_V53_PAYLOAD__'
# AB-SFC v5.3+: Citizen, Landlord, Business & Bank Decision Rules

Every quarter in `MacroEconomyV53`, money moves strictly through zero-sum integer-cent double-entry ledger transactions (`NetSum = 0 cents`, verified across 9 bilateral balance-sheet pairs, deceased estates, and liquidated firms). Below are the plain-English behavioral rules each agent follows.

---

## 1. Citizens (Households)

### A. Working, Wage-Sensitive CES Leisure, Job-Switching & Upskilling
- **Taking a job:** Unemployed healthy adults (`health >= 0.45`) fill open public-sector (`GOV_POLICE`, `GOV_EDU`) slots first, then match into private-sector openings for their skill guild (`UNSKILLED`, `TRADES`, `ENG`, `MEDICAL`, `WHITE_COLLAR`). Guild workers unemployed for `>= 2` quarters accept fallback `UNSKILLED` jobs rather than staying idle on unemployment benefits.
- **Wage-sensitive CES labor–leisure choice (`work_hours_frac`, $\sigma_L = 1.45$):** Anyone saving for a first home, apprenticing, or carrying substantial mortgage debt (`> 35%` LTV) works `100%` full-time. Once a homeowner is securely housed with low debt, comfortable cash runway (`> 3.2` quarters), and near **luxury goods + luxury housing saturation**, they trade off leisure against their **own real after-tax marginal wage** via an unclamped power-law CES substitution response (`work_hours_frac = 1 / (1 + leisure_demand)`): wealth/saturation and high marginal tax rates pull hours down, whereas surging real guild wages pull hours back toward full-time.
- **Being poached or quitting:** Workers require a savings-gated raise (`>= 15%` floor when cash-rich, rising sharply when living paycheck-to-paycheck) before switching firms. They only quit voluntarily without an offer lined up if guild market wages sit well above their current pay *and* they hold at least 2 quarters of living expenses.
- **Employment-adjusted guild apprenticeships:** Young unskilled adults (ages 18–37) with sufficient literacy, health, and cash runway enter self-funded apprenticeships (4 quarters for `TRADES` / `WHITE_COLLAR`; 8 quarters for `ENG` / `MEDICAL`) when **employment-weighted** skilled wages pay a large enough premium over unskilled wages. Skilled workers who spend `> 4` quarters outside their guild experience gradual skill obsolescence as R&D advances the frontier.
- **Retirement & safety net:** Citizens retire at age 65 (`260` quarters) on a government pension; unemployed working-age non-landlords receive a modest subsistence unemployment transfer.

### B. Stone–Geary Minimum Subsistence, Rent-vs.-Buy Arbitrage & Simultaneous CES Allocation
1. **Taxes, Debt-Free Bank Shopping & Mortgage Servicing:**
   - Citizens pay progressive 4-bracket income taxes, then quarterly mortgage interest + principal (`1/80th` for owner-occupiers; `1/120th` for Buy-To-Let landlords, redeeming T-bills first if cash runs short). If an unemployed owner-occupier or over-leveraged BTL landlord defaults underwater, the bank forecloses, auctions the seized property (`REO`) to a liquid buyer (recording the distressed clearing price on the housing tape), and writes off unpaid debt against bank equity.
   - Debt-free citizens, graduates, and borrowers shop competitively between `BankA` and `BankB` via **noisy logit bank choice** over interest rates and Basel `CAR`, settling deposit transfers dollar-for-dollar in central-bank reserves.
2. **Order-Book Whole-Home Resales, Rent-vs.-Buy User-Cost Check & Luxury Housing:**
   - **Individual seller ask prices & quarters-on-market (`DOM`) markdowns (Zero Artificial Price Floors):** Every intact whole-home listing (`extra` inherited/trade-up homes, empty-nester `primary_downsize` homes, and distressed landlord `btl_deleverage` fire-sales) carries an individual seller reservation ask price and persistent `dom_qtrs`, marking down `-3.2%/qtr` (`-5.5%` to `-6.5%/qtr` when cash-distressed) with **no hardcoded dollar floor or ceiling** until a real buyer clears the listing. The aggregate `house_price` index emerges directly from cleared transaction `VWAP` and unsold order-book ask pressure.
   - **Empty-nester choices:** Empty-nesters with excess housing either **(a) rent out spare rooms / an ADU wing** while staying put, OR **(b) list their entire large home** on the order book, pay off any mortgage at closing, and downsize into a cheaper `~1.0u` home or rental.
   - **3-stage entry ladder + Rent-vs.-Buy user-cost arbitrage:** Non-owners either **(1) co-reside rent-free with parents** (ages 18–26, if space allows), **(2) rent**, or **(3) buy an indivisible `>= 1.0`-unit starter home** once they pass both the bank's **20%-down + 40%-DTI** underwriting *and* a **Rent-vs.-Buy user-cost check** (comparing mortgage user cost + net maintenance minus 8Q AR(1) expected appreciation—adjusted for **HANK forward-guidance rate-lock urgency** when rate hikes are announced—against market rent × ownership security value).
   - **Luxury housing upgrades:** As wealth grows, desired home size/quality saturates upward toward **luxury estates (`~2.0u–3.2u`)** via whole-home trade-ups or custom `CONSTRUCTION` expansions.
3. **Simultaneous Closed-Form Stone–Geary / CES Supernumerary Allocation ($\sigma = 1.55$):**
   - Households first cover biological survival subsistence ($\sum p_k \bar{c}_k$ for survival `FOOD`, `ENERGY`, basic `TEXTILES`, shelter rent, and acute `MEDICINE`) using **noisy Plackett–Luce / Gumbel-Max logit supplier choice** across stocked firms.
   - All remaining quarterly spendable supernumerary resources (net disposable income above subsistence + `16%` quarterly wealth effect above precautionary buffers) are allocated **simultaneously in closed form** using price-weighted marginal utilities ($w_i \tilde{p}_i^{1-\sigma}$) across:
     1. Above-subsistence comfort **`FOOD`**, **`ENERGY`**, and **`TEXTILES`**;
     2. **Second-hand durable luxury goods** (`65%` price) vs. **brand-new `LUXURY` factory goods** (`4.5%/qtr` depreciation, saturating smoothly at `4.20 × family_eq`);
     3. **Experiential `LUXURY` hospitality** vs. **`FINANCE_BIZ` personal/concierge services** (competing directly on relative sector prices); and
     4. **Target liquid savings**, whose marginal weight scales continuously with real forward interest rates, actual progress toward a 20% home down payment (replacing flat heuristic cuts), **8-quarter policy-regime volatility**, and **HANK forward-guidance** tax/rate expectations.

### C. Luxury-Driven Fertility, Crime/Policing Exposure & Whole-Property Estates
- **Fertility tied to luxury consumption:** Independent prime-age adults (ages 20–43, `< 3` children, well-nourished) have children along a saturating curve driven by realized discretionary luxury experience per family-equivalent (durable luxury service flow + luxury services + spacious housing).
- **Endogenous Crime Checked by Policing (`GOV_POLICE`):** Acute economic deprivation triggers cash/till theft, durable luxury fencing (`60%` stolen / `40%` destroyed), and residential/commercial capital vandalism, suppressed exponentially by police per capita.
- **Constant-Exponential Gompertz–Makeham Mortality & Estates:** Adult mortality follows an **unclamped continuous exponential hazard** across all adult ages $\ge 18$: $h_q(\text{age}) = 0.00010 + 0.000045 \cdot e^{0.086 (\text{age} - 18)} + 0.05 s_{\text{ill}}^2 + 0.12 \max(0, 0.60 - \text{nutr})$, with $p_{\text{die}} = 1 - e^{-h_q} \in (0, 1)$ (no flat young-adult floor and no age-99 cap). Upon death, household T-bills are redeemed, debts settled (or written off directly against bank equity), a 15% estate tax collected above \$1,000, and cash, luxury goods, land parcels, and intact whole homes transferred to an heir.

---

## 2. Leveraged Buy-To-Let (BTL) Landlords & Marginal Land Expansion
- **Income & Unclamped Vacancy-Driven Rent Setting:** Collect Ricardian agricultural land rents (30% on the leased share of farm acreage), tenant rents, corporate/bank dividends, and T-bill coupons. Market rent rises (`+3.0%/qtr`) when vacancy `< 7%` and falls (`-2.5%/qtr`) when vacancy `> 14%`, with **no artificial dollar rent floor or wage-fraction rent ceiling**.
- **Expansion of Cultivation onto Marginal Land (`cultivated_land`):** Beyond the initial `1,000` prime valley parcels, profitable `FOOD` farms (`f.land_owned`) and liquid landlords (`ll.land_parcels`) expand total cultivated acreage onto progressively more marginal terrain ($q_{\text{marg}}(L) = (1000 / L)^{0.45}$) whenever capitalized marginal parcel value exceeds real B2B land-clearing costs (`60%` `CONSTRUCTION` earthworks/drainage + `40%` `MACHINERY` clearing work). If marginal land becomes unprofitable ($< 55\%$ of clearing cost), excess upland parcels above `1,000` gradually rewild.
- **Leveraged BTL Mortgages, Fire-Sales & Bond Disintermediation:** Landlords form **8-quarter AR(1) extrapolative house-price expectations** and acquire whole homes using **leveraged Buy-To-Let mortgages** (up to `70%` LTV, `>= 30%` cash down, **Interest Coverage Ratio `ICR >= 1.25`**, `+40 bps` BTL spread). When rate spikes invert leverage carry or squeeze `ICR`, leveraged BTL landlords list `1.0u` properties at fire-sale asks (`btl_deleverage`) or suffer BTL REO foreclosure. Whenever sovereign T-bill yields exceed bank deposit rates by `> 120 bps`, liquid households and landlords shift deposits into T-bills (buying from the Fed or on the secondary market from banks at mark-to-market bond prices).

---

## 3. Mortal Businesses, Creative Destruction & Logit Competition (9 Sectors)
- **Mortal Firms (Bankruptcy Liquidation + Private-Equity Entrant Spawn):** Zombies are never propped up by partial debt forgiveness. Chronically illiquid or insolvent firms (`age >= 3` quarters) undergo **full SFC bankruptcy liquidation**: workers are released, remaining cash pays down loans, salvageable capital/inventory is auctioned to solvent peer firms, residual bad debt is written off against bank equity (with FDIC backstop), and the firm is removed with `\$0.00` orphan balances. Wealthy households/landlords capitalize **new startup entrants (`F180+`)** via zero-sum venture equity transfers (plus optional bank seed credit and B2B `MACHINERY` purchases) into high-ROI sectors near the public/imitated R&D frontier whenever sector `ROI` clears the risk-free T-bill hurdle.
- **Noisy Logit Market & Bank Competition:** All B2C, B2B (`ENERGY`, `RAW_MAT`, `FINANCE_BIZ`, `MACHINERY`), and B2G procurement uses **imperfect-information logit supplier choice** rather than `$0.01` winner-take-all sorting, and debt-free firms switch commercial banks via **logit bank choice**.
- **8-Quarter Rolling AR(1) Demand Learning:** Each firm forecasts demand from its trailing **8-quarter** B2C/B2B/B2G sales history via **Hommes–Zhu / Poledna sample-autocorrelation AR(1) learning**.
- **Two-Pass Full-Revenue Accrual ROI, Farm CapEx & Decoupled R&D (Steps 8A & 8B):**
  - **Step 8A (Before Profit/ROI):** Profitable firms execute physical CapEx across **both `MACHINERY` and `CONSTRUCTION`** (`FOOD` farms invest `55%` in tractors/harvesters and `45%` in irrigation/greenhouses/barns with `0.27` capital elasticity; non-farm sectors invest `75%` `MACHINERY` / `25%` `CONSTRUCTION`), clear marginal farmland when profitable, and execute **decoupled R&D** (`50%` skilled researcher labor bonuses + `50%` `FINANCE_BIZ` technical/research services—**zero dependency on physical `MACHINERY` inventory**).
  - **Step 8B (Unclamped Accrual Accounting & Pricing):** Only *after* `MACHINERY`, `CONSTRUCTION`, and `FINANCE_BIZ` record 100% of current-quarter CapEx, land-clearing, and R&D revenues do firms compute net operating profit (`revenue - wages - B2B_inputs - leased_land_rent - loan_interest - replacement_depreciation`) and **unclamped `expected_roi`**. Goods prices and wages adjust freely without artificial dollar floors or ceilings, allowing R&D productivity gains to lower real prices indefinitely.

---

## 4. Profit-Seeking Banks, Bank Failures, Costly FDIC Resolution & Fiscal/Monetary Policy
- **Profit-Seeking Commercial Banks (`BankA`, `BankB`):** Price loans to cover policy rate + realized default-loss EMA markup + quarterly risk-based FDIC assessment pass-through + Basel CAR scarcity spread; refuse new loans to illiquid or chronic negative-ROI (`< -10%`) zombie firms; pay competitive deposit interest to both households and corporate accounts; and hold multi-year sovereign bonds (`9%/qtr` rollover) and mortgages (`10%/qtr` rollover). When rate spikes trigger depositor flight into T-bills or reserve shortfalls, forced bond sales realize secondary-market mark-to-market duration losses directly against bank equity.
- **True Bank Failures & 4-Tier Costly FDIC Resolution (`CAR < 3.0%`):** Moderate loan/MTM losses are absorbed strictly by bank shareholder equity with zero bailout. If losses push a bank below `3.0%` CAR (or negative equity), the bank **fails**, enters **8-quarter FDIC receivership** (dividend freeze, +150 bps funding penalty, tighter LTV caps, borrower/depositor flight), and is resolved through a strict 4-tier zero-sum waterfall: **(1)** existing equity wipeout + holding-company landlord clawback levy (`<= 20%` of gap), **(2)** **uninsured-depositor bail-in haircut** (`<= 18%` on deposits above the \$12,000 FDIC cap), **(3)** drawdown of the industry-funded `"FDIC"` Deposit Insurance Fund, and **(4)** emergency Treasury bridge credit booked to `fdic_deficit_cents`, which hikes quarterly FDIC assessments (`+48 bps/yr`) across all banks and freezes bank dividends until Treasury is reimbursed dollar-for-dollar.
- **Functional Government (`GOV_POLICE` & `GOV_EDU`), Multi-Firm B2G & Coupon T-Bills:** Scales public policing, education, and logit-allocated multi-firm B2G procurement (`CONSTRUCTION` public infrastructure, epidemic-shielding `MEDICINE`, and `ENERGY`) with `tax_mult` and `gov_spend_mult`, while paying quarterly coupons (`0.92 × policy_rate / 4`) on sovereign T-bills.
- **8-Quarter AR(1) Inflation Learning & HANK Forward Guidance:** Macro inflation and housing capital-gain expectations use **8-quarter sample-autocorrelation AR(1) learning**, and micro-agents react immediately to `announce_next_policy()` and `set_forward_guidance()` pre-announcements before future regime shifts hit.
__EOF_AB_SFC_V53_PAYLOAD__

cat > clean_sfc_v5_0.py <<'__EOF_AB_SFC_V53_PAYLOAD__'
"""
clean_sfc_v5_0.py
Closed-Economy Benchmark AB-SFC v5.0 Simulator (stdlib only).
Exposes modular underwriting, FDIC-check, and self-tooling hooks for v5.1/v5.2/v5.3.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Dict, List, Tuple
import math
import random

SECTORS = (
    "FOOD", "RAW_MAT", "ENERGY", "CONSTRUCTION", "MACHINERY",
    "TEXTILES", "LUXURY", "MEDICINE", "FINANCE_BIZ"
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

SECTOR_PROD_SCALE: Dict[str, float] = {
    "FOOD": 5.40,
    "RAW_MAT": 2.65,
    "ENERGY": 12.50,
    "CONSTRUCTION": 0.44,
    "MACHINERY": 2.35,
    "TEXTILES": 1.85,
    "LUXURY": 2.15,
    "MEDICINE": 2.40,
    "FINANCE_BIZ": 2.20,
}

DEPR_HOUSING = 0.0125
DEPR_STRUCT = 0.0125
DEPR_MACH = 0.0400
DEPR_INFRA = 0.0200
DEPR_WARDROBE = 0.0800
DEPR_LUXURY = 0.0450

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
                bal[key] = bal.get(key, 0) + delta
        return self.tx_seq


@dataclass
class CitizenV5:
    hid: str
    bank: str
    age_qtrs: int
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
    alive: bool = True
    employed_at: str | None = None
    job_tenure_qtrs: int = 0
    last_gross_cents: int = 0
    last_net_cents: int = 0
    listed_dom_qtrs: int = 0
    listed_ask_unit_cents: int = 0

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
    age_qtrs: int = 12
    demand_history: List[float] = field(default_factory=list)
    workers: List[str] = field(default_factory=list)
    intra_know: Dict[str, float] = field(default_factory=lambda: {s: 0.0 for s in SECTORS})
    cross_know: Dict[str, float] = field(default_factory=lambda: {s: 0.0 for s in SECTORS})

    def tfp(self, sector: str | None = None) -> float:
        s = sector or self.sector
        return 1.0 + self.intra_know[s] + self.cross_know[s]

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
        self.machinery *= 0.40
        self.structures *= 0.85
        self.inventory = 0.4 if new_sec == "CONSTRUCTION" else 2.0
        self.expected_demand = 1.2 if new_sec == "CONSTRUCTION" else 8.0
        self.demand_history.clear()
        self.last_rd_intensity = 0.0
        self.intra_know[new_sec] = max(self.intra_know[new_sec], pub_intra[new_sec] * 0.5)
        self.cross_know[new_sec] = max(self.cross_know[new_sec], pub_cross[new_sec] * 0.5)


class ClosedMacroEconomyV50:
    TOTAL_LAND = 1000.0

    def __init__(self, world_seed: int = 42, nat_seed: int = 90042) -> None:
        self.rng = random.Random(world_seed)
        self.nat_rng = random.Random(nat_seed)
        self.ledger = Ledger()
        self.quarter = 0
        self.cultivated_land: float = self.TOTAL_LAND

        self.policy_rate = round(self.nat_rng.uniform(0.025, 0.075), 4)
        self.tax_mult = round(self.nat_rng.uniform(0.80, 1.25), 3)
        self.gov_spend_mult: float = 1.0
        self.public_infra = self.rng.uniform(480.0, 560.0)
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

        self.banks = ["BankA", "BankB"]
        init_tb_y = max(0.01, self.policy_rate * 0.90)
        self.bank_bond_yield: Dict[str, float] = {b: init_tb_y for b in self.banks}
        self.bank_mort_yield: Dict[str, float] = {b: self.policy_rate + 0.020 for b in self.banks}
        self.bank_loss_ema: Dict[str, float] = {b: 0.0025 for b in self.banks}
        self.bank_q_losses_cents: Dict[str, int] = {b: 0 for b in self.banks}
        self.bank_failures_total: Dict[str, int] = {b: 0 for b in self.banks}
        self.bank_receivership_qtrs: Dict[str, int] = {b: 0 for b in self.banks}
        self.fdic_deficit_cents: int = 0
        self.last_fdic_assessments_cents: int = 0
        self.last_bail_in_cents: int = 0
        self.last_shareholder_levy_cents: int = 0
        self.last_bank_failures: int = 0
        self._failed_banks_this_q: set[str] = set()
        self.citizens: Dict[str, CitizenV5] = {}
        self.next_hid_seq = 0
        self.firms: Dict[str, FirmV5] = {}
        self.next_fid_seq = 0
        self.history: List[Dict[str, Any]] = []
        self._pending_policy: Dict[str, float] | None = None
        self._forward_guidance_policy: Dict[str, float] | None = None

        self._bootstrap()

    def _bootstrap(self) -> None:
        eq_buf = self.rng.randint(64_000_00, 82_000_00)
        for b in self.banks:
            self.ledger.post([
                (b, "reserves", +700_000_00), ("Fed", "reserve_liab", -700_000_00),
                ("Fed", "tbills", +700_000_00), ("Treasury", "tbill_liab", -700_000_00),
                ("Treasury", "tsa_fed", +eq_buf), ("Fed", "tsa_liab", -eq_buf),
            ])
            self.ledger.post([
                ("Treasury", "tsa_fed", -eq_buf), ("Fed", "tsa_liab", +eq_buf),
                (b, "reserves", +eq_buf), ("Fed", "reserve_liab", -eq_buf),
                (b, "bank_equity", -eq_buf), ("Shareholders", "bank_equity_asset", +eq_buf),
            ])

        guild_quotas = [("MEDICAL", 28), ("ENG", 42), ("TRADES", 55), ("WHITE_COLLAR", 25)]
        assigned: List[str] = []
        for g_name, cnt in guild_quotas:
            assigned.extend([g_name] * cnt)
        while len(assigned) < 1000:
            assigned.append("UNSKILLED")
        self.rng.shuffle(assigned)

        for i in range(1000):
            hid = f"H{self.next_hid_seq}"
            self.next_hid_seq += 1
            bank = self.banks[i % 2]
            age_q = self.rng.randint(260, 320) if i >= 830 else self.rng.randint(72, 252)
            is_ll = i < 50
            parcels = 20.0 if is_ll else 0.0
            g = "UNSKILLED" if is_ll else assigned[i]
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
            c = CitizenV5(
                hid=hid, bank=bank, age_qtrs=age_q, is_landlord=is_ll,
                land_parcels=parcels, housing_stock=init_house,
                luxury_goods_stock=init_lux,
                literacy=self.rng.uniform(0.60, 0.95), guild=g, dependents_qtrs=kids,
                last_net_cents=180_00,
            )
            self.citizens[hid] = c
            if 72 <= age_q <= 140 and not is_ll:
                self._create_mortgage(bank, hid, 1_100_00)
            else:
                self._create_loan(bank, hid, 350_00)

        base_counts = {
            "FOOD": 34, "RAW_MAT": 16, "ENERGY": 18, "CONSTRUCTION": 22,
            "MACHINERY": 20, "TEXTILES": 22, "LUXURY": 18, "MEDICINE": 16, "FINANCE_BIZ": 14,
        }
        fid_idx = 0
        for sec, cnt in base_counts.items():
            for _ in range(cnt):
                fid = f"F{fid_idx}"
                fid_idx += 1
                bank = self.banks[fid_idx % 2]
                init_p = SECTOR_INIT_PRICE_CENTS[sec]
                init_inv = 35.0 if sec == "FOOD" else (0.8 if sec == "CONSTRUCTION" else 6.0)
                self.firms[fid] = FirmV5(
                    fid=fid,
                    sector=sec,
                    bank=bank,
                    price_cents=init_p,
                    inventory=init_inv,
                    expected_demand=init_inv * 1.1,
                )
                self._create_loan(bank, fid, 5_500_00)
        self.next_fid_seq = fid_idx

        self.validate_sfc()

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

    def _create_loan(self, bank: str, borrower: str, cents: int) -> int:
        if cents <= 0:
            return 0
        self.ledger.post([
            (borrower, "deposit", +cents), (bank, "deposit_liab", -cents),
            (bank, "loans", +cents), (borrower, "loan_liab", -cents),
        ])
        return cents

    def _create_mortgage(self, bank: str, hid: str, cents: int) -> int:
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
        return eq / risk_assets

    def _fdic_assessment_rate_q(self, bank: str) -> float:
        car = max(0.0, self._bank_car(bank))
        risk_surcharge = 0.015 * max(0.0, 0.10 - car)
        deficit_surcharge = 0.0012 if self.fdic_deficit_cents > 0 else 0.0
        return 0.00030 + risk_surcharge + deficit_surcharge

    def _loan_rate(self, bank: str) -> float:
        car = self._bank_car(bank)
        loss_markup = 4.0 * self.bank_loss_ema.get(bank, 0.0025) * 1.35
        fdic_pass = 4.0 * self._fdic_assessment_rate_q(bank)
        cap_scarcity = 0.045 * max(0.0, 0.105 - car) / 0.025
        rec_pen = 0.015 if self.bank_receivership_qtrs.get(bank, 0) > 0 else 0.0
        return self.policy_rate + 0.018 + loss_markup + fdic_pass + cap_scarcity + rec_pen

    def _mortgage_rate(self, bank: str) -> float:
        return max(0.001, self._loan_rate(bank) - 0.004)

    def _deposit_rate(self, bank: str | None = None) -> float:
        base = max(0.0, 0.58 * self.policy_rate - 0.005)
        if bank is not None:
            dep_l = max(1_00, -self.ledger.get(bank, "deposit_liab"))
            res_r = self.ledger.get(bank, "reserves") / dep_l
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
            "top_bracket_4_pct": round(min(65.0, 38.0 * fg_mult), 2),
        }

    def _choose_bank_logit(self, beta_rate: float = 45.0, use_mortgage: bool = False) -> str:
        """Shift-invariant softmax bank choice preferring lower rates, stronger CAR, and non-receivership banks."""
        r_a = self._mortgage_rate("BankA") if use_mortgage else self._loan_rate("BankA")
        r_b = self._mortgage_rate("BankB") if use_mortgage else self._loan_rate("BankB")
        car_a = self._bank_car("BankA")
        car_b = self._bank_car("BankB")
        rec_a = -0.90 if self.bank_receivership_qtrs.get("BankA", 0) > 0 else 0.0
        rec_b = -0.90 if self.bank_receivership_qtrs.get("BankB", 0) > 0 else 0.0
        u_a = -beta_rate * r_a + 4.0 * car_a + rec_a
        u_b = -beta_rate * r_b + 4.0 * car_b + rec_b
        m_u = max(u_a, u_b)
        wa = math.exp(u_a - m_u)
        wb = math.exp(u_b - m_u)
        return "BankA" if (self.rng.random() * (wa + wb)) < wa else "BankB"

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
                (cur_bank, "reserves", -dep),
                (new_bank, "reserves", +dep),
            ])
        return new_bank

    def _liquidate_bank_tbills_mtm(self, needy: str, short: int) -> int:
        """Liquidates bank sovereign bond holdings to raise `short` reserves, realizing duration MTM losses if spot yield > coupon."""
        own_tb = self.ledger.get(needy, "tbills")
        if own_tb <= 0 or short <= 0:
            return 0
        spot_y = max(0.01, self.policy_rate * 0.90)
        coup_y = self.bank_bond_yield.get(needy, spot_y)
        # ~3.5-year effective bond portfolio duration: selling low-coupon bonds in a high-rate regime realizes MTM discount loss
        price_ratio = 1.0 / (1.0 + 3.5 * max(0.0, spot_y - coup_y))
        need_face = min(own_tb, int(math.ceil(short / max(0.35, price_ratio))))
        if need_face <= 0:
            return 0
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
        return cash_proceeds

    def _settle_reserves(self, needy: str, needed: int) -> None:
        have = self.ledger.get(needy, "reserves")
        if have >= needed:
            return
        short = needed - have
        # 1. Liquidate commercial bank bond holdings (at MTM secondary-market price!) before borrowing
        short -= self._liquidate_bank_tbills_mtm(needy, short)
        if short <= 0:
            return
        # 2. Interbank market
        other = "BankB" if needy == "BankA" else "BankA"
        excess = max(0, self.ledger.get(other, "reserves") - 80_000_00)
        ib = min(short, excess)
        if ib > 0:
            self.ledger.post([
                (other, "reserves", -ib), (needy, "reserves", +ib),
                (other, "ib_asset", +ib), (needy, "ib_liab", -ib),
            ])
            short -= ib
        # 3. Central Bank discount window
        if short > 0:
            self.ledger.post([
                ("Fed", "discount_loans", +short), (needy, "fed_borrowing", -short),
                (needy, "reserves", +short), ("Fed", "reserve_liab", -short),
            ])

    def _ensure_treasury_tsa(self, needed_cents: int) -> None:
        tsa = self.ledger.get("Treasury", "tsa_fed")
        if tsa < needed_cents:
            issue = needed_cents - tsa + 50_000_00
            self.ledger.post([
                ("Treasury", "tbill_liab", -issue), ("Fed", "tbills", +issue),
                ("Treasury", "tsa_fed", +issue), ("Fed", "tsa_liab", -issue),
            ])

    def _buy_citizen_tbills(self, hid: str, cents: int) -> int:
        if cents <= 0:
            return 0
        c = self.citizens[hid]
        dep = self.ledger.get(hid, "deposit")
        spend = min(cents, dep)
        if spend <= 0:
            return 0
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
            spot_y = max(0.01, self.policy_rate * 0.90)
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
        self.ledger.post([
            (hid, "tbills", -amt), ("Fed", "tbills", +amt),
            (c.bank, "reserves", +amt), ("Fed", "reserve_liab", -amt),
            (c.bank, "deposit_liab", -amt), (hid, "deposit", +amt),
        ])
        return amt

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
                (p_bank, "reserves", -cents), (r_bank, "reserves", +cents),
            ])
        return True

    def _gov_pay(self, payee: str, r_bank: str, cents: int) -> None:
        if cents <= 0:
            return
        self._ensure_treasury_tsa(cents)
        self.ledger.post([
            ("Treasury", "tsa_fed", -cents), ("Fed", "tsa_liab", +cents),
            (r_bank, "reserves", +cents), ("Fed", "reserve_liab", -cents),
            (r_bank, "deposit_liab", -cents), (payee, "deposit", +cents),
        ])

    def _collect_tax(self, hid: str, cents: int) -> int:
        avail = min(cents, max(0, self.ledger.get(hid, "deposit")))
        if avail <= 0:
            return 0
        b = self.citizens[hid].bank
        self._settle_reserves(b, avail)
        self.ledger.post([
            (hid, "deposit", -avail), (b, "deposit_liab", +avail),
            (b, "reserves", -avail), ("Fed", "reserve_liab", +avail),
            ("Fed", "tsa_liab", -avail), ("Treasury", "tsa_fed", +avail),
        ])
        return avail

    @staticmethod
    def progressive_tax(gross_cents: int, mult: float) -> int:
        brackets = [(150_00, 0.0), (350_00, 0.12 * mult), (750_00, 0.24 * mult), (10**12, 0.38 * mult)]
        tax, prev = 0.0, 0
        for cap, rate in brackets:
            if gross_cents <= prev:
                break
            tax += (min(gross_cents, cap) - prev) * min(0.65, rate)
            prev = cap
        return int(round(tax))

    def _record_within_firm_rd(self, f: FirmV5, rd_spend_cents: int, rd_unit_cost_cents: int) -> None:
        if rd_spend_cents <= 0:
            f.last_rd_intensity = 0.0
            return
        real_rd_units = rd_spend_cents / max(1, rd_unit_cost_cents)
        scale_norm = max(8.0, f.structures + f.machinery)
        f.last_rd_intensity = real_rd_units / scale_norm
        delta_rd = 0.018 * f.last_rd_intensity

        s = f.sector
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
        avg_r_loan = 0.5 * (self._loan_rate("BankA") + self._loan_rate("BankB"))
        cap_rate_land = max(0.015, avg_r_loan + 0.020 - 0.5 * self.expected_infl)
        target_land_p = max(1, int(round((4.0 * self.last_avg_rent_per_parcel_cents) / cap_rate_land)))
        self.land_price_cents = max(1, int(round(0.65 * self.land_price_cents + 0.35 * target_land_p)))

        cap_rate_house = max(0.020, (avg_r_loan - 0.004) + 0.050 - 0.5 * self.expected_infl)
        imputed_q_rent = max(1, int(round(p_const_cents * 0.065)))
        fin_house_val = max(1, int(round((4.0 * imputed_q_rent) / cap_rate_house)))
        replacement_cost = max(1, int(round(p_const_cents * 1.15)))
        target_house_p = max(1, int(round(0.45 * replacement_cost + 0.55 * fin_house_val)))
        self.house_price_cents = max(1, int(round(0.70 * self.house_price_cents + 0.30 * target_house_p)))

    def announce_next_policy(self) -> Dict[str, float]:
        if self._pending_policy is not None:
            return self._pending_policy
        shock = self.nat_rng.gauss(0.0, 0.0045)
        if self.nat_rng.random() < 0.10:
            shock += self.nat_rng.choice([-0.0275, +0.0325])
        next_fed = max(0.005, min(0.16, self.policy_rate + 0.12 * (0.045 - self.policy_rate) + shock))

        next_mult = self.tax_mult
        if self.nat_rng.random() < 0.10:
            next_mult = max(0.65, min(1.45, next_mult + self.nat_rng.choice([-0.22, +0.22])))

        self._pending_policy = {
            "announced_fed_rate_pct": round(next_fed * 100.0, 2),
            "announced_tax_mult": round(next_mult, 3),
            "top_bracket_4_pct": round(min(65.0, 38.0 * next_mult), 2),
        }
        return self._pending_policy

    def _settle_estate_sfc(self, dec: CitizenV5) -> None:
        dec.alive = False
        dec.employed_at = None
        dec_tb = self.ledger.get(dec.hid, "tbills")
        if dec_tb > 0:
            self._redeem_citizen_tbills(dec.hid, dec_tb)
        cash = self.ledger.get(dec.hid, "deposit")
        for acct_asset, acct_liab in (("loans", "loan_liab"), ("mortgages", "mortgage_liab")):
            debt = -self.ledger.get(dec.hid, acct_liab)
            repay = min(cash, debt)
            if repay > 0:
                self.ledger.post([
                    (dec.hid, "deposit", -repay), (dec.bank, "deposit_liab", +repay),
                    (dec.bank, acct_asset, -repay), (dec.hid, acct_liab, +repay),
                ])
                cash -= repay
                debt -= repay
            if debt > 0:
                self.ledger.post([
                    (dec.bank, acct_asset, -debt), (dec.hid, acct_liab, +debt),
                    (dec.bank, "bank_equity", +debt), ("Shareholders", "bank_equity_asset", -debt),
                ])

        survivors = [c for c in self.citizens.values() if c.alive and c.hid != dec.hid]
        if survivors:
            target_heir_age = max(152, dec.age_qtrs - 112)
            heir = min(
                survivors,
                key=lambda x: (not dec.is_landlord or not x.is_landlord, abs(x.age_qtrs - target_heir_age)),
            )
            if cash > 1_000_00:
                cash -= self._collect_tax(dec.hid, int((cash - 1_000_00) * 0.15))
            if cash > 0:
                self._transfer(dec.hid, dec.bank, heir.hid, heir.bank, cash)
            bequeathed_homes = (
                ([dec.housing_stock] if dec.housing_stock >= 0.20 else [])
                + [h for h in dec.extra_whole_homes if h >= 0.20]
            )
            if heir.housing_stock < 0.20 and bequeathed_homes:
                heir.housing_stock = bequeathed_homes.pop(0)
            elif dec.housing_stock > 0.0 and dec.housing_stock < 0.20 and heir.housing_stock < 0.20:
                heir.housing_stock += dec.housing_stock
            if bequeathed_homes:
                heir.extra_whole_homes.extend(bequeathed_homes)
            heir.luxury_goods_stock += dec.luxury_goods_stock
            heir.land_parcels += dec.land_parcels
            if dec.land_parcels > 0:
                heir.is_landlord = True
            heir.dependents_qtrs.extend(dec.dependents_qtrs)
        elif cash > 0:
            self._collect_tax(dec.hid, cash)
        dec.housing_stock = 0.0
        dec.extra_whole_homes.clear()
        dec.listed_dom_qtrs = 0
        dec.listed_ask_unit_cents = 0
        dec.luxury_goods_stock = 0.0
        dec.land_parcels = 0.0
        dec.dependents_qtrs.clear()

    def _graduate_child(self, parent: CitizenV5, school_quality: float) -> CitizenV5:
        hid = f"H{self.next_hid_seq}"
        self.next_hid_seq += 1
        bank = self.banks[self.next_hid_seq % 2]
        lit = min(0.99, 0.35 + 0.45 * school_quality + 0.20 * parent.literacy)
        child = CitizenV5(
            hid=hid, bank=bank, age_qtrs=72, literacy=round(lit, 2),
            housing_stock=0.45, last_net_cents=160_00,
        )
        self.citizens[hid] = child
        gift = int(self.ledger.get(parent.hid, "deposit") * 0.14)
        if gift > 0:
            self._transfer(parent.hid, parent.bank, child.hid, child.bank, gift)
        return child

    def validate_sfc(self) -> None:
        assert sum(self.ledger.balances.values()) == 0, "Global SFC net-zero violation!"
__EOF_AB_SFC_V53_PAYLOAD__

cat > clean_sfc_v5_2_patch.py <<'__EOF_AB_SFC_V53_PAYLOAD__'
"""
clean_sfc_v5_2_patch.py
Intermediate v5.2 layer providing savings-gated job switching (>=15% floor),
hybrid CONSTRUCTION crews, Option-A stock-out expansion, and pre-reset ENERGY pricing.
"""
from __future__ import annotations
from clean_sfc_v5_0 import SECTOR_GUILD, CitizenV5


class MacroEconomyV52Mixin:
    """Shared labor-mobility & wage-lookup helpers used by MacroEconomyV53."""

    def _worker_current_wage(self, c: CitizenV5) -> int:
        if c.employed_at is None or str(c.employed_at).startswith("GOV"):
            return 0
        f = self.firms[c.employed_at]
        if f.sector == "CONSTRUCTION":
            return f.guild_wage_cents if c.guild == "TRADES" else f.unskilled_wage_cents
        req_g = SECTOR_GUILD[f.sector]
        return f.unskilled_wage_cents if req_g == "UNSKILLED" else f.guild_wage_cents

    @staticmethod
    def _required_quit_gain(deposit_cents: int, natural_wage_cents: int) -> float:
        runway_qtrs = max(0.0, deposit_cents) / max(100, natural_wage_cents)
        return 0.15 + (0.70 / (1.0 + 0.65 * runway_qtrs))
__EOF_AB_SFC_V53_PAYLOAD__

cat > clean_sfc_v5_3.py <<'__EOF_AB_SFC_V53_PAYLOAD__'
"""
clean_sfc_v5_3.py
Canonical MacroEconomyV53 Engine:
  - Removes ex-nihilo 0.45 starter house in `_graduate_child()`.
  - Enforces >= 1.0-unit lumpy first-time homebuying with 20% cash down payment + 40% DTI.
  - Three-Stage Tenure Ladder: Parental Co-Residence -> Landlord Rental -> Owner-Occupier.
  - Cross-bank reserve-settled REO foreclosure sales + 9-pair bilateral SFC verification.
"""
from __future__ import annotations
from typing import Any, Dict, List, Tuple
import math

from clean_sfc_v5_0 import (
    SECTORS, GUILDS, SECTOR_GUILD, GUILD_HOME_SECTOR,
    SECTOR_INIT_PRICE_CENTS, SECTOR_PROD_SCALE,
    DEPR_HOUSING, DEPR_STRUCT, DEPR_MACH, DEPR_INFRA, DEPR_WARDROBE, DEPR_LUXURY,
    sac_ar1_forecast,
    CitizenV5, FirmV5, ClosedMacroEconomyV50,
)
from clean_sfc_v5_2_patch import MacroEconomyV52Mixin


class BaseHardenedSFC(ClosedMacroEconomyV50):
    """Costly bank failure resolution (shareholder wipeout, bail-in, FDIC fund & assessment surcharge) & SFC invariants."""

    FDIC_INSURANCE_CAP_CENTS = 12_000_00

    def _resolve_bank_if_failed(self, bank: str) -> int:
        risk_assets = max(
            1_00,
            self.ledger.get(bank, "loans") + int(0.50 * self.ledger.get(bank, "mortgages")),
        )
        bank_eq = -self.ledger.get(bank, "bank_equity")
        min_solvency_eq = int(0.030 * risk_assets)
        if bank_eq >= min_solvency_eq and bank_eq > 0:
            return 0

        # Bank has breached statutory solvency (CAR < 3.0% or negative equity) -> Bank Failure!
        if bank not in self._failed_banks_this_q:
            self._failed_banks_this_q.add(bank)
            self.bank_failures_total[bank] = self.bank_failures_total.get(bank, 0) + 1
            self.last_bank_failures += 1
        self.bank_receivership_qtrs[bank] = 8
        # Receivership marks underwater legacy bond/mortgage portfolio yields partway toward current market rates
        cur_tb_y = max(0.01, self.policy_rate * 0.90)
        self.bank_bond_yield[bank] = 0.45 * self.bank_bond_yield.get(bank, cur_tb_y) + 0.55 * cur_tb_y
        self.bank_mort_yield[bank] = 0.45 * self.bank_mort_yield.get(bank, self.policy_rate + 0.02) + 0.55 * self._mortgage_rate(bank)

        target_eq = max(25_000_00, int(0.085 * risk_assets))
        need_recap = max(0, target_eq - bank_eq)
        if need_recap <= 0:
            return 0

        # Tier 1: Shareholder Wipeout & Holding-Company Insider Clawback (covers up to 20% of recapitalization gap)
        tier1_rem = int(need_recap * 0.20)
        live_lls = [c for c in self.citizens.values() if c.alive and c.is_landlord]
        ordered_lls = sorted(
            live_lls,
            key=lambda c: (c.bank != bank, -self.ledger.get(c.hid, "deposit")),
        )
        for ll in ordered_lls:
            if tier1_rem <= 0 or need_recap <= 0:
                break
            ll_dep = self.ledger.get(ll.hid, "deposit")
            levy_cap = int(max(0, ll_dep - 5_000_00) * 0.15)
            levy = min(need_recap, tier1_rem, levy_cap)
            if levy > 0:
                if ll.bank == bank:
                    self.ledger.post([
                        (ll.hid, "deposit", -levy),
                        (bank, "deposit_liab", +levy),
                        (bank, "bank_equity", -levy),
                        ("Shareholders", "bank_equity_asset", +levy),
                    ])
                else:
                    self._settle_reserves(ll.bank, levy)
                    self.ledger.post([
                        (ll.hid, "deposit", -levy),
                        (ll.bank, "deposit_liab", +levy),
                        (ll.bank, "reserves", -levy),
                        (bank, "reserves", +levy),
                        (bank, "bank_equity", -levy),
                        ("Shareholders", "bank_equity_asset", +levy),
                    ])
                self.last_shareholder_levy_cents += levy
                need_recap -= levy
                tier1_rem -= levy

        # Tier 2: Uninsured-Depositor Bail-In Haircut (<= 18% on deposits above $12,000 insurance cap, up to 35% of remaining gap)
        if need_recap > 0:
            tier2_cap = int(need_recap * 0.35)
            cap_ins = self.FDIC_INSURANCE_CAP_CENTS
            uninsured: List[Tuple[str, int]] = []
            for c in self.citizens.values():
                if c.alive and c.bank == bank:
                    ex = self.ledger.get(c.hid, "deposit") - cap_ins
                    if ex > 0:
                        uninsured.append((c.hid, ex))
            for f in self.firms.values():
                if f.bank == bank:
                    ex_f = self.ledger.get(f.fid, "deposit") - cap_ins
                    if ex_f > 0:
                        uninsured.append((f.fid, ex_f))
            tot_unins = sum(ex for _, ex in uninsured)
            if tot_unins > 0 and tier2_cap > 0:
                h_rate = min(0.18, tier2_cap / float(tot_unins))
                for ent_id, ex in uninsured:
                    if need_recap <= 0 or tier2_cap <= 0:
                        break
                    hc = min(need_recap, tier2_cap, ex, int(round(ex * h_rate)))
                    if hc > 0:
                        self.ledger.post([
                            (ent_id, "deposit", -hc),
                            (bank, "deposit_liab", +hc),
                            (bank, "bank_equity", -hc),
                            ("Shareholders", "bank_equity_asset", +hc),
                        ])
                        self.last_bail_in_cents += hc
                        need_recap -= hc
                        tier2_cap -= hc

        fdic_and_bridge = 0
        # Tier 3: Draw down industry-funded FDIC Deposit Insurance Fund
        if need_recap > 0:
            fdic_bal = max(0, self.ledger.get("FDIC", "tsa_fed"))
            use_fund = min(need_recap, fdic_bal)
            if use_fund > 0:
                self.ledger.post([
                    ("FDIC", "tsa_fed", -use_fund), ("Fed", "tsa_liab", +use_fund),
                    (bank, "reserves", +use_fund), ("Fed", "reserve_liab", -use_fund),
                    (bank, "bank_equity", -use_fund), ("Shareholders", "bank_equity_asset", +use_fund),
                ])
                need_recap -= use_fund
                fdic_and_bridge += use_fund

        # Tier 4: Costly Treasury emergency bridge credit (recorded in fdic_deficit_cents & repaid via surcharge assessments)
        if need_recap > 0:
            bridge = need_recap
            self._ensure_treasury_tsa(bridge)
            self.ledger.post([
                ("Treasury", "tsa_fed", -bridge), ("Fed", "tsa_liab", +bridge),
                (bank, "reserves", +bridge), ("Fed", "reserve_liab", -bridge),
                (bank, "bank_equity", -bridge), ("Shareholders", "bank_equity_asset", +bridge),
            ])
            self.fdic_deficit_cents += bridge
            fdic_and_bridge += bridge

        return fdic_and_bridge

    def _on_bank_loss_check(self, bank: str) -> int:
        return self._resolve_bank_if_failed(bank)

    def _write_off_bank_claim(
        self,
        bank: str,
        borrower: str,
        asset_acct: str,
        liab_acct: str,
        wo_cents: int,
    ) -> int:
        if wo_cents <= 0:
            return 0
        self.ledger.post([
            (bank, asset_acct, -wo_cents),
            (borrower, liab_acct, +wo_cents),
            (bank, "bank_equity", +wo_cents),
            ("Shareholders", "bank_equity_asset", -wo_cents),
        ])
        self.bank_q_losses_cents[bank] = self.bank_q_losses_cents.get(bank, 0) + wo_cents
        return self._resolve_bank_if_failed(bank)

    def _calc_mortgage_draw(self, hid: str, house_gap: float, p_con: int) -> int:
        c = self.citizens[hid]
        cur_m = -self.ledger.get(hid, "mortgage_liab")
        ltv_cap = (
            0.70
            if (self._bank_car(c.bank) < 0.095 or self.bank_receivership_qtrs.get(c.bank, 0) > 0)
            else 0.80
        )
        max_ltv = int(ltv_cap * (c.housing_stock + house_gap) * self.house_price_cents) - cur_m
        q_service_rate = self._mortgage_rate(c.bank) / 4.0 + (1.0 / 80.0)
        max_dti_debt = int((max(0, c.last_net_cents) * 0.40) / max(0.015, q_service_rate)) - cur_m
        avail_const_inv = sum(f.inventory for f in self.firms.values() if f.sector == "CONSTRUCTION")
        executable_spend = int(min(house_gap, avail_const_inv * 0.25) * p_con)
        draw = min(max_ltv, max_dti_debt, int(executable_spend * ltv_cap))
        return draw if draw > 50_00 else 0

    def _allow_self_capex(self) -> bool:
        return True

    def _settle_estate_sfc(self, dec: CitizenV5) -> None:
        dec.alive = False
        dec.employed_at = None
        dec_tb = self.ledger.get(dec.hid, "tbills")
        if dec_tb > 0:
            self._redeem_citizen_tbills(dec.hid, dec_tb)
        cash = self.ledger.get(dec.hid, "deposit")

        for acct_asset, acct_liab in (("loans", "loan_liab"), ("mortgages", "mortgage_liab")):
            debt = -self.ledger.get(dec.hid, acct_liab)
            repay = min(cash, debt)
            if repay > 0:
                self.ledger.post([
                    (dec.hid, "deposit", -repay), (dec.bank, "deposit_liab", +repay),
                    (dec.bank, acct_asset, -repay), (dec.hid, acct_liab, +repay),
                ])
                cash -= repay
                debt -= repay
            if debt > 0:
                self._write_off_bank_claim(dec.bank, dec.hid, acct_asset, acct_liab, debt)

        survivors = [c for c in self.citizens.values() if c.alive and c.hid != dec.hid]
        if survivors:
            target_heir_age = max(152, dec.age_qtrs - 112)
            heir = min(
                survivors,
                key=lambda x: (not dec.is_landlord or not x.is_landlord, abs(x.age_qtrs - target_heir_age)),
            )
            if cash > 1_000_00:
                cash -= self._collect_tax(dec.hid, int((cash - 1_000_00) * 0.15))
            if cash > 0:
                self._transfer(dec.hid, dec.bank, heir.hid, heir.bank, cash)
            bequeathed_homes = (
                ([dec.housing_stock] if dec.housing_stock >= 0.20 else [])
                + [h for h in dec.extra_whole_homes if h >= 0.20]
            )
            if heir.housing_stock < 0.20 and bequeathed_homes:
                heir.housing_stock = bequeathed_homes.pop(0)
            elif dec.housing_stock > 0.0 and dec.housing_stock < 0.20 and heir.housing_stock < 0.20:
                heir.housing_stock += dec.housing_stock
            if bequeathed_homes:
                heir.extra_whole_homes.extend(bequeathed_homes)
            heir.luxury_goods_stock += dec.luxury_goods_stock
            heir.land_parcels += dec.land_parcels
            if dec.land_parcels > 0:
                heir.is_landlord = True
            heir.dependents_qtrs.extend(dec.dependents_qtrs)
        elif cash > 0:
            self._collect_tax(dec.hid, cash)

        dec.housing_stock = 0.0
        dec.extra_whole_homes.clear()
        dec.listed_dom_qtrs = 0
        dec.listed_ask_unit_cents = 0
        dec.luxury_goods_stock = 0.0
        dec.land_parcels = 0.0
        dec.dependents_qtrs.clear()

    def validate_sfc(self) -> None:
        bal = self.ledger.balances
        assert sum(bal.values()) == 0, f"Global SFC sum != 0: {sum(bal.values())}"

        pairs = (
            ("deposit", "deposit_liab"),
            ("loans", "loan_liab"),
            ("mortgages", "mortgage_liab"),
            ("ib_asset", "ib_liab"),
            ("reserves", "reserve_liab"),
            ("tbills", "tbill_liab"),
            ("tsa_fed", "tsa_liab"),
            ("discount_loans", "fed_borrowing"),
            ("bank_equity_asset", "bank_equity"),
        )
        for asset_k, liab_k in pairs:
            a_sum = sum(v for (_, a), v in bal.items() if a == asset_k)
            l_sum = -sum(v for (_, a), v in bal.items() if a == liab_k)
            assert a_sum == l_sum, f"SFC bilateral mismatch [{asset_k} vs {liab_k}]: {a_sum} != {l_sum}"

        for (ent, acct), val in bal.items():
            if acct in ("deposit", "tbills"):
                assert val >= 0, f"Entity {ent} holds negative {acct}={val}!"
            elif acct in ("loan_liab", "mortgage_liab"):
                assert val <= 0, f"Entity {ent} holds positive liability {acct}={val}!"
            if val != 0 and len(ent) > 1 and ent[0] == "F" and ent[1:].isdigit():
                assert ent in self.firms, f"Liquidated firm {ent} still holds {acct}={val}!"

        alive = [c for c in self.citizens.values() if c.alive]
        for c in self.citizens.values():
            if not c.alive:
                for acct in ("deposit", "loan_liab", "mortgage_liab", "tbills"):
                    assert self.ledger.get(c.hid, acct) == 0, f"Dead citizen {c.hid} holds {acct}!"
                assert c.land_parcels == 0.0, f"Dead citizen {c.hid} holds land parcels={c.land_parcels}!"
            elif c.employed_at is not None and not str(c.employed_at).startswith("GOV"):
                assert c.employed_at in self.firms, f"Citizen {c.hid} employed at liquidated firm {c.employed_at}!"
        if alive:
            land_sum = sum(c.land_parcels for c in alive) + sum(f.land_owned for f in self.firms.values())
            assert abs(land_sum - self.cultivated_land) < 1e-4, (
                f"Land leak: {land_sum} != cultivated_land {self.cultivated_land}"
            )


class MacroEconomyV53(MacroEconomyV52Mixin, BaseHardenedSFC):
    """v5.3 Closed Economy with Lumpy 20%-Down Homebuying, Parental Co-Residence & Landlord Rental Market."""

    MIN_FIRST_HOME_UNITS = 1.00
    MIN_DOWN_PAYMENT_PCT = 0.20

    def __init__(self, world_seed: int = 42, nat_seed: int = 90042) -> None:
        self.rent_price_cents: int = 50_00
        super().__init__(world_seed=world_seed, nat_seed=nat_seed)

        landlords = [c for c in self.citizens.values() if c.is_landlord]
        older_owners = [
            c for c in self.citizens.values()
            if not c.is_landlord and c.age_qtrs >= 184 and c.housing_stock >= 0.90
        ]
        initial_renters = 0
        initial_cores = 0
        for c in self.citizens.values():
            c.rental_housing_stock = 0.0
            c.extra_whole_homes.clear()
            c.living_with_parent_id = None
            c.renting_units = 0.0
            if not c.is_landlord and 72 <= c.age_qtrs <= 184 and self.rng.random() < 0.65:
                # Unwind bootstrap homeowner mortgage so young non-owners genuinely save up 20% down payment
                cur_m = -self.ledger.get(c.hid, "mortgage_liab")
                cur_d = self.ledger.get(c.hid, "deposit")
                unwind = min(cur_m, cur_d)
                if unwind > 0:
                    self.ledger.post([
                        (c.hid, "deposit", -unwind), (c.bank, "deposit_liab", +unwind),
                        (c.bank, "mortgages", -unwind), (c.hid, "mortgage_liab", +unwind),
                    ])
                self._create_loan(c.bank, c.hid, 165_00)
                c.housing_stock = 0.0
                if c.age_qtrs < 100 and older_owners and self.rng.random() < 0.55:
                    parent_c = older_owners[initial_cores % len(older_owners)]
                    c.living_with_parent_id = parent_c.hid
                    parent_c.housing_stock = max(parent_c.housing_stock, 1.55)
                    initial_cores += 1
                else:
                    initial_renters += 1

        target_rental_per_ll = max(1.6, (initial_renters * 0.88) / max(1, len(landlords)))
        for ll in landlords:
            ll.rental_housing_stock = round(target_rental_per_ll, 2)
        self.validate_sfc()

    def _graduate_child(self, parent: CitizenV5, school_quality: float) -> CitizenV5:
        hid = f"H{self.next_hid_seq}"
        self.next_hid_seq += 1
        bank = self._choose_bank_logit(beta_rate=40.0, use_mortgage=False)
        lit = min(0.99, 0.35 + 0.45 * school_quality + 0.20 * parent.literacy)

        child = CitizenV5(
            hid=hid,
            bank=bank,
            age_qtrs=72,
            literacy=round(lit, 2),
            housing_stock=0.0,
            rental_housing_stock=0.0,
            living_with_parent_id=parent.hid if parent.alive else None,
            renting_units=0.0,
            last_net_cents=0,
        )
        self.citizens[hid] = child

        p_cash = self.ledger.get(parent.hid, "deposit")
        precautionary_floor = 750_00
        if p_cash > precautionary_floor:
            gift = int((p_cash - precautionary_floor) * 0.18)
            if gift > 0:
                self._transfer(parent.hid, parent.bank, child.hid, child.bank, gift)
        return child

    def _settle_estate_sfc(self, dec: CitizenV5) -> None:
        orphan_rental = getattr(dec, "rental_housing_stock", 0.0)
        dec.rental_housing_stock = 0.0

        for c in self.citizens.values():
            if c.alive and getattr(c, "living_with_parent_id", None) == dec.hid:
                c.living_with_parent_id = None

        super()._settle_estate_sfc(dec)

        if orphan_rental > 0.0:
            survivors = [c for c in self.citizens.values() if c.alive and c.hid != dec.hid]
            if survivors:
                target_heir_age = max(152, dec.age_qtrs - 112)
                heir = min(survivors, key=lambda x: (not x.is_landlord, abs(x.age_qtrs - target_heir_age)))
                heir.rental_housing_stock = getattr(heir, "rental_housing_stock", 0.0) + orphan_rental
                heir.is_landlord = True

    def _underwrite_first_home_purchase(
        self, c: CitizenV5, units_wanted: float, unit_price_cents: int, subsistence_buf_cents: int
    ) -> Tuple[bool, int, int]:
        buy_units = max(self.MIN_FIRST_HOME_UNITS, units_wanted)
        total_cost = int(round(buy_units * unit_price_cents))
        min_down = int(math.ceil(total_cost * self.MIN_DOWN_PAYMENT_PCT))

        avail_liquid = max(0, self.ledger.get(c.hid, "deposit") - subsistence_buf_cents)
        if avail_liquid < min_down:
            return False, 0, 0

        max_cash_down = min(total_cost, int(avail_liquid * 0.85))
        needed_mortgage = total_cost - max_cash_down
        if needed_mortgage <= 0:
            return True, total_cost, 0

        min_mort_car = 0.092 if self.bank_receivership_qtrs.get(c.bank, 0) > 0 else 0.082
        if c.employed_at is None or self._bank_car(c.bank) <= min_mort_car:
            return False, 0, 0

        cur_m = -self.ledger.get(c.hid, "mortgage_liab")
        q_service_rate = self._mortgage_rate(c.bank) / 4.0 + (1.0 / 80.0)
        max_dti_debt = int((max(0, c.last_net_cents) * 0.40) / max(0.015, q_service_rate)) - cur_m
        max_ltv_debt = int(total_cost * (1.0 - self.MIN_DOWN_PAYMENT_PCT)) - cur_m
        allowed_mort = max(0, min(max_dti_debt, max_ltv_debt))

        if needed_mortgage > allowed_mort:
            return False, 0, 0
        return True, total_cost - needed_mortgage, needed_mortgage

    def _desired_home_units(self, c: CitizenV5, fam_eq: float, natural_wage_cents: int) -> float:
        """Saturating target home size/quality including Luxury Housing demand (up to ~3.2u estates)."""
        excess_wealth = max(0, self.ledger.get(c.hid, "deposit") - 2 * natural_wage_cents)
        wealth_mult = excess_wealth / max(100.0, float(self.house_price_cents))
        lux_house_bonus = 1.90 * (1.0 - math.exp(-0.65 * max(0.0, wealth_mult - 0.20)))
        return round(max(1.0, fam_eq + lux_house_bonus), 2)

    def _logit_order_firms(
        self,
        cands: List[FirmV5],
        beta: float = 6.5,
        k_sample: int = 5,
        include_tail: bool = False,
    ) -> List[FirmV5]:
        """Imperfect-information Plackett-Luce / Gumbel-Max logit supplier ordering."""
        stocked = [f for f in cands if f.inventory > 1e-4]
        if len(stocked) <= 1:
            return stocked
        if not include_tail and len(stocked) > k_sample:
            pool = self.rng.sample(stocked, k_sample)
            tail: List[FirmV5] = []
        elif len(stocked) > k_sample:
            pool = self.rng.sample(stocked, k_sample)
            picked_ids = {f.fid for f in pool}
            tail = [f for f in stocked if f.fid not in picked_ids]
        else:
            pool = stocked
            tail = []
        p_min = max(100, min(f.price_cents for f in pool))
        scored = []
        for f in pool:
            u_rand = max(1e-9, min(1.0 - 1e-9, self.rng.random()))
            gumbel = -math.log(-math.log(u_rand))
            v = 0.25 * math.log(0.5 + min(12.0, f.inventory)) - beta * ((f.price_cents - p_min) / p_min)
            scored.append((v + gumbel, f))
        scored.sort(key=lambda item: item[0], reverse=True)
        ordered = [f for _, f in scored]
        if tail:
            ordered.extend(tail)
        return ordered

    def _buy_whole_resale_listing(
        self,
        buyer: CitizenV5,
        listing: Dict[str, Any],
        all_listings: List[Dict[str, Any]],
        max_budget_cents: int,
        p_con: int,
        buy_sec_fn: Any,
        cleared_trades: List[Tuple[float, int]] | None = None,
    ) -> float:
        """Executes an indivisible whole-house sale at the seller's individual order-book ask price."""
        if not listing.get("active", False):
            return 0.0
        sc: CitizenV5 = listing["seller"]
        if not sc.alive or sc.hid == buyer.hid:
            listing["active"] = False
            return 0.0

        whole_u = float(listing["units"])
        kind = listing["kind"]
        match_idx: int | None = None
        if kind == "extra":
            match_idx = next((i for i, h in enumerate(sc.extra_whole_homes) if abs(h - whole_u) < 1e-5), None)
            if match_idx is None:
                listing["active"] = False
                return 0.0
        elif kind == "btl_deleverage":
            if getattr(sc, "rental_housing_stock", 0.0) < whole_u - 1e-4:
                listing["active"] = False
                return 0.0
        else:
            if sc.housing_stock < 0.80 or abs(sc.housing_stock - whole_u) > 1e-4:
                listing["active"] = False
                return 0.0

        unit_ask = int(listing.get("unit_ask_cents", self.house_price_cents))
        price = int(round(whole_u * unit_ask))
        if price <= 0 or price > max_budget_cents:
            return 0.0
        if not self._transfer(buyer.hid, buyer.bank, sc.hid, sc.bank, price):
            return 0.0

        listing["active"] = False
        sc.listed_dom_qtrs = 0
        sc.listed_ask_unit_cents = 0
        if cleared_trades is not None:
            cleared_trades.append((whole_u, unit_ask))

        if kind == "extra":
            assert match_idx is not None
            sc.extra_whole_homes.pop(match_idx)
            return whole_u

        if kind == "btl_deleverage":
            sc.rental_housing_stock = max(0.0, sc.rental_housing_stock - whole_u)
            rem_m_btl = -self.ledger.get(sc.hid, "mortgage_liab")
            payoff_btl = min(rem_m_btl, max(0, self.ledger.get(sc.hid, "deposit") - 400_00))
            if payoff_btl > 0:
                self.ledger.post([
                    (sc.hid, "deposit", -payoff_btl), (sc.bank, "deposit_liab", +payoff_btl),
                    (sc.bank, "mortgages", -payoff_btl), (sc.hid, "mortgage_liab", +payoff_btl),
                ])
            return whole_u

        # Primary whole-home downsizing: seller sold their entire large home, pays off mortgage, and moves somewhere cheaper!
        sc.housing_stock = 0.0
        rem_m = -self.ledger.get(sc.hid, "mortgage_liab")
        payoff = min(rem_m, self.ledger.get(sc.hid, "deposit"))
        if payoff > 0:
            self.ledger.post([
                (sc.hid, "deposit", -payoff), (sc.bank, "deposit_liab", +payoff),
                (sc.bank, "mortgages", -payoff), (sc.hid, "mortgage_liab", +payoff),
            ])

        # Try buying a cheaper ~1.0u whole starter resale first, else a 1.0u new build, else hold cash & rent
        cheaper_budget = max(0, self.ledger.get(sc.hid, "deposit") - 300_00)
        bought_smaller = 0.0
        for sub_l in all_listings:
            if not sub_l.get("active", False) or sub_l["kind"] not in ("extra", "btl_deleverage"):
                continue
            sub_sc = sub_l["seller"]
            sub_u = float(sub_l["units"])
            if sub_sc.alive and sub_sc.hid not in (sc.hid, buyer.hid) and 0.85 <= sub_u <= 1.25:
                sub_unit_ask = int(sub_l.get("unit_ask_cents", self.house_price_cents))
                sub_p = int(round(sub_u * sub_unit_ask))
                if sub_l["kind"] == "extra":
                    sub_idx = next((i for i, h in enumerate(sub_sc.extra_whole_homes) if abs(h - sub_u) < 1e-5), None)
                    if sub_idx is None:
                        continue
                    if 0 < sub_p <= cheaper_budget and self._transfer(sc.hid, sc.bank, sub_sc.hid, sub_sc.bank, sub_p):
                        sub_l["active"] = False
                        sub_sc.listed_dom_qtrs = 0
                        sub_sc.listed_ask_unit_cents = 0
                        sub_sc.extra_whole_homes.pop(sub_idx)
                        if cleared_trades is not None:
                            cleared_trades.append((sub_u, sub_unit_ask))
                        bought_smaller = sub_u
                        break
                else:
                    if getattr(sub_sc, "rental_housing_stock", 0.0) >= sub_u - 1e-4 and 0 < sub_p <= cheaper_budget:
                        if self._transfer(sc.hid, sc.bank, sub_sc.hid, sub_sc.bank, sub_p):
                            sub_l["active"] = False
                            sub_sc.listed_dom_qtrs = 0
                            sub_sc.listed_ask_unit_cents = 0
                            sub_sc.rental_housing_stock = max(0.0, sub_sc.rental_housing_stock - sub_u)
                            rem_sub_m = -self.ledger.get(sub_sc.hid, "mortgage_liab")
                            pay_sub = min(rem_sub_m, max(0, self.ledger.get(sub_sc.hid, "deposit") - 400_00))
                            if pay_sub > 0:
                                self.ledger.post([
                                    (sub_sc.hid, "deposit", -pay_sub), (sub_sc.bank, "deposit_liab", +pay_sub),
                                    (sub_sc.bank, "mortgages", -pay_sub), (sub_sc.hid, "mortgage_liab", +pay_sub),
                                ])
                            if cleared_trades is not None:
                                cleared_trades.append((sub_u, sub_unit_ask))
                            bought_smaller = sub_u
                            break
        if bought_smaller == 0.0 and cheaper_budget >= p_con:
            got_new = buy_sec_fn(sc, "CONSTRUCTION", 1.0, min(cheaper_budget, int(round(1.08 * p_con))), True)
            if got_new >= 0.85:
                bought_smaller = got_new
                if cleared_trades is not None:
                    cleared_trades.append((got_new, p_con))
            elif got_new > 0.0:
                sc.housing_stock += got_new
                if cleared_trades is not None:
                    cleared_trades.append((got_new, p_con))
        if bought_smaller > 0.0:
            sc.housing_stock += bought_smaller
        return whole_u

    def _spawn_entrant_firm(
        self,
        entry_sec: str,
        mach_sellers: List[FirmV5],
        firm_rev: Dict[str, int] | None = None,
        units_sold: Dict[str, float] | None = None,
    ) -> Tuple[FirmV5 | None, int]:
        """Spawns an entrepreneur/VC-capitalized entrant firm with zero ex-nihilo money creation."""
        vc_cands = sorted(
            [
                c for c in self.citizens.values()
                if c.alive and (self.ledger.get(c.hid, "deposit") + self.ledger.get(c.hid, "tbills")) > 2_000_00
            ],
            key=lambda x: self.ledger.get(x.hid, "deposit") + self.ledger.get(x.hid, "tbills"),
            reverse=True,
        )[:4]
        if not vc_cands:
            return None, 0

        new_fid = f"F{self.next_fid_seq}"
        self.next_fid_seq += 1
        new_bank = self._choose_bank_logit(beta_rate=45.0, use_mortgage=False)

        raised_equity = 0
        target_eq = 4_600_00
        for inv in vc_cands:
            if raised_equity >= target_eq:
                break
            inv_tb = self.ledger.get(inv.hid, "tbills")
            inv_dep = self.ledger.get(inv.hid, "deposit")
            if inv_dep < 2_200_00 and inv_tb > 0:
                self._redeem_citizen_tbills(inv.hid, min(inv_tb, 2_000_00))
                inv_dep = self.ledger.get(inv.hid, "deposit")
            avail_vc = max(0, inv_dep - 1_500_00) // 4
            contrib = min(target_eq - raised_equity, avail_vc)
            if contrib >= 150_00 and self._transfer(inv.hid, inv.bank, new_fid, new_bank, contrib):
                raised_equity += contrib

        if raised_equity < 600_00:
            # Refund any tiny partial VC transfer if startup threshold not met
            if raised_equity > 0:
                self._transfer(new_fid, new_bank, vc_cands[0].hid, vc_cands[0].bank, raised_equity)
            self.ledger.balances.pop((new_fid, "deposit"), None)
            return None, 0

        sec_peers = [x for x in self.firms.values() if x.sector == entry_sec]
        ent_p = (
            max(1, int(sum(x.price_cents for x in sec_peers) / len(sec_peers) * 0.98))
            if sec_peers else SECTOR_INIT_PRICE_CENTS[entry_sec]
        )
        ent_gw = max(1, int(sum(x.guild_wage_cents for x in sec_peers) / len(sec_peers))) if sec_peers else 400_00
        ent_uw = max(1, int(sum(x.unskilled_wage_cents for x in sec_peers) / len(sec_peers))) if sec_peers else 190_00
        init_inv = 6.0 if entry_sec == "FOOD" else (0.35 if entry_sec == "CONSTRUCTION" else 1.8)

        min_seed_car = 0.092 if self.bank_receivership_qtrs.get(new_bank, 0) > 0 else 0.082
        seed_loan = min(raised_equity, 3_200_00) if self._bank_car(new_bank) > min_seed_car else 0
        if seed_loan > 0:
            self._create_loan(new_bank, new_fid, seed_loan)

        entrant = FirmV5(
            fid=new_fid,
            sector=entry_sec,
            bank=new_bank,
            structures=7.5,
            machinery=6.5,
            inventory=init_inv,
            price_cents=ent_p,
            unskilled_wage_cents=ent_uw,
            guild_wage_cents=ent_gw,
            expected_demand=max(2.0, init_inv * 2.2),
            expected_roi=0.10,
            age_qtrs=0,
            illiquid_streak=0,
        )
        ext_pool = max((self.general_pool_contrib[k] for k in SECTORS if k != entry_sec), default=0.0)
        entrant.intra_know[entry_sec] = max(self.pub_intra_base[entry_sec], 0.72 * self.intra_frontier[entry_sec])
        entrant.cross_know[entry_sec] = max(self.pub_cross_base[entry_sec], 0.72 * ext_pool)

        # Purchase real B2B equipment from MACHINERY suppliers with startup capital
        startup_capex = 0
        ordered_ms = self._logit_order_firms(mach_sellers, beta=6.5, k_sample=4)
        if ordered_ms:
            ms = ordered_ms[0]
            equip_bgt = min(self.ledger.get(new_fid, "deposit") // 3, int(ms.inventory * ms.price_cents), 2_200_00)
            if equip_bgt > 100_00 and self._transfer(new_fid, new_bank, ms.fid, ms.bank, equip_bgt):
                qk = equip_bgt / max(1, ms.price_cents)
                ms.inventory = max(0.0, ms.inventory - qk)
                entrant.machinery += qk * 0.75
                entrant.structures += qk * 0.25
                startup_capex += equip_bgt
                if firm_rev is not None and ms.fid in firm_rev:
                    firm_rev[ms.fid] += equip_bgt
                if units_sold is not None and ms.fid in units_sold:
                    units_sold[ms.fid] += qk

        self.firms[new_fid] = entrant
        return entrant, startup_capex

    def step_town(self) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        prev_policy_rate = self.policy_rate
        prev_tax_mult = self.tax_mult
        pol = self.announce_next_policy()
        self._pending_policy = None
        self.quarter += 1
        self.policy_rate = pol["announced_fed_rate_pct"] / 100.0
        self.tax_mult = pol["announced_tax_mult"]
        prev_intra = dict(self.intra_frontier)

        self.policy_rate_history.append(self.policy_rate)
        if len(self.policy_rate_history) > 8:
            del self.policy_rate_history[:-8]
        self.tax_mult_history.append(self.tax_mult)
        if len(self.tax_mult_history) > 8:
            del self.tax_mult_history[:-8]

        p_food_est = min((f.price_cents for f in self.firms.values() if f.sector == "FOOD"), default=44_00)
        p_tex_est = min((f.price_cents for f in self.firms.values() if f.sector == "TEXTILES"), default=115_00)
        p_con_est = min((f.price_cents for f in self.firms.values() if f.sector == "CONSTRUCTION"), default=2_400_00)
        natural_wage_est = int(
            round(1.45 * p_food_est + 1.45 * DEPR_WARDROBE * p_tex_est + 1.20 * DEPR_HOUSING * p_con_est)
        )

        # HANK Forward Guidance & 8-Quarter Policy-Regime Volatility Expectations
        ann_rate_jump = self.policy_rate - prev_policy_rate
        ann_tax_jump = self.tax_mult - prev_tax_mult
        pr_h = self.policy_rate_history
        tm_h = self.tax_mult_history
        rate_vol = (
            sum(abs(pr_h[i] - pr_h[i - 1]) for i in range(1, len(pr_h))) / max(1, len(pr_h) - 1)
            if len(pr_h) > 1 else 0.0
        )
        tax_vol = (
            sum(abs(tm_h[i] - tm_h[i - 1]) for i in range(1, len(tm_h))) / max(1, len(tm_h) - 1)
            if len(tm_h) > 1 else 0.0
        )
        policy_vol = rate_vol + 0.12 * tax_vol

        fg_pol = self._forward_guidance_policy
        self._forward_guidance_policy = None
        if fg_pol is not None:
            exp_next_rate = max(0.005, min(0.25, fg_pol["announced_fed_rate_pct"] / 100.0))
            exp_next_tax_mult = max(0.50, min(1.75, fg_pol["announced_tax_mult"]))
        else:
            exp_next_rate = max(
                0.005,
                min(0.16, self.policy_rate + 0.12 * (0.045 - self.policy_rate) + 0.25 * (self.expected_infl - 0.02)),
            )
            pub_debt_ratio = (-self.ledger.get("Treasury", "tbill_liab")) / max(100_000_00, 1000 * natural_wage_est)
            exp_next_tax_mult = max(0.65, min(1.45, self.tax_mult + 0.04 * max(0.0, pub_debt_ratio - 1.8)))
        self._failed_banks_this_q.clear()
        self.last_bank_failures = 0
        self.last_bail_in_cents = 0
        self.last_shareholder_levy_cents = 0
        self.last_fdic_assessments_cents = 0
        for b in self.banks:
            self.bank_q_losses_cents[b] = 0
            if self.bank_receivership_qtrs.get(b, 0) > 0:
                self.bank_receivership_qtrs[b] -= 1

        fwd_rate_delta = exp_next_rate - self.policy_rate
        fwd_tax_delta = exp_next_tax_mult - self.tax_mult
        exp_hp_growth_q = sac_ar1_forecast(self.house_price_growth_history, 0.0, window=8)

        avg_r_loan = 0.5 * (self._loan_rate("BankA") + self._loan_rate("BankB"))
        cap_rate_land = max(0.015, avg_r_loan + 0.020 - 0.5 * self.expected_infl)
        self.land_price_cents = max(
            1,
            int(round(0.65 * self.land_price_cents + 0.35 * ((4.0 * self.last_avg_rent_per_parcel_cents) / cap_rate_land))),
        )
        # Note: `self.house_price_cents` is NO LONGER set by an administered formula here;
        # it emerges purely from cleared order-book transactions and DOM markdowns at the end of Step 7B.
        cleared_housing_trades: List[Tuple[float, int]] = []
        bank_switches = 0

        # 1. Quarterly Deposit Interest, Maturity-Transformed Bank Bond Coupons & Risk-Based FDIC Assessments
        gov_outlays_cents, fdic_bailout_cents = 0, 0
        tbill_interest_cents = 0
        r_tbill_spot_ann = max(0.01, self.policy_rate * 0.90)
        r_tbill_q = r_tbill_spot_ann / 4.0

        for b in self.banks:
            # Multi-year sovereign bond portfolio (~2.8yr duration: 9%/qtr rollover); mortgages reprice 10%/qtr
            self.bank_bond_yield[b] = 0.91 * self.bank_bond_yield.get(b, r_tbill_spot_ann) + 0.09 * r_tbill_spot_ann
            self.bank_mort_yield[b] = 0.90 * self.bank_mort_yield.get(b, self._mortgage_rate(b)) + 0.10 * self._mortgage_rate(b)
            b_tb = self.ledger.get(b, "tbills")
            if b_tb > 0:
                coup_b = int(round(b_tb * (self.bank_bond_yield[b] / 4.0)))
                if coup_b > 0:
                    self._ensure_treasury_tsa(coup_b)
                    self.ledger.post([
                        ("Treasury", "tsa_fed", -coup_b), ("Fed", "tsa_liab", +coup_b),
                        (b, "reserves", +coup_b), ("Fed", "reserve_liab", -coup_b),
                        (b, "bank_equity", -coup_b), ("Shareholders", "bank_equity_asset", +coup_b),
                    ])
                    gov_outlays_cents += coup_b
                    tbill_interest_cents += coup_b

            # Risk-based quarterly FDIC deposit-insurance assessment paid by each commercial bank into ("FDIC", "tsa_fed")
            dep_liab_assess = max(0, -self.ledger.get(b, "deposit_liab"))
            assess_q = int(round(dep_liab_assess * self._fdic_assessment_rate_q(b)))
            cur_eq_assess = -self.ledger.get(b, "bank_equity")
            if assess_q > 0 and cur_eq_assess > assess_q:
                self._settle_reserves(b, assess_q)
                self.ledger.post([
                    (b, "reserves", -assess_q), ("Fed", "reserve_liab", +assess_q),
                    ("FDIC", "tsa_fed", +assess_q), ("Fed", "tsa_liab", -assess_q),
                    (b, "bank_equity", +assess_q), ("Shareholders", "bank_equity_asset", -assess_q),
                ])
                self.last_fdic_assessments_cents += assess_q

        # Reimburse Treasury dollar-for-dollar for any past emergency FDIC bridge deficit
        if self.fdic_deficit_cents > 0:
            fdic_cash_now = max(0, self.ledger.get("FDIC", "tsa_fed"))
            repay_tr = min(self.fdic_deficit_cents, fdic_cash_now)
            if repay_tr > 0:
                self.ledger.post([
                    ("FDIC", "tsa_fed", -repay_tr),
                    ("Treasury", "tsa_fed", +repay_tr),
                ])
                self.fdic_deficit_cents -= repay_tr

        r_dep_by_bank = {b: self._deposit_rate(b) / 4.0 for b in self.banks}
        for c in self.citizens.values():
            c.last_gross_cents = 0
            c.renting_units = 0.0
            if c.alive:
                r_dep_q = r_dep_by_bank.get(c.bank, 0.0)
                if r_dep_q > 0:
                    dep_bal = self.ledger.get(c.hid, "deposit")
                    if dep_bal > 0:
                        int_pay = int(round(dep_bal * r_dep_q))
                        if int_pay > 0:
                            self.ledger.post([
                                (c.bank, "bank_equity", +int_pay),
                                ("Shareholders", "bank_equity_asset", -int_pay),
                                (c.bank, "deposit_liab", -int_pay),
                                (c.hid, "deposit", +int_pay),
                            ])
                            c.last_gross_cents += int_pay
                c_tb = self.ledger.get(c.hid, "tbills")
                if c_tb > 0:
                    coup_c = int(round(c_tb * r_tbill_q))
                    if coup_c > 0:
                        self._gov_pay(c.hid, c.bank, coup_c)
                        c.last_gross_cents += coup_c
                        gov_outlays_cents += coup_c
                        tbill_interest_cents += coup_c

        # Commercial corporate money-market deposit interest on firm cash balances
        for f_dep_ent in self.firms.values():
            r_f_dep_q = r_dep_by_bank.get(f_dep_ent.bank, 0.0) * 0.85
            if r_f_dep_q > 0:
                f_bal = self.ledger.get(f_dep_ent.fid, "deposit")
                if f_bal > 0:
                    f_int_pay = int(round(f_bal * r_f_dep_q))
                    if f_int_pay > 0:
                        self.ledger.post([
                            (f_dep_ent.bank, "bank_equity", +f_int_pay),
                            ("Shareholders", "bank_equity_asset", -f_int_pay),
                            (f_dep_ent.bank, "deposit_liab", -f_int_pay),
                            (f_dep_ent.fid, "deposit", +f_int_pay),
                        ])

        for b in self.banks:
            fdic_bailout_cents += self._resolve_bank_if_failed(b)

        # Commercial banks allocate excess reserves above statutory/liquidity buffers into 0%-risk-weight T-bills
        for b in self.banks:
            dep_liab_b = max(0, -self.ledger.get(b, "deposit_liab"))
            rrr_b = getattr(self, "reserve_req_rate", 0.10)
            res_floor_b = max(120_000_00, int(dep_liab_b * max(0.14, rrr_b * 1.30)))
            have_res_b = self.ledger.get(b, "reserves")
            fed_tb_avail = self.ledger.get("Fed", "tbills")
            if have_res_b > res_floor_b and fed_tb_avail > 50_000_00:
                buy_b_tb = min(fed_tb_avail // 5, (have_res_b - res_floor_b) // 4)
                if buy_b_tb > 100_00:
                    old_tb = max(0, self.ledger.get(b, "tbills"))
                    self.ledger.post([
                        (b, "reserves", -buy_b_tb), ("Fed", "reserve_liab", +buy_b_tb),
                        (b, "tbills", +buy_b_tb), ("Fed", "tbills", -buy_b_tb),
                    ])
                    new_tot_tb = old_tb + buy_b_tb
                    self.bank_bond_yield[b] = (
                        (old_tb * self.bank_bond_yield[b] + buy_b_tb * r_tbill_spot_ann) / max(1, new_tot_tb)
                    )

        # Commercial banks distribute excess equity above an 11.2% + loss-buffer Basel CAR target as bank dividends
        # (strictly banned while in FDIC receivership or while system-wide FDIC deficit remains unpaid!)
        live_landlords_b = [c for c in self.citizens.values() if c.alive and c.is_landlord]
        for b in self.banks:
            if self.bank_receivership_qtrs.get(b, 0) > 0 or self.fdic_deficit_cents > 0:
                continue
            risk_assets_b = max(
                1_00,
                self.ledger.get(b, "loans") + int(0.50 * self.ledger.get(b, "mortgages")),
            )
            cur_eq_b = max(0, -self.ledger.get(b, "bank_equity"))
            loss_buf_ratio = min(0.035, 2.5 * self.bank_loss_ema.get(b, 0.0025))
            target_cap_eq = max(6_000_00, int((0.095 + loss_buf_ratio) * risk_assets_b))
            if cur_eq_b > target_cap_eq and live_landlords_b:
                b_owners = [c for c in live_landlords_b if c.bank == b] or live_landlords_b
                div_pool = int((cur_eq_b - target_cap_eq) * 0.45)
                per_owner = div_pool // len(b_owners)
                if per_owner > 10_00:
                    for bo in b_owners:
                        if bo.bank == b:
                            self.ledger.post([
                                (b, "bank_equity", +per_owner),
                                ("Shareholders", "bank_equity_asset", -per_owner),
                                (b, "deposit_liab", -per_owner),
                                (bo.hid, "deposit", +per_owner),
                            ])
                        else:
                            self._settle_reserves(b, per_owner)
                            self.ledger.post([
                                (b, "bank_equity", +per_owner),
                                ("Shareholders", "bank_equity_asset", -per_owner),
                                (b, "reserves", -per_owner),
                                (bo.bank, "reserves", +per_owner),
                                (bo.bank, "deposit_liab", -per_owner),
                                (bo.hid, "deposit", +per_owner),
                            ])
                        bo.last_gross_cents += per_owner

        # 2. Sector Switching
        sec_rois = {
            s: sum(f.expected_roi for f in self.firms.values() if f.sector == s)
            / max(1, sum(1 for f in self.firms.values() if f.sector == s))
            for s in SECTORS
        }
        best_sec = max(SECTORS, key=lambda s: sec_rois[s])
        best_sec_firms = [x.price_cents for x in self.firms.values() if x.sector == best_sec]
        best_sec_avg_p = (
            int(sum(best_sec_firms) / len(best_sec_firms))
            if best_sec_firms
            else SECTOR_INIT_PRICE_CENTS[best_sec]
        )
        for f in self.firms.values():
            if f.sector != best_sec and sec_rois[best_sec] > sec_rois[f.sector] + 0.06 and self.rng.random() < 0.15:
                if sum(1 for x in self.firms.values() if x.sector == f.sector) > 10:
                    if f.land_owned > 0.0 and best_sec != "FOOD":
                        # Sell or transfer farm-owned parcels so cultivated land is strictly conserved
                        if live_landlords_b:
                            ll_b = max(live_landlords_b, key=lambda x: self.ledger.get(x.hid, "deposit"))
                            sale_p = min(
                                int(round(f.land_owned * self.land_price_cents * 0.85)),
                                max(0, self.ledger.get(ll_b.hid, "deposit") - 1_000_00) // 3,
                            )
                            if sale_p > 0:
                                self._transfer(ll_b.hid, ll_b.bank, f.fid, f.bank, sale_p)
                            ll_b.land_parcels += f.land_owned
                            f.land_owned = 0.0
                        else:
                            peer_food = next((x for x in self.firms.values() if x.sector == "FOOD" and x.fid != f.fid), None)
                            if peer_food is not None:
                                peer_food.land_owned += f.land_owned
                                f.land_owned = 0.0
                            else:
                                continue
                    for wid in f.workers:
                        self.citizens[wid].employed_at = None
                        self.citizens[wid].job_tenure_qtrs = 0
                    f.workers.clear()
                    f.switch_sector(best_sec, self.pub_intra_base, self.pub_cross_base, mkt_price_cents=best_sec_avg_p)
                    f.stocked_out_last_q = False

        # 3. Guild Apprenticeship & Self-Funded Retraining (Boosted by Public Education Capacity)
        # First clear stale GOV employment on citizens who retired, fell ill, died, or started apprenticing
        for c in self.citizens.values():
            if str(c.employed_at).startswith("GOV"):
                if not (c.alive and not c.retired and c.apprentice_in is None and c.health >= 0.45 and not c.is_landlord):
                    c.employed_at, c.job_tenure_qtrs = None, 0

        alive_adults = [c for c in self.citizens.values() if c.alive and not c.retired]
        pop_scale = max(0.75, len(alive_adults) / 830.0)
        fisc_scale = max(0.50, min(1.65, (0.50 + 0.50 * self.tax_mult) * getattr(self, "gov_spend_mult", 1.0)))
        cur_edu_cnt = sum(1 for c in alive_adults if c.employed_at in ("GOV_EDU", "GOV"))
        school_quality_pre = min(1.0, max(0.35, cur_edu_cnt / max(10.0, 20.0 * pop_scale)))

        avg_unskilled_w = sum(f.unskilled_wage_cents for f in self.firms.values()) / len(self.firms)
        guild_prod_share: Dict[str, float] = {g: 1.0 for g in GUILDS}
        edu_quits = 0

        for g in ("MEDICAL", "ENG", "TRADES", "WHITE_COLLAR"):
            masters = [c for c in alive_adults if c.guild == g and c.health >= 0.45]
            if not masters:
                continue
            home_s = GUILD_HOME_SECTOR[g]
            avg_gw = sum(f.guild_wage_cents for f in self.firms.values() if f.sector == home_s) / max(
                1, sum(1 for f in self.firms.values() if f.sector == home_s)
            )
            unemp_in_g = sum(1 for m in masters if m.employed_at is None and m.apprentice_in is None)
            emp_rate_g = max(0.25, 1.0 - (unemp_in_g / max(1, len(masters))))
            prem = (avg_gw * emp_rate_g) / max(1.0, avg_unskilled_w)
            req_q = 8 if g in ("MEDICAL", "ENG") else 4
            teach_frac = min(0.26, max(0.03, 0.11 * (prem - 1.25))) if prem > 1.25 else 0.03
            slots = int(len(masters) * (teach_frac / 0.25) * (0.85 + 0.30 * school_quality_pre) * emp_rate_g)

            apps = [c for c in alive_adults if c.apprentice_in == g]
            if len(apps) < slots and prem >= 1.25:
                eligible: List[CitizenV5] = []
                for c in alive_adults:
                    if c.guild != "UNSKILLED" or c.apprentice_in is not None or c.is_landlord:
                        continue
                    if not (72 <= c.age_qtrs <= 148 and c.literacy >= 0.60 and c.health >= 0.50):
                        continue
                    burn_est = (
                        int(0.65 * natural_wage_est)
                        if getattr(c, "living_with_parent_id", None)
                        else natural_wage_est
                    )
                    runway = self.ledger.get(c.hid, "deposit") / max(100, burn_est)
                    if c.employed_at is None and runway >= 0.45 * req_q:
                        eligible.append(c)
                    elif c.employed_at in self.firms:
                        cur_w = max(100, self._worker_current_wage(c))
                        min_edu_gain = 0.35 + (1.10 / (1.0 + 0.40 * runway))
                        if runway >= 0.65 * req_q and (avg_gw - cur_w) / cur_w >= min_edu_gain:
                            eligible.append(c)

                for r in eligible[: slots - len(apps)]:
                    if r.employed_at in self.firms:
                        old_f = self.firms[r.employed_at]
                        if r.hid in old_f.workers:
                            old_f.workers.remove(r.hid)
                        r.employed_at, r.job_tenure_qtrs = None, 0
                        edu_quits += 1
                    r.apprentice_in, r.apprentice_qtrs = g, 0
                    apps.append(r)

            supervised = apps[:slots]
            for app in supervised:
                app.apprentice_qtrs += 1
                if app.apprentice_qtrs >= req_q:
                    app.guild, app.guild_proficiency = g, 1.0
                    app.apprentice_in, app.apprentice_qtrs = None, 0
            guild_prod_share[g] = max(0.70, 1.0 - (len(supervised) * 0.25) / len(masters))

        # 4. Labor Market: Wage-Sensitive CES Leisure Choice, Functional Public Services & Poaching
        voluntary_quits, poached_switches = 0, 0
        leisure_reducers = 0

        guild_mkt_wage: Dict[str, float] = {"UNSKILLED": avg_unskilled_w}
        for g in ("MEDICAL", "ENG", "TRADES", "WHITE_COLLAR"):
            hs = GUILD_HOME_SECTOR[g]
            guild_mkt_wage[g] = sum(f.guild_wage_cents for f in self.firms.values() if f.sector == hs) / max(
                1, sum(1 for f in self.firms.values() if f.sector == hs)
            )

        for c in alive_adults:
            c.work_hours_frac = 1.0
            if c.is_landlord or c.apprentice_in is not None or c.housing_stock < 0.90:
                continue
            cur_mort = -self.ledger.get(c.hid, "mortgage_liab")
            if cur_mort > int(0.35 * c.housing_stock * self.house_price_cents):
                continue
            fam_eq_l = 1.0 + 0.45 * len(c.dependents_qtrs)
            goods_sat = min(1.0, c.luxury_goods_stock / max(0.5, 3.4 * fam_eq_l))
            house_sat = min(1.0, max(0.0, (c.housing_stock - fam_eq_l) / 1.5))
            runway_q = self.ledger.get(c.hid, "deposit") / max(100.0, float(natural_wage_est))
            if goods_sat > 0.40 and runway_q > 3.2:
                w_full = int(
                    self._worker_current_wage(c)
                    if c.employed_at in self.firms
                    else guild_mkt_wage.get(c.guild, avg_unskilled_w)
                )
                w_full = max(100_00, w_full)
                net_full = w_full - self.progressive_tax(w_full, self.tax_mult)
                net_half = (w_full // 2) - self.progressive_tax(w_full // 2, self.tax_mult)
                marg_net_w = max(50_00, 2 * (net_full - net_half))
                real_net_w_ratio = marg_net_w / max(100.0, float(natural_wage_est))
                sat_idx = 0.65 * goods_sat + 0.35 * house_sat
                income_pull = 0.36 * max(0.0, sat_idx - 0.38) + 0.018 * max(0.0, runway_q - 3.2)
                # Unclamped CES substitution effect (sigma_L = 1.45): higher real after-tax wage pulls hours toward full-time
                wage_sub_mult = max(1e-4, real_net_w_ratio) ** -0.45
                leisure_demand = max(0.0, income_pull * wage_sub_mult)
                if leisure_demand >= 0.05:
                    c.work_hours_frac = round(1.0 / (1.0 + leisure_demand), 2)
                    leisure_reducers += 1

        for f in self.firms.values():
            retained: List[str] = []
            for wid in f.workers:
                w = self.citizens[wid]
                if not (
                    w.alive and not w.retired and w.health >= 0.45
                    and w.employed_at == f.fid and w.apprentice_in is None
                ):
                    w.employed_at, w.job_tenure_qtrs = None, 0
                    continue
                cur_w = max(100, self._worker_current_wage(w))
                mkt_w = guild_mkt_wage.get(w.guild, avg_unskilled_w)
                dep_c = self.ledger.get(wid, "deposit")
                quit_hurdle = self._required_quit_gain(dep_c, natural_wage_est) + 0.12
                if (
                    (mkt_w - cur_w) / cur_w >= quit_hurdle
                    and dep_c >= int(2.0 * natural_wage_est)
                    and self.rng.random() < 0.25
                ):
                    w.employed_at, w.job_tenure_qtrs = None, 0
                    voluntary_quits += 1
                else:
                    retained.append(wid)
                    w.job_tenure_qtrs += 1
            f.workers = retained

        # Migrate any legacy generic "GOV" workers evenly into functional GOV_POLICE & GOV_EDU services
        for idx_g, c in enumerate([x for x in alive_adults if x.employed_at == "GOV"]):
            c.employed_at = "GOV_POLICE" if (idx_g % 2 == 0) else "GOV_EDU"

        police_incumbents = [
            c for c in alive_adults
            if c.employed_at == "GOV_POLICE" and c.apprentice_in is None and c.health >= 0.45 and not c.is_landlord
        ]
        edu_incumbents = [
            c for c in alive_adults
            if c.employed_at == "GOV_EDU" and c.apprentice_in is None and c.health >= 0.45 and not c.is_landlord
        ]
        unemp_pool = [
            c for c in alive_adults
            if c.employed_at is None and c.apprentice_in is None and c.health >= 0.45 and not c.is_landlord
        ]
        self.rng.shuffle(unemp_pool)

        target_police = max(6, int(round(16 * pop_scale * fisc_scale)))
        target_edu = max(8, int(round(20 * pop_scale * fisc_scale)))
        while len(police_incumbents) > target_police:
            laid_off_p = police_incumbents.pop()
            laid_off_p.employed_at, laid_off_p.job_tenure_qtrs = None, 0
            unemp_pool.append(laid_off_p)
        while len(edu_incumbents) > target_edu:
            laid_off_e = edu_incumbents.pop()
            laid_off_e.employed_at, laid_off_e.job_tenure_qtrs = None, 0
            unemp_pool.append(laid_off_e)

        while len(police_incumbents) < target_police and unemp_pool:
            hire = unemp_pool.pop()
            hire.employed_at, hire.job_tenure_qtrs = "GOV_POLICE", 0
            police_incumbents.append(hire)
        while len(edu_incumbents) < target_edu and unemp_pool:
            hire = unemp_pool.pop()
            hire.employed_at, hire.job_tenure_qtrs = "GOV_EDU", 0
            edu_incumbents.append(hire)

        for c in police_incumbents:
            w_pol = max(1, int(round(avg_unskilled_w * 1.18 * c.work_hours_frac)))
            self._gov_pay(c.hid, c.bank, w_pol)
            c.last_gross_cents += w_pol
            gov_outlays_cents += w_pol
            c.job_tenure_qtrs += 1
        for c in edu_incumbents:
            w_edu = max(1, int(round(avg_unskilled_w * 1.15 * c.work_hours_frac)))
            self._gov_pay(c.hid, c.bank, w_edu)
            c.last_gross_cents += w_edu
            gov_outlays_cents += w_edu
            c.job_tenure_qtrs += 1
        school_quality_now = min(1.0, len(edu_incumbents) / max(10.0, 20.0 * pop_scale))

        total_vacancies = 0
        target_guild_map: Dict[str, int] = {}
        target_unsk_map: Dict[str, int] = {}
        n_food_firms = max(1, sum(1 for x in self.firms.values() if x.sector == "FOOD"))
        tot_ll_land_est = sum(c.land_parcels for c in self.citizens.values() if c.alive and c.land_parcels > 0)
        leased_pf_est = tot_ll_land_est / n_food_firms
        avg_soil_est = self.average_soil_quality()
        infra_est = (self.public_infra / 500.0) ** 0.10
        for f in self.firms.values():
            r_loan = self._loan_rate(f.bank)
            k_comp = max(1.0, (f.structures ** 0.4) * (f.machinery ** 0.6))
            p_scale = SECTOR_PROD_SCALE[f.sector]
            sales_cap = 36 if getattr(f, "stocked_out_last_q", False) else (int(f.expected_demand / 1.7) + 4)

            if f.sector == "CONSTRUCTION":
                cost_tr = f.guild_wage_cents * (1.0 + r_loan / 4.0)
                cost_un = f.unskilled_wage_cents * (1.0 + r_loan / 4.0)
                rev_unit = p_scale * f.price_cents * f.tfp() * infra_est * (k_comp ** 0.30)
                g_opt = max(1, min(18, int(((0.385 * rev_unit) / max(1.0, cost_tr)) ** (1.0 / 0.45))))
                u_opt = max(1, min(24, int(((0.315 * rev_unit) / max(1.0, cost_un)) ** (1.0 / 0.55))))
                scale = min(1.0, sales_cap / max(1, g_opt + u_opt))
                tg, tu = max(1, int(round(g_opt * scale))), max(1, int(round(u_opt * scale)))

                tr_w = [wid for wid in f.workers if self.citizens[wid].guild == "TRADES"]
                un_w = [wid for wid in f.workers if self.citizens[wid].guild != "TRADES"]
                while len(tr_w) > tg:
                    lw = self.citizens[tr_w.pop()]
                    lw.employed_at, lw.job_tenure_qtrs = None, 0
                    unemp_pool.append(lw)
                while len(un_w) > tu:
                    lw = self.citizens[un_w.pop()]
                    lw.employed_at, lw.job_tenure_qtrs = None, 0
                    unemp_pool.append(lw)
                f.workers = tr_w + un_w
                f.open_vacancies, f.open_vacancies_unskilled = max(0, tg - len(tr_w)), max(0, tu - len(un_w))
                target_guild_map[f.fid], target_unsk_map[f.fid] = tg, tu
                total_vacancies += f.open_vacancies + f.open_vacancies_unskilled
            else:
                req_g = SECTOR_GUILD[f.sector]
                w_offer = f.unskilled_wage_cents if req_g == "UNSKILLED" else f.guild_wage_cents
                q_cost = w_offer * (1.0 + r_loan / 4.0)
                if f.sector == "FOOD":
                    farm_p_est = f.land_owned + leased_pf_est
                    eff_land_est = max(0.25, farm_p_est * avg_soil_est)
                    leased_sh_est = leased_pf_est / max(1e-6, farm_p_est)
                    retain_est = 1.0 - 0.30 * leased_sh_est
                    num = 0.43 * retain_est * p_scale * f.price_cents * f.tfp() * infra_est * (eff_land_est ** 0.30) * (k_comp ** 0.27)
                    l_opt = int((num / max(1.0, q_cost)) ** (1.0 / 0.57))
                elif f.sector == "MEDICINE":
                    num = 0.75 * p_scale * f.price_cents * (f.tfp() ** 0.25) * (k_comp ** 0.25)
                    l_opt = int((num / max(1.0, q_cost)) ** (1.0 / 0.25))
                else:
                    num = 0.70 * p_scale * f.price_cents * f.tfp() * infra_est * (k_comp ** 0.30)
                    l_opt = int((num / max(1.0, q_cost)) ** (1.0 / 0.30))
                lt = max(1, min(32, l_opt, sales_cap))
                while len(f.workers) > lt:
                    lw = self.citizens[f.workers.pop()]
                    lw.employed_at, lw.job_tenure_qtrs = None, 0
                    unemp_pool.append(lw)
                f.open_vacancies, f.open_vacancies_unskilled = max(0, lt - len(f.workers)), 0
                target_guild_map[f.fid] = lt if req_g != "UNSKILLED" else 0
                target_unsk_map[f.fid] = lt if req_g == "UNSKILLED" else 0
                total_vacancies += f.open_vacancies

        pool_by_guild: Dict[str, List[CitizenV5]] = {g: [] for g in GUILDS}
        for c in unemp_pool:
            pool_by_guild[c.guild].append(c)
        employed_by_guild: Dict[str, List[CitizenV5]] = {g: [] for g in GUILDS}
        for c in alive_adults:
            if c.employed_at in self.firms:
                employed_by_guild[c.guild].append(c)

        vac_by_guild: Dict[str, int] = {g: 0 for g in GUILDS}
        for f in self.firms.values():
            if f.sector == "CONSTRUCTION":
                vac_by_guild["TRADES"] += f.open_vacancies
                vac_by_guild["UNSKILLED"] += f.open_vacancies_unskilled
            else:
                vac_by_guild[SECTOR_GUILD[f.sector]] += f.open_vacancies

        fill_prob_by_guild: Dict[str, float] = {}
        for g in GUILDS:
            theta_g = vac_by_guild[g] / max(1.0, len(pool_by_guild[g]))
            fill_prob_by_guild[g] = 1.0 - math.exp(-1.45 / max(0.15, theta_g))

        def _fill_tier(firm: FirmV5, tier_guild: str, n_open: int, w_offer: int) -> int:
            nonlocal poached_switches
            unfilled = 0
            cands = pool_by_guild[tier_guild]
            v_prob = fill_prob_by_guild[tier_guild]
            for _ in range(n_open):
                if self.ledger.get(firm.fid, "deposit") < (len(firm.workers) + 1) * w_offer:
                    unfilled += 1
                    continue
                hired: CitizenV5 | None = None
                if cands and self.rng.random() < v_prob:
                    hired = cands.pop()
                elif tier_guild == "UNSKILLED":
                    # Long-unemployed guild workers (>=2q out of guild) accept unskilled fallback jobs over UI
                    for alt_g in ("TRADES", "WHITE_COLLAR", "ENG", "MEDICAL"):
                        alt_pool = pool_by_guild[alt_g]
                        idx_alt = next((i for i, x in enumerate(alt_pool) if x.qtrs_out_of_guild >= 2), None)
                        if idx_alt is not None and self.rng.random() < 0.55:
                            hired = alt_pool.pop(idx_alt)
                            break
                if hired is None and employed_by_guild[tier_guild]:
                    sample_n = min(5, len(employed_by_guild[tier_guild]))
                    for cand in self.rng.sample(employed_by_guild[tier_guild], sample_n):
                        if cand.employed_at is None or cand.employed_at == firm.fid:
                            continue
                        cur_w = max(100, self._worker_current_wage(cand))
                        req_gain = self._required_quit_gain(self.ledger.get(cand.hid, "deposit"), natural_wage_est)
                        if (w_offer - cur_w) / cur_w >= req_gain:
                            old_f = self.firms[cand.employed_at]
                            if cand.hid in old_f.workers:
                                old_f.workers.remove(cand.hid)
                            hired = cand
                            poached_switches += 1
                            break
                if hired is not None:
                    hired.employed_at, hired.job_tenure_qtrs = firm.fid, 0
                    firm.workers.append(hired.hid)
                else:
                    unfilled += 1
            return unfilled

        p_mach_est = min((f.price_cents for f in self.firms.values() if f.sector == "MACHINERY"), default=175_00)
        p_struct_est = max(1, int(round(p_con_est / 6.5)))
        unfilled_vacancies = 0
        for f in sorted(self.firms.values(), key=lambda x: x.guild_wage_cents + x.unskilled_wage_cents, reverse=True):
            cur_debt = -self.ledger.get(f.fid, "loan_liab")
            if cur_debt == 0 and self.rng.random() < 0.25:
                chosen_b = self._choose_bank_logit(beta_rate=45.0, use_mortgage=False)
                if chosen_b != f.bank:
                    f.bank = self._switch_entity_bank(f.fid, f.bank, chosen_b)
                    bank_switches += 1
            collat_val = int(round(f.structures * p_struct_est + f.machinery * p_mach_est + f.land_owned * self.land_price_cents))
            ltv_lim_wc = (
                0.42
                if (self._bank_car(f.bank) < 0.095 or self.bank_receivership_qtrs.get(f.bank, 0) > 0)
                else 0.65
            )
            max_wc_debt = int(collat_val * ltv_lim_wc)
            min_wc_car = 0.092 if self.bank_receivership_qtrs.get(f.bank, 0) > 0 else 0.082
            is_zombie_borrower = (f.illiquid_streak >= 1) or (f.age_qtrs >= 6 and f.expected_roi < -0.10)
            need_pay = target_guild_map[f.fid] * f.guild_wage_cents + target_unsk_map[f.fid] * f.unskilled_wage_cents
            cash = self.ledger.get(f.fid, "deposit")
            if (not is_zombie_borrower) and need_pay > cash and cur_debt < max_wc_debt and self._bank_car(f.bank) > min_wc_car:
                self._create_loan(f.bank, f.fid, min(need_pay - cash, max_wc_debt - cur_debt))

            if f.sector == "CONSTRUCTION":
                f.open_vacancies = _fill_tier(f, "TRADES", f.open_vacancies, f.guild_wage_cents)
                f.open_vacancies_unskilled = _fill_tier(f, "UNSKILLED", f.open_vacancies_unskilled, f.unskilled_wage_cents)
                unfilled_vacancies += f.open_vacancies + f.open_vacancies_unskilled
            else:
                req_g = SECTOR_GUILD[f.sector]
                w_off = f.unskilled_wage_cents if req_g == "UNSKILLED" else f.guild_wage_cents
                f.open_vacancies = _fill_tier(f, req_g, f.open_vacancies, w_off)
                unfilled_vacancies += f.open_vacancies

        firm_wages_paid: Dict[str, int] = {fid: 0 for fid in self.firms}
        for f in self.firms.values():
            surviving: List[str] = []
            for wid in f.workers:
                w = self.citizens[wid]
                base_w_pay = (
                    (f.guild_wage_cents if w.guild == "TRADES" else f.unskilled_wage_cents)
                    if f.sector == "CONSTRUCTION"
                    else (f.unskilled_wage_cents if SECTOR_GUILD[f.sector] == "UNSKILLED" else f.guild_wage_cents)
                )
                w_pay = max(1, int(round(base_w_pay * w.work_hours_frac)))
                if self._transfer(f.fid, f.bank, wid, w.bank, w_pay):
                    w.last_gross_cents += w_pay
                    firm_wages_paid[f.fid] += w_pay
                    surviving.append(wid)
                else:
                    w.employed_at, w.job_tenure_qtrs = None, 0
            f.workers = surviving

        # 5. Production, Depreciation & Multi-Firm B2G Procurement (Infrastructure, Public Health & Operations)
        firm_rev = {fid: 0 for fid in self.firms}
        units_sold = {fid: 0.0 for fid in self.firms}
        firm_b2b_cost = {fid: 0 for fid in self.firms}
        firm_out_units = {fid: 0.0 for fid in self.firms}
        landlords = [c for c in self.citizens.values() if c.alive and (c.is_landlord or c.land_parcels > 0)]
        food_firms = [f for f in self.firms.values() if f.sector == "FOOD"]
        tot_ll_land = sum(c.land_parcels for c in landlords)
        leased_per_farm = tot_ll_land / max(1, len(food_firms))
        avg_soil_q = self.average_soil_quality()
        total_land_rent_cents = 0

        energy_firms = [f for f in self.firms.values() if f.sector == "ENERGY"]
        raw_firms = [f for f in self.firms.values() if f.sector == "RAW_MAT"]
        fin_firms = [f for f in self.firms.values() if f.sector == "FINANCE_BIZ"]
        infra_mult = (self.public_infra / 500.0) ** 0.10

        for f in sorted(self.firms.values(), key=lambda x: {"RAW_MAT": 0, "ENERGY": 1, "FINANCE_BIZ": 2}.get(x.sector, 3)):
            in_util = 1.0
            if f.sector not in ("RAW_MAT", "ENERGY") and energy_firms:
                req_e = 0.10 * f.machinery
                got_e = 0.0
                for ef in self._logit_order_firms(energy_firms, beta=6.5, k_sample=4):
                    if req_e - got_e <= 1e-4:
                        break
                    qe = min(req_e - got_e, ef.inventory, self.ledger.get(f.fid, "deposit") / max(1, ef.price_cents))
                    ce = int(round(qe * ef.price_cents))
                    if ce > 0 and self._transfer(f.fid, f.bank, ef.fid, ef.bank, ce):
                        ef.inventory -= qe
                        firm_rev[ef.fid] += ce
                        units_sold[ef.fid] += qe
                        firm_b2b_cost[f.fid] += ce
                        got_e += qe
                in_util = max(0.40, min(1.0, got_e / max(0.01, req_e)))

            if f.sector in ("CONSTRUCTION", "MACHINERY") and raw_firms:
                req_r = 0.15 * f.machinery
                got_r = 0.0
                for rf in self._logit_order_firms(raw_firms, beta=6.5, k_sample=4):
                    if req_r - got_r <= 1e-4:
                        break
                    qr = min(req_r - got_r, rf.inventory, self.ledger.get(f.fid, "deposit") / max(1, rf.price_cents))
                    cr = int(round(qr * rf.price_cents))
                    if cr > 0 and self._transfer(f.fid, f.bank, rf.fid, rf.bank, cr):
                        rf.inventory -= qr
                        firm_rev[rf.fid] += cr
                        units_sold[rf.fid] += qr
                        firm_b2b_cost[f.fid] += cr
                        got_r += qr

            if f.sector != "FINANCE_BIZ" and fin_firms and len(f.workers) >= 2:
                fin_ord = self._logit_order_firms(fin_firms, beta=6.0, k_sample=4)
                if fin_ord:
                    ff = fin_ord[0]
                    qf = min(0.35, ff.inventory, (self.ledger.get(f.fid, "deposit") // 8) / max(1, ff.price_cents))
                    cf_cost = int(round(qf * ff.price_cents))
                    if cf_cost > 0 and self._transfer(f.fid, f.bank, ff.fid, ff.bank, cf_cost):
                        ff.inventory -= qf
                        firm_rev[ff.fid] += cf_cost
                        units_sold[ff.fid] += qf
                        firm_b2b_cost[f.fid] += cf_cost

            k_comp = max(0.5, (f.structures ** 0.4) * (f.machinery ** 0.6))
            p_scale = SECTOR_PROD_SCALE[f.sector]
            if f.sector == "CONSTRUCTION":
                eff_tr, eff_un = 0.0, 0.0
                for hid in f.workers:
                    w = self.citizens[hid]
                    ten = (0.85 if w.job_tenure_qtrs == 0 else 1.0) * w.work_hours_frac
                    if w.guild == "TRADES":
                        eff_tr += w.health * w.guild_proficiency * guild_prod_share["TRADES"] * ten
                    else:
                        eff_un += w.health * ten
                eff_l = ((max(0.15, eff_tr) ** 0.55) * (max(0.15, eff_un) ** 0.45)) if f.workers else 0.0
            else:
                req_g = SECTOR_GUILD[f.sector]
                teach_scale = guild_prod_share[req_g]
                eff_l = sum(
                    self.citizens[hid].health
                    * self.citizens[hid].work_hours_frac
                    * (0.85 if self.citizens[hid].job_tenure_qtrs == 0 else 1.0)
                    * (
                        self.citizens[hid].guild_proficiency * teach_scale
                        if self.citizens[hid].guild == req_g else 0.55
                    )
                    for hid in f.workers
                )

            if eff_l > 0:
                if f.sector == "FOOD":
                    farm_parcels = f.land_owned + leased_per_farm
                    eff_farm_land = max(0.25, farm_parcels * avg_soil_q)
                    out = p_scale * f.tfp() * infra_mult * (eff_farm_land ** 0.30) * ((eff_l * in_util) ** 0.43) * (k_comp ** 0.27)
                    f.inventory += out
                    firm_out_units[f.fid] = out
                    leased_frac = leased_per_farm / max(1e-6, farm_parcels)
                    rent_due = min(
                        self.ledger.get(f.fid, "deposit") // 2,
                        int(round(0.30 * leased_frac * out * f.price_cents)),
                    )
                    if rent_due > 0 and landlords:
                        ll = landlords[(int(f.fid[1:]) * 2654435761) % len(landlords)]
                        if self._transfer(f.fid, f.bank, ll.hid, ll.bank, rent_due):
                            ll.last_gross_cents += rent_due
                            total_land_rent_cents += rent_due
                            firm_b2b_cost[f.fid] += rent_due
                elif f.sector == "MEDICINE":
                    out = p_scale * (f.tfp() ** 0.25) * ((eff_l * in_util) ** 0.75) * (k_comp ** 0.25)
                    f.inventory += out
                    firm_out_units[f.fid] = out
                else:
                    out = p_scale * f.tfp() * infra_mult * ((eff_l * in_util) ** 0.70) * (k_comp ** 0.30)
                    f.inventory += out
                    firm_out_units[f.fid] = out

            f.structures *= (1.0 - DEPR_STRUCT)
            f.machinery *= (1.0 - DEPR_MACH)

        if total_land_rent_cents > 0 and tot_ll_land > 1e-4:
            self.last_avg_rent_per_parcel_cents = max(1, int(round(total_land_rent_cents / tot_ll_land)))

        def gov_buy_sector(sec: str, want_u: float, max_sec_share: float = 0.35) -> float:
            nonlocal gov_outlays_cents
            sec_cands = [f for f in self.firms.values() if f.sector == sec and f.inventory > 0.05]
            sec_firms = self._logit_order_firms(sec_cands, beta=6.0, k_sample=8, include_tail=True)
            tot_avail = sum(f.inventory for f in sec_firms)
            capped_want = min(want_u, tot_avail * max_sec_share)
            got_g = 0.0
            for gf in sec_firms:
                if capped_want - got_g <= 1e-4:
                    break
                qg = min(capped_want - got_g, gf.inventory * 0.55)
                cg = int(round(qg * gf.price_cents))
                if cg > 0:
                    self._gov_pay(gf.fid, gf.bank, cg)
                    gf.inventory -= qg
                    firm_rev[gf.fid] += cg
                    units_sold[gf.fid] += qg
                    gov_outlays_cents += cg
                    got_g += qg
            return got_g

        # Multi-firm Public Infrastructure maintenance & expansion (fixes single-firm procurement bottleneck!)
        infra_decay_loss = self.public_infra * DEPR_INFRA
        self.public_infra *= (1.0 - DEPR_INFRA)
        target_infra = 525.0 * pop_scale * fisc_scale
        want_const_gov = max(
            0.25,
            min(4.5 * fisc_scale, (infra_decay_loss + 0.14 * max(-45.0, target_infra - self.public_infra)) / 7.5),
        )
        got_const_gov = gov_buy_sector("CONSTRUCTION", want_const_gov, max_sec_share=0.35)
        self.public_infra += got_const_gov * 7.5

        # Broadened B2G Input-Output demand: Public-Health Medicine (dampens epidemics) & Municipal Energy
        got_pub_med = gov_buy_sector("MEDICINE", 1.8 * pop_scale * fisc_scale, max_sec_share=0.25)
        gov_buy_sector("ENERGY", 3.2 * pop_scale * fisc_scale, max_sec_share=0.20)

        # 6. Pensions, Tax & Mortgage Servicing (Owner-Occupier & Leveraged BTL REO Foreclosures!)
        tax_rev_cents, foreclosures, btl_foreclosures = 0, 0, 0

        for c in self.citizens.values():
            if not c.alive:
                continue
            if c.retired:
                pen = int(avg_unskilled_w * 0.48)
                self._gov_pay(c.hid, c.bank, pen)
                c.last_gross_cents += pen
                gov_outlays_cents += pen
            elif c.employed_at is None and not c.is_landlord and c.apprentice_in is None:
                ui_ben = int(avg_unskilled_w * 0.34)
                self._gov_pay(c.hid, c.bank, ui_ben)
                c.last_gross_cents += ui_ben
                gov_outlays_cents += ui_ben
            tax_paid = self._collect_tax(c.hid, self.progressive_tax(c.last_gross_cents, self.tax_mult))
            tax_rev_cents += tax_paid
            c.last_net_cents = c.last_gross_cents - tax_paid

            mort_debt = -self.ledger.get(c.hid, "mortgage_liab")
            if mort_debt > 0:
                is_btl_borrower = c.is_landlord or getattr(c, "rental_housing_stock", 0.0) > 0.25
                base_m_yield = self.bank_mort_yield.get(c.bank, self._mortgage_rate(c.bank))
                r_m = (base_m_yield + (0.004 if is_btl_borrower else 0.0)) / 4.0
                m_int = int(round(mort_debt * r_m))
                m_prin = min(mort_debt, max(1_00, mort_debt // (120 if is_btl_borrower else 80)))
                tot_collat_u = c.housing_stock + getattr(c, "rental_housing_stock", 0.0)
                house_mkt_val = int(tot_collat_u * self.house_price_cents)

                # Redeem sovereign T-bills before missing a mortgage payment
                c_dep_m = self.ledger.get(c.hid, "deposit")
                c_tb_m = self.ledger.get(c.hid, "tbills")
                if c_dep_m < m_int + m_prin and c_tb_m > 0:
                    self._redeem_citizen_tbills(c.hid, min(c_tb_m, (m_int + m_prin) - c_dep_m + 200_00))
                    c_dep_m = self.ledger.get(c.hid, "deposit")

                if c_dep_m >= m_int + m_prin:
                    self.ledger.post([
                        (c.hid, "deposit", -(m_int + m_prin)),
                        (c.bank, "deposit_liab", +(m_int + m_prin)),
                        (c.bank, "mortgages", -m_prin),
                        (c.hid, "mortgage_liab", +m_prin),
                        (c.bank, "bank_equity", -m_int),
                        ("Shareholders", "bank_equity_asset", +m_int),
                    ])
                else:
                    # Apply available cash toward interest before testing default
                    if c_dep_m > 0 and m_int > 0:
                        part_int = min(c_dep_m, m_int)
                        self.ledger.post([
                            (c.hid, "deposit", -part_int),
                            (c.bank, "deposit_liab", +part_int),
                            (c.bank, "bank_equity", -part_int),
                            ("Shareholders", "bank_equity_asset", +part_int),
                        ])
                        c_dep_m -= part_int

                    owner_default = (not is_btl_borrower) and (mort_debt > int(1.12 * house_mkt_val)) and (c.employed_at is None)
                    btl_default = is_btl_borrower and (
                        mort_debt > int(0.95 * house_mkt_val)
                        or (c_dep_m == 0 and mort_debt > int(0.68 * house_mkt_val))
                    )
                    if owner_default or btl_default:
                        if is_btl_borrower and getattr(c, "rental_housing_stock", 0.0) > 0.10:
                            seized_units = c.rental_housing_stock
                            c.rental_housing_stock = 0.0
                            btl_foreclosures += 1
                        else:
                            seized_units = c.housing_stock
                            c.housing_stock = 0.0
                        c.listed_dom_qtrs = 0
                        c.listed_ask_unit_cents = 0

                        reo_cands = [x for x in landlords if x.hid != c.hid and x.alive]
                        if reo_cands and seized_units > 0.05:
                            reo_buyer = max(reo_cands, key=lambda x: self.ledger.get(x.hid, "deposit"))
                            reo_price = min(
                                int(seized_units * self.house_price_cents * 0.78),
                                self.ledger.get(reo_buyer.hid, "deposit") // 3,
                            )
                            if reo_price > 0:
                                if reo_buyer.bank == c.bank:
                                    self.ledger.post([
                                        (reo_buyer.hid, "deposit", -reo_price),
                                        (c.bank, "deposit_liab", +reo_price),
                                        (c.bank, "bank_equity", -reo_price),
                                        ("Shareholders", "bank_equity_asset", +reo_price),
                                    ])
                                else:
                                    self._settle_reserves(reo_buyer.bank, reo_price)
                                    self.ledger.post([
                                        (reo_buyer.hid, "deposit", -reo_price),
                                        (reo_buyer.bank, "deposit_liab", +reo_price),
                                        (reo_buyer.bank, "reserves", -reo_price),
                                        (c.bank, "reserves", +reo_price),
                                        (c.bank, "bank_equity", -reo_price),
                                        ("Shareholders", "bank_equity_asset", +reo_price),
                                    ])
                                reo_unit_p = max(1, int(round(reo_price / seized_units)))
                                cleared_housing_trades.append((seized_units, reo_unit_p))
                            reo_buyer.rental_housing_stock += seized_units

                        rem_m_wo = -self.ledger.get(c.hid, "mortgage_liab")
                        # For BTL landlords who still retain their primary residence, only write off debt above 65% of remaining house
                        keep_debt = int(0.65 * c.housing_stock * self.house_price_cents) if c.housing_stock >= 0.50 else 0
                        target_wo = max(0, rem_m_wo - keep_debt)
                        if target_wo > 0:
                            fdic_bailout_cents += self._write_off_bank_claim(
                                c.bank, c.hid, "mortgages", "mortgage_liab", target_wo
                            )
                        foreclosures += 1

        # 7. Order-Book Housing Ask Prices & DOM Markdowns, Rent-vs.-Buy Check & Stone-Geary / CES Allocation
        sec_pool = {
            s: [f for f in self.firms.values() if f.sector == s and f.inventory > 0.05]
            for s in SECTORS
        }

        def _sec_mkt_price(sec: str) -> int:
            pool_s = sec_pool[sec]
            if not pool_s:
                all_s = [f for f in self.firms.values() if f.sector == sec]
                if all_s:
                    return max(1, int(round(sum(f.price_cents for f in all_s) / len(all_s))))
                return SECTOR_INIT_PRICE_CENTS[sec]
            tot_w = sum(0.5 + min(10.0, f.inventory) for f in pool_s)
            return max(1, int(round(sum(f.price_cents * (0.5 + min(10.0, f.inventory)) for f in pool_s) / tot_w)))

        def buy_sec(hh: CitizenV5, sec: str, want: float, budget: int, include_tail: bool = False) -> float:
            if want <= 1e-4 or budget <= 0:
                return 0.0
            got = 0.0
            ordered = self._logit_order_firms(
                sec_pool[sec],
                beta=6.5,
                k_sample=7 if include_tail else 4,
                include_tail=include_tail,
            )
            for s_firm in ordered:
                if want - got <= 1e-4 or budget <= 0:
                    break
                if s_firm.inventory <= 1e-4:
                    continue
                cash = min(budget, self.ledger.get(hh.hid, "deposit"))
                q = min(want - got, s_firm.inventory, cash / max(1, s_firm.price_cents))
                cost = int(round(q * s_firm.price_cents))
                if cost > 0 and self._transfer(hh.hid, hh.bank, s_firm.fid, s_firm.bank, cost):
                    s_firm.inventory -= q
                    firm_rev[s_firm.fid] += cost
                    units_sold[s_firm.fid] += q
                    budget -= cost
                    got += q
            return got

        p_food = _sec_mkt_price("FOOD")
        p_energy = _sec_mkt_price("ENERGY")
        p_tex = _sec_mkt_price("TEXTILES")
        p_con = _sec_mkt_price("CONSTRUCTION")
        p_lux = _sec_mkt_price("LUXURY")
        p_fin = _sec_mkt_price("FINANCE_BIZ")
        p_lux_used = max(1, int(round(p_lux * 0.65)))
        natural_wage_cents = int(round(1.45 * p_food + 1.45 * DEPR_WARDROBE * p_tex + self.rent_price_cents * 0.85))

        rental_providers: List[List[Any]] = []
        total_rental_supply = 0.0
        for ll in landlords:
            ll.rental_housing_stock = getattr(ll, "rental_housing_stock", 0.0) * (1.0 - DEPR_HOUSING)
            if ll.rental_housing_stock > 0.05:
                rental_providers.append([ll, ll.rental_housing_stock])
                total_rental_supply += ll.rental_housing_stock

        # Build decentralized whole-home order book with persistent individual ask prices & quarters-on-market markdowns
        whole_home_listings: List[Dict[str, Any]] = []
        spare_room_rental_supply = 0.0
        used_lux_sellers: List[List[Any]] = []
        btl_fire_sale_listings = 0

        for c in self.citizens.values():
            if not c.alive:
                continue
            c_tb_pre = self.ledger.get(c.hid, "tbills")
            if c_tb_pre > 0 and self.ledger.get(c.hid, "deposit") < int(0.85 * natural_wage_cents):
                self._redeem_citizen_tbills(c.hid, min(c_tb_pre, int(1.5 * natural_wage_cents)))
            c.housing_stock *= (1.0 - DEPR_HOUSING)
            c.extra_whole_homes = [h * (1.0 - DEPR_HOUSING) for h in c.extra_whole_homes if h * (1.0 - DEPR_HOUSING) >= 0.25]
            c.luxury_goods_stock *= (1.0 - DEPR_LUXURY)
            c.last_luxury_service_u = 0.0

            has_active_listing = False
            cur_dep_c = self.ledger.get(c.hid, "deposit")
            cur_mort_c = -self.ledger.get(c.hid, "mortgage_liab")

            # A. Leveraged BTL landlords under ICR squeeze or negative leverage carry actively deleverage via fire-sale listing
            if c.is_landlord and c.rental_housing_stock >= 1.15 and cur_mort_c > int(0.35 * self.house_price_cents):
                btl_r_now = self._mortgage_rate(c.bank) + 0.004
                q_btl_serv = int(round(cur_mort_c * (btl_r_now / 4.0 + 1.0 / 120.0)))
                est_q_rent = int(round(c.rental_housing_stock * self.rent_price_cents * 0.88))
                est_net_yield = (4.0 * self.rent_price_cents * 0.88) / max(100, self.house_price_cents) - 4.0 * DEPR_HOUSING
                neg_carry_squeeze = btl_r_now > max(0.085, est_net_yield + 0.035)
                is_squeezed = (
                    neg_carry_squeeze
                    or (q_btl_serv > int(est_q_rent * 1.05) and cur_dep_c < 3 * q_btl_serv)
                    or cur_mort_c > int(0.78 * (c.housing_stock + c.rental_housing_stock) * self.house_price_cents)
                )
                if is_squeezed:
                    has_active_listing = True
                    if c.listed_dom_qtrs <= 0 or c.listed_ask_unit_cents <= 0:
                        c.listed_dom_qtrs = 1
                        c.listed_ask_unit_cents = max(1, int(round(self.house_price_cents * self.rng.uniform(0.87, 0.94))))
                    else:
                        c.listed_dom_qtrs += 1
                        c.listed_ask_unit_cents = max(1, int(round(c.listed_ask_unit_cents * 0.935)))
                    whole_home_listings.append({
                        "seller": c,
                        "kind": "btl_deleverage",
                        "units": 1.0,
                        "unit_ask_cents": c.listed_ask_unit_cents,
                        "dom_qtrs": c.listed_dom_qtrs,
                        "active": True,
                    })
                    btl_fire_sale_listings += 1

            # B. Distinct inherited / trade-up extra whole houses listed intact with persistent DOM markdowns
            valid_extras = [eh for eh in c.extra_whole_homes if eh >= 0.75]
            if valid_extras and not has_active_listing:
                has_active_listing = True
                if c.listed_dom_qtrs <= 0 or c.listed_ask_unit_cents <= 0:
                    c.listed_dom_qtrs = 1
                    c.listed_ask_unit_cents = max(1, int(round(self.house_price_cents * self.rng.uniform(0.98, 1.06))))
                else:
                    c.listed_dom_qtrs += 1
                    md = 0.940 if cur_dep_c < natural_wage_cents else 0.968
                    c.listed_ask_unit_cents = max(1, int(round(c.listed_ask_unit_cents * md)))
                for eh in valid_extras:
                    whole_home_listings.append({
                        "seller": c,
                        "kind": "extra",
                        "units": eh,
                        "unit_ask_cents": c.listed_ask_unit_cents,
                        "dom_qtrs": c.listed_dom_qtrs,
                        "active": True,
                    })

            # C. Empty-nesters either (1) list their WHOLE large home for downsizing, OR (2) rent out spare rooms/ADUs
            if not c.is_landlord and c.housing_stock >= 1.45:
                fam_eq_pre = 1.0 + 0.45 * len(c.dependents_qtrs)
                des_pre = self._desired_home_units(c, fam_eq_pre, natural_wage_cents)
                spare_u = c.housing_stock - max(1.0, des_pre)
                if len(c.dependents_qtrs) == 0 and spare_u >= 0.35:
                    wants_whole_downsize = (
                        (c.retired or c.employed_at is None)
                        and cur_dep_c < 4 * natural_wage_cents
                        and cur_mort_c < int(0.65 * c.housing_stock * self.house_price_cents)
                    )
                    if wants_whole_downsize and not has_active_listing:
                        has_active_listing = True
                        if c.listed_dom_qtrs <= 0 or c.listed_ask_unit_cents <= 0:
                            c.listed_dom_qtrs = 1
                            c.listed_ask_unit_cents = max(1, int(round(self.house_price_cents * self.rng.uniform(0.98, 1.07))))
                        else:
                            c.listed_dom_qtrs += 1
                            md_d = 0.945 if cur_dep_c < natural_wage_cents else 0.968
                            c.listed_ask_unit_cents = max(1, int(round(c.listed_ask_unit_cents * md_d)))
                        whole_home_listings.append({
                            "seller": c,
                            "kind": "primary_downsize",
                            "units": c.housing_stock,
                            "unit_ask_cents": c.listed_ask_unit_cents,
                            "dom_qtrs": c.listed_dom_qtrs,
                            "active": True,
                        })
                    elif spare_u >= 0.40:
                        rentable_wing = min(1.25, round(spare_u, 2))
                        rental_providers.append([c, rentable_wing])
                        total_rental_supply += rentable_wing
                        spare_room_rental_supply += rentable_wing

            if not has_active_listing:
                c.listed_dom_qtrs = 0
                c.listed_ask_unit_cents = 0

            if c.luxury_goods_stock > 0.35 and cur_dep_c < int(0.60 * natural_wage_cents):
                used_lux_sellers.append([c, round(c.luxury_goods_stock * 0.25, 3)])

        # Order resale listings by imperfect-information noisy ask price so cheaper/marked-down homes clear first
        whole_home_listings.sort(key=lambda lst: lst["unit_ask_cents"] * self.rng.uniform(0.97, 1.03))

        coresident_load: Dict[str, float] = {}
        for c in self.citizens.values():
            pid = getattr(c, "living_with_parent_id", None)
            if c.alive and pid:
                coresident_load[pid] = coresident_load.get(pid, 0.0) + 0.65

        med_frontier_tfp = 1.0 + self.intra_frontier["MEDICINE"] + self.pub_cross_base["MEDICINE"]
        ces_cons_shares: List[float] = []

        births, deaths, new_mortgages, first_time_buyers = 0, 0, 0, 0
        rent_vs_buy_deferrals = 0
        co_residing_adults, active_tenants = 0, 0
        total_rental_units_leased = 0.0
        resale_units_traded = 0.0
        whole_homes_resold, luxury_home_upgrades = 0, 0
        used_lux_traded_u, total_lux_serv_u = 0.0, 0.0
        pub_health_shield = math.exp(-0.38 * got_pub_med)
        epidem = (0.035 * pub_health_shield) if self.rng.random() < 0.08 else 0.0

        # Precompute normalized relative prices for simultaneous Stone-Geary / CES allocation (sigma = 1.55 -> 1 - sigma = -0.55)
        rp_food = max(1e-6, p_food / float(SECTOR_INIT_PRICE_CENTS["FOOD"]))
        rp_energy = max(1e-6, p_energy / float(SECTOR_INIT_PRICE_CENTS["ENERGY"]))
        rp_tex = max(1e-6, p_tex / float(SECTOR_INIT_PRICE_CENTS["TEXTILES"]))
        rp_lux = max(1e-6, p_lux / float(SECTOR_INIT_PRICE_CENTS["LUXURY"]))
        rp_lux_used = max(1e-6, p_lux_used / float(SECTOR_INIT_PRICE_CENTS["LUXURY"]))
        rp_fin = max(1e-6, p_fin / float(SECTOR_INIT_PRICE_CENTS["FINANCE_BIZ"]))
        fwd_real_r = (0.55 * self._deposit_rate() + 0.45 * max(0.0, exp_next_rate - 0.015)) - self.expected_infl
        rp_save = math.exp(-3.2 * fwd_real_r)

        live_hids = [k for k, v in self.citizens.items() if v.alive]
        self.rng.shuffle(live_hids)
        for hid in live_hids:
            c = self.citizens[hid]
            if not c.alive:
                continue
            c.age_qtrs += 1
            age_yrs = c.age_qtrs / 4.0
            fam_eq = 1.0 + 0.45 * len(c.dependents_qtrs)

            c.wardrobe_stock *= (1.0 - DEPR_WARDROBE)

            # Single-Pass Stone-Geary Subsistence + Simultaneous CES Supernumerary Allocation (sigma = 1.55)
            sub_food_u = 0.78 * fam_eq
            sub_en_u = 0.17 * fam_eq
            sub_tex_u = max(0.0, 0.75 * fam_eq - c.wardrobe_stock)
            sub_goods_cost = int(round(sub_food_u * p_food + sub_en_u * p_energy + sub_tex_u * p_tex))
            est_shelter_sub = 0 if c.housing_stock >= 0.20 else int(round(0.80 * fam_eq * self.rent_price_cents))
            min_prec_floor = int(0.70 * natural_wage_cents)

            cur_dep_init = self.ledger.get(hid, "deposit")
            # Supernumerary spendable flow = quarterly disposable income above subsistence + 16% quarterly wealth effect above buffer
            flow_super = max(0, c.last_net_cents - sub_goods_cost - est_shelter_sub)
            wealth_super = int(0.16 * max(0, cur_dep_init - sub_goods_cost - est_shelter_sub - int(1.65 * natural_wage_cents)))
            max_liquid_avail = max(0, cur_dep_init - sub_goods_cost - est_shelter_sub - min_prec_floor)
            pre_super_cash = min(max_liquid_avail, flow_super + wealth_super)
            ces_extra_food_bgt, ces_extra_en_bgt, ces_extra_tex_bgt = 0, 0, 0
            ces_lu_bgt, ces_ln_bgt, ces_sl_bgt, ces_sf_bgt = 0, 0, 0, 0
            sat_goods_max = 4.20 * fam_eq

            if pre_super_cash > 15_00:
                disp_ratio = (pre_super_cash + max(0, cur_dep_init - min_prec_floor) * 0.25) / max(100.0, 1.4 * natural_wage_cents)
                dur_gap_frac = max(0.0, 1.0 - (c.luxury_goods_stock / sat_goods_max))

                w_food_ex = 0.22
                w_energy_ex = 0.10
                w_tex_ex = 0.24 * max(0.0, 1.25 - ((c.wardrobe_stock + sub_tex_u) / fam_eq))
                used_pref = max(0.12, 1.0 - 0.28 * min(2.5, disp_ratio))
                w_lux_used = (0.48 * dur_gap_frac * used_pref) if used_lux_sellers else 0.0
                w_lux_new = 0.72 * dur_gap_frac * (0.55 + 0.45 * min(1.5, disp_ratio))
                w_serv_lux = 0.40 * (1.0 - math.exp(-0.85 * disp_ratio))
                w_serv_fin = 0.33 * (1.0 - math.exp(-0.85 * disp_ratio))

                runway_now = cur_dep_init / max(100.0, float(natural_wage_cents))
                prec_motive = 0.75 / (1.0 + 0.45 * runway_now)
                if c.housing_stock < 0.20 and c.employed_at is not None:
                    target_dp = 0.22 * max(1.0, fam_eq) * self.house_price_cents
                    dp_progress = min(1.2, cur_dep_init / max(100.0, target_dp))
                    dp_motive = 1.25 * max(0.0, 1.08 - 0.78 * dp_progress)
                else:
                    dp_motive = 0.0
                hank_fwd_motive = (
                    8.0 * policy_vol
                    + 2.0 * max(0.0, fwd_tax_delta)
                    + 1.2 * max(0.0, ann_tax_jump)
                    + 4.0 * max(0.0, fwd_rate_delta)
                )
                w_save = max(0.30, 0.42 + prec_motive + dp_motive + hank_fwd_motive)

                t_food = w_food_ex * (rp_food ** -0.55)
                t_en = w_energy_ex * (rp_energy ** -0.55)
                t_tex = w_tex_ex * (rp_tex ** -0.55)
                t_lu = w_lux_used * (rp_lux_used ** -0.55)
                t_ln = w_lux_new * (rp_lux ** -0.55)
                t_sl = w_serv_lux * (rp_lux ** -0.55)
                t_sf = w_serv_fin * (rp_fin ** -0.55)
                t_sv = w_save * (rp_save ** -0.55)
                tot_ces = max(1e-9, t_food + t_en + t_tex + t_lu + t_ln + t_sl + t_sf + t_sv)
                ces_cons_shares.append(1.0 - (t_sv / tot_ces))

                ces_extra_food_bgt = int(pre_super_cash * (t_food / tot_ces))
                ces_extra_en_bgt = int(pre_super_cash * (t_en / tot_ces))
                ces_extra_tex_bgt = int(pre_super_cash * (t_tex / tot_ces))
                ces_lu_bgt = int(pre_super_cash * (t_lu / tot_ces))
                ces_ln_bgt = int(pre_super_cash * (t_ln / tot_ces))
                ces_sl_bgt = int(pre_super_cash * (t_sl / tot_ces))
                ces_sf_bgt = int(pre_super_cash * (t_sf / tot_ces))

            # Execute unified (subsistence + CES above-subsistence) FOOD, ENERGY, and TEXTILES in one pass each
            want_food_tot = sub_food_u + min(0.26 * fam_eq, ces_extra_food_bgt / max(100, p_food))
            bgt_food_tot = min(cur_dep_init, int(round(sub_food_u * p_food * 1.25)) + ces_extra_food_bgt)
            if cur_dep_init <= int(round(sub_food_u * p_food * 1.25)):
                bgt_food_tot = cur_dep_init
            eaten = buy_sec(c, "FOOD", want_food_tot, bgt_food_tot)
            c.nutrition = min(1.0, eaten / (0.94 * fam_eq))

            want_en_tot = sub_en_u + min(0.10 * fam_eq, ces_extra_en_bgt / max(100, p_energy))
            bgt_en_tot = min(self.ledger.get(hid, "deposit") // 3, int(round(sub_en_u * p_energy * 1.25)) + ces_extra_en_bgt)
            buy_sec(c, "ENERGY", want_en_tot, bgt_en_tot)

            want_tex_tot = sub_tex_u + min(max(0.0, 1.15 * fam_eq - (c.wardrobe_stock + sub_tex_u)), ces_extra_tex_bgt / max(100, p_tex))
            if want_tex_tot > 0.01:
                bgt_tex_tot = min(self.ledger.get(hid, "deposit") // 3, int(round(sub_tex_u * p_tex * 1.25)) + ces_extra_tex_bgt)
                c.wardrobe_stock += buy_sec(c, "TEXTILES", want_tex_tot, bgt_tex_tot)

            # Tier 1: Housing Tenure Ladder with Rent-vs.-Buy User-Cost Check & Forward-Guidance Rate-Lock
            effective_shelter = c.housing_stock
            if c.housing_stock < 0.20:
                if self.ledger.get(hid, "loan_liab") == 0 and self.ledger.get(hid, "mortgage_liab") == 0 and self.rng.random() < 0.30:
                    chosen_mb = self._choose_bank_logit(beta_rate=45.0, use_mortgage=True)
                    if chosen_mb != c.bank:
                        c.bank = self._switch_entity_bank(hid, c.bank, chosen_mb)
                        bank_switches += 1

                target_first_home = max(self.MIN_FIRST_HOME_UNITS, fam_eq)
                matching_resale = next(
                    (
                        lst for lst in whole_home_listings
                        if lst["active"]
                        and lst["seller"].alive
                        and lst["seller"].hid != hid
                        and 0.85 * target_first_home <= lst["units"] <= 1.45 * target_first_home
                    ),
                    None,
                )
                total_const_avail = sum(f.inventory for f in sec_pool["CONSTRUCTION"])
                buy_units_plan = matching_resale["units"] if matching_resale is not None else target_first_home
                acq_unit_p = int(matching_resale["unit_ask_cents"]) if matching_resale is not None else p_con
                can_supply_lump = (matching_resale is not None) or (total_const_avail >= target_first_home)

                # Rent-vs.-Buy User-Cost Arbitrage + HANK Forward-Guidance Front-Running
                # Compare net financial user cost + net owner maintenance against market rent * ownership security premium
                spot_m_r = self._mortgage_rate(c.bank)
                lock_m_r = max(0.01, spot_m_r - 0.30 * max(0.0, min(0.04, ann_rate_jump)))
                fwd_lock_urgency = 0.65 * fwd_rate_delta
                q_user_cost_unit = acq_unit_p * max(
                    0.004,
                    (lock_m_r - fwd_lock_urgency) / 4.0 + 0.55 * DEPR_HOUSING - 0.45 * exp_hp_growth_q,
                )
                wealth_cush = self.ledger.get(hid, "deposit") / max(100.0, float(acq_unit_p))
                own_sec_mult = 1.36 + min(0.28, 0.10 * max(0.0, wealth_cush - 0.45))
                rent_vs_buy_ok = q_user_cost_unit <= self.rent_price_cents * own_sec_mult

                approved, cash_down, mort_draw = (False, 0, 0)
                if can_supply_lump:
                    approved, cash_down, mort_draw = self._underwrite_first_home_purchase(
                        c, buy_units_plan, acq_unit_p, subsistence_buf_cents=int(0.8 * natural_wage_cents)
                    )
                    if approved and not rent_vs_buy_ok:
                        approved = False
                        rent_vs_buy_deferrals += 1

                if approved:
                    actual_mort_draw = 0
                    if mort_draw > 0:
                        actual_mort_draw = self._create_mortgage(c.bank, hid, mort_draw)
                        if actual_mort_draw > 0:
                            new_mortgages += 1
                    purchase_budget = cash_down + actual_mort_draw
                    bought_u = 0.0

                    if actual_mort_draw >= mort_draw:
                        if matching_resale is not None:
                            bought_u = self._buy_whole_resale_listing(
                                c, matching_resale, whole_home_listings, purchase_budget, p_con, buy_sec, cleared_housing_trades
                            )
                            if bought_u > 0.0:
                                resale_units_traded += bought_u
                                whole_homes_resold += 1

                        if bought_u == 0.0 and total_const_avail >= target_first_home and purchase_budget > 0:
                            bought_u = buy_sec(c, "CONSTRUCTION", target_first_home, purchase_budget, include_tail=True)
                            if bought_u > 0.0:
                                cleared_housing_trades.append((bought_u, p_con))

                    if bought_u > 0.0:
                        c.housing_stock += bought_u
                        c.living_with_parent_id = None
                        effective_shelter = c.housing_stock
                        first_time_buyers += 1
                    elif actual_mort_draw > 0:
                        self.ledger.post([
                            (c.hid, "deposit", -actual_mort_draw), (c.bank, "deposit_liab", +actual_mort_draw),
                            (c.bank, "mortgages", -actual_mort_draw), (c.hid, "mortgage_liab", +actual_mort_draw),
                        ])
                        new_mortgages -= 1
                if c.housing_stock < 0.20:
                    pid = getattr(c, "living_with_parent_id", None)
                    parent = self.citizens.get(pid) if pid else None
                    parent_ok = (
                        parent is not None and parent.alive and parent.housing_stock >= 0.85
                        and len(c.dependents_qtrs) == 0
                        and c.age_qtrs < 104
                        and (
                            parent.housing_stock
                            / (1.0 + 0.45 * len(parent.dependents_qtrs) + coresident_load.get(pid, 0.0))
                            >= 0.55
                        )
                    )
                    if parent_ok:
                        co_residing_adults += 1
                        effective_shelter = 0.80 * fam_eq
                    else:
                        c.living_with_parent_id = None
                        want_rent_u = max(0.75, 0.85 * fam_eq)
                        cur_dep_rent = self.ledger.get(hid, "deposit")
                        rent_budget = min(cur_dep_rent, max(int(c.last_net_cents * 0.58), int(cur_dep_rent * 0.48)))
                        leased_u = 0.0
                        while want_rent_u - leased_u > 1e-3 and rental_providers and rent_budget > 0:
                            ll_c, av_rent_u = rental_providers[0]
                            if not ll_c.alive or ll_c.hid == hid:
                                rental_providers.pop(0)
                                continue
                            q_lease = min(want_rent_u - leased_u, av_rent_u, rent_budget / max(100, self.rent_price_cents))
                            rent_cost = int(round(q_lease * self.rent_price_cents))
                            if rent_cost <= 0 or not self._transfer(hid, c.bank, ll_c.hid, ll_c.bank, rent_cost):
                                break
                            ll_c.last_gross_cents += rent_cost
                            leased_u += q_lease
                            rent_budget -= rent_cost
                            rental_providers[0][1] -= q_lease
                            if rental_providers[0][1] <= 0.02:
                                rental_providers.pop(0)

                        c.renting_units = leased_u
                        total_rental_units_leased += leased_u
                        if leased_u > 0.1:
                            active_tenants += 1
                        effective_shelter = leased_u
            else:
                desired_home_u = self._desired_home_units(c, fam_eq, natural_wage_cents)
                house_gap = max(0.0, desired_home_u - c.housing_stock)
                traded_up_whole = False
                if house_gap >= 0.65 and not c.is_landlord:
                    lux_listing = next(
                        (
                            lst for lst in whole_home_listings
                            if lst["active"]
                            and lst["seller"].alive
                            and lst["seller"].hid != hid
                            and lst["units"] >= c.housing_stock + 0.55
                            and lst["units"] <= desired_home_u + 0.65
                        ),
                        None,
                    )
                    if lux_listing is not None:
                        lux_unit_ask = int(lux_listing["unit_ask_cents"])
                        lux_cost = int(round(lux_listing["units"] * lux_unit_ask))
                        m_draw_up = 0
                        if c.employed_at is not None and self._bank_car(c.bank) > 0.082:
                            m_draw_up = self._calc_mortgage_draw(hid, lux_listing["units"] - c.housing_stock, lux_unit_ask)
                        avail_up_cash = max(0, self.ledger.get(hid, "deposit") - natural_wage_cents)
                        if avail_up_cash + m_draw_up >= lux_cost:
                            actual_m_draw_up = 0
                            if m_draw_up > 0:
                                actual_m_draw_up = self._create_mortgage(c.bank, hid, m_draw_up)
                                if actual_m_draw_up > 0:
                                    new_mortgages += 1
                            got_lux_home = (
                                self._buy_whole_resale_listing(
                                    c, lux_listing, whole_home_listings, avail_up_cash + actual_m_draw_up, p_con, buy_sec, cleared_housing_trades
                                )
                                if avail_up_cash + actual_m_draw_up >= lux_cost
                                else 0.0
                            )
                            if got_lux_home > 0.0:
                                old_whole_home = c.housing_stock
                                c.housing_stock = got_lux_home
                                if old_whole_home >= 0.80:
                                    c.extra_whole_homes.append(old_whole_home)
                                    c.listed_dom_qtrs = 1
                                    c.listed_ask_unit_cents = max(1, int(round(self.house_price_cents * 1.02)))
                                    whole_home_listings.append({
                                        "seller": c,
                                        "kind": "extra",
                                        "units": old_whole_home,
                                        "unit_ask_cents": c.listed_ask_unit_cents,
                                        "dom_qtrs": 1,
                                        "active": True,
                                    })
                                resale_units_traded += got_lux_home
                                whole_homes_resold += 1
                                luxury_home_upgrades += 1
                                traded_up_whole = True
                            elif actual_m_draw_up > 0:
                                self.ledger.post([
                                    (c.hid, "deposit", -actual_m_draw_up), (c.bank, "deposit_liab", +actual_m_draw_up),
                                    (c.bank, "mortgages", -actual_m_draw_up), (c.hid, "mortgage_liab", +actual_m_draw_up),
                                ])
                                new_mortgages -= 1

                if not traded_up_whole and house_gap > 0.01:
                    if house_gap >= 0.45 and c.employed_at is not None and self._bank_car(c.bank) > 0.082:
                        m_draw = self._calc_mortgage_draw(hid, house_gap, p_con)
                        if m_draw > 0 and self._create_mortgage(c.bank, hid, m_draw) > 0:
                            new_mortgages += 1
                    added_u = buy_sec(c, "CONSTRUCTION", house_gap, int(self.ledger.get(hid, "deposit") * 0.40), include_tail=(house_gap >= 0.5))
                    if added_u >= 0.90:
                        cleared_housing_trades.append((added_u, p_con))
                    if added_u >= 0.45 and c.housing_stock + added_u >= 1.65:
                        luxury_home_upgrades += 1
                    c.housing_stock += added_u
                effective_shelter = c.housing_stock

            # Acute Health Shock & Medical Necessity
            shelter_gap = max(0.0, 0.65 - (effective_shelter / fam_eq))
            leisure_bonus = max(0.0, 1.0 - c.work_hours_frac)
            c.illness_severity = max(0.0, c.illness_severity * 0.78 - 0.035)
            ill_prob = max(0.004, 0.018 + epidem + 0.0010 * max(0.0, age_yrs - 50.0) + 0.08 * shelter_gap - 0.012 * leisure_bonus)
            if self.rng.random() < ill_prob:
                c.illness_severity = min(1.0, c.illness_severity + self.rng.uniform(0.20, 0.55))
            c.health = max(0.05, c.health - 0.003 * max(0.0, (age_yrs - 58.0) / 10.0) - 0.11 * c.illness_severity)
            if c.illness_severity < 0.08 and c.nutrition >= 0.85:
                c.health = min(1.0, c.health + 0.035 + 0.025 * leisure_bonus)

            if c.illness_severity > 0.02:
                med_got = buy_sec(c, "MEDICINE", 0.25 + 1.4 * c.illness_severity, int(self.ledger.get(hid, "deposit") * 0.65))
                if med_got > 0:
                    curable_cap = 1.0 - 0.65 * (med_frontier_tfp ** -0.85)
                    potency = 0.36 * (med_frontier_tfp ** 0.60)
                    c.illness_severity = max(0.0, c.illness_severity - min(c.illness_severity * curable_cap, med_got * potency))
                    c.health = min(1.0, c.health + 0.20 * (med_frontier_tfp ** 0.35) * med_got)

            # Tier 2: Execute CES-Allocated Durable Luxury (Used vs. New) & Services vs. Savings
            new_dur_lux_u = 0.0
            cur_dep_sup = self.ledger.get(hid, "deposit")
            rem_cap = max(0, cur_dep_sup - min_prec_floor)
            if c.nutrition >= 0.80 and rem_cap > 0 and (ces_lu_bgt + ces_ln_bgt + ces_sl_bgt + ces_sf_bgt) > 0:
                tot_lux_plan = max(1, ces_lu_bgt + ces_ln_bgt + ces_sl_bgt + ces_sf_bgt)
                scale_rem = min(1.0, rem_cap / float(tot_lux_plan))
                b_lu = int(ces_lu_bgt * scale_rem)
                max_dur_add = min(1.30, max(0.0, sat_goods_max - c.luxury_goods_stock))
                got_used_u = 0.0
                if b_lu > 0 and max_dur_add > 0.01 and used_lux_sellers:
                    while max_dur_add - got_used_u > 1e-3 and used_lux_sellers and b_lu > 0:
                        ul_seller, av_ul = used_lux_sellers[0]
                        if not ul_seller.alive or ul_seller.hid == hid or ul_seller.luxury_goods_stock <= 0.02:
                            used_lux_sellers.pop(0)
                            continue
                        qu = min(max_dur_add - got_used_u, av_ul, ul_seller.luxury_goods_stock, b_lu / max(100, p_lux_used))
                        cu = int(round(qu * p_lux_used))
                        if cu <= 0 or not self._transfer(hid, c.bank, ul_seller.hid, ul_seller.bank, cu):
                            break
                        ul_seller.luxury_goods_stock = max(0.0, ul_seller.luxury_goods_stock - qu)
                        c.luxury_goods_stock += qu
                        got_used_u += qu
                        used_lux_traded_u += qu
                        b_lu -= cu
                        used_lux_sellers[0][1] -= qu
                        if used_lux_sellers[0][1] <= 0.02:
                            used_lux_sellers.pop(0)

                spill_lu = int(b_lu * 0.55 * min(1.0, (rp_lux / max(0.1, rp_lux_used)) ** -0.55))
                b_ln = int(ces_ln_bgt * scale_rem) + spill_lu
                rem_dur_cap = max(0.0, max_dur_add - got_used_u)
                if b_ln > 0 and rem_dur_cap > 0.01:
                    got_new_dur = buy_sec(c, "LUXURY", rem_dur_cap, b_ln)
                    c.luxury_goods_stock += got_new_dur
                    new_dur_lux_u = got_used_u + got_new_dur
                else:
                    new_dur_lux_u = got_used_u

                b_sl = int(ces_sl_bgt * scale_rem)
                b_sf = int(ces_sf_bgt * scale_rem)
                s_hosp = buy_sec(c, "LUXURY", 0.72 * fam_eq, b_sl) if b_sl > 0 else 0.0
                s_conc = buy_sec(c, "FINANCE_BIZ", 0.65 * fam_eq, b_sf) if b_sf > 0 else 0.0
                c.last_luxury_service_u = s_hosp + s_conc
                total_lux_serv_u += c.last_luxury_service_u

            # Unclamped constant-exponential Gompertz-Makeham base mortality hazard across all adult ages >= 18
            gompertz_h = 0.000045 * math.exp(0.086 * (age_yrs - 18.0))
            hazard_q = (
                0.00010
                + gompertz_h
                + 0.05 * (c.illness_severity ** 2)
                + 0.12 * max(0.0, 0.60 - c.nutrition)
            )
            p_die = 1.0 - math.exp(-hazard_q)
            if self.rng.random() < p_die:
                self._settle_estate_sfc(c)
                deaths += 1
                continue

            kept_kids: List[int] = []
            for ka in c.dependents_qtrs:
                if ka + 1 >= 72:
                    self._graduate_child(c, school_quality=school_quality_now)
                else:
                    kept_kids.append(ka + 1)
            c.dependents_qtrs = kept_kids

            # Fertility tied to realized luxury spending/comfort (durable luxury flow + luxury services + spacious housing)
            if getattr(c, "living_with_parent_id", None) is None:
                if 80 <= c.age_qtrs <= 172 and len(c.dependents_qtrs) < 3 and c.nutrition >= 0.80:
                    lux_goods_flow = 0.16 * c.luxury_goods_stock + new_dur_lux_u
                    lux_serv_flow = c.last_luxury_service_u
                    lux_house_flow = 0.32 * max(0.0, effective_shelter - 0.90 * fam_eq)
                    lux_per_eq = (lux_goods_flow + lux_serv_flow + lux_house_flow) / fam_eq
                    lux_fert_mult = 0.20 + 1.95 * (1.0 - math.exp(-1.55 * lux_per_eq))
                    p_birth = 0.0175 * lux_fert_mult * c.health
                    if self.rng.random() < p_birth:
                        buy_sec(c, "MEDICINE", 0.35, self.ledger.get(hid, "deposit") // 3)
                        c.dependents_qtrs.append(0)
                        births += 1

        # 7A-Crime. Endogenous Crime (SFC Property Redistribution + Physical Destruction) Checked by Policing
        surviving_citizens = [c for c in self.citizens.values() if c.alive]
        police_eff = sum(
            c.health * c.work_hours_frac for c in surviving_citizens if c.employed_at == "GOV_POLICE"
        )
        police_per_100 = (100.0 * police_eff) / max(50, len(surviving_citizens))
        police_deterrence = math.exp(-0.75 * police_per_100)

        affluent_victims = [
            c for c in surviving_citizens
            if self.ledger.get(c.hid, "deposit") > int(1.25 * natural_wage_cents) or c.luxury_goods_stock > 0.65
        ]
        firm_list_crime = list(self.firms.values())
        crime_incidents = 0
        crime_stolen_cents = 0
        crime_destroyed_cents = 0

        for offender in surviving_citizens:
            if offender.retired or offender.is_landlord or str(offender.employed_at).startswith("GOV"):
                continue
            off_dep = self.ledger.get(offender.hid, "deposit")
            is_deprived = (
                offender.employed_at is None
                or offender.nutrition < 0.85
                or off_dep < int(0.35 * natural_wage_cents)
            )
            if not is_deprived:
                continue
            depriv_score = (
                (0.45 if offender.employed_at is None else 0.06)
                + 0.70 * max(0.0, 0.90 - offender.nutrition)
                + (0.35 if off_dep < int(0.35 * natural_wage_cents) else 0.0)
            )
            p_crime = min(0.42, 0.115 * depriv_score * police_deterrence)
            if self.rng.random() >= p_crime:
                continue

            crime_incidents += 1
            if affluent_victims and self.rng.random() < 0.55:
                vic = self.rng.choice(affluent_victims)
                if vic.alive and vic.hid != offender.hid:
                    vic_dep = self.ledger.get(vic.hid, "deposit")
                    steal_c = min(int(vic_dep * 0.055), int(0.42 * natural_wage_cents))
                    if steal_c > 0 and self._transfer(vic.hid, vic.bank, offender.hid, offender.bank, steal_c):
                        crime_stolen_cents += steal_c
                    if vic.luxury_goods_stock > 0.20:
                        lux_hit = vic.luxury_goods_stock * 0.11
                        lux_fenced = lux_hit * 0.60
                        lux_destroyed = lux_hit - lux_fenced
                        vic.luxury_goods_stock = max(0.0, vic.luxury_goods_stock - lux_hit)
                        offender.luxury_goods_stock += lux_fenced
                        crime_stolen_cents += int(round(lux_fenced * p_lux_used))
                        crime_destroyed_cents += int(round(lux_destroyed * p_lux))
                    if vic.housing_stock > 0.50:
                        h_dmg = min(0.030, vic.housing_stock * 0.012)
                        vic.housing_stock -= h_dmg
                        crime_destroyed_cents += int(round(h_dmg * self.house_price_cents))
            elif firm_list_crime:
                vf = self.rng.choice(firm_list_crime)
                till_steal = min(self.ledger.get(vf.fid, "deposit") // 28, int(0.38 * natural_wage_cents))
                if till_steal > 0 and self._transfer(vf.fid, vf.bank, offender.hid, offender.bank, till_steal):
                    firm_rev[vf.fid] = max(0, firm_rev[vf.fid] - till_steal)
                    crime_stolen_cents += till_steal
                if vf.sector != "ENERGY" and vf.inventory > 0.10:
                    inv_dmg = vf.inventory * 0.035
                    vf.inventory -= inv_dmg
                    crime_destroyed_cents += int(round(inv_dmg * vf.price_cents))
                if vf.structures > 1.0:
                    st_dmg = vf.structures * 0.010
                    vf.structures -= st_dmg
                    crime_destroyed_cents += int(round(st_dmg * 350_00))

        # 7B. Leveraged Landlord Buy-To-Let (BTL) Acquisitions, Vacancy-Driven Rent & Order-Book Price Discovery
        landlords = [c for c in self.citizens.values() if c.alive and (c.is_landlord or c.land_parcels > 0)]
        active_whole_listings = [
            lst for lst in whole_home_listings if lst["active"] and lst["seller"].alive
        ]

        rental_vacancy_rate = max(0.0, 1.0 - (total_rental_units_leased / max(0.5, total_rental_supply)))
        if rental_vacancy_rate < 0.07:
            self.rent_price_cents = max(1, int(round(self.rent_price_cents * 1.030)) + 1)
        elif rental_vacancy_rate > 0.14:
            self.rent_price_cents = max(1, int(round(self.rent_price_cents * 0.975)))

        net_rental_yield = (4.0 * self.rent_price_cents) / max(100, self.house_price_cents) - 4.0 * DEPR_HOUSING
        exp_hp_gain_ann = 4.0 * exp_hp_growth_q
        expected_btl_return = net_rental_yield + 0.60 * exp_hp_gain_ann
        btl_mortgages_new = 0

        if landlords and rental_vacancy_rate < 0.12 and net_rental_yield >= 0.45 * self._deposit_rate():
            for ll in landlords:
                maint_need = ll.rental_housing_stock * (DEPR_HOUSING / (1.0 - DEPR_HOUSING))
                if maint_need > 0.005:
                    maint_bgt = max(0, self.ledger.get(ll.hid, "deposit") - 600_00) // 4
                    if maint_bgt > 0:
                        ll.rental_housing_stock += buy_sec(ll, "CONSTRUCTION", maint_need, maint_bgt)

        if landlords and rental_vacancy_rate < 0.10 and net_rental_yield > 0.004 and (
            expected_btl_return > self._deposit_rate() + 0.010
            or (rental_vacancy_rate < 0.04 and net_rental_yield > 0.70 * self._deposit_rate())
        ):
            for ll in sorted(landlords, key=lambda x: self.ledger.get(x.hid, "deposit"), reverse=True)[:10]:
                if self.ledger.get(ll.hid, "loan_liab") == 0 and self.ledger.get(ll.hid, "mortgage_liab") == 0 and self.rng.random() < 0.30:
                    chosen_btl_b = self._choose_bank_logit(beta_rate=45.0, use_mortgage=True)
                    if chosen_btl_b != ll.bank:
                        ll.bank = self._switch_entity_bank(ll.hid, ll.bank, chosen_btl_b)
                        bank_switches += 1

                ll_cash_eq = max(0, self.ledger.get(ll.hid, "deposit") - 1_400_00) // 2
                if ll_cash_eq < int(0.30 * self.house_price_cents):
                    continue

                btl_rate = self._mortgage_rate(ll.bank) + 0.004
                min_btl_car = 0.095 if self.bank_receivership_qtrs.get(ll.bank, 0) > 0 else 0.085
                can_leverage_btl = (
                    self._bank_car(ll.bank) > min_btl_car
                    and expected_btl_return > (btl_rate - 0.40 * fwd_rate_delta) * 0.82
                )

                bought_whole_ll = 0.0
                for lst in active_whole_listings:
                    if not lst["active"] or not lst["seller"].alive or lst["seller"].hid == ll.hid:
                        continue
                    acq_u = float(lst["units"])
                    acq_cost = int(round(acq_u * int(lst["unit_ask_cents"])))
                    btl_draw = 0
                    if can_leverage_btl:
                        cur_m_ll = -self.ledger.get(ll.hid, "mortgage_liab")
                        post_collat = int((ll.housing_stock + ll.rental_housing_stock + acq_u) * self.house_price_cents)
                        max_ltv_btl = max(0, int(0.70 * post_collat) - cur_m_ll)
                        exp_ann_rent = 4.0 * (ll.rental_housing_stock + acq_u) * self.rent_price_cents * max(0.70, 1.0 - rental_vacancy_rate)
                        max_icr_btl = max(0, int(exp_ann_rent / max(0.02, 1.25 * btl_rate)) - cur_m_ll)
                        btl_draw = min(int(0.70 * acq_cost), max_ltv_btl, max_icr_btl)
                    if ll_cash_eq + btl_draw >= acq_cost:
                        actual_btl_draw = 0
                        if btl_draw > 50_00:
                            actual_btl_draw = self._create_mortgage(ll.bank, ll.hid, btl_draw)
                            if actual_btl_draw > 0:
                                new_mortgages += 1
                                btl_mortgages_new += 1
                        got_w = (
                            self._buy_whole_resale_listing(
                                ll, lst, whole_home_listings, ll_cash_eq + actual_btl_draw, p_con, buy_sec, cleared_housing_trades
                            )
                            if ll_cash_eq + actual_btl_draw >= acq_cost
                            else 0.0
                        )
                        if got_w > 0.0:
                            ll.rental_housing_stock += got_w
                            resale_units_traded += got_w
                            whole_homes_resold += 1
                            bought_whole_ll = got_w
                            break
                        elif actual_btl_draw > 0:
                            self.ledger.post([
                                (ll.hid, "deposit", -actual_btl_draw), (ll.bank, "deposit_liab", +actual_btl_draw),
                                (ll.bank, "mortgages", -actual_btl_draw), (ll.hid, "mortgage_liab", +actual_btl_draw),
                            ])
                            new_mortgages -= 1
                            btl_mortgages_new -= 1

                if bought_whole_ll == 0.0 and rental_vacancy_rate < 0.06 and expected_btl_return > 0.75 * self._deposit_rate():
                    btl_draw_new = 0
                    if can_leverage_btl:
                        cur_m_ll2 = -self.ledger.get(ll.hid, "mortgage_liab")
                        post_collat2 = int((ll.housing_stock + ll.rental_housing_stock + 1.0) * self.house_price_cents)
                        max_ltv_btl2 = max(0, int(0.70 * post_collat2) - cur_m_ll2)
                        exp_ann_rent2 = 4.0 * (ll.rental_housing_stock + 1.0) * self.rent_price_cents * max(0.70, 1.0 - rental_vacancy_rate)
                        max_icr_btl2 = max(0, int(exp_ann_rent2 / max(0.02, 1.25 * btl_rate)) - cur_m_ll2)
                        btl_draw_new = min(int(0.70 * p_con), max_ltv_btl2, max_icr_btl2)
                    if ll_cash_eq + btl_draw_new >= p_con and sum(f.inventory for f in sec_pool["CONSTRUCTION"]) >= 1.0:
                        actual_btl_draw_new = 0
                        if btl_draw_new > 50_00:
                            actual_btl_draw_new = self._create_mortgage(ll.bank, ll.hid, btl_draw_new)
                            if actual_btl_draw_new > 0:
                                new_mortgages += 1
                                btl_mortgages_new += 1
                        got_nb = (
                            buy_sec(ll, "CONSTRUCTION", 1.0, ll_cash_eq + actual_btl_draw_new, include_tail=True)
                            if ll_cash_eq + actual_btl_draw_new >= p_con
                            else 0.0
                        )
                        if got_nb > 0.0:
                            ll.rental_housing_stock += got_nb
                            cleared_housing_trades.append((got_nb, p_con))
                        elif actual_btl_draw_new > 0:
                            self.ledger.post([
                                (ll.hid, "deposit", -actual_btl_draw_new), (ll.bank, "deposit_liab", +actual_btl_draw_new),
                                (ll.bank, "mortgages", -actual_btl_draw_new), (ll.hid, "mortgage_liab", +actual_btl_draw_new),
                            ])
                            new_mortgages -= 1
                            btl_mortgages_new -= 1

        # Disintermediation / Deposit Flight: Citizens & landlords shift excess deposits into sovereign T-bills
        # whenever T-bill yield beats bank deposit rates (forcing duration-mismatched banks to sell underwater bonds!)
        r_tbill_ann = max(0.01, self.policy_rate * 0.90)
        tb_spread_over_dep = r_tbill_ann - self._deposit_rate()
        if tb_spread_over_dep > 0.012:
            shift_share = min(0.45, 0.14 + 4.5 * max(0.0, tb_spread_over_dep - 0.012))
            savers_tb = sorted(
                [c for c in self.citizens.values() if c.alive and self.ledger.get(c.hid, "deposit") > int(2.2 * natural_wage_cents)],
                key=lambda x: self.ledger.get(x.hid, "deposit"),
                reverse=True,
            )[:90]
            for sv in savers_tb:
                sv_ex = self.ledger.get(sv.hid, "deposit") - int(2.2 * natural_wage_cents)
                if sv_ex > 250_00:
                    self._buy_citizen_tbills(sv.hid, int(sv_ex * shift_share))
        # Statutory reserve-requirement compliance check (forces reserve-deficient banks to sell bonds at MTM or borrow at Fed window)
        rrr_chk = getattr(self, "reserve_req_rate", 0.10)
        for b_chk in self.banks:
            req_res_b = int(round(max(0, -self.ledger.get(b_chk, "deposit_liab")) * rrr_chk))
            if self.ledger.get(b_chk, "reserves") < req_res_b:
                self._settle_reserves(b_chk, req_res_b)
            fdic_bailout_cents += self._resolve_bank_if_failed(b_chk)

        # Emergent Order-Book House-Price Index Discovery (VWAP of cleared trades + unsold DOM ask pressure)
        prev_hp_cents = self.house_price_cents
        unsold_active = [lst for lst in whole_home_listings if lst["active"] and lst["seller"].alive]
        avg_dom_qtrs = (
            round(sum(lst.get("dom_qtrs", 1) for lst in unsold_active) / len(unsold_active), 2)
            if unsold_active else 0.0
        )
        traded_house_vol = sum(u for u, _ in cleared_housing_trades)
        if traded_house_vol >= 0.25:
            vwap_hp = sum(u * p for u, p in cleared_housing_trades) / traded_house_vol
            alpha_hp = min(0.68, 0.20 + 0.10 * traded_house_vol)
            if len(unsold_active) >= 6:
                best_unsold_ask = min(int(lst["unit_ask_cents"]) for lst in unsold_active)
                vwap_hp = 0.80 * vwap_hp + 0.20 * min(vwap_hp, best_unsold_ask)
            new_hp_cents = int(round((1.0 - alpha_hp) * prev_hp_cents + alpha_hp * vwap_hp))
        elif unsold_active:
            best_unsold_ask = min(int(lst["unit_ask_cents"]) for lst in unsold_active)
            new_hp_cents = int(round(0.84 * prev_hp_cents + 0.16 * min(prev_hp_cents, best_unsold_ask)))
        else:
            tight_drift = 1.012 if rental_vacancy_rate < 0.06 else 0.996
            new_hp_cents = int(round(prev_hp_cents * tight_drift))
        self.house_price_cents = max(1, new_hp_cents)
        hp_growth_q = (self.house_price_cents / max(1, prev_hp_cents)) - 1.0
        self.house_price_growth_history.append(hp_growth_q)
        if len(self.house_price_growth_history) > 8:
            del self.house_price_growth_history[:-8]

        # 8A. Capital Formation (CapEx into MACHINERY + CONSTRUCTION), Marginal Land Expansion & Decoupled R&D
        # Executed BEFORE Step 8B profit/ROI accounting so MACHINERY, CONSTRUCTION & FINANCE_BIZ record 100% of current-quarter sales!
        capex_cents, rd_cents, firm_defaults = 0, 0, 0
        firm_liquidations, firm_entrants = 0, 0
        cleared_parcels_q = 0.0

        p_mach = _sec_mkt_price("MACHINERY")
        p_con_cap = _sec_mkt_price("CONSTRUCTION")
        p_fin_rd = _sec_mkt_price("FINANCE_BIZ")
        p_struct_u = max(1, int(round(p_con_cap / 6.5)))
        avg_eng_w = sum(x.guild_wage_cents for x in self.firms.values() if x.sector == "MACHINERY") / max(
            1, sum(1 for x in self.firms.values() if x.sector == "MACHINERY")
        )
        rd_deflator_cents = max(1, int(round(0.50 * (avg_eng_w / 2.2) + 0.50 * p_fin_rd)))

        mach_sellers = [x for x in self.firms.values() if x.sector == "MACHINERY" and x.inventory > 0.05]
        con_sellers = [x for x in self.firms.values() if x.sector == "CONSTRUCTION" and x.inventory > 0.02]
        fin_service_firms = [
            x for x in self.firms.values() if x.sector == "FINANCE_BIZ" and len(x.workers) > 0
        ] or [x for x in self.firms.values() if x.sector == "FINANCE_BIZ"]
        researcher_pool = [
            c for c in self.citizens.values()
            if c.alive and not c.retired and c.guild in ("ENG", "MEDICAL", "WHITE_COLLAR", "TRADES")
        ]

        def _buy_b2b_capex_pool(
            buyer_id: str,
            buyer_bank: str,
            cands: List[FirmV5],
            budget_cents: int,
        ) -> Tuple[float, int]:
            if budget_cents <= 0 or not cands:
                return 0.0, 0
            rem_b = budget_cents
            tot_q = 0.0
            tot_c = 0
            for sf in self._logit_order_firms(cands, beta=6.5, k_sample=4):
                if rem_b <= 0:
                    break
                if sf.fid == buyer_id or sf.inventory <= 1e-4:
                    continue
                avail_c = min(rem_b, self.ledger.get(buyer_id, "deposit"))
                qk = min(sf.inventory, avail_c / max(1, sf.price_cents))
                cost_k = int(round(qk * sf.price_cents))
                if cost_k > 0 and self._transfer(buyer_id, buyer_bank, sf.fid, sf.bank, cost_k):
                    sf.inventory = max(0.0, sf.inventory - qk)
                    firm_rev[sf.fid] = firm_rev.get(sf.fid, 0) + cost_k
                    units_sold[sf.fid] = units_sold.get(sf.fid, 0.0) + qk
                    rem_b -= cost_k
                    tot_q += qk
                    tot_c += cost_k
            return tot_q, tot_c

        for f in list(self.firms.values()):
            f.last_rd_intensity = 0.0
            wage_bill_8a = firm_wages_paid.get(f.fid, 0)
            if f.sector == "CONSTRUCTION":
                w_buf_8a = (f.guild_wage_cents + f.unskilled_wage_cents) // 2
            else:
                req_g_8a = SECTOR_GUILD[f.sector]
                w_buf_8a = f.unskilled_wage_cents if req_g_8a == "UNSKILLED" else f.guild_wage_cents

            asset_val_8a = max(
                1_00,
                int(round(f.structures * p_struct_u + f.machinery * p_mach + f.land_owned * self.land_price_cents)),
            )
            r_loan_8a = self._loan_rate(f.bank)
            fwd_r_loan = r_loan_8a + 0.45 * fwd_rate_delta
            front_run_capex_bonus = 0.020 if (fwd_rate_delta > 0.015 and r_loan_8a < 0.075) else 0.0
            hurdle = max(
                0.02,
                fwd_r_loan + 0.025 + 0.35 * policy_vol + 0.03 * max(0.0, fwd_tax_delta) - front_run_capex_bonus,
            )

            # 8A-1. Physical CapEx (Farms buy tractors/harvesters from MACHINERY + irrigation/barns from CONSTRUCTION)
            if f.expected_roi > hurdle and f.illiquid_streak == 0:
                want_inv = int(asset_val_8a * min(0.16, 0.04 + 0.35 * (f.expected_roi - hurdle)))
                buf_8a = max(w_buf_8a * 3, wage_bill_8a)
                internal_8a = max(0, self.ledger.get(f.fid, "deposit") - buf_8a)
                ltv_cap_8a = (
                    0.42
                    if (self._bank_car(f.bank) < 0.095 or self.bank_receivership_qtrs.get(f.bank, 0) > 0)
                    else 0.65
                )
                min_car_8a = 0.092 if self.bank_receivership_qtrs.get(f.bank, 0) > 0 else 0.082
                collat_cap_8a = int(asset_val_8a * ltv_cap_8a)
                debt_8a = -self.ledger.get(f.fid, "loan_liab")
                if internal_8a < want_inv and debt_8a < collat_cap_8a and self._bank_car(f.bank) > min_car_8a:
                    self._create_loan(f.bank, f.fid, min(want_inv - internal_8a, collat_cap_8a - debt_8a))

                avail_inv = min(want_inv, max(0, self.ledger.get(f.fid, "deposit") - buf_8a // 2))
                cap_bgt = int(avail_inv * 0.72)
                if cap_bgt > 0:
                    mach_share = 0.55 if f.sector == "FOOD" else 0.75
                    bgt_m = int(cap_bgt * mach_share)
                    bgt_c = cap_bgt - bgt_m

                    qm, spent_m = _buy_b2b_capex_pool(f.fid, f.bank, mach_sellers, bgt_m)
                    if qm > 0.0:
                        f.machinery += qm
                        capex_cents += spent_m
                    elif f.sector == "MACHINERY" and f.inventory > 0.25 and bgt_m > 0:
                        # Self-tooling from own unsold machine inventory when peer MACHINERY firms are stocked out
                        q_self = min(f.inventory * 0.35, bgt_m / max(1, f.price_cents))
                        f.inventory -= q_self
                        f.machinery += q_self

                    qc, spent_c = _buy_b2b_capex_pool(f.fid, f.bank, con_sellers, bgt_c)
                    if qc > 0.0:
                        f.structures += qc * 6.5
                        capex_cents += spent_c

            # 8A-2. Decoupled R&D (50% Skilled Researcher Labor + 50% FINANCE_BIZ Technical/Research Services)
            # Completely independent of MACHINERY physical inventory!
            low_inv_8a = 0.25 if f.sector == "CONSTRUCTION" else 0.60
            if f.illiquid_streak == 0 and (f.expected_roi > hurdle * 0.70 or f.inventory < low_inv_8a):
                roi_drive = min(0.065, 0.015 + 0.16 * max(0.0, f.expected_roi - hurdle * 0.70))
                want_rd = int(asset_val_8a * roi_drive)
                rd_buf = max(w_buf_8a * 2, wage_bill_8a)
                rd_budget = min(want_rd, max(0, self.ledger.get(f.fid, "deposit") - rd_buf) // 3)
                if rd_budget >= 20_00:
                    peer_fin = [x for x in fin_service_firms if x.fid != f.fid]
                    if peer_fin:
                        rd_labor_bgt = rd_budget // 2
                        rd_serv_bgt = rd_budget - rd_labor_bgt
                    else:
                        rd_labor_bgt = rd_budget
                        rd_serv_bgt = 0

                    rd_spent_f = 0
                    own_skilled = [
                        self.citizens[wid] for wid in f.workers
                        if self.citizens[wid].alive and self.citizens[wid].guild != "UNSKILLED"
                    ]
                    if own_skilled:
                        rd_team = own_skilled[: min(3, len(own_skilled))]
                    elif researcher_pool:
                        rd_team = self.rng.sample(researcher_pool, min(2, len(researcher_pool)))
                    else:
                        rd_team = [self.citizens[wid] for wid in f.workers[:2] if self.citizens[wid].alive]

                    if rd_team and rd_labor_bgt > 0:
                        per_res = rd_labor_bgt // len(rd_team)
                        if per_res > 0:
                            for res_c in rd_team:
                                if self._transfer(f.fid, f.bank, res_c.hid, res_c.bank, per_res):
                                    res_c.last_gross_cents += per_res
                                    rd_spent_f += per_res

                    if peer_fin and rd_serv_bgt > 0:
                        p_min_fin = max(1, min(x.price_cents for x in peer_fin))
                        best_fin = max(
                            peer_fin,
                            key=lambda x: -5.0 * ((x.price_cents - p_min_fin) / p_min_fin)
                            - math.log(-math.log(max(1e-9, min(1.0 - 1e-9, self.rng.random())))),
                        )
                        if self._transfer(f.fid, f.bank, best_fin.fid, best_fin.bank, rd_serv_bgt):
                            firm_rev[best_fin.fid] = firm_rev.get(best_fin.fid, 0) + rd_serv_bgt
                            units_sold[best_fin.fid] = units_sold.get(best_fin.fid, 0.0) + (
                                rd_serv_bgt / max(1, best_fin.price_cents)
                            )
                            rd_spent_f += rd_serv_bgt

                    if rd_spent_f > 0:
                        self._record_within_firm_rd(f, rd_spent_f, rd_deflator_cents)
                        rd_cents += rd_spent_f

        # 8A-3. Expansion of Cultivated Land onto Progressively More Marginal Parcels (or Rewilding if Unprofitable)
        q_marg_now = self.marginal_soil_quality()
        avg_sq_now = self.average_soil_quality()
        marg_parcel_val = int(round(self.land_price_cents * (q_marg_now / max(0.10, avg_sq_now))))
        clear_con_u = 0.25 / max(0.20, q_marg_now)
        clear_mach_u = 1.25 / max(0.20, q_marg_now)
        clear_cost_cents = max(1_00, int(round(clear_con_u * p_con_cap + clear_mach_u * p_mach)))

        def _develop_marginal_land(payer_id: str, payer_bank: str, max_bgt: int, max_dp: float) -> float:
            nonlocal capex_cents, cleared_parcels_q
            rem_cap_dp = max(0.0, min(max_dp, 12.0 - cleared_parcels_q))
            if rem_cap_dp <= 0.02 or max_bgt < int(0.05 * clear_cost_cents):
                return 0.0
            spend_plan = min(max_bgt, int(round(rem_cap_dp * clear_cost_cents)))
            if spend_plan <= 0:
                return 0.0
            _, sp_con = _buy_b2b_capex_pool(payer_id, payer_bank, con_sellers, int(spend_plan * 0.60))
            _, sp_mac = _buy_b2b_capex_pool(payer_id, payer_bank, mach_sellers, spend_plan - int(spend_plan * 0.60))
            tot_clear_spent = sp_con + sp_mac
            if tot_clear_spent <= 0:
                return 0.0
            dp_added = round(tot_clear_spent / float(clear_cost_cents), 4)
            if dp_added <= 0.0:
                return 0.0
            capex_cents += tot_clear_spent
            cleared_parcels_q += dp_added
            return dp_added

        if marg_parcel_val > int(1.05 * clear_cost_cents):
            # Profitable farms invest directly in clearing marginal acreage (reducing their leased-land rent share)
            for ff_ag in sorted(
                [x for x in self.firms.values() if x.sector == "FOOD" and x.illiquid_streak == 0],
                key=lambda x: self.ledger.get(x.fid, "deposit"),
                reverse=True,
            )[:8]:
                if cleared_parcels_q >= 12.0:
                    break
                wb_ag = max(ff_ag.unskilled_wage_cents * 3, firm_wages_paid.get(ff_ag.fid, 0) * 2)
                ag_surplus = max(0, self.ledger.get(ff_ag.fid, "deposit") - wb_ag) // 3
                dp_f = _develop_marginal_land(ff_ag.fid, ff_ag.bank, ag_surplus, max_dp=2.0)
                if dp_f > 0.0:
                    ff_ag.land_owned += dp_f
                    self.cultivated_land += dp_f

            # Liquid landlords also clear marginal parcels for agricultural leasing when land value exceeds clearing cost
            if marg_parcel_val > int(1.08 * clear_cost_cents) and cleared_parcels_q < 12.0:
                for ll_ag in sorted(landlords, key=lambda x: self.ledger.get(x.hid, "deposit"), reverse=True)[:6]:
                    if cleared_parcels_q >= 12.0:
                        break
                    ll_surp = max(0, self.ledger.get(ll_ag.hid, "deposit") - 2_800_00) // 4
                    dp_l = _develop_marginal_land(ll_ag.hid, ll_ag.bank, ll_surp, max_dp=2.0)
                    if dp_l > 0.0:
                        ll_ag.land_parcels += dp_l
                        self.cultivated_land += dp_l
        elif marg_parcel_val < int(0.55 * clear_cost_cents) and self.cultivated_land > self.TOTAL_LAND + 0.10:
            # Sub-marginal cultivated upland gradually rewilds back toward the 1,000 prime valley parcels
            excess_marg = self.cultivated_land - self.TOTAL_LAND
            target_abandon = min(excess_marg, 0.005 * excess_marg)
            if target_abandon > 1e-4 and self.cultivated_land > 0:
                frac_drop = target_abandon / self.cultivated_land
                actual_removed = 0.0
                for c_h in self.citizens.values():
                    if c_h.alive and c_h.land_parcels > 0.0:
                        rm_c = c_h.land_parcels * frac_drop
                        c_h.land_parcels -= rm_c
                        actual_removed += rm_c
                for f_h in self.firms.values():
                    if f_h.land_owned > 0.0:
                        rm_f = f_h.land_owned * frac_drop
                        f_h.land_owned -= rm_f
                        actual_removed += rm_f
                self.cultivated_land -= actual_removed

        # 8B. Full-Revenue Demand Learning, Debt Service / Bankruptcy, Exact All-Sector ROI & Unclamped Pricing
        mach_sellers = [f for f in self.firms.values() if f.sector == "MACHINERY" and f.inventory > 0.05]
        for idx_f, f in enumerate(list(self.firms.values())):
            if f.fid not in self.firms:
                continue
            f.age_qtrs += 1
            ending_inv_before_reset = f.inventory
            low_inv_thresh = 0.25 if f.sector == "CONSTRUCTION" else 0.60
            f.stocked_out_last_q = ending_inv_before_reset < low_inv_thresh

            if f.sector == "FOOD":
                f.inventory *= 0.75
            elif f.sector == "RAW_MAT":
                f.inventory *= 0.985
            elif f.sector == "ENERGY":
                f.inventory = 0.0

            # 8-Quarter Hommes-Zhu / Poledna Rolling Sample Autocorrelation AR(1) Demand Learning (includes Step 8A CapEx/R&D!)
            eff_sold = max(units_sold.get(f.fid, 0.0), firm_rev.get(f.fid, 0) / max(1, f.price_cents))
            f.demand_history.append(max(0.5, eff_sold))
            if len(f.demand_history) > 8:
                del f.demand_history[:-8]
            f.expected_demand = max(0.5, sac_ar1_forecast(f.demand_history, f.expected_demand, window=8))
            if f.sector == "CONSTRUCTION":
                w_buf_unit = (f.guild_wage_cents + f.unskilled_wage_cents) // 2
            else:
                req_g = SECTOR_GUILD[f.sector]
                w_buf_unit = f.unskilled_wage_cents if req_g == "UNSKILLED" else f.guild_wage_cents
            wage_bill = firm_wages_paid.get(f.fid, 0)

            debt = -self.ledger.get(f.fid, "loan_liab")
            r_loan = self._loan_rate(f.bank)
            int_due = int(round(debt * (r_loan / 4.0)))
            if int_due > 0:
                f_dep_now = self.ledger.get(f.fid, "deposit")
                if f_dep_now >= int_due:
                    f.illiquid_streak = 0
                    self.ledger.post([
                        (f.fid, "deposit", -int_due), (f.bank, "deposit_liab", +int_due),
                        (f.bank, "bank_equity", -int_due), ("Shareholders", "bank_equity_asset", +int_due),
                    ])
                    # Healthy cash-rich firms amortize excess bank debt
                    post_int_cash = self.ledger.get(f.fid, "deposit")
                    safe_buf = max(w_buf_unit * 4, wage_bill * 2)
                    if post_int_cash > safe_buf + 500_00 and debt > 0:
                        amort = min(debt, (post_int_cash - safe_buf) // 6)
                        if amort > 0:
                            self.ledger.post([
                                (f.fid, "deposit", -amort), (f.bank, "deposit_liab", +amort),
                                (f.bank, "loans", -amort), (f.fid, "loan_liab", +amort),
                            ])
                            debt -= amort
                else:
                    f.illiquid_streak += 1
                    if f_dep_now > 0:
                        self.ledger.post([
                            (f.fid, "deposit", -f_dep_now), (f.bank, "deposit_liab", +f_dep_now),
                            (f.bank, "bank_equity", -f_dep_now), ("Shareholders", "bank_equity_asset", +f_dep_now),
                        ])
                    liq_asset_val = int(
                        f.structures * p_struct_u * 0.75
                        + f.machinery * p_mach * 0.70
                        + f.inventory * f.price_cents * 0.55
                        + f.land_owned * self.land_price_cents
                    )
                    sec_count_now = sum(1 for x in self.firms.values() if x.sector == f.sector)
                    is_bankrupt = (
                        f.age_qtrs >= 3
                        and sec_count_now > 4
                        and firm_liquidations < 6
                        and (
                            debt > max(6_500_00, int(1.08 * liq_asset_val))
                            or (f.illiquid_streak >= 2 and debt > 4_200_00)
                            or (len(f.workers) == 0 and f.illiquid_streak >= 2 and debt > 2_500_00)
                        )
                    )
                    if is_bankrupt:
                        # 1. Release all employees cleanly
                        for wid in list(f.workers):
                            w_emp = self.citizens.get(wid)
                            if w_emp is not None and w_emp.employed_at == f.fid:
                                w_emp.employed_at, w_emp.job_tenure_qtrs = None, 0
                        f.workers.clear()
                        for c_chk in self.citizens.values():
                            if c_chk.employed_at == f.fid:
                                c_chk.employed_at, c_chk.job_tenure_qtrs = None, 0

                        # 2. Apply any residual firm cash to loan principal
                        rem_f_cash = self.ledger.get(f.fid, "deposit")
                        rem_f_debt = -self.ledger.get(f.fid, "loan_liab")
                        if rem_f_cash > 0 and rem_f_debt > 0:
                            pay_f = min(rem_f_cash, rem_f_debt)
                            self.ledger.post([
                                (f.fid, "deposit", -pay_f), (f.bank, "deposit_liab", +pay_f),
                                (f.bank, "loans", -pay_f), (f.fid, "loan_liab", +pay_f),
                            ])
                            rem_f_cash -= pay_f
                            rem_f_debt -= pay_f
                        if rem_f_cash > 0 and landlords:
                            self._transfer(f.fid, f.bank, landlords[0].hid, landlords[0].bank, rem_f_cash)

                        # 3. Auction salvageable capital, inventory & any farm-owned land to recover bank debt
                        peer_buyers = [
                            p for p in self.firms.values()
                            if p.fid != f.fid and self.ledger.get(p.fid, "deposit") > 2_500_00
                        ]
                        if peer_buyers and rem_f_debt > 0:
                            buyer_f = max(
                                peer_buyers,
                                key=lambda p: (p.sector == f.sector, self.ledger.get(p.fid, "deposit")),
                            )
                            avail_bf = max(0, self.ledger.get(buyer_f.fid, "deposit") - 1_800_00) // 3
                            land_salv = int(f.land_owned * self.land_price_cents * 0.80) if buyer_f.sector == "FOOD" else 0
                            salvage_v = int(f.structures * 0.65 * p_struct_u * 0.65 + f.machinery * 0.50 * p_mach * 0.65) + land_salv
                            liq_p = min(rem_f_debt, avail_bf, salvage_v)
                            if liq_p > 0:
                                if buyer_f.bank == f.bank:
                                    self.ledger.post([
                                        (buyer_f.fid, "deposit", -liq_p),
                                        (f.bank, "deposit_liab", +liq_p),
                                        (f.bank, "loans", -liq_p),
                                        (f.fid, "loan_liab", +liq_p),
                                    ])
                                else:
                                    self._settle_reserves(buyer_f.bank, liq_p)
                                    self.ledger.post([
                                        (buyer_f.fid, "deposit", -liq_p),
                                        (buyer_f.bank, "deposit_liab", +liq_p),
                                        (buyer_f.bank, "reserves", -liq_p),
                                        (f.bank, "reserves", +liq_p),
                                        (f.bank, "loans", -liq_p),
                                        (f.fid, "loan_liab", +liq_p),
                                    ])
                                buyer_f.structures += f.structures * 0.65
                                buyer_f.machinery += f.machinery * 0.50
                                if buyer_f.sector == f.sector:
                                    buyer_f.inventory += f.inventory * 0.50
                                if buyer_f.sector == "FOOD" and f.land_owned > 0.0:
                                    buyer_f.land_owned += f.land_owned
                                    f.land_owned = 0.0
                                rem_f_debt -= liq_p

                        # Conserve any remaining farm-owned cultivated parcels via foreclosure sale/transfer to landlords
                        if f.land_owned > 0.0:
                            if landlords:
                                ll_land_buyer = max(landlords, key=lambda x: self.ledger.get(x.hid, "deposit"))
                                rem_f_debt = -self.ledger.get(f.fid, "loan_liab")
                                ll_pay = min(
                                    rem_f_debt,
                                    int(round(f.land_owned * self.land_price_cents * 0.80)),
                                    max(0, self.ledger.get(ll_land_buyer.hid, "deposit") - 1_200_00) // 3,
                                )
                                if ll_pay > 0:
                                    if ll_land_buyer.bank == f.bank:
                                        self.ledger.post([
                                            (ll_land_buyer.hid, "deposit", -ll_pay),
                                            (f.bank, "deposit_liab", +ll_pay),
                                            (f.bank, "loans", -ll_pay),
                                            (f.fid, "loan_liab", +ll_pay),
                                        ])
                                    else:
                                        self._settle_reserves(ll_land_buyer.bank, ll_pay)
                                        self.ledger.post([
                                            (ll_land_buyer.hid, "deposit", -ll_pay),
                                            (ll_land_buyer.bank, "deposit_liab", +ll_pay),
                                            (ll_land_buyer.bank, "reserves", -ll_pay),
                                            (f.bank, "reserves", +ll_pay),
                                            (f.bank, "loans", -ll_pay),
                                            (f.fid, "loan_liab", +ll_pay),
                                        ])
                                ll_land_buyer.land_parcels += f.land_owned
                                f.land_owned = 0.0
                            else:
                                fallback_food = next(
                                    (x for x in self.firms.values() if x.fid != f.fid and x.sector == "FOOD"),
                                    None,
                                )
                                if fallback_food is not None:
                                    fallback_food.land_owned += f.land_owned
                                    f.land_owned = 0.0
                                else:
                                    any_alive = next((c for c in self.citizens.values() if c.alive), None)
                                    if any_alive is not None:
                                        any_alive.land_parcels += f.land_owned
                                        any_alive.is_landlord = True
                                        f.land_owned = 0.0

                        # 4. Write off unpaid residual loan directly against bank equity -> triggers bank failure if CAR < 3.0%!
                        rem_f_debt = -self.ledger.get(f.fid, "loan_liab")
                        if rem_f_debt > 0:
                            fdic_bailout_cents += self._write_off_bank_claim(
                                f.bank, f.fid, "loans", "loan_liab", rem_f_debt
                            )

                        # 5. Remove liquidated firm cleanly and spawn a private-equity-backed entrant
                        self.ledger.balances.pop((f.fid, "deposit"), None)
                        self.ledger.balances.pop((f.fid, "loan_liab"), None)
                        old_sec = f.sector
                        if f in mach_sellers:
                            mach_sellers.remove(f)
                        del self.firms[f.fid]
                        firm_defaults += 1
                        firm_liquidations += 1

                        min_sec_floor = 12 if old_sec == "FOOD" else (8 if old_sec in ("CONSTRUCTION", "ENERGY", "MACHINERY") else 6)
                        rem_in_old = sum(1 for x in self.firms.values() if x.sector == old_sec)
                        need_floor_entry = rem_in_old < min_sec_floor
                        if need_floor_entry:
                            entry_sec = old_sec
                        else:
                            cand_secs = list(SECTORS)
                            max_roi = max(sec_rois[s] for s in cand_secs)
                            # Exact shift-invariant softmax with zero exponent clamp (6*(roi - max_roi) <= 0)
                            sec_weights = [math.exp(6.0 * (sec_rois[s] - max_roi)) for s in cand_secs]
                            tot_sw = sum(sec_weights)
                            draw_u = self.rng.random() * tot_sw
                            acc_sw = 0.0
                            entry_sec = cand_secs[0]
                            for s_cand, sw in zip(cand_secs, sec_weights):
                                acc_sw += sw
                                if draw_u <= acc_sw:
                                    entry_sec = s_cand
                                    break

                        # Venture investors only replace above-floor firms when expected sector ROI clears risk-free T-bill yield
                        vc_hurdle = max(0.05, r_tbill_ann + 0.025)
                        if need_floor_entry or sec_rois[entry_sec] >= vc_hurdle:
                            spawned, ent_capex = self._spawn_entrant_firm(
                                entry_sec, mach_sellers, firm_rev=firm_rev, units_sold=units_sold
                            )
                            if spawned is not None:
                                firm_entrants += 1
                                capex_cents += ent_capex
                        continue

            # Exact All-Sector Operating Profit & Unclamped Expected ROI:
            # Includes 100% of Step 8A CapEx/R&D revenues, and subtracts wages, B2B inputs, leased land rent, interest & depreciation!
            depr_cents = int(round(f.structures * DEPR_STRUCT * p_struct_u + f.machinery * DEPR_MACH * p_mach))
            b2b_cost = firm_b2b_cost.get(f.fid, 0)
            profit = firm_rev.get(f.fid, 0) - wage_bill - b2b_cost - int_due - depr_cents
            asset_val = max(
                1_00,
                int(round(f.structures * p_struct_u + f.machinery * p_mach + f.land_owned * self.land_price_cents)),
            )
            f.expected_roi = (profit * 4.0) / float(asset_val)

            # Unclamped Cost- & Inventory-Driven Goods Pricing (no artificial dollar floors or ceilings!)
            out_q = firm_out_units.get(f.fid, 0.0)
            unit_cost_cents = (
                (wage_bill + b2b_cost + int_due + depr_cents) / max(0.25, out_q)
                if out_q > 0.05
                else float(f.price_cents) * 0.92
            )
            if ending_inv_before_reset < low_inv_thresh:
                f.price_cents = max(1, int(round(f.price_cents * 1.028)) + 1)
            elif ending_inv_before_reset > f.expected_demand * 0.65:
                if f.price_cents > int(unit_cost_cents * 1.03):
                    f.price_cents = max(1, int(round(f.price_cents * 0.972)))
                elif ending_inv_before_reset > f.expected_demand * 1.65 or f.illiquid_streak >= 1:
                    f.price_cents = max(1, int(round(f.price_cents * 0.985)))

            # Unclamped Labor Wage Adjustment
            if f.sector == "CONSTRUCTION":
                if f.open_vacancies > 0:
                    step_g = 1.018 if pool_by_guild["TRADES"] else 1.006
                    f.guild_wage_cents = max(1, int(round(f.guild_wage_cents * step_g)) + 1)
                elif profit < 0 and ending_inv_before_reset > f.expected_demand:
                    f.guild_wage_cents = max(1, int(round(f.guild_wage_cents * 0.995)))
                if f.open_vacancies_unskilled > 0:
                    step_u = 1.016 if pool_by_guild["UNSKILLED"] else 1.005
                    f.unskilled_wage_cents = max(1, int(round(f.unskilled_wage_cents * step_u)) + 1)
                elif profit < 0 and ending_inv_before_reset > f.expected_demand:
                    f.unskilled_wage_cents = max(1, int(round(f.unskilled_wage_cents * 0.995)))
            else:
                req_g = SECTOR_GUILD[f.sector]
                if f.open_vacancies > 0:
                    has_pool = bool(pool_by_guild[req_g])
                    if req_g == "UNSKILLED":
                        f.unskilled_wage_cents = max(1, int(round(f.unskilled_wage_cents * (1.016 if has_pool else 1.005))) + 1)
                    else:
                        f.guild_wage_cents = max(1, int(round(f.guild_wage_cents * (1.018 if has_pool else 1.006))) + 1)
                elif profit < 0 and ending_inv_before_reset > f.expected_demand:
                    if req_g == "UNSKILLED":
                        f.unskilled_wage_cents = max(1, int(round(f.unskilled_wage_cents * 0.995)))
                    else:
                        f.guild_wage_cents = max(1, int(round(f.guild_wage_cents * 0.995)))

            surplus = self.ledger.get(f.fid, "deposit") - max(w_buf_unit * 4, wage_bill * 2)
            if f.illiquid_streak == 0 and profit > 0 and surplus > 250_00 and landlords:
                div = int(surplus * 0.40)
                owner = landlords[idx_f % len(landlords)]
                if self._transfer(f.fid, f.bank, owner.hid, owner.bank, div):
                    owner.last_gross_cents += div

        # Check bank solvency after Step 8B debt write-offs and deposit flows
        for b in self.banks:
            fdic_bailout_cents += self._resolve_bank_if_failed(b)
            tot_credit_b = max(1_00, self.ledger.get(b, "loans") + self.ledger.get(b, "mortgages"))
            q_loss_rate = min(0.025, self.bank_q_losses_cents.get(b, 0) / float(tot_credit_b))
            self.bank_loss_ema[b] = 0.80 * self.bank_loss_ema.get(b, 0.0025) + 0.20 * q_loss_rate

        # Spontaneous VC startup entry during high-ROI expansions (shrinks in Volcker crunches, expands with pop/booms)
        post_sec_rois = {
            s: sum(f.expected_roi for f in self.firms.values() if f.sector == s)
            / max(1, sum(1 for f in self.firms.values() if f.sector == s))
            for s in SECTORS
        }
        best_post_sec = max(SECTORS, key=lambda s: post_sec_rois[s])
        max_firms_cap = max(180, int(round(186 * pop_scale)))
        if len(self.firms) < max_firms_cap and post_sec_rois[best_post_sec] > max(avg_r_loan + 0.08, r_tbill_ann + 0.08) and self.rng.random() < 0.35:
            sp_ent, sp_capex = self._spawn_entrant_firm(best_post_sec, mach_sellers)
            if sp_ent is not None:
                firm_entrants += 1
                capex_cents += sp_capex

        self._diffuse_rd_absorptive(prev_intra)

        for c in self.citizens.values():
            if not c.alive or c.guild == "UNSKILLED" or c.retired:
                continue
            home_s = GUILD_HOME_SECTOR[c.guild]
            if c.employed_at in self.firms and self.firms[c.employed_at].sector == home_s:
                c.qtrs_out_of_guild = 0
                c.guild_proficiency = min(1.50, c.guild_proficiency * 1.004)
            else:
                c.qtrs_out_of_guild += 1
                if c.qtrs_out_of_guild > 4:
                    sec_rd_excess = self.intra_frontier[home_s] + self.pub_cross_base[home_s]
                    atrophy = min(0.15, 0.022 * sec_rd_excess + 0.65 * self.last_rd_velocity[home_s])
                    c.guild_proficiency = max(0.35, c.guild_proficiency * (1.0 - atrophy))

        self.validate_sfc()

        alive_all = [c for c in self.citizens.values() if c.alive]
        owners_cnt = sum(1 for c in alive_all if c.housing_stock >= 0.20 or c.is_landlord)
        homeownership_pct = round(100.0 * owners_cnt / max(1, len(alive_all)), 1)
        unemp = sum(
            1 for c in alive_all
            if not c.retired and not c.is_landlord and c.apprentice_in is None
            and c.health >= 0.45 and c.employed_at is None
        )
        avg_rel_p = sum(
            f.price_cents / SECTOR_INIT_PRICE_CENTS[f.sector] for f in self.firms.values()
        ) / max(1, len(self.firms))
        new_cpi = avg_rel_p * 100.0
        infl_ann = ((new_cpi / max(1e-6, self.price_index)) - 1.0) * 400.0
        self.infl_history.append(infl_ann / 100.0)
        if len(self.infl_history) > 8:
            del self.infl_history[:-8]
        self.expected_infl = sac_ar1_forecast(self.infl_history, self.expected_infl, window=8)
        self.price_index = new_cpi
        luxury_mpc = (sum(ces_cons_shares) / len(ces_cons_shares)) if ces_cons_shares else 0.35

        state = {
            "quarter": self.quarter,
            "fed_rate_pct": pol["announced_fed_rate_pct"],
            "top_tax_pct": pol["top_bracket_4_pct"],
            "unemployed": unemp,
            "unfilled_vacancies": unfilled_vacancies,
            "land_price_usd": round(self.land_price_cents / 100.0, 1),
            "house_price_usd": round(self.house_price_cents / 100.0, 1),
            "mortgages_total_k": round(
                (self.ledger.get("BankA", "mortgages") + self.ledger.get("BankB", "mortgages")) / 100_000.0, 2
            ),
            "foreclosures": foreclosures + firm_defaults,
            "inflation_ann_pct": round(infl_ann, 2),
            "capex_rd_k": round((capex_cents + rd_cents) / 100_000.0, 2),
            "bank_car_pct": round(50.0 * (self._bank_car("BankA") + self._bank_car("BankB")), 2),
            "med_frontier_tfp": round(1.0 + self.intra_frontier["MEDICINE"] + self.pub_cross_base["MEDICINE"], 4),
            "economy_mean_tfp": round(sum(f.tfp() for f in self.firms.values()) / max(1, len(self.firms)), 4),
        }
        working_adults = [
            c for c in alive_all
            if not c.retired and not c.is_landlord and c.employed_at is not None
        ]
        avg_hours_pct = (
            round(100.0 * sum(c.work_hours_frac for c in working_adults) / len(working_adults), 1)
            if working_adults else 100.0
        )
        mean_lux_stock = round(
            sum(c.luxury_goods_stock for c in alive_all) / max(1, len(alive_all)), 2
        )
        n_gov_police = sum(1 for c in alive_all if c.employed_at == "GOV_POLICE")
        n_gov_edu = sum(1 for c in alive_all if c.employed_at == "GOV_EDU")
        total_tbills_k = round(-self.ledger.get("Treasury", "tbill_liab") / 100_000.0, 2)
        priv_tbills_cents = (
            self.ledger.get("BankA", "tbills")
            + self.ledger.get("BankB", "tbills")
            + sum(self.ledger.get(c.hid, "tbills") for c in alive_all)
        )
        diag = {
            "homeownership_pct": homeownership_pct,
            "active_tenants": active_tenants,
            "co_residing_young_adults": co_residing_adults,
            "first_time_homebuyers": first_time_buyers,
            "rent_vs_buy_deferrals": rent_vs_buy_deferrals,
            "whole_homes_resold": whole_homes_resold,
            "unsold_home_listings": len(unsold_active),
            "avg_listing_dom_qtrs": avg_dom_qtrs,
            "btl_mortgages_new": btl_mortgages_new,
            "btl_fire_sale_listings": btl_fire_sale_listings,
            "btl_foreclosures": btl_foreclosures,
            "spare_room_rental_supply_u": round(spare_room_rental_supply, 2),
            "luxury_home_upgrades": luxury_home_upgrades,
            "market_rent_usd": round(self.rent_price_cents / 100.0, 2),
            "rental_vacancy_pct": round(rental_vacancy_rate * 100.0, 1),
            "new_mortgages": new_mortgages,
            "resale_units_traded": round(resale_units_traded, 2),
            "mean_luxury_goods_stock": mean_lux_stock,
            "used_luxury_resold_u": round(used_lux_traded_u, 2),
            "luxury_services_u": round(total_lux_serv_u, 2),
            "avg_work_hours_pct": avg_hours_pct,
            "leisure_reducers": leisure_reducers,
            "public_infra": round(self.public_infra, 2),
            "gov_police": n_gov_police,
            "gov_teachers": n_gov_edu,
            "crime_incidents": crime_incidents,
            "crime_stolen_usd": round(crime_stolen_cents / 100.0, 1),
            "crime_destroyed_usd": round(crime_destroyed_cents / 100.0, 1),
            "tbills_total_k": total_tbills_k,
            "tbills_private_k": round(priv_tbills_cents / 100_000.0, 2),
            "tbill_interest_k": round(tbill_interest_cents / 100_000.0, 2),
            "active_firms": len(self.firms),
            "firm_liquidations": firm_liquidations,
            "firm_entrants": firm_entrants,
            "bank_switches": bank_switches,
            "fwd_rate_exp_pct": round(exp_next_rate * 100.0, 2),
            "poached_switches": poached_switches,
            "voluntary_quits": voluntary_quits,
            "edu_quits": edu_quits,
            "rd_active_firms": sum(1 for f in self.firms.values() if f.last_rd_intensity > 0),
            "luxury_mpc_pct": round(luxury_mpc * 100.0, 1),
            "fdic_bailout_k": round(fdic_bailout_cents / 100_000.0, 2),
            "bank_failures": self.last_bank_failures,
            "bank_failures_cum": sum(self.bank_failures_total.values()),
            "bail_in_haircut_k": round(self.last_bail_in_cents / 100_000.0, 2),
            "shareholder_levy_k": round(self.last_shareholder_levy_cents / 100_000.0, 2),
            "fdic_assessments_k": round(self.last_fdic_assessments_cents / 100_000.0, 2),
            "fdic_fund_k": round(self.ledger.get("FDIC", "tsa_fed") / 100_000.0, 2),
            "fdic_deficit_k": round(self.fdic_deficit_cents / 100_000.0, 2),
            "cultivated_land_parcels": round(self.cultivated_land, 2),
            "marginal_soil_quality": round(self.marginal_soil_quality(), 4),
            "average_soil_quality": round(self.average_soil_quality(), 4),
            "land_cleared_parcels_q": round(cleared_parcels_q, 3),
            "farm_owned_land_parcels": round(sum(f.land_owned for f in self.firms.values()), 2),
        }
        self.history.append(state)
        return state, diag

    def validate_sfc(self) -> None:
        super().validate_sfc()
        for c in self.citizens.values():
            if not c.alive:
                assert getattr(c, "rental_housing_stock", 0.0) == 0.0, f"Dead citizen {c.hid} holds rental stock!"
                assert c.housing_stock == 0.0, f"Dead citizen {c.hid} holds owner housing stock!"
                assert len(getattr(c, "extra_whole_homes", ())) == 0, f"Dead citizen {c.hid} holds extra whole homes!"
                assert getattr(c, "luxury_goods_stock", 0.0) == 0.0, f"Dead citizen {c.hid} holds luxury goods stock!"
            else:
                pid = getattr(c, "living_with_parent_id", None)
                if pid is not None:
                    assert self.citizens[pid].alive, f"Citizen {c.hid} co-resides with deceased parent {pid}!"
__EOF_AB_SFC_V53_PAYLOAD__

cat > manual_policy_sim_v53.py <<'__EOF_AB_SFC_V53_PAYLOAD__'
"""
manual_policy_sim_v53.py
Runs MacroEconomyV53 from scratch (default: 10 years / 40 quarters) with manual control over:
  1. Federal Reserve Policy Interest Rate (`fed_rate_pct`: 0.0% .. 25.0%)
  2. Progressive Income Tax Schedule (`top_tax_pct`: scales all 4 brackets via `tax_mult = top_tax / 38.0`)
  3. Statutory Commercial Bank Reserve Requirement Ratio (`reserve_req_pct`: 0.0% .. 40.0%)

Supports batch runs, scheduled mid-decade regime changes (`--schedule`), JSON export,
and a live turn-by-turn interactive REPL (`--interactive`).
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from clean_sfc_v5_3 import MacroEconomyV53


class ControllableMacroEconomyV53(MacroEconomyV53):
    """
    Extends MacroEconomyV53 with:
      - Manual / scheduled overrides for Fed interest rate, 4-bracket tax multiplier, and Reserve Requirement.
      - Binding Reserve Requirement Ratio (`reserve_req_rate`): protects required reserves in interbank
        lending, widens bank loan/mortgage spreads when reserve coverage approaches the statutory floor,
        and gates unpenalized credit expansion when excess reserves run dry.
    """

    def __init__(
        self,
        world_seed: int = 42,
        nat_seed: int = 90042,
        init_reserve_req_pct: float = 10.0,
        init_gov_spend_mult: float = 1.0,
    ) -> None:
        self.reserve_req_rate: float = max(0.0, min(0.50, init_reserve_req_pct / 100.0))
        self._manual_fed_pct: Optional[float] = None
        self._manual_top_tax_pct: Optional[float] = None
        self._manual_rrr_pct: Optional[float] = None
        self._manual_gov_spend_mult: Optional[float] = None
        super().__init__(world_seed=world_seed, nat_seed=nat_seed)
        self.gov_spend_mult = max(0.35, min(2.00, float(init_gov_spend_mult)))

    def set_manual_policy(
        self,
        fed_rate_pct: Optional[float] = None,
        top_tax_pct: Optional[float] = None,
        tax_mult: Optional[float] = None,
        reserve_req_pct: Optional[float] = None,
        gov_spend_mult: Optional[float] = None,
    ) -> Dict[str, float]:
        """
        Locks in manual overrides for subsequent quarters. Pass `None` to leave a lever unchanged,
        or call `clear_manual_policy()` to return to stochastic exogenous announcements.
        """
        if fed_rate_pct is not None:
            self._manual_fed_pct = round(max(0.0, min(25.0, float(fed_rate_pct))), 2)
        if top_tax_pct is not None:
            self._manual_top_tax_pct = round(max(0.0, min(65.0, float(top_tax_pct))), 2)
        elif tax_mult is not None:
            self._manual_top_tax_pct = round(max(0.0, min(65.0, 38.0 * float(tax_mult))), 2)
        if reserve_req_pct is not None:
            self._manual_rrr_pct = round(max(0.0, min(50.0, float(reserve_req_pct))), 2)
            self.reserve_req_rate = self._manual_rrr_pct / 100.0
        if gov_spend_mult is not None:
            self._manual_gov_spend_mult = round(max(0.35, min(2.00, float(gov_spend_mult))), 2)
            self.gov_spend_mult = self._manual_gov_spend_mult

        self._pending_policy = None
        return self.announce_next_policy()

    def clear_manual_policy(self) -> None:
        """Releases manual overrides back to the simulator's stochastic exogenous process."""
        self._manual_fed_pct = None
        self._manual_top_tax_pct = None
        self._manual_rrr_pct = None
        self._manual_gov_spend_mult = None
        self.gov_spend_mult = 1.0
        self._pending_policy = None

    def _bank_reserve_ratio(self, bank: str) -> float:
        dep_liab = max(1_00, -self.ledger.get(bank, "deposit_liab"))
        reserves = max(0, self.ledger.get(bank, "reserves"))
        return reserves / dep_liab

    def _required_reserves_cents(self, bank: str, extra_deposit_cents: int = 0) -> int:
        dep_liab = max(0, -self.ledger.get(bank, "deposit_liab")) + max(0, extra_deposit_cents)
        return int(round(self.reserve_req_rate * dep_liab))

    def _settle_reserves(self, needy: str, needed: int) -> None:
        """Liquidates bonds at MTM price first, then protects statutory required reserves (`RRR * deposit_liab`) in interbank lending."""
        have = self.ledger.get(needy, "reserves")
        if have >= needed:
            return
        short = needed - have
        short -= self._liquidate_bank_tbills_mtm(needy, short)
        if short <= 0:
            return
        other = "BankB" if needy == "BankA" else "BankA"
        other_floor = max(80_000_00, self._required_reserves_cents(other))
        excess = max(0, self.ledger.get(other, "reserves") - other_floor)
        ib = min(short, excess)
        if ib > 0:
            self.ledger.post([
                (other, "reserves", -ib), (needy, "reserves", +ib),
                (other, "ib_asset", +ib), (needy, "ib_liab", -ib),
            ])
            short -= ib
        if short > 0:
            self.ledger.post([
                ("Fed", "discount_loans", +short), (needy, "fed_borrowing", -short),
                (needy, "reserves", +short), ("Fed", "reserve_liab", -short),
            ])

    def _loan_rate(self, bank: str) -> float:
        """Combines Fed policy rate + Basel CAR equity spread + Statutory Reserve-Requirement liquidity spread."""
        base_rate = super()._loan_rate(bank)
        if self.reserve_req_rate <= 0.0:
            return base_rate
        res_ratio = self._bank_reserve_ratio(bank)
        buffer_target = self.reserve_req_rate * 1.15
        if res_ratio >= buffer_target:
            return base_rate
        liq_shortfall = (buffer_target - res_ratio) / max(0.02, buffer_target)
        return base_rate + min(0.08, 0.055 * liq_shortfall)

    def _max_reserve_compliant_credit(self, bank: str, requested_cents: int) -> int:
        """
        Caps new endogenous deposit creation when a bank sits below its statutory reserve ratio,
        allowing partial discount-window expansion only if Basel CAR is strong (> 9.5%).
        """
        if requested_cents <= 0 or self.reserve_req_rate <= 0.001:
            return max(0, requested_cents)
        reserves = max(0, self.ledger.get(bank, "reserves"))
        cur_dep = max(0, -self.ledger.get(bank, "deposit_liab"))
        max_total_dep = int(reserves / self.reserve_req_rate)
        headroom = max(0, max_total_dep - cur_dep)
        if headroom >= requested_cents:
            return requested_cents
        fallback = int((requested_cents - headroom) * 0.25) if self._bank_car(bank) > 0.095 else 0
        return headroom + fallback

    def _create_loan(self, bank: str, borrower: str, cents: int) -> int:
        allowed = self._max_reserve_compliant_credit(bank, cents) if self.quarter > 0 else cents
        return super()._create_loan(bank, borrower, allowed)

    def _create_mortgage(self, bank: str, hid: str, cents: int) -> int:
        allowed = self._max_reserve_compliant_credit(bank, cents) if self.quarter > 0 else cents
        return super()._create_mortgage(bank, hid, allowed)

    def announce_next_policy(self) -> Dict[str, float]:
        if self._pending_policy is not None:
            return self._pending_policy

        pol = dict(super().announce_next_policy())
        if self._manual_fed_pct is not None:
            pol["announced_fed_rate_pct"] = self._manual_fed_pct
        if self._manual_top_tax_pct is not None:
            pol["top_bracket_4_pct"] = self._manual_top_tax_pct
            pol["announced_tax_mult"] = round(self._manual_top_tax_pct / 38.0, 4)
        if self._manual_rrr_pct is not None:
            self.reserve_req_rate = self._manual_rrr_pct / 100.0
        if self._manual_gov_spend_mult is not None:
            self.gov_spend_mult = self._manual_gov_spend_mult

        pol["announced_reserve_req_pct"] = round(self.reserve_req_rate * 100.0, 2)
        pol["announced_gov_spend_mult"] = round(self.gov_spend_mult, 2)
        self._pending_policy = pol
        return self._pending_policy

    def step_town(self) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        state, diag = super().step_town()
        avg_res_pct = round(50.0 * (self._bank_reserve_ratio("BankA") + self._bank_reserve_ratio("BankB")), 2)
        diag["reserve_req_pct"] = round(self.reserve_req_rate * 100.0, 2)
        diag["actual_reserve_ratio_pct"] = avg_res_pct
        diag["gov_spend_mult"] = round(self.gov_spend_mult, 2)
        return state, diag


def parse_policy_schedule(spec: str) -> Dict[int, Dict[str, float]]:
    schedule: Dict[int, Dict[str, float]] = {}
    if not spec.strip():
        return schedule
    alias_map = {
        "fed": "fed_rate_pct",
        "rate": "fed_rate_pct",
        "tax": "top_tax_pct",
        "tax_top": "top_tax_pct",
        "rrr": "reserve_req_pct",
        "res": "reserve_req_pct",
        "gov": "gov_spend_mult",
    }
    for block in spec.split(";"):
        block = block.strip()
        if not block:
            continue
        q_str, kv_str = block.split(":", 1)
        q_num = int(q_str.strip())
        updates: Dict[str, float] = {}
        for item in kv_str.split(","):
            k, v = item.split("=", 1)
            canon_k = alias_map.get(k.strip().lower(), k.strip())
            updates[canon_k] = float(v.strip())
        schedule[q_num] = updates
    return schedule


def print_quarter_row(state: Dict[str, Any], diag: Dict[str, Any], show_header: bool = False) -> None:
    if show_header:
        print(
            f"{'Qtr':>4} | {'Fed%':>5} | {'Tax%':>5} | {'RRR%':>5} | {'GovX':>4} | "
            f"{'U / V':>7} | {'House$':>7} | {'Rent$':>6} | {'Own%':>5} | "
            f"{'Infra':>6} | {'Crimes':>6} | {'TBill$k':>7} | {'MeanTFP':>7}"
        )
        print("-" * 112)
    uv = f"{int(state['unemployed']):>2}/{int(state['unfilled_vacancies']):<2}"
    print(
        f"Q{state['quarter']:<3} | {state['fed_rate_pct']:>5.2f} | {state['top_tax_pct']:>5.1f} | "
        f"{diag['reserve_req_pct']:>5.1f} | {diag.get('gov_spend_mult', 1.0):>4.2f} | "
        f"{uv:>7} | {state['house_price_usd']:>7.1f} | {diag['market_rent_usd']:>6.2f} | "
        f"{diag['homeownership_pct']:>5.1f} | {diag.get('public_infra', 500.0):>6.1f} | "
        f"{diag.get('crime_incidents', 0):>6d} | {diag.get('tbills_total_k', 0.0):>7.1f} | "
        f"{state['economy_mean_tfp']:>7.4f}"
    )


def run_interactive_repl(sim: ControllableMacroEconomyV53, total_quarters: int) -> List[Dict[str, Any]]:
    print("\n=== AB-SFC v5.3 Interactive Policy Desk ===")
    print("Commands at any prompt:")
    print("  [Enter] or 'step [N]'   -> Advance 1 (or N) quarters")
    print("  'fed=5.5 tax=42 rrr=15' -> Manually lock Fed rate %, Top Tax %, and/or Reserve Req %")
    print("  'auto'                  -> Release manual locks back to stochastic exogenous policy")
    print("  'quit'                  -> Exit simulation\n")

    records: List[Dict[str, Any]] = []
    printed_header = False

    while sim.quarter < total_quarters:
        pol = sim.announce_next_policy()
        cmd = input(
            f"[Next Q{sim.quarter + 1} | Announced Fed={pol['announced_fed_rate_pct']}% "
            f"Tax={pol['top_bracket_4_pct']}% RRR={pol['announced_reserve_req_pct']}%] > "
        ).strip()

        steps_to_run = 1
        if cmd.lower() in ("q", "quit", "exit"):
            break
        elif cmd.lower() == "auto":
            sim.clear_manual_policy()
            print("  -> Released manual overrides (stochastic policy active).")
            continue
        elif cmd.lower().startswith("step"):
            parts = cmd.split()
            steps_to_run = int(parts[1]) if len(parts) > 1 else 1
        elif "=" in cmd:
            updates: Dict[str, float] = {}
            for tok in cmd.replace(",", " ").split():
                if "=" in tok:
                    k, v = tok.split("=", 1)
                    k = k.lower()
                    if k in ("fed", "rate"):
                        updates["fed_rate_pct"] = float(v)
                    elif k in ("tax", "tax_top"):
                        updates["top_tax_pct"] = float(v)
                    elif k in ("rrr", "res", "reserve"):
                        updates["reserve_req_pct"] = float(v)
                    elif k in ("gov", "gov_spend"):
                        updates["gov_spend_mult"] = float(v)
            new_p = sim.set_manual_policy(**updates)
            print(f"  -> Locked policy: {new_p}")
            continue

        for _ in range(min(steps_to_run, total_quarters - sim.quarter)):
            st, dg = sim.step_town()
            print_quarter_row(st, dg, show_header=not printed_header)
            printed_header = True
            records.append({"state": st, "diagnostics": dg})

    return records


def main() -> None:
    parser = argparse.ArgumentParser(description="10-Year AB-SFC v5.3 Simulator with Manual Policy Controls")
    parser.add_argument("--years", type=int, default=10, help="Horizon in years (default: 10 = 40 quarters)")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--fed", type=float, default=None, help="Manual Fed interest rate %% (e.g. 4.5)")
    parser.add_argument("--tax-top", type=float, default=None, help="Manual top income tax bracket %% (e.g. 38.0)")
    parser.add_argument("--reserve-req", type=float, default=10.0, help="Initial Reserve Requirement %% (default: 10.0)")
    parser.add_argument("--gov-spend", type=float, default=1.0, help="Government spending multiplier (default: 1.0)")
    parser.add_argument(
        "--schedule",
        type=str,
        default="",
        help="Optional quarter-keyed regime changes, e.g. '21:fed=12.0,tax_top=50,rrr=22,gov=0.6'",
    )
    parser.add_argument("--interactive", action="store_true", help="Launch live turn-by-turn policy REPL")
    parser.add_argument("--out-json", type=str, default="results/manual_10yr_run.json")
    args = parser.parse_args()

    total_quarters = args.years * 4
    sim = ControllableMacroEconomyV53(
        world_seed=args.seed,
        nat_seed=args.seed + 90_000,
        init_reserve_req_pct=args.reserve_req,
        init_gov_spend_mult=args.gov_spend,
    )

    if args.fed is not None or args.tax_top is not None or args.gov_spend != 1.0:
        sim.set_manual_policy(
            fed_rate_pct=args.fed,
            top_tax_pct=args.tax_top,
            reserve_req_pct=args.reserve_req,
            gov_spend_mult=args.gov_spend,
        )

    if args.interactive:
        records = run_interactive_repl(sim, total_quarters)
    else:
        sched = parse_policy_schedule(args.schedule)
        records = []
        print(f"Running ControllableMacroEconomyV53 from scratch for {args.years} years ({total_quarters} quarters)...")
        for q in range(1, total_quarters + 1):
            if q in sched:
                sim.set_manual_policy(**sched[q])
            if (q + 1) in sched:
                nxt = sched[q + 1]
                sim.set_forward_guidance(
                    fed_rate_pct=nxt.get("fed_rate_pct"),
                    top_tax_pct=nxt.get("top_tax_pct"),
                )
            st, dg = sim.step_town()
            print_quarter_row(st, dg, show_header=(q == 1))
            records.append({"state": st, "diagnostics": dg})

    out_p = Path(args.out_json)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(records, indent=2), encoding="utf-8")
    print(f"\nSaved {len(records)}-quarter trajectory (SFC verified $0.00 drift) -> {out_p}")


if __name__ == "__main__":
    main()
__EOF_AB_SFC_V53_PAYLOAD__

cat > explorer_v53.py <<'__EOF_AB_SFC_V53_PAYLOAD__'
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

from clean_sfc_v5_0 import SECTORS, GUILDS, GUILD_HOME_SECTOR
from manual_policy_sim_v53 import ControllableMacroEconomyV53, parse_policy_schedule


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


def compute_period_life_expectancy_yrs(alive_citizens: List[Any]) -> float:
    """
    Computes actuarial period life expectancy at age 18 (18 + e_18) in years
    from the current cross-sectional health/nutrition state and unclamped constant-exponential Gompertz hazard.
    """
    if not alive_citizens:
        return 75.0
    mean_ill = sum(c.illness_severity ** 2 for c in alive_citizens) / len(alive_citizens)
    mean_mal = sum(max(0.0, 0.60 - c.nutrition) for c in alive_citizens) / len(alive_citizens)
    surv = 1.0
    exp_qtrs_above_18 = 0.0
    for age_q in range(72, 501):
        age_yrs = age_q / 4.0
        gompertz_h = 0.000045 * math.exp(0.086 * (age_yrs - 18.0))
        hazard_q = 0.00010 + gompertz_h + 0.05 * mean_ill + 0.12 * mean_mal
        p_die_q = 1.0 - math.exp(-hazard_q)
        exp_qtrs_above_18 += surv
        surv *= (1.0 - p_die_q)
        if surv < 1e-5:
            break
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
) -> str:
    parts: List[str] = []
    if auto_policy:
        parts.append("Stochastic Policy")
    else:
        if fed is not None:
            parts.append(f"Fed={fed:.1f}%")
        if tax_top is not None:
            parts.append(f"Tax={tax_top:.1f}%")
        if reserve_req is not None:
            parts.append(f"RRR={reserve_req:.1f}%")
        if gov_spend is not None:
            parts.append(f"Gov={gov_spend:.2f}x")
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
        elif any(v is not None for v in (fed, tax_top, reserve_req, gov_spend)):
            sim.set_manual_policy(
                fed_rate_pct=fed,
                top_tax_pct=tax_top,
                reserve_req_pct=reserve_req,
                gov_spend_mult=gov_spend,
            )
    else:
        init_rrr = 10.0 if reserve_req is None else reserve_req
        init_gov = 1.0 if gov_spend is None else gov_spend
        sim = ControllableMacroEconomyV53(
            world_seed=seed,
            nat_seed=seed + 90_000,
            init_reserve_req_pct=init_rrr,
            init_gov_spend_mult=init_gov,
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
        period_le = compute_period_life_expectancy_yrs(alive_c)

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
        food_workers = sum(len(f.workers) for f in food_firms)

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

        # Wealth Distributions
        deposits_usd = sorted(
            (sim.ledger.get(c.hid, "deposit") + sim.ledger.get(c.hid, "tbills")) / 100.0
            for c in alive_c
        )
        net_worths_usd = sorted(
            (
                sim.ledger.get(c.hid, "deposit")
                + sim.ledger.get(c.hid, "tbills")
                + sim.ledger.get(c.hid, "loan_liab")
                + sim.ledger.get(c.hid, "mortgage_liab")
                + int((c.housing_stock + sum(c.extra_whole_homes) + c.rental_housing_stock) * sim.house_price_cents)
                + int(c.land_parcels * sim.land_price_cents)
            ) / 100.0
            for c in alive_c
        )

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

        # 5-Guild Labor Cross-Section
        guild_rows: Dict[str, Dict[str, Any]] = {}
        avg_unsk_w = round(
            (sum(f.unskilled_wage_cents for f in sim.firms.values()) / max(1, len(sim.firms))) / 100.0, 2
        )
        for g in GUILDS:
            gc = [c for c in alive_c if not c.retired and not c.is_landlord and c.guild == g]
            emp_gc = sum(1 for c in gc if c.employed_at is not None)
            app_gc = sum(1 for c in alive_c if c.apprentice_in == g)
            unemp_gc = sum(1 for c in gc if c.employed_at is None and c.apprentice_in is None and c.health >= 0.45)
            if g == "UNSKILLED":
                w_usd = avg_unsk_w
            else:
                hs = GUILD_HOME_SECTOR[g]
                hf = [f for f in sim.firms.values() if f.sector == hs]
                w_usd = round((sum(f.guild_wage_cents for f in hf) / max(1, len(hf))) / 100.0, 2) if hf else 0.0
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
                "networth_gini": compute_gini(net_worths_usd),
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
    policy_desc = _format_policy_desc(
        parent_branch, fork_year, fed, tax_top, reserve_req, gov_spend, auto_policy, schedule_spec
    )
    branch_meta = {
        "name": branch_name,
        "parent_branch": parent_branch,
        "fork_year": fork_year,
        "fork_quarter": start_q,
        "policy_desc": policy_desc,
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
    }
    return {"branch_meta": branch_meta, "summary": summary, "quarters": quarters_data}


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>AB-SFC v5.3+ Multi-Branch Macro & Micro Explorer</title>
  <script src="https://www.gstatic.com/antigravity/web/dev/tailwindcss.min.js"></script>
</head>
<body class="bg-[var(--background)] text-[var(--foreground)] antialiased p-3 sm:p-5 m-0">
  <div class="max-w-7xl mx-auto space-y-3.5 min-w-0">
    <!-- Header, Branch Switcher & Quarter Scrubber -->
    <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-3.5 sm:p-4 space-y-3">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <div class="min-w-0">
          <div class="flex items-center gap-2 flex-wrap">
            <h1 class="text-base sm:text-lg font-semibold tracking-tight">AB-SFC v5.3+ Multi-Branch Explorer</h1>
            <span id="sfcBadge" class="text-xs px-2 py-0.5 rounded-full font-mono bg-[var(--secondary)] text-[var(--success)]">SFC $0.00</span>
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
    <div id="kpiGrid" class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5"></div>

    <!-- Navigation Tabs -->
    <div class="flex items-center gap-1.5 overflow-x-auto whitespace-nowrap pb-1 border-b border-[var(--border)] text-xs font-medium" id="tabBar">
      <button data-tab="overview" class="tab-btn px-3 py-1.5 rounded-lg">1. Macro & Cycles</button>
      <button data-tab="pop" class="tab-btn px-3 py-1.5 rounded-lg">2. Population & Life Expectancy</button>
      <button data-tab="food" class="tab-btn px-3 py-1.5 rounded-lg">3. Food & Marginal Land</button>
      <button data-tab="housing" class="tab-btn px-3 py-1.5 rounded-lg">4. Housing & Luxury Estates</button>
      <button data-tab="firms" class="tab-btn px-3 py-1.5 rounded-lg">5. Sectors, ROI & Guilds</button>
      <button data-tab="sfc" class="tab-btn px-3 py-1.5 rounded-lg">6. Banks, FDIC & SFC Ledger</button>
    </div>

    <!-- Tab Panels -->
    <div id="tabContent" class="space-y-4 min-w-0"></div>
  </div>

  <script>
    const RAW = __TELEMETRY_JSON__;
    const BRANCHES = RAW.branches ? RAW.branches : [RAW];
    let activeBranchIdx = Math.max(0, BRANCHES.findIndex(b => (b.branch_meta && b.branch_meta.name) === RAW.active_branch));
    if (activeBranchIdx < 0) activeBranchIdx = 0;
    let overlayBranches = BRANCHES.length > 1;
    let curQ = BRANCHES[activeBranchIdx].quarters[BRANCHES[activeBranchIdx].quarters.length - 1].q;
    let activeTab = 'overview';
    let playTimer = null;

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
        return `
          <tr data-bidx="${bi}" class="branch-row cursor-pointer border-b border-[var(--border)]/50 ${isAct ? 'bg-[var(--secondary)]/70 font-semibold' : ''}">
            <td class="py-1.5 pr-2 font-sans"><span class="inline-block w-2.5 h-2.5 rounded-full mr-1.5" style="background:${pal[bi % pal.length]}"></span>${nm}</td>
            <td class="py-1.5 px-2 font-sans text-[var(--muted-foreground)] truncate max-w-[200px]">${pol}</td>
            <td class="py-1.5 px-2 text-right">${d.pop.total_souls}</td>
            <td class="py-1.5 px-2 text-right">${fmtNum(d.pop.period_life_exp_yrs, 1)}y</td>
            <td class="py-1.5 px-2 text-right">${fmtNum(d.food.cultivated_land, 0)}p</td>
            <td class="py-1.5 px-2 text-right">$${fmtNum(d.state.house_price_usd, 0)}</td>
            <td class="py-1.5 px-2 text-right">${fmtNum(d.state.economy_mean_tfp, 4)}</td>
            <td class="py-1.5 pl-2 text-right">${d.diag.bank_failures_cum || 0} / $${fmtNum(d.diag.fdic_deficit_k || 0, 1)}k</td>
          </tr>`;
      }).join('');

      box.innerHTML = card(
        `Multi-Branch Counterfactual Comparison at Q${curQ} (Year ${fmtNum(curQ / 4, 2)})`,
        `<div class="overflow-x-auto">
          <table class="w-full text-xs text-left border-collapse font-mono tabular-nums">
            <thead>
              <tr class="border-b border-[var(--border)] text-[var(--muted-foreground)] font-sans">
                <th class="py-1.5 pr-2">Branch</th>
                <th class="py-1.5 px-2">Fork & Policy</th>
                <th class="py-1.5 px-2 text-right">Souls</th>
                <th class="py-1.5 px-2 text-right">LifeExp</th>
                <th class="py-1.5 px-2 text-right">Land</th>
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
      const kpis = [
        { label: 'Total Population', val: `${d.pop.total_souls.toLocaleString()}`, sub: `${d.pop.adults} adults + ${d.pop.kids} kids` },
        { label: 'Life Expectancy (e18)', val: `${fmtNum(d.pop.period_life_exp_yrs, 1)} yrs`, sub: `Unclamped Gompertz | Med death: ${d.pop.rolling_death_age_median ? fmtNum(d.pop.rolling_death_age_median, 1) + 'y' : '—'}` },
        { label: 'Cultivated Land & Food', val: `${fmtNum(d.food.cultivated_land, 1)} p`, sub: `q_marg=${fmtNum(d.food.marginal_soil_q, 3)} | Food $${fmtNum(d.food.avg_price_usd, 2)}` },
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
        el.innerHTML = `
          <div class="grid grid-cols-1 lg:grid-cols-2 gap-3.5">
            ${card('Monetary & Fiscal Policy Path (Fed Rate %)', makeSvgChart({
              series: [
                { label: 'Fed Rate %', values: Q.map(x => x.state.fed_rate_pct), color: c1 },
                { label: 'Top Tax %', values: Q.map(x => x.state.top_tax_pct), color: c3 },
                { label: 'Annual CPI Infl %', values: Q.map(x => x.state.inflation_ann_pct), color: c4 }
              ],
              branchMetricFn: x => x.state.fed_rate_pct,
              yFmt: v => fmtNum(v, 1) + '%'
            }), 'Click any chart to scrub quarter')}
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
            ${card('Constant-Exponential Gompertz Life Expectancy (Years)', makeSvgChart({
              series: [
                { label: 'Period Life Exp (18 + e18)', values: Q.map(x => x.pop.period_life_exp_yrs), color: c2 },
                { label: 'Rolling 5yr Median Death Age', values: Q.map(x => x.pop.rolling_death_age_median), color: c3 },
                { label: 'Rolling 5yr p90 Death Age', values: Q.map(x => x.pop.rolling_death_age_p90), color: c5 },
                { label: 'Mean Living Adult Age', values: Q.map(x => x.pop.mean_adult_age), color: c1 }
              ],
              branchMetricFn: x => x.pop.period_life_exp_yrs,
              yFmt: v => fmtNum(v, 1) + 'y'
            }), `Max age at death: ${activeB.summary.all_deaths_max_yrs}y (${activeB.summary.total_deaths} deaths)`)}
            ${card(`Age Distribution Pyramid at Q${d.q} (${bName(activeB, activeBranchIdx)})`, `<div class="space-y-2.5">${pyramid}</div>`, `Mean adult age: ${d.pop.mean_adult_age}y`)}
            ${card('Quarterly Births, Age-18 Graduations & Deaths', makeSvgChart({
              series: [
                { label: 'Births / qtr', values: Q.map(x => x.pop.births), color: c2 },
                { label: 'Turned 18 / qtr', values: Q.map(x => x.pop.graduated), color: c1 },
                { label: 'Deaths / qtr', values: Q.map(x => x.pop.deaths), color: c4 }
              ],
              yFmt: v => fmtNum(v, 0)
            }), `Mean health: ${fmtNum(d.pop.mean_health * 100, 1)}% | Sick (>5%): ${d.pop.sick_share_pct}%`)}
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
            ${card('Cultivated Land Expansion onto Marginal Acreage (Parcels)', makeSvgChart({
              series: [
                { label: 'Total Cultivated Parcels', values: Q.map(x => x.food.cultivated_land), color: c2 },
                { label: 'Marginal Soil Fertility (x1000)', values: Q.map(x => x.food.marginal_soil_q * 1000), color: c3 },
                { label: 'Prime Valley Base (1,000)', values: Q.map(() => 1000), color: c5 }
              ],
              branchMetricFn: x => x.food.cultivated_land,
              yFmt: v => fmtNum(v, 0)
            }), `Farm-owned: ${fmtNum(d.food.farm_owned_land, 1)}p | q_marg=${fmtNum(d.food.marginal_soil_q, 3)}`)}
            ${card('Unclamped Food Price ($/unit) & Mean Nutrition Index', makeSvgChart({
              series: [
                { label: 'Food Price ($)', values: Q.map(x => x.food.avg_price_usd), color: c3 },
                { label: 'Mean Nutrition (x100)', values: Q.map(x => x.food.mean_nutrition * 100), color: c2 }
              ],
              branchMetricFn: x => x.food.avg_price_usd,
              yFmt: v => fmtNum(v, 1)
            }), `FOOD ROI: ${fmtNum(d.sectors.FOOD.mean_roi_pct, 1)}% | TFP: ${fmtNum(d.sectors.FOOD.mean_tfp, 4)}`)}
            ${card(`Nutrition Distribution at Q${d.q} (${d.pop.adults} Adults)`, `<div class="space-y-2.5">${nutrBars}</div>`, `${d.food.farms} active farms`)}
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
            }), `Vacancy: ${d.diag.rental_vacancy_pct}% | Unclamped Rent: $${fmtNum(d.diag.market_rent_usd, 2)}`)}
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
                  <td class="py-1.5 px-2 text-right" colspan="5">Police: ${d.diag.gov_police} | Teachers: ${d.diag.gov_teachers}</td>
                </tr>
              </tbody>
            </table>
          </div>`;

        el.innerHTML = `
          <div class="grid grid-cols-1 lg:grid-cols-2 gap-3.5">
            ${card(`9-Sector Full-Revenue Accrual ROI & Pricing at Q${d.q}`, secTable, `${d.diag.active_firms} total firms`)}
            ${card(`5-Guild Labor Market & Apprenticeships at Q${d.q}`, gTable, `Poaches: ${d.diag.poached_switches} | Edu quits: ${d.diag.edu_quits}`)}
            ${card('MACHINERY vs. FOOD vs. FINANCE_BIZ Accrual ROI (%)', makeSvgChart({
              series: [
                { label: 'MACHINERY ROI%', values: Q.map(x => x.sectors.MACHINERY.mean_roi_pct), color: c1 },
                { label: 'FOOD Farm ROI%', values: Q.map(x => x.sectors.FOOD.mean_roi_pct), color: c2 },
                { label: 'FINANCE_BIZ ROI%', values: Q.map(x => x.sectors.FINANCE_BIZ.mean_roi_pct), color: c5 }
              ],
              branchMetricFn: x => x.sectors.MACHINERY.mean_roi_pct,
              yFmt: v => fmtNum(v, 0) + '%'
            }), 'Step 8A CapEx + Decoupled R&D credited before ROI')}
            ${card('CapEx + Decoupled R&D Investment ($k/qtr) & Bankruptcies', makeSvgChart({
              series: [
                { label: 'CapEx + R&D ($k)', values: Q.map(x => x.state.capex_rd_k), color: c2 },
                { label: 'Firm Liquidations (x10)', values: Q.map(x => x.diag.firm_liquidations * 10), color: c4 },
                { label: 'VC Entrants (x10)', values: Q.map(x => x.diag.firm_entrants * 10), color: c1 }
              ],
              branchMetricFn: x => x.state.capex_rd_k,
              yFmt: v => fmtNum(v, 1)
            }), `Zombie credit refused on illiquid / <-10% ROI firms`)}
          </div>`;
      } else if (activeTab === 'sfc') {
        const bA = d.banks.BankA, bB = d.banks.BankB;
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
                ${[['BankA', bA], ['BankB', bB]].map(([nm, b]) => `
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
            ${card(`Profit-Seeking Commercial Banks & Receivership at Q${d.q}`, bankTable, `Global Ledger NetSum = ${d.sfc_net_cents} cents`)}
            ${card('FDIC Insurance Fund, Emergency Deficit & Bail-In Costs ($k)', makeSvgChart({
              series: [
                { label: 'FDIC Insurance Fund ($k)', values: Q.map(x => x.diag.fdic_fund_k || 0), color: c2 },
                { label: 'Unpaid FDIC Deficit ($k)', values: Q.map(x => x.diag.fdic_deficit_k || 0), color: c4 },
                { label: 'Uninsured Bail-In + Levy ($k)', values: Q.map(x => (x.diag.bail_in_haircut_k || 0) + (x.diag.shareholder_levy_k || 0)), color: c3 }
              ],
              branchMetricFn: x => (x.diag.fdic_fund_k || 0) - (x.diag.fdic_deficit_k || 0),
              yFmt: v => '$' + fmtNum(v, 1) + 'k'
            }), `Q${d.q} FDIC Assessments: $${fmtNum(d.diag.fdic_assessments_k || 0, 2)}k | Cum Fails: ${d.diag.bank_failures_cum || 0}`)}
            ${card('Bank Capital Adequacy Ratio (CAR %) & Sovereign T-Bills', makeSvgChart({
              series: [
                { label: 'Mean Bank CAR (%)', values: Q.map(x => x.state.bank_car_pct), color: c1 },
                { label: 'Private T-Bills ($100k)', values: Q.map(x => x.diag.tbills_private_k / 100), color: c5 }
              ],
              branchMetricFn: x => x.state.bank_car_pct,
              yFmt: v => fmtNum(v, 1)
            }), `Total Treasury T-Bills: $${fmtNum(d.diag.tbills_total_k, 0)}k`)}
            ${card('Household Net Worth Inequality & Endogenous Crime', makeSvgChart({
              series: [
                { label: 'p90 Net Worth ($100)', values: Q.map(x => x.wealth.networth_p90 / 100), color: c5 },
                { label: 'Median Net Worth ($100)', values: Q.map(x => x.wealth.networth_p50 / 100), color: c2 },
                { label: 'Crime Incidents', values: Q.map(x => x.diag.crime_incidents), color: c4 }
              ],
              branchMetricFn: x => x.wealth.networth_p50,
              yFmt: v => fmtNum(v, 1)
            }), `Gini: ${fmtNum(d.wealth.networth_gini, 3)} | Police: ${d.diag.gov_police}`)}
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
      document.getElementById('forkHint').textContent =
        `Fork from Year ${selYear} checkpoint:  .venv/bin/python explorer_v53.py --fork-from ${actName}:${selYear} --branch branch_y${selYear} --years ${activeB.summary.years} --fed 8.0 --tax-top 34`;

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
    const jumps = [1, 20, 40, 60, 80, 100, 120].filter(q => q <= maxQInit);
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

    window.addEventListener('themechange', renderAll);
    renderAll();
  </script>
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
    html = HTML_TEMPLATE.replace("__TELEMETRY_JSON__", payload)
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

        class Handler(http.server.SimpleHTTPRequestHandler):
            def __init__(self, *a: Any, **kw: Any) -> None:
                super().__init__(*a, directory=directory, **kw)

        with socketserver.TCPServer(("127.0.0.1", args.port), Handler) as httpd:
            url = f"http://127.0.0.1:{args.port}/{filename}"
            print(f"Serving interactive multi-branch explorer at {url} (Ctrl+C to stop)...")
            webbrowser.open(url)
            httpd.serve_forever()


if __name__ == "__main__":
    main()
__EOF_AB_SFC_V53_PAYLOAD__

cat > tx_inspector_v53.py <<'__EOF_AB_SFC_V53_PAYLOAD__'
"""
tx_inspector_v53.py
Attaches a zero-overhead opt-in double-entry transaction journal to ControllableMacroEconomyV53.
Captures every individual posting leg (entity, account, delta_cents, post_balance_cents)
for targeted quarters or entities and exports clean JSONL / CLI T-account audits.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from manual_policy_sim_v53 import ControllableMacroEconomyV53


def classify_posting_legs(legs: List[Tuple[str, str, int]]) -> str:
    accts = {a for _, a, d in legs if d != 0}
    ents = {e for e, _, d in legs if d != 0 and e != "Shareholders"}
    if "mortgages" in accts:
        if "bank_equity" in accts and any(d > 0 and a == "bank_equity" for _, a, d in legs):
            return "FORECLOSURE_WRITEOFF"
        if "bank_equity" in accts:
            return "MORTGAGE_SERVICE"
        return "MORTGAGE_ORIGINATION_OR_PAYDOWN"
    if "discount_loans" in accts:
        return "FED_DISCOUNT_WINDOW"
    if "ib_asset" in accts:
        return "INTERBANK_RESERVE_LOAN"
    if "tbills" in accts and "bank_equity" in accts:
        return "FDIC_BANK_RECAP"
    if "tbills" in accts and "tsa_fed" not in accts:
        return "TBILL_PORTFOLIO_OR_REPO"
    if "tsa_fed" in accts and "bank_equity" in accts:
        return "TBILL_BANK_COUPON"
    if "tsa_fed" in accts:
        return "TREASURY_FISCAL_OR_TAX"
    if "loans" in accts:
        if "bank_equity" in accts:
            return "COMMERCIAL_LOAN_WRITEOFF"
        return "COMMERCIAL_LOAN_OR_LIQUIDATION_RECOVERY"
    if accts == {"deposit_liab", "reserves"}:
        return "BANK_SWITCH_RESERVE_SETTLEMENT"
    if "bank_equity" in accts and "deposit" in accts:
        eq_delta = sum(d for _, a, d in legs if a == "bank_equity")
        return "DEPOSIT_INTEREST" if eq_delta > 0 else "LOAN_INTEREST_OR_REO"
    if "reserves" in accts and "deposit" in accts:
        if ents and all(e.startswith("H") for e in ents if not e.startswith("Bank")):
            return "HOUSEHOLD_RENT_OR_RESALE_OR_GIFT"
        if any(e.startswith("F") for e in ents) and any(e.startswith("H") for e in ents):
            f_delta = sum(d for e, a, d in legs if e.startswith("F") and a == "deposit")
            return "WAGE_RENT_OR_DIVIDEND" if f_delta < 0 else "HOUSEHOLD_CONSUMPTION"
        if ents and all(e.startswith("F") for e in ents if not e.startswith("Bank")):
            return "B2B_INPUT_OR_CAPEX_RD"
        return "CROSS_BANK_TRANSFER"
    if ents and all(e.startswith("H") for e in ents):
        return "HOUSEHOLD_RENT_OR_RESALE_OR_GIFT"
    if any(e.startswith("F") for e in ents) and any(e.startswith("H") for e in ents):
        f_delta = sum(d for e, a, d in legs if e.startswith("F") and a == "deposit")
        return "WAGE_RENT_OR_DIVIDEND" if f_delta < 0 else "HOUSEHOLD_CONSUMPTION"
    if ents and all(e.startswith("F") for e in ents):
        return "B2B_INPUT_OR_CAPEX_RD"
    return "OTHER_SFC_ENTRY"


class AuditedMacroEconomyV53(ControllableMacroEconomyV53):
    """Records individual double-entry transactions on selected quarters (`watched_quarters`)."""

    def __init__(
        self,
        world_seed: int = 42,
        nat_seed: int = 90042,
        init_reserve_req_pct: float = 10.0,
        watched_quarters: Optional[Set[int]] = None,
    ) -> None:
        self.watched_quarters: Optional[Set[int]] = watched_quarters
        self.journal: List[Dict[str, Any]] = []
        super().__init__(world_seed=world_seed, nat_seed=nat_seed, init_reserve_req_pct=init_reserve_req_pct)
        self._wrap_ledger_post()

    def _wrap_ledger_post(self) -> None:
        orig_post = self.ledger.post

        def audited_post(legs: List[Tuple[str, str, int]]) -> int:
            tx_id = orig_post(legs)
            if self.watched_quarters is None or (self.quarter + 1) in self.watched_quarters or self.quarter in self.watched_quarters:
                active_legs = [(e, a, d) for e, a, d in legs if d != 0]
                if active_legs:
                    self.journal.append({
                        "tx_id": tx_id,
                        "quarter": self.quarter,
                        "category": classify_posting_legs(active_legs),
                        "gross_usd": round(sum(d for _, _, d in active_legs if d > 0) / 100.0, 2),
                        "legs": [
                            {
                                "entity": e,
                                "account": a,
                                "delta_usd": round(d / 100.0, 2),
                                "delta_cents": d,
                                "post_bal_usd": round(self.ledger.get(e, a) / 100.0, 2),
                            }
                            for e, a, d in active_legs
                        ],
                    })
            return tx_id

        self.ledger.post = audited_post  # type: ignore[method-assign]


def main() -> None:
    parser = argparse.ArgumentParser(description="Transaction-Level Double-Entry Inspector for AB-SFC v5.3")
    parser.add_argument("--years", type=int, default=10)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--fed", type=float, default=None)
    parser.add_argument("--tax-top", type=float, default=None)
    parser.add_argument("--rrr", type=float, default=10.0)
    parser.add_argument("--inspect-quarter", type=int, default=20, help="Quarter to print detailed tx legs for")
    parser.add_argument("--entity", type=str, default="", help="Filter by entity ID (e.g. H12, F3, BankA, Fed)")
    parser.add_argument("--category", type=str, default="", help="Substring filter on tx category (e.g. MORTGAGE)")
    parser.add_argument("--limit", type=int, default=25, help="Max detailed transactions to print")
    parser.add_argument("--export-jsonl", type=str, default="results/tx_journal_q.jsonl")
    args = parser.parse_args()

    total_q = args.years * 4
    sim = AuditedMacroEconomyV53(
        world_seed=args.seed,
        nat_seed=args.seed + 90_000,
        init_reserve_req_pct=args.rrr,
        watched_quarters={args.inspect_quarter},
    )
    if args.fed is not None or args.tax_top is not None:
        sim.set_manual_policy(fed_rate_pct=args.fed, top_tax_pct=args.tax_top, reserve_req_pct=args.rrr)

    for _ in range(total_q):
        sim.step_town()

    q_txs = [t for t in sim.journal if t["quarter"] == args.inspect_quarter]
    if args.entity:
        q_txs = [t for t in q_txs if any(l["entity"] == args.entity for l in t["legs"])]
    if args.category:
        q_txs = [t for t in q_txs if args.category.upper() in t["category"]]

    print(f"\n=== Q{args.inspect_quarter} Micro-Ledger Audit: {len(q_txs):,} matching zero-sum transactions ===")
    for tx in q_txs[: args.limit]:
        leg_sum = sum(l["delta_cents"] for l in tx["legs"])
        print(
            f"\n[Tx #{tx['tx_id']}] Q{tx['quarter']} | {tx['category']} | "
            f"Gross=${tx['gross_usd']:,.2f} | NetSum={leg_sum} cents"
        )
        for l in tx["legs"]:
            sign = "+" if l["delta_usd"] >= 0 else ""
            print(
                f"  {l['entity']:<14} | {l['account']:<18} | "
                f"{sign}{l['delta_usd']:>9.2f} USD  (bal -> {l['post_bal_usd']:>11.2f} USD)"
            )

    out_p = Path(args.export_jsonl)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    with out_p.open("w", encoding="utf-8") as fp:
        for tx in q_txs:
            fp.write(json.dumps(tx) + "\n")
    print(f"\nExported {len(q_txs):,} Q{args.inspect_quarter} transactions -> {out_p}")


if __name__ == "__main__":
    main()
__EOF_AB_SFC_V53_PAYLOAD__

cat > stress_test_v5_0.py <<'__EOF_AB_SFC_V53_PAYLOAD__'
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


def _stress_seed_worker(args: Tuple[Any, int, int]) -> Dict[str, Any]:
    cls, s, quarters = args
    r_key = (
        "A_ZLB_0.5%" if s <= 15
        else "B_VOLCKER_16%" if s <= 30
        else "C_WHIPSAW_CRASH" if s <= 45
        else "D_RAPID_TOGGLE"
    )
    sim = cls(world_seed=s * 137, nat_seed=s * 997)
    nan_flags, zombie_banks = 0, 0
    try:
        last_state, last_diag = {}, {}
        for q in range(1, quarters + 1):
            inject_adversarial_policy(sim, s, q)
            last_state, last_diag = sim.step_town()
            for v in last_state.values():
                if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
                    nan_flags += 1
            if last_state["bank_car_pct"] <= 0.01:
                zombie_banks += 1
        return {
            "ok": True,
            "seed": s,
            "r_key": r_key,
            "tx": sim.ledger.tx_seq,
            "nan_flags": nan_flags,
            "zombie_banks": zombie_banks,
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


def run_50_seed_stress_suite(cls=MacroEconomyV53, quarters: int = 120) -> Dict[str, Any]:
    t0 = time.perf_counter()
    crashes, zombie_banks, nan_flags, total_tx = 0, 0, 0, 0
    regime_stats = {
        "A_ZLB_0.5%": {"rent": [], "own_pct": [], "house_p": [], "tenants": [], "cores": []},
        "B_VOLCKER_16%": {"rent": [], "own_pct": [], "house_p": [], "tenants": [], "cores": []},
        "C_WHIPSAW_CRASH": {"rent": [], "own_pct": [], "house_p": [], "tenants": [], "cores": []},
        "D_RAPID_TOGGLE": {"rent": [], "own_pct": [], "house_p": [], "tenants": [], "cores": []},
    }
    workers = min(max(1, (os.cpu_count() or 4)), 10)
    tasks = [(cls, s, quarters) for s in range(1, 51)]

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
            last_state, last_diag = res["last_state"], res["last_diag"]
            if "market_rent_usd" in last_diag:
                regime_stats[r_key]["rent"].append(last_diag["market_rent_usd"])
                regime_stats[r_key]["own_pct"].append(last_diag["homeownership_pct"])
                regime_stats[r_key]["house_p"].append(last_state["house_price_usd"])
                regime_stats[r_key]["tenants"].append(last_diag["active_tenants"])
                regime_stats[r_key]["cores"].append(last_diag["co_residing_young_adults"])

    dt = time.perf_counter() - t0
    print(
        f"[{cls.__name__}] 50 extreme worlds x {quarters}q ({total_tx:,} tx, workers={workers}) in {dt:.2f}s | "
        f"Crashes: {crashes} | NaN/Inf: {nan_flags} | Zombie-Bank Quarters: {zombie_banks}"
    )
    for rk, st in regime_stats.items():
        if st["rent"]:
            n = len(st["rent"])
            print(
                f" -> {rk:<16} | Terminal House=${sum(st['house_p'])/n:6.1f} | "
                f"Rent=${sum(st['rent'])/n:6.2f}/q | Own={sum(st['own_pct'])/n:4.1f}% | "
                f"Tenants={sum(st['tenants'])/n:5.1f} | At-Home={sum(st['cores'])/n:4.1f}"
            )
    if crashes > 0 or nan_flags > 0 or zombie_banks > 0:
        raise SystemExit(1)
    return regime_stats


if __name__ == "__main__":
    run_50_seed_stress_suite(MacroEconomyV53)
__EOF_AB_SFC_V53_PAYLOAD__

cat > build_dataset_v51.py <<'__EOF_AB_SFC_V53_PAYLOAD__'
"""
build_dataset_v51.py
Generates v5.3 multi-seed datasets under the canonical 11-key target schema:
  1. `data/train_sfc_v51.jsonl` (35% scheduled-sampling state perturbation + attractor targets).
  2. `data/train_episodes_4q_v51.jsonl` (4-quarter chained rollout episodes).
  3. `data/eval_sfc_v51.jsonl` (40 held-out worlds, 0% perturbation).
"""
from __future__ import annotations
from concurrent.futures import ProcessPoolExecutor
import copy
import json
import os
import random
from pathlib import Path
from typing import Any, Dict, List, Tuple

from clean_sfc_v5_3 import MacroEconomyV53
from stress_test_v5_0 import inject_adversarial_policy

SYSTEM_PROMPT_V51 = (
    "You are an Agent-Based Stock-Flow Consistent (AB-SFC v5.3) closed-economy world model. /think\n"
    "Given the trailing 4 quarters of macroeconomic state (which may contain slight prior forecast drift) "
    "and the ALREADY ANNOUNCED Federal Reserve policy rate and 4-bracket progressive tax schedule for next quarter, "
    "reason inside [THINK]...[/THINK] about:\n"
    "  1. Equilibrium error-correction, 8-quarter AR(1) learning, and HANK forward-guidance reactions to policy/volatility;\n"
    "  2. Order-book whole-home ask prices & quarters-on-market markdowns, rent-vs.-buy user-cost arbitrage, and leveraged BTL landlord mortgages;\n"
    "  3. Simultaneous Stone-Geary / CES consumption-leisure-savings allocation, mortal firms (liquidations + VC entrants), "
    "noisy logit supplier/bank competition, and absorptive R&D.\n"
    "Then output exact next-quarter deltas inside a ```json ... ``` block."
)

SCALES_V51_FULL: Dict[str, float] = {
    "d_unemployed": 7.5,
    "d_vacancies": 6.5,
    "d_land_price_pct": 6.0,
    "d_house_price_pct": 4.0,
    "d_mortgages_k": 5.0,
    "d_foreclosures": 2.0,
    "d_inflation_pct": 1.4,
    "d_capex_rd_k": 8.5,
    "d_bank_car_pct": 0.40,
    "d_med_tfp": 0.006,
    "d_mean_tfp": 0.005,
}
TARGET_KEYS_V51: Tuple[str, ...] = tuple(SCALES_V51_FULL.keys())

PERTURB_STD: Dict[str, float] = {
    "unemployed": 4.5,
    "unfilled_vacancies": 3.8,
    "land_price_usd": 65.0,
    "house_price_usd": 55.0,
    "mortgages_total_k": 3.2,
    "foreclosures": 1.0,
    "inflation_ann_pct": 0.85,
    "capex_rd_k": 4.5,
    "bank_car_pct": 0.25,
    "med_frontier_tfp": 0.003,
    "economy_mean_tfp": 0.0025,
}


def compute_deltas_v51(prev_anchor: Dict[str, Any], true_curr: Dict[str, Any], damping: float = 0.80) -> Dict[str, float]:
    def _pull(key: str, true_prev_val: float | None = None) -> float:
        curr_v = float(true_curr[key])
        anc_v = float(prev_anchor[key])
        if true_prev_val is None or damping >= 0.999:
            return curr_v - anc_v
        return (curr_v - true_prev_val) - damping * (anc_v - true_prev_val)

    tp = prev_anchor.get("_true_unperturbed")
    if tp is None:
        return {
            "d_unemployed": round(float(true_curr["unemployed"] - prev_anchor["unemployed"]), 2),
            "d_vacancies": round(float(true_curr["unfilled_vacancies"] - prev_anchor["unfilled_vacancies"]), 2),
            "d_land_price_pct": round(
                100.0 * (true_curr["land_price_usd"] - prev_anchor["land_price_usd"]) / max(1.0, prev_anchor["land_price_usd"]), 2
            ),
            "d_house_price_pct": round(
                100.0 * (true_curr["house_price_usd"] - prev_anchor["house_price_usd"]) / max(1.0, prev_anchor["house_price_usd"]), 2
            ),
            "d_mortgages_k": round(float(true_curr["mortgages_total_k"] - prev_anchor["mortgages_total_k"]), 2),
            "d_foreclosures": round(float(true_curr["foreclosures"] - prev_anchor["foreclosures"]), 2),
            "d_inflation_pct": round(float(true_curr["inflation_ann_pct"] - prev_anchor["inflation_ann_pct"]), 2),
            "d_capex_rd_k": round(float(true_curr["capex_rd_k"] - prev_anchor["capex_rd_k"]), 2),
            "d_bank_car_pct": round(float(true_curr["bank_car_pct"] - prev_anchor["bank_car_pct"]), 2),
            "d_med_tfp": round(max(0.0, float(true_curr["med_frontier_tfp"] - prev_anchor["med_frontier_tfp"])), 4),
            "d_mean_tfp": round(max(0.0, float(true_curr["economy_mean_tfp"] - prev_anchor["economy_mean_tfp"])), 4),
        }

    target_land = (
        tp["land_price_usd"]
        + (true_curr["land_price_usd"] - tp["land_price_usd"])
        - damping * (prev_anchor["land_price_usd"] - tp["land_price_usd"])
    )
    target_house = (
        tp["house_price_usd"]
        + (true_curr["house_price_usd"] - tp["house_price_usd"])
        - damping * (prev_anchor["house_price_usd"] - tp["house_price_usd"])
    )

    return {
        "d_unemployed": round(_pull("unemployed", tp["unemployed"]), 2),
        "d_vacancies": round(_pull("unfilled_vacancies", tp["unfilled_vacancies"]), 2),
        "d_land_price_pct": round(100.0 * (target_land - prev_anchor["land_price_usd"]) / max(1.0, prev_anchor["land_price_usd"]), 2),
        "d_house_price_pct": round(100.0 * (target_house - prev_anchor["house_price_usd"]) / max(1.0, prev_anchor["house_price_usd"]), 2),
        "d_mortgages_k": round(_pull("mortgages_total_k", tp["mortgages_total_k"]), 2),
        "d_foreclosures": round(_pull("foreclosures", tp["foreclosures"]), 2),
        "d_inflation_pct": round(_pull("inflation_ann_pct", tp["inflation_ann_pct"]), 2),
        "d_capex_rd_k": round(_pull("capex_rd_k", tp["capex_rd_k"]), 2),
        "d_bank_car_pct": round(_pull("bank_car_pct", tp["bank_car_pct"]), 2),
        "d_med_tfp": round(max(0.0, _pull("med_frontier_tfp", tp["med_frontier_tfp"])), 4),
        "d_mean_tfp": round(max(0.0, _pull("economy_mean_tfp", tp["economy_mean_tfp"])), 4),
    }


def perturb_window_4q(window_4q: List[Dict[str, Any]], rng: random.Random, scale_mult: float = 0.45) -> List[Dict[str, Any]]:
    noisy_win = copy.deepcopy(window_4q)
    true_anchor = copy.deepcopy(window_4q[-1])
    bias_dir = {k: rng.gauss(0.0, std * scale_mult) for k, std in PERTURB_STD.items()}

    for idx, ramp in enumerate((0.35, 0.55, 0.80, 1.00)):
        s = noisy_win[idx]
        for k, base_shift in bias_dir.items():
            val = float(s[k]) + base_shift * ramp + rng.gauss(0.0, PERTURB_STD[k] * 0.15)
            if k in ("unemployed", "unfilled_vacancies", "foreclosures"):
                s[k] = round(max(0.0, val), 1)
            elif k in ("land_price_usd", "house_price_usd"):
                s[k] = round(max(25.0, val), 1)
            elif k in ("mortgages_total_k", "capex_rd_k"):
                s[k] = round(max(0.0, val), 2)
            elif k == "bank_car_pct":
                s[k] = round(max(4.0, min(65.0, val)), 2)
            elif k in ("med_frontier_tfp", "economy_mean_tfp"):
                prev_tfp = noisy_win[idx - 1][k] if idx > 0 else 1.0
                s[k] = round(max(prev_tfp, val), 4)
            else:
                s[k] = round(val, 2)

    noisy_win[-1]["_true_unperturbed"] = true_anchor
    return noisy_win


def integrate_step_v51(prev_state: Dict[str, Any], pol: Dict[str, float], d: Dict[str, float]) -> Dict[str, Any]:
    return {
        "quarter": int(prev_state["quarter"]) + 1,
        "fed_rate_pct": pol["announced_fed_rate_pct"],
        "top_tax_pct": pol["top_bracket_4_pct"],
        "unemployed": round(max(0.0, min(1000.0, prev_state["unemployed"] + d["d_unemployed"])), 1),
        "unfilled_vacancies": round(max(0.0, min(600.0, prev_state["unfilled_vacancies"] + d["d_vacancies"])), 1),
        "land_price_usd": round(
            max(10.0, min(1_000_000.0, prev_state["land_price_usd"] * (1.0 + d["d_land_price_pct"] / 100.0))), 1
        ),
        "house_price_usd": round(
            max(10.0, min(1_000_000.0, prev_state["house_price_usd"] * (1.0 + d["d_house_price_pct"] / 100.0))), 1
        ),
        "mortgages_total_k": round(max(0.0, prev_state["mortgages_total_k"] + d["d_mortgages_k"]), 2),
        "foreclosures": round(max(0.0, prev_state["foreclosures"] + d["d_foreclosures"]), 1),
        "inflation_ann_pct": round(max(-200.0, min(300.0, prev_state["inflation_ann_pct"] + d["d_inflation_pct"])), 2),
        "capex_rd_k": round(max(0.0, prev_state["capex_rd_k"] + d["d_capex_rd_k"]), 2),
        "bank_car_pct": round(max(0.0, min(65.0, prev_state["bank_car_pct"] + d["d_bank_car_pct"])), 2),
        "med_frontier_tfp": round(
            max(prev_state["med_frontier_tfp"], prev_state["med_frontier_tfp"] + max(0.0, d["d_med_tfp"])), 4
        ),
        "economy_mean_tfp": round(
            max(prev_state["economy_mean_tfp"], prev_state["economy_mean_tfp"] + max(0.0, d["d_mean_tfp"])), 4
        ),
    }


def synthesize_cot_v51(
    win4: List[Dict[str, Any]], pol: Dict[str, float],
    deltas: Dict[str, float], diag: Dict[str, Any], perturbed: bool
) -> str:
    drift_note = (
        "Input state shows slight prior deviation from steady-state ratios; applying mean-reverting macro error-correction. "
        if perturbed else
        "Input state sits cleanly on the Stock-Flow Consistent trajectory. "
    )
    return (
        f"[THINK]\n"
        f"1. State & Forward-Guidance Assessment: {drift_note}Announced Fed rate={pol['announced_fed_rate_pct']}% "
        f"(fwd exp={diag.get('fwd_rate_exp_pct', pol['announced_fed_rate_pct'])}%), Top tax={pol['top_bracket_4_pct']}%.\n"
        f"2. Order-Book Housing, Rent-vs.-Buy & Leveraged BTL: Homeownership={diag['homeownership_pct']}% "
        f"({diag['first_time_homebuyers']} 20%-down buyers, {diag.get('rent_vs_buy_deferrals', 0)} rent-vs-buy deferrals, "
        f"{diag.get('whole_homes_resold', 0)} resales, {diag.get('unsold_home_listings', 0)} unsold @ {diag.get('avg_listing_dom_qtrs', 0.0)}q DOM, "
        f"{diag.get('btl_mortgages_new', 0)} BTL loans / {diag.get('btl_fire_sale_listings', 0)} BTL fire-sales; "
        f"{diag['active_tenants']} tenants @ ${diag['market_rent_usd']}/qtr, {diag['rental_vacancy_pct']}% vac). "
        f"Land {deltas['d_land_price_pct']:+.2f}%, Housing {deltas['d_house_price_pct']:+.2f}%, "
        f"Mortgages {deltas['d_mortgages_k']:+.2f}k, Foreclosures {deltas['d_foreclosures']:+.1f}, Bank CAR {deltas['d_bank_car_pct']:+.2f}%.\n"
        f"3. CES Allocation, Mortal Firms, Logit Choice & R&D: CES cons share={diag.get('luxury_mpc_pct', 35.0)}%, "
        f"durable luxury={diag.get('mean_luxury_goods_stock', 0.0)}u ({diag.get('used_luxury_resold_u', 0.0)}u used) + "
        f"{diag.get('luxury_services_u', 0.0)}u services, avg hours={diag.get('avg_work_hours_pct', 100.0)}%; "
        f"Firms={diag.get('active_firms', 180)} ({diag.get('firm_liquidations', 0)} liquidations, {diag.get('firm_entrants', 0)} VC entrants, "
        f"{diag.get('bank_switches', 0)} bank switches), Infra={diag.get('public_infra', 500.0)}, T-bills=${diag.get('tbills_private_k', 0.0)}k. "
        f"Unemployment {deltas['d_unemployed']:+.1f} vs vacancies {deltas['d_vacancies']:+.1f}; "
        f"{diag['rd_active_firms']} R&D firms lift Med TFP {deltas['d_med_tfp']:+.4f} and Mean TFP {deltas['d_mean_tfp']:+.4f}.\n"
        f"[/THINK]\n```json\n{json.dumps(deltas, indent=2)}\n```"
    )


def _simulate_world_worker(task: Tuple[int, int, int, int, bool, float, float]) -> Tuple[List[str], List[str]]:
    idx, s, total_seeds, quarters_per_world, make_ep4, perturb_prob, adversarial_share = task
    jitter_rng = random.Random(777_777 + s * 10_007)
    sim = MacroEconomyV53(world_seed=s * 131, nat_seed=s * 977)
    is_adv_world = (idx / max(1, total_seeds)) >= (1.0 - adversarial_share)

    for _ in range(16):
        sim.step_town()

    world_policies: List[Dict[str, float]] = []
    world_states: List[Dict[str, Any]] = copy.deepcopy(sim.history[-4:])
    rows_1step: List[str] = []
    rows_ep4: List[str] = []

    for q in range(1, quarters_per_world + 1):
        raw_win4 = copy.deepcopy(sim.history[-4:])
        if is_adv_world:
            inject_adversarial_policy(sim, (s % 50) + 1, q)
        announced = copy.deepcopy(sim.announce_next_policy())
        curr_state, diag = sim.step_town()

        world_policies.append(announced)
        world_states.append(copy.deepcopy(curr_state))

        do_perturb = (perturb_prob > 0.0) and (jitter_rng.random() < perturb_prob)
        used_win4 = perturb_window_4q(raw_win4, jitter_rng) if do_perturb else raw_win4
        deltas = compute_deltas_v51(used_win4[-1], curr_state, damping=0.80 if do_perturb else 1.0)
        used_win4[-1].pop("_true_unperturbed", None)

        user_txt = (
            f"TRAILING_4Q_STATE:\n{json.dumps(used_win4, indent=2)}\n\n"
            f"ANNOUNCED_NEXT_QUARTER_POLICY:\n{json.dumps(announced, indent=2)}"
        )
        msgs = [
            {"role": "system", "content": SYSTEM_PROMPT_V51},
            {"role": "user", "content": user_txt},
        ]
        row = {
            "messages": msgs,
            "prompt": msgs,
            "completion_sft": synthesize_cot_v51(used_win4, announced, deltas, diag, do_perturb),
            "ground_truth": deltas,
            "is_perturbed": do_perturb,
        }
        rows_1step.append(json.dumps(row))

    if make_ep4:
        for start in range(0, quarters_per_world - 4, 2):
            init_4q = copy.deepcopy(world_states[start: start + 4])
            if jitter_rng.random() < 0.40:
                init_4q = perturb_window_4q(init_4q, jitter_rng, scale_mult=0.40)
                init_4q[-1].pop("_true_unperturbed", None)

            pol_seq_4q = world_policies[start: start + 4]
            true_seq_4q = world_states[start + 4: start + 8]
            first_user = (
                f"TRAILING_4Q_STATE:\n{json.dumps(init_4q, indent=2)}\n\n"
                f"ANNOUNCED_NEXT_QUARTER_POLICY:\n{json.dumps(pol_seq_4q[0], indent=2)}"
            )
            ep_row = {
                "prompt": [
                    {"role": "system", "content": SYSTEM_PROMPT_V51},
                    {"role": "user", "content": first_user},
                ],
                "init_window_4q": init_4q,
                "policies_4q": pol_seq_4q,
                "true_states_4q": true_seq_4q,
            }
            rows_ep4.append(json.dumps(ep_row))

    return rows_1step, rows_ep4


def generate_v51_datasets(
    seeds: range,
    quarters_per_world: int,
    out_1step: Path,
    out_4q_episodes: Path | None = None,
    perturb_prob: float = 0.35,
    adversarial_share: float = 0.20,
) -> None:
    out_1step.parent.mkdir(parents=True, exist_ok=True)
    n_1step, n_ep4 = 0, 0
    total_seeds = len(seeds)
    make_ep4 = out_4q_episodes is not None
    tasks = [
        (idx, s, total_seeds, quarters_per_world, make_ep4, perturb_prob, adversarial_share)
        for idx, s in enumerate(seeds)
    ]
    workers = min(max(1, (os.cpu_count() or 4)), 10)

    ep_fp = out_4q_episodes.open("w", encoding="utf-8") if out_4q_episodes else None
    with out_1step.open("w", encoding="utf-8") as fp:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            for rows_1s, rows_ep in pool.map(_simulate_world_worker, tasks, chunksize=4):
                for line in rows_1s:
                    fp.write(line + "\n")
                    n_1step += 1
                if ep_fp is not None:
                    for line in rows_ep:
                        ep_fp.write(line + "\n")
                        n_ep4 += 1

    if ep_fp is not None:
        ep_fp.close()
        print(f"Wrote {n_ep4:,} 4-quarter chained episodes -> {out_4q_episodes}")
    print(f"Wrote {n_1step:,} 1-step transitions (perturb_prob={perturb_prob}, workers={workers}) -> {out_1step}")


if __name__ == "__main__":
    generate_v51_datasets(
        seeds=range(1, 251),
        quarters_per_world=60,
        out_1step=Path("data/train_sfc_v51.jsonl"),
        out_4q_episodes=Path("data/train_episodes_4q_v51.jsonl"),
        perturb_prob=0.35,
        adversarial_share=0.20,
    )
    generate_v51_datasets(
        seeds=range(1001, 1041),
        quarters_per_world=60,
        out_1step=Path("data/eval_sfc_v51.jsonl"),
        out_4q_episodes=None,
        perturb_prob=0.0,
        adversarial_share=0.15,
    )
__EOF_AB_SFC_V53_PAYLOAD__

cat > train_24b_grpo.py <<'__EOF_AB_SFC_V53_PAYLOAD__'
"""
train_24b_grpo.py
3-Stage 24B Trainer (SFT -> 1-Step Perturbed GRPO -> 4-Quarter Chained GRPO)
Includes native TRL 1.19 / vLLM 0.34 rollout compatibility shim & checkpoint resume.
"""
from __future__ import annotations
import argparse
import copy
import json
import math
import random
import re
from pathlib import Path
from typing import Any, Dict, List, Tuple

from build_dataset_v51 import (
    SYSTEM_PROMPT_V51,
    SCALES_V51_FULL,
    TARGET_KEYS_V51,
    compute_deltas_v51,
    integrate_step_v51,
)

DEFAULT_MODEL = "mistralai/Magistral-Small-2507"

LEVEL_ANCHOR_SCALES: Dict[str, float] = {
    "unemployed": 15.0,
    "unfilled_vacancies": 12.0,
    "land_price_usd": 220.0,
    "house_price_usd": 140.0,
    "mortgages_total_k": 18.0,
    "foreclosures": 3.0,
    "inflation_ann_pct": 2.5,
    "capex_rd_k": 14.0,
    "bank_car_pct": 0.9,
    "med_frontier_tfp": 0.018,
    "economy_mean_tfp": 0.015,
}


def parse_pred_v51(text: str) -> Tuple[Dict[str, float] | None, bool]:
    has_cot = bool(re.search(r"(\[THINK\].*?\[/THINK\]|<think>.*?</think>)", text, flags=re.DOTALL))
    m = re.search(r"```json\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
    if not m:
        return None, has_cot
    try:
        obj = json.loads(m.group(1))
        if all(k in obj and isinstance(obj[k], (int, float)) for k in TARGET_KEYS_V51):
            return {k: float(obj[k]) for k in TARGET_KEYS_V51}, has_cot
    except Exception:
        pass
    return None, has_cot


def score_single_delta(pred: Dict[str, float] | None, has_cot: bool, truth: Dict[str, float]) -> float:
    if pred is None:
        return 0.0
    r_fmt = 0.15 if has_cot else 0.05
    mean_err = sum(abs(pred[k] - truth[k]) / SCALES_V51_FULL[k] for k in TARGET_KEYS_V51) / len(TARGET_KEYS_V51)
    r_acc = 0.45 * math.exp(-mean_err)

    hits, active = 0, 0
    for k, s in SCALES_V51_FULL.items():
        if abs(truth[k]) >= 0.15 * s:
            active += 1
            if (pred[k] >= 0) == (truth[k] >= 0):
                hits += 1
    r_dir = 0.25 * (hits / max(1, active))

    r_bev = 0.075 if (pred["d_unemployed"] * pred["d_vacancies"] <= 2.0) else 0.0
    tfp_viol = max(0.0, -pred["d_mean_tfp"]) + max(0.0, -pred["d_med_tfp"])
    r_tfp = 0.075 * math.exp(-tfp_viol / 0.002)
    return round(r_fmt + r_acc + r_dir + r_bev + r_tfp, 5)


def sfc_v51_1step_reward(completions: List[Any], ground_truth: List[Dict[str, float]], **kwargs) -> List[float]:
    out: List[float] = []
    for comp, truth in zip(completions, ground_truth):
        txt = comp[0]["content"] if isinstance(comp, list) else str(comp)
        pred, has_cot = parse_pred_v51(txt)
        out.append(score_single_delta(pred, has_cot, truth))
    return out


def passthrough_chained_reward(completions: List[Any], chained_4q_reward: List[float], **kwargs) -> List[float]:
    return [float(r) for r in chained_4q_reward]


def _load_gpu_stack():
    from datasets import load_dataset
    from unsloth import FastLanguageModel
    from trl import SFTTrainer, SFTConfig, GRPOTrainer, GRPOConfig
    try:
        from trl.experimental.openenv import generate_rollout_completions
    except ImportError:
        from vllm import SamplingParams

        def generate_rollout_completions(trainer, prompt_texts: List[str]) -> List[Dict[str, Any]]:
            sp = SamplingParams(
                temperature=getattr(trainer.args, "temperature", 0.9),
                top_p=getattr(trainer.args, "top_p", 0.95),
                max_tokens=trainer.args.max_completion_length,
                logprobs=1,
            )
            vllm_engine = getattr(trainer, "llm", None) or trainer.vllm_client
            outs = vllm_engine.generate(prompt_texts, sampling_params=sp, use_tqdm=False)
            results: List[Dict[str, Any]] = []
            for o in outs:
                seq = o.outputs[0]
                comp_ids = list(seq.token_ids)
                lps = [
                    float(step_dict[tok_id].logprob) if (step_dict and tok_id in step_dict) else 0.0
                    for tok_id, step_dict in zip(comp_ids, seq.logprobs or [])
                ]
                results.append({
                    "prompt_ids": list(o.prompt_token_ids),
                    "completion_ids": comp_ids,
                    "logprobs": lps,
                })
            return results

    return load_dataset, FastLanguageModel, SFTTrainer, SFTConfig, GRPOTrainer, GRPOConfig, generate_rollout_completions


def make_4q_chained_rollout_func(tokenizer, generate_rollout_completions, gamma: float = 0.92):
    step_rng = random.Random(2026)

    def chained_4q_rollout(prompts: List[Any], trainer) -> Dict[str, Any]:
        G = trainer.args.num_generations
        raw_meta = trainer._current_4q_meta
        if len(prompts) == len(raw_meta):
            prompts = [p for p in prompts for _ in range(G)]
            meta_batch = [m for m in raw_meta for _ in range(G)]
        else:
            meta_batch = raw_meta
        N = len(prompts)
        B = max(1, N // G)

        buffers: List[List[Dict[str, Any]]] = []
        for p in prompts:
            user_str = p[-1]["content"] if isinstance(p, list) else str(p)
            m_arr = re.search(
                r"TRAILING_4Q_STATE:\s*(\[.*?\])\s*ANNOUNCED_NEXT_QUARTER_POLICY:",
                user_str,
                flags=re.DOTALL,
            )
            buffers.append(json.loads(m_arr.group(1)))

        group_h_grad = [step_rng.choices([0, 1, 2, 3], weights=[0.15, 0.25, 0.30, 0.30])[0] for _ in range(B)]

        saved_prompt_ids: List[List[int]] = [[] for _ in range(N)]
        saved_comp_ids: List[List[int]] = [[] for _ in range(N)]
        saved_logprobs: List[List[float]] = [[] for _ in range(N)]
        step_parsed_preds: List[List[Tuple[Dict[str, float] | None, bool]]] = [[] for _ in range(N)]
        final_states: List[Dict[str, Any]] = [{} for _ in range(N)]
        parse_broken = [False] * N

        for h in range(4):
            step_prompt_texts: List[str] = []
            for i in range(N):
                pol_h = meta_batch[i]["policies_4q"][h]
                msgs = [
                    {"role": "system", "content": SYSTEM_PROMPT_V51},
                    {
                        "role": "user",
                        "content": (
                            f"TRAILING_4Q_STATE:\n{json.dumps(buffers[i], indent=2)}\n\n"
                            f"ANNOUNCED_NEXT_QUARTER_POLICY:\n{json.dumps(pol_h, indent=2)}"
                        ),
                    },
                ]
                step_prompt_texts.append(
                    tokenizer.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
                )

            rollout_outs = generate_rollout_completions(trainer, step_prompt_texts)

            for i, out in enumerate(rollout_outs):
                b_idx = i // G
                txt = tokenizer.decode(out["completion_ids"], skip_special_tokens=True)
                pred_d, has_cot = parse_pred_v51(txt)
                step_parsed_preds[i].append((pred_d, has_cot))

                if h == group_h_grad[b_idx]:
                    saved_prompt_ids[i] = out["prompt_ids"]
                    saved_comp_ids[i] = out["completion_ids"]
                    saved_logprobs[i] = out["logprobs"]

                pol_h = meta_batch[i]["policies_4q"][h]
                if pred_d is None:
                    parse_broken[i] = True
                    used_d = {k: 0.0 for k in TARGET_KEYS_V51}
                else:
                    used_d = pred_d

                next_s = integrate_step_v51(buffers[i][-1], pol_h, used_d)
                buffers[i] = buffers[i][1:] + [next_s]
                if h == 3:
                    final_states[i] = next_s

        chained_rewards: List[float] = []
        weight_norm = sum(gamma ** h for h in range(4))

        for i in range(N):
            true_seq = meta_batch[i]["true_states_4q"]
            sim_prev = copy.deepcopy(meta_batch[i]["init_window_4q"][-1])
            disc_sum = 0.0
            for h in range(4):
                pred_d, has_cot = step_parsed_preds[i][h]
                step_truth_d = compute_deltas_v51(sim_prev, true_seq[h], damping=1.0)
                disc_sum += (gamma ** h) * score_single_delta(pred_d, has_cot, step_truth_d)
                used_d = pred_d if pred_d is not None else {k: 0.0 for k in TARGET_KEYS_V51}
                sim_prev = integrate_step_v51(sim_prev, meta_batch[i]["policies_4q"][h], used_d)

            r_traj = disc_sum / weight_norm
            if parse_broken[i]:
                r_terminal = 0.0
            else:
                true_q4 = true_seq[3]
                pred_q4 = final_states[i]
                lvl_mae = sum(
                    abs(float(pred_q4[k]) - float(true_q4[k])) / LEVEL_ANCHOR_SCALES[k]
                    for k in LEVEL_ANCHOR_SCALES
                ) / len(LEVEL_ANCHOR_SCALES)
                r_terminal = 0.25 * math.exp(-lvl_mae)

            chained_rewards.append(round((0.80 * r_traj) + r_terminal, 5))

        return {
            "prompt_ids": saved_prompt_ids,
            "completion_ids": saved_comp_ids,
            "logprobs": saved_logprobs,
            "chained_4q_reward": chained_rewards,
        }

    return chained_4q_rollout


def _latest_ckpt(out_dir: str) -> str | None:
    p = Path(out_dir)
    if not p.exists():
        return None
    ckpts = sorted(p.glob("checkpoint-*"), key=lambda x: int(x.name.split("-")[-1]))
    return str(ckpts[-1]) if ckpts else None


def load_24b_lora(FastLanguageModel, model_path: str, max_seq_len: int = 3072):
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=model_path,
        max_seq_length=max_seq_len,
        load_in_4bit=True,
        fast_inference=True,
        gpu_memory_utilization=0.45,
    )
    if not hasattr(model, "peft_config"):
        model = FastLanguageModel.get_peft_model(
            model,
            r=32,
            target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
            lora_alpha=32,
            lora_dropout=0.0,
            use_gradient_checkpointing="unsloth",
            random_state=42,
        )
    return model, tokenizer


def run_stage1_sft(base_model: str, out_dir: str) -> None:
    load_dataset, FastLanguageModel, SFTTrainer, SFTConfig, _, _, _ = _load_gpu_stack()
    if (Path(out_dir) / "adapter_config.json").exists():
        print(f"[Skip] SFT adapter already completed at {out_dir}")
        return
    model, tokenizer = load_24b_lora(FastLanguageModel, base_model)
    ds = load_dataset("json", data_files={"train": "data/train_sfc_v51.jsonl"}, split="train")
    ds = ds.select(range(min(3500, len(ds))))

    def _fmt(ex):
        return {
            "text": tokenizer.apply_chat_template(
                ex["messages"] + [{"role": "assistant", "content": ex["completion_sft"]}],
                tokenize=False,
            )
        }

    trainer = SFTTrainer(
        model=model,
        processing_class=tokenizer,
        train_dataset=ds.map(_fmt),
        args=SFTConfig(
            output_dir=out_dir,
            dataset_text_field="text",
            per_device_train_batch_size=2,
            gradient_accumulation_steps=8,
            learning_rate=2e-5,
            num_train_epochs=1,
            bf16=True,
            logging_steps=10,
            save_strategy="steps",
            save_steps=100,
        ),
    )
    trainer.train(resume_from_checkpoint=_latest_ckpt(out_dir))
    model.save_pretrained(out_dir)
    tokenizer.save_pretrained(out_dir)


def run_stage2_grpo_1step(sft_dir: str, out_dir: str) -> None:
    load_dataset, FastLanguageModel, _, _, GRPOTrainer, GRPOConfig, _ = _load_gpu_stack()
    if (Path(out_dir) / "adapter_config.json").exists():
        print(f"[Skip] Stage-2 1Q-GRPO adapter already completed at {out_dir}")
        return
    model, tokenizer = load_24b_lora(FastLanguageModel, sft_dir)
    train_ds = load_dataset("json", data_files={"train": "data/train_sfc_v51.jsonl"}, split="train")
    eval_ds = load_dataset("json", data_files={"eval": "data/eval_sfc_v51.jsonl"}, split="eval")
    eval_ds = eval_ds.select(range(min(200, len(eval_ds))))

    trainer = GRPOTrainer(
        model=model,
        processing_class=tokenizer,
        reward_funcs=[sfc_v51_1step_reward],
        args=GRPOConfig(
            output_dir=out_dir,
            learning_rate=1e-5,
            beta=0.001,
            num_generations=8,
            per_device_train_batch_size=1,
            gradient_accumulation_steps=8,
            max_prompt_length=1856,
            max_completion_length=896,
            use_vllm=True,
            vllm_mode="colocate",
            bf16=True,
            logging_steps=5,
            save_steps=100,
            max_steps=400,
        ),
        train_dataset=train_ds,
        eval_dataset=eval_ds,
    )
    trainer.train(resume_from_checkpoint=_latest_ckpt(out_dir))
    model.save_pretrained(out_dir)
    tokenizer.save_pretrained(out_dir)


def run_stage3_grpo_4q_chained(grpo_1q_dir: str, out_dir: str) -> None:
    load_dataset, FastLanguageModel, _, _, GRPOTrainer, GRPOConfig, generate_rollout_completions = _load_gpu_stack()
    if (Path(out_dir) / "adapter_config.json").exists():
        print(f"[Skip] Stage-3 4Q-GRPO adapter already completed at {out_dir}")
        return

    class Chained4QGRPOTrainer(GRPOTrainer):
        def _prepare_inputs(self, generation_batch):
            if isinstance(generation_batch, list) and "policies_4q" in generation_batch[0]:
                self._current_4q_meta = generation_batch
            elif isinstance(generation_batch, dict) and "policies_4q" in generation_batch:
                n = len(generation_batch["policies_4q"])
                self._current_4q_meta = [
                    {
                        "init_window_4q": generation_batch["init_window_4q"][i],
                        "policies_4q": generation_batch["policies_4q"][i],
                        "true_states_4q": generation_batch["true_states_4q"][i],
                    }
                    for i in range(n)
                ]
            return super()._prepare_inputs(generation_batch)

    model, tokenizer = load_24b_lora(FastLanguageModel, grpo_1q_dir)
    ep_ds = load_dataset("json", data_files={"train": "data/train_episodes_4q_v51.jsonl"}, split="train")

    trainer = Chained4QGRPOTrainer(
        model=model,
        processing_class=tokenizer,
        reward_funcs=[passthrough_chained_reward],
        rollout_func=make_4q_chained_rollout_func(tokenizer, generate_rollout_completions, gamma=0.92),
        args=GRPOConfig(
            output_dir=out_dir,
            learning_rate=5e-6,
            beta=0.002,
            num_generations=8,
            per_device_train_batch_size=1,
            gradient_accumulation_steps=8,
            max_prompt_length=1856,
            max_completion_length=896,
            use_vllm=True,
            vllm_mode="colocate",
            bf16=True,
            logging_steps=5,
            save_steps=50,
            max_steps=250,
        ),
        train_dataset=ep_ds,
    )
    trainer.train(resume_from_checkpoint=_latest_ckpt(out_dir))
    model.save_pretrained(out_dir)
    tokenizer.save_pretrained(out_dir)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=["sft", "grpo_1q", "grpo_4q"], required=True)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--out", default="checkpoints/magistral_24b_sfc")
    args = parser.parse_args()

    if args.stage == "sft":
        run_stage1_sft(args.model, f"{args.out}_sft")
    elif args.stage == "grpo_1q":
        run_stage2_grpo_1step(f"{args.out}_sft", f"{args.out}_grpo_1q")
    else:
        run_stage3_grpo_4q_chained(f"{args.out}_grpo_1q", f"{args.out}_grpo")
__EOF_AB_SFC_V53_PAYLOAD__

cat > eval_v51_benchmarks.py <<'__EOF_AB_SFC_V53_PAYLOAD__'
"""
eval_v51_benchmarks.py
11-Key AB-SFC v5.3+ 1-Step Benchmark Suite:
  0. Poledna et al. (2023) Conditional Monte Carlo ABM Ensemble Ceiling (K=8)
  1. Persistence (Δ=0)
  2. Multi-Target L2 Ridge Regression
  3. Litterman-Minnesota Bayesian VAR — BVARX(4)
  4. Base Magistral-24B
  5. GRPO Magistral-24B
"""
from __future__ import annotations
import argparse
from concurrent.futures import ProcessPoolExecutor
import copy
import json
import math
import os
import random
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np

from build_dataset_v51 import (
    SYSTEM_PROMPT_V51,
    SCALES_V51_FULL,
    TARGET_KEYS_V51,
    compute_deltas_v51,
)
from stress_test_v5_0 import HardenedMacroEconomyV51, inject_adversarial_policy

STATE_FEATURE_KEYS: Tuple[str, ...] = (
    "fed_rate_pct", "top_tax_pct", "unemployed", "unfilled_vacancies",
    "land_price_usd", "house_price_usd", "mortgages_total_k", "foreclosures",
    "inflation_ann_pct", "capex_rd_k", "bank_car_pct", "med_frontier_tfp", "economy_mean_tfp",
)

TARGET_TO_STATE_KEY: Dict[str, str] = {
    "d_unemployed": "unemployed",
    "d_vacancies": "unfilled_vacancies",
    "d_land_price_pct": "land_price_usd",
    "d_house_price_pct": "house_price_usd",
    "d_mortgages_k": "mortgages_total_k",
    "d_foreclosures": "foreclosures",
    "d_inflation_pct": "inflation_ann_pct",
    "d_capex_rd_k": "capex_rd_k",
    "d_bank_car_pct": "bank_car_pct",
    "d_med_tfp": "med_frontier_tfp",
    "d_mean_tfp": "economy_mean_tfp",
}


@dataclass
class EvalExample:
    idx: int
    messages: List[Dict[str, str]]
    window_4q: List[Dict[str, Any]]
    announced_policy: Dict[str, float]
    ground_truth: Dict[str, float]
    is_shock: bool
    shock_tags: List[str]


def parse_user_payload(user_content: str) -> Tuple[List[Dict[str, Any]], Dict[str, float]]:
    m_win = re.search(r"TRAILING_4Q_STATE:\s*(\[.*?\])\s*ANNOUNCED_NEXT_QUARTER_POLICY:", user_content, flags=re.DOTALL)
    m_pol = re.search(r"ANNOUNCED_NEXT_QUARTER_POLICY:\s*(\{.*?\})", user_content, flags=re.DOTALL)
    if not m_win or not m_pol:
        raise ValueError("Could not parse TRAILING_4Q_STATE or ANNOUNCED_NEXT_QUARTER_POLICY.")
    window_4q = json.loads(m_win.group(1))
    announced = {k: float(v) for k, v in json.loads(m_pol.group(1)).items() if isinstance(v, (int, float))}
    return window_4q, announced


def classify_shock_quarter(window_4q: List[Dict[str, Any]], announced: Dict[str, float]) -> Tuple[bool, List[str]]:
    prev = window_4q[-1]
    next_fed = announced["announced_fed_rate_pct"]
    next_tax = announced.get("top_bracket_4_pct", 38.0 * announced.get("announced_tax_mult", 1.0))
    d_fed = abs(next_fed - float(prev["fed_rate_pct"]))
    d_tax = abs(next_tax - float(prev["top_tax_pct"]))
    prev_car = float(prev["bank_car_pct"])

    tags: List[str] = []
    if next_fed <= 0.75:
        tags.append("ZLB_0.5%")
    if next_fed >= 13.5:
        tags.append("VOLCKER_16%")
    if d_fed >= 2.0:
        tags.append("FED_JUMP>=200bps")
    if d_tax >= 6.0:
        tags.append("TAX_SHIFT>=6%")
    if prev_car < 9.2:
        tags.append("BASEL_FDIC_CRUNCH")
    return (len(tags) > 0), tags


def load_jsonl_examples(path: Path, max_rows: int | None = None) -> List[EvalExample]:
    examples: List[EvalExample] = []
    with path.open("r", encoding="utf-8") as fp:
        for idx, line in enumerate(fp):
            if max_rows is not None and idx >= max_rows:
                break
            row = json.loads(line)
            msgs = row.get("messages") or row.get("prompt")
            user_txt = next(m["content"] for m in msgs if m["role"] == "user")
            win4, pol = parse_user_payload(user_txt)
            truth = {k: float(row["ground_truth"][k]) for k in TARGET_KEYS_V51}
            is_shock, tags = classify_shock_quarter(win4, pol)
            examples.append(EvalExample(idx, msgs, win4, pol, truth, is_shock, tags))
    return examples


def _mc_1step_world_worker(
    spec: Tuple[int, int, int, int | None, int, bool]
) -> Tuple[List[Dict[str, Any]], List[Dict[str, float]]]:
    """Simulates a world and computes K-run conditional Monte Carlo 1-step ensemble predictions at every quarter."""
    world_seed, nat_seed, quarters, adv_regime_slot, mc_runs, build_eval_payloads = spec
    sim = HardenedMacroEconomyV51(world_seed=world_seed, nat_seed=nat_seed)
    for _ in range(16):
        sim.step_town()

    payloads: List[Dict[str, Any]] = []
    mc_preds: List[Dict[str, float]] = []

    for q in range(1, quarters + 1):
        win4 = [dict(x) for x in sim.history[-4:]]
        prev = dict(sim.history[-1])
        if adv_regime_slot is not None:
            inject_adversarial_policy(sim, adv_regime_slot, q)
        pol = dict(sim.announce_next_policy())

        if mc_runs > 0:
            acc = {k: 0.0 for k in TARGET_KEYS_V51}
            for m in range(mc_runs):
                clone = copy.deepcopy(sim)
                clone.rng = random.Random(world_seed * 1009 + q * 131 + (m + 1) * 7919)
                clone._pending_policy = dict(pol)
                c_curr, _ = clone.step_town()
                c_d = compute_deltas_v51(prev, c_curr, damping=1.0)
                for k in TARGET_KEYS_V51:
                    acc[k] += c_d[k]
            mc_preds.append({k: round(acc[k] / mc_runs, 4) for k in TARGET_KEYS_V51})

        curr, _ = sim.step_town()
        if build_eval_payloads:
            truth = compute_deltas_v51(prev, curr, damping=1.0)
            payloads.append({"win4": win4, "pol": pol, "truth": truth})

    return payloads, mc_preds


def synthesize_adversarial_v51_examples(
    num_worlds: int = 16,
    quarters_per_world: int = 40,
    mc_runs: int = 0,
) -> Tuple[List[EvalExample], List[Dict[str, float]]]:
    specs = []
    for offset in range(1, num_worlds + 1):
        seed_id = 5000 + offset
        regime_slot = min(50, ((offset - 1) % 4) * 15 + 2)
        specs.append((seed_id * 131, seed_id * 977, quarters_per_world, regime_slot, mc_runs, True))

    workers = min(max(1, (os.cpu_count() or 4)), 10)
    out: List[EvalExample] = []
    mc_all: List[Dict[str, float]] = []
    idx_counter = 100_000

    with ProcessPoolExecutor(max_workers=workers) as pool:
        for payloads, mc_w in pool.map(_mc_1step_world_worker, specs, chunksize=2):
            mc_all.extend(mc_w)
            for item in payloads:
                win4, pol, truth = item["win4"], item["pol"], item["truth"]
                user_txt = (
                    f"TRAILING_4Q_STATE:\n{json.dumps(win4, indent=2)}\n\n"
                    f"ANNOUNCED_NEXT_QUARTER_POLICY:\n{json.dumps(pol, indent=2)}"
                )
                msgs = [
                    {"role": "system", "content": SYSTEM_PROMPT_V51},
                    {"role": "user", "content": user_txt},
                ]
                is_shock, tags = classify_shock_quarter(win4, pol)
                out.append(EvalExample(idx_counter, msgs, win4, pol, truth, is_shock, tags))
                idx_counter += 1
    return out, mc_all


def compute_heldout_mc_ceiling(n_rows: int, mc_runs: int = 8) -> List[Dict[str, float]]:
    """Replays held-out eval seeds (1001..1040, 60q/world) in parallel to compute K-seed 1-step MC ceiling."""
    if n_rows <= 0 or mc_runs <= 0:
        return []
    total_eval_seeds = 40
    quarters_pw = 60
    needed_worlds = min(total_eval_seeds, math.ceil(n_rows / quarters_pw))
    specs = []
    for idx in range(needed_worlds):
        s = 1001 + idx
        is_adv = (idx / total_eval_seeds) >= (1.0 - 0.15)
        adv_slot = ((s % 50) + 1) if is_adv else None
        specs.append((s * 131, s * 977, quarters_pw, adv_slot, mc_runs, False))

    workers = min(max(1, (os.cpu_count() or 4)), 10)
    mc_preds: List[Dict[str, float]] = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for _, mc_w in pool.map(_mc_1step_world_worker, specs, chunksize=1):
            mc_preds.extend(mc_w)
    return mc_preds[:n_rows]


def featurize_example(ex: EvalExample) -> np.ndarray:
    feats: List[float] = []
    for q_state in ex.window_4q:
        for k in STATE_FEATURE_KEYS:
            feats.append(float(q_state.get(k, 0.0)))
    q_last, q_prev = ex.window_4q[-1], ex.window_4q[-2]
    for k in STATE_FEATURE_KEYS:
        feats.append(float(q_last.get(k, 0.0)) - float(q_prev.get(k, 0.0)))

    next_fed = float(ex.announced_policy["announced_fed_rate_pct"])
    next_mult = float(ex.announced_policy.get("announced_tax_mult", 1.0))
    next_top = float(ex.announced_policy.get("top_bracket_4_pct", 38.0 * next_mult))
    feats.extend([
        next_fed, next_mult, next_top,
        next_fed - float(q_last["fed_rate_pct"]),
        next_top - float(q_last["top_tax_pct"]),
    ])
    return np.asarray(feats, dtype=np.float64)


class MultiTargetRidgeForecaster:
    def __init__(self, alphas: Tuple[float, ...] = (0.1, 1.0, 10.0, 50.0, 200.0)) -> None:
        self.alphas = alphas
        self.x_mean: np.ndarray | None = None
        self.x_std: np.ndarray | None = None
        self.weights: np.ndarray | None = None
        self.best_alpha: float = 10.0

    def fit(self, train_examples: List[EvalExample]) -> None:
        X = np.vstack([featurize_example(e) for e in train_examples])
        Y = np.asarray([[e.ground_truth[k] for k in TARGET_KEYS_V51] for e in train_examples], dtype=np.float64)

        self.x_mean = X.mean(axis=0, keepdims=True)
        self.x_std = np.where(X.std(axis=0, keepdims=True) < 1e-8, 1.0, X.std(axis=0, keepdims=True))
        Xs = (X - self.x_mean) / self.x_std
        Xb = np.hstack([Xs, np.ones((Xs.shape[0], 1), dtype=np.float64)])

        split = max(1, int(0.85 * len(Xb)))
        X_tr, X_va = Xb[:split], Xb[split:]
        Y_tr, Y_va = Y[:split], Y[split:]
        scale_vec = np.asarray([SCALES_V51_FULL[k] for k in TARGET_KEYS_V51], dtype=np.float64)

        eye = np.eye(Xb.shape[1], dtype=np.float64)
        eye[-1, -1] = 0.0

        best_err = float("inf")
        for alpha in self.alphas:
            W = np.linalg.solve(X_tr.T @ X_tr + alpha * eye, X_tr.T @ Y_tr)
            if len(X_va) > 0:
                norm_mae = float(np.mean(np.abs((X_va @ W) - Y_va) / scale_vec))
                if norm_mae < best_err:
                    best_err = norm_mae
                    self.best_alpha = alpha

        self.weights = np.linalg.solve(Xb.T @ Xb + self.best_alpha * eye, Xb.T @ Y)
        print(f"[Ridge] Fit on {len(train_examples):,} rows | Selected L2 alpha={self.best_alpha}")

    def predict_all(self, eval_examples: List[EvalExample]) -> List[Dict[str, float]]:
        assert self.weights is not None and self.x_mean is not None and self.x_std is not None
        X = np.vstack([featurize_example(e) for e in eval_examples])
        Xs = (X - self.x_mean) / self.x_std
        Xb = np.hstack([Xs, np.ones((Xs.shape[0], 1), dtype=np.float64)])
        preds = Xb @ self.weights
        return [{k: round(float(row[j]), 4) for j, k in enumerate(TARGET_KEYS_V51)} for row in preds]


class MinnesotaBVARForecaster:
    """
    4-Lag Bayesian VAR with Exogenous Policy Conditioning (BVARX-4) using a Litterman-Minnesota prior:
      - Quadratic lag-decay precision (`l^2` penalty for lag l in {1, 2, 3, 4}),
      - Cross-variable shrinkage (`theta_cross = 4.0x` tighter prior on cross-series lags vs own-series lags),
      - Weakly shrunk announced policy block (`Fed rate`, `Top tax`, policy jumps) and unpenalized intercept.
    """

    def __init__(
        self,
        lambdas: Tuple[float, ...] = (0.5, 2.0, 10.0, 40.0, 150.0, 500.0),
        cross_tightness: float = 4.0,
    ) -> None:
        self.lambdas = lambdas
        self.cross_tightness = cross_tightness
        self.x_mean: np.ndarray | None = None
        self.x_std: np.ndarray | None = None
        self.weights: np.ndarray | None = None
        self.best_lambda: float = 10.0

    def _prior_diag_for_target(self, target_key: str) -> np.ndarray:
        own_state_k = TARGET_TO_STATE_KEY[target_key]
        n_s = len(STATE_FEATURE_KEYS)
        penalties: List[float] = []
        # 4 lag blocks in chronological order [t-3 (lag 4), t-2 (lag 3), t-1 (lag 2), t (lag 1)]
        for block_idx in range(4):
            lag_l = 4 - block_idx
            lag_decay = float(lag_l ** 2)
            for s_k in STATE_FEATURE_KEYS:
                mult = 1.0 if s_k == own_state_k else self.cross_tightness
                penalties.append(mult * lag_decay)
        # First-difference momentum block (q_last - q_prev)
        for s_k in STATE_FEATURE_KEYS:
            penalties.append(0.75 if s_k == own_state_k else (0.65 * self.cross_tightness))
        # 5 exogenous announced policy features + 1 intercept
        penalties.extend([0.25] * 5)
        penalties.append(0.0)
        assert len(penalties) == 4 * n_s + n_s + 5 + 1
        return np.asarray(penalties, dtype=np.float64)

    def fit(self, train_examples: List[EvalExample]) -> None:
        X = np.vstack([featurize_example(e) for e in train_examples])
        Y = np.asarray([[e.ground_truth[k] for k in TARGET_KEYS_V51] for e in train_examples], dtype=np.float64)

        self.x_mean = X.mean(axis=0, keepdims=True)
        self.x_std = np.where(X.std(axis=0, keepdims=True) < 1e-8, 1.0, X.std(axis=0, keepdims=True))
        Xs = (X - self.x_mean) / self.x_std
        Xb = np.hstack([Xs, np.ones((Xs.shape[0], 1), dtype=np.float64)])

        split = max(1, int(0.85 * len(Xb)))
        X_tr, X_va = Xb[:split], Xb[split:]
        Y_tr, Y_va = Y[:split], Y[split:]
        scale_vec = np.asarray([SCALES_V51_FULL[k] for k in TARGET_KEYS_V51], dtype=np.float64)

        prior_diags = [self._prior_diag_for_target(tk) for tk in TARGET_KEYS_V51]
        xtx_tr = X_tr.T @ X_tr
        xty_tr = X_tr.T @ Y_tr

        best_err = float("inf")
        for lam in self.lambdas:
            W_cand = np.column_stack([
                np.linalg.solve(xtx_tr + lam * np.diag(prior_diags[j]), xty_tr[:, j])
                for j in range(len(TARGET_KEYS_V51))
            ])
            if len(X_va) > 0:
                norm_mae = float(np.mean(np.abs((X_va @ W_cand) - Y_va) / scale_vec))
                if norm_mae < best_err:
                    best_err = norm_mae
                    self.best_lambda = lam

        xtx_full = Xb.T @ Xb
        xty_full = Xb.T @ Y
        self.weights = np.column_stack([
            np.linalg.solve(xtx_full + self.best_lambda * np.diag(prior_diags[j]), xty_full[:, j])
            for j in range(len(TARGET_KEYS_V51))
        ])
        print(f"[Minnesota BVAR(4)] Fit on {len(train_examples):,} rows | Selected lambda={self.best_lambda}")

    def predict_all(self, eval_examples: List[EvalExample]) -> List[Dict[str, float]]:
        assert self.weights is not None and self.x_mean is not None and self.x_std is not None
        X = np.vstack([featurize_example(e) for e in eval_examples])
        Xs = (X - self.x_mean) / self.x_std
        Xb = np.hstack([Xs, np.ones((Xs.shape[0], 1), dtype=np.float64)])
        preds = Xb @ self.weights
        return [{k: round(float(row[j]), 4) for j, k in enumerate(TARGET_KEYS_V51)} for row in preds]


def predict_persistence(eval_examples: List[EvalExample]) -> List[Dict[str, float]]:
    zero_vec = {k: 0.0 for k in TARGET_KEYS_V51}
    return [dict(zero_vec) for _ in eval_examples]


def extract_pred_json(text: str) -> Tuple[Dict[str, float] | None, bool]:
    has_cot = bool(re.search(r"(\[THINK\].*?\[/THINK\]|<think>.*?</think>)", text, flags=re.DOTALL))
    m = re.search(r"```json\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
    if not m:
        candidates = re.findall(r"\{[^{}]*\"d_unemployed\"[^{}]*\}", text, flags=re.DOTALL)
        raw_json = candidates[-1] if candidates else None
    else:
        raw_json = m.group(1)

    if not raw_json:
        return None, has_cot
    try:
        obj = json.loads(raw_json)
        if all(k in obj and isinstance(obj[k], (int, float)) for k in TARGET_KEYS_V51):
            return {k: float(obj[k]) for k in TARGET_KEYS_V51}, has_cot
    except Exception:
        pass
    return None, has_cot


def run_24b_batched_inference(
    base_model: str,
    grpo_lora_path: str | None,
    examples: List[EvalExample],
    max_tokens: int = 896,
    backend: str = "vllm",
) -> Tuple[List[str], List[str]]:
    from transformers import AutoTokenizer
    from vllm import LLM, SamplingParams
    from vllm.lora.request import LoRARequest

    tokenizer = AutoTokenizer.from_pretrained(base_model)
    prompts = [
        tokenizer.apply_chat_template(ex.messages, tokenize=False, add_generation_prompt=True)
        for ex in examples
    ]

    enable_lora = bool(grpo_lora_path and Path(grpo_lora_path).exists())
    llm = LLM(
        model=base_model,
        enable_lora=enable_lora,
        max_lora_rank=64,
        quantization="bitsandbytes",
        load_format="bitsandbytes",
        gpu_memory_utilization=0.85,
        max_model_len=3072,
    )
    sampling = SamplingParams(temperature=0.0, max_tokens=max_tokens)
    base_outs = llm.generate(prompts, sampling)
    base_texts = [o.outputs[0].text for o in base_outs]

    grpo_texts: List[str] = []
    if enable_lora:
        lora_req = LoRARequest("grpo_v53_adapter", 1, grpo_lora_path)
        grpo_outs = llm.generate(prompts, sampling, lora_request=lora_req)
        grpo_texts = [o.outputs[0].text for o in grpo_outs]
    return base_texts, grpo_texts


def score_predictions(
    examples: List[EvalExample],
    preds: List[Dict[str, float] | None],
    cot_flags: List[bool] | None = None,
    is_llm: bool = False,
) -> Dict[str, Any]:
    if not examples:
        return {}
    n_total = len(examples)
    valid_json, sign_hits, sign_total, bev_ok, tfp_ok = 0, 0, 0, 0, 0
    norm_maes: List[float] = []
    per_key_err: Dict[str, List[float]] = {k: [] for k in TARGET_KEYS_V51}
    rlvr_scores: List[float] = []

    for i, (ex, pred) in enumerate(zip(examples, preds)):
        truth = ex.ground_truth
        has_cot = cot_flags[i] if cot_flags is not None else False
        if pred is None:
            rlvr_scores.append(0.0)
            norm_maes.append(2.50)
            for k in TARGET_KEYS_V51:
                per_key_err[k].append(2.50)
            continue

        valid_json += 1
        errs = [abs(pred[k] - truth[k]) / SCALES_V51_FULL[k] for k in TARGET_KEYS_V51]
        for k, e in zip(TARGET_KEYS_V51, errs):
            per_key_err[k].append(e)
        mean_err = sum(errs) / len(errs)
        norm_maes.append(mean_err)

        row_hits, row_active = 0, 0
        for k, s in SCALES_V51_FULL.items():
            if abs(truth[k]) >= 0.15 * s:
                row_active += 1
                sign_total += 1
                if pred[k] != 0.0 and ((pred[k] > 0) == (truth[k] > 0)):
                    row_hits += 1
                    sign_hits += 1

        is_bev = (pred["d_unemployed"] * pred["d_vacancies"]) <= 2.0
        is_tfp = (pred["d_mean_tfp"] >= -1e-4) and (pred["d_med_tfp"] >= -1e-4)
        bev_ok += int(is_bev)
        tfp_ok += int(is_tfp)

        r_fmt = (0.15 if has_cot else 0.05) if is_llm else 0.15
        r_acc = 0.45 * math.exp(-mean_err)
        r_dir = 0.25 * (row_hits / max(1, row_active))
        r_bev = 0.075 if is_bev else 0.0
        tfp_viol = max(0.0, -pred["d_mean_tfp"]) + max(0.0, -pred["d_med_tfp"])
        r_tfp = 0.075 * math.exp(-tfp_viol / 0.002)
        rlvr_scores.append(r_fmt + r_acc + r_dir + r_bev + r_tfp)

    return {
        "n": n_total,
        "valid_pct": round(100.0 * valid_json / n_total, 1),
        "norm_mae": round(sum(norm_maes) / n_total, 4),
        "sign_acc_pct": round(100.0 * sign_hits / max(1, sign_total), 1),
        "beveridge_pct": round(100.0 * bev_ok / max(1, valid_json), 1),
        "tfp_law_pct": round(100.0 * tfp_ok / max(1, valid_json), 1),
        "rlvr_reward": round(sum(rlvr_scores) / n_total, 4),
        "per_variable_norm_mae": {k: round(sum(v) / len(v), 3) for k, v in per_key_err.items()},
    }


def print_leaderboard(title: str, rows: Dict[str, Dict[str, Any]]) -> None:
    sample_n = next((v["n"] for v in rows.values() if v), 0)
    print(f"\n{'=' * 92}\n {title} (N = {sample_n:,} quarters)\n{'=' * 92}")
    print(
        f"{'Forecaster':<26} | {'Valid%':>6} | {'NormMAE (↓)':>11} | "
        f"{'SignAcc% (↑)':>12} | {'Beveridge%':>10} | {'TFP-Law%':>8} | {'RLVR (↑)':>8}"
    )
    print("-" * 92)
    for name, m in rows.items():
        if m:
            print(
                f"{name:<26} | {m['valid_pct']:>5.1f}% | {m['norm_mae']:>11.4f} | "
                f"{m['sign_acc_pct']:>11.1f}% | {m['beveridge_pct']:>9.1f}% | "
                f"{m['tfp_law_pct']:>7.1f}% | {m['rlvr_reward']:>8.4f}"
            )


def main() -> None:
    parser = argparse.ArgumentParser(description="AB-SFC v5.3 1-Step Benchmark Suite")
    parser.add_argument("--train-file", default="data/train_sfc_v51.jsonl")
    parser.add_argument("--eval-file", default="data/eval_sfc_v51.jsonl")
    parser.add_argument("--base-model", default="mistralai/Magistral-Small-2507")
    parser.add_argument("--grpo-lora", default="checkpoints/magistral_24b_sfc_grpo")
    parser.add_argument("--backend", choices=["vllm", "baselines_only"], default="vllm")
    parser.add_argument("--max-eval", type=int, default=600)
    parser.add_argument("--mc-runs", type=int, default=8, help="Poledna Monte Carlo ABM ceiling runs K (0 to skip)")
    parser.add_argument("--include-adversarial", action="store_true")
    parser.add_argument("--out-json", default="results/eval_v51_report.json")
    args = parser.parse_args()

    train_examples = load_jsonl_examples(Path(args.train_file))
    eval_examples = load_jsonl_examples(Path(args.eval_file), max_rows=args.max_eval)
    n_heldout = len(eval_examples)
    mc_preds_all: List[Dict[str, float]] = []
    if args.mc_runs > 0:
        print(f"[Poledna MC-{args.mc_runs}] Computing {args.mc_runs}-seed conditional ABM ceiling on held-out quarters...")
        mc_preds_all.extend(compute_heldout_mc_ceiling(n_heldout, mc_runs=args.mc_runs))

    if args.include_adversarial:
        adv, adv_mc = synthesize_adversarial_v51_examples(
            num_worlds=16, quarters_per_world=40, mc_runs=args.mc_runs
        )
        print(f"[Stress] Appended {len(adv):,} adversarial ZLB / 16% Volcker quarters.")
        eval_examples.extend(adv)
        if args.mc_runs > 0:
            mc_preds_all.extend(adv_mc)

    model_preds: Dict[str, Tuple[List[Dict[str, float] | None], List[bool] | None, bool]] = {}
    if args.mc_runs > 0 and len(mc_preds_all) == len(eval_examples):
        model_preds[f"0. Poledna MC-{args.mc_runs} Ceiling"] = (mc_preds_all, None, False)

    model_preds["1. Persistence (Δ=0)"] = (predict_persistence(eval_examples), None, False)

    ridge = MultiTargetRidgeForecaster()
    ridge.fit(train_examples)
    model_preds["2. Ridge Regression (L2)"] = (ridge.predict_all(eval_examples), None, False)

    bvar = MinnesotaBVARForecaster()
    bvar.fit(train_examples)
    model_preds["3. Minnesota BVAR(4)"] = (bvar.predict_all(eval_examples), None, False)

    if args.backend != "baselines_only":
        base_texts, grpo_texts = run_24b_batched_inference(
            args.base_model, args.grpo_lora, eval_examples, backend=args.backend
        )
        base_parsed = [extract_pred_json(t) for t in base_texts]
        model_preds["4. Base Magistral-24B"] = ([p for p, _ in base_parsed], [c for _, c in base_parsed], True)
        if grpo_texts:
            grpo_parsed = [extract_pred_json(t) for t in grpo_texts]
            model_preds["5. GRPO Magistral-24B"] = ([p for p, _ in grpo_parsed], [c for _, c in grpo_parsed], True)

    normal_idx = [i for i, e in enumerate(eval_examples) if not e.is_shock]
    shock_idx = [i for i, e in enumerate(eval_examples) if e.is_shock]

    def _subset(indices: List[int]) -> Dict[str, Dict[str, Any]]:
        sub_ex = [eval_examples[i] for i in indices]
        return {
            name: score_predictions(
                sub_ex,
                [preds[i] for i in indices],
                [cots[i] for i in indices] if cots is not None else None,
                is_llm=is_llm,
            )
            for name, (preds, cots, is_llm) in model_preds.items()
        }

    report = {
        "all_quarters": _subset(list(range(len(eval_examples)))),
        "normal_quarters": _subset(normal_idx),
        "extreme_shock_quarters": _subset(shock_idx),
    }

    print_leaderboard("ALL HELD-OUT QUARTERS", report["all_quarters"])
    print_leaderboard("NORMAL QUARTERS", report["normal_quarters"])
    print_leaderboard("EXTREME ZLB / 16% VOLCKER / BASEL-CRUNCH SHOCK QUARTERS", report["extreme_shock_quarters"])

    out_path = Path(args.out_json)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nSaved full JSON benchmark report to {out_path}")


if __name__ == "__main__":
    main()
__EOF_AB_SFC_V53_PAYLOAD__

cat > eval_v51_rollout_80q.py <<'__EOF_AB_SFC_V53_PAYLOAD__'
"""
eval_v51_rollout_80q.py
80-Quarter (20-Year) Closed-Loop Autoregressive Rollout Evaluator for AB-SFC v5.3.
"""
from __future__ import annotations
import argparse
from concurrent.futures import ProcessPoolExecutor
import copy
import json
import os
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Tuple

from stress_test_v5_0 import HardenedMacroEconomyV51, inject_adversarial_policy
from build_dataset_v51 import (
    SYSTEM_PROMPT_V51,
    SCALES_V51_FULL,
    TARGET_KEYS_V51,
    compute_deltas_v51,
)
from eval_v51_benchmarks import (
    EvalExample,
    MinnesotaBVARForecaster,
    MultiTargetRidgeForecaster,
    classify_shock_quarter,
    extract_pred_json,
    load_jsonl_examples,
)

LEVEL_SCALES_V51: Dict[str, float] = {
    "unemployed": 25.0,
    "unfilled_vacancies": 18.0,
    "land_price_usd": 750.0,
    "house_price_usd": 550.0,
    "mortgages_total_k": 45.0,
    "foreclosures": 4.0,
    "inflation_ann_pct": 3.5,
    "capex_rd_k": 22.0,
    "bank_car_pct": 1.8,
    "med_frontier_tfp": 0.08,
    "economy_mean_tfp": 0.08,
}
ENDOGENOUS_LEVEL_KEYS: Tuple[str, ...] = tuple(LEVEL_SCALES_V51.keys())

HORIZON_BUCKETS: Tuple[Tuple[str, int, int], ...] = (
    ("H01-H04 (Yr 1)", 1, 4),
    ("H05-H12 (Yrs 2-3)", 5, 12),
    ("H13-H20 (Yrs 4-5)", 13, 20),
    ("H21-H40 (Yrs 6-10)", 21, 40),
    ("H41-H60 (Yrs 11-15)", 41, 60),
    ("H61-H80 (Yrs 16-20)", 61, 80),
)


@dataclass
class GroundTruthWorldTrajectory:
    world_id: str
    is_adversarial: bool
    initial_window_4q: List[Dict[str, Any]]
    announced_policies: List[Dict[str, float]]
    true_states: List[Dict[str, Any]]
    true_deltas: List[Dict[str, float]]
    mc_records: List[Dict[str, Any]] | None = None


def _rollout_world_worker(
    spec: Tuple[int, int, bool, int, int, int]
) -> GroundTruthWorldTrajectory:
    idx, n_normal_worlds, is_adv, horizon, warmup_qtrs, mc_runs = spec
    seed_base = 8000 + idx
    sim = HardenedMacroEconomyV51(world_seed=seed_base * 149, nat_seed=seed_base * 983)
    for _ in range(warmup_qtrs):
        sim.step_town()

    sim_t0 = copy.deepcopy(sim) if mc_runs > 0 else None
    init_win4 = copy.deepcopy(sim.history[-4:])
    policies: List[Dict[str, float]] = []
    states: List[Dict[str, Any]] = []
    deltas: List[Dict[str, float]] = []

    for h in range(1, horizon + 1):
        prev_s = sim.history[-1]
        if is_adv:
            adv_slot = ((idx - n_normal_worlds) % 4) * 15 + 2
            inject_adversarial_policy(sim, min(50, adv_slot), h)
        pol = copy.deepcopy(sim.announce_next_policy())
        curr_s, _ = sim.step_town()
        policies.append(pol)
        states.append(copy.deepcopy(curr_s))
        deltas.append(compute_deltas_v51(prev_s, curr_s, damping=1.0))

    mc_records: List[Dict[str, Any]] | None = None
    if mc_runs > 0 and sim_t0 is not None:
        clones = []
        for m in range(mc_runs):
            cl = copy.deepcopy(sim_t0)
            cl.rng = random.Random(seed_base * 10_007 + (m + 1) * 7_919)
            clones.append(cl)

        mc_records = []
        prev_ens_state = copy.deepcopy(init_win4[-1])
        for h in range(horizon):
            pol_h = policies[h]
            step_states = []
            for cl in clones:
                cl._pending_policy = dict(pol_h)
                cs, _ = cl.step_town()
                step_states.append(cs)

            ens_state: Dict[str, Any] = {
                "quarter": int(prev_ens_state["quarter"]) + 1,
                "fed_rate_pct": pol_h["announced_fed_rate_pct"],
                "top_tax_pct": pol_h["top_bracket_4_pct"],
            }
            for k in ENDOGENOUS_LEVEL_KEYS:
                prec = 4 if "tfp" in k else (2 if k in ("mortgages_total_k", "inflation_ann_pct", "capex_rd_k", "bank_car_pct") else 1)
                ens_state[k] = round(sum(float(s[k]) for s in step_states) / mc_runs, prec)

            ens_delta = compute_deltas_v51(prev_ens_state, ens_state, damping=1.0)
            viol = check_structural_domain_violations(ens_state, ens_delta)
            mc_records.append({
                "pred_state": ens_state,
                "pred_delta": ens_delta,
                "violations": viol,
                "parse_failed": False,
            })
            prev_ens_state = ens_state

    tag = f"adv_seed_{seed_base}" if is_adv else f"norm_seed_{seed_base}"
    return GroundTruthWorldTrajectory(tag, is_adv, init_win4, policies, states, deltas, mc_records)


def generate_80q_eval_worlds(
    n_normal_worlds: int = 16,
    n_adversarial_worlds: int = 8,
    horizon: int = 80,
    warmup_qtrs: int = 16,
    mc_runs: int = 8,
) -> List[GroundTruthWorldTrajectory]:
    total = n_normal_worlds + n_adversarial_worlds
    specs = [
        (idx, n_normal_worlds, idx >= n_normal_worlds, horizon, warmup_qtrs, mc_runs)
        for idx in range(total)
    ]
    workers = min(max(1, (os.cpu_count() or 4)), 10)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(_rollout_world_worker, specs, chunksize=1))


def check_structural_domain_violations(raw_next_state: Dict[str, Any], pred_delta: Dict[str, float]) -> Dict[str, bool]:
    neg_stock = (
        raw_next_state["unemployed"] < -0.5
        or raw_next_state["unfilled_vacancies"] < -0.5
        or raw_next_state["land_price_usd"] <= 1.0
        or raw_next_state["house_price_usd"] <= 1.0
        or raw_next_state["mortgages_total_k"] < -0.5
        or raw_next_state["foreclosures"] < -0.5
        or raw_next_state["capex_rd_k"] < -0.5
        or raw_next_state["bank_car_pct"] < -0.1
    )
    tfp_decay = (pred_delta["d_mean_tfp"] < -1e-4) or (pred_delta["d_med_tfp"] < -1e-4)
    explosive = (
        abs(raw_next_state["inflation_ann_pct"]) > 250.0
        or raw_next_state["land_price_usd"] > 500_000.0
        or raw_next_state["unemployed"] > 1000.0
    )
    return {
        "negative_stock_violation": neg_stock,
        "tfp_decay_violation": tfp_decay,
        "explosive_divergence": explosive,
        "any_violation": (neg_stock or tfp_decay or explosive),
    }


def integrate_predicted_state(
    prev_state: Dict[str, Any],
    announced_pol: Dict[str, float],
    pred_delta: Dict[str, float] | None,
) -> Tuple[Dict[str, Any], Dict[str, float], Dict[str, bool], bool]:
    parse_failed = pred_delta is None
    d = pred_delta if pred_delta is not None else {k: 0.0 for k in TARGET_KEYS_V51}

    raw_next = {
        "quarter": int(prev_state["quarter"]) + 1,
        "fed_rate_pct": announced_pol["announced_fed_rate_pct"],
        "top_tax_pct": announced_pol["top_bracket_4_pct"],
        "unemployed": round(prev_state["unemployed"] + d["d_unemployed"], 1),
        "unfilled_vacancies": round(prev_state["unfilled_vacancies"] + d["d_vacancies"], 1),
        "land_price_usd": round(prev_state["land_price_usd"] * (1.0 + d["d_land_price_pct"] / 100.0), 1),
        "house_price_usd": round(prev_state["house_price_usd"] * (1.0 + d["d_house_price_pct"] / 100.0), 1),
        "mortgages_total_k": round(prev_state["mortgages_total_k"] + d["d_mortgages_k"], 2),
        "foreclosures": round(prev_state["foreclosures"] + d["d_foreclosures"], 1),
        "inflation_ann_pct": round(prev_state["inflation_ann_pct"] + d["d_inflation_pct"], 2),
        "capex_rd_k": round(prev_state["capex_rd_k"] + d["d_capex_rd_k"], 2),
        "bank_car_pct": round(prev_state["bank_car_pct"] + d["d_bank_car_pct"], 2),
        "med_frontier_tfp": round(prev_state["med_frontier_tfp"] + d["d_med_tfp"], 4),
        "economy_mean_tfp": round(prev_state["economy_mean_tfp"] + d["d_mean_tfp"], 4),
    }
    violations = check_structural_domain_violations(raw_next, d)

    safe_next = dict(raw_next)
    safe_next["land_price_usd"] = round(max(1.0, min(1_000_000.0, raw_next["land_price_usd"])), 1)
    safe_next["house_price_usd"] = round(max(1.0, min(1_000_000.0, raw_next["house_price_usd"])), 1)
    safe_next["inflation_ann_pct"] = round(max(-500.0, min(500.0, raw_next["inflation_ann_pct"])), 2)
    return safe_next, d, violations, parse_failed


def build_rollout_messages(window_4q: List[Dict[str, Any]], announced_pol: Dict[str, float]) -> List[Dict[str, str]]:
    user_txt = (
        f"TRAILING_4Q_STATE:\n{json.dumps(window_4q, indent=2)}\n\n"
        f"ANNOUNCED_NEXT_QUARTER_POLICY:\n{json.dumps(announced_pol, indent=2)}"
    )
    return [
        {"role": "system", "content": SYSTEM_PROMPT_V51},
        {"role": "user", "content": user_txt},
    ]


def rollout_tabular_forecaster(
    worlds: List[GroundTruthWorldTrajectory],
    ridge_model: MultiTargetRidgeForecaster | None,
    horizon: int,
) -> List[List[Dict[str, Any]]]:
    W = len(worlds)
    buffers = [copy.deepcopy(w.initial_window_4q) for w in worlds]
    all_records: List[List[Dict[str, Any]]] = [[] for _ in range(W)]
    zero_d = {k: 0.0 for k in TARGET_KEYS_V51}

    for h in range(horizon):
        if ridge_model is None:
            step_preds: List[Dict[str, float] | None] = [dict(zero_d) for _ in range(W)]
        else:
            synth_examples = []
            for w_idx, w in enumerate(worlds):
                pol = w.announced_policies[h]
                is_shk, tags = classify_shock_quarter(buffers[w_idx], pol)
                synth_examples.append(EvalExample(w_idx, [], buffers[w_idx], pol, dict(zero_d), is_shk, tags))
            step_preds = ridge_model.predict_all(synth_examples)

        for w_idx, w in enumerate(worlds):
            pol = w.announced_policies[h]
            next_state, used_d, viol, p_fail = integrate_predicted_state(buffers[w_idx][-1], pol, step_preds[w_idx])
            buffers[w_idx] = buffers[w_idx][1:] + [next_state]
            all_records[w_idx].append({
                "pred_state": next_state,
                "pred_delta": used_d,
                "violations": viol,
                "parse_failed": p_fail,
            })
    return all_records


def rollout_24b_vllm_synchronized(
    worlds: List[GroundTruthWorldTrajectory],
    base_model: str,
    grpo_lora_path: str | None,
    horizon: int,
    max_tokens: int = 896,
) -> Tuple[List[List[Dict[str, Any]]], List[List[Dict[str, Any]]] | None]:
    from transformers import AutoTokenizer
    from vllm import LLM, SamplingParams
    from vllm.lora.request import LoRARequest

    tokenizer = AutoTokenizer.from_pretrained(base_model)
    enable_lora = bool(grpo_lora_path and Path(grpo_lora_path).exists())
    llm = LLM(
        model=base_model,
        enable_lora=enable_lora,
        max_lora_rank=64,
        quantization="bitsandbytes",
        load_format="bitsandbytes",
        gpu_memory_utilization=0.85,
        max_model_len=3072,
    )
    sampling = SamplingParams(temperature=0.0, max_tokens=max_tokens)
    lora_req = LoRARequest("grpo_v53_rollout", 1, grpo_lora_path) if enable_lora else None

    def _run_single_policy(tag: str, req) -> List[List[Dict[str, Any]]]:
        W = len(worlds)
        buffers = [copy.deepcopy(w.initial_window_4q) for w in worlds]
        records: List[List[Dict[str, Any]]] = [[] for _ in range(W)]
        print(f"[vLLM 80Q Rollout] Running {horizon} horizons x {W} worlds for {tag}...")
        for h in range(horizon):
            prompts = [
                tokenizer.apply_chat_template(
                    build_rollout_messages(buffers[w_idx], worlds[w_idx].announced_policies[h]),
                    tokenize=False,
                    add_generation_prompt=True,
                )
                for w_idx in range(W)
            ]
            outs = llm.generate(prompts, sampling, lora_request=req, use_tqdm=False)
            for w_idx, o in enumerate(outs):
                pred_d, _ = extract_pred_json(o.outputs[0].text)
                pol = worlds[w_idx].announced_policies[h]
                next_s, used_d, viol, p_fail = integrate_predicted_state(buffers[w_idx][-1], pol, pred_d)
                buffers[w_idx] = buffers[w_idx][1:] + [next_s]
                records[w_idx].append({
                    "pred_state": next_s,
                    "pred_delta": used_d,
                    "violations": viol,
                    "parse_failed": p_fail,
                })
            if (h + 1) % 10 == 0:
                print(f"  -> Completed horizon Q+{h + 1}/{horizon} for {tag}")
        return records

    base_rec = _run_single_policy("Base Magistral-24B", None)
    grpo_rec = _run_single_policy("GRPO Magistral-24B", lora_req) if enable_lora else None
    return base_rec, grpo_rec


def summarize_80q_rollout(
    worlds: List[GroundTruthWorldTrajectory],
    records: List[List[Dict[str, Any]]],
    only_adversarial: bool | None = None,
) -> Dict[str, Any]:
    selected_indices = [
        i for i, w in enumerate(worlds)
        if (only_adversarial is None) or (w.is_adversarial == only_adversarial)
    ]
    if not selected_indices:
        return {}
    horizon = len(worlds[0].true_states)
    bucket_results: Dict[str, Dict[str, float]] = {}

    for b_name, h_start, h_end in HORIZON_BUCKETS:
        lvl_errs, delta_errs = [], []
        sign_hits, sign_tot, viol_cnt, parse_ok, steps_cnt = 0, 0, 0, 0, 0

        for w_idx in selected_indices:
            w = worlds[w_idx]
            for h in range(h_start - 1, min(horizon, h_end)):
                rec = records[w_idx][h]
                true_s, true_d = w.true_states[h], w.true_deltas[h]
                pred_s, pred_d = rec["pred_state"], rec["pred_delta"]

                steps_cnt += 1
                parse_ok += int(not rec["parse_failed"])
                viol_cnt += int(rec["violations"]["any_violation"])

                l_err = sum(
                    abs(float(pred_s[k]) - float(true_s[k])) / LEVEL_SCALES_V51[k]
                    for k in ENDOGENOUS_LEVEL_KEYS
                ) / len(ENDOGENOUS_LEVEL_KEYS)
                lvl_errs.append(min(15.0, l_err))

                d_err = sum(
                    abs(pred_d[k] - true_d[k]) / SCALES_V51_FULL[k] for k in TARGET_KEYS_V51
                ) / len(TARGET_KEYS_V51)
                delta_errs.append(min(15.0, d_err))

                for k, s in SCALES_V51_FULL.items():
                    if abs(true_d[k]) >= 0.20 * s:
                        sign_tot += 1
                        if pred_d[k] != 0.0 and ((pred_d[k] > 0) == (true_d[k] > 0)):
                            sign_hits += 1

        bucket_results[b_name] = {
            "level_norm_mae": round(sum(lvl_errs) / max(1, len(lvl_errs)), 4),
            "delta_norm_mae": round(sum(delta_errs) / max(1, len(delta_errs)), 4),
            "sign_acc_pct": round(100.0 * sign_hits / max(1, sign_tot), 1),
            "violation_pct": round(100.0 * viol_cnt / max(1, steps_cnt), 1),
            "valid_json_pct": round(100.0 * parse_ok / max(1, steps_cnt), 1),
        }

    stable_quarters = horizon
    for h in range(horizon):
        h_err = sum(
            sum(
                abs(float(records[w_idx][h]["pred_state"][k]) - float(worlds[w_idx].true_states[h][k]))
                / LEVEL_SCALES_V51[k]
                for k in ENDOGENOUS_LEVEL_KEYS
            ) / len(ENDOGENOUS_LEVEL_KEYS)
            for w_idx in selected_indices
        ) / len(selected_indices)
        if h_err > 2.0:
            stable_quarters = h
            break

    return {
        "n_worlds": len(selected_indices),
        "stable_horizon_qtrs_under_2sigma": stable_quarters,
        "buckets": bucket_results,
    }


def print_80q_rollout_report(title: str, summaries: Dict[str, Dict[str, Any]]) -> None:
    print(f"\n{'=' * 106}\n {title}\n{'=' * 106}")
    b_labels = [b[0] for b in HORIZON_BUCKETS]
    print(
        f"{'Forecaster':<24} | {'StableQ':>7} | "
        + " | ".join(f"{lbl.split()[0]:>9}" for lbl in b_labels)
        + f" | {'Q61-80 Sign%':>12} | {'Q61-80 Viol%':>12}"
    )
    print("-" * 106)
    for name, s in summaries.items():
        if s:
            b = s["buckets"]
            drift_cols = " | ".join(f"{b[lbl]['level_norm_mae']:>9.3f}" for lbl in b_labels)
            last_b = b[b_labels[-1]]
            print(
                f"{name:<24} | {s['stable_horizon_qtrs_under_2sigma']:>6}q | "
                f"{drift_cols} | {last_b['sign_acc_pct']:>11.1f}% | {last_b['violation_pct']:>11.1f}%"
            )


def main() -> None:
    parser = argparse.ArgumentParser(description="80-Quarter Autoregressive Rollout Benchmark (AB-SFC v5.3)")
    parser.add_argument("--train-file", default="data/train_sfc_v51.jsonl")
    parser.add_argument("--base-model", default="mistralai/Magistral-Small-2507")
    parser.add_argument("--grpo-lora", default="checkpoints/magistral_24b_sfc_grpo")
    parser.add_argument("--backend", choices=["vllm", "baselines_only"], default="vllm")
    parser.add_argument("--horizon", type=int, default=80)
    parser.add_argument("--normal-worlds", type=int, default=16)
    parser.add_argument("--adversarial-worlds", type=int, default=8)
    parser.add_argument("--mc-runs", type=int, default=8, help="Poledna Monte Carlo ABM ceiling runs K (0 to skip)")
    parser.add_argument("--out-json", default="results/eval_v51_rollout_80q.json")
    args = parser.parse_args()

    train_examples = load_jsonl_examples(Path(args.train_file))
    ridge = MultiTargetRidgeForecaster()
    ridge.fit(train_examples)

    bvar = MinnesotaBVARForecaster()
    bvar.fit(train_examples)

    if args.mc_runs > 0:
        print(f"[Poledna MC-{args.mc_runs}] Simulating {args.normal_worlds + args.adversarial_worlds} worlds x {args.horizon}q + {args.mc_runs}-run MC ABM ceiling...")
    worlds = generate_80q_eval_worlds(
        args.normal_worlds, args.adversarial_worlds, args.horizon, mc_runs=args.mc_runs
    )
    all_rollouts: Dict[str, List[List[Dict[str, Any]]]] = {}
    if args.mc_runs > 0 and all(w.mc_records is not None for w in worlds):
        all_rollouts[f"0. Poledna MC-{args.mc_runs} (Oracle)"] = [w.mc_records for w in worlds]  # type: ignore[misc]
    all_rollouts["1. Persistence (Frozen)"] = rollout_tabular_forecaster(worlds, None, args.horizon)
    all_rollouts["2. Ridge Autoregressive"] = rollout_tabular_forecaster(worlds, ridge, args.horizon)
    all_rollouts["3. BVAR(4) Minnesota"] = rollout_tabular_forecaster(worlds, bvar, args.horizon)  # type: ignore[arg-type]

    if args.backend == "vllm":
        base_rec, grpo_rec = rollout_24b_vllm_synchronized(
            worlds, args.base_model, args.grpo_lora, args.horizon
        )
        all_rollouts["4. Base Magistral-24B"] = base_rec
        if grpo_rec is not None:
            all_rollouts["5. GRPO Magistral-24B"] = grpo_rec

    report = {
        "normal_80q_worlds": {
            k: summarize_80q_rollout(worlds, rec, only_adversarial=False) for k, rec in all_rollouts.items()
        },
        "adversarial_zlb_volcker_80q_worlds": {
            k: summarize_80q_rollout(worlds, rec, only_adversarial=True) for k, rec in all_rollouts.items()
        },
    }
    print_80q_rollout_report("NORMAL HELD-OUT WORLDS (80-QUARTER LEVEL DRIFT)", report["normal_80q_worlds"])
    print_80q_rollout_report("ADVERSARIAL ZLB <-> 16% VOLCKER WORLDS (80Q DRIFT)", report["adversarial_zlb_volcker_80q_worlds"])

    out_p = Path(args.out_json)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nSaved full 80-quarter rollout report to {out_p}")


if __name__ == "__main__":
    main()
__EOF_AB_SFC_V53_PAYLOAD__

cat > setup_cloud_gpu.sh <<'__EOF_AB_SFC_V53_PAYLOAD__'
#!/usr/bin/env bash
set -euo pipefail

PYTHON_VERSION="${PYTHON_VERSION:-3.12}"
VENV_DIR="${VENV_DIR:-.venv}"

if [[ -d "/workspace" && -w "/workspace" ]]; then
    CACHE_ROOT="/workspace/.cache_sfc"
else
    CACHE_ROOT="${HOME}/.cache_sfc"
fi
mkdir -p "${CACHE_ROOT}/huggingface" "${CACHE_ROOT}/vllm" "${CACHE_ROOT}/uv"

if ! command -v nvidia-smi >/dev/null 2>&1; then
    echo "ERROR: nvidia-smi not found. Launch on an A100/H100 GPU instance."
    exit 1
fi

GPU_INFO="$(nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader | head -n1)"
DRIVER_MAJOR="$(nvidia-smi --query-gpu=driver_version --format=csv,noheader | head -n1 | cut -d'.' -f1 | tr -dc '0-9')"
echo "[GPU] Detected: ${GPU_INFO}"

if command -v apt-get >/dev/null 2>&1 && [[ "${EUID}" -eq 0 ]]; then
    apt-get update -qq
    DEBIAN_FRONTEND=noninteractive apt-get install -y -qq \
        git curl build-essential cmake ninja-build pkg-config libssl-dev rclone >/dev/null || true
fi

if ! command -v uv >/dev/null 2>&1; then
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="${HOME}/.local/bin:${PATH}"
fi

export UV_CACHE_DIR="${CACHE_ROOT}/uv"
uv venv "${VENV_DIR}" --python "${PYTHON_VERSION}" --seed
# shellcheck disable=SC1091
source "${VENV_DIR}/bin/activate"

if [[ "${DRIVER_MAJOR}" -ge 580 ]]; then
    echo "[CUDA] Driver ${DRIVER_MAJOR}.x >= 580 -> installing vLLM 0.34.0 (cu130)"
    uv pip install "vllm==0.34.0" --torch-backend=cu130
else
    echo "[CUDA] Driver ${DRIVER_MAJOR}.x < 580 -> installing vLLM (cu124)"
    uv pip install "vllm>=0.23.0,<0.35.0" --torch-backend=cu124
fi

uv pip install -r requirements.txt

cat > .env_gpu <<EOF
export HF_HOME="${CACHE_ROOT}/huggingface"
export VLLM_CACHE_DIR="${CACHE_ROOT}/vllm"
export HF_HUB_ENABLE_HF_TRANSFER=1
export PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True"
export VLLM_WORKER_MULTIPROC_METHOD="spawn"
export TOKENIZERS_PARALLELISM="false"
export TRL_EXPERIMENTAL_SILENCE="1"
EOF

if ! grep -q ".env_gpu" "${VENV_DIR}/bin/activate"; then
    echo "[ -f \"\$(pwd)/.env_gpu\" ] && source \"\$(pwd)/.env_gpu\"" >> "${VENV_DIR}/bin/activate"
fi
source .env_gpu

python3 - <<'PY'
import torch, vllm, trl, bitsandbytes, unsloth, mistral_common
assert torch.cuda.is_available(), "CUDA unavailable!"
vram_gb = torch.cuda.get_device_properties(0).total_memory / (1024 ** 3)
assert torch.cuda.is_bf16_supported(), "BF16 required!"
print(f"  [OK] {torch.cuda.get_device_name(0)} ({vram_gb:.1f} GB VRAM) | Torch {torch.__version__} | vLLM {vllm.__version__}")
PY
__EOF_AB_SFC_V53_PAYLOAD__
chmod +x setup_cloud_gpu.sh

cat > run_all.sh <<'__EOF_AB_SFC_V53_PAYLOAD__'
#!/usr/bin/env bash
set -euo pipefail

MODE="full_gpu"
BASE_MODEL="${BASE_MODEL:-mistralai/Magistral-Small-2507}"
CKPT_PREFIX="${CKPT_PREFIX:-checkpoints/magistral_24b_sfc}"
GCS_BUCKET="${GCS_BUCKET:-}"
RCLONE_GDRIVE_DEST="${RCLONE_GDRIVE_DEST:-}"
HF_UPLOAD_REPO="${HF_UPLOAD_REPO:-}"
AUTO_POWEROFF="${AUTO_POWEROFF:-0}"
POWEROFF_ON_FAILURE="${POWEROFF_ON_FAILURE:-0}"

if [[ -x ".venv/bin/python" ]]; then
    PY_BIN=".venv/bin/python"
else
    PY_BIN="python3"
fi

if [[ "${1:-}" == "--cpu-smoke" ]]; then
    MODE="cpu_smoke"
fi

sync_artifacts_to_cloud() {
    local stage_tag="${1:-final}"
    echo "[Backup] Syncing checkpoints & results (tag=${stage_tag})..."

    if [[ -n "${GCS_BUCKET}" ]]; then
        if command -v gcloud >/dev/null 2>&1; then
            gcloud storage rsync --recursive results "${GCS_BUCKET}/results" || true
            gcloud storage rsync --recursive checkpoints "${GCS_BUCKET}/checkpoints" || true
        elif command -v gsutil >/dev/null 2>&1; then
            gsutil -m rsync -r results "${GCS_BUCKET}/results" || true
            gsutil -m rsync -r checkpoints "${GCS_BUCKET}/checkpoints" || true
        fi
    fi

    if [[ -n "${RCLONE_GDRIVE_DEST}" ]] && command -v rclone >/dev/null 2>&1; then
        rclone copy results "${RCLONE_GDRIVE_DEST}/results" --transfers 4 || true
        rclone copy "${CKPT_PREFIX}_grpo" "${RCLONE_GDRIVE_DEST}/magistral_24b_sfc_grpo" --transfers 4 || true
    fi

    if [[ -n "${HF_UPLOAD_REPO}" ]] && command -v huggingface-cli >/dev/null 2>&1; then
        if [[ -d "${CKPT_PREFIX}_grpo" ]]; then
            huggingface-cli upload "${HF_UPLOAD_REPO}" "${CKPT_PREFIX}_grpo" "adapter_grpo" --private || true
        fi
        huggingface-cli upload "${HF_UPLOAD_REPO}" results "results" --private || true
    fi
}

shutdown_instance_safely() {
    echo "[Auto-Poweroff] Flushing disks and stopping cloud GPU billing..."
    sync
    if [[ -n "${RUNPOD_POD_ID:-}" ]] && command -v runpodctl >/dev/null 2>&1; then
        runpodctl stop pod "${RUNPOD_POD_ID}" || true
    elif [[ "${EUID}" -eq 0 ]]; then
        poweroff || shutdown -h now || true
    elif command -v sudo >/dev/null 2>&1; then
        sudo -n poweroff || sudo -n shutdown -h now || true
    fi
}

on_exit_trap() {
    local exit_code=$?
    if [[ "${MODE}" == "full_gpu" ]]; then
        sync_artifacts_to_cloud "exit_${exit_code}"
        if [[ "${exit_code}" -eq 0 && "${AUTO_POWEROFF}" == "1" ]]; then
            shutdown_instance_safely
        elif [[ "${exit_code}" -ne 0 && "${POWEROFF_ON_FAILURE}" == "1" ]]; then
            shutdown_instance_safely
        fi
    fi
    exit "${exit_code}"
}
trap on_exit_trap EXIT

echo "======================================================================"
echo " [Step 0/6] Static Syntax & 10-Module Cross-File Import Verification"
echo "======================================================================"
"${PY_BIN}" -m py_compile \
    clean_sfc_v5_0.py \
    clean_sfc_v5_2_patch.py \
    clean_sfc_v5_3.py \
    manual_policy_sim_v53.py \
    tx_inspector_v53.py \
    stress_test_v5_0.py \
    build_dataset_v51.py \
    train_24b_grpo.py \
    eval_v51_benchmarks.py \
    eval_v51_rollout_80q.py

"${PY_BIN}" -c "
import clean_sfc_v5_0, clean_sfc_v5_2_patch, clean_sfc_v5_3
import manual_policy_sim_v53, tx_inspector_v53
import stress_test_v5_0, build_dataset_v51, train_24b_grpo, eval_v51_benchmarks, eval_v51_rollout_80q
assert stress_test_v5_0.HardenedMacroEconomyV51 is clean_sfc_v5_3.MacroEconomyV53
assert len(build_dataset_v51.TARGET_KEYS_V51) == 11
print('All 10 v5.3 modules and 11-key schemas verified cleanly!')
"

echo "======================================================================"
echo " [Step 1/6] 50-Seed Adversarial ZLB (0.5%) / Volcker (16%) Stress Gate"
echo "======================================================================"
"${PY_BIN}" stress_test_v5_0.py

echo "======================================================================"
echo " [Step 2/6] Building v5.3 Perturbed 1-Step & 4Q Chained Datasets"
echo "======================================================================"
mkdir -p data checkpoints results
if [[ ! -s "data/train_sfc_v51.jsonl" || ! -s "data/train_episodes_4q_v51.jsonl" ]]; then
    "${PY_BIN}" build_dataset_v51.py
else
    echo "[Skip] Existing dataset files found in data/."
fi

if [[ "${MODE}" == "cpu_smoke" ]]; then
    echo "======================================================================"
    echo " [CPU Smoke Mode] Running 1-Step & 80-Quarter Tabular Baselines"
    echo "======================================================================"
    "${PY_BIN}" eval_v51_benchmarks.py --backend baselines_only --include-adversarial
    "${PY_BIN}" eval_v51_rollout_80q.py --backend baselines_only --horizon 80
    echo "[PASS] CPU smoke verification finished cleanly."
    exit 0
fi

echo "======================================================================"
echo " [Step 3/6] Stage 1: 24B QLoRA SFT Warmup"
echo "======================================================================"
"${PY_BIN}" train_24b_grpo.py --stage sft --model "${BASE_MODEL}" --out "${CKPT_PREFIX}"
sync_artifacts_to_cloud "after_sft"

echo "======================================================================"
echo " [Step 4/6] Stage 2: 24B 1-Step Perturbed-State GRPO (400 Steps)"
echo "======================================================================"
"${PY_BIN}" train_24b_grpo.py --stage grpo_1q --model "${BASE_MODEL}" --out "${CKPT_PREFIX}"
sync_artifacts_to_cloud "after_grpo_1q"

echo "======================================================================"
echo " [Step 5/6] Stage 3: 24B 4-Quarter Chained Closed-Loop GRPO (250 Steps)"
echo "======================================================================"
"${PY_BIN}" train_24b_grpo.py --stage grpo_4q --model "${BASE_MODEL}" --out "${CKPT_PREFIX}"
sync_artifacts_to_cloud "after_grpo_4q"

echo "======================================================================"
echo " [Step 6/6] Final Evaluation: 1-Step Shocks + 80-Quarter (20-Yr) Rollout"
echo "======================================================================"
"${PY_BIN}" eval_v51_benchmarks.py \
    --backend vllm \
    --base-model "${BASE_MODEL}" \
    --grpo-lora "${CKPT_PREFIX}_grpo" \
    --include-adversarial

"${PY_BIN}" eval_v51_rollout_80q.py \
    --backend vllm \
    --base-model "${BASE_MODEL}" \
    --grpo-lora "${CKPT_PREFIX}_grpo" \
    --horizon 80

echo "All v5.3 training & 80Q evaluation stages complete!"
__EOF_AB_SFC_V53_PAYLOAD__
chmod +x run_all.sh

echo "[Deploy] Unpacked all 15 files cleanly."
if [[ "${MODE}" == "--unpack-only" ]]; then
    exit 0
fi
if [[ "${MODE}" == "--cpu-smoke" ]]; then
    ./run_all.sh --cpu-smoke
    exit 0
fi
./setup_cloud_gpu.sh
# shellcheck disable=SC1091
source .venv/bin/activate
./run_all.sh
