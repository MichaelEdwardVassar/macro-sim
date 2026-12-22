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
            base_w = f.guild_wage_cents if c.guild == "TRADES" else f.unskilled_wage_cents
            if getattr(self, "enable_gig_clearing", False) and c.guild == "TRADES":
                return max(1, int(round(base_w * c.guild_proficiency)))
            return base_w
        req_g = SECTOR_GUILD[f.sector]
        base_w = f.unskilled_wage_cents if req_g == "UNSKILLED" else f.guild_wage_cents
        if getattr(self, "enable_gig_clearing", False) and req_g != "UNSKILLED" and c.guild == req_g:
            return max(1, int(round(base_w * c.guild_proficiency)))
        return base_w

    @staticmethod
    def _required_quit_gain(deposit_cents: int, natural_wage_cents: int) -> float:
        runway_qtrs = max(0.0, deposit_cents) / max(100, natural_wage_cents)
        return 0.15 + (0.70 / (1.0 + 0.65 * runway_qtrs))
