"""
build_exp8_html.py
Generates the self-contained 4-tab interactive HTML explorer for Experiment 8
(18-World 100-Year First-Principles Structural Realism Stage 1 Decomposition Study)
from results/structural_realism_s1.json -> results/exp8_structural_realism_s1.html.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List


ROOT = Path(__file__).resolve().parent
IN_JSON = ROOT / "results" / "structural_realism_s1.json"
OUT_HTML = ROOT / "results" / "exp8_structural_realism_s1.html"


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
                "rd_fixed": not bool(c["rd_divide_by_capital"]),
                "bea": bool(c["use_bea_depreciation"]),
                "futures": bool(c["enable_grain_futures"]),
                "ma": bool(c["enable_going_concern_ma"]),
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
            "tx": w["total_tx"],
            "drift": w["max_sfc_drift_cents"],
            "cpi_y": w["cpi_real_gdp_per_adult_end"],
            "out_y": w["real_output_per_adult_end"],
            "ess_y": w["real_gdp_essentials_pa_end"],
            "food_pa": w["gdp_in_staple_food_pa_end"],
            "homes_pa": w["gdp_in_homes_pa_end"],
            "tfp": w["mean_tfp_end"],
            "med_tfp": w["med_frontier_tfp_end"],
            "farm_tfp": w["farm_frontier_tfp_end"],
            "le_end": w["le_end_yrs"],
            "le_med": w["le_median_yrs"],
            "souls": w["souls_end"],
            "fam": w["famine_quarters"],
            "food_std": w["food_price_yoy_std_pct"],
            "gc_tot": w["going_concern_acqs_total"],
            "gc_f": w["going_concern_firm_acqs_total"],
            "gc_i": w["going_concern_indiv_acqs_total"],
            "salv": w["salvage_recovery_avg_pct"],
            "fut_c": w["futures_contracts_total"],
            "fut_v": w["futures_vol_total"],
            "bfail": w["bank_failures_total"],
            "gini": w["wealth_gini_end"],
            "own": w["homeownership_end_pct"],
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
<title>Experiment 8 — First-Principles Structural Realism (Stage 1) 100-Year Study</title>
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
  .arr-chip { display: inline-flex; align-items: center; gap: 5px; padding: 3px 9px; border-radius: 999px; border: 1px solid var(--border); background: var(--card2); color: var(--fg); font-size: 0.72rem; font-weight: 600; cursor: pointer; transition: opacity 0.12s; }
  .arr-chip.off { opacity: 0.30; }
  .arr-dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
  .grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(520px, 1fr)); gap: 14px; }
  .kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 10px; }
  .kpi { background: var(--card2); border: 1px solid var(--border); border-radius: 10px; padding: 11px 13px; }
  .kpi .k-lbl { font-size: 0.70rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }
  .kpi .k-val { font-size: 1.15rem; font-weight: 700; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; margin-top: 3px; }
  .kpi .k-note { font-size: 0.72rem; color: var(--muted); margin-top: 3px; }
  .chart-head { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; margin-bottom: 5px; flex-wrap: wrap; }
  .legend { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 6px; font-size: 0.71rem; }
  .leg-item { display: inline-flex; align-items: center; gap: 4px; }
  .leg-sw { width: 11px; height: 3px; border-radius: 2px; display: inline-block; }
  svg.chart { width: 100%; height: auto; display: block; user-select: none; cursor: crosshair; }
  svg.bar { width: 100%; height: auto; display: block; user-select: none; }
  table { width: 100%; border-collapse: collapse; font-size: 0.73rem; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
  th, td { padding: 6px 7px; border-bottom: 1px solid rgba(148,163,184,0.14); text-align: right; white-space: nowrap; }
  th:first-child, td:first-child { text-align: left; font-family: -apple-system, BlinkMacSystemFont, "Inter", sans-serif; }
  th { color: var(--muted); font-weight: 600; font-family: -apple-system, BlinkMacSystemFont, "Inter", sans-serif; position: sticky; top: 0; background: var(--card); z-index: 2; }
  th.sortable { cursor: pointer; }
  th.sortable:hover { color: var(--fg); }
  tr:hover td { background: rgba(56,189,248,0.06); }
  .tbl-wrap { overflow-x: auto; max-height: 580px; }
  .callout { background: rgba(56,189,248,0.07); border-left: 3px solid #38bdf8; padding: 11px 14px; border-radius: 0 8px 8px 0; font-size: 0.81rem; }
  .callout.green { background: rgba(52,211,153,0.09); border-left-color: #34d399; }
  .callout.gold { background: rgba(245,158,11,0.09); border-left-color: #f59e0b; }
  .callout.purple { background: rgba(192,132,252,0.09); border-left-color: #c084fc; }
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
        <h1>Experiment 8 — First-Principles Structural Realism (Stage 1) 100-Year Decomposition</h1>
        <div class="sub">
          6-Way Paired Causal Attribution (Legacy v5.7 vs. Non-Rival R&amp;D, Empirical U.S. BEA Depreciation, Agricultural Grain Futures, Going-Concern M&amp;A + Multi-Buyer Liquidation, &amp; All 4 Combined v5.8 Default) · Baseline: NGDP Level 4.0%, Tax 35% (Std p=1.0), RRR 10%, Market-Clearing Treasury, Coupling 1.0×, No Fed Backstop, IOR Off, 2× Staple Pantry
        </div>
        <div class="badges" id="headerBadges"></div>
      </div>
    </div>

    <div class="tabs" style="margin-top:12px;">
      <button class="tab-btn active" data-tab="t1">1. 6-Way Decomposition &amp; Scorecard</button>
      <button class="tab-btn" data-tab="t2">2. 100-Year Trajectories (Y1–Y100)</button>
      <button class="tab-btn" data-tab="t3">3. Paired Attribution &amp; t-Tests (df=2)</button>
      <button class="tab-btn" data-tab="t4">4. All 18 Worlds &amp; Checkpoints</button>
    </div>

    <div class="arr-bar" id="cellChips"></div>

    <div class="ctrl-bar">
      <span style="font-weight:600;color:var(--muted);">View:</span>
      <div class="pill-group" id="seedModeGroup">
        <button class="pill-btn active" data-seed="mean">3-Seed Mean</button>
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
          <h3>6-Way Causal Decomposition Bar Chart</h3>
          <select id="barMetricSel" class="ctrl-sel">
            <option value="real_gdp_essentials_pa_end" selected>Essentials-Real GDP/Ad ($/yr, Y100)</option>
            <option value="cpi_real_gdp_per_adult_end">CPI-Real GDP/Ad ($/yr, Y100)</option>
            <option value="real_output_per_adult_end">Base-Year Real Output/Ad ($/q, Y100)</option>
            <option value="mean_tfp_end">Economy Mean TFP (Y100)</option>
            <option value="med_frontier_tfp_end">Medical Frontier MedTFP (Y100)</option>
            <option value="farm_frontier_tfp_end">Farm Frontier FarmTFP (Y100)</option>
            <option value="le_end_yrs">Period Life Expectancy (yrs, Y100)</option>
            <option value="souls_end">Year-100 Population (Souls)</option>
            <option value="famine_quarters">Century Famine Quarters</option>
            <option value="food_price_yoy_std_pct">Food Price YoY Volatility (%)</option>
            <option value="bank_failures_total">Bank Failures (100y Cum)</option>
            <option value="wealth_gini_end">Wealth Gini (Y100)</option>
          </select>
        </div>
        <svg id="barSvg" class="bar" viewBox="0 0 640 280"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Mechanism Diagnostics &amp; Synergy Check</h3>
          <span class="sub" id="synergySub">Comparing sum of 4 individual Δ effects vs. All-4 Combined Δ</span>
        </div>
        <div id="mechanismNotes" style="display:flex;flex-direction:column;gap:9px;margin-top:6px;"></div>
      </div>
    </div>
    <div class="card">
      <div class="chart-head">
        <h2>Complete 6-Cell Century Summary (Mean across Matched Seeds 101, 202, 303)</h2>
        <span class="sub">Stars denote two-sided paired t-test vs. S0_legacy (df=2): * p&lt;0.10, ** p&lt;0.05, *** p&lt;0.01</span>
      </div>
      <div class="tbl-wrap" id="summaryTableWrap"></div>
    </div>
  </div>

  <!-- TAB 2 -->
  <div class="tab-panel" id="t2">
    <div class="grid-2">
      <div class="card">
        <div class="chart-head">
          <h3>Essentials-Real GDP per Adult (50/50 Food + Housing)</h3>
          <span class="sub mono" id="readoutEss"></span>
        </div>
        <div class="legend" id="legGlobal"></div>
        <svg id="chEss" class="chart" viewBox="0 0 640 245"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>CPI-Real GDP per Adult ($/yr)</h3>
          <span class="sub mono" id="readoutCpi"></span>
        </div>
        <svg id="chCpi" class="chart" viewBox="0 0 640 245"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Technology Frontier (TFP)</h3>
          <div class="pill-group" id="tfpModeGroup">
            <button class="pill-btn active" data-tfp="mean_tfp">Mean TFP</button>
            <button class="pill-btn" data-tfp="med_tfp">MedTFP</button>
            <button class="pill-btn" data-tfp="farm_tfp">FarmTFP</button>
          </div>
        </div>
        <svg id="chTfp" class="chart" viewBox="0 0 640 245"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Demographics &amp; Longevity</h3>
          <div class="pill-group" id="demoModeGroup">
            <button class="pill-btn active" data-demo="le_yrs">Life Expectancy (y)</button>
            <button class="pill-btn" data-demo="souls">Total Souls</button>
            <button class="pill-btn" data-demo="famine_cum">Cum Famine Qtrs</button>
          </div>
        </div>
        <svg id="chDemo" class="chart" viewBox="0 0 640 245"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Stage 1 Mechanisms &amp; Food Stability</h3>
          <div class="pill-group" id="mechModeGroup">
            <button class="pill-btn active" data-mech="futures_vol_yr">Grain Futures Delivered (u/yr)</button>
            <button class="pill-btn" data-mech="gc_acqs_cum">Cum Going-Concern M&amp;A</button>
            <button class="pill-btn" data-mech="staple_food_price_usd">Staple Food Price ($)</button>
          </div>
        </div>
        <svg id="chMech" class="chart" viewBox="0 0 640 245"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Banking Stability, Inequality &amp; Housing</h3>
          <div class="pill-group" id="macroModeGroup">
            <button class="pill-btn active" data-macro="bank_failures_cum">Cum Bank Failures</button>
            <button class="pill-btn" data-macro="wealth_gini">Wealth Gini</button>
            <button class="pill-btn" data-macro="homeownership_pct">Homeownership (%)</button>
          </div>
        </div>
        <svg id="chMacro" class="chart" viewBox="0 0 640 245"></svg>
      </div>
    </div>
  </div>

  <!-- TAB 3 -->
  <div class="tab-panel" id="t3">
    <div class="card">
      <div class="chart-head">
        <h2>Paired Causal Attribution vs. S0_legacy (Exact Matched-Seed t-Tests, df = 2)</h2>
        <select id="statCompSel" class="ctrl-sel">
          <option value="S5_all4_combined_vs_S0_legacy" selected>S5 All 4 Combined (v5.8) vs. S0 Legacy</option>
          <option value="S1_rd_only_vs_S0_legacy">S1 Non-Rival R&amp;D Only vs. S0 Legacy</option>
          <option value="S2_bea_only_vs_S0_legacy">S2 BEA Depreciation Only vs. S0 Legacy</option>
          <option value="S3_futures_only_vs_S0_legacy">S3 Grain Futures Only vs. S0 Legacy</option>
          <option value="S4_ma_auction_only_vs_S0_legacy">S4 Going-Concern M&amp;A + Auction Only vs. S0 Legacy</option>
        </select>
      </div>
      <div class="tbl-wrap" id="statsTableWrap"></div>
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
        <h2>All 18 Individual Century Worlds (Click Any Column Header to Sort)</h2>
        <select id="worldFilterSel" class="ctrl-sel">
          <option value="ALL" selected>All 6 Cells (18 Worlds)</option>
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
  tfpMetric: 'mean_tfp',
  demoMetric: 'le_yrs',
  mechMetric: 'futures_vol_yr',
  macroMetric: 'bank_failures_cum',
  statComp: 'S5_all4_combined_vs_S0_legacy',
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
  return (c.ts && c.ts[state.seedMode] && c.ts[state.seedMode][fk]) ? c.ts[state.seedMode][fk] : [];
}

function renderBadges() {
  const ig = D.meta.integrity;
  const txM = (ig.total_transactions / 1e6).toFixed(1);
  document.getElementById('headerBadges').innerHTML = [
    `<span class="badge cyan">${D.meta.n_worlds} Paired Century Worlds (${(D.meta.n_worlds * D.meta.horizon_quarters).toLocaleString()}q)</span>`,
    `<span class="badge ok">${txM}M Zero-Sum Tx · ${ig.crashed_worlds} Crashes · $${(ig.max_sfc_drift_cents / 100).toFixed(2)} Drift</span>`,
    `<span class="badge ok">${ig.total_nan_inf} NaN/Inf · ${ig.total_zombie_bank_qtrs} Zombie Bank Qtrs</span>`,
    `<span class="badge purple">Matched Seeds: ${D.meta.matched_seeds.join(', ')} · df=2</span>`,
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
  const s0 = D.cells['S0_legacy'].m;
  const s5 = D.cells['S5_all4_combined'].m;
  const st5 = D.stats['S5_all4_combined_vs_S0_legacy'] || {};
  const pct = (a, b) => b ? sgn(100 * (a - b) / Math.abs(b), 1) + '%' : '—';
  const cards = [
    {
      lbl: 'Essentials-Real GDP/Ad (Y100)',
      val: `$${fmt(s5.real_gdp_essentials_pa_end, 0)}`,
      note: `vs $${fmt(s0.real_gdp_essentials_pa_end, 0)} legacy (${pct(s5.real_gdp_essentials_pa_end, s0.real_gdp_essentials_pa_end)}) ${st5.real_gdp_essentials_pa_end ? pStars(st5.real_gdp_essentials_pa_end[2]) : ''}`,
    },
    {
      lbl: 'CPI-Real GDP/Ad (Y100)',
      val: `$${fmt(s5.cpi_real_gdp_per_adult_end, 0)}`,
      note: `vs $${fmt(s0.cpi_real_gdp_per_adult_end, 0)} legacy (${pct(s5.cpi_real_gdp_per_adult_end, s0.cpi_real_gdp_per_adult_end)}) ${st5.cpi_real_gdp_per_adult_end ? pStars(st5.cpi_real_gdp_per_adult_end[2]) : ''}`,
    },
    {
      lbl: 'Mean / Med / Farm TFP (Y100)',
      val: `${fmt(s5.mean_tfp_end, 2)}×`,
      note: `Legacy ${fmt(s0.mean_tfp_end, 2)}× · Med ${fmt(s5.med_frontier_tfp_end, 2)}× · Farm ${fmt(s5.farm_frontier_tfp_end, 2)}×`,
    },
    {
      lbl: 'Period Life Expectancy (Y100)',
      val: `${fmt(s5.le_end_yrs, 1)}y`,
      note: `vs ${fmt(s0.le_end_yrs, 1)}y legacy (${sgn(s5.le_end_yrs - s0.le_end_yrs, 1)}y) · Med ${fmt(s5.le_median_yrs, 1)}y`,
    },
    {
      lbl: 'Year-100 Souls & Famines',
      val: `${fmt(s5.souls_end, 0)}`,
      note: `vs ${fmt(s0.souls_end, 0)} legacy · Famines ${fmt(s5.famine_quarters, 1)}q vs ${fmt(s0.famine_quarters, 1)}q`,
    },
    {
      lbl: 'Grain Futures & M&A Activity',
      val: `${fmt(s5.futures_vol_total, 0)}u / ${fmt(s5.going_concern_acqs_total, 0)}`,
      note: `${fmt(s5.futures_contracts_total, 0)} contracts · ${fmt(s5.going_concern_firm_acqs_total, 0)} firm + ${fmt(s5.going_concern_indiv_acqs_total, 0)} indiv M&A · ${fmt(s5.salvage_recovery_avg_pct, 1)}% salv`,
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
  const W = 640, H = 280, padL = 138, padR = 76, padT = 18, padB = 26;
  const maxV = Math.max(1e-6, ...rows.map(r => r.val + r.sd * 0.4)) * 1.12;
  const bh = Math.min(32, (H - padT - padB) / Math.max(1, rows.length) - 8);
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
    const isDec = mk.includes('tfp') || mk.includes('gini') || mk.includes('homes');
    const valStr = isMoney ? '$' + fmt(r.val, 0) : (isDec ? fmt(r.val, 2) : fmt(r.val, 1));
    html += `<text x="${padL - 8}" y="${cy + 4}" fill="#e2e8f0" font-size="11.5" text-anchor="end" font-weight="600">${r.lbl}</text>`;
    html += `<rect x="${padL}" y="${cy - bh / 2}" width="${Math.max(2, x1 - padL)}" height="${bh}" rx="5" fill="${r.color}" fill-opacity="0.88"/>`;
    if (r.sd > 0) {
      const ex0 = xOf(Math.max(0, r.val - r.sd));
      const ex1 = xOf(Math.min(maxV, r.val + r.sd));
      html += `<line x1="${ex0}" y1="${cy}" x2="${ex1}" y2="${cy}" stroke="#f8fafc" stroke-width="1.5" opacity="0.65"/>`;
    }
    html += `<text x="${x1 + 6}" y="${cy + 4}" fill="#f1f5f9" font-size="11" font-family="ui-monospace,monospace" font-weight="700">${valStr}</text>`;
  });
  svg.innerHTML = html;
}

function renderMechanismNotes() {
  const s0 = D.cells['S0_legacy'].m;
  const s1 = D.cells['S1_rd_only'].m;
  const s2 = D.cells['S2_bea_only'].m;
  const s3 = D.cells['S3_futures_only'].m;
  const s4 = D.cells['S4_ma_auction_only'].m;
  const s5 = D.cells['S5_all4_combined'].m;

  const dSumEss = (s1.real_gdp_essentials_pa_end - s0.real_gdp_essentials_pa_end)
    + (s2.real_gdp_essentials_pa_end - s0.real_gdp_essentials_pa_end)
    + (s3.real_gdp_essentials_pa_end - s0.real_gdp_essentials_pa_end)
    + (s4.real_gdp_essentials_pa_end - s0.real_gdp_essentials_pa_end);
  const dCombEss = s5.real_gdp_essentials_pa_end - s0.real_gdp_essentials_pa_end;
  const dSumCpi = (s1.cpi_real_gdp_per_adult_end - s0.cpi_real_gdp_per_adult_end)
    + (s2.cpi_real_gdp_per_adult_end - s0.cpi_real_gdp_per_adult_end)
    + (s3.cpi_real_gdp_per_adult_end - s0.cpi_real_gdp_per_adult_end)
    + (s4.cpi_real_gdp_per_adult_end - s0.cpi_real_gdp_per_adult_end);
  const dCombCpi = s5.cpi_real_gdp_per_adult_end - s0.cpi_real_gdp_per_adult_end;

  document.getElementById('mechanismNotes').innerHTML = `
    <div class="callout green">
      <strong>All-4 Super-Additive Synergy (v5.8 Default):</strong>
      Sum of 4 individual Essentials-Real GDP/Ad effects = <span class="mono">${sgn(dSumEss, 0)}</span> vs.
      All-4 Combined = <span class="mono"><strong>${sgn(dCombEss, 0)}</strong></span>
      (CPI-Real sum <span class="mono">${sgn(dSumCpi, 0)}</span> vs. Combined <span class="mono"><strong>${sgn(dCombCpi, 0)}</strong></span>).
      Non-rival R&amp;D compounds faster when BEA durability preserves capital, grain futures stabilize planting, and going-concern M&amp;A preserves firm know-how.
    </div>
    <div class="callout">
      <strong>1. Non-Rival R&amp;D (<code>S1</code>) &amp; 2. BEA Depreciation (<code>S2</code>):</strong>
      Stopping division by growing capital stock lifts Mean TFP from <span class="mono">${fmt(s0.mean_tfp_end, 2)}× → ${fmt(s1.mean_tfp_end, 2)}×</span> (MedTFP <span class="mono">${fmt(s1.med_frontier_tfp_end, 2)}×</span>, FarmTFP <span class="mono">${fmt(s1.farm_frontier_tfp_end, 2)}×</span>); empirical BEA asset lifespans independently lift TFP to <span class="mono">${fmt(s2.mean_tfp_end, 2)}×</span> and LE to <span class="mono">${fmt(s2.le_end_yrs, 1)}y</span>.
    </div>
    <div class="callout gold">
      <strong>3. Agricultural Grain Futures (<code>S3</code>):</strong>
      <code>FINANCE_BIZ</code> dealers execute <span class="mono">${fmt(s3.futures_contracts_total, 0)}</span> forward contracts (<span class="mono">${fmt(s3.futures_vol_total, 0)}u</span> delivered) with 50% pre-harvest advances, shifting food YoY volatility <span class="mono">${fmt(s0.food_price_yoy_std_pct, 1)}% → ${fmt(s3.food_price_yoy_std_pct, 1)}%</span> and famine quarters <span class="mono">${fmt(s0.famine_quarters, 1)}q → ${fmt(s3.famine_quarters, 1)}q</span>.
    </div>
    <div class="callout purple">
      <strong>4. Going-Concern M&amp;A &amp; Multi-Buyer Liquidation (<code>S4</code>):</strong>
      Resolves distressed firms via <span class="mono">${fmt(s4.going_concern_firm_acqs_total, 0)}</span> peer-firm absorptions + <span class="mono">${fmt(s4.going_concern_indiv_acqs_total, 0)}</span> individual Sec. 363 turnarounds and <span class="mono">${fmt(s4.salvage_recovery_avg_pct, 1)}%</span> multi-buyer auction recovery, shifting bank failures <span class="mono">${fmt(s0.bank_failures_total, 1)} → ${fmt(s4.bank_failures_total, 1)}</span>.
    </div>
  `;
}

function renderSummaryTable() {
  const cols = [
    ['cpi_real_gdp_per_adult_end', 'CPI Y/Ad ($)', 0, true],
    ['real_gdp_essentials_pa_end', 'Ess Y/Ad ($)', 0, true],
    ['gdp_in_staple_food_pa_end', 'Food/Ad (u)', 1, false],
    ['gdp_in_homes_pa_end', 'Homes/Ad', 3, false],
    ['mean_tfp_end', 'Mean TFP', 2, false],
    ['med_frontier_tfp_end', 'MedTFP', 2, false],
    ['farm_frontier_tfp_end', 'FarmTFP', 2, false],
    ['le_end_yrs', 'LE End (y)', 1, false],
    ['le_median_yrs', 'LE Med (y)', 1, false],
    ['souls_end', 'Souls', 0, false],
    ['famine_quarters', 'Famines', 1, false],
    ['food_price_yoy_std_pct', 'Food σ%', 1, false],
    ['going_concern_acqs_total', 'GC M&A', 0, false],
    ['futures_vol_total', 'Fut Vol(u)', 0, false],
    ['bank_failures_total', 'BankFails', 1, false],
    ['wealth_gini_end', 'Gini', 3, false],
  ];
  let html = '<table><thead><tr><th>Cell</th>' + cols.map(c => `<th>${c[1]}</th>`).join('') + '</tr></thead><tbody>';
  D.cell_order.forEach(cid => {
    const c = D.cells[cid];
    const st = D.stats[`${cid}_vs_S0_legacy`] || {};
    html += `<tr><td><span class="arr-dot" style="background:${c.color};margin-right:6px;"></span><strong>${c.short}</strong></td>`;
    cols.forEach(([mk, _, dec, isD]) => {
      const v = c.m[mk];
      const stars = (cid !== 'S0_legacy' && st[mk]) ? ' ' + pStars(st[mk][2]) : '';
      html += `<td>${isD ? '$' : ''}${fmt(v, dec)}${stars}</td>`;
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
    const sw = (s.cid === 'S5_all4_combined' || s.cid === 'S0_legacy') ? 2.6 : 1.8;
    const dash = s.cid === 'S0_legacy' ? ' stroke-dasharray="5,3"' : '';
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
  const ess0 = getSeries('S0_legacy', 'real_gdp_essentials_pa')[ci];
  const ess5 = getSeries('S5_all4_combined', 'real_gdp_essentials_pa')[ci];
  const cpi0 = getSeries('S0_legacy', 'cpi_real_gdp_pa')[ci];
  const cpi5 = getSeries('S5_all4_combined', 'cpi_real_gdp_pa')[ci];
  document.getElementById('readoutEss').textContent = `Y${state.year}: v5.8 $${fmt(ess5, 0)} vs Legacy $${fmt(ess0, 0)}`;
  document.getElementById('readoutCpi').textContent = `Y${state.year}: v5.8 $${fmt(cpi5, 0)} vs Legacy $${fmt(cpi0, 0)}`;

  drawLineChart('chEss', 'real_gdp_essentials_pa', { zeroMin: true });
  drawLineChart('chCpi', 'cpi_real_gdp_pa', { zeroMin: true });
  drawLineChart('chTfp', state.tfpMetric, { zeroMin: false });
  drawLineChart('chDemo', state.demoMetric, { zeroMin: state.demoMetric === 'famine_cum' });
  drawLineChart('chMech', state.mechMetric, { zeroMin: true });
  drawLineChart('chMacro', state.macroMetric, { zeroMin: state.macroMetric === 'bank_failures_cum' });
}

function renderStatsTable() {
  const compKey = state.statComp;
  const treatId = compKey.replace('_vs_S0_legacy', '');
  const smap = D.stats[compKey] || {};
  const tMean = D.cells[treatId].m;
  const bMean = D.cells['S0_legacy'].m;
  const tWorlds = Object.fromEntries(D.worlds.filter(w => w.cid === treatId).map(w => [w.seed, w]));
  const bWorlds = Object.fromEntries(D.worlds.filter(w => w.cid === 'S0_legacy').map(w => [w.seed, w]));
  const wFieldMap = {
    cpi_real_gdp_per_adult_end: 'cpi_y', real_output_per_adult_end: 'out_y', real_gdp_essentials_pa_end: 'ess_y',
    gdp_in_staple_food_pa_end: 'food_pa', gdp_in_homes_pa_end: 'homes_pa', mean_tfp_end: 'tfp',
    med_frontier_tfp_end: 'med_tfp', farm_frontier_tfp_end: 'farm_tfp', le_end_yrs: 'le_end',
    le_median_yrs: 'le_med', souls_end: 'souls', famine_quarters: 'fam', food_price_yoy_std_pct: 'food_std',
    bank_failures_total: 'bfail', going_concern_acqs_total: 'gc_tot', going_concern_firm_acqs_total: 'gc_f',
    going_concern_indiv_acqs_total: 'gc_i', futures_vol_total: 'fut_v', salvage_recovery_avg_pct: 'salv',
    wealth_gini_end: 'gini', homeownership_end_pct: 'own', cpi_inflation_cagr_pct: 'cpi_cagr', ngdp_cagr_pct: 'ngdp_cagr',
  };

  let html = `<table><thead><tr><th>Metric</th><th>S0 Legacy</th><th>${D.cells[treatId].short}</th><th>Paired Δ</th><th>% Δ</th><th>t-stat (df=2)</th><th>p-value</th><th>S101 Δ</th><th>S202 Δ</th><th>S303 Δ</th></tr></thead><tbody>`;
  Object.keys(smap).forEach(mk => {
    const [diff, tstat, pval] = smap[mk];
    const bv = bMean[mk], tv = tMean[mk];
    const pct = Math.abs(bv) > 1e-6 ? sgn(100 * diff / Math.abs(bv), 1) + '%' : '—';
    const dec = (mk.includes('tfp') || mk.includes('gini') || mk.includes('homes')) ? 3 : (mk.includes('gdp_per') || mk.includes('essentials') || mk.includes('souls') || mk.includes('futures') ? 1 : 2);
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
}

function renderCheckpointsAndWorlds() {
  const yk = state.cpYear;
  const cpCols = [
    ['cpi_real_gdp_pa', 'CPI Y/Ad', 0], ['real_gdp_essentials_pa', 'Ess Y/Ad', 0],
    ['gdp_in_staple_food_pa', 'Food/Ad', 1], ['gdp_in_homes_pa', 'Homes/Ad', 3],
    ['mean_tfp', 'Mean TFP', 2], ['med_tfp', 'MedTFP', 2], ['farm_tfp', 'FarmTFP', 2],
    ['le_yrs', 'LE (y)', 1], ['souls', 'Souls', 0], ['famine_cum', 'Famines', 1],
    ['gc_acqs_cum', 'GC M&A', 0], ['bank_failures_cum', 'BankFails', 1], ['wealth_gini', 'Gini', 3],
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
    ['cid', 'Cell', null], ['seed', 'Seed', 0], ['cpi_y', 'CPI Y/Ad', 0], ['ess_y', 'Ess Y/Ad', 0],
    ['food_pa', 'Food/Ad', 1], ['homes_pa', 'Homes/Ad', 3], ['tfp', 'TFP', 2], ['med_tfp', 'MedTFP', 2],
    ['farm_tfp', 'FarmTFP', 2], ['le_end', 'LE(y)', 1], ['souls', 'Souls', 0], ['fam', 'Fam', 0],
    ['food_std', 'Foodσ%', 1], ['gc_tot', 'GC M&A', 0], ['salv', 'Salv%', 1], ['fut_v', 'FutVol', 0],
    ['bfail', 'BFail', 0], ['gini', 'Gini', 3], ['tx', 'Tx(M)', 1],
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

// Init controls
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
bindGroup('tfpModeGroup', 'tfpMetric', 'tfp', renderTrajectories);
bindGroup('demoModeGroup', 'demoMetric', 'demo', renderTrajectories);
bindGroup('mechModeGroup', 'mechMetric', 'mech', renderTrajectories);
bindGroup('macroModeGroup', 'macroMetric', 'macro', renderTrajectories);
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
    print(f"Wrote Experiment 8 HTML explorer -> {OUT_HTML} ({OUT_HTML.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
