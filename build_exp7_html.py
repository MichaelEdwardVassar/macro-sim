"""
build_exp7_html.py
Generates the self-contained 4-tab interactive HTML explorer for Experiment 7
(36-World 100-Year Tax Progressivity & Century Pareto Frontier Study)
from results/exp7_tax_progressivity.json -> results/exp7_tax_progressivity.html.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List


ROOT = Path(__file__).resolve().parent
IN_JSON = ROOT / "results" / "exp7_tax_progressivity.json"
OUT_HTML = ROOT / "results" / "exp7_tax_progressivity.html"

HTML_TRAJ_FIELDS: List[str] = [
    "souls",
    "le_yrs",
    "wealth_gini",
    "med_tfp",
    "farm_tfp",
    "mean_tfp",
    "real_ubi_pa",
    "real_out_pa",
    "real_gdp_essentials_pa",
    "gdp_in_staple_food_pa",
    "gdp_in_homes_pa",
    "tax_rev_gdp_pct",
    "eff_tax_q1_pct",
    "eff_tax_q5_pct",
    "tax_q5_minus_q1_pp",
    "specialist_work_hours",
    "bond_share_pct",
    "corp_bond_yield_pct",
    "famine_cum",
    "pub_debt_gdp_pct",
    "bank_failures_cum",
    "homeownership_pct",
    "cores_pct",
    "unemp_pct",
]


def build_compact_data(raw: Dict[str, Any]) -> Dict[str, Any]:
    n_y = int(raw["meta"]["horizon_years"])
    years = list(range(1, n_y + 1))

    def _pick(traj: Dict[str, List[float]]) -> Dict[str, List[float]]:
        return {k: traj[k] for k in HTML_TRAJ_FIELDS if k in traj and traj[k]}

    cells_out: Dict[str, Any] = {}
    for cid in raw["cell_order"]:
        c = raw["cells"][cid]
        cells_out[cid] = {
            "id": cid,
            "block": c["block"],
            "lbl": c["label"],
            "short": c["short_label"],
            "ngdp": c["monetary_target_pct"],
            "tax": c["top_tax_pct"],
            "p": c["tax_progressivity"],
            "brackets": c["bracket_rates_pct"],
            "rrr": c["reserve_req_pct"],
            "gov": c["gov_spend_mult"],
            "ior": c["pay_ior"],
            "steril": c["sterilize_ior"],
            "m": c["mean"],
            "med": c["median"],
            "sd": c["std"],
            "cp": c["checkpoints_mean"],
            "t": _pick(c["traj_annual_mean"]),
            "ts": {s: _pick(t) for s, t in c.get("traj_annual_seeds", {}).items()},
        }

    stats_out: Dict[str, Dict[str, List[float]]] = {}
    for sk, smap in raw["stats"].items():
        stats_out[sk] = {
            mk: [
                round(float(v["mean_diff"]), 4),
                round(float(v["t_stat"]), 3),
                round(float(v["p_value"]), 5),
                int(v["n"]),
            ]
            for mk, v in smap.items()
        }

    worlds_out = [
        {
            "cid": w["cell_id"],
            "seed": w["world_seed"],
            "p": w["tax_progressivity"],
            "tax": w["top_tax_pct"],
            "tx": w["total_tx"],
            "tgdp": w["tax_rev_gdp_avg_pct"],
            "q1": w["eff_tax_q1_avg_pct"],
            "q5": w["eff_tax_q5_avg_pct"],
            "spd": w["tax_q5_minus_q1_avg_pp"],
            "gini": w["wealth_gini_end"],
            "top1": w["top1_wealth_share_end_pct"],
            "ubi": w["real_ubi_per_adult_avg"],
            "debt": w["pub_debt_gdp_end_pct"],
            "sov_q": w["sovereign_default_qtrs"],
            "spech": w["specialist_work_hours_avg"],
            "unemp": w["unemp_rate_avg_pct"],
            "byld": w["corp_bond_yield_avg_pct"],
            "bsh": w["bond_share_of_firm_debt_end_pct"],
            "fail": w["bank_failures_total"],
            "own": w["homeownership_end_pct"],
            "cores": w["cores_end_pct"],
            "tfp": w["mean_tfp_end"],
            "med_tfp": w["med_frontier_tfp_end"],
            "farm_tfp": w["farm_frontier_tfp_end"],
            "souls": w["souls_end"],
            "souls_max": w["souls_max"],
            "births": w["births_total"],
            "le_end": w["le_end_yrs"],
            "le_5y": w["le_last5y_avg_yrs"],
            "le_med": w["le_median_yrs"],
            "le_max": w["le_max_yrs"],
            "fam": w["famine_quarters"],
            "y_cpi": w["real_output_per_adult_avg"],
            "y_ess": w["real_gdp_essentials_pa_avg"],
            "food_pa": w["gdp_in_staple_food_pa_avg"],
            "homes_pa": w["gdp_in_homes_pa_avg"],
            "cpi_cagr": w["cpi_inflation_cagr_pct"],
            "ngdp_cagr": w["ngdp_cagr_pct"],
        }
        for w in raw["worlds"]
    ]

    return {
        "meta": raw["meta"],
        "years": years,
        "cell_order": raw["cell_order"],
        "cells": cells_out,
        "stats": stats_out,
        "worlds": worlds_out,
    }


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Experiment 7 — 100-Year Tax Progressivity &amp; Century Pareto Frontier Study</title>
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
  .wrap { max-width: 1420px; margin: 0 auto; display: flex; flex-direction: column; gap: 14px; }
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
  .tabs { display: flex; flex-wrap: wrap; gap: 6px; border-bottom: 1px solid var(--border); padding-bottom: 10px; }
  .tab-btn { border: 1px solid var(--border); background: var(--card2); color: var(--muted); padding: 8px 14px; border-radius: 8px; font-size: 0.8rem; font-weight: 600; cursor: pointer; transition: all 0.12s; }
  .tab-btn:hover { color: var(--fg); border-color: rgba(56,189,248,0.5); }
  .tab-btn.active { background: var(--accent); color: #0b101b; border-color: transparent; }
  .ctrl-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin-top: 10px; padding-top: 10px; border-top: 1px solid var(--border); font-size: 0.78rem; }
  .ctrl-bar input[type=range] { flex: 1; min-width: 150px; accent-color: var(--accent); cursor: pointer; }
  .arr-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-top: 8px; }
  .arr-chip { display: inline-flex; align-items: center; gap: 5px; padding: 3px 8px; border-radius: 999px; border: 1px solid var(--border); background: var(--card2); color: var(--fg); font-size: 0.71rem; font-weight: 600; cursor: pointer; transition: opacity 0.12s; }
  .arr-chip.off { opacity: 0.30; }
  .arr-dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
  .grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(520px, 1fr)); gap: 14px; }
  .grid-3 { display: grid; grid-template-columns: repeat(auto-fit, minmax(390px, 1fr)); gap: 14px; }
  .kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(215px, 1fr)); gap: 10px; }
  .kpi { background: var(--card2); border: 1px solid var(--border); border-radius: 10px; padding: 11px 13px; }
  .kpi .k-lbl { font-size: 0.70rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }
  .kpi .k-val { font-size: 1.16rem; font-weight: 700; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; margin-top: 3px; }
  .kpi .k-note { font-size: 0.72rem; color: var(--muted); margin-top: 3px; }
  .chart-head { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; margin-bottom: 5px; flex-wrap: wrap; }
  .legend { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 6px; font-size: 0.71rem; }
  .leg-item { display: inline-flex; align-items: center; gap: 4px; }
  .leg-sw { width: 11px; height: 3px; border-radius: 2px; display: inline-block; }
  svg.chart, svg.scatter { width: 100%; height: auto; display: block; user-select: none; }
  svg.chart { cursor: crosshair; }
  table { width: 100%; border-collapse: collapse; font-size: 0.73rem; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
  th, td { padding: 6px 7px; border-bottom: 1px solid rgba(148,163,184,0.14); text-align: right; white-space: nowrap; }
  th:first-child, td:first-child { text-align: left; font-family: -apple-system, BlinkMacSystemFont, "Inter", sans-serif; }
  th { color: var(--muted); font-weight: 600; font-family: -apple-system, BlinkMacSystemFont, "Inter", sans-serif; position: sticky; top: 0; background: var(--card); z-index: 2; }
  th.sortable { cursor: pointer; }
  th.sortable:hover { color: var(--fg); }
  tr:hover td { background: rgba(56,189,248,0.06); }
  .tbl-wrap { overflow-x: auto; max-height: 580px; }
  .callout { background: rgba(56,189,248,0.07); border-left: 3px solid #38bdf8; padding: 11px 14px; border-radius: 0 8px 8px 0; font-size: 0.81rem; }
  .callout.gold { background: rgba(245,158,11,0.09); border-left-color: #f59e0b; }
  .callout.green { background: rgba(52,211,153,0.09); border-left-color: #34d399; }
  .callout.purple { background: rgba(192,132,252,0.09); border-left-color: #c084fc; }
  .pill-group { display: inline-flex; gap: 4px; flex-wrap: wrap; align-items: center; }
  .pill-btn { padding: 4px 9px; border-radius: 6px; border: 1px solid var(--border); background: var(--card2); color: var(--muted); font-size: 0.74rem; cursor: pointer; font-weight: 600; }
  .pill-btn:hover { color: var(--fg); }
  .pill-btn.active { background: var(--accent); color: #0b101b; border-color: transparent; }
  select.ctrl-sel { background: var(--card2); color: var(--fg); border: 1px solid var(--border); border-radius: 6px; padding: 5px 9px; font-size: 0.77rem; font-weight: 600; cursor: pointer; }
  .sig3 { color: #34d399; font-weight: 700; }
  .sig2 { color: #38bdf8; font-weight: 700; }
  .sig1 { color: #fbbf24; }
  .mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
  .best-cell { color: #34d399; font-weight: 700; }
  .warn-cell { color: #f87171; font-weight: 700; }
  .diff-list { margin: 6px 0 0; padding-left: 18px; }
  .diff-list li { margin: 5px 0; }
  @media (max-width: 680px) { .grid-2, .grid-3 { grid-template-columns: 1fr; } }
</style>
</head>
<body>
<div class="wrap">
  <div class="card">
    <div class="header-row">
      <div>
        <h1>Experiment 7 — 100-Year Tax Progressivity &amp; Century Pareto Frontier Study</h1>
        <div class="sub">AB-SFC v5.7 Closed Macroeconomy · 12 Cells × 3 Matched Seeds {101, 202, 303} = 36 Century Worlds (14,400 Quarters) · Revenue-Pivoted Bracket Slope (r_pivot = 0.250) · 2× Staple Pantry · Market-Clearing Treasury</div>
        <div class="badges" id="metaBadges"></div>
      </div>
    </div>

    <div class="ctrl-bar">
      <strong class="mono" id="yrLabel" style="min-width:118px;">Yr 100 (Q400)</strong>
      <input type="range" id="yrSlider" min="0" max="99" value="99" />
      <div class="pill-group">
        <button class="pill-btn yr-jump" data-y="10">Y10</button>
        <button class="pill-btn yr-jump" data-y="25">Y25</button>
        <button class="pill-btn yr-jump" data-y="50">Y50</button>
        <button class="pill-btn yr-jump" data-y="75">Y75</button>
        <button class="pill-btn yr-jump" data-y="100">Y100</button>
      </div>
      <span style="color:var(--border)">|</span>
      <div class="pill-group" id="seedPills">
        <span style="color:var(--muted);font-size:0.74rem;margin-right:2px;">Series:</span>
        <button class="pill-btn seed-btn active" data-seed="mean">3-Seed Mean</button>
        <button class="pill-btn seed-btn" data-seed="101">Seed 101</button>
        <button class="pill-btn seed-btn" data-seed="202">Seed 202</button>
        <button class="pill-btn seed-btn" data-seed="303">Seed 303</button>
      </div>
    </div>

    <div class="arr-bar" id="blockFilterBar"></div>
    <div class="arr-bar" id="cellBar"></div>
  </div>

  <div class="tabs" id="tabBar">
    <button class="tab-btn active" data-tab="t1">1. Tax Shape Sweep (-0.5 → 2.5)</button>
    <button class="tab-btn" data-tab="t2">2. Pareto Frontier Lab (Block B)</button>
    <button class="tab-btn" data-tab="t3">3. Channels &amp; Century Trajectories</button>
    <button class="tab-btn" data-tab="t4">4. Full 12-Cell Summary &amp; Paired t-Tests</button>
  </div>

  <div id="content" style="display:flex;flex-direction:column;gap:14px;"></div>
</div>

<script>
const DATA = __DATA_JSON__;

(function () {
  const CELL_COLORS = {
    "A_t35_p-0.5": "#f97316",
    "A_t35_p0.0":  "#fbbf24",
    "A_t35_p1.0":  "#94a3b8",
    "A_t35_p2.0":  "#38bdf8",
    "A_t35_p2.5":  "#6366f1",
    "A_t55_p0.0":  "#f43f5e",
    "A_t55_p1.0":  "#fb7185",
    "A_t55_p2.0":  "#e879f9",
    "B_pareto_p0.0": "#a3e635",
    "B_pareto_p1.0": "#2dd4bf",
    "B_pareto_p2.0": "#34d399",
    "B_pareto_p2.5": "#22d3ee",
  };

  const BLOCK_COLORS = {
    "A_t35": "#38bdf8",
    "A_t55": "#f43f5e",
    "B_pareto": "#34d399",
  };

  const BLOCK_LABELS = {
    "A_t35": "Block A: Tax 35% (NGDP 4%, 10% RRR, IOR Off)",
    "A_t55": "Block A: Tax 55% (NGDP 4%, 10% RRR, IOR Off)",
    "B_pareto": "Block B: Pareto (NGDP 6%, Tax 55%, Sterilized IOR, 0% RRR, 2× Pantry)",
  };

  const STAT_LABELS = {
    "t35_flat_vs_std": "Block A (35%): Flat (0.0) − Standard (1.0)",
    "t35_steep_vs_flat": "Block A (35%): Postwar Steep (2.0) − Flat (0.0)",
    "t35_ultra_vs_flat": "Block A (35%): Ultra Steep (2.5) − Flat (0.0)",
    "t35_steep_vs_std": "Block A (35%): Postwar Steep (2.0) − Standard (1.0)",
    "t35_ultra_vs_std": "Block A (35%): Ultra Steep (2.5) − Standard (1.0)",
    "t35_regr_vs_steep": "Block A (35%): Regressive (-0.5) − Steep (2.0)",
    "t35_regr_vs_flat": "Block A (35%): Regressive (-0.5) − Flat (0.0)",
    "t35_regr_vs_std": "Block A (35%): Regressive (-0.5) − Standard (1.0)",
    "t55_flat_vs_std": "Block A (55%): Flat (0.0) − Standard (1.0)",
    "t55_steep_vs_flat": "Block A (55%): Steep (2.0) − Flat (0.0)",
    "t55_steep_vs_std": "Block A (55%): Steep (2.0) − Standard (1.0)",
    "t55_vs_t35_flat": "Tax Level: 55% Flat − 35% Flat",
    "t55_vs_t35_std": "Tax Level: 55% Standard − 35% Standard",
    "t55_vs_t35_steep": "Tax Level: 55% Steep − 35% Steep",
    "pareto_flat_vs_std": "Block B (Pareto): Flat (0.0) − Standard (1.0)",
    "pareto_steep_vs_flat": "Block B (Pareto): Steep (2.0) − Flat (0.0)",
    "pareto_ultra_vs_flat": "Block B (Pareto): Ultra (2.5) − Flat (0.0)",
    "pareto_steep_vs_std": "Block B (Pareto): Steep (2.0) − Standard (1.0)",
    "pareto_ultra_vs_std": "Block B (Pareto): Ultra (2.5) − Standard (1.0)",
    "pareto_p0_vs_A_t55_p0": "Pareto vs Block A (55% Flat): Block B − Block A",
    "pareto_p1_vs_A_t55_p1": "Pareto vs Block A (55% Std): Block B − Block A",
    "pareto_p2_vs_A_t55_p2": "Pareto vs Block A (55% Steep): Block B − Block A",
    "pareto_p1_vs_A_t35_p1": "Pareto Std (55%) − Baseline 35% Standard",
    "pareto_p2_vs_A_t35_p1": "Pareto Steep (55%) − Baseline 35% Standard",
  };

  const STAT_METRIC_ROWS = [
    ["tax_rev_gdp_avg_pct", "Avg Tax / GDP (%)", "pp", 2],
    ["eff_tax_q1_avg_pct", "Bottom 20% Eff. Tax (Q1)", "pp", 2],
    ["eff_tax_q5_avg_pct", "Top 20% Eff. Tax (Q5)", "pp", 2],
    ["tax_q5_minus_q1_avg_pp", "Q5 − Q1 Spread", "pp", 2],
    ["wealth_gini_end", "Year-100 Wealth Gini", "", 4],
    ["top1_wealth_share_end_pct", "Top-1% Wealth Share", "pp", 2],
    ["real_ubi_per_adult_avg", "Avg Real UBI / Adult ($)", "", 2],
    ["pub_debt_gdp_end_pct", "End Pub Debt / GDP", "pp", 1],
    ["specialist_work_hours_avg", "Specialist Work Hours (MED+ENG)", "", 4],
    ["unemp_rate_avg_pct", "Avg Unemployment", "pp", 2],
    ["corp_bond_yield_avg_pct", "Avg Corp Bond Yield", "pp", 2],
    ["bond_share_of_firm_debt_end_pct", "Corp Bond Share of Firm Debt", "pp", 1],
    ["bank_failures_total", "Total Bank Failures (100y)", "", 1],
    ["homeownership_end_pct", "End Homeownership", "pp", 1],
    ["cores_end_pct", "End Co-Residence", "pp", 1],
    ["mean_tfp_end", "Economy Mean TFP (End)", "", 3],
    ["med_frontier_tfp_end", "Med Frontier TFP (End)", "", 3],
    ["farm_frontier_tfp_end", "Farm Frontier TFP (End)", "", 3],
    ["souls_end", "Year-100 Living Souls", "", 1],
    ["souls_max", "Century Peak Souls", "", 1],
    ["births_total", "Total Century Births", "", 0],
    ["le_end_yrs", "LE End (Y97–100)", "y", 2],
    ["le_last5y_avg_yrs", "LE Last 5y Avg", "y", 2],
    ["le_median_yrs", "LE Century Median", "y", 2],
    ["le_max_yrs", "LE Century Peak", "y", 2],
    ["famine_quarters", "Famine Quarters (of 400)", "q", 1],
    ["real_output_per_adult_avg", "CPI-Real Output / Adult ($)", "", 1],
    ["real_gdp_essentials_pa_avg", "Essentials-Real GDP / Adult ($)", "", 1],
    ["gdp_in_staple_food_pa_avg", "Staple Food GDP / Adult (u)", "u", 2],
    ["gdp_in_homes_pa_avg", "Homes GDP / Adult (homes/yr)", "", 3],
    ["cpi_inflation_cagr_pct", "CPI Inflation CAGR", "pp", 2],
    ["ngdp_cagr_pct", "NGDP CAGR", "pp", 2],
  ];

  const SCATTER_METRICS = {
    souls_end: { lbl: "Year-100 Living Population (Souls)", short: "Souls", dec: 0, unit: "", wk: "souls" },
    souls_max: { lbl: "Century Peak Souls", short: "Max Souls", dec: 0, unit: "", wk: "souls_max" },
    le_end_yrs: { lbl: "Year-100 Life Expectancy (Y97–100, yrs)", short: "LE_end", dec: 1, unit: "y", wk: "le_end" },
    le_last5y_avg_yrs: { lbl: "Last-5y Smoothed LE (Y96–100, yrs)", short: "LE_5y", dec: 1, unit: "y", wk: "le_5y" },
    le_max_yrs: { lbl: "Century Peak Life Expectancy (yrs)", short: "LE_max", dec: 1, unit: "y", wk: "le_max" },
    le_median_yrs: { lbl: "Century Median Life Expectancy (yrs)", short: "LE_med", dec: 1, unit: "y", wk: "le_med" },
    wealth_gini_end: { lbl: "Year-100 Wealth Gini", short: "Gini", dec: 4, unit: "", wk: "gini" },
    med_frontier_tfp_end: { lbl: "Year-100 Medicine Frontier TFP", short: "MedTFP", dec: 3, unit: "", wk: "med_tfp" },
    mean_tfp_end: { lbl: "Year-100 Economy Mean TFP", short: "Mean TFP", dec: 3, unit: "", wk: "tfp" },
    famine_quarters: { lbl: "Famine Quarters (of 400)", short: "Famines", dec: 1, unit: "q", wk: "fam" },
    bank_failures_total: { lbl: "Total Bank Failures (100y)", short: "Bank Fails", dec: 1, unit: "", wk: "fail" },
    bond_share_of_firm_debt_end_pct: { lbl: "Corp Bond Share of Firm Debt (%)", short: "Bond Share", dec: 1, unit: "%", wk: "bsh" },
    real_gdp_essentials_pa_avg: { lbl: "Essentials-Real GDP / Adult ($)", short: "Ess GDP", dec: 0, unit: "", wk: "y_ess" },
    specialist_work_hours_avg: { lbl: "Specialist Work Hours (MED+ENG)", short: "Spec Hrs", dec: 4, unit: "", wk: "spech" },
  };

  let state = {
    tab: "t1",
    yrIdx: DATA.years.length - 1,
    seedMode: "mean",
    hidden: {},
    blockFilter: "all",
    scX: "souls_end",
    scY: "le_end_yrs",
    scShowSeeds: true,
    sortCol: "souls_end",
    sortAsc: false,
    statKey: "pareto_steep_vs_std",
  };

  function fmtNum(v, dec = 1) {
    if (v === null || v === undefined || Number.isNaN(v)) return "—";
    const av = Math.abs(v);
    if (av >= 1e6) return (v / 1e6).toFixed(2) + "M";
    if (av >= 1e5) return (v / 1e3).toFixed(1) + "k";
    return Number(v).toLocaleString("en-US", { minimumFractionDigits: dec, maximumFractionDigits: dec });
  }
  function fmtSigned(v, dec = 2, suffix = "") {
    if (v === null || v === undefined || Number.isNaN(v)) return "—";
    return (v > 0 ? "+" : "") + fmtNum(v, dec) + suffix;
  }
  function fmtP(p) {
    if (p < 0.0001) return '<span class="sig3">&lt;0.0001***</span>';
    if (p < 0.01) return `<span class="sig3">${p.toFixed(4)}***</span>`;
    if (p < 0.05) return `<span class="sig2">${p.toFixed(4)}**</span>`;
    if (p < 0.10) return `<span class="sig1">${p.toFixed(4)}*</span>`;
    return `<span style="color:var(--muted)">${p.toFixed(4)}</span>`;
  }

  function getTraj(cid, field) {
    const c = DATA.cells[cid];
    if (state.seedMode === "mean") return c.t[field] || [];
    const ts = c.ts[state.seedMode];
    return ts ? (ts[field] || []) : [];
  }

  function visibleCids() {
    return DATA.cell_order.filter((cid) => !state.hidden[cid]);
  }

  function applyBlockPreset(mode) {
    state.blockFilter = mode;
    state.hidden = {};
    if (mode === "A_t35") {
      DATA.cell_order.forEach((cid) => { if (DATA.cells[cid].block !== "A_t35") state.hidden[cid] = true; });
    } else if (mode === "A_t55") {
      DATA.cell_order.forEach((cid) => { if (DATA.cells[cid].block !== "A_t55") state.hidden[cid] = true; });
    } else if (mode === "B_pareto") {
      DATA.cell_order.forEach((cid) => { if (DATA.cells[cid].block !== "B_pareto") state.hidden[cid] = true; });
    } else if (mode === "compare") {
      const keep = new Set(["A_t35_p-0.5", "A_t35_p0.0", "A_t35_p1.0", "A_t35_p2.0", "B_pareto_p0.0", "B_pareto_p1.0", "B_pareto_p2.0", "B_pareto_p2.5"]);
      DATA.cell_order.forEach((cid) => { if (!keep.has(cid)) state.hidden[cid] = true; });
    }
    renderControls();
    render();
  }

  function renderMeta() {
    const m = DATA.meta;
    const badges = [
      `<span class="badge cyan">${m.total_worlds} Century Worlds · ${m.total_quarters.toLocaleString()}q</span>`,
      `<span class="badge">${(m.total_tx / 1e6).toFixed(2)}M Zero-Sum Tx</span>`,
      `<span class="badge ok">Crashes: ${m.total_crashes} · NaN/Inf: ${m.total_nan_inf} · Zombies: ${m.total_zombie_bank_qtrs}</span>`,
      `<span class="badge ok">Max SFC Drift: $${(m.max_sfc_drift_cents / 100).toFixed(2)}</span>`,
      `<span class="badge gold">Pivot r_pivot = ${Number(m.tax_progressivity_pivot).toFixed(3)} · 2× Staple Pantry</span>`,
      `<span class="badge purple">Runtime: ${(m.runtime_sec / 60).toFixed(2)} min (12 cores)</span>`,
    ];
    document.getElementById("metaBadges").innerHTML = badges.join("");
  }

  function renderControls() {
    const presets = [
      ["all", "All 12 Cells"],
      ["A_t35", "Block A: 35% Sweep (5)"],
      ["A_t55", "Block A: 55% Sweep (3)"],
      ["B_pareto", "Block B: Pareto Frontier (4)"],
      ["compare", "Key Contrast (8)"],
    ];
    document.getElementById("blockFilterBar").innerHTML =
      `<span style="color:var(--muted);font-size:0.73rem;font-weight:600;">Group Preset:</span>` +
      presets.map(([k, l]) => `<button class="pill-btn blk-btn ${state.blockFilter === k ? 'active' : ''}" data-blk="${k}">${l}</button>`).join("");
    document.querySelectorAll(".blk-btn").forEach((b) => {
      b.addEventListener("click", () => applyBlockPreset(b.getAttribute("data-blk")));
    });

    document.getElementById("cellBar").innerHTML = DATA.cell_order.map((cid) => {
      const c = DATA.cells[cid];
      const off = !!state.hidden[cid];
      return `<button class="arr-chip ${off ? 'off' : ''}" data-cid="${cid}" title="${c.lbl}">
        <span class="arr-dot" style="background:${CELL_COLORS[cid]}"></span>${c.short}
      </button>`;
    }).join("");
    document.querySelectorAll(".arr-chip").forEach((el) => {
      el.addEventListener("click", () => {
        const cid = el.getAttribute("data-cid");
        state.hidden[cid] = !state.hidden[cid];
        state.blockFilter = "custom";
        renderControls();
        render();
      });
    });
  }

  // Sweep curve SVG: x = tax_progressivity (-0.5 .. 2.5), y = metric across Block A 35%, Block A 55%, Block B Pareto
  function renderSweepCard(cfg) {
    const W = 430, H = 225;
    const pad = { l: 52, r: 16, t: 16, b: 30 };
    const pw = W - pad.l - pad.r;
    const ph = H - pad.t - pad.b;
    const pMin = -0.5, pMax = 2.5;
    const xOf = (p) => pad.l + ((p - pMin) / (pMax - pMin)) * pw;

    let yMin = Infinity, yMax = -Infinity;
    cfg.curves.forEach((cv) => {
      cv.pts.forEach((pt) => {
        if (Number.isFinite(pt.y)) {
          if (pt.y < yMin) yMin = pt.y;
          if (pt.y > yMax) yMax = pt.y;
        }
      });
    });
    if (cfg.zeroLine) { yMin = Math.min(yMin, 0); yMax = Math.max(yMax, 0); }
    if (!Number.isFinite(yMin) || yMin === yMax) { yMin = 0; yMax = 1; }
    const sp = yMax - yMin || 1;
    yMin -= sp * 0.10;
    yMax += sp * 0.12;
    const yOf = (y) => pad.t + ph - ((y - yMin) / (yMax - yMin)) * ph;

    let svg = `<svg class="scatter" viewBox="0 0 ${W} ${H}">`;
    for (let k = 0; k <= 4; k++) {
      const yv = yMin + (k / 4) * (yMax - yMin);
      const yy = yOf(yv);
      svg += `<line x1="${pad.l}" y1="${yy.toFixed(1)}" x2="${W - pad.r}" y2="${yy.toFixed(1)}" stroke="rgba(148,163,184,0.13)"/>`;
      svg += `<text x="${pad.l - 6}" y="${(yy + 3).toFixed(1)}" fill="#94a3b8" font-size="9.5" text-anchor="end" font-family="ui-monospace,Menlo,monospace">${fmtNum(yv, cfg.dec)}${cfg.unit || ""}</text>`;
    }
    [-0.5, 0.0, 1.0, 2.0, 2.5].forEach((pv) => {
      const xx = xOf(pv);
      svg += `<line x1="${xx.toFixed(1)}" y1="${pad.t}" x2="${xx.toFixed(1)}" y2="${H - pad.b}" stroke="rgba(148,163,184,${pv === 1.0 ? '0.26' : '0.09'})" ${pv === 1.0 ? 'stroke-dasharray="3 3"' : ''}/>`;
      svg += `<text x="${xx.toFixed(1)}" y="${H - 10}" fill="${pv === 1.0 ? '#f8fafc' : '#94a3b8'}" font-size="9.5" text-anchor="middle" font-family="ui-monospace,Menlo,monospace">${pv === 0 ? '0.0' : pv.toFixed(1)}</text>`;
    });

    cfg.curves.forEach((cv) => {
      const ptsStr = cv.pts.map((pt) => `${xOf(pt.p).toFixed(1)},${yOf(pt.y).toFixed(1)}`).join(" ");
      svg += `<polyline fill="none" stroke="${cv.color}" stroke-width="2.3" ${cv.dash ? `stroke-dasharray="${cv.dash}"` : ''} points="${ptsStr}"/>`;
      cv.pts.forEach((pt) => {
        const cx = xOf(pt.p), cy = yOf(pt.y);
        svg += `<circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="4.0" fill="${cv.color}" stroke="#0b101b" stroke-width="1.3"><title>${cv.name} (p=${pt.p}): ${fmtNum(pt.y, cfg.dec)}${cfg.unit || ""}</title></circle>`;
      });
    });
    svg += `</svg>`;

    const legend = cfg.curves.map((cv) => {
      const last = cv.pts[cv.pts.length - 1];
      const first = cv.pts[0];
      return `<span class="leg-item"><span class="leg-sw" style="background:${cv.color}"></span><span>${cv.short}: <strong class="mono">${fmtNum(first.y, cfg.dec)}→${fmtNum(last.y, cfg.dec)}${cfg.unit || ""}</strong></span></span>`;
    }).join("");

    return `<div class="card">
      <div class="chart-head"><h3>${cfg.title}</h3><span class="sub" style="margin:0;">${cfg.sub || ""}</span></div>
      <div class="legend">${legend}</div>
      ${svg}
    </div>`;
  }

  function renderTimeChart(cfg) {
    const W = 580, H = 248;
    const pad = { l: 58, r: 16, t: 16, b: 28 };
    const pw = W - pad.l - pad.r;
    const ph = H - pad.t - pad.b;
    const ys = DATA.years;
    const n = ys.length;
    const curIdx = state.yrIdx;

    let yMin = Infinity, yMax = -Infinity;
    cfg.series.forEach((s) => {
      s.vals.forEach((v) => {
        if (Number.isFinite(v)) {
          if (v < yMin) yMin = v;
          if (v > yMax) yMax = v;
        }
      });
    });
    if (cfg.zeroLine) { yMin = Math.min(yMin, 0); yMax = Math.max(yMax, 0); }
    if (!Number.isFinite(yMin) || yMin === yMax) { yMin = 0; yMax = 1; }
    const span = yMax - yMin || 1;
    yMin -= span * 0.06;
    yMax += span * 0.08;

    const xOf = (i) => pad.l + (i / (n - 1)) * pw;
    const yOf = (v) => pad.t + ph - ((v - yMin) / (yMax - yMin)) * ph;

    let svg = `<svg class="chart" data-chart="ts" viewBox="0 0 ${W} ${H}">`;
    for (let k = 0; k <= 4; k++) {
      const v = yMin + (k / 4) * (yMax - yMin);
      const yy = yOf(v);
      const dec = cfg.dec !== undefined ? cfg.dec : (span < 4 ? 2 : (span < 30 ? 1 : 0));
      svg += `<line x1="${pad.l}" y1="${yy.toFixed(1)}" x2="${W - pad.r}" y2="${yy.toFixed(1)}" stroke="rgba(148,163,184,0.13)"/>`;
      svg += `<text x="${pad.l - 6}" y="${(yy + 3).toFixed(1)}" fill="#94a3b8" font-size="10" text-anchor="end" font-family="ui-monospace,Menlo,monospace">${fmtNum(v, dec)}${cfg.unit || ""}</text>`;
    }
    [0, 9, 24, 49, 74, 99].forEach((idx) => {
      const x = xOf(idx);
      svg += `<line x1="${x.toFixed(1)}" y1="${pad.t}" x2="${x.toFixed(1)}" y2="${H - pad.b}" stroke="rgba(148,163,184,0.08)"/>`;
      svg += `<text x="${x.toFixed(1)}" y="${H - 8}" fill="#94a3b8" font-size="10" text-anchor="middle" font-family="ui-monospace,Menlo,monospace">Y${ys[idx]}</text>`;
    });

    cfg.series.forEach((s) => {
      const pts = s.vals.map((v, i) => `${xOf(i).toFixed(1)},${yOf(v).toFixed(1)}`).join(" ");
      const isB = DATA.cells[s.cid] && DATA.cells[s.cid].block === "B_pareto";
      svg += `<polyline fill="none" stroke="${s.color}" stroke-width="${isB ? 2.4 : 1.8}" ${s.dash ? `stroke-dasharray="${s.dash}"` : ''} points="${pts}"/>`;
    });

    const cx = xOf(curIdx);
    svg += `<line x1="${cx.toFixed(1)}" y1="${pad.t}" x2="${cx.toFixed(1)}" y2="${H - pad.b}" stroke="#f8fafc" stroke-opacity="0.5" stroke-width="1.2" stroke-dasharray="3 3"/>`;
    cfg.series.forEach((s) => {
      const v = s.vals[curIdx];
      if (v === undefined) return;
      svg += `<circle cx="${cx.toFixed(1)}" cy="${yOf(v).toFixed(1)}" r="3.4" fill="${s.color}" stroke="#0b101b" stroke-width="1.1"/>`;
    });
    svg += `</svg>`;

    const legend = cfg.series.map((s) => {
      const v = s.vals[curIdx];
      return `<span class="leg-item"><span class="leg-sw" style="background:${s.color}"></span><span>${s.short}: <strong class="mono">${fmtNum(v, cfg.dec ?? 1)}${cfg.unit || ""}</strong></span></span>`;
    }).join("");

    return `<div class="card">
      <div class="chart-head"><h3>${cfg.title}</h3><span class="sub" style="margin:0;">${cfg.sub || ""}</span></div>
      <div class="legend">${legend}</div>
      ${svg}
    </div>`;
  }

  function renderScatterCard(cids) {
    const mx = SCATTER_METRICS[state.scX];
    const my = SCATTER_METRICS[state.scY];
    const W = 740, H = 370;
    const pad = { l: 64, r: 28, t: 22, b: 44 };
    const pw = W - pad.l - pad.r;
    const ph = H - pad.t - pad.b;

    const pts = cids.map((cid) => ({
      cid,
      x: DATA.cells[cid].m[state.scX],
      y: DATA.cells[cid].m[state.scY],
      col: CELL_COLORS[cid],
      short: DATA.cells[cid].short,
      lbl: DATA.cells[cid].lbl,
      block: DATA.cells[cid].block,
    }));

    const seedPts = [];
    if (state.scShowSeeds) {
      DATA.worlds.forEach((w) => {
        if (!cids.includes(w.cid)) return;
        seedPts.push({
          cid: w.cid, seed: w.seed,
          x: w[mx.wk], y: w[my.wk],
          col: CELL_COLORS[w.cid],
        });
      });
    }

    const allX = pts.map((p) => p.x).concat(seedPts.map((p) => p.x));
    const allY = pts.map((p) => p.y).concat(seedPts.map((p) => p.y));
    let xMin = Math.min(...allX), xMax = Math.max(...allX);
    let yMin = Math.min(...allY), yMax = Math.max(...allY);
    const xSp = xMax - xMin || 1, ySp = yMax - yMin || 1;
    xMin -= xSp * 0.08; xMax += xSp * 0.12;
    yMin -= ySp * 0.08; yMax += ySp * 0.12;

    const xOf = (x) => pad.l + ((x - xMin) / (xMax - xMin)) * pw;
    const yOf = (y) => pad.t + ph - ((y - yMin) / (yMax - yMin)) * ph;

    let svg = `<svg class="scatter" viewBox="0 0 ${W} ${H}">`;
    for (let k = 0; k <= 4; k++) {
      const yv = yMin + (k / 4) * (yMax - yMin);
      const yy = yOf(yv);
      svg += `<line x1="${pad.l}" y1="${yy.toFixed(1)}" x2="${W - pad.r}" y2="${yy.toFixed(1)}" stroke="rgba(148,163,184,0.13)"/>`;
      svg += `<text x="${pad.l - 8}" y="${(yy + 3).toFixed(1)}" fill="#94a3b8" font-size="10" text-anchor="end" font-family="ui-monospace,Menlo,monospace">${fmtNum(yv, my.dec)}${my.unit}</text>`;

      const xv = xMin + (k / 4) * (xMax - xMin);
      const xx = xOf(xv);
      svg += `<line x1="${xx.toFixed(1)}" y1="${pad.t}" x2="${xx.toFixed(1)}" y2="${H - pad.b}" stroke="rgba(148,163,184,0.10)"/>`;
      svg += `<text x="${xx.toFixed(1)}" y="${H - pad.b + 15}" fill="#94a3b8" font-size="10" text-anchor="middle" font-family="ui-monospace,Menlo,monospace">${fmtNum(xv, mx.dec)}${mx.unit}</text>`;
    }
    svg += `<text x="${pad.l + pw / 2}" y="${H - 6}" fill="#cbd5e1" font-size="11" font-weight="600" text-anchor="middle">${mx.lbl}</text>`;
    svg += `<text x="14" y="${pad.t + ph / 2}" fill="#cbd5e1" font-size="11" font-weight="600" text-anchor="middle" transform="rotate(-90 14 ${pad.t + ph / 2})">${my.lbl}</text>`;

    // Milestone guides if plotting Souls vs LE
    if (state.scX === "souls_end" && 3000 >= xMin && 3000 <= xMax) {
      const x3k = xOf(3000);
      svg += `<line x1="${x3k.toFixed(1)}" y1="${pad.t}" x2="${x3k.toFixed(1)}" y2="${H - pad.b}" stroke="#34d399" stroke-opacity="0.45" stroke-dasharray="5 4"/>`;
      svg += `<text x="${(x3k - 4).toFixed(1)}" y="${pad.t + 12}" fill="#34d399" font-size="9.5" text-anchor="end" font-family="ui-monospace,Menlo,monospace">3,000 Souls</text>`;
    }
    if ((state.scY === "le_end_yrs" || state.scY === "le_max_yrs") && 95 >= yMin && 95 <= yMax) {
      const y95 = yOf(95);
      svg += `<line x1="${pad.l}" y1="${y95.toFixed(1)}" x2="${W - pad.r}" y2="${y95.toFixed(1)}" stroke="#22d3ee" stroke-opacity="0.50" stroke-dasharray="5 4"/>`;
      svg += `<text x="${W - pad.r - 4}" y="${(y95 - 4).toFixed(1)}" fill="#22d3ee" font-size="9.5" text-anchor="end" font-family="ui-monospace,Menlo,monospace">95y LE Milestone</text>`;
    }

    seedPts.forEach((sp) => {
      const cx = xOf(sp.x), cy = yOf(sp.y);
      svg += `<circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="4.0" fill="${sp.col}" fill-opacity="0.48" stroke="${sp.col}" stroke-width="1"><title>${DATA.cells[sp.cid].short} (Seed ${sp.seed}): ${mx.short}=${fmtNum(sp.x, mx.dec)}${mx.unit}, ${my.short}=${fmtNum(sp.y, my.dec)}${my.unit}</title></circle>`;
      if ((state.scX === "souls_end" && sp.x >= 3300) || (state.scY === "le_end_yrs" && sp.y >= 90)) {
        svg += `<text x="${(cx + 6).toFixed(1)}" y="${(cy + 3).toFixed(1)}" fill="${sp.col}" font-size="9.5" font-family="ui-monospace,Menlo,monospace">${DATA.cells[sp.cid].short.split(" ")[1] || sp.cid} s${sp.seed}</text>`;
      }
    });

    pts.forEach((p) => {
      const cx = xOf(p.x), cy = yOf(p.y);
      const r = p.block === "B_pareto" ? 7.5 : 6.0;
      svg += `<circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${r}" fill="${p.col}" stroke="#0b101b" stroke-width="1.8"><title>${p.lbl} (3-Seed Mean): ${mx.short}=${fmtNum(p.x, mx.dec)}${mx.unit}, ${my.short}=${fmtNum(p.y, my.dec)}${my.unit}</title></circle>`;
      svg += `<text x="${(cx + 9).toFixed(1)}" y="${(cy + 3.5).toFixed(1)}" fill="#f1f5f9" font-size="10" font-weight="600">${p.short}</text>`;
    });
    svg += `</svg>`;

    const opts = Object.entries(SCATTER_METRICS).map(([k, v]) => `<option value="${k}">${v.lbl}</option>`).join("");
    return `<div class="card">
      <div class="chart-head">
        <h2>Interactive Century Tradeoff &amp; Pareto Frontier Scatter</h2>
        <div class="pill-group">
          <label style="font-size:0.74rem;color:var(--muted);">X: <select class="ctrl-sel" id="scXSel">${opts}</select></label>
          <label style="font-size:0.74rem;color:var(--muted);">Y: <select class="ctrl-sel" id="scYSel">${opts}</select></label>
          <button class="pill-btn ${state.scShowSeeds ? 'active' : ''}" id="scSeedsToggle">${state.scShowSeeds ? 'Seeds: ON' : 'Seeds: OFF'}</button>
        </div>
      </div>
      ${svg}
      <div class="sub">Large circles = 3-seed means; translucent dots = individual matched century worlds {101, 202, 303}. Hover any point for exact figures.</div>
    </div>`;
  }

  function makeBlockCurves(metricKey, extraSeries) {
    const blocks = [
      { key: "A_t35", short: "A 35%", name: BLOCK_LABELS.A_t35, color: BLOCK_COLORS.A_t35, cids: ["A_t35_p-0.5", "A_t35_p0.0", "A_t35_p1.0", "A_t35_p2.0", "A_t35_p2.5"] },
      { key: "A_t55", short: "A 55%", name: BLOCK_LABELS.A_t55, color: BLOCK_COLORS.A_t55, cids: ["A_t55_p0.0", "A_t55_p1.0", "A_t55_p2.0"] },
      { key: "B_pareto", short: "B Pareto", name: BLOCK_LABELS.B_pareto, color: BLOCK_COLORS.B_pareto, cids: ["B_pareto_p0.0", "B_pareto_p1.0", "B_pareto_p2.0", "B_pareto_p2.5"] },
    ];
    const out = blocks.map((b) => ({
      short: b.short,
      name: b.name,
      color: b.color,
      pts: b.cids.map((cid) => ({ p: DATA.cells[cid].p, y: DATA.cells[cid].m[metricKey] })),
    }));
    if (extraSeries) out.push(...extraSeries);
    return out;
  }

  function renderTab1() {
    const c_a35_m = DATA.cells["A_t35_p-0.5"].m;
    const c_bp2 = DATA.cells["B_pareto_p2.0"].m;
    const c_bp25 = DATA.cells["B_pareto_p2.5"].m;
    const c_bp1 = DATA.cells["B_pareto_p1.0"].m;

    const kpis = `<div class="kpi-grid">
      <div class="kpi"><div class="k-lbl">Century Revenue Neutrality</div><div class="k-val" style="color:#38bdf8;">21.2%–22.2%</div><div class="k-note">Block A 35% Tax/GDP across p ∈ [-0.5, 2.5] (1.0pp span! Block B: 34.5%–35.4%)</div></div>
      <div class="kpi"><div class="k-lbl">Realized Q5 − Q1 Spread</div><div class="k-val" style="color:#c084fc;">-5.3 → +42.5pp</div><div class="k-note">Exact +0.0pp at Flat (p=0.0); 9.8% Q1 vs 52.3% Q5 in Pareto Ultra (2.5)</div></div>
      <div class="kpi"><div class="k-lbl">Lowest Wealth Inequality</div><div class="k-val" style="color:#34d399;">Gini ${c_bp25.wealth_gini_end.toFixed(4)}</div><div class="k-note">B_pareto_p2.5 (Top-1% share just ${c_bp25.top1_wealth_share_end_pct.toFixed(1)}%) vs 0.6917 in A_t35_p2.5</div></div>
      <div class="kpi"><div class="k-lbl">Population Champion (Mean)</div><div class="k-val" style="color:#34d399;">${fmtNum(c_bp2.souls_end, 0)} Souls</div><div class="k-note">B_pareto_p2.0 (+1,112 vs Std p=0.054*; Seed 303 hits 3,409; A_t35_p-0.5 = 2,870)</div></div>
      <div class="kpi"><div class="k-lbl">Peak Individual LE Milestone</div><div class="k-val" style="color:#22d3ee;">96.0y LE (97.4y Max)</div><div class="k-note">B_pareto_p2.5 Seed 303 (2,778 souls, MedTFP 2.55); Block A leader: A_t35_p-0.5 (80.6y)</div></div>
      <div class="kpi"><div class="k-lbl">Science / Innovation Peak</div><div class="k-val" style="color:#fbbf24;">MedTFP ${c_bp1.med_frontier_tfp_end.toFixed(3)}</div><div class="k-note">B_pareto_p1.0 (Mean TFP ${c_bp1.mean_tfp_end.toFixed(3)}, FarmTFP ${c_bp1.farm_frontier_tfp_end.toFixed(3)}, CPI Y/ad $${fmtNum(c_bp1.real_output_per_adult_avg, 0)})</div></div>
    </div>`;

    const q1q5Curves = [
      { short: "A35 Q5", name: "Block A 35% Top 20% (Q5)", color: "#38bdf8", pts: ["A_t35_p-0.5", "A_t35_p0.0", "A_t35_p1.0", "A_t35_p2.0", "A_t35_p2.5"].map((id) => ({ p: DATA.cells[id].p, y: DATA.cells[id].m.eff_tax_q5_avg_pct })) },
      { short: "A35 Q1", name: "Block A 35% Bottom 20% (Q1)", color: "#38bdf8", dash: "5 3", pts: ["A_t35_p-0.5", "A_t35_p0.0", "A_t35_p1.0", "A_t35_p2.0", "A_t35_p2.5"].map((id) => ({ p: DATA.cells[id].p, y: DATA.cells[id].m.eff_tax_q1_avg_pct })) },
      { short: "Pareto Q5", name: "Block B Pareto Top 20% (Q5)", color: "#34d399", pts: ["B_pareto_p0.0", "B_pareto_p1.0", "B_pareto_p2.0", "B_pareto_p2.5"].map((id) => ({ p: DATA.cells[id].p, y: DATA.cells[id].m.eff_tax_q5_avg_pct })) },
      { short: "Pareto Q1", name: "Block B Pareto Bottom 20% (Q1)", color: "#34d399", dash: "5 3", pts: ["B_pareto_p0.0", "B_pareto_p1.0", "B_pareto_p2.0", "B_pareto_p2.5"].map((id) => ({ p: DATA.cells[id].p, y: DATA.cells[id].m.eff_tax_q1_avg_pct })) },
    ];

    const grid = `<div class="grid-3">
      ${renderSweepCard({ title: "1. Century Avg Tax / GDP (%) — Revenue Pivot", sub: "Flat across p ∈ [-0.5, 2.5]", unit: "%", dec: 1, curves: makeBlockCurves("tax_rev_gdp_avg_pct") })}
      ${renderSweepCard({ title: "2. Q5 (Top 20%) vs. Q1 (Bot 20%) Eff. Tax %", sub: "Solid = Q5 · Dashed = Q1", unit: "%", dec: 1, curves: q1q5Curves })}
      ${renderSweepCard({ title: "3. Year-100 Wealth Gini", sub: "B_pareto_p2.5 = 0.318 vs A_t35_p2.5 = 0.692", unit: "", dec: 3, curves: makeBlockCurves("wealth_gini_end") })}
      ${renderSweepCard({ title: "4. Specialist Work Hours (MEDICAL + ENG)", sub: "Backward-bending labor supply!", unit: "", dec: 3, curves: makeBlockCurves("specialist_work_hours_avg") })}
      ${renderSweepCard({ title: "5. Corporate Bond Share of Firm Debt (%)", sub: "Moderate-wealth savers fund bonds", unit: "%", dec: 1, curves: makeBlockCurves("bond_share_of_firm_debt_end_pct") })}
      ${renderSweepCard({ title: "6. Year-100 Life Expectancy (Y97–100, yrs)", sub: "Regressive wins A-35%; Ultra wins Block B", unit: "y", dec: 1, curves: makeBlockCurves("le_end_yrs") })}
      ${renderSweepCard({ title: "7. Year-100 Living Population (Souls)", sub: "B_pareto_p2.0 = 2,942 · A_t35_p-0.5 = 2,870", unit: "", dec: 0, curves: makeBlockCurves("souls_end") })}
      ${renderSweepCard({ title: "8. Medicine Frontier TFP (Year 100)", sub: "Block B Pareto dominates science R&D", unit: "", dec: 2, curves: makeBlockCurves("med_frontier_tfp_end") })}
      ${renderSweepCard({ title: "9. Essentials-Real GDP / Adult (50/50 Food+Home)", sub: "Steep brackets lift home affordability", unit: "", dec: 0, curves: makeBlockCurves("real_gdp_essentials_pa_avg") })}
    </div>`;

    const callout = `<div class="callout green">
      <strong>Core Discovery — Tax Progressivity Is Regime-Dependent (Not Monotonic!):</strong>
      <ul class="diff-list">
        <li><strong>Moderate Tax (35%) + Tight Credit (NGDP 4%, 10% RRR, IOR Off):</strong> Flatter / regressive brackets (<code>p = -0.5</code> to <code>0.0</code>) lead population (<strong>2,870</strong> souls, +731 vs Flat <code>p=0.025**</code>), longevity (<strong>80.6y</strong> LE, 77.0y median <code>p=0.050**</code> vs Std), lowest famines (<strong>68.3q</strong>), lowest bond yields (15.6%), and peak Block A TFP (<strong>2.042</strong> at Flat), while <code>p = 2.5</code> starves farm investment (113.3 famines, 56.1y LE, −3.50u staple food/ad <code>p=0.011**</code>).</li>
        <li><strong>High Tax (55%) + Abundant Credit (Block B Pareto: NGDP 6%, Sterilized IOR, 0% RRR, 2× Pantry):</strong> Steep progressivity (<code>p = 2.0</code>) flips to the <strong>#1 population engine across all 36 worlds</strong> (<strong>2,942</strong> mean souls, Seed 303 = <strong>3,409</strong>, 4,182 births <code>p=0.021**</code> vs Flat, +1,112 souls vs Std <code>p=0.054*</code>) by shielding working families from a 36% flat tax (Q1 drops 36.2% → 15.8%).</li>
        <li><strong>Backward-Bending Specialist Labor Supply &amp; Corporate Bond Shift:</strong> Raising progressivity from <code>0.0 → 2.0</code> boosts corporate bond financing (+23.6 pp at 35%, +26.8 pp at 55% <code>p=0.037**</code>) as moderate-wealth households accumulate investable savings, and keeps specialist work hours high via the income effect; only at <code>p = 2.5</code> under 55% tax (<code>83.2%</code> top marginal rate) does the substitution effect win, cutting specialist hours <code>−0.023</code> (<code>p=0.022**</code>) and TFP <code>−0.217</code> (<code>p=0.028**</code>) while compressing Wealth Gini to an extraordinary <strong>0.3183</strong> (Top-1% just <strong>4.5%</strong>).</li>
      </ul>
    </div>`;

    return kpis + callout + grid;
  }

  function renderTab2() {
    const paretoCids = ["B_pareto_p0.0", "B_pareto_p1.0", "B_pareto_p2.0", "B_pareto_p2.5"];
    const cmpCids = ["A_t35_p1.0", "A_t55_p1.0", ...paretoCids];

    const milestoneRows = [
      ["B_pareto_p2.5", 303, "95+y LE Breakthrough", "LE_end = 95.97y (LE_5y 95.54y, LE_max 97.4y), 2,778 souls, MedTFP 2.553, Gini 0.365"],
      ["B_pareto_p2.0", 303, "3,000+ Souls Pareto Peak", "3,409 Year-100 souls (max 3,416), LE_max 86.0y, 97.0 mean famines, 12.7 bank fails"],
      ["A_t35_p-0.5", 303, "3,000+ Souls (Block A)", "3,425 Year-100 souls (largest single world), LE_end 85.33y, 69 famines"],
      ["B_pareto_p2.0", 202, "Balanced High-Pop + Low-Gini", "2,991 Year-100 souls, LE_end 79.10y, 69 famines, Wealth Gini 0.323"],
      ["B_pareto_p1.0", 101, "TFP & Science Frontier", "Mean TFP 4.069, MedTFP 2.484, LE_max 92.7y, 75.0% corporate bond share"],
      ["B_pareto_p0.0", 303, "High-Science Flat Pareto", "Mean TFP 4.032, MedTFP 2.491, LE_max 93.2y, 2,409 souls (late Y98–100 famine dip)"],
    ].map(([cid, seed, tag, desc]) => `<tr>
      <td><span class="arr-dot" style="background:${CELL_COLORS[cid]};margin-right:6px;"></span><strong>${DATA.cells[cid].short}</strong></td>
      <td class="mono">${seed}</td>
      <td style="text-align:left;font-weight:600;color:#34d399;">${tag}</td>
      <td style="text-align:left;white-space:normal;">${desc}</td>
    </tr>`).join("");

    const charts = `<div class="grid-2">
      ${renderTimeChart({
        title: "Block B Pareto vs. Block A — Living Population (Souls)",
        sub: "Y1..Y100 · B_pareto_p2.0 surges to 2,942 mean souls",
        unit: "", dec: 0,
        series: cmpCids.map((cid) => ({ cid, short: DATA.cells[cid].short, color: CELL_COLORS[cid], dash: cid.startsWith("A_") ? "5 3" : "", vals: getTraj(cid, "souls") })),
      })}
      ${renderTimeChart({
        title: "Block B Pareto vs. Block A — Period Life Expectancy (Years)",
        sub: "Y1..Y100 · Switch to Seed 303 to see 96.0y LE breakthrough",
        unit: "y", dec: 1,
        series: cmpCids.map((cid) => ({ cid, short: DATA.cells[cid].short, color: CELL_COLORS[cid], dash: cid.startsWith("A_") ? "5 3" : "", vals: getTraj(cid, "le_yrs") })),
      })}
      ${renderTimeChart({
        title: "Cumulative Bank Failures — Sterilized IOR + 0% RRR Shield",
        sub: "Block B cuts century bank failures −65% to −74% (7.7–14.0 vs 26–38)",
        unit: "", dec: 1,
        series: cmpCids.map((cid) => ({ cid, short: DATA.cells[cid].short, color: CELL_COLORS[cid], dash: cid.startsWith("A_") ? "5 3" : "", vals: getTraj(cid, "bank_failures_cum") })),
      })}
      ${renderTimeChart({
        title: "Cumulative Famine Quarters (of 400)",
        sub: "2× Staple Pantry + p=2.0 lowers Block B famines to 97.0q",
        unit: "q", dec: 0,
        series: cmpCids.map((cid) => ({ cid, short: DATA.cells[cid].short, color: CELL_COLORS[cid], dash: cid.startsWith("A_") ? "5 3" : "", vals: getTraj(cid, "famine_cum") })),
      })}
    </div>`;

    const milestoneCard = `<div class="card">
      <h2>Record-Breaking Individual Century Worlds (95+y LE &amp; 3,000+ Souls Milestones)</h2>
      <div class="tbl-wrap">
        <table>
          <thead><tr><th>Cell</th><th>Seed</th><th style="text-align:left;">Milestone</th><th style="text-align:left;">Verified Century Telemetry</th></tr></thead>
          <tbody>${milestoneRows}</tbody>
        </table>
      </div>
    </div>`;

    return renderScatterCard(visibleCids()) + charts + milestoneCard;
  }

  function renderTab3() {
    const cids = visibleCids();
    const mkSeries = (field) => cids.map((cid) => ({
      cid,
      short: DATA.cells[cid].short,
      color: CELL_COLORS[cid],
      dash: DATA.cells[cid].block === "A_t55" ? "4 3" : "",
      vals: getTraj(cid, field),
    }));

    return `<div class="callout">
      <strong>Interactive 100-Year Channel Explorer:</strong> Scrub the Year slider above (or click any chart) and toggle between <strong>3-Seed Mean</strong> and individual seeds <strong>{101, 202, 303}</strong> or Group Presets to isolate how progressivity reshapes inequality, TFP, UBI, and multi-numéraire real living standards over a full century.
    </div>
    <div class="grid-2">
      ${renderTimeChart({ title: "Wealth Gini (Year 1 → Year 100)", sub: "B_pareto_p2.5 drives Gini down to 0.318", dec: 3, series: mkSeries("wealth_gini") })}
      ${renderTimeChart({ title: "Living Population (Total Souls)", sub: "B_pareto_p2.0 (2,942) & A_t35_p-0.5 (2,870) lead", dec: 0, series: mkSeries("souls") })}
      ${renderTimeChart({ title: "Period Life Expectancy (Years)", sub: "Sensitive to late-century famine dips vs MedTFP", unit: "y", dec: 1, series: mkSeries("le_yrs") })}
      ${renderTimeChart({ title: "Medicine Frontier TFP (MedTFP)", sub: "Block B Pareto hits 1.87–2.02 (Seed 303 = 2.55)", dec: 3, series: mkSeries("med_tfp") })}
      ${renderTimeChart({ title: "Real Zero-Debt UBI / Adult ($)", sub: "Tax 55% pays $36–$53/qtr real UBI", unit: "", dec: 1, series: mkSeries("real_ubi_pa") })}
      ${renderTimeChart({ title: "Essentials-Real GDP / Adult (50/50 Food+Home)", sub: "Steep progressivity lifts housing-deflated GDP", unit: "", dec: 0, series: mkSeries("real_gdp_essentials_pa") })}
      ${renderTimeChart({ title: "Staple Food GDP / Adult (Units/yr)", sub: "A_t35_p-0.5 leads physical food purchasing power (18.6u)", unit: "u", dec: 1, series: mkSeries("gdp_in_staple_food_pa") })}
      ${renderTimeChart({ title: "Whole Homes GDP / Adult (Homes/yr)", sub: "High-tax steep schedules expand real home affordability", unit: "", dec: 2, series: mkSeries("gdp_in_homes_pa") })}
      ${renderTimeChart({ title: "Specialist Work Hours (MEDICAL + ENG)", sub: "Income effect vs substitution effect at p=2.5", dec: 3, series: mkSeries("specialist_work_hours") })}
      ${renderTimeChart({ title: "Corporate Bond Share of Firm Debt (%)", sub: "Higher after-tax middle wealth deepens bond markets", unit: "%", dec: 1, series: mkSeries("bond_share_pct") })}
    </div>`;
  }

  function renderTab4() {
    const cols = [
      ["short", "Cell", "str", 0],
      ["p", "p", "num", 1],
      ["tax_rev_gdp_avg_pct", "Tax/GDP%", "m", 1],
      ["eff_tax_q1_avg_pct", "Q1%", "m", 1],
      ["eff_tax_q5_avg_pct", "Q5%", "m", 1],
      ["tax_q5_minus_q1_avg_pp", "Q5−Q1", "ms", 1],
      ["wealth_gini_end", "Gini", "m", 4],
      ["specialist_work_hours_avg", "SpecHrs", "m", 4],
      ["bond_share_of_firm_debt_end_pct", "BondSh%", "m", 1],
      ["bank_failures_total", "Fail", "m", 1],
      ["souls_end", "Souls", "m", 0],
      ["souls_max", "MaxS", "m", 0],
      ["le_end_yrs", "LE_end", "m", 1],
      ["le_last5y_avg_yrs", "LE_5y", "m", 1],
      ["le_median_yrs", "LE_med", "m", 1],
      ["med_frontier_tfp_end", "MedTFP", "m", 3],
      ["mean_tfp_end", "TFP", "m", 3],
      ["famine_quarters", "Fam", "m", 1],
      ["real_ubi_per_adult_avg", "UBI", "m", 1],
      ["real_gdp_essentials_pa_avg", "EssGDP", "m", 0],
      ["gdp_in_staple_food_pa_avg", "Food/a", "m", 1],
      ["gdp_in_homes_pa_avg", "Hom/a", "m", 2],
    ];

    const sortedCids = [...DATA.cell_order].sort((a, b) => {
      const ca = DATA.cells[a], cb = DATA.cells[b];
      const va = state.sortCol === "short" ? ca.short : (state.sortCol === "p" ? ca.p : ca.m[state.sortCol]);
      const vb = state.sortCol === "short" ? cb.short : (state.sortCol === "p" ? cb.p : cb.m[state.sortCol]);
      if (typeof va === "string") return state.sortAsc ? va.localeCompare(vb) : vb.localeCompare(va);
      return state.sortAsc ? va - vb : vb - va;
    });

    const ths = cols.map(([k, lbl]) => {
      const arrow = state.sortCol === k ? (state.sortAsc ? " ▲" : " ▼") : "";
      return `<th class="sortable" data-sort="${k}">${lbl}${arrow}</th>`;
    }).join("");

    const bestSouls = Math.max(...DATA.cell_order.map((c) => DATA.cells[c].m.souls_end));
    const bestLe = Math.max(...DATA.cell_order.map((c) => DATA.cells[c].m.le_end_yrs));
    const bestGini = Math.min(...DATA.cell_order.map((c) => DATA.cells[c].m.wealth_gini_end));
    const bestMed = Math.max(...DATA.cell_order.map((c) => DATA.cells[c].m.med_frontier_tfp_end));
    const bestFail = Math.min(...DATA.cell_order.map((c) => DATA.cells[c].m.bank_failures_total));

    const trs = sortedCids.map((cid) => {
      const c = DATA.cells[cid];
      const m = c.m;
      const bStr = `B1–B4: ${c.brackets.map((x) => x.toFixed(1) + "%").join(" / ")}`;
      const tds = cols.map(([k, , kind, dec]) => {
        if (kind === "str") return `<td title="${c.lbl} · ${bStr}"><span class="arr-dot" style="background:${CELL_COLORS[cid]};margin-right:6px;"></span><strong>${c.short}</strong></td>`;
        if (kind === "num") return `<td>${c.p.toFixed(dec)}</td>`;
        const val = m[k];
        let cls = "";
        if ((k === "souls_end" && val === bestSouls) || (k === "le_end_yrs" && val === bestLe) || (k === "wealth_gini_end" && val === bestGini) || (k === "med_frontier_tfp_end" && val === bestMed) || (k === "bank_failures_total" && val === bestFail)) cls = "best-cell";
        const txt = kind === "ms" ? fmtSigned(val, dec) : fmtNum(val, dec);
        return `<td class="${cls}">${txt}</td>`;
      }).join("");
      return `<tr>${tds}</tr>`;
    }).join("");

    const statOpts = Object.entries(STAT_LABELS).map(([k, l]) => `<option value="${k}" ${k === state.statKey ? 'selected' : ''}>${l}</option>`).join("");
    const smap = DATA.stats[state.statKey] || {};
    const statRows = STAT_METRIC_ROWS.map(([mk, lbl, unit, dec]) => {
      const row = smap[mk];
      if (!row) return "";
      const [diff, tstat, pval, n] = row;
      return `<tr>
        <td>${lbl}</td>
        <td>${fmtSigned(diff, dec, unit ? " " + unit : "")}</td>
        <td>${fmtSigned(tstat, 2)}</td>
        <td>${fmtP(pval)}</td>
        <td>${n}</td>
      </tr>`;
    }).join("");

    const worldRows = DATA.worlds.map((w) => `<tr>
      <td><span class="arr-dot" style="background:${CELL_COLORS[w.cid]};margin-right:5px;"></span>${DATA.cells[w.cid].short}</td>
      <td>${w.seed}</td>
      <td>${fmtNum(w.tgdp, 1)}%</td>
      <td>${fmtSigned(w.spd, 1)}</td>
      <td>${w.gini.toFixed(3)}</td>
      <td>${w.spech.toFixed(3)}</td>
      <td>${fmtNum(w.bsh, 1)}%</td>
      <td>${w.fail}</td>
      <td class="${w.souls >= 3000 ? 'best-cell' : ''}">${w.souls}</td>
      <td class="${w.le_end >= 90 ? 'best-cell' : ''}">${fmtNum(w.le_end, 1)}y</td>
      <td>${fmtNum(w.le_max, 1)}y</td>
      <td>${w.med_tfp.toFixed(2)}</td>
      <td>${w.tfp.toFixed(2)}</td>
      <td>${w.fam}</td>
      <td>${fmtNum(w.y_ess, 0)}</td>
      <td>${(w.tx / 1e6).toFixed(2)}M</td>
    </tr>`).join("");

    return `<div class="card">
      <div class="chart-head">
        <h2>Complete 12-Cell Century Summary (3-Seed Means · Click Column Headers to Sort)</h2>
        <span class="sub" style="margin:0;">Hover any cell name for statutory B1–B4 bracket rates · Green = best across all 12 cells</span>
      </div>
      <div class="tbl-wrap"><table><thead><tr>${ths}</tr></thead><tbody>${trs}</tbody></table></div>
    </div>
    <div class="card">
      <div class="chart-head">
        <h2>Exact Paired t-Tests (df = 2 on Matched Seeds {101, 202, 303})</h2>
        <select class="ctrl-sel" id="statSel">${statOpts}</select>
      </div>
      <div class="tbl-wrap"><table>
        <thead><tr><th>Metric</th><th>Mean Diff (A − B)</th><th>Paired t</th><th>Two-Sided p</th><th>n</th></tr></thead>
        <tbody>${statRows}</tbody>
      </table></div>
      <div class="sub" style="margin-top:6px;">Significance: <span class="sig3">*** p &lt; 0.01</span> · <span class="sig2">** p &lt; 0.05</span> · <span class="sig1">* p &lt; 0.10</span>.</div>
    </div>
    <div class="card">
      <h2>All 36 Individual Century Worlds (Full Audit Table · 0 Crashes · $0.00 SFC Drift)</h2>
      <div class="tbl-wrap"><table>
        <thead><tr><th>Cell</th><th>Seed</th><th>Tax/G</th><th>Q5−Q1</th><th>Gini</th><th>SpecH</th><th>Bond%</th><th>Fail</th><th>Souls</th><th>LE_end</th><th>LE_max</th><th>MedTFP</th><th>TFP</th><th>Fam</th><th>EssGDP</th><th>Tx</th></tr></thead>
        <tbody>${worldRows}</tbody>
      </table></div>
    </div>`;
  }

  function render() {
    const yr = DATA.years[state.yrIdx];
    document.getElementById("yrLabel").textContent = `Yr ${yr} (Q${yr * 4})`;
    document.getElementById("yrSlider").value = String(state.yrIdx);

    const content = document.getElementById("content");
    if (state.tab === "t1") content.innerHTML = renderTab1();
    else if (state.tab === "t2") content.innerHTML = renderTab2();
    else if (state.tab === "t3") content.innerHTML = renderTab3();
    else content.innerHTML = renderTab4();

    // Bind interactive controls inside rendered tab
    const scX = document.getElementById("scXSel");
    if (scX) {
      scX.value = state.scX;
      scX.addEventListener("change", (e) => { state.scX = e.target.value; render(); });
    }
    const scY = document.getElementById("scYSel");
    if (scY) {
      scY.value = state.scY;
      scY.addEventListener("change", (e) => { state.scY = e.target.value; render(); });
    }
    const scT = document.getElementById("scSeedsToggle");
    if (scT) scT.addEventListener("click", () => { state.scShowSeeds = !state.scShowSeeds; render(); });

    const stSel = document.getElementById("statSel");
    if (stSel) stSel.addEventListener("change", (e) => { state.statKey = e.target.value; render(); });

    document.querySelectorAll("th.sortable").forEach((th) => {
      th.addEventListener("click", () => {
        const col = th.getAttribute("data-sort");
        if (state.sortCol === col) state.sortAsc = !state.sortAsc;
        else { state.sortCol = col; state.sortAsc = false; }
        render();
      });
    });

    document.querySelectorAll('svg.chart[data-chart="ts"]').forEach((svg) => {
      svg.addEventListener("click", (ev) => {
        const rect = svg.getBoundingClientRect();
        const frac = Math.max(0, Math.min(1, ((ev.clientX - rect.left) / rect.width * 580 - 58) / (580 - 74)));
        state.yrIdx = Math.round(frac * (DATA.years.length - 1));
        render();
      });
    });
    if (window.MacroSimGlossary && typeof window.MacroSimGlossary.annotate === "function") {
      window.MacroSimGlossary.annotate(content);
    }
  }

  document.getElementById("yrSlider").addEventListener("input", (e) => {
    state.yrIdx = Number(e.target.value);
    render();
  });
  document.querySelectorAll(".yr-jump").forEach((b) => {
    b.addEventListener("click", () => {
      state.yrIdx = Math.max(0, Math.min(DATA.years.length - 1, Number(b.getAttribute("data-y")) - 1));
      render();
    });
  });
  document.querySelectorAll(".seed-btn").forEach((b) => {
    b.addEventListener("click", () => {
      state.seedMode = b.getAttribute("data-seed");
      document.querySelectorAll(".seed-btn").forEach((x) => x.classList.toggle("active", x === b));
      render();
    });
  });
  document.querySelectorAll(".tab-btn").forEach((b) => {
    b.addEventListener("click", () => {
      state.tab = b.getAttribute("data-tab");
      document.querySelectorAll(".tab-btn").forEach((x) => x.classList.toggle("active", x === b));
      render();
    });
  });

  renderMeta();
  renderControls();
  render();
})();
</script>
</body>
</html>
"""


def main() -> None:
    raw = json.loads(IN_JSON.read_text(encoding="utf-8"))
    compact = build_compact_data(raw)
    payload = json.dumps(compact, separators=(",", ":"))
    html = HTML_TEMPLATE.replace("__DATA_JSON__", payload)
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUT_HTML.write_text(html, encoding="utf-8")
    print(f"Built {OUT_HTML} ({len(html):,} bytes, payload={len(payload):,} bytes)")


if __name__ == "__main__":
    main()
