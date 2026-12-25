"""
clean_sfc_v5_3.py
Canonical MacroEconomyV53 Engine (First-Principles Overhaul):
  - 10 Exact Bilateral SFC Pairs including Corporate Bond Market (`corp_bonds` / `corp_bond_liab`).
  - Household return-sensitive savings preferences & smooth portfolio allocation (Deposits / T-Bills / Corp Bonds).
  - Real multi-heir estates (split evenly among adult children) & broad `equity_shares` ownership.
  - Illness-driven exponential aging mortality (no standalone Gompertz age death; MEDICINE cures aging illness).
  - Order-driven physical-capacity production `output = min(cap_l, cap_k)` (replacing Cobb-Douglas fixed 30% share).
  - Zero arbitrary caps on workers/firm, firm count, CapEx speed, or wage growth; ghost-zombie closure;
    100% direct R&D to doctors & engineers; machinery sales on sector switch; multi-sector guild education.
"""
from __future__ import annotations
from typing import Any, Dict, List, Optional, Tuple
import math

from clean_sfc_v5_0 import (
    SECTORS, GUILDS, SECTOR_GUILD, GUILD_HOME_SECTOR, GUILD_SECTORS,
    SECTOR_INIT_PRICE_CENTS, SECTOR_LABOR_PROD, SECTOR_CAPITAL_PROD,
    DEPR_HOUSING, DEPR_STRUCT, DEPR_MACH, DEPR_INFRA, DEPR_WARDROBE, DEPR_LUXURY,
    SPOIL_FOOD_PERISH, SPOIL_FOOD_STAPLE, CROSS_SECTOR_CAP,
    MORT_ACCIDENT_Q, MORT_K_ILL, MORT_P_ILL, MORT_K_NUT,
    illness_age_params, med_cure_fraction,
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
        pre_car = bank_eq / float(risk_assets)
        already_in_rec = self.bank_receivership_qtrs.get(bank, 0) > 0
        if bank not in self._failed_banks_this_q:
            self._failed_banks_this_q.add(bank)
            self.bank_failures_total[bank] = self.bank_failures_total.get(bank, 0) + 1
            self.last_bank_failures += 1
            if self.enable_speculator_banks and bank in self.speculator_banks:
                self.last_spec_bank_failures += 1
                self.cum_spec_bank_failures += 1
        self.bank_last_fail_q[bank] = self.quarter
        if self.enable_dynamic_banking and (
            pre_car < 0.015 or already_in_rec or self.bank_failures_total.get(bank, 0) >= 2
        ):
            self._pa_exit_candidates.add(bank)
        self.bank_receivership_qtrs[bank] = 8
        # Receivership marks underwater legacy bond/mortgage portfolio yields partway toward current market rates
        cur_tb_y = self._spot_tbill_yield()
        self.bank_bond_yield[bank] = 0.45 * self.bank_bond_yield.get(bank, cur_tb_y) + 0.55 * cur_tb_y
        self.bank_mort_yield[bank] = 0.45 * self.bank_mort_yield.get(bank, self.policy_rate + 0.02) + 0.55 * self._mortgage_rate(bank)

        min_target_eq = int(round(25_000_00 * self._bank_floor_scale()))
        if self.enable_dynamic_banking:
            min_target_eq = min(min_target_eq, max(4_000_00, int(0.12 * risk_assets)))
        target_eq = max(min_target_eq, int(self._era_bank_recap_target_car() * risk_assets))
        need_recap = max(0, target_eq - bank_eq)
        if need_recap <= 0:
            return 0

        # Tier 1: Shareholder Wipeout & Holding-Company Insider Clawback (38% double liability in Era 1, 20% modern)
        tier1_rem = int(need_recap * self._era_bank_tier1_clawback_frac())
        eq_holders = [c for c in self.citizens.values() if c.alive and c.equity_shares > 0.0]
        ordered_eq = sorted(
            eq_holders,
            key=lambda c: (c.bank != bank, -c.equity_shares, -self.ledger.get(c.hid, "deposit")),
        )
        era1_double_liab = self.enable_historical_eras and self.current_era == 1
        sh_dep_floor = 3_000_00 if era1_double_liab else 5_000_00
        sh_levy_frac = 0.28 if era1_double_liab else 0.15
        for sh_c in ordered_eq:
            if tier1_rem <= 0 or need_recap <= 0:
                break
            sh_dep = self.ledger.get(sh_c.hid, "deposit")
            levy_cap = int(max(0, sh_dep - sh_dep_floor) * sh_levy_frac)
            levy = min(need_recap, tier1_rem, levy_cap)
            if levy > 0:
                if sh_c.bank == bank:
                    self.ledger.post([
                        (sh_c.hid, "deposit", -levy),
                        (bank, "deposit_liab", +levy),
                        (bank, "bank_equity", -levy),
                        ("Shareholders", "bank_equity_asset", +levy),
                    ])
                else:
                    self._settle_reserves(sh_c.bank, levy)
                    self.ledger.post([
                        (sh_c.hid, "deposit", -levy),
                        (sh_c.bank, "deposit_liab", +levy),
                        *self._post_interbank_reserve_legs(sh_c.bank, bank, levy),
                        (bank, "bank_equity", -levy),
                        ("Shareholders", "bank_equity_asset", +levy),
                    ])
                self.last_shareholder_levy_cents += levy
                self._bank_recap_in_q[bank] = self._bank_recap_in_q.get(bank, 0) + levy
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
                        self._bank_recap_in_q[bank] = self._bank_recap_in_q.get(bank, 0) + hc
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
                self._bank_recap_in_q[bank] = self._bank_recap_in_q.get(bank, 0) + use_fund
                fdic_and_bridge += use_fund

        # Tier 4: Costly Treasury emergency bridge credit (bounded by available TSA under hard budget constraint)
        if need_recap > 0:
            self._ensure_treasury_tsa(need_recap, mandatory=True)
            bridge = need_recap
            if self.market_clearing_treasury and (not self.fed_backstop):
                bridge = min(need_recap, max(0, self.ledger.get("Treasury", "tsa_fed")))
            if bridge > 0:
                self.ledger.post([
                    ("Treasury", "tsa_fed", -bridge), ("Fed", "tsa_liab", +bridge),
                    (bank, "reserves", +bridge), ("Fed", "reserve_liab", -bridge),
                    (bank, "bank_equity", -bridge), ("Shareholders", "bank_equity_asset", +bridge),
                ])
                self.fdic_deficit_cents += bridge
                self._bank_recap_in_q[bank] = self._bank_recap_in_q.get(bank, 0) + bridge
                fdic_and_bridge += bridge
                need_recap -= bridge

        # Tier 4b: Extended Cyprus-style depositor bail-in if Treasury itself is cash-constrained (fed_backstop=False)
        if need_recap > 0:
            dep_holders: List[Tuple[str, int]] = []
            for c in self.citizens.values():
                if c.alive and c.bank == bank:
                    avail_b = max(0, self.ledger.get(c.hid, "deposit") - 50_00)
                    if avail_b > 0:
                        dep_holders.append((c.hid, avail_b))
            for f in self.firms.values():
                if f.bank == bank:
                    avail_f = max(0, self.ledger.get(f.fid, "deposit") - 50_00)
                    if avail_f > 0:
                        dep_holders.append((f.fid, avail_f))
            tot_dh = sum(a for _, a in dep_holders)
            take_dh = min(need_recap, tot_dh)
            if take_dh > 0:
                sh_dh = self._pro_rata_shares(
                    take_dh, [(eid, float(a)) for eid, a in dep_holders], caps=dict(dep_holders)
                )
                for eid, hc in sh_dh:
                    if hc > 0:
                        self.ledger.post([
                            (eid, "deposit", -hc),
                            (bank, "deposit_liab", +hc),
                            (bank, "bank_equity", -hc),
                            ("Shareholders", "bank_equity_asset", +hc),
                        ])
                        self.last_bail_in_cents += hc
                        self._bank_recap_in_q[bank] = self._bank_recap_in_q.get(bank, 0) + hc
                        need_recap -= hc

        # Tier 4c: Extreme sovereign-crisis fallback — debt-to-equity recap from peer banks' excess equity if still insolvent
        if need_recap > 0:
            peer_eq_floor = int(round(30_000_00 * self._bank_floor_scale()))
            peers_4c = [b for b in self.banks if b != bank]
            if len(peers_4c) > 1:
                peers_4c.sort(key=lambda b: (-self.ledger.get(b, "bank_equity"), b), reverse=True)
            for other_b in peers_4c:
                if need_recap <= 0:
                    break
                other_eq = max(0, -self.ledger.get(other_b, "bank_equity") - peer_eq_floor)
                peer_aid = min(need_recap, other_eq // 2)
                if peer_aid > 0:
                    self._settle_reserves(other_b, peer_aid)
                    self.ledger.post([
                        *self._post_interbank_reserve_legs(other_b, bank, peer_aid),
                        (other_b, "bank_equity", +peer_aid), (bank, "bank_equity", -peer_aid),
                    ])
                    self._bank_recap_in_q[bank] = self._bank_recap_in_q.get(bank, 0) + peer_aid
                    need_recap -= peer_aid

        # Tier 4d (v6.3): Extreme Gold/Sovereign-Default Solvency Floor (eliminates low-CAR zombie lag cleanly, $0.00 SFC)
        if (self.enable_historical_eras or self.enable_speculator_banks) and need_recap > 0:
            cur_eq_4d = -self.ledger.get(bank, "bank_equity")
            if cur_eq_4d < min_solvency_eq:
                solv_gap = max(0, min_solvency_eq + max(100_00, int(0.015 * risk_assets)) - cur_eq_4d)
                # 1) Bail-in uninsured clearinghouse IOUs (ib_liab) pro-rata across solvent peer creditors
                ib_owe_4d = -self.ledger.get(bank, "ib_liab")
                if solv_gap > 0 and ib_owe_4d > 0:
                    ib_creds_4d = []
                    for pb in self.banks:
                        if pb == bank:
                            continue
                        pb_a = self.ledger.get(pb, "ib_asset")
                        pb_rwa = max(1_00, self.ledger.get(pb, "loans") + int(0.50 * self.ledger.get(pb, "mortgages")))
                        pb_ex_eq = max(0, (-self.ledger.get(pb, "bank_equity")) - int(0.045 * pb_rwa))
                        cap_pb = min(pb_a, pb_ex_eq)
                        if cap_pb > 0:
                            ib_creds_4d.append((pb, cap_pb))
                    take_ib_4d = min(solv_gap, ib_owe_4d, sum(a for _, a in ib_creds_4d))
                    if take_ib_4d > 0 and ib_creds_4d:
                        sh_ib4 = self._pro_rata_shares(
                            take_ib_4d, [(pb, float(a)) for pb, a in ib_creds_4d], caps=dict(ib_creds_4d)
                        )
                        legs_4d: List[Tuple[str, str, int]] = [
                            (bank, "ib_liab", +take_ib_4d),
                            (bank, "bank_equity", -take_ib_4d),
                        ]
                        for pb, a_ib4 in sh_ib4:
                            legs_4d.extend([(pb, "ib_asset", -a_ib4), (pb, "bank_equity", +a_ib4)])
                            self.bank_q_losses_cents[pb] = self.bank_q_losses_cents.get(pb, 0) + a_ib4
                        self.ledger.post(legs_4d)
                        self._bank_recap_in_q[bank] = self._bank_recap_in_q.get(bank, 0) + take_ib_4d
                        solv_gap -= take_ib_4d
                # 2) Deep emergency depositor bail-in down to $5 floor if still insolvent
                if solv_gap > 0:
                    dep_4d: List[Tuple[str, int]] = []
                    for c_4d in self.citizens.values():
                        if c_4d.alive and c_4d.bank == bank:
                            av_c4 = max(0, self.ledger.get(c_4d.hid, "deposit") - 5_00)
                            if av_c4 > 0:
                                dep_4d.append((c_4d.hid, av_c4))
                    for f_4d in self.firms.values():
                        if f_4d.bank == bank:
                            av_f4 = max(0, self.ledger.get(f_4d.fid, "deposit") - 5_00)
                            if av_f4 > 0:
                                dep_4d.append((f_4d.fid, av_f4))
                    take_d4 = min(solv_gap, sum(a for _, a in dep_4d))
                    if take_d4 > 0 and dep_4d:
                        sh_d4 = self._pro_rata_shares(
                            take_d4, [(eid, float(a)) for eid, a in dep_4d], caps=dict(dep_4d)
                        )
                        for eid, hc4 in sh_d4:
                            if hc4 > 0:
                                self.ledger.post([
                                    (eid, "deposit", -hc4),
                                    (bank, "deposit_liab", +hc4),
                                    (bank, "bank_equity", -hc4),
                                    ("Shareholders", "bank_equity_asset", +hc4),
                                ])
                                self.last_bail_in_cents += hc4
                                self._bank_recap_in_q[bank] = self._bank_recap_in_q.get(bank, 0) + hc4
                                solv_gap -= hc4

        return fdic_and_bridge

    def _execute_bank_pa_merger(self, dead_b: str, acq_b: str) -> bool:
        """
        Purchase & Assumption (P&A) bank insolvency exit: migrates 100% of `dead_b`'s customers,
        deposits, loans, mortgages, T-bills, reserves, discount loans, interbank claims, and remaining
        equity cleanly to solvent peer `acq_b` with exact $0.00 SFC drift, zeroing every account of `dead_b`.
        """
        if dead_b == acq_b or dead_b not in self.banks or acq_b not in self.banks:
            return False

        dead_tb = max(0, self.ledger.get(dead_b, "tbills"))
        acq_tb = max(0, self.ledger.get(acq_b, "tbills"))
        dead_mort = max(0, self.ledger.get(dead_b, "mortgages"))
        acq_mort = max(0, self.ledger.get(acq_b, "mortgages"))
        if dead_tb > 0:
            self.bank_bond_yield[acq_b] = (
                acq_tb * self.bank_bond_yield.get(acq_b, self._spot_tbill_yield())
                + dead_tb * self.bank_bond_yield.get(dead_b, self._spot_tbill_yield())
            ) / float(max(1, acq_tb + dead_tb))
        if dead_mort > 0:
            self.bank_mort_yield[acq_b] = (
                acq_mort * self.bank_mort_yield.get(acq_b, self._mortgage_rate(acq_b))
                + dead_mort * self.bank_mort_yield.get(dead_b, self._mortgage_rate(dead_b))
            ) / float(max(1, acq_mort + dead_mort))

        # Exact zero-sum transfer of EVERY non-zero ledger balance of `dead_b` to `acq_b`
        legs: List[Tuple[str, str, int]] = []
        for (ent, acct), val in list(self.ledger.balances.items()):
            if ent == dead_b and val != 0:
                legs.append((dead_b, acct, -val))
                legs.append((acq_b, acct, +val))
        if legs:
            self.ledger.post(legs)

        # Cancel any self-owed interbank IOU created if dead_b and acq_b held opposite IB claims
        net_ib_self = min(
            max(0, self.ledger.get(acq_b, "ib_asset")),
            max(0, -self.ledger.get(acq_b, "ib_liab")),
        )
        if net_ib_self > 0:
            self.ledger.post([
                (acq_b, "ib_asset", -net_ib_self),
                (acq_b, "ib_liab", +net_ib_self),
            ])

        for c in self.citizens.values():
            if c.bank == dead_b:
                c.bank = acq_b
            if getattr(c, "spec_loan_bank", None) == dead_b:
                c.spec_loan_bank = acq_b
        for f in self.firms.values():
            if f.bank == dead_b:
                f.bank = acq_b

        self.banks.remove(dead_b)
        self.speculator_banks.discard(dead_b)
        self.spec_bank_loss_ema.pop(dead_b, None)
        for d_map in (
            self.bank_bond_yield,
            self.bank_mort_yield,
            self.bank_loss_ema,
            self.bank_q_losses_cents,
            self.bank_receivership_qtrs,
            self.bank_age_qtrs,
            self._bank_gold_shortfall_q,
            self.bank_reported_car,
            self.bank_last_report_q,
            self.bank_last_fail_q,
            self._bank_pca_active,
            self._bank_pca_qtrs,
        ):
            d_map.pop(dead_b, None)
        return True

    def _process_bank_pa_exits(self) -> int:
        """Executes P&A mergers for severely/repeatedly insolvent failed banks when >2 banks and a well-capitalized peer exist."""
        if (not self.enable_dynamic_banking) or (not self._pa_exit_candidates):
            self._pa_exit_candidates.clear()
            return 0
        exits_now = 0
        for dead_b in sorted(list(self._pa_exit_candidates)):
            if dead_b not in self.banks or len(self.banks) <= 2:
                continue
            dead_rwa = max(1_00, self.ledger.get(dead_b, "loans") + int(0.50 * self.ledger.get(dead_b, "mortgages")))
            dead_eq = -self.ledger.get(dead_b, "bank_equity")
            dead_dep = max(0, -self.ledger.get(dead_b, "deposit_liab"))
            acquirers = []
            for p in self.banks:
                if (
                    p == dead_b
                    or p in self._failed_banks_this_q
                    or self.bank_receivership_qtrs.get(p, 0) > 0
                    or self._bank_car(p) < 0.09
                ):
                    continue
                p_eq = -self.ledger.get(p, "bank_equity")
                p_dep = max(0, -self.ledger.get(p, "deposit_liab"))
                p_rwa = max(1_00, self.ledger.get(p, "loans") + int(0.50 * self.ledger.get(p, "mortgages")))
                # Only established peers large enough in equity and deposits to absorb the failed book safely
                post_car = (p_eq + dead_eq) / float(max(1_00, p_rwa + dead_rwa))
                if (
                    p_eq >= int(0.45 * max(0, dead_eq))
                    and p_dep >= int(0.20 * dead_dep)
                    and post_car >= 0.085
                ):
                    acquirers.append((p_eq, post_car, p))
            if not acquirers:
                continue
            acquirers.sort(key=lambda item: (item[0], item[1]), reverse=True)
            acq_b = acquirers[0][2]
            if self._execute_bank_pa_merger(dead_b, acq_b):
                exits_now += 1
                self.last_bank_exits += 1
                self.cum_bank_exits += 1
        self._pa_exit_candidates.clear()
        return exits_now

    def _spawn_entrant_bank(self, p_struct_u: int, p_mach: int, p_food: int) -> Optional[str]:
        """
        Endogenous commercial bank charter funded strictly by a syndicate of liquid living citizens
        (exact zero-sum SFC deposit->reserves/equity transfer + proportional equity_shares issuance).
        """
        if (not self.enable_dynamic_banking) or len(self.banks) >= 12:
            return None
        inc_eqs = [max(0, -self.ledger.get(b, "bank_equity")) for b in self.banks]
        mean_inc_eq = sum(inc_eqs) / max(1, len(inc_eqs))
        target_cap = max(int(round(8_000_00 * self.town_scale)), int(round(0.15 * mean_inc_eq)))

        inv_floor = max(1_800_00, int(round(3.0 * self._last_natural_wage_est)))
        max_synd = max(16, int(round(30 * self.town_scale)))
        synd_pool = sorted(
            [
                c for c in self.citizens.values()
                if c.alive and (self.ledger.get(c.hid, "deposit") + self.ledger.get(c.hid, "tbills")) > inv_floor + 800_00
            ],
            key=lambda x: self.ledger.get(x.hid, "deposit") + self.ledger.get(x.hid, "tbills"),
            reverse=True,
        )[:max_synd]
        if not synd_pool:
            return None

        # Check aggregate committable liquidity before posting any ledger entries
        planned: List[Tuple[CitizenV5, int]] = []
        plan_sum = 0
        for inv in synd_pool:
            if plan_sum >= target_cap:
                break
            tot_liq = self.ledger.get(inv.hid, "deposit") + self.ledger.get(inv.hid, "tbills")
            avail_c = max(0, tot_liq - inv_floor) // 4
            take = min(target_cap - plan_sum, avail_c)
            if take >= 200_00:
                planned.append((inv, take))
                plan_sum += take

        if plan_sum < int(round(0.85 * target_cap)):
            return None

        new_bank = f"Bank{self._next_bank_seq}"
        self._next_bank_seq += 1

        actual_contribs: List[Tuple[CitizenV5, int]] = []
        raised_actual = 0
        for inv, want_c in planned:
            if raised_actual >= target_cap:
                break
            cur_dep = self.ledger.get(inv.hid, "deposit")
            if cur_dep < inv_floor + want_c:
                inv_tb = self.ledger.get(inv.hid, "tbills")
                if inv_tb > 0:
                    self._redeem_citizen_tbills(inv.hid, min(inv_tb, (inv_floor + want_c) - cur_dep))
                    cur_dep = self.ledger.get(inv.hid, "deposit")
            act = min(want_c, target_cap - raised_actual, max(0, cur_dep - inv_floor))
            if act < 100_00:
                continue
            inv_b = inv.bank
            self._settle_reserves(inv_b, act)
            if self.monetary_regime == "gold_standard":
                act = min(act, max(0, self.ledger.get(inv_b, "reserves")))
                if act < 100_00:
                    continue
            self.ledger.post([
                (inv.hid, "deposit", -act),
                (inv_b, "deposit_liab", +act),
                *self._post_interbank_reserve_legs(inv_b, new_bank, act),
                (new_bank, "bank_equity", -act),
                ("Shareholders", "bank_equity_asset", +act),
            ])
            actual_contribs.append((inv, act))
            raised_actual += act

        if raised_actual <= 0:
            return None

        self.banks.append(new_bank)
        cur_tb_y = self._spot_tbill_yield()
        self.bank_bond_yield[new_bank] = cur_tb_y
        self.bank_mort_yield[new_bank] = self.policy_rate + 0.020
        self.bank_loss_ema[new_bank] = 0.0020
        self.bank_q_losses_cents[new_bank] = 0
        self.bank_failures_total[new_bank] = 0
        self.bank_receivership_qtrs[new_bank] = 0
        self.bank_age_qtrs[new_bank] = 0
        self._bank_gold_shortfall_q[new_bank] = 0
        self.bank_reported_car[new_bank] = self._bank_car(new_bank)
        self.bank_last_report_q[new_bank] = self.quarter
        self.bank_last_fail_q[new_bank] = -99
        self._bank_pca_active[new_bank] = False
        self._bank_pca_qtrs[new_bank] = 0

        tot_shares = max(1.0, sum(c.equity_shares for c in self.citizens.values() if c.alive))
        tot_book_eq = self._total_book_equity_cents(p_struct_u, p_mach, p_food=p_food)
        for inv, act in actual_contribs:
            inv.equity_shares += round(tot_shares * (act / float(tot_book_eq)), 4)

        return new_bank

    def _spawn_speculator_bank(self, p_struct_u: int, p_mach: int, p_food: int) -> Optional[str]:
        """
        Endogenous Speculator-Chartered Permissive Bank funded strictly by wealthy speculators /
        equity shareholders & liquid savers (exact $0.00 SFC deposit -> reserves/equity transfer).
        Migrates up to 3 debt-free FINANCE_BIZ merchant firms into their allied speculator bank.
        """
        if (not self.enable_speculator_banks) or len(self.speculator_banks) >= 3 or len(self.banks) >= 12:
            return None
        inc_eqs = [max(0, -self.ledger.get(b, "bank_equity")) for b in self.banks]
        mean_inc_eq = sum(inc_eqs) / max(1, len(inc_eqs))
        target_cap = max(int(round(6_000_00 * self.town_scale)), int(round(0.12 * mean_inc_eq)))

        inv_floor = max(1_200_00, int(round(2.2 * self._last_natural_wage_est)))
        max_synd = max(16, int(round(32 * self.town_scale)))
        synd_pool = sorted(
            [
                c for c in self.citizens.values()
                if c.alive and (self.ledger.get(c.hid, "deposit") + self.ledger.get(c.hid, "tbills")) > inv_floor + 500_00
            ],
            key=lambda x: (
                x.equity_shares > 0.0,
                self.ledger.get(x.hid, "deposit") + self.ledger.get(x.hid, "tbills"),
            ),
            reverse=True,
        )[:max_synd]
        if not synd_pool:
            return None

        planned: List[Tuple[CitizenV5, int]] = []
        plan_sum = 0
        for inv in synd_pool:
            if plan_sum >= target_cap:
                break
            tot_liq = self.ledger.get(inv.hid, "deposit") + self.ledger.get(inv.hid, "tbills")
            avail_c = max(0, tot_liq - inv_floor) // 4
            take = min(target_cap - plan_sum, avail_c)
            if take >= 150_00:
                planned.append((inv, take))
                plan_sum += take

        if plan_sum < int(round(0.80 * target_cap)):
            return None

        new_bank = f"Bank{self._next_bank_seq}"
        self._next_bank_seq += 1

        actual_contribs: List[Tuple[CitizenV5, int]] = []
        raised_actual = 0
        for inv, want_c in planned:
            if raised_actual >= target_cap:
                break
            cur_dep = self.ledger.get(inv.hid, "deposit")
            if cur_dep < inv_floor + want_c:
                inv_tb = self.ledger.get(inv.hid, "tbills")
                if inv_tb > 0:
                    self._redeem_citizen_tbills(inv.hid, min(inv_tb, (inv_floor + want_c) - cur_dep))
                    cur_dep = self.ledger.get(inv.hid, "deposit")
            act = min(want_c, target_cap - raised_actual, max(0, cur_dep - inv_floor))
            if act < 100_00:
                continue
            inv_b = inv.bank
            self._settle_reserves(inv_b, act)
            if self.monetary_regime == "gold_standard":
                act = min(act, max(0, self.ledger.get(inv_b, "reserves")))
                if act < 100_00:
                    continue
            self.ledger.post([
                (inv.hid, "deposit", -act),
                (inv_b, "deposit_liab", +act),
                *self._post_interbank_reserve_legs(inv_b, new_bank, act),
                (new_bank, "bank_equity", -act),
                ("Shareholders", "bank_equity_asset", +act),
            ])
            actual_contribs.append((inv, act))
            raised_actual += act

        if raised_actual <= 0:
            return None

        self.banks.append(new_bank)
        self.speculator_banks.add(new_bank)
        self.spec_bank_loss_ema[new_bank] = 0.05
        cur_tb_y = self._spot_tbill_yield()
        self.bank_bond_yield[new_bank] = cur_tb_y
        self.bank_mort_yield[new_bank] = self.policy_rate + 0.025
        self.bank_loss_ema[new_bank] = 0.0040
        self.bank_q_losses_cents[new_bank] = 0
        self.bank_failures_total[new_bank] = 0
        self.bank_receivership_qtrs[new_bank] = 0
        self.bank_age_qtrs[new_bank] = 0
        self._bank_gold_shortfall_q[new_bank] = 0
        self.bank_reported_car[new_bank] = self._bank_car(new_bank)
        self.bank_last_report_q[new_bank] = self.quarter
        self.bank_last_fail_q[new_bank] = -99
        self._bank_pca_active[new_bank] = False
        self._bank_pca_qtrs[new_bank] = 0

        tot_shares = max(1.0, sum(c.equity_shares for c in self.citizens.values() if c.alive))
        tot_book_eq = self._total_book_equity_cents(p_struct_u, p_mach, p_food=p_food)
        for inv, act in actual_contribs:
            inv.equity_shares += round(tot_shares * (act / float(tot_book_eq)), 4)

        # Migrate up to 3 debt-free FINANCE_BIZ merchant firms into their allied speculator bank
        migrated_merch = 0
        fin_firms = sorted(
            [
                f for f in self.firms.values()
                if f.sector == "FINANCE_BIZ"
                and f.bank != new_bank
                and f.bank not in self.speculator_banks
                and self.ledger.get(f.fid, "loan_liab") == 0
                and self.ledger.get(f.fid, "mortgage_liab") == 0
            ],
            key=lambda x: (x.grain_stock, self.ledger.get(x.fid, "deposit")),
            reverse=True,
        )
        for mf in fin_firms:
            if migrated_merch >= 3:
                break
            new_fb = self._switch_entity_bank(mf.fid, mf.bank, new_bank)
            if new_fb == new_bank:
                mf.bank = new_bank
                migrated_merch += 1

        return new_bank

    def _issue_spec_loan(self, sb: str, c: CitizenV5, cents: int) -> int:
        """
        Originates a permissive speculator survival loan from `sb` to citizen `c` with exact $0.00 SFC.
        Maintains the single-loan-bank invariant: all of `c`'s `loan_liab` lives at `c.spec_loan_bank`.
        """
        if cents <= 0 or sb not in self.banks:
            return 0
        if self.monetary_regime == "gold_standard" and self.quarter > 0:
            cents = self._gold_credit_cap(sb, cents)
            if cents <= 0:
                return 0
        b_eq = max(0, -self.ledger.get(sb, "bank_equity"))
        cur_b_debt = -self.ledger.get(c.hid, "loan_liab")
        conc_cap = max(2_500_00, int(0.35 * b_eq))
        cents = min(cents, max(0, conc_cap - cur_b_debt))
        if cents <= 0:
            return 0

        # If citizen is completely debt-free, switch their deposit account cleanly to `sb`
        if c.bank != sb and cur_b_debt == 0 and self.ledger.get(c.hid, "mortgage_liab") == 0:
            new_cb = self._switch_entity_bank(c.hid, c.bank, sb)
            c.bank = new_cb

        if c.bank == sb:
            self.ledger.post([
                (c.hid, "deposit", +cents),
                (sb, "deposit_liab", -cents),
                (sb, "loans", +cents),
                (c.hid, "loan_liab", -cents),
            ])
            c.spec_loan_bank = sb
            return cents

        # Citizen has a mortgage at `c.bank != sb`: ensure no conflicting conservative `loan_liab` at `c.bank`
        if cur_b_debt > 0 and c.spec_loan_bank != sb:
            return 0
        self._settle_reserves(sb, cents)
        if self.monetary_regime == "gold_standard":
            res_avail_sb = max(0, self.ledger.get(sb, "reserves") - int(round(8_000_00 * self._bank_floor_scale())))
            cents = min(cents, res_avail_sb)
            if cents <= 0:
                return 0
        self.ledger.post([
            (c.hid, "deposit", +cents),
            (c.bank, "deposit_liab", -cents),
            *self._post_interbank_reserve_legs(sb, c.bank, cents),
            (sb, "loans", +cents),
            (c.hid, "loan_liab", -cents),
        ])
        c.spec_loan_bank = sb
        return cents

    def _post_spec_loan_payment(self, c: CitizenV5, sb: str, pay_int: int, pay_prin: int) -> int:
        """Posts exact $0.00 SFC interest + principal servicing payment from `c` (at `c.bank`) to `sb`."""
        pay_tot = max(0, pay_int) + max(0, pay_prin)
        if pay_tot <= 0:
            return 0
        dep_c = self.ledger.get(c.hid, "deposit")
        if dep_c < pay_tot:
            pay_int = min(dep_c, max(0, pay_int))
            pay_prin = min(max(0, dep_c - pay_int), max(0, pay_prin))
            pay_tot = pay_int + pay_prin
            if pay_tot <= 0:
                return 0
        legs: List[Tuple[str, str, int]] = [
            (c.hid, "deposit", -pay_tot),
            (c.bank, "deposit_liab", +pay_tot),
        ]
        if c.bank != sb:
            self._settle_reserves(c.bank, pay_tot)
            legs.extend(self._post_interbank_reserve_legs(c.bank, sb, pay_tot))
        if pay_prin > 0:
            legs.extend([
                (sb, "loans", -pay_prin),
                (c.hid, "loan_liab", +pay_prin),
            ])
        if pay_int > 0:
            legs.extend([
                (sb, "bank_equity", -pay_int),
                ("Shareholders", "bank_equity_asset", +pay_int),
            ])
        self.ledger.post(legs)
        return pay_tot

    def _assign_repayment_track_if_needed(
        self,
        c: CitizenV5,
        natural_wage_cents: int,
        avg_unskilled_w: float,
    ) -> None:
        """
        One-time, strictly IRREVERSIBLE dual repayment-track commitment when a citizen takes/holds
        garnishable permissive survival debt (`repayment_intended` vs `repayment_unintended`).
        Once set, `c.repayment_track` NEVER reverses!
        """
        if (not self.enable_speculator_banks) or c.repayment_track is not None:
            return
        tot_sp = c.spec_unsec_debt_cents + c.spec_pawn_debt_cents
        if tot_sp <= 0:
            return
        if c.employed_at is not None and c.formal_wage_paid_q > 0:
            exp_w = max(float(avg_unskilled_w), float(c.formal_wage_paid_q))
        else:
            exp_w = max(float(natural_wage_cents), float(avg_unskilled_w)) * (1.25 if c.guild != "UNSKILLED" else 0.95)
        est_formal_ann = 4.0 * max(1_00.0, exp_w)
        r_sp = (
            c.spec_unsec_debt_cents * c.spec_unsec_rate + c.spec_pawn_debt_cents * c.spec_pawn_rate
        ) / float(max(1, tot_sp))
        annual_debt_serv = tot_sp * (r_sp + 0.30)
        burden = annual_debt_serv / est_formal_ann
        ce = self._crim_eff(c)
        home_anchor = (
            0.90
            if (c.spec_pawn_debt_cents > 0 and c.spec_unsec_debt_cents == 0 and c.housing_stock >= 0.50)
            else 0.0
        )
        z = (
            6.0 * (burden - 0.48)
            + 3.0 * max(0.0, r_sp - 0.20) * min(1.5, burden / 0.25)
            + (0.35 if c.employed_at is None else -0.75)
            + 1.40 * c.vice_habit
            + 1.80 * ce
            - home_anchor
        )
        p_unint = 1.0 / (1.0 + math.exp(-max(-12.0, min(12.0, z))))
        c.repayment_track = "repayment_unintended" if (self.rng.random() < p_unint) else "repayment_intended"

    def _transition_historical_era(self, to_era: int, triggers: List[str], snap_metrics: Dict[str, Any]) -> None:
        """Cleanly transitions the economy into Era 2 (Bretton Woods) or Era 3 (Modern Fiat) with exact $0.00 SFC."""
        old_era = self.current_era
        if to_era == old_era:
            return
        if old_era == 1 and to_era == 2:
            # Smoothly settle all household physical gold coins back into bank deposits at par (exact $0.00 SFC!)
            settled_c = 0
            for c_g in self.citizens.values():
                if c_g.alive and c_g.gold_coin_oz > 0.0:
                    coin_c = int(round(c_g.gold_coin_oz * self.gold_mint_price_cents))
                    if coin_c > 0:
                        self.ledger.post([
                            (c_g.hid, "deposit", +coin_c),
                            (c_g.bank, "deposit_liab", -coin_c),
                            (c_g.bank, "reserves", +coin_c),
                            ("Fed", "reserve_liab", -coin_c),
                        ])
                        settled_c += coin_c
                    self.fed_gold_oz += c_g.gold_coin_oz
                    c_g.gold_coin_oz = 0.0
            self._era_gold_coin_settled_q = settled_c

            # Transition off Gold Standard -> Era 2 Taylor 2.5% (no IOR, market-clearing Treasury)
            self.set_monetary_regime(monetary_regime="taylor_rule", monetary_target_pct=2.5, sterilize_ior=False)
            self.fed_backstop = False
            self.market_clearing_treasury = True
            self.pay_ior = False
            self.sterilize_ior = False

            # Settle any outstanding Gold-era clearinghouse IOUs cleanly now that the gold wall is lifted
            for b_ib in list(self.banks):
                ib_self = min(max(0, self.ledger.get(b_ib, "ib_asset")), max(0, -self.ledger.get(b_ib, "ib_liab")))
                if ib_self > 0:
                    self.ledger.post([(b_ib, "ib_asset", -ib_self), (b_ib, "ib_liab", +ib_self)])
            for b_ib in list(self.banks):
                ib_owe = -self.ledger.get(b_ib, "ib_liab")
                if ib_owe > 0:
                    ib_creds = [
                        (cb, self.ledger.get(cb, "ib_asset"))
                        for cb in self.banks
                        if cb != b_ib and self.ledger.get(cb, "ib_asset") > 0
                    ]
                    rep_ib = min(ib_owe, sum(a for _, a in ib_creds))
                    if rep_ib > 0 and ib_creds:
                        self._settle_reserves(b_ib, rep_ib)
                        sh_ib = self._pro_rata_shares(
                            rep_ib, [(cb, float(a)) for cb, a in ib_creds], caps=dict(ib_creds)
                        )
                        legs_ib: List[Tuple[str, str, int]] = [(b_ib, "reserves", -rep_ib), (b_ib, "ib_liab", +rep_ib)]
                        for cb, a_ib in sh_ib:
                            legs_ib.extend([(cb, "reserves", +a_ib), (cb, "ib_asset", -a_ib)])
                        self.ledger.post(legs_ib)

            self.current_era = 2
            self.era_tenure_qtrs = 0
            self.tax_progressivity = 1.75
            self.spending_coupling = 1.05
            self.coupled_spending = True
            self._era_base_spending_coupling = 1.05
            self.gov_spend_mult = 0.96
            self.tax_mult = 1.04
            self._era_pol_noise_ar1 = 0.0
            self._pending_policy = None
            self._regime_next_rate = min(0.075, max(0.02, self.policy_rate * 0.55))
            self.tbill_yield = min(self.tbill_yield, max(0.03, self._regime_next_rate * 1.15))
        elif old_era == 2 and to_era == 3:
            # Transition Era 2 -> Era 3 Modern Pure Fiat (Taylor 2.0% + IOR + Sterilize IOR)
            self.set_monetary_regime(monetary_regime="taylor_rule", monetary_target_pct=2.0, sterilize_ior=True)
            self.fed_backstop = False
            self.market_clearing_treasury = True
            self.pay_ior = True
            self.sterilize_ior = True

            self.current_era = 3
            self.era_tenure_qtrs = 0
            self.tax_progressivity = 0.85
            self.spending_coupling = 1.10
            self.coupled_spending = True
            self._era_base_spending_coupling = 1.10
            self.gov_spend_mult = 1.02
            self.tax_mult = 0.94
            self._era_pol_noise_ar1 = 0.0
            self._pending_policy = None
            self._regime_next_rate = max(0.01, self.policy_rate)

        self.last_era_transition = f"{old_era}->{to_era}"
        self.era_transition_history.append({
            "quarter": int(self.quarter),
            "from_era": int(old_era),
            "to_era": int(to_era),
            "triggers": list(triggers),
            "metrics": dict(snap_metrics),
        })
        self.validate_sfc()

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

    def validate_sfc(self) -> None:
        bal = self.ledger.balances
        assert sum(bal.values()) == 0, f"Global SFC sum != 0: {sum(bal.values())}"

        pairs = (
            ("deposit", "deposit_liab"),
            ("loans", "loan_liab"),
            ("mortgages", "mortgage_liab"),
            ("corp_bonds", "corp_bond_liab"),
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
            if acct in ("deposit", "tbills", "corp_bonds", "tsa_fed"):
                assert val >= 0, f"Entity {ent} holds negative {acct}={val}!"
            elif acct in ("loan_liab", "mortgage_liab", "corp_bond_liab"):
                assert val <= 0, f"Entity {ent} holds positive liability {acct}={val}!"
            if val != 0 and len(ent) > 1 and ent[0] == "F" and ent[1:].isdigit():
                assert ent in self.firms, f"Liquidated firm {ent} still holds {acct}={val}!"
            if val != 0 and ent.startswith("Bank"):
                assert ent in self.banks, f"Exited bank {ent} still holds {acct}={val}!"

        alive = [c for c in self.citizens.values() if c.alive]
        for c in self.citizens.values():
            if not c.alive:
                for acct in ("deposit", "loan_liab", "mortgage_liab", "tbills", "corp_bonds"):
                    assert self.ledger.get(c.hid, acct) == 0, f"Dead citizen {c.hid} holds {acct}!"
                assert c.land_parcels == 0.0, f"Dead citizen {c.hid} holds land parcels={c.land_parcels}!"
                assert c.equity_shares == 0.0, f"Dead citizen {c.hid} holds equity_shares={c.equity_shares}!"
                assert getattr(c, "vice_habit", 0.0) == 0.0, f"Dead citizen {c.hid} holds vice_habit={c.vice_habit}!"
            else:
                assert c.bank in self.banks, f"Living citizen {c.hid} assigned to exited bank {c.bank}!"
                if c.employed_at is not None and not str(c.employed_at).startswith("GOV"):
                    assert c.employed_at in self.firms, f"Citizen {c.hid} employed at liquidated firm {c.employed_at}!"
        for f in self.firms.values():
            assert f.bank in self.banks, f"Active firm {f.fid} assigned to exited bank {f.bank}!"
        if alive:
            land_sum = sum(c.land_parcels for c in alive) + sum(f.land_owned for f in self.firms.values())
            assert abs(land_sum - self.cultivated_land) < 1e-4, (
                f"Land leak: {land_sum} != cultivated_land {self.cultivated_land}"
            )


class MacroEconomyV53(MacroEconomyV52Mixin, BaseHardenedSFC):
    """v5.3 Closed Economy with Lumpy 20%-Down Homebuying, Parental Co-Residence & Landlord Rental Market."""

    MIN_FIRST_HOME_UNITS = 1.00
    MIN_DOWN_PAYMENT_PCT = 0.20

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
        self.rent_price_cents: int = 50_00
        self._evaded_rent_carry_by_hid: Dict[str, int] = {}
        self._evaded_fine_carry_by_hid: Dict[str, int] = {}
        self.last_rent_total_cents: int = 0
        self.last_rent_evaded_cents: int = 0
        self.last_rent_tax_lost_est_cents: int = 0
        self.last_rent_evasion_fines_cents: int = 0
        self.last_rent_evasion_catches: int = 0
        self.last_rent_discount_cents: int = 0
        self.last_landlord_marg_tax_avg_pct: float = 0.0
        super().__init__(
            world_seed=world_seed,
            nat_seed=nat_seed,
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
            realistic_init_demographics=realistic_init_demographics,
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
            init_banks=init_banks,
            enable_smooth_fiscal_school=enable_smooth_fiscal_school,
            enable_gig_clearing=enable_gig_clearing,
            enable_organic_dynamics=enable_organic_dynamics,
            init_adults=init_adults,
            init_merchant_grain_qtrs=init_merchant_grain_qtrs,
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

        landlords = [c for c in self.citizens.values() if c.is_landlord]
        older_owners = [
            c for c in self.citizens.values()
            if not c.is_landlord and c.age_qtrs >= 184 and c.housing_stock >= 0.90
        ]
        initial_renters = 0
        initial_cores = 0
        # When realistic_init_demographics is enabled, iterate oldest-first so parents' homeownership
        # is finalized before younger adult children check co-residence; default False preserves exact legacy order.
        init_cits = (
            sorted(self.citizens.values(), key=lambda x: x.age_qtrs, reverse=True)
            if self.realistic_init_demographics
            else list(self.citizens.values())
        )
        for c in init_cits:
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
                if c.age_qtrs < 100 and self.rng.random() < 0.55:
                    p_obj = self.citizens.get(c.parent_id) if c.parent_id else None
                    if p_obj is not None and p_obj.alive and p_obj.housing_stock >= 0.90:
                        parent_c = p_obj
                    elif older_owners:
                        parent_c = older_owners[initial_cores % len(older_owners)]
                        c.parent_id = parent_c.hid
                    else:
                        parent_c = None
                    if parent_c is not None:
                        c.living_with_parent_id = parent_c.hid
                        parent_c.housing_stock = max(parent_c.housing_stock, 1.55)
                        initial_cores += 1
                    else:
                        initial_renters += 1
                else:
                    initial_renters += 1

        target_rental_per_ll = max(1.6, (initial_renters * 0.88) / max(1, len(landlords)))
        for ll in landlords:
            ll.rental_housing_stock = round(target_rental_per_ll, 2)
            ll.is_landlord = (ll.land_parcels > 0.01 or ll.rental_housing_stock > 0.25)
        for b in self.banks:
            self.bank_reported_car[b] = self._bank_car(b)
        self.validate_sfc()

    def _graduate_child(self, parent: CitizenV5, school_quality: float) -> CitizenV5:
        hid = f"H{self.next_hid_seq}"
        self.next_hid_seq += 1
        bank = self._choose_bank_logit(beta_rate=40.0, use_mortgage=False)
        lit = min(0.99, 0.35 + 0.45 * school_quality + 0.20 * parent.literacy)

        gp = parent.pantry_perish * 0.12
        gs = parent.pantry_staple * 0.12
        parent.pantry_perish = max(0.0, parent.pantry_perish - gp)
        parent.pantry_staple = max(0.0, parent.pantry_staple - gs)

        child = CitizenV5(
            hid=hid,
            bank=bank,
            age_qtrs=72,
            parent_id=parent.hid,
            literacy=round(lit, 2),
            housing_stock=0.0,
            rental_housing_stock=0.0,
            living_with_parent_id=parent.hid if parent.alive else None,
            renting_units=0.0,
            pantry_perish=gp,
            pantry_staple=gs,
            last_net_cents=0,
            vice_habit=0.0,
            vice_taste=round(self.rng.betavariate(1.75, 3.25), 4),
        )
        self.citizens[hid] = child

        p_cash = self.ledger.get(parent.hid, "deposit")
        precautionary_floor = 750_00
        if p_cash > precautionary_floor:
            gift = int((p_cash - precautionary_floor) * 0.18)
            if gift > 0:
                self._transfer(parent.hid, parent.bank, child.hid, child.bank, gift)
        return child

    def _underwrite_first_home_purchase(
        self, c: CitizenV5, units_wanted: float, unit_price_cents: int, subsistence_buf_cents: int
    ) -> Tuple[bool, int, int]:
        buy_units = max(self.MIN_FIRST_HOME_UNITS, units_wanted)
        total_cost = int(round(buy_units * unit_price_cents))
        min_down = int(math.ceil(total_cost * self.MIN_DOWN_PAYMENT_PCT))

        avail_liquid = max(0, self.ledger.get(c.hid, "deposit") + self.ledger.get(c.hid, "tbills") - subsistence_buf_cents)
        if avail_liquid < min_down:
            return False, 0, 0

        max_cash_down = min(total_cost, int(avail_liquid * 0.85))
        needed_mortgage = total_cost - max_cash_down
        if needed_mortgage <= 0:
            return True, total_cost, 0

        min_mort_car = self._bank_lending_car_floor(c.bank, 0.082, 0.092)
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
        """Saturating target home size/quality including Luxury Housing demand & Option C real-asset flight."""
        fin_w = (
            self.ledger.get(c.hid, "deposit")
            + self.ledger.get(c.hid, "tbills")
            + self.ledger.get(c.hid, "corp_bonds")
        )
        excess_wealth = max(0, fin_w - 2 * natural_wage_cents)
        wealth_mult = excess_wealth / max(100.0, float(self.house_price_cents))
        lux_house_bonus = 1.90 * (1.0 - math.exp(-0.65 * max(0.0, wealth_mult - 0.20)))
        monet_house_bonus = 0.0
        if self.market_clearing_treasury and self.fed_backstop and self._tbill_monet_ema > 0.01:
            nw_r = max(0.0, self._citizen_net_worth_cents(c) / max(100.0, 4.0 * natural_wage_cents))
            hi_w = 1.0 - (1.0 / (1.0 + 0.12 * nw_r))
            monet_house_bonus = 0.55 * min(1.0, self._tbill_monet_ema * 2.5) * hi_w
        return round(max(1.0, fam_eq + lux_house_bonus + monet_house_bonus), 2)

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

    def _effective_capital(self, f: FirmV5, leased_per_farm: float, avg_soil_q: float) -> float:
        """Physical capital composite (constant returns to scale; FOOD blends cultivated land quality + farm capital)."""
        s = max(0.1, f.structures)
        m = max(0.1, f.machinery)
        if f.sector == "FOOD":
            eff_land = max(0.25, (f.land_owned + leased_per_farm) * avg_soil_q)
            return (eff_land ** 0.45) * (s ** 0.22) * (m ** 0.33)
        return (s ** 0.40) * (m ** 0.60)

    def _firm_tfp_out(self, f: FirmV5, infra_mult: float) -> float:
        if f.sector == "MEDICINE":
            return f.tfp() ** 0.35
        return f.tfp() * infra_mult

    def _guild_weighted_wage(self, g: str) -> float:
        """Employment- and vacancy-weighted average wage across ALL sectors hiring guild `g`."""
        secs = GUILD_SECTORS[g]
        num = 0.0
        den = 0.0
        for f in self.firms.values():
            if f.sector not in secs:
                continue
            if g == "UNSKILLED":
                if f.sector == "CONSTRUCTION":
                    cnt = sum(1 for wid in f.workers if self.citizens[wid].guild != "TRADES") + f.open_vacancies_unskilled
                else:
                    cnt = len(f.workers) + f.open_vacancies
                w = float(f.unskilled_wage_cents)
            else:
                if f.sector == "CONSTRUCTION":
                    cnt = sum(1 for wid in f.workers if self.citizens[wid].guild == "TRADES") + f.open_vacancies
                else:
                    cnt = len(f.workers) + f.open_vacancies
                w = float(f.guild_wage_cents)
            wt = 0.5 + float(cnt)
            num += w * wt
            den += wt
        if den <= 0.0:
            return 190_00.0 if g == "UNSKILLED" else 400_00.0
        return num / den

    def _best_financial_returns(self) -> Tuple[float, float, float, float, float]:
        """Returns (r_dep, r_tbill, r_corp_net, best_nom_return, best_real_return)."""
        r_dep = self._deposit_rate()
        r_tbill = self._spot_tbill_yield()
        r_tbill_net = r_tbill - 4.0 * self.sovereign_loss_ema - self._sovereign_risk_haircut()
        r_corp_net = self.corp_bond_yield - 4.0 * self.corp_bond_loss_ema
        r_eq_adj = 0.75 * max(0.0, self.last_equity_div_yield)
        best_nom = max(r_dep, r_tbill_net, r_corp_net - 0.005, r_eq_adj)
        infl_eff = self.expected_infl + (
            0.08 * self._tbill_monet_ema if (self.market_clearing_treasury and self.fed_backstop) else 0.0
        )
        best_real = best_nom - infl_eff
        return r_dep, r_tbill, r_corp_net, best_nom, best_real

    def _execute_sovereign_default_haircut(self, haircut_frac: float, unpaid_coupons_cents: int = 0) -> int:
        """
        Executes an exact zero-sum pro-rata sovereign T-bill principal restructuring across all holders
        (living citizens, commercial banks, and Fed if any) when Treasury cannot meet debt service under
        market_clearing_treasury=True, fed_backstop=False. Commercial bank write-downs hit bank_equity cleanly.
        """
        tot_tb = -self.ledger.get("Treasury", "tbill_liab")
        if tot_tb <= 0 or haircut_frac <= 0.0:
            if unpaid_coupons_cents > 0:
                self.last_sovereign_default_cents += unpaid_coupons_cents
                self.cum_sovereign_default_cents += unpaid_coupons_cents
                self.cum_sovereign_default_qtrs += 1
            return 0
        target_wo = min(tot_tb, max(1_00, int(round(tot_tb * min(0.60, haircut_frac)))))
        holders: List[Tuple[Tuple[str, str], int]] = []
        fed_tb = self.ledger.get("Fed", "tbills")
        if fed_tb > 0:
            holders.append((("F", "Fed"), fed_tb))
        for b in self.banks:
            btb = self.ledger.get(b, "tbills")
            if btb > 0:
                holders.append((("B", b), btb))
        for c in self.citizens.values():
            if c.alive:
                htb = self.ledger.get(c.hid, "tbills")
                if htb > 0:
                    holders.append((("H", c.hid), htb))
        tot_held = sum(a for _, a in holders)
        actual_wo = min(target_wo, tot_held)
        fdic_cost = 0
        if actual_wo > 0:
            sh_wo = self._pro_rata_shares(
                actual_wo, [(k, float(a)) for k, a in holders], caps=dict(holders)
            )
            legs: List[Tuple[str, str, int]] = [("Treasury", "tbill_liab", +actual_wo)]
            banks_hit: List[str] = []
            for (kind, ent_id), amt in sh_wo:
                if amt <= 0:
                    continue
                if kind == "B":
                    legs.extend([
                        (ent_id, "tbills", -amt),
                        (ent_id, "bank_equity", +amt),
                        ("Shareholders", "bank_equity_asset", -amt),
                    ])
                    self.bank_q_losses_cents[ent_id] = self.bank_q_losses_cents.get(ent_id, 0) + amt
                    banks_hit.append(ent_id)
                else:
                    legs.append((ent_id, "tbills", -amt))
            self.ledger.post(legs)
            for b_hit in banks_hit:
                fdic_cost += self._resolve_bank_if_failed(b_hit)
            if self.enable_historical_eras or self.enable_speculator_banks:
                for b_chk_s in list(self.banks):
                    if b_chk_s not in banks_hit:
                        fdic_cost += self._resolve_bank_if_failed(b_chk_s)

        tot_def_event = actual_wo + max(0, unpaid_coupons_cents)
        if tot_def_event > 0:
            self.last_sovereign_default_cents += tot_def_event
            self.cum_sovereign_default_cents += tot_def_event
            self.cum_sovereign_default_qtrs += 1
            self._treasury_austerity_state = max(0.35, self._treasury_austerity_state * 0.70)
            # Restructuring resets coupon on restructured debt partway toward distressed market clearing (avoids 200%+ coupon lock-in)
            floor_y = max(0.005, self.policy_rate * 0.85)
            self.tbill_yield = max(floor_y, 0.55 * self.tbill_yield + 0.45 * (floor_y + 0.06))
        return fdic_cost

    def _total_book_equity_cents(self, p_struct_u: int, p_mach: int, p_food: int = 48_00) -> int:
        firm_net = 0
        for f in self.firms.values():
            phys = int(round(f.structures * p_struct_u + f.machinery * p_mach + f.land_owned * self.land_price_cents))
            inv_v = int(round(f.inventory * f.price_cents + f.grain_stock * p_food))
            if f.livestock_head > 0.0 or f.heirloom_inv > 0.0:
                inv_v += int(round(f.livestock_head * p_food * 2.0 + f.heirloom_inv * max(p_food, f.heirloom_price_cents)))
            cash = self.ledger.get(f.fid, "deposit")
            debt = (-self.ledger.get(f.fid, "loan_liab")) + (-self.ledger.get(f.fid, "corp_bond_liab"))
            firm_net += max(0, phys + inv_v + cash - debt)
        bank_eq = sum(max(0, -self.ledger.get(b, "bank_equity")) for b in self.banks)
        return max(int(round(100_000_00 * self.town_scale)), firm_net + bank_eq)

    def _liquidate_merchant_grain(self, f: FirmV5, p_food: int) -> None:
        """Liquidates/transfers a FINANCE_BIZ merchant's stored low-spoilage grain to surviving peers or farms (zero orphans)."""
        if f.grain_stock <= 1e-6:
            f.grain_stock = 0.0
            f.grain_avg_cost_cents = 0.0
            return
        unit_liq = max(1, int(round(p_food * 0.85)))
        # 1. Sell to solvent surviving FINANCE_BIZ peers first
        fin_peers = sorted(
            [p for p in self.firms.values() if p.fid != f.fid and p.sector == "FINANCE_BIZ"],
            key=lambda p: self.ledger.get(p.fid, "deposit"),
            reverse=True,
        )
        for pb in fin_peers:
            if f.grain_stock <= 1e-6:
                break
            avail_pb = max(0, self.ledger.get(pb.fid, "deposit") - 1_200_00) // 2
            q_sell = min(f.grain_stock, avail_pb / float(unit_liq))
            c_sell = int(round(q_sell * unit_liq))
            if q_sell > 1e-5 and c_sell > 0 and self._transfer(pb.fid, pb.bank, f.fid, f.bank, c_sell):
                old_v = pb.grain_stock * pb.grain_avg_cost_cents
                pb.grain_stock += q_sell
                pb.grain_avg_cost_cents = (old_v + c_sell) / max(1e-9, pb.grain_stock)
                f.grain_stock = max(0.0, f.grain_stock - q_sell)

        # 2. Sell any remaining grain to surviving FOOD firms (strictly into food_staple_inv)
        food_peers = sorted(
            [p for p in self.firms.values() if p.fid != f.fid and p.sector == "FOOD"],
            key=lambda p: self.ledger.get(p.fid, "deposit"),
            reverse=True,
        )
        if f.grain_stock > 1e-6:
            for fp in food_peers:
                if f.grain_stock <= 1e-6:
                    break
                avail_fp = max(0, self.ledger.get(fp.fid, "deposit") - 1_000_00) // 3
                q_sell = min(f.grain_stock, avail_fp / float(unit_liq))
                c_sell = int(round(q_sell * unit_liq))
                if q_sell > 1e-5 and c_sell > 0 and self._transfer(fp.fid, fp.bank, f.fid, f.bank, c_sell):
                    fp.food_staple_inv += q_sell
                    fp.sync_food_inv()
                    f.grain_stock = max(0.0, f.grain_stock - q_sell)

        # 3. Transfer any unsold residual physical grain cleanly so zero stored staple is ever orphaned
        if f.grain_stock > 1e-6:
            if fin_peers:
                recv = fin_peers[0]
                old_v = recv.grain_stock * recv.grain_avg_cost_cents
                recv.grain_stock += f.grain_stock
                recv.grain_avg_cost_cents = old_v / max(1e-9, recv.grain_stock)
            elif food_peers:
                recv_f = food_peers[0]
                recv_f.food_staple_inv += f.grain_stock
                recv_f.sync_food_inv()
        f.grain_stock = 0.0
        f.grain_avg_cost_cents = 0.0

    def _settle_firm_creditor_waterfall(self, f: FirmV5) -> int:
        """
        Executes exact senior creditor waterfall & residual equity payout for firm `f` ($0.00 SFC drift):
          3a. Repay bank loan principal from firm deposit.
          3b. Repay corporate bonds pro-rata to living bondholders from remaining deposit.
          4a. Write off unpaid residual bank loans against bank equity.
          4b. Write off unpaid residual corporate bonds pro-rata against living bondholders.
          5.  Distribute any residual equity cash pro-rata to living equity_shares holders.
        Leaves `deposit == 0`, `loan_liab == 0`, `corp_bond_liab == 0`.
        """
        fdic_cost = 0
        # 3a. Senior claim: repay bank loan principal from firm deposit
        rem_f_cash = self.ledger.get(f.fid, "deposit")
        rem_f_loan = -self.ledger.get(f.fid, "loan_liab")
        if rem_f_cash > 0 and rem_f_loan > 0:
            pay_loan = min(rem_f_cash, rem_f_loan)
            self.ledger.post([
                (f.fid, "deposit", -pay_loan), (f.bank, "deposit_liab", +pay_loan),
                (f.bank, "loans", -pay_loan), (f.fid, "loan_liab", +pay_loan),
            ])
            rem_f_cash -= pay_loan
            rem_f_loan -= pay_loan

        # 3b. Junior claim: repay corporate bonds pro-rata to living bondholders from any remaining cash
        rem_f_bond = -self.ledger.get(f.fid, "corp_bond_liab")
        if rem_f_cash > 0 and rem_f_bond > 0:
            pay_bond = min(rem_f_cash, rem_f_bond)
            holders = [
                (c, self.ledger.get(c.hid, "corp_bonds"))
                for c in self.citizens.values()
                if c.alive and self.ledger.get(c.hid, "corp_bonds") > 0
            ]
            tot_h = sum(b for _, b in holders)
            actual_pay_b = min(pay_bond, tot_h)
            if actual_pay_b > 0:
                caps_b = {c.hid: b for c, b in holders}
                sh_b = self._pro_rata_shares(actual_pay_b, [(c.hid, float(b)) for c, b in holders], caps=caps_b)
                payees_b = [(hid, self.citizens[hid].bank, amt) for hid, amt in sh_b]
                self._match_two_pointer_corp_bonds("amortize", [(f.fid, f.bank, actual_pay_b)], payees_b)
                rem_f_cash = self.ledger.get(f.fid, "deposit")
                rem_f_bond = -self.ledger.get(f.fid, "corp_bond_liab")

        # 4a. Write off unpaid residual bank loan against bank equity
        if rem_f_loan > 0:
            fdic_cost += self._write_off_bank_claim(f.bank, f.fid, "loans", "loan_liab", rem_f_loan)

        # 4b. Write off unpaid residual corporate bonds pro-rata against living bondholders
        rem_f_bond = -self.ledger.get(f.fid, "corp_bond_liab")
        if rem_f_bond > 0:
            self._write_off_corp_bonds(f.fid, rem_f_bond)

        # 5. Distribute any residual equity cash pro-rata to living equity_shares holders
        rem_f_cash = self.ledger.get(f.fid, "deposit")
        if rem_f_cash > 0:
            eq_c = [c for c in self.citizens.values() if c.alive and c.equity_shares > 0.0]
            if not eq_c:
                eq_c = [c for c in self.citizens.values() if c.alive]
            if eq_c:
                sh_eq = self._pro_rata_shares(
                    rem_f_cash,
                    [(c.hid, c.equity_shares if c.equity_shares > 0.0 else 1.0) for c in eq_c],
                )
                payees_eq = [(hid, self.citizens[hid].bank, amt) for hid, amt in sh_eq]
                self._match_two_pointer_transfers([(f.fid, f.bank, rem_f_cash)], payees_eq, credit_citizen_gross=True)
                rem_after_eq = self.ledger.get(f.fid, "deposit")
                if rem_after_eq > 0:
                    recv_c = eq_c[0]
                    if self._transfer(f.fid, f.bank, recv_c.hid, recv_c.bank, rem_after_eq):
                        recv_c.last_gross_cents += rem_after_eq
            else:
                # Extinction fallback: sweep to Treasury
                self._settle_reserves(f.bank, rem_f_cash)
                self.ledger.post([
                    (f.fid, "deposit", -rem_f_cash), (f.bank, "deposit_liab", +rem_f_cash),
                    (f.bank, "reserves", -rem_f_cash), ("Fed", "reserve_liab", +rem_f_cash),
                    ("Fed", "tsa_liab", -rem_f_cash), ("Treasury", "tsa_fed", +rem_f_cash),
                ])
        return fdic_cost

    def _close_firm_sfc(
        self,
        f: FirmV5,
        p_struct_u: int,
        p_mach: int,
        mach_sellers: List[FirmV5],
        p_food: int = 48_00,
        firm_wages_paid: Dict[str, int] | None = None,
    ) -> int:
        """
        Cleanly resolves any distressed/bankrupt or ghost-zombie firm with exact $0.00 SFC drift:
          - Legacy mode (`enable_going_concern_ma=False`): single-buyer liquidation auction + waterfall + deletion.
          - v5.8 Stage 1 mode (`enable_going_concern_ma=True`):
              Stage A — Distressed Going-Concern Acquisition (valuation floor = max(50% tangible book, 35% 10y avg annual rev)):
                Path 1: Solvent same-sector peer firm absorbs 100% of intact plant, land, inventory & sector know-how.
                Path 2: Wealthy living individual buys firm through Section 363 creditor waterfall + injects fresh working capital;
                        firm SURVIVES intact with workers, assets, and know-how, and rescuer receives renormalized equity shares.
              Stage B — Multi-Buyer Piecewise Liquidation Auction across ALL solvent firms (15% machinery / 20% structures friction,
                        no arbitrary 1/3 cash cap or $2k cliff) if no going-concern buyer stepped up.
        """
        # 0. Clean up any open grain futures contracts referencing this firm (zero-sum exact SFC!)
        if self.open_futures:
            rem_fut: List[Dict[str, Any]] = []
            affected_farms: set[str] = set()
            for fc in self.open_futures:
                if fc["farm_fid"] == f.fid:
                    dealer_f = self.firms.get(fc["dealer_fid"])
                    adv_rec = min(int(fc.get("advance_cents", 0)), max(0, self.ledger.get(f.fid, "deposit")))
                    if dealer_f is not None and dealer_f.fid != f.fid and adv_rec > 0:
                        self._transfer(f.fid, f.bank, dealer_f.fid, dealer_f.bank, adv_rec)
                elif fc["dealer_fid"] == f.fid:
                    affected_farms.add(fc["farm_fid"])
                else:
                    rem_fut.append(fc)
            self.open_futures = rem_fut
            for af_id in affected_farms:
                farm_f = self.firms.get(af_id)
                if farm_f is not None:
                    f_rem = [x for x in rem_fut if x["farm_fid"] == af_id]
                    tot_q_af = sum(float(x.get("qty_u", 0.0)) for x in f_rem)
                    if tot_q_af <= 1e-6:
                        farm_f.contracted_fwd_qty_u = 0.0
                        farm_f.contracted_fwd_price_cents = 0
                    else:
                        farm_f.contracted_fwd_qty_u = tot_q_af
                        farm_f.contracted_fwd_price_cents = max(
                            1,
                            int(round(sum(float(x["qty_u"]) * int(x["fwd_price_cents"]) for x in f_rem) / tot_q_af)),
                        )

        # Legacy single-buyer liquidation path (100% bit-for-bit identical when enable_going_concern_ma=False)
        if not getattr(self, "enable_going_concern_ma", True):
            fdic_cost = 0
            # 1. Release all employees cleanly
            for wid in list(f.workers):
                w_emp = self.citizens.get(wid)
                if w_emp is not None and w_emp.employed_at == f.fid:
                    w_emp.employed_at, w_emp.job_tenure_qtrs = None, 0
            f.workers.clear()
            for c_chk in self.citizens.values():
                if c_chk.employed_at == f.fid:
                    c_chk.employed_at, c_chk.job_tenure_qtrs = None, 0

            # 2. Auction salvageable grain, machinery, structures, inventory & farm-owned land to solvent peer buyers
            if f.grain_stock > 0.0:
                self._liquidate_merchant_grain(f, p_food)
            peer_buyers = [
                p for p in self.firms.values()
                if p.fid != f.fid and self.ledger.get(p.fid, "deposit") > 2_000_00
            ]
            if peer_buyers and (f.structures > 0.1 or f.machinery > 0.1 or f.land_owned > 0.0):
                buyer_f = max(
                    peer_buyers,
                    key=lambda p: (p.sector == f.sector, p.expected_roi, self.ledger.get(p.fid, "deposit")),
                )
                avail_bf = max(0, self.ledger.get(buyer_f.fid, "deposit") - 1_500_00) // 3
                land_salv = int(f.land_owned * self.land_price_cents * 0.80) if buyer_f.sector == "FOOD" else 0
                salvage_v = int(f.structures * 0.65 * p_struct_u * 0.65 + f.machinery * 0.70 * p_mach * 0.70) + land_salv
                liq_p = min(avail_bf, salvage_v)
                if liq_p > 0 and self._transfer(buyer_f.fid, buyer_f.bank, f.fid, f.bank, liq_p):
                    buyer_f.structures += f.structures * 0.65
                    buyer_f.machinery += f.machinery * 0.70
                    if buyer_f.sector == f.sector:
                        if f.sector == "FOOD":
                            buyer_f.food_perish_inv += f.food_perish_inv * 0.50
                            buyer_f.food_staple_inv += f.food_staple_inv * 0.50
                            if f.livestock_head > 0.0:
                                buyer_f.livestock_head += f.livestock_head * 0.80
                            if f.heirloom_inv > 0.0:
                                buyer_f.heirloom_inv += f.heirloom_inv * 0.50
                            buyer_f.sync_food_inv()
                        else:
                            buyer_f.inventory += f.inventory * 0.50
                    if buyer_f.sector == "FOOD" and f.land_owned > 0.0:
                        buyer_f.land_owned += f.land_owned
                        f.land_owned = 0.0
            f.food_perish_inv = 0.0
            f.food_staple_inv = 0.0
            f.livestock_head = 0.0
            f.heirloom_inv = 0.0
            f.heirloom_share = 0.0
            f.heirloom_converted = False
            f.heirloom_remediation_qtrs = 0
            f.heirloom_price_cents = 0
            f.grain_stock = 0.0
            f.grain_avg_cost_cents = 0.0

            # Conserve any remaining farm-owned cultivated land parcels
            if f.land_owned > 0.0:
                alive_savers = [c for c in self.citizens.values() if c.alive]
                liquid_land_buyers = sorted(
                    [c for c in alive_savers if self.ledger.get(c.hid, "deposit") > 1_200_00],
                    key=lambda x: (x.land_parcels > 0, self.ledger.get(x.hid, "deposit")),
                    reverse=True,
                )
                if liquid_land_buyers:
                    lb = liquid_land_buyers[0]
                    ll_pay = min(
                        int(round(f.land_owned * self.land_price_cents * 0.80)),
                        max(0, self.ledger.get(lb.hid, "deposit") - 1_200_00) // 3,
                    )
                    if ll_pay > 0:
                        self._transfer(lb.hid, lb.bank, f.fid, f.bank, ll_pay)
                    lb.land_parcels += f.land_owned
                    lb.is_landlord = True
                    f.land_owned = 0.0
                else:
                    fallback_food = next(
                        (x for x in self.firms.values() if x.fid != f.fid and x.sector == "FOOD"),
                        None,
                    )
                    if fallback_food is not None:
                        fallback_food.land_owned += f.land_owned
                        f.land_owned = 0.0
                    elif alive_savers:
                        alive_savers[0].land_parcels += f.land_owned
                        alive_savers[0].is_landlord = True
                        f.land_owned = 0.0

            fdic_cost += self._settle_firm_creditor_waterfall(f)

            # 6. Cleanly pop zeroed balances and delete firm
            self.ledger.balances.pop((f.fid, "deposit"), None)
            self.ledger.balances.pop((f.fid, "loan_liab"), None)
            self.ledger.balances.pop((f.fid, "corp_bond_liab"), None)
            if f in mach_sellers:
                mach_sellers.remove(f)
            del self.firms[f.fid]
            return fdic_cost

        # --- v5.8 Stage 1: Two-Stage Going-Concern M&A + Multi-Buyer Liquidation Auction ---
        def _firm_pay_buf(pf: FirmV5, mult: float = 2.0) -> int:
            if firm_wages_paid is not None and pf.fid in firm_wages_paid:
                q_pay = firm_wages_paid[pf.fid]
            else:
                unit_w = (
                    (pf.guild_wage_cents + pf.unskilled_wage_cents) // 2
                    if pf.sector == "CONSTRUCTION"
                    else (pf.unskilled_wage_cents if SECTOR_GUILD[pf.sector] == "UNSKILLED" else pf.guild_wage_cents)
                )
                q_pay = len(pf.workers) * unit_w
            unit_w_floor = (
                (pf.guild_wage_cents + pf.unskilled_wage_cents) // 2
                if pf.sector == "CONSTRUCTION"
                else (pf.unskilled_wage_cents if SECTOR_GUILD[pf.sector] == "UNSKILLED" else pf.guild_wage_cents)
            )
            return max(int(round(mult * q_pay)), int(round(2.0 * unit_w_floor)))

        # Compute going-concern valuation floor: max(50% tangible book, 35% trailing 10y avg annual revenue)
        tangible_book = int(
            round(
                f.structures * p_struct_u
                + f.machinery * p_mach
                + f.land_owned * self.land_price_cents
                + f.inventory * f.price_cents
                + f.grain_stock * p_food
                + (
                    f.livestock_head * p_food * 2.0 + f.heirloom_inv * max(p_food, f.heirloom_price_cents)
                    if (f.livestock_head > 0.0 or f.heirloom_inv > 0.0)
                    else 0.0
                )
            )
        )
        avg_ann_rev_10y = (
            int(round(4.0 * sum(f.rev_history_40q) / max(1, len(f.rev_history_40q))))
            if f.rev_history_40q
            else 0
        )
        acq_price = max(int(round(0.50 * tangible_book)), int(round(0.35 * avg_ann_rev_10y)))
        has_meaningful_assets = (
            (f.structures + f.machinery > 0.5)
            or (f.land_owned > 0.1)
            or (f.grain_stock > 1.0)
        )
        is_zero_ghost = (
            (avg_ann_rev_10y == 0)
            and ((f.structures + f.machinery) < 2.0)
            and (f.land_owned < 0.1)
        )
        stage_a_eligible = has_meaningful_assets and (not is_zero_ghost) and (acq_price >= 100_00)

        # Stage A — Path 1: Solvent Same-Sector Peer Firm Going-Concern Acquisition
        if stage_a_eligible:
            same_sec_buyers = [
                p for p in self.firms.values()
                if p.fid != f.fid
                and p.sector == f.sector
                and p.illiquid_streak == 0
                and p.idle_streak == 0
                and self.ledger.get(p.fid, "deposit") >= _firm_pay_buf(p, 2.0) + acq_price
            ]
            if same_sec_buyers:
                buyer_gc = max(
                    same_sec_buyers,
                    key=lambda p: (p.expected_roi, self.ledger.get(p.fid, "deposit")),
                )
                if self._transfer(buyer_gc.fid, buyer_gc.bank, f.fid, f.bank, acq_price):
                    # Release employees of absorbed shell cleanly
                    for wid in list(f.workers):
                        w_emp = self.citizens.get(wid)
                        if w_emp is not None and w_emp.employed_at == f.fid:
                            w_emp.employed_at, w_emp.job_tenure_qtrs = None, 0
                    f.workers.clear()
                    for c_chk in self.citizens.values():
                        if c_chk.employed_at == f.fid:
                            c_chk.employed_at, c_chk.job_tenure_qtrs = None, 0

                    # Absorb 100% intact physical assets, inventory, land, grain & industry know-how!
                    buyer_gc.structures += f.structures
                    buyer_gc.machinery += f.machinery
                    if f.land_owned > 0.0:
                        buyer_gc.land_owned += f.land_owned
                        f.land_owned = 0.0
                    if f.sector == "FOOD":
                        buyer_gc.food_perish_inv += f.food_perish_inv
                        buyer_gc.food_staple_inv += f.food_staple_inv
                        if f.livestock_head > 0.0:
                            buyer_gc.livestock_head += f.livestock_head
                        if f.heirloom_inv > 0.0:
                            buyer_gc.heirloom_inv += f.heirloom_inv
                        buyer_gc.sync_food_inv()
                    else:
                        buyer_gc.inventory += f.inventory
                    if f.sector == "FINANCE_BIZ" and f.grain_stock > 0.0:
                        old_gv = buyer_gc.grain_stock * buyer_gc.grain_avg_cost_cents
                        add_gv = f.grain_stock * (f.grain_avg_cost_cents if f.grain_avg_cost_cents > 0.0 else float(p_food))
                        buyer_gc.grain_stock += f.grain_stock
                        buyer_gc.grain_avg_cost_cents = (old_gv + add_gv) / max(1e-9, buyer_gc.grain_stock)
                    buyer_gc.intra_know[f.sector] = max(buyer_gc.intra_know[f.sector], f.intra_know[f.sector])
                    buyer_gc.cross_know[f.sector] = max(buyer_gc.cross_know[f.sector], f.cross_know[f.sector])

                    f.food_perish_inv = 0.0
                    f.food_staple_inv = 0.0
                    f.livestock_head = 0.0
                    f.heirloom_inv = 0.0
                    f.heirloom_share = 0.0
                    f.heirloom_converted = False
                    f.heirloom_remediation_qtrs = 0
                    f.heirloom_price_cents = 0
                    f.grain_stock = 0.0
                    f.grain_avg_cost_cents = 0.0

                    fdic_cost = self._settle_firm_creditor_waterfall(f)
                    self.ledger.balances.pop((f.fid, "deposit"), None)
                    self.ledger.balances.pop((f.fid, "loan_liab"), None)
                    self.ledger.balances.pop((f.fid, "corp_bond_liab"), None)
                    if f in mach_sellers:
                        mach_sellers.remove(f)
                    del self.firms[f.fid]
                    self.last_going_concern_firm_acqs += 1
                    return fdic_cost

            # Stage A — Path 2: Wealthy Living Individual Going-Concern Restructuring (Chapter 11 / Sec. 363)
            # Only rescue firms with active workers or substantial plant (do not resurrect empty ghost shells!)
            if f.idle_streak < 2 or len(f.workers) > 0 or (f.structures + f.machinery) >= 2.0:
                ind_safety = max(800_00, int(round(3.0 * self._last_natural_wage_est)))
                wc_target = max(250_00, int(round(0.25 * acq_price)))
                wc_min = max(150_00, int(round(0.10 * acq_price)))
                min_total_liq = ind_safety + acq_price + wc_min
                ind_cands = [
                    c for c in self.citizens.values()
                    if c.alive
                    and (self.ledger.get(c.hid, "deposit") + self.ledger.get(c.hid, "tbills")) >= min_total_liq
                ]
                if ind_cands:
                    ind = max(
                        ind_cands,
                        key=lambda c: (
                            self.ledger.get(c.hid, "deposit") + self.ledger.get(c.hid, "tbills"),
                            c.equity_shares,
                        ),
                    )
                    cur_dep_i = self.ledger.get(ind.hid, "deposit")
                    need_cash_i = ind_safety + acq_price + wc_target
                    if cur_dep_i < need_cash_i:
                        tb_i = self.ledger.get(ind.hid, "tbills")
                        if tb_i > 0:
                            self._redeem_citizen_tbills(ind.hid, min(tb_i, need_cash_i - cur_dep_i))
                    avail_i = max(0, self.ledger.get(ind.hid, "deposit") - ind_safety)
                    if avail_i >= acq_price + wc_min and self._transfer(ind.hid, ind.bank, f.fid, f.bank, acq_price):
                        # Settle pre-restructuring creditor waterfall cleanly (old debt paid/written off, excess to old equity)
                        fdic_cost = self._settle_firm_creditor_waterfall(f)

                        # Inject fresh post-restructuring working capital so firm survives intact with workers & plant!
                        actual_wc = 0
                        if ind.alive:
                            wc_avail = max(0, self.ledger.get(ind.hid, "deposit") - ind_safety)
                            wc_try = min(wc_target, wc_avail)
                            if wc_try > 0 and self._transfer(ind.hid, ind.bank, f.fid, f.bank, wc_try):
                                actual_wc = wc_try

                        f.illiquid_streak = 0
                        f.idle_streak = 0
                        f.expected_roi = max(0.05, f.expected_roi)

                        # Award proportional equity_shares to rescuer & renormalize cleanly (conserving total living shares!)
                        tot_sh_before = sum(c.equity_shares for c in self.citizens.values() if c.alive)
                        tot_book_eq = self._total_book_equity_cents(p_struct_u, p_mach, p_food=p_food)
                        tot_paid_i = acq_price + actual_wc
                        if ind.alive and tot_paid_i > 0:
                            sh_boost = max(1.0, tot_sh_before) * (tot_paid_i / float(max(1, tot_book_eq)))
                            ind.equity_shares += sh_boost
                            if tot_sh_before > 0.0:
                                tot_sh_after = sum(c.equity_shares for c in self.citizens.values() if c.alive)
                                if tot_sh_after > 0.0:
                                    scale_sh = tot_sh_before / tot_sh_after
                                    for c_sh in self.citizens.values():
                                        if c_sh.alive and c_sh.equity_shares > 0.0:
                                            c_sh.equity_shares = round(c_sh.equity_shares * scale_sh, 4)

                        self.last_going_concern_indiv_acqs += 1
                        return fdic_cost

        # Stage B — Multi-Buyer Piecewise Liquidation Auction (no going-concern buyer stepped up)
        fdic_cost = 0
        # 1. Release all employees cleanly
        for wid in list(f.workers):
            w_emp = self.citizens.get(wid)
            if w_emp is not None and w_emp.employed_at == f.fid:
                w_emp.employed_at, w_emp.job_tenure_qtrs = None, 0
        f.workers.clear()
        for c_chk in self.citizens.values():
            if c_chk.employed_at == f.fid:
                c_chk.employed_at, c_chk.job_tenure_qtrs = None, 0

        # 2a. Liquidate merchant grain cleanly first
        if f.grain_stock > 0.0:
            self._liquidate_merchant_grain(f, p_food)

        # 2b. Sequential multi-buyer auction across ALL solvent firms (same-sector first, then ROI & excess cash)
        rem_mach = max(0.0, f.machinery)
        rem_struct = max(0.0, f.structures)
        rem_land = max(0.0, f.land_owned)
        rem_inv_p = max(0.0, f.food_perish_inv) if f.sector == "FOOD" else 0.0
        rem_inv_s = max(0.0, f.food_staple_inv) if f.sector == "FOOD" else 0.0
        rem_herd = max(0.0, f.livestock_head) if f.sector == "FOOD" else 0.0
        rem_heir = max(0.0, f.heirloom_inv) if f.sector == "FOOD" else 0.0
        rem_inv_o = max(0.0, f.inventory) if f.sector != "FOOD" else 0.0

        p_mach_auc = max(1, int(round(p_mach * 0.85)))
        p_struct_auc = max(1, int(round(p_struct_u * 0.80)))
        p_land_auc = max(1, int(round(self.land_price_cents * 0.90)))
        p_inv_auc = max(1, int(round(f.price_cents * 0.75)))
        p_herd_auc = max(1, int(round(p_food * 1.80)))
        p_heir_auc = max(1, int(round(max(p_food, f.heirloom_price_cents) * 0.70)))

        salv_book_tot = int(
            round(
                rem_mach * p_mach_auc
                + rem_struct * p_struct_auc
                + rem_land * p_land_auc
                + (rem_inv_p + rem_inv_s + rem_inv_o) * p_inv_auc
                + (rem_herd * p_herd_auc + rem_heir * p_heir_auc if (rem_herd > 0.0 or rem_heir > 0.0) else 0.0)
            )
        )
        salv_proceeds = 0
        buyers_participated = 0

        if salv_book_tot > 0:
            solvent_buyers = sorted(
                [
                    p for p in self.firms.values()
                    if p.fid != f.fid and p.illiquid_streak == 0
                ],
                key=lambda p: (
                    p.sector == f.sector,
                    p.expected_roi,
                    max(0, self.ledger.get(p.fid, "deposit") - _firm_pay_buf(p, 1.5)),
                ),
                reverse=True,
            )
            for pb in solvent_buyers:
                if (
                    rem_land <= 1e-4
                    and rem_mach <= 1e-4
                    and rem_struct <= 1e-4
                    and rem_inv_o <= 1e-4
                    and rem_inv_p <= 1e-4
                    and rem_inv_s <= 1e-4
                    and rem_herd <= 1e-4
                    and rem_heir <= 1e-4
                ):
                    break
                p_buf_b = _firm_pay_buf(pb, 1.5)
                avail_pb = max(0, self.ledger.get(pb.fid, "deposit") - p_buf_b)
                if avail_pb < 10_00:
                    continue
                bought_any = False

                # Cultivated land -> FOOD peers first (100% physical conservation)
                if pb.sector == "FOOD" and rem_land > 1e-4 and avail_pb >= 10_00:
                    q_l = min(rem_land, avail_pb / float(p_land_auc))
                    c_l = int(round(q_l * p_land_auc))
                    if q_l > 1e-4 and c_l > 0 and self._transfer(pb.fid, pb.bank, f.fid, f.bank, c_l):
                        pb.land_owned += q_l
                        f.land_owned = max(0.0, f.land_owned - q_l)
                        rem_land = f.land_owned
                        avail_pb = max(0, avail_pb - c_l)
                        salv_proceeds += c_l
                        bought_any = True

                # Livestock herd -> FOOD peers first (conserved on peer farm!)
                if pb.sector == "FOOD" and rem_herd > 1e-4 and avail_pb >= 10_00:
                    q_hd = min(rem_herd, avail_pb / float(p_herd_auc))
                    c_hd = int(round(q_hd * p_herd_auc))
                    if q_hd > 1e-4 and c_hd > 0 and self._transfer(pb.fid, pb.bank, f.fid, f.bank, c_hd):
                        pb.livestock_head += q_hd
                        rem_herd = max(0.0, rem_herd - q_hd)
                        avail_pb = max(0, avail_pb - c_hd)
                        salv_proceeds += c_hd
                        bought_any = True

                # Same-sector inventory (preserving 50/50 FOOD split cleanly)
                if pb.sector == f.sector and avail_pb >= 10_00:
                    if f.sector == "FOOD":
                        if rem_inv_s > 1e-4:
                            q_is = min(rem_inv_s, avail_pb / float(p_inv_auc))
                            c_is = int(round(q_is * p_inv_auc))
                            if q_is > 1e-4 and c_is > 0 and self._transfer(pb.fid, pb.bank, f.fid, f.bank, c_is):
                                pb.food_staple_inv += q_is
                                pb.sync_food_inv()
                                rem_inv_s = max(0.0, rem_inv_s - q_is)
                                avail_pb = max(0, avail_pb - c_is)
                                salv_proceeds += c_is
                                bought_any = True
                        if rem_inv_p > 1e-4 and avail_pb >= 10_00:
                            q_ip = min(rem_inv_p, avail_pb / float(p_inv_auc))
                            c_ip = int(round(q_ip * p_inv_auc))
                            if q_ip > 1e-4 and c_ip > 0 and self._transfer(pb.fid, pb.bank, f.fid, f.bank, c_ip):
                                pb.food_perish_inv += q_ip
                                pb.sync_food_inv()
                                rem_inv_p = max(0.0, rem_inv_p - q_ip)
                                avail_pb = max(0, avail_pb - c_ip)
                                salv_proceeds += c_ip
                                bought_any = True
                        if rem_heir > 1e-4 and avail_pb >= 10_00:
                            q_ih = min(rem_heir, avail_pb / float(p_heir_auc))
                            c_ih = int(round(q_ih * p_heir_auc))
                            if q_ih > 1e-4 and c_ih > 0 and self._transfer(pb.fid, pb.bank, f.fid, f.bank, c_ih):
                                pb.heirloom_inv += q_ih
                                rem_heir = max(0.0, rem_heir - q_ih)
                                avail_pb = max(0, avail_pb - c_ih)
                                salv_proceeds += c_ih
                                bought_any = True
                    elif rem_inv_o > 1e-4:
                        q_io = min(rem_inv_o, avail_pb / float(p_inv_auc))
                        c_io = int(round(q_io * p_inv_auc))
                        if q_io > 1e-4 and c_io > 0 and self._transfer(pb.fid, pb.bank, f.fid, f.bank, c_io):
                            pb.inventory += q_io
                            rem_inv_o = max(0.0, rem_inv_o - q_io)
                            avail_pb = max(0, avail_pb - c_io)
                            salv_proceeds += c_io
                            bought_any = True

                # Machinery (15% retooling friction -> buyer receives 0.85 * q_m)
                if rem_mach > 1e-4 and avail_pb >= 10_00:
                    q_m = min(rem_mach, avail_pb / float(p_mach_auc))
                    c_m = int(round(q_m * p_mach_auc))
                    if q_m > 1e-4 and c_m > 0 and self._transfer(pb.fid, pb.bank, f.fid, f.bank, c_m):
                        pb.machinery += q_m * 0.85
                        rem_mach = max(0.0, rem_mach - q_m)
                        avail_pb = max(0, avail_pb - c_m)
                        salv_proceeds += c_m
                        bought_any = True

                # Structures (20% conversion friction -> buyer receives 0.80 * q_s)
                if rem_struct > 1e-4 and avail_pb >= 10_00:
                    q_s = min(rem_struct, avail_pb / float(p_struct_auc))
                    c_s = int(round(q_s * p_struct_auc))
                    if q_s > 1e-4 and c_s > 0 and self._transfer(pb.fid, pb.bank, f.fid, f.bank, c_s):
                        pb.structures += q_s * 0.80
                        rem_struct = max(0.0, rem_struct - q_s)
                        avail_pb = max(0, avail_pb - c_s)
                        salv_proceeds += c_s
                        bought_any = True

                if bought_any:
                    buyers_participated += 1

        self.last_multi_buyer_liq_buyers += buyers_participated
        self.last_salvage_proceeds_cents += salv_proceeds
        self.last_salvage_book_cents += salv_book_tot

        f.food_perish_inv = 0.0
        f.food_staple_inv = 0.0
        f.livestock_head = 0.0
        f.heirloom_inv = 0.0
        f.heirloom_share = 0.0
        f.heirloom_converted = False
        f.heirloom_remediation_qtrs = 0
        f.heirloom_price_cents = 0
        f.grain_stock = 0.0
        f.grain_avg_cost_cents = 0.0

        # Conserve any remaining farm-owned cultivated land parcels cleanly
        if f.land_owned > 1e-6:
            alive_savers = [c for c in self.citizens.values() if c.alive]
            liquid_land_buyers = sorted(
                [c for c in alive_savers if self.ledger.get(c.hid, "deposit") > 1_200_00],
                key=lambda x: (x.land_parcels > 0, self.ledger.get(x.hid, "deposit")),
                reverse=True,
            )
            if liquid_land_buyers:
                lb = liquid_land_buyers[0]
                ll_pay = min(
                    int(round(f.land_owned * self.land_price_cents * 0.85)),
                    max(0, self.ledger.get(lb.hid, "deposit") - 1_200_00) // 2,
                )
                if ll_pay > 0:
                    self._transfer(lb.hid, lb.bank, f.fid, f.bank, ll_pay)
                lb.land_parcels += f.land_owned
                lb.is_landlord = True
                f.land_owned = 0.0
            else:
                fallback_food = next(
                    (x for x in self.firms.values() if x.fid != f.fid and x.sector == "FOOD"),
                    None,
                )
                if fallback_food is not None:
                    fallback_food.land_owned += f.land_owned
                    f.land_owned = 0.0
                elif alive_savers:
                    alive_savers[0].land_parcels += f.land_owned
                    alive_savers[0].is_landlord = True
                    f.land_owned = 0.0
        else:
            f.land_owned = 0.0

        fdic_cost += self._settle_firm_creditor_waterfall(f)

        # 6. Cleanly pop zeroed balances and delete firm
        self.ledger.balances.pop((f.fid, "deposit"), None)
        self.ledger.balances.pop((f.fid, "loan_liab"), None)
        self.ledger.balances.pop((f.fid, "corp_bond_liab"), None)
        if f in mach_sellers:
            mach_sellers.remove(f)
        del self.firms[f.fid]
        return fdic_cost

    def _spawn_entrant_firm(
        self,
        entry_sec: str,
        mach_sellers: List[FirmV5],
        firm_rev: Dict[str, int] | None = None,
        units_sold: Dict[str, float] | None = None,
        p_struct_u: int = 369_00,
        p_mach: int = 175_00,
    ) -> Tuple[FirmV5 | None, int]:
        """Spawns an entrepreneur/VC-capitalized entrant firm with zero ex-nihilo money creation and equity share issuance."""
        vc_pool = sorted(
            [
                c for c in self.citizens.values()
                if c.alive
                and (
                    self.ledger.get(c.hid, "deposit")
                    + self.ledger.get(c.hid, "tbills")
                ) > 2_000_00
            ],
            key=lambda x: self.ledger.get(x.hid, "deposit") + self.ledger.get(x.hid, "tbills"),
            reverse=True,
        )[: max(24, int(round(24 * self.town_scale)))]
        if not vc_pool:
            return None, 0
        self.rng.shuffle(vc_pool)
        vc_cands = vc_pool[:5]

        new_fid = f"F{self.next_fid_seq}"
        self.next_fid_seq += 1
        new_bank = self._choose_bank_logit(beta_rate=45.0, use_mortgage=False)

        raised_equity = 0
        target_eq = 4_600_00
        vc_contribs: List[Tuple[CitizenV5, int]] = []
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
                vc_contribs.append((inv, contrib))

        if raised_equity < 600_00:
            # Refund each partial VC transfer exactly
            for inv, amt in vc_contribs:
                self._transfer(new_fid, new_bank, inv.hid, inv.bank, amt)
            self.ledger.balances.pop((new_fid, "deposit"), None)
            return None, 0

        # Award new equity_shares to VC investors proportional to their capital contribution vs total economy book equity
        tot_shares = max(1.0, sum(c.equity_shares for c in self.citizens.values() if c.alive))
        tot_book_eq = self._total_book_equity_cents(p_struct_u, p_mach)
        for inv, amt in vc_contribs:
            inv.equity_shares += round(tot_shares * (amt / float(tot_book_eq)), 4)

        sec_peers = [x for x in self.firms.values() if x.sector == entry_sec]
        ent_p = (
            max(1, int(sum(x.price_cents for x in sec_peers) / len(sec_peers) * 0.98))
            if sec_peers else SECTOR_INIT_PRICE_CENTS[entry_sec]
        )
        ent_gw = max(1, int(sum(x.guild_wage_cents for x in sec_peers) / len(sec_peers))) if sec_peers else 400_00
        ent_uw = max(1, int(sum(x.unskilled_wage_cents for x in sec_peers) / len(sec_peers))) if sec_peers else 190_00
        init_inv = 0.0

        min_seed_car = self._bank_lending_car_floor(new_bank, 0.082, 0.092)
        seed_loan = min(raised_equity, 3_200_00) if self._bank_car(new_bank) > min_seed_car else 0
        if seed_loan > 0:
            self._create_loan(new_bank, new_fid, seed_loan)

        entrant = FirmV5(
            fid=new_fid,
            sector=entry_sec,
            bank=new_bank,
            structures=8.0,
            machinery=7.0,
            inventory=init_inv,
            price_cents=ent_p,
            unskilled_wage_cents=ent_uw,
            guild_wage_cents=ent_gw,
            expected_demand=2.0,
            expected_roi=0.10,
            age_qtrs=0,
            illiquid_streak=0,
            idle_streak=0,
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

        # Set initial expected_demand to ~85% of entrant's physical capacity so it hires right away
        n_food_now = max(1, sum(1 for x in self.firms.values() if x.sector == "FOOD") + (1 if entry_sec == "FOOD" else 0))
        tot_ll_land_now = sum(c.land_parcels for c in self.citizens.values() if c.alive and c.land_parcels > 0)
        eff_k_ent = self._effective_capital(entrant, tot_ll_land_now / n_food_now, self.average_soil_quality())
        init_cap_k = eff_k_ent * SECTOR_CAPITAL_PROD[entry_sec] * self._firm_tfp_out(
            entrant, (self.public_infra / (1250.0 * self.town_scale)) ** 0.10
        )
        entrant.expected_demand = max(0.5, 0.85 * init_cap_k)
        if entry_sec == "FOOD":
            if self.enable_v60_livestock:
                entrant.livestock_head = 3.0
            if self.enable_v60_heirloom:
                entrant.heirloom_share = 0.18
                entrant.heirloom_price_cents = max(1, int(round(1.9 * ent_p)))

        self.firms[new_fid] = entrant
        return entrant, startup_capex

    def _clear_single_vice_market(
        self,
        sup_list: List[Tuple[CitizenV5, float, int]],
        dem_list: List[Tuple[CitizenV5, int, float, float, int, float]],
        fallback_price_cents: int,
        is_goods: bool,
        p_seize: float,
        deliv_mult: float,
        natural_wage_cents: int,
        hh_prov_row_map: Dict[str, List[Any]],
        vice_consumers_set: set[str],
    ) -> Tuple[int, int, float, int, int, int]:
        """
        O(N log N) Walrasian bisection clearing for one hazardous/vice market (`vice_goods` or `vice_services`)
        with exact zero-sum bank transfers, legal excise + taxable income vs. illegal untaxed + police seizures/fines.
        Returns (clearing_price_cents, cleared_cents, cleared_units, providers_cnt, tax_and_fines_cents, crime_inc).
        """
        min_res_p = min((r for _, _, r in sup_list), default=fallback_price_cents)
        max_wtp_p = max((w for _, w, _, _, _, _ in dem_list), default=0)
        if not sup_list or not dem_list or max_wtp_p <= min_res_p:
            return min_res_p, 0, 0.0, 0, 0, 0

        lo = float(min_res_p)
        hi = float(max_wtp_p)
        for _ in range(14):
            mid = 0.5 * (lo + hi)
            s_mid = 0.0
            for _, q_s, r_s in sup_list:
                if r_s <= mid:
                    s_mid += q_s
            d_mid = 0.0
            for _, wtp, mq, exp_e, bgt, qcap in dem_list:
                if wtp > mid:
                    rel = (wtp - mid) / float(wtp)
                    qd = mq * (rel ** exp_e)
                    q_aff = bgt / mid
                    if q_aff < qd:
                        qd = q_aff
                    if qcap < qd:
                        qd = qcap
                    d_mid += qd
            if d_mid > s_mid:
                lo = mid
            else:
                hi = mid

        p_clear = max(1_00, int(round(0.5 * (lo + hi))))

        active_sups: List[Tuple[CitizenV5, int]] = []
        active_sup_ids: set[str] = set()
        for c_s, q_s, r_s in sup_list:
            if r_s <= p_clear and q_s > 1e-4:
                cap_c = int(round(q_s * p_clear))
                if cap_c >= 1_00:
                    active_sups.append((c_s, cap_c))
                    active_sup_ids.add(c_s.hid)

        active_buys: List[Tuple[CitizenV5, int]] = []
        for c_b, wtp, mq, exp_e, bgt, qcap in dem_list:
            if c_b.hid in active_sup_ids or wtp <= p_clear:
                continue
            rel = (wtp - p_clear) / float(wtp)
            qd = min(qcap, mq * (rel ** exp_e), bgt / float(p_clear))
            if qd <= 1e-4:
                continue
            dep_now = self.ledger.get(c_b.hid, "deposit")
            spend_c = min(bgt, dep_now, int(round(qd * p_clear)))
            if spend_c >= 1_00:
                active_buys.append((c_b, spend_c))

        tot_sup_c = sum(a for _, a in active_sups)
        tot_buy_c = sum(a for _, a in active_buys)
        cleared_c = min(tot_sup_c, tot_buy_c)
        if cleared_c < 1_00:
            return p_clear, 0, 0.0, 0, 0, 0

        buy_caps = {c_b.hid: a for c_b, a in active_buys}
        sup_caps = {c_s.hid: a for c_s, a in active_sups}
        buy_sh = self._pro_rata_shares(cleared_c, [(c_b.hid, float(a)) for c_b, a in active_buys], caps=buy_caps)
        sup_sh = self._pro_rata_shares(cleared_c, [(c_s.hid, float(a)) for c_s, a in active_sups], caps=sup_caps)
        payers = [(hid_b, self.citizens[hid_b].bank, amt) for hid_b, amt in buy_sh]
        payees = [(hid_s, self.citizens[hid_s].bank, amt) for hid_s, amt in sup_sh]

        sent_c = self._match_two_pointer_transfers(payers, payees, credit_citizen_gross=False)
        if sent_c <= 0:
            return p_clear, 0, 0.0, 0, 0, 0

        ratio_sent = sent_c / float(cleared_c)
        cleared_u = sent_c / float(p_clear)
        tax_and_fines = 0
        crime_inc = 0
        prov_cnt = 0

        for hid_b, _, amt_b in payers:
            if amt_b <= 0:
                continue
            cb = self.citizens[hid_b]
            qu_b = (amt_b * ratio_sent) / float(p_clear)
            if is_goods:
                cb.last_vice_goods_u += qu_b
            else:
                cb.last_vice_serv_buy_u += qu_b
            vice_consumers_set.add(hid_b)

        unit_effort_div = 11.5 if is_goods else 5.5
        for hid_s, _, amt_s in payees:
            if amt_s <= 0:
                continue
            cs = self.citizens[hid_s]
            pay_s = int(round(amt_s * ratio_sent))
            if pay_s <= 0:
                continue
            prov_cnt += 1
            qu_deliv = pay_s / float(p_clear)
            qu_gross = qu_deliv / max(0.55, deliv_mult)
            if is_goods:
                cs.last_vice_goods_prov_u += qu_gross
            else:
                cs.last_vice_serv_prov_u += qu_gross

            row_hh = hh_prov_row_map.get(hid_s)
            if row_hh is not None:
                row_hh[1] = max(0.0, row_hh[1] - (qu_gross / unit_effort_div))

            if self.vice_legal:
                exc_target = int(round(pay_s * 0.10))
                exc_paid = self._collect_tax(hid_s, exc_target)
                self.last_vice_excise_tax_cents += exc_paid
                tax_and_fines += exc_paid
                cs.last_gross_cents += max(0, pay_s - exc_paid)
            else:
                # Untaxed informal income; gov_police enforcement carries seizure & fine risk
                if p_seize > 0.0 and self.rng.random() < p_seize:
                    fine_tgt = min(int(round(pay_s * 0.45)), int(round(0.60 * natural_wage_cents)))
                    fine_paid = self._collect_tax(hid_s, fine_tgt)
                    self.last_vice_fines_cents += fine_paid
                    tax_and_fines += fine_paid
                    self.last_vice_seizures_cnt += 1
                    self.last_vice_enforcement_incidents += 1
                    crime_inc += 1
                    if self.enable_criminal_record:
                        cs.criminal_record += 0.16

        return p_clear, sent_c, cleared_u, prov_cnt, tax_and_fines, crime_inc

    def _clear_vice_markets(
        self,
        natural_wage_cents: int,
        avg_unskilled_w: float,
        police_ratio: float,
        hh_prov_row_map: Dict[str, List[Any]],
        food_spike_divert: bool = False,
    ) -> Tuple[int, int]:
        """
        Clears toggleable adult-only Hazardous / Vice Luxury Markets (`vice_goods` intoxicants & `vice_services`
        hazardous personal services) with 2x (legal) vs. 5x (illegal) provider aversion, policing seizures,
        and `vice_habit` persistence. Returns (vice_tax_and_fines_cents, vice_crime_incidents).
        """
        for c in self.citizens.values():
            if c.alive:
                c.last_vice_goods_u = 0.0
                c.last_vice_serv_buy_u = 0.0
                c.last_vice_goods_prov_u = 0.0
                c.last_vice_serv_prov_u = 0.0

        if not self.enable_vice_markets:
            return 0, 0

        base_aversion = 2.0 if self.vice_legal else 5.0
        excise_rate = 0.10 if self.vice_legal else 0.0
        p_seize = 0.0 if self.vice_legal else min(0.30, 0.14 * police_ratio)
        deliv_mult = 1.0 - p_seize
        police_factor = 1.0 if self.vice_legal else (1.0 + 0.45 * police_ratio)
        if self.tax_progressivity == 1.0:
            marg_tax_est = min(0.65, 0.24 * self.tax_mult)
        else:
            _, b2_r_vice, _, _ = self.tax_bracket_rates(self.tax_mult, self.tax_progressivity)
            marg_tax_est = min(0.65, max(0.0, b2_r_vice))
        cost_wedge = (
            ((1.0 + excise_rate) / max(0.45, 1.0 - 0.55 * marg_tax_est))
            if self.vice_legal
            else (1.0 / max(0.55, deliv_mult))
        )

        base_ref_w = max(50_00.0, float(avg_unskilled_w))
        unit_base_goods = base_ref_w / 11.5
        unit_base_serv = base_ref_w / 5.5
        ubi_q_ratio = self.last_ubi_per_adult_cents / max(100.0, float(natural_wage_cents))
        ubi_sec_mult = 1.0 + 0.25 * min(1.5, ubi_q_ratio)

        prev_pg = max(1_00, self.vice_goods_price_cents)
        prev_ps = max(1_00, self.vice_serv_price_cents)

        sup_goods: List[Tuple[CitizenV5, float, int]] = []
        sup_serv: List[Tuple[CitizenV5, float, int]] = []
        dem_goods: List[Tuple[CitizenV5, int, float, float, int, float]] = []

        eligible_adults = [
            c for c in self.citizens.values()
            if c.alive and c.age_qtrs >= 72 and (not c.retired) and c.health >= 0.45
        ]

        # 1. Supply reservation hurdles & capacity allocation + intoxicants demand
        for c in eligible_adults:
            cur_dep = self.ledger.get(c.hid, "deposit")
            fin_liq = cur_dep + self.ledger.get(c.hid, "tbills") + self.ledger.get(c.hid, "corp_bonds")
            runway_sub = fin_liq / max(100.0, float(natural_wage_cents))

            # Supply eligibility: non-apprentices (and non-police in illegal mode) with spare capacity
            if c.apprentice_in is None and (self.vice_legal or c.employed_at != "GOV_POLICE"):
                spare_cap = 1.0 if c.employed_at is None else max(0.0, 1.0 - 0.65 * c.work_hours_frac)
                eff_cap = spare_cap * c.health
                if eff_cap >= 0.08:
                    nw_c = self._citizen_net_worth_cents(c)
                    nw_ratio = max(0.0, nw_c / max(100.0, 4.0 * natural_wage_cents))
                    nw_factor = 1.0 + 0.55 * math.log1p(nw_ratio)
                    edu_factor = 0.85 + 0.70 * c.literacy + (0.45 if c.guild != "UNSKILLED" else 0.0)

                    eff_runway = runway_sub + 2.2 * ubi_q_ratio
                    low_runway_stress = max(0.0, (1.2 - eff_runway) / 1.2)
                    unemp_stress = max(0.0, 1.0 - 1.5 * ubi_q_ratio) if (c.employed_at is None and eff_runway < 2.2) else 0.0
                    distress_idx = min(1.0, 0.60 * low_runway_stress + 0.40 * unemp_stress + 0.15 * c.vice_habit)
                    distress_mult = max(0.32, 1.0 - 0.68 * distress_idx)
                    taste_prov_mult = 1.25 - 0.60 * c.vice_taste
                    emp_mult = 0.85 if c.employed_at is None else 1.25

                    pers_mult = (
                        base_aversion
                        * nw_factor
                        * edu_factor
                        * police_factor
                        * distress_mult
                        * ubi_sec_mult
                        * taste_prov_mult
                        * emp_mult
                    )
                    if not self.vice_legal:
                        if self.enable_speculator_banks and c.repayment_track == "repayment_unintended":
                            pers_mult *= 0.62
                        if self.enable_criminal_record and c.criminal_record > 0.0:
                            pers_mult *= max(0.55, 1.0 - 0.35 * self._crim_eff(c))
                    res_p_g = max(1_00, int(round(unit_base_goods * pers_mult * cost_wedge * self.rng.uniform(0.97, 1.03))))
                    res_p_s = max(1_00, int(round(unit_base_serv * 1.12 * pers_mult * cost_wedge * self.rng.uniform(0.97, 1.03))))
                    if food_spike_divert:
                        # Acute food spike: grain/labor brewing diversion lifts intoxicant supply cost & reduces brewing volume
                        res_p_g = max(1_00, int(round(res_p_g * 1.25)))

                    margin_g = (prev_pg - res_p_g) / max(100.0, float(res_p_g))
                    margin_s = (prev_ps - res_p_s) / max(100.0, float(res_p_s))
                    diff_ms = max(-2.2, min(2.2, 1.6 * (margin_g - margin_s)))
                    share_g = 1.0 / (1.0 + math.exp(-diff_ms))

                    q_deliv_g = 11.5 * (eff_cap * share_g) * deliv_mult * (0.65 if food_spike_divert else 1.0)
                    q_deliv_s = 5.5 * (eff_cap * (1.0 - share_g)) * deliv_mult
                    if q_deliv_g > 1e-4:
                        sup_goods.append((c, q_deliv_g, res_p_g))
                    if q_deliv_s > 1e-4:
                        sup_serv.append((c, q_deliv_s, res_p_s))

            # Intoxicants demand: discretionary cash + convex vice_taste susceptibility + economic stress + sticky vice_habit
            vice_floor = int(round(max(0.05, 0.55 * (1.0 - 0.85 * c.vice_habit)) * natural_wage_cents))
            avail_vg = max(0, cur_dep - vice_floor)
            taste_g = max(0.0, c.vice_taste - 0.20)
            if avail_vg >= 5_00 and (taste_g > 0.0 or c.vice_habit > 0.02):
                disc_idx = avail_vg / max(100.0, 1.2 * natural_wage_cents)
                stress_boost = (
                    (0.35 if c.employed_at is None else 0.0)
                    + 0.50 * max(0.0, 0.90 - c.nutrition)
                    + 0.35 * max(0.0, 0.85 - c.health)
                )
                urge_g = (taste_g ** 1.15) * (1.15 + 0.55 * math.log1p(disc_idx) + 0.70 * stress_boost) + 1.45 * c.vice_habit
                base_sh_g = min(0.18, 0.03 + 0.22 * taste_g + 0.05 * stress_boost)
                bgt_sh_g = min(0.45, base_sh_g + 0.32 * c.vice_habit)
                bgt_g = int(round(avail_vg * bgt_sh_g))
                if bgt_g >= 5_00 and urge_g > 0.02:
                    wtp_g = max(
                        1_00,
                        int(round(
                            base_ref_w
                            * (0.04 + 0.85 * urge_g + 0.95 * c.vice_habit)
                            * (1.0 + 0.20 * math.log1p(disc_idx))
                        )),
                    )
                    mq_g = 0.25 + 0.85 * urge_g + 0.80 * c.vice_habit
                    exp_g = max(0.28, 1.05 - 0.72 * c.vice_habit)
                    dem_goods.append((c, wtp_g, mq_g, exp_g, bgt_g, 2.0))

        vice_consumers_set: set[str] = set()
        pg_clear, rev_g, u_g, prov_g, tf_g, crime_g = self._clear_single_vice_market(
            sup_goods, dem_goods, prev_pg, True, p_seize, deliv_mult, natural_wage_cents, hh_prov_row_map, vice_consumers_set
        )

        # 2. Hazardous personal services demand (using post-intoxicant deposits; slow luxury-service saturation)
        dem_serv: List[Tuple[CitizenV5, int, float, float, int, float]] = []
        prec_floor_s = int(0.80 * natural_wage_cents)
        for c in eligible_adults:
            if c.nutrition < 0.80:
                continue
            taste_s = max(0.0, c.vice_taste - 0.22)
            if taste_s <= 0.0 and c.vice_habit < 0.15:
                continue
            avail_vs = max(0, self.ledger.get(c.hid, "deposit") - prec_floor_s)
            if avail_vs < 15_00:
                continue
            super_idx = avail_vs / max(100.0, 1.5 * natural_wage_cents)
            urge_s = ((taste_s ** 1.15) * 1.45 + 0.20 * c.vice_habit) * math.log1p(1.10 * super_idx)
            bgt_sh_s = min(0.24, 0.03 + 0.28 * taste_s)
            bgt_s = int(round(avail_vs * bgt_sh_s))
            if bgt_s >= 10_00 and urge_s > 0.02:
                wtp_s = max(
                    1_00,
                    int(round(
                        base_ref_w
                        * (0.08 + 1.35 * urge_s)
                        * (1.0 + 0.28 * math.log1p(super_idx))
                    )),
                )
                mq_s = 0.20 + 0.75 * urge_s
                dem_serv.append((c, wtp_s, mq_s, 0.95, bgt_s, 1.8))

        ps_clear, rev_s, u_s, prov_s, tf_s, crime_s = self._clear_single_vice_market(
            sup_serv, dem_serv, prev_ps, False, p_seize, deliv_mult, natural_wage_cents, hh_prov_row_map, vice_consumers_set
        )

        self.vice_goods_price_cents = pg_clear
        self.vice_serv_price_cents = ps_clear
        self.last_vice_goods_price_cents = pg_clear
        self.last_vice_serv_price_cents = ps_clear
        self.last_vice_goods_rev_cents = rev_g
        self.last_vice_serv_rev_cents = rev_s
        self.last_vice_goods_u = u_g
        self.last_vice_serv_u = u_s
        self.last_vice_goods_providers = prov_g
        self.last_vice_serv_providers = prov_s
        self.last_vice_consumers_cnt = len(vice_consumers_set)

        # 3. Update vice_habit persistence (intoxicants build habit; unaided abstinence decays slowly *= 0.94)
        # & accumulate gradual criminal_record (+0.045/qtr) for illegal vice providers (v6.3)
        for c in self.citizens.values():
            if not c.alive:
                continue
            if self.enable_criminal_record and (not self.vice_legal):
                if c.last_vice_goods_prov_u > 0.0 or c.last_vice_serv_prov_u > 0.0:
                    c.criminal_record += 0.045
            if c.last_vice_goods_u > 0.05:
                c.vice_habit = min(1.0, c.vice_habit + 0.10 * min(2.0, c.last_vice_goods_u))
            elif c.vice_habit > 0.0:
                c.vice_habit *= 0.94
                if c.vice_habit < 0.005:
                    c.vice_habit = 0.0

        return (tf_g + tf_s), (crime_g + crime_s)

    def _step_gold_standard_operations(self, natural_wage_cents: int) -> None:
        """
        First-principles Gold Standard operations (exact zero-sum SFC):
          1. Optional historical external bullion drain (`drain_1929`, Q160..167: -30% vault gold over 8q).
          2. Endogenous price-elastic (or exogenous fixed) gold mining & exact-SFC Minting (`discovery_boom` 3x in Q160..175).
          3. Household physical gold-coin convertibility, panic/deflation hoarding runs, calm redeposits & suspension tracking.
          4. Gold-cover defense open-market T-bill contraction whenever actual cover < statutory cover.
        """
        if self.monetary_regime != "gold_standard":
            return

        # 1. Historical external bullion drain (1929-31 international gold drain: -30% across Q160..167)
        if self.gold_shock_mode == "drain_1929" and 160 <= self.quarter <= 167:
            self.fed_gold_oz *= (0.70 ** 0.125)

        # 2. Gold Mining & Exact-SFC Minting
        alive_now = [c for c in self.citizens.values() if c.alive]
        hh_gold_oz_now = sum(c.gold_coin_oz for c in alive_now)
        base_gold_oz = max(self._gold_init_vault_oz, self.fed_gold_oz + hh_gold_oz_now)

        if self.gold_mining_mode == "elastic":
            rel_cost = self._gold_nominal_cost_index() / max(1e-6, self._gold_base_cost_idx)
            real_mint = 1.0 / max(0.05, rel_cost)
            margin = real_mint - 0.85
            target_ann = 0.015 * ((margin / 0.15) ** 0.75) if margin > 0.0 else 0.0
            # Multi-quarter exploration & mine-capital development lag (~3yr time constant)
            self._gold_mining_rate_ema = 0.92 * self._gold_mining_rate_ema + 0.08 * target_ann
            ann_mine_rate = self._gold_mining_rate_ema
        else:
            ann_mine_rate = max(0.0, self.monetary_target_pct / 100.0)

        shock_mult = 3.0 if (self.gold_shock_mode == "discovery_boom" and 160 <= self.quarter <= 175) else 1.0
        if shock_mult > 1.0:
            # Alluvial/placer discovery boom (Klondike/California): low-cost surface gold yields >=3x baseline even at high CPI
            ann_mine_rate = max(ann_mine_rate, 0.015)
        q_mine_rate = ((1.0 + ann_mine_rate) ** 0.25) - 1.0
        mint_oz_raw = max(0.0, base_gold_oz * q_mine_rate * shock_mult)
        mint_c_tot = int(round(mint_oz_raw * self.gold_mint_price_cents))

        if mint_c_tot > 0 and alive_now:
            miners = [c for c in alive_now if not c.retired] or alive_now
            n_m = len(miners)
            q_sh, r_sh = divmod(mint_c_tot, n_m)
            minted_actual = 0
            for idx_m, c in enumerate(miners):
                sh = q_sh + (1 if idx_m < r_sh else 0)
                if sh > 0:
                    self.ledger.post([
                        (c.hid, "deposit", +sh), (c.bank, "deposit_liab", -sh),
                        (c.bank, "reserves", +sh), ("Fed", "reserve_liab", -sh),
                    ])
                    c.last_gross_cents += sh
                    minted_actual += sh
            if minted_actual > 0:
                mint_oz_exact = minted_actual / float(self.gold_mint_price_cents)
                self.fed_gold_oz += mint_oz_exact
                self.last_gold_mined_oz = mint_oz_exact
                self.last_gold_mint_cents = minted_actual

        # 3. Household Physical Gold-Coin Convertibility & Hoarding Runs
        if self.gold_hoarding_runs and self.quarter >= 2 and alive_now:
            req_cover = max(0.01, self.gold_cover_pct / 100.0)
            actual_cover = self._gold_cover_actual_ratio()
            vault_stress = min(0.35, max(0.0, (req_cover - actual_cover) / max(0.05, req_cover)) * 0.90)
            crisis_stress = (0.15 + 0.07 * self._recent_bank_crisis_qtrs) if self._recent_bank_crisis_qtrs > 0 else 0.0

            car_by_bank = {b: self._perceived_bank_car(b) for b in self.banks}
            rec_by_bank = {b: (self.bank_receivership_qtrs.get(b, 0) > 0) for b in self.banks}
            rdep_by_bank = {b: self._deposit_rate(b) for b in self.banks}

            # Statutory emergency bullion floor (15% of initial vault) & bank till cash floor ($30k):
            # hitting either floor triggers genuine convertibility suspension without destroying payment rails!
            min_vault_oz = 0.15 * self._gold_init_vault_oz
            bank_till_floor = int(round(30_000_00 * self._bank_floor_scale()))

            net_hoard = 0
            unmet_tot = 0
            for c in alive_now:
                b = c.bank
                b_car = car_by_bank[b]
                car_stress = min(0.80, max(0.0, (0.10 - b_car) / 0.06)) if b_car < 0.10 else 0.0
                if rec_by_bank[b]:
                    car_stress = max(car_stress, 0.35)
                r_dep_b = rdep_by_bank[b]
                # Bagehot's Rule (1873): high deposit rates draw hoarded gold back into banks!
                bagehot_pull = 1.60 * max(0.0, r_dep_b - 0.01)
                panic_target = max(
                    0.0,
                    min(0.50, 0.45 * max(car_stress, crisis_stress) + 0.35 * vault_stress - bagehot_pull),
                )

                if self.expected_infl < -0.005:
                    defl_mag = max(0.0, -self.expected_infl - 0.005)
                    defl_adv = max(0.0, defl_mag - 0.50 * r_dep_b)
                    defl_target = min(0.28, 3.0 * defl_adv)
                else:
                    defl_target = 0.0

                target_share = min(0.55, panic_target + defl_target)
                dep_c = self.ledger.get(c.hid, "deposit")
                coin_c = int(round(c.gold_coin_oz * self.gold_mint_price_cents))
                tx_keep = int((0.95 if panic_target >= 0.18 else 1.50) * natural_wage_cents)

                # Households always dishoard coins immediately if bank cash is below basic working buffer
                if dep_c < tx_keep and c.gold_coin_oz > 0.0:
                    need_top = min(coin_c, tx_keep - dep_c)
                    if need_top > 0:
                        oz_top = min(c.gold_coin_oz, need_top / float(self.gold_mint_price_cents))
                        self.ledger.post([
                            (c.hid, "deposit", +need_top), (b, "deposit_liab", -need_top),
                            (b, "reserves", +need_top), ("Fed", "reserve_liab", -need_top),
                        ])
                        c.gold_coin_oz = max(0.0, c.gold_coin_oz - oz_top)
                        self.fed_gold_oz += oz_top
                        if c.gold_coin_oz < 1e-6:
                            self.fed_gold_oz += c.gold_coin_oz
                            c.gold_coin_oz = 0.0
                        net_hoard -= need_top
                        dep_c += need_top
                        coin_c = max(0, coin_c - need_top)

                # Target gold coin applies only to excess liquid savings above basic working transaction buffer
                excess_liq = max(0, (dep_c - tx_keep) + coin_c)
                if excess_liq <= 0 and coin_c <= 0:
                    continue
                target_coin_c = int(round(excess_liq * target_share))

                if target_coin_c > coin_c + 25_00:
                    run_spd = 0.40 if panic_target >= 0.18 else 0.22
                    want_x = min(
                        max(0, dep_c - tx_keep),
                        int(round(run_spd * (target_coin_c - coin_c))),
                    )
                    if want_x >= 25_00:
                        vault_avail_oz = max(0.0, self.fed_gold_oz - min_vault_oz)
                        vault_avail_c = max(0, int(math.floor(vault_avail_oz * self.gold_mint_price_cents)))
                        if vault_avail_c <= 0:
                            unmet_tot += want_x
                            continue
                        try_x = min(want_x, vault_avail_c)
                        self._settle_reserves(b, try_x + bank_till_floor)
                        bank_res_avail = max(0, self.ledger.get(b, "reserves") - bank_till_floor)
                        actual_x = min(try_x, max(0, dep_c - tx_keep), bank_res_avail, vault_avail_c)
                        if actual_x < want_x:
                            unmet_tot += (want_x - actual_x)
                        if actual_x > 0:
                            oz_x = min(vault_avail_oz, actual_x / float(self.gold_mint_price_cents))
                            self.ledger.post([
                                (c.hid, "deposit", -actual_x), (b, "deposit_liab", +actual_x),
                                (b, "reserves", -actual_x), ("Fed", "reserve_liab", +actual_x),
                            ])
                            c.gold_coin_oz += oz_x
                            self.fed_gold_oz = max(0.0, self.fed_gold_oz - oz_x)
                            net_hoard += actual_x
                elif coin_c > target_coin_c + 25_00:
                    redep_spd = (
                        min(0.42, 0.18 + 3.2 * max(0.0, r_dep_b))
                        if panic_target < 0.08
                        else min(0.22, 0.08 + 1.8 * max(0.0, r_dep_b))
                    )
                    want_r = int(round(redep_spd * (coin_c - target_coin_c)))
                    if coin_c - want_r < 25_00:
                        want_r = coin_c
                    oz_r = min(c.gold_coin_oz, want_r / float(self.gold_mint_price_cents))
                    actual_r = int(round(oz_r * self.gold_mint_price_cents))
                    if actual_r > 0:
                        oz_r_exact = min(c.gold_coin_oz, actual_r / float(self.gold_mint_price_cents))
                        self.ledger.post([
                            (c.hid, "deposit", +actual_r), (b, "deposit_liab", -actual_r),
                            (b, "reserves", +actual_r), ("Fed", "reserve_liab", -actual_r),
                        ])
                        c.gold_coin_oz = max(0.0, c.gold_coin_oz - oz_r_exact)
                        self.fed_gold_oz += oz_r_exact
                        if c.gold_coin_oz < 1e-6:
                            self.fed_gold_oz += c.gold_coin_oz
                            c.gold_coin_oz = 0.0
                        net_hoard -= actual_r

            self.last_gold_hoard_net_cents += net_hoard
            self.last_gold_run_unmet_cents = unmet_tot
            if unmet_tot >= 100_00:
                self.gold_convertibility_suspended_qtrs += 1

        # 4. Gold-Cover Defense Open-Market Contraction (sell any Fed T-bills if below statutory cover)
        if self._gold_cover_actual_ratio() < (self.gold_cover_pct / 100.0) and self.ledger.get("Fed", "tbills") > 0:
            excess_liab = max(0, self._fed_monetary_liab_cents() - self._gold_max_fed_liab_cents())
            if excess_liab >= 100_00:
                self._fed_omo_sell_tbills(excess_liab)

    @staticmethod
    def _bio_fertility_age_mult(age_qtrs: int) -> float:
        """
        Smooth biological fertility curve over ages 18-46 (72..184 qtrs):
          - Ages 18-21: smooth ramp 0.75 -> 1.15
          - Ages 21-29: biological peak 1.15x
          - Ages 29-39: smooth taper 1.15 -> 1.00 (at 30) -> 0.45 (at 39)
          - Ages 39-46: sharp decline 0.45 -> 0.35 (at 40) -> 0.03 (at 46), 0.0 after 46
        """
        if age_qtrs < 72 or age_qtrs > 184:
            return 0.0
        age_y = age_qtrs / 4.0
        if age_y < 21.0:
            return 0.80 + 0.42 * ((age_y - 18.0) / 3.0)
        if age_y <= 29.0:
            return 1.22
        if age_y <= 30.0:
            return 1.22 - 0.14 * (age_y - 29.0)
        if age_y <= 39.0:
            return 1.08 - 0.58 * ((age_y - 30.0) / 9.0)
        if age_y <= 40.0:
            return 0.50 - 0.12 * (age_y - 39.0)
        return 0.38 * ((0.03 / 0.38) ** ((age_y - 40.0) / 6.0))

    def _clear_gig_market(
        self,
        hh_service_providers: List[List[Any]],
        gig_buyers: List[Tuple[CitizenV5, int, float, int]],
        natural_wage_cents: int,
        police_ratio: float,
        formal_emp_cnt: int,
    ) -> Tuple[int, int, float, int, int, int]:
        """
        O(N log N) Walrasian Market-Clearing Household Part-Time (Gig) Services Market (v5.9 Stage 2):
          - Element 1: Reservation prices scale smoothly with unemployment/runway stress & education;
            Walrasian bisection finds clearing base price `p_hh_clear` (edu-scaled `p_hh_clear * (0.75 + 0.65 * edu_score)`).
          - Element 3: 55% taxable / 45% off-the-books informal cash earnings + policing-sensitive dispute/crime friction.
        Returns (p_hh_clear_cents, sent_cents, total_s_hh_u, providers_cnt, gig_crime_inc, gig_crime_stolen_cents).
        """
        fallback_p = max(10_00, int(round(0.45 * natural_wage_cents)))
        sup_gig: List[Tuple[CitizenV5, float, float, int]] = []
        for row in hh_service_providers:
            p_c: CitizenV5 = row[0]
            eff_cap = float(row[1])
            edu_score = float(row[2])
            if (not p_c.alive) or eff_cap < 0.04:
                continue
            q_mult = 0.75 + 0.65 * edu_score
            fin_liq = (
                self.ledger.get(p_c.hid, "deposit")
                + self.ledger.get(p_c.hid, "tbills")
                + self.ledger.get(p_c.hid, "corp_bonds")
            )
            runway = fin_liq / max(100.0, float(natural_wage_cents))
            if p_c.employed_at is None:
                stress_mult = 0.22 + 0.68 * min(1.0, runway / 3.0)
                if self.enable_speculator_banks and p_c.repayment_track == "repayment_unintended":
                    stress_mult *= 0.72
            else:
                stress_mult = 0.85 + 0.55 * min(1.5, runway / 4.0)
            edu_res_mult = 0.85 + 0.25 * edu_score
            res_base = max(
                5_00,
                int(round(0.45 * natural_wage_cents * stress_mult * edu_res_mult * self.rng.uniform(0.90, 1.10))),
            )
            sup_gig.append((p_c, eff_cap, q_mult, res_base))

        dem_gig: List[Tuple[CitizenV5, int, int]] = []
        for c_b, b_shh, disp_ratio, min_prec_floor in gig_buyers:
            if not c_b.alive:
                continue
            bgt = min(b_shh, max(0, self.ledger.get(c_b.hid, "deposit") - min_prec_floor))
            if bgt < 10_00:
                continue
            wtp_base = max(
                15_00,
                int(round(natural_wage_cents * (0.50 + 0.55 * math.log1p(max(0.0, disp_ratio))))),
            )
            dem_gig.append((c_b, bgt, wtp_base))

        if not sup_gig or not dem_gig:
            self.last_informal_gig_share = 0.0
            self.last_gig_crime_incidents = 0
            return fallback_p, 0, 0.0, 0, 0, 0

        lo = float(min(r for _, _, _, r in sup_gig))
        hi = float(max(w for _, _, w in dem_gig))
        if hi <= lo:
            self.last_informal_gig_share = 0.0
            self.last_gig_crime_incidents = 0
            return max(5_00, int(round(lo))), 0, 0.0, 0, 0, 0

        for _ in range(16):
            mid = 0.5 * (lo + hi)
            s_mid = 0.0
            for _, eff_cap, q_mult, res_b in sup_gig:
                if res_b <= mid:
                    frac_s = min(1.0, 0.35 + 0.65 * min(1.0, (mid - res_b) / max(100.0, 0.45 * res_b)))
                    s_mid += eff_cap * q_mult * frac_s
            d_mid = 0.0
            for _, bgt, wtp in dem_gig:
                if wtp > mid:
                    frac_d = min(1.0, ((wtp - mid) / max(100.0, 0.35 * wtp)) ** 0.50)
                    d_mid += (bgt / mid) * frac_d
            if d_mid > s_mid:
                lo = mid
            else:
                hi = mid

        p_clear = max(5_00, int(round(0.5 * (lo + hi))))

        active_sups: List[Tuple[CitizenV5, int]] = []
        active_sup_ids: set[str] = set()
        for p_c, eff_cap, q_mult, res_b in sup_gig:
            if res_b <= p_clear:
                frac_s = min(1.0, 0.35 + 0.65 * min(1.0, (p_clear - res_b) / max(100.0, 0.45 * res_b)))
                cap_c = int(round(eff_cap * q_mult * frac_s * p_clear))
                if cap_c >= 1_00:
                    active_sups.append((p_c, cap_c))
                    active_sup_ids.add(p_c.hid)

        active_buys: List[Tuple[CitizenV5, int]] = []
        for c_b, bgt, wtp in dem_gig:
            if c_b.hid in active_sup_ids or wtp <= p_clear:
                continue
            frac_d = min(1.0, ((wtp - p_clear) / max(100.0, 0.35 * wtp)) ** 0.50)
            want_c = int(round(bgt * frac_d))
            spend_c = min(bgt, self.ledger.get(c_b.hid, "deposit"), want_c)
            if spend_c >= 1_00:
                active_buys.append((c_b, spend_c))

        tot_sup_c = sum(a for _, a in active_sups)
        tot_buy_c = sum(a for _, a in active_buys)
        cleared_c = min(tot_sup_c, tot_buy_c)
        if cleared_c < 1_00:
            self.last_informal_gig_share = 0.0
            self.last_gig_crime_incidents = 0
            return p_clear, 0, 0.0, 0, 0, 0

        buy_caps = {c_b.hid: a for c_b, a in active_buys}
        sup_caps = {p_c.hid: a for p_c, a in active_sups}
        buy_sh = self._pro_rata_shares(cleared_c, [(c_b.hid, float(a)) for c_b, a in active_buys], caps=buy_caps)
        sup_sh = self._pro_rata_shares(cleared_c, [(p_c.hid, float(a)) for p_c, a in active_sups], caps=sup_caps)
        payers = [(hid_b, self.citizens[hid_b].bank, amt) for hid_b, amt in buy_sh]
        payees = [(hid_s, self.citizens[hid_s].bank, amt) for hid_s, amt in sup_sh]

        sent_c = self._match_two_pointer_transfers(payers, payees, credit_citizen_gross=False)
        if sent_c <= 0:
            self.last_informal_gig_share = 0.0
            self.last_gig_crime_incidents = 0
            return p_clear, 0, 0.0, 0, 0, 0

        ratio_sent = sent_c / float(cleared_c)
        total_s_hh_u = 0.0
        for hid_b, _, amt_b in payers:
            if amt_b <= 0:
                continue
            cb = self.citizens[hid_b]
            s_hh_u = (amt_b * ratio_sent) / float(p_clear)
            cb.last_luxury_service_u += s_hh_u
            total_s_hh_u += s_hh_u

        paid_providers: List[Tuple[CitizenV5, int]] = []
        for hid_s, _, amt_s in payees:
            pay_s = int(round(amt_s * ratio_sent))
            if pay_s <= 0:
                continue
            cs = self.citizens[hid_s]
            # Informal household P2P services stay 100% off the books (no reporting mechanism -> zero taxation, excluded from official GDP)
            paid_providers.append((cs, pay_s))

        prov_cnt = len(paid_providers)
        informal_gig_share = prov_cnt / max(1.0, float(formal_emp_cnt + prov_cnt))
        self.last_informal_gig_share = informal_gig_share

        # Element 3: Policing-sensitive informal gig dispute / fraud / theft friction (exact zero-sum SFC)
        p_gig_crime = min(0.08, (0.002 + 0.012 * informal_gig_share) / max(0.35, 0.50 + police_ratio))
        gig_crime_inc = 0
        gig_crime_stolen_c = 0
        buyer_ids = [hid_b for hid_b, _, amt_b in payers if amt_b > 0 and self.citizens[hid_b].alive]
        if p_gig_crime > 0.0 and paid_providers:
            for cs, pay_s in paid_providers:
                if self.rng.random() < p_gig_crime:
                    gig_crime_inc += 1
                    cs.health = max(0.05, cs.health - 0.025)
                    if buyer_ids and pay_s >= 10_00:
                        disp_hid = self.rng.choice(buyer_ids)
                        if disp_hid != cs.hid:
                            disp_c = min(int(round(pay_s * 0.15)), self.ledger.get(cs.hid, "deposit"))
                            cb_disp = self.citizens[disp_hid]
                            if disp_c >= 1_00 and self._transfer(cs.hid, cs.bank, cb_disp.hid, cb_disp.bank, disp_c):
                                gig_crime_stolen_c += disp_c

        self.last_gig_crime_incidents = gig_crime_inc
        return p_clear, sent_c, total_s_hh_u, prov_cnt, gig_crime_inc, gig_crime_stolen_c

    def _apply_voluntary_grain_dole(
        self,
        dole_u: float,
        recipients: List[CitizenV5],
        p_food: int,
    ) -> Tuple[float, Dict[str, int]]:
        """
        Voluntary merchant grain release / bread dole invoked by `speculator_riot_policy_fn`
        prior to riot resolution. Deducts physically pro-rata from FINANCE_BIZ grain stocks
        and feeds hungriest recipients up to 0.85 nutrition (excess to pantry_staple). Exact $0.00 SFC.
        """
        if dole_u <= 1e-4 or not recipients:
            return 0.0, {}
        merch_with_g = [
            mf for mf in self.firms.values()
            if mf.sector == "FINANCE_BIZ" and mf.grain_stock > 0.05
        ]
        tot_avail = sum(mf.grain_stock for mf in merch_with_g)
        if tot_avail <= 1e-4:
            return 0.0, {}
        take_tot = min(dole_u, tot_avail)
        cost_by_fid: Dict[str, int] = {}
        actual_taken = 0.0
        for mf in merch_with_g:
            share_m = mf.grain_stock / tot_avail
            q_m = min(mf.grain_stock, take_tot * share_m)
            if q_m <= 1e-5:
                continue
            basis = mf.grain_avg_cost_cents if mf.grain_avg_cost_cents > 0.0 else float(p_food)
            mf.grain_stock = max(0.0, mf.grain_stock - q_m)
            if mf.grain_stock <= 1e-6:
                mf.grain_stock = 0.0
                mf.grain_avg_cost_cents = 0.0
            cost_by_fid[mf.fid] = cost_by_fid.get(mf.fid, 0) + int(round(q_m * basis))
            actual_taken += q_m

        if actual_taken <= 1e-5:
            return 0.0, cost_by_fid

        ordered_rec = sorted(
            [rc for rc in recipients if rc.alive],
            key=lambda x: (x.nutrition, x.hid),
        )
        rem_dole = actual_taken
        for rc in ordered_rec:
            if rem_dole <= 1e-5:
                break
            fam_eq_d = 1.0 + 0.45 * len(rc.dependents_qtrs)
            full_n_d = 0.94 * fam_eq_d
            gap_d = max(0.0, 0.85 * full_n_d - rc.nutrition * full_n_d)
            if gap_d <= 1e-4:
                continue
            give_d = min(rem_dole, gap_d)
            rc.nutrition = min(1.0, (rc.nutrition * full_n_d + give_d) / full_n_d)
            rem_dole -= give_d
        if rem_dole > 1e-4 and ordered_rec:
            per_rec = rem_dole / float(len(ordered_rec))
            for rc in ordered_rec:
                rc.pantry_staple += per_rec
        return actual_taken, cost_by_fid

    def step_town(self) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        prev_policy_rate = self.policy_rate
        prev_tax_mult = self.tax_mult
        pol = self.announce_next_policy()
        self._pending_policy = None
        self.quarter += 1
        if self.monetary_regime == "fixed_rate":
            self.policy_rate = pol["announced_fed_rate_pct"] / 100.0
        else:
            self.policy_rate = (
                max(0.0, self._regime_next_rate)
                if self._regime_next_rate is not None
                else max(0.0, pol["announced_fed_rate_pct"] / 100.0)
            )
        self.tax_mult = pol["announced_tax_mult"]
        if not self.market_clearing_treasury:
            self.tbill_yield = max(0.01, self.policy_rate * 0.90)
        else:
            self.tbill_yield = max(max(0.005, self.policy_rate * 0.85), self.tbill_yield)
        prev_intra = dict(self.intra_frontier)

        self.policy_rate_history.append(self.policy_rate)
        if len(self.policy_rate_history) > 8:
            del self.policy_rate_history[:-8]
        self.tax_mult_history.append(self.tax_mult)
        if len(self.tax_mult_history) > 8:
            del self.tax_mult_history[:-8]

        self._sync_depreciation_rates()
        if getattr(self, "enable_v60_cold_chain", False):
            dur_tech_cc = max(
                0.0,
                self.intra_frontier["LUXURY"]
                + 0.50 * self.intra_frontier["MACHINERY"]
                + 0.50 * self.pub_cross_base["LUXURY"],
            )
            self.spoil_food_perish_eff = max(0.12, SPOIL_FOOD_PERISH / (1.0 + 0.225 * dur_tech_cc))
        else:
            self.spoil_food_perish_eff = SPOIL_FOOD_PERISH
        p_food_est = min((f.price_cents for f in self.firms.values() if f.sector == "FOOD"), default=44_00)
        p_tex_est = min((f.price_cents for f in self.firms.values() if f.sector == "TEXTILES"), default=115_00)
        p_con_est = min((f.price_cents for f in self.firms.values() if f.sector == "CONSTRUCTION"), default=2_400_00)
        natural_wage_est = int(
            round(1.45 * p_food_est + 1.45 * DEPR_WARDROBE * p_tex_est + 1.20 * self.depr_housing * p_con_est)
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
            if self.monetary_regime == "fixed_rate":
                exp_next_rate = max(
                    0.005,
                    min(0.16, self.policy_rate + 0.12 * (0.045 - self.policy_rate) + 0.25 * (self.expected_infl - 0.02)),
                )
            else:
                exp_next_rate = max(0.0, self._expected_next_policy_rate())
            pub_debt_ratio = (-self.ledger.get("Treasury", "tbill_liab")) / max(
                int(round(100_000_00 * self.town_scale)),
                self.init_adults * natural_wage_est,
            )
            exp_next_tax_mult = max(0.65, min(1.45, self.tax_mult + 0.04 * max(0.0, pub_debt_ratio - 1.8)))
        self._failed_banks_this_q.clear()
        self._pa_exit_candidates.clear()
        self.last_bank_failures = 0
        self.last_bank_entries = 0
        self.last_bank_exits = 0
        self._bank_start_eq_q = {b: max(1_00, -self.ledger.get(b, "bank_equity")) for b in self.banks}
        self._bank_div_paid_q = {b: 0 for b in self.banks}
        self._bank_recap_in_q = {b: 0 for b in self.banks}
        self.last_bail_in_cents = 0
        self.last_shareholder_levy_cents = 0
        self.last_fdic_assessments_cents = 0
        self.last_ior_paid_cents = 0
        self.last_ior_sterilized_cents = 0
        self.last_fed_omo_cents = 0
        self.last_gold_mined_oz = 0.0
        self.last_gold_mint_cents = 0
        self.last_gold_hoard_net_cents = 0
        self.last_gold_run_unmet_cents = 0
        self.last_gold_wall_hits = 0
        self.last_gold_liquidity_shortfall_cents = 0
        self._bank_gold_shortfall_q = {b: 0 for b in self.banks}
        if self.monetary_regime == "gold_standard":
            self.fed_backstop = False
            self.market_clearing_treasury = True
        self.last_corp_bond_issued_cents = 0
        self.last_corp_bond_default_cents = 0
        self.last_corp_bond_coupon_cents = 0
        self.last_corp_bond_amort_cents = 0
        self.last_ghost_closures = 0
        self.last_merchant_grain_bought_u = 0.0
        self.last_merchant_grain_sold_u = 0.0
        self.last_merchant_grain_rev_cents = 0
        self.last_merchant_grain_cost_cents = 0
        self.last_pantry_drawn_u = 0.0
        self.last_pantry_restocked_u = 0.0
        self.last_futures_contracts_cnt = 0
        self.last_futures_qty_u = 0.0
        self.last_futures_fwd_price_cents = 0
        self.last_futures_adv_cents = 0
        self.last_futures_deliv_u = 0.0
        self.last_going_concern_firm_acqs = 0
        self.last_going_concern_indiv_acqs = 0
        self.last_multi_buyer_liq_buyers = 0
        self.last_salvage_proceeds_cents = 0
        self.last_salvage_book_cents = 0
        self.last_salvage_recovery_pct = 0.0
        self.last_tbill_auction_need_cents = 0
        self.last_tbill_auction_demand_cents = 0
        self.last_tbill_auction_issued_priv_cents = 0
        self.last_tbill_auction_shortfall_cents = 0
        self.last_fed_monetized_cents = 0
        self.last_tbill_retired_cents = 0
        self.last_tbill_secondary_dealer_cents = 0
        self.last_sovereign_default_cents = 0
        self.last_ubi_cents = 0
        self.last_ubi_per_adult_cents = 0
        self.last_hh_service_cents = 0
        self.last_hh_service_providers = 0
        self.last_informal_gig_share = 0.0
        self.last_gig_crime_incidents = 0
        self.last_job_switch_know_transfers = 0
        self.last_vice_goods_rev_cents = 0
        self.last_vice_serv_rev_cents = 0
        self.last_vice_goods_price_cents = 0
        self.last_vice_serv_price_cents = 0
        self.last_vice_goods_providers = 0
        self.last_vice_serv_providers = 0
        self.last_vice_consumers_cnt = 0
        self.last_vice_med_remissions_cnt = 0
        self.last_vice_seizures_cnt = 0
        self.last_vice_enforcement_incidents = 0
        self.last_vice_excise_tax_cents = 0
        self.last_vice_fines_cents = 0
        self.last_vice_goods_u = 0.0
        self.last_vice_serv_u = 0.0
        self.last_mean_vice_ill_q = 0.0
        self.last_livestock_milk_u = 0.0
        self.last_livestock_slaughter_meat_u = 0.0
        self.last_feed_grain_diverted_u = 0.0
        self.last_wool_rev_cents = 0
        self.last_heirloom_prod_u = 0.0
        self.last_heirloom_sold_u = 0.0
        self.last_heirloom_converted_farms = 0
        self.last_heirloom_remediating_farms = 0
        self.last_foraging_food_u = 0.0
        self.last_foraging_adults_cnt = 0
        self.last_ffw_food_u = 0.0
        self.last_ffw_workers_cnt = 0
        self.last_kin_food_transfers_cnt = 0
        self.last_private_charity_cents = 0  # Omniscient stranger charity removed; kept at 0 for schema compatibility
        self.last_targeted_food_relief_cents = 0
        self.last_rent_total_cents = 0
        self.last_rent_evaded_cents = 0
        self.last_rent_tax_lost_est_cents = 0
        self.last_rent_evasion_fines_cents = 0
        self.last_rent_evasion_catches = 0
        self.last_rent_discount_cents = 0
        self.last_landlord_marg_tax_avg_pct = 0.0
        self.last_bank_pca_interventions = 0
        self.last_bank_car_report_rmse_pp = 0.0
        self.last_gov_audit_payroll_cents = 0
        self.last_gov_stats_payroll_cents = 0
        self.last_wage_signal_err_pct = 0.0
        self.last_roi_signal_err_pp = 0.0
        self.last_gig_food_bought_u = 0.0
        self.last_wff_food_u = 0.0
        self.last_wff_helpers_cnt = 0
        self.last_wff_cash_cents = 0
        self.last_crime_food_stolen_u = 0.0
        self.last_riot_triggered = False
        self.last_riot_risk_prob = 0.0
        self.last_riot_mob_cnt = 0
        self.last_riot_merch_seized_u = 0.0
        self.last_riot_farm_seized_u = 0.0
        self.last_riot_merch_loss_cents = 0
        self.last_riot_damage_cents = 0
        self.last_riot_casualties = 0
        self.last_riot_obs = {}
        self.last_era_transition = None
        self._era_gold_coin_settled_q = 0
        self.last_spec_bank_entries = 0
        self.last_spec_bank_failures = 0
        self.last_spec_unsec_issued_cents = 0
        self.last_spec_unsec_borrowers = 0
        self.last_spec_pawn_issued_cents = 0
        self.last_spec_pawn_borrowers = 0
        self.last_spec_food_bought_u = 0.0
        self.last_spec_garnished_cents = 0
        self.last_spec_unsec_defaults_cnt = 0
        self.last_spec_unsec_wo_cents = 0
        self.last_spec_pawn_foreclosures_cnt = 0
        self.last_spec_pawn_housing_seized_u = 0.0
        self.last_spec_pawn_wo_cents = 0
        self.last_spec_usury_cap_binding = False
        self.last_spec_usury_rejected_cnt = 0
        self.last_spec_voluntary_dole_u = 0.0
        self.last_spec_voluntary_dole_qtrs_flag = False
        self.last_spec_unsec_avg_rate_pct = 0.0
        self.last_spec_pawn_avg_rate_pct = 0.0
        for c_rst in self.citizens.values():
            c_rst.formal_wage_paid_q = 0
        if self.enable_food_riots:
            if self.riot_chill_qtrs > 0:
                self.riot_chill_qtrs -= 1
        else:
            self.riot_chill_qtrs = 0
            self.riot_unrest_momentum = 0.0
        start_carry_by_hid = {c.hid: c.last_gross_cents for c in self.citizens.values() if c.alive}
        start_carry_gross_cents = sum(start_carry_by_hid.values())
        self._q_priv_auction_exhausted = False
        self._last_natural_wage_est = natural_wage_est
        tot_tb_start_q = -self.ledger.get("Treasury", "tbill_liab")
        prev_rd_earnings_by_guild = dict(self.last_rd_earnings_by_guild)
        self.last_rd_earnings_by_guild = {g: 0 for g in GUILDS}
        for b in self.banks:
            self.bank_q_losses_cents[b] = 0
            if self.bank_receivership_qtrs.get(b, 0) > 0:
                self.bank_receivership_qtrs[b] -= 1

        fwd_rate_delta = exp_next_rate - self.policy_rate
        fwd_tax_delta = exp_next_tax_mult - self.tax_mult
        exp_hp_growth_q = sac_ar1_forecast(self.house_price_growth_history, 0.0, window=8)

        avg_r_loan = sum(self._loan_rate(b) for b in self.banks) / max(1, len(self.banks))
        cap_rate_land = max(0.015, avg_r_loan + 0.020 - 0.5 * self.expected_infl)
        self.land_price_cents = max(
            1,
            int(round(0.65 * self.land_price_cents + 0.35 * ((4.0 * self.last_avg_rent_per_parcel_cents) / cap_rate_land))),
        )
        # Note: `self.house_price_cents` is NO LONGER set by an administered formula here;
        # it emerges purely from cleared order-book transactions and DOM markdowns at the end of Step 7B.
        cleared_housing_trades: List[Tuple[float, int]] = []
        bank_switches = 0

        # 1. Quarterly Interest on Reserves (if enabled), T-Bill Coupons, Deposit Interest & Risk-Based FDIC Assessments
        gov_outlays_cents, fdic_bailout_cents = 0, 0
        gov_wages_q_cents = 0
        tbill_interest_cents = 0
        r_tbill_spot_ann = self._spot_tbill_yield()
        r_tbill_q = r_tbill_spot_ann / 4.0
        r_ior_ann = self._ior_rate()
        if self.pay_ior and r_ior_ann > 0.0:
            if not self.sterilize_ior:
                for b in self.banks:
                    # Pay quarterly IOR on net unborrowed reserves (equals reserves whenever discount borrowing == 0)
                    res_b = max(0, self.ledger.get(b, "reserves") + self.ledger.get(b, "fed_borrowing"))
                    ior_c = int(round(res_b * (r_ior_ann / 4.0)))
                    if self.monetary_regime == "gold_standard":
                        ior_c = min(ior_c, self._gold_fed_headroom_cents())
                    if ior_c > 0:
                        self.ledger.post([
                            (b, "reserves", +ior_c), ("Fed", "reserve_liab", -ior_c),
                            (b, "bank_equity", -ior_c), ("Shareholders", "bank_equity_asset", +ior_c),
                        ])
                        self.last_ior_paid_cents += ior_c
            else:
                # Treasury-sterilized IOR: funded strictly out of ("Treasury", "tsa_fed") -> ZERO net base-money creation!
                ior_due_by_bank: Dict[str, int] = {}
                for b in self.banks:
                    res_b = max(0, self.ledger.get(b, "reserves") + self.ledger.get(b, "fed_borrowing"))
                    ior_c = int(round(res_b * (r_ior_ann / 4.0)))
                    if ior_c > 0:
                        ior_due_by_bank[b] = ior_c
                tot_ior_due = sum(ior_due_by_bank.values())
                if tot_ior_due > 0:
                    self._ensure_treasury_tsa(tot_ior_due, mandatory=True)
                    if self.market_clearing_treasury and (not self.fed_backstop):
                        tsa_avail_ior = max(0, self.ledger.get("Treasury", "tsa_fed"))
                        if tsa_avail_ior < tot_ior_due:
                            ior_alloc = (
                                self._pro_rata_shares(
                                    tsa_avail_ior,
                                    [(b, float(a)) for b, a in ior_due_by_bank.items()],
                                    caps=ior_due_by_bank,
                                )
                                if tsa_avail_ior > 0
                                else []
                            )
                        else:
                            ior_alloc = list(ior_due_by_bank.items())
                    else:
                        ior_alloc = list(ior_due_by_bank.items())
                    for b, amt_ior in ior_alloc:
                        if amt_ior > 0:
                            self.ledger.post([
                                ("Treasury", "tsa_fed", -amt_ior), ("Fed", "tsa_liab", +amt_ior),
                                (b, "reserves", +amt_ior), ("Fed", "reserve_liab", -amt_ior),
                                (b, "bank_equity", -amt_ior), ("Shareholders", "bank_equity_asset", +amt_ior),
                            ])
                            gov_outlays_cents += amt_ior
                            self.last_ior_paid_cents += amt_ior
                            self.last_ior_sterilized_cents += amt_ior
        self.last_treasury_austerity_mult = self._treasury_austerity_state if self.market_clearing_treasury else 1.0
        if self.market_clearing_treasury and self.last_treasury_austerity_mult < 0.99:
            self.cum_austerity_qtrs += 1

        # Pre-compute Step 1 T-bill coupons across banks & living citizens (supports hard-budget pro-rata default when fed_backstop=False)
        bank_coups_due: Dict[str, int] = {}
        for b in self.banks:
            # Multi-year sovereign bond portfolio (~2.8yr duration: 9%/qtr rollover); mortgages reprice 10%/qtr
            self.bank_bond_yield[b] = 0.91 * self.bank_bond_yield.get(b, r_tbill_spot_ann) + 0.09 * r_tbill_spot_ann
            self.bank_mort_yield[b] = 0.90 * self.bank_mort_yield.get(b, self._mortgage_rate(b)) + 0.10 * self._mortgage_rate(b)
            b_tb = self.ledger.get(b, "tbills")
            if b_tb > 0:
                cb_due = int(round(b_tb * (self.bank_bond_yield[b] / 4.0)))
                if cb_due > 0:
                    bank_coups_due[b] = cb_due

        hh_coups_due: List[Tuple[str, int]] = []
        for c in self.citizens.values():
            if c.alive:
                c_tb = self.ledger.get(c.hid, "tbills")
                if c_tb > 0:
                    cc_due = int(round(c_tb * r_tbill_q))
                    if cc_due > 0:
                        hh_coups_due.append((c.hid, cc_due))

        tot_coup_due = sum(bank_coups_due.values()) + sum(a for _, a in hh_coups_due)
        if tot_coup_due > 0:
            if self.market_clearing_treasury and (not self.fed_backstop):
                self._ensure_treasury_tsa(tot_coup_due, mandatory=True)
                tsa_avail_c = max(0, self.ledger.get("Treasury", "tsa_fed"))
                if tsa_avail_c < tot_coup_due:
                    # Hard budget constraint: pay available TSA pro-rata toward coupons, then restructure T-bill principal!
                    all_c_items = [("B:" + b, float(a)) for b, a in bank_coups_due.items()] + [
                        ("H:" + h, float(a)) for h, a in hh_coups_due
                    ]
                    all_c_caps = {("B:" + b): a for b, a in bank_coups_due.items()}
                    all_c_caps.update({("H:" + h): a for h, a in hh_coups_due})
                    sh_c = self._pro_rata_shares(tsa_avail_c, all_c_items, caps=all_c_caps) if tsa_avail_c > 0 else []
                    paid_c_tot = 0
                    for key_c, amt_c in sh_c:
                        if amt_c <= 0:
                            continue
                        if key_c.startswith("B:"):
                            bk = key_c[2:]
                            self.ledger.post([
                                ("Treasury", "tsa_fed", -amt_c), ("Fed", "tsa_liab", +amt_c),
                                (bk, "reserves", +amt_c), ("Fed", "reserve_liab", -amt_c),
                                (bk, "bank_equity", -amt_c), ("Shareholders", "bank_equity_asset", +amt_c),
                            ])
                            gov_outlays_cents += amt_c
                            tbill_interest_cents += amt_c
                            paid_c_tot += amt_c
                        else:
                            hid_c = key_c[2:]
                            c_obj = self.citizens[hid_c]
                            paid_h = self._gov_pay(c_obj.hid, c_obj.bank, amt_c)
                            c_obj.last_gross_cents += paid_h
                            gov_outlays_cents += paid_h
                            tbill_interest_cents += paid_h
                            paid_c_tot += paid_h
                    unpaid_coup = max(0, tot_coup_due - paid_c_tot)
                    miss_frac = unpaid_coup / max(1.0, float(tot_coup_due))
                    haircut_frac = min(0.50, max(0.10, 0.12 + 0.35 * miss_frac))
                    fdic_bailout_cents += self._execute_sovereign_default_haircut(haircut_frac, unpaid_coup)
                else:
                    for b, coup_b in bank_coups_due.items():
                        self.ledger.post([
                            ("Treasury", "tsa_fed", -coup_b), ("Fed", "tsa_liab", +coup_b),
                            (b, "reserves", +coup_b), ("Fed", "reserve_liab", -coup_b),
                            (b, "bank_equity", -coup_b), ("Shareholders", "bank_equity_asset", +coup_b),
                        ])
                        gov_outlays_cents += coup_b
                        tbill_interest_cents += coup_b
                    for hid_c, coup_c in hh_coups_due:
                        c_obj = self.citizens[hid_c]
                        paid_h = self._gov_pay(c_obj.hid, c_obj.bank, coup_c)
                        c_obj.last_gross_cents += paid_h
                        gov_outlays_cents += paid_h
                        tbill_interest_cents += paid_h
            else:
                for b, coup_b in bank_coups_due.items():
                    self._ensure_treasury_tsa(coup_b, mandatory=True)
                    self.ledger.post([
                        ("Treasury", "tsa_fed", -coup_b), ("Fed", "tsa_liab", +coup_b),
                        (b, "reserves", +coup_b), ("Fed", "reserve_liab", -coup_b),
                        (b, "bank_equity", -coup_b), ("Shareholders", "bank_equity_asset", +coup_b),
                    ])
                    gov_outlays_cents += coup_b
                    tbill_interest_cents += coup_b
                for hid_c, coup_c in hh_coups_due:
                    c_obj = self.citizens[hid_c]
                    paid_h = self._gov_pay(c_obj.hid, c_obj.bank, coup_c)
                    c_obj.last_gross_cents += paid_h
                    gov_outlays_cents += paid_h
                    tbill_interest_cents += paid_h

        for b in self.banks:
            # Risk-based quarterly FDIC deposit-insurance assessment paid by each commercial bank into ("FDIC", "tsa_fed")
            dep_liab_assess = max(0, -self.ledger.get(b, "deposit_liab"))
            assess_q = int(round(dep_liab_assess * self._fdic_assessment_rate_q(b)))
            cur_eq_assess = -self.ledger.get(b, "bank_equity")
            if self.enable_dynamic_banking:
                # Never let routine FDIC premium assessment alone push a bank below 6.5% CAR (avoids FDIC self-bailout loop)
                rwa_assess = max(1_00, self.ledger.get(b, "loans") + int(0.50 * self.ledger.get(b, "mortgages")))
                safe_eq_floor = max(int(0.065 * rwa_assess), int(round(3_000_00 * self._bank_floor_scale())))
                assess_q = min(assess_q, max(0, cur_eq_assess - safe_eq_floor))
            if assess_q > 0 and cur_eq_assess > assess_q:
                self._settle_reserves(b, assess_q)
                if self.monetary_regime == "gold_standard":
                    assess_q = min(assess_q, max(0, self.ledger.get(b, "reserves")))
                if assess_q > 0:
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
            # NOTE: Do NOT reset c.last_gross_cents here! Late-quarter Steps 7-8 income (housing rent,
            # direct HH services, direct R&D pay, corporate bond coupons & corporate dividends) rolls cleanly
            # into Step 6 taxation; c.last_gross_cents is reset immediately after Step 6 tax collection!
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

        for b in list(self.banks):
            fdic_bailout_cents += self._resolve_bank_if_failed(b)

        # Commercial banks repay Fed discount-window borrowing first, then allocate excess reserves
        b_fl_scale_1 = self._bank_floor_scale()
        for b in list(self.banks):
            fed_owe_b = -self.ledger.get(b, "fed_borrowing")
            if fed_owe_b > 0:
                dep_liab_dw = max(0, -self.ledger.get(b, "deposit_liab"))
                rrr_dw = getattr(self, "reserve_req_rate", 0.10)
                dw_floor_ratio = max(0.12, min(1.0, rrr_dw + 0.02))
                dw_floor_b = max(int(round(100_000_00 * b_fl_scale_1)), int(round(dep_liab_dw * dw_floor_ratio)))
                ex_res_b = max(0, self.ledger.get(b, "reserves") - dw_floor_b)
                repay_dw = min(fed_owe_b, ex_res_b)
                if repay_dw > 0:
                    self.ledger.post([
                        (b, "reserves", -repay_dw), ("Fed", "reserve_liab", +repay_dw),
                        ("Fed", "discount_loans", -repay_dw), (b, "fed_borrowing", +repay_dw),
                    ])

        # Under Gold Standard: net bilateral/multilateral clearinghouse IOUs, charge discount/clearinghouse interest & enforce recall
        if self.monetary_regime == "gold_standard":
            if (not self.enable_dynamic_banking) and len(self.banks) == 2:
                b0_g, b1_g = self.banks[0], self.banks[1]
                ib_a = max(0, self.ledger.get(b0_g, "ib_asset"))
                ib_b = max(0, self.ledger.get(b1_g, "ib_asset"))
                ib_net = min(ib_a, ib_b)
                if ib_net > 0:
                    self.ledger.post([
                        (b0_g, "ib_asset", -ib_net), (b1_g, "ib_liab", +ib_net),
                        (b1_g, "ib_asset", -ib_net), (b0_g, "ib_liab", +ib_net),
                    ])
            else:
                for b_net in self.banks:
                    ib_self_net = min(
                        max(0, self.ledger.get(b_net, "ib_asset")),
                        max(0, -self.ledger.get(b_net, "ib_liab")),
                    )
                    if ib_self_net > 0:
                        self.ledger.post([
                            (b_net, "ib_asset", -ib_self_net),
                            (b_net, "ib_liab", +ib_self_net),
                        ])
            r_ib_q = (self.policy_rate + 0.015) / 4.0
            r_dw_q = (self.policy_rate + 0.010) / 4.0
            below_gold_cover = self._gold_cover_actual_ratio() < (self.gold_cover_pct / 100.0)
            for b in list(self.banks):
                ib_owe = -self.ledger.get(b, "ib_liab")
                if ib_owe > 0:
                    if (not self.enable_dynamic_banking) and len(self.banks) == 2:
                        other_b = self.banks[1] if b == self.banks[0] else self.banks[0]
                        if self._bank_car(b) > 0.035 and self.bank_receivership_qtrs.get(b, 0) == 0:
                            ib_int = int(round(ib_owe * min(0.06, r_ib_q)))
                            if ib_int > 0:
                                self.ledger.post([
                                    (b, "ib_liab", -ib_int), (other_b, "ib_asset", +ib_int),
                                    (b, "bank_equity", +ib_int), (other_b, "bank_equity", -ib_int),
                                ])
                                self.bank_q_losses_cents[b] = self.bank_q_losses_cents.get(b, 0) + ib_int
                                ib_owe += ib_int
                        dep_liab_ib = max(0, -self.ledger.get(b, "deposit_liab"))
                        rrr_ib = getattr(self, "reserve_req_rate", 0.10)
                        ib_floor = max(int(round(80_000_00 * b_fl_scale_1)), int(round(dep_liab_ib * max(0.12, min(1.0, rrr_ib + 0.02)))))
                        repay_ib = min(ib_owe, max(0, self.ledger.get(b, "reserves") - ib_floor))
                        if repay_ib > 0:
                            self.ledger.post([
                                (b, "reserves", -repay_ib), (other_b, "reserves", +repay_ib),
                                (other_b, "ib_asset", -repay_ib), (b, "ib_liab", +repay_ib),
                            ])
                    else:
                        ib_creds = [
                            (cb, self.ledger.get(cb, "ib_asset"))
                            for cb in self.banks
                            if cb != b and self.ledger.get(cb, "ib_asset") > 0
                        ]
                        if ib_creds and self._bank_car(b) > 0.035 and self.bank_receivership_qtrs.get(b, 0) == 0:
                            ib_int = int(round(ib_owe * min(0.06, r_ib_q)))
                            if ib_int > 0:
                                sh_i = self._pro_rata_shares(ib_int, [(cb, float(a)) for cb, a in ib_creds])
                                legs_i: List[Tuple[str, str, int]] = [(b, "ib_liab", -ib_int), (b, "bank_equity", +ib_int)]
                                for cb, a_i in sh_i:
                                    legs_i.extend([(cb, "ib_asset", +a_i), (cb, "bank_equity", -a_i)])
                                self.ledger.post(legs_i)
                                self.bank_q_losses_cents[b] = self.bank_q_losses_cents.get(b, 0) + ib_int
                                ib_owe += ib_int
                        ib_creds_rep = [
                            (cb, self.ledger.get(cb, "ib_asset"))
                            for cb in self.banks
                            if cb != b and self.ledger.get(cb, "ib_asset") > 0
                        ]
                        dep_liab_ib = max(0, -self.ledger.get(b, "deposit_liab"))
                        rrr_ib = getattr(self, "reserve_req_rate", 0.10)
                        ib_floor = max(int(round(80_000_00 * b_fl_scale_1)), int(round(dep_liab_ib * max(0.12, min(1.0, rrr_ib + 0.02)))))
                        tot_cred_a = sum(a for _, a in ib_creds_rep)
                        repay_ib = min(ib_owe, tot_cred_a, max(0, self.ledger.get(b, "reserves") - ib_floor))
                        if repay_ib > 0 and ib_creds_rep:
                            sh_r = self._pro_rata_shares(
                                repay_ib, [(cb, float(a)) for cb, a in ib_creds_rep], caps=dict(ib_creds_rep)
                            )
                            legs_r: List[Tuple[str, str, int]] = [(b, "reserves", -repay_ib), (b, "ib_liab", +repay_ib)]
                            for cb, a_r in sh_r:
                                legs_r.extend([(cb, "reserves", +a_r), (cb, "ib_asset", -a_r)])
                            self.ledger.post(legs_r)
                fed_owe_g = -self.ledger.get(b, "fed_borrowing")
                if fed_owe_g > 0:
                    dw_int = min(max(0, self.ledger.get(b, "reserves")), int(round(fed_owe_g * r_dw_q)))
                    if dw_int > 0:
                        self.ledger.post([
                            (b, "reserves", -dw_int), ("Fed", "reserve_liab", +dw_int),
                            ("Treasury", "tsa_fed", +dw_int), ("Fed", "tsa_liab", -dw_int),
                            (b, "bank_equity", +dw_int), ("Shareholders", "bank_equity_asset", -dw_int),
                        ])
                        self.bank_q_losses_cents[b] = self.bank_q_losses_cents.get(b, 0) + dw_int
                    if below_gold_cover:
                        dep_liab_g = max(0, -self.ledger.get(b, "deposit_liab"))
                        rrr_g = getattr(self, "reserve_req_rate", 0.10)
                        tight_floor = max(int(round(40_000_00 * b_fl_scale_1)), int(round(dep_liab_g * rrr_g)))
                        recall_dw = min(fed_owe_g, max(0, self.ledger.get(b, "reserves") - tight_floor))
                        if recall_dw > 0:
                            self.ledger.post([
                                (b, "reserves", -recall_dw), ("Fed", "reserve_liab", +recall_dw),
                                ("Fed", "discount_loans", -recall_dw), (b, "fed_borrowing", +recall_dw),
                            ])
                fdic_bailout_cents += self._resolve_bank_if_failed(b)

        if not self.market_clearing_treasury:
            # When pay_ior=True, only deploy excess reserves into Fed T-bills if spot yield > r_ior + 20bp
            if (not self.pay_ior) or (r_tbill_spot_ann > r_ior_ann + 0.002):
                for b in list(self.banks):
                    if self.ledger.get(b, "fed_borrowing") != 0:
                        continue
                    dep_liab_b = max(0, -self.ledger.get(b, "deposit_liab"))
                    rrr_b = getattr(self, "reserve_req_rate", 0.10)
                    floor_ratio_b = max(0.14, max(rrr_b, min(0.98, 1.15 * rrr_b)))
                    res_floor_b = max(int(round(120_000_00 * b_fl_scale_1)), int(round(dep_liab_b * floor_ratio_b)))
                    have_res_b = self.ledger.get(b, "reserves")
                    fed_tb_avail = self.ledger.get("Fed", "tbills")
                    if have_res_b > res_floor_b and fed_tb_avail > int(round(50_000_00 * self.town_scale)):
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

        # v6.1 Bank Solvency Disclosure, Quarterly Bank Audits & Early Prompt Corrective Action (PCA)
        if not self.enable_realistic_visibility:
            for b in self.banks:
                self.bank_reported_car[b] = self._bank_car(b)
                self._bank_pca_active[b] = False
                self._bank_pca_qtrs[b] = 0
            self.last_bank_car_report_rmse_pp = 0.0
            self.last_bank_pca_interventions = 0
        else:
            alive_adults_s1 = [c for c in self.citizens.values() if c.alive and not c.retired]
            target_audit_s1 = max(3, int(round(1.5 * len(self.banks)))) if self.enable_bank_audits else 0
            cur_audit_s1 = (
                sum(
                    1 for c in alive_adults_s1
                    if c.employed_at == "GOV_AUDIT" and c.apprentice_in is None and c.health >= 0.45
                )
                if target_audit_s1 > 0
                else 0
            )
            audit_cov_s1 = min(1.0, cur_audit_s1 / max(1.0, float(target_audit_s1))) if target_audit_s1 > 0 else 0.0
            if self.enable_bank_audits and audit_cov_s1 >= 0.25:
                sigma_a = 0.004 + 0.011 * (1.0 - audit_cov_s1)
                for b in self.banks:
                    act_car_b = max(0.0, self._bank_car(b))
                    wd_bias = (0.006 * (1.0 - audit_cov_s1)) if act_car_b < 0.09 else 0.0
                    rep_c = max(0.0, act_car_b + wd_bias + self.rng.gauss(0.0, sigma_a))
                    self.bank_reported_car[b] = rep_c
                    self.bank_last_report_q[b] = self.quarter
                    if audit_cov_s1 >= 0.50:
                        act_lev_b = max(0.0, self._bank_leverage_ratio(b))
                        aud_lev_b = max(0.0, act_lev_b + self.rng.gauss(0.0, 0.5 * sigma_a))
                        if rep_c < 0.065 or aud_lev_b < 0.038:
                            self._bank_pca_qtrs[b] = max(self._bank_pca_qtrs.get(b, 0), 4)
                        elif self._bank_pca_qtrs.get(b, 0) > 0:
                            if rep_c >= 0.095 and aud_lev_b >= 0.048:
                                self._bank_pca_qtrs[b] = 0
                            else:
                                self._bank_pca_qtrs[b] -= 1
                        in_pca = self._bank_pca_qtrs.get(b, 0) > 0
                        self._bank_pca_active[b] = in_pca
                        if in_pca:
                            self.last_bank_pca_interventions += 1
                    else:
                        self._bank_pca_active[b] = False
                        self._bank_pca_qtrs[b] = 0
            else:
                for b in self.banks:
                    self._bank_pca_active[b] = False
                    self._bank_pca_qtrs[b] = 0
                    if (self.quarter - self.bank_last_report_q.get(b, 0)) >= 4:
                        act_car_b = max(0.0, self._bank_car(b))
                        wd_bias = 0.006 if act_car_b < 0.09 else 0.0
                        self.bank_reported_car[b] = max(0.0, act_car_b + wd_bias + self.rng.gauss(0.0, 0.015))
                        self.bank_last_report_q[b] = self.quarter
            sq_car_errs = [
                ((self.bank_reported_car.get(b, max(0.0, self._bank_car(b))) - max(0.0, self._bank_car(b))) * 100.0) ** 2
                for b in self.banks
            ]
            self.last_bank_car_report_rmse_pp = math.sqrt(sum(sq_car_errs) / max(1, len(sq_car_errs)))

        # Commercial banks distribute excess equity above target Basel CAR pro-rata by equity_shares
        # (strictly banned while in FDIC receivership, under PCA, while system-wide FDIC deficit remains unpaid, or for new entrants <8q old!)
        total_bank_div_cents = 0
        eq_holders_now = [c for c in self.citizens.values() if c.alive and c.equity_shares > 0.0]
        for b in list(self.banks):
            if self.bank_receivership_qtrs.get(b, 0) > 0 or self.fdic_deficit_cents > 0 or self._bank_pca_active.get(b, False):
                continue
            if self.enable_dynamic_banking and self.bank_age_qtrs.get(b, 12) < 8:
                continue
            risk_assets_b = max(
                1_00,
                self.ledger.get(b, "loans") + int(0.50 * self.ledger.get(b, "mortgages")),
            )
            cur_eq_b = max(0, -self.ledger.get(b, "bank_equity"))
            loss_buf_ratio = min(0.035, 2.5 * self.bank_loss_ema.get(b, 0.0025))
            min_div_eq = int(round(6_000_00 * b_fl_scale_1))
            dep_liab_b = max(0, -self.ledger.get(b, "deposit_liab"))
            lev_floor_b = int(self._era_bank_leverage_floor(b) * dep_liab_b) if self.enable_dynamic_banking else 0
            target_cap_eq = max(
                min_div_eq,
                int((self._era_bank_div_target_car(b) + loss_buf_ratio) * risk_assets_b),
                lev_floor_b,
            )
            if cur_eq_b > target_cap_eq and eq_holders_now:
                div_pool = int((cur_eq_b - target_cap_eq) * 0.45)
                if div_pool >= 100_00:
                    sh_div = self._pro_rata_shares(div_pool, [(c.hid, c.equity_shares) for c in eq_holders_now])
                    for hid_sh, amt_sh in sh_div:
                        bo = self.citizens[hid_sh]
                        if bo.bank == b:
                            self.ledger.post([
                                (b, "bank_equity", +amt_sh),
                                ("Shareholders", "bank_equity_asset", -amt_sh),
                                (b, "deposit_liab", -amt_sh),
                                (bo.hid, "deposit", +amt_sh),
                            ])
                        else:
                            self._settle_reserves(b, amt_sh)
                            self.ledger.post([
                                (b, "bank_equity", +amt_sh),
                                ("Shareholders", "bank_equity_asset", -amt_sh),
                                *self._post_interbank_reserve_legs(b, bo.bank, amt_sh),
                                (bo.bank, "deposit_liab", -amt_sh),
                                (bo.hid, "deposit", +amt_sh),
                            ])
                        bo.last_gross_cents += amt_sh
                        total_bank_div_cents += amt_sh
                        self._bank_div_paid_q[b] = self._bank_div_paid_q.get(b, 0) + amt_sh

        if self.enable_dynamic_banking and self._pa_exit_candidates:
            self._process_bank_pa_exits()

        # 2. Sector Switching (sell excess machinery to peer buyers — ZERO 60% machinery destruction!)
        stats_cov_pre = 0.0
        if self.enable_realistic_visibility and self.enable_mkt_stats_bureau:
            alive_ad_pre2 = [c for c in self.citizens.values() if c.alive and not c.retired]
            pop_scale_pre2 = max(0.75 * self.town_scale, len(alive_ad_pre2) / 830.0)
            target_stats_pre2 = max(4, int(round(6.0 * pop_scale_pre2)))
            cur_stats_pre2 = sum(
                1 for c in alive_ad_pre2
                if c.employed_at == "GOV_STATS" and c.apprentice_in is None and c.health >= 0.45
            )
            stats_cov_pre = min(1.0, cur_stats_pre2 / max(1.0, float(target_stats_pre2)))

        if not self.enable_realistic_visibility:
            sec_rois = {
                s: sum(f.expected_roi for f in self.firms.values() if f.sector == s)
                / max(1, sum(1 for f in self.firms.values() if f.sector == s))
                for s in SECTORS
            }
        else:
            sec_rois = {}
            roi_errs_s2: List[float] = []
            for s in SECTORS:
                sf_s2 = [f for f in self.firms.values() if f.sector == s]
                true_r = (sum(f.expected_roi for f in sf_s2) / float(len(sf_s2))) if sf_s2 else 0.0
                if not sf_s2:
                    sec_rois[s] = 0.0
                    continue
                if self.enable_mkt_stats_bureau and stats_cov_pre > 0.0:
                    k_eff = min(len(sf_s2), max(4, int(round(4 + (len(sf_s2) - 4) * stats_cov_pre))))
                    sigma_r = 0.005 + 0.020 * (1.0 - stats_cov_pre)
                else:
                    k_eff = min(4, len(sf_s2))
                    sigma_r = 0.025
                samp_s2 = sf_s2 if k_eff >= len(sf_s2) else self.rng.sample(sf_s2, k_eff)
                est_r = (sum(f.expected_roi for f in samp_s2) / float(len(samp_s2))) + self.rng.gauss(0.0, sigma_r)
                sec_rois[s] = est_r
                roi_errs_s2.append(abs(est_r - true_r) * 100.0)
            self.last_roi_signal_err_pp = sum(roi_errs_s2) / max(1, len(roi_errs_s2))
        best_sec = max(SECTORS, key=lambda s: sec_rois[s])
        best_sec_firms = [x.price_cents for x in self.firms.values() if x.sector == best_sec]
        best_sec_avg_p = (
            int(sum(best_sec_firms) / len(best_sec_firms))
            if best_sec_firms
            else SECTOR_INIT_PRICE_CENTS[best_sec]
        )
        p_mach_sw = min((f.price_cents for f in self.firms.values() if f.sector == "MACHINERY"), default=175_00)
        liquid_land_savers = [c for c in self.citizens.values() if c.alive and self.ledger.get(c.hid, "deposit") > 1_200_00]
        for f in self.firms.values():
            # Only unprofitable/struggling firms retool into a higher-ROI sector (healthy profitable firms stay & expand!)
            if (
                f.sector != best_sec
                and (f.expected_roi < 0.02 or f.illiquid_streak >= 1)
                and sec_rois[best_sec] > max(0.08, sec_rois[f.sector] + 0.08)
                and self.rng.random() < 0.06
            ):
                if sum(1 for x in self.firms.values() if x.sector == f.sector) > max(8, int(round(8 * self.town_scale))):
                    if f.land_owned > 0.0 and best_sec != "FOOD":
                        # Sell or transfer farm-owned parcels so cultivated land is strictly conserved
                        if liquid_land_savers:
                            ll_b = max(liquid_land_savers, key=lambda x: (x.land_parcels > 0, self.ledger.get(x.hid, "deposit")))
                            sale_p = min(
                                int(round(f.land_owned * self.land_price_cents * 0.85)),
                                max(0, self.ledger.get(ll_b.hid, "deposit") - 1_000_00) // 3,
                            )
                            if sale_p > 0:
                                self._transfer(ll_b.hid, ll_b.bank, f.fid, f.bank, sale_p)
                            ll_b.land_parcels += f.land_owned
                            ll_b.is_landlord = True
                            f.land_owned = 0.0
                        else:
                            peer_food = next((x for x in self.firms.values() if x.sector == "FOOD" and x.fid != f.fid), None)
                            if peer_food is not None:
                                peer_food.land_owned += f.land_owned
                                f.land_owned = 0.0
                            else:
                                continue

                    # Sell unneeded old-sector machinery (up to 60%) to expanding firms that need machinery; keep any unsold machinery
                    if f.machinery > 2.0:
                        sell_offer_m = f.machinery * 0.60
                        m_buyers = sorted(
                            [
                                pb for pb in self.firms.values()
                                if pb.fid != f.fid
                                and (pb.sector == f.sector or pb.expected_roi > 0.06)
                                and self.ledger.get(pb.fid, "deposit") > 2_000_00
                            ],
                            key=lambda pb: (pb.sector == f.sector, pb.expected_roi, self.ledger.get(pb.fid, "deposit")),
                            reverse=True,
                        )[:3]
                        unit_used_m = max(1, int(round(p_mach_sw * 0.85)))
                        for mb in m_buyers:
                            if sell_offer_m <= 0.1:
                                break
                            avail_mb = max(0, self.ledger.get(mb.fid, "deposit") - 1_500_00) // 3
                            q_sell = min(sell_offer_m, avail_mb / float(unit_used_m))
                            c_sell = int(round(q_sell * unit_used_m))
                            if c_sell > 0 and self._transfer(mb.fid, mb.bank, f.fid, f.bank, c_sell):
                                f.machinery = max(0.5, f.machinery - q_sell)
                                mb.machinery += q_sell
                                sell_offer_m -= q_sell

                    if f.sector == "FINANCE_BIZ" and f.grain_stock > 0.0:
                        self._liquidate_merchant_grain(f, p_food_est)

                    if f.sector == "FOOD" and best_sec != "FOOD" and f.livestock_head > 0.0:
                        peer_herd_buyers = sorted(
                            [x for x in self.firms.values() if x.sector == "FOOD" and x.fid != f.fid],
                            key=lambda x: self.ledger.get(x.fid, "deposit"),
                            reverse=True,
                        )
                        if peer_herd_buyers:
                            hb = peer_herd_buyers[0]
                            herd_pay = min(
                                int(round(f.livestock_head * p_food_est * 1.60)),
                                max(0, self.ledger.get(hb.fid, "deposit") - 1_500_00) // 3,
                            )
                            if herd_pay > 0:
                                self._transfer(hb.fid, hb.bank, f.fid, f.bank, herd_pay)
                            hb.livestock_head += f.livestock_head
                        f.livestock_head = 0.0

                    # Clean up any open multi-quarter grain futures referencing a sector-switching firm (exact $0.00 SFC!)
                    if self.open_futures:
                        rem_sw_fut: List[Dict[str, Any]] = []
                        sw_aff_farms: set[str] = set()
                        for fc_sw in self.open_futures:
                            if fc_sw["farm_fid"] == f.fid:
                                d_sw = self.firms.get(fc_sw["dealer_fid"])
                                adv_sw = min(int(fc_sw.get("advance_cents", 0)), max(0, self.ledger.get(f.fid, "deposit")))
                                if d_sw is not None and d_sw.fid != f.fid and adv_sw > 0:
                                    self._transfer(f.fid, f.bank, d_sw.fid, d_sw.bank, adv_sw)
                            elif fc_sw["dealer_fid"] == f.fid:
                                sw_aff_farms.add(fc_sw["farm_fid"])
                            else:
                                rem_sw_fut.append(fc_sw)
                        self.open_futures = rem_sw_fut
                        for af_sw in sw_aff_farms:
                            ff_sw = self.firms.get(af_sw)
                            if ff_sw is not None:
                                r_af = [x for x in rem_sw_fut if x["farm_fid"] == af_sw]
                                tq_af = sum(float(x.get("qty_u", 0.0)) for x in r_af)
                                if tq_af <= 1e-6:
                                    ff_sw.contracted_fwd_qty_u = 0.0
                                    ff_sw.contracted_fwd_price_cents = 0
                                else:
                                    ff_sw.contracted_fwd_qty_u = tq_af
                                    ff_sw.contracted_fwd_price_cents = max(
                                        1,
                                        int(round(sum(float(x["qty_u"]) * int(x["fwd_price_cents"]) for x in r_af) / tq_af)),
                                    )

                    for wid in f.workers:
                        self.citizens[wid].employed_at = None
                        self.citizens[wid].job_tenure_qtrs = 0
                    f.workers.clear()
                    f.switch_sector(best_sec, self.pub_intra_base, self.pub_cross_base, mkt_price_cents=best_sec_avg_p)
                    if best_sec == "FOOD":
                        if self.enable_v60_livestock:
                            f.livestock_head = 3.0
                        if self.enable_v60_heirloom:
                            f.heirloom_share = 0.18
                            f.heirloom_price_cents = max(1, int(round(1.9 * f.price_cents)))
                    f.stocked_out_last_q = False

        # 3. Multi-Sector Guild Apprenticeship & Self-Funded Retraining (Wages across ALL hiring sectors + R&D earnings!)
        for c in self.citizens.values():
            if str(c.employed_at).startswith("GOV"):
                if not (c.alive and not c.retired and c.apprentice_in is None and c.health >= 0.45):
                    c.employed_at, c.job_tenure_qtrs = None, 0

        alive_adults = [c for c in self.citizens.values() if c.alive and not c.retired]
        pop_scale = max(0.75 * self.town_scale, len(alive_adults) / 830.0)
        c_sc = 0.0 if not self.coupled_spending else max(0.0, float(getattr(self, "spending_coupling", 1.0)))
        if c_sc == 0.0:
            base_fisc = 1.0
        elif c_sc == 1.0:
            base_fisc = 0.72 + 0.28 * self.tax_mult
        else:
            base_fisc = max(0.10, 1.0 + c_sc * 0.28 * (self.tax_mult - 1.0))
        cur_edu_cnt = sum(1 for c in alive_adults if c.employed_at in ("GOV_EDU", "GOV"))
        if self.enable_smooth_fiscal_school:
            fisc_scale = max(0.05, base_fisc * getattr(self, "gov_spend_mult", 1.0))
            fisc_scale_eff = (
                max(0.05, fisc_scale * self.last_treasury_austerity_mult)
                if self.market_clearing_treasury
                else fisc_scale
            )
            n_kids_step3 = sum(len(c.dependents_qtrs) for c in self.citizens.values() if c.alive)
            t_per_kid_pre = cur_edu_cnt / max(20.0, float(n_kids_step3))
            school_quality_pre = 0.35 + 0.75 * (t_per_kid_pre / (t_per_kid_pre + 0.048))
        else:
            fisc_scale = max(0.35, min(1.85, base_fisc * getattr(self, "gov_spend_mult", 1.0)))
            fisc_scale_eff = (
                max(0.25, fisc_scale * self.last_treasury_austerity_mult)
                if self.market_clearing_treasury
                else fisc_scale
            )
            school_quality_pre = min(1.0, max(0.35, 0.85 * (cur_edu_cnt / max(10.0, 44.0 * pop_scale))))

        avg_unskilled_w = self._guild_weighted_wage("UNSKILLED")
        guild_prod_share: Dict[str, float] = {g: 1.0 for g in GUILDS}
        edu_quits = 0

        sampled_guild_firms: Dict[str, Tuple[List[FirmV5], int]] = {}
        if not self.enable_realistic_visibility:
            guild_mkt_wage: Dict[str, float] = {"UNSKILLED": avg_unskilled_w}
            for g in ("MEDICAL", "ENG", "TRADES", "WHITE_COLLAR"):
                guild_mkt_wage[g] = self._guild_weighted_wage(g)
        else:
            guild_mkt_wage = {}
            wage_errs_pct: List[float] = []
            for g in ("UNSKILLED", "MEDICAL", "ENG", "TRADES", "WHITE_COLLAR"):
                true_gw = avg_unskilled_w if g == "UNSKILLED" else self._guild_weighted_wage(g)
                g_secs_w = GUILD_SECTORS[g]
                g_firms_w = [f for f in self.firms.values() if f.sector in g_secs_w]
                if not g_firms_w:
                    guild_mkt_wage[g] = true_gw
                    sampled_guild_firms[g] = ([], 0)
                    continue
                if self.enable_mkt_stats_bureau and stats_cov_pre > 0.0:
                    k_eff_w = min(len(g_firms_w), max(4, int(round(4 + (len(g_firms_w) - 4) * stats_cov_pre))))
                    sigma_w = 0.01 + 0.03 * (1.0 - stats_cov_pre)
                else:
                    k_eff_w = min(4, len(g_firms_w))
                    sigma_w = 0.04
                samp_w = g_firms_w if k_eff_w >= len(g_firms_w) else self.rng.sample(g_firms_w, k_eff_w)
                sampled_guild_firms[g] = (samp_w, len(g_firms_w))
                num_w = 0.0
                den_w = 0.0
                for fw in samp_w:
                    if g == "UNSKILLED":
                        cnt_w = (
                            sum(1 for wid in fw.workers if self.citizens[wid].guild != "TRADES") + fw.open_vacancies_unskilled
                            if fw.sector == "CONSTRUCTION"
                            else len(fw.workers) + fw.open_vacancies
                        )
                        w_val = float(fw.unskilled_wage_cents)
                    else:
                        cnt_w = (
                            sum(1 for wid in fw.workers if self.citizens[wid].guild == "TRADES") + fw.open_vacancies
                            if fw.sector == "CONSTRUCTION"
                            else len(fw.workers) + fw.open_vacancies
                        )
                        w_val = float(fw.guild_wage_cents)
                    wt_w = 0.5 + float(cnt_w)
                    num_w += w_val * wt_w
                    den_w += wt_w
                base_gw = (num_w / den_w) if den_w > 0.0 else true_gw
                w_noise_mult = max(0.85, min(1.15, 1.0 + self.rng.gauss(0.0, sigma_w)))
                est_gw = max(100.0, base_gw * w_noise_mult)
                guild_mkt_wage[g] = est_gw
                wage_errs_pct.append(100.0 * abs(est_gw - true_gw) / max(1.0, true_gw))
            self.last_wage_signal_err_pct = sum(wage_errs_pct) / max(1, len(wage_errs_pct))

        for g in ("MEDICAL", "ENG", "TRADES", "WHITE_COLLAR"):
            masters = [c for c in alive_adults if c.guild == g and c.health >= 0.45]
            if not masters:
                continue
            g_secs = GUILD_SECTORS[g]
            employed_in_g = [
                m for m in masters
                if m.employed_at in self.firms and self.firms[m.employed_at].sector in g_secs
            ]
            avg_gw = guild_mkt_wage[g]
            in_guild_emp_rate = len(employed_in_g) / max(1, len(masters))
            # Include expected per-employed-specialist R&D earnings weighted by probability of in-guild employment
            rd_per_emp_g = prev_rd_earnings_by_guild.get(g, 0) / max(1.0, float(len(employed_in_g) or len(masters)))
            exp_guild_inc = in_guild_emp_rate * (avg_gw + rd_per_emp_g)
            prem = exp_guild_inc / max(1.0, guild_mkt_wage["UNSKILLED"])
            req_q = 8 if g in ("MEDICAL", "ENG") else 4
            # Multi-sector unfilled vacancies across ALL sectors hiring guild `g` (zero-lag local K-firm sampling when realistic_visibility=True)
            if not self.enable_realistic_visibility:
                sec_vac_g = sum(
                    (f.open_vacancies if f.sector != "CONSTRUCTION" or g == "TRADES" else 0)
                    for f in self.firms.values()
                    if f.sector in g_secs
                )
            else:
                samp_vg, n_sec_firms_vg = sampled_guild_firms.get(g, ([], 0))
                if samp_vg and n_sec_firms_vg > 0:
                    sample_vac = sum(
                        (f.open_vacancies if f.sector != "CONSTRUCTION" or g == "TRADES" else 0)
                        for f in samp_vg
                    )
                    sec_vac_g = sample_vac * (n_sec_firms_vg / float(len(samp_vg)))
                    if self.enable_mkt_stats_bureau and stats_cov_pre > 0.0:
                        sec_vac_g = max(
                            0.0,
                            sec_vac_g * max(0.90, min(1.10, 1.0 + self.rng.gauss(0.0, 0.02 + 0.04 * (1.0 - stats_cov_pre)))),
                        )
                else:
                    sec_vac_g = 0.0
            vac_pull = min(0.16, 0.20 * (sec_vac_g / max(1.0, float(len(employed_in_g) or 1))))
            teach_frac = min(0.32, max(0.03, 0.12 * max(0.0, prem - 1.20) + vac_pull)) if prem > 1.20 else 0.03
            # Only employed in-guild practitioners can supervise new apprentices
            n_supervisors = max(1, len(employed_in_g))
            slots = int(n_supervisors * (teach_frac / 0.25) * (0.85 + 0.30 * school_quality_pre))

            apps = [c for c in alive_adults if c.apprentice_in == g]
            # Only enroll new apprentices if guild is not oversupplied (or has active unfilled vacancies)
            if len(apps) < slots and prem >= 1.22 and (in_guild_emp_rate >= 0.78 or sec_vac_g > 0):
                eligible: List[CitizenV5] = []
                for c in alive_adults:
                    if c.guild != "UNSKILLED" or c.apprentice_in is not None:
                        continue
                    if not (72 <= c.age_qtrs <= 148 and c.literacy >= 0.60 and c.health >= 0.50):
                        continue
                    burn_est = (
                        int(0.65 * natural_wage_est)
                        if getattr(c, "living_with_parent_id", None)
                        else natural_wage_est
                    )
                    fin_runway_c = self.ledger.get(c.hid, "deposit") + self.ledger.get(c.hid, "tbills")
                    runway = fin_runway_c / max(100, burn_est)
                    if c.employed_at is None and runway >= 0.45 * req_q:
                        eligible.append(c)
                    elif c.employed_at in self.firms:
                        cur_w = max(100, self._worker_current_wage(c))
                        min_edu_gain = 0.35 + (1.10 / (1.0 + 0.40 * runway))
                        if runway >= 0.65 * req_q and (exp_guild_inc - cur_w) / cur_w >= min_edu_gain:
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
            guild_prod_share[g] = max(0.70, 1.0 - (len(supervised) * 0.25) / n_supervisors)

        # 4. Labor Market: Return- & Wage-Sensitive CES Leisure, Functional Public Services & Order-Driven Physical-Capacity Hiring
        voluntary_quits, poached_switches = 0, 0
        leisure_reducers = 0
        r_dep_now, r_tbill_now, r_corp_net_now, best_nom_return, best_real_return = self._best_financial_returns()
        leisure_return_mult = math.exp(max(-50.0, min(50.0, -2.5 * best_real_return)))

        eng_tech_frontier_l = (
            1.0
            + 0.50 * (self.intra_frontier["MACHINERY"] + self.intra_frontier["LUXURY"])
            + 0.25 * (self.pub_cross_base["MACHINERY"] + self.pub_cross_base["LUXURY"])
        )
        for c in alive_adults:
            c.work_hours_frac = 1.0
            if c.apprentice_in is not None or c.housing_stock < 0.90:
                continue
            cur_mort = -self.ledger.get(c.hid, "mortgage_liab")
            if cur_mort > int(0.35 * c.housing_stock * self.house_price_cents):
                continue
            fam_eq_l = 1.0 + 0.45 * len(c.dependents_qtrs)
            goods_sat = min(1.0, c.luxury_goods_stock / max(0.5, 5.5 * fam_eq_l * (eng_tech_frontier_l ** 1.10)))
            house_sat = min(1.0, max(0.0, (c.housing_stock - fam_eq_l) / 1.5))
            fin_liq_l = (
                self.ledger.get(c.hid, "deposit")
                + self.ledger.get(c.hid, "tbills")
                + self.ledger.get(c.hid, "corp_bonds")
            )
            runway_q = fin_liq_l / max(100.0, float(natural_wage_est))
            if goods_sat > 0.40 and runway_q > 3.2:
                w_full = int(
                    self._worker_current_wage(c)
                    if c.employed_at in self.firms
                    else guild_mkt_wage.get(c.guild, avg_unskilled_w)
                )
                w_full = max(100_00, w_full)
                net_full = w_full - self.progressive_tax(w_full, self.tax_mult, natural_wage_est, self.tax_progressivity)
                net_half = (w_full // 2) - self.progressive_tax(w_full // 2, self.tax_mult, natural_wage_est, self.tax_progressivity)
                marg_net_w = max(50_00, 2 * (net_full - net_half))
                real_net_w_ratio = marg_net_w / max(100.0, float(natural_wage_est))
                sat_idx = 0.65 * goods_sat + 0.35 * house_sat
                income_pull = 0.36 * max(0.0, sat_idx - 0.38) + 0.014 * max(0.0, runway_q - 3.2)
                # Unclamped CES substitution (sigma_L = 1.45) + return-on-savings pull (higher real return -> work & save more)
                wage_sub_mult = (max(1e-4, real_net_w_ratio) ** -0.45) * leisure_return_mult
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
                ) or (self.enable_speculator_banks and w.repayment_track == "repayment_unintended"):
                    w.employed_at, w.job_tenure_qtrs = None, 0
                    continue
                cur_w = max(100, self._worker_current_wage(w))
                mkt_w = guild_mkt_wage.get(w.guild, avg_unskilled_w)
                dep_c = self.ledger.get(wid, "deposit") + self.ledger.get(wid, "tbills")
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

        if self.enable_speculator_banks:
            for c_qu in alive_adults:
                if c_qu.repayment_track == "repayment_unintended" and c_qu.employed_at is not None:
                    c_qu.employed_at, c_qu.job_tenure_qtrs = None, 0

        police_incumbents = [
            c for c in alive_adults
            if c.employed_at == "GOV_POLICE" and c.apprentice_in is None and c.health >= 0.45
        ]
        edu_incumbents = [
            c for c in alive_adults
            if c.employed_at == "GOV_EDU" and c.apprentice_in is None and c.health >= 0.45
        ]
        audit_incumbents = [
            c for c in alive_adults
            if c.employed_at == "GOV_AUDIT" and c.apprentice_in is None and c.health >= 0.45
        ]
        stats_incumbents = [
            c for c in alive_adults
            if c.employed_at == "GOV_STATS" and c.apprentice_in is None and c.health >= 0.45
        ]
        unemp_pool = [
            c for c in alive_adults
            if c.employed_at is None
            and c.apprentice_in is None
            and c.health >= 0.45
            and not (self.enable_speculator_banks and c.repayment_track == "repayment_unintended")
        ]
        self.rng.shuffle(unemp_pool)

        if self.enable_smooth_fiscal_school:
            target_police = max(1, int(round(30 * pop_scale * fisc_scale_eff)))
            target_edu = max(1, int(round(44 * pop_scale * fisc_scale_eff)))
        else:
            target_police = max(8, int(round(30 * pop_scale * fisc_scale_eff)))
            target_edu = max(10, int(round(44 * pop_scale * fisc_scale_eff)))
        target_audit = max(3, int(round(1.5 * len(self.banks)))) if self.enable_bank_audits else 0
        target_stats = max(4, int(round(6.0 * pop_scale))) if self.enable_mkt_stats_bureau else 0

        while len(police_incumbents) > target_police:
            laid_off_p = police_incumbents.pop()
            laid_off_p.employed_at, laid_off_p.job_tenure_qtrs = None, 0
            unemp_pool.append(laid_off_p)
        while len(edu_incumbents) > target_edu:
            laid_off_e = edu_incumbents.pop()
            laid_off_e.employed_at, laid_off_e.job_tenure_qtrs = None, 0
            unemp_pool.append(laid_off_e)
        while len(audit_incumbents) > target_audit:
            laid_off_a = audit_incumbents.pop()
            laid_off_a.employed_at, laid_off_a.job_tenure_qtrs = None, 0
            unemp_pool.append(laid_off_a)
        while len(stats_incumbents) > target_stats:
            laid_off_s = stats_incumbents.pop()
            laid_off_s.employed_at, laid_off_s.job_tenure_qtrs = None, 0
            unemp_pool.append(laid_off_s)

        def _pop_gov_eligible() -> Optional[CitizenV5]:
            if not self.enable_criminal_record:
                return unemp_pool.pop() if unemp_pool else None
            for idx_ge in range(len(unemp_pool) - 1, -1, -1):
                if self._crim_eff(unemp_pool[idx_ge]) < 0.30:
                    return unemp_pool.pop(idx_ge)
            return None

        while len(police_incumbents) < target_police and unemp_pool:
            hire = _pop_gov_eligible()
            if hire is None:
                break
            hire.employed_at, hire.job_tenure_qtrs = "GOV_POLICE", 0
            police_incumbents.append(hire)
        while len(edu_incumbents) < target_edu and unemp_pool:
            hire = _pop_gov_eligible()
            if hire is None:
                break
            hire.employed_at, hire.job_tenure_qtrs = "GOV_EDU", 0
            edu_incumbents.append(hire)
        while len(audit_incumbents) < target_audit and unemp_pool:
            hire = _pop_gov_eligible()
            if hire is None:
                break
            hire.employed_at, hire.job_tenure_qtrs = "GOV_AUDIT", 0
            audit_incumbents.append(hire)
        while len(stats_incumbents) < target_stats and unemp_pool:
            hire = _pop_gov_eligible()
            if hire is None:
                break
            hire.employed_at, hire.job_tenure_qtrs = "GOV_STATS", 0
            stats_incumbents.append(hire)

        planned_gov_payroll: List[Tuple[CitizenV5, int, str]] = []
        for c in police_incumbents:
            planned_gov_payroll.append((c, max(1, int(round(avg_unskilled_w * 1.20 * c.work_hours_frac))), "POLICE"))
        for c in edu_incumbents:
            planned_gov_payroll.append((c, max(1, int(round(avg_unskilled_w * 1.18 * c.work_hours_frac))), "EDU"))
        for c in audit_incumbents:
            planned_gov_payroll.append((c, max(1, int(round(avg_unskilled_w * 1.35 * c.work_hours_frac))), "AUDIT"))
        for c in stats_incumbents:
            planned_gov_payroll.append((c, max(1, int(round(avg_unskilled_w * 1.25 * c.work_hours_frac))), "STATS"))
        tot_gov_pay_plan = sum(w for _, w, _ in planned_gov_payroll)
        pay_scale_gov = 1.0
        if self.market_clearing_treasury and (not self.fed_backstop) and tot_gov_pay_plan > 0:
            self._ensure_treasury_tsa(tot_gov_pay_plan, mandatory=True)
            avail_gov_pay = max(0, self.ledger.get("Treasury", "tsa_fed"))
            if avail_gov_pay < tot_gov_pay_plan:
                pay_scale_gov = avail_gov_pay / float(tot_gov_pay_plan)
        for c, w_plan, g_role in planned_gov_payroll:
            w_eff = max(0, int(math.floor(w_plan * pay_scale_gov))) if pay_scale_gov < 1.0 else w_plan
            paid_gw = self._gov_pay(c.hid, c.bank, w_eff)
            c.last_gross_cents += paid_gw
            c.formal_wage_paid_q += paid_gw
            gov_outlays_cents += paid_gw
            gov_wages_q_cents += paid_gw
            if g_role == "AUDIT":
                self.last_gov_audit_payroll_cents += paid_gw
            elif g_role == "STATS":
                self.last_gov_stats_payroll_cents += paid_gw
            c.job_tenure_qtrs += 1
        stats_cov_now = min(1.0, len(stats_incumbents) / max(1.0, float(target_stats))) if target_stats > 0 else 0.0
        if self.enable_smooth_fiscal_school:
            n_kids_now_s4 = sum(len(c.dependents_qtrs) for c in self.citizens.values() if c.alive)
            t_per_kid_now = len(edu_incumbents) / max(20.0, float(n_kids_now_s4))
            school_quality_now = 0.35 + 0.75 * (t_per_kid_now / (t_per_kid_now + 0.048))
        else:
            school_quality_now = min(1.0, 0.85 * (len(edu_incumbents) / max(10.0, 44.0 * pop_scale)))
        self.last_school_quality = school_quality_now
        police_ratio_now = min(1.8, len(police_incumbents) / max(8.0, 30.0 * pop_scale))

        # Order-Driven Physical-Capacity Desired Labor (output = min(cap_l, cap_k); NO worker caps!)
        total_vacancies = 0
        target_guild_map: Dict[str, int] = {}
        target_unsk_map: Dict[str, int] = {}
        firm_var_unit_cost: Dict[str, float] = {}
        firm_cap_k_pre: Dict[str, float] = {}
        n_food_firms = max(1, sum(1 for x in self.firms.values() if x.sector == "FOOD"))
        tot_ll_land_est = sum(c.land_parcels for c in self.citizens.values() if c.alive and c.land_parcels > 0)
        leased_pf_est = tot_ll_land_est / n_food_firms
        avg_soil_est = self.average_soil_quality()
        infra_est = (self.public_infra / (1250.0 * self.town_scale)) ** 0.10
        p_en_est = min((f.price_cents for f in self.firms.values() if f.sector == "ENERGY"), default=32_00)
        p_raw_est = min((f.price_cents for f in self.firms.values() if f.sector == "RAW_MAT"), default=85_00)

        # 4A. Pre-Harvest Agricultural Grain Futures Contracting (v5.8 Stage 1 OR Deep Multi-Quarter Uncapped Futures!)
        deep_fut_on = bool(getattr(self, "enable_grain_futures", True) and getattr(self, "enable_deep_futures", False))
        for f_rst in self.firms.values():
            f_rst.contracted_fwd_price_cents = 0
            f_rst.contracted_fwd_qty_u = 0.0
        if deep_fut_on:
            fut_dealers = [
                f_d for f_d in self.firms.values()
                if f_d.sector == "FINANCE_BIZ" and f_d.illiquid_streak == 0
            ]
            fut_farms = [
                f_a for f_a in self.firms.values()
                if f_a.sector == "FOOD" and f_a.illiquid_streak == 0
            ]
            # Seed farm forward-book tallies and dealer collateral/commitments from existing multi-quarter open contracts
            farm_book_by_q: Dict[Tuple[str, int], float] = {}
            farm_book_tot: Dict[str, float] = {}
            farm_book_val: Dict[str, float] = {}
            dealer_adv_asset: Dict[str, int] = {}
            dealer_open_u: Dict[str, float] = {}
            open_fut_total_u = 0.0
            for fc_ex in self.open_futures:
                q_ex = float(fc_ex.get("qty_u", 0.0))
                p_ex = max(1, int(fc_ex.get("fwd_price_cents", 1)))
                mq_ex = int(fc_ex.get("matures_q", self.quarter))
                ff_id = fc_ex["farm_fid"]
                df_id = fc_ex["dealer_fid"]
                farm_book_by_q[(ff_id, mq_ex)] = farm_book_by_q.get((ff_id, mq_ex), 0.0) + q_ex
                farm_book_tot[ff_id] = farm_book_tot.get(ff_id, 0.0) + q_ex
                farm_book_val[ff_id] = farm_book_val.get(ff_id, 0.0) + q_ex * p_ex
                dealer_adv_asset[df_id] = dealer_adv_asset.get(df_id, 0) + max(0, int(fc_ex.get("advance_cents", 0)))
                dealer_open_u[df_id] = dealer_open_u.get(df_id, 0.0) + q_ex
                open_fut_total_u += q_ex

            if fut_dealers and fut_farms:
                town_sub_pre = sum(
                    0.78 * (1.0 + 0.45 * len(c_s.dependents_qtrs))
                    for c_s in self.citizens.values()
                    if c_s.alive
                )
                tot_farm_staple_pre = sum(f_a.food_staple_inv for f_a in fut_farms)
                tot_farm_inv_pre = sum(f_a.inventory for f_a in fut_farms)
                tot_merch_grain_pre = sum(f_d.grain_stock for f_d in fut_dealers)
                tot_grain_pre = tot_farm_staple_pre + tot_merch_grain_pre
                target_grain_buf = max(1.0, 3.0 * town_sub_pre)

                mean_farm_p = int(round(sum(f_a.price_cents for f_a in fut_farms) / float(len(fut_farms))))
                p_food_ref = max(1, int(round(0.50 * p_food_est + 0.50 * mean_farm_p)))
                infl_q_fut = max(-0.04, min(0.15, self.expected_infl / 4.0))

                cur_rfp_4a = p_food_ref / max(1.0, float(avg_unskilled_w))
                bench_rfp_4a = (
                    sum(self.real_food_price_hist) / len(self.real_food_price_hist)
                    if self.real_food_price_hist
                    else cur_rfp_4a
                )
                rfp_stress = (
                    max(0.0, (cur_rfp_4a / max(1e-6, bench_rfp_4a)) - 1.02)
                    if len(self.real_food_price_hist) >= 3
                    else 0.0
                )
                phys_short_4a = max(
                    0.0,
                    (town_sub_pre - (tot_farm_inv_pre + tot_merch_grain_pre)) / max(1.0, town_sub_pre),
                )
                eff_grain_pre = tot_grain_pre + 0.60 * open_fut_total_u
                cover_gap = (target_grain_buf - eff_grain_pre) / target_grain_buf

                # True multi-quarter forward curve h in {0, 1, 2, 3} with UNCAPPED scarcity premium when cover < 3.0q!
                p_fut_by_h: Dict[int, int] = {}
                for h_q in (0, 1, 2, 3):
                    if cover_gap >= 0.0:
                        scarcity_sig = max(rfp_stress, phys_short_4a)
                        acute_prem = (1.80 * scarcity_sig + 2.50 * (scarcity_sig ** 2)) * (0.45 + 0.55 * cover_gap)
                        horizon_decay = 1.0 / (1.0 + 0.20 * h_q)
                        scarcity_prem_h = (0.12 * cover_gap + acute_prem) * horizon_decay
                    else:
                        scarcity_prem_h = max(-0.15, 0.12 * cover_gap)
                    p_fut_by_h[h_q] = max(
                        1,
                        int(round(p_food_ref * ((1.0 + infl_q_fut) ** (h_q + 1)) * (1.0 + scarcity_prem_h))),
                    )

                p_mach_4a = min((x.price_cents for x in self.firms.values() if x.sector == "MACHINERY"), default=175_00)
                p_struct_4a = max(1, int(round(p_con_est / 6.5)))

                # Dealer cash + collateralized 70%-LTV warehouse credit lines (subject to CAR & healthy equity!)
                dealer_cash_rem: Dict[str, int] = {}
                dealer_loan_rem: Dict[str, int] = {}
                dealer_qty_room: Dict[str, float] = {}
                per_dealer_max_u = max(0.50 * town_sub_pre, (3.40 * town_sub_pre) / max(1, len(fut_dealers)) * 1.45)
                agg_qty_cap_rem = max(0.0, 3.25 * town_sub_pre - (tot_merch_grain_pre + open_fut_total_u))

                for f_d in fut_dealers:
                    d_q_room = max(0.0, per_dealer_max_u - (f_d.grain_stock + dealer_open_u.get(f_d.fid, 0.0)))
                    if d_q_room < 0.25:
                        continue
                    d_buf = max(f_d.guild_wage_cents * 3, len(f_d.workers) * f_d.guild_wage_cents * 2)
                    d_dep = self.ledger.get(f_d.fid, "deposit")
                    d_fixed = int(round(f_d.structures * p_struct_4a + f_d.machinery * p_mach_4a))
                    d_grain_v = int(round(f_d.grain_stock * p_food_ref))
                    d_adv_v = dealer_adv_asset.get(f_d.fid, 0)
                    cur_debt_d = (-self.ledger.get(f_d.fid, "loan_liab")) + (-self.ledger.get(f_d.fid, "corp_bond_liab"))
                    r_loan_d = self._loan_rate(f_d.bank)
                    d_int_buf = int(round(cur_debt_d * (r_loan_d / 4.0) * 2.0))
                    d_ex_cash = max(0, int(round(0.65 * max(0, d_dep - d_buf - d_int_buf))))
                    d_eq = d_fixed + d_grain_v + d_adv_v + d_dep - cur_debt_d
                    min_car_d = self._bank_lending_car_floor(f_d.bank, 0.082, 0.092)
                    loan_room_d = 0
                    if (
                        d_eq > max(400_00, int(0.25 * (d_grain_v + d_adv_v)))
                        and self._bank_car(f_d.bank) > min_car_d
                    ):
                        # Up to 70% LTV against fixed plant + warehouse grain + prepaid forward claims (and new advance), bounded by 2.2x equity
                        collat_d = d_fixed + d_grain_v + d_adv_v
                        ltv_room = max(0, int(0.70 * (collat_d + d_ex_cash)) - cur_debt_d)
                        eq_room = max(0, int(2.20 * d_eq) - cur_debt_d)
                        loan_room_d = min(ltv_room, eq_room)
                    if d_ex_cash + loan_room_d >= max(1_00, int(round(0.40 * p_fut_by_h[0]))):
                        dealer_cash_rem[f_d.fid] = d_ex_cash
                        dealer_loan_rem[f_d.fid] = loan_room_d
                        dealer_qty_room[f_d.fid] = d_q_room

                ordered_dealers = sorted(
                    [f_d for f_d in fut_dealers if f_d.fid in dealer_cash_rem],
                    key=lambda x: (dealer_cash_rem[x.fid] + dealer_loan_rem[x.fid], x.fid),
                    reverse=True,
                )

                # Precompute each farm's quarterly planned staple harvest
                farm_plan_staple: Dict[str, float] = {}
                for f_a in fut_farms:
                    tfp_fa = self._firm_tfp_out(f_a, infra_est)
                    cap_k_fa = max(
                        0.05,
                        self._effective_capital(f_a, leased_pf_est, avg_soil_est) * SECTOR_CAPITAL_PROD["FOOD"] * tfp_fa,
                    )
                    plan_harv = min(cap_k_fa, max(f_a.expected_demand, 0.72 * cap_k_fa))
                    farm_plan_staple[f_a.fid] = 0.50 * plan_harv

                # Contract across maturities h in {0, 1, 2, 3} with 40% upfront cash advances!
                for h_q in (0, 1, 2, 3):
                    if agg_qty_cap_rem < 0.25 or not ordered_dealers:
                        break
                    mat_q = self.quarter + h_q
                    p_fut_h = p_fut_by_h[h_q]
                    adv_unit_h = max(1.0, 0.40 * p_fut_h)
                    farm_wants_h: List[Tuple[float, FirmV5, float]] = []
                    for f_a in fut_farms:
                        if p_fut_h < int(round(f_a.price_cents * 0.85)):
                            continue
                        already_q = farm_book_by_q.get((f_a.fid, mat_q), 0.0)
                        want_h = max(0.0, 0.60 * farm_plan_staple[f_a.fid] - already_q)
                        if want_h >= 0.25:
                            cash_cov = self.ledger.get(f_a.fid, "deposit") / max(100.0, want_h * p_fut_h)
                            farm_wants_h.append((cash_cov, f_a, want_h))
                    farm_wants_h.sort(key=lambda item: (item[0], item[1].fid))

                    for _, f_a, want_u in farm_wants_h:
                        if agg_qty_cap_rem < 0.15:
                            break
                        rem_u = min(want_u, agg_qty_cap_rem)
                        for f_d in ordered_dealers:
                            if rem_u < 0.10 or agg_qty_cap_rem < 0.10:
                                break
                            q_room_d = dealer_qty_room.get(f_d.fid, 0.0)
                            if q_room_d < 0.10:
                                continue
                            c_rem_d = dealer_cash_rem.get(f_d.fid, 0)
                            l_rem_d = dealer_loan_rem.get(f_d.fid, 0)
                            tot_bgt_d = c_rem_d + l_rem_d
                            if tot_bgt_d < int(adv_unit_h):
                                continue
                            q_c = min(rem_u, q_room_d, agg_qty_cap_rem, tot_bgt_d / adv_unit_h)
                            adv_c = int(round(0.40 * q_c * p_fut_h))
                            if q_c < 0.10 or adv_c < 1_00:
                                continue
                            need_loan_d = max(0, adv_c - c_rem_d)
                            if need_loan_d > 0:
                                min_car_d = self._bank_lending_car_floor(f_d.bank, 0.082, 0.092)
                                if self._bank_car(f_d.bank) <= min_car_d:
                                    dealer_loan_rem[f_d.fid] = 0
                                    continue
                                drawn_l = self._create_loan(f_d.bank, f_d.fid, min(need_loan_d, l_rem_d))
                                dealer_loan_rem[f_d.fid] = max(0, l_rem_d - drawn_l)
                                if c_rem_d + drawn_l < adv_c:
                                    # Scale contract cleanly to actually available funds
                                    avail_adv = c_rem_d + drawn_l
                                    q_c = min(q_c, avail_adv / adv_unit_h)
                                    adv_c = int(round(0.40 * q_c * p_fut_h))
                                    if q_c < 0.10 or adv_c < 1_00:
                                        dealer_cash_rem[f_d.fid] = c_rem_d + drawn_l
                                        continue
                                    used_cash = max(0, adv_c - drawn_l)
                                    dealer_cash_rem[f_d.fid] = max(0, c_rem_d - used_cash)
                                else:
                                    dealer_cash_rem[f_d.fid] = max(0, c_rem_d + drawn_l - adv_c)
                            else:
                                dealer_cash_rem[f_d.fid] = max(0, c_rem_d - adv_c)

                            if self._transfer(f_d.fid, f_d.bank, f_a.fid, f_a.bank, adv_c):
                                self.open_futures.append({
                                    "dealer_fid": f_d.fid,
                                    "farm_fid": f_a.fid,
                                    "qty_u": q_c,
                                    "fwd_price_cents": p_fut_h,
                                    "advance_cents": adv_c,
                                    "matures_q": mat_q,
                                })
                                dealer_qty_room[f_d.fid] = max(0.0, q_room_d - q_c)
                                agg_qty_cap_rem = max(0.0, agg_qty_cap_rem - q_c)
                                farm_book_by_q[(f_a.fid, mat_q)] = farm_book_by_q.get((f_a.fid, mat_q), 0.0) + q_c
                                farm_book_tot[f_a.fid] = farm_book_tot.get(f_a.fid, 0.0) + q_c
                                farm_book_val[f_a.fid] = farm_book_val.get(f_a.fid, 0.0) + q_c * p_fut_h
                                self.last_futures_contracts_cnt += 1
                                self.last_futures_qty_u += q_c
                                self.last_futures_adv_cents += adv_c
                                rem_u = max(0.0, rem_u - q_c)

            # Populate each farm's full multi-quarter forward book signal & town-wide weighted forward price
            tot_book_q_all = 0.0
            tot_book_val_all = 0.0
            for f_a_id, tq_fa in farm_book_tot.items():
                f_a_obj = self.firms.get(f_a_id)
                if f_a_obj is not None and tq_fa > 1e-6:
                    f_a_obj.contracted_fwd_qty_u = tq_fa
                    f_a_obj.contracted_fwd_price_cents = max(1, int(round(farm_book_val[f_a_id] / tq_fa)))
                    tot_book_q_all += tq_fa
                    tot_book_val_all += farm_book_val[f_a_id]
            if tot_book_q_all > 1e-6:
                self.last_futures_fwd_price_cents = max(1, int(round(tot_book_val_all / tot_book_q_all)))
        elif getattr(self, "enable_grain_futures", True):
            fut_dealers = [
                f_d for f_d in self.firms.values()
                if f_d.sector == "FINANCE_BIZ" and f_d.illiquid_streak == 0
            ]
            fut_farms = [
                f_a for f_a in self.firms.values()
                if f_a.sector == "FOOD" and f_a.illiquid_streak == 0
            ]
            if fut_dealers and fut_farms:
                town_sub_pre = sum(
                    0.78 * (1.0 + 0.45 * len(c_s.dependents_qtrs))
                    for c_s in self.citizens.values()
                    if c_s.alive
                )
                tot_grain_pre = (
                    sum(f_a.food_staple_inv for f_a in fut_farms)
                    + sum(f_d.grain_stock for f_d in fut_dealers)
                )
                target_grain_buf = max(1.0, 0.65 * town_sub_pre)
                tight_ratio = (target_grain_buf - tot_grain_pre) / target_grain_buf
                infl_q_fut = max(-0.04, min(0.15, self.expected_infl / 4.0))
                if tight_ratio >= 0.0:
                    tight_prem = min(0.32, 0.28 * tight_ratio)
                else:
                    tight_prem = max(-0.12, 0.10 * tight_ratio)
                mean_farm_p = int(round(sum(f_a.price_cents for f_a in fut_farms) / float(len(fut_farms))))
                p_food_ref = max(1, int(round(0.50 * p_food_est + 0.50 * mean_farm_p)))
                p_fut = max(1, int(round(p_food_ref * (1.0 + infl_q_fut + tight_prem))))

                # Dealer pre-harvest advance budgets (reserves half of excess cash for final harvest settlement!)
                dealer_adv_rem: Dict[str, int] = {}
                per_dealer_cap_u = 0.30 * town_sub_pre / max(1, len(fut_dealers))
                for f_d in fut_dealers:
                    d_buf = max(f_d.guild_wage_cents * 3, len(f_d.workers) * f_d.guild_wage_cents * 2)
                    d_ex = max(0, self.ledger.get(f_d.fid, "deposit") - d_buf)
                    adv_bgt = int(round(0.40 * d_ex))
                    if f_d.grain_stock > per_dealer_cap_u and tight_ratio < -0.35:
                        adv_bgt = adv_bgt // 2
                    if adv_bgt >= max(1_00, p_fut // 2):
                        dealer_adv_rem[f_d.fid] = adv_bgt

                ordered_dealers = sorted(
                    [f_d for f_d in fut_dealers if f_d.fid in dealer_adv_rem],
                    key=lambda x: (dealer_adv_rem[x.fid], x.fid),
                    reverse=True,
                )

                # Participating farms: lock in up to ~45% of planned staple harvest (0.50 * expected_output), liquidity-constrained first!
                farm_wants: List[Tuple[float, FirmV5, float]] = []
                for f_a in fut_farms:
                    if p_fut < int(round(f_a.price_cents * 0.85)):
                        continue
                    tfp_fa = self._firm_tfp_out(f_a, infra_est)
                    cap_k_fa = max(
                        0.05,
                        self._effective_capital(f_a, leased_pf_est, avg_soil_est) * SECTOR_CAPITAL_PROD["FOOD"] * tfp_fa,
                    )
                    plan_harv = min(cap_k_fa, max(f_a.expected_demand, 0.70 * cap_k_fa))
                    want_fwd_u = 0.45 * (0.50 * plan_harv)
                    if want_fwd_u >= 0.25:
                        cash_cov = self.ledger.get(f_a.fid, "deposit") / max(100.0, want_fwd_u * p_fut)
                        farm_wants.append((cash_cov, f_a, want_fwd_u))
                farm_wants.sort(key=lambda item: (item[0], item[1].fid))

                for _, f_a, want_u in farm_wants:
                    rem_u = want_u
                    for f_d in ordered_dealers:
                        if rem_u < 0.10:
                            break
                        rem_adv = dealer_adv_rem.get(f_d.fid, 0)
                        half_p = max(1.0, 0.50 * p_fut)
                        if rem_adv < int(half_p):
                            continue
                        q_c = min(rem_u, rem_adv / half_p)
                        adv_c = int(round(0.50 * q_c * p_fut))
                        if q_c >= 0.10 and adv_c >= 1_00 and self._transfer(f_d.fid, f_d.bank, f_a.fid, f_a.bank, adv_c):
                            self.open_futures.append({
                                "dealer_fid": f_d.fid,
                                "farm_fid": f_a.fid,
                                "qty_u": q_c,
                                "fwd_price_cents": p_fut,
                                "advance_cents": adv_c,
                                "matures_q": self.quarter,
                            })
                            dealer_adv_rem[f_d.fid] = max(0, rem_adv - adv_c)
                            f_a.contracted_fwd_qty_u += q_c
                            f_a.contracted_fwd_price_cents = p_fut
                            self.last_futures_contracts_cnt += 1
                            self.last_futures_qty_u += q_c
                            self.last_futures_adv_cents += adv_c
                            self.last_futures_fwd_price_cents = p_fut
                            rem_u = max(0.0, rem_u - q_c)

        for f in self.firms.values():
            r_loan = self._loan_rate(f.bank)
            tfp_out = self._firm_tfp_out(f, infra_est)
            eff_k = self._effective_capital(f, leased_pf_est, avg_soil_est)
            cap_k = max(0.05, eff_k * SECTOR_CAPITAL_PROD[f.sector] * tfp_out)
            firm_cap_k_pre[f.fid] = cap_k
            l_prod = SECTOR_LABOR_PROD[f.sector] * tfp_out

            inv_buf_frac = 0.12 if f.sector == "ENERGY" else (0.30 if f.sector == "CONSTRUCTION" else 0.35)
            order_need = max(0.0, f.expected_demand * (1.0 + inv_buf_frac) - f.inventory)
            if getattr(f, "stocked_out_last_q", False):
                order_need = max(order_need, f.expected_demand * 1.18)

            # Estimate marginal B2B variable cost per unit of output
            b2b_per_k = 0.0
            if f.sector not in ("RAW_MAT", "ENERGY"):
                b2b_per_k += 0.10 * f.machinery * p_en_est / max(0.5, cap_k)
            if f.sector in ("CONSTRUCTION", "MACHINERY"):
                b2b_per_k += 0.15 * f.machinery * p_raw_est / max(0.5, cap_k)
            elif f.sector in ("TEXTILES", "LUXURY"):
                b2b_per_k += 0.08 * f.machinery * p_raw_est / max(0.5, cap_k)

            if f.sector == "CONSTRUCTION":
                cost_tr = f.guild_wage_cents * (1.0 + r_loan / 4.0)
                cost_un = f.unskilled_wage_cents * (1.0 + r_loan / 4.0)
                # Cost-minimizing hybrid crew ratio for eff_l = tr^0.55 * un^0.45
                crew_ratio = (0.55 / 0.45) * (max(1.0, cost_un) / max(1.0, cost_tr))
                unit_crew_cost = cost_tr * (crew_ratio ** 0.45) + cost_un * (crew_ratio ** -0.55)
                var_u_cost = (unit_crew_cost / max(1e-6, l_prod)) + b2b_per_k
                firm_var_unit_cost[f.fid] = var_u_cost

                # Profitable firms with fat margins actively expand production to win market share!
                margin_pre = (f.price_cents - var_u_cost) / max(1.0, float(f.price_cents))
                if margin_pre > 0.18:
                    order_need = max(order_need, f.expected_demand * (1.0 + inv_buf_frac + 0.65 * (margin_pre - 0.18)) - f.inventory)
                plan_out = min(cap_k, max(0.0, order_need))
                if f.price_cents < var_u_cost * 0.88 and f.inventory > f.expected_demand * 0.40:
                    plan_out *= 0.50
                need_eff_l = plan_out / max(1e-6, l_prod)
                if need_eff_l > 0.05 and f.price_cents >= var_u_cost * 0.82:
                    tg = max(1, int(math.ceil(need_eff_l * (crew_ratio ** 0.45))))
                    tu = max(1, int(math.ceil(need_eff_l * (crew_ratio ** -0.55))))
                else:
                    tg, tu = 0, 0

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
                    leased_sh_est = leased_pf_est / max(1e-6, farm_p_est)
                    retain_est = max(0.50, 1.0 - 0.30 * leased_sh_est)
                else:
                    retain_est = 1.0
                var_u_cost = ((q_cost / max(1e-6, l_prod)) + b2b_per_k) / retain_est
                firm_var_unit_cost[f.fid] = var_u_cost

                eff_plan_p = float(f.price_cents)
                if (
                    f.sector == "FOOD"
                    and getattr(self, "enable_grain_futures", True)
                    and f.contracted_fwd_qty_u > 0.0
                    and f.contracted_fwd_price_cents > 0
                ):
                    if deep_fut_on:
                        due_now_u = sum(
                            float(fc_dn.get("qty_u", 0.0))
                            for fc_dn in self.open_futures
                            if fc_dn["farm_fid"] == f.fid and int(fc_dn.get("matures_q", 0)) == self.quarter
                        )
                        sh_fwd = min(0.65, f.contracted_fwd_qty_u / max(1.0, 2.0 * f.expected_demand))
                        eff_plan_p = (1.0 - sh_fwd) * float(f.price_cents) + sh_fwd * float(f.contracted_fwd_price_cents)
                        # Honor current-quarter maturing forward staple delivery on top of retail demand (harvest splits 50/50)
                        order_need = max(
                            order_need,
                            f.expected_demand * (1.0 + inv_buf_frac) + 0.65 * due_now_u - f.inventory,
                            2.0 * max(0.0, due_now_u - f.food_staple_inv),
                        )
                    else:
                        sh_fwd = min(0.50, f.contracted_fwd_qty_u / max(1.0, f.expected_demand))
                        eff_plan_p = (1.0 - sh_fwd) * float(f.price_cents) + sh_fwd * float(f.contracted_fwd_price_cents)
                        # Honor contracted forward staple delivery (harvest splits 50/50 staple/perishable)
                        order_need = max(order_need, 2.0 * max(0.0, f.contracted_fwd_qty_u - f.food_staple_inv))

                margin_pre = (eff_plan_p - var_u_cost) / max(1.0, eff_plan_p)
                if margin_pre > 0.18:
                    order_need = max(order_need, f.expected_demand * (1.0 + inv_buf_frac + 0.65 * (margin_pre - 0.18)) - f.inventory)
                if self.enable_v60_heirloom and f.sector == "FOOD" and f.heirloom_share > 0.0:
                    cap_k_main_4 = (1.0 - f.heirloom_share) * cap_k
                    plan_out = min(cap_k_main_4, max(0.0, order_need))
                    if eff_plan_p < var_u_cost * 0.88 and f.inventory > f.expected_demand * 0.40:
                        plan_out *= 0.50
                    need_eff_l = plan_out / max(1e-6, l_prod)
                    cap_k_h_4 = f.heirloom_share * eff_k * SECTOR_CAPITAL_PROD["FOOD"]
                    need_l_h_4 = cap_k_h_4 / max(1e-6, 0.50 * SECTOR_LABOR_PROD["FOOD"])
                    heir_p_4 = (
                        f.price_cents
                        if (f.heirloom_converted or f.heirloom_remediation_qtrs > 0)
                        else max(f.price_cents, f.heirloom_price_cents)
                    )
                    heir_var_u_4 = q_cost / max(1e-6, 0.50 * SECTOR_LABOR_PROD["FOOD"])
                    if (
                        f.heirloom_converted
                        or f.heirloom_remediation_qtrs > 0
                        or (f.heirloom_inv < max(3.5, 0.90 * cap_k_h_4) and heir_p_4 >= heir_var_u_4 * 0.80)
                    ):
                        need_eff_l += need_l_h_4
                else:
                    plan_out = min(cap_k, max(0.0, order_need))
                    if eff_plan_p < var_u_cost * 0.88 and f.inventory > f.expected_demand * 0.40:
                        plan_out *= 0.50
                    need_eff_l = plan_out / max(1e-6, l_prod)
                if need_eff_l > 0.05 and eff_plan_p >= var_u_cost * 0.82:
                    lt = max(1, int(math.ceil(need_eff_l)))
                else:
                    lt = 0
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
            rejected_main: List[CitizenV5] = []
            rejected_alt: Dict[str, List[CitizenV5]] = {}
            for _ in range(n_open):
                if self.ledger.get(firm.fid, "deposit") < (len(firm.workers) + 1) * w_offer:
                    unfilled += 1
                    continue
                hired: CitizenV5 | None = None
                if cands and self.rng.random() < v_prob:
                    cand_h = cands.pop()
                    if self.enable_criminal_record and cand_h.criminal_record > 0.0:
                        rej_p = min(0.88, 0.78 * self._crim_eff(cand_h))
                        if self.rng.random() < rej_p:
                            rejected_main.append(cand_h)
                        else:
                            hired = cand_h
                    else:
                        hired = cand_h
                elif tier_guild == "UNSKILLED":
                    # Long-unemployed guild workers (>=2q out of guild) accept unskilled fallback jobs over UI
                    for alt_g in ("TRADES", "WHITE_COLLAR", "ENG", "MEDICAL"):
                        alt_pool = pool_by_guild[alt_g]
                        idx_alt = next((i for i, x in enumerate(alt_pool) if x.qtrs_out_of_guild >= 2), None)
                        if idx_alt is not None and self.rng.random() < 0.55:
                            cand_a = alt_pool.pop(idx_alt)
                            if self.enable_criminal_record and cand_a.criminal_record > 0.0:
                                rej_pa = min(0.88, 0.78 * self._crim_eff(cand_a))
                                if self.rng.random() < rej_pa:
                                    rejected_alt.setdefault(alt_g, []).append(cand_a)
                                    break
                            hired = cand_a
                            break
                if hired is None and employed_by_guild[tier_guild]:
                    sample_n = min(5, len(employed_by_guild[tier_guild]))
                    for cand in self.rng.sample(employed_by_guild[tier_guild], sample_n):
                        if cand.employed_at is None or cand.employed_at == firm.fid:
                            continue
                        if self.enable_criminal_record and cand.criminal_record > 0.0:
                            if self.rng.random() < min(0.88, 0.78 * self._crim_eff(cand)):
                                continue
                        cur_w = max(100, self._worker_current_wage(cand))
                        eff_w_off = (
                            max(1, int(round(w_offer * cand.guild_proficiency)))
                            if (self.enable_gig_clearing and tier_guild != "UNSKILLED" and cand.guild == tier_guild)
                            else w_offer
                        )
                        req_gain = self._required_quit_gain(
                            self.ledger.get(cand.hid, "deposit") + self.ledger.get(cand.hid, "tbills"),
                            natural_wage_est,
                        )
                        if (eff_w_off - cur_w) / cur_w >= req_gain:
                            old_f = self.firms[cand.employed_at]
                            if cand.hid in old_f.workers:
                                old_f.workers.remove(cand.hid)
                            hired = cand
                            poached_switches += 1
                            break
                if hired is not None:
                    hired.employed_at, hired.job_tenure_qtrs = firm.fid, 0
                    firm.workers.append(hired.hid)
                    if self.enable_organic_dynamics and hired.guild in ("MEDICAL", "ENG", "TRADES", "WHITE_COLLAR"):
                        ck_sec = hired.carried_know_sec
                        ck_val = hired.carried_know_val
                        if ck_sec is not None and ck_val > firm.intra_know[firm.sector] + 1e-6:
                            if ck_sec == firm.sector:
                                firm.intra_know[firm.sector] += 0.18 * (ck_val - firm.intra_know[firm.sector])
                                self.last_job_switch_know_transfers += 1
                            elif hired.guild == "ENG":
                                firm.intra_know[firm.sector] += 0.06 * (ck_val - firm.intra_know[firm.sector])
                                self.last_job_switch_know_transfers += 1
                            if firm.intra_know[firm.sector] > self.intra_frontier[firm.sector]:
                                self.intra_frontier[firm.sector] = firm.intra_know[firm.sector]
                                self.general_pool_contrib[firm.sector] = CROSS_SECTOR_CAP * self.intra_frontier[firm.sector]
                else:
                    unfilled += 1
            if rejected_main:
                cands.extend(rejected_main)
            for alt_g_r, rej_l in rejected_alt.items():
                pool_by_guild[alt_g_r].extend(rej_l)
            return unfilled

        p_mach_est = min((f.price_cents for f in self.firms.values() if f.sector == "MACHINERY"), default=175_00)
        p_struct_est = max(1, int(round(p_con_est / 6.5)))
        # Pass 1: Debt-free bank shopping & working-capital payroll credit lines
        for f in self.firms.values():
            cur_debt = -self.ledger.get(f.fid, "loan_liab")
            if cur_debt == 0 and self.rng.random() < 0.25:
                chosen_b = self._choose_bank_logit(beta_rate=45.0, use_mortgage=False)
                if chosen_b != f.bank:
                    f.bank = self._switch_entity_bank(f.fid, f.bank, chosen_b)
                    bank_switches += 1
            collat_val = int(
                round(
                    f.structures * p_struct_est
                    + f.machinery * p_mach_est
                    + f.land_owned * self.land_price_cents
                    + f.grain_stock * p_food_est * 0.70
                )
            )
            ltv_lim_wc = (
                0.42
                if (self._bank_car(f.bank) < 0.095 or self.bank_receivership_qtrs.get(f.bank, 0) > 0)
                else 0.65
            )
            max_wc_debt = int(collat_val * ltv_lim_wc)
            min_wc_car = self._bank_lending_car_floor(f.bank, 0.082, 0.092)
            is_zombie_borrower = (f.illiquid_streak >= 1) or (f.age_qtrs >= 6 and f.expected_roi < -0.10)
            need_pay = target_guild_map[f.fid] * f.guild_wage_cents + target_unsk_map[f.fid] * f.unskilled_wage_cents
            cash = self.ledger.get(f.fid, "deposit")
            if (not is_zombie_borrower) and need_pay > cash and cur_debt < max_wc_debt and self._bank_car(f.bank) > min_wc_car:
                self._create_loan(f.bank, f.fid, min(need_pay - cash, max_wc_debt - cur_debt))

        # Pass 2: Tier-specific competitive hiring sorted strictly by actual wage offered for THAT tier!
        unfilled_vacancies = 0
        tier_orders: List[Tuple[int, FirmV5, str, bool]] = []
        for f in self.firms.values():
            if f.sector == "CONSTRUCTION":
                if f.open_vacancies > 0:
                    tier_orders.append((f.guild_wage_cents, f, "TRADES", False))
                if f.open_vacancies_unskilled > 0:
                    tier_orders.append((f.unskilled_wage_cents, f, "UNSKILLED", True))
            else:
                req_g = SECTOR_GUILD[f.sector]
                if f.open_vacancies > 0:
                    w_off = f.unskilled_wage_cents if req_g == "UNSKILLED" else f.guild_wage_cents
                    tier_orders.append((w_off, f, req_g, False))
        # Sort highest wage first within every guild tier (small random tie-breaker so identical wages don't bias by fid)
        tier_orders.sort(key=lambda item: (item[0], self.rng.random()), reverse=True)
        for w_off, f, tier_g, is_con_unsk in tier_orders:
            if is_con_unsk:
                f.open_vacancies_unskilled = _fill_tier(f, "UNSKILLED", f.open_vacancies_unskilled, w_off)
            else:
                f.open_vacancies = _fill_tier(f, tier_g, f.open_vacancies, w_off)
        for f in self.firms.values():
            unfilled_vacancies += f.open_vacancies + f.open_vacancies_unskilled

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
                if self.enable_gig_clearing:
                    is_in_guild_spec = (
                        (f.sector == "CONSTRUCTION" and w.guild == "TRADES")
                        or (f.sector != "CONSTRUCTION" and SECTOR_GUILD[f.sector] != "UNSKILLED" and w.guild == SECTOR_GUILD[f.sector])
                    )
                    if is_in_guild_spec:
                        base_w_pay = max(1, int(round(base_w_pay * w.guild_proficiency)))
                w_pay = max(1, int(round(base_w_pay * w.work_hours_frac)))
                if self._transfer(f.fid, f.bank, wid, w.bank, w_pay):
                    w.last_gross_cents += w_pay
                    w.formal_wage_paid_q += w_pay
                    firm_wages_paid[f.fid] += w_pay
                    surviving.append(wid)
                else:
                    w.employed_at, w.job_tenure_qtrs = None, 0
            f.workers = surviving

        # 5. Physical-Capacity Production (`output = min(cap_l, cap_k)`), B2B Inputs, Pro-Rata Land Rent & B2G Procurement
        firm_rev = {fid: 0 for fid in self.firms}
        units_sold = {fid: 0.0 for fid in self.firms}
        firm_b2b_cost = {fid: 0 for fid in self.firms}
        firm_grain_rev = {fid: 0 for fid in self.firms}
        firm_grain_units_sold = {fid: 0.0 for fid in self.firms}
        firm_grain_cogs = {fid: 0 for fid in self.firms}
        firm_grain_spoil_loss = {fid: 0 for fid in self.firms}
        firm_riot_grain_loss: Dict[str, int] = {}
        firm_out_units = {fid: 0.0 for fid in self.firms}
        firm_k_util = {fid: 0.0 for fid in self.firms}
        land_owners = [c for c in self.citizens.values() if c.alive and c.land_parcels > 0.0]
        food_firms = [f for f in self.firms.values() if f.sector == "FOOD"]
        tot_ll_land = sum(c.land_parcels for c in land_owners)
        leased_per_farm = tot_ll_land / max(1, len(food_firms))
        avg_soil_q = self.average_soil_quality()
        total_land_rent_cents = 0
        land_rent_payers: List[Tuple[str, str, int]] = []

        energy_firms = [f for f in self.firms.values() if f.sector == "ENERGY"]
        raw_firms = [f for f in self.firms.values() if f.sector == "RAW_MAT"]
        fin_firms = [f for f in self.firms.values() if f.sector == "FINANCE_BIZ"]
        infra_mult = (self.public_infra / (1250.0 * self.town_scale)) ** 0.10

        # v6.0 High-Correlation Multi-Farm Weather Shocks (rho = 0.82; ZERO RNG calls when disabled!)
        farm_weather_mult: Dict[str, float] = {}
        if self.enable_v60_social_forage and food_firms:
            z_common_w = self.rng.gauss(0.0, 1.0)
            rho_w = 0.82
            idio_w_scale = math.sqrt(1.0 - rho_w * rho_w)
            sigma_w = 0.12
            for f_w in sorted(food_firms, key=lambda x: x.fid):
                z_idio_f = self.rng.gauss(0.0, 1.0)
                z_f = rho_w * z_common_w + idio_w_scale * z_idio_f
                farm_weather_mult[f_w.fid] = max(
                    0.55,
                    min(1.40, math.exp(sigma_w * z_f - 0.5 * sigma_w * sigma_w)),
                )
        pending_heir_out: Dict[str, float] = {}
        firm_tfp_out_s5: Dict[str, float] = {}
        firm_cap_k_s5: Dict[str, float] = {}
        firm_out_main_s5: Dict[str, float] = {}

        for f in sorted(self.firms.values(), key=lambda x: {"RAW_MAT": 0, "ENERGY": 1, "FINANCE_BIZ": 2}.get(x.sector, 3)):
            if f.sector == "CONSTRUCTION":
                eff_tr, eff_un = 0.0, 0.0
                for hid in f.workers:
                    w = self.citizens[hid]
                    ten = (0.85 if w.job_tenure_qtrs == 0 else 1.0) * w.work_hours_frac * (1.0 - 0.18 * w.vice_habit)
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
                    * (1.0 - 0.18 * self.citizens[hid].vice_habit)
                    * (0.85 if self.citizens[hid].job_tenure_qtrs == 0 else 1.0)
                    * (
                        self.citizens[hid].guild_proficiency * teach_scale
                        if self.citizens[hid].guild == req_g else 0.55
                    )
                    for hid in f.workers
                )

            if (
                self.monetary_regime == "gold_standard"
                and self.gold_mining_mode == "elastic"
                and self._gold_mining_labor_drag > 0.0
            ):
                eff_l *= (1.0 - self._gold_mining_labor_drag)

            tfp_out = self._firm_tfp_out(f, infra_mult)
            eff_k = self._effective_capital(f, leased_per_farm, avg_soil_q)
            w_mult_f = farm_weather_mult.get(f.fid, 1.0) if f.sector == "FOOD" else 1.0
            cap_k = eff_k * SECTOR_CAPITAL_PROD[f.sector] * tfp_out * w_mult_f
            if f.sector == "FOOD":
                firm_tfp_out_s5[f.fid] = tfp_out
                firm_cap_k_s5[f.fid] = cap_k
                firm_out_main_s5[f.fid] = 0.0

            if eff_l > 0.0 and cap_k > 0.0:
                pot_cap_l = eff_l * SECTOR_LABOR_PROD[f.sector] * tfp_out * w_mult_f
                pot_out = min(pot_cap_l, cap_k)
                util_scale = max(0.20, min(1.0, pot_out / max(1e-6, cap_k)))

                in_util = 1.0
                if f.sector not in ("RAW_MAT", "ENERGY") and energy_firms:
                    req_e = 0.10 * f.machinery * util_scale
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

                if f.sector in ("CONSTRUCTION", "MACHINERY", "TEXTILES", "LUXURY") and raw_firms:
                    raw_coeff = 0.15 if f.sector in ("CONSTRUCTION", "MACHINERY") else 0.08
                    req_r = raw_coeff * f.machinery * util_scale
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
                        want_fin_u = 0.35 * max(0.6, len(f.workers) / 4.0)
                        qf = min(want_fin_u, ff.inventory, (self.ledger.get(f.fid, "deposit") // 8) / max(1, ff.price_cents))
                        cf_cost = int(round(qf * ff.price_cents))
                        if cf_cost > 0 and self._transfer(f.fid, f.bank, ff.fid, ff.bank, cf_cost):
                            ff.inventory -= qf
                            firm_rev[ff.fid] += cf_cost
                            units_sold[ff.fid] += qf
                            firm_b2b_cost[f.fid] += cf_cost

                if self.enable_v60_heirloom and f.sector == "FOOD" and f.heirloom_share > 0.0:
                    h_sh_f = f.heirloom_share
                    eff_l_in_f = eff_l * in_util
                    cap_k_m = (1.0 - h_sh_f) * cap_k
                    # Heirloom garden: 2x labor cost (0.50x labor prod) and strictly NO FarmTFP (tfp = 1.0!)
                    cap_k_h = (h_sh_f * eff_k) * SECTOR_CAPITAL_PROD["FOOD"] * 1.0 * w_mult_f
                    l_prod_m = SECTOR_LABOR_PROD["FOOD"] * tfp_out * w_mult_f
                    l_prod_h = 0.50 * SECTOR_LABOR_PROD["FOOD"] * 1.0 * w_mult_f
                    l_need_m = cap_k_m / max(1e-6, l_prod_m)
                    l_need_h = cap_k_h / max(1e-6, l_prod_h)
                    tot_l_need = max(1e-6, l_need_m + l_need_h)
                    if eff_l_in_f >= tot_l_need:
                        out = cap_k_m
                        out_h = cap_k_h
                    else:
                        l_m = eff_l_in_f * (l_need_m / tot_l_need)
                        l_h = max(0.0, eff_l_in_f - l_m)
                        out = min(cap_k_m, l_m * l_prod_m)
                        out_h = min(cap_k_h, l_h * l_prod_h)
                    f.add_food_production(out)
                    pending_heir_out[f.fid] = out_h
                    firm_out_units[f.fid] = out
                    firm_out_main_s5[f.fid] = out
                    firm_k_util[f.fid] = min(1.0, (out / max(1e-6, cap_k_m)) if cap_k_m > 1e-6 else 0.0)
                else:
                    cap_l = (eff_l * in_util) * SECTOR_LABOR_PROD[f.sector] * tfp_out * w_mult_f
                    out = min(cap_l, cap_k)
                    if f.sector == "FOOD":
                        f.add_food_production(out)
                        firm_out_main_s5[f.fid] = out
                    else:
                        f.inventory += out
                    firm_out_units[f.fid] = out
                    firm_k_util[f.fid] = min(1.0, out / max(1e-6, cap_k))

                if f.sector == "FOOD" and land_owners and tot_ll_land > 1e-4:
                    farm_parcels = f.land_owned + leased_per_farm
                    leased_frac = leased_per_farm / max(1e-6, farm_parcels)
                    rent_due = min(
                        self.ledger.get(f.fid, "deposit") // 2,
                        int(round(0.30 * leased_frac * out * f.price_cents)),
                    )
                    if rent_due > 0:
                        land_rent_payers.append((f.fid, f.bank, rent_due))
                        firm_b2b_cost[f.fid] += rent_due
                        total_land_rent_cents += rent_due

            # Idle capital still depreciates every quarter while producing $0!
            f.structures *= (1.0 - self.depr_struct)
            f.machinery *= (1.0 - self.depr_mach)

        # Exact pro-rata agricultural land rent distribution to all living land parcel holders
        if total_land_rent_cents > 0 and land_owners:
            sh_land = self._pro_rata_shares(total_land_rent_cents, [(c.hid, c.land_parcels) for c in land_owners])
            payees_land = [(hid, self.citizens[hid].bank, amt) for hid, amt in sh_land]
            self._match_two_pointer_transfers(land_rent_payers, payees_land, credit_citizen_gross=True)

        if total_land_rent_cents > 0 and tot_ll_land > 1e-4:
            self.last_avg_rent_per_parcel_cents = max(1, int(round(total_land_rent_cents / tot_ll_land)))

        # 5A-v6.0 Agro-Ecosystem Post-Harvest Buffers: Heirloom Conversion, Livestock Herds & Seasonal Food-for-Work
        # (Strictly inactive with ZERO RNG / ZERO ledger calls when respective flags are False!)
        livestock_scarce_s5 = False
        ffw_workers_set: set[str] = set()
        if (self.enable_v60_heirloom or self.enable_v60_livestock or self.enable_v60_social_forage) and food_firms:
            town_sub_s5 = sum(
                0.78 * (1.0 + 0.45 * len(c_s.dependents_qtrs))
                for c_s in self.citizens.values()
                if c_s.alive
            )
            mean_fp_s5 = sum(f_f.price_cents for f_f in food_firms) / float(len(food_firms))
            cur_rfp_s5 = mean_fp_s5 / max(1.0, float(avg_unskilled_w))
            bench_rfp_s5 = (
                sum(self.real_food_price_hist) / len(self.real_food_price_hist)
                if self.real_food_price_hist
                else cur_rfp_s5
            )
            tot_farm_food_s5 = sum(f_f.inventory for f_f in food_firms)
            tot_heir_avail_s5 = (
                sum(pending_heir_out.get(f_f.fid, 0.0) + f_f.heirloom_inv for f_f in food_firms)
                if self.enable_v60_heirloom
                else 0.0
            )
            est_milk_s5 = (
                sum(0.18 * f_f.livestock_head for f_f in food_firms)
                if self.enable_v60_livestock
                else 0.0
            )
            tot_farm_food_incl_s5 = tot_farm_food_s5 + tot_heir_avail_s5 + est_milk_s5
            farm_shortage_s5 = tot_farm_food_incl_s5 < 1.00 * town_sub_s5

            # 5A-i. Heirloom Gardens: Luxury Heirloom Mode vs. Emergency Conversion (>=1.28x RFP or shortage) vs. 1q Remediation
            if self.enable_v60_heirloom:
                heir_short_s5 = (tot_farm_food_s5 + est_milk_s5) < 0.96 * town_sub_s5
                heir_emerg_s5 = (
                    ((len(self.real_food_price_hist) >= 3) and (cur_rfp_s5 >= 1.28 * bench_rfp_s5))
                    or heir_short_s5
                )
                heir_norm_s5 = (not heir_short_s5) and (
                    (len(self.real_food_price_hist) < 3) or (cur_rfp_s5 <= 1.05 * bench_rfp_s5)
                )
                for f_h in food_firms:
                    if f_h.heirloom_share <= 0.0:
                        continue
                    out_h = pending_heir_out.get(f_h.fid, 0.0)
                    if heir_emerg_s5:
                        f_h.heirloom_converted = True
                        f_h.heirloom_remediation_qtrs = 0
                    elif f_h.heirloom_converted and heir_norm_s5:
                        f_h.heirloom_converted = False
                        f_h.heirloom_remediation_qtrs = 1

                    if f_h.heirloom_converted:
                        self.last_heirloom_converted_farms += 1
                        div_h = out_h + f_h.heirloom_inv
                        f_h.heirloom_inv = 0.0
                        if div_h > 0.0:
                            f_h.food_perish_inv += div_h
                            f_h.sync_food_inv()
                        firm_out_units[f_h.fid] = firm_out_units.get(f_h.fid, 0.0) + out_h
                    elif f_h.heirloom_remediation_qtrs > 0:
                        self.last_heirloom_remediating_farms += 1
                        if out_h > 0.0:
                            f_h.food_perish_inv += out_h
                            f_h.sync_food_inv()
                        firm_out_units[f_h.fid] = firm_out_units.get(f_h.fid, 0.0) + out_h
                        f_h.heirloom_remediation_qtrs = max(0, f_h.heirloom_remediation_qtrs - 1)
                    else:
                        if out_h > 0.0:
                            f_h.heirloom_inv += out_h
                            self.last_heirloom_prod_u += out_h
                        firm_out_units[f_h.fid] = firm_out_units.get(f_h.fid, 0.0) + out_h

            # 5A-ii. Livestock Herds: Normal Feed/Breeding/Milk/Wool vs. Drought Feed Diversion & Emergency Slaughter
            if self.enable_v60_livestock:
                tot_farm_food_s5 = sum(f_f.inventory for f_f in food_firms)
                tot_heir_post_s5 = (
                    sum(f_f.heirloom_inv for f_f in food_firms)
                    if self.enable_v60_heirloom
                    else 0.0
                )
                farm_shortage_lv = (tot_farm_food_s5 + tot_heir_post_s5 + est_milk_s5) < 1.00 * town_sub_s5
                livestock_scarce_s5 = (
                    ((len(self.real_food_price_hist) >= 3) and (cur_rfp_s5 > 1.20 * bench_rfp_s5))
                    or farm_shortage_lv
                )
                due_fut_by_farm: Dict[str, float] = {}
                for fc_lv in self.open_futures:
                    if int(fc_lv.get("matures_q", 0)) <= self.quarter:
                        fid_lv = fc_lv["farm_fid"]
                        due_fut_by_farm[fid_lv] = due_fut_by_farm.get(fid_lv, 0.0) + float(fc_lv.get("qty_u", 0.0))
                tex_wool_buyers = sorted(
                    [tf for tf in self.firms.values() if tf.sector == "TEXTILES" and tf.illiquid_streak == 0],
                    key=lambda x: self.ledger.get(x.fid, "deposit"),
                    reverse=True,
                )
                p_wool = max(1, int(round(0.85 * p_raw_est)))

                for f_lv in food_firms:
                    eff_farm_land = max(0.25, (f_lv.land_owned + leased_per_farm) * avg_soil_q)
                    max_herd = 0.65 * eff_farm_land
                    due_lv = due_fut_by_farm.get(f_lv.fid, 0.0)
                    avail_feed_staple = max(0.0, f_lv.food_staple_inv - due_lv)
                    if not livestock_scarce_s5:
                        if f_lv.livestock_head < 0.5 and f_lv.food_staple_inv > 2.0:
                            f_lv.livestock_head = min(max_herd, 1.0)
                        feed_u = min(0.20 * avail_feed_staple, 0.14 * f_lv.livestock_head)
                        if feed_u > 1e-4:
                            f_lv.deduct_food(feed_u, mode="staple")
                        feed_ratio = (feed_u / max(1e-6, 0.14 * f_lv.livestock_head)) if f_lv.livestock_head > 1e-4 else 0.0
                        breed_r = 0.04 + 0.03 * min(1.0, feed_ratio)
                        if f_lv.livestock_head < max_herd:
                            f_lv.livestock_head = min(max_herd, f_lv.livestock_head * (1.0 + breed_r))
                        milk_u = 0.18 * f_lv.livestock_head
                        if milk_u > 0.0:
                            f_lv.food_perish_inv += milk_u
                            f_lv.sync_food_inv()
                            self.last_livestock_milk_u += milk_u
                            firm_out_units[f_lv.fid] = firm_out_units.get(f_lv.fid, 0.0) + milk_u
                    else:
                        saved_feed_u = min(0.20 * avail_feed_staple, 0.14 * f_lv.livestock_head)
                        self.last_feed_grain_diverted_u += saved_feed_u
                        nucleus_h = 0.25 * max_herd
                        excess_h = max(0.0, f_lv.livestock_head - nucleus_h)
                        rfp_ex_lv = (
                            max(0.0, (cur_rfp_s5 / max(1e-6, bench_rfp_s5)) - 1.20)
                            if len(self.real_food_price_hist) >= 3
                            else 0.0
                        )
                        short_ex_lv = max(0.0, (town_sub_s5 - (tot_farm_food_s5 + tot_heir_post_s5 + est_milk_s5)) / max(1.0, town_sub_s5))
                        slaughter_frac = min(0.30, 0.15 + 0.50 * (rfp_ex_lv + short_ex_lv))
                        slaughter_head = excess_h * slaughter_frac
                        if slaughter_head > 1e-4:
                            f_lv.livestock_head = max(0.0, f_lv.livestock_head - slaughter_head)
                            meat_u = slaughter_head * 2.4
                            f_lv.food_perish_inv += meat_u
                            f_lv.sync_food_inv()
                            self.last_livestock_slaughter_meat_u += meat_u
                            firm_out_units[f_lv.fid] = firm_out_units.get(f_lv.fid, 0.0) + meat_u
                        milk_u = 0.12 * f_lv.livestock_head
                        if milk_u > 0.0:
                            f_lv.food_perish_inv += milk_u
                            f_lv.sync_food_inv()
                            self.last_livestock_milk_u += milk_u
                            firm_out_units[f_lv.fid] = firm_out_units.get(f_lv.fid, 0.0) + milk_u

                    wool_u = 0.12 * f_lv.livestock_head
                    if wool_u > 0.05 and tex_wool_buyers:
                        for tf_w in tex_wool_buyers:
                            if wool_u <= 0.05:
                                break
                            tf_buf = max(tf_w.unskilled_wage_cents * 3, firm_wages_paid.get(tf_w.fid, 0) * 2)
                            tf_avail = max(0, self.ledger.get(tf_w.fid, "deposit") - tf_buf) // 4
                            if tf_avail < p_wool:
                                continue
                            q_w = min(wool_u, tf_avail / float(p_wool))
                            cost_w = int(round(q_w * p_wool))
                            if q_w > 1e-4 and cost_w > 0 and self._transfer(tf_w.fid, tf_w.bank, f_lv.fid, f_lv.bank, cost_w):
                                firm_rev[f_lv.fid] = firm_rev.get(f_lv.fid, 0) + cost_w
                                firm_b2b_cost[tf_w.fid] = firm_b2b_cost.get(tf_w.fid, 0) + cost_w
                                self.last_wool_rev_cents += cost_w
                                cloth_add = q_w * 0.55 * tf_w.tfp()
                                tf_w.inventory += cloth_add
                                firm_out_units[tf_w.fid] = firm_out_units.get(tf_w.fid, 0.0) + cloth_add
                                wool_u -= q_w

            # 5A-iii. Flexible Seasonal Harvest Food-for-Work (bypasses cash-in-advance bottlenecks, paid in-kind!)
            if self.enable_v60_social_forage:
                tot_farm_food_s5 = sum(f_f.inventory for f_f in food_firms)
                tot_heir_ffw = sum(f_f.heirloom_inv for f_f in food_firms) if self.enable_v60_heirloom else 0.0
                ffw_tight_s5 = ((tot_farm_food_s5 + tot_heir_ffw) < 1.02 * town_sub_s5) or (
                    (len(self.real_food_price_hist) >= 3) and (cur_rfp_s5 >= 1.20 * bench_rfp_s5)
                )
                if ffw_tight_s5:
                    spare_farms = []
                    for f_ffw in food_firms:
                        cap_eff_ffw = (
                            (1.0 - f_ffw.heirloom_share) * firm_cap_k_s5.get(f_ffw.fid, 0.0)
                            if (self.enable_v60_heirloom and f_ffw.heirloom_share > 0.0)
                            else firm_cap_k_s5.get(f_ffw.fid, 0.0)
                        )
                        sp_k = 0.65 * max(0.0, cap_eff_ffw - firm_out_main_s5.get(f_ffw.fid, 0.0))
                        if sp_k > 0.25:
                            spare_farms.append([f_ffw, sp_k])
                    if spare_farms:
                        spare_farms.sort(key=lambda item: item[1], reverse=True)
                        ffw_cands = sorted(
                            [
                                c_u for c_u in self.citizens.values()
                                if c_u.alive
                                and (not c_u.retired)
                                and c_u.employed_at is None
                                and c_u.apprentice_in is None
                                and c_u.health >= 0.45
                            ],
                            key=lambda x: self.ledger.get(x.hid, "deposit"),
                        )
                        sf_idx = 0
                        for c_u in ffw_cands:
                            while sf_idx < len(spare_farms) and spare_farms[sf_idx][1] <= 0.25:
                                sf_idx += 1
                            if sf_idx >= len(spare_farms):
                                break
                            f_ffw, sp_k = spare_farms[sf_idx]
                            w_m_ffw = farm_weather_mult.get(f_ffw.fid, 1.0)
                            tfp_ffw = firm_tfp_out_s5.get(f_ffw.fid, 1.0)
                            q_harv = min(sp_k, 0.55 * c_u.health * SECTOR_LABOR_PROD["FOOD"] * tfp_ffw * w_m_ffw)
                            if q_harv <= 0.05:
                                continue
                            fam_eq_u = 1.0 + 0.45 * len(c_u.dependents_qtrs)
                            w_in_kind = min(q_harv * 0.55, 1.10 * fam_eq_u)
                            c_u.pantry_staple += 0.50 * w_in_kind
                            c_u.pantry_perish += 0.50 * w_in_kind
                            farm_sh_u = max(0.0, q_harv - w_in_kind)
                            if farm_sh_u > 0.0:
                                f_ffw.add_food_production(farm_sh_u)
                                firm_out_units[f_ffw.fid] = firm_out_units.get(f_ffw.fid, 0.0) + farm_sh_u
                            spare_farms[sf_idx][1] = max(0.0, sp_k - q_harv)
                            ffw_workers_set.add(c_u.hid)
                            self.last_ffw_food_u += q_harv
                            self.last_ffw_workers_cnt += 1

        # 5B. Physical Delivery & Final Settlement of Maturing Agricultural Grain Futures (v5.8 Stage 1; exact $0.00 SFC!)
        if self.open_futures:
            still_open_fut: List[Dict[str, Any]] = []
            for fc in self.open_futures:
                if int(fc.get("matures_q", 0)) > self.quarter:
                    still_open_fut.append(fc)
                    continue
                farm_f = self.firms.get(fc["farm_fid"])
                dealer_f = self.firms.get(fc["dealer_fid"])
                if farm_f is None or dealer_f is None or farm_f.sector != "FOOD" or dealer_f.sector != "FINANCE_BIZ":
                    continue
                qty_u = float(fc["qty_u"])
                p_fut_c = max(1, int(fc["fwd_price_cents"]))
                adv_c = max(0, int(fc["advance_cents"]))
                q_deliv = min(qty_u, max(0.0, farm_f.food_staple_inv))
                tot_val_c = int(round(q_deliv * p_fut_c))
                due_c = tot_val_c - adv_c

                if due_c > 0:
                    dealer_avail = max(0, self.ledger.get(dealer_f.fid, "deposit"))
                    if deep_fut_on and dealer_avail < due_c and dealer_f.illiquid_streak == 0:
                        # Warehouse-receipt inventory credit: borrow up to 70% LTV against arriving grain + plant + stock!
                        min_car_5b = self._bank_lending_car_floor(dealer_f.bank, 0.082, 0.092)
                        if self._bank_car(dealer_f.bank) > min_car_5b:
                            d_fix_5b = int(round(dealer_f.structures * p_struct_est + dealer_f.machinery * p_mach_est))
                            d_stk_5b = int(round(dealer_f.grain_stock * p_food_est)) + tot_val_c
                            cur_d_5b = (-self.ledger.get(dealer_f.fid, "loan_liab")) + (-self.ledger.get(dealer_f.fid, "corp_bond_liab"))
                            d_eq_5b = d_fix_5b + d_stk_5b + dealer_avail - cur_d_5b - due_c
                            if d_eq_5b > 300_00:
                                ltv_5b = max(0, int(0.70 * (d_fix_5b + d_stk_5b)) - cur_d_5b)
                                eq_5b = max(0, int(2.20 * d_eq_5b) - cur_d_5b)
                                want_5b = min(due_c - dealer_avail, ltv_5b, eq_5b)
                                if want_5b > 0:
                                    self._create_loan(dealer_f.bank, dealer_f.fid, want_5b)
                                    dealer_avail = max(0, self.ledger.get(dealer_f.fid, "deposit"))
                    if dealer_avail < due_c:
                        q_deliv = min(q_deliv, (adv_c + dealer_avail) / float(p_fut_c))
                        tot_val_c = int(round(q_deliv * p_fut_c))
                        due_c = max(0, min(dealer_avail, tot_val_c - adv_c))
                    paid_rem = 0
                    if due_c > 0:
                        if self._transfer(dealer_f.fid, dealer_f.bank, farm_f.fid, farm_f.bank, due_c):
                            paid_rem = due_c
                        else:
                            q_deliv = min(q_deliv, adv_c / float(p_fut_c))
                    _, ds_deliv = farm_f.deduct_food(q_deliv, mode="staple")
                    paid_tot_c = adv_c + paid_rem
                    if ds_deliv > 0.0:
                        old_gv = dealer_f.grain_stock * dealer_f.grain_avg_cost_cents
                        dealer_f.grain_stock += ds_deliv
                        dealer_f.grain_avg_cost_cents = (old_gv + paid_tot_c) / max(1e-9, dealer_f.grain_stock)
                        self.last_futures_deliv_u += ds_deliv
                    elif paid_tot_c > 0:
                        firm_grain_spoil_loss[dealer_f.fid] = firm_grain_spoil_loss.get(dealer_f.fid, 0) + paid_tot_c
                    firm_rev[farm_f.fid] = firm_rev.get(farm_f.fid, 0) + paid_tot_c
                    units_sold[farm_f.fid] = units_sold.get(farm_f.fid, 0.0) + ds_deliv
                else:
                    # Crop failure / shortfall: deliver available staple and refund excess advance if farm has cash
                    _, ds_deliv = farm_f.deduct_food(q_deliv, mode="staple")
                    deliv_val_c = int(round(ds_deliv * p_fut_c))
                    refund_due = max(0, adv_c - deliv_val_c)
                    farm_avail = max(0, self.ledger.get(farm_f.fid, "deposit"))
                    refund_paid = min(refund_due, farm_avail)
                    if refund_paid > 0:
                        if not self._transfer(farm_f.fid, farm_f.bank, dealer_f.fid, dealer_f.bank, refund_paid):
                            refund_paid = 0
                    net_paid_c = max(0, adv_c - refund_paid)
                    if ds_deliv > 0.0:
                        old_gv = dealer_f.grain_stock * dealer_f.grain_avg_cost_cents
                        dealer_f.grain_stock += ds_deliv
                        dealer_f.grain_avg_cost_cents = (old_gv + net_paid_c) / max(1e-9, dealer_f.grain_stock)
                        self.last_futures_deliv_u += ds_deliv
                    elif net_paid_c > 0:
                        firm_grain_spoil_loss[dealer_f.fid] = firm_grain_spoil_loss.get(dealer_f.fid, 0) + net_paid_c
                    firm_rev[farm_f.fid] = firm_rev.get(farm_f.fid, 0) + net_paid_c
                    units_sold[farm_f.fid] = units_sold.get(farm_f.fid, 0.0) + ds_deliv
            self.open_futures = still_open_fut

        est_mandatory_step6 = self._last_q_mandatory_step6_cents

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
                if self.market_clearing_treasury and cg > 0:
                    # Discretionary B2G outlays strictly respect privately-financed TSA cash above mandatory Step 6 obligations
                    avail_disc_tsa = max(0, self.ledger.get("Treasury", "tsa_fed") - est_mandatory_step6)
                    if avail_disc_tsa <= 0:
                        break
                    if cg > avail_disc_tsa:
                        qg = avail_disc_tsa / max(1, gf.price_cents)
                        cg = min(avail_disc_tsa, int(round(qg * gf.price_cents)))
                if cg > 0:
                    paid_cg = self._gov_pay(gf.fid, gf.bank, cg)
                    if paid_cg <= 0:
                        break
                    if paid_cg < cg:
                        qg = qg * (paid_cg / float(cg))
                    if gf.sector == "FOOD":
                        gf.deduct_food(qg, mode="general")
                    else:
                        gf.inventory -= qg
                    firm_rev[gf.fid] += paid_cg
                    units_sold[gf.fid] += qg
                    gov_outlays_cents += paid_cg
                    got_g += qg
            return got_g

        # Estonia/Switzerland-Scale B2G Procurement: Public Infrastructure, Public Health, Utilities, Civic Machinery & Digital Gov
        infra_decay_loss = self.public_infra * self.depr_infra
        self.public_infra *= (1.0 - self.depr_infra)
        target_infra = 1250.0 * pop_scale * fisc_scale_eff
        want_const_gov = max(
            0.40 * self.town_scale if not self.market_clearing_treasury else 0.0,
            min(10.0 * self.town_scale * fisc_scale_eff, (infra_decay_loss + 0.14 * max(-100.0 * self.town_scale, target_infra - self.public_infra)) / 7.5),
        )
        got_const_gov = gov_buy_sector("CONSTRUCTION", want_const_gov, max_sec_share=0.45)
        self.public_infra += got_const_gov * 7.5

        got_pub_med = gov_buy_sector("MEDICINE", 24.0 * pop_scale * fisc_scale_eff, max_sec_share=0.40)
        gov_buy_sector("ENERGY", 40.0 * pop_scale * fisc_scale_eff, max_sec_share=0.30)
        got_mach_gov = gov_buy_sector("MACHINERY", 26.0 * pop_scale * fisc_scale_eff, max_sec_share=0.30)
        self.public_infra += got_mach_gov * 0.35
        gov_buy_sector("FINANCE_BIZ", 20.0 * pop_scale * fisc_scale_eff, max_sec_share=0.30)

        # 6. Pensions, Child/Family Allowance, UI, Progressive Income Taxes (with Step 7-8 carry-over), Mortgages & Zero-Debt UBI
        tax_rev_cents, foreclosures, btl_foreclosures = 0, 0, 0
        spec_bank_q_wo: Dict[str, int] = {}
        pensions_ui_cents = 0
        transfer_scale = (
            fisc_scale_eff
            if c_sc > 0.0
            else (
                max(0.05, getattr(self, "gov_spend_mult", 1.0))
                if self.enable_smooth_fiscal_school
                else max(0.35, min(1.85, getattr(self, "gov_spend_mult", 1.0)))
            )
        )

        # Pre-compute mandatory Step 6 transfers so fed_backstop=False can pro-rate cleanly if TSA is cash-constrained
        planned_transfers: Dict[str, Tuple[int, int, int]] = {}
        tot_tr_plan = 0
        for c in self.citizens.values():
            if not c.alive:
                continue
            p_plan, ch_plan, ui_plan = 0, 0, 0
            if c.retired:
                p_plan = int(round(avg_unskilled_w * 0.95 * transfer_scale))
            elif (
                c.employed_at is None
                and c.apprentice_in is None
                and c.last_gross_cents < int(avg_unskilled_w * 0.50)
                and c.land_parcels < 5.0
                and getattr(c, "rental_housing_stock", 0.0) < 1.0
            ):
                ui_plan = int(round(avg_unskilled_w * 0.36 * transfer_scale))
            if c.dependents_qtrs:
                ch_plan = int(round(avg_unskilled_w * 0.24 * len(c.dependents_qtrs) * transfer_scale))
            if p_plan or ch_plan or ui_plan:
                planned_transfers[c.hid] = (p_plan, ch_plan, ui_plan)
                tot_tr_plan += p_plan + ch_plan + ui_plan

        tr_pay_scale = 1.0
        if self.market_clearing_treasury and (not self.fed_backstop) and tot_tr_plan > 0:
            self._ensure_treasury_tsa(tot_tr_plan, mandatory=True)
            avail_tr_tsa = max(0, self.ledger.get("Treasury", "tsa_fed"))
            if avail_tr_tsa < tot_tr_plan:
                tr_pay_scale = avail_tr_tsa / float(tot_tr_plan)

        step6_hh_gross_cents = 0
        step6_non_rent_gross: Dict[str, int] = {}
        step6_adult_tax_pairs: List[Tuple[int, int]] = []
        ev_rent_carry_map: Dict[str, int] = getattr(self, "_evaded_rent_carry_by_hid", {})
        ev_fine_carry_map: Dict[str, int] = getattr(self, "_evaded_fine_carry_by_hid", {})
        for c in self.citizens.values():
            if not c.alive:
                continue
            p_plan, ch_plan, ui_plan = planned_transfers.get(c.hid, (0, 0, 0))
            paid_ch = 0
            if p_plan > 0:
                p_amt = int(math.floor(p_plan * tr_pay_scale)) if tr_pay_scale < 1.0 else p_plan
                paid_p = self._gov_pay(c.hid, c.bank, p_amt)
                c.last_gross_cents += paid_p
                gov_outlays_cents += paid_p
                pensions_ui_cents += paid_p
            if ui_plan > 0:
                u_amt = int(math.floor(ui_plan * tr_pay_scale)) if tr_pay_scale < 1.0 else ui_plan
                paid_u = self._gov_pay(c.hid, c.bank, u_amt)
                c.last_gross_cents += paid_u
                gov_outlays_cents += paid_u
                pensions_ui_cents += paid_u
            if ch_plan > 0:
                ch_amt = int(math.floor(ch_plan * tr_pay_scale)) if tr_pay_scale < 1.0 else ch_plan
                paid_ch = self._gov_pay(c.hid, c.bank, ch_amt)
                gov_outlays_cents += paid_ch
                pensions_ui_cents += paid_ch

            gross_c = c.last_gross_cents
            step6_non_rent_gross[c.hid] = max(0, gross_c - start_carry_by_hid.get(c.hid, 0))
            tax_paid = self._collect_tax(
                c.hid, self.progressive_tax(gross_c, self.tax_mult, natural_wage_est, self.tax_progressivity)
            )
            ev_rent_c = ev_rent_carry_map.pop(c.hid, 0)
            ev_fine_c = ev_fine_carry_map.pop(c.hid, 0)
            true_gross_c = gross_c + ev_rent_c
            true_tax_c = tax_paid + ev_fine_c
            if true_gross_c > 0:
                step6_adult_tax_pairs.append((true_gross_c, true_tax_c))
            tax_rev_cents += tax_paid
            step6_hh_gross_cents += gross_c + paid_ch
            c.last_net_cents = (gross_c - tax_paid) + paid_ch
            # Reset gross accumulator right AFTER Step 6 tax so Steps 7-8 capital/service/R&D income rolls into next quarter's Step 6!
            c.last_gross_cents = 0

            mort_debt = -self.ledger.get(c.hid, "mortgage_liab")
            if mort_debt > 0:
                is_btl_borrower = getattr(c, "rental_housing_stock", 0.0) > 0.25
                base_m_yield = self.bank_mort_yield.get(c.bank, self._mortgage_rate(c.bank))
                r_m = (base_m_yield + (0.004 if is_btl_borrower else 0.0)) / 4.0
                m_int = int(round(mort_debt * r_m))
                m_prin = min(mort_debt, max(1_00, mort_debt // (120 if is_btl_borrower else 80)))
                tot_collat_u = c.housing_stock + getattr(c, "rental_housing_stock", 0.0)
                house_mkt_val = int(tot_collat_u * self.house_price_cents)

                # Redeem T-bills (and liquidate corporate bonds if still short) before missing a mortgage payment
                c_dep_m = self.ledger.get(c.hid, "deposit")
                c_tb_m = self.ledger.get(c.hid, "tbills")
                if c_dep_m < m_int + m_prin and c_tb_m > 0:
                    self._redeem_citizen_tbills(c.hid, min(c_tb_m, (m_int + m_prin) - c_dep_m + 200_00))
                    c_dep_m = self.ledger.get(c.hid, "deposit")
                c_cb_m = self.ledger.get(c.hid, "corp_bonds")
                if c_dep_m < m_int + m_prin and c_cb_m > 0:
                    self._liquidate_citizen_corp_bonds(c.hid, min(c_cb_m, (m_int + m_prin) - c_dep_m + 200_00))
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

                        reo_cands = [
                            x for x in self.citizens.values()
                            if x.alive and x.hid != c.hid and self.ledger.get(x.hid, "deposit") > 1_200_00
                        ]
                        if reo_cands and seized_units > 0.05:
                            reo_buyer = max(
                                reo_cands,
                                key=lambda x: (x.rental_housing_stock > 0.25 or x.land_parcels > 0, self.ledger.get(x.hid, "deposit")),
                            )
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
                                        *self._post_interbank_reserve_legs(reo_buyer.bank, c.bank, reo_price),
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

            # Under Deep Futures, cleanly service & amortize household subsistence bank loans (zero effect when disabled!)
            if deep_fut_on:
                hh_loan_debt = -self.ledger.get(c.hid, "loan_liab")
                if self.enable_speculator_banks:
                    # Reconcile speculator sub-ledger invariant strictly <= total loan_liab
                    if c.spec_unsec_debt_cents + c.spec_pawn_debt_cents > hh_loan_debt:
                        ex_sp = (c.spec_unsec_debt_cents + c.spec_pawn_debt_cents) - hh_loan_debt
                        cut_u = min(c.spec_unsec_debt_cents, ex_sp)
                        c.spec_unsec_debt_cents -= cut_u
                        ex_sp -= cut_u
                        if ex_sp > 0:
                            c.spec_pawn_debt_cents = max(0, c.spec_pawn_debt_cents - ex_sp)
                    reg_hl_debt = max(0, hh_loan_debt - (c.spec_unsec_debt_cents + c.spec_pawn_debt_cents))
                else:
                    reg_hl_debt = hh_loan_debt
                if reg_hl_debt > 0:
                    reg_b_hl = (
                        c.spec_loan_bank
                        if (self.enable_speculator_banks and c.spec_loan_bank in self.banks)
                        else c.bank
                    )
                    r_hl_q = self._loan_rate(reg_b_hl) / 4.0
                    hl_int = int(round(reg_hl_debt * r_hl_q))
                    hl_prin = min(reg_hl_debt, max(25_00, reg_hl_debt // 12))
                    hl_dep = self.ledger.get(c.hid, "deposit")
                    hl_avail = max(0, hl_dep - int(0.50 * natural_wage_est))
                    pay_hl_int = min(hl_avail, hl_int)
                    pay_hl_prin = min(max(0, hl_avail - pay_hl_int), hl_prin)
                    if pay_hl_int > 0 or pay_hl_prin > 0:
                        if reg_b_hl == c.bank:
                            hl_legs: List[Tuple[str, str, int]] = [
                                (c.hid, "deposit", -(pay_hl_int + pay_hl_prin)),
                                (c.bank, "deposit_liab", +(pay_hl_int + pay_hl_prin)),
                            ]
                            if pay_hl_prin > 0:
                                hl_legs.extend([
                                    (c.bank, "loans", -pay_hl_prin),
                                    (c.hid, "loan_liab", +pay_hl_prin),
                                ])
                            if pay_hl_int > 0:
                                hl_legs.extend([
                                    (c.bank, "bank_equity", -pay_hl_int),
                                    ("Shareholders", "bank_equity_asset", +pay_hl_int),
                                ])
                            self.ledger.post(hl_legs)
                        else:
                            self._post_spec_loan_payment(c, reg_b_hl, pay_hl_int, pay_hl_prin)

            # v6.3 Speculator Permissive Survival Loan Servicing: Formal-Wage Garnishment & Pawn Foreclosure
            if self.enable_speculator_banks and (c.spec_unsec_debt_cents > 0 or c.spec_pawn_debt_cents > 0):
                tot_ll_sp = -self.ledger.get(c.hid, "loan_liab")
                if c.spec_unsec_debt_cents + c.spec_pawn_debt_cents > tot_ll_sp:
                    ex_sp2 = (c.spec_unsec_debt_cents + c.spec_pawn_debt_cents) - tot_ll_sp
                    cut_u2 = min(c.spec_unsec_debt_cents, ex_sp2)
                    c.spec_unsec_debt_cents -= cut_u2
                    ex_sp2 -= cut_u2
                    if ex_sp2 > 0:
                        c.spec_pawn_debt_cents = max(0, c.spec_pawn_debt_cents - ex_sp2)
                if c.spec_unsec_debt_cents > 0 or c.spec_pawn_debt_cents > 0:
                    self._assign_repayment_track_if_needed(c, natural_wage_est, avg_unskilled_w)
                    sb_serv = c.spec_loan_bank if (c.spec_loan_bank in self.banks) else c.bank
                    is_unintended = (c.repayment_track == "repayment_unintended")
                    sub_floor_sp = int(0.45 * natural_wage_est)
                    above_sub_formal = max(0, c.formal_wage_paid_q - sub_floor_sp)
                    formal_garnish_rem = int(round(0.30 * above_sub_formal))

                    # (A) Unsecured Wage-Garnished Survival Loan Servicing (Garnishes ONLY on-the-books formal wages!)
                    if c.spec_unsec_debt_cents > 0:
                        u_int = max(1, int(round(c.spec_unsec_debt_cents * (c.spec_unsec_rate / 4.0))))
                        u_prin = min(c.spec_unsec_debt_cents, max(10_00, int(round(c.spec_unsec_debt_cents * 0.15))))
                        dep_sp = self.ledger.get(c.hid, "deposit")
                        avail_dep_sp = max(0, dep_sp - int(0.35 * natural_wage_est))
                        # Formal wage garnishment (STRICTLY formal_wage_paid_q; NEVER off-the-books gig/vice/crime!)
                        max_pay_u = min(avail_dep_sp, formal_garnish_rem)
                        # Intended repayers with comfortable liquid savings may also make voluntary payments
                        if (not is_unintended) and dep_sp > int(1.50 * natural_wage_est):
                            vol_u = max(0, dep_sp - int(1.20 * natural_wage_est))
                            max_pay_u = max(max_pay_u, min(vol_u, u_int + u_prin))
                        pay_u_int = min(max_pay_u, u_int)
                        pay_u_prin = min(max(0, max_pay_u - pay_u_int), u_prin, c.spec_unsec_debt_cents)
                        paid_u_tot = self._post_spec_loan_payment(c, sb_serv, pay_u_int, pay_u_prin)
                        if paid_u_tot > 0:
                            c.spec_unsec_debt_cents = max(0, c.spec_unsec_debt_cents - pay_u_prin)
                            self.last_spec_garnished_cents += paid_u_tot
                            formal_garnish_rem = max(0, formal_garnish_rem - paid_u_tot)
                        if c.spec_unsec_debt_cents <= 0:
                            c.spec_unsec_debt_cents = 0
                            c.spec_unsec_rate = 0.0
                            c.spec_unsec_missed_q = 0
                        elif pay_u_int < int(0.50 * u_int):
                            c.spec_unsec_missed_q += 1
                        else:
                            c.spec_unsec_missed_q = max(0, c.spec_unsec_missed_q - 1)
                        if c.spec_unsec_missed_q >= 4 and c.spec_unsec_debt_cents > 0:
                            wo_u = min(c.spec_unsec_debt_cents, -self.ledger.get(c.hid, "loan_liab"))
                            if wo_u > 0:
                                fdic_bailout_cents += self._write_off_bank_claim(
                                    sb_serv, c.hid, "loans", "loan_liab", wo_u
                                )
                                spec_bank_q_wo[sb_serv] = spec_bank_q_wo.get(sb_serv, 0) + wo_u
                                self.last_spec_unsec_defaults_cnt += 1
                                self.last_spec_unsec_wo_cents += wo_u
                            c.spec_unsec_debt_cents = 0
                            c.spec_unsec_rate = 0.0
                            c.spec_unsec_missed_q = 0

                    # (B) Collateralized Home/Land Pawn Survival Loan Servicing & Foreclosure
                    if c.spec_pawn_debt_cents > 0:
                        p_int = max(1, int(round(c.spec_pawn_debt_cents * (c.spec_pawn_rate / 4.0))))
                        p_prin = min(c.spec_pawn_debt_cents, max(10_00, int(round(c.spec_pawn_debt_cents * 0.10))))
                        dep_sp2 = self.ledger.get(c.hid, "deposit")
                        if is_unintended:
                            # Unintended track makes zero voluntary payments (only remaining formal-wage garnishment)
                            avail_p = min(max(0, dep_sp2 - int(0.35 * natural_wage_est)), formal_garnish_rem)
                        else:
                            avail_p = max(0, dep_sp2 - sub_floor_sp)
                        pay_p_int = min(avail_p, p_int)
                        pay_p_prin = min(max(0, avail_p - pay_p_int), p_prin, c.spec_pawn_debt_cents)
                        paid_p_tot = self._post_spec_loan_payment(c, sb_serv, pay_p_int, pay_p_prin)
                        if paid_p_tot > 0:
                            c.spec_pawn_debt_cents = max(0, c.spec_pawn_debt_cents - pay_p_prin)
                            self.last_spec_garnished_cents += paid_p_tot
                        if c.spec_pawn_debt_cents <= 0:
                            c.spec_pawn_debt_cents = 0
                            c.spec_pawn_rate = 0.0
                            c.spec_pawn_missed_q = 0
                        elif pay_p_int < int(0.50 * p_int):
                            c.spec_pawn_missed_q += 1
                        else:
                            c.spec_pawn_missed_q = max(0, c.spec_pawn_missed_q - 1)
                        if c.spec_pawn_missed_q >= 3 and c.spec_pawn_debt_cents > 0:
                            wo_p = min(c.spec_pawn_debt_cents, -self.ledger.get(c.hid, "loan_liab"))
                            seized_u = min(
                                c.housing_stock,
                                (wo_p * 1.10) / float(max(1_00, self.house_price_cents)),
                            )
                            reo_recov = 0
                            if seized_u > 0.02:
                                c.housing_stock = max(0.0, c.housing_stock - seized_u)
                                if c.housing_stock < 0.15 and self.ledger.get(c.hid, "mortgage_liab") == 0:
                                    seized_u += c.housing_stock
                                    c.housing_stock = 0.0
                                c.listed_dom_qtrs = 0
                                c.listed_ask_unit_cents = 0
                                spec_buyers = [
                                    x for x in self.citizens.values()
                                    if x.alive and x.hid != c.hid and self.ledger.get(x.hid, "deposit") > 500_00
                                ]
                                if spec_buyers:
                                    sp_buyer = max(
                                        spec_buyers,
                                        key=lambda x: (x.equity_shares > 0.0, x.equity_shares, self.ledger.get(x.hid, "deposit")),
                                    )
                                    reo_recov = min(
                                        int(round(seized_u * self.house_price_cents * 0.82)),
                                        self.ledger.get(sp_buyer.hid, "deposit") // 3,
                                    )
                                    if reo_recov > 0:
                                        if sp_buyer.bank == sb_serv:
                                            self.ledger.post([
                                                (sp_buyer.hid, "deposit", -reo_recov),
                                                (sb_serv, "deposit_liab", +reo_recov),
                                                (sb_serv, "bank_equity", -reo_recov),
                                                ("Shareholders", "bank_equity_asset", +reo_recov),
                                            ])
                                        else:
                                            self._settle_reserves(sp_buyer.bank, reo_recov)
                                            self.ledger.post([
                                                (sp_buyer.hid, "deposit", -reo_recov),
                                                (sp_buyer.bank, "deposit_liab", +reo_recov),
                                                *self._post_interbank_reserve_legs(sp_buyer.bank, sb_serv, reo_recov),
                                                (sb_serv, "bank_equity", -reo_recov),
                                                ("Shareholders", "bank_equity_asset", +reo_recov),
                                            ])
                                        cleared_housing_trades.append((seized_u, max(1, int(round(reo_recov / seized_u)))))
                                    sp_buyer.rental_housing_stock += seized_u
                                    sp_buyer.is_landlord = True
                                self.last_spec_pawn_housing_seized_u += seized_u
                            if wo_p > 0:
                                fdic_bailout_cents += self._write_off_bank_claim(
                                    sb_serv, c.hid, "loans", "loan_liab", wo_p
                                )
                                net_loss_p = max(0, wo_p - reo_recov)
                                spec_bank_q_wo[sb_serv] = spec_bank_q_wo.get(sb_serv, 0) + net_loss_p
                                self.last_spec_pawn_wo_cents += wo_p
                            self.last_spec_pawn_foreclosures_cnt += 1
                            foreclosures += 1
                            c.spec_pawn_debt_cents = 0
                            c.spec_pawn_rate = 0.0
                            c.spec_pawn_missed_q = 0

            if self.enable_speculator_banks and self.ledger.get(c.hid, "loan_liab") == 0:
                c.spec_unsec_debt_cents = 0
                c.spec_pawn_debt_cents = 0
                c.spec_loan_bank = None

        if self.enable_speculator_banks and self.speculator_banks:
            spec_port_by_b: Dict[str, int] = {sb: 0 for sb in self.speculator_banks}
            for c_sp_e in self.citizens.values():
                if not c_sp_e.alive:
                    continue
                sp_d_e = c_sp_e.spec_unsec_debt_cents + c_sp_e.spec_pawn_debt_cents
                if sp_d_e > 0:
                    b_e = c_sp_e.spec_loan_bank if (c_sp_e.spec_loan_bank in self.speculator_banks) else c_sp_e.bank
                    if b_e in spec_port_by_b:
                        spec_port_by_b[b_e] += sp_d_e
            for sb_e in list(self.speculator_banks):
                wo_e = spec_bank_q_wo.get(sb_e, 0)
                port_e = spec_port_by_b.get(sb_e, 0)
                if port_e > 0 or wo_e > 0:
                    q_loss_sp = min(0.15, wo_e / float(max(100_00, port_e + wo_e)))
                    self.spec_bank_loss_ema[sb_e] = (
                        0.80 * self.spec_bank_loss_ema.get(sb_e, 0.05) + 0.20 * (4.0 * q_loss_sp)
                    )

        # Record quarterly outlay estimates, retire surplus T-bills (BOTH Treasury modes!), and pay Zero-Debt UBI!
        ts_s6 = self.town_scale
        self._last_q_non_interest_outlays_cents = max(int(round(50_000_00 * ts_s6)), gov_outlays_cents - tbill_interest_cents)
        self._last_q_mandatory_step6_cents = max(int(round(20_000_00 * ts_s6)), pensions_ui_cents)
        self._last_q_total_outlays_cents = max(int(round(50_000_00 * ts_s6)), gov_outlays_cents)
        surplus_thresh = max(int(round(60_000_00 * ts_s6)), int(round(0.75 * self._last_q_non_interest_outlays_cents)))
        self._retire_treasury_surplus(surplus_thresh)

        # Zero-Debt UBI Surplus Distribution: once Treasury debt == $0 and TSA exceeds lean working buffer,
        # distribute excess surplus evenly across all living adult citizens as a tax-free UBI dividend!
        if (-self.ledger.get("Treasury", "tbill_liab")) == 0:
            target_tsa_ubi = max(int(round(75_000_00 * ts_s6)), int(round(0.85 * self._last_q_non_interest_outlays_cents)))
            ubi_surplus = self.ledger.get("Treasury", "tsa_fed") - target_tsa_ubi
            live_ubi = [c for c in self.citizens.values() if c.alive]
            if live_ubi and ubi_surplus >= 1_00 * len(live_ubi):
                per_adult_ubi = ubi_surplus // len(live_ubi)
                for uc in live_ubi:
                    paid_ubi = self._gov_pay(uc.hid, uc.bank, per_adult_ubi)
                    uc.last_net_cents += paid_ubi
                    self.last_ubi_cents += paid_ubi
                    gov_outlays_cents += paid_ubi
                self.last_ubi_per_adult_cents = per_adult_ubi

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
                    if s_firm.sector == "FOOD":
                        s_firm.deduct_food(q, mode="general")
                    else:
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

        # Under Gold Standard: households holding physical gold coins spend/redeposit just enough
        # into bank deposits whenever cash falls below basic subsistence needs (never starve holding gold!)
        if self.monetary_regime == "gold_standard":
            subs_floor_g = int(round(1.65 * natural_wage_cents))
            for c_g in self.citizens.values():
                if not c_g.alive or c_g.gold_coin_oz <= 0.0:
                    continue
                dep_g = self.ledger.get(c_g.hid, "deposit")
                if dep_g < subs_floor_g:
                    need_g = subs_floor_g - dep_g
                    coin_val_g = int(round(c_g.gold_coin_oz * self.gold_mint_price_cents))
                    conv_g = min(need_g, coin_val_g)
                    if conv_g > 0:
                        oz_g = min(c_g.gold_coin_oz, conv_g / float(self.gold_mint_price_cents))
                        self.ledger.post([
                            (c_g.hid, "deposit", +conv_g), (c_g.bank, "deposit_liab", -conv_g),
                            (c_g.bank, "reserves", +conv_g), ("Fed", "reserve_liab", -conv_g),
                        ])
                        c_g.gold_coin_oz = max(0.0, c_g.gold_coin_oz - oz_g)
                        self.fed_gold_oz += oz_g
                        if c_g.gold_coin_oz < 1e-6:
                            self.fed_gold_oz += c_g.gold_coin_oz
                            c_g.gold_coin_oz = 0.0
                        self.last_gold_hoard_net_cents -= conv_g

        # Trailing 20-quarter real food price benchmark & FINANCE_BIZ commodity merchant ask schedule
        cur_rfp = p_food / max(1.0, float(avg_unskilled_w))
        bench_rfp = (
            sum(self.real_food_price_hist) / len(self.real_food_price_hist)
            if self.real_food_price_hist
            else cur_rfp
        )
        town_sub_food_u = sum(
            0.78 * (1.0 + 0.45 * len(c_sub.dependents_qtrs))
            for c_sub in self.citizens.values()
            if c_sub.alive
        )
        town_comfort_food_u = sum(
            0.96 * (1.0 + 0.45 * len(c_sub.dependents_qtrs))
            for c_sub in self.citizens.values()
            if c_sub.alive
        )
        tot_farm_food_start = sum(f_f.inventory for f_f in self.firms.values() if f_f.sector == "FOOD")
        farm_shortage_mkt = tot_farm_food_start < 1.00 * town_sub_food_u
        farm_tight_mkt = tot_farm_food_start < 1.02 * town_comfort_food_u
        food_price_spike = (len(self.real_food_price_hist) >= 3) and (cur_rfp > 1.06 * bench_rfp)
        food_price_cheap = (len(self.real_food_price_hist) >= 3) and (cur_rfp < 0.94 * bench_rfp)

        # Quarterly log food-price growth history (8Q window) & 1-quarter-ahead AR(1) extrapolation signal
        # Zero behavioral effect when food_price_extrapolation=False (logged for telemetry only).
        prev_fp_c = getattr(self, "_prev_food_price_cents", None)
        if prev_fp_c is not None and prev_fp_c > 0:
            food_p_growth_q = math.log(max(1, p_food) / float(prev_fp_c))
            self.food_price_growth_history.append(food_p_growth_q)
            if len(self.food_price_growth_history) > 8:
                del self.food_price_growth_history[:-8]
        self._prev_food_price_cents = max(1, int(p_food))
        if len(self.food_price_growth_history) >= 3:
            raw_exp_fp = sac_ar1_forecast(self.food_price_growth_history, 0.0, window=8)
        elif self.food_price_growth_history:
            raw_exp_fp = self.food_price_growth_history[-1]
        else:
            raw_exp_fp = 0.0
        exp_food_p_growth_q = max(-0.50, min(0.80, raw_exp_fp))
        self.last_exp_food_p_growth_q = exp_food_p_growth_q

        merchant_ask_cents: Dict[str, int] = {}
        n_fin_merch = max(1, sum(1 for x in self.firms.values() if x.sector == "FINANCE_BIZ"))
        tot_merch_grain_71 = sum(
            mf.grain_stock for mf in self.firms.values()
            if mf.sector == "FINANCE_BIZ" and mf.grain_stock > 0.0
        )
        tot_heirloom_start_71 = (
            sum(f_f.heirloom_inv for f_f in self.firms.values() if f_f.sector == "FOOD")
            if self.enable_v60_heirloom
            else 0.0
        )
        supply_famine_flag_71 = (tot_farm_food_start + tot_heirloom_start_71 + tot_merch_grain_71) < town_sub_food_u
        farm_deficit_ratio_71 = max(0.0, (town_sub_food_u - tot_farm_food_start) / max(1.0, town_sub_food_u))
        merch_depl_71 = max(0.0, 1.0 - tot_merch_grain_71 / max(1.0, 1.5 * town_sub_food_u))
        deep_scarcity_mult_71 = (
            1.0
            + 2.8 * farm_deficit_ratio_71
            + 4.5 * (farm_deficit_ratio_71 ** 2)
            + 1.2 * merch_depl_71 * farm_deficit_ratio_71
        )
        if deep_fut_on:
            for mf in self.firms.values():
                if mf.sector == "FINANCE_BIZ" and mf.grain_stock > 0.05:
                    cost_basis = mf.grain_avg_cost_cents if mf.grain_avg_cost_cents > 0.0 else float(p_food)
                    carry_q_m = SPOIL_FOOD_STAPLE + (self._loan_rate(mf.bank) / 4.0)
                    if farm_deficit_ratio_71 > 0.0:
                        # True Joseph-in-Egypt uncapped scarcity clearing ask (NO 1.04x cap!)
                        ask_m = max(
                            1,
                            int(round(p_food * deep_scarcity_mult_71)),
                            int(round(cost_basis * (1.0 + carry_q_m + 0.05))),
                        )
                        merchant_ask_cents[mf.fid] = ask_m
                    elif tot_farm_food_start < 1.05 * town_sub_food_u:
                        # Narrow buffer below 1.05x subsistence: smooth scarcity clearing ramp
                        tight_ex = max(0.0, (1.05 * town_sub_food_u - tot_farm_food_start) / max(1.0, town_sub_food_u))
                        ask_m = max(1, int(round(p_food * (1.0 + 2.2 * tight_ex))))
                        if ask_m >= int(round(cost_basis * (1.0 + carry_q_m + 0.04))):
                            merchant_ask_cents[mf.fid] = ask_m
                    elif food_price_spike:
                        # Real price spike with adequate farm shelves: capture scarcity spread above carry
                        spike_ex = max(0.0, (cur_rfp / max(1e-6, bench_rfp)) - 1.06)
                        ask_m = max(1, int(round(p_food * (1.0 + 1.6 * spike_ex))))
                        if ask_m >= int(round(cost_basis * (1.0 + carry_q_m + 0.08))):
                            merchant_ask_cents[mf.fid] = ask_m
                    elif p_food >= int(round(cost_basis * (1.0 + carry_q_m + 0.08))):
                        # Normal/glut quarter: only sell if spot clearly beats full carry + 8% margin
                        merchant_ask_cents[mf.fid] = max(1, int(round(p_food * 1.02)))
                    elif mf.grain_stock > 3.25 * (town_sub_food_u / float(n_fin_merch)):
                        # Trim only excess stock above 3.25-quarter strategic drought reserve
                        merchant_ask_cents[mf.fid] = max(1, int(round(p_food * 1.02)))
        else:
            for mf in self.firms.values():
                if mf.sector == "FINANCE_BIZ" and mf.grain_stock > 0.05:
                    cost_basis = mf.grain_avg_cost_cents if mf.grain_avg_cost_cents > 0.0 else float(p_food)
                    if food_price_spike:
                        # Active arbitrage during real food price spikes: undercut panic farm spikes slightly
                        ask_m = max(1, int(round(p_food * 0.97)))
                        if ask_m >= int(round(cost_basis * 1.02)) or farm_tight_mkt:
                            merchant_ask_cents[mf.fid] = ask_m
                    elif farm_shortage_mkt:
                        # Acute farm shortage: stand ready at slight premium above farm-gate so farms clear first (preserving price signal!) while preventing starvation
                        merchant_ask_cents[mf.fid] = max(1, int(round(p_food * 1.04)))
                    elif (cur_rfp >= 1.02 * bench_rfp) and (p_food >= int(round(cost_basis * 1.12))):
                        # Disciplined real-above-benchmark take-profit
                        merchant_ask_cents[mf.fid] = max(1, int(round(p_food * 1.01)))
                    elif getattr(self, "enable_grain_futures", True) and (not food_price_cheap) and (
                        p_food >= int(round(cost_basis * 1.04))
                        or mf.grain_stock > 1.20 * (town_sub_food_u / float(n_fin_merch))
                    ):
                        # Futures dealers turn over delivered grain at normal commercial distribution margin (preventing idle warehouse spoilage)
                        merchant_ask_cents[mf.fid] = max(1, int(round(p_food * 1.01)))

        def buy_food(
            hh: CitizenV5,
            want: float,
            budget: int,
            mode: str = "general",
            allow_merchants: bool = True,
            include_tail: bool = False,
        ) -> float:
            """
            Unified FOOD & FINANCE_BIZ commodity-merchant buyer:
              - mode='perish': strictly from farms' high-spoilage `food_perish_inv`
              - mode='staple': from farms' low-spoilage `food_staple_inv` + active selling merchants
              - mode='general': immediate consumption from farms (`deduct_food(..., 'general')`) + active selling merchants,
                with emergency merchant fallback if farms run dry during shortages.
            """
            if want <= 1e-4 or budget <= 0:
                return 0.0
            cands: List[Tuple[bool, FirmV5, float, int]] = []
            for f_f in sec_pool["FOOD"]:
                if mode == "perish":
                    av_f = f_f.food_perish_inv
                elif mode == "staple":
                    av_f = f_f.food_staple_inv
                else:
                    av_f = f_f.inventory
                if av_f > 1e-4:
                    cands.append((False, f_f, av_f, f_f.price_cents))
            if allow_merchants and mode != "perish" and merchant_ask_cents:
                for m_fid, m_ask in merchant_ask_cents.items():
                    mf_s = self.firms.get(m_fid)
                    if mf_s is not None and mf_s.grain_stock > 1e-4:
                        cands.append((True, mf_s, mf_s.grain_stock, m_ask))

            got = 0.0
            if cands:
                k_samp = 7 if include_tail else 5
                if len(cands) > k_samp:
                    pool_c = self.rng.sample(cands, k_samp)
                    if include_tail:
                        picked_fids = {(it[0], it[1].fid) for it in pool_c}
                        tail_c = [it for it in cands if (it[0], it[1].fid) not in picked_fids]
                    else:
                        tail_c = []
                else:
                    pool_c = cands
                    tail_c = []
                p_min_c = max(100, min(it[3] for it in pool_c))
                scored_c: List[Tuple[float, Tuple[bool, FirmV5, float, int]]] = []
                for it in pool_c:
                    u_r = max(1e-9, min(1.0 - 1e-9, self.rng.random()))
                    gumbel = -math.log(-math.log(u_r))
                    v_s = 0.25 * math.log(0.5 + min(12.0, it[2])) - 6.5 * ((it[3] - p_min_c) / p_min_c)
                    scored_c.append((v_s + gumbel, it))
                scored_c.sort(key=lambda x: x[0], reverse=True)
                ordered_c = [it for _, it in scored_c] + tail_c

                for is_m, s_firm, _, unit_p in ordered_c:
                    if want - got <= 1e-4 or budget <= 0:
                        break
                    if is_m:
                        av_now = s_firm.grain_stock
                    elif mode == "perish":
                        av_now = s_firm.food_perish_inv
                    elif mode == "staple":
                        av_now = s_firm.food_staple_inv
                    else:
                        av_now = s_firm.inventory
                    if av_now <= 1e-4:
                        continue
                    cash = min(budget, self.ledger.get(hh.hid, "deposit"))
                    q = min(want - got, av_now, cash / max(1, unit_p))
                    cost = int(round(q * unit_p))
                    if q > 1e-5 and cost > 0 and self._transfer(hh.hid, hh.bank, s_firm.fid, s_firm.bank, cost):
                        if is_m:
                            s_firm.grain_stock = max(0.0, s_firm.grain_stock - q)
                            cogs_m = int(round(q * s_firm.grain_avg_cost_cents))
                            firm_rev[s_firm.fid] = firm_rev.get(s_firm.fid, 0) + cost
                            units_sold[s_firm.fid] = units_sold.get(s_firm.fid, 0.0) + q
                            firm_grain_rev[s_firm.fid] = firm_grain_rev.get(s_firm.fid, 0) + cost
                            firm_grain_units_sold[s_firm.fid] = firm_grain_units_sold.get(s_firm.fid, 0.0) + q
                            firm_grain_cogs[s_firm.fid] = firm_grain_cogs.get(s_firm.fid, 0) + cogs_m
                            self.last_merchant_grain_sold_u += q
                            self.last_merchant_grain_rev_cents += cost
                            if s_firm.grain_stock <= 1e-6:
                                s_firm.grain_stock = 0.0
                                s_firm.grain_avg_cost_cents = 0.0
                        else:
                            s_firm.deduct_food(q, mode=mode)
                            firm_rev[s_firm.fid] += cost
                            units_sold[s_firm.fid] += q
                        budget -= cost
                        got += q

            # Emergency shortage fallback: if immediate consumption went unfilled, any merchant holding grain releases at market/scarcity price
            if mode == "general" and allow_merchants and want - got > 1e-3 and budget > 0:
                em_merch = [
                    mf_e for mf_e in self.firms.values()
                    if mf_e.sector == "FINANCE_BIZ" and mf_e.grain_stock > 1e-4
                ]
                if em_merch:
                    self.rng.shuffle(em_merch)
                    if deep_fut_on:
                        tot_rem_mg = sum(m_x.grain_stock for m_x in em_merch)
                        rem_depl = max(0.0, 1.0 - tot_rem_mg / max(1.0, 1.5 * town_sub_food_u))
                        em_mult = max(deep_scarcity_mult_71, 1.15 + 1.6 * rem_depl)
                        em_ask = max(1, int(round(p_food * em_mult)))
                    else:
                        em_ask = max(1, p_food)
                    for mf_e in em_merch:
                        if want - got <= 1e-4 or budget <= 0:
                            break
                        cash = min(budget, self.ledger.get(hh.hid, "deposit"))
                        unit_em = (
                            max(em_ask, int(round((mf_e.grain_avg_cost_cents if mf_e.grain_avg_cost_cents > 0.0 else float(p_food)) * 1.08)))
                            if deep_fut_on
                            else em_ask
                        )
                        q = min(want - got, mf_e.grain_stock, cash / max(1, unit_em))
                        cost = int(round(q * unit_em))
                        if q > 1e-5 and cost > 0 and self._transfer(hh.hid, hh.bank, mf_e.fid, mf_e.bank, cost):
                            mf_e.grain_stock = max(0.0, mf_e.grain_stock - q)
                            cogs_e = int(round(q * mf_e.grain_avg_cost_cents))
                            firm_rev[mf_e.fid] = firm_rev.get(mf_e.fid, 0) + cost
                            units_sold[mf_e.fid] = units_sold.get(mf_e.fid, 0.0) + q
                            firm_grain_rev[mf_e.fid] = firm_grain_rev.get(mf_e.fid, 0) + cost
                            firm_grain_units_sold[mf_e.fid] = firm_grain_units_sold.get(mf_e.fid, 0.0) + q
                            firm_grain_cogs[mf_e.fid] = firm_grain_cogs.get(mf_e.fid, 0) + cogs_e
                            self.last_merchant_grain_sold_u += q
                            self.last_merchant_grain_rev_cents += cost
                            if mf_e.grain_stock <= 1e-6:
                                mf_e.grain_stock = 0.0
                                mf_e.grain_avg_cost_cents = 0.0
                            budget -= cost
                            got += q
            return got

        rental_providers: List[List[Any]] = []
        total_rental_supply = 0.0
        for ll in self.citizens.values():
            if not ll.alive:
                continue
            r_stk = getattr(ll, "rental_housing_stock", 0.0)
            if r_stk > 0.0:
                ll.rental_housing_stock = r_stk * (1.0 - self.depr_housing)
                if ll.rental_housing_stock > 0.05:
                    rental_providers.append([ll, ll.rental_housing_stock])
                    total_rental_supply += ll.rental_housing_stock

        # Build decentralized whole-home order book with persistent individual ask prices & quarters-on-market markdowns
        whole_home_listings: List[Dict[str, Any]] = []
        spare_room_rental_supply = 0.0
        used_lux_sellers: List[List[Any]] = []
        btl_fire_sale_listings = 0

        if self.market_clearing_treasury:
            # Fast O(1) liquid secondary-buyer pool for Step 7 citizen T-bill redemptions (sorted ascending so .pop() hits richest first)
            liq_sec_thr = int(1.60 * natural_wage_cents) + 100_00
            liq_cands_7 = [
                (self.ledger.get(c_lb.hid, "deposit"), c_lb.hid)
                for c_lb in self.citizens.values()
                if c_lb.alive and self.ledger.get(c_lb.hid, "deposit") > liq_sec_thr
            ]
            liq_cands_7.sort(key=lambda it: it[0])
            self._tb_sec_buyer_pool = [h for _, h in liq_cands_7[-max(180, int(round(180 * self.town_scale))):]]
        else:
            self._tb_sec_buyer_pool = None

        for c in self.citizens.values():
            if not c.alive:
                continue
            c_tb_pre = self.ledger.get(c.hid, "tbills")
            if c_tb_pre > 0 and self.ledger.get(c.hid, "deposit") < int(0.95 * natural_wage_cents):
                self._redeem_citizen_tbills(c.hid, min(c_tb_pre, int(1.6 * natural_wage_cents)))
            c.housing_stock *= (1.0 - self.depr_housing)
            c.extra_whole_homes = [h * (1.0 - self.depr_housing) for h in c.extra_whole_homes if h * (1.0 - self.depr_housing) >= 0.25]
            c.luxury_goods_stock *= (1.0 - DEPR_LUXURY)
            c.last_luxury_service_u = 0.0

            has_active_listing = False
            cur_dep_c = self.ledger.get(c.hid, "deposit")
            cur_mort_c = -self.ledger.get(c.hid, "mortgage_liab")

            # A. Leveraged BTL owners under ICR squeeze or negative leverage carry actively deleverage via fire-sale listing
            if c.rental_housing_stock >= 1.15 and cur_mort_c > int(0.35 * self.house_price_cents):
                btl_r_now = self._mortgage_rate(c.bank) + 0.004
                q_btl_serv = int(round(cur_mort_c * (btl_r_now / 4.0 + 1.0 / 120.0)))
                est_q_rent = int(round(c.rental_housing_stock * self.rent_price_cents * 0.88))
                est_net_yield = (4.0 * self.rent_price_cents * 0.88) / max(100, self.house_price_cents) - 4.0 * self.depr_housing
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
            if c.rental_housing_stock < 0.25 and c.housing_stock >= 1.45:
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
        rent_total_cents = 0
        rent_evaded_cents = 0
        rent_tax_lost_est_cents = 0
        rent_discount_cents = 0
        ll_marg_tax_weighted = 0.0
        if ev_rent_carry_map:
            ev_rent_carry_map.clear()
        if ev_fine_carry_map:
            ev_fine_carry_map.clear()
        resale_units_traded = 0.0
        whole_homes_resold, luxury_home_upgrades = 0, 0
        used_lux_traded_u, total_lux_serv_u = 0.0, 0.0
        pub_health_shield = math.exp(-0.029 * (got_pub_med / self.town_scale))
        epidem = (0.035 * pub_health_shield) if self.rng.random() < 0.08 else 0.0

        # Engineering frontier R&D (MACHINERY + LUXURY) continuously slows durable luxury-good saturation
        eng_tech_frontier = (
            1.0
            + 0.50 * (self.intra_frontier["MACHINERY"] + self.intra_frontier["LUXURY"])
            + 0.25 * (self.pub_cross_base["MACHINERY"] + self.pub_cross_base["LUXURY"])
        )
        # Option C (fed_backstop=True): sustained Fed monetization drives mass consumption inflation & rich real-asset flight
        monet_flight = (
            min(1.0, self._tbill_monet_ema * 2.5)
            if (self.market_clearing_treasury and self.fed_backstop and self._tbill_monet_ema > 0.01)
            else 0.0
        )

        # Direct Household-to-Household Part-Time Personal Service Market (tutors, advisors, artisans, caregiving)
        hh_service_providers: List[List[Any]] = []
        for p_c in self.citizens.values():
            if not p_c.alive or p_c.retired or p_c.apprentice_in is not None:
                continue
            if self.enable_active_survival:
                min_h_prov = (
                    0.30
                    if (
                        p_c.employed_at is None
                        or p_c.nutrition < 0.85
                        or self.ledger.get(p_c.hid, "deposit") < int(0.75 * natural_wage_cents)
                    )
                    else 0.45
                )
                if p_c.health < min_h_prov:
                    continue
            elif p_c.health < 0.45:
                continue
            spare_cap = 1.0 if p_c.employed_at is None else max(0.0, 1.0 - 0.65 * p_c.work_hours_frac)
            eff_cap = spare_cap * p_c.health
            if eff_cap < 0.08:
                continue
            edu_score = p_c.literacy * (1.35 if p_c.guild != "UNSKILLED" else 1.0)
            unit_p_hh = max(10_00, int(round(0.45 * natural_wage_cents * (0.75 + 0.65 * edu_score))))
            hh_service_providers.append([p_c, eff_cap, edu_score, unit_p_hh])
        self.rng.shuffle(hh_service_providers)
        hh_serv_high_edu = [row for row in hh_service_providers if row[2] >= 0.90]
        avg_prov_edu = (
            sum(row[2] for row in hh_service_providers) / len(hh_service_providers)
            if hh_service_providers
            else 0.85
        )
        if self.enable_gig_clearing:
            ref_gig_base = (
                self.last_hh_serv_clear_price_cents
                if self.quarter > 1
                else max(10_00, int(round(0.45 * natural_wage_cents)))
            )
            avg_hh_serv_price = max(10_00, int(round(ref_gig_base * (0.75 + 0.65 * avg_prov_edu))))
        else:
            avg_hh_serv_price = (
                sum(row[3] for row in hh_service_providers) / len(hh_service_providers)
                if hh_service_providers
                else max(10_00, int(round(0.55 * natural_wage_cents)))
            )
        hh_service_providers_used: set[str] = set()
        hh_prov_row_map: Dict[str, List[Any]] = {row[0].hid: row for row in hh_service_providers}
        hh_prov_cursor = 0
        hh_hi_cursor = 0

        # Precompute normalized relative prices & best risk-adjusted real return for Stone-Geary / CES savings-consumption choice
        rp_food = max(1e-6, p_food / float(SECTOR_INIT_PRICE_CENTS["FOOD"]))
        rp_energy = max(1e-6, p_energy / float(SECTOR_INIT_PRICE_CENTS["ENERGY"]))
        rp_tex = max(1e-6, p_tex / float(SECTOR_INIT_PRICE_CENTS["TEXTILES"]))
        rp_lux = max(1e-6, p_lux / float(SECTOR_INIT_PRICE_CENTS["LUXURY"]))
        rp_lux_used = max(1e-6, p_lux_used / float(SECTOR_INIT_PRICE_CENTS["LUXURY"]))
        rp_fin = max(1e-6, p_fin / float(SECTOR_INIT_PRICE_CENTS["FINANCE_BIZ"]))
        rp_hh_serv = max(1e-6, avg_hh_serv_price / max(100.0, 0.55 * float(SECTOR_INIT_PRICE_CENTS["FINANCE_BIZ"])))
        eff_real_return = best_real_return + 0.35 * fwd_rate_delta
        rp_save = max(1e-12, math.exp(max(-50.0, min(50.0, -4.2 * eff_real_return))))
        med_cov_sum, med_sick_cnt = 0.0, 0

        live_hids = [k for k, v in self.citizens.items() if v.alive]
        self.rng.shuffle(live_hids)
        heirloom_pool_7a: List[FirmV5] = []
        if self.enable_v60_heirloom:
            for c_rh in self.citizens.values():
                if c_rh.alive:
                    c_rh.last_heirloom_u = 0.0
            heirloom_pool_7a = sorted(
                [f_h for f_h in self.firms.values() if f_h.sector == "FOOD" and f_h.heirloom_inv > 0.05],
                key=lambda x: (x.heirloom_price_cents, x.fid),
            )
        step7_ctx: Dict[str, Tuple[float, float, int, float, float, int, int, int, int, int]] = {}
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

            cur_dep_init = self.ledger.get(hid, "deposit")
            cur_tb_init = self.ledger.get(hid, "tbills")
            cur_cb_init = self.ledger.get(hid, "corp_bonds")
            fin_wealth_init = cur_dep_init + cur_tb_init + cur_cb_init
            nw_c = self._citizen_net_worth_cents(c)
            nw_ratio = max(0.0, nw_c / max(100.0, 4.0 * natural_wage_cents))
            mass_weight = 1.0 / (1.0 + 0.12 * nw_ratio)
            hi_wealth_weight = 1.0 - mass_weight

            # Wealth-tapering liquid MPC (mass/moderate-wealth households drive goods inflation; ultra-wealthy shift into real assets & skilled services)
            prec_buf_mult = max(0.25, 0.70 - 0.42 * monet_flight * mass_weight)
            min_prec_floor = int(prec_buf_mult * natural_wage_cents)
            mpc_dep = (0.14 / (1.0 + 0.05 * nw_ratio)) + 0.24 * monet_flight * mass_weight
            mpc_bond = 0.035 / (1.0 + 0.06 * nw_ratio)
            flow_super = max(0, c.last_net_cents - sub_goods_cost - est_shelter_sub)
            wealth_super = (
                int(mpc_dep * max(0, cur_dep_init - sub_goods_cost - est_shelter_sub - int((1.65 - 0.90 * monet_flight * mass_weight) * natural_wage_cents)))
                + int(mpc_bond * (cur_tb_init + cur_cb_init))
            )
            max_liquid_avail = max(0, cur_dep_init - sub_goods_cost - est_shelter_sub - min_prec_floor)
            pre_super_cash = min(max_liquid_avail, flow_super + wealth_super)
            ces_extra_food_bgt, ces_extra_en_bgt, ces_extra_tex_bgt = 0, 0, 0
            ces_lu_bgt, ces_ln_bgt, ces_sl_bgt, ces_sf_bgt, ces_shh_bgt = 0, 0, 0, 0, 0
            dur_gap_frac = 1.0
            disp_ratio = 0.0

            if pre_super_cash > 15_00:
                disp_ratio = (pre_super_cash + max(0, fin_wealth_init - min_prec_floor) * (0.18 / (1.0 + 0.03 * nw_ratio))) / max(100.0, 1.4 * natural_wage_cents)
                # Slower concave luxury-good saturation expanded continuously by Engineering frontier R&D!
                sat_goods_scale = 7.50 * fam_eq * max(1.0, 0.80 + 0.40 * disp_ratio) * (eng_tech_frontier ** 1.35)
                dur_gap_frac = 1.0 / (1.0 + (c.luxury_goods_stock / max(1.0, sat_goods_scale)))

                basic_ex_scale = 0.35 + 0.65 * mass_weight
                w_food_ex = 0.22 * basic_ex_scale
                w_energy_ex = 0.10 * basic_ex_scale
                w_tex_ex = 0.24 * basic_ex_scale * max(0.0, 1.25 - ((c.wardrobe_stock + sub_tex_u) / fam_eq))
                used_pref = max(0.12, 1.0 - 0.28 * min(2.5, disp_ratio))
                w_lux_used = (0.48 * dur_gap_frac * used_pref) if used_lux_sellers else 0.0
                w_lux_new = 0.78 * dur_gap_frac * (0.55 + 0.45 * min(2.0, disp_ratio))
                # Slower logarithmic saturation on firm luxury services & high-education FINANCE_BIZ / direct HH personal services
                rich_flight_svc = 1.0 + 0.65 * monet_flight * hi_wealth_weight
                w_serv_lux = 0.42 * math.log1p(0.85 * disp_ratio) * rich_flight_svc
                w_serv_fin = 0.38 * math.log1p(1.10 * disp_ratio) * rich_flight_svc
                w_serv_hh = (
                    0.36 * avg_prov_edu * math.log1p(1.25 * disp_ratio) * rich_flight_svc
                    if hh_service_providers
                    else 0.0
                )

                runway_now = fin_wealth_init / max(100.0, float(natural_wage_cents))
                prec_motive = 0.75 / (1.0 + 0.40 * runway_now)
                # Explicit lifecycle & return-driven savings preference (stronger for working-age & middle-wealth savers)
                mid_wealth_boost = 0.35 if (not c.retired and 1.2 <= runway_now <= 18.0) else 0.0
                lifecycle_motive = (0.35 if not c.retired else 0.08) + mid_wealth_boost + 3.0 * max(0.0, eff_real_return)
                if c.housing_stock < 0.20 and c.employed_at is not None:
                    target_dp = 0.22 * max(1.0, fam_eq) * self.house_price_cents
                    dp_progress = min(1.2, (cur_dep_init + cur_tb_init) / max(100.0, target_dp))
                    dp_motive = 1.25 * max(0.0, 1.08 - 0.78 * dp_progress)
                else:
                    dp_motive = 0.0
                hank_fwd_motive = (
                    8.0 * policy_vol
                    + 2.0 * max(0.0, fwd_tax_delta)
                    + 1.2 * max(0.0, ann_tax_jump)
                    + 4.0 * max(0.0, fwd_rate_delta)
                )
                w_save_raw = max(0.25, 0.35 + lifecycle_motive + prec_motive + dp_motive + hank_fwd_motive)
                # Under Option C monetization flight, moderate-wealth households spend down cash faster into real goods!
                w_save = max(0.12, w_save_raw * max(0.25, 1.0 - 0.68 * monet_flight * mass_weight))

                t_food = w_food_ex * (rp_food ** -0.55)
                t_en = w_energy_ex * (rp_energy ** -0.55)
                t_tex = w_tex_ex * (rp_tex ** -0.55)
                t_lu = w_lux_used * (rp_lux_used ** -0.55)
                t_ln = w_lux_new * (rp_lux ** -0.55)
                t_sl = w_serv_lux * (rp_lux ** -0.55)
                t_sf = w_serv_fin * (rp_fin ** -0.55)
                t_shh = w_serv_hh * (rp_hh_serv ** -0.55)
                t_sv = w_save * (rp_save ** -0.55)
                tot_ces = max(1e-9, t_food + t_en + t_tex + t_lu + t_ln + t_sl + t_sf + t_shh + t_sv)
                ces_cons_shares.append(1.0 - (t_sv / tot_ces))

                ces_extra_food_bgt = int(pre_super_cash * (t_food / tot_ces))
                ces_extra_en_bgt = int(pre_super_cash * (t_en / tot_ces))
                ces_extra_tex_bgt = int(pre_super_cash * (t_tex / tot_ces))
                ces_lu_bgt = int(pre_super_cash * (t_lu / tot_ces))
                ces_ln_bgt = int(pre_super_cash * (t_ln / tot_ces))
                ces_sl_bgt = int(pre_super_cash * (t_sl / tot_ces))
                ces_sf_bgt = int(pre_super_cash * (t_sf / tot_ces))
                ces_shh_bgt = int(pre_super_cash * (t_shh / tot_ces))

            # Execute unified (subsistence + CES above-subsistence) FOOD (with pantry buffering & merchant supply), ENERGY, TEXTILES
            want_food_tot = sub_food_u + min(0.26 * fam_eq, ces_extra_food_bgt / max(100, p_food))
            if deep_fut_on and (farm_deficit_ratio_71 > 0.0 or merchant_ask_cents):
                top_ask_71 = max(p_food, max(merchant_ask_cents.values(), default=p_food))
                sub_food_cap_c = max(int(round(sub_food_u * p_food * 1.25)), int(round(sub_food_u * top_ask_71 * 1.05)))
                bgt_food_tot = min(cur_dep_init, sub_food_cap_c + ces_extra_food_bgt)
                if cur_dep_init <= sub_food_cap_c:
                    bgt_food_tot = cur_dep_init
            else:
                bgt_food_tot = min(cur_dep_init, int(round(sub_food_u * p_food * 1.25)) + ces_extra_food_bgt)
                if cur_dep_init <= int(round(sub_food_u * p_food * 1.25)):
                    bgt_food_tot = cur_dep_init

            eaten = 0.0
            pantry_used_hh = 0.0
            # 1) FIFO perishable fridge rotation (eat older perishables before buying, heavier when prices spike or market is tight)
            if c.pantry_perish > 1e-4:
                rot_frac = 0.80 if (food_price_spike or farm_shortage_mkt) else (0.45 if farm_tight_mkt else 0.25)
                draw_p1 = min(c.pantry_perish, want_food_tot * rot_frac)
                c.pantry_perish = max(0.0, c.pantry_perish - draw_p1)
                eaten += draw_p1
                pantry_used_hh += draw_p1
            # 1B) v6.0 Heirloom Gardens Luxury-Food Shopping: counts 1-for-1 as BOTH nutrition AND a new luxury (+0.015 health)!
            if (
                self.enable_v60_heirloom
                and heirloom_pool_7a
                and pre_super_cash > 15_00
                and disp_ratio > 0.20
                and (not farm_shortage_mkt)
                and eaten < want_food_tot
            ):
                want_heir = min(0.40 * fam_eq * min(1.0, 0.45 * disp_ratio), max(0.0, want_food_tot - eaten))
                if want_heir > 0.02:
                    avg_hp_7a = sum(hf.heirloom_price_cents for hf in heirloom_pool_7a) / float(len(heirloom_pool_7a))
                    cur_dep_h = self.ledger.get(hid, "deposit")
                    bgt_heir = min(
                        max(0, cur_dep_h - min_prec_floor),
                        int(round(want_heir * avg_hp_7a * 1.25)),
                        int(round(0.25 * pre_super_cash)) + int(round(want_heir * p_food)),
                    )
                    got_heir_hh = 0.0
                    if bgt_heir >= 5_00:
                        rem_bh = bgt_heir
                        for hf in heirloom_pool_7a:
                            if want_heir - got_heir_hh <= 1e-4 or rem_bh <= 0:
                                break
                            if hf.heirloom_inv <= 1e-4:
                                continue
                            hp_u = max(1, hf.heirloom_price_cents)
                            avail_ch = min(rem_bh, self.ledger.get(hid, "deposit"))
                            q_h = min(want_heir - got_heir_hh, hf.heirloom_inv, avail_ch / float(hp_u))
                            cost_h = int(round(q_h * hp_u))
                            if q_h > 1e-5 and cost_h > 0 and self._transfer(hid, c.bank, hf.fid, hf.bank, cost_h):
                                hf.heirloom_inv = max(0.0, hf.heirloom_inv - q_h)
                                if hf.heirloom_inv < 1e-6:
                                    hf.heirloom_inv = 0.0
                                firm_rev[hf.fid] = firm_rev.get(hf.fid, 0) + cost_h
                                units_sold[hf.fid] = units_sold.get(hf.fid, 0.0) + q_h
                                rem_bh -= cost_h
                                got_heir_hh += q_h
                    if got_heir_hh > 0.0:
                        eaten += got_heir_hh
                        c.last_heirloom_u += got_heir_hh
                        self.last_heirloom_sold_u += got_heir_hh
                        bgt_food_tot = max(0, bgt_food_tot - int(round(got_heir_hh * p_food)))
            # 2) During food price spikes or bare-shelf farm shortages, stocked households draw on staple pantry instead of crowding market shelves.
            # When food_price_extrapolation=True: conserve staple pantry if expected price growth beats storage carry cost (~4%/qtr),
            # and draw down more readily if food prices are extrapolated to fall next quarter (< -2%/qtr).
            if eaten < want_food_tot and c.pantry_staple > 1e-4:
                if getattr(self, "food_price_extrapolation", False):
                    carry_q_c = SPOIL_FOOD_STAPLE + (self._deposit_rate(c.bank) / 4.0)
                    if exp_food_p_growth_q > carry_q_c:
                        pre_draw_frac = 0.0
                    elif exp_food_p_growth_q < -0.02:
                        fall_frac = min(0.75, 0.25 + 3.0 * max(0.0, -exp_food_p_growth_q - 0.02))
                        if food_price_spike or farm_shortage_mkt:
                            spike_f = (
                                min(0.75, 0.30 + 2.5 * max(0.0, (cur_rfp / max(1e-6, bench_rfp)) - 1.06))
                                if food_price_spike
                                else 0.45
                            )
                            pre_draw_frac = max(spike_f, fall_frac)
                        else:
                            pre_draw_frac = fall_frac
                    elif food_price_spike or farm_shortage_mkt:
                        pre_draw_frac = (
                            min(0.75, 0.30 + 2.5 * max(0.0, (cur_rfp / max(1e-6, bench_rfp)) - 1.06))
                            if food_price_spike
                            else 0.45
                        )
                    else:
                        pre_draw_frac = 0.0
                    if pre_draw_frac > 0.0:
                        draw_s1 = min(c.pantry_staple, (want_food_tot - eaten) * pre_draw_frac)
                        c.pantry_staple = max(0.0, c.pantry_staple - draw_s1)
                        eaten += draw_s1
                        pantry_used_hh += draw_s1
                elif food_price_spike or farm_shortage_mkt:
                    spike_frac = (
                        min(0.75, 0.30 + 2.5 * max(0.0, (cur_rfp / max(1e-6, bench_rfp)) - 1.06))
                        if food_price_spike
                        else 0.45
                    )
                    draw_s1 = min(c.pantry_staple, (want_food_tot - eaten) * spike_frac)
                    c.pantry_staple = max(0.0, c.pantry_staple - draw_s1)
                    eaten += draw_s1
                    pantry_used_hh += draw_s1
            # 3) Buy remaining immediate consumption from farms & active selling FINANCE_BIZ commodity merchants
            rem_food_want = max(0.0, want_food_tot - eaten)
            if rem_food_want > 1e-4 and bgt_food_tot > 0:
                eaten += buy_food(c, rem_food_want, bgt_food_tot, mode="general", allow_merchants=True, include_tail=True)
            # 4) Supply-shortage or cash-crunch pantry cushion: eat perishable first before it rots, then staple!
            if eaten < 0.94 * fam_eq and c.pantry_perish > 1e-4:
                draw_p2 = min(c.pantry_perish, 0.94 * fam_eq - eaten)
                c.pantry_perish = max(0.0, c.pantry_perish - draw_p2)
                eaten += draw_p2
                pantry_used_hh += draw_p2
            if eaten < sub_food_u and c.pantry_staple > 1e-4:
                draw_s2 = min(c.pantry_staple, sub_food_u - eaten)
                c.pantry_staple = max(0.0, c.pantry_staple - draw_s2)
                eaten += draw_s2
                pantry_used_hh += draw_s2
            if eaten < 0.94 * fam_eq and c.pantry_staple > 0.20 * sub_food_u:
                draw_s3 = min(c.pantry_staple - 0.20 * sub_food_u, 0.94 * fam_eq - eaten)
                if draw_s3 > 0.0:
                    c.pantry_staple = max(0.0, c.pantry_staple - draw_s3)
                    eaten += draw_s3
                    pantry_used_hh += draw_s3
            # 5) Deep Futures Joseph-in-Egypt Crisis Liquidity Cascade: households facing malnutrition liquidate T-bills /
            # corporate bonds or draw emergency bank subsistence credit (if solvent) to buy merchant grain at scarcity clearing prices!
            if deep_fut_on and eaten < sub_food_u - 1e-3:
                merch_has_g = any(
                    mf_chk.sector == "FINANCE_BIZ" and mf_chk.grain_stock > 1e-4
                    for mf_chk in self.firms.values()
                )
                if merch_has_g:
                    short_u_f = sub_food_u - eaten
                    est_em_p = max(
                        p_food,
                        int(round(p_food * max(deep_scarcity_mult_71, 1.25))),
                        max(merchant_ask_cents.values(), default=p_food),
                    )
                    need_em_c = int(round(short_u_f * est_em_p * 1.08))
                    dep_em = self.ledger.get(hid, "deposit")
                    if dep_em < need_em_c and self.ledger.get(hid, "tbills") > 0:
                        self._redeem_citizen_tbills(hid, min(self.ledger.get(hid, "tbills"), need_em_c - dep_em))
                        dep_em = self.ledger.get(hid, "deposit")
                    if dep_em < need_em_c and self.ledger.get(hid, "corp_bonds") > 0:
                        self._liquidate_citizen_corp_bonds(hid, min(self.ledger.get(hid, "corp_bonds"), need_em_c - dep_em))
                        dep_em = self.ledger.get(hid, "deposit")
                    if dep_em < need_em_c and not (
                        self.enable_speculator_banks
                        and c.spec_loan_bank is not None
                        and c.spec_loan_bank != c.bank
                    ):
                        cur_hl = -self.ledger.get(hid, "loan_liab")
                        min_car_hl = self._bank_lending_car_floor(c.bank, 0.082, 0.092)
                        if nw_c > max(100_00, cur_hl) and self._bank_car(c.bank) > min_car_hl:
                            max_hl_cap = min(int(0.45 * nw_c), int(3.0 * natural_wage_cents))
                            hl_room = max(0, max_hl_cap - cur_hl)
                            want_hl = min(need_em_c - dep_em, hl_room)
                            if want_hl >= 5_00:
                                self._create_loan(c.bank, hid, want_hl)
                                dep_em = self.ledger.get(hid, "deposit")
                    if dep_em > 0:
                        eaten += buy_food(c, short_u_f, dep_em, mode="general", allow_merchants=True, include_tail=True)
            self.last_pantry_drawn_u += pantry_used_hh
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
                    (lock_m_r - fwd_lock_urgency) / 4.0 + 0.55 * self.depr_housing - 0.45 * exp_hp_growth_q,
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
                    # Redeem T-bills if cash down payment exceeds checking deposit above subsistence buffer
                    cur_dep_hb = self.ledger.get(hid, "deposit")
                    need_tb_dp = cash_down - max(0, cur_dep_hb - int(0.8 * natural_wage_cents))
                    if need_tb_dp > 0 and self.ledger.get(hid, "tbills") > 0:
                        self._redeem_citizen_tbills(hid, min(self.ledger.get(hid, "tbills"), need_tb_dp))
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
                            if rent_cost <= 0:
                                break
                            # Exact finite-difference marginal income tax rate at landlord's actual income bracket
                            est_gross_ll = step6_non_rent_gross.get(ll_c.hid, 0) + ll_c.last_gross_cents
                            m_tax_ll = (
                                self.progressive_tax(est_gross_ll + rent_cost, self.tax_mult, natural_wage_est, self.tax_progressivity)
                                - self.progressive_tax(est_gross_ll, self.tax_mult, natural_wage_est, self.tax_progressivity)
                            ) / float(rent_cost)
                            m_tax_ll = max(0.0, min(0.95, m_tax_ll))
                            evaded_this = False
                            rent_eff = rent_cost
                            p_audit_ll = 0.0
                            if self.enable_rent_tax_evasion:
                                p_audit_ll = min(0.22, 0.04 + 0.08 * police_ratio_now)
                                expected_fine_rate = p_audit_ll * 2.5 * m_tax_ll
                                collusion_cost = 0.06
                                net_evasion_gain = m_tax_ll - expected_fine_rate - collusion_cost
                                if net_evasion_gain > 0.0:
                                    p_cheat = min(0.95, 1.0 - math.exp(-5.5 * net_evasion_gain))
                                    if self.rng.random() < p_cheat:
                                        disc_frac = min(0.18, 0.30 * net_evasion_gain)
                                        rent_eff = max(1, int(round(rent_cost * (1.0 - disc_frac))))
                                        evaded_this = True
                            if not self._transfer(hid, c.bank, ll_c.hid, ll_c.bank, rent_eff):
                                break
                            rent_total_cents += rent_eff
                            ll_marg_tax_weighted += m_tax_ll * rent_eff
                            if evaded_this:
                                # Cash-under-the-table collusion: rent_eff hidden off-the-books (NOT added to ll_c.last_gross_cents)
                                rent_evaded_cents += rent_eff
                                rent_tax_lost_est_cents += int(round(rent_eff * m_tax_ll))
                                rent_discount_cents += max(0, rent_cost - rent_eff)
                                if hasattr(self, "_evaded_rent_carry_by_hid"):
                                    self._evaded_rent_carry_by_hid[ll_c.hid] = (
                                        self._evaded_rent_carry_by_hid.get(ll_c.hid, 0) + rent_eff
                                    )
                                if self.rng.random() < p_audit_ll:
                                    ll_avail_deposit = max(0, self.ledger.get(ll_c.hid, "deposit"))
                                    fine_c = min(ll_avail_deposit, int(round(rent_eff * m_tax_ll * 2.5)))
                                    if fine_c > 0:
                                        fine_paid = self._collect_tax(ll_c.hid, fine_c)
                                        tax_rev_cents += fine_paid
                                        self.last_rent_evasion_fines_cents += fine_paid
                                        self.last_rent_evasion_catches += 1
                                        if hasattr(self, "_evaded_fine_carry_by_hid"):
                                            self._evaded_fine_carry_by_hid[ll_c.hid] = (
                                                self._evaded_fine_carry_by_hid.get(ll_c.hid, 0) + fine_paid
                                            )
                            else:
                                ll_c.last_gross_cents += rent_eff
                            leased_u += q_lease
                            rent_budget -= rent_eff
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
                if house_gap >= 0.65 and c.rental_housing_stock < 0.25:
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
                        if c.employed_at is not None and self._bank_car(c.bank) > self._bank_lending_car_floor(c.bank, 0.082, 0.082):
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
                    if house_gap >= 0.45 and c.employed_at is not None and self._bank_car(c.bank) > self._bank_lending_car_floor(c.bank, 0.082, 0.082):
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

            step7_ctx[hid] = (
                fam_eq, effective_shelter, min_prec_floor, dur_gap_frac, disp_ratio,
                ces_lu_bgt, ces_ln_bgt, ces_sl_bgt, ces_sf_bgt, ces_shh_bgt,
            )

        self.last_rent_total_cents = rent_total_cents
        self.last_rent_evaded_cents = rent_evaded_cents
        self.last_rent_tax_lost_est_cents = rent_tax_lost_est_cents
        self.last_rent_discount_cents = rent_discount_cents
        self.last_landlord_marg_tax_avg_pct = (
            round(100.0 * ll_marg_tax_weighted / float(rent_total_cents), 2)
            if rent_total_cents > 0
            else 0.0
        )

        # Pass 7A-v6.0 Natural Social & Ecological Food Resilience Buffers (Foraging, Kin Sharing & Optional Public Relief)
        # Strictly inactive with ZERO RNG / ZERO ledger calls when respective flags are False!
        if self.enable_v60_social_forage:
            # 1) Uncorrelated Wild Commons / Fisheries & Foraging Fallback (diminishing returns)
            commons_cap = 22.0 * self.town_scale
            eco_mult_fg = max(0.75, min(1.25, math.exp(0.08 * self.rng.gauss(0.0, 1.0))))
            foragers_7a: List[CitizenV5] = []
            runway_fg_thr = int(round(1.5 * natural_wage_cents))
            for hid_fg in live_hids:
                c_fg = self.citizens[hid_fg]
                if not c_fg.alive or c_fg.health < 0.35:
                    continue
                if c_fg.nutrition < 0.80:
                    foragers_7a.append(c_fg)
                elif (
                    (not c_fg.retired)
                    and c_fg.employed_at is None
                    and c_fg.apprentice_in is None
                    and c_fg.hid not in ffw_workers_set
                    and c_fg.nutrition < 0.92
                ):
                    fin_fg = (
                        self.ledger.get(c_fg.hid, "deposit")
                        + self.ledger.get(c_fg.hid, "tbills")
                        + self.ledger.get(c_fg.hid, "corp_bonds")
                    )
                    if fin_fg < runway_fg_thr:
                        foragers_7a.append(c_fg)
            if foragers_7a:
                y_per_fg = (0.65 * eco_mult_fg) / math.sqrt(1.0 + len(foragers_7a) / max(1.0, commons_cap))
                for c_fg in foragers_7a:
                    fam_eq_fg = 1.0 + 0.45 * len(c_fg.dependents_qtrs)
                    eff_fg = 0.50 if (c_fg.hid in ffw_workers_set or c_fg.employed_at is not None) else 1.0
                    got_fg = y_per_fg * eff_fg * max(0.45, c_fg.health)
                    if got_fg > 0.0:
                        full_nutr_u = 0.94 * fam_eq_fg
                        new_eaten_fg = c_fg.nutrition * full_nutr_u + got_fg
                        c_fg.nutrition = min(1.0, new_eaten_fg / full_nutr_u)
                        if new_eaten_fg > full_nutr_u:
                            c_fg.pantry_perish += (new_eaten_fg - full_nutr_u)
                        self.last_foraging_food_u += got_fg
                        self.last_foraging_adults_cnt += 1

            # 2) Extended-Family (parent_id) Kin Food Sharing (omniscient stranger charity removed; kin networks only)
            needy_kin_7a = [
                self.citizens[h_n] for h_n in live_hids
                if self.citizens[h_n].alive and self.citizens[h_n].nutrition < 0.80
            ]
            if needy_kin_7a:
                children_by_p: Dict[str, List[str]] = {}
                for c_k in self.citizens.values():
                    if c_k.alive and c_k.parent_id:
                        children_by_p.setdefault(c_k.parent_id, []).append(c_k.hid)
                est_em_p_k = max(p_food, max(merchant_ask_cents.values(), default=p_food))
                kin_cash_thr = int(round(2.5 * natural_wage_cents))

                for nc in needy_kin_7a:
                    if nc.nutrition >= 0.80:
                        continue
                    fam_eq_n = 1.0 + 0.45 * len(nc.dependents_qtrs)
                    full_n_u = 0.94 * fam_eq_n
                    need_u_n = max(0.0, 0.82 * full_n_u - nc.nutrition * full_n_u)
                    kin_ids: List[str] = []
                    if nc.parent_id and nc.parent_id != nc.hid:
                        kin_ids.append(nc.parent_id)
                    for ch_id in children_by_p.get(nc.hid, ()):
                        if ch_id != nc.hid:
                            kin_ids.append(ch_id)
                    if nc.parent_id:
                        for sib_id in children_by_p.get(nc.parent_id, ()):
                            if sib_id != nc.hid:
                                kin_ids.append(sib_id)

                    # 2a) Physical staple pantry sharing from living kin with surplus (> 0.65 * kin_sub)
                    for kid in kin_ids:
                        if need_u_n <= 0.01 or nc.nutrition >= 0.80:
                            break
                        kc = self.citizens.get(kid)
                        if kc is None or (not kc.alive) or kc.nutrition < 0.82:
                            continue
                        kin_sub = 0.78 * (1.0 + 0.45 * len(kc.dependents_qtrs))
                        surp_g = max(0.0, kc.pantry_staple - 0.65 * kin_sub)
                        if surp_g > 0.02:
                            give_g = min(need_u_n, surp_g)
                            kc.pantry_staple = max(0.0, kc.pantry_staple - give_g)
                            new_eat_n = nc.nutrition * full_n_u + give_g
                            nc.nutrition = min(1.0, new_eat_n / full_n_u)
                            need_u_n = max(0.0, need_u_n - give_g)
                            self.last_kin_food_transfers_cnt += 1

                    # 2b) Emergency cash transfer from kin with deposit > 2.5 * natural_wage_cents to buy food immediately
                    if nc.nutrition < 0.80 and need_u_n > 0.01:
                        for kid in kin_ids:
                            if need_u_n <= 0.01 or nc.nutrition >= 0.80:
                                break
                            kc = self.citizens.get(kid)
                            if kc is None or (not kc.alive) or kc.nutrition < 0.85:
                                continue
                            ex_kc = max(0, self.ledger.get(kc.hid, "deposit") - kin_cash_thr)
                            want_kc = int(round(need_u_n * est_em_p_k * 1.12))
                            give_kc = min(ex_kc, want_kc)
                            if give_kc >= 1_00 and self._transfer(kc.hid, kc.bank, nc.hid, nc.bank, give_kc):
                                got_kf = buy_food(nc, need_u_n, give_kc, mode="general", allow_merchants=True, include_tail=True)
                                if got_kf > 0.0:
                                    new_eat_n = nc.nutrition * full_n_u + got_kf
                                    nc.nutrition = min(1.0, new_eat_n / full_n_u)
                                    need_u_n = max(0.0, need_u_n - got_kf)
                                self.last_kin_food_transfers_cnt += 1

        # Pass 7A-Relief: Toggleable Targeted Means-Tested Public Emergency Food Relief (default OFF; exact $0.00 SFC!)
        if self.enable_targeted_food_relief:
            relief_cands = [
                self.citizens[h_r] for h_r in live_hids
                if self.citizens[h_r].alive
                and self.citizens[h_r].nutrition < 0.80
                and self.ledger.get(h_r, "deposit") < int(round(1.5 * natural_wage_cents))
            ]
            has_mkt_food_r = any(f.inventory > 1e-4 for f in sec_pool["FOOD"]) or any(
                mf.sector == "FINANCE_BIZ" and mf.grain_stock > 1e-4 for mf in self.firms.values()
            )
            if relief_cands and has_mkt_food_r:
                est_em_p_r = max(p_food, max(merchant_ask_cents.values(), default=p_food))
                vouch_plan: List[Tuple[CitizenV5, float, float, int]] = []
                tot_vouch_c = 0
                for rc_r in relief_cands:
                    fam_eq_r = 1.0 + 0.45 * len(rc_r.dependents_qtrs)
                    full_r_u = 0.94 * fam_eq_r
                    short_r_u = max(0.0, 0.82 * full_r_u - rc_r.nutrition * full_r_u)
                    v_c = int(round(short_r_u * est_em_p_r * 1.12))
                    if short_r_u > 0.01 and v_c >= 1_00:
                        vouch_plan.append((rc_r, short_r_u, full_r_u, v_c))
                        tot_vouch_c += v_c
                if tot_vouch_c > 0:
                    v_scale = 1.0
                    if self.market_clearing_treasury and (not self.fed_backstop):
                        self._ensure_treasury_tsa(tot_vouch_c, mandatory=True)
                        avail_tsa_r = max(0, self.ledger.get("Treasury", "tsa_fed"))
                        if avail_tsa_r < tot_vouch_c:
                            v_scale = avail_tsa_r / float(tot_vouch_c)
                    for rc_r, short_r_u, full_r_u, v_c in vouch_plan:
                        v_eff = int(math.floor(v_c * v_scale)) if v_scale < 1.0 else v_c
                        if v_eff <= 0:
                            continue
                        paid_v = self._gov_pay(rc_r.hid, rc_r.bank, v_eff)
                        if paid_v > 0:
                            gov_outlays_cents += paid_v
                            self.last_targeted_food_relief_cents += paid_v
                            got_vr = buy_food(rc_r, short_r_u, paid_v, mode="general", allow_merchants=True, include_tail=True)
                            if got_vr > 0.0:
                                rc_r.nutrition = min(1.0, (rc_r.nutrition * full_r_u + got_vr) / full_r_u)

        # Pass 7B: Toggleable Adult-Only Hazardous / Vice Luxury Markets (2x Legal vs. 5x Illegal Aversion)
        vice_tax_fines_c, vice_crime_inc = self._clear_vice_markets(
            natural_wage_cents,
            avg_unskilled_w,
            police_ratio_now,
            hh_prov_row_map,
            food_spike_divert=(self.enable_v60_livestock and livestock_scarce_s5),
        )
        tax_rev_cents += vice_tax_fines_c

        # Pass 7C: Illness + Vice Health Drag -> MEDICINE (Acute + Addiction Treatment) -> Luxury -> Gig Clearing -> Mortality & Fertility
        vice_ill_total_sum, vice_ill_n = 0.0, 0
        pub_med_access = min(0.55, 0.45 * (got_pub_med / max(1.0, 24.0 * pop_scale)))
        p_med_now = _sec_mkt_price("MEDICINE")
        gig_crime_inc = 0
        gig_crime_stolen_c = 0
        gig_buyers_7c: List[Tuple[CitizenV5, int, float, int]] = []
        new_dur_lux_map_7c: Dict[str, float] = {}

        def _run_mortality_grad_fertility(hid_m: str, c_m: CitizenV5, fam_eq_m: float, eff_sh_m: float, new_dur_m: float) -> None:
            nonlocal deaths, births
            # Mortality strictly from illness burden + acute malnutrition + tiny age-independent accident baseline
            hazard_q = (
                MORT_ACCIDENT_Q
                + MORT_K_ILL * (c_m.illness_severity ** MORT_P_ILL)
                + MORT_K_NUT * max(0.0, 0.60 - c_m.nutrition)
            )
            p_die = 1.0 - math.exp(-hazard_q)
            if self.rng.random() < p_die:
                self._settle_estate_sfc(c_m)
                deaths += 1
                return

            kept_kids: List[int] = []
            for ka in c_m.dependents_qtrs:
                if ka + 1 >= 72:
                    self._graduate_child(c_m, school_quality=school_quality_now)
                else:
                    kept_kids.append(ka + 1)
            c_m.dependents_qtrs = kept_kids

            # Fertility tied to realized luxury spending/comfort (durable luxury flow + luxury services + spacious housing)
            if getattr(c_m, "living_with_parent_id", None) is None:
                if self.enable_organic_dynamics:
                    n_kids_m = len(c_m.dependents_qtrs)
                    age_fert_m = self._bio_fertility_age_mult(c_m.age_qtrs)
                    can_kid_space = (
                        (n_kids_m < 3)
                        or (eff_sh_m >= 1.25 * (1.0 + 0.45 * (n_kids_m + 1)))
                    )
                    if age_fert_m > 0.0 and can_kid_space and c_m.nutrition >= 0.80:
                        lux_goods_flow = 0.16 * c_m.luxury_goods_stock + new_dur_m
                        lux_serv_flow = c_m.last_luxury_service_u
                        lux_house_flow = 0.32 * max(0.0, eff_sh_m - 0.90 * fam_eq_m)
                        lux_heir_flow = c_m.last_heirloom_u if self.enable_v60_heirloom else 0.0
                        lux_per_eq = (lux_goods_flow + lux_serv_flow + lux_house_flow + lux_heir_flow) / fam_eq_m
                        lux_fert_mult = 0.20 + 1.95 * (1.0 - math.exp(-1.55 * lux_per_eq))
                        dimin_desire = 0.72 ** max(0, n_kids_m - 2)
                        p_birth = 0.0175 * lux_fert_mult * c_m.health * age_fert_m * dimin_desire
                        if self.enable_vice_markets:
                            vice_fert_goods = max(0.30, 1.0 - 0.45 * c_m.vice_habit - 0.12 * min(2.0, c_m.last_vice_goods_u))
                            vice_fert_prov = max(0.35, 1.0 - 0.40 * min(1.5, c_m.last_vice_serv_prov_u))
                            vice_fert_buy = max(0.55, 1.0 - 0.25 * min(1.5, c_m.last_vice_serv_buy_u))
                            p_birth *= (vice_fert_goods * vice_fert_prov * vice_fert_buy)
                        if self.rng.random() < p_birth:
                            buy_sec(c_m, "MEDICINE", 0.35, self.ledger.get(hid_m, "deposit") // 3)
                            c_m.dependents_qtrs.append(0)
                            births += 1
                else:
                    if 80 <= c_m.age_qtrs <= 172 and len(c_m.dependents_qtrs) < 3 and c_m.nutrition >= 0.80:
                        lux_goods_flow = 0.16 * c_m.luxury_goods_stock + new_dur_m
                        lux_serv_flow = c_m.last_luxury_service_u
                        lux_house_flow = 0.32 * max(0.0, eff_sh_m - 0.90 * fam_eq_m)
                        lux_heir_flow = c_m.last_heirloom_u if self.enable_v60_heirloom else 0.0
                        lux_per_eq = (lux_goods_flow + lux_serv_flow + lux_house_flow + lux_heir_flow) / fam_eq_m
                        lux_fert_mult = 0.20 + 1.95 * (1.0 - math.exp(-1.55 * lux_per_eq))
                        p_birth = 0.0175 * lux_fert_mult * c_m.health
                        if self.enable_vice_markets:
                            vice_fert_goods = max(0.30, 1.0 - 0.45 * c_m.vice_habit - 0.12 * min(2.0, c_m.last_vice_goods_u))
                            vice_fert_prov = max(0.35, 1.0 - 0.40 * min(1.5, c_m.last_vice_serv_prov_u))
                            vice_fert_buy = max(0.55, 1.0 - 0.25 * min(1.5, c_m.last_vice_serv_buy_u))
                            p_birth *= (vice_fert_goods * vice_fert_prov * vice_fert_buy)
                        if self.rng.random() < p_birth:
                            buy_sec(c_m, "MEDICINE", 0.35, self.ledger.get(hid_m, "deposit") // 3)
                            c_m.dependents_qtrs.append(0)
                            births += 1

        for hid in live_hids:
            c = self.citizens[hid]
            if not c.alive or hid not in step7_ctx:
                continue
            (
                fam_eq, effective_shelter, min_prec_floor, dur_gap_frac, disp_ratio,
                ces_lu_bgt, ces_ln_bgt, ces_sl_bgt, ces_sf_bgt, ces_shh_bgt,
            ) = step7_ctx[hid]
            age_yrs = c.age_qtrs / 4.0

            # Illness-Driven Exponential Aging & Medical Treatment (People die of illness/malnutrition, NOT raw age!)
            shelter_gap = max(0.0, 0.65 - (effective_shelter / fam_eq))
            leisure_bonus = max(0.0, 1.0 - c.work_hours_frac)
            imm_decay, imm_clear, age_ill_rate, shock_mean = illness_age_params(age_yrs)
            c.illness_severity = max(0.0, c.illness_severity * imm_decay - imm_clear)
            ill_rate = max(0.002, age_ill_rate + epidem + 0.08 * shelter_gap - 0.010 * leisure_bonus)
            if self.rng.random() < (1.0 - math.exp(-ill_rate)):
                c.illness_severity += self.rng.uniform(0.65, 1.35) * shock_mean

            vice_ill_add = 0.0
            vice_health_drag = 0.0
            if self.enable_vice_markets:
                illeg_haz = 1.25 if (not self.vice_legal) else 1.0
                vg_u = min(2.0, c.last_vice_goods_u)
                vs_prov_u = min(2.0, c.last_vice_serv_prov_u)
                vs_buy_u = min(2.0, c.last_vice_serv_buy_u)
                if vg_u > 0.0 or c.vice_habit > 0.0:
                    vice_ill_add += (0.018 * vg_u * illeg_haz) + (0.048 * c.vice_habit)
                    vice_health_drag += 0.028 * c.vice_habit + 0.010 * vg_u
                if vs_prov_u > 0.05:
                    vice_ill_add += 0.032 * vs_prov_u * illeg_haz
                    if self.rng.random() < min(0.30, 0.12 * vs_prov_u * illeg_haz):
                        vice_ill_add += self.rng.uniform(0.05, 0.14) * illeg_haz
                    vice_health_drag += 0.025 * vs_prov_u
                if vs_buy_u > 0.05:
                    vice_ill_add += 0.014 * vs_buy_u * illeg_haz
                    if self.rng.random() < min(0.18, 0.06 * vs_buy_u * illeg_haz):
                        vice_ill_add += self.rng.uniform(0.03, 0.09) * illeg_haz
                    vice_health_drag += 0.012 * vs_buy_u
                if vice_ill_add > 0.0:
                    c.illness_severity += vice_ill_add
                if not c.retired:
                    vice_ill_total_sum += vice_ill_add
                    vice_ill_n += 1

            cure_frac = 0.0
            need_ill_med = (0.15 + 0.70 * c.illness_severity) if c.illness_severity > 0.02 else 0.0
            need_vice_med = (0.04 + 0.16 * c.vice_habit) if (self.enable_vice_markets and c.vice_habit > 0.05) else 0.0
            want_med = need_ill_med + need_vice_med
            if want_med > 0.0:
                # Redeem T-bills (or sell corporate bonds) if needed to afford life-saving MEDICINE or severe addiction care
                est_med_cost = int(round(want_med * p_med_now))
                if need_ill_med > 0.0 or (self.enable_vice_markets and c.vice_habit >= 0.40):
                    if self.ledger.get(hid, "deposit") < est_med_cost and self.ledger.get(hid, "tbills") > 0:
                        self._redeem_citizen_tbills(hid, min(self.ledger.get(hid, "tbills"), est_med_cost))
                    if need_ill_med > 0.0 and self.ledger.get(hid, "deposit") < est_med_cost and self.ledger.get(hid, "corp_bonds") > 0:
                        self._liquidate_citizen_corp_bonds(hid, min(self.ledger.get(hid, "corp_bonds"), est_med_cost))
                cur_dep_med = self.ledger.get(hid, "deposit")
                med_bgt = (
                    int(cur_dep_med * 0.90)
                    if need_ill_med > 0.0
                    else int(max(0, cur_dep_med - int(0.15 * natural_wage_cents)) * 0.70)
                )
                med_got = buy_sec(c, "MEDICINE", want_med, med_bgt)
                # Allocate purchased MEDICINE to acute life-saving illness first, then addiction treatment
                if need_ill_med > 0.0:
                    med_for_ill = min(med_got, need_ill_med)
                    cov_ill = min(1.0, med_for_ill / max(0.05, need_ill_med))
                    med_cov_sum += cov_ill
                    med_sick_cnt += 1
                    cure_frac = med_cure_fraction(med_frontier_tfp, cov_ill)
                    c.illness_severity = max(0.0, c.illness_severity * (1.0 - cure_frac))
                    med_rem_for_vice = max(0.0, med_got - med_for_ill)
                else:
                    med_rem_for_vice = med_got
                if need_vice_med > 0.0:
                    cov_v = min(1.0, med_rem_for_vice / max(0.02, need_vice_med))
                    med_access = min(1.0, max(cov_v, pub_med_access) + 0.25 * min(cov_v, pub_med_access))
                    prev_h = c.vice_habit
                    cure_rate_v = min(0.65, 0.18 * (med_frontier_tfp ** 0.90) * med_access)
                    c.vice_habit = max(0.0, c.vice_habit * (1.0 - cure_rate_v))
                    if c.vice_habit < 0.005:
                        c.vice_habit = 0.0
                    if prev_h >= 0.25 and c.vice_habit < 0.25:
                        self.last_vice_med_remissions_cnt += 1

            nat_heal = (0.08 + 0.03 * leisure_bonus) * (1.0 if c.nutrition >= 0.80 else 0.30) / (1.0 + 3.0 * c.illness_severity)
            heir_health_b = (
                0.015 * min(1.0, c.last_heirloom_u / max(0.05, 0.20 * fam_eq))
                if (self.enable_v60_heirloom and c.last_heirloom_u > 0.0)
                else 0.0
            )
            c.health = max(0.05, min(1.0, c.health - 0.18 * c.illness_severity - vice_health_drag + nat_heal + 0.18 * cure_frac + heir_health_b))

            # Tier 2: Execute CES-Allocated Durable Luxury (Used vs. New), Firm Services & Direct Household Personal Services
            new_dur_lux_u = 0.0
            cur_dep_sup = self.ledger.get(hid, "deposit")
            rem_cap = max(0, cur_dep_sup - min_prec_floor)
            if c.nutrition >= 0.80 and rem_cap > 0 and (ces_lu_bgt + ces_ln_bgt + ces_sl_bgt + ces_sf_bgt + ces_shh_bgt) > 0:
                tot_lux_plan = max(1, ces_lu_bgt + ces_ln_bgt + ces_sl_bgt + ces_sf_bgt + ces_shh_bgt)
                scale_rem = min(1.0, rem_cap / float(tot_lux_plan))
                b_lu = int(ces_lu_bgt * scale_rem)
                max_dur_add = max(0.25, (2.20 * fam_eq * (eng_tech_frontier ** 0.85)) * dur_gap_frac)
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
                b_shh = int(ces_shh_bgt * scale_rem)
                # Non-satiated firm services (Engel's law: no arbitrary cap when real incomes rise with TFP!)
                s_hosp = buy_sec(c, "LUXURY", b_sl / max(100, p_lux), b_sl) if b_sl > 0 else 0.0
                s_conc = buy_sec(c, "FINANCE_BIZ", b_sf / max(100, p_fin), b_sf) if b_sf > 0 else 0.0
                s_hh = 0.0
                if self.enable_gig_clearing:
                    if b_shh >= 10_00 and hh_service_providers:
                        gig_buyers_7c.append((c, b_shh, disp_ratio, min_prec_floor))
                else:
                    if b_shh >= 10_00 and hh_service_providers:
                        # Wealthy households prefer high-education personal service providers first, then general pool
                        use_hi = (disp_ratio >= 2.0 and len(hh_serv_high_edu) > 0)
                        cand_pool = hh_serv_high_edu if use_hi else hh_service_providers
                        n_pool = len(cand_pool)
                        rem_shh = min(b_shh, max(0, self.ledger.get(hid, "deposit") - min_prec_floor))
                        hired_cnt = 0
                        tries = 0
                        while rem_shh >= 10_00 and hired_cnt < 3 and tries < min(8, n_pool):
                            idx_p = (hh_hi_cursor if use_hi else hh_prov_cursor) % n_pool
                            if use_hi:
                                hh_hi_cursor += 1
                            else:
                                hh_prov_cursor += 1
                            tries += 1
                            row_p = cand_pool[idx_p]
                            prov_c, prov_cap, prov_edu, prov_p = row_p
                            if (not prov_c.alive) or prov_c.hid == hid or prov_cap < 0.04:
                                continue
                            q_svc = min(prov_cap, rem_shh / max(100, prov_p))
                            cost_svc = int(round(q_svc * prov_p))
                            if cost_svc > 0 and self._transfer(hid, c.bank, prov_c.hid, prov_c.bank, cost_svc):
                                # Informal household P2P services stay 100% off the books (no reporting mechanism -> zero taxation)
                                row_p[1] = max(0.0, prov_cap - q_svc)
                                rem_shh -= cost_svc
                                s_hh += q_svc * (0.85 + 0.35 * prov_edu)
                                self.last_hh_service_cents += cost_svc
                                hh_service_providers_used.add(prov_c.hid)
                                hired_cnt += 1
                c.last_luxury_service_u = s_hosp + s_conc + s_hh
                total_lux_serv_u += c.last_luxury_service_u

            if self.enable_gig_clearing or self.enable_active_survival or self.enable_food_riots or self.enable_speculator_banks:
                new_dur_lux_map_7c[hid] = new_dur_lux_u
            else:
                _run_mortality_grad_fertility(hid, c, fam_eq, effective_shelter, new_dur_lux_u)

        if self.enable_gig_clearing:
            formal_emp_now = sum(
                1 for c_fe in self.citizens.values()
                if c_fe.alive and (not c_fe.retired) and c_fe.employed_at is not None
            )
            p_hh_cl, gig_sent_c, gig_s_hh_u, gig_prov_cnt, gig_crime_inc, gig_crime_stolen_c = self._clear_gig_market(
                hh_service_providers, gig_buyers_7c, natural_wage_cents, police_ratio_now, formal_emp_now
            )
            self.last_hh_serv_clear_price_cents = p_hh_cl
            self.last_hh_service_cents = gig_sent_c
            self.last_hh_service_providers = gig_prov_cnt
            total_lux_serv_u += gig_s_hh_u
        else:
            self.last_hh_service_providers = len(hh_service_providers_used)
            self.last_hh_serv_clear_price_cents = int(round(avg_hh_serv_price))

        # v6.2 Active Survival Economy (Post-Gig Emergency Food Spend, Household Work-for-Food Barter, Edible Food Pilfering)
        # Strictly inactive with ZERO RNG / ZERO ledger calls when enable_active_survival=False!
        pilfered_hids_7a: set[str] = set()
        pre_crime_incidents = 0
        pre_crime_stolen_cents = 0
        pre_crime_destroyed_cents = 0
        if self.enable_active_survival:
            # (A) Same-Quarter Gig-to-Food Emergency Spend: hungry citizens with fresh gig/liquid cash buy calories before mortality!
            for hid_gf in live_hids:
                c_gf = self.citizens[hid_gf]
                if not c_gf.alive or c_gf.nutrition >= 0.85:
                    continue
                dep_avail_gf = self.ledger.get(hid_gf, "deposit")
                if dep_avail_gf <= 0:
                    continue
                fam_eq_gf = 1.0 + 0.45 * len(c_gf.dependents_qtrs)
                full_n_gf = 0.94 * fam_eq_gf
                short_u_gf = max(0.0, 0.90 * full_n_gf - c_gf.nutrition * full_n_gf)
                if short_u_gf > 1e-3:
                    got_gf = buy_food(
                        c_gf,
                        short_u_gf,
                        dep_avail_gf,
                        mode="general",
                        allow_merchants=True,
                        include_tail=True,
                    )
                    if got_gf > 0.0:
                        c_gf.nutrition = min(1.0, (c_gf.nutrition * full_n_gf + got_gf) / full_n_gf)
                        self.last_gig_food_bought_u += got_gf

            # (B) Direct Household Work-for-Food (Subsistence Domestic Labor / Barter; 100% off-the-books, exact $0.00 SFC!)
            wff_helpers = [
                self.citizens[h_w] for h_w in live_hids
                if self.citizens[h_w].alive
                and (not self.citizens[h_w].retired)
                and self.citizens[h_w].health >= 0.30
                and self.citizens[h_w].nutrition < 0.82
                and self.ledger.get(h_w, "deposit") < int(natural_wage_cents)
            ]
            if wff_helpers:
                wff_helpers.sort(key=lambda x: (x.nutrition, x.hid))
                farm_has_food_wff = any(f.inventory > 1e-4 for f in sec_pool["FOOD"])
                merch_has_food_wff = any(
                    mf.sector == "FINANCE_BIZ" and mf.grain_stock > 1e-4 for mf in self.firms.values()
                )
                has_mkt_food_wff = farm_has_food_wff or merch_has_food_wff
                if farm_has_food_wff:
                    est_wff_p = p_food
                elif merchant_ask_cents:
                    est_wff_p = max(p_food, min(merchant_ask_cents.values()))
                else:
                    est_wff_p = p_food

                # Build employer pool (living well-fed households with spare pantry staple OR surplus checking cash)
                wff_employers: List[List[Any]] = []
                for h_e in live_hids:
                    ec = self.citizens[h_e]
                    if (not ec.alive) or ec.nutrition < 0.90 or h_e not in step7_ctx:
                        continue
                    emp_fam_eq = 1.0 + 0.45 * len(ec.dependents_qtrs)
                    emp_sub = 0.78 * emp_fam_eq
                    emp_min_prec = step7_ctx[h_e][2]
                    emp_cash_floor = max(int(round(2.2 * natural_wage_cents)), emp_min_prec)
                    spare_staple_e = max(0.0, ec.pantry_staple - 0.75 * emp_sub)
                    spare_cash_e = max(0, self.ledger.get(h_e, "deposit") - emp_cash_floor)
                    if spare_staple_e > 0.05 or (has_mkt_food_wff and spare_cash_e >= max(5_00, int(round(0.25 * est_wff_p)))):
                        # [citizen, slots_used, emp_sub, emp_cash_floor]
                        wff_employers.append([ec, 0, emp_sub, emp_cash_floor])

                if wff_employers:
                    emp_idx = 0
                    n_emp_wff = len(wff_employers)
                    for hc in wff_helpers:
                        if hc.nutrition >= 0.82:
                            continue
                        fam_eq_h = 1.0 + 0.45 * len(hc.dependents_qtrs)
                        full_n_h = 0.94 * fam_eq_h
                        short_u_h = max(0.0, 0.85 * full_n_h - hc.nutrition * full_n_h)
                        if short_u_h <= 0.01:
                            continue
                        # Helper chore output scales modestly with health
                        want_u_h = min(short_u_h, (0.50 + 0.50 * hc.health) * full_n_h)
                        matched_emp = False
                        tries_w = 0
                        while tries_w < n_emp_wff:
                            row_e = wff_employers[emp_idx % n_emp_wff]
                            emp_idx += 1
                            tries_w += 1
                            ec_w, slots_used, emp_sub_w, emp_cfloor_w = row_e
                            if slots_used >= 2 or ec_w.hid == hc.hid or (not ec_w.alive):
                                continue
                            # Diminishing marginal utility for 2nd chore helper
                            dimin_u = 1.0 if slots_used == 0 else 0.55
                            spare_st_now = max(0.0, ec_w.pantry_staple - 0.75 * emp_sub_w)
                            spare_c_now = max(0, self.ledger.get(ec_w.hid, "deposit") - emp_cfloor_w)
                            if slots_used == 1:
                                if spare_st_now < 0.25 * emp_sub_w and spare_c_now < int(round(0.60 * natural_wage_cents)):
                                    continue

                            st_part_frac = 0.40 if (food_price_spike or farm_shortage_mkt) else 0.55
                            slot_st_cap = min(0.85 * emp_sub_w * dimin_u, spare_st_now * st_part_frac)
                            got_total_h = 0.0

                            # 1) Direct physical pantry-staple barter first
                            if slot_st_cap > 0.02:
                                give_st = min(want_u_h, slot_st_cap, ec_w.pantry_staple)
                                if give_st > 0.01:
                                    ec_w.pantry_staple = max(0.0, ec_w.pantry_staple - give_st)
                                    new_eat_h = hc.nutrition * full_n_h + give_st
                                    if new_eat_h > 0.85 * full_n_h:
                                        hc.pantry_perish += (new_eat_h - 0.85 * full_n_h)
                                        hc.nutrition = 0.85
                                    else:
                                        hc.nutrition = min(0.85, new_eat_h / full_n_h)
                                    got_total_h += give_st
                                    self.last_wff_food_u += give_st

                            # 2) Modest cash-for-chores -> helper immediately buys food if still short
                            rem_u_h = max(0.0, want_u_h - got_total_h)
                            if rem_u_h > 0.02 and has_mkt_food_wff and spare_c_now >= max(5_00, int(round(0.20 * est_wff_p))):
                                cash_part_frac = 0.22 if slots_used == 0 else 0.14
                                slot_c_cap = min(
                                    int(spare_c_now * cash_part_frac),
                                    int(round(0.45 * natural_wage_cents * dimin_u)),
                                )
                                pay_wff_c = min(slot_c_cap, int(round(rem_u_h * est_wff_p * 1.05)))
                                if pay_wff_c >= 1_00 and self._transfer(ec_w.hid, ec_w.bank, hc.hid, hc.bank, pay_wff_c):
                                    self.last_wff_cash_cents += pay_wff_c
                                    got_cf = buy_food(
                                        hc,
                                        rem_u_h,
                                        pay_wff_c,
                                        mode="general",
                                        allow_merchants=True,
                                        include_tail=True,
                                    )
                                    if got_cf > 0.0:
                                        new_eat_h = hc.nutrition * full_n_h + got_cf
                                        if new_eat_h > 0.85 * full_n_h:
                                            hc.pantry_perish += (new_eat_h - 0.85 * full_n_h)
                                            hc.nutrition = 0.85
                                        else:
                                            hc.nutrition = min(0.85, new_eat_h / full_n_h)
                                        got_total_h += got_cf
                                        self.last_wff_food_u += got_cf
                                    matched_emp = True

                            if got_total_h > 0.0 or matched_emp:
                                if got_total_h > 0.0:
                                    ec_w.last_luxury_service_u += 0.25 * got_total_h
                                    total_lux_serv_u += 0.25 * got_total_h
                                row_e[1] = slots_used + 1
                                self.last_wff_helpers_cnt += 1
                                break

            # (C) Pre-Mortality Edible Survival Food Pilfering (hungry low-wealth adults steal calories from farms or grain warehouses)
            food_pilf_targets = [
                f_t for f_t in self.firms.values()
                if (f_t.sector == "FOOD" and f_t.inventory > 0.10)
                or (f_t.sector == "FINANCE_BIZ" and f_t.grain_stock > 0.10)
            ]
            if food_pilf_targets:
                police_eff_p = sum(
                    c_p.health * c_p.work_hours_frac
                    for c_p in self.citizens.values()
                    if c_p.alive and c_p.employed_at == "GOV_POLICE"
                )
                police_per_100_p = (100.0 * police_eff_p) / max(50, len(live_hids))
                police_det_p = math.exp(-0.41 * police_per_100_p)
                low_sch_pen_p = (
                    0.25 * (0.65 - school_quality_now) / 0.30
                    if (self.enable_smooth_fiscal_school and school_quality_now < 0.65)
                    else 0.0
                )
                for hid_p in live_hids:
                    c_p = self.citizens[hid_p]
                    if (
                        (not c_p.alive)
                        or c_p.retired
                        or c_p.health < 0.25
                        or c_p.nutrition >= 0.82
                        or str(c_p.employed_at).startswith("GOV")
                    ):
                        continue
                    off_dep_p = self.ledger.get(hid_p, "deposit")
                    off_fin_p = off_dep_p + self.ledger.get(hid_p, "tbills") + self.ledger.get(hid_p, "corp_bonds")
                    if off_fin_p >= int(natural_wage_cents):
                        continue
                    depriv_p = (
                        (0.45 if c_p.employed_at is None else 0.06)
                        + 0.85 * max(0.0, 0.88 - c_p.nutrition)
                        + (0.35 if off_dep_p < int(0.35 * natural_wage_cents) else 0.0)
                        + low_sch_pen_p
                    )
                    p_pilf = min(0.42, 0.130 * depriv_p * police_det_p)
                    if self.rng.random() >= p_pilf:
                        continue
                    tf = self.rng.choice(food_pilf_targets)
                    fam_eq_p = 1.0 + 0.45 * len(c_p.dependents_qtrs)
                    full_n_p = 0.94 * fam_eq_p
                    pilf_frac = self.rng.uniform(0.010, 0.035)
                    max_take_p = 1.5 * fam_eq_p
                    taken_p = 0.0
                    unit_val_p = p_food
                    if tf.sector == "FINANCE_BIZ" and tf.grain_stock > 0.05:
                        unit_gb_p = tf.grain_avg_cost_cents if tf.grain_avg_cost_cents > 0.0 else float(p_food)
                        taken_p = min(tf.grain_stock * pilf_frac, max_take_p, tf.grain_stock)
                        tf.grain_stock = max(0.0, tf.grain_stock - taken_p)
                        if tf.grain_stock <= 1e-6:
                            tf.grain_stock = 0.0
                            tf.grain_avg_cost_cents = 0.0
                        firm_riot_grain_loss[tf.fid] = firm_riot_grain_loss.get(tf.fid, 0) + int(round(taken_p * unit_gb_p))
                        unit_val_p = p_food
                    elif tf.sector == "FOOD" and tf.inventory > 0.05:
                        taken_p = min(tf.inventory * pilf_frac, max_take_p, tf.inventory)
                        tf.deduct_food(taken_p, mode="general")
                        unit_val_p = tf.price_cents
                    if taken_p > 1e-4:
                        edible_p = taken_p * 0.85
                        spoiled_p = taken_p - edible_p
                        new_eat_p = c_p.nutrition * full_n_p + edible_p
                        c_p.nutrition = min(1.0, new_eat_p / full_n_p)
                        if new_eat_p > full_n_p:
                            c_p.pantry_perish += (new_eat_p - full_n_p)
                        pilfered_hids_7a.add(hid_p)
                        pre_crime_incidents += 1
                        pre_crime_stolen_cents += int(round(edible_p * unit_val_p))
                        pre_crime_destroyed_cents += int(round(spoiled_p * unit_val_p))
                        self.last_crime_food_stolen_u += edible_p

        # v6.3 Speculator-Chartered Permissive Survival Lending (Type B Home/Land Pawn & Type A Unsecured Garnished + Usury Cap)
        # Strictly inactive with ZERO RNG / ZERO ledger calls when enable_speculator_banks=False!
        if self.enable_speculator_banks:
            farm_food_sp = any(f.inventory > 1e-4 for f in sec_pool["FOOD"])
            merch_food_sp = any(
                mf.sector == "FINANCE_BIZ" and mf.grain_stock > 1e-4 for mf in self.firms.values()
            )
            has_mkt_food_sp = farm_food_sp or merch_food_sp
            if farm_food_sp:
                est_sp_p = p_food
            elif merchant_ask_cents:
                est_sp_p = max(p_food, min(merchant_ask_cents.values()))
            else:
                est_sp_p = p_food

            usury_cap = self.usury_cap_pct / 100.0
            active_sb = [
                sb for sb in self.banks
                if sb in self.speculator_banks
                and self.bank_receivership_qtrs.get(sb, 0) == 0
                and self._bank_car(sb) > 0.060
            ]
            active_sb.sort(key=lambda b: self._bank_car(b), reverse=True)
            sb_cap_rem: Dict[str, int] = {}
            for sb in active_sb:
                eq_sb = max(0, -self.ledger.get(sb, "bank_equity"))
                rwa_sb = self.ledger.get(sb, "loans") + int(0.50 * self.ledger.get(sb, "mortgages"))
                sb_cap_rem[sb] = max(0, int(eq_sb / 0.060) - rwa_sb)

            sp_cands = [
                self.citizens[h_sp] for h_sp in live_hids
                if self.citizens[h_sp].alive
                and (
                    self.citizens[h_sp].nutrition < 0.85
                    or (
                        self.citizens[h_sp].employed_at is None
                        and not self.citizens[h_sp].retired
                        and self.citizens[h_sp].housing_stock >= 0.25
                        and (
                            self.ledger.get(h_sp, "deposit")
                            + self.ledger.get(h_sp, "tbills")
                            + self.ledger.get(h_sp, "corp_bonds")
                        ) < int(0.35 * natural_wage_cents)
                    )
                )
            ]
            sp_cands.sort(key=lambda x: (x.nutrition, self.ledger.get(x.hid, "deposit"), x.hid))
            unmet_surv_cnt = 0
            unsec_rate_num, unsec_rate_den = 0.0, 0
            pawn_rate_num, pawn_rate_den = 0.0, 0

            for c_sp in sp_cands:
                fam_eq_sp = 1.0 + 0.45 * len(c_sp.dependents_qtrs)
                full_n_sp = 0.94 * fam_eq_sp
                short_u_sp = max(0.0, 0.90 * full_n_sp - c_sp.nutrition * full_n_sp)
                dep_sp_now = self.ledger.get(c_sp.hid, "deposit")
                is_hungry_sp = short_u_sp > 0.01
                if is_hungry_sp:
                    if not has_mkt_food_sp:
                        continue
                    need_sp_c = max(0, int(round(short_u_sp * est_sp_p * 1.12)) - dep_sp_now)
                else:
                    need_sp_c = max(0, int(round(0.65 * natural_wage_cents)) - dep_sp_now)
                if need_sp_c < 5_00:
                    continue

                if not active_sb:
                    if is_hungry_sp:
                        unmet_surv_cnt += 1
                    continue

                # Select single speculator bank compatible with single-loan-bank invariant
                cur_ll_sp = -self.ledger.get(c_sp.hid, "loan_liab")
                chosen_sb: Optional[str] = None
                if c_sp.spec_loan_bank in active_sb and sb_cap_rem.get(c_sp.spec_loan_bank, 0) >= 5_00:
                    chosen_sb = c_sp.spec_loan_bank
                elif c_sp.bank in active_sb and sb_cap_rem.get(c_sp.bank, 0) >= 5_00 and (
                    c_sp.spec_loan_bank is None or c_sp.spec_loan_bank == c_sp.bank
                ):
                    chosen_sb = c_sp.bank
                elif cur_ll_sp == 0:
                    for sb_cand in active_sb:
                        if sb_cap_rem.get(sb_cand, 0) >= 5_00:
                            chosen_sb = sb_cand
                            break
                elif self.ledger.get(c_sp.hid, "mortgage_liab") == 0 and cur_ll_sp <= int(1.5 * natural_wage_cents):
                    # Clean exact-SFC buyout/refinance of small non-mortgaged legacy loan into speculator bank
                    old_loan_b = c_sp.spec_loan_bank if (c_sp.spec_loan_bank in self.banks) else c_sp.bank
                    old_dep_b = c_sp.bank
                    for sb_cand in active_sb:
                        if sb_cand != old_loan_b and sb_cap_rem.get(sb_cand, 0) >= cur_ll_sp + 5_00:
                            old_d_r = self.ledger.get(c_sp.hid, "deposit") if old_dep_b == old_loan_b else 0
                            net_res_out = cur_ll_sp - old_d_r
                            can_refi = True
                            if net_res_out > 0:
                                self._settle_reserves(sb_cand, net_res_out)
                                if self.monetary_regime == "gold_standard":
                                    if self.ledger.get(sb_cand, "reserves") < net_res_out + int(round(8_000_00 * self._bank_floor_scale())):
                                        can_refi = False
                            elif net_res_out < 0:
                                self._settle_reserves(old_loan_b, -net_res_out)
                                if self.monetary_regime == "gold_standard":
                                    if self.ledger.get(old_loan_b, "reserves") < (-net_res_out) + int(round(8_000_00 * self._bank_floor_scale())):
                                        can_refi = False
                            if can_refi:
                                refi_legs: List[Tuple[str, str, int]] = [
                                    (old_loan_b, "loans", -cur_ll_sp),
                                    (sb_cand, "loans", +cur_ll_sp),
                                ]
                                if old_d_r > 0:
                                    refi_legs.extend([
                                        (old_loan_b, "deposit_liab", +old_d_r),
                                        (sb_cand, "deposit_liab", -old_d_r),
                                    ])
                                if net_res_out > 0:
                                    refi_legs.extend(self._post_interbank_reserve_legs(sb_cand, old_loan_b, net_res_out))
                                elif net_res_out < 0:
                                    refi_legs.extend(self._post_interbank_reserve_legs(old_loan_b, sb_cand, -net_res_out))
                                self.ledger.post(refi_legs)
                                if old_dep_b == old_loan_b:
                                    c_sp.bank = sb_cand
                                c_sp.spec_loan_bank = sb_cand
                                sb_cap_rem[sb_cand] = max(0, sb_cap_rem[sb_cand] - cur_ll_sp)
                                chosen_sb = sb_cand
                                break

                if chosen_sb is None:
                    if is_hungry_sp:
                        unmet_surv_cnt += 1
                    continue

                r_loan_sb = self._loan_rate(chosen_sb)
                sb_loss_ema = self.spec_bank_loss_ema.get(chosen_sb, 0.05)
                borrowed_any = False

                # Type B: Collateralized Home/Land Pawn Survival Loan (up to 85% combined LTV, even while unemployed!)
                if c_sp.housing_stock >= 0.25 and c_sp.spec_pawn_missed_q < 2 and sb_cap_rem.get(chosen_sb, 0) >= 5_00:
                    home_val_sp = int(round(c_sp.housing_stock * self.house_price_cents))
                    cur_mort_sp = -self.ledger.get(c_sp.hid, "mortgage_liab")
                    max_pawn_tot = max(0, int(round(0.85 * home_val_sp)) - cur_mort_sp)
                    pawn_room = max(0, max_pawn_tot - c_sp.spec_pawn_debt_cents)
                    if pawn_room >= 5_00:
                        desired_pawn = max(self.policy_rate + 0.08, r_loan_sb + 0.05) + 0.9 * sb_loss_ema
                        if desired_pawn > usury_cap:
                            self.last_spec_usury_cap_binding = True
                        r_pawn = min(usury_cap, desired_pawn)
                        hurdle_pawn = self.policy_rate + 0.04 + 0.7 * sb_loss_ema
                        if r_pawn >= hurdle_pawn:
                            want_p = min(need_sp_c, pawn_room, sb_cap_rem[chosen_sb])
                            got_p = self._issue_spec_loan(chosen_sb, c_sp, want_p)
                            if got_p > 0:
                                old_pd = c_sp.spec_pawn_debt_cents
                                c_sp.spec_pawn_debt_cents = old_pd + got_p
                                c_sp.spec_pawn_rate = (
                                    (old_pd * c_sp.spec_pawn_rate + got_p * r_pawn) / float(c_sp.spec_pawn_debt_cents)
                                )
                                sb_cap_rem[chosen_sb] = max(0, sb_cap_rem[chosen_sb] - got_p)
                                self.last_spec_pawn_issued_cents += got_p
                                self.last_spec_pawn_borrowers += 1
                                pawn_rate_num += r_pawn * got_p
                                pawn_rate_den += got_p
                                need_sp_c = max(0, need_sp_c - got_p)
                                borrowed_any = True
                                self._assign_repayment_track_if_needed(c_sp, natural_wage_cents, avg_unskilled_w)
                                if is_hungry_sp and has_mkt_food_sp:
                                    got_pf = buy_food(
                                        c_sp, short_u_sp, got_p, mode="general", allow_merchants=True, include_tail=True
                                    )
                                    if got_pf > 0.0:
                                        c_sp.nutrition = min(1.0, (c_sp.nutrition * full_n_sp + got_pf) / full_n_sp)
                                        self.last_spec_food_bought_u += got_pf
                                        short_u_sp = max(0.0, 0.90 * full_n_sp - c_sp.nutrition * full_n_sp)
                        else:
                            self.last_spec_usury_rejected_cnt += 1

                # Type A: Unsecured High-Rate Wage-Garnished Survival Loan (hungry, low-cash adults up to 2.5x natural wage)
                if (
                    c_sp.nutrition < 0.85
                    and has_mkt_food_sp
                    and short_u_sp > 0.01
                    and c_sp.spec_unsec_missed_q < 2
                    and sb_cap_rem.get(chosen_sb, 0) >= 5_00
                ):
                    dep_sp_a = self.ledger.get(c_sp.hid, "deposit")
                    rem_need_u = max(0, int(round(short_u_sp * est_sp_p * 1.12)) - dep_sp_a)
                    unsec_cap_c = int(round(2.5 * natural_wage_cents))
                    unsec_room = max(0, unsec_cap_c - c_sp.spec_unsec_debt_cents)
                    if rem_need_u >= 5_00 and unsec_room >= 5_00:
                        desired_unsec = max(self.policy_rate + 0.14, r_loan_sb + 0.10) + 1.4 * sb_loss_ema
                        if desired_unsec > usury_cap:
                            self.last_spec_usury_cap_binding = True
                        r_unsec = min(usury_cap, desired_unsec)
                        hurdle_unsec = self.policy_rate + 0.07 + 1.1 * sb_loss_ema
                        if r_unsec >= hurdle_unsec:
                            want_u = min(rem_need_u, unsec_room, sb_cap_rem[chosen_sb])
                            got_u = self._issue_spec_loan(chosen_sb, c_sp, want_u)
                            if got_u > 0:
                                old_ud = c_sp.spec_unsec_debt_cents
                                c_sp.spec_unsec_debt_cents = old_ud + got_u
                                c_sp.spec_unsec_rate = (
                                    (old_ud * c_sp.spec_unsec_rate + got_u * r_unsec) / float(c_sp.spec_unsec_debt_cents)
                                )
                                sb_cap_rem[chosen_sb] = max(0, sb_cap_rem[chosen_sb] - got_u)
                                self.last_spec_unsec_issued_cents += got_u
                                self.last_spec_unsec_borrowers += 1
                                unsec_rate_num += r_unsec * got_u
                                unsec_rate_den += got_u
                                borrowed_any = True
                                self._assign_repayment_track_if_needed(c_sp, natural_wage_cents, avg_unskilled_w)
                                got_uf = buy_food(
                                    c_sp, short_u_sp, got_u, mode="general", allow_merchants=True, include_tail=True
                                )
                                if got_uf > 0.0:
                                    c_sp.nutrition = min(1.0, (c_sp.nutrition * full_n_sp + got_uf) / full_n_sp)
                                    self.last_spec_food_bought_u += got_uf
                        else:
                            self.last_spec_usury_rejected_cnt += 1

                if is_hungry_sp and c_sp.nutrition < 0.85 and not borrowed_any:
                    unmet_surv_cnt += 1

            self._unmet_survival_borrowers_prev = unmet_surv_cnt
            if unsec_rate_den > 0:
                self.last_spec_unsec_avg_rate_pct = 100.0 * (unsec_rate_num / float(unsec_rate_den))
            if pawn_rate_den > 0:
                self.last_spec_pawn_avg_rate_pct = 100.0 * (pawn_rate_num / float(pawn_rate_den))

        # v6.2 Endogenous Food Riots & Granary Storming (with Non-Omniscient Observation & Speculator Intervention Hook)
        # Strictly inactive with ZERO RNG / ZERO state changes when enable_food_riots=False!
        if self.enable_food_riots:
            alive_all_r = [c_r for c_r in self.citizens.values() if c_r.alive]
            alive_nonret_r = [c_r for c_r in alive_all_r if not c_r.retired]
            riot_cash_thr = int(round(0.75 * natural_wage_cents))
            hungry_rioters = [
                c_r for c_r in alive_nonret_r
                if c_r.health >= 0.30
                and c_r.nutrition < 0.80
                and self.ledger.get(c_r.hid, "deposit") < riot_cash_thr
            ]
            hungry_share_r = len(hungry_rioters) / float(max(1, len(alive_nonret_r)))
            police_eff_r = sum(
                c_p.health * c_p.work_hours_frac
                for c_p in alive_all_r
                if c_p.employed_at == "GOV_POLICE"
            )
            police_per_100_r = (100.0 * police_eff_r) / float(max(50, len(alive_all_r)))
            merch_grain_now = sum(
                mf.grain_stock for mf in self.firms.values()
                if mf.sector == "FINANCE_BIZ" and mf.grain_stock > 0.0
            )
            farm_food_now = sum(
                ff.inventory for ff in self.firms.values()
                if ff.sector == "FOOD" and ff.inventory > 0.0
            )
            hoard_ratio_r = (merch_grain_now + farm_food_now) / max(1.0, town_sub_food_u)
            suppress_thr_r = 0.055 + 0.032 * police_per_100_r
            excess_hunger_r = max(0.0, hungry_share_r - suppress_thr_r)
            riot_pressure_r = excess_hunger_r * (1.0 + 0.65 * min(2.5, hoard_ratio_r)) + 0.25 * self.riot_unrest_momentum
            if len(hungry_rioters) >= 12 and hungry_share_r >= 0.05 and riot_pressure_r > 0.0:
                riot_prob_r = 1.0 - math.exp(-7.5 * (riot_pressure_r ** 1.35))
            else:
                riot_prob_r = 0.0
            self.last_riot_risk_prob = riot_prob_r

            # Build strictly non-omniscient observable snapshot for Speculator / JEB riot-prevention policy hook
            vis_hungry_proxy = max(0.0, min(1.0, hungry_share_r + self.rng.uniform(-0.015, 0.015)))
            est_excess_r = max(0.0, vis_hungry_proxy - suppress_thr_r)
            est_press_r = est_excess_r * (1.0 + 0.65 * min(2.5, hoard_ratio_r)) + 0.25 * self.riot_unrest_momentum
            est_riot_prob_r = (
                (1.0 - math.exp(-7.5 * (est_press_r ** 1.35)))
                if (vis_hungry_proxy >= 0.05 and est_press_r > 0.0)
                else 0.0
            )
            self.last_riot_obs = {
                "quarter": int(self.quarter),
                "visible_hungry_proxy": round(vis_hungry_proxy, 4),
                "merch_grain_total_u": round(merch_grain_now, 2),
                "food_price_to_wage": round(p_food / max(1.0, float(natural_wage_cents)), 4),
                "police_per_100": round(police_per_100_r, 3),
                "recent_crime_incidents": int(self.last_crime_incidents_prev),
                "riot_unrest_momentum": round(self.riot_unrest_momentum, 4),
                "estimated_riot_prob": round(est_riot_prob_r, 4),
            }

            # Optional Speculator / JEB pre-riot intervention hook (external override takes precedence)
            dole_req_u = 0.0
            if self.speculator_riot_policy_fn is not None:
                spec_act = self.speculator_riot_policy_fn(self, self.last_riot_obs)
                if isinstance(spec_act, dict):
                    dole_req_u = max(0.0, float(spec_act.get("release_grain_u", 0.0)))
            elif self.enable_speculator_banks and est_riot_prob_r >= 0.25 and merch_grain_now > 0.50 and hungry_rioters:
                # Built-in Speculator Bread-Dole Fallback: when usury cap chokes lending or riot risk stays >= 25%,
                # compare expected granary seizure loss vs. bread-dole cost and voluntarily release grain if cheaper!
                merch_val_sum = 0.0
                for mf_d in self.firms.values():
                    if mf_d.sector == "FINANCE_BIZ" and mf_d.grain_stock > 0.05:
                        basis_d = mf_d.grain_avg_cost_cents if mf_d.grain_avg_cost_cents > 0.0 else float(p_food)
                        merch_val_sum += mf_d.grain_stock * max(float(p_food), basis_d)
                avg_basis_d = merch_val_sum / max(1e-4, merch_grain_now)
                exp_seiz_loss = est_riot_prob_r * 0.35 * merch_val_sum
                excess_cnt_d = max(1, int(math.ceil((hungry_share_r - suppress_thr_r + 0.01) * len(alive_nonret_r))))
                cand_dole_u = min(merch_grain_now * 0.40, excess_cnt_d * 0.55)
                if cand_dole_u > 0.20 and (cand_dole_u * avg_basis_d) < exp_seiz_loss:
                    dole_req_u = cand_dole_u

            if dole_req_u > 0.0 and hungry_rioters:
                deliv_dole_u, dole_costs_m = self._apply_voluntary_grain_dole(dole_req_u, hungry_rioters, p_food)
                for fid_dm, c_dm in dole_costs_m.items():
                    firm_riot_grain_loss[fid_dm] = firm_riot_grain_loss.get(fid_dm, 0) + c_dm
                if deliv_dole_u > 0.0:
                    if self.enable_speculator_banks and self.speculator_riot_policy_fn is None:
                        self.last_spec_voluntary_dole_u = deliv_dole_u
                        self.last_spec_voluntary_dole_qtrs_flag = True
                    # Recompute hunger, hoard ratio, and riot probability after voluntary release!
                    hungry_rioters = [
                        c_r for c_r in alive_nonret_r
                        if c_r.health >= 0.30
                        and c_r.nutrition < 0.80
                        and self.ledger.get(c_r.hid, "deposit") < riot_cash_thr
                    ]
                    hungry_share_r = len(hungry_rioters) / float(max(1, len(alive_nonret_r)))
                    merch_grain_now = sum(
                        mf.grain_stock for mf in self.firms.values()
                        if mf.sector == "FINANCE_BIZ" and mf.grain_stock > 0.0
                    )
                    hoard_ratio_r = (merch_grain_now + farm_food_now) / max(1.0, town_sub_food_u)
                    excess_hunger_r = max(0.0, hungry_share_r - suppress_thr_r)
                    riot_pressure_r = (
                        excess_hunger_r * (1.0 + 0.65 * min(2.5, hoard_ratio_r))
                        + 0.25 * self.riot_unrest_momentum
                    )
                    if len(hungry_rioters) >= 12 and hungry_share_r >= 0.05 and riot_pressure_r > 0.0:
                        riot_prob_r = 1.0 - math.exp(-7.5 * (riot_pressure_r ** 1.35))
                    else:
                        riot_prob_r = 0.0
                    self.last_riot_risk_prob = riot_prob_r

            if riot_prob_r > 0.0 and self.rng.random() < riot_prob_r:
                # Food Riot Triggered: Mob Mobilization -> Granary Storming -> Collateral Damage & Clashes -> 3q Chill
                self.last_riot_triggered = True
                mob_frac = min(0.85, 0.35 + 1.8 * excess_hunger_r)
                mob_cnt = max(1, min(len(hungry_rioters), int(round(len(hungry_rioters) * mob_frac))))
                self.last_riot_mob_cnt = mob_cnt
                mob_members = sorted(hungry_rioters, key=lambda x: (x.nutrition, x.hid))[:mob_cnt]
                overwhelm = min(1.0, max(0.15, mob_cnt / max(1.0, 12.0 * police_eff_r + 5.0)))

                mob_fam_eqs = [1.0 + 0.45 * len(rm.dependents_qtrs) for rm in mob_members]
                need_mob_u = sum(
                    max(0.0, 0.95 * (0.94 * fe) - rm.nutrition * (0.94 * fe)) + 0.15 * fe
                    for rm, fe in zip(mob_members, mob_fam_eqs)
                )

                def _feed_riot_mob(edible_u: float) -> None:
                    if edible_u <= 1e-5 or not mob_members:
                        return
                    rem_e = edible_u
                    gaps = [
                        max(0.0, 0.95 * (0.94 * fe) - rm.nutrition * (0.94 * fe))
                        for rm, fe in zip(mob_members, mob_fam_eqs)
                    ]
                    tot_gap_m = sum(gaps)
                    if tot_gap_m > 1e-5:
                        eat_pool = min(rem_e, tot_gap_m)
                        for rm, fe, gp in zip(mob_members, mob_fam_eqs, gaps):
                            if gp <= 1e-5:
                                continue
                            full_n_rm = 0.94 * fe
                            add_u = eat_pool * (gp / tot_gap_m)
                            rm.nutrition = min(0.95, (rm.nutrition * full_n_rm + add_u) / full_n_rm)
                        rem_e = max(0.0, rem_e - eat_pool)
                    if rem_e > 1e-5:
                        tot_fe_m = max(1e-5, sum(mob_fam_eqs))
                        for rm, fe in zip(mob_members, mob_fam_eqs):
                            rm.pantry_staple += rem_e * (fe / tot_fe_m)

                riot_dmg_c = 0
                rem_mob_need = need_mob_u

                # 1) Storm FINANCE_BIZ grain merchant warehouses FIRST (largest visible hoards first)
                merch_targets_r = sorted(
                    [mf for mf in self.firms.values() if mf.sector == "FINANCE_BIZ" and mf.grain_stock > 0.05],
                    key=lambda x: x.grain_stock,
                    reverse=True,
                )
                merch_seized_tot = 0.0
                merch_loss_c_tot = 0
                for mf_r in merch_targets_r:
                    if rem_mob_need <= 1e-3:
                        break
                    seize_cap_m = mf_r.grain_stock * (0.20 + 0.40 * overwhelm)
                    seized_m = min(rem_mob_need / 0.85, seize_cap_m, mf_r.grain_stock)
                    if seized_m <= 1e-4:
                        continue
                    basis_m = max(float(p_food), mf_r.grain_avg_cost_cents if mf_r.grain_avg_cost_cents > 0.0 else float(p_food))
                    mf_r.grain_stock = max(0.0, mf_r.grain_stock - seized_m)
                    if mf_r.grain_stock <= 1e-6:
                        mf_r.grain_stock = 0.0
                        mf_r.grain_avg_cost_cents = 0.0
                    loss_m_c = int(round(seized_m * basis_m))
                    merch_seized_tot += seized_m
                    merch_loss_c_tot += loss_m_c
                    firm_riot_grain_loss[mf_r.fid] = firm_riot_grain_loss.get(mf_r.fid, 0) + loss_m_c
                    edible_m = seized_m * 0.85
                    spilled_m = seized_m - edible_m
                    riot_dmg_c += int(round(spilled_m * basis_m))
                    _feed_riot_mob(edible_m)
                    rem_mob_need = max(0.0, rem_mob_need - edible_m)
                self.last_riot_merch_seized_u = merch_seized_tot
                self.last_riot_merch_loss_cents = merch_loss_c_tot

                # 2) Spill over onto surplus FOOD farms if mob still hungry
                farm_seized_tot = 0.0
                if rem_mob_need > 1e-3:
                    farm_targets_r = sorted(
                        [ff for ff in self.firms.values() if ff.sector == "FOOD" and ff.inventory > 0.10],
                        key=lambda x: x.inventory,
                        reverse=True,
                    )
                    for ff_r in farm_targets_r:
                        if rem_mob_need <= 1e-3:
                            break
                        seize_cap_f = ff_r.inventory * (0.15 + 0.30 * overwhelm)
                        seized_f = min(rem_mob_need / 0.85, seize_cap_f, ff_r.inventory)
                        if seized_f <= 1e-4:
                            continue
                        ff_r.deduct_food(seized_f, mode="general")
                        farm_seized_tot += seized_f
                        edible_f = seized_f * 0.85
                        spilled_f = seized_f - edible_f
                        riot_dmg_c += int(round(spilled_f * ff_r.price_cents))
                        _feed_riot_mob(edible_f)
                        rem_mob_need = max(0.0, rem_mob_need - edible_f)
                self.last_riot_farm_seized_u = farm_seized_tot

                # 3) Collateral Physical Property Damage (public infra, random firms, affluent households; exact $0.00 SFC!)
                p_mach_r = _sec_mkt_price("MACHINERY")
                p_struct_r = max(1, int(round(p_con / 6.5)))
                infra_hit_frac = self.rng.uniform(0.008, 0.030) * overwhelm
                infra_lost = self.public_infra * infra_hit_frac
                self.public_infra = max(50.0 * self.town_scale, self.public_infra - infra_lost)
                riot_dmg_c += int(round((infra_lost / 7.5) * p_con))

                all_firms_r = list(self.firms.values())
                if all_firms_r:
                    n_f_hits = min(len(all_firms_r), max(1, int(round(len(all_firms_r) * (0.08 + 0.22 * overwhelm)))))
                    for hf_r in self.rng.sample(all_firms_r, n_f_hits):
                        f_hit_frac = self.rng.uniform(0.005, 0.020) * overwhelm
                        if hf_r.structures > 1.0:
                            st_l = hf_r.structures * f_hit_frac
                            hf_r.structures = max(0.5, hf_r.structures - st_l)
                            riot_dmg_c += int(round(st_l * p_struct_r))
                        if hf_r.machinery > 1.0:
                            mc_l = hf_r.machinery * f_hit_frac
                            hf_r.machinery = max(0.5, hf_r.machinery - mc_l)
                            riot_dmg_c += int(round(mc_l * p_mach_r))

                affluent_r = [
                    c_a for c_a in alive_all_r
                    if c_a.luxury_goods_stock > 0.50 or c_a.housing_stock > 1.0
                ]
                n_aff_hits = min(len(affluent_r), max(0, int(round(0.06 * mob_cnt * overwhelm))))
                if n_aff_hits > 0:
                    for ac_r in self.rng.sample(affluent_r, n_aff_hits):
                        a_frac = self.rng.uniform(0.010, 0.035) * overwhelm
                        if ac_r.luxury_goods_stock > 0.20:
                            dl_r = ac_r.luxury_goods_stock * a_frac
                            ac_r.luxury_goods_stock = max(0.0, ac_r.luxury_goods_stock - dl_r)
                            riot_dmg_c += int(round(dl_r * p_lux))
                        if ac_r.housing_stock > 0.50:
                            dh_r = min(0.04, ac_r.housing_stock * 0.40 * a_frac)
                            ac_r.housing_stock = max(0.20, ac_r.housing_stock - dh_r)
                            riot_dmg_c += int(round(dh_r * self.house_price_cents))

                # 4) Clashes & Casualties (participating rioters + GOV_POLICE)
                riot_cas_cnt = 0
                p_clash_rioter = min(0.35, 0.06 + 0.08 * police_per_100_r)
                for rm in mob_members:
                    if self.rng.random() < p_clash_rioter:
                        dmg_hr = self.rng.uniform(0.04, 0.12)
                        rm.health = max(0.05, rm.health - dmg_hr)
                        rm.illness_severity += 0.50 * dmg_hr
                        riot_cas_cnt += 1
                police_cits_r = [c_p for c_p in alive_all_r if c_p.employed_at == "GOV_POLICE"]
                p_clash_police = min(0.45, 0.10 + 0.25 * overwhelm)
                for pc_r in police_cits_r:
                    if self.rng.random() < p_clash_police:
                        dmg_hp = self.rng.uniform(0.03, 0.09)
                        pc_r.health = max(0.05, pc_r.health - dmg_hp)
                        pc_r.illness_severity += 0.45 * dmg_hp
                        riot_cas_cnt += 1

                self.last_riot_casualties = riot_cas_cnt
                self.last_riot_damage_cents = riot_dmg_c
                self.riot_chill_qtrs = max(self.riot_chill_qtrs, 3)
                self.riot_unrest_momentum = min(1.0, self.riot_unrest_momentum * 0.55 + 0.35)
            else:
                self.riot_unrest_momentum *= 0.65
                if self.riot_unrest_momentum < 1e-4:
                    self.riot_unrest_momentum = 0.0

        if self.enable_gig_clearing or self.enable_active_survival or self.enable_food_riots or self.enable_speculator_banks:
            for hid in live_hids:
                c = self.citizens[hid]
                if not c.alive or hid not in step7_ctx:
                    continue
                fam_eq, effective_shelter = step7_ctx[hid][0], step7_ctx[hid][1]
                _run_mortality_grad_fertility(hid, c, fam_eq, effective_shelter, new_dur_lux_map_7c.get(hid, 0.0))

        self.last_med_coverage = round(med_cov_sum / med_sick_cnt, 4) if med_sick_cnt > 0 else 1.0
        self.last_mean_vice_ill_q = round(vice_ill_total_sum / vice_ill_n, 5) if vice_ill_n > 0 else 0.0
        self._tb_sec_buyer_pool = None

        # 7.2 Household Pantry Restocking (50% High-Spoilage Perishable / 50% Low-Spoilage Staple)
        # Executed after all households finish immediate consumption so discretionary restocking never starves survival demand.
        restock_hids = [k for k, v in self.citizens.items() if v.alive]
        self.rng.shuffle(restock_hids)
        pantry_prec_floor = int(0.30 * natural_wage_cents)
        if food_price_cheap and (not farm_shortage_mkt):
            pantry_mult = 1.50
        elif food_price_spike or farm_shortage_mkt:
            pantry_mult = 0.70
        else:
            pantry_mult = 1.25

        staple_mult_cfg = max(0.0, float(getattr(self, "staple_pantry_mult", 2.0)))
        use_fp_extrap = bool(getattr(self, "food_price_extrapolation", False))
        for r_hid in restock_hids:
            rc = self.citizens[r_hid]
            if not rc.alive:
                continue
            rc_dep = self.ledger.get(r_hid, "deposit")
            if rc_dep <= pantry_prec_floor + 5_00:
                continue
            r_fam_eq = 1.0 + 0.45 * len(rc.dependents_qtrs)
            r_sub_food = 0.78 * r_fam_eq
            tgt_perish = 0.50 * pantry_mult * r_sub_food
            if use_fp_extrap:
                carry_q_r = SPOIL_FOOD_STAPLE + (self._deposit_rate(rc.bank) / 4.0)
                net_food_signal = exp_food_p_growth_q - carry_q_r
                if net_food_signal > 0.0:
                    extrap_mult = math.exp(min(1.10, 3.5 * net_food_signal))
                    staple_base_mult = max(pantry_mult, 1.25)
                elif exp_food_p_growth_q < 0.0:
                    extrap_mult = math.exp(max(-1.20, 3.5 * exp_food_p_growth_q))
                    staple_base_mult = min(pantry_mult, 1.25)
                else:
                    extrap_mult = 1.0
                    staple_base_mult = pantry_mult
                tgt_staple = 0.50 * staple_mult_cfg * staple_base_mult * extrap_mult * r_sub_food
                eff_staple_scale = max(1.0, staple_mult_cfg * extrap_mult)
                pantry_bgt_frac = min(0.70, 0.45 + 0.10 * max(0.0, eff_staple_scale - 1.0))
            elif staple_mult_cfg == 1.0:
                tgt_staple = 0.50 * pantry_mult * r_sub_food
                pantry_bgt_frac = 0.45
            else:
                tgt_staple = 0.50 * staple_mult_cfg * pantry_mult * r_sub_food
                pantry_bgt_frac = min(0.70, 0.45 + 0.10 * max(0.0, staple_mult_cfg - 1.0))
            gap_p = max(0.0, tgt_perish - rc.pantry_perish)
            gap_s = max(0.0, tgt_staple - rc.pantry_staple)
            if gap_p <= 0.02 and gap_s <= 0.02:
                continue
            max_pantry_bgt = int((rc_dep - pantry_prec_floor) * pantry_bgt_frac)
            if max_pantry_bgt < 5_00:
                continue
            tot_gap = gap_p + gap_s
            bgt_p = int(round(max_pantry_bgt * (gap_p / tot_gap))) if gap_p > 0.02 else 0
            dep_before_p = rc_dep
            if gap_p > 0.02 and bgt_p > 0:
                got_pp = buy_food(rc, gap_p, bgt_p, mode="perish", allow_merchants=False, include_tail=False)
                if got_pp > 0.0:
                    rc.pantry_perish += got_pp
                    self.last_pantry_restocked_u += got_pp
            if gap_s > 0.02:
                dep_after_p = self.ledger.get(r_hid, "deposit")
                spent_p = max(0, dep_before_p - dep_after_p)
                rem_bgt_s = max(0, min(max_pantry_bgt - spent_p, dep_after_p - pantry_prec_floor))
                if rem_bgt_s > 0:
                    got_ps = buy_food(rc, gap_s, rem_bgt_s, mode="staple", allow_merchants=True, include_tail=False)
                    if got_ps > 0.0:
                        rc.pantry_staple += got_ps
                        self.last_pantry_restocked_u += got_ps

        # 7.3 FINANCE_BIZ Commodity Merchant Surplus Buying (STRICTLY from farms' low-spoilage food_staple_inv!)
        # Strictly mutually exclusive with selling quarters (no same-quarter wash-trading when supply is tight or spiking!)
        staple_farms_now = [f_s for f_s in self.firms.values() if f_s.sector == "FOOD" and f_s.food_staple_inv > 0.05]
        unsold_staple_tot = sum(f_s.food_staple_inv for f_s in staple_farms_now)
        staple_glut_ratio = unsold_staple_tot / max(1.0, town_sub_food_u)
        price_disc = (bench_rfp - cur_rfp) / max(1e-6, bench_rfp)
        if deep_fut_on:
            tot_merch_grain_73 = sum(
                mf_g.grain_stock for mf_g in self.firms.values()
                if mf_g.sector == "FINANCE_BIZ" and mf_g.grain_stock > 0.0
            )
            target_wh_u = max(1.0, 3.0 * town_sub_food_u)
            if (
                unsold_staple_tot >= 1.0
                and (not farm_shortage_mkt)
                and (not food_price_spike)
                and (tot_merch_grain_73 < 3.15 * town_sub_food_u)
                and (food_price_cheap or (staple_glut_ratio >= 0.05 and cur_rfp <= 1.04 * bench_rfp) or (tot_merch_grain_73 < target_wh_u and cur_rfp <= 1.04 * bench_rfp))
            ):
                p_mach_73 = _sec_mkt_price("MACHINERY")
                p_struct_73 = max(1, int(round(p_con / 6.5)))
                merchants = [
                    mf_b for mf_b in self.firms.values()
                    if mf_b.sector == "FINANCE_BIZ"
                    and mf_b.illiquid_streak == 0
                    and firm_grain_units_sold.get(mf_b.fid, 0.0) < 1.0
                ]
                self.rng.shuffle(merchants)
                per_merch_tgt_u = max(0.50 * town_sub_food_u, (3.30 * town_sub_food_u) / max(1, len(merchants)) * 1.35)
                agg_wh_rem_u = max(0.0, 3.20 * town_sub_food_u - tot_merch_grain_73)
                for mf_b in merchants:
                    if agg_wh_rem_u < 0.25:
                        break
                    staple_farms_now = [f_s for f_s in staple_farms_now if f_s.food_staple_inv > 0.05]
                    if not staple_farms_now:
                        break
                    r_dep_m = self._deposit_rate(mf_b.bank) * 0.85
                    r_loan_m = self._loan_rate(mf_b.bank)
                    carry_cash_q = SPOIL_FOOD_STAPLE + (r_dep_m / 4.0)
                    carry_loan_q = SPOIL_FOOD_STAPLE + (r_loan_m / 4.0)
                    res_def_frac = max(0.0, (target_wh_u - tot_merch_grain_73) / target_wh_u)
                    scarcity_opt_gain = 0.16 * res_def_frac + 0.10 * (res_def_frac ** 2)
                    expected_arb_gain = max(0.0, price_disc) + 0.14 * max(0.0, staple_glut_ratio - 0.04) + scarcity_opt_gain
                    if not (food_price_cheap or expected_arb_gain > carry_cash_q):
                        continue

                    w_buf_m = max(mf_b.guild_wage_cents * 3, firm_wages_paid.get(mf_b.fid, 0) * 2)
                    cur_d_m = (-self.ledger.get(mf_b.fid, "loan_liab")) + (-self.ledger.get(mf_b.fid, "corp_bond_liab"))
                    int_buf_m = int(round(cur_d_m * (r_loan_m / 4.0) * 2.0))
                    mf_dep = self.ledger.get(mf_b.fid, "deposit")
                    fixed_val_m = int(round(mf_b.structures * p_struct_73 + mf_b.machinery * p_mach_73))
                    cur_grain_val = int(round(mf_b.grain_stock * p_food))
                    fwd_adv_m = sum(int(fc_73.get("advance_cents", 0)) for fc_73 in self.open_futures if fc_73["dealer_fid"] == mf_b.fid)
                    max_grain_val = max(
                        4_000_00,
                        int(round(per_merch_tgt_u * p_food)),
                        int(0.85 * (fixed_val_m + mf_dep + cur_grain_val)),
                    )
                    rem_grain_cap = max(0, max_grain_val - cur_grain_val)
                    if rem_grain_cap < max(100_00, p_food):
                        continue

                    surp_cash_m = max(0, mf_dep - w_buf_m - int_buf_m)
                    buy_frac = min(0.75, 0.35 + 2.0 * expected_arb_gain)
                    cash_bgt_m = min(rem_grain_cap, int(surp_cash_m * buy_frac))

                    # Collateralized 70%-LTV warehouse bank loan headroom (drawn on-demand inside farm loop — zero wasted debt!)
                    min_car_m = self._bank_lending_car_floor(mf_b.bank, 0.082, 0.092)
                    d_eq_73 = fixed_val_m + cur_grain_val + fwd_adv_m + mf_dep - cur_d_m
                    loan_room_73 = 0
                    if (
                        expected_arb_gain > carry_loan_q
                        and d_eq_73 > max(400_00, int(0.25 * (cur_grain_val + fwd_adv_m)))
                        and self._bank_car(mf_b.bank) > min_car_m
                        and cash_bgt_m < rem_grain_cap
                    ):
                        # Up to 70% LTV against fixed plant + existing grain + prepaid forwards + newly bought grain, capped at 2.2x equity
                        collat_73 = fixed_val_m + cur_grain_val + fwd_adv_m
                        ltv_room_73 = max(0, int(0.70 * (collat_73 + rem_grain_cap)) - cur_d_m)
                        eq_room_73 = max(0, int(2.20 * d_eq_73) - cur_d_m)
                        loan_room_73 = min(rem_grain_cap - cash_bgt_m, ltv_room_73, eq_room_73)

                    if cash_bgt_m + loan_room_73 < p_food:
                        continue

                    ordered_sf = self._logit_order_firms(staple_farms_now, beta=7.0, k_sample=6, include_tail=True)
                    rem_cash_73 = cash_bgt_m
                    rem_loan_73 = loan_room_73
                    for sf in ordered_sf:
                        if agg_wh_rem_u < 0.10 or sf.food_staple_inv <= 0.05:
                            continue
                        if sf.price_cents > int(round(p_food * 1.06)):
                            continue
                        tot_rem_73 = rem_cash_73 + rem_loan_73
                        if tot_rem_73 < sf.price_cents:
                            break
                        q_avail_sf = min(agg_wh_rem_u, sf.food_staple_inv * (0.92 if food_price_cheap else 0.80))
                        q_buy = min(q_avail_sf, tot_rem_73 / max(1, sf.price_cents))
                        cost_buy = int(round(q_buy * sf.price_cents))
                        if q_buy <= 1e-4 or cost_buy <= 0:
                            continue
                        need_l_73 = max(0, cost_buy - rem_cash_73)
                        if need_l_73 > 0:
                            if self._bank_car(mf_b.bank) <= min_car_m:
                                rem_loan_73 = 0
                                continue
                            drawn_73 = self._create_loan(mf_b.bank, mf_b.fid, min(need_l_73, rem_loan_73))
                            rem_loan_73 = max(0, rem_loan_73 - drawn_73)
                            if rem_cash_73 + drawn_73 < cost_buy:
                                avail_73 = rem_cash_73 + drawn_73
                                q_buy = min(q_buy, avail_73 / max(1, sf.price_cents))
                                cost_buy = int(round(q_buy * sf.price_cents))
                                if q_buy <= 1e-4 or cost_buy <= 0:
                                    rem_cash_73 = avail_73
                                    continue
                                used_c_73 = max(0, cost_buy - drawn_73)
                                rem_cash_73 = max(0, rem_cash_73 - used_c_73)
                            else:
                                rem_cash_73 = max(0, rem_cash_73 + drawn_73 - cost_buy)
                        else:
                            rem_cash_73 = max(0, rem_cash_73 - cost_buy)

                        if self._transfer(mf_b.fid, mf_b.bank, sf.fid, sf.bank, cost_buy):
                            _, ds_taken = sf.deduct_food(q_buy, mode="staple")
                            if ds_taken > 0.0:
                                old_g_val = mf_b.grain_stock * mf_b.grain_avg_cost_cents
                                mf_b.grain_stock += ds_taken
                                mf_b.grain_avg_cost_cents = (old_g_val + cost_buy) / max(1e-9, mf_b.grain_stock)
                                firm_rev[sf.fid] = firm_rev.get(sf.fid, 0) + cost_buy
                                units_sold[sf.fid] = units_sold.get(sf.fid, 0.0) + ds_taken
                                self.last_merchant_grain_bought_u += ds_taken
                                self.last_merchant_grain_cost_cents += cost_buy
                                tot_merch_grain_73 += ds_taken
                                agg_wh_rem_u = max(0.0, agg_wh_rem_u - ds_taken)
        elif (
            unsold_staple_tot >= 1.0
            and self.last_merchant_grain_sold_u < 1.0
            and (not farm_shortage_mkt)
            and (not farm_tight_mkt)
            and (not food_price_spike)
            and (food_price_cheap or (staple_glut_ratio >= 0.12 and cur_rfp <= 1.00 * bench_rfp))
        ):
            p_mach_73 = _sec_mkt_price("MACHINERY")
            p_struct_73 = max(1, int(round(p_con / 6.5)))
            merchants = [
                mf_b for mf_b in self.firms.values()
                if mf_b.sector == "FINANCE_BIZ" and mf_b.illiquid_streak == 0
            ]
            self.rng.shuffle(merchants)
            for mf_b in merchants:
                staple_farms_now = [f_s for f_s in staple_farms_now if f_s.food_staple_inv > 0.05]
                if not staple_farms_now:
                    break
                r_dep_m = self._deposit_rate(mf_b.bank) * 0.85
                r_loan_m = self._loan_rate(mf_b.bank)
                carry_cash_q = SPOIL_FOOD_STAPLE + (r_dep_m / 4.0)
                carry_loan_q = SPOIL_FOOD_STAPLE + (r_loan_m / 4.0)
                expected_arb_gain = max(0.0, price_disc) + 0.14 * max(0.0, staple_glut_ratio - 0.06)
                if not (food_price_cheap or expected_arb_gain > carry_cash_q):
                    continue

                w_buf_m = max(mf_b.guild_wage_cents * 3, firm_wages_paid.get(mf_b.fid, 0) * 2)
                mf_dep = self.ledger.get(mf_b.fid, "deposit")
                fixed_val_m = int(round(mf_b.structures * p_struct_73 + mf_b.machinery * p_mach_73))
                cur_grain_val = int(round(mf_b.grain_stock * p_food))
                max_grain_val = max(4_000_00, int(0.65 * (fixed_val_m + mf_dep + cur_grain_val)))
                rem_grain_cap = max(0, max_grain_val - cur_grain_val)
                if rem_grain_cap < max(100_00, p_food):
                    continue

                surp_cash_m = max(0, mf_dep - w_buf_m)
                buy_frac = min(0.55, 0.22 + 2.2 * expected_arb_gain)
                buy_bgt_m = min(rem_grain_cap, int(surp_cash_m * buy_frac))

                # Modest working-capital borrowing if expected arbitrage spread strongly beats loan funding + 3% storage loss
                if (
                    expected_arb_gain > carry_loan_q * 1.45
                    and mf_b.expected_roi > 0.0
                    and buy_bgt_m < rem_grain_cap
                ):
                    min_car_m = self._bank_lending_car_floor(mf_b.bank, 0.082, 0.092)
                    cur_d_m = (-self.ledger.get(mf_b.fid, "loan_liab")) + (-self.ledger.get(mf_b.fid, "corp_bond_liab"))
                    max_d_m = int(0.45 * (fixed_val_m + int(cur_grain_val * 0.70)))
                    loan_room = max(0, max_d_m - cur_d_m)
                    want_arb_loan = min(rem_grain_cap - buy_bgt_m, loan_room, int(fixed_val_m * 0.25))
                    if want_arb_loan >= 200_00 and self._bank_car(mf_b.bank) > min_car_m:
                        buy_bgt_m += self._create_loan(mf_b.bank, mf_b.fid, want_arb_loan)

                if buy_bgt_m < p_food:
                    continue

                ordered_sf = self._logit_order_firms(staple_farms_now, beta=7.0, k_sample=6, include_tail=True)
                rem_b_m = buy_bgt_m
                for sf in ordered_sf:
                    if rem_b_m < sf.price_cents or sf.food_staple_inv <= 0.05:
                        continue
                    if sf.price_cents > int(round(p_food * 1.05)):
                        continue
                    avail_c_m = min(rem_b_m, self.ledger.get(mf_b.fid, "deposit"))
                    q_avail_sf = sf.food_staple_inv * (0.90 if food_price_cheap else 0.75)
                    q_buy = min(q_avail_sf, avail_c_m / max(1, sf.price_cents))
                    cost_buy = int(round(q_buy * sf.price_cents))
                    if q_buy > 1e-4 and cost_buy > 0 and self._transfer(mf_b.fid, mf_b.bank, sf.fid, sf.bank, cost_buy):
                        _, ds_taken = sf.deduct_food(q_buy, mode="staple")
                        if ds_taken > 0.0:
                            old_g_val = mf_b.grain_stock * mf_b.grain_avg_cost_cents
                            mf_b.grain_stock += ds_taken
                            mf_b.grain_avg_cost_cents = (old_g_val + cost_buy) / max(1e-9, mf_b.grain_stock)
                            firm_rev[sf.fid] = firm_rev.get(sf.fid, 0) + cost_buy
                            units_sold[sf.fid] = units_sold.get(sf.fid, 0.0) + ds_taken
                            self.last_merchant_grain_bought_u += ds_taken
                            self.last_merchant_grain_cost_cents += cost_buy
                            rem_b_m -= cost_buy

        self.real_food_price_hist.append(cur_rfp)
        if len(self.real_food_price_hist) > 20:
            del self.real_food_price_hist[:-20]

        # 7A-Crime. Endogenous Crime (SFC Property Redistribution + Physical Destruction) Checked by Policing
        surviving_citizens = [c for c in self.citizens.values() if c.alive]
        police_eff = sum(
            c.health * c.work_hours_frac for c in surviving_citizens if c.employed_at == "GOV_POLICE"
        )
        police_per_100 = (100.0 * police_eff) / max(50, len(surviving_citizens))
        police_deterrence = math.exp(-0.41 * police_per_100)

        affluent_victims = [
            c for c in surviving_citizens
            if self.ledger.get(c.hid, "deposit") > int(1.25 * natural_wage_cents) or c.luxury_goods_stock > 0.65
        ]
        firm_list_crime = list(self.firms.values())
        crime_incidents = vice_crime_inc + gig_crime_inc + pre_crime_incidents
        crime_stolen_cents = gig_crime_stolen_c + pre_crime_stolen_cents
        crime_destroyed_cents = pre_crime_destroyed_cents
        low_school_crime_pen = (
            0.25 * (0.65 - school_quality_now) / 0.30
            if (self.enable_smooth_fiscal_school and school_quality_now < 0.65)
            else 0.0
        )

        for offender in surviving_citizens:
            if offender.retired or str(offender.employed_at).startswith("GOV") or offender.hid in pilfered_hids_7a:
                continue
            off_dep = self.ledger.get(offender.hid, "deposit")
            off_fin = off_dep + self.ledger.get(offender.hid, "tbills") + self.ledger.get(offender.hid, "corp_bonds")
            if off_fin > int(2.0 * natural_wage_cents):
                continue
            is_deprived = (
                offender.employed_at is None
                or offender.nutrition < 0.85
                or off_dep < int(0.35 * natural_wage_cents)
                or (self.enable_vice_markets and offender.vice_habit >= 0.35 and off_dep < int(0.75 * natural_wage_cents))
            )
            if not is_deprived:
                continue
            depriv_score = (
                (0.45 if offender.employed_at is None else 0.06)
                + 0.70 * max(0.0, 0.90 - offender.nutrition)
                + (0.35 if off_dep < int(0.35 * natural_wage_cents) else 0.0)
                + (0.25 * offender.vice_habit if (self.enable_vice_markets and off_dep < int(0.75 * natural_wage_cents)) else 0.0)
                + low_school_crime_pen
            )
            p_crime = min(0.42, 0.115 * depriv_score * police_deterrence)
            if self.rng.random() >= p_crime:
                continue

            crime_incidents += 1
            ce_cr = self._crim_eff(offender) if self.enable_criminal_record else 0.0
            dmg_scale_cr = (1.0 - 0.62 * ce_cr) if self.enable_criminal_record else 1.0
            if affluent_victims and self.rng.random() < 0.55:
                vic = self.rng.choice(affluent_victims)
                if vic.alive and vic.hid != offender.hid:
                    vic_dep = self.ledger.get(vic.hid, "deposit")
                    if self.enable_criminal_record and ce_cr > 0.0:
                        steal_c = min(
                            int(vic_dep * (0.055 + 0.040 * ce_cr)),
                            int((0.42 + 0.23 * ce_cr) * natural_wage_cents),
                        )
                    else:
                        steal_c = min(int(vic_dep * 0.055), int(0.42 * natural_wage_cents))
                    if steal_c > 0 and self._transfer(vic.hid, vic.bank, offender.hid, offender.bank, steal_c):
                        crime_stolen_cents += steal_c
                    if vic.luxury_goods_stock > 0.20:
                        lux_hit = vic.luxury_goods_stock * 0.11
                        fence_frac_cr = (0.58 + 0.32 * ce_cr) if self.enable_criminal_record else 0.60
                        lux_fenced = lux_hit * fence_frac_cr
                        lux_destroyed = lux_hit - lux_fenced
                        vic.luxury_goods_stock = max(0.0, vic.luxury_goods_stock - lux_hit)
                        offender.luxury_goods_stock += lux_fenced
                        crime_stolen_cents += int(round(lux_fenced * p_lux_used))
                        crime_destroyed_cents += int(round(lux_destroyed * p_lux))
                    if vic.housing_stock > 0.50:
                        h_dmg = min(0.030, vic.housing_stock * 0.012) * dmg_scale_cr
                        vic.housing_stock -= h_dmg
                        crime_destroyed_cents += int(round(h_dmg * self.house_price_cents))
            elif firm_list_crime:
                vf = self.rng.choice(firm_list_crime)
                if self.enable_criminal_record and ce_cr > 0.0:
                    till_frac_cr = (1.0 / 28.0) + ((1.0 / 15.0) - (1.0 / 28.0)) * ce_cr
                    till_steal = min(
                        int(self.ledger.get(vf.fid, "deposit") * till_frac_cr),
                        int((0.38 + 0.24 * ce_cr) * natural_wage_cents),
                    )
                else:
                    till_steal = min(self.ledger.get(vf.fid, "deposit") // 28, int(0.38 * natural_wage_cents))
                if till_steal > 0 and self._transfer(vf.fid, vf.bank, offender.hid, offender.bank, till_steal):
                    firm_rev[vf.fid] = max(0, firm_rev[vf.fid] - till_steal)
                    crime_stolen_cents += till_steal
                if self.enable_active_survival and vf.sector == "FOOD" and vf.inventory > 0.10:
                    fam_eq_cr = 1.0 + 0.45 * len(offender.dependents_qtrs)
                    inv_take_cr = min(vf.inventory * 0.035, 1.5 * fam_eq_cr, vf.inventory)
                    if inv_take_cr > 1e-4:
                        vf.deduct_food(inv_take_cr, mode="general")
                        edible_frac_cr = (1.0 - 0.15 * dmg_scale_cr) if self.enable_criminal_record else 0.85
                        edible_cr = inv_take_cr * edible_frac_cr
                        spoiled_cr = inv_take_cr - edible_cr
                        offender.pantry_perish += edible_cr
                        self.last_crime_food_stolen_u += edible_cr
                        crime_stolen_cents += int(round(edible_cr * vf.price_cents))
                        crime_destroyed_cents += int(round(spoiled_cr * vf.price_cents))
                elif self.enable_active_survival and vf.sector == "FINANCE_BIZ" and vf.grain_stock > 0.10:
                    fam_eq_cr = 1.0 + 0.45 * len(offender.dependents_qtrs)
                    g_take_cr = min(vf.grain_stock * 0.025, 1.5 * fam_eq_cr, vf.grain_stock)
                    if g_take_cr > 1e-4:
                        unit_gb_cr = vf.grain_avg_cost_cents if vf.grain_avg_cost_cents > 0.0 else float(p_food)
                        vf.grain_stock = max(0.0, vf.grain_stock - g_take_cr)
                        if vf.grain_stock <= 1e-6:
                            vf.grain_stock = 0.0
                            vf.grain_avg_cost_cents = 0.0
                        edible_frac_gcr = (1.0 - 0.15 * dmg_scale_cr) if self.enable_criminal_record else 0.85
                        edible_gcr = g_take_cr * edible_frac_gcr
                        spoiled_gcr = g_take_cr - edible_gcr
                        offender.pantry_perish += edible_gcr
                        self.last_crime_food_stolen_u += edible_gcr
                        crime_stolen_cents += int(round(edible_gcr * p_food))
                        crime_destroyed_cents += int(round(spoiled_gcr * p_food))
                        firm_riot_grain_loss[vf.fid] = firm_riot_grain_loss.get(vf.fid, 0) + int(round(g_take_cr * unit_gb_cr))
                elif vf.sector != "ENERGY" and vf.inventory > 0.10:
                    inv_dmg_f = 0.035 * dmg_scale_cr
                    inv_dmg = vf.inventory * inv_dmg_f
                    if vf.sector == "FOOD":
                        vf.food_perish_inv *= (1.0 - inv_dmg_f)
                        vf.food_staple_inv *= (1.0 - inv_dmg_f)
                        vf.sync_food_inv()
                    else:
                        vf.inventory -= inv_dmg
                    crime_destroyed_cents += int(round(inv_dmg * vf.price_cents))
                if vf.structures > 1.0:
                    st_dmg = vf.structures * 0.010 * dmg_scale_cr
                    vf.structures -= st_dmg
                    crime_destroyed_cents += int(round(st_dmg * 350_00))
            if self.enable_criminal_record:
                offender.criminal_record += 0.07
        self.last_crime_incidents_prev = crime_incidents

        # 7B. Leveraged Buy-To-Let (BTL) Acquisitions, Vacancy-Driven Rent, Order-Book Price Discovery & Portfolio Allocation
        rental_owners = [c for c in self.citizens.values() if c.alive and c.rental_housing_stock > 0.05]
        btl_investors = [
            c for c in self.citizens.values()
            if c.alive and c.housing_stock >= 0.85
            and (self.ledger.get(c.hid, "deposit") + self.ledger.get(c.hid, "tbills")) > 1_800_00
        ]
        active_whole_listings = [
            lst for lst in whole_home_listings if lst["active"] and lst["seller"].alive
        ]

        rental_vacancy_rate = max(0.0, 1.0 - (total_rental_units_leased / max(0.5, total_rental_supply)))
        if rental_vacancy_rate < 0.07:
            self.rent_price_cents = max(1, int(round(self.rent_price_cents * 1.030)) + 1)
        elif rental_vacancy_rate > 0.14:
            self.rent_price_cents = max(1, int(round(self.rent_price_cents * 0.975)))

        net_rental_yield = (4.0 * self.rent_price_cents) / max(100, self.house_price_cents) - 4.0 * self.depr_housing
        exp_hp_gain_ann = 4.0 * exp_hp_growth_q
        expected_btl_return = net_rental_yield + 0.60 * exp_hp_gain_ann
        btl_mortgages_new = 0

        if rental_owners and rental_vacancy_rate < 0.12 and net_rental_yield >= 0.45 * self._deposit_rate():
            for ll in rental_owners:
                maint_need = ll.rental_housing_stock * (self.depr_housing / (1.0 - self.depr_housing))
                if maint_need > 0.005:
                    maint_bgt = max(0, self.ledger.get(ll.hid, "deposit") - 600_00) // 4
                    if maint_bgt > 0:
                        ll.rental_housing_stock += buy_sec(ll, "CONSTRUCTION", maint_need, maint_bgt)

        btl_spread_hurdle = max(-0.015, 0.010 - 0.035 * monet_flight)
        if btl_investors and rental_vacancy_rate < (0.10 + 0.06 * monet_flight) and net_rental_yield > 0.004 and (
            expected_btl_return > self._deposit_rate() + btl_spread_hurdle
            or (rental_vacancy_rate < 0.04 and net_rental_yield > 0.70 * self._deposit_rate())
        ):
            for ll in sorted(
                btl_investors,
                key=lambda x: (x.rental_housing_stock > 0.25 or x.land_parcels > 0, self.ledger.get(x.hid, "deposit")),
                reverse=True,
            )[: max(12, int(round(12 * self.town_scale)))]:
                if self.ledger.get(ll.hid, "loan_liab") == 0 and self.ledger.get(ll.hid, "mortgage_liab") == 0 and self.rng.random() < 0.30:
                    chosen_btl_b = self._choose_bank_logit(beta_rate=45.0, use_mortgage=True)
                    if chosen_btl_b != ll.bank:
                        ll.bank = self._switch_entity_bank(ll.hid, ll.bank, chosen_btl_b)
                        bank_switches += 1

                ll_cash_eq = max(0, self.ledger.get(ll.hid, "deposit") - 1_400_00) // 2
                if ll_cash_eq < int(0.30 * self.house_price_cents):
                    continue

                btl_rate = self._mortgage_rate(ll.bank) + 0.004
                min_btl_car = self._bank_lending_car_floor(ll.bank, 0.085, 0.095)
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

        # Smooth Household Financial Portfolio Allocation (Per-Household Net-Worth-Rising Default-Risk Aversion!)
        # In market-clearing mode, Treasury holds its Primary Sovereign Bond Auction right here out of post-tax, post-consumption private savings!
        r_dep_port, r_tbill_ann, r_corp_net_port, _, _ = self._best_financial_returns()

        if self.market_clearing_treasury:
            # Lean working TSA cash target (~0.60x non-interest quarterly outlays, min $60k): finances the TRUE net deficit
            # without hoarding bank reserves in TGA or pre-demanding next quarter's coupons before coupons are paid!
            target_tsa_nxt = max(int(round(60_000_00 * self.town_scale)), int(round(0.60 * self._last_q_non_interest_outlays_cents)))
            tsa_pre_auc = self.ledger.get("Treasury", "tsa_fed")
            auc_need_q = max(0, target_tsa_nxt - tsa_pre_auc)
            self.last_tbill_auction_need_cents += auc_need_q
            issued_q = self._auction_treasury_to_private(
                auc_need_q, natural_wage_est=natural_wage_cents, record_demand=True
            )
            short_q = max(0, auc_need_q - issued_q)
            self.last_tbill_auction_shortfall_cents += short_q
            if short_q > 0 or self.last_fed_monetized_cents > 0 or self.last_sovereign_default_cents > 0:
                short_tot_q = short_q + self.last_fed_monetized_cents + self.last_sovereign_default_cents
                denom_a = max(1, target_tsa_nxt + self.last_fed_monetized_cents + self.last_sovereign_default_cents)
                cover_frac = max(0.35, 1.0 - (short_tot_q / float(denom_a)))
                self._treasury_austerity_state = max(0.35, 0.55 * self._treasury_austerity_state + 0.45 * cover_frac)
                self.cum_tbill_shortfall_qtrs += 1
            else:
                self._treasury_austerity_state = min(1.0, self._treasury_austerity_state + 0.12)
            self.last_treasury_austerity_mult = self._treasury_austerity_state

        liq_buf_p = int(1.60 * natural_wage_cents)
        bond_buy_orders_raw: List[Tuple[str, str, int]] = []
        bond_sell_orders_raw: List[Tuple[str, str, int]] = []
        tot_tb_buy_init = 0
        tot_tb_sell_init = 0

        if self.market_clearing_treasury:
            tb_buy_orders_raw: List[Tuple[str, str, int]] = []
            tb_sell_orders_raw: List[Tuple[str, str, int]] = []
            share_cb_by_hid: Dict[str, float] = {}
            for c in self.citizens.values():
                if not c.alive:
                    continue
                _, share_tb_c, share_cb_c = self._household_portfolio_shares(c, natural_wage_cents)
                share_cb_by_hid[c.hid] = share_cb_c
                dep_c = self.ledger.get(c.hid, "deposit")
                tb_c = self.ledger.get(c.hid, "tbills")
                cb_c = self.ledger.get(c.hid, "corp_bonds")
                investable = max(0, dep_c + tb_c + cb_c - liq_buf_p)
                target_tb = int(round(investable * share_tb_c))
                if tb_c > target_tb + 150_00:
                    s_tb = min(tb_c, int(0.35 * (tb_c - target_tb)))
                    if s_tb >= 100_00:
                        tb_sell_orders_raw.append((c.hid, c.bank, s_tb))
                elif tb_c < target_tb - 150_00:
                    ex_dep = max(0, dep_c - liq_buf_p)
                    b_tb = min(int(0.35 * (target_tb - tb_c)), ex_dep)
                    if b_tb >= 100_00:
                        tb_buy_orders_raw.append((c.hid, c.bank, b_tb))

            # Clear private household-to-household secondary T-bill market at par first
            tot_tb_buy_init = sum(a for _, _, a in tb_buy_orders_raw)
            tot_tb_sell_init = sum(a for _, _, a in tb_sell_orders_raw)
            sec_tb_cleared = min(tot_tb_buy_init, tot_tb_sell_init)
            rem_tb_buys: List[Tuple[str, str, int]] = []
            rem_tb_sells: List[Tuple[str, str, int]] = []
            if sec_tb_cleared > 0:
                tb_b_caps = {h: a for h, _, a in tb_buy_orders_raw}
                tb_s_caps = {h: a for h, _, a in tb_sell_orders_raw}
                tb_b_sh = self._pro_rata_shares(sec_tb_cleared, [(h, float(a)) for h, _, a in tb_buy_orders_raw], caps=tb_b_caps)
                tb_s_sh = self._pro_rata_shares(sec_tb_cleared, [(h, float(a)) for h, _, a in tb_sell_orders_raw], caps=tb_s_caps)
                tb_b_map = dict(tb_b_sh)
                tb_s_map = dict(tb_s_sh)
                self._match_two_pointer_tbills_secondary(
                    [(h, self.citizens[h].bank, a) for h, a in tb_b_sh],
                    [(h, self.citizens[h].bank, a) for h, a in tb_s_sh],
                )
                for h, b_h, orig_a in tb_buy_orders_raw:
                    left_b = orig_a - tb_b_map.get(h, 0)
                    if left_b >= 100_00:
                        rem_tb_buys.append((h, b_h, left_b))
                for h, b_h, orig_a in tb_sell_orders_raw:
                    left_s = orig_a - tb_s_map.get(h, 0)
                    if left_s >= 100_00:
                        rem_tb_sells.append((h, b_h, left_s))
            else:
                rem_tb_buys = list(tb_buy_orders_raw)
                rem_tb_sells = list(tb_sell_orders_raw)

            # Residual net sellers sell to commercial banks with excess reserves -> Treasury surplus -> Fed dealer fallback (if fed_backstop)
            for h_s, _, amt_s in rem_tb_sells:
                self._redeem_citizen_tbills(h_s, amt_s)
            # Residual net buyers buy from commercial banks' primary-dealer books at MTM (unfilled demand pushes yield down!)
            for h_b, _, amt_b in rem_tb_buys:
                self._bank_sell_tbills_to_citizen(h_b, amt_b, max_bank_frac=0.35)

            for c in self.citizens.values():
                if not c.alive:
                    continue
                dep_after_tb = self.ledger.get(c.hid, "deposit")
                tb_c_now = self.ledger.get(c.hid, "tbills")
                cb_c = self.ledger.get(c.hid, "corp_bonds")
                investable = max(0, dep_after_tb + tb_c_now + cb_c - liq_buf_p)
                target_cb = int(round(investable * share_cb_by_hid.get(c.hid, 0.0)))
                if cb_c < target_cb - 100_00 and dep_after_tb > liq_buf_p + 100_00:
                    b_ord = min(int(0.35 * (target_cb - cb_c)), dep_after_tb - liq_buf_p)
                    if b_ord >= 50_00:
                        bond_buy_orders_raw.append((c.hid, c.bank, b_ord))
                elif cb_c > target_cb + 100_00:
                    s_ord = min(cb_c, int(0.35 * (cb_c - target_cb)))
                    if s_ord >= 50_00:
                        bond_sell_orders_raw.append((c.hid, c.bank, s_ord))
                elif dep_after_tb < int(0.75 * liq_buf_p) and tb_c_now == 0 and cb_c >= 50_00:
                    em_sell = min(cb_c, max(50_00, liq_buf_p - dep_after_tb))
                    bond_sell_orders_raw.append((c.hid, c.bank, em_sell))
        else:
            for c in self.citizens.values():
                if not c.alive:
                    continue
                _, share_tb_c, share_cb_c = self._household_portfolio_shares(c, natural_wage_cents)
                dep_c = self.ledger.get(c.hid, "deposit")
                tb_c = self.ledger.get(c.hid, "tbills")
                cb_c = self.ledger.get(c.hid, "corp_bonds")
                fin_w_c = dep_c + tb_c + cb_c
                investable = max(0, fin_w_c - liq_buf_p)
                target_tb = int(round(investable * share_tb_c))
                target_cb = int(round(investable * share_cb_c))

                # Smooth 35%/qtr rebalancing of T-bills (also creates natural deposit disintermediation when T-bill yields jump!)
                if tb_c > target_tb + 150_00:
                    self._redeem_citizen_tbills(c.hid, min(tb_c, int(0.35 * (tb_c - target_tb))))
                elif tb_c < target_tb - 150_00:
                    ex_dep = max(0, self.ledger.get(c.hid, "deposit") - liq_buf_p)
                    buy_tb = min(int(0.35 * (target_tb - tb_c)), ex_dep)
                    if buy_tb >= 100_00:
                        self._buy_citizen_tbills(c.hid, buy_tb)

                # Queue Corporate Bond buy/sell orders (35%/qtr rebalancing + cash-need liquidity sales)
                dep_after_tb = self.ledger.get(c.hid, "deposit")
                if cb_c < target_cb - 100_00 and dep_after_tb > liq_buf_p + 100_00:
                    b_ord = min(int(0.35 * (target_cb - cb_c)), dep_after_tb - liq_buf_p)
                    if b_ord >= 50_00:
                        bond_buy_orders_raw.append((c.hid, c.bank, b_ord))
                elif cb_c > target_cb + 100_00:
                    s_ord = min(cb_c, int(0.35 * (cb_c - target_cb)))
                    if s_ord >= 50_00:
                        bond_sell_orders_raw.append((c.hid, c.bank, s_ord))
                elif dep_after_tb < int(0.75 * liq_buf_p) and self.ledger.get(c.hid, "tbills") == 0 and cb_c >= 50_00:
                    em_sell = min(cb_c, max(50_00, liq_buf_p - dep_after_tb))
                    bond_sell_orders_raw.append((c.hid, c.bank, em_sell))

        # Secondary Corporate Bond Market Clearing (household-to-household liquidity at par)
        tot_bond_buy_init = sum(a for _, _, a in bond_buy_orders_raw)
        tot_bond_sell_init = sum(a for _, _, a in bond_sell_orders_raw)
        sec_cb_cleared = min(tot_bond_buy_init, tot_bond_sell_init)
        rem_bond_buy_orders: List[Tuple[str, str, int]] = []
        if sec_cb_cleared > 0:
            buy_caps = {h: a for h, _, a in bond_buy_orders_raw}
            sell_caps = {h: a for h, _, a in bond_sell_orders_raw}
            buy_sec_sh = self._pro_rata_shares(sec_cb_cleared, [(h, float(a)) for h, _, a in bond_buy_orders_raw], caps=buy_caps)
            sell_sec_sh = self._pro_rata_shares(sec_cb_cleared, [(h, float(a)) for h, _, a in bond_sell_orders_raw], caps=sell_caps)
            buy_sec_map = dict(buy_sec_sh)
            sec_buys = [(h, self.citizens[h].bank, a) for h, a in buy_sec_sh]
            sec_sells = [(h, self.citizens[h].bank, a) for h, a in sell_sec_sh]
            self._match_two_pointer_corp_bonds("secondary", sec_buys, sec_sells)
            for h, b_h, orig_a in bond_buy_orders_raw:
                leftover = orig_a - buy_sec_map.get(h, 0)
                if leftover >= 50_00:
                    rem_bond_buy_orders.append((h, b_h, leftover))
        else:
            rem_bond_buy_orders = list(bond_buy_orders_raw)

        # Automatic Monetary Policy Open-Market Operations (exact zero-sum SFC; strictly inactive in fixed_rate)
        if self.monetary_regime == "base_money_growth" and self._base_money_r0_cents is not None and self.quarter >= 5:
            r_now_omo = self._unborrowed_reserves_cents()
            r_tgt_omo = self._base_money_target_at(self.quarter)
            delta_r_omo = int(round(0.75 * (r_tgt_omo - r_now_omo)))
            if delta_r_omo >= 100_00:
                self._fed_omo_buy_tbills(delta_r_omo, allow_helicopter_fallback=True)
            elif delta_r_omo <= -100_00:
                self._fed_omo_sell_tbills(-delta_r_omo)
        elif self.monetary_regime == "ngdp_level" and self.quarter >= 5:
            if self.policy_rate <= 0.0025 and self._last_ngdp_gap_log < -0.01:
                shortfall_q = max(0.0, (self._last_ngdp_target_ann_cents - self._last_ngdp_ann_cents) / 4.0)
                cap_qe_q = 0.85 * max(100_000_00, self._last_ngdp_ann_cents / 4.0)
                want_qe = int(round(min(cap_qe_q, 0.55 * shortfall_q)))
                if want_qe >= 100_00:
                    self._fed_omo_buy_tbills(want_qe, allow_helicopter_fallback=True)
            elif self._last_ngdp_gap_log > 0.01 and self.ledger.get("Fed", "tbills") > 0:
                want_qt = int(round(min(0.40, self._last_ngdp_gap_log) * 0.25 * max(100_000_00, self._last_ngdp_ann_cents / 4.0)))
                if want_qt >= 100_00:
                    self._fed_omo_sell_tbills(want_qt)
        elif self.monetary_regime == "ngdp_growth" and self.quarter >= 5:
            g_tgt_omo = math.log(max(0.5, 1.0 + self.monetary_target_pct / 100.0))
            e_gr_omo = self._last_ngdp_yoy_log - g_tgt_omo
            if self.policy_rate <= 0.0025 and e_gr_omo < -0.015:
                want_qe = int(round(min(0.70, abs(e_gr_omo) * 2.5) * 0.45 * max(100_000_00, self._last_ngdp_ann_cents / 4.0)))
                if want_qe >= 100_00:
                    self._fed_omo_buy_tbills(want_qe, allow_helicopter_fallback=True)
            elif e_gr_omo > 0.015 and self.ledger.get("Fed", "tbills") > 0:
                want_qt = int(round(min(0.40, e_gr_omo) * 0.25 * max(100_000_00, self._last_ngdp_ann_cents / 4.0)))
                if want_qt >= 100_00:
                    self._fed_omo_sell_tbills(want_qt)
        elif self.monetary_regime == "taylor_rule" and self.quarter >= 5:
            pi_gap_omo = self._last_cpi_yoy - (self.monetary_target_pct / 100.0)
            if self.policy_rate <= 0.0025 and pi_gap_omo < -0.015:
                want_qe = int(round(min(0.40, abs(pi_gap_omo)) * 0.35 * max(100_000_00, self._last_ngdp_ann_cents / 4.0)))
                if want_qe >= 100_00:
                    self._fed_omo_buy_tbills(want_qe, allow_helicopter_fallback=True)
            elif pi_gap_omo > 0.015 and self.ledger.get("Fed", "tbills") > 0:
                want_qt = int(round(min(0.40, pi_gap_omo) * 0.25 * max(100_000_00, self._last_ngdp_ann_cents / 4.0)))
                if want_qt >= 100_00:
                    self._fed_omo_sell_tbills(want_qt)
        elif self.monetary_regime == "gold_standard":
            self._step_gold_standard_operations(natural_wage_cents)

        # Statutory reserve-requirement compliance check (forces reserve-deficient banks to sell bonds at MTM or borrow at Fed window)
        rrr_chk = getattr(self, "reserve_req_rate", 0.10)
        for b_chk in list(self.banks):
            req_res_b = int(round(max(0, -self.ledger.get(b_chk, "deposit_liab")) * rrr_chk))
            if self.ledger.get(b_chk, "reserves") < req_res_b:
                self._settle_reserves(b_chk, req_res_b)
                if self.monetary_regime == "gold_standard":
                    rem_def = req_res_b - self.ledger.get(b_chk, "reserves")
                    if rem_def > 0 and self._bank_car(b_chk) > 0.035 and self.bank_receivership_qtrs.get(b_chk, 0) == 0:
                        peers_chk = self._peer_banks(b_chk, sort_by_reserves=True)
                        if peers_chk:
                            other_b = peers_chk[0]
                            pen_rate = min(0.035, max(0.010, (self.policy_rate + 0.02) / 4.0))
                            def_pen = int(round(pen_rate * rem_def))
                            if def_pen > 0:
                                self.ledger.post([
                                    (b_chk, "ib_liab", -def_pen), (other_b, "ib_asset", +def_pen),
                                    (b_chk, "bank_equity", +def_pen), (other_b, "bank_equity", -def_pen),
                                ])
                                self.bank_q_losses_cents[b_chk] = self.bank_q_losses_cents.get(b_chk, 0) + def_pen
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

        # 8A. Order-Driven Physical CapEx (Cash + Bank Loans + Corporate Bonds), 100% Direct R&D & Marginal Land
        capex_cents, rd_cents, firm_defaults = 0, 0, 0
        firm_liquidations, firm_entrants = 0, 0
        cleared_parcels_q = 0.0

        p_mach = _sec_mkt_price("MACHINERY")
        p_con_cap = _sec_mkt_price("CONSTRUCTION")
        p_struct_u = max(1, int(round(p_con_cap / 6.5)))
        avg_eng_w_rd = self._guild_weighted_wage("ENG")
        avg_med_w_rd = self._guild_weighted_wage("MEDICAL")
        rd_deflator_eng = max(1, int(round(avg_eng_w_rd / 2.2)))
        rd_deflator_med = max(1, int(round(avg_med_w_rd / 2.2)))
        if self.market_clearing_treasury:
            # Deflate R&D by both specialist wages AND capital-goods prices so high-inflation regimes cannot create fake real R&D from CPI/wage lag
            rd_deflator_eng = max(rd_deflator_eng, p_mach)
            rd_deflator_med = max(rd_deflator_med, p_mach)

        mach_sellers = [x for x in self.firms.values() if x.sector == "MACHINERY" and x.inventory > 0.05]
        con_sellers = [x for x in self.firms.values() if x.sector == "CONSTRUCTION" and x.inventory > 0.02]
        eng_researchers = [
            c for c in self.citizens.values()
            if c.alive and not c.retired and c.guild == "ENG" and c.employed_at in self.firms
        ] or [c for c in self.citizens.values() if c.alive and not c.retired and c.guild == "ENG"]
        med_researchers = [
            c for c in self.citizens.values()
            if c.alive and not c.retired and c.guild == "MEDICAL" and c.employed_at in self.firms
        ] or [c for c in self.citizens.values() if c.alive and not c.retired and c.guild == "MEDICAL"]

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
            for sf in self._logit_order_firms(cands, beta=6.5, k_sample=6, include_tail=True):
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

        # 8A-1. Compute Order-Driven Physical Capacity Gaps & Financing Choices (NO CapEx speed cap!)
        capex_plans: Dict[str, Tuple[int, int, int]] = {}  # fid -> (want_m_cents, want_s_cents, buf_8a)
        bond_issue_reqs: List[Tuple[str, str, int]] = []
        bond_backup_bank_info: Dict[str, Tuple[int, int, float]] = {}  # fid -> (req_amt, bank_headroom, min_car)

        n_food_8a = max(1, sum(1 for x in self.firms.values() if x.sector == "FOOD"))
        tot_ll_land_8a = sum(c.land_parcels for c in self.citizens.values() if c.alive and c.land_parcels > 0)
        leased_pf_8a = tot_ll_land_8a / n_food_8a
        avg_soil_8a = self.average_soil_quality()
        infra_8a = (self.public_infra / (1250.0 * self.town_scale)) ** 0.10

        for f in list(self.firms.values()):
            f.last_rd_intensity = 0.0
            wage_bill_8a = firm_wages_paid.get(f.fid, 0)
            if f.sector == "CONSTRUCTION":
                w_buf_8a = (f.guild_wage_cents + f.unskilled_wage_cents) // 2
            else:
                req_g_8a = SECTOR_GUILD[f.sector]
                w_buf_8a = f.unskilled_wage_cents if req_g_8a == "UNSKILLED" else f.guild_wage_cents

            fixed_asset_8a = max(
                1_00,
                int(round(f.structures * p_struct_u + f.machinery * p_mach + f.land_owned * self.land_price_cents)),
            )
            riot_chill_on = self.enable_food_riots and self.riot_chill_qtrs > 0
            r_loan_8a = self._loan_rate(f.bank) + (0.015 if riot_chill_on else 0.0)
            r_fin_best = min(r_loan_8a, self.corp_bond_yield)
            fwd_r_fin = r_fin_best + 0.45 * fwd_rate_delta
            front_run_capex_bonus = 0.020 if (fwd_rate_delta > 0.015 and r_fin_best < 0.075) else 0.0
            hurdle = max(
                0.02,
                fwd_r_fin + 0.020 + (0.010 if riot_chill_on else 0.0) + 0.35 * policy_vol + 0.03 * max(0.0, fwd_tax_delta) - front_run_capex_bonus,
            )

            # Full unit cost including physical capital depreciation + financing cost
            tfp_out_8a = self._firm_tfp_out(f, infra_8a)
            k_prod_8a = SECTOR_CAPITAL_PROD[f.sector] * tfp_out_8a
            cap_q_cost_per_k = (
                0.40 * (self.depr_struct + r_fin_best / 4.0) * p_struct_u
                + 0.60 * (self.depr_mach + r_fin_best / 4.0) * p_mach
            )
            full_u_cost = firm_var_unit_cost.get(f.fid, f.price_cents * 0.85) + (cap_q_cost_per_k / max(1e-6, k_prod_8a))
            eff_p_8a = float(f.price_cents)
            if (
                f.sector == "FOOD"
                and getattr(self, "enable_grain_futures", True)
                and f.contracted_fwd_qty_u > 0.0
                and f.contracted_fwd_price_cents > 0
            ):
                if deep_fut_on:
                    eff_p_8a = max(eff_p_8a, 0.45 * float(f.price_cents) + 0.55 * float(f.contracted_fwd_price_cents))
                else:
                    eff_p_8a = max(eff_p_8a, 0.65 * float(f.price_cents) + 0.35 * float(f.contracted_fwd_price_cents))
            unit_margin = (eff_p_8a - full_u_cost) / max(1.0, full_u_cost)

            # Order-driven desired physical capacity: smooth utilization scaling (v5.9) vs binary 0.78 cliff (legacy)
            has_excess_inv = (f.sector != "ENERGY") and (f.inventory > f.expected_demand * 0.85)
            k_util_f = firm_k_util.get(f.fid, 0.0)
            if self.enable_organic_dynamics:
                util_scale_capex = max(0.0, min(1.0, (k_util_f - 0.62) / 0.23))
                if unit_margin > 0.15 and f.stocked_out_last_q and k_util_f >= 0.62:
                    util_scale_capex = max(util_scale_capex, 0.50)
                capex_util_ok = util_scale_capex > 0.0
            else:
                util_scale_capex = 1.0
                capex_util_ok = k_util_f >= 0.78
            if (
                f.illiquid_streak == 0
                and (not has_excess_inv)
                and capex_util_ok
                and unit_margin > 0.02
                and (f.expected_roi > hurdle or (f.stocked_out_last_q and unit_margin > 0.08))
            ):
                growth_buf = 1.06 + 0.90 * max(0.0, unit_margin) + (0.12 if f.stocked_out_last_q else 0.0)
                desired_cap_out = max(0.5, f.expected_demand * growth_buf)
                desired_eff_k = desired_cap_out / max(1e-6, k_prod_8a)
                if f.sector == "FOOD":
                    eff_land_8a = max(0.25, (f.land_owned + leased_pf_8a) * avg_soil_8a)
                    desired_k_eq = (desired_eff_k / (eff_land_8a ** 0.45)) ** (1.0 / 0.55)
                else:
                    desired_k_eq = desired_eff_k

                # Cost-minimizing mix of structures (0.40) and machinery (0.60)
                ratio_s_m = (0.40 / 0.60) * (p_mach / max(1, p_struct_u))
                target_m = desired_k_eq * (ratio_s_m ** -0.40)
                target_s = desired_k_eq * (ratio_s_m ** 0.60)
                chill_capex_mult = 0.78 if riot_chill_on else 1.0
                need_m = max(0.0, target_m - f.machinery) * util_scale_capex * chill_capex_mult
                need_s = max(0.0, target_s - f.structures) * util_scale_capex * chill_capex_mult
                want_m_cents = int(round(need_m * p_mach))
                want_s_cents = int(round(need_s * p_struct_u))
                want_inv = want_m_cents + want_s_cents

                if want_inv >= 50_00:
                    buf_8a = max(w_buf_8a * 3, wage_bill_8a)
                    capex_plans[f.fid] = (want_m_cents, want_s_cents, buf_8a)
                    internal_8a = max(0, self.ledger.get(f.fid, "deposit") - buf_8a)
                    ext_need = max(0, want_inv - internal_8a)

                    if ext_need > 0 and f.expected_roi > r_fin_best + 0.015:
                        ltv_cap_8a = (
                            0.38
                            if (self._bank_car(f.bank) < 0.095 or self.bank_receivership_qtrs.get(f.bank, 0) > 0)
                            else 0.52
                        )
                        min_car_8a = self._bank_lending_car_floor(f.bank, 0.082, 0.092)
                        cur_bank_d = -self.ledger.get(f.fid, "loan_liab")
                        cur_bond_d = -self.ledger.get(f.fid, "corp_bond_liab")
                        max_tot_d = int(fixed_asset_8a * 0.58)
                        tot_headroom = max(0, max_tot_d - (cur_bank_d + cur_bond_d))
                        bank_headroom = (
                            max(0, int(fixed_asset_8a * ltv_cap_8a) - cur_bank_d)
                            if self._bank_car(f.bank) > min_car_8a
                            else 0
                        )
                        if tot_headroom > 50_00:
                            # Firms choose cheaper/available financing or combine bank loans + corporate bonds when expanding strongly
                            if self.corp_bond_yield <= r_loan_8a + 0.005:
                                req_b = min(ext_need, tot_headroom)
                                if req_b >= 50_00:
                                    bond_issue_reqs.append((f.fid, f.bank, req_b))
                                    bond_backup_bank_info[f.fid] = (req_b, min(bank_headroom, tot_headroom), min_car_8a)
                            else:
                                drawn_bank = 0
                                want_bank = min(ext_need, bank_headroom, tot_headroom)
                                if want_bank > 0:
                                    drawn_bank = self._create_loan(f.bank, f.fid, want_bank)
                                rem_ext = ext_need - drawn_bank
                                rem_tot_hr = max(0, tot_headroom - drawn_bank)
                                if rem_ext >= 50_00 and rem_tot_hr >= 50_00 and f.expected_roi > self.corp_bond_yield + 0.01:
                                    bond_issue_reqs.append((f.fid, f.bank, min(rem_ext, rem_tot_hr)))

        # 8A-2. Primary Corporate Bond Market Clearing (Buying Households -> Issuing Firms) & Endogenous Yield Discovery
        valid_buy_prim: List[Tuple[str, str, int]] = []
        for h_id, h_bk, ord_a in rem_bond_buy_orders:
            c_h = self.citizens.get(h_id)
            if c_h is not None and c_h.alive:
                avail_d = max(0, self.ledger.get(h_id, "deposit") - 50_00)
                cap_a = min(ord_a, avail_d)
                if cap_a >= 50_00:
                    valid_buy_prim.append((h_id, c_h.bank, cap_a))
        tot_buy_prim = sum(a for _, _, a in valid_buy_prim)
        tot_issue_req = sum(a for _, _, a in bond_issue_reqs)
        prim_cleared = min(tot_buy_prim, tot_issue_req)
        issued_by_firm: Dict[str, int] = {}
        if prim_cleared > 0:
            buy_p_caps = {h: a for h, _, a in valid_buy_prim}
            iss_p_caps = {fid: a for fid, _, a in bond_issue_reqs}
            buy_p_sh = self._pro_rata_shares(prim_cleared, [(h, float(a)) for h, _, a in valid_buy_prim], caps=buy_p_caps)
            iss_p_sh = self._pro_rata_shares(prim_cleared, [(fid, float(a)) for fid, _, a in bond_issue_reqs], caps=iss_p_caps)
            issued_by_firm = dict(iss_p_sh)
            left_prim = [(h, self.citizens[h].bank, a) for h, a in buy_p_sh]
            right_prim = [(fid, self.firms[fid].bank, a) for fid, a in iss_p_sh]
            self.last_corp_bond_issued_cents = self._match_two_pointer_corp_bonds("issue", left_prim, right_prim)

        # Backup bank loan draw for bond-first firms whose bond issuance was only partially filled
        for fid_bk, (req_b, b_hr, min_c_bk) in bond_backup_bank_info.items():
            short_b = req_b - issued_by_firm.get(fid_bk, 0)
            if short_b >= 50_00 and b_hr > 0:
                f_bk = self.firms[fid_bk]
                if self._bank_car(f_bk.bank) > min_c_bk:
                    self._create_loan(f_bk.bank, fid_bk, min(short_b, b_hr))

        # Unconditional Value-Added Nominal GDP & Sovereign Loss EMA Update (for ALL Treasury modes!)
        tot_tb_liab_now = -self.ledger.get("Treasury", "tbill_liab")
        gross_out_q_cents = (
            sum(int(round(firm_out_units.get(f.fid, 0.0) * f.price_cents)) for f in self.firms.values())
            + self.last_wool_rev_cents
        )
        non_rent_b2b_cents = max(0, sum(firm_b2b_cost.values()) - total_land_rent_cents)
        legal_vice_rev_cents = (
            (self.last_vice_goods_rev_cents + self.last_vice_serv_rev_cents)
            if (self.enable_vice_markets and self.vice_legal)
            else 0
        )
        gold_mint_va_cents = self.last_gold_mint_cents if self.monetary_regime == "gold_standard" else 0
        # Official measured Nominal GDP excludes unrecorded off-the-books activity (household P2P services & illegal vice)
        va_gdp_q_cents_exact = max(
            1_00,
            gross_out_q_cents - non_rent_b2b_cents + gov_wages_q_cents + legal_vice_rev_cents + gold_mint_va_cents,
        )
        if self.monetary_regime == "gold_standard" and self.gold_mining_mode == "elastic":
            self._gold_mining_labor_drag = min(0.15, 0.85 * (gold_mint_va_cents / float(va_gdp_q_cents_exact)))
        else:
            self._gold_mining_labor_drag = 0.0
        va_gdp_q_cents = max(int(round(100_000_00 * self.town_scale)), va_gdp_q_cents_exact)
        ann_gdp_cents = 4 * va_gdp_q_cents
        ann_gdp_cents_exact = 4 * va_gdp_q_cents_exact
        pub_debt_gdp = tot_tb_liab_now / float(ann_gdp_cents)
        self._last_pub_debt_gdp = pub_debt_gdp

        if tot_tb_start_q > 0:
            q_sov_loss = min(0.50, self.last_sovereign_default_cents / float(tot_tb_start_q))
            self.sovereign_loss_ema = 0.85 * self.sovereign_loss_ema + 0.15 * q_sov_loss
        else:
            self.sovereign_loss_ema *= 0.90

        # Endogenous Market-Clearing Sovereign Bond Yield Discovery (True Walrasian Tâtonnement; NO upper ceiling!)
        if self.market_clearing_treasury:
            tot_priv_tb_now = (
                sum(self.ledger.get(b, "tbills") for b in self.banks)
                + sum(self.ledger.get(c.hid, "tbills") for c in self.citizens.values() if c.alive)
            )
            primary_def_gdp = max(0.0, ((gov_outlays_cents - tbill_interest_cents) - tax_rev_cents) * 4.0) / float(ann_gdp_cents)

            auc_need = self.last_tbill_auction_need_cents
            auc_dem = self.last_tbill_auction_demand_cents
            auc_short = self.last_tbill_auction_shortfall_cents
            fed_mon = self.last_fed_monetized_cents
            retired_c = self.last_tbill_retired_cents

            tot_sup_q = auc_need + self.last_tbill_secondary_dealer_cents
            tot_dem_q = auc_dem + retired_c
            flow_50k = 50_000_00 * self.town_scale
            flow_100k = 100_000_00 * self.town_scale
            flow_scale = max(flow_50k, float(tot_sup_q + tot_dem_q))
            excess_flow = max(-1.0, min(1.0, (tot_sup_q - tot_dem_q) / flow_scale))

            shortfall_frac = auc_short / max(flow_50k, float(auc_need + auc_short))
            monet_frac = fed_mon / max(flow_50k, float(gov_outlays_cents))
            dealer_frac = self.last_tbill_secondary_dealer_cents / max(flow_50k, float(tot_priv_tb_now + flow_100k))
            self._tbill_monet_ema = 0.88 * self._tbill_monet_ema + 0.12 * monet_frac
            raw_imbal = max(0.0, excess_flow) + 1.2 * shortfall_frac + 2.0 * monet_frac + 0.8 * dealer_frac
            self._tbill_stress_ema = 0.82 * self._tbill_stress_ema + 0.18 * raw_imbal

            # Money-market floor anchored by central bank policy rate; smooth 20Q trend inflation & unbounded fiscal/default risk anchor
            floor_y = max(0.005, self.policy_rate * 0.85)
            fisher_y = max(floor_y, self._tbill_infl_ema + 0.008)
            debt_over = max(0.0, pub_debt_gdp - 1.80)
            debt_prem = 0.014 * math.log1p(debt_over)
            prim_def_prem = 0.10 * math.log1p(max(0.0, primary_def_gdp - 0.015))
            sov_def_prem = 0.18 * math.log1p((4.0 * self.sovereign_loss_ema) / 0.12)

            # Equilibrium market-clearing yield target (NO arbitrary upper ceiling, NO infinite backward-bending ratchet!)
            if excess_flow > 0.0 or auc_short > 0 or fed_mon > 0 or self.last_sovereign_default_cents > 0:
                mkt_spread = (
                    0.028 * max(0.0, excess_flow)
                    + 0.040 * shortfall_frac
                    + 0.065 * monet_frac
                    + 0.020 * dealer_frac
                    + 0.048 * self._tbill_stress_ema
                )
                target_tb_y = max(floor_y, fisher_y + debt_prem + prim_def_prem + sov_def_prem + mkt_spread)
            else:
                compression = max(0.0, 1.0 + 0.80 * excess_flow)
                base_risk = debt_prem + prim_def_prem + sov_def_prem + 0.048 * self._tbill_stress_ema
                target_tb_y = max(floor_y, fisher_y + base_risk * compression + 0.020 * dealer_frac)

            alpha_tb = 0.25 if (auc_short > 0 or fed_mon > 0 or self.last_sovereign_default_cents > 0) else 0.20
            self.tbill_yield = max(floor_y, (1.0 - alpha_tb) * self.tbill_yield + alpha_tb * target_tb_y)
            r_tbill_ann = self.tbill_yield

        # Free-floating endogenous corporate bond yield (default risk + market excess supply/demand; risk-adjusted sovereign anchor)
        r_tbill_net_anchor = max(max(0.005, self.policy_rate * 0.85), r_tbill_ann - 4.0 * self.sovereign_loss_ema)
        excess_borrow_ratio = (tot_issue_req + tot_bond_sell_init - tot_bond_buy_init) / max(
            10_000_00 * self.town_scale, float(tot_bond_buy_init + tot_issue_req + tot_bond_sell_init)
        )
        expected_loss_ann = 4.0 * self.corp_bond_loss_ema
        risk_anchor = r_tbill_net_anchor + 0.015 + 1.25 * expected_loss_ann
        # Asymmetric market-clearing pressure: widens freely on excess borrowing/defaults, compresses spread smoothly on bond gluts
        if excess_borrow_ratio >= 0.0:
            target_cb_yield = risk_anchor + 0.055 * excess_borrow_ratio
        else:
            # Spread compresses toward minimal risk premium above risk-adjusted T-bill + expected defaults without inverting
            min_clearing_y = r_tbill_net_anchor + expected_loss_ann + 0.004
            target_cb_yield = min_clearing_y + (risk_anchor - min_clearing_y) * max(0.0, 1.0 + 0.85 * excess_borrow_ratio)
        self.corp_bond_yield = max(0.001, 0.72 * self.corp_bond_yield + 0.28 * target_cb_yield)

        # 8A-3. Execute Physical CapEx into MACHINERY & CONSTRUCTION matching capacity gaps
        # Capital-goods producers (MACHINERY, CONSTRUCTION) execute CapEx first so machine-tool bottlenecks can self-expand from real inventory!
        ordered_capex_fids = sorted(
            capex_plans.keys(),
            key=lambda fid_k: 0 if self.firms[fid_k].sector in ("MACHINERY", "CONSTRUCTION") else 1,
        )
        for fid_c in ordered_capex_fids:
            want_m_c, want_s_c, buf_8a = capex_plans[fid_c]
            f = self.firms[fid_c]
            tot_want = want_m_c + want_s_c
            avail_inv = min(tot_want, max(0, self.ledger.get(f.fid, "deposit") - buf_8a // 2))
            if avail_inv <= 0 or tot_want <= 0:
                continue
            bgt_m = int(round(avail_inv * (want_m_c / float(tot_want))))
            bgt_c = avail_inv - bgt_m

            if bgt_m > 0:
                qm, spent_m = _buy_b2b_capex_pool(f.fid, f.bank, mach_sellers, bgt_m)
                if qm > 0.0:
                    f.machinery += qm
                    capex_cents += spent_m
                elif f.sector == "MACHINERY" and f.inventory > 0.25:
                    # Strictly physical self-tooling from own unsold real machine inventory
                    q_self = min(f.inventory * 0.50, bgt_m / max(1, f.price_cents))
                    f.inventory -= q_self
                    f.machinery += q_self

            if bgt_c > 0:
                qc, spent_c = _buy_b2b_capex_pool(f.fid, f.bank, con_sellers, bgt_c)
                if qc > 0.0:
                    f.structures += qc * 6.5
                    capex_cents += spent_c

        # 8A-4. 100% Direct R&D to Doctors (MEDICINE) & Engineers (all other sectors) — NO 50% FINANCE_BIZ split!
        for f in list(self.firms.values()):
            wage_bill_8a = firm_wages_paid.get(f.fid, 0)
            if f.sector == "CONSTRUCTION":
                w_buf_8a = (f.guild_wage_cents + f.unskilled_wage_cents) // 2
            else:
                req_g_8a = SECTOR_GUILD[f.sector]
                w_buf_8a = f.unskilled_wage_cents if req_g_8a == "UNSKILLED" else f.guild_wage_cents
            fixed_asset_8a = max(
                1_00,
                int(round(f.structures * p_struct_u + f.machinery * p_mach + f.land_owned * self.land_price_cents)),
            )
            r_fin_8a = min(self._loan_rate(f.bank), self.corp_bond_yield)
            hurdle_rd = max(0.02, r_fin_8a + 0.015)
            low_inv_8a = max(0.25 if f.sector == "CONSTRUCTION" else 0.60, 0.06 * f.expected_demand)
            if f.illiquid_streak == 0 and (f.expected_roi > hurdle_rd * 0.65 or f.inventory < low_inv_8a):
                roi_drive = min(0.075, 0.018 + 0.18 * max(0.0, f.expected_roi - hurdle_rd * 0.65))
                want_rd = int(fixed_asset_8a * roi_drive)
                rd_buf = max(w_buf_8a * 2, wage_bill_8a)
                rd_budget = min(want_rd, max(0, self.ledger.get(f.fid, "deposit") - rd_buf) // 3)
                if rd_budget >= 20_00:
                    target_rd_g = "MEDICAL" if f.sector == "MEDICINE" else "ENG"
                    own_specialists = [
                        self.citizens[wid] for wid in f.workers
                        if self.citizens[wid].alive and self.citizens[wid].guild == target_rd_g
                    ]
                    if own_specialists:
                        rd_team = own_specialists[: min(4, len(own_specialists))]
                    else:
                        ext_pool_g = med_researchers if target_rd_g == "MEDICAL" else eng_researchers
                        if ext_pool_g:
                            rd_team = self.rng.sample(ext_pool_g, min(3, len(ext_pool_g)))
                        else:
                            rd_team = []

                    rd_spent_f = 0
                    if rd_team:
                        per_res = rd_budget // len(rd_team)
                        if per_res > 0:
                            for res_c in rd_team:
                                if self._transfer(f.fid, f.bank, res_c.hid, res_c.bank, per_res):
                                    res_c.last_gross_cents += per_res
                                    rd_spent_f += per_res
                                    self.last_rd_earnings_by_guild[target_rd_g] = (
                                        self.last_rd_earnings_by_guild.get(target_rd_g, 0) + per_res
                                    )
                    if rd_spent_f > 0:
                        rd_defl = rd_deflator_med if target_rd_g == "MEDICAL" else rd_deflator_eng
                        self._record_within_firm_rd(f, rd_spent_f, rd_defl)
                        rd_cents += rd_spent_f

        # 8A-5. Classic Malthus Geometric Land-Clearing Frontier (`sqrt(cultivated_land)` parcels/quarter, or Rewilding)
        max_clear_q = math.sqrt(max(1.0, self.cultivated_land))
        self.last_max_land_clear_q = max_clear_q
        q_marg_now = self.marginal_soil_quality()
        avg_sq_now = self.average_soil_quality()
        marg_parcel_val = int(round(self.land_price_cents * (q_marg_now / max(0.10, avg_sq_now))))
        clear_con_u = 0.25 / max(0.20, q_marg_now)
        clear_mach_u = 1.25 / max(0.20, q_marg_now)
        clear_cost_cents = max(1_00, int(round(clear_con_u * p_con_cap + clear_mach_u * p_mach)))

        def _develop_marginal_land(payer_id: str, payer_bank: str, max_bgt: int) -> float:
            nonlocal capex_cents, cleared_parcels_q
            rem_cap_dp = max(0.0, max_clear_q - cleared_parcels_q)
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

        eff_marg_parcel_val = marg_parcel_val
        if getattr(self, "enable_grain_futures", True) and self.last_futures_fwd_price_cents > 0 and p_food > 0:
            fwd_prem_ratio = max(1.0, self.last_futures_fwd_price_cents / float(p_food))
            fwd_land_w = 0.55 if deep_fut_on else 0.35
            eff_marg_parcel_val = int(round(marg_parcel_val * (1.0 + fwd_land_w * (fwd_prem_ratio - 1.0))))

        if eff_marg_parcel_val > int(1.05 * clear_cost_cents):
            for ff_ag in sorted(
                [x for x in self.firms.values() if x.sector == "FOOD" and x.illiquid_streak == 0],
                key=lambda x: self.ledger.get(x.fid, "deposit"),
                reverse=True,
            ):
                if cleared_parcels_q >= max_clear_q - 0.02:
                    break
                wb_ag = max(ff_ag.unskilled_wage_cents * 3, firm_wages_paid.get(ff_ag.fid, 0) * 2)
                ag_surplus = max(0, self.ledger.get(ff_ag.fid, "deposit") - wb_ag) // 3
                dp_f = _develop_marginal_land(ff_ag.fid, ff_ag.bank, ag_surplus)
                if dp_f > 0.0:
                    ff_ag.land_owned += dp_f
                    self.cultivated_land += dp_f

            if eff_marg_parcel_val > int(1.08 * clear_cost_cents) and cleared_parcels_q < max_clear_q - 0.02:
                land_dev_cands = sorted(
                    [c for c in self.citizens.values() if c.alive and self.ledger.get(c.hid, "deposit") > 2_800_00],
                    key=lambda x: (x.land_parcels > 0, self.ledger.get(x.hid, "deposit")),
                    reverse=True,
                )
                for ll_ag in land_dev_cands:
                    if cleared_parcels_q >= max_clear_q - 0.02:
                        break
                    ll_surp = max(0, self.ledger.get(ll_ag.hid, "deposit") - 2_800_00) // 4
                    dp_l = _develop_marginal_land(ll_ag.hid, ll_ag.bank, ll_surp)
                    if dp_l > 0.0:
                        ll_ag.land_parcels += dp_l
                        ll_ag.is_landlord = True
                        self.cultivated_land += dp_l
        elif marg_parcel_val < int(0.55 * clear_cost_cents) and self.cultivated_land > self.TOTAL_LAND + 0.10:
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

        for b_8a in list(self.banks):
            fdic_bailout_cents += self._resolve_bank_if_failed(b_8a)

        # 8B. Debt Service (Bank Loans + Corporate Bonds), Bankruptcy & Ghost-Zombie Closure, ROI, Wages, Dividends & VC Entry
        mach_sellers = [f for f in self.firms.values() if f.sector == "MACHINERY" and f.inventory > 0.05]
        total_corp_bonds_start = sum(-self.ledger.get(f.fid, "corp_bond_liab") for f in self.firms.values())

        # 8B-1. Inventory Snapshot, 8Q AR(1) Demand Learning, Bank Interest & Corporate Bond Coupon/Amortization
        ending_inv_map: Dict[str, float] = {}
        firm_int_due: Dict[str, int] = {}
        illiquid_firms_set: set[str] = set()
        bond_coupon_payers: List[Tuple[str, str, int]] = []
        bond_amort_payers: List[Tuple[str, str, int]] = []

        for f in list(self.firms.values()):
            f.age_qtrs += 1
            f.rev_history_40q.append(int(firm_rev.get(f.fid, 0)))
            if len(f.rev_history_40q) > 40:
                del f.rev_history_40q[:-40]
            ending_inv_before_reset = f.inventory
            ending_inv_map[f.fid] = ending_inv_before_reset
            # Un-censor demand observation when stocked out (isolate FINANCE_BIZ consulting service demand from commodity grain resales)
            svc_rev_f = max(0, firm_rev.get(f.fid, 0) - firm_grain_rev.get(f.fid, 0))
            svc_u_f = max(0.0, units_sold.get(f.fid, 0.0) - firm_grain_units_sold.get(f.fid, 0.0))
            eff_sold = max(svc_u_f, svc_rev_f / max(1, f.price_cents))
            cap_anchor_f = max(eff_sold, firm_cap_k_pre.get(f.fid, 1.0), 1.0)
            low_inv_thresh = max(
                0.25 if f.sector == "CONSTRUCTION" else 0.60,
                0.06 * min(f.expected_demand, cap_anchor_f * 1.50),
            )
            f.stocked_out_last_q = ending_inv_before_reset < low_inv_thresh

            if f.sector == "FOOD":
                f.spoil_food(self.spoil_food_perish_eff)
            elif f.sector == "RAW_MAT":
                f.inventory *= 0.985
            elif f.sector == "ENERGY":
                f.inventory = 0.0
            elif f.sector == "FINANCE_BIZ" and f.grain_stock > 0.0:
                spoil_g = f.grain_stock * SPOIL_FOOD_STAPLE
                f.grain_stock = max(0.0, f.grain_stock - spoil_g)
                firm_grain_spoil_loss[f.fid] = int(round(spoil_g * f.grain_avg_cost_cents))
                if f.grain_stock <= 1e-6:
                    f.grain_stock = 0.0
                    f.grain_avg_cost_cents = 0.0

            var_uc_8b = firm_var_unit_cost.get(f.fid, f.price_cents * 0.85)
            margin_8b = max(0.0, (f.price_cents - var_uc_8b) / max(1.0, float(f.price_cents)))
            if f.stocked_out_last_q and margin_8b > 0.02:
                # Bound uncensored stock-out demand relative to real sales/capacity so multi-quarter shortages never compound phantom demand exponentially
                max_uncens = cap_anchor_f * 1.85
                uncensored_dem = min(
                    max_uncens,
                    max(
                        f.expected_demand * 1.08,
                        eff_sold * (1.20 + 0.45 * min(1.5, margin_8b)),
                    ),
                )
                f.demand_history.append(max(0.5, uncensored_dem))
            else:
                f.demand_history.append(max(0.5, eff_sold))
            if len(f.demand_history) > 8:
                del f.demand_history[:-8]
            next_dem = max(0.5, sac_ar1_forecast(f.demand_history, f.expected_demand, window=8))
            if f.stocked_out_last_q and margin_8b > 0.02:
                f.expected_demand = min(cap_anchor_f * 1.85, max(f.expected_demand * 1.05, next_dem))
            else:
                f.expected_demand = next_dem

            if f.sector == "CONSTRUCTION":
                w_buf_unit = (f.guild_wage_cents + f.unskilled_wage_cents) // 2
            else:
                req_g_b = SECTOR_GUILD[f.sector]
                w_buf_unit = f.unskilled_wage_cents if req_g_b == "UNSKILLED" else f.guild_wage_cents
            wage_bill = firm_wages_paid.get(f.fid, 0)

            bank_debt = -self.ledger.get(f.fid, "loan_liab")
            bond_debt = -self.ledger.get(f.fid, "corp_bond_liab")
            r_loan = self._loan_rate(f.bank)
            bank_int = int(round(bank_debt * (r_loan / 4.0)))
            bond_int = int(round(bond_debt * (self.corp_bond_yield / 4.0)))
            tot_int = bank_int + bond_int
            firm_int_due[f.fid] = tot_int

            if tot_int == 0 and bond_debt == 0:
                f.illiquid_streak = 0
                continue

            f_dep_now = self.ledger.get(f.fid, "deposit")
            if f_dep_now >= tot_int:
                f.illiquid_streak = 0
                if bank_int > 0:
                    self.ledger.post([
                        (f.fid, "deposit", -bank_int), (f.bank, "deposit_liab", +bank_int),
                        (f.bank, "bank_equity", -bank_int), ("Shareholders", "bank_equity_asset", +bank_int),
                    ])
                if bond_int > 0:
                    bond_coupon_payers.append((f.fid, f.bank, bond_int))
                rem_cash_after_int = f_dep_now - tot_int

                # Healthy 5%/qtr corporate bond principal amortization pro-rata to bondholders
                if bond_debt > 0:
                    sched_cb_amort = min(bond_debt, max(1_00, int(round(bond_debt * 0.05))))
                    pay_cb_amort = min(sched_cb_amort, max(0, rem_cash_after_int - w_buf_unit))
                    if pay_cb_amort > 0:
                        bond_amort_payers.append((f.fid, f.bank, pay_cb_amort))
                        rem_cash_after_int -= pay_cb_amort

                # Healthy cash-rich firms amortize excess bank debt
                safe_buf = max(w_buf_unit * 4, wage_bill * 2)
                if bank_debt > 0 and rem_cash_after_int > safe_buf + 500_00:
                    amort_div = 2 if (deep_fut_on and f.sector == "FINANCE_BIZ") else 6
                    amort_bk = min(bank_debt, (rem_cash_after_int - safe_buf) // amort_div)
                    if amort_bk > 0:
                        self.ledger.post([
                            (f.fid, "deposit", -amort_bk), (f.bank, "deposit_liab", +amort_bk),
                            (f.bank, "loans", -amort_bk), (f.fid, "loan_liab", +amort_bk),
                        ])
            else:
                f.illiquid_streak += 1
                illiquid_firms_set.add(f.fid)
                part_bank = min(f_dep_now, bank_int)
                if part_bank > 0:
                    self.ledger.post([
                        (f.fid, "deposit", -part_bank), (f.bank, "deposit_liab", +part_bank),
                        (f.bank, "bank_equity", -part_bank), ("Shareholders", "bank_equity_asset", +part_bank),
                    ])
                part_bond = min(f_dep_now - part_bank, bond_int)
                if part_bond > 0:
                    bond_coupon_payers.append((f.fid, f.bank, part_bond))

        # Distribute queued corporate bond coupons & 5%/qtr principal amortizations pro-rata to living bondholders
        live_bondholders = [
            (c.hid, self.ledger.get(c.hid, "corp_bonds"))
            for c in self.citizens.values()
            if c.alive and self.ledger.get(c.hid, "corp_bonds") > 0
        ]
        tot_cb_held_now = sum(b for _, b in live_bondholders)
        tot_cb_coupons = sum(a for _, _, a in bond_coupon_payers)
        if tot_cb_coupons > 0 and live_bondholders:
            sh_coup = self._pro_rata_shares(tot_cb_coupons, [(h, float(b)) for h, b in live_bondholders])
            payees_coup = [(h, self.citizens[h].bank, a) for h, a in sh_coup]
            self.last_corp_bond_coupon_cents = self._match_two_pointer_transfers(
                bond_coupon_payers, payees_coup, credit_citizen_gross=True
            )

        tot_cb_amort_req = sum(a for _, _, a in bond_amort_payers)
        tot_cb_amort = min(tot_cb_amort_req, tot_cb_held_now)
        if tot_cb_amort > 0 and live_bondholders:
            caps_cb_am = {h: b for h, b in live_bondholders}
            sh_am = self._pro_rata_shares(tot_cb_amort, [(h, float(b)) for h, b in live_bondholders], caps=caps_cb_am)
            payees_am = [(h, self.citizens[h].bank, a) for h, a in sh_am]
            if tot_cb_amort < tot_cb_amort_req:
                p_caps_am = {fid: a for fid, _, a in bond_amort_payers}
                p_sh_am = self._pro_rata_shares(tot_cb_amort, [(fid, float(a)) for fid, _, a in bond_amort_payers], caps=p_caps_am)
                payers_am = [(fid, self.firms[fid].bank, a) for fid, a in p_sh_am]
            else:
                payers_am = bond_amort_payers
            self.last_corp_bond_amort_cents = self._match_two_pointer_corp_bonds("amortize", payers_am, payees_am)

        # 8B-2. Bankruptcies & Debt-Free Ghost Zombie Closures (`idle_streak >= 2`)
        for f in list(self.firms.values()):
            if f.fid not in self.firms:
                continue
            end_inv_f = ending_inv_map.get(f.fid, f.inventory)
            if len(f.workers) == 0 and firm_rev.get(f.fid, 0) == 0 and (end_inv_f + f.grain_stock) < 0.05:
                f.idle_streak += 1
            else:
                f.idle_streak = 0

            closed_now = False
            if f.fid in illiquid_firms_set:
                tot_debt_f = (-self.ledger.get(f.fid, "loan_liab")) + (-self.ledger.get(f.fid, "corp_bond_liab"))
                fwd_adv_liq = (
                    sum(int(fc_l.get("advance_cents", 0)) for fc_l in self.open_futures if fc_l["dealer_fid"] == f.fid)
                    if (deep_fut_on and f.sector == "FINANCE_BIZ")
                    else 0
                )
                liq_asset_val = int(
                    f.structures * p_struct_u * 0.75
                    + f.machinery * p_mach * 0.70
                    + end_inv_f * f.price_cents * 0.55
                    + f.grain_stock * p_food * 0.85
                    + fwd_adv_liq * 0.85
                    + f.land_owned * self.land_price_cents
                )
                sec_count_now = sum(1 for x in self.firms.values() if x.sector == f.sector)
                is_bankrupt = (
                    f.age_qtrs >= 3
                    and sec_count_now > max(3, int(round(3 * self.town_scale)))
                    and firm_liquidations < max(10, int(round(10 * self.town_scale)))
                    and (
                        tot_debt_f > max(6_500_00, int(1.08 * liq_asset_val))
                        or (f.illiquid_streak >= 2 and tot_debt_f > 4_000_00)
                        or (len(f.workers) == 0 and f.illiquid_streak >= 2 and tot_debt_f > 2_000_00)
                    )
                )
                if is_bankrupt:
                    fdic_bailout_cents += self._close_firm_sfc(
                        f, p_struct_u, p_mach, mach_sellers, p_food=p_food, firm_wages_paid=firm_wages_paid
                    )
                    firm_defaults += 1
                    if f.fid not in self.firms:
                        firm_liquidations += 1
                    closed_now = True

            # Close ANY debt-free (or indebted) ghost zombie firm after >= 2 consecutive idle quarters (past startup quarter)
            if (not closed_now) and f.age_qtrs >= 2 and f.idle_streak >= 2:
                fdic_bailout_cents += self._close_firm_sfc(
                    f, p_struct_u, p_mach, mach_sellers, p_food=p_food, firm_wages_paid=firm_wages_paid
                )
                if f.fid not in self.firms:
                    self.last_ghost_closures += 1
                    firm_liquidations += 1

        self.last_salvage_recovery_pct = (
            round(100.0 * self.last_salvage_proceeds_cents / float(self.last_salvage_book_cents), 1)
            if self.last_salvage_book_cents > 0
            else 0.0
        )

        # Update corporate bond default loss EMA so yields endogenously price credit risk
        if total_corp_bonds_start > 0:
            q_cb_loss = min(0.15, self.last_corp_bond_default_cents / float(total_corp_bonds_start))
            self.corp_bond_loss_ema = 0.80 * self.corp_bond_loss_ema + 0.20 * q_cb_loss
        else:
            self.corp_bond_loss_ema = 0.90 * self.corp_bond_loss_ema + 0.10 * 0.0020

        # 8B-3. Exact All-Sector Profit & Working-Capital-Inclusive ROI, Unclamped Pricing, Fixed Vacancy Bidding & Pro-Rata Dividends
        corp_div_payers: List[Tuple[str, str, int]] = []
        for f in list(self.firms.values()):
            ending_inv_before_reset = ending_inv_map.get(f.fid, f.inventory)
            low_inv_thresh = max(0.25 if f.sector == "CONSTRUCTION" else 0.60, 0.06 * f.expected_demand)
            wage_bill = firm_wages_paid.get(f.fid, 0)
            b2b_cost = firm_b2b_cost.get(f.fid, 0)
            grain_cogs_f = firm_grain_cogs.get(f.fid, 0)
            grain_spoil_f = firm_grain_spoil_loss.get(f.fid, 0) + firm_riot_grain_loss.get(f.fid, 0)
            int_due = firm_int_due.get(f.fid, 0)
            depr_cents = int(round(f.structures * self.depr_struct * p_struct_u + f.machinery * self.depr_mach * p_mach))
            profit = firm_rev.get(f.fid, 0) - wage_bill - b2b_cost - grain_cogs_f - grain_spoil_f - int_due - depr_cents

            # Include working capital (inventory value + merchant grain storage + prepaid forwards + operating cash) in asset_val for realistic ROA/ROI
            fwd_adv_av = (
                sum(int(fc_a.get("advance_cents", 0)) for fc_a in self.open_futures if fc_a["dealer_fid"] == f.fid)
                if (deep_fut_on and f.sector == "FINANCE_BIZ")
                else 0
            )
            inv_val = int(round(ending_inv_before_reset * f.price_cents + f.grain_stock * p_food)) + fwd_adv_av
            op_cash = max(0, self.ledger.get(f.fid, "deposit"))
            asset_val = max(
                1_00,
                int(round(f.structures * p_struct_u + f.machinery * p_mach + f.land_owned * self.land_price_cents))
                + inv_val
                + op_cash,
            )
            f.expected_roi = (profit * 4.0) / float(asset_val)

            # Unclamped Bertrand-Edgeworth Cost-, Inventory- & Utilization-Driven Goods Pricing
            out_q = firm_out_units.get(f.fid, 0.0)
            unit_cost_cents = (
                (wage_bill + b2b_cost + int_due + depr_cents) / max(0.25, out_q)
                if out_q > 0.05
                else float(f.price_cents) * 0.92
            )
            k_util_now = firm_k_util.get(f.fid, 0.0)
            if ending_inv_before_reset < low_inv_thresh:
                # Stocked out: raise price faster when also labor-rationed (unfilled vacancies) so shortage sectors can bid in workers!
                open_v_p = f.open_vacancies + f.open_vacancies_unskilled
                hike_p = 1.048 if (open_v_p > 0 and ending_inv_before_reset < 0.05) else 1.028
                f.price_cents = max(1, int(round(f.price_cents * hike_p)) + 1)
            elif f.price_cents > int(unit_cost_cents * 1.04) and (
                ending_inv_before_reset > f.expected_demand * 0.22
                or (k_util_now < 0.85 and ending_inv_before_reset > low_inv_thresh)
            ):
                # Competitive price-cutting: firms with unsold buffer or idle capacity undercut high margins to win orders!
                excess_markup = (f.price_cents - unit_cost_cents) / max(1.0, float(f.price_cents))
                cut_frac = min(0.065, 0.018 + 0.09 * max(0.0, excess_markup - 0.04))
                f.price_cents = max(1, int(round(f.price_cents * (1.0 - cut_frac))))
            elif ending_inv_before_reset > f.expected_demand * 1.20 or f.illiquid_streak >= 1:
                f.price_cents = max(1, int(round(f.price_cents * 0.975)))

            # v6.0 Heirloom Garden Market-Clearing Luxury Price Adjustment (2x labor cost, no FarmTFP!)
            if self.enable_v60_heirloom and f.sector == "FOOD" and f.heirloom_share > 0.0:
                heir_cost_anchor = max(
                    int(round(1.60 * f.price_cents)),
                    int(round(2.0 * f.unskilled_wage_cents / max(1.0, SECTOR_LABOR_PROD["FOOD"]))),
                )
                if f.heirloom_price_cents <= 0:
                    f.heirloom_price_cents = max(heir_cost_anchor, int(round(1.9 * f.price_cents)))
                elif (not f.heirloom_converted) and f.heirloom_remediation_qtrs == 0:
                    h_out_f = pending_heir_out.get(f.fid, 0.0)
                    if h_out_f > 0.05:
                        if f.heirloom_inv < 0.15 * h_out_f:
                            f.heirloom_price_cents = max(heir_cost_anchor, int(round(f.heirloom_price_cents * 1.045)) + 1)
                        elif f.heirloom_inv > 0.55 * h_out_f:
                            f.heirloom_price_cents = max(
                                int(round(0.85 * heir_cost_anchor)),
                                int(round(f.heirloom_price_cents * 0.955)),
                            )
                        elif f.heirloom_price_cents < heir_cost_anchor:
                            f.heirloom_price_cents = int(round(0.75 * f.heirloom_price_cents + 0.25 * heir_cost_anchor))

            # Fixed Vacancy- & Margin-Driven Wage Adjustment (tighter/empty pool bids UP faster; no arbitrary clamps!)
            var_u_c = firm_var_unit_cost.get(f.fid, unit_cost_cents)
            margin_room = max(0.0, (f.price_cents - var_u_c) / max(1.0, float(f.price_cents)))
            excess_inv_w = (f.sector != "ENERGY") and (ending_inv_before_reset > f.expected_demand * 1.15)

            def _adj_w(cur_w: int, open_v: int, tgt_w: int, g_nm: str) -> int:
                if open_v > 0 and margin_room > 0.02:
                    vac_rate = open_v / max(1.0, float(tgt_w))
                    pool_tight = 1.0 / (1.0 + len(pool_by_guild[g_nm]) / max(1.0, float(vac_by_guild[g_nm])))
                    bid_up = (0.015 + 0.045 * pool_tight) * vac_rate * min(1.5, margin_room / 0.15)
                    return max(1, int(round(cur_w * (1.0 + bid_up))) + 1)
                if profit < 0 or (excess_inv_w and open_v == 0):
                    loss_ratio = max(0.0, -profit) / max(100.0, float(wage_bill + 100_00))
                    cut = 0.008 + 0.035 * min(1.0, loss_ratio)
                    return max(1, int(round(cur_w * (1.0 - cut))))
                return cur_w

            if f.sector == "CONSTRUCTION":
                f.guild_wage_cents = _adj_w(f.guild_wage_cents, f.open_vacancies, target_guild_map.get(f.fid, 1), "TRADES")
                f.unskilled_wage_cents = _adj_w(
                    f.unskilled_wage_cents, f.open_vacancies_unskilled, target_unsk_map.get(f.fid, 1), "UNSKILLED"
                )
            else:
                req_g = SECTOR_GUILD[f.sector]
                if req_g == "UNSKILLED":
                    f.unskilled_wage_cents = _adj_w(
                        f.unskilled_wage_cents, f.open_vacancies, target_unsk_map.get(f.fid, 1), "UNSKILLED"
                    )
                else:
                    f.guild_wage_cents = _adj_w(
                        f.guild_wage_cents, f.open_vacancies, target_guild_map.get(f.fid, 1), req_g
                    )

            if f.sector == "CONSTRUCTION":
                w_buf_unit = (f.guild_wage_cents + f.unskilled_wage_cents) // 2
            else:
                req_g_d = SECTOR_GUILD[f.sector]
                w_buf_unit = f.unskilled_wage_cents if req_g_d == "UNSKILLED" else f.guild_wage_cents
            surplus = self.ledger.get(f.fid, "deposit") - max(w_buf_unit * 4, wage_bill * 2)
            if f.illiquid_streak == 0 and profit > 0 and surplus > 250_00:
                div = int(surplus * 0.40)
                if div > 0:
                    corp_div_payers.append((f.fid, f.bank, div))

        # Distribute corporate dividends pro-rata across ALL living equity_shares holders
        total_corp_div_cents = 0
        tot_corp_div_pool = sum(a for _, _, a in corp_div_payers)
        eq_holders_end = [c for c in self.citizens.values() if c.alive and c.equity_shares > 0.0]
        if tot_corp_div_pool > 0 and eq_holders_end:
            sh_cdiv = self._pro_rata_shares(tot_corp_div_pool, [(c.hid, c.equity_shares) for c in eq_holders_end])
            payees_cdiv = [(h, self.citizens[h].bank, a) for h, a in sh_cdiv]
            total_corp_div_cents = self._match_two_pointer_transfers(
                corp_div_payers, payees_cdiv, credit_citizen_gross=True
            )

        # Update annualized equity dividend yield EMA for household savings & portfolio decisions
        tot_book_eq_now = self._total_book_equity_cents(p_struct_u, p_mach, p_food=p_food)
        q_div_yield_ann = (4.0 * (total_corp_div_cents + total_bank_div_cents)) / float(tot_book_eq_now)
        self.last_equity_div_yield = 0.75 * self.last_equity_div_yield + 0.25 * min(0.40, max(0.0, q_div_yield_ann))

        # 8B-4. Bank Solvency, Dynamic Bank P&A Exit / Entry & Uncapped Multi-Startup VC Entry (NO max_firms_cap!)
        for b in list(self.banks):
            fdic_bailout_cents += self._resolve_bank_if_failed(b)
            tot_credit_b = max(1_00, self.ledger.get(b, "loans") + self.ledger.get(b, "mortgages"))
            q_loss_rate = min(0.025, self.bank_q_losses_cents.get(b, 0) / float(tot_credit_b))
            self.bank_loss_ema[b] = 0.80 * self.bank_loss_ema.get(b, 0.0025) + 0.20 * q_loss_rate

        if self.enable_dynamic_banking:
            # Real Bank Insolvency Exit (P&A Merger) when >2 banks and healthy CAR>=9% acquirer exist
            self._process_bank_pa_exits()
            # Measure annualized ROE of solvent incumbents (excluding recapitalization injections!)
            solvent_roes: List[float] = []
            for b in self.banks:
                if b in self._failed_banks_this_q or self.bank_receivership_qtrs.get(b, 0) > 0:
                    continue
                st_eq = self._bank_start_eq_q.get(b, 0)
                if st_eq < 1_000_00:
                    continue
                end_eq = -self.ledger.get(b, "bank_equity")
                net_inc = (end_eq - st_eq) + self._bank_div_paid_q.get(b, 0) - self._bank_recap_in_q.get(b, 0)
                roe_b = max(-0.50, min(1.50, (4.0 * net_inc) / float(st_eq)))
                solvent_roes.append(roe_b)
            if solvent_roes:
                self.bank_roe_ema = 0.70 * self.bank_roe_ema + 0.30 * (sum(solvent_roes) / len(solvent_roes))
            elif self._failed_banks_this_q:
                self.bank_roe_ema = 0.70 * self.bank_roe_ema + 0.30 * (-0.30)

            self._bank_entry_cooldown_q = max(0, self._bank_entry_cooldown_q - 1)
            tot_bank_credit = sum(
                self.ledger.get(b, "loans") + self.ledger.get(b, "mortgages")
                for b in self.banks
            )
            tot_bank_deps = max(1_00, sum(-self.ledger.get(b, "deposit_liab") for b in self.banks))
            agg_credit_util = tot_bank_credit / float(tot_bank_deps)
            need_bank_entry = (len(self.banks) < 2) or (
                len(self.banks) < 12
                and self._bank_entry_cooldown_q == 0
                and self.quarter >= 8
                and self.fdic_deficit_cents == 0
                and (not self._failed_banks_this_q)
                and agg_credit_util >= 0.15
                and self.bank_roe_ema > (self.policy_rate + 0.08)
            )
            if need_bank_entry:
                new_b_id = self._spawn_entrant_bank(p_struct_u, p_mach, p_food)
                if new_b_id is not None:
                    self.last_bank_entries += 1
                    self.cum_bank_entries += 1
                    self._bank_entry_cooldown_q = 8
            for b in self.banks:
                self.bank_age_qtrs[b] = self.bank_age_qtrs.get(b, 12) + 1

        # v6.3 Endogenous Speculator-Chartered Permissive Bank Entry (profitability gated by usury_cap_pct!)
        if self.enable_speculator_banks:
            self._spec_bank_charter_cooldown_q = max(0, self._spec_bank_charter_cooldown_q - 1)
            if (
                len(self.speculator_banks) < 3
                and len(self.banks) < 12
                and self._spec_bank_charter_cooldown_q == 0
            ):
                want_spec_charter = (
                    self.last_riot_obs.get("estimated_riot_prob", 0.0) >= 0.08
                    or self._unmet_survival_borrowers_prev >= 8
                    or (len(self.speculator_banks) == 0 and self.quarter >= 8)
                )
                if want_spec_charter:
                    usury_cap_ch = self.usury_cap_pct / 100.0
                    exp_spec_loss = (
                        sum(self.spec_bank_loss_ema.get(sb, 0.05) for sb in self.speculator_banks)
                        / float(len(self.speculator_banks))
                        if self.speculator_banks
                        else 0.05
                    )
                    if usury_cap_ch >= self.policy_rate + 0.08 + exp_spec_loss:
                        new_sb_id = self._spawn_speculator_bank(p_struct_u, p_mach, p_food)
                        if new_sb_id is not None:
                            self.last_spec_bank_entries += 1
                            self.cum_spec_bank_entries += 1
                            self.last_bank_entries += 1
                            self.cum_bank_entries += 1
                            self._spec_bank_charter_cooldown_q = 6

        post_sec_rois: Dict[str, float] = {}
        post_sec_so: Dict[str, float] = {}
        post_sec_util: Dict[str, float] = {}
        post_sec_inv_ratio: Dict[str, float] = {}
        roi_errs_s8: List[float] = []
        for s in SECTORS:
            sf_list = [f for f in self.firms.values() if f.sector == s]
            true_post_r = sum(f.expected_roi for f in sf_list) / max(1, len(sf_list)) if sf_list else 0.20
            if not self.enable_realistic_visibility or not sf_list:
                post_sec_rois[s] = true_post_r
            else:
                if self.enable_mkt_stats_bureau and stats_cov_now > 0.0:
                    k_eff_8 = min(len(sf_list), max(4, int(round(4 + (len(sf_list) - 4) * stats_cov_now))))
                    sigma_r8 = 0.005 + 0.020 * (1.0 - stats_cov_now)
                else:
                    k_eff_8 = min(4, len(sf_list))
                    sigma_r8 = 0.025
                samp_8 = sf_list if k_eff_8 >= len(sf_list) else self.rng.sample(sf_list, k_eff_8)
                est_r8 = (sum(f.expected_roi for f in samp_8) / float(len(samp_8))) + self.rng.gauss(0.0, sigma_r8)
                post_sec_rois[s] = est_r8
                roi_errs_s8.append(abs(est_r8 - true_post_r) * 100.0)
            post_sec_so[s] = sum(1 for f in sf_list if f.stocked_out_last_q) / max(1, len(sf_list)) if sf_list else 1.0
            post_sec_util[s] = sum(firm_k_util.get(f.fid, 0.0) for f in sf_list) / max(1, len(sf_list)) if sf_list else 1.0
            tot_dem_s = sum(f.expected_demand for f in sf_list)
            tot_inv_s = sum(ending_inv_map.get(f.fid, f.inventory) for f in sf_list)
            post_sec_inv_ratio[s] = (tot_inv_s / max(0.5, tot_dem_s)) if sf_list else 0.0
        if roi_errs_s8:
            self.last_roi_signal_err_pp = 0.5 * self.last_roi_signal_err_pp + 0.5 * (sum(roi_errs_s8) / len(roi_errs_s8))

        vc_hurdle = max(0.08, avg_r_loan + 0.05, r_tbill_net_anchor + 0.05, self.corp_bond_yield + 0.03)
        min_sec_firms_vc = max(4, int(round(4 * self.town_scale)))
        vc_scale_mult = max(1, int(round(self.town_scale)))
        for s in sorted(SECTORS, key=lambda sec_k: post_sec_rois[sec_k], reverse=True):
            n_in_s = sum(1 for f in self.firms.values() if f.sector == s)
            if n_in_s < min_sec_firms_vc:
                sp_ent, sp_capex = self._spawn_entrant_firm(
                    s, mach_sellers, p_struct_u=p_struct_u, p_mach=p_mach
                )
                if sp_ent is not None:
                    firm_entrants += 1
                    capex_cents += sp_capex
                continue
            if (
                post_sec_rois[s] > vc_hurdle
                and post_sec_util[s] >= 0.75
                and post_sec_so[s] >= 0.20
                and post_sec_inv_ratio[s] < 0.45
            ):
                # Entrepreneurs can launch multiple startups in booming capacity-tight sectors as long as VC savers fund them!
                n_attempts = (2 if (post_sec_rois[s] > vc_hurdle + 0.16 and post_sec_so[s] >= 0.35) else 1) * vc_scale_mult
                for _ in range(n_attempts):
                    if self.rng.random() < 0.55:
                        sp_ent, sp_capex = self._spawn_entrant_firm(
                            s, mach_sellers, p_struct_u=p_struct_u, p_mach=p_mach
                        )
                        if sp_ent is not None:
                            firm_entrants += 1
                            capex_cents += sp_capex
                        else:
                            break

        self._diffuse_rd_absorptive(prev_intra)
        if self.enable_historical_eras or self.enable_speculator_banks:
            for b_eoc in list(self.banks):
                fdic_bailout_cents += self._resolve_bank_if_failed(b_eoc)

        if self.enable_organic_dynamics:
            # Specialists carry their firm's sector know-how into future employers when hired or poached
            for f_ck in self.firms.values():
                f_k_val = f_ck.intra_know[f_ck.sector]
                if f_k_val <= 0.0:
                    continue
                for wid_ck in f_ck.workers:
                    w_ck = self.citizens[wid_ck]
                    if w_ck.guild in ("MEDICAL", "ENG", "TRADES", "WHITE_COLLAR"):
                        if f_k_val > w_ck.carried_know_val:
                            w_ck.carried_know_sec = f_ck.sector
                            w_ck.carried_know_val = f_k_val

        # Multi-sector guild skill gain & scarring/obsolescence across ALL sectors in GUILD_SECTORS[g]
        for c in self.citizens.values():
            if not c.alive or c.guild == "UNSKILLED" or c.retired:
                continue
            g_secs = GUILD_SECTORS[c.guild]
            in_guild_emp = (c.employed_at in self.firms and self.firms[c.employed_at].sector in g_secs)
            if self.enable_gig_clearing:
                if in_guild_emp:
                    c.qtrs_out_of_guild = 0
                    c.guild_proficiency = min(1.0, c.guild_proficiency + 0.06)
                else:
                    c.qtrs_out_of_guild += 1
                    c.guild_proficiency = max(0.60, c.guild_proficiency * 0.975)
            else:
                if in_guild_emp:
                    c.qtrs_out_of_guild = 0
                    c.guild_proficiency = min(1.50, c.guild_proficiency * 1.004)
                else:
                    c.qtrs_out_of_guild += 1
                    if c.qtrs_out_of_guild > 4:
                        sec_rd_excess = sum(self.intra_frontier[s] + self.pub_cross_base[s] for s in g_secs) / len(g_secs)
                        sec_rd_vel = sum(self.last_rd_velocity[s] for s in g_secs) / len(g_secs)
                        atrophy = min(0.15, 0.022 * sec_rd_excess + 0.65 * sec_rd_vel)
                        c.guild_proficiency = max(0.35, c.guild_proficiency * (1.0 - atrophy))

        # End-of-quarter household pantry spoilage (dynamic cold-chain perishable spoilage, 3%/qtr low-spoilage staples)
        for c in self.citizens.values():
            if c.alive:
                c.pantry_perish *= (1.0 - self.spoil_food_perish_eff)
                c.pantry_staple *= (1.0 - SPOIL_FOOD_STAPLE)
                if c.pantry_perish < 1e-6:
                    c.pantry_perish = 0.0
                if c.pantry_staple < 1e-6:
                    c.pantry_staple = 0.0
                c.is_landlord = (c.land_parcels > 0.01 or c.rental_housing_stock > 0.25)

        self.validate_sfc()

        alive_all = [c for c in self.citizens.values() if c.alive]
        owners_cnt = sum(1 for c in alive_all if c.housing_stock >= 0.20)
        homeownership_pct = round(100.0 * owners_cnt / max(1, len(alive_all)), 1)
        unemp = sum(
            1 for c in alive_all
            if not c.retired and c.apprentice_in is None
            and c.health >= 0.45 and c.employed_at is None
        )
        if self.firms:
            avg_rel_p = sum(
                f.price_cents / SECTOR_INIT_PRICE_CENTS[f.sector] for f in self.firms.values()
            ) / len(self.firms)
            new_cpi = avg_rel_p * 100.0
        else:
            new_cpi = self.price_index
        infl_ann = ((new_cpi / max(1e-6, self.price_index)) - 1.0) * 400.0
        self.infl_history.append(infl_ann / 100.0)
        if len(self.infl_history) > 8:
            del self.infl_history[:-8]
        self.expected_infl = sac_ar1_forecast(self.infl_history, self.expected_infl, window=8)
        self._tbill_infl_ema = 0.94 * self._tbill_infl_ema + 0.06 * (infl_ann / 100.0)
        self.price_index = new_cpi
        luxury_mpc = (sum(ces_cons_shares) / len(ces_cons_shares)) if ces_cons_shares else 0.35

        # Monetary Regime Telemetry & Next-Quarter Automatic Policy-Rate Update (100% passive in fixed_rate)
        self._ngdp_q_history.append(va_gdp_q_cents_exact)
        if len(self._ngdp_q_history) > 20:
            del self._ngdp_q_history[:-20]
        if len(self._ngdp_q_history) >= 4:
            ngdp_ann_cents = float(sum(self._ngdp_q_history[-4:]))
        else:
            ngdp_ann_cents = 4.0 * (sum(self._ngdp_q_history) / max(1, len(self._ngdp_q_history)))
        self._ngdp_4q_history.append(ngdp_ann_cents)
        if len(self._ngdp_4q_history) > 12:
            del self._ngdp_4q_history[:-12]
        self._cpi_q_history.append(new_cpi)
        if len(self._cpi_q_history) > 12:
            del self._cpi_q_history[:-12]

        if self._ngdp_target_y0_cents is None and self.quarter >= 4:
            self._ngdp_target_y0_cents = ngdp_ann_cents
            self._ngdp_target_q0 = self.quarter
        ngdp_target_ann_cents = (
            self._ngdp_target_level_at(self.quarter)
            if self._ngdp_target_y0_cents is not None
            else ngdp_ann_cents
        )
        e_lvl = math.log(max(1.0, ngdp_ann_cents) / max(1.0, ngdp_target_ann_cents))

        g_target_log = math.log(max(0.5, 1.0 + self.monetary_target_pct / 100.0))
        if len(self._ngdp_4q_history) >= 5:
            ngdp_yoy_log = math.log(max(1.0, ngdp_ann_cents) / max(1.0, self._ngdp_4q_history[-5]))
        elif len(self._ngdp_4q_history) >= 2:
            k_q = len(self._ngdp_4q_history) - 1
            raw_g = (4.0 / k_q) * math.log(max(1.0, ngdp_ann_cents) / max(1.0, self._ngdp_4q_history[0]))
            ngdp_yoy_log = (k_q / 4.0) * raw_g + (1.0 - k_q / 4.0) * g_target_log
        else:
            ngdp_yoy_log = g_target_log
        e_gr = ngdp_yoy_log - g_target_log

        if len(self._cpi_q_history) >= 5:
            cpi_yoy = (new_cpi / max(1e-6, self._cpi_q_history[-5])) - 1.0
            cpi_yoy_log = math.log(max(1e-6, new_cpi) / max(1e-6, self._cpi_q_history[-5]))
        else:
            cpi_yoy = infl_ann / 100.0
            cpi_yoy_log = math.log(max(0.5, 1.0 + cpi_yoy))
        self._last_cpi_yoy = cpi_yoy
        real_gdp_yoy = ngdp_yoy_log - cpi_yoy_log
        if self.quarter >= 4:
            self._real_gdp_growth_ema = 0.94 * self._real_gdp_growth_ema + 0.06 * real_gdp_yoy

        r_now_cents = self._unborrowed_reserves_cents()
        if self._base_money_r0_cents is None and self.quarter >= 4:
            self._base_money_r0_cents = float(max(100_000_00, r_now_cents))
            self._base_money_q0 = self.quarter
            self._base_money_k0 = r_now_cents / max(1.0, ngdp_ann_cents)
        r_target_cents = (
            self._base_money_target_at(self.quarter)
            if self._base_money_r0_cents is not None
            else float(max(100_000_00, r_now_cents))
        )
        base_gap_log = math.log(max(1.0, float(r_now_cents)) / max(1.0, r_target_cents))

        self._last_ngdp_ann_cents = ngdp_ann_cents
        self._last_ngdp_target_ann_cents = ngdp_target_ann_cents
        self._last_ngdp_gap_log = e_lvl
        self._last_ngdp_yoy_log = ngdp_yoy_log
        self._last_base_money_cents = r_now_cents
        self._last_base_money_target_cents = r_target_cents
        self._last_base_money_gap_log = base_gap_log

        if self.monetary_regime != "fixed_rate" and self.quarter < 4:
            # Hold initial policy rate steady during Year-1 bootstrap hiring before automatic rule engages at Q5
            self._regime_next_rate = max(0.0, self.policy_rate)
            self._regime_i_star = max(0.02, self.monetary_target_pct / 100.0)
            self._gold_clearing_rate = max(0.0, self.policy_rate)
        elif self.monetary_regime == "ngdp_level":
            if not (self.policy_rate <= 1e-6 and e_lvl < 0.0):
                self._regime_i_star = max(0.0, self._regime_i_star + 0.015 * e_lvl)
            r_tgt_auto = self._regime_i_star + 0.40 * e_lvl + 0.30 * e_gr
            self._regime_next_rate = max(0.0, 0.80 * self.policy_rate + 0.20 * r_tgt_auto)
        elif self.monetary_regime == "ngdp_growth":
            g_anchor_gr = max(0.015, self.monetary_target_pct / 100.0)
            if not (self.policy_rate <= 1e-6 and e_gr < 0.0):
                self._regime_i_star = max(0.0, 0.985 * self._regime_i_star + 0.015 * g_anchor_gr + 0.015 * e_gr)
            else:
                self._regime_i_star = max(0.0, 0.985 * self._regime_i_star + 0.015 * g_anchor_gr)
            r_tgt_auto = self._regime_i_star + 0.55 * e_gr
            self._regime_next_rate = max(0.0, 0.80 * self.policy_rate + 0.20 * r_tgt_auto)
        elif self.monetary_regime == "taylor_rule":
            lf_t = sum(
                1 for c in alive_all
                if (not c.retired) and c.apprentice_in is None
                and (c.employed_at is not None or c.health >= 0.45)
            )
            u_rate_t = unemp / max(1.0, float(lf_t))
            pi_target = self.monetary_target_pct / 100.0
            r_star_t = max(0.005, self._real_gdp_growth_ema)
            u_star_t = 0.06
            r_tgt_auto = r_star_t + cpi_yoy + 0.75 * (cpi_yoy - pi_target) + 0.50 * (u_star_t - u_rate_t)
            self._regime_next_rate = max(0.0, 0.80 * self.policy_rate + 0.20 * r_tgt_auto)
        elif self.monetary_regime == "base_money_growth":
            tot_dep_bm = sum(max(0, -self.ledger.get(b, "deposit_liab")) for b in self.banks)
            rrr_bm = getattr(self, "reserve_req_rate", 0.10)
            buf_ratio_bm = max(0.12, min(1.0, 1.35 * rrr_bm))
            res_dem_reg = int(round(buf_ratio_bm * tot_dep_bm))
            res_dem_trans = int(
                round(self._base_money_k0 * ngdp_ann_cents * math.exp(-3.0 * max(-0.20, min(0.50, self.policy_rate - 0.045))))
            )
            res_dem_bm = max(int(round(200_000_00 * self.town_scale)), res_dem_reg, res_dem_trans)
            dw_borr_bm = sum(max(0, -self.ledger.get(b, "fed_borrowing")) for b in self.banks)
            scarcity_bm = ((res_dem_bm - r_now_cents) + 0.50 * dw_borr_bm) / max(100_000_00 * self.town_scale, float(res_dem_bm))
            d_scarcity = scarcity_bm - self._last_reserve_scarcity
            self._last_reserve_scarcity = scarcity_bm
            self._regime_next_rate = max(0.0, self.policy_rate + 0.025 * scarcity_bm + 0.010 * d_scarcity)
        elif self.monetary_regime == "gold_standard":
            # Bank-of-England "Rules of the Game" Floating Gold-Defense Rate (NO arbitrary upper clamp!)
            req_cov = max(0.01, self.gold_cover_pct / 100.0)
            actual_cov = self._gold_cover_actual_ratio()
            target_cov = req_cov * 1.15
            cover_gap = (target_cov - actual_cov) / max(0.05, req_cov)
            breach_gap = max(0.0, (req_cov - actual_cov) / max(0.05, req_cov))

            tot_dep_g = sum(max(0, -self.ledger.get(b, "deposit_liab")) for b in self.banks)
            rrr_g = getattr(self, "reserve_req_rate", 0.10)
            buf_ratio_g = max(0.12, min(1.0, 1.35 * rrr_g))
            res_dem_reg_g = int(round(buf_ratio_g * tot_dep_g))
            k_gold = min(0.70, self._base_money_k0)
            res_dem_trans_g = int(
                round(k_gold * ngdp_ann_cents * math.exp(-3.0 * max(-0.20, min(0.50, self.policy_rate - 0.045))))
            )
            res_dem_g = max(int(round(200_000_00 * self.town_scale)), res_dem_reg_g, res_dem_trans_g)
            dw_borr_g = sum(max(0, -self.ledger.get(b, "fed_borrowing")) for b in self.banks)
            ib_stress_g = sum(max(0, -self.ledger.get(b, "ib_liab")) for b in self.banks)
            scarcity_g = ((res_dem_g - r_now_cents) + 0.50 * dw_borr_g + 0.35 * ib_stress_g) / max(100_000_00 * self.town_scale, float(res_dem_g))
            d_scarcity_g = scarcity_g - self._last_reserve_scarcity
            self._last_reserve_scarcity = scarcity_g

            # Reserve-market clearing integrator (pins long-run NGDP to gold-backed monetary base)
            self._gold_clearing_rate = max(0.0, self._gold_clearing_rate + 0.025 * scarcity_g + 0.010 * d_scarcity_g)
            # Bank-of-England "Rules of the Game" gold-cover defense surcharge (NO arbitrary upper clamp!)
            cover_adj = 0.05 * cover_gap + 0.22 * breach_gap
            r_gold_tgt = max(0.0, self._gold_clearing_rate + cover_adj)
            self._regime_next_rate = max(0.0, 0.72 * self.policy_rate + 0.28 * r_gold_tgt)

        if self.last_bank_failures > 0 or self.last_bail_in_cents > 0:
            self._recent_bank_crisis_qtrs = 4
        elif self._recent_bank_crisis_qtrs > 0:
            self._recent_bank_crisis_qtrs -= 1

        mortgages_cents_state = sum(self.ledger.get(b, "mortgages") for b in self.banks)
        if not self.enable_dynamic_banking and len(self.banks) == 2:
            bank_car_pct_val = round(50.0 * (self._bank_car(self.banks[0]) + self._bank_car(self.banks[1])), 2)
        else:
            tot_rwa_sys = sum(
                max(1_00, self.ledger.get(b, "loans") + int(0.50 * self.ledger.get(b, "mortgages")))
                for b in self.banks
            )
            tot_eq_sys = sum(-self.ledger.get(b, "bank_equity") for b in self.banks)
            bank_car_pct_val = round(100.0 * tot_eq_sys / float(max(1_00, tot_rwa_sys)), 2)

        state = {
            "quarter": self.quarter,
            "fed_rate_pct": pol["announced_fed_rate_pct"] if self.monetary_regime == "fixed_rate" else round(self.policy_rate * 100.0, 2),
            "top_tax_pct": pol["top_bracket_4_pct"],
            "unemployed": unemp,
            "unfilled_vacancies": unfilled_vacancies,
            "land_price_usd": round(self.land_price_cents / 100.0, 1),
            "house_price_usd": round(self.house_price_cents / 100.0, 1),
            "mortgages_total_k": round(mortgages_cents_state / 100_000.0, 2),
            "foreclosures": foreclosures + firm_defaults,
            "inflation_ann_pct": round(infl_ann, 2),
            "capex_rd_k": round((capex_cents + rd_cents) / 100_000.0, 2),
            "bank_car_pct": bank_car_pct_val,
            "med_frontier_tfp": round(1.0 + self.intra_frontier["MEDICINE"] + self.pub_cross_base["MEDICINE"], 4),
            "economy_mean_tfp": round(sum(f.tfp() for f in self.firms.values()) / max(1, len(self.firms)), 4),
        }
        working_adults = [
            c for c in alive_all
            if not c.retired and c.employed_at is not None
        ]
        avg_hours_pct = (
            round(100.0 * sum(c.work_hours_frac for c in working_adults) / len(working_adults), 1)
            if working_adults else 100.0
        )
        # Pure read-only distributional tax & specialist labor-supply telemetry (ZERO RNG/ledger impact)
        b1_r_tel, _, _, b4_r_tel = self.tax_bracket_rates(self.tax_mult, self.tax_progressivity)
        marg_bot_bracket_pct = round(b1_r_tel * 100.0, 2)
        marg_top_bracket_pct = round(b4_r_tel * 100.0, 2)
        if step6_adult_tax_pairs:
            step6_adult_tax_pairs.sort(key=lambda pair: pair[0])
            q_cnt = max(1, len(step6_adult_tax_pairs) // 5)
            q1_slice = step6_adult_tax_pairs[:q_cnt]
            q5_slice = step6_adult_tax_pairs[-q_cnt:]
            eff_tax_q1_pct = round(100.0 * sum(t for _, t in q1_slice) / max(1, sum(g for g, _ in q1_slice)), 2)
            eff_tax_q5_pct = round(100.0 * sum(t for _, t in q5_slice) / max(1, sum(g for g, _ in q5_slice)), 2)
        else:
            eff_tax_q1_pct = 0.0
            eff_tax_q5_pct = 0.0
        tax_q5_minus_q1_pp = round(eff_tax_q5_pct - eff_tax_q1_pct, 2)
        working_age_specialists = [
            c for c in alive_all
            if (not c.retired) and c.guild in ("MEDICAL", "ENG")
        ]
        specialist_work_hours_avg = (
            round(sum(c.work_hours_frac for c in working_age_specialists) / len(working_age_specialists), 4)
            if working_age_specialists else 1.0
        )
        mean_lux_stock = round(
            sum(c.luxury_goods_stock for c in alive_all) / max(1, len(alive_all)), 2
        )
        n_gov_police = sum(1 for c in alive_all if c.employed_at == "GOV_POLICE")
        n_gov_edu = sum(1 for c in alive_all if c.employed_at == "GOV_EDU")
        n_gov_audit = sum(1 for c in alive_all if c.employed_at == "GOV_AUDIT")
        n_gov_stats = sum(1 for c in alive_all if c.employed_at == "GOV_STATS")
        total_tbills_cents = -self.ledger.get("Treasury", "tbill_liab")
        total_tbills_k = round(total_tbills_cents / 100_000.0, 2)
        banks_tbills_cents = sum(self.ledger.get(b, "tbills") for b in self.banks)
        hh_tbills_cents = sum(self.ledger.get(c.hid, "tbills") for c in alive_all)
        fed_tbills_cents = self.ledger.get("Fed", "tbills")
        priv_tbills_cents = banks_tbills_cents + hh_tbills_cents
        total_corp_bonds_cents = sum(self.ledger.get(c.hid, "corp_bonds") for c in alive_all)
        firm_bank_loans_cents = sum(-self.ledger.get(f.fid, "loan_liab") for f in self.firms.values())
        mortgages_cents = mortgages_cents_state
        private_debt_total_cents = firm_bank_loans_cents + mortgages_cents + total_corp_bonds_cents
        pub_debt_gdp_pct = round(100.0 * total_tbills_cents / float(ann_gdp_cents_exact), 2)
        priv_debt_gdp_pct = round(100.0 * private_debt_total_cents / float(ann_gdp_cents_exact), 2)
        firm_bank_loans_gdp_pct = round(100.0 * firm_bank_loans_cents / float(ann_gdp_cents_exact), 2)
        mortgages_gdp_pct = round(100.0 * mortgages_cents / float(ann_gdp_cents_exact), 2)
        corp_bonds_gdp_pct = round(100.0 * total_corp_bonds_cents / float(ann_gdp_cents_exact), 2)
        tax_rev_gdp_pct = round(100.0 * tax_rev_cents / float(va_gdp_q_cents_exact), 2)

        # Moderate-wealth (bottom 80% by net worth) vs Top-10% share of corporate bond holdings
        if total_corp_bonds_cents > 0 and alive_all:
            nw_cb_pairs = sorted(
                ((self._citizen_net_worth_cents(c), self.ledger.get(c.hid, "corp_bonds")) for c in alive_all),
                key=lambda item: item[0],
            )
            cut80 = int(0.80 * len(nw_cb_pairs))
            cut90 = int(0.90 * len(nw_cb_pairs))
            mod_cb_cents = sum(cb for _, cb in nw_cb_pairs[:cut80])
            top10_cb_cents = sum(cb for _, cb in nw_cb_pairs[cut90:])
            corp_bonds_mod_wealth_share_pct = round(100.0 * mod_cb_cents / float(total_corp_bonds_cents), 2)
            corp_bonds_top10_share_pct = round(100.0 * top10_cb_cents / float(total_corp_bonds_cents), 2)
        else:
            corp_bonds_mod_wealth_share_pct = 0.0
            corp_bonds_top10_share_pct = 0.0

        equity_holders_count = sum(1 for c in alive_all if c.equity_shares > 1e-6)
        ghost_zombies_active = sum(1 for f in self.firms.values() if f.idle_streak >= 2)
        mean_vice_habit = round(
            sum(c.vice_habit for c in alive_all) / max(1, len(alive_all)), 4
        )
        addicted_adults_pct = round(
            100.0 * sum(1 for c in alive_all if c.vice_habit >= 0.25) / max(1, len(alive_all)), 2
        )

        # Pure read-only telemetry: Real & Nominal GDP and Household Income in Non-Perishable (Staple) Food & Housing
        # (ZERO RNG calls, ZERO ledger/behavioral mutations)
        staple_num_cents = 0.0
        staple_den_u = 0.0
        for f_st in self.firms.values():
            if f_st.sector == "FOOD" and f_st.food_staple_inv > 1e-6:
                staple_num_cents += f_st.food_staple_inv * float(f_st.price_cents)
                staple_den_u += f_st.food_staple_inv
            elif (
                f_st.sector == "FINANCE_BIZ"
                and f_st.grain_stock > 1e-6
                and f_st.fid in merchant_ask_cents
            ):
                staple_num_cents += f_st.grain_stock * float(merchant_ask_cents[f_st.fid])
                staple_den_u += f_st.grain_stock
        if staple_den_u > 1e-6:
            staple_food_price_cents = max(1, int(round(staple_num_cents / staple_den_u)))
        else:
            food_firms_end = [f_st for f_st in self.firms.values() if f_st.sector == "FOOD"]
            if food_firms_end:
                staple_food_price_cents = max(
                    1,
                    int(round(sum(f_st.price_cents for f_st in food_firms_end) / float(len(food_firms_end)))),
                )
            else:
                staple_food_price_cents = max(1, int(p_food))

        if getattr(self, "_init_staple_food_price_cents", None) is None:
            self._init_staple_food_price_cents = max(1, staple_food_price_cents)
        if getattr(self, "_init_house_price_cents", None) is None:
            self._init_house_price_cents = max(1, self.house_price_cents)
        if getattr(self, "_init_rent_price_cents", None) is None:
            self._init_rent_price_cents = max(1, self.rent_price_cents)

        init_staple_p = max(1, int(self._init_staple_food_price_cents))
        init_house_p = max(1, int(self._init_house_price_cents))
        init_rent_p = max(1, int(self._init_rent_price_cents))

        n_adults_tel = max(1, len(alive_all))
        end_carry_gross_cents = sum(c.last_gross_cents for c in alive_all)
        q_hh_gross_inc_cents = (
            max(0, step6_hh_gross_cents - start_carry_gross_cents)
            + self.last_ubi_cents
            + end_carry_gross_cents
            + self.last_rent_evaded_cents
        )
        ann_hh_inc_cents = 4.0 * float(q_hh_gross_inc_cents)
        nom_gdp_pa_cents = float(ann_gdp_cents_exact) / float(n_adults_tel)
        nom_inc_pa_cents = ann_hh_inc_cents / float(n_adults_tel)

        cpi_factor = max(1e-6, new_cpi / 100.0)
        essentials_price_idx_raw = 100.0 * math.sqrt(
            (staple_food_price_cents / float(init_staple_p))
            * (self.house_price_cents / float(init_house_p))
        )
        essentials_rent_idx_raw = 100.0 * math.sqrt(
            (staple_food_price_cents / float(init_staple_p))
            * (self.rent_price_cents / float(init_rent_p))
        )
        ess_home_factor = max(1e-6, essentials_price_idx_raw / 100.0)
        ess_rent_factor = max(1e-6, essentials_rent_idx_raw / 100.0)
        rent_ann_cents = max(1, 4 * self.rent_price_cents)

        all_working_specialists_tel = [
            c for c in alive_all
            if (not c.retired) and c.guild in ("MEDICAL", "ENG", "TRADES", "WHITE_COLLAR")
        ]
        mean_guild_prof_tel = (
            round(sum(c.guild_proficiency for c in all_working_specialists_tel) / len(all_working_specialists_tel), 4)
            if all_working_specialists_tel
            else 1.0
        )
        large_families_4plus_cnt = sum(1 for c in alive_all if len(c.dependents_qtrs) >= 4)

        # Pure read-only Deep Futures, Warehouse Cover, Scarcity Markup, Wealth Concentration & Famine Attribution Telemetry
        tot_merch_grain_end = sum(f.grain_stock for f in self.firms.values() if f.sector == "FINANCE_BIZ")
        merchant_grain_qtrs_cover_tel = round(tot_merch_grain_end / max(1.0, town_sub_food_u), 4)
        futures_open_backlog_u_tel = round(sum(float(fc_t.get("qty_u", 0.0)) for fc_t in self.open_futures), 2)
        merchant_grain_sell_markup_tel = (
            round(
                (self.last_merchant_grain_rev_cents / self.last_merchant_grain_sold_u) / max(1.0, float(p_food)),
                4,
            )
            if self.last_merchant_grain_sold_u > 1e-6
            else 0.0
        )
        merchant_grain_profit_k_tel = round(
            (
                sum(firm_grain_rev.values())
                - sum(firm_grain_cogs.values())
                - sum(firm_grain_spoil_loss.values())
                - sum(firm_riot_grain_loss.values())
            )
            / 100_000.0,
            2,
        )
        if alive_all:
            nw_pos_tel = sorted(max(0, self._citizen_net_worth_cents(c)) for c in alive_all)
            tot_nw_pos_tel = sum(nw_pos_tel)
            n_t1_tel = max(1, int(math.ceil(0.01 * len(nw_pos_tel))))
            n_t10_tel = max(1, int(math.ceil(0.10 * len(nw_pos_tel))))
            top1_wealth_share_pct_tel = round(100.0 * sum(nw_pos_tel[-n_t1_tel:]) / max(1.0, float(tot_nw_pos_tel)), 2)
            top10_wealth_share_pct_tel = round(100.0 * sum(nw_pos_tel[-n_t10_tel:]) / max(1.0, float(tot_nw_pos_tel)), 2)
            mean_nutr_tel = sum(c.nutrition for c in alive_all) / float(len(alive_all))
        else:
            top1_wealth_share_pct_tel = 0.0
            top10_wealth_share_pct_tel = 0.0
            mean_nutr_tel = 0.0
        entitlement_famine_flag_tel = bool((mean_nutr_tel < 0.85) and (not supply_famine_flag_71))

        # v6.3 Endogenous Historical Era Rolling Tracking & Condition-Driven Regime Transitions
        if self.enable_historical_eras and self.current_era in (1, 2, 3):
            self.era_tenure_qtrs += 1
            lf_era = sum(
                1 for c in alive_all
                if (not c.retired) and c.apprentice_in is None
                and (c.employed_at is not None or c.health >= 0.45)
            )
            u_rate_era = unemp / max(1.0, float(lf_era))
            def_gdp_era = (gov_outlays_cents - tax_rev_cents) / float(max(1, va_gdp_q_cents_exact))
            gold_stress_now = 1 if (
                self.monetary_regime == "gold_standard"
                and (
                    self._gold_cover_actual_ratio() < 0.42
                    or self.last_gold_hoard_net_cents > int(round(15_000_00 * self.town_scale))
                    or self.last_gold_run_unmet_cents >= 100_00
                    or self.policy_rate >= 0.14
                )
            ) else 0
            famine_now_era = 1 if (supply_famine_flag_71 or entitlement_famine_flag_tel) else 0
            riot_now_era = 1 if self.last_riot_triggered else 0
            aust_now_era = 1 if self.last_treasury_austerity_mult < 0.99 else 0

            for lst_e, val_e in (
                (self._era_roll_unemp, u_rate_era),
                (self._era_roll_cpi_yoy, cpi_yoy),
                (self._era_roll_bank_fails, int(self.last_bank_failures)),
                (self._era_roll_riots, riot_now_era),
                (self._era_roll_famines, famine_now_era),
                (self._era_roll_real_gdp_g, real_gdp_yoy),
                (self._era_roll_austerity, aust_now_era),
                (self._era_roll_gold_stress, gold_stress_now),
                (self._era_roll_policy_rate, self.policy_rate),
                (self._era_roll_tbill_yield, self.tbill_yield),
                (self._era_roll_deficit_gdp, def_gdp_era),
            ):
                lst_e.append(val_e)
                if len(lst_e) > 8:
                    del lst_e[:-8]

            if self.historical_era_mode == "endogenous" and len(self._era_roll_unemp) >= 8:
                avg_8q_unemp = sum(self._era_roll_unemp) / 8.0
                avg_8q_cpi = sum(self._era_roll_cpi_yoy) / 8.0
                sum_8q_bf = sum(self._era_roll_bank_fails)
                sum_8q_riots = sum(self._era_roll_riots)
                sum_8q_famines = sum(self._era_roll_famines)
                avg_8q_rgdp = sum(self._era_roll_real_gdp_g) / 8.0
                sum_8q_aust = sum(self._era_roll_austerity)
                sum_8q_gs = sum(self._era_roll_gold_stress)
                avg_8q_pr = sum(self._era_roll_policy_rate) / 8.0
                avg_8q_tby = sum(self._era_roll_tbill_yield) / 8.0
                pub_debt_gdp_now = total_tbills_cents / float(max(1, ann_gdp_cents_exact))

                if self.current_era == 1 and self.era_tenure_qtrs >= 16:
                    triggers_12: List[str] = []
                    if avg_8q_unemp >= 0.20 or avg_8q_cpi <= -0.015:
                        triggers_12.append("depression_or_deflation")
                    if sum_8q_bf >= 4 or sum_8q_gs >= 3 or avg_8q_pr >= 0.12:
                        triggers_12.append("gold_or_banking_strain")
                    if sum_8q_riots >= 2 or sum_8q_famines >= 3:
                        triggers_12.append("social_crisis")
                    if len(triggers_12) >= 2:
                        self._transition_historical_era(
                            2,
                            triggers_12,
                            {
                                "avg_8q_unemp_pct": round(avg_8q_unemp * 100.0, 2),
                                "avg_8q_cpi_pct": round(avg_8q_cpi * 100.0, 2),
                                "sum_8q_bank_fails": int(sum_8q_bf),
                                "sum_8q_gold_stress": int(sum_8q_gs),
                                "avg_8q_policy_rate_pct": round(avg_8q_pr * 100.0, 2),
                                "sum_8q_riots": int(sum_8q_riots),
                                "sum_8q_famines": int(sum_8q_famines),
                            },
                        )
                elif self.current_era == 2 and self.era_tenure_qtrs >= 40:
                    triggers_23: List[str] = []
                    if (avg_8q_cpi >= 0.055 and avg_8q_unemp >= 0.12) or avg_8q_cpi >= 0.085:
                        triggers_23.append("stagflation_or_high_inflation")
                    if pub_debt_gdp_now >= 0.85 or sum_8q_aust >= 3 or (avg_8q_tby >= 0.095 and pub_debt_gdp_now >= 0.45):
                        triggers_23.append("fiscal_or_rate_squeeze")
                    if avg_8q_rgdp <= -0.015 or sum_8q_riots >= 2 or avg_8q_unemp >= 0.22:
                        triggers_23.append("growth_stagnation_or_unrest")
                    if len(triggers_23) >= 2:
                        self._transition_historical_era(
                            3,
                            triggers_23,
                            {
                                "avg_8q_cpi_pct": round(avg_8q_cpi * 100.0, 2),
                                "avg_8q_unemp_pct": round(avg_8q_unemp * 100.0, 2),
                                "pub_debt_gdp_pct": round(pub_debt_gdp_now * 100.0, 2),
                                "sum_8q_austerity": int(sum_8q_aust),
                                "avg_8q_tbill_yield_pct": round(avg_8q_tby * 100.0, 2),
                                "avg_8q_real_gdp_g_pct": round(avg_8q_rgdp * 100.0, 2),
                                "sum_8q_riots": int(sum_8q_riots),
                            },
                        )

        repay_intended_cnt_tel = sum(1 for c in alive_all if c.repayment_track == "repayment_intended")
        repay_unintended_cnt_tel = sum(1 for c in alive_all if c.repayment_track == "repayment_unintended")
        avg_criminal_record_tel = (
            sum(c.criminal_record for c in alive_all) / float(max(1, len(alive_all)))
            if alive_all else 0.0
        )
        high_crim_record_cnt_tel = sum(1 for c in alive_all if c.criminal_record >= 0.35)
        crime_rev_to_dmg_ratio_tel = (
            round(crime_stolen_cents / float(crime_destroyed_cents), 4)
            if crime_destroyed_cents >= 1_00
            else 0.0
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
            "tbills_fed_k": round(fed_tbills_cents / 100_000.0, 2),
            "tbills_banks_k": round(banks_tbills_cents / 100_000.0, 2),
            "tbills_households_k": round(hh_tbills_cents / 100_000.0, 2),
            "priv_tbill_share_pct": round(100.0 * priv_tbills_cents / max(1, total_tbills_cents), 2),
            "tbill_yield_pct": round(self._spot_tbill_yield() * 100.0, 2),
            "tbill_interest_k": round(tbill_interest_cents / 100_000.0, 2),
            "tbill_auction_need_k": round(self.last_tbill_auction_need_cents / 100_000.0, 2),
            "tbill_auction_demand_k": round(self.last_tbill_auction_demand_cents / 100_000.0, 2),
            "tbill_auction_issued_priv_k": round(self.last_tbill_auction_issued_priv_cents / 100_000.0, 2),
            "tbill_auction_shortfall_k": round(self.last_tbill_auction_shortfall_cents / 100_000.0, 2),
            "treasury_austerity_mult": round(self.last_treasury_austerity_mult, 3),
            "fed_monetized_k": round(self.last_fed_monetized_cents / 100_000.0, 2),
            "tbill_retired_k": round(self.last_tbill_retired_cents / 100_000.0, 2),
            "treasury_tsa_k": round(self.ledger.get("Treasury", "tsa_fed") / 100_000.0, 2),
            "gov_outlays_k": round(gov_outlays_cents / 100_000.0, 2),
            "tax_rev_k": round(tax_rev_cents / 100_000.0, 2),
            "tax_rev_gdp_pct": tax_rev_gdp_pct,
            "va_gdp_ann_k": round(ann_gdp_cents_exact / 100_000.0, 2),
            "pub_debt_gdp_pct": pub_debt_gdp_pct,
            "priv_debt_gdp_pct": priv_debt_gdp_pct,
            "firm_bank_loans_k": round(firm_bank_loans_cents / 100_000.0, 2),
            "mortgages_k": round(mortgages_cents / 100_000.0, 2),
            "private_debt_total_k": round(private_debt_total_cents / 100_000.0, 2),
            "firm_bank_loans_gdp_pct": firm_bank_loans_gdp_pct,
            "mortgages_gdp_pct": mortgages_gdp_pct,
            "corp_bonds_gdp_pct": corp_bonds_gdp_pct,
            "ubi_k": round(self.last_ubi_cents / 100_000.0, 2),
            "ubi_per_adult_usd": round(self.last_ubi_per_adult_cents / 100.0, 2),
            "sovereign_defaults_k": round(self.last_sovereign_default_cents / 100_000.0, 2),
            "sovereign_defaults_cum_k": round(self.cum_sovereign_default_cents / 100_000.0, 2),
            "sovereign_loss_ann_pct": round(self.sovereign_loss_ema * 400.0, 2),
            "hh_service_rev_k": round(self.last_hh_service_cents / 100_000.0, 2),
            "hh_service_providers_cnt": int(self.last_hh_service_providers),
            "enable_vice_markets": self.enable_vice_markets,
            "vice_legal": self.vice_legal,
            "vice_goods_rev_k": round(self.last_vice_goods_rev_cents / 100_000.0, 2),
            "vice_serv_rev_k": round(self.last_vice_serv_rev_cents / 100_000.0, 2),
            "vice_goods_price_usd": round(self.last_vice_goods_price_cents / 100.0, 2),
            "vice_serv_price_usd": round(self.last_vice_serv_price_cents / 100.0, 2),
            "vice_goods_u": round(self.last_vice_goods_u, 2),
            "vice_serv_u": round(self.last_vice_serv_u, 2),
            "vice_goods_providers": int(self.last_vice_goods_providers),
            "vice_serv_providers": int(self.last_vice_serv_providers),
            "vice_consumers_cnt": int(self.last_vice_consumers_cnt),
            "mean_vice_habit": mean_vice_habit,
            "addicted_adults_pct": addicted_adults_pct,
            "vice_med_remissions_cnt": int(self.last_vice_med_remissions_cnt),
            "vice_seizures_cnt": int(self.last_vice_seizures_cnt),
            "vice_enforcement_incidents": int(self.last_vice_enforcement_incidents),
            "vice_excise_tax_k": round(self.last_vice_excise_tax_cents / 100_000.0, 2),
            "vice_fines_k": round(self.last_vice_fines_cents / 100_000.0, 2),
            "mean_vice_ill_q": round(self.last_mean_vice_ill_q, 5),
            "corp_bonds_mod_wealth_share_pct": corp_bonds_mod_wealth_share_pct,
            "corp_bonds_top10_share_pct": corp_bonds_top10_share_pct,
            "effective_fisc_scale": round(fisc_scale_eff, 3),
            "market_clearing_treasury": self.market_clearing_treasury,
            "coupled_spending": self.coupled_spending,
            "spending_coupling": round(c_sc, 3),
            "fed_backstop": self.fed_backstop,
            "pay_ior": self.pay_ior,
            "sterilize_ior": self.sterilize_ior,
            "ior_paid_k": round(self.last_ior_paid_cents / 100_000.0, 2),
            "ior_sterilized_cents": int(self.last_ior_sterilized_cents),
            "monetary_regime": self.monetary_regime,
            "monetary_target_pct": round(self.monetary_target_pct, 3),
            "policy_rate_pct": round(self.policy_rate * 100.0, 3),
            "ngdp_ann_k": round(ngdp_ann_cents / 100_000.0, 2),
            "ngdp_target_ann_k": round(ngdp_target_ann_cents / 100_000.0, 2),
            "ngdp_gap_pct": round((math.exp(max(-50.0, min(50.0, e_lvl))) - 1.0) * 100.0, 3),
            "ngdp_yoy_pct": round((math.exp(max(-50.0, min(50.0, ngdp_yoy_log))) - 1.0) * 100.0, 3),
            "base_money_k": round(r_now_cents / 100_000.0, 2),
            "base_money_target_k": round(r_target_cents / 100_000.0, 2),
            "base_money_gap_pct": round((math.exp(max(-50.0, min(50.0, base_gap_log))) - 1.0) * 100.0, 3),
            "fed_omo_cents": int(self.last_fed_omo_cents),
            "fed_discount_borrow_k": round(self.ledger.get("Fed", "discount_loans") / 100_000.0, 2),
            "gold_cover_pct": round(self.gold_cover_pct, 2),
            "gold_cover_actual_pct": round(self._gold_cover_actual_ratio() * 100.0, 2),
            "fed_gold_oz": round(self.fed_gold_oz, 2),
            "hh_gold_coin_oz": round(sum(getattr(c, "gold_coin_oz", 0.0) for c in alive_all), 2),
            "gold_mined_oz_q": round(self.last_gold_mined_oz, 3),
            "gold_mining_gdp_pct": round(100.0 * self.last_gold_mint_cents / float(va_gdp_q_cents_exact), 3),
            "gold_hoard_net_cents": int(self.last_gold_hoard_net_cents),
            "gold_run_unmet_cents": int(self.last_gold_run_unmet_cents),
            "gold_convertibility_suspended_qtrs": int(self.gold_convertibility_suspended_qtrs),
            "gold_wall_hits": int(self.last_gold_wall_hits),
            "gold_mining_mode": self.gold_mining_mode,
            "gold_hoarding_runs": bool(self.gold_hoarding_runs),
            "gold_shock_mode": self.gold_shock_mode,
            "corp_bonds_k": round(total_corp_bonds_cents / 100_000.0, 2),
            "corp_bond_yield_pct": round(self.corp_bond_yield * 100.0, 2),
            "corp_bond_loss_ann_pct": round(self.corp_bond_loss_ema * 400.0, 2),
            "corp_bond_issued_k": round(self.last_corp_bond_issued_cents / 100_000.0, 2),
            "corp_bond_defaults_k": round(self.last_corp_bond_default_cents / 100_000.0, 2),
            "corp_bond_coupons_k": round(self.last_corp_bond_coupon_cents / 100_000.0, 2),
            "corp_bond_amort_k": round(self.last_corp_bond_amort_cents / 100_000.0, 2),
            "equity_holders_count": equity_holders_count,
            "equity_div_yield_pct": round(self.last_equity_div_yield * 100.0, 2),
            "med_coverage_pct": round(self.last_med_coverage * 100.0, 1),
            "active_firms": len(self.firms),
            "ghost_closures": self.last_ghost_closures,
            "ghost_zombies_active": ghost_zombies_active,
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
            "max_land_clear_q": round(self.last_max_land_clear_q, 2),
            "farm_owned_land_parcels": round(sum(f.land_owned for f in self.firms.values()), 2),
            "farm_perish_inv": round(sum(f.food_perish_inv for f in self.firms.values() if f.sector == "FOOD"), 2),
            "farm_staple_inv": round(sum(f.food_staple_inv for f in self.firms.values() if f.sector == "FOOD"), 2),
            "merchant_grain_stock": round(sum(f.grain_stock for f in self.firms.values() if f.sector == "FINANCE_BIZ"), 2),
            "merchant_grain_bought": round(self.last_merchant_grain_bought_u, 2),
            "merchant_grain_sold": round(self.last_merchant_grain_sold_u, 2),
            "merchant_grain_rev_k": round(self.last_merchant_grain_rev_cents / 100_000.0, 2),
            "household_pantry_perish": round(sum(c.pantry_perish for c in alive_all), 2),
            "household_pantry_staple": round(sum(c.pantry_staple for c in alive_all), 2),
            "household_pantry_total": round(sum(c.pantry_perish + c.pantry_staple for c in alive_all), 2),
            "pantry_drawn_u": round(self.last_pantry_drawn_u, 2),
            "pantry_restocked_u": round(self.last_pantry_restocked_u, 2),
            "staple_pantry_mult": round(float(getattr(self, "staple_pantry_mult", 2.0)), 3),
            "food_price_extrapolation": bool(getattr(self, "food_price_extrapolation", False)),
            "mean_pantry_staple_u": round(sum(c.pantry_staple for c in alive_all) / max(1, len(alive_all)), 4),
            "mean_pantry_perish_u": round(sum(c.pantry_perish for c in alive_all) / max(1, len(alive_all)), 4),
            "exp_food_p_growth_q_pct": round(exp_food_p_growth_q * 100.0, 3),
            "realistic_init_demographics": bool(getattr(self, "realistic_init_demographics", False)),
            "staple_food_price_usd": round(staple_food_price_cents / 100.0, 2),
            "house_price_usd": round(self.house_price_cents / 100.0, 2),
            "rent_price_ann_usd": round(rent_ann_cents / 100.0, 2),
            "nom_gdp_ann_k": round(ann_gdp_cents_exact / 100_000.0, 2),
            "nom_gdp_per_adult_usd": round(nom_gdp_pa_cents / 100.0, 2),
            "nom_inc_per_adult_usd": round(nom_inc_pa_cents / 100.0, 2),
            "cpi_real_gdp_per_adult_usd": round((nom_gdp_pa_cents / cpi_factor) / 100.0, 2),
            "cpi_real_inc_per_adult_usd": round((nom_inc_pa_cents / cpi_factor) / 100.0, 2),
            "gdp_in_staple_food_pa": round(nom_gdp_pa_cents / float(staple_food_price_cents), 2),
            "inc_in_staple_food_pa": round(nom_inc_pa_cents / float(staple_food_price_cents), 2),
            "gdp_in_homes_pa": round(nom_gdp_pa_cents / float(max(1, self.house_price_cents)), 4),
            "inc_in_homes_pa": round(nom_inc_pa_cents / float(max(1, self.house_price_cents)), 4),
            "gdp_in_rent_yrs_pa": round(nom_gdp_pa_cents / float(rent_ann_cents), 3),
            "inc_in_rent_yrs_pa": round(nom_inc_pa_cents / float(rent_ann_cents), 3),
            "essentials_price_idx": round(essentials_price_idx_raw, 2),
            "essentials_rent_idx": round(essentials_rent_idx_raw, 2),
            "real_gdp_essentials_pa": round((nom_gdp_pa_cents / ess_home_factor) / 100.0, 2),
            "real_inc_essentials_pa": round((nom_inc_pa_cents / ess_home_factor) / 100.0, 2),
            "real_gdp_essentials_rent_pa": round((nom_gdp_pa_cents / ess_rent_factor) / 100.0, 2),
            "real_inc_essentials_rent_pa": round((nom_inc_pa_cents / ess_rent_factor) / 100.0, 2),
            "tax_progressivity": round(self.tax_progressivity, 3),
            "marg_bot_bracket_pct": marg_bot_bracket_pct,
            "marg_top_bracket_pct": marg_top_bracket_pct,
            "eff_tax_q1_pct": eff_tax_q1_pct,
            "eff_tax_q5_pct": eff_tax_q5_pct,
            "tax_q5_minus_q1_pp": tax_q5_minus_q1_pp,
            "specialist_work_hours_avg": specialist_work_hours_avg,
            "rd_divide_by_capital": bool(getattr(self, "rd_divide_by_capital", False)),
            "rd_speed_mult": round(float(getattr(self, "rd_speed_mult", 1.0)), 4),
            "rd_power_mult": round(float(getattr(self, "rd_power_mult", 0.25)), 4),
            "use_bea_depreciation": bool(getattr(self, "use_bea_depreciation", True)),
            "enable_grain_futures": bool(getattr(self, "enable_grain_futures", True)),
            "enable_deep_futures": bool(getattr(self, "enable_deep_futures", True)),
            "enable_going_concern_ma": bool(getattr(self, "enable_going_concern_ma", True)),
            "futures_contracts_cnt": int(self.last_futures_contracts_cnt),
            "futures_qty_u": round(self.last_futures_qty_u, 2),
            "futures_fwd_price_usd": round(self.last_futures_fwd_price_cents / 100.0, 2),
            "futures_adv_k": round(self.last_futures_adv_cents / 100_000.0, 2),
            "futures_deliv_u": round(self.last_futures_deliv_u, 2),
            "merchant_grain_qtrs_cover": merchant_grain_qtrs_cover_tel,
            "futures_open_backlog_u": futures_open_backlog_u_tel,
            "merchant_grain_sell_markup": merchant_grain_sell_markup_tel,
            "merchant_grain_profit_k": merchant_grain_profit_k_tel,
            "top1_wealth_share_pct": top1_wealth_share_pct_tel,
            "top10_wealth_share_pct": top10_wealth_share_pct_tel,
            "supply_famine_flag": bool(supply_famine_flag_71),
            "entitlement_famine_flag": entitlement_famine_flag_tel,
            "going_concern_firm_acqs": int(self.last_going_concern_firm_acqs),
            "going_concern_indiv_acqs": int(self.last_going_concern_indiv_acqs),
            "multi_buyer_liq_buyers": int(self.last_multi_buyer_liq_buyers),
            "salvage_recovery_pct": round(self.last_salvage_recovery_pct, 1),
            # v5.9 Stage 2 Structural Realism Toggles & Telemetry
            "enable_dynamic_banking": bool(self.enable_dynamic_banking),
            "init_banks": int(self.init_banks),
            "enable_smooth_fiscal_school": bool(self.enable_smooth_fiscal_school),
            "enable_gig_clearing": bool(self.enable_gig_clearing),
            "enable_organic_dynamics": bool(self.enable_organic_dynamics),
            "init_adults": int(self.init_adults),
            "active_banks_cnt": int(len(self.banks)),
            "bank_entries_q": int(self.last_bank_entries),
            "bank_exits_q": int(self.last_bank_exits),
            "bank_entries_cum": int(self.cum_bank_entries),
            "bank_exits_cum": int(self.cum_bank_exits),
            "bank_roe_ema_pct": round(self.bank_roe_ema * 100.0, 2),
            "school_quality": round(school_quality_now, 4),
            "hh_serv_clear_price_usd": round(self.last_hh_serv_clear_price_cents / 100.0, 2),
            "mean_guild_proficiency": mean_guild_prof_tel,
            "informal_gig_share_pct": round(100.0 * self.last_informal_gig_share, 2),
            "gig_crime_incidents": int(self.last_gig_crime_incidents),
            "job_switch_know_transfers_q": int(self.last_job_switch_know_transfers),
            "large_families_4plus_cnt": int(large_families_4plus_cnt),
            # v6.0 Calibrated R&D + Natural Food-Resilience Agro-Ecosystem & Targeted Relief Telemetry
            "init_merchant_grain_qtrs": round(float(self.init_merchant_grain_qtrs), 3),
            "enable_v60_livestock": bool(self.enable_v60_livestock),
            "enable_v60_heirloom": bool(self.enable_v60_heirloom),
            "enable_v60_cold_chain": bool(self.enable_v60_cold_chain),
            "enable_v60_social_forage": bool(self.enable_v60_social_forage),
            "enable_targeted_food_relief": bool(self.enable_targeted_food_relief),
            "spoil_food_perish_pct": round(self.spoil_food_perish_eff * 100.0, 2),
            "livestock_total_head": round(sum(f.livestock_head for f in self.firms.values() if f.sector == "FOOD"), 2),
            "livestock_milk_u": round(self.last_livestock_milk_u, 2),
            "livestock_slaughter_meat_u": round(self.last_livestock_slaughter_meat_u, 2),
            "feed_grain_diverted_u": round(self.last_feed_grain_diverted_u, 2),
            "wool_rev_k": round(self.last_wool_rev_cents / 100_000.0, 2),
            "heirloom_food_u": round(self.last_heirloom_sold_u, 2),
            "heirloom_prod_u": round(self.last_heirloom_prod_u, 2),
            "heirloom_price_usd": round(
                (
                    sum(f.heirloom_price_cents for f in self.firms.values() if f.sector == "FOOD" and f.heirloom_share > 0.0)
                    / max(1, sum(1 for f in self.firms.values() if f.sector == "FOOD" and f.heirloom_share > 0.0))
                ) / 100.0,
                2,
            ) if self.enable_v60_heirloom else 0.0,
            "heirloom_converted_farms": int(self.last_heirloom_converted_farms),
            "heirloom_remediating_farms": int(self.last_heirloom_remediating_farms),
            "foraging_food_u": round(self.last_foraging_food_u, 2),
            "foraging_adults_cnt": int(self.last_foraging_adults_cnt),
            "ffw_food_u": round(self.last_ffw_food_u, 2),
            "ffw_workers_cnt": int(self.last_ffw_workers_cnt),
            "kin_food_transfers_cnt": int(self.last_kin_food_transfers_cnt),
            "private_charity_k": round(self.last_private_charity_cents / 100_000.0, 2),
            "targeted_food_relief_k": round(self.last_targeted_food_relief_cents / 100_000.0, 2),
            # Endogenous Tenant-Landlord Rent Tax Cheating Telemetry (pure read-only)
            "enable_rent_tax_evasion": bool(self.enable_rent_tax_evasion),
            "rent_total_k": round(self.last_rent_total_cents / 100_000.0, 2),
            "rent_evaded_k": round(self.last_rent_evaded_cents / 100_000.0, 2),
            "rent_evaded_share_pct": (
                round(100.0 * self.last_rent_evaded_cents / float(max(1, self.last_rent_total_cents)), 2)
                if self.last_rent_total_cents > 0
                else 0.0
            ),
            "rent_tax_lost_k": round(self.last_rent_tax_lost_est_cents / 100_000.0, 2),
            "rent_evasion_fines_k": round(self.last_rent_evasion_fines_cents / 100_000.0, 2),
            "rent_evasion_catches": int(self.last_rent_evasion_catches),
            "rent_discount_k": round(self.last_rent_discount_cents / 100_000.0, 2),
            "landlord_marg_tax_avg_pct": float(self.last_landlord_marg_tax_avg_pct),
            # v6.1 Epistemic Visibility & Modern State Bureaucracy Telemetry
            "enable_realistic_visibility": bool(self.enable_realistic_visibility),
            "enable_bank_audits": bool(self.enable_bank_audits),
            "gov_auditors_cnt": int(n_gov_audit),
            "gov_audit_payroll_k": round(self.last_gov_audit_payroll_cents / 100_000.0, 2),
            "bank_car_report_rmse_pp": round(self.last_bank_car_report_rmse_pp, 3),
            "bank_pca_interventions_q": int(self.last_bank_pca_interventions),
            "enable_mkt_stats_bureau": bool(self.enable_mkt_stats_bureau),
            "gov_stats_cnt": int(n_gov_stats),
            "gov_stats_payroll_k": round(self.last_gov_stats_payroll_cents / 100_000.0, 2),
            "wage_signal_err_pct": round(self.last_wage_signal_err_pct, 3),
            "roi_signal_err_pp": round(self.last_roi_signal_err_pp, 3),
            # v6.2 Active Survival Economy & Endogenous Food Riots Telemetry
            "enable_active_survival": bool(self.enable_active_survival),
            "enable_food_riots": bool(self.enable_food_riots),
            "gig_food_bought_u": round(self.last_gig_food_bought_u, 2),
            "wff_food_u": round(self.last_wff_food_u, 2),
            "wff_helpers_cnt": int(self.last_wff_helpers_cnt),
            "wff_cash_k": round(self.last_wff_cash_cents / 100_000.0, 2),
            "crime_food_stolen_u": round(self.last_crime_food_stolen_u, 2),
            "riot_triggered": bool(self.last_riot_triggered),
            "riot_risk_prob": round(self.last_riot_risk_prob, 4),
            "riot_mob_cnt": int(self.last_riot_mob_cnt),
            "riot_merch_seized_u": round(self.last_riot_merch_seized_u, 2),
            "riot_farm_seized_u": round(self.last_riot_farm_seized_u, 2),
            "riot_merch_loss_k": round(self.last_riot_merch_loss_cents / 100_000.0, 2),
            "riot_damage_k": round(self.last_riot_damage_cents / 100_000.0, 2),
            "riot_casualties": int(self.last_riot_casualties),
            "riot_unrest_momentum": round(self.riot_unrest_momentum, 4),
            "riot_chill_qtrs": int(self.riot_chill_qtrs),
            # v6.3 Three-Era Historical Regimes, Speculator Permissive Banks, Dual Repayment Tracks & Criminal Record Telemetry
            "enable_historical_eras": bool(self.enable_historical_eras),
            "historical_era_mode": str(self.historical_era_mode),
            "current_era": int(self.current_era),
            "era_tenure_qtrs": int(self.era_tenure_qtrs),
            "era_transition_event": self.last_era_transition,
            "era_transitions_cum": int(len(self.era_transition_history)),
            "era_gold_coin_settled_k": round(self._era_gold_coin_settled_q / 100_000.0, 2),
            "enable_speculator_banks": bool(self.enable_speculator_banks),
            "usury_cap_pct": round(self.usury_cap_pct, 2),
            "speculator_banks_cnt": int(len(self.speculator_banks)),
            "spec_bank_entries_q": int(self.last_spec_bank_entries),
            "spec_bank_entries_cum": int(self.cum_spec_bank_entries),
            "spec_bank_failures_q": int(self.last_spec_bank_failures),
            "spec_bank_failures_cum": int(self.cum_spec_bank_failures),
            "spec_unsec_issued_k": round(self.last_spec_unsec_issued_cents / 100_000.0, 2),
            "spec_unsec_borrowers": int(self.last_spec_unsec_borrowers),
            "spec_pawn_issued_k": round(self.last_spec_pawn_issued_cents / 100_000.0, 2),
            "spec_pawn_borrowers": int(self.last_spec_pawn_borrowers),
            "spec_food_bought_u": round(self.last_spec_food_bought_u, 2),
            "spec_garnished_k": round(self.last_spec_garnished_cents / 100_000.0, 2),
            "spec_unsec_defaults_cnt": int(self.last_spec_unsec_defaults_cnt),
            "spec_unsec_wo_k": round(self.last_spec_unsec_wo_cents / 100_000.0, 2),
            "spec_pawn_foreclosures_cnt": int(self.last_spec_pawn_foreclosures_cnt),
            "spec_pawn_housing_seized_u": round(self.last_spec_pawn_housing_seized_u, 3),
            "spec_pawn_wo_k": round(self.last_spec_pawn_wo_cents / 100_000.0, 2),
            "spec_usury_cap_binding": bool(self.last_spec_usury_cap_binding),
            "spec_usury_rejected_cnt": int(self.last_spec_usury_rejected_cnt),
            "spec_voluntary_dole_u": round(self.last_spec_voluntary_dole_u, 2),
            "spec_unsec_avg_rate_pct": round(self.last_spec_unsec_avg_rate_pct, 2),
            "spec_pawn_avg_rate_pct": round(self.last_spec_pawn_avg_rate_pct, 2),
            "enable_criminal_record": bool(self.enable_criminal_record),
            "repay_intended_cnt": int(repay_intended_cnt_tel),
            "repay_unintended_cnt": int(repay_unintended_cnt_tel),
            "avg_criminal_record": round(avg_criminal_record_tel, 4),
            "high_crim_record_cnt": int(high_crim_record_cnt_tel),
            "crime_rev_to_dmg_ratio": float(crime_rev_to_dmg_ratio_tel),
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
                assert getattr(c, "pantry_perish", 0.0) == 0.0, f"Dead citizen {c.hid} holds perishable pantry!"
                assert getattr(c, "pantry_staple", 0.0) == 0.0, f"Dead citizen {c.hid} holds staple pantry!"
                assert getattr(c, "vice_habit", 0.0) == 0.0, f"Dead citizen {c.hid} holds vice_habit={c.vice_habit}!"
                assert getattr(c, "gold_coin_oz", 0.0) == 0.0, f"Dead citizen {c.hid} holds gold_coin_oz={c.gold_coin_oz}!"
                assert getattr(c, "spec_unsec_debt_cents", 0) == 0 and getattr(c, "spec_pawn_debt_cents", 0) == 0, (
                    f"Dead citizen {c.hid} holds speculator sub-ledger debt!"
                )
                assert getattr(c, "criminal_record", 0.0) == 0.0, f"Dead citizen {c.hid} holds criminal_record!"
            else:
                if self.enable_speculator_banks:
                    sp_tot_v = c.spec_unsec_debt_cents + c.spec_pawn_debt_cents
                    ll_tot_v = -self.ledger.get(c.hid, "loan_liab")
                    assert sp_tot_v <= ll_tot_v, (
                        f"Citizen {c.hid} spec sub-ledger {sp_tot_v} > loan_liab {ll_tot_v}!"
                    )
                    if sp_tot_v > 0 and c.spec_loan_bank is not None:
                        assert c.spec_loan_bank in self.banks, (
                            f"Citizen {c.hid} spec_loan_bank {c.spec_loan_bank} exited!"
                        )
                assert 0.0 <= getattr(c, "vice_habit", 0.0) <= 1.0 + 1e-9, f"Invalid vice_habit on {c.hid}: {c.vice_habit}!"
                assert getattr(c, "gold_coin_oz", 0.0) >= -1e-9, f"Negative gold_coin_oz on {c.hid}!"
                assert getattr(c, "pantry_perish", 0.0) >= -1e-9, f"Negative pantry_perish on {c.hid}!"
                assert getattr(c, "pantry_staple", 0.0) >= -1e-9, f"Negative pantry_staple on {c.hid}!"
                pid = getattr(c, "living_with_parent_id", None)
                if pid is not None:
                    assert self.citizens[pid].alive, f"Citizen {c.hid} co-resides with deceased parent {pid}!"
        for f in self.firms.values():
            if f.sector == "FOOD":
                assert f.food_perish_inv >= -1e-9 and f.food_staple_inv >= -1e-9, f"Negative food split on {f.fid}!"
                assert abs(f.inventory - (f.food_perish_inv + f.food_staple_inv)) < 1e-6, (
                    f"FOOD inventory desync on {f.fid}: {f.inventory} != {f.food_perish_inv} + {f.food_staple_inv}"
                )
                assert getattr(f, "livestock_head", 0.0) >= -1e-9, f"Negative livestock_head on {f.fid}: {f.livestock_head}!"
                assert getattr(f, "heirloom_inv", 0.0) >= -1e-9, f"Negative heirloom_inv on {f.fid}: {f.heirloom_inv}!"
                assert getattr(f, "heirloom_remediation_qtrs", 0) >= 0, f"Negative heirloom_remediation_qtrs on {f.fid}!"
            else:
                assert f.food_perish_inv == 0.0 and f.food_staple_inv == 0.0, f"Non-FOOD firm {f.fid} holds food split!"
                assert getattr(f, "livestock_head", 0.0) == 0.0, f"Non-FOOD firm {f.fid} holds livestock_head={f.livestock_head}!"
                assert getattr(f, "heirloom_inv", 0.0) == 0.0 and getattr(f, "heirloom_share", 0.0) == 0.0, (
                    f"Non-FOOD firm {f.fid} holds heirloom state!"
                )
            if f.sector == "FINANCE_BIZ":
                assert f.grain_stock >= -1e-9, f"Negative grain_stock on {f.fid}!"
            else:
                assert f.grain_stock == 0.0, f"Non-FINANCE_BIZ firm {f.fid} holds grain_stock={f.grain_stock}!"
        assert getattr(self, "fed_gold_oz", 0.0) >= -1e-9, f"Negative fed_gold_oz={self.fed_gold_oz}!"
        for fc in getattr(self, "open_futures", ()):
            assert fc["farm_fid"] in self.firms, f"Open futures references liquidated farm {fc['farm_fid']}!"
            assert fc["dealer_fid"] in self.firms, f"Open futures references liquidated dealer {fc['dealer_fid']}!"
            assert self.firms[fc["farm_fid"]].sector == "FOOD", f"Open futures farm {fc['farm_fid']} switched sector!"
            assert self.firms[fc["dealer_fid"]].sector == "FINANCE_BIZ", f"Open futures dealer {fc['dealer_fid']} switched sector!"
        if self.monetary_regime == "gold_standard":
            for b in self.banks:
                assert self.ledger.get(b, "reserves") >= 0, (
                    f"Gold Standard negative reserves on {b}: {self.ledger.get(b, 'reserves')}!"
                )
        if self.enable_speculator_banks:
            for sb_v in self.speculator_banks:
                assert sb_v in self.banks, f"Speculator bank {sb_v} missing from self.banks!"
            exp_loans_b: Dict[str, int] = {b_lv: 0 for b_lv in self.banks}
            for c_lv in self.citizens.values():
                if not c_lv.alive:
                    continue
                ll_lv = -self.ledger.get(c_lv.hid, "loan_liab")
                if ll_lv > 0:
                    bk_lv = c_lv.spec_loan_bank if (c_lv.spec_loan_bank in self.banks) else c_lv.bank
                    exp_loans_b[bk_lv] = exp_loans_b.get(bk_lv, 0) + ll_lv
            for f_lv in self.firms.values():
                ll_fv = -self.ledger.get(f_lv.fid, "loan_liab")
                if ll_fv > 0:
                    exp_loans_b[f_lv.bank] = exp_loans_b.get(f_lv.bank, 0) + ll_fv
            for b_lv in self.banks:
                act_lv = self.ledger.get(b_lv, "loans")
                assert act_lv >= 0, f"Negative loans on bank {b_lv}: {act_lv}!"
                assert act_lv == exp_loans_b.get(b_lv, 0), (
                    f"Per-bank loan attribution mismatch on {b_lv}: ledger={act_lv} != attributed={exp_loans_b.get(b_lv, 0)}!"
                )
