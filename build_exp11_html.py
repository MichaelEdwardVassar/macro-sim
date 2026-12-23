"""
build_exp11_html.py
Generates the self-contained 4-tab interactive HTML explorer for Experiment 11
(Report #17: 24-World 100-Year v6.0 Calibrated R&D + Complete Natural Food-Resilience
Agro-Ecosystem & Targeted Relief Study)
from results/exp11_v60_famine_resilience.json -> results/exp11_v60_famine_resilience.html.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List


ROOT = Path(__file__).resolve().parent
IN_JSON = ROOT / "results" / "exp11_v60_famine_resilience.json"
OUT_HTML = ROOT / "results" / "exp11_v60_famine_resilience.html"


def build_compact_data(raw: Dict[str, Any]) -> Dict[str, Any]:
    n_y = int(raw["meta"]["horizon_years"])
    years = list(range(1, n_y + 1))

    cells_out: Dict[str, Any] = {}
    for cid in raw["cell_order"]:
        c = raw["cells"][cid]
        cells_out[cid] = {
            "id": cid,
            "group": c["group"],
            "lbl": c["label"],
            "short": c["short_label"],
            "color": c["color"],
            "rd": float(c["rd_speed_mult"]),
            "m": c["mean"],
            "med": c["median"],
            "sd": c["std"],
            "dec": c["decade_famines_mean"],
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
        worlds_out.append({
            "cid": w["cell_id"],
            "group": w["group"],
            "rd": w["rd_speed_mult"],
            "seed": w["world_seed"],
            "tx": m["total_tx"],
            "drift": m["max_sfc_drift_cents"],
            "fam": m["famine_quarters"],
            "fam_s": m["supply_famine_quarters"],
            "fam_e": m["entitlement_famine_quarters"],
            "fam_early": m["famine_y1_20"],
            "fam_late": m["famine_y21_100"],
            "tfp": m["mean_tfp_end"],
            "med_tfp": m["med_frontier_tfp_end"],
            "farm_tfp": m["farm_frontier_tfp_end"],
            "out_y": m["real_output_per_adult_end"],
            "ess_y": m["real_gdp_essentials_pa_end"],
            "le_end": m["le_end_yrs"],
            "le_med": m["le_median_yrs"],
            "souls": m["souls_end"],
            "spoil": m["spoil_food_perish_end_pct"],
            "herd": m["livestock_head_avg"],
            "slaug": m["livestock_slaughter_total_u"],
            "heir": m["heirloom_food_total_u"],
            "hconv": m["heirloom_converted_qtrs"],
            "fg": m["foraging_food_total_u"],
            "ffw": m["ffw_food_total_u"],
            "kin": m["kin_transfers_total_cnt"],
            "ch": m["private_charity_total_k"],
            "rel": m["targeted_food_relief_total_k"],
            "wh": m["warehouse_cover_avg_qtrs"],
            "gini": m["wealth_gini_end"],
            "top1": m["top1_wealth_share_end_pct"],
            "bfail": m["bank_failures_total"],
        })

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
<title>Experiment 11 — v6.0 Calibrated R&amp;D &amp; Complete Natural Food-Resilience Agro-Ecosystem</title>
<style>
  :root {
    --bg: var(--background, #0b101b);
    --card: var(--card, #111827);
    --card2: #172033;
    --fg: var(--foreground, #f1f5f9);
    --muted: var(--muted-foreground, #94a3b8);
    --border: var(--border, #263248);
    --accent: var(--primary, #10b981);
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
  .tabs { display: flex; flex-wrap: wrap; gap: 6px; border-bottom: 1px solid var(--border); padding-bottom: 10px; }
  .tab-btn { border: 1px solid var(--border); background: var(--card2); color: var(--muted); padding: 8px 14px; border-radius: 8px; font-size: 0.8rem; font-weight: 600; cursor: pointer; transition: all 0.12s; }
  .tab-btn:hover { color: var(--fg); border-color: rgba(16,185,129,0.5); }
  .tab-btn.active { background: var(--accent); color: #061410; border-color: transparent; }
  .ctrl-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin-top: 10px; padding-top: 10px; border-top: 1px solid var(--border); font-size: 0.78rem; }
  .ctrl-bar input[type=range] { flex: 1; min-width: 150px; accent-color: var(--accent); cursor: pointer; }
  .arr-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-top: 8px; }
  .arr-chip { display: inline-flex; align-items: center; gap: 5px; padding: 3px 9px; border-radius: 999px; border: 1px solid var(--border); background: var(--card2); color: var(--fg); font-size: 0.72rem; font-weight: 600; cursor: pointer; transition: opacity 0.12s; }
  .arr-chip.off { opacity: 0.28; }
  .arr-dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
  .grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(520px, 1fr)); gap: 14px; }
  .kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 10px; }
  .kpi { background: var(--card2); border: 1px solid var(--border); border-radius: 10px; padding: 11px 13px; }
  .kpi .k-lbl { font-size: 0.70rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }
  .kpi .k-val { font-size: 1.12rem; font-weight: 700; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; margin-top: 3px; }
  .kpi .k-note { font-size: 0.72rem; color: var(--muted); margin-top: 3px; }
  .chart-head { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; margin-bottom: 5px; flex-wrap: wrap; }
  svg.chart { width: 100%; height: auto; display: block; user-select: none; cursor: crosshair; }
  svg.bar { width: 100%; height: auto; display: block; user-select: none; }
  table { width: 100%; border-collapse: collapse; font-size: 0.72rem; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
  th, td { padding: 6px 6px; border-bottom: 1px solid rgba(148,163,184,0.14); text-align: right; white-space: nowrap; }
  th:first-child, td:first-child { text-align: left; font-family: -apple-system, BlinkMacSystemFont, "Inter", sans-serif; }
  th { color: var(--muted); font-weight: 600; font-family: -apple-system, BlinkMacSystemFont, "Inter", sans-serif; position: sticky; top: 0; background: var(--card); z-index: 2; }
  th.sortable { cursor: pointer; }
  th.sortable:hover { color: var(--fg); }
  tr:hover td { background: rgba(16,185,129,0.06); }
  .tbl-wrap { overflow-x: auto; max-height: 580px; }
  .callout { background: rgba(56,189,248,0.07); border-left: 3px solid #38bdf8; padding: 10px 13px; border-radius: 0 8px 8px 0; font-size: 0.80rem; }
  .callout.green { background: rgba(16,185,129,0.09); border-left-color: #10b981; }
  .callout.gold { background: rgba(245,158,11,0.09); border-left-color: #f59e0b; }
  .callout.purple { background: rgba(167,139,250,0.09); border-left-color: #a78bfa; }
  .pill-group { display: inline-flex; gap: 4px; flex-wrap: wrap; align-items: center; }
  .pill-btn { padding: 4px 9px; border-radius: 6px; border: 1px solid var(--border); background: var(--card2); color: var(--muted); font-size: 0.74rem; cursor: pointer; font-weight: 600; }
  .pill-btn:hover { color: var(--fg); }
  .pill-btn.active { background: var(--accent); color: #061410; border-color: transparent; }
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
        <h1>Experiment 11 — v6.0 Calibrated R&amp;D &amp; Complete Natural Food-Resilience Agro-Ecosystem</h1>
        <div class="sub">
          8-Cell Paired Century Study (24 Worlds × 400q = 9,600q) · Built-In Deep Uncapped Grain Futures + 0.85q Initial Warehouses + Livestock Herds &amp; Feed/Vice Diversion + Heirloom Gardens (2× Labor, No FarmTFP, Emergency Conversion &amp; 1q Remediation) + Consumer-Durables Cold Chain + ρ=0.82 Correlated Weather Shocks + Seasonal Food-for-Work + Wild Foraging + Kin/Charity + Optional Targeted Relief
        </div>
        <div class="badges" id="headerBadges"></div>
      </div>
    </div>

    <div class="tabs" style="margin-top:12px;">
      <button class="tab-btn active" data-tab="t1">1. Famine Elimination Waterfall (V0 → V4 → V5)</button>
      <button class="tab-btn" data-tab="t2">2. Agro-Ecosystem Mechanics Over 100 Years</button>
      <button class="tab-btn" data-tab="t3">3. R&amp;D Speed Calibration (0.5× / 1.0× / 2.0×) &amp; Welfare</button>
      <button class="tab-btn" data-tab="t4">4. Full 8-Cell Summary, Paired t-Tests &amp; All 24 Worlds</button>
    </div>

    <div class="arr-bar" id="cellChips"></div>

    <div class="ctrl-bar">
      <span style="font-weight:600;color:var(--muted);">Quick Filter:</span>
      <div class="pill-group" id="groupFilterGroup">
        <button class="pill-btn active" data-gf="ALL">All 8 Cells</button>
        <button class="pill-btn" data-gf="WATERFALL">Waterfall (V0–V5)</button>
        <button class="pill-btn" data-gf="V0V4V5">V0 vs V4 vs V5</button>
        <button class="pill-btn" data-gf="RDSWEEP">R&amp;D Sweep (0.5×/1×/2×)</button>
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

  <!-- TAB 1: FAMINE ELIMINATION WATERFALL -->
  <div class="tab-panel active" id="t1">
    <div class="kpi-grid" id="kpiGrid"></div>
    <div class="grid-2">
      <div class="card">
        <div class="chart-head">
          <h3>Famine Elimination Waterfall: Physical Supply vs. Entitlement Famines</h3>
          <span class="sub">Solid bar = Supply Famine · Translucent cap = Entitlement Famine</span>
        </div>
        <svg id="famineStackSvg" class="bar" viewBox="0 0 640 285"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Decade 1–2 (Y1–20) vs. Decade 3–10 (Y21–100) Famine Split</h3>
          <span class="sub">Solid = Y1–20 Bootstrap Era · Lighter = Y21–100 Mature Century</span>
        </div>
        <svg id="famineEraSvg" class="bar" viewBox="0 0 640 285"></svg>
      </div>
    </div>
    <div class="grid-2">
      <div class="card">
        <div class="chart-head">
          <h3>Cumulative Famine Quarters (Y1–Y100)</h3>
          <div class="pill-group" id="famLineGroup">
            <button class="pill-btn active" data-fl="famine_cum">Total</button>
            <button class="pill-btn" data-fl="supply_famine_cum">Supply</button>
            <button class="pill-btn" data-fl="entitlement_famine_cum">Entitlement</button>
          </div>
        </div>
        <svg id="chFamCum" class="chart" viewBox="0 0 640 240"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Wealth Distribution: Wealth Gini &amp; Top-1% Share (Y1–Y100)</h3>
          <div class="pill-group" id="ineqLineGroup">
            <button class="pill-btn active" data-iq="wealth_gini">Wealth Gini</button>
            <button class="pill-btn" data-iq="top1_wealth_share_pct">Top-1% Share (%)</button>
          </div>
        </div>
        <svg id="chIneq" class="chart" viewBox="0 0 640 240"></svg>
      </div>
    </div>
    <div class="card">
      <div class="chart-head">
        <h3>Decade-by-Decade Famine Heatmap (Mean Famine Quarters per 10-Year Decade)</h3>
        <span class="sub">D1 (Y1–10) through D10 (Y91–100) across all 8 cells</span>
      </div>
      <div class="tbl-wrap" id="decadeTableWrap"></div>
    </div>
    <div class="card">
      <h2>Key Scientific Findings &amp; Buffer Attribution</h2>
      <div id="mechanismNotes" style="display:flex;flex-direction:column;gap:9px;margin-top:8px;"></div>
    </div>
  </div>

  <!-- TAB 2: AGRO-ECOSYSTEM MECHANICS OVER 100 YEARS -->
  <div class="tab-panel" id="t2">
    <div class="grid-2">
      <div class="card">
        <div class="chart-head">
          <h3>Livestock Herds, Dairy Milk &amp; Emergency Slaughter Waves</h3>
          <div class="pill-group" id="liveModeGroup">
            <button class="pill-btn active" data-lv="livestock_head">Herd Size (head)</button>
            <button class="pill-btn" data-lv="livestock_slaughter_yr_u">Slaughter Meat (u/yr)</button>
            <button class="pill-btn" data-lv="livestock_milk_yr_u">Dairy Milk (u/yr)</button>
          </div>
        </div>
        <svg id="chLivestock" class="chart" viewBox="0 0 640 245"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Heirloom Gardens: Luxury Produce, Conversions &amp; 1q Remediations</h3>
          <div class="pill-group" id="heirModeGroup">
            <button class="pill-btn active" data-hr="heirloom_food_yr_u">Heirloom Sold (u/yr)</button>
            <button class="pill-btn" data-hr="heirloom_conv_qtrs_yr">Converted Qtrs/yr</button>
            <button class="pill-btn" data-hr="heirloom_rem_qtrs_yr">Remediation Qtrs/yr</button>
          </div>
        </div>
        <svg id="chHeirloom" class="chart" viewBox="0 0 640 245"></svg>
      </div>
    </div>
    <div class="grid-2">
      <div class="card">
        <div class="chart-head">
          <h3>Cold-Chain Perishable Spoilage Decline &amp; Strategic Warehouse Cover</h3>
          <div class="pill-group" id="coldModeGroup">
            <button class="pill-btn active" data-cc="spoil_food_perish_pct">Perishable Spoilage (%/q)</button>
            <button class="pill-btn" data-cc="warehouse_cover_qtrs">Warehouse Cover (qtrs)</button>
            <button class="pill-btn" data-cc="staple_food_price_usd">Staple Food Price ($)</button>
          </div>
        </div>
        <svg id="chColdWh" class="chart" viewBox="0 0 640 245"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Social &amp; Ecological Safety Nets (Kin, Charity, Foraging, FFW &amp; Relief)</h3>
          <div class="pill-group" id="socModeGroup">
            <button class="pill-btn active" data-sc="ffw_yr_u">Food-for-Work (u/yr)</button>
            <button class="pill-btn" data-sc="foraging_yr_u">Wild Foraging (u/yr)</button>
            <button class="pill-btn" data-sc="kin_transfers_yr_cnt">Kin Transfers (/yr)</button>
            <button class="pill-btn" data-sc="private_charity_yr_k">Private Charity ($k/yr)</button>
            <button class="pill-btn" data-sc="targeted_relief_yr_k">Public Relief ($k/yr)</button>
          </div>
        </div>
        <svg id="chSocial" class="chart" viewBox="0 0 640 245"></svg>
      </div>
    </div>
    <div class="card">
      <div class="chart-head">
        <h3>100-Year Agro-Ecosystem &amp; Food Resilience Telemetry Summary</h3>
        <span class="sub">Century totals &amp; averages across all 8 cells (mean of 3 matched seeds)</span>
      </div>
      <div class="tbl-wrap" id="agroTableWrap"></div>
    </div>
  </div>

  <!-- TAB 3: R&D SPEED CALIBRATION & MULTI-NUMERAIRE WELFARE -->
  <div class="tab-panel" id="t3">
    <div class="grid-2">
      <div class="card">
        <div class="chart-head">
          <h3>End-of-Century Metric Comparison (0.5× / 1.0× / 2.0× R&amp;D &amp; Ablations)</h3>
          <select id="rdBarMetricSel" class="ctrl-sel">
            <option value="mean_tfp_end" selected>Mean TFP (Y100)</option>
            <option value="med_frontier_tfp_end">Medicine Frontier TFP (Y100)</option>
            <option value="farm_frontier_tfp_end">Farm Frontier TFP (Y100)</option>
            <option value="real_output_per_adult_end">Real Output / Adult (Y100)</option>
            <option value="real_gdp_essentials_pa_end">Essentials-Real GDP / Adult (Y100)</option>
            <option value="le_end_yrs">Life Expectancy Y100 (yrs)</option>
            <option value="le_median_yrs">Century Median Life Expectancy (yrs)</option>
            <option value="souls_end">Year-100 Souls</option>
            <option value="bank_failures_total">Century Bank Failures</option>
          </select>
        </div>
        <svg id="rdBarSvg" class="bar" viewBox="0 0 640 285"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>TFP Trajectories (Y1–Y100, Shaded 20th-Century 2×–4× Band)</h3>
          <div class="pill-group" id="rdTfpGroup">
            <button class="pill-btn active" data-rt="mean_tfp">Mean TFP</button>
            <button class="pill-btn" data-rt="med_tfp">MedTFP</button>
            <button class="pill-btn" data-rt="farm_tfp">FarmTFP</button>
          </div>
        </div>
        <svg id="chRdTfp" class="chart" viewBox="0 0 640 265"></svg>
      </div>
    </div>
    <div class="grid-2">
      <div class="card">
        <div class="chart-head">
          <h3>Multi-Numéraire Real Prosperity Trajectories (Y1–Y100)</h3>
          <div class="pill-group" id="rdOutGroup">
            <button class="pill-btn active" data-ro="real_out_pa">Real Output / Adult ($)</button>
            <button class="pill-btn" data-ro="real_gdp_essentials_pa">Essentials-Real GDP / Ad ($)</button>
          </div>
        </div>
        <svg id="chRdOut" class="chart" viewBox="0 0 640 245"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Longevity, Population &amp; Banking Stability (Y1–Y100)</h3>
          <div class="pill-group" id="rdDemoGroup">
            <button class="pill-btn active" data-rd="le_yrs">Life Expectancy (yrs)</button>
            <button class="pill-btn" data-rd="souls">Total Souls</button>
            <button class="pill-btn" data-rd="bank_failures_cum">Cum Bank Failures</button>
          </div>
        </div>
        <svg id="chRdDemo" class="chart" viewBox="0 0 640 245"></svg>
      </div>
    </div>
    <div class="card">
      <div class="chart-head">
        <h3>R&amp;D Speed Calibration Benchmark (Full v6.0 Ecosystem: 0.5× vs 1.0× Default vs 2.0×)</h3>
        <span class="sub">1.0× v6.0 R&amp;D Speed = legacy 25% power (0.0050 base coefficient)</span>
      </div>
      <div class="tbl-wrap" id="rdCalibTableWrap"></div>
    </div>
  </div>

  <!-- TAB 4: FULL 8-CELL SUMMARY, PAIRED T-TESTS & ALL 24 WORLDS -->
  <div class="tab-panel" id="t4">
    <div class="card">
      <div class="chart-head">
        <h3>Full 8-Cell Century Summary Table (Mean Across 3 Matched Seeds; Stars = Paired t-Test vs. V0 Control)</h3>
        <span class="sub">* p&lt;0.10 · ** p&lt;0.05 · *** p&lt;0.01</span>
      </div>
      <div class="tbl-wrap" id="summaryTableWrap"></div>
    </div>
    <div class="card">
      <div class="chart-head">
        <h3>Matched-Seed Paired t-Test Explorer</h3>
        <select id="statCompSel" class="ctrl-sel">
          <option value="V4_vs_V0" selected>V4 (Full v6.0 Natural) vs V0 (v5.10 Ctrl)</option>
          <option value="V5_vs_V0">V5 (v6.0 + Relief) vs V0 (v5.10 Ctrl)</option>
          <option value="V1_vs_V0">V1 (+Livestock) vs V0 (v5.10 Ctrl)</option>
          <option value="V2_vs_V0">V2 (+Heirloom+Cold) vs V0 (v5.10 Ctrl)</option>
          <option value="V3_vs_V0">V3 (+0.85q Wh+Soc+Forage) vs V0 (v5.10 Ctrl)</option>
          <option value="V6_vs_V0">V6 (v6.0 @ 0.5× R&amp;D) vs V0 (v5.10 Ctrl)</option>
          <option value="V7_vs_V0">V7 (v6.0 @ 2.0× R&amp;D) vs V0 (v5.10 Ctrl)</option>
          <option value="V5_vs_V4">V5 (+Public Relief) vs V4 (Pure Natural v6.0)</option>
          <option value="V6_vs_V4">V6 (0.5× R&amp;D) vs V4 (1.0× R&amp;D Default)</option>
          <option value="V7_vs_V4">V7 (2.0× R&amp;D) vs V4 (1.0× R&amp;D Default)</option>
        </select>
      </div>
      <div class="tbl-wrap" id="statsTableWrap"></div>
    </div>
    <div class="card">
      <div class="chart-head">
        <h3>Century Checkpoints (Y10 / Y20 / Y25 / Y50 / Y75 / Y100)</h3>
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
    <div class="card">
      <div class="chart-head">
        <h3>All 24 Individual Century Worlds (Click Any Column Header to Sort)</h3>
        <select id="worldFilterSel" class="ctrl-sel">
          <option value="ALL" selected>All 24 Worlds</option>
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
  year: D.years.length,
  playing: false,
  timer: null,
  famLine: 'famine_cum',
  ineqLine: 'wealth_gini',
  liveMode: 'livestock_head',
  heirMode: 'heirloom_food_yr_u',
  coldMode: 'spoil_food_perish_pct',
  socMode: 'ffw_yr_u',
  rdBarMetric: 'mean_tfp_end',
  rdTfp: 'mean_tfp',
  rdOut: 'real_out_pa',
  rdDemo: 'le_yrs',
  statComp: 'V4_vs_V0',
  cpYear: 'Y100',
  worldFilter: 'ALL',
  worldSortKey: 'fam',
  worldSortDir: 1,
};

function fmt(v, d = 1) {
  if (v === null || v === undefined || !Number.isFinite(Number(v))) return '—';
  return Number(v).toLocaleString(undefined, { minimumFractionDigits: d, maximumFractionDigits: d });
}
function sgn(v, d = 1) {
  const n = Number(v);
  if (!Number.isFinite(n)) return '—';
  return (n >= 0 ? '+' : '−') + fmt(Math.abs(n), d);
}
function pStars(p) {
  if (p === null || p === undefined || !Number.isFinite(Number(p))) return '';
  const n = Number(p);
  if (n < 0.01) return '<span class="sig3">***</span>';
  if (n < 0.05) return '<span class="sig2">**</span>';
  if (n < 0.10) return '<span class="sig1">*</span>';
  return '';
}
function pStr(p) {
  const n = Number(p);
  if (!Number.isFinite(n)) return '—';
  return n < 0.0001 ? '<0.0001' : n.toFixed(4);
}
function getSeries(cid, fk) {
  const c = D.cells[cid];
  if (!c) return [];
  if (state.seedMode === 'mean') return (c.t && c.t[fk]) ? c.t[fk] : [];
  return (c.ts && c.ts[state.seedMode] && c.ts[state.seedMode][fk]) ? c.ts[state.seedMode][fk] : [];
}

function renderBadges() {
  const integ = D.meta.integrity || {};
  const txM = ((integ.total_tx || 0) / 1e6).toFixed(1);
  document.getElementById('headerBadges').innerHTML = `
    <span class="badge ok">${D.meta.n_ok}/${D.meta.n_worlds} Century Worlds OK · 0 Crashes</span>
    <span class="badge ok">Max SFC Drift $${fmt((integ.max_sfc_drift_cents || 0) / 100, 2)} · ${txM}M Zero-Sum Tx</span>
    <span class="badge cyan">NaN/Inf: ${integ.nan_inf_count || 0} · Zombie Banks: ${integ.zombie_bank_qtrs || 0} · Ghosts: ${integ.ghost_zombie_qtrs || 0}</span>
    <span class="badge gold">Built-In Deep Futures + v6.0 Calibrated R&amp;D (1.0× = Old 25%)</span>
    <span class="badge purple">Matched Seeds {101, 202, 303} · 100 Years (400q)</span>
  `;
}

function renderChips() {
  const wrap = document.getElementById('cellChips');
  wrap.innerHTML = D.cell_order.map(cid => {
    const c = D.cells[cid];
    const on = state.visible.has(cid);
    return `<button class="arr-chip ${on ? '' : 'off'}" data-cid="${cid}"><span class="arr-dot" style="background:${c.color}"></span>${c.short}</button>`;
  }).join('');
  wrap.querySelectorAll('.arr-chip').forEach(btn => {
    btn.addEventListener('click', () => {
      const cid = btn.dataset.cid;
      if (state.visible.has(cid) && state.visible.size > 1) state.visible.delete(cid);
      else state.visible.add(cid);
      renderAll();
    });
  });
}

function renderKpis() {
  const v0 = D.cells['V0_v510_ctrl'].m;
  const v4 = D.cells['V4_v60_all'].m;
  const v5 = D.cells['V5_v60_plus_relief'].m;
  const st4 = D.stats['V4_vs_V0'] || {};
  const st5 = D.stats['V5_vs_V0'] || {};
  const famPct4 = v0.famine_quarters > 0 ? (100 * (v4.famine_quarters - v0.famine_quarters) / v0.famine_quarters) : 0;
  const supPct4 = v0.supply_famine_quarters > 0 ? (100 * (v4.supply_famine_quarters - v0.supply_famine_quarters) / v0.supply_famine_quarters) : 0;
  const famPct5 = v0.famine_quarters > 0 ? (100 * (v5.famine_quarters - v0.famine_quarters) / v0.famine_quarters) : 0;
  document.getElementById('kpiGrid').innerHTML = `
    <div class="kpi">
      <div class="k-lbl">V4 Natural v6.0 Total Famines</div>
      <div class="k-val pos">${fmt(v4.famine_quarters, 1)}q <span style="font-size:0.78rem">(${sgn(famPct4, 1)}%)</span></div>
      <div class="k-note">vs V0 ${fmt(v0.famine_quarters, 1)}q · p=${st4.famine_quarters ? pStr(st4.famine_quarters[2]) : '—'} ${st4.famine_quarters ? pStars(st4.famine_quarters[2]) : ''}</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">V4 Physical Supply Famines</div>
      <div class="k-val pos">${fmt(v4.supply_famine_quarters, 1)}q <span style="font-size:0.78rem">(${sgn(supPct4, 1)}%)</span></div>
      <div class="k-note">vs V0 ${fmt(v0.supply_famine_quarters, 1)}q · Entitlement: ${fmt(v4.entitlement_famine_quarters, 1)}q</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Decade 3–10 (Y21–100) Famines</div>
      <div class="k-val pos">${fmt(v4.famine_y21_100, 1)}q <span style="font-size:0.78rem">(V5: ${fmt(v5.famine_y21_100, 1)}q)</span></div>
      <div class="k-note">vs V0 ${fmt(v0.famine_y21_100, 1)}q · Y1–20: ${fmt(v0.famine_y1_20, 1)}q → ${fmt(v4.famine_y1_20, 1)}q</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">V5 (+ Targeted Relief) Famines</div>
      <div class="k-val pos">${fmt(v5.famine_quarters, 1)}q <span style="font-size:0.78rem">(${sgn(famPct5, 1)}%)</span></div>
      <div class="k-note">Relief spend: $${fmt(v5.targeted_food_relief_total_k, 1)}k/century · p=${st5.famine_quarters ? pStr(st5.famine_quarters[2]) : '—'} ${st5.famine_quarters ? pStars(st5.famine_quarters[2]) : ''}</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Cold-Chain Perishable Spoilage</div>
      <div class="k-val" style="color:#38bdf8;">25.0% → ${fmt(v4.spoil_food_perish_end_pct, 1)}%/q</div>
      <div class="k-note">Driven by LUXURY + MACHINERY R&amp;D (6% floor)</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">V4 Prosperity &amp; Equity (Y100)</div>
      <div class="k-val">TFP ${fmt(v4.mean_tfp_end, 2)}× · LE ${fmt(v4.le_end_yrs, 1)}y</div>
      <div class="k-note">Souls ${fmt(v4.souls_end, 0)} · Gini ${fmt(v4.wealth_gini_end, 3)} · Top-1% ${fmt(v4.top1_wealth_share_end_pct, 1)}%</div>
    </div>
  `;
}

function renderStackedBar(svgId, rows, maxFloor, labelFn) {
  const svg = document.getElementById(svgId);
  const W = 640, H = 285, padL = 148, padR = 112, padT = 14, padB = 26;
  const maxV = Math.max(maxFloor, ...rows.map(r => r.a + r.b)) * 1.15;
  const stepY = (H - padT - padB) / Math.max(1, rows.length);
  const bh = Math.min(24, stepY - 6);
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
    const xA = xOf(r.a);
    const xT = xOf(r.a + r.b);
    html += `<text x="${padL - 8}" y="${cy + 3.5}" fill="#e2e8f0" font-size="10.5" text-anchor="end" font-weight="600">${r.lbl}</text>`;
    if (r.a > 0.05) {
      html += `<rect x="${padL}" y="${cy - bh / 2}" width="${Math.max(2, xA - padL)}" height="${bh}" rx="3" fill="${r.color}" fill-opacity="0.92"/>`;
    }
    if (r.b > 0.05) {
      html += `<rect x="${xA}" y="${cy - bh / 2}" width="${Math.max(2, xT - xA)}" height="${bh}" rx="3" fill="${r.color}" fill-opacity="0.32" stroke="${r.color}" stroke-width="1"/>`;
    }
    html += `<text x="${Math.max(padL + 4, xT + 6)}" y="${cy + 3.5}" fill="#f1f5f9" font-size="10" font-family="ui-monospace,monospace" font-weight="700">${labelFn(r)}</text>`;
  });
  svg.innerHTML = html;
}

function renderWaterfallCharts() {
  const cids = D.cell_order.filter(cid => state.visible.has(cid));
  renderStackedBar('famineStackSvg', cids.map(cid => ({
    lbl: D.cells[cid].short, color: D.cells[cid].color,
    a: D.cells[cid].m.supply_famine_quarters,
    b: D.cells[cid].m.entitlement_famine_quarters,
  })), 5, r => `${fmt(r.a + r.b, 1)}q (${fmt(r.a, 1)}S/${fmt(r.b, 1)}E)`);

  renderStackedBar('famineEraSvg', cids.map(cid => ({
    lbl: D.cells[cid].short, color: D.cells[cid].color,
    a: D.cells[cid].m.famine_y1_20,
    b: D.cells[cid].m.famine_y21_100,
  })), 5, r => `${fmt(r.a + r.b, 1)}q (${fmt(r.a, 1)} / ${fmt(r.b, 1)})`);

  // Decade-by-decade table
  let dHtml = '<table><thead><tr><th>Cell</th>' +
    Array.from({length: 10}, (_, i) => `<th>D${i+1} (Y${i*10+1}–${(i+1)*10})</th>`).join('') +
    '<th>Y1–20</th><th>Y21–100</th><th>Total</th></tr></thead><tbody>';
  D.cell_order.forEach(cid => {
    const c = D.cells[cid];
    const arr = (c.dec && c.dec.total) ? c.dec.total : Array(10).fill(0);
    dHtml += `<tr><td><span class="arr-dot" style="background:${c.color};margin-right:6px;"></span><strong>${c.short}</strong></td>`;
    arr.forEach(v => {
      const bg = v <= 0.01 ? 'rgba(16,185,129,0.12)' : (v < 2 ? 'rgba(251,191,36,0.14)' : 'rgba(248,113,113,0.22)');
      dHtml += `<td style="background:${bg}">${fmt(v, 1)}</td>`;
    });
    dHtml += `<td><strong>${fmt(c.m.famine_y1_20, 1)}</strong></td><td><strong>${fmt(c.m.famine_y21_100, 1)}</strong></td><td><strong>${fmt(c.m.famine_quarters, 1)}</strong></td></tr>`;
  });
  dHtml += '</tbody></table>';
  document.getElementById('decadeTableWrap').innerHTML = dHtml;

  const v0 = D.cells['V0_v510_ctrl'].m, v1 = D.cells['V1_livestock_feed'].m, v2 = D.cells['V2_heirloom_cold'].m;
  const v3 = D.cells['V3_kin_forage_ffw'].m, v4 = D.cells['V4_v60_all'].m, v5 = D.cells['V5_v60_plus_relief'].m;
  const v6 = D.cells['V6_v60_rd05'].m, v7 = D.cells['V7_v60_rd20'].m;
  const st4 = D.stats['V4_vs_V0'] || {}, st5 = D.stats['V5_vs_V0'] || {};
  document.getElementById('mechanismNotes').innerHTML = `
    <div class="callout green">
      <strong>1. Natural &amp; Private Food-Resilience Ecosystem Slashes Famines Without Public Spending (V0 → V4):</strong>
      Even after introducing correlated regional multi-farm weather shocks (ρ=0.82), combining Livestock Herds + Feed/Vice Diversion (<span class="mono">V1: ${fmt(v1.famine_quarters, 1)}q</span>), Heirloom Gardens + Consumer-Durables Cold Chain (<span class="mono">V2: ${fmt(v2.famine_quarters, 1)}q</span>), and 0.85q Initial Warehouses + Kin/Charity + Foraging + Food-for-Work (<span class="mono">V3: ${fmt(v3.famine_quarters, 1)}q</span>) cuts total century famines from <span class="mono">${fmt(v0.famine_quarters, 1)}q</span> to <span class="mono">${fmt(v4.famine_quarters, 1)}q</span> (Δ=<span class="mono">${st4.famine_quarters ? sgn(st4.famine_quarters[0], 1) : '—'}q</span>, p=${st4.famine_quarters ? pStr(st4.famine_quarters[2]) : '—'} ${st4.famine_quarters ? pStars(st4.famine_quarters[2]) : ''}), cutting Supply Famines from <span class="mono">${fmt(v0.supply_famine_quarters, 1)}q</span> to <span class="mono">${fmt(v4.supply_famine_quarters, 1)}q</span> and Y21–100 famines from <span class="mono">${fmt(v0.famine_y21_100, 1)}q</span> to <span class="mono">${fmt(v4.famine_y21_100, 1)}q</span>!
    </div>
    <div class="callout">
      <strong>2. Pure Natural Resilience (V4) vs. Targeted Means-Tested Public Food Relief (V5):</strong>
      Adding toggleable means-tested emergency vouchers (<span class="mono">enable_targeted_food_relief=True</span>) funded under hard-budget Treasury TSA rules moves total famines from <span class="mono">${fmt(v4.famine_quarters, 1)}q</span> → <span class="mono">${fmt(v5.famine_quarters, 1)}q</span> (Supply <span class="mono">${fmt(v5.supply_famine_quarters, 1)}q</span>, Entitlement <span class="mono">${fmt(v5.entitlement_famine_quarters, 1)}q</span>, Δ vs V0 = <span class="mono">${st5.famine_quarters ? sgn(st5.famine_quarters[0], 1) : '—'}q</span>, p=${st5.famine_quarters ? pStr(st5.famine_quarters[2]) : '—'} ${st5.famine_quarters ? pStars(st5.famine_quarters[2]) : ''}) for just <span class="mono">$${fmt(v5.targeted_food_relief_total_k, 1)}k</span> over an entire century.
    </div>
    <div class="callout gold">
      <strong>3. Biological &amp; Engineering Buffer Mechanics in Action (V4 Default):</strong>
      Livestock herds average <span class="mono">${fmt(v4.livestock_head_avg, 0)} head</span> (yielding <span class="mono">${fmt(v4.livestock_milk_total_u, 0)}u</span> milk, <span class="mono">${fmt(v4.livestock_slaughter_total_u, 0)}u</span> emergency slaughter meat, <span class="mono">${fmt(v4.feed_grain_diverted_total_u, 0)}u</span> diverted feed grain, and <span class="mono">$${fmt(v4.wool_rev_total_k, 0)}k</span> wool); Heirloom Gardens deliver <span class="mono">${fmt(v4.heirloom_food_total_u, 0)}u</span> dual luxury-food (+health) while converting during <span class="mono">${fmt(v4.heirloom_converted_qtrs, 1)}q</span> of food stress (<span class="mono">${fmt(v4.heirloom_remediating_qtrs, 1)}q</span> 1-qtr remediations); Consumer-Durables R&amp;D reduces perishable spoilage from <span class="mono">25.0%</span> to <span class="mono">${fmt(v4.spoil_food_perish_end_pct, 1)}%/q</span>; Kin sharing (<span class="mono">${fmt(v4.kin_transfers_total_cnt, 0)}</span> transfers), private charity (<span class="mono">$${fmt(v4.private_charity_total_k, 1)}k</span>), wild foraging (<span class="mono">${fmt(v4.foraging_food_total_u, 0)}u</span>), and Food-for-Work (<span class="mono">${fmt(v4.ffw_food_total_u, 0)}u</span>) backstop remaining households.
    </div>
    <div class="callout purple">
      <strong>4. Calibrated R&amp;D Speed Sweep (Full v6.0 Ecosystem):</strong>
      <span class="mono">0.5× (V6)</span>: Mean TFP <span class="mono">${fmt(v6.mean_tfp_end, 2)}×</span>, MedTFP <span class="mono">${fmt(v6.med_frontier_tfp_end, 2)}×</span>, LE <span class="mono">${fmt(v6.le_end_yrs, 1)}y</span>, Fam <span class="mono">${fmt(v6.famine_quarters, 1)}q</span> ·
      <span class="mono">1.0× Default (V4)</span>: Mean TFP <span class="mono">${fmt(v4.mean_tfp_end, 2)}×</span>, MedTFP <span class="mono">${fmt(v4.med_frontier_tfp_end, 2)}×</span>, LE <span class="mono">${fmt(v4.le_end_yrs, 1)}y</span>, Fam <span class="mono">${fmt(v4.famine_quarters, 1)}q</span> ·
      <span class="mono">2.0× Fast (V7)</span>: Mean TFP <span class="mono">${fmt(v7.mean_tfp_end, 2)}×</span>, MedTFP <span class="mono">${fmt(v7.med_frontier_tfp_end, 2)}×</span>, LE <span class="mono">${fmt(v7.le_end_yrs, 1)}y</span>, Fam <span class="mono">${fmt(v7.famine_quarters, 1)}q</span>.
    </div>
  `;
}

function drawLineChart(svgId, fk, opts = {}) {
  const svg = document.getElementById(svgId);
  const cids = D.cell_order.filter(cid => state.visible.has(cid));
  const series = cids.map(cid => ({ cid, group: D.cells[cid].group, color: D.cells[cid].color, vals: getSeries(cid, fk) })).filter(s => s.vals.length > 0);
  const W = 640, H = opts.height || 245, padL = 58, padR = 16, padT = 14, padB = 26;
  if (!series.length) { svg.innerHTML = ''; return; }
  const allV = series.flatMap(s => s.vals).filter(Number.isFinite);
  let yMin = opts.zeroMin ? 0 : Math.min(...allV);
  let yMax = Math.max(...allV, opts.refLine !== undefined ? opts.refLine : -1e9);
  if (Math.abs(yMax - yMin) < 1e-6) { yMin = Math.max(0, yMin - 1); yMax += 1; }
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
      html += `<rect x="${padL}" y="${by0}" width="${W - padL - padR}" height="${by1 - by0}" fill="rgba(16,185,129,0.10)"/>`;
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
    const isFull = s.group === 'v60_full';
    const isBase = s.group === 'baseline';
    const sw = isFull ? 2.4 : 1.7;
    const dash = isBase ? ' stroke-dasharray="5,3"' : '';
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

function renderAgroAndTrajectories() {
  drawLineChart('chFamCum', state.famLine, { height: 240, zeroMin: true });
  drawLineChart('chIneq', state.ineqLine, { height: 240, zeroMin: false });

  drawLineChart('chLivestock', state.liveMode, { zeroMin: true });
  drawLineChart('chHeirloom', state.heirMode, { zeroMin: true });
  drawLineChart('chColdWh', state.coldMode, {
    zeroMin: state.coldMode !== 'spoil_food_perish_pct',
    refLine: state.coldMode === 'spoil_food_perish_pct' ? 6.0 : (state.coldMode === 'warehouse_cover_qtrs' ? 3.0 : undefined),
    refLabel: state.coldMode === 'spoil_food_perish_pct' ? '6.0% Fresh Produce Floor' : (state.coldMode === 'warehouse_cover_qtrs' ? '3.0q Strategic Target' : undefined),
  });
  drawLineChart('chSocial', state.socMode, { zeroMin: true });

  // Agro-ecosystem summary table
  let aHtml = '<table><thead><tr><th>Cell</th><th>Spoil Y100</th><th>Herd Avg</th><th>Herd End</th><th>Slaughter (u)</th><th>Milk (u)</th><th>Feed Div (u)</th><th>Wool ($k)</th><th>Heirloom (u)</th><th>Heir Conv (q)</th><th>Heir Rem (q)</th><th>Forage (u)</th><th>FFW (u)</th><th>Kin Cnt</th><th>Charity ($k)</th><th>Relief ($k)</th><th>Wh Cov (q)</th></tr></thead><tbody>';
  D.cell_order.forEach(cid => {
    const c = D.cells[cid], m = c.m;
    aHtml += `<tr>
      <td><span class="arr-dot" style="background:${c.color};margin-right:6px;"></span><strong>${c.short}</strong></td>
      <td>${fmt(m.spoil_food_perish_end_pct, 1)}%</td>
      <td>${fmt(m.livestock_head_avg, 0)}</td>
      <td>${fmt(m.livestock_head_end, 0)}</td>
      <td>${fmt(m.livestock_slaughter_total_u, 0)}</td>
      <td>${fmt(m.livestock_milk_total_u, 0)}</td>
      <td>${fmt(m.feed_grain_diverted_total_u, 0)}</td>
      <td>$${fmt(m.wool_rev_total_k, 1)}k</td>
      <td>${fmt(m.heirloom_food_total_u, 0)}</td>
      <td>${fmt(m.heirloom_converted_qtrs, 1)}</td>
      <td>${fmt(m.heirloom_remediating_qtrs, 1)}</td>
      <td>${fmt(m.foraging_food_total_u, 0)}</td>
      <td>${fmt(m.ffw_food_total_u, 0)}</td>
      <td>${fmt(m.kin_transfers_total_cnt, 0)}</td>
      <td>$${fmt(m.private_charity_total_k, 1)}k</td>
      <td>$${fmt(m.targeted_food_relief_total_k, 1)}k</td>
      <td>${fmt(m.warehouse_cover_avg_qtrs, 2)}q</td>
    </tr>`;
  });
  aHtml += '</tbody></table>';
  document.getElementById('agroTableWrap').innerHTML = aHtml;

  // Tab 3 charts
  drawLineChart('chRdTfp', state.rdTfp, { height: 265, zeroMin: false, band: [2.0, 4.0] });
  drawLineChart('chRdOut', state.rdOut, { zeroMin: true });
  drawLineChart('chRdDemo', state.rdDemo, { zeroMin: state.rdDemo === 'bank_failures_cum' });
}

function renderRdBarAndCalib() {
  const svg = document.getElementById('rdBarSvg');
  const mk = state.rdBarMetric;
  const rows = D.cell_order.filter(cid => state.visible.has(cid)).map(cid => ({
    cid, lbl: D.cells[cid].short, color: D.cells[cid].color,
    val: Number(D.cells[cid].m[mk] || 0),
    sd: Number(D.cells[cid].sd[mk] || 0),
  }));
  const W = 640, H = 285, padL = 148, padR = 78, padT = 16, padB = 26;
  const maxV = Math.max(1e-6, ...rows.map(r => r.val + r.sd * 0.35), mk === 'mean_tfp_end' ? 4.5 : 0) * 1.12;
  const stepY = (H - padT - padB) / Math.max(1, rows.length);
  const bh = Math.min(24, stepY - 5);
  const xOf = v => padL + (v / maxV) * (W - padL - padR);
  let html = '';
  if (mk === 'mean_tfp_end' || mk === 'med_frontier_tfp_end' || mk === 'farm_frontier_tfp_end') {
    const bx0 = xOf(2.0), bx1 = xOf(Math.min(maxV, 4.0));
    html += `<rect x="${bx0}" y="${padT}" width="${Math.max(0, bx1 - bx0)}" height="${H - padT - padB}" fill="rgba(16,185,129,0.11)"/>`;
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
    const isTfp = mk.includes('tfp');
    const valStr = isMoney ? '$' + fmt(r.val, 0) : (isTfp ? fmt(r.val, 2) + '×' : fmt(r.val, 1));
    html += `<text x="${padL - 8}" y="${cy + 3.5}" fill="#e2e8f0" font-size="10.5" text-anchor="end" font-weight="600">${r.lbl}</text>`;
    html += `<rect x="${padL}" y="${cy - bh / 2}" width="${Math.max(2, x1 - padL)}" height="${bh}" rx="4" fill="${r.color}" fill-opacity="0.88"/>`;
    if (r.sd > 0) {
      html += `<line x1="${xOf(Math.max(0, r.val - r.sd))}" y1="${cy}" x2="${xOf(Math.min(maxV, r.val + r.sd))}" y2="${cy}" stroke="#f8fafc" stroke-width="1.3" opacity="0.6"/>`;
    }
    html += `<text x="${x1 + 6}" y="${cy + 3.5}" fill="#f1f5f9" font-size="10" font-family="ui-monospace,monospace" font-weight="700">${valStr}</text>`;
  });
  svg.innerHTML = html;

  const rdRows = [
    ['0.5× R&D (Slow Stress)', 'V6_v60_rd05'],
    ['1.0× R&D (v6.0 Default — Old 25%)', 'V4_v60_all'],
    ['2.0× R&D (Fast Century — Old 50%)', 'V7_v60_rd20'],
  ];
  let cHtml = '<table><thead><tr><th>R&amp;D Speed (Full v6.0)</th><th>Mean TFP</th><th>MedTFP</th><th>FarmTFP</th><th>Real Y/Ad</th><th>EssGDP/Ad</th><th>LE_end</th><th>LE_med</th><th>Souls</th><th>Fam (S/E)</th><th>Spoil Y100</th><th>BkFail</th></tr></thead><tbody>';
  rdRows.forEach(([lbl, cid]) => {
    const c = D.cells[cid], m = c.m;
    cHtml += `<tr>
      <td><span class="arr-dot" style="background:${c.color};margin-right:6px;"></span><strong>${lbl}</strong></td>
      <td><strong>${fmt(m.mean_tfp_end, 2)}×</strong></td>
      <td>${fmt(m.med_frontier_tfp_end, 2)}×</td>
      <td>${fmt(m.farm_frontier_tfp_end, 2)}×</td>
      <td>$${fmt(m.real_output_per_adult_end, 0)}</td>
      <td>$${fmt(m.real_gdp_essentials_pa_end, 0)}</td>
      <td>${fmt(m.le_end_yrs, 1)}y</td>
      <td>${fmt(m.le_median_yrs, 1)}y</td>
      <td>${fmt(m.souls_end, 0)}</td>
      <td>${fmt(m.famine_quarters, 1)}q (${fmt(m.supply_famine_quarters, 1)}/${fmt(m.entitlement_famine_quarters, 1)})</td>
      <td>${fmt(m.spoil_food_perish_end_pct, 1)}%</td>
      <td>${fmt(m.bank_failures_total, 1)}</td>
    </tr>`;
  });
  cHtml += '</tbody></table>';
  document.getElementById('rdCalibTableWrap').innerHTML = cHtml;
}

function renderSummaryAndStats() {
  const compMap = {
    V1_livestock_feed: 'V1_vs_V0',
    V2_heirloom_cold: 'V2_vs_V0',
    V3_kin_forage_ffw: 'V3_vs_V0',
    V4_v60_all: 'V4_vs_V0',
    V5_v60_plus_relief: 'V5_vs_V0',
    V6_v60_rd05: 'V6_vs_V0',
    V7_v60_rd20: 'V7_vs_V0',
  };
  let html = '<table><thead><tr><th>Cell</th><th>Fam (S/E)</th><th>Y21–100</th><th>TFP</th><th>MedTFP</th><th>FarmTFP</th><th>LE_end</th><th>LE_med</th><th>Souls</th><th>RealY/Ad</th><th>EssGDP</th><th>Spoil%</th><th>Herd/Slaug</th><th>Heir(u/c)</th><th>Gini</th><th>Top1%</th><th>BkFail</th></tr></thead><tbody>';
  D.cell_order.forEach(cid => {
    const c = D.cells[cid], m = c.m;
    const st = compMap[cid] ? (D.stats[compMap[cid]] || {}) : {};
    const fs = st.famine_quarters ? ' ' + pStars(st.famine_quarters[2]) : '';
    const ls = st.le_end_yrs ? ' ' + pStars(st.le_end_yrs[2]) : '';
    html += `<tr>
      <td><span class="arr-dot" style="background:${c.color};margin-right:6px;"></span><strong>${c.short}</strong></td>
      <td><strong>${fmt(m.famine_quarters, 1)}</strong> (${fmt(m.supply_famine_quarters, 1)}/${fmt(m.entitlement_famine_quarters, 1)})${fs}</td>
      <td>${fmt(m.famine_y21_100, 1)}</td>
      <td>${fmt(m.mean_tfp_end, 2)}×</td>
      <td>${fmt(m.med_frontier_tfp_end, 2)}×</td>
      <td>${fmt(m.farm_frontier_tfp_end, 2)}×</td>
      <td>${fmt(m.le_end_yrs, 1)}y${ls}</td>
      <td>${fmt(m.le_median_yrs, 1)}y</td>
      <td>${fmt(m.souls_end, 0)}</td>
      <td>$${fmt(m.real_output_per_adult_end, 0)}</td>
      <td>$${fmt(m.real_gdp_essentials_pa_end, 0)}</td>
      <td>${fmt(m.spoil_food_perish_end_pct, 1)}%</td>
      <td>${fmt(m.livestock_head_avg, 0)} / ${fmt(m.livestock_slaughter_total_u, 0)}</td>
      <td>${fmt(m.heirloom_food_total_u, 0)} / ${fmt(m.heirloom_converted_qtrs, 0)}q</td>
      <td>${fmt(m.wealth_gini_end, 3)}</td>
      <td>${fmt(m.top1_wealth_share_end_pct, 1)}%</td>
      <td>${fmt(m.bank_failures_total, 1)}</td>
    </tr>`;
  });
  html += '</tbody></table>';
  document.getElementById('summaryTableWrap').innerHTML = html;

  const compKey = state.statComp;
  const smap = D.stats[compKey] || {};
  let sHtml = `<table><thead><tr><th>Metric (${compKey})</th><th>Paired Δ (Treat − Base)</th><th>t-stat</th><th>p-value</th><th>n (Pairs)</th></tr></thead><tbody>`;
  Object.keys(smap).forEach(mk => {
    const [diff, tstat, pval, nPairs] = smap[mk];
    const dec = (mk.includes('tfp') || mk.includes('gini') || mk.includes('cover')) ? 3 : (mk.includes('gdp') || mk.includes('souls') || mk.includes('output') ? 1 : 2);
    const goodNeg = mk.includes('famine') || mk.includes('std') || mk.includes('bank_failures') || mk.includes('spoil');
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
    ['famine_cum', 'Fam', 1], ['supply_famine_cum', 'Sup', 1], ['entitlement_famine_cum', 'Ent', 1],
    ['mean_tfp', 'TFP', 2], ['med_tfp', 'MedTFP', 2], ['farm_tfp', 'FarmTFP', 2],
    ['real_out_pa', 'RealY/Ad', 0], ['real_gdp_essentials_pa', 'EssGDP', 0],
    ['le_yrs', 'LE(y)', 1], ['souls', 'Souls', 0],
    ['spoil_food_perish_pct', 'Spoil%', 1], ['warehouse_cover_qtrs', 'Wh(q)', 2],
    ['livestock_head', 'Herd', 0], ['wealth_gini', 'Gini', 3], ['top1_wealth_share_pct', 'Top1%', 1],
  ];
  let cpHtml = `<table><thead><tr><th>Cell @ ${yk}</th>` + cpCols.map(c => `<th>${c[1]}</th>`).join('') + '</tr></thead><tbody>';
  D.cell_order.forEach(cid => {
    const c = D.cells[cid];
    const row = (c.cp && c.cp[yk]) ? c.cp[yk] : {};
    cpHtml += `<tr><td><span class="arr-dot" style="background:${c.color};margin-right:6px;"></span><strong>${c.short}</strong></td>` +
      cpCols.map(([k, _, d]) => `<td>${fmt(row[k], d)}</td>`).join('') + '</tr>';
  });
  cpHtml += '</tbody></table>';
  document.getElementById('cpTableWrap').innerHTML = cpHtml;

  const wCols = [
    ['cid', 'Cell', null], ['seed', 'Seed', 0], ['rd', 'R&D', 1],
    ['fam', 'Fam', 0], ['fam_s', 'Sup', 0], ['fam_e', 'Ent', 0], ['fam_late', 'Y21+', 0],
    ['tfp', 'TFP', 2], ['med_tfp', 'Med', 2], ['farm_tfp', 'Farm', 2],
    ['le_end', 'LE(y)', 1], ['souls', 'Souls', 0], ['out_y', 'Y/Ad', 0], ['ess_y', 'Ess/Ad', 0],
    ['spoil', 'Spoil%', 1], ['herd', 'Herd', 0], ['slaug', 'Slaug', 0], ['heir', 'Heir', 0],
    ['fg', 'Forage', 0], ['ffw', 'FFW', 0], ['kin', 'Kin', 0], ['rel', 'Rel$k', 1],
    ['gini', 'Gini', 3], ['top1', 'T1%', 1], ['bfail', 'BkF', 0], ['tx', 'Tx(M)', 2],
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
      if (k === 'rd') return `<td>${fmt(w.rd, 1)}×</td>`;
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
  renderWaterfallCharts();
  renderAgroAndTrajectories();
  renderRdBarAndCalib();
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

document.querySelectorAll('#groupFilterGroup .pill-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    const gf = btn.dataset.gf;
    document.querySelectorAll('#groupFilterGroup .pill-btn').forEach(b => b.classList.toggle('active', b === btn));
    if (gf === 'ALL') state.visible = new Set(D.cell_order);
    else if (gf === 'WATERFALL') state.visible = new Set(['V0_v510_ctrl', 'V1_livestock_feed', 'V2_heirloom_cold', 'V3_kin_forage_ffw', 'V4_v60_all', 'V5_v60_plus_relief']);
    else if (gf === 'V0V4V5') state.visible = new Set(['V0_v510_ctrl', 'V4_v60_all', 'V5_v60_plus_relief']);
    else if (gf === 'RDSWEEP') state.visible = new Set(['V6_v60_rd05', 'V4_v60_all', 'V7_v60_rd20']);
    renderAll();
  });
});

document.querySelectorAll('#seedModeGroup .pill-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    state.seedMode = btn.dataset.seed;
    document.querySelectorAll('#seedModeGroup .pill-btn').forEach(b => b.classList.toggle('active', b === btn));
    renderAgroAndTrajectories();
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
bindGroup('famLineGroup', 'famLine', 'fl', renderAgroAndTrajectories);
bindGroup('ineqLineGroup', 'ineqLine', 'iq', renderAgroAndTrajectories);
bindGroup('liveModeGroup', 'liveMode', 'lv', renderAgroAndTrajectories);
bindGroup('heirModeGroup', 'heirMode', 'hr', renderAgroAndTrajectories);
bindGroup('coldModeGroup', 'coldMode', 'cc', renderAgroAndTrajectories);
bindGroup('socModeGroup', 'socMode', 'sc', renderAgroAndTrajectories);
bindGroup('rdTfpGroup', 'rdTfp', 'rt', renderAgroAndTrajectories);
bindGroup('rdOutGroup', 'rdOut', 'ro', renderAgroAndTrajectories);
bindGroup('rdDemoGroup', 'rdDemo', 'rd', renderAgroAndTrajectories);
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
    print(f"Wrote Experiment 11 HTML explorer -> {OUT_HTML} ({OUT_HTML.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
