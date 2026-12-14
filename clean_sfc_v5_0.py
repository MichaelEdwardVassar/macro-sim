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
