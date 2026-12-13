"""Compare policy rates after identical histories, with the same tax schedule."""
import argparse
import copy
import csv
import math
import statistics
import sys

from clean_sfc_v5_3 import MacroEconomyV53


class PolicyExperiment(MacroEconomyV53):
    service_policy_pct = None

    def _servicing_rate(self, bank):
        rate = super()._servicing_rate(bank)
        if self.service_policy_pct is None:
            return rate
        # Change only the policy component of debt service. Keep the bank spread.
        return rate - self.policy_rate + self.service_policy_pct / 100


def fixed_policy(rate):
    return dict(announced_fed_rate_pct=rate, announced_tax_mult=1.0, top_bracket_4_pct=38.0)


def paired_rows(seed, *, warmup=16, warmup_rate=None, quarters=20, low=0.5, high=16.0,
                channels=False):
    root = PolicyExperiment(world_seed=seed * 137, nat_seed=seed * 997)
    for _ in range(warmup):
        if warmup_rate is not None:
            root._pending_policy = fixed_policy(warmup_rate)
        root.step_town()
    arms = {"low": low, "high": high}
    if channels:
        arms.update(high_no_entry_cutoff=high, high_low_servicing=high)
    for arm, rate in arms.items():
        sim = copy.deepcopy(root)
        if arm == "high_no_entry_cutoff":
            sim.FIRST_HOME_RATE_CUTOFF = math.inf
        if arm == "high_low_servicing":
            sim.service_policy_pct = low
        for h in range(1, quarters + 1):
            sim._pending_policy = fixed_policy(rate)
            state, diag = sim.step_town()
            yield dict(
                seed=seed, arm=arm, horizon=h, quarter=state["quarter"],
                fed_rate_pct=state["fed_rate_pct"], top_tax_pct=state["top_tax_pct"],
                house_price_usd=state["house_price_usd"], unemployed=state["unemployed"],
                market_rent_usd=diag["market_rent_usd"], active_tenants=diag["active_tenants"],
                rental_supply_units=diag["rental_supply_units"],
                rental_leased_units=diag["rental_leased_units"],
                first_time_homebuyers=diag["first_time_homebuyers"],
                home_foreclosures=diag["home_foreclosures"], firm_defaults=diag["firm_defaults"],
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=1)
    parser.add_argument("--warmup", type=int, default=16)
    parser.add_argument("--warmup-rate", type=float, help="Fixed starting Fed rate in percent, otherwise endogenous")
    parser.add_argument("--quarters", type=int, default=20)
    parser.add_argument("--low", type=float, default=0.5)
    parser.add_argument("--high", type=float, default=16.0)
    parser.add_argument("--channels", action="store_true", help="Also isolate entry and servicing rules")
    args = vars(parser.parse_args())
    seeds = args.pop("seeds")
    if seeds < 1 or args["quarters"] < 1 or args["warmup"] < 0:
        parser.error("Supply positive seeds and quarters, and nonnegative warmup")
    for key in ("low", "high", "warmup_rate"):
        if args[key] is not None and not 0 <= args[key] <= 25:
            parser.error("Supply rates in percent from 0 to 25")
    writer = None
    differences = []
    for seed in range(1, seeds + 1):
        terminal = {}
        for row in paired_rows(seed, **args):
            if writer is None:
                writer = csv.DictWriter(sys.stdout, fieldnames=row.keys(), lineterminator="\n")
                writer.writeheader()
            writer.writerow(row)
            terminal[row["arm"]] = row["market_rent_usd"]
        differences.append(terminal["high"] - terminal["low"])
    se = statistics.stdev(differences) / math.sqrt(seeds) if seeds > 1 else None
    se_text = f"{se:.2f}" if se is not None else "n/a"
    print(f"Terminal quarterly rent, high minus low = {statistics.mean(differences):+.2f} USD "
          f"(paired SE {se_text}, {seeds} pairs)", file=sys.stderr)


if __name__ == "__main__":
    main()
