"""
build_exp10_html.py
Generates the self-contained 4-tab interactive HTML explorer for Experiment 10
(Report #16: 30-World 100-Year R&D Power Calibration & Deep Uncapped Joseph-in-Egypt Grain Futures)
from results/exp10_rd_futures_century.json -> results/exp10_rd_futures_century.html.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List


ROOT = Path(__file__).resolve().parent
IN_JSON = ROOT / "results" / "exp10_rd_futures_century.json"
OUT_HTML = ROOT / "results" / "exp10_rd_futures_century.html"


def build_compact_data(raw: Dict[str, Any]) -> Dict[str, Any]:
    n_y = int(raw["meta"]["horizon_years"])
    years = list(range(1, n_y + 1))

    cells_out: Dict[str, Any] = {}
    for cid in raw["cell_order"]:
        c = raw["cells"][cid]
        cells_out[cid] = {
            "id": cid,
            "block": c["block"],
            "lbl": c["label"],
            "short": c["short_label"],
            "color": c["color"],
            "rd": float(c["rd_power_mult"]),
            "fut": bool(c["enable_grain_futures"]),
            "deep": bool(c["enable_deep_futures"]),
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
            "block": w["block"],
            "rd": w["rd_power_mult"],
            "fut": int(bool(w["enable_grain_futures"])),
            "deep": int(bool(w["enable_deep_futures"])),
            "seed": w["world_seed"],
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
            "fam_s": w["supply_famine_quarters"],
            "fam_e": w["entitlement_famine_quarters"],
            "food_std": w["food_price_yoy_std_pct"],
            "cov_avg": w["warehouse_cover_avg_qtrs"],
            "cov_p90": w["warehouse_cover_p90_qtrs"],
            "bklog": w["futures_backlog_avg_u"],
            "mkup": w["scarcity_markup_avg"],
            "mkup_m": w["scarcity_markup_max"],
            "mprof": w["merchant_grain_profit_total_k"],
            "gini": w["wealth_gini_end"],
            "gini_avg": w["wealth_gini_avg"],
            "top1": w["top1_wealth_share_end_pct"],
            "top1_avg": w["top1_wealth_share_avg_pct"],
            "top10": w["top10_wealth_share_end_pct"],
            "top10_avg": w["top10_wealth_share_avg_pct"],
            "bfail": w["bank_failures_total"],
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
        "joseph": raw.get("joseph_analysis", {}),
        "worlds": worlds_out,
    }


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Experiment 10 — R&amp;D Power Calibration &amp; Deep Uncapped Grain Futures (Joseph-in-Egypt)</title>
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
  .wrap { max-width: 1480px; margin: 0 auto; display: flex; flex-direction: column; gap: 14px; }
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
  .arr-chip.off { opacity: 0.28; }
  .arr-dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
  .grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(520px, 1fr)); gap: 14px; }
  .kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(215px, 1fr)); gap: 10px; }
  .kpi { background: var(--card2); border: 1px solid var(--border); border-radius: 10px; padding: 11px 13px; }
  .kpi .k-lbl { font-size: 0.70rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }
  .kpi .k-val { font-size: 1.12rem; font-weight: 700; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; margin-top: 3px; }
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
        <h1>Experiment 10 — R&amp;D Power Calibration (25%–100%) &amp; "Joseph-in-Egypt" Deep Uncapped Grain Futures</h1>
        <div class="sub">
          10-Cell Paired Century Study (30 Worlds × 400q = 12,000q) · Non-Rival R&amp;D Power Sweep (25% / 50% / 75% / 100%) × Market Institution (No Futures vs. Stage-1 Capped 1.04× Futures vs. Deep Multi-Quarter Uncapped Scarcity Futures &amp; 3q Leveraged Warehouses) · Full v5.9 Baseline (NGDP Level 4.0%, Tax 35%, RRR 10%, 4 Dynamic Banks)
        </div>
        <div class="badges" id="headerBadges"></div>
      </div>
    </div>

    <div class="tabs" style="margin-top:12px;">
      <button class="tab-btn active" data-tab="t1">1. Joseph-in-Egypt Test: Famines vs. Wealth Concentration</button>
      <button class="tab-btn" data-tab="t2">2. R&amp;D Power Calibration (25% / 50% / 75% / 100%)</button>
      <button class="tab-btn" data-tab="t3">3. Warehouses, Scarcity Markups &amp; Forward Curve (Y1–Y100)</button>
      <button class="tab-btn" data-tab="t4">4. Full 10-Cell Summary, Paired t-Tests &amp; All 30 Worlds</button>
    </div>

    <div class="arr-bar" id="cellChips"></div>

    <div class="ctrl-bar">
      <span style="font-weight:600;color:var(--muted);">Quick Filter:</span>
      <div class="pill-group" id="blockFilterGroup">
        <button class="pill-btn active" data-bf="ALL">All 10 Cells</button>
        <button class="pill-btn" data-bf="DEEP">Deep Futures (B)</button>
        <button class="pill-btn" data-bf="STAGE1">Stage-1 Futures (A)</button>
        <button class="pill-btn" data-bf="RD50">R&amp;D 50% Trio</button>
        <button class="pill-btn" data-bf="RD25">R&amp;D 25% Trio</button>
      </div>
      <span style="font-weight:600;color:var(--muted);margin-left:6px;">Seed:</span>
      <div class="pill-group" id="seedModeGroup">
        <button class="pill-btn active" data-seed="mean">Mean</button>
        <button class="pill-btn" data-seed="101">S101</button>
        <button class="pill-btn" data-seed="202">S202</button>
        <button class="pill-btn" data-seed="303">S303</button>
      </div>
      <span style="font-weight:600;color:var(--muted);margin-left:6px;">Year:</span>
      <input id="yearSlider" type="range" min="1" max="100" value="100" />
      <span id="yearLbl" class="mono" style="font-weight:700;min-width:44px;">Y100</span>
      <button id="playBtn" class="pill-btn">▶ Play</button>
    </div>
  </div>

  <!-- TAB 1: JOSEPH-IN-EGYPT TEST -->
  <div class="tab-panel active" id="t1">
    <div class="kpi-grid" id="kpiGrid"></div>
    <div class="grid-2">
      <div class="card">
        <div class="chart-head">
          <h3>Supply vs. Entitlement Famine Quarters (No Futures vs. Stage-1 vs. Deep Uncapped)</h3>
          <span class="sub">Darker bar = Physical Supply Famine · Lighter cap = Affordability / Entitlement Famine</span>
        </div>
        <svg id="famineStackSvg" class="bar" viewBox="0 0 640 315"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Joseph-in-Egypt Scatter: Averted Famines vs. Δ Wealth Concentration</h3>
          <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;">
            <select id="scatterPairSel" class="ctrl-sel">
              <option value="all_18_pairs" selected>All 18 Matched Pairs</option>
              <option value="deep_vs_stage1">Deep vs. Stage-1 (12 Pairs)</option>
              <option value="deep_vs_nofut">Deep vs. No-Futures (6 Pairs)</option>
            </select>
            <select id="scatterYSel" class="ctrl-sel">
              <option value="delta_gini_end" selected>Δ Wealth Gini (Y100)</option>
              <option value="delta_gini_avg">Δ Wealth Gini (Century Avg)</option>
              <option value="delta_top1_end_pp">Δ Top-1% Wealth Share (pp, Y100)</option>
              <option value="delta_top1_avg_pp">Δ Top-1% Wealth Share (pp, Avg)</option>
              <option value="delta_top10_end_pp">Δ Top-10% Wealth Share (pp, Y100)</option>
              <option value="delta_top10_avg_pp">Δ Top-10% Wealth Share (pp, Avg)</option>
              <option value="delta_merch_profit_k">Δ Merchant Grain Profit ($k)</option>
              <option value="delta_le_end">Δ Period Life Expectancy (yrs)</option>
            </select>
          </div>
        </div>
        <div class="sub mono" id="scatterRegReadout" style="margin-bottom:4px;"></div>
        <svg id="scatterSvg" class="bar" viewBox="0 0 640 295"></svg>
      </div>
    </div>
    <div class="grid-2">
      <div class="card">
        <div class="chart-head">
          <h3>Joseph-in-Egypt Hypothesis: OLS &amp; Correlation Scorecard</h3>
          <span class="sub">Exact Pearson r, R², OLS slope, and two-sided Student-t p-value across matched seeds</span>
        </div>
        <div class="tbl-wrap" id="josephRegTableWrap"></div>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Key Empirical Findings (Joseph-in-Egypt &amp; R&amp;D Calibration)</h3>
        </div>
        <div id="mechanismNotes" style="display:flex;flex-direction:column;gap:8px;margin-top:6px;"></div>
      </div>
    </div>
  </div>

  <!-- TAB 2: R&D POWER CALIBRATION -->
  <div class="tab-panel" id="t2">
    <div class="grid-2">
      <div class="card">
        <div class="chart-head">
          <h3>R&amp;D Power Calibration vs. Historical 20th-Century Benchmarks</h3>
          <select id="rdBarMetricSel" class="ctrl-sel">
            <option value="mean_tfp_end" selected>Economy Mean TFP (Y100 · Hist 2×–4×)</option>
            <option value="med_frontier_tfp_end">Medical Frontier MedTFP (Y100)</option>
            <option value="farm_frontier_tfp_end">Farm Frontier TFP (Y100)</option>
            <option value="real_output_per_adult_end">Base-Year Real Output/Ad ($/q, Y100)</option>
            <option value="real_gdp_essentials_pa_end">Essentials-Real GDP/Ad ($/yr, Y100)</option>
            <option value="le_end_yrs">Period Life Expectancy (yrs, Y100)</option>
            <option value="le_median_yrs">Century Median Period LE (yrs)</option>
            <option value="souls_end">Year-100 Population (Souls)</option>
            <option value="famine_quarters">Total Century Famine Quarters</option>
            <option value="wealth_gini_end">Wealth Gini (Y100)</option>
            <option value="bank_failures_total">Bank Failures (100y Cum)</option>
          </select>
        </div>
        <svg id="rdBarSvg" class="bar" viewBox="0 0 640 315"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>100-Year TFP Trajectories (Shaded Band = 20th-Century 2×–4× Benchmark)</h3>
          <div class="pill-group" id="rdTfpModeGroup">
            <button class="pill-btn active" data-rtfp="mean_tfp">Mean TFP</button>
            <button class="pill-btn" data-rtfp="med_tfp">MedTFP</button>
            <button class="pill-btn" data-rtfp="farm_tfp">FarmTFP</button>
          </div>
        </div>
        <div class="legend" id="legRd"></div>
        <svg id="chRdTfp" class="chart" viewBox="0 0 640 265"></svg>
      </div>
    </div>
    <div class="grid-2">
      <div class="card">
        <div class="chart-head">
          <h3>Real Prosperity Trajectories across R&amp;D Power (Y1–Y100)</h3>
          <div class="pill-group" id="rdOutModeGroup">
            <button class="pill-btn active" data-rout="real_out_pa">Real Output/Ad</button>
            <button class="pill-btn" data-rout="real_gdp_essentials_pa">Essentials GDP/Ad</button>
          </div>
        </div>
        <svg id="chRdOut" class="chart" viewBox="0 0 640 245"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Longevity &amp; Population Trajectories across R&amp;D Power (Y1–Y100)</h3>
          <div class="pill-group" id="rdDemoModeGroup">
            <button class="pill-btn active" data-rdemo="le_yrs">Period LE (y)</button>
            <button class="pill-btn" data-rdemo="souls">Total Souls</button>
          </div>
        </div>
        <svg id="chRdDemo" class="chart" viewBox="0 0 640 245"></svg>
      </div>
    </div>
    <div class="card">
      <div class="chart-head">
        <h2>Historical Calibration Scorecard: 25% / 50% / 75% / 100% R&amp;D Power vs. 20th-Century Benchmarks</h2>
        <span class="sub">Real-world 20th-century U.S./Western century benchmarks: ~2.0×–4.0× TFP, ~4×–6× real output/capita, +20–30y LE (to ~78–85y), ~2.5×–3.5× population</span>
      </div>
      <div class="tbl-wrap" id="rdCalibTableWrap"></div>
    </div>
  </div>

  <!-- TAB 3: WAREHOUSES, SCARCITY MARKUPS & MULTI-QUARTER FORWARD CURVE -->
  <div class="tab-panel" id="t3">
    <div class="grid-2">
      <div class="card">
        <div class="chart-head">
          <h3>Warehouse Strategic Grain Cover (Quarters of Town Food · 3.0q Target)</h3>
          <span class="sub mono" id="readoutCov"></span>
        </div>
        <div class="legend" id="legWh"></div>
        <svg id="chWhCov" class="chart" viewBox="0 0 640 245"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Multi-Quarter Open Futures Backlog (Undelivered Units, h ∈ {0..3})</h3>
          <span class="sub mono" id="readoutBklog"></span>
        </div>
        <svg id="chBklog" class="chart" viewBox="0 0 640 245"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Scarcity Clearing Markup (× Spot) &amp; Merchant Trading Profit ($k/yr)</h3>
          <div class="pill-group" id="mkupModeGroup">
            <button class="pill-btn active" data-mk="scarcity_markup">Scarcity Markup (×)</button>
            <button class="pill-btn" data-mk="merchant_profit_yr_k">Merchant Profit ($k/yr)</button>
            <button class="pill-btn" data-mk="staple_food_price_usd">Staple Food Price ($)</button>
          </div>
        </div>
        <svg id="chMkup" class="chart" viewBox="0 0 640 245"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Cumulative Famines: Total vs. Supply vs. Entitlement</h3>
          <div class="pill-group" id="famModeGroup">
            <button class="pill-btn active" data-fm="famine_cum">Total Famines</button>
            <button class="pill-btn" data-fm="supply_famine_cum">Supply Famines</button>
            <button class="pill-btn" data-fm="entitlement_famine_cum">Entitlement Famines</button>
          </div>
        </div>
        <svg id="chFam" class="chart" viewBox="0 0 640 245"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Wealth Concentration &amp; Banking Stability (Y1–Y100)</h3>
          <div class="pill-group" id="ineqModeGroup">
            <button class="pill-btn active" data-iq="wealth_gini">Wealth Gini</button>
            <button class="pill-btn" data-iq="top1_wealth_share_pct">Top-1% Share (%)</button>
            <button class="pill-btn" data-iq="top10_wealth_share_pct">Top-10% Share (%)</button>
            <button class="pill-btn" data-iq="bank_failures_cum">Cum Bank Fails</button>
          </div>
        </div>
        <svg id="chIneq" class="chart" viewBox="0 0 640 245"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Period Life Expectancy &amp; Total Souls (Y1–Y100)</h3>
          <div class="pill-group" id="whDemoModeGroup">
            <button class="pill-btn active" data-wd="le_yrs">Period LE (y)</button>
            <button class="pill-btn" data-wd="souls">Total Souls</button>
          </div>
        </div>
        <svg id="chWhDemo" class="chart" viewBox="0 0 640 245"></svg>
      </div>
    </div>
  </div>

  <!-- TAB 4: FULL 10-CELL SUMMARY, PAIRED T-TESTS & ALL 30 WORLDS -->
  <div class="tab-panel" id="t4">
    <div class="card">
      <div class="chart-head">
        <h2>Complete 10-Cell Century Summary (3-Seed Means across Matched Seeds 101, 202, 303)</h2>
        <span class="sub">Stars on Block B cells denote paired t-test vs. matched Block A Stage-1 cell (df=2): * p&lt;0.10, ** p&lt;0.05, *** p&lt;0.01</span>
      </div>
      <div class="tbl-wrap" id="summaryTableWrap"></div>
    </div>
    <div class="card">
      <div class="chart-head">
        <h2>Exact Matched-Seed Paired t-Tests (Pooled &amp; Per-R&amp;D-Level)</h2>
        <select id="statCompSel" class="ctrl-sel">
          <option value="B_all_deep_vs_A_all_fut1" selected>Pooled Deep vs. Stage-1 Futures (All 12 Pairs, df=11)</option>
          <option value="B_25_50_deep_vs_C_25_50_nofut">Pooled Deep vs. No-Futures (6 Pairs @ 25%/50%, df=5)</option>
          <option value="A_25_50_fut1_vs_C_25_50_nofut">Pooled Stage-1 vs. No-Futures (6 Pairs @ 25%/50%, df=5)</option>
          <option value="B_rd25_deep_vs_A_rd25_fut1">Deep vs. Stage-1 @ R&amp;D 25% (df=2)</option>
          <option value="B_rd50_deep_vs_A_rd50_fut1">Deep vs. Stage-1 @ R&amp;D 50% (df=2)</option>
          <option value="B_rd75_deep_vs_A_rd75_fut1">Deep vs. Stage-1 @ R&amp;D 75% (df=2)</option>
          <option value="B_rd100_deep_vs_A_rd100_fut1">Deep vs. Stage-1 @ R&amp;D 100% (df=2)</option>
          <option value="B_rd25_deep_vs_C_rd25_nofut">Deep vs. No-Futures @ R&amp;D 25% (df=2)</option>
          <option value="B_rd50_deep_vs_C_rd50_nofut">Deep vs. No-Futures @ R&amp;D 50% (df=2)</option>
        </select>
      </div>
      <div class="tbl-wrap" id="statsTableWrap"></div>
    </div>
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
        <h2>All 30 Individual Century Worlds (Click Any Column Header to Sort)</h2>
        <select id="worldFilterSel" class="ctrl-sel">
          <option value="ALL" selected>All 10 Cells (30 Worlds)</option>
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
  scatterPair: 'all_18_pairs',
  scatterY: 'delta_gini_end',
  rdBarMetric: 'mean_tfp_end',
  rdTfpMetric: 'mean_tfp',
  rdOutMetric: 'real_out_pa',
  rdDemoMetric: 'le_yrs',
  mkupMetric: 'scarcity_markup',
  famMetric: 'famine_cum',
  ineqMetric: 'wealth_gini',
  whDemoMetric: 'le_yrs',
  statComp: 'B_all_deep_vs_A_all_fut1',
  cpYear: 'Y100',
  worldFilter: 'ALL',
  worldSortKey: 'fam',
  worldSortDir: 1,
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
    `<span class="badge ok">${ig.total_nan_inf} NaN/Inf · ${ig.total_zombie_bank_qtrs} Zombie Bank Qtrs · ${ig.total_ghost_zombie_qtrs} Ghost Qtrs</span>`,
    `<span class="badge purple">Matched Seeds: ${D.meta.matched_seeds.join(', ')}</span>`,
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
  const legHtml = D.cell_order.filter(cid => state.visible.has(cid)).map(cid => {
    const c = D.cells[cid];
    return `<span class="leg-item"><span class="leg-sw" style="background:${c.color}"></span>${c.short}</span>`;
  }).join('');
  document.getElementById('legRd').innerHTML = legHtml;
  document.getElementById('legWh').innerHTML = legHtml;
}

function renderKpis() {
  const stPool = D.stats['B_all_deep_vs_A_all_fut1'] || {};
  const stNoFut = D.stats['B_25_50_deep_vs_C_25_50_nofut'] || {};
  const regAll = (D.joseph && D.joseph.all_18_pairs) ? D.joseph.all_18_pairs : {};
  const regG = regAll.averted_famines_vs_delta_gini_end || { r: 0, p_value: 1 };
  const regT1 = regAll.averted_famines_vs_delta_top1_end_pp || { r: 0, p_value: 1 };

  const deepIds = ['B_rd25_deep', 'B_rd50_deep', 'B_rd75_deep', 'B_rd100_deep'];
  const s1Ids = ['A_rd25_fut1', 'A_rd50_fut1', 'A_rd75_fut1', 'A_rd100_fut1'];
  const meanOf = (ids, mk) => ids.reduce((a, id) => a + (D.cells[id].m[mk] || 0), 0) / ids.length;

  const famDeep = meanOf(deepIds, 'famine_quarters');
  const famS1 = meanOf(s1Ids, 'famine_quarters');
  const famDropPct = famS1 > 0 ? 100 * (famDeep - famS1) / famS1 : 0;
  const supDeep = meanOf(deepIds, 'supply_famine_quarters');
  const entDeep = meanOf(deepIds, 'entitlement_famine_quarters');
  const covDeep = meanOf(deepIds, 'warehouse_cover_avg_qtrs');
  const mkupDeep = meanOf(deepIds, 'scarcity_markup_avg');
  const profDeep = meanOf(deepIds, 'merchant_grain_profit_total_k');
  const profS1 = meanOf(s1Ids, 'merchant_grain_profit_total_k');
  const dGini = stPool.wealth_gini_end ? stPool.wealth_gini_end[0] : 0;
  const pGini = stPool.wealth_gini_end ? stPool.wealth_gini_end[2] : 1;
  const dT1 = stPool.top1_wealth_share_end_pct ? stPool.top1_wealth_share_end_pct[0] : 0;
  const pT1 = stPool.top1_wealth_share_end_pct ? stPool.top1_wealth_share_end_pct[2] : 1;
  const b25 = D.cells['B_rd25_deep'].m;
  const b50 = D.cells['B_rd50_deep'].m;

  const cards = [
    {
      lbl: 'Deep Futures Famine Cut (12 Pairs)',
      val: `${fmt(famS1, 1)}q → ${fmt(famDeep, 1)}q (${sgn(famDropPct, 0)}%)`,
      note: `Supply ${fmt(supDeep, 1)}q + Entitlement ${fmt(entDeep, 1)}q · p=${stPool.famine_quarters ? pStr(stPool.famine_quarters[2]) : '—'} ${stPool.famine_quarters ? pStars(stPool.famine_quarters[2]) : ''}`,
    },
    {
      lbl: 'Deep vs. No-Futures Famines (6 Pairs)',
      val: `${stNoFut.famine_quarters ? sgn(stNoFut.famine_quarters[0], 1) + 'q' : '—'}`,
      note: `p=${stNoFut.famine_quarters ? pStr(stNoFut.famine_quarters[2]) : '—'} ${stNoFut.famine_quarters ? pStars(stNoFut.famine_quarters[2]) : ''} · Supply Δ ${stNoFut.supply_famine_quarters ? sgn(stNoFut.supply_famine_quarters[0], 1) + 'q' : '—'}`,
    },
    {
      lbl: 'Warehouse Cover & Scarcity Markup',
      val: `${fmt(covDeep, 2)}q · ${fmt(mkupDeep, 2)}×`,
      note: `Stage-1 capped at 1.04× · Merchant P&L $${fmt(profS1, 0)}k → +$${fmt(profDeep, 0)}k`,
    },
    {
      lbl: 'Pooled Δ Wealth Gini & Top-1%',
      val: `${sgn(dGini, 3)} / ${sgn(dT1, 2)}pp`,
      note: `Gini p=${pStr(pGini)} ${pStars(pGini)} · Top-1% p=${pStr(pT1)} ${pStars(pT1)} (df=11)`,
    },
    {
      lbl: 'Joseph-in-Egypt Corr (18 Pairs)',
      val: `r=${sgn(regG.r, 3)} (Gini) · ${sgn(regT1.r, 3)} (T1)`,
      note: `Averted Famines vs ΔGini p=${pStr(regG.p_value)} ${pStars(regG.p_value)} · vs ΔTop-1% p=${pStr(regT1.p_value)} ${pStars(regT1.p_value)}`,
    },
    {
      lbl: 'Best 20th-Century R&D Calibration',
      val: `25% (${fmt(b25.mean_tfp_end, 2)}×) / 50% (${fmt(b50.mean_tfp_end, 2)}×)`,
      note: `Hist target 2×–4× TFP · LE ${fmt(b25.le_end_yrs, 1)}y / ${fmt(b50.le_end_yrs, 1)}y · Souls ${fmt(b25.souls_end, 0)} / ${fmt(b50.souls_end, 0)}`,
    },
  ];
  document.getElementById('kpiGrid').innerHTML = cards.map(k =>
    `<div class="kpi"><div class="k-lbl">${k.lbl}</div><div class="k-val">${k.val}</div><div class="k-note">${k.note}</div></div>`
  ).join('');
}

function renderFamineStackedChart() {
  const svg = document.getElementById('famineStackSvg');
  const order = [
    'C_rd25_nofut', 'A_rd25_fut1', 'B_rd25_deep',
    'C_rd50_nofut', 'A_rd50_fut1', 'B_rd50_deep',
    'A_rd75_fut1', 'B_rd75_deep',
    'A_rd100_fut1', 'B_rd100_deep',
  ].filter(cid => state.visible.has(cid));
  const rows = order.map(cid => {
    const c = D.cells[cid];
    return {
      cid, lbl: c.short, color: c.color,
      sup: Number(c.m.supply_famine_quarters || 0),
      ent: Number(c.m.entitlement_famine_quarters || 0),
      tot: Number(c.m.famine_quarters || 0),
    };
  });
  const W = 640, H = 315, padL = 148, padR = 92, padT = 16, padB = 26;
  const maxV = Math.max(10, ...rows.map(r => r.tot)) * 1.15;
  const stepY = (H - padT - padB) / Math.max(1, rows.length);
  const bh = Math.min(22, stepY - 5);
  const xOf = v => padL + (v / maxV) * (W - padL - padR);

  let html = '';
  for (let g = 0; g <= 4; g++) {
    const gv = (maxV * g) / 4;
    const gx = xOf(gv);
    html += `<line x1="${gx}" y1="${padT}" x2="${gx}" y2="${H - padB}" stroke="rgba(148,163,184,0.14)" stroke-dasharray="3,3"/>`;
    html += `<text x="${gx}" y="${H - 8}" fill="#94a3b8" font-size="10" text-anchor="middle" font-family="ui-monospace,monospace">${fmt(gv, 0)}q</text>`;
  }
  rows.forEach((r, i) => {
    const cy = padT + i * stepY + stepY / 2;
    const xSup = xOf(r.sup);
    const xTot = xOf(r.tot);
    html += `<text x="${padL - 8}" y="${cy + 3.5}" fill="#e2e8f0" font-size="10.5" text-anchor="end" font-weight="600">${r.lbl}</text>`;
    html += `<rect x="${padL}" y="${cy - bh / 2}" width="${Math.max(0, xSup - padL)}" height="${bh}" rx="3" fill="${r.color}" fill-opacity="0.92"/>`;
    if (r.ent > 0.05) {
      html += `<rect x="${xSup}" y="${cy - bh / 2}" width="${Math.max(1.5, xTot - xSup)}" height="${bh}" rx="3" fill="${r.color}" fill-opacity="0.35" stroke="${r.color}" stroke-width="1"/>`;
    }
    html += `<text x="${xTot + 6}" y="${cy + 3.5}" fill="#f1f5f9" font-size="10" font-family="ui-monospace,monospace" font-weight="700">${fmt(r.tot, 1)}q (${fmt(r.sup, 0)}S/${fmt(r.ent, 0)}E)</text>`;
  });
  svg.innerHTML = html;
}

function renderScatter() {
  const svg = document.getElementById('scatterSvg');
  const allPts = (D.joseph && D.joseph.scatter_points) ? D.joseph.scatter_points : [];
  const pts = state.scatterPair === 'all_18_pairs'
    ? allPts
    : allPts.filter(p => p.pair_type === state.scatterPair);
  const yk = state.scatterY;
  const xs = pts.map(p => Number(p.averted_famines));
  const ys = pts.map(p => Number(p[yk]));

  // Compute live OLS for the selected Y metric
  const n = pts.length;
  const mx = n ? xs.reduce((a, b) => a + b, 0) / n : 0;
  const my = n ? ys.reduce((a, b) => a + b, 0) / n : 0;
  const sxx = xs.reduce((a, x) => a + (x - mx) ** 2, 0);
  const syy = ys.reduce((a, y) => a + (y - my) ** 2, 0);
  const sxy = xs.reduce((a, x, i) => a + (x - mx) * (ys[i] - my), 0);
  const r = (sxx > 1e-12 && syy > 1e-12) ? sxy / Math.sqrt(sxx * syy) : 0;
  const slope = sxx > 1e-12 ? sxy / sxx : 0;
  const intercept = my - slope * mx;
  const regBucket = (D.joseph && D.joseph[state.scatterPair]) ? D.joseph[state.scatterPair] : {};
  const preKey = `averted_famines_vs_${yk}`;
  const preReg = regBucket[preKey];
  const pTxt = preReg ? ` · p=${pStr(preReg.p_value)} ${pStars(preReg.p_value)}` : '';
  document.getElementById('scatterRegReadout').innerHTML =
    `n=${n} pairs · mean averted=${sgn(mx, 1)}q · mean ΔY=${sgn(my, 3)} · r=${sgn(r, 3)} · R²=${fmt(r * r, 3)} · slope=${sgn(slope, 5)}/q${pTxt}`;

  const W = 640, H = 295, padL = 60, padR = 24, padT = 18, padB = 34;
  let xMin = Math.min(0, ...xs), xMax = Math.max(10, ...xs);
  let yMin = Math.min(0, ...ys), yMax = Math.max(0.01, ...ys);
  const dx = Math.max(1, xMax - xMin) * 0.12;
  const dy = Math.max(1e-4, yMax - yMin) * 0.14;
  xMin -= dx; xMax += dx; yMin -= dy; yMax += dy;
  const xOf = x => padL + ((x - xMin) / (xMax - xMin)) * (W - padL - padR);
  const yOf = y => padT + (1 - (y - yMin) / (yMax - yMin)) * (H - padT - padB);

  let html = '';
  for (let g = 0; g <= 4; g++) {
    const gv = yMin + ((yMax - yMin) * g) / 4;
    const gy = yOf(gv);
    html += `<line x1="${padL}" y1="${gy}" x2="${W - padR}" y2="${gy}" stroke="rgba(148,163,184,0.14)" stroke-dasharray="3,3"/>`;
    const decY = Math.abs(yMax - yMin) < 1 ? 3 : (Math.abs(yMax - yMin) < 50 ? 1 : 0);
    html += `<text x="${padL - 6}" y="${gy + 3.5}" fill="#94a3b8" font-size="10" text-anchor="end" font-family="ui-monospace,monospace">${fmt(gv, decY)}</text>`;
  }
  for (let g = 0; g <= 4; g++) {
    const xv = xMin + ((xMax - xMin) * g) / 4;
    const gx = xOf(xv);
    html += `<line x1="${gx}" y1="${padT}" x2="${gx}" y2="${H - padB}" stroke="rgba(148,163,184,0.10)" stroke-dasharray="3,3"/>`;
    html += `<text x="${gx}" y="${H - 15}" fill="#94a3b8" font-size="10" text-anchor="middle" font-family="ui-monospace,monospace">${fmt(xv, 0)}q</text>`;
  }
  html += `<text x="${(padL + W - padR) / 2}" y="${H - 2}" fill="#94a3b8" font-size="10" text-anchor="middle">Averted Famine Quarters (Base − Deep)</text>`;

  // Zero reference lines
  if (yMin < 0 && yMax > 0) {
    html += `<line x1="${padL}" y1="${yOf(0)}" x2="${W - padR}" y2="${yOf(0)}" stroke="rgba(248,250,252,0.35)" stroke-width="1"/>`;
  }
  if (xMin < 0 && xMax > 0) {
    html += `<line x1="${xOf(0)}" y1="${padT}" x2="${xOf(0)}" y2="${H - padB}" stroke="rgba(248,250,252,0.35)" stroke-width="1"/>`;
  }

  // OLS line
  if (n >= 2 && sxx > 1e-12) {
    const x0 = Math.min(...xs), x1 = Math.max(...xs);
    html += `<line x1="${xOf(x0)}" y1="${yOf(intercept + slope * x0)}" x2="${xOf(x1)}" y2="${yOf(intercept + slope * x1)}" stroke="#38bdf8" stroke-width="2" stroke-dasharray="6,3" opacity="0.9"/>`;
  }

  const rdColors = { 0.25: '#fbbf24', 0.5: '#34d399', 0.75: '#2dd4bf', 1: '#38bdf8' };
  pts.forEach(p => {
    const cx = xOf(p.averted_famines);
    const cy = yOf(p[yk]);
    const col = rdColors[p.rd_power_mult] || '#f472b6';
    const isNf = p.pair_type === 'deep_vs_nofut';
    const lbl = `${Math.round(p.rd_power_mult * 100)}%s${String(p.seed)[0]}${isNf ? 'N' : ''}`;
    if (isNf) {
      html += `<rect x="${cx - 4.5}" y="${cy - 4.5}" width="9" height="9" fill="${col}" stroke="#0b101b" stroke-width="1.2"/>`;
    } else {
      html += `<circle cx="${cx}" cy="${cy}" r="5" fill="${col}" stroke="#0b101b" stroke-width="1.2"/>`;
    }
    html += `<text x="${cx + 6}" y="${cy - 4}" fill="#cbd5e1" font-size="9" font-family="ui-monospace,monospace">${lbl}</text>`;
  });
  svg.innerHTML = html;
}

function renderJosephTableAndNotes() {
  const specs = [
    ['averted_famines_vs_delta_gini_end', 'Averted Famines → Δ Wealth Gini (Y100)'],
    ['averted_famines_vs_delta_gini_avg', 'Averted Famines → Δ Wealth Gini (100y Avg)'],
    ['averted_famines_vs_delta_top1_end_pp', 'Averted Famines → Δ Top-1% Wealth Share (Y100)'],
    ['averted_famines_vs_delta_top1_avg_pp', 'Averted Famines → Δ Top-1% Wealth Share (Avg)'],
    ['averted_famines_vs_delta_top10_end_pp', 'Averted Famines → Δ Top-10% Wealth Share (Y100)'],
    ['averted_supply_vs_delta_gini_end', 'Averted Supply Famines → Δ Wealth Gini (Y100)'],
    ['merch_profit_vs_delta_gini_end', 'Δ Merchant Grain Profit → Δ Wealth Gini (Y100)'],
    ['merch_profit_vs_delta_top1_end_pp', 'Δ Merchant Grain Profit → Δ Top-1% Share (Y100)'],
  ];
  const buckets = [
    ['all_18_pairs', 'All 18 Pairs'],
    ['deep_vs_stage1', 'Deep vs Stage-1 (12)'],
    ['deep_vs_nofut', 'Deep vs No-Fut (6)'],
  ];
  let html = '<table><thead><tr><th>Regression Relationship</th>' +
    buckets.map(b => `<th>${b[1]} (r / p)</th>`).join('') + '</tr></thead><tbody>';
  specs.forEach(([rk, lbl]) => {
    html += `<tr><td><strong>${lbl}</strong></td>`;
    buckets.forEach(([bk]) => {
      const v = (D.joseph && D.joseph[bk] && D.joseph[bk][rk]) ? D.joseph[bk][rk] : null;
      if (!v) { html += '<td>—</td>'; return; }
      html += `<td>r=${sgn(v.r, 3)} (p=${pStr(v.p_value)} ${pStars(v.p_value)})</td>`;
    });
    html += '</tr>';
  });
  html += '</tbody></table>';
  document.getElementById('josephRegTableWrap').innerHTML = html;

  const st12 = D.stats['B_all_deep_vs_A_all_fut1'] || {};
  const st6 = D.stats['B_25_50_deep_vs_C_25_50_nofut'] || {};
  const b25 = D.cells['B_rd25_deep'].m, b50 = D.cells['B_rd50_deep'].m, b75 = D.cells['B_rd75_deep'].m, b100 = D.cells['B_rd100_deep'].m;
  const a50 = D.cells['A_rd50_fut1'].m, c50 = D.cells['C_rd50_nofut'].m;
  document.getElementById('mechanismNotes').innerHTML = `
    <div class="callout green">
      <strong>1. Deep Uncapped Futures Slashes Famines Across Every R&amp;D Level:</strong>
      Removing the 1.04× selling cap and unlocking 3-quarter leveraged warehouse reserves + 1–4q forwards cuts total century famines by <span class="mono">${st12.famine_quarters ? sgn(st12.famine_quarters[0], 1) : '—'}q</span> vs. Stage-1 (p=${st12.famine_quarters ? pStr(st12.famine_quarters[2]) : '—'} ${st12.famine_quarters ? pStars(st12.famine_quarters[2]) : ''}) and <span class="mono">${st6.famine_quarters ? sgn(st6.famine_quarters[0], 1) : '—'}q</span> vs. No-Futures (p=${st6.famine_quarters ? pStr(st6.famine_quarters[2]) : '—'} ${st6.famine_quarters ? pStars(st6.famine_quarters[2]) : ''}). At R&amp;D 50%: <span class="mono">${fmt(c50.famine_quarters, 1)}q</span> (No-Fut) → <span class="mono">${fmt(a50.famine_quarters, 1)}q</span> (Stage-1) → <span class="mono">${fmt(b50.famine_quarters, 1)}q</span> (Deep).
    </div>
    <div class="callout gold">
      <strong>2. Merchant Profit Flips Massive Positive &amp; Banking Stabilizes:</strong>
      Capped Stage-1 dealers bleed carry losses (<span class="mono">$${fmt(a50.merchant_grain_profit_total_k, 0)}k</span> at 50% R&amp;D). Uncapped scarcity clearing (<span class="mono">${fmt(b50.scarcity_markup_avg, 2)}×</span> avg, up to <span class="mono">${fmt(b50.scarcity_markup_max, 2)}×</span>) flips dealer trading P&amp;L to <span class="mono">+$${fmt(b50.merchant_grain_profit_total_k, 0)}k</span> while pooled bank failures change <span class="mono">${st12.bank_failures_total ? sgn(st12.bank_failures_total[0], 1) : '—'}</span> (p=${st12.bank_failures_total ? pStr(st12.bank_failures_total[2]) : '—'}).
    </div>
    <div class="callout purple">
      <strong>3. Joseph-in-Egypt Wealth Concentration Mechanism:</strong>
      Crisis liquidity transfers from drought-hit households (liquidating T-bills, corporate bonds &amp; emergency bank credit) to grain-merchant shareholders shift pooled Wealth Gini by <span class="mono">${st12.wealth_gini_end ? sgn(st12.wealth_gini_end[0], 4) : '—'}</span> (Y100, p=${st12.wealth_gini_end ? pStr(st12.wealth_gini_end[2]) : '—'}), Century-Avg Gini by <span class="mono">${st12.wealth_gini_avg ? sgn(st12.wealth_gini_avg[0], 4) : '—'}</span> (p=${st12.wealth_gini_avg ? pStr(st12.wealth_gini_avg[2]) : '—'}), and Top-1% share by <span class="mono">${st12.top1_wealth_share_end_pct ? sgn(st12.top1_wealth_share_end_pct[0], 2) : '—'}pp</span>.
    </div>
    <div class="callout">
      <strong>4. 20th-Century R&amp;D Power Calibration (Deep Futures):</strong>
      Y100 Mean TFP climbs monotonically: 25% = <span class="mono">${fmt(b25.mean_tfp_end, 2)}×</span> (LE <span class="mono">${fmt(b25.le_end_yrs, 1)}y</span>) · 50% = <span class="mono">${fmt(b50.mean_tfp_end, 2)}×</span> (LE <span class="mono">${fmt(b50.le_end_yrs, 1)}y</span>) · 75% = <span class="mono">${fmt(b75.mean_tfp_end, 2)}×</span> (LE <span class="mono">${fmt(b75.le_end_yrs, 1)}y</span>) · 100% = <span class="mono">${fmt(b100.mean_tfp_end, 2)}×</span> (LE <span class="mono">${fmt(b100.le_end_yrs, 1)}y</span>).
    </div>
  `;
}

function renderRdBarAndCalib() {
  const svg = document.getElementById('rdBarSvg');
  const mk = state.rdBarMetric;
  const rows = D.cell_order.filter(cid => state.visible.has(cid)).map(cid => ({
    cid, lbl: D.cells[cid].short, color: D.cells[cid].color,
    val: Number(D.cells[cid].m[mk] || 0),
    sd: Number(D.cells[cid].sd[mk] || 0),
  }));
  const W = 640, H = 315, padL = 148, padR = 78, padT = 16, padB = 26;
  const maxV = Math.max(1e-6, ...rows.map(r => r.val + r.sd * 0.35), mk === 'mean_tfp_end' ? 4.5 : 0) * 1.12;
  const stepY = (H - padT - padB) / Math.max(1, rows.length);
  const bh = Math.min(22, stepY - 5);
  const xOf = v => padL + (v / maxV) * (W - padL - padR);

  let html = '';
  // Shaded 20th-century 2x-4x TFP benchmark band when showing TFP metrics
  if (mk === 'mean_tfp_end' || mk === 'med_frontier_tfp_end' || mk === 'farm_frontier_tfp_end') {
    const bx0 = xOf(2.0), bx1 = xOf(Math.min(maxV, 4.0));
    html += `<rect x="${bx0}" y="${padT}" width="${Math.max(0, bx1 - bx0)}" height="${H - padT - padB}" fill="rgba(52,211,153,0.11)"/>`;
    html += `<text x="${(bx0 + bx1) / 2}" y="${padT + 11}" fill="#34d399" font-size="9.5" text-anchor="middle" font-weight="600">20th-C Hist 2×–4×</text>`;
  }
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
    const isDec = mk.includes('tfp') || mk.includes('gini');
    const valStr = isMoney ? '$' + fmt(r.val, 0) : (isDec ? fmt(r.val, 2) + (mk.includes('tfp') ? '×' : '') : fmt(r.val, 1));
    html += `<text x="${padL - 8}" y="${cy + 3.5}" fill="#e2e8f0" font-size="10.5" text-anchor="end" font-weight="600">${r.lbl}</text>`;
    html += `<rect x="${padL}" y="${cy - bh / 2}" width="${Math.max(2, x1 - padL)}" height="${bh}" rx="4" fill="${r.color}" fill-opacity="0.88"/>`;
    if (r.sd > 0) {
      html += `<line x1="${xOf(Math.max(0, r.val - r.sd))}" y1="${cy}" x2="${xOf(Math.min(maxV, r.val + r.sd))}" y2="${cy}" stroke="#f8fafc" stroke-width="1.3" opacity="0.6"/>`;
    }
    html += `<text x="${x1 + 6}" y="${cy + 3.5}" fill="#f1f5f9" font-size="10" font-family="ui-monospace,monospace" font-weight="700">${valStr}</text>`;
  });
  svg.innerHTML = html;

  // Calibration table
  const rdLevels = [
    ['25%', 'A_rd25_fut1', 'B_rd25_deep'],
    ['50%', 'A_rd50_fut1', 'B_rd50_deep'],
    ['75%', 'A_rd75_fut1', 'B_rd75_deep'],
    ['100% (v5.9)', 'A_rd100_fut1', 'B_rd100_deep'],
  ];
  let thtml = '<table><thead><tr><th>R&amp;D Power</th><th>Mean TFP (Stg1 / Deep)</th><th>MedTFP (Stg1 / Deep)</th><th>FarmTFP (Stg1 / Deep)</th><th>Real Y/Ad (Stg1 / Deep)</th><th>EssGDP/Ad (Stg1 / Deep)</th><th>LE_end (Stg1 / Deep)</th><th>Souls (Stg1 / Deep)</th><th>20th-C Realism Fit</th></tr></thead><tbody>';
  rdLevels.forEach(([lbl, aid, bid]) => {
    const a = D.cells[aid].m, b = D.cells[bid].m;
    const tfpMid = b.mean_tfp_end;
    const fit = (tfpMid >= 2.0 && tfpMid <= 4.2) ? '<span class="sig3">Inside 2×–4× Hist Band</span>'
      : (tfpMid < 2.0 ? '<span class="sig1">Below 2× (Slow)</span>' : (tfpMid <= 5.5 ? '<span class="sig2">Upper Frontier (4×–5.5×)</span>' : '<span class="neg">Fast (>5.5×)</span>'));
    thtml += `<tr>
      <td><strong>${lbl}</strong></td>
      <td>${fmt(a.mean_tfp_end, 2)}× / <strong>${fmt(b.mean_tfp_end, 2)}×</strong></td>
      <td>${fmt(a.med_frontier_tfp_end, 2)}× / <strong>${fmt(b.med_frontier_tfp_end, 2)}×</strong></td>
      <td>${fmt(a.farm_frontier_tfp_end, 2)}× / <strong>${fmt(b.farm_frontier_tfp_end, 2)}×</strong></td>
      <td>$${fmt(a.real_output_per_adult_end, 0)} / <strong>$${fmt(b.real_output_per_adult_end, 0)}</strong></td>
      <td>$${fmt(a.real_gdp_essentials_pa_end, 0)} / <strong>$${fmt(b.real_gdp_essentials_pa_end, 0)}</strong></td>
      <td>${fmt(a.le_end_yrs, 1)}y / <strong>${fmt(b.le_end_yrs, 1)}y</strong></td>
      <td>${fmt(a.souls_end, 0)} / <strong>${fmt(b.souls_end, 0)}</strong></td>
      <td>${fit}</td>
    </tr>`;
  });
  thtml += '</tbody></table>';
  document.getElementById('rdCalibTableWrap').innerHTML = thtml;
}

function drawLineChart(svgId, fk, opts = {}) {
  const svg = document.getElementById(svgId);
  const cids = D.cell_order.filter(cid => state.visible.has(cid));
  const series = cids.map(cid => ({ cid, block: D.cells[cid].block, color: D.cells[cid].color, vals: getSeries(cid, fk) })).filter(s => s.vals.length > 0);
  const W = 640, H = opts.height || 245, padL = 56, padR = 16, padT = 14, padB = 26;
  if (!series.length) { svg.innerHTML = ''; return; }
  const allV = series.flatMap(s => s.vals).filter(Number.isFinite);
  let yMin = opts.zeroMin ? 0 : Math.min(...allV);
  let yMax = Math.max(...allV, opts.refLine || -1e9);
  if (Math.abs(yMax - yMin) < 1e-6) { yMin -= 1; yMax += 1; }
  const padY = (yMax - yMin) * 0.08;
  if (!opts.zeroMin) yMin -= padY;
  yMax += padY;
  const nX = D.years.length;
  const xOf = idx => padL + (idx / Math.max(1, nX - 1)) * (W - padL - padR);
  const yOf = v => padT + (1 - (v - yMin) / (yMax - yMin)) * (H - padT - padB);

  let html = '';
  if (opts.band && opts.band.length === 2) {
    const by0 = yOf(Math.min(yMax, opts.band[1]));
    const by1 = yOf(Math.max(yMin, opts.band[0]));
    if (by1 > by0) {
      html += `<rect x="${padL}" y="${by0}" width="${W - padL - padR}" height="${by1 - by0}" fill="rgba(52,211,153,0.10)"/>`;
      html += `<text x="${W - padR - 4}" y="${by0 + 11}" fill="#34d399" font-size="9.5" text-anchor="end">Hist 2×–4×</text>`;
    }
  }
  for (let g = 0; g <= 4; g++) {
    const gv = yMin + ((yMax - yMin) * g) / 4;
    const gy = yOf(gv);
    html += `<line x1="${padL}" y1="${gy}" x2="${W - padR}" y2="${gy}" stroke="rgba(148,163,184,0.14)" stroke-dasharray="3,3"/>`;
    const lbl = Math.abs(gv) >= 1000 ? fmt(gv, 0) : (Math.abs(gv) >= 10 ? fmt(gv, 1) : fmt(gv, 2));
    html += `<text x="${padL - 6}" y="${gy + 3.5}" fill="#94a3b8" font-size="10" text-anchor="end" font-family="ui-monospace,monospace">${lbl}</text>`;
  }
  if (opts.refLine !== undefined && opts.refLine >= yMin && opts.refLine <= yMax) {
    const ry = yOf(opts.refLine);
    html += `<line x1="${padL}" y1="${ry}" x2="${W - padR}" y2="${ry}" stroke="#fbbf24" stroke-width="1.2" stroke-dasharray="5,3" opacity="0.75"/>`;
    if (opts.refLabel) {
      html += `<text x="${W - padR - 4}" y="${ry - 4}" fill="#fbbf24" font-size="9.5" text-anchor="end">${opts.refLabel}</text>`;
    }
  }
  [1, 25, 50, 75, 100].forEach(yr => {
    const xi = Math.min(nX - 1, yr - 1);
    const gx = xOf(xi);
    html += `<text x="${gx}" y="${H - 7}" fill="#94a3b8" font-size="10" text-anchor="middle" font-family="ui-monospace,monospace">Y${yr}</text>`;
  });

  series.forEach(s => {
    const pts = s.vals.map((v, i) => `${xOf(i).toFixed(1)},${yOf(v).toFixed(1)}`).join(' ');
    const isDeep = s.block === 'B_deep';
    const isNf = s.block === 'C_nofut';
    const sw = isDeep ? 2.3 : 1.6;
    const dash = isNf ? ' stroke-dasharray="3,3"' : (!isDeep ? ' stroke-dasharray="6,3"' : '');
    html += `<polyline fill="none" stroke="${s.color}" stroke-width="${sw}"${dash} points="${pts}" />`;
  });

  const ci = Math.max(0, Math.min(nX - 1, state.year - 1));
  const cx = xOf(ci);
  html += `<line x1="${cx}" y1="${padT}" x2="${cx}" y2="${H - padB}" stroke="#f8fafc" stroke-width="1" stroke-dasharray="3,3" opacity="0.55"/>`;
  series.forEach(s => {
    if (ci < s.vals.length) {
      html += `<circle cx="${cx}" cy="${yOf(s.vals[ci])}" r="3.2" fill="${s.color}" stroke="#0b101b" stroke-width="1"/>`;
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
  const cov50d = getSeries('B_rd50_deep', 'warehouse_cover_qtrs')[ci];
  const cov50a = getSeries('A_rd50_fut1', 'warehouse_cover_qtrs')[ci];
  const bk50d = getSeries('B_rd50_deep', 'futures_backlog_u')[ci];
  document.getElementById('readoutCov').textContent = `Y${state.year} (50% R&D): Deep ${fmt(cov50d, 2)}q vs Stage-1 ${fmt(cov50a, 2)}q`;
  document.getElementById('readoutBklog').textContent = `Y${state.year} (50% R&D): Deep Backlog ${fmt(bk50d, 0)}u`;

  // Tab 2 trajectory charts
  drawLineChart('chRdTfp', state.rdTfpMetric, { height: 265, zeroMin: false, band: [2.0, 4.0] });
  drawLineChart('chRdOut', state.rdOutMetric, { zeroMin: true });
  drawLineChart('chRdDemo', state.rdDemoMetric, { zeroMin: false });

  // Tab 3 warehouse & Joseph-in-Egypt trajectory charts
  drawLineChart('chWhCov', 'warehouse_cover_qtrs', { zeroMin: true, refLine: 3.0, refLabel: '3.0q Strategic Target' });
  drawLineChart('chBklog', 'futures_backlog_u', { zeroMin: true });
  drawLineChart('chMkup', state.mkupMetric, {
    zeroMin: state.mkupMetric !== 'merchant_profit_yr_k',
    refLine: state.mkupMetric === 'scarcity_markup' ? 1.04 : undefined,
    refLabel: state.mkupMetric === 'scarcity_markup' ? 'Stage-1 1.04× Cap' : undefined,
  });
  drawLineChart('chFam', state.famMetric, { zeroMin: true });
  drawLineChart('chIneq', state.ineqMetric, { zeroMin: state.ineqMetric === 'bank_failures_cum' });
  drawLineChart('chWhDemo', state.whDemoMetric, { zeroMin: false });
}

function renderSummaryAndStats() {
  const cols = [
    ['mean_tfp_end', 'TFP', 2, false],
    ['med_frontier_tfp_end', 'MedTFP', 2, false],
    ['farm_frontier_tfp_end', 'FarmTFP', 2, false],
    ['real_output_per_adult_end', 'RealY/Ad', 0, true],
    ['real_gdp_essentials_pa_end', 'EssGDP', 0, true],
    ['le_end_yrs', 'LE_end', 1, false],
    ['le_median_yrs', 'LE_med', 1, false],
    ['souls_end', 'Souls', 0, false],
    ['famine_quarters', 'Fam (S/E)', 1, false],
    ['food_price_yoy_std_pct', 'Foodσ%', 1, false],
    ['warehouse_cover_avg_qtrs', 'Cover(q)', 2, false],
    ['scarcity_markup_avg', 'Markup', 2, false],
    ['merchant_grain_profit_total_k', 'MProf$k', 0, false],
    ['wealth_gini_end', 'Gini', 3, false],
    ['top1_wealth_share_end_pct', 'Top1%', 1, false],
    ['top10_wealth_share_end_pct', 'Top10%', 1, false],
    ['bank_failures_total', 'BkFail', 1, false],
  ];
  const compMap = {
    B_rd25_deep: 'B_rd25_deep_vs_A_rd25_fut1',
    B_rd50_deep: 'B_rd50_deep_vs_A_rd50_fut1',
    B_rd75_deep: 'B_rd75_deep_vs_A_rd75_fut1',
    B_rd100_deep: 'B_rd100_deep_vs_A_rd100_fut1',
  };
  let html = '<table><thead><tr><th>Cell</th>' + cols.map(c => `<th>${c[1]}</th>`).join('') + '</tr></thead><tbody>';
  D.cell_order.forEach(cid => {
    const c = D.cells[cid];
    const st = compMap[cid] ? (D.stats[compMap[cid]] || {}) : {};
    html += `<tr><td><span class="arr-dot" style="background:${c.color};margin-right:6px;"></span><strong>${c.short}</strong></td>`;
    cols.forEach(([mk, _, dec, isD]) => {
      const v = c.m[mk];
      const stars = (compMap[cid] && st[mk]) ? ' ' + pStars(st[mk][2]) : '';
      if (mk === 'famine_quarters') {
        html += `<td><strong>${fmt(v, 1)}</strong> (${fmt(c.m.supply_famine_quarters, 0)}/${fmt(c.m.entitlement_famine_quarters, 0)})${stars}</td>`;
      } else if (mk === 'merchant_grain_profit_total_k') {
        html += `<td class="${v >= 0 ? 'pos' : 'neg'}">${sgn(v, 0)}</td>`;
      } else if (mk === 'scarcity_markup_avg') {
        html += `<td>${fmt(v, 2)}×</td>`;
      } else {
        html += `<td>${isD ? '$' : ''}${fmt(v, dec)}${stars}</td>`;
      }
    });
    html += '</tr>';
  });
  html += '</tbody></table>';
  document.getElementById('summaryTableWrap').innerHTML = html;

  // Paired t-test table
  const compKey = state.statComp;
  const smap = D.stats[compKey] || {};
  let sHtml = `<table><thead><tr><th>Metric (${compKey})</th><th>Paired Δ (Treat − Base)</th><th>t-stat</th><th>p-value</th><th>n (Pairs)</th></tr></thead><tbody>`;
  Object.keys(smap).forEach(mk => {
    const [diff, tstat, pval, nPairs] = smap[mk];
    const dec = (mk.includes('tfp') || mk.includes('gini') || mk.includes('cover') || mk.includes('markup')) ? 3 : (mk.includes('gdp') || mk.includes('souls') || mk.includes('profit') || mk.includes('backlog') ? 1 : 2);
    const goodNeg = mk.includes('famine') || mk.includes('std') || mk.includes('bank_failures');
    const cls = goodNeg ? (diff <= 0 ? 'pos' : 'neg') : (diff >= 0 ? 'pos' : 'neg');
    sHtml += `<tr>
      <td><strong>${mk}</strong></td>
      <td class="${cls}">${sgn(diff, dec)}</td>
      <td>${sgn(tstat, 2)}</td>
      <td>${pStr(pval)} ${pStars(pval)}</td>
      <td>${nPairs} (df=${Math.max(0, nPairs - 1)})</td>
    </tr>`;
  });
  sHtml += '</tbody></table>';
  document.getElementById('statsTableWrap').innerHTML = sHtml;
}

function renderCheckpointsAndWorlds() {
  const yk = state.cpYear;
  const cpCols = [
    ['mean_tfp', 'TFP', 2], ['med_tfp', 'MedTFP', 2], ['farm_tfp', 'FarmTFP', 2],
    ['real_out_pa', 'RealY/Ad', 0], ['real_gdp_essentials_pa', 'EssGDP', 0],
    ['le_yrs', 'LE(y)', 1], ['souls', 'Souls', 0],
    ['famine_cum', 'Fam', 1], ['supply_famine_cum', 'SupFam', 1], ['entitlement_famine_cum', 'EntFam', 1],
    ['warehouse_cover_qtrs', 'Cover(q)', 2], ['wealth_gini', 'Gini', 3], ['top1_wealth_share_pct', 'Top1%', 1], ['top10_wealth_share_pct', 'Top10%', 1],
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
    ['cid', 'Cell', null], ['seed', 'Seed', 0], ['rd', 'R&D', 2],
    ['tfp', 'TFP', 2], ['med_tfp', 'Med', 2], ['farm_tfp', 'Farm', 2],
    ['out_y', 'Y/Ad', 0], ['ess_y', 'Ess/Ad', 0], ['le_end', 'LE(y)', 1], ['souls', 'Souls', 0],
    ['fam', 'Fam', 0], ['fam_s', 'Sup', 0], ['fam_e', 'Ent', 0],
    ['cov_avg', 'Cov(q)', 2], ['bklog', 'Bklog', 0], ['mkup', 'Mkup', 2], ['mprof', 'MProf$k', 0],
    ['gini', 'Gini', 3], ['top1', 'T1%', 1], ['top10', 'T10%', 1], ['bfail', 'BkF', 0], ['tx', 'Tx(M)', 2],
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
      if (k === 'rd') return `<td>${Math.round(w.rd * 100)}%</td>`;
      if (k === 'mprof') return `<td class="${w.mprof >= 0 ? 'pos' : 'neg'}">${sgn(w.mprof, 0)}</td>`;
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
  renderFamineStackedChart();
  renderScatter();
  renderJosephTableAndNotes();
  renderRdBarAndCalib();
  renderTrajectories();
  renderSummaryAndStats();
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

document.querySelectorAll('#blockFilterGroup .pill-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    const bf = btn.dataset.bf;
    document.querySelectorAll('#blockFilterGroup .pill-btn').forEach(b => b.classList.toggle('active', b === btn));
    if (bf === 'ALL') state.visible = new Set(D.cell_order);
    else if (bf === 'DEEP') state.visible = new Set(D.cell_order.filter(id => D.cells[id].block === 'B_deep'));
    else if (bf === 'STAGE1') state.visible = new Set(D.cell_order.filter(id => D.cells[id].block === 'A_stage1'));
    else if (bf === 'RD50') state.visible = new Set(['C_rd50_nofut', 'A_rd50_fut1', 'B_rd50_deep']);
    else if (bf === 'RD25') state.visible = new Set(['C_rd25_nofut', 'A_rd25_fut1', 'B_rd25_deep']);
    renderAll();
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

document.getElementById('scatterPairSel').addEventListener('change', e => { state.scatterPair = e.target.value; renderScatter(); });
document.getElementById('scatterYSel').addEventListener('change', e => { state.scatterY = e.target.value; renderScatter(); });
document.getElementById('rdBarMetricSel').addEventListener('change', e => { state.rdBarMetric = e.target.value; renderRdBarAndCalib(); });
document.getElementById('statCompSel').addEventListener('change', e => { state.statComp = e.target.value; renderSummaryAndStats(); });

function bindGroup(id, key, attr, fn) {
  document.querySelectorAll(`#${id} .pill-btn`).forEach(btn => {
    btn.addEventListener('click', () => {
      state[key] = btn.dataset[attr];
      document.querySelectorAll(`#${id} .pill-btn`).forEach(b => b.classList.toggle('active', b === btn));
      fn();
    });
  });
}
bindGroup('rdTfpModeGroup', 'rdTfpMetric', 'rtfp', renderTrajectories);
bindGroup('rdOutModeGroup', 'rdOutMetric', 'rout', renderTrajectories);
bindGroup('rdDemoModeGroup', 'rdDemoMetric', 'rdemo', renderTrajectories);
bindGroup('mkupModeGroup', 'mkupMetric', 'mk', renderTrajectories);
bindGroup('famModeGroup', 'famMetric', 'fm', renderTrajectories);
bindGroup('ineqModeGroup', 'ineqMetric', 'iq', renderTrajectories);
bindGroup('whDemoModeGroup', 'whDemoMetric', 'wd', renderTrajectories);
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
    print(f"Wrote Experiment 10 HTML explorer -> {OUT_HTML} ({OUT_HTML.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
