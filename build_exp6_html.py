"""
build_exp6_html.py
Generates the sleek, self-contained interactive HTML explorer for Experiment 6
(100-Year Longevity & Population Century Experiment) from results/exp6_longevity_century.json.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List


ROOT = Path(__file__).resolve().parent
IN_JSON = ROOT / "results" / "exp6_longevity_century.json"
OUT_HTML = ROOT / "results" / "exp6_longevity_century.html"

HTML_TRAJ_FIELDS: List[str] = [
    "souls",
    "le_yrs",
    "med_tfp",
    "farm_tfp",
    "mean_tfp",
    "famine_cum",
    "cores_pct",
    "pub_debt_gdp_pct",
    "priv_debt_gdp_pct",
    "real_ubi_pa",
    "real_out_pa",
    "unemp_pct",
    "doctors",
    "engineers",
    "wealth_gini",
    "bank_failures_cum",
    "policy_rate_pct",
    "public_infra",
    "cultivated_land",
    "homeownership_pct",
]


def build_compact_data(raw: Dict[str, Any]) -> Dict[str, Any]:
    # Sample every 4th quarter: Q4, Q8, ..., Q400 (100 annual points -> exact Y1..Y100)
    n_q = int(raw["meta"]["horizon_quarters"])
    qs = list(range(4, n_q + 1, 4))
    idxs = [q - 1 for q in qs]

    def _downsample(traj: Dict[str, List[float]]) -> Dict[str, List[float]]:
        out: Dict[str, List[float]] = {}
        for k in HTML_TRAJ_FIELDS:
            arr = traj.get(k, [])
            if not arr:
                continue
            out[k] = [arr[i] for i in idxs if i < len(arr)]
        return out

    cells_out: Dict[str, Any] = {}
    for cid in raw["cell_order"]:
        c = raw["cells"][cid]
        # Compute median pub_debt_gdp_end_pct alongside mean (handles Seed 303 outlier cleanly)
        cells_out[cid] = {
            "id": cid,
            "lbl": c["label"],
            "short": c["short_label"],
            "ngdp": c["monetary_target_pct"],
            "tax": c["top_tax_pct"],
            "rrr": c["reserve_req_pct"],
            "gov": c["gov_spend_mult"],
            "ior": c["pay_ior"],
            "steril": c["sterilize_ior"],
            "m": c["mean"],
            "med": c["median"],
            "sd": c["std"],
            "cp": c["checkpoints_mean"],
            "t": _downsample(c["traj_mean"]),
            "ts": {
                s: _downsample(t)
                for s, t in c.get("traj_seeds", {}).items()
            },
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
            "tx": w["total_tx"],
            "souls": w["souls_end"],
            "souls_max": w["souls_max"],
            "births": w["births_total"],
            "deaths": w["deaths_total"],
            "le_end": w["le_end_yrs"],
            "le_5y": w["le_last5y_avg_yrs"],
            "le_med": w["le_median_yrs"],
            "le_max": w["le_max_yrs"],
            "med_tfp": w["med_frontier_tfp_end"],
            "farm_tfp": w["farm_frontier_tfp_end"],
            "tfp": w["mean_tfp_end"],
            "y_avg": w["real_output_per_adult_avg"],
            "y_end": w["real_output_per_adult_end"],
            "unemp": w["unemp_rate_avg_pct"],
            "fam": w["famine_quarters"],
            "ubi": w["real_ubi_per_adult_avg"],
            "debt": w["pub_debt_gdp_end_pct"],
            "sov_q": w["sovereign_default_qtrs"],
            "fail": w["bank_failures_total"],
            "gini": w["wealth_gini_end"],
            "rate": w["policy_rate_avg_pct"],
            "sch": w["school_quality_avg"],
            "infra": w["public_infra_end"],
            "doc": w["doctors_end"],
            "eng": w["engineers_end"],
            "cores": w["cores_end_pct"],
            "addict": w["addicted_adults_avg_pct"],
        }
        for w in raw["worlds"]
    ]

    return {
        "meta": raw["meta"],
        "qs": qs,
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
<title>Experiment 6 — 100-Year Longevity &amp; Population Century Experiment</title>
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
  .wrap { max-width: 1400px; margin: 0 auto; display: flex; flex-direction: column; gap: 14px; }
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
  .ctrl-bar input[type=range] { flex: 1; min-width: 160px; accent-color: var(--accent); cursor: pointer; }
  .arr-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-top: 8px; }
  .arr-chip { display: inline-flex; align-items: center; gap: 6px; padding: 4px 9px; border-radius: 999px; border: 1px solid var(--border); background: var(--card2); color: var(--fg); font-size: 0.73rem; font-weight: 600; cursor: pointer; transition: opacity 0.12s, border-color 0.12s; }
  .arr-chip.off { opacity: 0.35; }
  .arr-dot { width: 9px; height: 9px; border-radius: 50%; display: inline-block; }
  .grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(520px, 1fr)); gap: 14px; }
  .kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(205px, 1fr)); gap: 10px; }
  .kpi { background: var(--card2); border: 1px solid var(--border); border-radius: 10px; padding: 11px 13px; }
  .kpi .k-lbl { font-size: 0.71rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }
  .kpi .k-val { font-size: 1.18rem; font-weight: 700; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; margin-top: 3px; }
  .kpi .k-note { font-size: 0.72rem; color: var(--muted); margin-top: 3px; }
  .chart-head { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; margin-bottom: 6px; flex-wrap: wrap; }
  .legend { display: flex; flex-wrap: wrap; gap: 9px; margin-bottom: 6px; font-size: 0.72rem; }
  .leg-item { display: inline-flex; align-items: center; gap: 5px; }
  .leg-sw { width: 11px; height: 3px; border-radius: 2px; display: inline-block; }
  svg.chart { width: 100%; height: auto; display: block; cursor: crosshair; user-select: none; }
  svg.scatter { width: 100%; height: auto; display: block; user-select: none; }
  table { width: 100%; border-collapse: collapse; font-size: 0.74rem; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
  th, td { padding: 6px 8px; border-bottom: 1px solid rgba(148,163,184,0.14); text-align: right; white-space: nowrap; }
  th:first-child, td:first-child { text-align: left; font-family: -apple-system, BlinkMacSystemFont, "Inter", sans-serif; }
  th { color: var(--muted); font-weight: 600; font-family: -apple-system, BlinkMacSystemFont, "Inter", sans-serif; position: sticky; top: 0; background: var(--card); z-index: 2; }
  th.sortable { cursor: pointer; }
  th.sortable:hover { color: var(--fg); }
  tr:hover td { background: rgba(56,189,248,0.06); }
  .tbl-wrap { overflow-x: auto; max-height: 560px; }
  .callout { background: rgba(56,189,248,0.07); border-left: 3px solid #38bdf8; padding: 11px 14px; border-radius: 0 8px 8px 0; font-size: 0.81rem; }
  .callout.gold { background: rgba(245,158,11,0.09); border-left-color: #f59e0b; }
  .callout.green { background: rgba(52,211,153,0.09); border-left-color: #34d399; }
  .callout.red { background: rgba(248,113,113,0.09); border-left-color: #f87171; }
  .pill-group { display: inline-flex; gap: 4px; flex-wrap: wrap; align-items: center; }
  .pill-btn { padding: 4px 10px; border-radius: 6px; border: 1px solid var(--border); background: var(--card2); color: var(--muted); font-size: 0.75rem; cursor: pointer; font-weight: 600; }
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
  .sc-tip { font-size: 0.76rem; color: var(--muted); margin-top: 6px; min-height: 20px; }
  @media (max-width: 680px) { .grid-2 { grid-template-columns: 1fr; } }
</style>
</head>
<body>
<div class="wrap">
  <div class="card">
    <div class="header-row">
      <div>
        <h1>Experiment 6 — 100-Year (400-Quarter) Longevity &amp; Population Century Experiment</h1>
        <div class="sub">AB-SFC v5.6+ Closed Macroeconomy · 7 Policy Arrangements × 3 Matched Seeds {101, 202, 303} = 21 Century Worlds (8,400 Quarters) · NGDP Level Targeting · Market-Clearing Treasury · No Fed Backstop</div>
        <div class="badges" id="metaBadges"></div>
      </div>
    </div>

    <div class="ctrl-bar" id="centuryCtrl">
      <strong class="mono" id="qLabel" style="min-width:128px;">Q400 (Yr 100)</strong>
      <input type="range" id="qSlider" min="0" max="99" value="99" />
      <div class="pill-group">
        <button class="pill-btn q-jump" data-q="40">Y10</button>
        <button class="pill-btn q-jump" data-q="100">Y25</button>
        <button class="pill-btn q-jump" data-q="200">Y50</button>
        <button class="pill-btn q-jump" data-q="300">Y75</button>
        <button class="pill-btn q-jump" data-q="400">Y100</button>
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

    <div class="arr-bar" id="arrBar"></div>
  </div>

  <div class="tabs" id="tabBar">
    <button class="tab-btn active" data-tab="t1">1. Century Leaderboard &amp; Tradeoff Scatter</button>
    <button class="tab-btn" data-tab="t2">2. 100-Year Demographic &amp; Health Trajectories</button>
    <button class="tab-btn" data-tab="t3">3. Fiscal, Credit &amp; UBI Mechanics</button>
    <button class="tab-btn" data-tab="t4">4. Full Summary, Y10→Y100 Evolution &amp; Paired t-Tests</button>
  </div>

  <div id="content" style="display:flex;flex-direction:column;gap:14px;"></div>
</div>

<script>
const DATA = __DATA_JSON__;

(function () {
  const ARR_COLORS = {
    "1_nordic_pubinv": "#38bdf8",
    "2_max_science_infra": "#a78bfa",
    "3_high_growth_housing": "#34d399",
    "4_swiss_balanced": "#fbbf24",
    "5_low_tax_freebank": "#fb7185",
    "6_exp4_ubi_ctrl": "#f8fafc",
    "7_nordic_science_fusion": "#22d3ee",
  };

  const SCATTER_METRICS = {
    souls_end: { lbl: "Year-100 Living Population (Souls)", short: "Souls", dec: 0, unit: "" },
    le_end_yrs: { lbl: "Year-100 Life Expectancy (Y97–100, yrs)", short: "LE_end", dec: 1, unit: "y" },
    le_last5y_avg_yrs: { lbl: "Y96–Y100 Smoothed LE (5y Avg, yrs)", short: "LE_5y", dec: 1, unit: "y" },
    le_median_yrs: { lbl: "Century Median Life Expectancy (yrs)", short: "LE_med", dec: 1, unit: "y" },
    med_frontier_tfp_end: { lbl: "Year-100 Medicine Frontier TFP", short: "MedTFP", dec: 3, unit: "" },
    farm_frontier_tfp_end: { lbl: "Year-100 Farm Frontier TFP", short: "FarmTFP", dec: 3, unit: "" },
    mean_tfp_end: { lbl: "Year-100 Economy Mean TFP", short: "Mean TFP", dec: 3, unit: "" },
    famine_quarters: { lbl: "Cumulative Famine Quarters (of 400)", short: "Famines", dec: 1, unit: "q" },
    bank_failures_total: { lbl: "Total Bank Failures (100 Years)", short: "Bank Fails", dec: 1, unit: "" },
    sovereign_default_qtrs: { lbl: "Sovereign Default Quarters", short: "Sov Def Q", dec: 1, unit: "q" },
    pub_debt_gdp_end_pct_med: { lbl: "Median End Public Debt / GDP (%)", short: "Pub Debt%", dec: 1, unit: "%" },
    real_ubi_per_adult_avg: { lbl: "Avg Real Zero-Debt UBI / Adult ($)", short: "Real UBI", dec: 1, unit: "" },
    real_output_per_adult_avg: { lbl: "Avg Real Output / Adult ($)", short: "Real Y/Ad", dec: 1, unit: "" },
    unemp_rate_avg_pct: { lbl: "Avg Unemployment Rate (%)", short: "Unemp%", dec: 1, unit: "%" },
    wealth_gini_end: { lbl: "Year-100 Wealth Gini", short: "Gini", dec: 4, unit: "" },
  };

  const STAT_LABELS = {
    "1_nordic_vs_ctrl": "1. Nordic Pub-Inv − 6. Exp 4 UBI Control",
    "2_maxsci_vs_ctrl": "2. Max Science & Infra − 6. Exp 4 UBI Control",
    "3_highgrow_vs_ctrl": "3. High-Growth Housing − 6. Exp 4 UBI Control",
    "4_swiss_vs_ctrl": "4. Swiss Balanced − 6. Exp 4 UBI Control",
    "5_lowtax_vs_ctrl": "5. Low-Tax Free-Bank − 6. Exp 4 UBI Control",
    "7_fusion_vs_ctrl": "7. Nordic-Sci Fusion − 6. Exp 4 UBI Control",
    "7_fusion_vs_1_nordic": "7. Nordic-Sci Fusion − 1. Nordic Pub-Inv",
    "7_fusion_vs_2_maxsci": "7. Nordic-Sci Fusion − 2. Max Science & Infra",
    "2_maxsci_vs_1_nordic": "2. Max Science & Infra − 1. Nordic Pub-Inv",
    "1_nordic_vs_3_highgrow": "1. Nordic Pub-Inv − 3. High-Growth Housing",
    "1_nordic_vs_5_lowtax": "1. Nordic Pub-Inv − 5. Low-Tax Free-Bank",
    "2_maxsci_vs_3_highgrow": "2. Max Science & Infra − 3. High-Growth Housing",
    "2_maxsci_vs_5_lowtax": "2. Max Science & Infra − 5. Low-Tax Free-Bank",
    "7_fusion_vs_3_highgrow": "7. Nordic-Sci Fusion − 3. High-Growth Housing",
    "7_fusion_vs_5_lowtax": "7. Nordic-Sci Fusion − 5. Low-Tax Free-Bank",
    "3_highgrow_vs_5_lowtax": "3. High-Growth Housing − 5. Low-Tax Free-Bank",
    "4_swiss_vs_1_nordic": "4. Swiss Balanced − 1. Nordic Pub-Inv",
    "4_swiss_vs_7_fusion": "4. Swiss Balanced − 7. Nordic-Sci Fusion",
  };

  const ALL_STAT_METRICS = [
    ["souls_end", "Year-100 Souls", ""],
    ["souls_max", "Peak Souls", ""],
    ["pop_growth_pct", "Population Growth", "pp"],
    ["births_total", "Total Births", ""],
    ["deaths_total", "Total Deaths", ""],
    ["le_end_yrs", "LE End (Y97–100)", "y"],
    ["le_last5y_avg_yrs", "LE Last 5y (Y96–100)", "y"],
    ["le_q400_yrs", "LE Q400 Snapshot", "y"],
    ["le_median_yrs", "LE Century Median", "y"],
    ["le_max_yrs", "LE Century Peak", "y"],
    ["med_frontier_tfp_end", "Med Frontier TFP", ""],
    ["farm_frontier_tfp_end", "Farm Frontier TFP", ""],
    ["mean_tfp_end", "Economy Mean TFP", ""],
    ["med_coverage_avg_pct", "Avg Med Coverage", "pp"],
    ["famine_quarters", "Famine Quarters", "q"],
    ["cores_end_pct", "Co-Residence End", "pp"],
    ["doctors_end", "Doctors (End)", ""],
    ["engineers_end", "Engineers (End)", ""],
    ["cultivated_land_end", "Cultivated Land (End)", ""],
    ["addicted_adults_avg_pct", "Avg Addiction Rate", "pp"],
    ["real_output_per_adult_avg", "Real Output / Adult (Avg)", ""],
    ["real_output_per_adult_end", "Real Output / Adult (End)", ""],
    ["unemp_rate_avg_pct", "Avg Unemployment", "pp"],
    ["ngdp_cagr_pct", "NGDP CAGR", "pp"],
    ["cpi_inflation_cagr_pct", "CPI CAGR", "pp"],
    ["policy_rate_avg_pct", "Avg Policy Rate", "pp"],
    ["pub_debt_gdp_end_pct", "End Pub Debt / GDP", "pp"],
    ["priv_debt_gdp_end_pct", "End Priv Debt / GDP", "pp"],
    ["real_ubi_per_adult_avg", "Avg Real UBI / Adult", ""],
    ["bank_failures_total", "Total Bank Failures", ""],
    ["sovereign_default_qtrs", "Sovereign Default Qtrs", "q"],
    ["real_sovereign_defaults_cum_k", "Real Sov Defaults", "$k"],
    ["austerity_quarters", "Austerity Quarters", "q"],
    ["homeownership_end_pct", "End Homeownership", "pp"],
    ["wealth_gini_end", "End Wealth Gini", ""],
    ["school_quality_avg", "Avg School Quality", ""],
    ["public_infra_end", "End Public Infra", ""],
  ];

  let state = {
    tab: "t1",
    qIdx: DATA.qs.length - 1,
    seedMode: "mean",
    hidden: {},
    scX: "souls_end",
    scY: "le_end_yrs",
    scShowSeeds: true,
    sortCol: "le_end_yrs",
    sortAsc: false,
    debtScale: "log1p",
    cpMetric: "souls",
    statKey: "3_highgrow_vs_ctrl",
  };

  function fmtNum(v, dec = 1) {
    if (v === null || v === undefined || Number.isNaN(v)) return "—";
    const av = Math.abs(v);
    if (av >= 1e6) return (v / 1e6).toFixed(2) + "M";
    if (av >= 1e4) return (v / 1e3).toFixed(1) + "k";
    return Number(v).toLocaleString("en-US", { minimumFractionDigits: dec, maximumFractionDigits: dec });
  }
  function fmtSigned(v, dec = 2, suffix = "") {
    if (v === null || v === undefined || Number.isNaN(v)) return "—";
    const s = v > 0 ? "+" : "";
    return s + fmtNum(v, dec) + suffix;
  }
  function fmtP(p) {
    if (p < 0.0001) return '<span class="sig3">&lt;0.0001***</span>';
    if (p < 0.01) return `<span class="sig3">${p.toFixed(4)}***</span>`;
    if (p < 0.05) return `<span class="sig2">${p.toFixed(4)}**</span>`;
    if (p < 0.10) return `<span class="sig1">${p.toFixed(4)}*</span>`;
    return `<span style="color:var(--muted)">${p.toFixed(4)}</span>`;
  }

  function getCellVal(cid, mk) {
    const c = DATA.cells[cid];
    if (mk === "pub_debt_gdp_end_pct_med") return c.med.pub_debt_gdp_end_pct;
    return c.m[mk];
  }

  function getSeedVal(w, mk) {
    const map = {
      souls_end: "souls",
      le_end_yrs: "le_end",
      le_last5y_avg_yrs: "le_5y",
      le_median_yrs: "le_med",
      med_frontier_tfp_end: "med_tfp",
      farm_frontier_tfp_end: "farm_tfp",
      mean_tfp_end: "tfp",
      famine_quarters: "fam",
      bank_failures_total: "fail",
      sovereign_default_qtrs: "sov_q",
      pub_debt_gdp_end_pct_med: "debt",
      real_ubi_per_adult_avg: "ubi",
      real_output_per_adult_avg: "y_avg",
      unemp_rate_avg_pct: "unemp",
      wealth_gini_end: "gini",
    };
    const k = map[mk];
    if (!k) return null;
    const v = w[k];
    if (mk === "pub_debt_gdp_end_pct_med") return Math.min(200, v);
    return v;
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

  function renderMeta() {
    const m = DATA.meta;
    const chk = m.exp4_control_bit_exact || {};
    const badges = [
      `<span class="badge cyan">${m.total_worlds} Century Worlds · ${m.total_quarters.toLocaleString()}q</span>`,
      `<span class="badge">${(m.total_tx / 1e6).toFixed(2)}M Zero-Sum Tx</span>`,
      `<span class="badge ok">Crashes: ${m.total_crashes} · NaN/Inf: ${m.total_nan_inf} · Zombies: ${m.total_zombie_bank_qtrs}</span>`,
      `<span class="badge ok">Max SFC Drift: $${(m.max_sfc_drift_cents / 100).toFixed(2)} (validate_sfc/q)</span>`,
      `<span class="badge ${chk.verified ? 'ok' : 'gold'}">Exp 4 Control Bit-Exact: ${chk.verified ? '100% (' + chk.checked_seed_metric_pairs + '/' + chk.checked_seed_metric_pairs + ')' : 'Unchecked'}</span>`,
      `<span class="badge purple">Runtime: ${(m.runtime_sec / 60).toFixed(2)} min (12 cores)</span>`,
    ];
    document.getElementById("metaBadges").innerHTML = badges.join("");
  }

  function renderArrBar() {
    const html = DATA.cell_order.map((cid) => {
      const c = DATA.cells[cid];
      const off = !!state.hidden[cid];
      const col = ARR_COLORS[cid];
      return `<button class="arr-chip ${off ? 'off' : ''}" data-cid="${cid}" title="Toggle ${c.lbl} in charts">
        <span class="arr-dot" style="background:${col}"></span>${c.short}
      </button>`;
    }).join("") + `<button class="pill-btn" id="arrReset" style="margin-left:4px;">Show All</button>`;
    document.getElementById("arrBar").innerHTML = html;
    document.querySelectorAll(".arr-chip").forEach((el) => {
      el.addEventListener("click", () => {
        const cid = el.getAttribute("data-cid");
        state.hidden[cid] = !state.hidden[cid];
        renderArrBar();
        render();
      });
    });
    document.getElementById("arrReset").addEventListener("click", () => {
      state.hidden = {};
      renderArrBar();
      render();
    });
  }

  function renderChartCard(cfg) {
    const W = 580, H = 250;
    const pad = { l: 58, r: 16, t: 16, b: 28 };
    const pw = W - pad.l - pad.r;
    const ph = H - pad.t - pad.b;
    const xs = DATA.qs;
    const curIdx = state.qIdx;
    const n = xs.length;

    const transform = (v) => {
      if (cfg.scale === "log10") return Math.log10(Math.max(1e-2, v));
      if (cfg.scale === "log1p") return Math.log10(1 + Math.max(0, v));
      return v;
    };

    let yMin = Infinity, yMax = -Infinity;
    cfg.series.forEach((s) => {
      s.vals.forEach((v) => {
        const tv = transform(v);
        if (Number.isFinite(tv)) {
          if (tv < yMin) yMin = tv;
          if (tv > yMax) yMax = tv;
        }
      });
    });
    if (cfg.zeroLine && cfg.scale !== "log10" && cfg.scale !== "log1p") {
      yMin = Math.min(yMin, 0);
      yMax = Math.max(yMax, 0);
    }
    if (!Number.isFinite(yMin) || yMin === yMax) { yMin = 0; yMax = 1; }
    const span = yMax - yMin || 1;
    yMin -= span * 0.06;
    yMax += span * 0.08;

    const xOf = (i) => pad.l + (i / (n - 1)) * pw;
    const yOf = (tv) => pad.t + ph - ((tv - yMin) / (yMax - yMin)) * ph;

    const yTicks = [];
    for (let k = 0; k <= 4; k++) {
      const tv = yMin + (k / 4) * (yMax - yMin);
      let lbl = "";
      if (cfg.scale === "log10") lbl = fmtNum(Math.pow(10, tv), tv < 1.5 ? 1 : 0);
      else if (cfg.scale === "log1p") lbl = fmtNum(Math.max(0, Math.pow(10, tv) - 1), tv < 1.3 ? 1 : 0);
      else lbl = fmtNum(tv, Math.abs(yMax - yMin) < 4 ? 2 : (Math.abs(yMax - yMin) < 25 ? 1 : 0));
      yTicks.push({ y: yOf(tv), lbl: lbl + (cfg.unit || "") });
    }

    let svg = `<svg class="chart" data-chart="cent" viewBox="0 0 ${W} ${H}">`;
    yTicks.forEach((t) => {
      svg += `<line x1="${pad.l}" y1="${t.y.toFixed(1)}" x2="${W - pad.r}" y2="${t.y.toFixed(1)}" stroke="rgba(148,163,184,0.13)" stroke-width="1"/>`;
      svg += `<text x="${pad.l - 6}" y="${(t.y + 3).toFixed(1)}" fill="#94a3b8" font-size="10" text-anchor="end" font-family="ui-monospace,Menlo,monospace">${t.lbl}</text>`;
    });

    const xMarks = [0, 9, 24, 49, 74, 99];
    xMarks.forEach((idx) => {
      const x = xOf(idx);
      const q = xs[idx];
      svg += `<line x1="${x.toFixed(1)}" y1="${pad.t}" x2="${x.toFixed(1)}" y2="${H - pad.b}" stroke="rgba(148,163,184,0.08)"/>`;
      svg += `<text x="${x.toFixed(1)}" y="${H - 8}" fill="#94a3b8" font-size="10" text-anchor="middle" font-family="ui-monospace,Menlo,monospace">Y${Math.round(q / 4)}</text>`;
    });

    cfg.series.forEach((s) => {
      const pts = s.vals.map((v, i) => `${xOf(i).toFixed(1)},${yOf(transform(v)).toFixed(1)}`).join(" ");
      const isCtrl = s.cid === "6_exp4_ubi_ctrl";
      svg += `<polyline fill="none" stroke="${s.color}" stroke-width="${isCtrl ? 2.5 : 2.0}" ${isCtrl ? 'stroke-dasharray="6 3"' : ''} points="${pts}"/>`;
    });

    const cx = xOf(curIdx);
    svg += `<line x1="${cx.toFixed(1)}" y1="${pad.t}" x2="${cx.toFixed(1)}" y2="${H - pad.b}" stroke="#f8fafc" stroke-opacity="0.55" stroke-width="1.2" stroke-dasharray="3 3"/>`;
    cfg.series.forEach((s) => {
      const v = s.vals[curIdx];
      if (v === undefined) return;
      svg += `<circle cx="${cx.toFixed(1)}" cy="${yOf(transform(v)).toFixed(1)}" r="3.6" fill="${s.color}" stroke="#0b101b" stroke-width="1.2"/>`;
    });
    svg += `</svg>`;

    const legend = cfg.series.map((s) => {
      const cur = s.vals[curIdx];
      const valTxt = fmtNum(cur, cfg.dec !== undefined ? cfg.dec : (Math.abs(cur) < 10 ? 2 : 1)) + (cfg.unit || "");
      return `<span class="leg-item"><span class="leg-sw" style="background:${s.color}"></span><span>${s.name}</span> <strong class="mono" style="color:${s.color}">${valTxt}</strong></span>`;
    }).join("");

    return `<div class="card">
      <div class="chart-head"><h3>${cfg.title}</h3>${cfg.extraHead || `<span class="sub">${cfg.subtitle || ""}</span>`}</div>
      <div class="legend">${legend}</div>
      ${svg}
    </div>`;
  }

  function renderScatter() {
    const W = 720, H = 370;
    const pad = { l: 64, r: 28, t: 22, b: 44 };
    const pw = W - pad.l - pad.r;
    const ph = H - pad.t - pad.b;

    const xMeta = SCATTER_METRICS[state.scX];
    const yMeta = SCATTER_METRICS[state.scY];
    const cids = visibleCids();

    const pts = cids.map((cid) => ({
      cid,
      c: DATA.cells[cid],
      x: getCellVal(cid, state.scX),
      y: getCellVal(cid, state.scY),
      r: Math.max(6, Math.min(18, 5 + (DATA.cells[cid].m.med_frontier_tfp_end - 1.0) * 10)),
      col: ARR_COLORS[cid],
    }));

    const seedPts = state.scShowSeeds
      ? DATA.worlds
          .filter((w) => !state.hidden[w.cid])
          .map((w) => ({
            cid: w.cid,
            seed: w.seed,
            x: getSeedVal(w, state.scX),
            y: getSeedVal(w, state.scY),
            col: ARR_COLORS[w.cid],
          }))
          .filter((p) => p.x !== null && p.y !== null)
      : [];

    let xMin = Infinity, xMax = -Infinity, yMin = Infinity, yMax = -Infinity;
    pts.concat(seedPts).forEach((p) => {
      if (p.x < xMin) xMin = p.x;
      if (p.x > xMax) xMax = p.x;
      if (p.y < yMin) yMin = p.y;
      if (p.y > yMax) yMax = p.y;
    });
    if (!Number.isFinite(xMin)) { xMin = 0; xMax = 1; yMin = 0; yMax = 1; }
    const xSpan = xMax - xMin || 1;
    const ySpan = yMax - yMin || 1;
    xMin -= xSpan * 0.10; xMax += xSpan * 0.14;
    yMin -= ySpan * 0.10; yMax += ySpan * 0.12;

    const xOf = (v) => pad.l + ((v - xMin) / (xMax - xMin)) * pw;
    const yOf = (v) => pad.t + ph - ((v - yMin) / (yMax - yMin)) * ph;

    let svg = `<svg class="scatter" viewBox="0 0 ${W} ${H}">`;
    for (let k = 0; k <= 4; k++) {
      const xv = xMin + (k / 4) * (xMax - xMin);
      const yv = yMin + (k / 4) * (yMax - yMin);
      const gx = xOf(xv), gy = yOf(yv);
      svg += `<line x1="${gx.toFixed(1)}" y1="${pad.t}" x2="${gx.toFixed(1)}" y2="${H - pad.b}" stroke="rgba(148,163,184,0.11)"/>`;
      svg += `<text x="${gx.toFixed(1)}" y="${H - pad.b + 15}" fill="#94a3b8" font-size="10" text-anchor="middle" font-family="ui-monospace,Menlo,monospace">${fmtNum(xv, xMeta.dec)}${xMeta.unit}</text>`;
      svg += `<line x1="${pad.l}" y1="${gy.toFixed(1)}" x2="${W - pad.r}" y2="${gy.toFixed(1)}" stroke="rgba(148,163,184,0.11)"/>`;
      svg += `<text x="${pad.l - 7}" y="${(gy + 3).toFixed(1)}" fill="#94a3b8" font-size="10" text-anchor="end" font-family="ui-monospace,Menlo,monospace">${fmtNum(yv, yMeta.dec)}${yMeta.unit}</text>`;
    }
    svg += `<text x="${pad.l + pw / 2}" y="${H - 7}" fill="#cbd5e1" font-size="11" font-weight="600" text-anchor="middle">${xMeta.lbl}</text>`;
    svg += `<text x="16" y="${pad.t + ph / 2}" fill="#cbd5e1" font-size="11" font-weight="600" text-anchor="middle" transform="rotate(-90 16 ${pad.t + ph / 2})">${yMeta.lbl}</text>`;

    // Individual seed ghost dots + faint connectors to 3-seed mean
    if (state.scShowSeeds) {
      seedPts.forEach((sp) => {
        const meanP = pts.find((p) => p.cid === sp.cid);
        if (meanP) {
          svg += `<line x1="${xOf(meanP.x).toFixed(1)}" y1="${yOf(meanP.y).toFixed(1)}" x2="${xOf(sp.x).toFixed(1)}" y2="${yOf(sp.y).toFixed(1)}" stroke="${sp.col}" stroke-opacity="0.22" stroke-dasharray="3 2"/>`;
        }
        svg += `<circle cx="${xOf(sp.x).toFixed(1)}" cy="${yOf(sp.y).toFixed(1)}" r="3.8" fill="${sp.col}" fill-opacity="0.45" stroke="${sp.col}" stroke-width="1"><title>${DATA.cells[sp.cid].lbl} (Seed ${sp.seed}): ${xMeta.short}=${fmtNum(sp.x, xMeta.dec)}${xMeta.unit}, ${yMeta.short}=${fmtNum(sp.y, yMeta.dec)}${yMeta.unit}</title></circle>`;
      });
    }

    // 3-seed mean bubbles
    pts.forEach((p) => {
      const cx = xOf(p.x), cy = yOf(p.y);
      const isCtrl = p.cid === "6_exp4_ubi_ctrl";
      svg += `<circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${p.r.toFixed(1)}" fill="${p.col}" fill-opacity="0.82" stroke="${isCtrl ? '#38bdf8' : '#0b101b'}" stroke-width="${isCtrl ? 2.4 : 1.8}"><title>${p.c.lbl} (3-Seed Mean): ${xMeta.short}=${fmtNum(p.x, xMeta.dec)}${xMeta.unit}, ${yMeta.short}=${fmtNum(p.y, yMeta.dec)}${yMeta.unit} | MedTFP=${p.c.m.med_frontier_tfp_end.toFixed(3)}</title></circle>`;
      const lblX = cx > W - 150 ? cx - p.r - 6 : cx + p.r + 6;
      const anchor = cx > W - 150 ? "end" : "start";
      svg += `<text x="${lblX.toFixed(1)}" y="${(cy + 3.5).toFixed(1)}" fill="${p.col}" font-size="11" font-weight="700" text-anchor="${anchor}">${p.c.short}</text>`;
    });
    svg += `</svg>`;

    const presets = [
      ["souls_end", "le_end_yrs", "LE_end vs Souls"],
      ["souls_end", "le_last5y_avg_yrs", "LE_Y96-100 vs Souls"],
      ["souls_end", "med_frontier_tfp_end", "MedTFP vs Souls"],
      ["famine_quarters", "le_last5y_avg_yrs", "Famines vs LE_5y"],
      ["bank_failures_total", "souls_end", "Bank Fails vs Souls"],
      ["sovereign_default_qtrs", "le_last5y_avg_yrs", "Sov Def Q vs LE_5y"],
    ];

    const opts = Object.entries(SCATTER_METRICS).map(([k, v]) => `<option value="${k}">${v.short}</option>`).join("");

    return `<div class="card">
      <div class="chart-head">
        <div>
          <h2>Century Tradeoff Scatter — Longevity vs. Population &amp; Frontier Diagnostics</h2>
          <div class="sub">Large bubbles = 3-seed mean (bubble radius scales with Year-100 MedTFP); translucent linked dots = individual seeds {101, 202, 303}. Hover any point for exact figures.</div>
        </div>
        <div class="pill-group">
          <label style="font-size:0.74rem;color:var(--muted);">X:</label>
          <select class="ctrl-sel" id="scXSel">${opts}</select>
          <label style="font-size:0.74rem;color:var(--muted);">Y:</label>
          <select class="ctrl-sel" id="scYSel">${opts}</select>
          <button class="pill-btn ${state.scShowSeeds ? 'active' : ''}" id="scSeedToggle">Seed Dots</button>
        </div>
      </div>
      <div class="pill-group" style="margin-bottom:8px;">
        ${presets.map(([px, py, pl]) => `<button class="pill-btn sc-preset ${state.scX === px && state.scY === py ? 'active' : ''}" data-x="${px}" data-y="${py}">${pl}</button>`).join("")}
      </div>
      ${svg}
    </div>`;
  }

  function renderLeaderboardTable() {
    const cols = [
      ["short", "Arrangement", null],
      ["souls_end", "Souls", 0],
      ["souls_max", "MaxS", 0],
      ["le_end_yrs", "LE_end", 1],
      ["le_last5y_avg_yrs", "LE_5y", 1],
      ["le_median_yrs", "LE_med", 1],
      ["med_frontier_tfp_end", "MedTFP", 3],
      ["farm_frontier_tfp_end", "FarmTFP", 3],
      ["mean_tfp_end", "TFP", 3],
      ["real_output_per_adult_avg", "Y/Ad", 1],
      ["unemp_rate_avg_pct", "Unemp%", 1],
      ["famine_quarters", "FamQ", 1],
      ["real_ubi_per_adult_avg", "UBI$", 1],
      ["pub_debt_gdp_end_pct", "Debt%(Med)", 1],
      ["sovereign_default_qtrs", "SovQ", 1],
      ["bank_failures_total", "Fail", 1],
      ["wealth_gini_end", "Gini", 4],
    ];

    const sorted = [...DATA.cell_order].sort((a, b) => {
      if (state.sortCol === "short") return state.sortAsc ? a.localeCompare(b) : b.localeCompare(a);
      const va = state.sortCol === "pub_debt_gdp_end_pct" ? DATA.cells[a].med.pub_debt_gdp_end_pct : DATA.cells[a].m[state.sortCol];
      const vb = state.sortCol === "pub_debt_gdp_end_pct" ? DATA.cells[b].med.pub_debt_gdp_end_pct : DATA.cells[b].m[state.sortCol];
      return state.sortAsc ? va - vb : vb - va;
    });

    const maxOf = (k) => Math.max(...DATA.cell_order.map((c) => DATA.cells[c].m[k]));
    const minOf = (k) => Math.min(...DATA.cell_order.map((c) => DATA.cells[c].m[k]));

    const rows = sorted.map((cid) => {
      const c = DATA.cells[cid];
      const m = c.m;
      const medDebt = c.med.pub_debt_gdp_end_pct;
      const debtStr = m.pub_debt_gdp_end_pct > 500
        ? `<span class="warn-cell" title="3-seed mean ${fmtNum(m.pub_debt_gdp_end_pct,0)}% due to Seed 303 collapse; 3-seed median ${fmtNum(medDebt,1)}%">${fmtNum(medDebt, 1)}%*</span>`
        : `${fmtNum(m.pub_debt_gdp_end_pct, 1)}%`;
      return `<tr>
        <td><span class="arr-dot" style="background:${ARR_COLORS[cid]};margin-right:6px;"></span><strong>${c.lbl}</strong></td>
        <td class="${m.souls_end === maxOf('souls_end') ? 'best-cell' : ''}">${fmtNum(m.souls_end, 1)}</td>
        <td>${fmtNum(m.souls_max, 0)}</td>
        <td class="${m.le_end_yrs === maxOf('le_end_yrs') ? 'best-cell' : ''}">${fmtNum(m.le_end_yrs, 2)}y</td>
        <td class="${m.le_last5y_avg_yrs === maxOf('le_last5y_avg_yrs') ? 'best-cell' : ''}">${fmtNum(m.le_last5y_avg_yrs, 2)}y</td>
        <td class="${m.le_median_yrs === maxOf('le_median_yrs') ? 'best-cell' : ''}">${fmtNum(m.le_median_yrs, 2)}y</td>
        <td class="${m.med_frontier_tfp_end === maxOf('med_frontier_tfp_end') ? 'best-cell' : ''}">${fmtNum(m.med_frontier_tfp_end, 3)}</td>
        <td class="${m.farm_frontier_tfp_end === maxOf('farm_frontier_tfp_end') ? 'best-cell' : ''}">${fmtNum(m.farm_frontier_tfp_end, 3)}</td>
        <td class="${m.mean_tfp_end === maxOf('mean_tfp_end') ? 'best-cell' : ''}">${fmtNum(m.mean_tfp_end, 3)}</td>
        <td class="${m.real_output_per_adult_avg === maxOf('real_output_per_adult_avg') ? 'best-cell' : ''}">${fmtNum(m.real_output_per_adult_avg, 1)}</td>
        <td class="${m.unemp_rate_avg_pct === minOf('unemp_rate_avg_pct') ? 'best-cell' : ''}">${fmtNum(m.unemp_rate_avg_pct, 1)}%</td>
        <td class="${m.famine_quarters === minOf('famine_quarters') ? 'best-cell' : ''}">${fmtNum(m.famine_quarters, 1)}</td>
        <td class="${m.real_ubi_per_adult_avg === maxOf('real_ubi_per_adult_avg') ? 'best-cell' : ''}">$${fmtNum(m.real_ubi_per_adult_avg, 1)}</td>
        <td>${debtStr}</td>
        <td class="${m.sovereign_default_qtrs === 0 ? 'best-cell' : ''}">${fmtNum(m.sovereign_default_qtrs, 1)}</td>
        <td class="${m.bank_failures_total === minOf('bank_failures_total') ? 'best-cell' : ''}">${fmtNum(m.bank_failures_total, 1)}</td>
        <td class="${m.wealth_gini_end === minOf('wealth_gini_end') ? 'best-cell' : ''}">${fmtNum(m.wealth_gini_end, 4)}</td>
      </tr>`;
    }).join("");

    return `<div class="card">
      <h2>Year-100 Century Leaderboard (Click Any Column Header to Sort)</h2>
      <div class="sub" style="margin-bottom:8px;">3-seed paired means on {101, 202, 303}. *For <code>2_max_science_infra</code>, Debt% shows 3-seed median (33.0%) because Seed 303 suffered a late-century output collapse spiking Q393 Debt/GDP to 100,000% (3-seed mean 33,345%).</div>
      <div class="tbl-wrap"><table>
        <thead><tr>
          ${cols.map(([ck, cl]) => `<th class="sortable lb-sort" data-col="${ck}">${cl}${state.sortCol === ck ? (state.sortAsc ? ' ▲' : ' ▼') : ''}</th>`).join("")}
        </tr></thead>
        <tbody>${rows}</tbody>
      </table></div>
    </div>`;
  }

  function renderTab1() {
    const c6 = DATA.cells["6_exp4_ubi_ctrl"].m;
    const c3 = DATA.cells["3_high_growth_housing"].m;
    const c5 = DATA.cells["5_low_tax_freebank"].m;
    const c7 = DATA.cells["7_nordic_science_fusion"].m;
    const c2 = DATA.cells["2_max_science_infra"].m;

    const kpis = `<div class="kpi-grid">
      <div class="kpi">
        <div class="k-lbl">Longevity &amp; R&amp;D Champion</div>
        <div class="k-val" style="color:#f8fafc">6. Exp 4 UBI Control</div>
        <div class="k-note">LE <strong>${c6.le_end_yrs.toFixed(1)}y</strong> (Seed 202: <strong>101.4y</strong>!) · MedTFP <strong>${c6.med_frontier_tfp_end.toFixed(2)}</strong> · 0 Sov Def · $53.8 UBI</div>
      </div>
      <div class="kpi">
        <div class="k-lbl">Population Champions (Tied #1)</div>
        <div class="k-val" style="color:#34d399">${c3.souls_end.toFixed(0)} &amp; ${c5.souls_end.toFixed(0)} Souls</div>
        <div class="k-note">#3 High-Growth (Seed 101: <strong>3,404!</strong>) &amp; #5 Low-Tax (3,834 births, 98 famines)</div>
      </div>
      <div class="kpi">
        <div class="k-lbl">Banking Stability Leaders</div>
        <div class="k-val" style="color:#fb7185">${c5.bank_failures_total.toFixed(1)}–${c3.bank_failures_total.toFixed(1)} Fails</div>
        <div class="k-note">Sterilized IOR + 0% RRR cuts bank fails <strong>3.8×</strong> vs #6 Control (36.7)</div>
      </div>
      <div class="kpi">
        <div class="k-lbl">Lowest Unemp &amp; 0 Sov Def (SterIOR)</div>
        <div class="k-val" style="color:#22d3ee">7. Nordic-Sci Fusion</div>
        <div class="k-note"><strong>${c7.unemp_rate_avg_pct.toFixed(1)}%</strong> Unemp (p=0.039**), <strong>1.000</strong> SchQ, 0 Sov Def, <strong>75.9y</strong> Med LE</div>
      </div>
      <div class="kpi">
        <div class="k-lbl">The Great Century Reversal</div>
        <div class="k-val" style="color:#fbbf24">Y10–25 ≠ Y50–100</div>
        <div class="k-note">#1/#2/#7 lead Y10–25 (1,705 souls), then high gov_spend crowds out R&amp;D &amp; UBI</div>
      </div>
      <div class="kpi">
        <div class="k-lbl">Fiscal Collapse Warning</div>
        <div class="k-val" style="color:#f87171">#2 Max Science s303</div>
        <div class="k-note">gov_spend=1.65 hits 129 souls &amp; 217 famines; #3/#4 cleared Y10 debt to 0%!</div>
      </div>
    </div>`;

    const surprises = `<div class="callout gold">
      <strong>Headline Century Surprises &amp; Causal Mechanics:</strong>
      <ul class="diff-list">
        <li><strong>The 10-Year vs. 100-Year Horizon Reversal:</strong> High public-investment recipes (<code>#7 Nordic-Science Fusion</code>, <code>#1 Nordic</code>, <code>#2 Max Science</code>) <em>dominate Years 1–25</em> (<code>#7</code> hits 1,705 souls, 77.4y LE, 1.6% unemployment at Y25 vs <code>#6</code>'s 1,394 souls &amp; 50.4y LE). Over Years 50–100, however, scaling mandatory public payroll, pensions &amp; B2G by <code>gov_spend=1.45–1.65</code> forces NGDP Level Targeting to hold policy rates <strong>+2.3 to +4.4 pp higher</strong> (<em>p=0.017**–0.084*</em>), drains Zero-Debt UBI (<code>$8.9–$22.7</code> vs <code>$53.8</code>, <em>p=0.012**</em>), and crowds out private R&amp;D—leaving <code>#7</code> with the lowest TFP (<code>1.508</code>) and <code>#1/#2</code> with <strong>−1,080 to −1,151 fewer souls</strong> than <code>#6</code> (<em>p=0.027**–0.048**</em>)!</li>
        <li><strong>Longevity vs. Population Frontier:</strong> <code>#6 Exp 4 UBI Control</code> (bit-exact match to Exp 4!) retains the <strong>Longevity &amp; Science crown</strong> (<code>87.7y</code> LE, <code>2.115</code> MedTFP, <code>5.503</code> FarmTFP, <code>2.943</code> TFP, <code>0.0</code> sov defaults, <code>0.3497</code> Gini), while <code>#3 High-Growth Credit &amp; Housing</code> (<code>2,335</code> souls, Seed 101 record <strong>3,404 souls</strong>, <code>1.912</code> MedTFP, <code>9.7</code> bank fails) and <code>#5 Low-Tax Free-Banking</code> (<code>2,333</code> souls, <strong>98 famines</strong> <em>p=0.016**</em> vs #1, <strong>9.3 bank fails</strong>, 57.7 doctors) break the population &amp; banking-stability records!</li>
        <li><strong>#3 &amp; #4's Year-10 Debt Was NOT a Century Crisis—#2's Over-Spending Was!</strong> Both <code>#3</code> (75.1% Debt/GDP at Y10) and <code>#4</code> (58.3% at Y10) absorbed brief early restructurings (6–8 sov-def qtrs) and ended the century at <strong>~0% Debt/GDP</strong>. By contrast, <code>#2 Max Science &amp; Infra</code> (<code>gov_spend=1.65</code>) suffered a catastrophic late-century deflation/famine spiral in Seed 303 (129 souls, 217 famines, temporary 100,000% Debt/GDP spike at Q393).</li>
      </ul>
    </div>`;

    return kpis + renderScatter() + surprises + renderLeaderboardTable();
  }

  function buildSeries(field) {
    return visibleCids().map((cid) => ({
      cid,
      name: DATA.cells[cid].short,
      color: ARR_COLORS[cid],
      vals: getTraj(cid, field),
    }));
  }

  function renderTab2() {
    const modeLbl = state.seedMode === "mean" ? "3-Seed Mean" : `Seed ${state.seedMode}`;
    const callout = `<div class="callout">
      <strong>100-Year Demographic &amp; Health Dynamics (${modeLbl}):</strong>
      Scrub the top timeline slider (or click any chart) to watch the <strong>Y10–Y25 vs. Y50–Y100 reversal</strong> unfold in real time. Switch between <em>3-Seed Mean</em> and individual seeds (e.g. <strong>Seed 101</strong> where <code>#3 High-Growth</code> surges to 3,404 souls, <strong>Seed 202</strong> where <code>#6 Exp 4 UBI Control</code> climbs to 101.4y LE &amp; 3.05 MedTFP, and <strong>Seed 303</strong> where <code>#2 Max Science</code> collapses to 129 souls).
    </div>`;

    const charts = `<div class="grid-2">
      ${renderChartCard({ title: "Living Population (Souls)", subtitle: "Total adults + dependents; #3 & #5 lead century mean (~2,334)", dec: 0, series: buildSeries("souls") })}
      ${renderChartCard({ title: "Period Life Expectancy (e₁₈, Years)", subtitle: "Annual actuarial Markov LE; drops reflect acute famine quarters", unit: "y", dec: 1, series: buildSeries("le_yrs") })}
      ${renderChartCard({ title: "Medicine Frontier TFP", subtitle: "Drives illness cure rate; #6 (2.115) & #3 (1.912) lead R&D", dec: 3, series: buildSeries("med_tfp") })}
      ${renderChartCard({ title: "Farm Frontier TFP (FOOD Sector)", subtitle: "Breaks Malthusian ceilings; #6 (5.503) & #3 (5.116) skyrocket", dec: 3, series: buildSeries("farm_tfp") })}
      ${renderChartCard({ title: "Cumulative Famine Quarters", subtitle: "Quarters with mean nutrition < 0.85; #5 lowest (98.0q)", unit: "q", dec: 0, series: buildSeries("famine_cum") })}
      ${renderChartCard({ title: "Parental Co-Residence (% of Adults)", subtitle: "Young adults 18–25 living rent-free with parents", unit: "%", dec: 1, series: buildSeries("cores_pct") })}
      ${renderChartCard({ title: "Economy Mean TFP (All 9 Sectors)", subtitle: "Private R&D slows under high gov_spend (#7: 1.508 vs #6: 2.943)", dec: 3, series: buildSeries("mean_tfp") })}
      ${renderChartCard({ title: "Cultivated Land (Parcels)", subtitle: "Malthus frontier clearing; #6 (4,432) & #3 (3,466) expand furthest", dec: 0, series: buildSeries("cultivated_land") })}
    </div>`;
    return callout + charts;
  }

  function renderTab3() {
    const modeLbl = state.seedMode === "mean" ? "3-Seed Mean" : `Seed ${state.seedMode}`;
    const debtToggle = `<div class="pill-group">
      <button class="pill-btn debt-scale ${state.debtScale === 'log1p' ? 'active' : ''}" data-sc="log1p">Log₁₊ Scale</button>
      <button class="pill-btn debt-scale ${state.debtScale === 'linear' ? 'active' : ''}" data-sc="linear">Linear</button>
    </div>`;

    const callout = `<div class="callout green">
      <strong>Fiscal, Credit &amp; UBI Mechanics (${modeLbl}):</strong>
      Compare how <code>#6 Exp 4 UBI Control</code> turns fiscal restraint (<code>gov_spend=1.00, Tax=55%</code>) into <strong>$53.8/adult real UBI</strong>, low interest rates (<code>3.5%</code>), and massive real output (<code>$777</code> end), whereas <code>#1/#2/#7</code> lock Treasury surpluses into public payroll/pensions, driving tighter policy rates (<code>5.8%–7.9%</code>) and shrinking UBI—while <strong>Sterilized IOR + 0% RRR</strong> in <code>#3/#5/#7</code> slashes century bank failures by <strong>3×–4×</strong>!
    </div>`;

    const charts = `<div class="grid-2">
      ${renderChartCard({ title: "Public Debt / GDP (%)", extraHead: debtToggle, scale: state.debtScale === "log1p" ? "log1p" : undefined, unit: "%", dec: 1, series: buildSeries("pub_debt_gdp_pct") })}
      ${renderChartCard({ title: "Real Zero-Debt UBI / Adult (Real $)", subtitle: "Treasury cash surplus distributed debt-free; #6 leads by 2.4×–21×", unit: "", dec: 1, series: buildSeries("real_ubi_pa") })}
      ${renderChartCard({ title: "Real Output per Adult (Real $)", subtitle: "Laspeyres real output; #6 ($425.6 avg / $777 end) & #3 ($391.9 / $574)", unit: "", dec: 1, series: buildSeries("real_out_pa") })}
      ${renderChartCard({ title: "Unemployment Rate (%)", subtitle: "#7 Nordic-Sci Fusion achieves lowest avg unemployment (8.3%, p=0.039**)", unit: "%", dec: 1, series: buildSeries("unemp_pct") })}
      ${renderChartCard({ title: "Working Doctors (MEDICAL Guild)", subtitle: "Active non-retired medical professionals; #5 (57.7) & #6 (55.0) lead end", dec: 1, series: buildSeries("doctors") })}
      ${renderChartCard({ title: "Working Engineers (ENG Guild)", subtitle: "Active non-retired engineers; #5 (418), #7 (405) & #3 (402) lead", dec: 1, series: buildSeries("engineers") })}
      ${renderChartCard({ title: "Wealth Gini Coefficient", subtitle: "#6 UBI Control delivers lowest inequality (0.3497)", dec: 4, series: buildSeries("wealth_gini") })}
      ${renderChartCard({ title: "Cumulative Bank Failures & Policy Rate Context", subtitle: "SterIOR + 0% RRR (#5: 9.3, #3: 9.7, #7: 12.3) vs #6 IOR-Off (36.7)", dec: 1, series: buildSeries("bank_failures_cum") })}
    </div>`;
    return callout + charts;
  }

  function renderCheckpointMatrix() {
    const cpOpts = [
      ["souls", "Living Population (Souls)", 0, ""],
      ["le_yrs", "Life Expectancy (yrs)", 1, "y"],
      ["med_tfp", "Med Frontier TFP", 3, ""],
      ["farm_tfp", "Farm Frontier TFP", 3, ""],
      ["tfp", "Economy Mean TFP", 3, ""],
      ["pub_debt_gdp_pct", "Public Debt / GDP (%)", 1, "%"],
      ["famine_cum", "Cumulative Famines", 1, "q"],
      ["real_out_pa", "Real Output / Adult", 1, ""],
      ["real_ubi_pa", "Real UBI / Adult", 1, ""],
      ["unemp_pct", "Unemployment (%)", 1, "%"],
      ["bank_failures_cum", "Cumulative Bank Fails", 1, ""],
      ["sovereign_default_qtrs_cum", "Cumulative Sov Def Qtrs", 1, "q"],
    ];
    const meta = cpOpts.find((x) => x[0] === state.cpMetric) || cpOpts[0];
    const yrs = ["Y10", "Y25", "Y50", "Y75", "Y100"];

    const rows = DATA.cell_order.map((cid) => {
      const c = DATA.cells[cid];
      const cells = yrs.map((yk) => {
        const v = c.cp[yk][state.cpMetric];
        return `<td>${fmtNum(v, meta[2])}${meta[3]}</td>`;
      }).join("");
      const delta = c.cp.Y100[state.cpMetric] - c.cp.Y10[state.cpMetric];
      return `<tr>
        <td><span class="arr-dot" style="background:${ARR_COLORS[cid]};margin-right:6px;"></span><strong>${c.lbl}</strong></td>
        ${cells}
        <td style="font-weight:700;color:${delta >= 0 ? '#38bdf8' : '#fb7185'}">${fmtSigned(delta, meta[2], meta[3])}</td>
      </tr>`;
    }).join("");

    return `<div class="card">
      <div class="chart-head">
        <div>
          <h2>Year-10 → Year-25 → Year-50 → Year-75 → Year-100 Evolution Matrix</h2>
          <div class="sub">Direct checkpoint snapshots (3-seed means) exposing how early-decade leaders (#1/#2/#7) reverse against century leaders (#6/#3/#5).</div>
        </div>
        <div class="pill-group">
          ${cpOpts.slice(0, 7).map(([k, l]) => `<button class="pill-btn cp-btn ${state.cpMetric === k ? 'active' : ''}" data-cp="${k}">${l.split(" (")[0]}</button>`).join("")}
          <select class="ctrl-sel" id="cpSel">${cpOpts.map(([k, l]) => `<option value="${k}" ${state.cpMetric === k ? 'selected' : ''}>${l}</option>`).join("")}</select>
        </div>
      </div>
      <div class="tbl-wrap"><table>
        <thead><tr><th>Arrangement</th><th>Y10 (Q40)</th><th>Y25 (Q100)</th><th>Y50 (Q200)</th><th>Y75 (Q300)</th><th>Y100 (Q400)</th><th>Δ (Y100 − Y10)</th></tr></thead>
        <tbody>${rows}</tbody>
      </table></div>
    </div>`;
  }

  function renderStatMatrix(keys, title) {
    const show = [
      ["souls_end", "Souls", ""],
      ["le_end_yrs", "LE_end", "y"],
      ["le_last5y_avg_yrs", "LE_5y", "y"],
      ["le_median_yrs", "LE_med", "y"],
      ["med_frontier_tfp_end", "MedTFP", ""],
      ["famine_quarters", "FamQ", "q"],
      ["real_output_per_adult_avg", "Y/Ad", ""],
      ["unemp_rate_avg_pct", "Unemp", "pp"],
      ["real_ubi_per_adult_avg", "UBI", ""],
      ["sovereign_default_qtrs", "SovQ", "q"],
      ["bank_failures_total", "Fails", ""],
      ["policy_rate_avg_pct", "Rate", "pp"],
      ["school_quality_avg", "SchQ", ""],
    ];

    const rows = keys.map((k) => {
      const sm = DATA.stats[k];
      if (!sm) return "";
      const tds = show.map(([mk, , u]) => {
        const a = sm[mk];
        if (!a) return "<td>—</td>";
        const [d, t, p] = a;
        const cls = p < 0.01 ? "sig3" : (p < 0.05 ? "sig2" : (p < 0.10 ? "sig1" : ""));
        const star = p < 0.01 ? "***" : (p < 0.05 ? "**" : (p < 0.10 ? "*" : ""));
        const dec = Math.abs(d) >= 100 ? 0 : (Math.abs(d) >= 10 ? 1 : (mk === "school_quality_avg" ? 3 : 2));
        return `<td title="t=${t}, p=${p}, df=2"><span class="${cls}">${fmtSigned(d, dec, u)}${star}</span><div style="font-size:0.64rem;color:var(--muted)">p=${p < 0.0001 ? '<.0001' : p.toFixed(4)}</div></td>`;
      }).join("");
      return `<tr><td><strong>${STAT_LABELS[k] || k}</strong></td>${tds}</tr>`;
    }).join("");

    return `<div class="card">
      <h2>${title}</h2>
      <div class="sub" style="margin-bottom:8px;">Paired two-sided t-tests on matched seeds {101, 202, 303} (df = 2). <span class="sig3">*** p&lt;0.01</span> · <span class="sig2">** p&lt;0.05</span> · <span class="sig1">* p&lt;0.10</span></div>
      <div class="tbl-wrap"><table>
        <thead><tr><th>Paired Contrast (A − B)</th>${show.map((x) => `<th>${x[1]}</th>`).join("")}</tr></thead>
        <tbody>${rows}</tbody>
      </table></div>
    </div>`;
  }

  function renderFullSummaryAndInspector() {
    const recipeRows = DATA.cell_order.map((cid) => {
      const c = DATA.cells[cid];
      const m = c.m;
      return `<tr>
        <td><span class="arr-dot" style="background:${ARR_COLORS[cid]};margin-right:6px;"></span><strong>${c.lbl}</strong></td>
        <td>${c.ngdp.toFixed(1)}%</td>
        <td>${c.ior ? (c.steril ? "SterIOR" : "IOR") : "Off"}</td>
        <td>${c.rrr.toFixed(0)}%</td>
        <td>${c.tax.toFixed(0)}%</td>
        <td>${c.gov.toFixed(2)}×</td>
        <td>${fmtNum(m.births_total, 0)} / ${fmtNum(m.deaths_total, 0)}</td>
        <td>${fmtNum(m.med_coverage_avg_pct, 1)}%</td>
        <td>${fmtNum(m.cores_end_pct, 1)}%</td>
        <td>${fmtNum(m.doctors_end, 1)} / ${fmtNum(m.engineers_end, 1)}</td>
        <td>${fmtNum(m.cultivated_land_end, 0)}</td>
        <td>${fmtNum(m.addicted_adults_avg_pct, 2)}%</td>
        <td>${fmtNum(m.school_quality_avg, 3)}</td>
        <td>${fmtNum(m.public_infra_end, 0)}</td>
        <td>${fmtNum(m.ngdp_cagr_pct, 2)}% / ${fmtNum(m.cpi_inflation_cagr_pct, 2)}%</td>
        <td>${fmtNum(m.policy_rate_avg_pct, 1)}%</td>
        <td>$${fmtNum(m.real_sovereign_defaults_cum_k, 0)}k</td>
      </tr>`;
    }).join("");

    const recipeCard = `<div class="card">
      <h2>Complete 7-Arrangement Policy Recipes &amp; Extended Century Telemetry</h2>
      <div class="tbl-wrap"><table>
        <thead><tr>
          <th>Arrangement</th><th>NGDP</th><th>IOR</th><th>RRR</th><th>Tax</th><th>Gov×</th>
          <th>Births / Deaths</th><th>MedCov</th><th>Co-Res%</th><th>Doc / Eng</th>
          <th>Land</th><th>Addict%</th><th>SchQ</th><th>Infra</th>
          <th>NGDP / CPI</th><th>Rate</th><th>Real SovDef</th>
        </tr></thead>
        <tbody>${recipeRows}</tbody>
      </table></div>
    </div>`;

    const sel = DATA.stats[state.statKey] || {};
    const inspRows = ALL_STAT_METRICS.map(([mk, ml, mu]) => {
      const a = sel[mk];
      if (!a) return "";
      const [d, t, p, n] = a;
      return `<tr><td><strong>${ml}</strong></td><td>${fmtSigned(d, Math.abs(d) >= 100 ? 1 : 3, mu ? " " + mu : "")}</td><td>${t.toFixed(3)}</td><td>${fmtP(p)}</td><td>${n}</td></tr>`;
    }).join("");

    const inspCard = `<div class="card">
      <div class="chart-head">
        <div>
          <h2>Full 37-Metric Paired t-Test Inspector</h2>
          <div class="sub">Inspect exact mean difference, t-statistic, and two-sided p-value for any contrast.</div>
        </div>
        <select class="ctrl-sel" id="statSel">
          ${Object.keys(DATA.stats).map((k) => `<option value="${k}" ${state.statKey === k ? 'selected' : ''}>${STAT_LABELS[k] || k}</option>`).join("")}
        </select>
      </div>
      <div class="tbl-wrap" style="max-height:380px;"><table>
        <thead><tr><th>Metric</th><th>Mean Diff (A − B)</th><th>t-stat (df=2)</th><th>Two-Sided p-value</th><th>Pairs (N)</th></tr></thead>
        <tbody>${inspRows}</tbody>
      </table></div>
    </div>`;

    const seedRows = DATA.worlds.map((w) => {
      const c = DATA.cells[w.cid];
      return `<tr>
        <td><span class="arr-dot" style="background:${ARR_COLORS[w.cid]};margin-right:6px;"></span><strong>${c.short}</strong></td>
        <td>${w.seed}</td>
        <td>${fmtNum(w.souls, 0)}</td>
        <td>${fmtNum(w.le_end, 1)}y</td>
        <td>${fmtNum(w.le_5y, 1)}y</td>
        <td>${fmtNum(w.le_med, 1)}y</td>
        <td>${fmtNum(w.med_tfp, 3)}</td>
        <td>${fmtNum(w.farm_tfp, 3)}</td>
        <td>${fmtNum(w.tfp, 3)}</td>
        <td>${fmtNum(w.y_avg, 1)}</td>
        <td>${fmtNum(w.unemp, 1)}%</td>
        <td>${w.fam}</td>
        <td>$${fmtNum(w.ubi, 1)}</td>
        <td class="${w.debt > 500 ? 'warn-cell' : ''}">${w.debt > 500 ? '100k%*' : fmtNum(w.debt, 1) + '%'}</td>
        <td>${w.sov_q}</td>
        <td>${w.fail}</td>
        <td>${fmtNum(w.gini, 3)}</td>
      </tr>`;
    }).join("");

    const seedCard = `<div class="card">
      <h2>All 21 Individual Century Worlds (Seed-Level Audit)</h2>
      <div class="tbl-wrap" style="max-height:420px;"><table>
        <thead><tr>
          <th>Arrangement</th><th>Seed</th><th>Souls</th><th>LE_end</th><th>LE_5y</th><th>LE_med</th>
          <th>MedTFP</th><th>FarmTFP</th><th>TFP</th><th>Y/Ad</th><th>Unemp</th><th>FamQ</th>
          <th>UBI$</th><th>Debt%</th><th>SovQ</th><th>Fails</th><th>Gini</th>
        </tr></thead>
        <tbody>${seedRows}</tbody>
      </table></div>
    </div>`;

    return recipeCard + inspCard + seedCard;
  }

  function renderTab4() {
    const vsCtrl = [
      "1_nordic_vs_ctrl",
      "2_maxsci_vs_ctrl",
      "3_highgrow_vs_ctrl",
      "4_swiss_vs_ctrl",
      "5_lowtax_vs_ctrl",
      "7_fusion_vs_ctrl",
    ];
    const topPairs = [
      "7_fusion_vs_1_nordic",
      "7_fusion_vs_2_maxsci",
      "2_maxsci_vs_1_nordic",
      "1_nordic_vs_3_highgrow",
      "1_nordic_vs_5_lowtax",
      "2_maxsci_vs_3_highgrow",
      "2_maxsci_vs_5_lowtax",
      "7_fusion_vs_3_highgrow",
      "7_fusion_vs_5_lowtax",
      "3_highgrow_vs_5_lowtax",
    ];
    return (
      renderCheckpointMatrix()
      + renderStatMatrix(vsCtrl, "Paired t-Tests: All 6 Arrangements vs. 6. Exp 4 UBI Control")
      + renderStatMatrix(topPairs, "Paired t-Tests: Top Arrangements Head-to-Head")
      + renderFullSummaryAndInspector()
    );
  }

  function attachDynamicEvents() {
    // Scatter controls
    const scX = document.getElementById("scXSel");
    const scY = document.getElementById("scYSel");
    if (scX) {
      scX.value = state.scX;
      scX.addEventListener("change", () => { state.scX = scX.value; render(); });
    }
    if (scY) {
      scY.value = state.scY;
      scY.addEventListener("change", () => { state.scY = scY.value; render(); });
    }
    const scT = document.getElementById("scSeedToggle");
    if (scT) scT.addEventListener("click", () => { state.scShowSeeds = !state.scShowSeeds; render(); });
    document.querySelectorAll(".sc-preset").forEach((b) => {
      b.addEventListener("click", () => {
        state.scX = b.getAttribute("data-x");
        state.scY = b.getAttribute("data-y");
        render();
      });
    });

    // Leaderboard sorting
    document.querySelectorAll(".lb-sort").forEach((th) => {
      th.addEventListener("click", () => {
        const col = th.getAttribute("data-col");
        if (state.sortCol === col) state.sortAsc = !state.sortAsc;
        else { state.sortCol = col; state.sortAsc = col === "short" || col === "famine_quarters" || col === "bank_failures_total" || col === "unemp_rate_avg_pct" || col === "wealth_gini_end"; }
        render();
      });
    });

    // Debt scale toggle
    document.querySelectorAll(".debt-scale").forEach((b) => {
      b.addEventListener("click", () => { state.debtScale = b.getAttribute("data-sc"); render(); });
    });

    // Checkpoint metric selector
    document.querySelectorAll(".cp-btn").forEach((b) => {
      b.addEventListener("click", () => { state.cpMetric = b.getAttribute("data-cp"); render(); });
    });
    const cpSel = document.getElementById("cpSel");
    if (cpSel) cpSel.addEventListener("change", () => { state.cpMetric = cpSel.value; render(); });

    // Full stat inspector dropdown
    const stSel = document.getElementById("statSel");
    if (stSel) stSel.addEventListener("change", () => { state.statKey = stSel.value; render(); });

    // Click/scrub on SVG charts
    document.querySelectorAll('svg.chart[data-chart="cent"]').forEach((svg) => {
      const updateFromEvent = (ev) => {
        const rect = svg.getBoundingClientRect();
        const relX = ((ev.clientX - rect.left) / rect.width) * 580;
        const frac = Math.max(0, Math.min(1, (relX - 58) / (580 - 58 - 16)));
        const idx = Math.round(frac * (DATA.qs.length - 1));
        if (idx !== state.qIdx) {
          state.qIdx = idx;
          syncSliderUI();
          render();
        }
      };
      let dragging = false;
      svg.addEventListener("pointerdown", (ev) => { dragging = true; updateFromEvent(ev); });
      svg.addEventListener("pointermove", (ev) => { if (dragging) updateFromEvent(ev); });
      window.addEventListener("pointerup", () => { dragging = false; });
    });
  }

  function syncSliderUI() {
    const q = DATA.qs[state.qIdx];
    document.getElementById("qSlider").value = String(state.qIdx);
    document.getElementById("qLabel").textContent = `Q${q} (Yr ${(q / 4).toFixed(0)})`;
  }

  function render() {
    const el = document.getElementById("content");
    if (state.tab === "t1") el.innerHTML = renderTab1();
    else if (state.tab === "t2") el.innerHTML = renderTab2();
    else if (state.tab === "t3") el.innerHTML = renderTab3();
    else el.innerHTML = renderTab4();
    attachDynamicEvents();
  }

  // Wire static controls
  document.querySelectorAll(".tab-btn").forEach((b) => {
    b.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach((x) => x.classList.remove("active"));
      b.classList.add("active");
      state.tab = b.getAttribute("data-tab");
      render();
    });
  });

  document.getElementById("qSlider").addEventListener("input", (ev) => {
    state.qIdx = Number(ev.target.value);
    syncSliderUI();
    render();
  });

  document.querySelectorAll(".q-jump").forEach((b) => {
    b.addEventListener("click", () => {
      const targetQ = Number(b.getAttribute("data-q"));
      const idx = DATA.qs.indexOf(targetQ);
      if (idx >= 0) {
        state.qIdx = idx;
        syncSliderUI();
        render();
      }
    });
  });

  document.querySelectorAll(".seed-btn").forEach((b) => {
    b.addEventListener("click", () => {
      document.querySelectorAll(".seed-btn").forEach((x) => x.classList.remove("active"));
      b.classList.add("active");
      state.seedMode = b.getAttribute("data-seed");
      render();
    });
  });

  renderMeta();
  renderArrBar();
  syncSliderUI();
  render();
})();
</script>
</body>
</html>
"""


def main() -> None:
    raw = json.loads(IN_JSON.read_text(encoding="utf-8"))
    compact = build_compact_data(raw)
    data_str = json.dumps(compact, separators=(",", ":"))
    html = HTML_TEMPLATE.replace("__DATA_JSON__", data_str)
    OUT_HTML.write_text(html, encoding="utf-8")
    print(f"Wrote {OUT_HTML} ({len(html):,} bytes)")


if __name__ == "__main__":
    main()
