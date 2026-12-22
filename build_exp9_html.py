"""
build_exp9_html.py
Generates the self-contained 4-tab interactive HTML explorer for Experiment 9
(19-World 100-Year First-Principles Structural Realism Stage 2 & 3,000-Adult Scale Study)
from results/structural_realism_s2.json -> results/exp9_structural_realism_s2.html.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List


ROOT = Path(__file__).resolve().parent
IN_JSON = ROOT / "results" / "structural_realism_s2.json"
OUT_HTML = ROOT / "results" / "exp9_structural_realism_s2.html"


def build_compact_data(raw: Dict[str, Any]) -> Dict[str, Any]:
    n_y = int(raw["meta"]["horizon_years"])
    years = list(range(1, n_y + 1))

    cells_out: Dict[str, Any] = {}
    for cid in raw["cell_order"]:
        c = raw["cells"][cid]
        cells_out[cid] = {
            "id": cid,
            "lbl": c["label"],
            "short": c["short_label"],
            "color": c["color"],
            "flags": {
                "dyn_banks": bool(c["enable_dynamic_banking"]),
                "init_banks": int(c["init_banks"]),
                "school_fisc": bool(c["enable_smooth_fiscal_school"]),
                "gig": bool(c["enable_gig_clearing"]),
                "organic": bool(c["enable_organic_dynamics"]),
                "init_adults": int(c["init_adults"]),
            },
            "m": c["mean"],
            "med": c["median"],
            "sd": c["std"],
            "cp": c["checkpoints_mean"],
            "t": c["traj_annual_mean"],
            "ts": c.get("traj_annual_seeds", {}),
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
            "ad0": w["init_adults"],
            "tx": w["total_tx"],
            "drift": w["max_sfc_drift_cents"],
            "out_y": w["real_output_per_adult_end"],
            "ess_y": w["real_gdp_essentials_pa_end"],
            "cpi_y": w["cpi_real_gdp_per_adult_end"],
            "tfp": w["mean_tfp_end"],
            "med_tfp": w["med_frontier_tfp_end"],
            "farm_tfp": w["farm_frontier_tfp_end"],
            "le_end": w["le_end_yrs"],
            "le_med": w["le_median_yrs"],
            "souls": w["souls_end"],
            "fam": w["famine_quarters"],
            "food_std": w["food_price_yoy_std_pct"],
            "out_std": w["real_out_pa_yoy_std_pct"],
            "bks_end": w["active_banks_end"],
            "bks_avg": w["active_banks_avg"],
            "b_ent": w["bank_entries_total"],
            "b_ext": w["bank_exits_total"],
            "bfail": w["bank_failures_total"],
            "unemp": w["unemp_rate_avg_pct"],
            "gig_sh": w["informal_gig_share_avg_pct"],
            "gig_p": w["hh_serv_clear_price_avg_usd"],
            "gp_avg": w["mean_guild_proficiency_avg"],
            "sq_avg": w["school_quality_avg"],
            "crime": w["crime_incidents_total"],
            "cr_1k": w["crime_per_1k_adults_q"],
            "gig_cr": w["gig_crime_total"],
            "js_k": w["job_switch_know_transfers_total"],
            "lf4_m": w["large_families_4plus_max"],
            "gini": w["wealth_gini_end"],
            "own": w["homeownership_end_pct"],
        }
        for w in raw["worlds"]
    ]

    return {
        "meta": raw["meta"],
        "years": years,
        "cell_order": raw["cell_order"],
        "cells": cells_out,
        "stats": stats_out,
        "scale_s101": raw.get("scale_compare_s101", {}),
        "worlds": worlds_out,
    }


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Experiment 9 — First-Principles Structural Realism (Stage 2 &amp; 3,000-Adult Scale)</title>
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
  .wrap { max-width: 1460px; margin: 0 auto; display: flex; flex-direction: column; gap: 14px; }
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
  .badge.orange { color: #fb923c; border-color: rgba(251,146,60,0.42); background: rgba(251,146,60,0.09); }
  .tabs { display: flex; flex-wrap: wrap; gap: 6px; border-bottom: 1px solid var(--border); padding-bottom: 10px; }
  .tab-btn { border: 1px solid var(--border); background: var(--card2); color: var(--muted); padding: 8px 14px; border-radius: 8px; font-size: 0.8rem; font-weight: 600; cursor: pointer; transition: all 0.12s; }
  .tab-btn:hover { color: var(--fg); border-color: rgba(56,189,248,0.5); }
  .tab-btn.active { background: var(--accent); color: #0b101b; border-color: transparent; }
  .ctrl-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin-top: 10px; padding-top: 10px; border-top: 1px solid var(--border); font-size: 0.78rem; }
  .ctrl-bar input[type=range] { flex: 1; min-width: 150px; accent-color: var(--accent); cursor: pointer; }
  .arr-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-top: 8px; }
  .arr-chip { display: inline-flex; align-items: center; gap: 5px; padding: 3px 9px; border-radius: 999px; border: 1px solid var(--border); background: var(--card2); color: var(--fg); font-size: 0.72rem; font-weight: 600; cursor: pointer; transition: opacity 0.12s; }
  .arr-chip.off { opacity: 0.30; }
  .arr-dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
  .grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(520px, 1fr)); gap: 14px; }
  .kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(215px, 1fr)); gap: 10px; }
  .kpi { background: var(--card2); border: 1px solid var(--border); border-radius: 10px; padding: 11px 13px; }
  .kpi .k-lbl { font-size: 0.70rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }
  .kpi .k-val { font-size: 1.13rem; font-weight: 700; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; margin-top: 3px; }
  .kpi .k-note { font-size: 0.72rem; color: var(--muted); margin-top: 3px; }
  .chart-head { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; margin-bottom: 5px; flex-wrap: wrap; }
  .legend { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 6px; font-size: 0.71rem; }
  .leg-item { display: inline-flex; align-items: center; gap: 4px; }
  .leg-sw { width: 11px; height: 3px; border-radius: 2px; display: inline-block; }
  svg.chart { width: 100%; height: auto; display: block; user-select: none; cursor: crosshair; }
  svg.bar { width: 100%; height: auto; display: block; user-select: none; }
  table { width: 100%; border-collapse: collapse; font-size: 0.72rem; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
  th, td { padding: 6px 6px; border-bottom: 1px solid rgba(148,163,184,0.14); text-align: right; white-space: nowrap; }
  th:first-child, td:first-child { text-align: left; font-family: -apple-system, BlinkMacSystemFont, "Inter", sans-serif; }
  th { color: var(--muted); font-weight: 600; font-family: -apple-system, BlinkMacSystemFont, "Inter", sans-serif; position: sticky; top: 0; background: var(--card); z-index: 2; }
  th.sortable { cursor: pointer; }
  th.sortable:hover { color: var(--fg); }
  tr:hover td { background: rgba(56,189,248,0.06); }
  .tbl-wrap { overflow-x: auto; max-height: 580px; }
  .callout { background: rgba(56,189,248,0.07); border-left: 3px solid #38bdf8; padding: 10px 13px; border-radius: 0 8px 8px 0; font-size: 0.80rem; }
  .callout.green { background: rgba(52,211,153,0.09); border-left-color: #34d399; }
  .callout.gold { background: rgba(245,158,11,0.09); border-left-color: #f59e0b; }
  .callout.purple { background: rgba(192,132,252,0.09); border-left-color: #c084fc; }
  .callout.orange { background: rgba(251,146,60,0.09); border-left-color: #fb923c; }
  .pill-group { display: inline-flex; gap: 4px; flex-wrap: wrap; align-items: center; }
  .pill-btn { padding: 4px 9px; border-radius: 6px; border: 1px solid var(--border); background: var(--card2); color: var(--muted); font-size: 0.74rem; cursor: pointer; font-weight: 600; }
  .pill-btn:hover { color: var(--fg); }
  .pill-btn.active { background: var(--accent); color: #0b101b; border-color: transparent; }
  select.ctrl-sel { background: var(--card2); color: var(--fg); border: 1px solid var(--border); border-radius: 6px; padding: 5px 9px; font-size: 0.77rem; font-weight: 600; cursor: pointer; }
  .sig3 { color: #34d399; font-weight: 700; }
  .sig2 { color: #38bdf8; font-weight: 700; }
  .sig1 { color: #fbbf24; }
  .pos { color: #34d399; }
  .neg { color: #f87171; }
  .mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
  .tab-panel { display: none; flex-direction: column; gap: 14px; }
  .tab-panel.active { display: flex; }
</style>
</head>
<body>
<div class="wrap">
  <div class="card">
    <div class="header-row">
      <div>
        <h1>Experiment 9 — First-Principles Structural Realism (Stage 2 &amp; 3,000-Adult Scale)</h1>
        <div class="sub">
          7-Cell Paired Century Decomposition (v5.8 Baseline vs. Dynamic Multi-Banking, Smooth Concave Schooling &amp; Uncapped Fiscal, Market-Clearing Gig + Skill Scarring, Organic CapEx/Fertility/Job-Switch Diffusion, All v5.9 Combined, &amp; Scaled 3,000-Adult Town) · Baseline: NGDP Level 4.0%, Tax 35%, RRR 10%, Market-Clearing Treasury, Coupling 1.0×, No Fed Backstop, IOR Off, 2× Staple Pantry, All v5.8 Stage 1 ON
        </div>
        <div class="badges" id="headerBadges"></div>
      </div>
    </div>

    <div class="tabs" style="margin-top:12px;">
      <button class="tab-btn active" data-tab="t1">1. 7-Cell Decomposition &amp; Scale Scorecard</button>
      <button class="tab-btn" data-tab="t2">2. 100-Year Trajectories (Y1–Y100)</button>
      <button class="tab-btn" data-tab="t3">3. Paired Attribution (df=2) &amp; 3k Scale Test</button>
      <button class="tab-btn" data-tab="t4">4. All 19 Worlds &amp; Checkpoints</button>
    </div>

    <div class="arr-bar" id="cellChips"></div>

    <div class="ctrl-bar">
      <span style="font-weight:600;color:var(--muted);">View:</span>
      <div class="pill-group" id="seedModeGroup">
        <button class="pill-btn active" data-seed="mean">Cell Mean</button>
        <button class="pill-btn" data-seed="101">Seed 101</button>
        <button class="pill-btn" data-seed="202">Seed 202</button>
        <button class="pill-btn" data-seed="303">Seed 303</button>
      </div>
      <span style="font-weight:600;color:var(--muted);margin-left:8px;">Cursor Year:</span>
      <input id="yearSlider" type="range" min="1" max="100" value="100" />
      <span id="yearLbl" class="mono" style="font-weight:700;min-width:46px;">Y100</span>
      <button id="playBtn" class="pill-btn">▶ Play</button>
    </div>
  </div>

  <!-- TAB 1 -->
  <div class="tab-panel active" id="t1">
    <div class="kpi-grid" id="kpiGrid"></div>
    <div class="grid-2">
      <div class="card">
        <div class="chart-head">
          <h3>7-Cell Causal &amp; Scale Bar Chart</h3>
          <select id="barMetricSel" class="ctrl-sel">
            <option value="real_gdp_essentials_pa_end" selected>Essentials-Real GDP/Ad ($/yr, Y100)</option>
            <option value="real_output_per_adult_end">Base-Year Real Output/Ad ($/q, Y100)</option>
            <option value="cpi_real_gdp_per_adult_end">CPI-Real GDP/Ad ($/yr, Y100)</option>
            <option value="mean_tfp_end">Economy Mean TFP (Y100)</option>
            <option value="med_frontier_tfp_end">Medical Frontier MedTFP (Y100)</option>
            <option value="le_end_yrs">Period Life Expectancy (yrs, Y100)</option>
            <option value="souls_end">Year-100 Population (Souls)</option>
            <option value="famine_quarters">Century Famine Quarters</option>
            <option value="food_price_yoy_std_pct">Food Price YoY Volatility (%)</option>
            <option value="active_banks_avg">Mean Active Commercial Banks</option>
            <option value="bank_failures_total">Bank Failures (100y Cum)</option>
            <option value="informal_gig_share_avg_pct">Informal Gig Share (%)</option>
            <option value="mean_guild_proficiency_avg">Mean Guild Proficiency</option>
            <option value="crime_per_1k_adults_q">Crime Incidents / 1k Adults / qtr</option>
            <option value="job_switch_know_transfers_total">Job-Switch Know Transfers (100y)</option>
            <option value="large_families_4plus_max">Peak Large Families (4+ Kids)</option>
            <option value="wealth_gini_end">Wealth Gini (Y100)</option>
          </select>
        </div>
        <svg id="barSvg" class="bar" viewBox="0 0 640 300"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Stage 2 Structural Mechanisms &amp; 3,000-Adult Scale Insights</h3>
          <span class="sub">Direct causal attribution across banking, schooling, gig clearing, organic growth, and 3× town scale</span>
        </div>
        <div id="mechanismNotes" style="display:flex;flex-direction:column;gap:8px;margin-top:6px;"></div>
      </div>
    </div>
    <div class="card">
      <div class="chart-head">
        <h2>Complete 7-Cell Century Summary (T0–T5 Means across Matched Seeds 101, 202, 303 + T6 Scaled 3,000-Adult Seed 101)</h2>
        <span class="sub">Stars denote two-sided paired t-test vs. T0_v58_base (df=2): * p&lt;0.10, ** p&lt;0.05, *** p&lt;0.01</span>
      </div>
      <div class="tbl-wrap" id="summaryTableWrap"></div>
    </div>
  </div>

  <!-- TAB 2 -->
  <div class="tab-panel" id="t2">
    <div class="grid-2">
      <div class="card">
        <div class="chart-head">
          <h3>Essentials-Real GDP per Adult ($/yr)</h3>
          <span class="sub mono" id="readoutEss"></span>
        </div>
        <div class="legend" id="legGlobal"></div>
        <svg id="chEss" class="chart" viewBox="0 0 640 245"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Real Output &amp; Purchasing Power</h3>
          <div class="pill-group" id="outModeGroup">
            <button class="pill-btn active" data-out="real_out_pa">RealOut/Ad</button>
            <button class="pill-btn" data-out="cpi_real_gdp_pa">CPI GDP/Ad</button>
          </div>
        </div>
        <svg id="chOut" class="chart" viewBox="0 0 640 245"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Innovation &amp; Job-Switch Diffusion</h3>
          <div class="pill-group" id="tfpModeGroup">
            <button class="pill-btn active" data-tfp="mean_tfp">Mean TFP</button>
            <button class="pill-btn" data-tfp="med_tfp">MedTFP</button>
            <button class="pill-btn" data-tfp="job_switch_know_cum">Job-Switch Know</button>
          </div>
        </div>
        <svg id="chTfp" class="chart" viewBox="0 0 640 245"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Demographics, Longevity &amp; Large Families</h3>
          <div class="pill-group" id="demoModeGroup">
            <button class="pill-btn active" data-demo="le_yrs">Period LE (y)</button>
            <button class="pill-btn" data-demo="souls">Total Souls</button>
            <button class="pill-btn" data-demo="famine_cum">Cum Famines</button>
            <button class="pill-btn" data-demo="large_fam_4plus">4+ Kid Families</button>
          </div>
        </div>
        <svg id="chDemo" class="chart" viewBox="0 0 640 245"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Dynamic Banking &amp; School Quality</h3>
          <div class="pill-group" id="bankModeGroup">
            <button class="pill-btn active" data-bank="active_banks">Active Banks</button>
            <button class="pill-btn" data-bank="bank_failures_cum">Cum Bank Fails</button>
            <button class="pill-btn" data-bank="school_quality">School Quality</button>
          </div>
        </div>
        <svg id="chBank" class="chart" viewBox="0 0 640 245"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Gig Market, Skill Scarring, Crime &amp; Inequality</h3>
          <div class="pill-group" id="gigModeGroup">
            <button class="pill-btn active" data-gig="gig_share_pct">Gig Share (%)</button>
            <button class="pill-btn" data-gig="mean_guild_prof">Guild Prof</button>
            <button class="pill-btn" data-gig="crime_yr">Crime / yr</button>
            <button class="pill-btn" data-gig="unemp_pct">Unemp (%)</button>
            <button class="pill-btn" data-gig="wealth_gini">Wealth Gini</button>
          </div>
        </div>
        <svg id="chGig" class="chart" viewBox="0 0 640 245"></svg>
      </div>
    </div>
  </div>

  <!-- TAB 3 -->
  <div class="tab-panel" id="t3">
    <div class="card">
      <div class="chart-head">
        <h2>Paired Causal Attribution vs. T0_v58_base (Exact Matched-Seed t-Tests, df = 2)</h2>
        <select id="statCompSel" class="ctrl-sel">
          <option value="T5_v59_all_vs_T0_v58_base" selected>T5 All v5.9 Stage 2 ON vs. T0 v5.8 Base</option>
          <option value="T1_dyn_banks_vs_T0_v58_base">T1 Dynamic Multi-Bank Only vs. T0 v5.8 Base</option>
          <option value="T2_school_fisc_vs_T0_v58_base">T2 Smooth School &amp; Uncapped Fiscal Only vs. T0 v5.8 Base</option>
          <option value="T3_gig_market_vs_T0_v58_base">T3 Market-Clearing Gig + Skill Scarring Only vs. T0 v5.8 Base</option>
          <option value="T4_organic_vs_T0_v58_base">T4 Smooth CapEx + Bio Fertility + Job-Switch Only vs. T0 v5.8 Base</option>
        </select>
      </div>
      <div class="tbl-wrap" id="statsTableWrap"></div>
    </div>
    <div class="card">
      <div class="chart-head">
        <h2>Matched Seed-101 Town Scale Test: 3,000 Adults (6 Init Banks) vs. 1,000 Adults (4 Init Banks)</h2>
        <span class="sub">Direct test of whether 3× town scale reduces macro volatility, famines, and banking/firm fragility under full v5.9 physics</span>
      </div>
      <div class="tbl-wrap" id="scaleTableWrap"></div>
    </div>
  </div>

  <!-- TAB 4 -->
  <div class="tab-panel" id="t4">
    <div class="card">
      <div class="chart-head">
        <h2>Multi-Decade Checkpoints (Y10 · Y25 · Y50 · Y75 · Y100)</h2>
        <div class="pill-group" id="cpYearGroup">
          <button class="pill-btn" data-cp="Y10">Y10</button>
          <button class="pill-btn" data-cp="Y25">Y25</button>
          <button class="pill-btn" data-cp="Y50">Y50</button>
          <button class="pill-btn" data-cp="Y75">Y75</button>
          <button class="pill-btn active" data-cp="Y100">Y100</button>
        </div>
      </div>
      <div class="tbl-wrap" id="cpTableWrap"></div>
    </div>
    <div class="card">
      <div class="chart-head">
        <h2>All 19 Individual Century Worlds (Click Any Column Header to Sort)</h2>
        <select id="worldFilterSel" class="ctrl-sel">
          <option value="ALL" selected>All 7 Cells (19 Worlds)</option>
        </select>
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
  year: D.years[D.years.length - 1],
  playing: false,
  timer: null,
  barMetric: 'real_gdp_essentials_pa_end',
  outMetric: 'real_out_pa',
  tfpMetric: 'mean_tfp',
  demoMetric: 'le_yrs',
  bankMetric: 'active_banks',
  gigMetric: 'gig_share_pct',
  statComp: 'T5_v59_all_vs_T0_v58_base',
  cpYear: 'Y100',
  worldFilter: 'ALL',
  worldSortKey: 'ess_y',
  worldSortDir: -1,
};

function fmt(v, d = 1) {
  if (v === null || v === undefined || !Number.isFinite(v)) return '—';
  return Number(v).toLocaleString(undefined, { minimumFractionDigits: d, maximumFractionDigits: d });
}
function sgn(v, d = 1) {
  if (!Number.isFinite(v)) return '—';
  return (v >= 0 ? '+' : '') + fmt(v, d);
}
function pStars(p) {
  if (p < 0.01) return '<span class="sig3">***</span>';
  if (p < 0.05) return '<span class="sig2">**</span>';
  if (p < 0.10) return '<span class="sig1">*</span>';
  return '';
}
function pStr(p) {
  if (p < 0.0001) return '<0.0001';
  return p.toFixed(4);
}
function getSeries(cid, fk) {
  const c = D.cells[cid];
  if (!c) return [];
  if (state.seedMode === 'mean') return (c.t && c.t[fk]) ? c.t[fk] : [];
  if (c.ts && c.ts[state.seedMode] && c.ts[state.seedMode][fk]) return c.ts[state.seedMode][fk];
  return [];
}

function renderBadges() {
  const ig = D.meta.integrity;
  const txM = (ig.total_transactions / 1e6).toFixed(1);
  document.getElementById('headerBadges').innerHTML = [
    `<span class="badge cyan">${D.meta.n_worlds} Century Worlds (${(D.meta.n_worlds * D.meta.horizon_quarters).toLocaleString()}q)</span>`,
    `<span class="badge ok">${txM}M Zero-Sum Tx · ${ig.crashed_worlds} Crashes · $${(ig.max_sfc_drift_cents / 100).toFixed(2)} Drift</span>`,
    `<span class="badge ok">${ig.total_nan_inf} NaN/Inf · ${ig.total_zombie_bank_qtrs} Zombie Bank Qtrs</span>`,
    `<span class="badge purple">Matched Seeds: ${D.meta.matched_seeds.join(', ')} (df=2)</span>`,
    `<span class="badge orange">Includes 3,000-Adult Scale World (Seed 101)</span>`,
    `<span class="badge gold">Wall Time: ${ig.wall_time_sec}s</span>`,
  ].join('');
}

function renderChips() {
  document.getElementById('cellChips').innerHTML = D.cell_order.map(cid => {
    const c = D.cells[cid];
    const on = state.visible.has(cid);
    return `<button class="arr-chip ${on ? '' : 'off'}" data-cid="${cid}"><span class="arr-dot" style="background:${c.color}"></span>${c.short}</button>`;
  }).join('');
  document.querySelectorAll('#cellChips .arr-chip').forEach(btn => {
    btn.addEventListener('click', () => {
      const cid = btn.dataset.cid;
      if (state.visible.has(cid) && state.visible.size > 1) state.visible.delete(cid);
      else state.visible.add(cid);
      renderAll();
    });
  });
  document.getElementById('legGlobal').innerHTML = D.cell_order.filter(cid => state.visible.has(cid)).map(cid => {
    const c = D.cells[cid];
    return `<span class="leg-item"><span class="leg-sw" style="background:${c.color}"></span>${c.short}</span>`;
  }).join('');
}

function renderKpis() {
  const t0 = D.cells['T0_v58_base'].m;
  const t5 = D.cells['T5_v59_all'].m;
  const t6 = D.cells['T6_v59_3000'].m;
  const sc = D.scale_s101 || {};
  const st5 = D.stats['T5_v59_all_vs_T0_v58_base'] || {};
  const pct = (a, b) => b ? sgn(100 * (a - b) / Math.abs(b), 1) + '%' : '—';
  const fVol1k = sc.food_price_yoy_std_pct ? sc.food_price_yoy_std_pct.v59_1000_s101 : 0;
  const fVol3k = sc.food_price_yoy_std_pct ? sc.food_price_yoy_std_pct.v59_3000_s101 : 0;
  const fam1k = sc.famine_quarters ? sc.famine_quarters.v59_1000_s101 : 0;
  const fam3k = sc.famine_quarters ? sc.famine_quarters.v59_3000_s101 : 0;
  const cards = [
    {
      lbl: 'Essentials-Real GDP/Ad (Y100)',
      val: `$${fmt(t5.real_gdp_essentials_pa_end, 0)}`,
      note: `vs $${fmt(t0.real_gdp_essentials_pa_end, 0)} v5.8 (${pct(t5.real_gdp_essentials_pa_end, t0.real_gdp_essentials_pa_end)}) ${st5.real_gdp_essentials_pa_end ? pStars(st5.real_gdp_essentials_pa_end[2]) : ''} · 3k: $${fmt(t6.real_gdp_essentials_pa_end, 0)}`,
    },
    {
      lbl: 'Mean / Med TFP (Y100)',
      val: `${fmt(t5.mean_tfp_end, 2)}× / ${fmt(t5.med_frontier_tfp_end, 2)}×`,
      note: `v5.8 ${fmt(t0.mean_tfp_end, 2)}× / ${fmt(t0.med_frontier_tfp_end, 2)}× · Job-Switch Know: ${fmt(t5.job_switch_know_transfers_total, 0)}`,
    },
    {
      lbl: 'Dynamic Banking (v5.9)',
      val: `${fmt(t5.active_banks_end, 1)} Banks`,
      note: `+${fmt(t5.bank_entries_total, 1)} entries / −${fmt(t5.bank_exits_total, 1)} P&A exits · Fails ${fmt(t5.bank_failures_total, 1)} vs ${fmt(t0.bank_failures_total, 1)} v5.8`,
    },
    {
      lbl: 'Gig Clearing & Skill Scarring',
      val: `${fmt(t5.informal_gig_share_avg_pct, 1)}% / ${fmt(t5.mean_guild_proficiency_avg, 3)}`,
      note: `Clearing $${fmt(t5.hh_serv_clear_price_avg_usd, 1)} · Unemp ${fmt(t5.unemp_rate_avg_pct, 1)}% vs ${fmt(t0.unemp_rate_avg_pct, 1)}% · Gig Crime ${fmt(t5.gig_crime_total, 0)}`,
    },
    {
      lbl: 'Longevity, Souls & 4+ Families',
      val: `${fmt(t5.le_end_yrs, 1)}y / ${fmt(t5.souls_end, 0)}`,
      note: `v5.8 ${fmt(t0.le_end_yrs, 1)}y / ${fmt(t0.souls_end, 0)} · Peak 4+ Kid Families: ${fmt(t5.large_families_4plus_max, 0)} (3k: ${fmt(t6.large_families_4plus_max, 0)})`,
    },
    {
      lbl: '3,000-Adult Scale Effect (S101)',
      val: `${fmt(t6.souls_end, 0)} Souls`,
      note: `Food σ: ${fmt(fVol1k, 1)}% → ${fmt(fVol3k, 1)}% · Famines: ${fmt(fam1k, 0)}q → ${fmt(fam3k, 0)}q · ${fmt(t6.active_banks_end, 0)} Banks`,
    },
  ];
  document.getElementById('kpiGrid').innerHTML = cards.map(k =>
    `<div class="kpi"><div class="k-lbl">${k.lbl}</div><div class="k-val">${k.val}</div><div class="k-note">${k.note}</div></div>`
  ).join('');
}

function renderBarChart() {
  const svg = document.getElementById('barSvg');
  const mk = state.barMetric;
  const rows = D.cell_order.filter(cid => state.visible.has(cid)).map(cid => ({
    cid,
    lbl: D.cells[cid].short,
    color: D.cells[cid].color,
    val: Number(D.cells[cid].m[mk] || 0),
    sd: Number(D.cells[cid].sd[mk] || 0),
  }));
  const W = 640, H = 300, padL = 138, padR = 76, padT = 16, padB = 26;
  const maxV = Math.max(1e-6, ...rows.map(r => r.val + r.sd * 0.4)) * 1.12;
  const bh = Math.min(28, (H - padT - padB) / Math.max(1, rows.length) - 7);
  const stepY = (H - padT - padB) / Math.max(1, rows.length);
  const xOf = v => padL + (v / maxV) * (W - padL - padR);

  let html = '';
  for (let g = 0; g <= 4; g++) {
    const gv = (maxV * g) / 4;
    const gx = xOf(gv);
    html += `<line x1="${gx}" y1="${padT}" x2="${gx}" y2="${H - padB}" stroke="rgba(148,163,184,0.14)" stroke-dasharray="3,3"/>`;
    html += `<text x="${gx}" y="${H - 8}" fill="#94a3b8" font-size="10" text-anchor="middle" font-family="ui-monospace,monospace">${gv >= 100 ? fmt(gv, 0) : fmt(gv, 2)}</text>`;
  }
  rows.forEach((r, i) => {
    const cy = padT + i * stepY + stepY / 2;
    const x1 = xOf(Math.max(0, r.val));
    const isMoney = mk.includes('gdp') || mk.includes('output');
    const isDec = mk.includes('tfp') || mk.includes('gini') || mk.includes('proficiency');
    const valStr = isMoney ? '$' + fmt(r.val, 0) : (isDec ? fmt(r.val, 3) : fmt(r.val, 1));
    html += `<text x="${padL - 8}" y="${cy + 4}" fill="#e2e8f0" font-size="11" text-anchor="end" font-weight="600">${r.lbl}</text>`;
    html += `<rect x="${padL}" y="${cy - bh / 2}" width="${Math.max(2, x1 - padL)}" height="${bh}" rx="5" fill="${r.color}" fill-opacity="0.88"/>`;
    if (r.sd > 0) {
      const ex0 = xOf(Math.max(0, r.val - r.sd));
      const ex1 = xOf(Math.min(maxV, r.val + r.sd));
      html += `<line x1="${ex0}" y1="${cy}" x2="${ex1}" y2="${cy}" stroke="#f8fafc" stroke-width="1.5" opacity="0.65"/>`;
    }
    html += `<text x="${x1 + 6}" y="${cy + 4}" fill="#f1f5f9" font-size="10.5" font-family="ui-monospace,monospace" font-weight="700">${valStr}</text>`;
  });
  svg.innerHTML = html;
}

function renderMechanismNotes() {
  const t0 = D.cells['T0_v58_base'].m;
  const t1 = D.cells['T1_dyn_banks'].m;
  const t2 = D.cells['T2_school_fisc'].m;
  const t3 = D.cells['T3_gig_market'].m;
  const t4 = D.cells['T4_organic'].m;
  const t5 = D.cells['T5_v59_all'].m;
  const t6 = D.cells['T6_v59_3000'].m;
  const sc = D.scale_s101 || {};

  document.getElementById('mechanismNotes').innerHTML = `
    <div class="callout">
      <strong>1. Dynamic Multi-Bank System (<code>T1</code>):</strong>
      Replaces the fixed BankA/BankB duopoly with endogenous <code>Bank1..BankN</code> charters funded by citizen syndicates (+<span class="mono">${fmt(t1.bank_entries_total, 1)}</span> entries) and Purchase &amp; Assumption mergers (−<span class="mono">${fmt(t1.bank_exits_total, 1)}</span> exits), ending at <span class="mono">${fmt(t1.active_banks_end, 1)}</span> banks while shifting bank failures <span class="mono">${fmt(t0.bank_failures_total, 1)} → ${fmt(t1.bank_failures_total, 1)}</span>.
    </div>
    <div class="callout purple">
      <strong>2. Smooth Concave Schooling (0.35 Floor) &amp; Uncapped Fiscal (<code>T2</code>):</strong>
      Anchors <code>school_quality</code> to actual dependent kids (mean <span class="mono">${fmt(t2.school_quality_avg, 3)}</span> vs <span class="mono">${fmt(t0.school_quality_avg, 3)}</span>), removes the <code>[0.35, 1.85]</code> fiscal clamp, and couples low schooling (&lt;0.65) to property crime (total crime <span class="mono">${fmt(t0.crime_incidents_total, 0)} → ${fmt(t2.crime_incidents_total, 0)}</span>).
    </div>
    <div class="callout gold">
      <strong>3. Market-Clearing Gig + Skill Scarring + Informal Leakage (<code>T3</code>):</strong>
      Walrasian clearing clears personal services at mean <span class="mono">$${fmt(t3.hh_serv_clear_price_avg_usd, 1)}</span> (<span class="mono">${fmt(t3.informal_gig_share_avg_pct, 1)}%</span> informal share, <span class="mono">${fmt(t3.gig_crime_total, 0)}</span> gig disputes), while out-of-guild specialist decay brings mean proficiency to <span class="mono">${fmt(t3.mean_guild_proficiency_avg, 3)}</span> and shifts Mean TFP <span class="mono">${fmt(t0.mean_tfp_end, 2)}× → ${fmt(t3.mean_tfp_end, 2)}×</span>.
    </div>
    <div class="callout green">
      <strong>4. Organic CapEx, Biological Fertility &amp; Job-Switch Diffusion (<code>T4</code> → <code>T5</code>):</strong>
      Replaces hard 0.78 CapEx / 3-kid / flat-age cliffs with continuous utilization scaling, ages 18–46 biological fertility, luxury-housing 4+ kid families (peak <span class="mono">${fmt(t4.large_families_4plus_max, 0)}</span> in T4, <span class="mono">${fmt(t5.large_families_4plus_max, 0)}</span> in T5), and <span class="mono">${fmt(t5.job_switch_know_transfers_total, 0)}</span> specialist knowledge transfers on hire/poach.
    </div>
    <div class="callout orange">
      <strong>5. 3,000-Adult Town Scale Test (<code>T6</code> vs. <code>T5</code> Seed 101):</strong>
      Scaling 3× (3,000 adults, 6 initial banks) shifts Food YoY volatility <span class="mono">${fmt(sc.food_price_yoy_std_pct ? sc.food_price_yoy_std_pct.v59_1000_s101 : 0, 1)}% → ${fmt(sc.food_price_yoy_std_pct ? sc.food_price_yoy_std_pct.v59_3000_s101 : 0, 1)}%</span>, RealOut/Ad YoY σ <span class="mono">${fmt(sc.real_out_pa_yoy_std_pct ? sc.real_out_pa_yoy_std_pct.v59_1000_s101 : 0, 1)}% → ${fmt(sc.real_out_pa_yoy_std_pct ? sc.real_out_pa_yoy_std_pct.v59_3000_s101 : 0, 1)}%</span>, Famines <span class="mono">${fmt(sc.famine_quarters ? sc.famine_quarters.v59_1000_s101 : 0, 0)}q → ${fmt(sc.famine_quarters ? sc.famine_quarters.v59_3000_s101 : 0, 0)}q</span>, and Bank Failures <span class="mono">${fmt(sc.bank_failures_total ? sc.bank_failures_total.v59_1000_s101 : 0, 0)} → ${fmt(sc.bank_failures_total ? sc.bank_failures_total.v59_3000_s101 : 0, 0)}</span> with <span class="mono">${fmt(t6.souls_end, 0)}</span> souls at Y100.
    </div>
  `;
}

function renderSummaryTable() {
  const cols = [
    ['real_output_per_adult_end', 'RealOut/Ad', 1, true],
    ['real_gdp_essentials_pa_end', 'EssGDP/Ad', 0, true],
    ['mean_tfp_end', 'TFP', 2, false],
    ['med_frontier_tfp_end', 'MedTFP', 2, false],
    ['le_end_yrs', 'LE_end', 1, false],
    ['le_median_yrs', 'LE_med', 1, false],
    ['souls_end', 'Souls', 0, false],
    ['famine_quarters', 'Famines', 1, false],
    ['active_banks_end', 'Banks (+/−)', 1, false],
    ['bank_failures_total', 'BFails', 1, false],
    ['unemp_rate_avg_pct', 'Unemp%', 1, false],
    ['informal_gig_share_avg_pct', 'Gig%', 1, false],
    ['mean_guild_proficiency_avg', 'GuildProf', 3, false],
    ['crime_incidents_total', 'Crime', 0, false],
    ['job_switch_know_transfers_total', 'JS-Know', 0, false],
    ['large_families_4plus_max', '4+Kids(Pk)', 0, false],
    ['wealth_gini_end', 'Gini', 3, false],
  ];
  let html = '<table><thead><tr><th>Cell</th>' + cols.map(c => `<th>${c[1]}</th>`).join('') + '</tr></thead><tbody>';
  D.cell_order.forEach(cid => {
    const c = D.cells[cid];
    const st = D.stats[`${cid}_vs_T0_v58_base`] || {};
    html += `<tr><td><span class="arr-dot" style="background:${c.color};margin-right:6px;"></span><strong>${c.short}</strong></td>`;
    cols.forEach(([mk, _, dec, isD]) => {
      const v = c.m[mk];
      const stars = (cid !== 'T0_v58_base' && cid !== 'T6_v59_3000' && st[mk]) ? ' ' + pStars(st[mk][2]) : '';
      if (mk === 'active_banks_end') {
        html += `<td>${fmt(v, 1)} (+${fmt(c.m.bank_entries_total, 0)}/−${fmt(c.m.bank_exits_total, 0)})</td>`;
      } else {
        html += `<td>${isD ? '$' : ''}${fmt(v, dec)}${stars}</td>`;
      }
    });
    html += '</tr>';
  });
  html += '</tbody></table>';
  document.getElementById('summaryTableWrap').innerHTML = html;
}

function drawLineChart(svgId, fk, opts = {}) {
  const svg = document.getElementById(svgId);
  const cids = D.cell_order.filter(cid => state.visible.has(cid));
  const series = cids.map(cid => ({ cid, color: D.cells[cid].color, vals: getSeries(cid, fk) })).filter(s => s.vals.length > 0);
  const W = 640, H = 245, padL = 56, padR = 16, padT = 14, padB = 26;
  if (!series.length) { svg.innerHTML = ''; return; }
  const allV = series.flatMap(s => s.vals).filter(Number.isFinite);
  let yMin = opts.zeroMin ? 0 : Math.min(...allV);
  let yMax = Math.max(...allV);
  if (Math.abs(yMax - yMin) < 1e-6) { yMin -= 1; yMax += 1; }
  const padY = (yMax - yMin) * 0.08;
  if (!opts.zeroMin) yMin -= padY;
  yMax += padY;
  const nX = D.years.length;
  const xOf = idx => padL + (idx / Math.max(1, nX - 1)) * (W - padL - padR);
  const yOf = v => padT + (1 - (v - yMin) / (yMax - yMin)) * (H - padT - padB);

  let html = '';
  for (let g = 0; g <= 4; g++) {
    const gv = yMin + ((yMax - yMin) * g) / 4;
    const gy = yOf(gv);
    html += `<line x1="${padL}" y1="${gy}" x2="${W - padR}" y2="${gy}" stroke="rgba(148,163,184,0.14)" stroke-dasharray="3,3"/>`;
    const lbl = gv >= 1000 ? fmt(gv, 0) : (gv >= 10 ? fmt(gv, 1) : fmt(gv, 2));
    html += `<text x="${padL - 6}" y="${gy + 3.5}" fill="#94a3b8" font-size="10" text-anchor="end" font-family="ui-monospace,monospace">${lbl}</text>`;
  }
  [1, 25, 50, 75, 100].forEach(yr => {
    const xi = Math.min(nX - 1, yr - 1);
    const gx = xOf(xi);
    html += `<text x="${gx}" y="${H - 7}" fill="#94a3b8" font-size="10" text-anchor="middle" font-family="ui-monospace,monospace">Y${yr}</text>`;
  });

  series.forEach(s => {
    const pts = s.vals.map((v, i) => `${xOf(i).toFixed(1)},${yOf(v).toFixed(1)}`).join(' ');
    const sw = (s.cid === 'T5_v59_all' || s.cid === 'T0_v58_base' || s.cid === 'T6_v59_3000') ? 2.5 : 1.7;
    const dash = s.cid === 'T0_v58_base' ? ' stroke-dasharray="5,3"' : (s.cid === 'T6_v59_3000' ? ' stroke-dasharray="8,2"' : '');
    html += `<polyline fill="none" stroke="${s.color}" stroke-width="${sw}"${dash} points="${pts}" />`;
  });

  const ci = Math.max(0, Math.min(nX - 1, state.year - 1));
  const cx = xOf(ci);
  html += `<line x1="${cx}" y1="${padT}" x2="${cx}" y2="${H - padB}" stroke="#f8fafc" stroke-width="1" stroke-dasharray="3,3" opacity="0.55"/>`;
  series.forEach(s => {
    if (ci < s.vals.length) {
      html += `<circle cx="${cx}" cy="${yOf(s.vals[ci])}" r="3.5" fill="${s.color}" stroke="#0b101b" stroke-width="1"/>`;
    }
  });
  svg.innerHTML = html;

  svg.onclick = (ev) => {
    const rect = svg.getBoundingClientRect();
    const rx = ((ev.clientX - rect.left) / rect.width) * W;
    const frac = Math.max(0, Math.min(1, (rx - padL) / (W - padL - padR)));
    state.year = Math.max(1, Math.min(nX, Math.round(1 + frac * (nX - 1))));
    document.getElementById('yearSlider').value = state.year;
    renderAll();
  };
}

function renderTrajectories() {
  const ci = Math.max(0, Math.min(D.years.length - 1, state.year - 1));
  const ess0 = getSeries('T0_v58_base', 'real_gdp_essentials_pa')[ci];
  const ess5 = getSeries('T5_v59_all', 'real_gdp_essentials_pa')[ci];
  const ess6 = getSeries('T6_v59_3000', 'real_gdp_essentials_pa')[ci];
  document.getElementById('readoutEss').textContent = `Y${state.year}: v5.9 $${fmt(ess5, 0)} vs v5.8 $${fmt(ess0, 0)}${ess6 !== undefined ? ` · 3k: $${fmt(ess6, 0)}` : ''}`;

  drawLineChart('chEss', 'real_gdp_essentials_pa', { zeroMin: true });
  drawLineChart('chOut', state.outMetric, { zeroMin: true });
  drawLineChart('chTfp', state.tfpMetric, { zeroMin: state.tfpMetric === 'job_switch_know_cum' });
  drawLineChart('chDemo', state.demoMetric, { zeroMin: state.demoMetric === 'famine_cum' || state.demoMetric === 'large_fam_4plus' });
  drawLineChart('chBank', state.bankMetric, { zeroMin: state.bankMetric !== 'school_quality' });
  drawLineChart('chGig', state.gigMetric, { zeroMin: state.gigMetric !== 'mean_guild_prof' });
}

function renderStatsTable() {
  const compKey = state.statComp;
  const treatId = compKey.replace('_vs_T0_v58_base', '');
  const smap = D.stats[compKey] || {};
  const tMean = D.cells[treatId].m;
  const bMean = D.cells['T0_v58_base'].m;
  const tWorlds = Object.fromEntries(D.worlds.filter(w => w.cid === treatId).map(w => [w.seed, w]));
  const bWorlds = Object.fromEntries(D.worlds.filter(w => w.cid === 'T0_v58_base').map(w => [w.seed, w]));
  const wFieldMap = {
    real_output_per_adult_end: 'out_y', real_gdp_essentials_pa_end: 'ess_y', cpi_real_gdp_per_adult_end: 'cpi_y',
    mean_tfp_end: 'tfp', med_frontier_tfp_end: 'med_tfp', farm_frontier_tfp_end: 'farm_tfp',
    le_end_yrs: 'le_end', le_median_yrs: 'le_med', souls_end: 'souls', famine_quarters: 'fam',
    food_price_yoy_std_pct: 'food_std', real_out_pa_yoy_std_pct: 'out_std',
    active_banks_avg: 'bks_avg', bank_entries_total: 'b_ent', bank_exits_total: 'b_ext',
    bank_failures_total: 'bfail', unemp_rate_avg_pct: 'unemp', informal_gig_share_avg_pct: 'gig_sh',
    mean_guild_proficiency_avg: 'gp_avg', school_quality_avg: 'sq_avg',
    crime_incidents_total: 'crime', gig_crime_total: 'gig_cr',
    job_switch_know_transfers_total: 'js_k', large_families_4plus_max: 'lf4_m',
    wealth_gini_end: 'gini', homeownership_end_pct: 'own',
  };

  let html = `<table><thead><tr><th>Metric</th><th>T0 v5.8 Base</th><th>${D.cells[treatId].short}</th><th>Paired Δ</th><th>% Δ</th><th>t-stat (df=2)</th><th>p-value</th><th>S101 Δ</th><th>S202 Δ</th><th>S303 Δ</th></tr></thead><tbody>`;
  Object.keys(smap).forEach(mk => {
    const [diff, tstat, pval] = smap[mk];
    const bv = bMean[mk], tv = tMean[mk];
    const pct = Math.abs(bv) > 1e-6 ? sgn(100 * diff / Math.abs(bv), 1) + '%' : '—';
    const dec = (mk.includes('tfp') || mk.includes('gini') || mk.includes('proficiency') || mk.includes('school_quality')) ? 3 : (mk.includes('gdp') || mk.includes('souls') || mk.includes('crime') || mk.includes('transfers') ? 1 : 2);
    const wf = wFieldMap[mk];
    const dSeeds = D.meta.matched_seeds.map(s => (wf && tWorlds[s] && bWorlds[s]) ? sgn(tWorlds[s][wf] - bWorlds[s][wf], dec) : '—');
    html += `<tr>
      <td><strong>${mk}</strong></td>
      <td>${fmt(bv, dec)}</td>
      <td>${fmt(tv, dec)}</td>
      <td class="${diff >= 0 ? 'pos' : 'neg'}">${sgn(diff, dec)}</td>
      <td>${pct}</td>
      <td>${sgn(tstat, 2)}</td>
      <td>${pStr(pval)} ${pStars(pval)}</td>
      <td>${dSeeds[0]}</td><td>${dSeeds[1]}</td><td>${dSeeds[2]}</td>
    </tr>`;
  });
  html += '</tbody></table>';
  document.getElementById('statsTableWrap').innerHTML = html;

  const scaleMetrics = [
    ['real_output_per_adult_end', 'Real Output / Adult (Y100, $/q)', 1],
    ['real_gdp_essentials_pa_end', 'Essentials-Real GDP / Adult (Y100, $/yr)', 0],
    ['cpi_real_gdp_per_adult_end', 'CPI-Real GDP / Adult (Y100, $/yr)', 0],
    ['mean_tfp_end', 'Economy Mean TFP (Y100)', 3],
    ['med_frontier_tfp_end', 'Medical Frontier MedTFP (Y100)', 3],
    ['le_end_yrs', 'Period Life Expectancy (Y100, yrs)', 1],
    ['le_median_yrs', 'Median Period LE (yrs)', 1],
    ['souls_end', 'Year-100 Souls (Total)', 0],
    ['pop_growth_pct', '100-Yr Population Growth (%)', 1],
    ['famine_quarters', 'Famine Quarters (100y)', 0],
    ['food_price_yoy_std_pct', 'Food Price YoY Volatility (σ%)', 2],
    ['real_out_pa_yoy_std_pct', 'Real Output/Ad YoY Volatility (σ%)', 2],
    ['unemp_rate_avg_pct', 'Mean Unemployment (%)', 2],
    ['unemp_rate_std_pp', 'Unemployment Volatility (σ pp)', 2],
    ['active_banks_end', 'Active Banks (Y100)', 0],
    ['bank_entries_total', 'Bank Entries (100y)', 0],
    ['bank_exits_total', 'Bank P&A Exits (100y)', 0],
    ['bank_failures_total', 'Bank Failures (100y)', 0],
    ['firm_liquidations_total', 'Firm Liquidations (100y)', 0],
    ['informal_gig_share_avg_pct', 'Informal Gig Share (%)', 2],
    ['mean_guild_proficiency_avg', 'Mean Guild Proficiency', 3],
    ['school_quality_avg', 'Mean School Quality', 3],
    ['crime_per_1k_adults_q', 'Crime / 1,000 Adults / qtr', 2],
    ['job_switch_know_per_1k_adults', 'Job-Switch Know Transfers / 1k Adults', 1],
    ['large_families_4plus_max', 'Peak Large Families (4+ Kids)', 0],
    ['wealth_gini_end', 'Wealth Gini (Y100)', 3],
  ];
  let sHtml = '<table><thead><tr><th>Metric (Matched Seed 101)</th><th>v5.9 1,000 Adults (4 Init Banks)</th><th>v5.9 3,000 Adults (6 Init Banks)</th><th>Abs Δ (3k − 1k)</th><th>% Δ</th></tr></thead><tbody>';
  scaleMetrics.forEach(([mk, lbl, dec]) => {
    const row = D.scale_s101[mk];
    if (!row) return;
    sHtml += `<tr>
      <td><strong>${lbl}</strong></td>
      <td>${fmt(row.v59_1000_s101, dec)}</td>
      <td>${fmt(row.v59_3000_s101, dec)}</td>
      <td class="${row.diff >= 0 ? 'pos' : 'neg'}">${sgn(row.diff, dec)}</td>
      <td>${row.pct_diff !== null && row.pct_diff !== undefined ? sgn(row.pct_diff, 1) + '%' : '—'}</td>
    </tr>`;
  });
  sHtml += '</tbody></table>';
  document.getElementById('scaleTableWrap').innerHTML = sHtml;
}

function renderCheckpointsAndWorlds() {
  const yk = state.cpYear;
  const cpCols = [
    ['real_out_pa', 'RealOut/Ad', 1], ['real_gdp_essentials_pa', 'EssGDP/Ad', 0],
    ['mean_tfp', 'TFP', 2], ['med_tfp', 'MedTFP', 2],
    ['le_yrs', 'LE (y)', 1], ['souls', 'Souls', 0], ['famine_cum', 'Famines', 1],
    ['active_banks', 'Banks', 1], ['bank_failures_cum', 'BFails', 1],
    ['gig_share_pct', 'Gig%', 1], ['mean_guild_prof', 'GuildProf', 3], ['wealth_gini', 'Gini', 3],
  ];
  let cpHtml = `<table><thead><tr><th>Cell @ ${yk}</th>` + cpCols.map(c => `<th>${c[1]}</th>`).join('') + '</tr></thead><tbody>';
  D.cell_order.forEach(cid => {
    const c = D.cells[cid];
    const row = (c.cp && c.cp[yk]) ? c.cp[yk] : {};
    cpHtml += `<tr><td><span class="arr-dot" style="background:${c.color};margin-right:6px;"></span><strong>${c.short}</strong></td>`
      + cpCols.map(([k, _, d]) => `<td>${fmt(row[k], d)}</td>`).join('') + '</tr>';
  });
  cpHtml += '</tbody></table>';
  document.getElementById('cpTableWrap').innerHTML = cpHtml;

  const wCols = [
    ['cid', 'Cell', null], ['seed', 'Seed', 0], ['ad0', 'InitAd', 0],
    ['out_y', 'Out/Ad', 1], ['ess_y', 'Ess/Ad', 0], ['tfp', 'TFP', 2], ['med_tfp', 'Med', 2],
    ['le_end', 'LE(y)', 1], ['souls', 'Souls', 0], ['fam', 'Fam', 0],
    ['bks_end', 'Bks', 0], ['b_ent', '+Bk', 0], ['b_ext', '−Bk', 0], ['bfail', 'BFail', 0],
    ['unemp', 'U%', 1], ['gig_sh', 'Gig%', 1], ['gp_avg', 'GP', 3],
    ['crime', 'Crime', 0], ['js_k', 'JSKnw', 0], ['lf4_m', '4+K', 0], ['gini', 'Gini', 3], ['tx', 'Tx(M)', 1],
  ];
  let rows = D.worlds.filter(w => state.worldFilter === 'ALL' || w.cid === state.worldFilter);
  rows = rows.slice().sort((a, b) => {
    const ka = a[state.worldSortKey], kb = b[state.worldSortKey];
    if (typeof ka === 'string') return ka.localeCompare(kb) * state.worldSortDir;
    return (Number(ka) - Number(kb)) * state.worldSortDir;
  });
  let wHtml = '<table><thead><tr>' + wCols.map(([k, lbl]) => {
    const arrow = state.worldSortKey === k ? (state.worldSortDir > 0 ? ' ▲' : ' ▼') : '';
    return `<th class="sortable" data-wk="${k}">${lbl}${arrow}</th>`;
  }).join('') + '</tr></thead><tbody>';
  rows.forEach(w => {
    const c = D.cells[w.cid];
    wHtml += '<tr>' + wCols.map(([k, _, d]) => {
      if (k === 'cid') return `<td><span class="arr-dot" style="background:${c.color};margin-right:6px;"></span><strong>${c.short}</strong></td>`;
      if (k === 'tx') return `<td>${fmt(w.tx / 1e6, 2)}M</td>`;
      return `<td>${fmt(w[k], d)}</td>`;
    }).join('') + '</tr>';
  });
  wHtml += '</tbody></table>';
  document.getElementById('worldsTableWrap').innerHTML = wHtml;
  document.querySelectorAll('#worldsTableWrap th.sortable').forEach(th => {
    th.addEventListener('click', () => {
      const k = th.dataset.wk;
      if (state.worldSortKey === k) state.worldSortDir *= -1;
      else { state.worldSortKey = k; state.worldSortDir = -1; }
      renderCheckpointsAndWorlds();
    });
  });
}

function renderAll() {
  document.getElementById('yearLbl').textContent = `Y${state.year}`;
  renderChips();
  renderKpis();
  renderBarChart();
  renderMechanismNotes();
  renderSummaryTable();
  renderTrajectories();
  renderStatsTable();
  renderCheckpointsAndWorlds();
}

renderBadges();
const wfSel = document.getElementById('worldFilterSel');
D.cell_order.forEach(cid => {
  const opt = document.createElement('option');
  opt.value = cid;
  opt.textContent = D.cells[cid].lbl;
  wfSel.appendChild(opt);
});
wfSel.addEventListener('change', e => { state.worldFilter = e.target.value; renderCheckpointsAndWorlds(); });
document.querySelectorAll('.tab-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    state.tab = btn.dataset.tab;
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.toggle('active', b === btn));
    document.querySelectorAll('.tab-panel').forEach(p => p.classList.toggle('active', p.id === state.tab));
  });
});
document.querySelectorAll('#seedModeGroup .pill-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    state.seedMode = btn.dataset.seed;
    document.querySelectorAll('#seedModeGroup .pill-btn').forEach(b => b.classList.toggle('active', b === btn));
    renderTrajectories();
  });
});
document.getElementById('yearSlider').addEventListener('input', e => {
  state.year = Number(e.target.value);
  renderAll();
});
document.getElementById('playBtn').addEventListener('click', () => {
  const btn = document.getElementById('playBtn');
  if (state.playing) {
    clearInterval(state.timer); state.playing = false; btn.textContent = '▶ Play';
  } else {
    if (state.year >= D.years.length) state.year = 1;
    state.playing = true; btn.textContent = '⏸ Pause';
    state.timer = setInterval(() => {
      state.year++;
      if (state.year > D.years.length) { state.year = D.years.length; clearInterval(state.timer); state.playing = false; btn.textContent = '▶ Play'; }
      document.getElementById('yearSlider').value = state.year;
      renderAll();
    }, 110);
  }
});
document.getElementById('barMetricSel').addEventListener('change', e => { state.barMetric = e.target.value; renderBarChart(); });
document.getElementById('statCompSel').addEventListener('change', e => { state.statComp = e.target.value; renderStatsTable(); });
function bindGroup(id, key, attr, fn) {
  document.querySelectorAll(`#${id} .pill-btn`).forEach(btn => {
    btn.addEventListener('click', () => {
      state[key] = btn.dataset[attr];
      document.querySelectorAll(`#${id} .pill-btn`).forEach(b => b.classList.toggle('active', b === btn));
      fn();
    });
  });
}
bindGroup('outModeGroup', 'outMetric', 'out', renderTrajectories);
bindGroup('tfpModeGroup', 'tfpMetric', 'tfp', renderTrajectories);
bindGroup('demoModeGroup', 'demoMetric', 'demo', renderTrajectories);
bindGroup('bankModeGroup', 'bankMetric', 'bank', renderTrajectories);
bindGroup('gigModeGroup', 'gigMetric', 'gig', renderTrajectories);
bindGroup('cpYearGroup', 'cpYear', 'cp', renderCheckpointsAndWorlds);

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
    print(f"Wrote Experiment 9 HTML explorer -> {OUT_HTML} ({OUT_HTML.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
