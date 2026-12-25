"""
build_exp15_html.py
Generates the self-contained 5-tab interactive Plotly HTML explorer for Experiment 15
(Report #21: 24-World 100-Year Three-Era Endogenous Historical Regimes, Speculator
Permissive Banks, Usury Caps & Underground Criminal Tracks — v6.3)
from results/exp15_eras_speculator_credit.json -> results/exp15_eras_speculator_credit.html.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List


ROOT = Path(__file__).resolve().parent
IN_JSON = ROOT / "results" / "exp15_eras_speculator_credit.json"
OUT_HTML = ROOT / "results" / "exp15_eras_speculator_credit.html"

# Exact verified Exp 14 (Report #20, v6.2) thin-CAR Gold 40% + Active Survival + Food Riots benchmark
V62_G2_BENCHMARK: Dict[str, Any] = {
    "label": "v6.2 G2 · Thin-CAR Gold (Exp 14)",
    "short": "v6.2 G2 (Old Gold)",
    "color": "#94a3b8",
    "bank_failures_total": 189.67,
    "riot_quarters": 22.67,
    "riot_merch_loss_cum_k": 559.68,
    "riot_damage_cum_k": 534.37,
    "famine_quarters": 5.33,
    "entitlement_famine_quarters": 5.33,
    "real_output_per_adult_end": 359.20,
    "real_gdp_essentials_pa_end": 3299.06,
    "mean_tfp_end": 2.214,
    "le_end_yrs": 84.20,
    "souls_end": 2854.67,
    "wealth_gini_end": 0.6087,
    "top1_wealth_share_end_pct": 23.54,
    "gold_hoard_peak_oz": 8241.07,
}


def build_compact_data(raw: Dict[str, Any]) -> Dict[str, Any]:
    n_y = int(raw["meta"]["horizon_years"])
    years = list(range(1, n_y + 1))

    worlds_by_cell: Dict[str, List[Dict[str, Any]]] = {cid: [] for cid in raw["cell_order"]}
    for w in raw["worlds"]:
        if w.get("ok"):
            worlds_by_cell.setdefault(w["cell_id"], []).append(w)

    cells_out: Dict[str, Any] = {}
    for cid in raw["cell_order"]:
        c = raw["cells"][cid]
        seed_metrics: Dict[str, Dict[str, Any]] = {}
        seed_trans: Dict[str, List[Dict[str, Any]]] = {}
        for w in sorted(worlds_by_cell.get(cid, []), key=lambda x: x["world_seed"]):
            sd = str(w["world_seed"])
            seed_metrics[sd] = w["metrics"]
            seed_trans[sd] = w.get("era_transitions", [])
        cells_out[cid] = {
            "id": cid,
            "block": c["block"],
            "lbl": c["label"],
            "short": c["short_label"],
            "color": c["color"],
            "era_mode": c["historical_era_mode"],
            "spec": bool(c["enable_speculator_banks"]),
            "usury": float(c["usury_cap_pct"]),
            "m": c["mean"],
            "med": c["median"],
            "sd": c["std"],
            "sm": seed_metrics,
            "tr": seed_trans,
            "cp": c["checkpoints_mean"],
            "t": c["traj_annual_mean"],
            "ts": c.get("traj_annual_seeds", {}),
        }

    stats_out: Dict[str, Dict[str, List[float]]] = {}
    for sk, sblock in raw["stats"].items():
        smap = sblock.get("metrics", sblock)
        stats_out[sk] = {
            mk: [
                round(float(v["mean_diff"]), 4),
                round(float(v["t_stat"]), 3),
                round(float(v["p_value"]), 5),
                int(v["n"]),
            ]
            for mk, v in smap.items()
        }

    worlds_out: List[Dict[str, Any]] = []
    for w in raw["worlds"]:
        if not w.get("ok"):
            continue
        m = w["metrics"]
        tr_list = w.get("era_transitions", [])
        tr_summary = " → ".join(
            f"Q{t['quarter']} (E{t['from_era']}→E{t['to_era']})"
            for t in tr_list
        ) if tr_list else "Locked"
        worlds_out.append({
            "cid": w["cell_id"],
            "block": w["block"],
            "seed": w["world_seed"],
            "era_mode": w["historical_era_mode"],
            "spec": bool(w["enable_speculator_banks"]),
            "usury": float(w["usury_cap_pct"]),
            "end_era": m["end_era"],
            "e1_q": m["era1_qtrs"],
            "e2_q": m["era2_qtrs"],
            "e3_q": m["era3_qtrs"],
            "tr_cnt": m["era_transitions_cnt"],
            "tr_str": tr_summary,
            "tr": tr_list,
            "tx": m["total_tx"],
            "drift": m["max_sfc_drift_cents"],
            "nan": m["nan_inf_count"],
            "zb": m["zombie_bank_qtrs"],
            "min_car": m["min_bank_car_pct"],
            "gz": m["ghost_zombie_qtrs"],
            "ch_max": m["private_charity_max_k"],
            "bfail": m["bank_failures_total"],
            "sp_ent": m["spec_banks_entered"],
            "sp_fail": m["spec_bank_failures_cum"],
            "sp_end": m["spec_banks_end"],
            "sp_u": m["spec_unsec_issued_cum_k"],
            "sp_p": m["spec_pawn_issued_cum_k"],
            "sp_g": m["spec_garnished_cum_k"],
            "sp_pf": m["spec_pawn_foreclosures_cum"],
            "sp_ps": m["spec_pawn_seized_u_cum"],
            "sp_ud": m["spec_unsec_defaults_cum_k"],
            "sp_dole": m["spec_dole_grain_cum_u"],
            "u_rej": m["usury_cap_rejects_cum"],
            "sp_rate": m["spec_loan_rate_avg_pct"],
            "r_int": m["repay_intended_end"],
            "r_unint": m["repay_unintended_end"],
            "r_ush": m["repay_unintended_share_pct"],
            "crim": m["avg_criminal_record_end"],
            "hcrim": m["high_crim_record_end"],
            "r2d": m["crime_rev_to_dmg_avg"],
            "cr_inc": m["crime_incidents_cum"],
            "gig_inf": m["informal_gig_share_avg_pct"],
            "vice_q": m["vice_rev_avg_q_k"],
            "fam": m["famine_quarters"],
            "ent_fam": m["entitlement_famine_quarters"],
            "sup_fam": m["supply_famine_quarters"],
            "riots": m["riot_quarters"],
            "r_ml_k": m["riot_merch_loss_cum_k"],
            "r_dmg_k": m["riot_damage_cum_k"],
            "r_cas": m["riot_casualties_cum"],
            "fdic": m["fdic_bailout_cum_k"],
            "bailin": m["bail_in_cum_k"],
            "tax_gdp": m["tax_rev_gdp_avg_pct"],
            "debt": m["pub_debt_gdp_end_pct"],
            "pol_r": m["policy_rate_avg_pct"],
            "cpi_cagr": m["cpi_inflation_cagr_pct"],
            "out_y": m["real_output_per_adult_end"],
            "ess_y": m["real_gdp_essentials_pa_end"],
            "tfp": m["mean_tfp_end"],
            "med_tfp": m["med_frontier_tfp_end"],
            "le_end": m["le_end_yrs"],
            "le_med": m["le_median_yrs"],
            "souls": m["souls_end"],
            "gini": m["wealth_gini_end"],
            "top1": m["top1_wealth_share_end_pct"],
            "own": m["homeownership_end_pct"],
            "unemp": m["unemp_rate_avg_pct"],
            "hoard_pk": m["gold_hoard_peak_oz"],
        })

    return {
        "meta": raw["meta"],
        "years": years,
        "cell_order": raw["cell_order"],
        "cells": cells_out,
        "stats": stats_out,
        "worlds": worlds_out,
        "v62_g2": V62_G2_BENCHMARK,
    }


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Experiment 15 — Three-Era Historical Regimes, Speculator Banks &amp; Usury Caps (v6.3)</title>
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
<style>
  :root {
    --bg: var(--background, #0b101b);
    --card: var(--card, #111827);
    --card2: #172033;
    --fg: var(--foreground, #f1f5f9);
    --muted: var(--muted-foreground, #94a3b8);
    --border: var(--border, #263248);
    --accent: var(--primary, #38bdf8);
  }
  * { box-sizing: border-box; }
  body { margin: 0; padding: 16px; background: var(--bg); color: var(--fg); font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, sans-serif; line-height: 1.48; }
  .wrap { max-width: 1500px; margin: 0 auto; display: flex; flex-direction: column; gap: 14px; }
  .card { background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 15px 17px; }
  .header-row { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-start; gap: 12px; }
  h1 { margin: 0; font-size: 1.26rem; font-weight: 700; letter-spacing: -0.015em; }
  h2 { margin: 0 0 6px 0; font-size: 1.02rem; font-weight: 600; }
  h3 { margin: 0; font-size: 0.9rem; font-weight: 600; }
  .sub { font-size: 0.78rem; color: var(--muted); margin-top: 3px; }
  .badges { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
  .badge { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.72rem; padding: 3px 9px; border-radius: 999px; background: var(--card2); border: 1px solid var(--border); color: var(--fg); }
  .badge.ok { color: #34d399; border-color: rgba(52,211,153,0.4); background: rgba(52,211,153,0.09); }
  .badge.gold { color: #fbbf24; border-color: rgba(251,191,36,0.42); background: rgba(251,191,36,0.09); }
  .badge.cyan { color: #38bdf8; border-color: rgba(56,189,248,0.42); background: rgba(56,189,248,0.09); }
  .badge.purple { color: #c084fc; border-color: rgba(192,132,252,0.42); background: rgba(192,132,252,0.09); }
  .badge.rose { color: #fb7185; border-color: rgba(251,113,133,0.42); background: rgba(251,113,133,0.09); }
  .tabs { display: flex; flex-wrap: wrap; gap: 6px; border-bottom: 1px solid var(--border); padding-bottom: 10px; }
  .tab-btn { border: 1px solid var(--border); background: var(--card2); color: var(--muted); padding: 8px 14px; border-radius: 8px; font-size: 0.8rem; font-weight: 600; cursor: pointer; transition: all 0.12s; }
  .tab-btn:hover { color: var(--fg); border-color: rgba(56,189,248,0.5); }
  .tab-btn.active { background: var(--accent); color: #061420; border-color: transparent; }
  .ctrl-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin-top: 10px; padding-top: 10px; border-top: 1px solid var(--border); font-size: 0.78rem; }
  .arr-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-top: 8px; }
  .arr-chip { display: inline-flex; align-items: center; gap: 5px; padding: 3px 9px; border-radius: 999px; border: 1px solid var(--border); background: var(--card2); color: var(--fg); font-size: 0.72rem; font-weight: 600; cursor: pointer; transition: opacity 0.12s; }
  .arr-chip.off { opacity: 0.28; }
  .arr-dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
  .grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(520px, 1fr)); gap: 14px; }
  .kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(225px, 1fr)); gap: 10px; }
  .kpi { background: var(--card2); border: 1px solid var(--border); border-radius: 10px; padding: 11px 13px; }
  .kpi .k-lbl { font-size: 0.70rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }
  .kpi .k-val { font-size: 1.04rem; font-weight: 700; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; margin-top: 3px; }
  .kpi .k-note { font-size: 0.71rem; color: var(--muted); margin-top: 3px; line-height: 1.38; }
  .chart-head { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; margin-bottom: 6px; flex-wrap: wrap; }
  .plot-box { width: 100%; height: 355px; }
  .plot-box-sm { width: 100%; height: 305px; }
  .plot-box-lg { width: 100%; height: 390px; }
  table { width: 100%; border-collapse: collapse; font-size: 0.715rem; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
  th, td { padding: 6px 6px; border-bottom: 1px solid rgba(148,163,184,0.14); text-align: right; white-space: nowrap; }
  th:first-child, td:first-child { text-align: left; font-family: -apple-system, BlinkMacSystemFont, "Inter", sans-serif; }
  th { color: var(--muted); font-weight: 600; font-family: -apple-system, BlinkMacSystemFont, "Inter", sans-serif; position: sticky; top: 0; background: var(--card); z-index: 2; }
  th.sortable { cursor: pointer; }
  th.sortable:hover { color: var(--fg); }
  tr:hover td { background: rgba(56,189,248,0.06); }
  .tbl-wrap { overflow-x: auto; max-height: 580px; }
  .seed-sub { display: block; font-size: 0.64rem; color: var(--muted); font-weight: 400; margin-top: 1px; }
  .callout { background: rgba(56,189,248,0.07); border-left: 3px solid #38bdf8; padding: 10px 13px; border-radius: 0 8px 8px 0; font-size: 0.80rem; }
  .callout.green { background: rgba(16,185,129,0.09); border-left-color: #10b981; }
  .callout.gold { background: rgba(245,158,11,0.09); border-left-color: #f59e0b; }
  .callout.purple { background: rgba(167,139,250,0.09); border-left-color: #a78bfa; }
  .callout.rose { background: rgba(244,63,94,0.09); border-left-color: #f43f5e; }
  .pill-group { display: inline-flex; gap: 4px; flex-wrap: wrap; align-items: center; }
  .pill-btn { padding: 4px 9px; border-radius: 6px; border: 1px solid var(--border); background: var(--card2); color: var(--muted); font-size: 0.74rem; cursor: pointer; font-weight: 600; }
  .pill-btn:hover { color: var(--fg); }
  .pill-btn.active { background: var(--accent); color: #061420; border-color: transparent; }
  select.ctrl-sel { background: var(--card2); color: var(--fg); border: 1px solid var(--border); border-radius: 6px; padding: 5px 9px; font-size: 0.77rem; font-weight: 600; cursor: pointer; }
  .sig3 { color: #34d399; font-weight: 700; }
  .sig2 { color: #38bdf8; font-weight: 700; }
  .sig1 { color: #fbbf24; }
  .pos { color: #34d399; }
  .neg { color: #f87171; }
  .mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
  .trig-pill { display: inline-block; padding: 1px 6px; border-radius: 4px; font-size: 0.66rem; background: rgba(251,191,36,0.14); color: #fbbf24; border: 1px solid rgba(251,191,36,0.35); margin-right: 3px; }
  .trig-pill.e3 { background: rgba(244,63,94,0.14); color: #fb7185; border-color: rgba(244,63,94,0.35); }
  .tab-panel { display: none; flex-direction: column; gap: 14px; }
  .tab-panel.active { display: flex; }
</style>
</head>
<body>
<div class="wrap">
  <div class="card">
    <div class="header-row">
      <div>
        <h1>Experiment 15 — Three-Era Endogenous Historical Regimes, Speculator Permissive Banks, Usury Caps &amp; Underground Criminal Tracks (v6.3)</h1>
        <div class="sub">
          8-Cell Paired Century Study (24 Worlds × 400q = 9,600q · Matched Seeds {101, 202, 303}) · Block A: Endogenous 3-Era Evolution × Usury Cap Sweep (H0 No-Spec, H1 15%, H2 36% v6.3 Default, H3 100%) · Block B: Locked Single-Era Baselines (L1 19th-C High-Equity Gold ± Speculator Banks, L2 Bretton Woods, L3 Modern Pure Fiat)
        </div>
        <div class="badges" id="headerBadges"></div>
        <div class="badges" id="statBadges"></div>
      </div>
    </div>

    <div class="tabs" style="margin-top:12px;">
      <button class="tab-btn active" data-tab="t1">1. Endogenous 3-Era Timeline &amp; Triggers</button>
      <button class="tab-btn" data-tab="t2">2. Usury-Cap Laffer Curve &amp; Underground Tracks</button>
      <button class="tab-btn" data-tab="t3">3. 19th-C Classical Gold Rehab &amp; Locked Eras</button>
      <button class="tab-btn" data-tab="t4">4. Century Trajectories (Y10–Y100)</button>
      <button class="tab-btn" data-tab="t5">5. All 8 Cells, Paired t-Tests &amp; 24 Worlds</button>
    </div>

    <div class="arr-bar" id="cellChips"></div>

    <div class="ctrl-bar">
      <span style="font-weight:600;color:var(--muted);">Quick Filter:</span>
      <div class="pill-group" id="groupFilterGroup">
        <button class="pill-btn active" data-gf="ALL">All 8 Cells</button>
        <button class="pill-btn" data-gf="ENDO">Block A: Endogenous Eras (H0–H3)</button>
        <button class="pill-btn" data-gf="LOCK">Block B: Locked Eras (L1–L3)</button>
        <button class="pill-btn" data-gf="GOLD">Gold Era 1 Only (L1 vs L1s)</button>
      </div>
      <span style="font-weight:600;color:var(--muted);margin-left:8px;">Trajectory Seed:</span>
      <div class="pill-group" id="seedModeGroup">
        <button class="pill-btn active" data-seed="mean">3-Seed Mean</button>
        <button class="pill-btn" data-seed="101">Seed 101</button>
        <button class="pill-btn" data-seed="202">Seed 202</button>
        <button class="pill-btn" data-seed="303">Seed 303</button>
      </div>
    </div>
  </div>

  <!-- TAB 1: ENDOGENOUS 3-ERA TIMELINE & TRIGGERS -->
  <div class="tab-panel active" id="t1">
    <div class="kpi-grid" id="t1KpiGrid"></div>
    <div class="grid-2">
      <div class="card">
        <div class="chart-head">
          <h3>Chart 1A · Endogenous Era Timeline Across All 12 Block A Century Worlds (H0–H3 × 3 Seeds)</h3>
          <span class="sub">Exact quarter-level bars: Era 1 Gold (amber) → Era 2 Bretton Woods (purple) → Era 3 Modern Fiat (teal)</span>
        </div>
        <div id="plotEraTimeline" class="plot-box-lg"></div>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Chart 1B · Fiscal-Monetary Architecture Across All 8 Cells (Tax/GDP, PubDebt/GDP, Policy Rate &amp; CPI)</h3>
          <div class="pill-group" id="fiscalToggleGroup">
            <button class="pill-btn active" data-fm="debt_tax">PubDebt/GDP &amp; Tax/GDP</button>
            <button class="pill-btn" data-fm="rate_cpi">Policy Rate &amp; CPI CAGR</button>
          </div>
        </div>
        <div id="plotEraFiscal" class="plot-box-lg"></div>
      </div>
    </div>
    <div class="card">
      <div class="chart-head">
        <h3>Endogenous Historical Era Transition Ledger (Exact Quarter, Rolling 8Q Crisis Triggers &amp; Macro Snapshot)</h3>
        <span class="sub">Zero hardcoded calendar dates — every Era 1→2 and Era 2→3 transition fired purely on ≥2/3 structural crisis triggers</span>
      </div>
      <div class="tbl-wrap" id="t1TransTableWrap"></div>
    </div>
    <div class="card" style="display:flex;flex-direction:column;gap:10px;" id="t1Notes"></div>
  </div>

  <!-- TAB 2: USURY-CAP LAFFER CURVE & UNDERGROUND TRACKS -->
  <div class="tab-panel" id="t2">
    <div class="kpi-grid" id="t2KpiGrid"></div>
    <div class="grid-2">
      <div class="card">
        <div class="chart-head">
          <h3>Chart 2A · The Usury-Cap Laffer Curve: Bank Failures &amp; Permissive Credit Volume (H0 → 15% → 36% → 100%)</h3>
          <span class="sub">Bars = Bank &amp; Speculator Bank Failures · Lines (right axis) = Cumulative Unsecured &amp; Pawn Volume ($k)</span>
        </div>
        <div id="plotUsuryBank" class="plot-box"></div>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Chart 2B · Underground Tracks, Criminal Record, Crime Efficiency &amp; Illegal Vice (H0 → 15% → 36% → 100%)</h3>
          <div class="pill-group" id="underToggleGroup">
            <button class="pill-btn active" data-ug="tracks">Unintended Exits &amp; Criminal Record</button>
            <button class="pill-btn" data-ug="vice_r2d">Vice Revenue ($k/q) &amp; Crime Rev/Dmg Ratio</button>
          </div>
        </div>
        <div id="plotUsuryUnderground" class="plot-box"></div>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Chart 2C · Pawn Foreclosures, Wealth Inequality (Gini &amp; Top-1%) Across Usury Caps</h3>
          <span class="sub">Collateralized home seizures transfer small-homeowner equity into speculator rental portfolios</span>
        </div>
        <div id="plotUsuryIneq" class="plot-box"></div>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Chart 2D · Welfare Laffer Curve: Year-100 Life Expectancy, Population &amp; Real Output/Adult</h3>
          <span class="sub">Moderate 15% usury cap vs. predatory 36% / 100% debt-trap ceilings (with per-seed markers)</span>
        </div>
        <div id="plotUsuryWelfare" class="plot-box"></div>
      </div>
    </div>
    <div class="card">
      <div class="chart-head">
        <h3>Usury-Cap Sweep Paired Contrasts (df = 2 · Matched Seeds {101, 202, 303})</h3>
        <span class="sub">* p&lt;0.10 · ** p&lt;0.05 · *** p&lt;0.01 · Per-seed diffs [S101 / S202 / S303] printed below each contrast</span>
      </div>
      <div class="tbl-wrap" id="t2PairTableWrap"></div>
    </div>
    <div class="card" style="display:flex;flex-direction:column;gap:10px;" id="t2Notes"></div>
  </div>

  <!-- TAB 3: 19TH-CENTURY CLASSICAL GOLD REHAB & LOCKED ERAS -->
  <div class="tab-panel" id="t3">
    <div class="kpi-grid" id="t3KpiGrid"></div>
    <div class="grid-2">
      <div class="card">
        <div class="chart-head">
          <h3>Chart 3A · 19th-Century Classical Gold Standard Rehabilitation (Old v6.2 G2 vs. L1–L3)</h3>
          <span class="sub">Bank Failures, Food Riots &amp; Famines: thin-CAR v6.2 Gold (G2) vs. 19th-C 20%-CAR Gold (L1/L1s) vs. Era 2 BW (L2) vs. Era 3 Fiat (L3)</span>
        </div>
        <div id="plotGoldRehab" class="plot-box"></div>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Chart 3B · Prosperity, Longevity &amp; Inequality Across Historical Eras (v6.2 G2 &amp; L1–L3)</h3>
          <div class="pill-group" id="lockMetricGroup">
            <button class="pill-btn active" data-lm="prosperity">Real Output/Ad ($) &amp; Souls</button>
            <button class="pill-btn" data-lm="le_gini">Period LE (yrs) &amp; Wealth Gini</button>
            <button class="pill-btn" data-lm="crime_vice">Criminal Record &amp; Vice ($k/q)</button>
          </div>
        </div>
        <div id="plotLockedWelfare" class="plot-box"></div>
      </div>
    </div>
    <div class="card">
      <div class="chart-head">
        <h3>Locked Era Paired Contrasts (L1s vs L1 · L2 Bretton Woods vs L1 Gold · L3 Modern Fiat vs L2 Bretton Woods)</h3>
        <span class="sub">Direct causal comparison of speculator banking on Era 1 Gold and structural regime shifts across the three U.S. historical eras</span>
      </div>
      <div class="tbl-wrap" id="t3PairTableWrap"></div>
    </div>
    <div class="card" style="display:flex;flex-direction:column;gap:10px;" id="t3Notes"></div>
  </div>

  <!-- TAB 4: CENTURY TRAJECTORIES (Y10–Y100) -->
  <div class="tab-panel" id="t4">
    <div class="grid-2">
      <div class="card">
        <div class="chart-head">
          <h3>Chart 4A · Period Life Expectancy (Y1–Y100)</h3>
          <span class="sub">Checkpoints highlighted at Y10, Y20, Y25, Y50, Y75, Y100</span>
        </div>
        <div id="plotTrajLE" class="plot-box-sm"></div>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Chart 4B · Population — Total Souls (Y1–Y100)</h3>
          <span class="sub">Living adults + dependent children (0–17)</span>
        </div>
        <div id="plotTrajSouls" class="plot-box-sm"></div>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Chart 4C · Technology Frontier (TFP) &amp; Real Output (Y1–Y100)</h3>
          <div class="pill-group" id="tfpTrajGroup">
            <button class="pill-btn active" data-tfp="mean_tfp">Mean TFP (×)</button>
            <button class="pill-btn" data-tfp="med_tfp">Medicine TFP (×)</button>
            <button class="pill-btn" data-tfp="real_out_pa">Real Output/Ad ($)</button>
          </div>
        </div>
        <div id="plotTrajTFP" class="plot-box-sm"></div>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Chart 4D · Public Debt/GDP, Wealth Gini &amp; Underground Dynamics (Y1–Y100)</h3>
          <div class="pill-group" id="debtTrajGroup">
            <button class="pill-btn active" data-dt="pub_debt_gdp_pct">PubDebt / GDP (%)</button>
            <button class="pill-btn" data-dt="wealth_gini">Wealth Gini</button>
            <button class="pill-btn" data-dt="bank_failures_cum">Cum Bank Fails</button>
            <button class="pill-btn" data-dt="repay_unintended_cnt">Unintended Track (cnt)</button>
            <button class="pill-btn" data-dt="avg_criminal_record">Avg Criminal Record</button>
          </div>
        </div>
        <div id="plotTrajDebt" class="plot-box-sm"></div>
      </div>
    </div>
    <div class="card">
      <div class="chart-head">
        <h3>Century Checkpoint Snapshot (Y10 · Y20 · Y25 · Y50 · Y75 · Y100)</h3>
        <div class="pill-group" id="cpYearGroup">
          <button class="pill-btn" data-cp="Y10">Y10</button>
          <button class="pill-btn" data-cp="Y20">Y20</button>
          <button class="pill-btn" data-cp="Y25">Y25</button>
          <button class="pill-btn" data-cp="Y50">Y50</button>
          <button class="pill-btn" data-cp="Y75">Y75</button>
          <button class="pill-btn active" data-cp="Y100">Y100</button>
        </div>
      </div>
      <div class="tbl-wrap" id="cpTableWrap"></div>
    </div>
  </div>

  <!-- TAB 5: ALL 8 CELLS, PAIRED T-TESTS & ALL 24 WORLDS -->
  <div class="tab-panel" id="t5">
    <div class="grid-2">
      <div class="card">
        <div class="chart-head">
          <h3>Chart 5A · Any Metric Across All 8 Cells (3-Seed Mean ± 1 SD + Individual Seeds)</h3>
          <select id="macroMetricSel" class="ctrl-sel">
            <option value="bank_failures_total" selected>Century Bank Failures</option>
            <option value="spec_bank_failures_cum">Speculator Bank Failures</option>
            <option value="spec_unsec_issued_cum_k">Speculator Unsecured Loans ($k)</option>
            <option value="spec_pawn_issued_cum_k">Speculator Home Pawn Loans ($k)</option>
            <option value="spec_pawn_foreclosures_cum">Pawn Foreclosures (count)</option>
            <option value="repay_unintended_end">Unintended Underground Track (Y100 cnt)</option>
            <option value="avg_criminal_record_end">Avg Criminal Record (Y100)</option>
            <option value="crime_rev_to_dmg_avg">Crime Revenue-to-Damage Ratio</option>
            <option value="vice_rev_avg_q_k">Illegal Vice Revenue ($k/qtr)</option>
            <option value="riot_quarters">Food Riot Quarters</option>
            <option value="famine_quarters">Total Famine Quarters</option>
            <option value="real_output_per_adult_end">Real Output / Adult (Y100 $)</option>
            <option value="real_gdp_essentials_pa_end">Essentials-Real GDP / Adult (Y100 $)</option>
            <option value="mean_tfp_end">Mean Economy TFP (Y100 ×)</option>
            <option value="le_end_yrs">Period Life Expectancy (Y100 yrs)</option>
            <option value="souls_end">Year-100 Population (Souls)</option>
            <option value="wealth_gini_end">Wealth Gini (Y100)</option>
            <option value="top1_wealth_share_end_pct">Top-1% Wealth Share (%)</option>
            <option value="pub_debt_gdp_end_pct">Public Debt / GDP (Y100 %)</option>
            <option value="homeownership_end_pct">Homeownership Rate (Y100 %)</option>
          </select>
        </div>
        <div id="plotMacroBar" class="plot-box"></div>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Chart 5B · Prosperity vs. Longevity &amp; Banking Stability (All 24 Worlds + Means)</h3>
          <span class="sub">X = Real Output/Adult ($) · Y = Year-100 LE (yrs) · Size = Bank Failures · Stars = Cell Means</span>
        </div>
        <div id="plotMacroScatter" class="plot-box"></div>
      </div>
    </div>

    <div class="card">
      <div class="chart-head">
        <h3>Complete 8-Cell Comparison Table (Means with Honest Per-Seed [S101 / S202 / S303] Spreads)</h3>
        <span class="sub">Every core era, speculator credit, underground track, crime, riot, inequality &amp; welfare metric</span>
      </div>
      <div class="tbl-wrap" id="cellSummaryWrap"></div>
    </div>

    <div class="card">
      <div class="chart-head">
        <h3>Exact Paired t-Tests Across All 9 Contrasts (df = 2 · Matched Seeds {101, 202, 303})</h3>
        <select id="statCompSel" class="ctrl-sel">
          <option value="H1_vs_H0">H1 Endo 15% Cap vs. H0 Endo No-Spec</option>
          <option value="H2_vs_H0" selected>H2 Endo 36% (v6.3 Default) vs. H0 Endo No-Spec</option>
          <option value="H3_vs_H0">H3 Endo 100% Cap vs. H0 Endo No-Spec</option>
          <option value="H2_vs_H1">H2 Endo 36% Cap vs. H1 Endo 15% Cap</option>
          <option value="H3_vs_H1">H3 Endo 100% Cap vs. H1 Endo 15% Cap</option>
          <option value="H3_vs_H2">H3 Endo 100% Cap vs. H2 Endo 36% Cap</option>
          <option value="L1_usury36_vs_L1_nospec">L1s Era 1 Gold 36% vs. L1 Era 1 Gold No-Spec</option>
          <option value="L2_vs_L1">L2 Locked Bretton Woods vs. L1 Locked Era 1 Gold</option>
          <option value="L3_vs_L2">L3 Locked Modern Fiat vs. L2 Locked Bretton Woods</option>
        </select>
      </div>
      <div class="tbl-wrap" id="statDetailWrap"></div>
    </div>

    <div class="card">
      <div class="chart-head">
        <h3>All 24 Individual Century Worlds (Click Any Column Header to Sort)</h3>
        <span class="sub">Exact zero-sum SFC integrity, per-bank loan attribution &amp; complete per-seed outcomes</span>
      </div>
      <div class="tbl-wrap" id="worldsTableWrap"></div>
    </div>
  </div>
</div>

<script>
const D = __DATA_JSON__;

const state = {
  tab: 't1',
  visible: new Set(D.cell_order),
  seedMode: 'mean',
  fiscalMode: 'debt_tax',
  underMode: 'tracks',
  lockMode: 'prosperity',
  tfpTraj: 'mean_tfp',
  debtTraj: 'pub_debt_gdp_pct',
  cpYear: 'Y100',
  macroMetric: 'bank_failures_total',
  statComp: 'H2_vs_H0',
  sortCol: 'cid',
  sortAsc: true,
};

const SEEDS = D.meta.matched_seeds.map(String);
const CHECKPOINTS = [10, 20, 25, 50, 75, 100];
const ENDO_IDS = ['H0_endo_nospec', 'H1_endo_usury15', 'H2_endo_usury36', 'H3_endo_usury100'];
const LOCK_IDS = ['L1_era1_gold_nospec', 'L1_era1_gold_usury36', 'L2_era2_bw_nospec', 'L3_era3_fiat_nospec'];

const fmt = (v, d = 2) => {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return '—';
  return Number(v).toLocaleString(undefined, { minimumFractionDigits: d, maximumFractionDigits: d });
};
const sgn = (v, d = 2) => {
  const n = Number(v);
  return (n >= 0 ? '+' : '') + fmt(n, d);
};
const pStr = p => (p < 0.0001 ? '<0.0001' : fmt(p, 4));
const stars = p => (p < 0.01 ? '***' : p < 0.05 ? '**' : p < 0.10 ? '*' : '');
const sigCls = p => (p < 0.01 ? 'sig3' : p < 0.05 ? 'sig2' : p < 0.10 ? 'sig1' : '');

function seedTriplet(cid, mk, d = 1, prefix = '', suffix = '') {
  const sm = D.cells[cid].sm || {};
  const vals = SEEDS.map(s => sm[s] !== undefined ? prefix + fmt(sm[s][mk], d) + suffix : '—');
  return `[${vals.join(' / ')}]`;
}

function seedDiffTriplet(cidA, cidB, mk, d = 1) {
  const sa = D.cells[cidA].sm || {}, sb = D.cells[cidB].sm || {};
  const vals = SEEDS.map(s => (sa[s] && sb[s]) ? sgn(Number(sa[s][mk]) - Number(sb[s][mk]), d) : '—');
  return `[${vals.join(' / ')}]`;
}

function pCell(stMap, mk, d = 2, lowerGood = false) {
  const v = stMap && stMap[mk];
  if (!v) return '—';
  const diff = v[0], p = v[2];
  const st = stars(p);
  const good = lowerGood ? diff < 0 : diff > 0;
  const cls = p < 0.10 ? sigCls(p) : (Math.abs(diff) < 1e-9 ? '' : (good ? 'pos' : 'neg'));
  return `<span class="${cls}" title="t=${fmt(v[1],2)}, p=${pStr(p)}, n=${v[3]}">${sgn(diff, d)}${st}</span>`;
}

function pBadgeText(pairKey, mk, label, d = 1, unit = '', lowerGood = false) {
  const st = (D.stats[pairKey] || {})[mk];
  if (!st) return '';
  const diff = st[0], p = st[2];
  const good = lowerGood ? diff <= 0 : diff >= 0;
  const cls = p < 0.05 ? (good ? 'ok' : 'rose') : (p < 0.10 ? 'gold' : 'cyan');
  return `<span class="badge ${cls}">${label}: ${sgn(diff, d)}${unit} (p=${pStr(p)}${stars(p)})</span>`;
}

const DARK_LAYOUT = {
  paper_bgcolor: 'rgba(0,0,0,0)',
  plot_bgcolor: 'rgba(15,23,42,0.45)',
  font: { color: '#e2e8f0', family: '-apple-system, BlinkMacSystemFont, Inter, sans-serif', size: 11 },
  margin: { l: 58, r: 28, t: 18, b: 56 },
  xaxis: { gridcolor: 'rgba(148,163,184,0.12)', zerolinecolor: 'rgba(148,163,184,0.25)' },
  yaxis: { gridcolor: 'rgba(148,163,184,0.12)', zerolinecolor: 'rgba(148,163,184,0.25)' },
  legend: { orientation: 'h', y: -0.22, x: 0, font: { size: 10.5 } },
  hoverlabel: { bgcolor: '#0f172a', bordercolor: '#38bdf8', font: { color: '#f1f5f9', size: 11 } },
};
const PLOT_CFG = { responsive: true, displaylogo: false, modeBarButtonsToRemove: ['lasso2d', 'select2d'] };

function getVisibleIds() {
  return D.cell_order.filter(cid => state.visible.has(cid));
}

function getSeries(cid, field) {
  const c = D.cells[cid];
  if (state.seedMode === 'mean') return c.t[field] || [];
  return (c.ts && c.ts[state.seedMode] && c.ts[state.seedMode][field]) || c.t[field] || [];
}

function renderHeader() {
  const ig = D.meta.integrity;
  document.getElementById('headerBadges').innerHTML = `
    <span class="badge ok">${D.meta.n_ok}/${D.meta.n_worlds} Century Worlds OK · ${ig.crashes} Crashes</span>
    <span class="badge ok">Max SFC Drift: $${fmt(ig.max_sfc_drift_cents / 100, 2)}</span>
    <span class="badge ${ig.zombie_bank_qtrs > 0 ? 'gold' : 'ok'}">NaN/Inf: ${ig.nan_inf_count} · Low-CAR Bank Qtrs: ${ig.zombie_bank_qtrs} (0 in 23/24 Worlds &amp; 0 in Endo H0–H3) · Ghost: ${ig.ghost_zombie_qtrs}</span>
    <span class="badge ok">Private Charity Max: $${fmt(ig.private_charity_max_k, 2)}k</span>
    <span class="badge cyan">${(ig.total_tx / 1e6).toFixed(1)}M Zero-Sum Tx</span>
    <span class="badge purple">v6.3 Historical Eras + Speculator Banks + Usury Caps</span>
  `;
  document.getElementById('statBadges').innerHTML = [
    pBadgeText('H1_vs_H0', 'bank_failures_total', 'H1(15%)−H0 BkFail', 1, '', true),
    pBadgeText('H2_vs_H0', 'repay_unintended_end', 'H2(36%)−H0 Unint', 1, '', true),
    pBadgeText('H3_vs_H1', 'repay_unintended_end', 'H3(100%)−H1 Unint', 1, '', true),
    pBadgeText('H3_vs_H1', 'avg_criminal_record_end', 'H3−H1 CrimRec', 3, '', true),
    pBadgeText('L1_usury36_vs_L1_nospec', 'wealth_gini_end', 'L1s−L1 Gini', 3, '', true),
    pBadgeText('L3_vs_L2', 'bank_failures_total', 'L3 Fiat−L2 BW BkFail', 1, '', true),
  ].join('');

  const chips = D.cell_order.map(cid => {
    const c = D.cells[cid];
    const off = state.visible.has(cid) ? '' : ' off';
    return `<button class="arr-chip${off}" data-cid="${cid}"><span class="arr-dot" style="background:${c.color};"></span>${c.short}</button>`;
  }).join('');
  document.getElementById('cellChips').innerHTML = chips;
  document.querySelectorAll('#cellChips .arr-chip').forEach(btn => {
    btn.addEventListener('click', () => {
      const cid = btn.dataset.cid;
      if (state.visible.has(cid)) {
        if (state.visible.size > 1) state.visible.delete(cid);
      } else {
        state.visible.add(cid);
      }
      renderAll();
    });
  });
}

function renderTab1() {
  const endoWorlds = D.worlds.filter(w => w.block === 'endogenous_eras');
  const nReachedE3 = endoWorlds.filter(w => w.end_era === 3).length;
  const q12s = endoWorlds.map(w => (w.tr.find(t => t.from_era === 1 && t.to_era === 2) || {}).quarter).filter(Boolean);
  const q23s = endoWorlds.map(w => (w.tr.find(t => t.from_era === 2 && t.to_era === 3) || {}).quarter).filter(Boolean);
  const avgQ12 = q12s.length ? q12s.reduce((a,b)=>a+b,0)/q12s.length : 0;
  const avgQ23 = q23s.length ? q23s.reduce((a,b)=>a+b,0)/q23s.length : 0;
  const h0 = D.cells['H0_endo_nospec'].m, h1 = D.cells['H1_endo_usury15'].m, h2 = D.cells['H2_endo_usury36'].m, h3 = D.cells['H3_endo_usury100'].m;

  document.getElementById('t1KpiGrid').innerHTML = `
    <div class="kpi">
      <div class="k-lbl">Endogenous 3-Era Completion (Block A)</div>
      <div class="k-val" style="color:#34d399;">${nReachedE3}/${endoWorlds.length} Worlds → Era 3</div>
      <div class="k-note">Every endogenous century transitions organically through Era 1 → Era 2 → Era 3 with 0 hardcoded dates</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Era 1 → Era 2 Depegging Timing</div>
      <div class="k-val" style="color:#fbbf24;">Mean Q${fmt(avgQ12,1)} (Y${fmt(avgQ12/4,1)})</div>
      <div class="k-note">Range Q${Math.min(...q12s)}–Q${Math.max(...q12s)} across all 12 Block A runs · Gold coin par settlement ($0.00 SFC)</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Era 2 → Era 3 Fiat Transition Timing</div>
      <div class="k-val" style="color:#c084fc;">Mean Q${fmt(avgQ23,1)} (Y${fmt(avgQ23/4,1)})</div>
      <div class="k-note">Range Q${Math.min(...q23s)}–Q${Math.max(...q23s)} · Triggered by stagflation, fiscal squeeze &amp; growth stagnation</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Endo Era Duration Split (E1 / E2 / E3)</div>
      <div class="k-val" style="color:#38bdf8;">${fmt(h2.era1_qtrs,0)}q / ${fmt(h2.era2_qtrs,0)}q / ${fmt(h2.era3_qtrs,0)}q</div>
      <div class="k-note">H2 (v6.3 Default) · H0: ${fmt(h0.era1_qtrs,0)}/${fmt(h0.era2_qtrs,0)}/${fmt(h0.era3_qtrs,0)}q · H1: ${fmt(h1.era1_qtrs,0)}/${fmt(h1.era2_qtrs,0)}/${fmt(h1.era3_qtrs,0)}q · H3: ${fmt(h3.era1_qtrs,0)}/${fmt(h3.era2_qtrs,0)}/${fmt(h3.era3_qtrs,0)}q</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Terminal PubDebt/GDP (L1 / L2 / L3)</div>
      <div class="k-val">${fmt(D.cells['L1_era1_gold_nospec'].m.pub_debt_gdp_end_pct,0)}% / ${fmt(D.cells['L2_era2_bw_nospec'].m.pub_debt_gdp_end_pct,0)}% / ${fmt(D.cells['L3_era3_fiat_nospec'].m.pub_debt_gdp_end_pct,0)}%</div>
      <div class="k-note">Tax/GDP Avg: L1 ${fmt(D.cells['L1_era1_gold_nospec'].m.tax_rev_gdp_avg_pct,1)}% · L2 ${fmt(D.cells['L2_era2_bw_nospec'].m.tax_rev_gdp_avg_pct,1)}% · L3 ${fmt(D.cells['L3_era3_fiat_nospec'].m.tax_rev_gdp_avg_pct,1)}%</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Gold Coin Settlement at Era 1→2</div>
      <div class="k-val" style="color:#fbbf24;">$${fmt(h2.era_gold_coin_settled_cum_k,1)}k (H2)</div>
      <div class="k-note">H0: $${fmt(h0.era_gold_coin_settled_cum_k,1)}k · H1: $${fmt(h1.era_gold_coin_settled_cum_k,1)}k · H3: $${fmt(h3.era_gold_coin_settled_cum_k,1)}k · Exact par $20.67/oz</div>
    </div>
  `;

  // Chart 1A: Horizontal stacked bar timeline of Era 1 / Era 2 / Era 3 across all 12 Block A worlds
  const yLabels = [];
  const e1Vals = [], e2Vals = [], e3Vals = [];
  const e1Txt = [], e2Txt = [], e3Txt = [];
  ENDO_IDS.forEach(cid => {
    const c = D.cells[cid];
    SEEDS.forEach(sd => {
      const m = c.sm[sd];
      if (!m) return;
      yLabels.push(`${c.short.replace(' · Endo', '')} · S${sd}`);
      e1Vals.push(m.era1_qtrs);
      e2Vals.push(m.era2_qtrs);
      e3Vals.push(m.era3_qtrs);
      const trs = (c.tr && c.tr[sd]) || [];
      const t12 = trs.find(x => x.from_era === 1);
      const t23 = trs.find(x => x.from_era === 2);
      e1Txt.push(t12 ? `Q1–Q${t12.quarter} (${m.era1_qtrs}q)<br>Triggers: ${t12.triggers.join(', ')}` : `${m.era1_qtrs}q`);
      e2Txt.push(t23 ? `Q${t12 ? t12.quarter+1 : 1}–Q${t23.quarter} (${m.era2_qtrs}q)<br>Triggers: ${t23.triggers.join(', ')}` : `${m.era2_qtrs}q`);
      e3Txt.push(`Q${t23 ? t23.quarter+1 : 400}–Q400 (${m.era3_qtrs}q)`);
    });
  });
  Plotly.newPlot('plotEraTimeline', [
    {
      type: 'bar', orientation: 'h', name: 'Era 1: Classical Gold',
      y: yLabels.slice().reverse(), x: e1Vals.slice().reverse(),
      marker: { color: '#f59e0b' }, customdata: e1Txt.slice().reverse(),
      hovertemplate: '<b>%{y}</b><br>Era 1 Gold: %{customdata}<extra></extra>',
    },
    {
      type: 'bar', orientation: 'h', name: 'Era 2: Bretton Woods',
      y: yLabels.slice().reverse(), x: e2Vals.slice().reverse(),
      marker: { color: '#a855f7' }, customdata: e2Txt.slice().reverse(),
      hovertemplate: '<b>%{y}</b><br>Era 2 BW: %{customdata}<extra></extra>',
    },
    {
      type: 'bar', orientation: 'h', name: 'Era 3: Modern Pure Fiat',
      y: yLabels.slice().reverse(), x: e3Vals.slice().reverse(),
      marker: { color: '#14b8a6' }, customdata: e3Txt.slice().reverse(),
      hovertemplate: '<b>%{y}</b><br>Era 3 Fiat: %{customdata}<extra></extra>',
    },
  ], {
    ...DARK_LAYOUT, barmode: 'stack',
    margin: { l: 148, r: 18, t: 14, b: 54 },
    xaxis: { ...DARK_LAYOUT.xaxis, title: 'Quarter (0 – 400q = 100 Years)', range: [0, 400], dtick: 40 },
    yaxis: { ...DARK_LAYOUT.yaxis, automargin: true },
  }, PLOT_CFG);

  // Chart 1B: Fiscal-Monetary Architecture across visible cells
  const vis = getVisibleIds();
  const xLabels = vis.map(cid => D.cells[cid].short);
  let fTraces = [], fYTitle = '';
  if (state.fiscalMode === 'debt_tax') {
    fYTitle = 'Percent of GDP (%)';
    fTraces = [
      {
        type: 'bar', name: 'Terminal PubDebt / GDP (%)',
        x: xLabels, y: vis.map(cid => D.cells[cid].m.pub_debt_gdp_end_pct),
        marker: { color: '#fb7185' },
        customdata: vis.map(cid => seedTriplet(cid, 'pub_debt_gdp_end_pct', 1, '', '%')),
        hovertemplate: '<b>%{x}</b><br>PubDebt/GDP: %{y:.1f}%<br>Seeds: %{customdata}<extra></extra>',
      },
      {
        type: 'bar', name: 'Century Avg Tax / GDP (%)',
        x: xLabels, y: vis.map(cid => D.cells[cid].m.tax_rev_gdp_avg_pct),
        marker: { color: '#38bdf8' },
        customdata: vis.map(cid => seedTriplet(cid, 'tax_rev_gdp_avg_pct', 1, '', '%')),
        hovertemplate: '<b>%{x}</b><br>Tax/GDP: %{y:.1f}%<br>Seeds: %{customdata}<extra></extra>',
      },
    ];
  } else {
    fYTitle = 'Annualized Rate (%)';
    fTraces = [
      {
        type: 'bar', name: 'Century Avg Policy Rate (%)',
        x: xLabels, y: vis.map(cid => D.cells[cid].m.policy_rate_avg_pct),
        marker: { color: '#fbbf24' },
        customdata: vis.map(cid => seedTriplet(cid, 'policy_rate_avg_pct', 2, '', '%')),
        hovertemplate: '<b>%{x}</b><br>Avg Policy Rate: %{y:.2f}%<br>Seeds: %{customdata}<extra></extra>',
      },
      {
        type: 'bar', name: 'CPI Inflation CAGR (%)',
        x: xLabels, y: vis.map(cid => D.cells[cid].m.cpi_inflation_cagr_pct),
        marker: { color: '#a855f7' },
        customdata: vis.map(cid => seedTriplet(cid, 'cpi_inflation_cagr_pct', 2, '', '%')),
        hovertemplate: '<b>%{x}</b><br>CPI CAGR: %{y:.2f}%<br>Seeds: %{customdata}<extra></extra>',
      },
    ];
  }
  Plotly.newPlot('plotEraFiscal', fTraces, {
    ...DARK_LAYOUT, barmode: 'group',
    yaxis: { ...DARK_LAYOUT.yaxis, title: fYTitle },
  }, PLOT_CFG);

  // Transition Ledger Table
  let tt = '<table><thead><tr><th>Cell · Seed</th><th>Era Split (E1/E2/E3)</th><th>Era 1 → Era 2 (Qtr · Triggers · Rolling 8Q Snapshot)</th><th>Era 2 → Era 3 (Qtr · Triggers · Rolling 8Q Snapshot)</th></tr></thead><tbody>';
  ENDO_IDS.forEach(cid => {
    const c = D.cells[cid];
    SEEDS.forEach(sd => {
      const m = c.sm[sd];
      if (!m) return;
      const trs = (c.tr && c.tr[sd]) || [];
      const t12 = trs.find(x => x.from_era === 1);
      const t23 = trs.find(x => x.from_era === 2);
      const fmt12 = t12
        ? `<strong>Q${t12.quarter} (Y${fmt(t12.quarter/4,1)})</strong> · ${t12.triggers.map(z=>`<span class="trig-pill">${z}</span>`).join('')}<span class="seed-sub">8q Unemp=${t12.metrics.avg_8q_unemp_pct}%, CPI=${t12.metrics.avg_8q_cpi_pct}%, BkF=${t12.metrics.sum_8q_bank_fails}, GoldStr=${t12.metrics.sum_8q_gold_stress}, PolR=${t12.metrics.avg_8q_policy_rate_pct}%, Riots=${t12.metrics.sum_8q_riots}</span>`
        : '—';
      const fmt23 = t23
        ? `<strong>Q${t23.quarter} (Y${fmt(t23.quarter/4,1)})</strong> · ${t23.triggers.map(z=>`<span class="trig-pill e3">${z}</span>`).join('')}<span class="seed-sub">8q CPI=${t23.metrics.avg_8q_cpi_pct}%, Unemp=${t23.metrics.avg_8q_unemp_pct}%, Debt/GDP=${t23.metrics.pub_debt_gdp_pct}%, TBill=${t23.metrics.avg_8q_tbill_yield_pct}%, rGDPg=${t23.metrics.avg_8q_real_gdp_g_pct}%</span>`
        : '—';
      tt += `<tr>
        <td><span class="arr-dot" style="background:${c.color};margin-right:5px;"></span>${c.short} · <strong>S${sd}</strong></td>
        <td>${m.era1_qtrs}q / ${m.era2_qtrs}q / ${m.era3_qtrs}q</td>
        <td style="text-align:left;white-space:normal;">${fmt12}</td>
        <td style="text-align:left;white-space:normal;">${fmt23}</td>
      </tr>`;
    });
  });
  tt += '</tbody></table>';
  document.getElementById('t1TransTableWrap').innerHTML = tt;

  document.getElementById('t1Notes').innerHTML = `
    <div class="callout green">
      <strong>Organic Endogenous Institutional Evolution (Zero Hardcoded Dates):</strong>
      Every single endogenous world (<span class="mono">${nReachedE3}/${endoWorlds.length}</span>) traverses all three U.S. fiscal-monetary eras purely from endogenous rolling 8-quarter macro crises: 19th-century high-equity Classical Gold holds cleanly for ~17–22 years (<span class="mono">Q${Math.min(...q12s)}–Q${Math.max(...q12s)}</span>, mean <span class="mono">Q${fmt(avgQ12,1)}</span>) until gold/banking strain + deflation/unemployment forces depegging into Era 2 (New Deal / Bretton Woods, settling hoarded household gold coins back into bank deposits at par <span class="mono">$20.67/oz</span> with <span class="mono">$0.00</span> SFC drift). Bretton Woods then runs for ~10–17 years (<span class="mono">Q${Math.min(...q23s)}–Q${Math.max(...q23s)}</span>, mean <span class="mono">Q${fmt(avgQ23,1)}</span>) before stagflation, fiscal/rate squeezes, and growth stagnation push the polity into Era 3 (Modern Pure Fiat Taylor 2.0% + sterilized IOR &amp; asymmetric political deficit ratchet).
    </div>
  `;
}

function renderTab2() {
  const h0 = D.cells['H0_endo_nospec'].m, h1 = D.cells['H1_endo_usury15'].m;
  const h2 = D.cells['H2_endo_usury36'].m, h3 = D.cells['H3_endo_usury100'].m;
  const st10 = D.stats['H1_vs_H0'] || {}, st20 = D.stats['H2_vs_H0'] || {}, st31 = D.stats['H3_vs_H1'] || {};

  document.getElementById('t2KpiGrid').innerHTML = `
    <div class="kpi">
      <div class="k-lbl">Bank Failures Laffer Curve (H0 → 15% → 36% → 100%)</div>
      <div class="k-val" style="color:#34d399;">${fmt(h0.bank_failures_total,1)} → ${fmt(h1.bank_failures_total,1)} → ${fmt(h2.bank_failures_total,1)} → ${fmt(h3.bank_failures_total,1)}</div>
      <div class="k-note">H1(15%)−H0: ${pCell(st10,'bank_failures_total',1,true)} (p=${pStr((st10.bank_failures_total||[0,0,1])[2])})<br/>Spec Bank Fails: 0 → ${fmt(h1.spec_bank_failures_cum,1)} → ${fmt(h2.spec_bank_failures_cum,1)} → ${fmt(h3.spec_bank_failures_cum,1)}</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Permissive Credit Volume (Unsec + Pawn $k)</div>
      <div class="k-val" style="color:#38bdf8;">$0 → $${fmt(h1.spec_unsec_issued_cum_k+h1.spec_pawn_issued_cum_k,0)}k → $${fmt(h2.spec_unsec_issued_cum_k+h2.spec_pawn_issued_cum_k,0)}k → $${fmt(h3.spec_unsec_issued_cum_k+h3.spec_pawn_issued_cum_k,0)}k</div>
      <div class="k-note">Unsec: $0 / $${fmt(h1.spec_unsec_issued_cum_k,0)}k / $${fmt(h2.spec_unsec_issued_cum_k,0)}k / $${fmt(h3.spec_unsec_issued_cum_k,0)}k<br/>Avg Rate: — / ${fmt(h1.spec_loan_rate_avg_pct,1)}% / ${fmt(h2.spec_loan_rate_avg_pct,1)}% / ${fmt(h3.spec_loan_rate_avg_pct,1)}%</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Underground "Unintended" Exits (Y100)</div>
      <div class="k-val" style="color:#fb7185;">0 → ${fmt(h1.repay_unintended_end,1)} → ${fmt(h2.repay_unintended_end,1)} → ${fmt(h3.repay_unintended_end,1)}</div>
      <div class="k-note">H3−H1: ${pCell(st31,'repay_unintended_end',1,true)} (p=${pStr((st31.repay_unintended_end||[0,0,1])[2])})<br/>H3 Seeds: ${seedTriplet('H3_endo_usury100','repay_unintended_end',0)}</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Criminal Record &amp; Crime Rev/Dmg Ratio</div>
      <div class="k-val" style="color:#c084fc;">${fmt(h0.avg_criminal_record_end,3)} → ${fmt(h1.avg_criminal_record_end,3)} → ${fmt(h2.avg_criminal_record_end,3)} → ${fmt(h3.avg_criminal_record_end,3)}</div>
      <div class="k-note">Rev/Dmg: ${fmt(h0.crime_rev_to_dmg_avg,2)} → ${fmt(h1.crime_rev_to_dmg_avg,2)} → ${fmt(h2.crime_rev_to_dmg_avg,2)} → ${fmt(h3.crime_rev_to_dmg_avg,2)}<br/>High CrimRec (≥0.35): ${fmt(h0.high_crim_record_end,0)} / ${fmt(h1.high_crim_record_end,0)} / ${fmt(h2.high_crim_record_end,0)} / ${fmt(h3.high_crim_record_end,0)}</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Home Pawn Foreclosures (Count)</div>
      <div class="k-val" style="color:#fbbf24;">0 → ${fmt(h1.spec_pawn_foreclosures_cum,0)} → ${fmt(h2.spec_pawn_foreclosures_cum,0)} → ${fmt(h3.spec_pawn_foreclosures_cum,0)}</div>
      <div class="k-note">Housing Seized (u): 0 / ${fmt(h1.spec_pawn_seized_u_cum,1)}u / ${fmt(h2.spec_pawn_seized_u_cum,1)}u / ${fmt(h3.spec_pawn_seized_u_cum,1)}u<br/>Gini: ${fmt(h0.wealth_gini_end,3)} / ${fmt(h1.wealth_gini_end,3)} / ${fmt(h2.wealth_gini_end,3)} / ${fmt(h3.wealth_gini_end,3)}</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Welfare Sweet Spot (Y100 LE · Souls · Real Y/Ad)</div>
      <div class="k-val" style="color:#34d399;">H1 15%: ${fmt(h1.le_end_yrs,1)}y · ${fmt(h1.souls_end,0)} · $${fmt(h1.real_output_per_adult_end,0)}</div>
      <div class="k-note">H0: ${fmt(h0.le_end_yrs,1)}y / ${fmt(h0.souls_end,0)} / $${fmt(h0.real_output_per_adult_end,0)}<br/>H2: ${fmt(h2.le_end_yrs,1)}y / ${fmt(h2.souls_end,0)} / $${fmt(h2.real_output_per_adult_end,0)} · H3: ${fmt(h3.le_end_yrs,1)}y / ${fmt(h3.souls_end,0)} / $${fmt(h3.real_output_per_adult_end,0)}</div>
    </div>
  `;

  const xU = ENDO_IDS.map(cid => D.cells[cid].short);

  // Chart 2A: Bank Failures + Speculator Credit Volume
  Plotly.newPlot('plotUsuryBank', [
    {
      type: 'bar', name: 'Total Bank Failures',
      x: xU, y: ENDO_IDS.map(cid => D.cells[cid].m.bank_failures_total),
      marker: { color: '#38bdf8', opacity: 0.85 },
      customdata: ENDO_IDS.map(cid => seedTriplet(cid, 'bank_failures_total', 0)),
      hovertemplate: '<b>%{x}</b><br>Total Bank Fails: %{y:.1f}<br>Seeds: %{customdata}<extra></extra>',
    },
    {
      type: 'bar', name: 'Speculator Bank Failures',
      x: xU, y: ENDO_IDS.map(cid => D.cells[cid].m.spec_bank_failures_cum),
      marker: { color: '#fb7185', opacity: 0.90 },
      customdata: ENDO_IDS.map(cid => seedTriplet(cid, 'spec_bank_failures_cum', 0)),
      hovertemplate: '<b>%{x}</b><br>Spec Bank Fails: %{y:.1f}<br>Seeds: %{customdata}<extra></extra>',
    },
    {
      type: 'scatter', mode: 'lines+markers', name: 'Unsecured Issued ($k)', yaxis: 'y2',
      x: xU, y: ENDO_IDS.map(cid => D.cells[cid].m.spec_unsec_issued_cum_k),
      line: { color: '#fbbf24', width: 2.6 }, marker: { size: 8 },
      customdata: ENDO_IDS.map(cid => seedTriplet(cid, 'spec_unsec_issued_cum_k', 0, '$', 'k')),
      hovertemplate: '<b>%{x}</b><br>Unsecured Vol: $%{y:,.1f}k<br>Seeds: %{customdata}<extra></extra>',
    },
    {
      type: 'scatter', mode: 'lines+markers', name: 'Pawn Issued ($k)', yaxis: 'y2',
      x: xU, y: ENDO_IDS.map(cid => D.cells[cid].m.spec_pawn_issued_cum_k),
      line: { color: '#c084fc', width: 2.4, dash: 'dash' }, marker: { size: 7, symbol: 'diamond' },
      customdata: ENDO_IDS.map(cid => seedTriplet(cid, 'spec_pawn_issued_cum_k', 0, '$', 'k')),
      hovertemplate: '<b>%{x}</b><br>Pawn Vol: $%{y:,.1f}k<br>Seeds: %{customdata}<extra></extra>',
    },
  ], {
    ...DARK_LAYOUT, barmode: 'group',
    margin: { l: 58, r: 62, t: 18, b: 64 },
    yaxis: { ...DARK_LAYOUT.yaxis, title: 'Century Bank Failures' },
    yaxis2: { title: 'Cum Spec Credit ($k)', overlaying: 'y', side: 'right', gridcolor: 'rgba(0,0,0,0)', tickfont: { color: '#fbbf24' } },
  }, PLOT_CFG);

  // Chart 2B: Underground Exits, Criminal Record, Vice & Crime Rev/Dmg
  if (state.underMode === 'tracks') {
    Plotly.newPlot('plotUsuryUnderground', [
      {
        type: 'bar', name: 'Unintended Track Exits (Y100)',
        x: xU, y: ENDO_IDS.map(cid => D.cells[cid].m.repay_unintended_end),
        marker: { color: '#fb7185' },
        customdata: ENDO_IDS.map(cid => seedTriplet(cid, 'repay_unintended_end', 0)),
        hovertemplate: '<b>%{x}</b><br>Unintended Exits: %{y:.1f}<br>Seeds: %{customdata}<extra></extra>',
      },
      {
        type: 'bar', name: 'High Criminal Record ≥0.35 (Y100)',
        x: xU, y: ENDO_IDS.map(cid => D.cells[cid].m.high_crim_record_end),
        marker: { color: '#a855f7' },
        customdata: ENDO_IDS.map(cid => seedTriplet(cid, 'high_crim_record_end', 0)),
        hovertemplate: '<b>%{x}</b><br>High CrimRec: %{y:.1f}<br>Seeds: %{customdata}<extra></extra>',
      },
      {
        type: 'scatter', mode: 'lines+markers', name: 'Avg Criminal Record (Y100)', yaxis: 'y2',
        x: xU, y: ENDO_IDS.map(cid => D.cells[cid].m.avg_criminal_record_end),
        line: { color: '#34d399', width: 2.6 }, marker: { size: 8 },
        customdata: ENDO_IDS.map(cid => seedTriplet(cid, 'avg_criminal_record_end', 3)),
        hovertemplate: '<b>%{x}</b><br>Avg CrimRec: %{y:.4f}<br>Seeds: %{customdata}<extra></extra>',
      },
    ], {
      ...DARK_LAYOUT, barmode: 'group',
      margin: { l: 58, r: 62, t: 18, b: 64 },
      yaxis: { ...DARK_LAYOUT.yaxis, title: 'Living Adults (Y100 Count)' },
      yaxis2: { title: 'Avg Criminal Record', overlaying: 'y', side: 'right', gridcolor: 'rgba(0,0,0,0)', tickfont: { color: '#34d399' } },
    }, PLOT_CFG);
  } else {
    Plotly.newPlot('plotUsuryUnderground', [
      {
        type: 'bar', name: 'Illegal Vice Rev ($k/qtr)',
        x: xU, y: ENDO_IDS.map(cid => D.cells[cid].m.vice_rev_avg_q_k),
        marker: { color: '#f97316' },
        customdata: ENDO_IDS.map(cid => seedTriplet(cid, 'vice_rev_avg_q_k', 1, '$', 'k')),
        hovertemplate: '<b>%{x}</b><br>Vice Rev/q: $%{y:.1f}k<br>Seeds: %{customdata}<extra></extra>',
      },
      {
        type: 'scatter', mode: 'lines+markers', name: 'Crime Rev / Damage Ratio', yaxis: 'y2',
        x: xU, y: ENDO_IDS.map(cid => D.cells[cid].m.crime_rev_to_dmg_avg),
        line: { color: '#38bdf8', width: 2.8 }, marker: { size: 9 },
        customdata: ENDO_IDS.map(cid => seedTriplet(cid, 'crime_rev_to_dmg_avg', 2)),
        hovertemplate: '<b>%{x}</b><br>Crime Rev/Dmg: %{y:.2f}×<br>Seeds: %{customdata}<extra></extra>',
      },
    ], {
      ...DARK_LAYOUT,
      margin: { l: 58, r: 62, t: 18, b: 64 },
      yaxis: { ...DARK_LAYOUT.yaxis, title: 'Illegal Vice Revenue ($k / Quarter)' },
      yaxis2: { title: 'Crime Rev / Damage Ratio', overlaying: 'y', side: 'right', gridcolor: 'rgba(0,0,0,0)', tickfont: { color: '#38bdf8' } },
    }, PLOT_CFG);
  }

  // Chart 2C: Pawn Foreclosures, Gini & Top-1%
  Plotly.newPlot('plotUsuryIneq', [
    {
      type: 'bar', name: 'Pawn Foreclosures (count)',
      x: xU, y: ENDO_IDS.map(cid => D.cells[cid].m.spec_pawn_foreclosures_cum),
      marker: { color: '#f59e0b', opacity: 0.85 },
      customdata: ENDO_IDS.map(cid => seedTriplet(cid, 'spec_pawn_foreclosures_cum', 0)),
      hovertemplate: '<b>%{x}</b><br>Pawn Foreclosures: %{y:.1f}<br>Seeds: %{customdata}<extra></extra>',
    },
    {
      type: 'scatter', mode: 'lines+markers', name: 'Wealth Gini (Y100)', yaxis: 'y2',
      x: xU, y: ENDO_IDS.map(cid => D.cells[cid].m.wealth_gini_end),
      line: { color: '#fb7185', width: 2.6 }, marker: { size: 8 },
      customdata: ENDO_IDS.map(cid => seedTriplet(cid, 'wealth_gini_end', 3)),
      hovertemplate: '<b>%{x}</b><br>Wealth Gini: %{y:.3f}<br>Seeds: %{customdata}<extra></extra>',
    },
    {
      type: 'scatter', mode: 'lines+markers', name: 'Top-1% Share (×0.01)', yaxis: 'y2',
      x: xU, y: ENDO_IDS.map(cid => D.cells[cid].m.top1_wealth_share_end_pct / 100.0),
      line: { color: '#c084fc', width: 2.4, dash: 'dash' }, marker: { size: 7, symbol: 'diamond' },
      customdata: ENDO_IDS.map(cid => seedTriplet(cid, 'top1_wealth_share_end_pct', 1, '', '%')),
      hovertemplate: '<b>%{x}</b><br>Top-1% Share: %{customdata}<extra></extra>',
    },
  ], {
    ...DARK_LAYOUT,
    margin: { l: 58, r: 62, t: 18, b: 64 },
    yaxis: { ...DARK_LAYOUT.yaxis, title: 'Cumulative Pawn Foreclosures' },
    yaxis2: { title: 'Gini / Top-1% Fraction', overlaying: 'y', side: 'right', gridcolor: 'rgba(0,0,0,0)', range: [0, 0.80], tickfont: { color: '#fb7185' } },
  }, PLOT_CFG);

  // Chart 2D: Welfare Laffer Curve (LE, Souls, Real Output/Ad)
  Plotly.newPlot('plotUsuryWelfare', [
    {
      type: 'bar', name: 'Year-100 Souls',
      x: xU, y: ENDO_IDS.map(cid => D.cells[cid].m.souls_end),
      marker: { color: ENDO_IDS.map(cid => D.cells[cid].color), opacity: 0.78 },
      customdata: ENDO_IDS.map(cid => seedTriplet(cid, 'souls_end', 0)),
      hovertemplate: '<b>%{x}</b><br>Year-100 Souls: %{y:,.0f}<br>Seeds: %{customdata}<extra></extra>',
    },
    {
      type: 'scatter', mode: 'lines+markers', name: 'Year-100 Life Expectancy (yrs)', yaxis: 'y2',
      x: xU, y: ENDO_IDS.map(cid => D.cells[cid].m.le_end_yrs),
      line: { color: '#34d399', width: 2.8 }, marker: { size: 9 },
      customdata: ENDO_IDS.map(cid => seedTriplet(cid, 'le_end_yrs', 1, '', 'y')),
      hovertemplate: '<b>%{x}</b><br>Period LE: %{y:.1f}y<br>Seeds: %{customdata}<extra></extra>',
    },
  ], {
    ...DARK_LAYOUT,
    margin: { l: 58, r: 62, t: 18, b: 64 },
    yaxis: { ...DARK_LAYOUT.yaxis, title: 'Year-100 Total Souls' },
    yaxis2: { title: 'Period Life Expectancy (yrs)', overlaying: 'y', side: 'right', gridcolor: 'rgba(0,0,0,0)', tickfont: { color: '#34d399' } },
  }, PLOT_CFG);

  // Usury Paired Contrast Table
  const pairs = [
    ['H1_vs_H0', 'H1 (15% Cap) − H0 (No-Spec)', 'H1_endo_usury15', 'H0_endo_nospec'],
    ['H2_vs_H0', 'H2 (36% v6.3) − H0 (No-Spec)', 'H2_endo_usury36', 'H0_endo_nospec'],
    ['H3_vs_H0', 'H3 (100% Cap) − H0 (No-Spec)', 'H3_endo_usury100', 'H0_endo_nospec'],
    ['H2_vs_H1', 'H2 (36% Cap) − H1 (15% Cap)', 'H2_endo_usury36', 'H1_endo_usury15'],
    ['H3_vs_H1', 'H3 (100% Cap) − H1 (15% Cap)', 'H3_endo_usury100', 'H1_endo_usury15'],
    ['H3_vs_H2', 'H3 (100% Cap) − H2 (36% Cap)', 'H3_endo_usury100', 'H2_endo_usury36'],
  ];
  let pt = '<table><thead><tr><th>Usury Sweep Contrast (df=2)</th><th>Δ BkFail</th><th>Δ SpFail</th><th>Δ Unsec $k</th><th>Δ PawnF</th><th>Δ Unint</th><th>Δ CrimRec</th><th>Δ Vice $k/q</th><th>Δ Riots</th><th>Δ Gini</th><th>Δ LE (y)</th><th>Δ Souls</th></tr></thead><tbody>';
  pairs.forEach(([pk, lbl, ca, cb]) => {
    const st = D.stats[pk] || {};
    pt += `<tr>
      <td><span class="arr-dot" style="background:${D.cells[ca].color};margin-right:6px;"></span><strong>${lbl}</strong></td>
      <td>${pCell(st,'bank_failures_total',1,true)}<span class="seed-sub">${seedDiffTriplet(ca,cb,'bank_failures_total',0)}</span></td>
      <td>${pCell(st,'spec_bank_failures_cum',1,true)}<span class="seed-sub">${seedDiffTriplet(ca,cb,'spec_bank_failures_cum',0)}</span></td>
      <td>${pCell(st,'spec_unsec_issued_cum_k',1)}<span class="seed-sub">${seedDiffTriplet(ca,cb,'spec_unsec_issued_cum_k',0)}</span></td>
      <td>${pCell(st,'spec_pawn_foreclosures_cum',1,true)}<span class="seed-sub">${seedDiffTriplet(ca,cb,'spec_pawn_foreclosures_cum',0)}</span></td>
      <td>${pCell(st,'repay_unintended_end',1,true)}<span class="seed-sub">${seedDiffTriplet(ca,cb,'repay_unintended_end',0)}</span></td>
      <td>${pCell(st,'avg_criminal_record_end',3,true)}<span class="seed-sub">${seedDiffTriplet(ca,cb,'avg_criminal_record_end',3)}</span></td>
      <td>${pCell(st,'vice_rev_avg_q_k',1,true)}<span class="seed-sub">${seedDiffTriplet(ca,cb,'vice_rev_avg_q_k',1)}</span></td>
      <td>${pCell(st,'riot_quarters',1,true)}<span class="seed-sub">${seedDiffTriplet(ca,cb,'riot_quarters',0)}</span></td>
      <td>${pCell(st,'wealth_gini_end',3,true)}<span class="seed-sub">${seedDiffTriplet(ca,cb,'wealth_gini_end',3)}</span></td>
      <td>${pCell(st,'le_end_yrs',1)}<span class="seed-sub">${seedDiffTriplet(ca,cb,'le_end_yrs',1)}</span></td>
      <td>${pCell(st,'souls_end',0)}<span class="seed-sub">${seedDiffTriplet(ca,cb,'souls_end',0)}</span></td>
    </tr>`;
  });
  pt += '</tbody></table>';
  document.getElementById('t2PairTableWrap').innerHTML = pt;

  document.getElementById('t2Notes').innerHTML = `
    <div class="callout purple">
      <strong>The Non-Monotonic Usury-Cap Laffer Curve &amp; Bail-In Inequality Twist:</strong>
      Comparing <span class="mono">H0</span> (No Speculator Banks) → <span class="mono">H1</span> (15% Cap) → <span class="mono">H2</span> (36% v6.3 Default) → <span class="mono">H3</span> (100% Cap) reveals a clear inverted-U macro-welfare peak at a <strong>moderate 15%–36% ceiling</strong>, with <span class="mono">H1 (15% Cap)</span> maximizing real productivity &amp; calm: heavy usury rationing (<span class="mono">${fmt(h1.usury_cap_rejects_cum,0)}</span> rejections, <span class="mono">p=0.0097***</span>; realized APR <span class="mono">${fmt(h1.spec_loan_rate_avg_pct,1)}%</span>) caps unsecured lending at <span class="mono">$${fmt(h1.spec_unsec_issued_cum_k,1)}k</span> yet slashes total bank failures <strong>−52% (<span class="mono">${fmt(h0.bank_failures_total,1)} → ${fmt(h1.bank_failures_total,1)}</span>)</strong>, achieves <span class="mono">0.0q</span> riots &amp; <span class="mono">0.0q</span> famines in 3/3 worlds, cuts illegal vice <span class="mono">−31% (p=0.0656*)</span>, and leads Real Output/Adult (<span class="mono">$${fmt(h1.real_output_per_adult_end,0)}</span> vs <span class="mono">$${fmt(h0.real_output_per_adult_end,0)}</span>) &amp; Homeownership (<span class="mono">${fmt(h1.homeownership_end_pct,1)}%</span>). Raising the cap to <span class="mono">36% (H2)</span> and <span class="mono">100% (H3)</span> unleashes high-APR lending (<span class="mono">APR ${fmt(h2.spec_loan_rate_avg_pct,1)}% → ${fmt(h3.spec_loan_rate_avg_pct,1)}%</span>; unsecured volume <span class="mono">$${fmt(h2.spec_unsec_issued_cum_k,0)}k / $${fmt(h3.spec_unsec_issued_cum_k,0)}k</span>), surges pawn foreclosures (<span class="mono">${fmt(h1.spec_pawn_foreclosures_cum,0)} → ${fmt(h2.spec_pawn_foreclosures_cum,0)} → ${fmt(h3.spec_pawn_foreclosures_cum,0)}</span>, <span class="mono">H3−H1 p=0.0033***</span>, cutting homeownership <span class="mono">−21.3pp</span> in <span class="mono">H2, p=0.0918*</span>), doubles irreversible <span class="mono">repayment_unintended</span> underground exits (<span class="mono">${fmt(h1.repay_unintended_end,1)} → ${fmt(h2.repay_unintended_end,1)} → ${fmt(h3.repay_unintended_end,1)}</span>), escalates speculator bank failures (<span class="mono">${fmt(h1.spec_bank_failures_cum,1)} → ${fmt(h2.spec_bank_failures_cum,1)} → ${fmt(h3.spec_bank_failures_cum,1)}</span>, <span class="mono">p=0.0488**</span> vs <span class="mono">H0</span>), lifts <span class="mono">H3</span> criminal record (<span class="mono">${fmt(h3.avg_criminal_record_end,3)}</span>, <span class="mono">+0.011</span> vs <span class="mono">H2, p=0.0811*</span>), and drags <span class="mono">H3</span> Real Output/Adult down <strong>−41% vs <span class="mono">H1</span> (<span class="mono">$${fmt(h3.real_output_per_adult_end,0)}</span>, <span class="mono">p=0.0708*</span>)</strong>. Remarkably, headline Wealth Gini &amp; Top-1% share are slightly <em>lower</em> in <span class="mono">H2/H3</span> (<span class="mono">0.599 / 0.585</span>) than <span class="mono">H1</span> (<span class="mono">0.641</span>, <span class="mono">H3−H1 Top-1% −7.1pp p=0.0099***</span>) because Minsky speculator-bank busts in <span class="mono">H2/H3</span> trigger massive uninsured depositor bail-ins (<span class="mono">$${fmt(h2.bail_in_cum_k,0)}k / $${fmt(h3.bail_in_cum_k,0)}k</span> vs <span class="mono">$${fmt(h1.bail_in_cum_k,0)}k</span>, <span class="mono">p=0.060*</span>) that shear wealthy depositor tails even as small-homeowner equity is foreclosed!
    </div>
  `;
}

function renderTab3() {
  const g2 = D.v62_g2;
  const l1 = D.cells['L1_era1_gold_nospec'].m, l1s = D.cells['L1_era1_gold_usury36'].m;
  const l2 = D.cells['L2_era2_bw_nospec'].m, l3 = D.cells['L3_era3_fiat_nospec'].m;

  document.getElementById('t3KpiGrid').innerHTML = `
    <div class="kpi">
      <div class="k-lbl">19th-C High-Equity Gold Bank Rehab</div>
      <div class="k-val" style="color:#fbbf24;">${fmt(g2.bank_failures_total,1)} → ${fmt(l1.bank_failures_total,1)} BkFals</div>
      <div class="k-note">v6.2 Thin-CAR Gold (G2) vs. L1 20%-CAR / 22% pass-through Gold (−${fmt(100*(g2.bank_failures_total-l1.bank_failures_total)/g2.bank_failures_total,0)}%)<br/>L1 Seeds: ${seedTriplet('L1_era1_gold_nospec','bank_failures_total',0)} · minCAR ≥ 20%</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Gold Riot &amp; Granary Seizure Rehab</div>
      <div class="k-val" style="color:#34d399;">${fmt(g2.riot_quarters,1)}q → ${fmt(l1.riot_quarters,1)}q → ${fmt(l1s.riot_quarters,1)}q</div>
      <div class="k-note">Merch Loss: $${fmt(g2.riot_merch_loss_cum_k,0)}k (G2) → $${fmt(l1.riot_merch_loss_cum_k,1)}k (L1) → $${fmt(l1s.riot_merch_loss_cum_k,1)}k (L1s)<br/>L1s Speculator Credit suppresses Era 1 riots 100%</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Speculator Trade-Off on Era 1 Gold (L1s vs L1)</div>
      <div class="k-val" style="color:#f97316;">Gini ${fmt(l1.wealth_gini_end,3)} → ${fmt(l1s.wealth_gini_end,3)}</div>
      <div class="k-note">BkFail ${fmt(l1.bank_failures_total,1)}→${fmt(l1s.bank_failures_total,1)}, Riots ${fmt(l1.riot_quarters,1)}→${fmt(l1s.riot_quarters,1)}q<br/>Cost: ${fmt(l1s.spec_pawn_foreclosures_cum,0)} Pawn Foreclosures, ${fmt(l1s.repay_unintended_end,1)} Unintended Exits</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Era 2 Bretton Woods Champion (L2)</div>
      <div class="k-val" style="color:#c084fc;">${fmt(l2.le_end_yrs,1)}y LE · ${fmt(l2.souls_end,0)} Souls</div>
      <div class="k-note">BkFail ${fmt(l2.bank_failures_total,1)} · Real Y/Ad $${fmt(l2.real_output_per_adult_end,0)} · Gini ${fmt(l2.wealth_gini_end,3)}<br/>Lowest CrimRec (${fmt(l2.avg_criminal_record_end,3)}) &amp; Vice ($${fmt(l2.vice_rev_avg_q_k,1)}k/q)</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Era 3 Modern Fiat Deficit Ratchet (L3)</div>
      <div class="k-val" style="color:#fb7185;">${fmt(l3.bank_failures_total,1)} BkFail · ${fmt(l3.riot_quarters,1)}q Riots</div>
      <div class="k-note">PubDebt/GDP ${fmt(l3.pub_debt_gdp_end_pct,0)}% · Gini ${fmt(l3.wealth_gini_end,3)} · LE ${fmt(l3.le_end_yrs,1)}y<br/>Souls ${fmt(l3.souls_end,0)} · Real Y/Ad $${fmt(l3.real_output_per_adult_end,0)}</div>
    </div>
  `;

  const xComp = [g2.short, ...LOCK_IDS.map(cid => D.cells[cid].short)];
  const bFailArr = [g2.bank_failures_total, ...LOCK_IDS.map(cid => D.cells[cid].m.bank_failures_total)];
  const riotArr = [g2.riot_quarters, ...LOCK_IDS.map(cid => D.cells[cid].m.riot_quarters)];
  const famArr = [g2.famine_quarters, ...LOCK_IDS.map(cid => D.cells[cid].m.famine_quarters)];

  Plotly.newPlot('plotGoldRehab', [
    {
      type: 'bar', name: 'Century Bank Failures',
      x: xComp, y: bFailArr,
      marker: { color: ['#64748b', '#f59e0b', '#f97316', '#a855f7', '#2dd4bf'], opacity: 0.88 },
      hovertemplate: '<b>%{x}</b><br>Bank Failures: %{y:.1f}<extra></extra>',
    },
    {
      type: 'scatter', mode: 'lines+markers', name: 'Food Riot Quarters', yaxis: 'y2',
      x: xComp, y: riotArr,
      line: { color: '#fb7185', width: 2.6 }, marker: { size: 9 },
      hovertemplate: '<b>%{x}</b><br>Riot Quarters: %{y:.1f}q<extra></extra>',
    },
    {
      type: 'scatter', mode: 'lines+markers', name: 'Total Famine Quarters', yaxis: 'y2',
      x: xComp, y: famArr,
      line: { color: '#38bdf8', width: 2.2, dash: 'dash' }, marker: { size: 7, symbol: 'diamond' },
      hovertemplate: '<b>%{x}</b><br>Famine Quarters: %{y:.1f}q<extra></extra>',
    },
  ], {
    ...DARK_LAYOUT,
    margin: { l: 58, r: 58, t: 18, b: 64 },
    yaxis: { ...DARK_LAYOUT.yaxis, title: 'Century Bank Failures' },
    yaxis2: { title: 'Riot / Famine Quarters', overlaying: 'y', side: 'right', gridcolor: 'rgba(0,0,0,0)', tickfont: { color: '#fb7185' } },
  }, PLOT_CFG);

  if (state.lockMode === 'prosperity') {
    Plotly.newPlot('plotLockedWelfare', [
      {
        type: 'bar', name: 'Year-100 Real Output / Adult ($)',
        x: xComp, y: [g2.real_output_per_adult_end, ...LOCK_IDS.map(cid => D.cells[cid].m.real_output_per_adult_end)],
        marker: { color: '#38bdf8', opacity: 0.85 },
      },
      {
        type: 'scatter', mode: 'lines+markers', name: 'Year-100 Souls', yaxis: 'y2',
        x: xComp, y: [g2.souls_end, ...LOCK_IDS.map(cid => D.cells[cid].m.souls_end)],
        line: { color: '#34d399', width: 2.8 }, marker: { size: 9 },
      },
    ], {
      ...DARK_LAYOUT, margin: { l: 58, r: 62, t: 18, b: 64 },
      yaxis: { ...DARK_LAYOUT.yaxis, title: 'Real Output / Adult (Y100 $)' },
      yaxis2: { title: 'Year-100 Population (Souls)', overlaying: 'y', side: 'right', gridcolor: 'rgba(0,0,0,0)', tickfont: { color: '#34d399' } },
    }, PLOT_CFG);
  } else if (state.lockMode === 'le_gini') {
    Plotly.newPlot('plotLockedWelfare', [
      {
        type: 'bar', name: 'Period Life Expectancy (Y100 yrs)',
        x: xComp, y: [g2.le_end_yrs, ...LOCK_IDS.map(cid => D.cells[cid].m.le_end_yrs)],
        marker: { color: '#10b981', opacity: 0.85 },
      },
      {
        type: 'scatter', mode: 'lines+markers', name: 'Wealth Gini (Y100)', yaxis: 'y2',
        x: xComp, y: [g2.wealth_gini_end, ...LOCK_IDS.map(cid => D.cells[cid].m.wealth_gini_end)],
        line: { color: '#fb7185', width: 2.8 }, marker: { size: 9 },
      },
    ], {
      ...DARK_LAYOUT, margin: { l: 58, r: 62, t: 18, b: 64 },
      yaxis: { ...DARK_LAYOUT.yaxis, title: 'Period Life Expectancy (yrs)' },
      yaxis2: { title: 'Wealth Gini (Y100)', overlaying: 'y', side: 'right', gridcolor: 'rgba(0,0,0,0)', range: [0.4, 0.75], tickfont: { color: '#fb7185' } },
    }, PLOT_CFG);
  } else {
    const xL = LOCK_IDS.map(cid => D.cells[cid].short);
    Plotly.newPlot('plotLockedWelfare', [
      {
        type: 'bar', name: 'Illegal Vice Rev ($k/qtr)',
        x: xL, y: LOCK_IDS.map(cid => D.cells[cid].m.vice_rev_avg_q_k),
        marker: { color: '#f97316', opacity: 0.85 },
      },
      {
        type: 'scatter', mode: 'lines+markers', name: 'Avg Criminal Record (Y100)', yaxis: 'y2',
        x: xL, y: LOCK_IDS.map(cid => D.cells[cid].m.avg_criminal_record_end),
        line: { color: '#c084fc', width: 2.8 }, marker: { size: 9 },
      },
    ], {
      ...DARK_LAYOUT, margin: { l: 58, r: 62, t: 18, b: 64 },
      yaxis: { ...DARK_LAYOUT.yaxis, title: 'Illegal Vice Revenue ($k/q)' },
      yaxis2: { title: 'Avg Criminal Record (Y100)', overlaying: 'y', side: 'right', gridcolor: 'rgba(0,0,0,0)', tickfont: { color: '#c084fc' } },
    }, PLOT_CFG);
  }

  const lPairs = [
    ['L1_usury36_vs_L1_nospec', 'L1s (Era 1 Gold + 36% Spec) − L1 (Gold No-Spec)', 'L1_era1_gold_usury36', 'L1_era1_gold_nospec'],
    ['L2_vs_L1', 'L2 (Era 2 Bretton Woods) − L1 (Era 1 Gold)', 'L2_era2_bw_nospec', 'L1_era1_gold_nospec'],
    ['L3_vs_L2', 'L3 (Era 3 Modern Fiat) − L2 (Era 2 Bretton Woods)', 'L3_era3_fiat_nospec', 'L2_era2_bw_nospec'],
  ];
  let lt = '<table><thead><tr><th>Locked-Era Contrast (df=2)</th><th>Δ BkFail</th><th>Δ Riots</th><th>Δ Fam</th><th>Δ Tax/GDP</th><th>Δ Debt/GDP</th><th>Δ RealY/Ad</th><th>Δ TFP</th><th>Δ LE (y)</th><th>Δ Souls</th><th>Δ Gini</th><th>Δ CrimRec</th></tr></thead><tbody>';
  lPairs.forEach(([pk, lbl, ca, cb]) => {
    const st = D.stats[pk] || {};
    lt += `<tr>
      <td><span class="arr-dot" style="background:${D.cells[ca].color};margin-right:6px;"></span><strong>${lbl}</strong></td>
      <td>${pCell(st,'bank_failures_total',1,true)}<span class="seed-sub">${seedDiffTriplet(ca,cb,'bank_failures_total',0)}</span></td>
      <td>${pCell(st,'riot_quarters',1,true)}<span class="seed-sub">${seedDiffTriplet(ca,cb,'riot_quarters',0)}</span></td>
      <td>${pCell(st,'famine_quarters',1,true)}<span class="seed-sub">${seedDiffTriplet(ca,cb,'famine_quarters',0)}</span></td>
      <td>${pCell(st,'tax_rev_gdp_avg_pct',1)}<span class="seed-sub">${seedDiffTriplet(ca,cb,'tax_rev_gdp_avg_pct',1)}</span></td>
      <td>${pCell(st,'pub_debt_gdp_end_pct',1,true)}<span class="seed-sub">${seedDiffTriplet(ca,cb,'pub_debt_gdp_end_pct',0)}</span></td>
      <td>${pCell(st,'real_output_per_adult_end',0)}<span class="seed-sub">${seedDiffTriplet(ca,cb,'real_output_per_adult_end',0)}</span></td>
      <td>${pCell(st,'mean_tfp_end',2)}<span class="seed-sub">${seedDiffTriplet(ca,cb,'mean_tfp_end',2)}</span></td>
      <td>${pCell(st,'le_end_yrs',1)}<span class="seed-sub">${seedDiffTriplet(ca,cb,'le_end_yrs',1)}</span></td>
      <td>${pCell(st,'souls_end',0)}<span class="seed-sub">${seedDiffTriplet(ca,cb,'souls_end',0)}</span></td>
      <td>${pCell(st,'wealth_gini_end',3,true)}<span class="seed-sub">${seedDiffTriplet(ca,cb,'wealth_gini_end',3)}</span></td>
      <td>${pCell(st,'avg_criminal_record_end',3,true)}<span class="seed-sub">${seedDiffTriplet(ca,cb,'avg_criminal_record_end',3)}</span></td>
    </tr>`;
  });
  lt += '</tbody></table>';
  document.getElementById('t3PairTableWrap').innerHTML = lt;

  document.getElementById('t3Notes').innerHTML = `
    <div class="callout gold">
      <strong>19th-Century High-Equity Banking Rehabilitates the Classical Gold Standard (Without Eliminating Its Growth Ceiling):</strong>
      In Experiment 14 (<span class="mono">v6.2 G2</span>), running Gold 40% with thin modern-Basel banking caused <span class="mono">189.7</span> bank failures, <span class="mono">22.7q</span> food riots, and <span class="mono">$559.7k</span> in granary looting losses. Replacing thin modern banking with historically accurate 19th-century high-equity capitalization (<span class="mono">L1_era1_gold_nospec</span>: <span class="mono">20%</span> CAR retention, <span class="mono">12%</span> leverage floor, <span class="mono">22%</span> deposit pass-through, <span class="mono">38%</span> double-liability clawback, <span class="mono">1.8×</span> initial equity) slashes century bank failures <strong>−${fmt(100*(g2.bank_failures_total-l1.bank_failures_total)/g2.bank_failures_total,0)}% (<span class="mono">189.7 → ${fmt(l1.bank_failures_total,1)}</span>)</strong>, cuts riots <strong>−${fmt(100*(g2.riot_quarters-l1.riot_quarters)/g2.riot_quarters,0)}% (<span class="mono">22.7 → ${fmt(l1.riot_quarters,1)}q</span>)</strong>, keeps minimum system CAR <span class="mono">≥ 20.2%</span> across 1,200 quarters, and lifts Year-100 Real Output/Ad (<span class="mono">$359 → $${fmt(l1.real_output_per_adult_end,0)}</span>) &amp; LE (<span class="mono">84.2 → ${fmt(l1.le_end_yrs,1)}y</span>). Adding Speculator Banks on Era 1 Gold (<span class="mono">L1s</span>) eliminates riots (<span class="mono">${fmt(l1s.riot_quarters,1)}q</span>) and famines (<span class="mono">${fmt(l1s.famine_quarters,1)}q</span>) entirely—at the price of <span class="mono">${fmt(l1s.spec_pawn_foreclosures_cum,0)}</span> home pawn foreclosures and higher Gini (<span class="mono">${fmt(l1.wealth_gini_end,3)} → ${fmt(l1s.wealth_gini_end,3)}</span>). Across locked eras, <strong>Era 2 Bretton Woods (<span class="mono">L2</span>)</strong> dominates both Era 1 Gold and Era 3 Modern Fiat on LE (<span class="mono">${fmt(l2.le_end_yrs,1)}y</span>), Population (<span class="mono">${fmt(l2.souls_end,0)}</span>), Real Output/Ad (<span class="mono">$${fmt(l2.real_output_per_adult_end,0)}</span>), Equality (<span class="mono">Gini ${fmt(l2.wealth_gini_end,3)}</span>), and low crime/vice, while Era 3's asymmetric deficit ratchet (<span class="mono">L3</span>) suffers <span class="mono">${fmt(l3.bank_failures_total,1)}</span> bank failures and <span class="mono">${fmt(l3.riot_quarters,1)}q</span> riots.
    </div>
  `;
}

function makeTrajPlot(divId, field, yTitle) {
  const vis = getVisibleIds();
  const traces = [];
  vis.forEach(cid => {
    const c = D.cells[cid];
    const yVals = getSeries(cid, field);
    traces.push({
      type: 'scatter', mode: 'lines',
      name: c.short,
      x: D.years, y: yVals,
      line: { color: c.color, width: 2.2, dash: c.block === 'locked_eras' ? 'dash' : 'solid' },
      hovertemplate: `<b>${c.short}</b> (Y%{x})<br>${yTitle}: %{y:,.2f}<extra></extra>`,
    });
    traces.push({
      type: 'scatter', mode: 'markers', showlegend: false,
      x: CHECKPOINTS.filter(yr => yr <= yVals.length),
      y: CHECKPOINTS.filter(yr => yr <= yVals.length).map(yr => yVals[yr - 1]),
      marker: { color: c.color, size: 6, line: { color: '#0b101b', width: 1 } },
      hoverinfo: 'skip',
    });
  });
  Plotly.newPlot(divId, traces, {
    ...DARK_LAYOUT,
    margin: { l: 56, r: 16, t: 10, b: 56 },
    xaxis: { ...DARK_LAYOUT.xaxis, title: 'Year', tickvals: [1, 10, 20, 25, 50, 75, 100] },
    yaxis: { ...DARK_LAYOUT.yaxis, title: yTitle },
  }, PLOT_CFG);
}

function renderTab4() {
  makeTrajPlot('plotTrajLE', 'le_yrs', 'Life Expectancy (yrs)');
  makeTrajPlot('plotTrajSouls', 'souls', 'Total Population (Souls)');
  const tfpLbl = { mean_tfp: 'Mean Economy TFP (×)', med_tfp: 'Medicine Frontier TFP (×)', real_out_pa: 'Real Output / Adult ($)' };
  makeTrajPlot('plotTrajTFP', state.tfpTraj, tfpLbl[state.tfpTraj] || state.tfpTraj);
  const dtLbl = {
    pub_debt_gdp_pct: 'Public Debt / GDP (%)',
    wealth_gini: 'Wealth Gini',
    bank_failures_cum: 'Cumulative Bank Failures',
    repay_unintended_cnt: 'Unintended Track Adults (cnt)',
    avg_criminal_record: 'Avg Criminal Record',
  };
  makeTrajPlot('plotTrajDebt', state.debtTraj, dtLbl[state.debtTraj] || state.debtTraj);

  const ck = state.cpYear;
  let ct = `<table><thead><tr><th>Cell (${ck} Mean)</th><th>Era</th><th>LE (y)</th><th>Souls</th><th>Mean TFP</th><th>Real Y/Ad</th><th>EssGDP</th><th>Debt/GDP</th><th>BkFail</th><th>SpFail</th><th>Unsec$k</th><th>PawnF</th><th>Unint</th><th>CrimRec</th><th>Riots</th><th>Famines</th><th>Gini</th><th>Top1%</th></tr></thead><tbody>`;
  getVisibleIds().forEach(cid => {
    const c = D.cells[cid];
    const cp = (c.cp && c.cp[ck]) || {};
    ct += `<tr>
      <td><span class="arr-dot" style="background:${c.color};margin-right:6px;"></span><strong>${c.short}</strong></td>
      <td>E${fmt(cp.current_era,1)}</td>
      <td>${fmt(cp.le_yrs,1)}y</td>
      <td>${fmt(cp.souls,0)}</td>
      <td>${fmt(cp.mean_tfp,2)}×</td>
      <td>$${fmt(cp.real_out_pa,0)}</td>
      <td>$${fmt(cp.real_gdp_essentials_pa,0)}</td>
      <td>${fmt(cp.pub_debt_gdp_pct,0)}%</td>
      <td>${fmt(cp.bank_failures_cum,1)}</td>
      <td>${fmt(cp.spec_bank_failures_cum,1)}</td>
      <td>$${fmt(cp.spec_unsec_issued_cum_k,0)}k</td>
      <td>${fmt(cp.spec_pawn_foreclosures_cum,0)}</td>
      <td>${fmt(cp.repay_unintended_cnt,1)}</td>
      <td>${fmt(cp.avg_criminal_record,3)}</td>
      <td>${fmt(cp.riot_cum,1)}q</td>
      <td>${fmt(cp.famine_cum,1)}q</td>
      <td>${fmt(cp.wealth_gini,3)}</td>
      <td>${fmt(cp.top1_wealth_share_pct,1)}%</td>
    </tr>`;
  });
  ct += '</tbody></table>';
  document.getElementById('cpTableWrap').innerHTML = ct;
}

const METRIC_META = {
  bank_failures_total: ['Century Bank Failures', 1, '', '', true],
  spec_bank_failures_cum: ['Speculator Bank Failures', 1, '', '', true],
  spec_unsec_issued_cum_k: ['Speculator Unsecured Issued ($k)', 1, '$', 'k', false],
  spec_pawn_issued_cum_k: ['Speculator Home Pawn Issued ($k)', 1, '$', 'k', false],
  spec_pawn_foreclosures_cum: ['Home Pawn Foreclosures (count)', 1, '', '', true],
  repay_unintended_end: ['Unintended Underground Track (Y100)', 1, '', '', true],
  avg_criminal_record_end: ['Avg Criminal Record (Y100)', 3, '', '', true],
  crime_rev_to_dmg_avg: ['Crime Revenue-to-Damage Ratio', 2, '', '×', false],
  vice_rev_avg_q_k: ['Illegal Vice Revenue ($k/qtr)', 1, '$', 'k', true],
  riot_quarters: ['Food Riot Quarters', 1, '', 'q', true],
  famine_quarters: ['Total Famine Quarters', 1, '', 'q', true],
  real_output_per_adult_end: ['Real Output / Adult (Y100 $)', 0, '$', '', false],
  real_gdp_essentials_pa_end: ['Essentials-Real GDP / Adult (Y100 $)', 0, '$', '', false],
  mean_tfp_end: ['Mean Economy TFP (Y100 ×)', 2, '', '×', false],
  le_end_yrs: ['Period Life Expectancy (Y100 yrs)', 1, '', 'y', false],
  souls_end: ['Year-100 Population (Souls)', 0, '', '', false],
  wealth_gini_end: ['Wealth Gini (Y100)', 3, '', '', true],
  top1_wealth_share_end_pct: ['Top-1% Wealth Share (%)', 1, '', '%', true],
  pub_debt_gdp_end_pct: ['Public Debt / GDP (Y100 %)', 1, '', '%', true],
  homeownership_end_pct: ['Homeownership Rate (Y100 %)', 1, '', '%', false],
};

function renderTab5() {
  const vis = getVisibleIds();
  const xLabels = vis.map(cid => D.cells[cid].short);
  const mk = state.macroMetric;
  const [mLbl, mDec, mPre, mSuf] = METRIC_META[mk] || [mk, 2, '', ''];

  const mTraces = [
    {
      type: 'bar', name: '3-Seed Mean (±1 SD)',
      x: xLabels, y: vis.map(cid => D.cells[cid].m[mk]),
      error_y: { type: 'data', array: vis.map(cid => D.cells[cid].sd[mk]), visible: true, color: 'rgba(248,250,252,0.55)', thickness: 1.4 },
      marker: { color: vis.map(cid => D.cells[cid].color), opacity: 0.85 },
      customdata: vis.map(cid => seedTriplet(cid, mk, mDec, mPre, mSuf)),
      hovertemplate: `<b>%{x}</b><br>Mean: ${mPre}%{y:,.${mDec}f}${mSuf}<br>Seeds: %{customdata}<extra></extra>`,
    },
  ];
  const sCols = ['#38bdf8', '#34d399', '#f8fafc'];
  const sSyms = ['diamond', 'circle', 'square'];
  SEEDS.forEach((sd, idx) => {
    mTraces.push({
      type: 'scatter', mode: 'markers', name: `Seed ${sd}`,
      x: xLabels, y: vis.map(cid => Number((D.cells[cid].sm[sd] || {})[mk] || 0)),
      marker: { symbol: sSyms[idx], size: 8, color: sCols[idx], line: { color: '#0b101b', width: 1.2 } },
      hovertemplate: `<b>%{x} (S${sd})</b><br>${mLbl}: ${mPre}%{y:,.${mDec}f}${mSuf}<extra></extra>`,
    });
  });
  Plotly.newPlot('plotMacroBar', mTraces, { ...DARK_LAYOUT, yaxis: { ...DARK_LAYOUT.yaxis, title: mLbl } }, PLOT_CFG);

  const scTraces = [];
  vis.forEach(cid => {
    const c = D.cells[cid];
    const pts = SEEDS.map(sd => c.sm[sd]).filter(Boolean);
    scTraces.push({
      type: 'scatter', mode: 'markers', name: `${c.short} (Seeds)`,
      x: pts.map(m => m.real_output_per_adult_end),
      y: pts.map(m => m.le_end_yrs),
      text: SEEDS.map((sd, i) => `${c.short} · S${sd}<br>Real Y/Ad: $${fmt(pts[i].real_output_per_adult_end,0)}<br>LE: ${fmt(pts[i].le_end_yrs,1)}y<br>Souls: ${fmt(pts[i].souls_end,0)}<br>BkF: ${fmt(pts[i].bank_failures_total,0)}<br>Gini: ${fmt(pts[i].wealth_gini_end,3)}`),
      marker: {
        color: c.color, opacity: 0.55,
        size: pts.map(m => Math.max(9, Math.min(28, 7 + Math.sqrt(Math.max(0, m.bank_failures_total)) * 1.7))),
        line: { color: '#f8fafc', width: 1 },
      },
      hovertemplate: '%{text}<extra></extra>', showlegend: false,
    });
    scTraces.push({
      type: 'scatter', mode: 'markers+text', name: c.short,
      x: [c.m.real_output_per_adult_end], y: [c.m.le_end_yrs],
      text: [c.short.split('·')[0].trim()], textposition: 'top center',
      textfont: { size: 10, color: c.color },
      marker: { symbol: 'star', size: 15, color: c.color, line: { color: '#ffffff', width: 1.4 } },
      hovertemplate: `<b>${c.short} (Mean)</b><br>Real Y/Ad: $${fmt(c.m.real_output_per_adult_end,0)}<br>LE: ${fmt(c.m.le_end_yrs,1)}y<br>BkF: ${fmt(c.m.bank_failures_total,1)}<br>Souls: ${fmt(c.m.souls_end,0)}<extra></extra>`,
    });
  });
  Plotly.newPlot('plotMacroScatter', scTraces, {
    ...DARK_LAYOUT,
    xaxis: { ...DARK_LAYOUT.xaxis, title: 'Year-100 Real Output / Adult ($)' },
    yaxis: { ...DARK_LAYOUT.yaxis, title: 'Year-100 Period Life Expectancy (yrs)' },
  }, PLOT_CFG);

  // 8-Cell Summary Table
  let stbl = '<table><thead><tr><th>Cell (Mean + [S101/S202/S303])</th><th>E1/E2/E3</th><th>BkFail</th><th>SpFail</th><th>Unsec$k</th><th>Pawn$k</th><th>PawnF</th><th>Unint</th><th>Crim</th><th>R/D</th><th>Vice$k/q</th><th>Riots</th><th>Fam</th><th>Gini</th><th>Top1%</th><th>LE (y)</th><th>Souls</th><th>RealY/Ad</th></tr></thead><tbody>';
  D.cell_order.forEach(cid => {
    const c = D.cells[cid], m = c.m;
    stbl += `<tr>
      <td><span class="arr-dot" style="background:${c.color};margin-right:6px;"></span><strong>${c.short}</strong></td>
      <td>${fmt(m.era1_qtrs,0)}/${fmt(m.era2_qtrs,0)}/${fmt(m.era3_qtrs,0)}</td>
      <td>${fmt(m.bank_failures_total,1)}<span class="seed-sub">${seedTriplet(cid,'bank_failures_total',0)}</span></td>
      <td>${fmt(m.spec_bank_failures_cum,1)}<span class="seed-sub">${seedTriplet(cid,'spec_bank_failures_cum',0)}</span></td>
      <td>$${fmt(m.spec_unsec_issued_cum_k,1)}k<span class="seed-sub">${seedTriplet(cid,'spec_unsec_issued_cum_k',0)}</span></td>
      <td>$${fmt(m.spec_pawn_issued_cum_k,1)}k<span class="seed-sub">${seedTriplet(cid,'spec_pawn_issued_cum_k',0)}</span></td>
      <td>${fmt(m.spec_pawn_foreclosures_cum,1)}<span class="seed-sub">${seedTriplet(cid,'spec_pawn_foreclosures_cum',0)}</span></td>
      <td>${fmt(m.repay_unintended_end,1)}<span class="seed-sub">${seedTriplet(cid,'repay_unintended_end',0)}</span></td>
      <td>${fmt(m.avg_criminal_record_end,3)}<span class="seed-sub">${seedTriplet(cid,'avg_criminal_record_end',3)}</span></td>
      <td>${fmt(m.crime_rev_to_dmg_avg,2)}<span class="seed-sub">${seedTriplet(cid,'crime_rev_to_dmg_avg',2)}</span></td>
      <td>$${fmt(m.vice_rev_avg_q_k,1)}k<span class="seed-sub">${seedTriplet(cid,'vice_rev_avg_q_k',1)}</span></td>
      <td>${fmt(m.riot_quarters,1)}q<span class="seed-sub">${seedTriplet(cid,'riot_quarters',0)}</span></td>
      <td>${fmt(m.famine_quarters,1)}q<span class="seed-sub">${seedTriplet(cid,'famine_quarters',0)}</span></td>
      <td>${fmt(m.wealth_gini_end,3)}<span class="seed-sub">${seedTriplet(cid,'wealth_gini_end',3)}</span></td>
      <td>${fmt(m.top1_wealth_share_end_pct,1)}%<span class="seed-sub">${seedTriplet(cid,'top1_wealth_share_end_pct',1)}</span></td>
      <td>${fmt(m.le_end_yrs,1)}y<span class="seed-sub">${seedTriplet(cid,'le_end_yrs',1)}</span></td>
      <td>${fmt(m.souls_end,0)}<span class="seed-sub">${seedTriplet(cid,'souls_end',0)}</span></td>
      <td>$${fmt(m.real_output_per_adult_end,0)}<span class="seed-sub">${seedTriplet(cid,'real_output_per_adult_end',0)}</span></td>
    </tr>`;
  });
  stbl += '</tbody></table>';
  document.getElementById('cellSummaryWrap').innerHTML = stbl;

  // Detailed Paired t-Test Table
  const pairMap = {
    H1_vs_H0: ['H1_endo_usury15', 'H0_endo_nospec'],
    H2_vs_H0: ['H2_endo_usury36', 'H0_endo_nospec'],
    H3_vs_H0: ['H3_endo_usury100', 'H0_endo_nospec'],
    H2_vs_H1: ['H2_endo_usury36', 'H1_endo_usury15'],
    H3_vs_H1: ['H3_endo_usury100', 'H1_endo_usury15'],
    H3_vs_H2: ['H3_endo_usury100', 'H2_endo_usury36'],
    L1_usury36_vs_L1_nospec: ['L1_era1_gold_usury36', 'L1_era1_gold_nospec'],
    L2_vs_L1: ['L2_era2_bw_nospec', 'L1_era1_gold_nospec'],
    L3_vs_L2: ['L3_era3_fiat_nospec', 'L2_era2_bw_nospec'],
  };
  const [cidA, cidB] = pairMap[state.statComp];
  const stObj = D.stats[state.statComp] || {};
  const statRows = [
    ['era1_qtrs', 'Era 1 Gold Quarters', 1, false],
    ['era2_qtrs', 'Era 2 Bretton Woods Quarters', 1, false],
    ['era3_qtrs', 'Era 3 Modern Fiat Quarters', 1, false],
    ['tax_rev_gdp_avg_pct', 'Century Avg Tax / GDP (%)', 2, false],
    ['pub_debt_gdp_end_pct', 'Terminal Public Debt / GDP (%)', 1, true],
    ['policy_rate_avg_pct', 'Century Avg Policy Rate (%)', 2, false],
    ['cpi_inflation_cagr_pct', 'CPI Inflation CAGR (%)', 2, false],
    ['bank_failures_total', 'Century Bank Failures (Total)', 1, true],
    ['spec_banks_entered', 'Speculator Banks Entered', 1, false],
    ['spec_bank_failures_cum', 'Speculator Bank Failures', 1, true],
    ['spec_unsec_issued_cum_k', 'Speculator Unsecured Loans ($k)', 1, false],
    ['spec_pawn_issued_cum_k', 'Speculator Home Pawn Loans ($k)', 1, false],
    ['spec_garnished_cum_k', 'Formal Wages Garnished ($k)', 1, false],
    ['spec_pawn_foreclosures_cum', 'Pawn Home Foreclosures (count)', 1, true],
    ['spec_pawn_seized_u_cum', 'Pawn Housing Seized (units)', 2, true],
    ['spec_unsec_defaults_cum_k', 'Unsecured Defaults Written Off ($k)', 1, true],
    ['usury_cap_rejects_cum', 'Usury Cap Loan Rejections', 0, false],
    ['spec_loan_rate_avg_pct', 'Volume-Weighted Spec Loan APR (%)', 2, false],
    ['repay_intended_end', 'Repayment-Intended Track (Y100)', 1, false],
    ['repay_unintended_end', 'Repayment-Unintended Underground (Y100)', 1, true],
    ['repay_unintended_share_pct', 'Unintended Share of Tracked Borrowers (%)', 1, true],
    ['avg_criminal_record_end', 'Avg Criminal Record (Y100)', 4, true],
    ['high_crim_record_end', 'High Criminal Record ≥0.35 (Y100)', 1, true],
    ['crime_rev_to_dmg_avg', 'Crime Revenue-to-Damage Ratio', 3, false],
    ['crime_incidents_cum', 'Cumulative Crime Incidents', 0, true],
    ['informal_gig_share_avg_pct', 'Informal Gig Share Avg (%)', 2, false],
    ['vice_rev_avg_q_k', 'Illegal Vice Revenue ($k/qtr)', 2, true],
    ['famine_quarters', 'Total Famine Quarters', 1, true],
    ['entitlement_famine_quarters', 'Entitlement Famine Quarters', 1, true],
    ['riot_quarters', 'Food Riot Quarters', 1, true],
    ['riot_merch_loss_cum_k', 'Riot Merchant Seizure Loss ($k)', 1, true],
    ['riot_damage_cum_k', 'Riot Collateral Damage ($k)', 1, true],
    ['fdic_bailout_cum_k', 'Cumulative FDIC Bailouts ($k)', 1, true],
    ['bail_in_cum_k', 'Cumulative Uninsured Bail-Ins ($k)', 1, true],
    ['real_output_per_adult_end', 'Real Output / Adult (Y100 $)', 0, false],
    ['real_gdp_essentials_pa_end', 'Essentials-Real GDP / Adult (Y100 $)', 0, false],
    ['mean_tfp_end', 'Mean Economy TFP (Y100 ×)', 3, false],
    ['le_end_yrs', 'Period Life Expectancy (Y100 yrs)', 2, false],
    ['le_median_yrs', 'Century Median LE (yrs)', 2, false],
    ['souls_end', 'Year-100 Population (Souls)', 0, false],
    ['wealth_gini_end', 'Wealth Gini (Y100)', 4, true],
    ['top1_wealth_share_end_pct', 'Top-1% Wealth Share (%)', 2, true],
    ['homeownership_end_pct', 'Homeownership Rate (Y100 %)', 2, false],
    ['unemp_rate_avg_pct', 'Century Avg Unemployment (%)', 2, true],
  ];
  let dt = `<table><thead><tr><th>Metric</th><th>${D.cells[cidA].short} Mean</th><th>${D.cells[cidB].short} Mean</th><th>Paired Δ (A − B)</th><th>Per-Seed Diffs [S101/S202/S303]</th><th>t-Stat (df=2)</th><th>Two-Sided p-Value</th></tr></thead><tbody>`;
  statRows.forEach(([mkKey, lbl, dec, lGood]) => {
    const v = stObj[mkKey];
    if (!v) return;
    dt += `<tr>
      <td><strong>${lbl}</strong></td>
      <td>${fmt(D.cells[cidA].m[mkKey], dec)}</td>
      <td>${fmt(D.cells[cidB].m[mkKey], dec)}</td>
      <td>${pCell(stObj, mkKey, dec, lGood)}</td>
      <td style="color:var(--muted);">${seedDiffTriplet(cidA, cidB, mkKey, dec)}</td>
      <td>${fmt(v[1], 3)}</td>
      <td class="${sigCls(v[2])}">${pStr(v[2])} ${stars(v[2])}</td>
    </tr>`;
  });
  dt += '</tbody></table>';
  document.getElementById('statDetailWrap').innerHTML = dt;

  // Sortable All-24-Worlds Table
  const cols = [
    ['cid', 'Cell'], ['seed', 'Seed'], ['tr_str', 'Era Transitions'], ['bfail', 'BkF'], ['sp_fail', 'SpF'],
    ['sp_u', 'Unsec$k'], ['sp_p', 'Pawn$k'], ['sp_pf', 'PawnF'], ['r_unint', 'Unint'], ['crim', 'Crim'],
    ['r2d', 'R/D'], ['vice_q', 'Vice$k'], ['riots', 'Riots'], ['fam', 'Fam'], ['debt', 'Debt%'],
    ['out_y', 'RealY'], ['tfp', 'TFP'], ['le_end', 'LE'], ['souls', 'Souls'], ['gini', 'Gini'],
    ['min_car', 'minCAR%'], ['tx', 'Tx'], ['drift', 'Drift¢'],
  ];
  const sortedW = [...D.worlds].sort((a, b) => {
    const va = a[state.sortCol], vb = b[state.sortCol];
    const cmp = (typeof va === 'string') ? va.localeCompare(vb) : (Number(va) - Number(vb));
    return state.sortAsc ? cmp : -cmp;
  });
  let wt = '<table><thead><tr>' + cols.map(([k, lbl]) => {
    const arr = state.sortCol === k ? (state.sortAsc ? ' ▲' : ' ▼') : '';
    return `<th class="sortable" data-sort="${k}">${lbl}${arr}</th>`;
  }).join('') + '</tr></thead><tbody>';
  sortedW.forEach(w => {
    const col = D.cells[w.cid].color;
    wt += `<tr>
      <td><span class="arr-dot" style="background:${col};margin-right:5px;"></span>${D.cells[w.cid].short}</td>
      <td>${w.seed}</td>
      <td style="font-size:0.66rem;color:var(--muted);">${w.tr_str}</td>
      <td>${fmt(w.bfail,0)}</td>
      <td>${fmt(w.sp_fail,0)}</td>
      <td>$${fmt(w.sp_u,1)}k</td>
      <td>$${fmt(w.sp_p,1)}k</td>
      <td>${fmt(w.sp_pf,0)}</td>
      <td>${fmt(w.r_unint,0)}</td>
      <td>${fmt(w.crim,3)}</td>
      <td>${fmt(w.r2d,2)}</td>
      <td>$${fmt(w.vice_q,1)}k</td>
      <td>${fmt(w.riots,0)}</td>
      <td>${fmt(w.fam,0)}</td>
      <td>${fmt(w.debt,0)}%</td>
      <td>$${fmt(w.out_y,0)}</td>
      <td>${fmt(w.tfp,2)}×</td>
      <td>${fmt(w.le_end,1)}y</td>
      <td>${fmt(w.souls,0)}</td>
      <td>${fmt(w.gini,3)}</td>
      <td class="pos">${fmt(w.min_car,1)}%</td>
      <td>${(w.tx/1e6).toFixed(2)}M</td>
      <td class="pos">${w.drift}</td>
    </tr>`;
  });
  wt += '</tbody></table>';
  document.getElementById('worldsTableWrap').innerHTML = wt;
  document.querySelectorAll('#worldsTableWrap th.sortable').forEach(th => {
    th.addEventListener('click', () => {
      const k = th.dataset.sort;
      if (state.sortCol === k) state.sortAsc = !state.sortAsc;
      else { state.sortCol = k; state.sortAsc = (k === 'cid' || k === 'seed'); }
      renderTab5();
    });
  });
}

function resizeVisiblePlots() {
  const activePanel = document.querySelector('.tab-panel.active');
  if (!activePanel || typeof Plotly === 'undefined') return;
  activePanel.querySelectorAll('.plot-box, .plot-box-sm, .plot-box-lg').forEach(el => {
    try { Plotly.Plots.resize(el); } catch (_) {}
  });
}

function renderActiveTab() {
  if (state.tab === 't1') renderTab1();
  else if (state.tab === 't2') renderTab2();
  else if (state.tab === 't3') renderTab3();
  else if (state.tab === 't4') renderTab4();
  else if (state.tab === 't5') renderTab5();
  setTimeout(resizeVisiblePlots, 30);
}

function renderAll() {
  renderHeader();
  renderActiveTab();
}

document.querySelectorAll('.tab-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    state.tab = btn.dataset.tab;
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.toggle('active', b === btn));
    document.querySelectorAll('.tab-panel').forEach(p => p.classList.toggle('active', p.id === state.tab));
    renderActiveTab();
  });
});

document.querySelectorAll('#groupFilterGroup .pill-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    const gf = btn.dataset.gf;
    document.querySelectorAll('#groupFilterGroup .pill-btn').forEach(b => b.classList.toggle('active', b === btn));
    if (gf === 'ALL') state.visible = new Set(D.cell_order);
    else if (gf === 'ENDO') state.visible = new Set(ENDO_IDS);
    else if (gf === 'LOCK') state.visible = new Set(LOCK_IDS);
    else if (gf === 'GOLD') state.visible = new Set(['L1_era1_gold_nospec', 'L1_era1_gold_usury36']);
    renderAll();
  });
});

document.querySelectorAll('#seedModeGroup .pill-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    state.seedMode = btn.dataset.seed;
    document.querySelectorAll('#seedModeGroup .pill-btn').forEach(b => b.classList.toggle('active', b === btn));
    renderActiveTab();
  });
});

function bindPillGroup(id, key, attr, fn) {
  document.querySelectorAll(`#${id} .pill-btn`).forEach(btn => {
    btn.addEventListener('click', () => {
      state[key] = btn.dataset[attr];
      document.querySelectorAll(`#${id} .pill-btn`).forEach(b => b.classList.toggle('active', b === btn));
      fn();
    });
  });
}

bindPillGroup('fiscalToggleGroup', 'fiscalMode', 'fm', renderTab1);
bindPillGroup('underToggleGroup', 'underMode', 'ug', renderTab2);
bindPillGroup('lockMetricGroup', 'lockMode', 'lm', renderTab3);
bindPillGroup('tfpTrajGroup', 'tfpTraj', 'tfp', renderTab4);
bindPillGroup('debtTrajGroup', 'debtTraj', 'dt', renderTab4);
bindPillGroup('cpYearGroup', 'cpYear', 'cp', renderTab4);

document.getElementById('macroMetricSel').addEventListener('change', e => { state.macroMetric = e.target.value; renderTab5(); });
document.getElementById('statCompSel').addEventListener('change', e => { state.statComp = e.target.value; renderTab5(); });
window.addEventListener('resize', resizeVisiblePlots);

renderAll();
</script>
</body>
</html>
"""


def main() -> None:
    raw = json.loads(IN_JSON.read_text(encoding="utf-8"))
    compact = build_compact_data(raw)
    payload = json.dumps(compact, separators=(",", ":"))
    html_out = HTML_TEMPLATE.replace("__DATA_JSON__", payload)
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUT_HTML.write_text(html_out, encoding="utf-8")
    print(f"Wrote Experiment 15 HTML explorer -> {OUT_HTML} ({OUT_HTML.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
