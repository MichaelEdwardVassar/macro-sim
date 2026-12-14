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
    if "corp_bonds" in accts or "corp_bond_liab" in accts:
        if "corp_bond_liab" in accts and "deposit" not in accts:
            return "CORP_BOND_DEFAULT_WRITEOFF"
        if "corp_bond_liab" in accts:
            return "CORP_BOND_ISSUE_OR_AMORT"
        return "CORP_BOND_SECONDARY_OR_ESTATE"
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
