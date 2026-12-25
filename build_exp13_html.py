"""
build_exp13_html.py
Generates the self-contained 4-tab interactive HTML explorer for Experiment 13
(Report #19: 21-World 100-Year Epistemic Visibility & Modern State Bureaucracies Study — v6.1)
from results/exp13_visibility_modern_state.json -> results/exp13_visibility_modern_state.html.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List


ROOT = Path(__file__).resolve().parent
IN_JSON = ROOT / "results" / "exp13_visibility_modern_state.json"
OUT_HTML = ROOT / "results" / "exp13_visibility_modern_state.html"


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
            "reg": c["monetary_regime"],
            "vis": bool(c["enable_realistic_visibility"]),
            "aud": bool(c["enable_bank_audits"]),
            "sts": bool(c["enable_mkt_stats_bureau"]),
            "m": c["mean"],
            "med": c["median"],
            "sd": c["std"],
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
            "block": w["block"],
            "seed": w["world_seed"],
            "tx": m["total_tx"],
            "drift": m["max_sfc_drift_cents"],
            "car_e": m["bank_car_report_rmse_avg_pp"],
            "w_e": m["wage_signal_err_avg_pct"],
            "r_e": m["roi_signal_err_avg_pp"],
            "aud_n": m["gov_auditors_avg_cnt"],
            "aud_k": m["gov_audit_payroll_cum_k"],
            "sts_n": m["gov_stats_avg_cnt"],
            "sts_k": m["gov_stats_payroll_cum_k"],
            "bur_pct": m["total_bureau_payroll_gdp_pct"],
            "pca": m["bank_pca_interventions_total"],
            "bfail": m["bank_failures_total"],
            "fdic": m["fdic_bailout_cum_k"],
            "bailin": m["bail_in_cum_k"],
            "banks": m["active_banks_end"],
            "hoard_pk": m["gold_hoard_peak_oz"],
            "run_pk": m["gold_run_peak_q_k"],
            "susp": m["gold_convertibility_suspended_qtrs"],
            "cov_min": m["gold_cover_min_pct"],
            "fam": m["famine_quarters"],
            "fam_y20": m["famine_y1_20"],
            "out_y": m["real_output_per_adult_end"],
            "ess_y": m["real_gdp_essentials_pa_end"],
            "tfp": m["mean_tfp_end"],
            "med_tfp": m["med_frontier_tfp_end"],
            "le_end": m["le_end_yrs"],
            "souls": m["souls_end"],
            "ubi": m["real_ubi_per_adult_avg"],
            "gini": m["wealth_gini_end"],
            "r_std": m["policy_rate_std_pct"],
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
<title>Experiment 13 — Epistemic Visibility &amp; Modern State Bureaucracies (v6.1)</title>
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
  .badge.rose { color: #fb7185; border-color: rgba(251,113,133,0.42); background: rgba(251,113,133,0.09); }
  .tabs { display: flex; flex-wrap: wrap; gap: 6px; border-bottom: 1px solid var(--border); padding-bottom: 10px; }
  .tab-btn { border: 1px solid var(--border); background: var(--card2); color: var(--muted); padding: 8px 14px; border-radius: 8px; font-size: 0.8rem; font-weight: 600; cursor: pointer; transition: all 0.12s; }
  .tab-btn:hover { color: var(--fg); border-color: rgba(56,189,248,0.5); }
  .tab-btn.active { background: var(--accent); color: #061420; border-color: transparent; }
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
  .kpi .k-val { font-size: 1.10rem; font-weight: 700; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; margin-top: 3px; }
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
  tr:hover td { background: rgba(56,189,248,0.06); }
  .tbl-wrap { overflow-x: auto; max-height: 580px; }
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
  .tab-panel { display: none; flex-direction: column; gap: 14px; }
  .tab-panel.active { display: flex; }
</style>
</head>
<body>
<div class="wrap">
  <div class="card">
    <div class="header-row">
      <div>
        <h1>Experiment 13 — Epistemic Visibility &amp; Modern State Bureaucracies (v6.1)</h1>
        <div class="sub">
          7-Cell Paired Century Study (21 Worlds × 400q = 8,400q) · 4q Lagged/Noisy Bank CAR + Live Stress Signals · Zero-Lag Local K=4 Wage/Vacancy/ROI Sampling · Optional Paid Standing Civil-Service Bank Audits (GOV_AUDIT + PCA) &amp; Stats Bureau (GOV_STATS) · Fiat NGDP 4% &amp; Gold 40% Hoarding-Run Stress Test
        </div>
        <div class="badges" id="headerBadges"></div>
      </div>
    </div>

    <div class="tabs" style="margin-top:12px;">
      <button class="tab-btn active" data-tab="t1">1. Omniscient vs. Realistic Visibility (E0 vs E1)</button>
      <button class="tab-btn" data-tab="t2">2. Modern State Cost-Benefit (E1 → E2 / E3 / E4)</button>
      <button class="tab-btn" data-tab="t3">3. Gold Standard Bank-Run Audit Stress Test (E5 vs E6)</button>
      <button class="tab-btn" data-tab="t4">4. Full 7-Cell Summary, Paired t-Tests &amp; All 21 Worlds</button>
    </div>

    <div class="arr-bar" id="cellChips"></div>

    <div class="ctrl-bar">
      <span style="font-weight:600;color:var(--muted);">Quick Filter:</span>
      <div class="pill-group" id="groupFilterGroup">
        <button class="pill-btn active" data-gf="ALL">All 7 Cells</button>
        <button class="pill-btn" data-gf="FIAT">Block A: Fiat NGDP 4% (E0–E4)</button>
        <button class="pill-btn" data-gf="VIS">Omniscient vs v6.1 (E0 vs E1)</button>
        <button class="pill-btn" data-gf="GOLD">Block B: Gold 40% (E5 vs E6)</button>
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

  <!-- TAB 1: OMNISCIENT VS REALISTIC VISIBILITY -->
  <div class="tab-panel active" id="t1">
    <div class="kpi-grid" id="t1KpiGrid"></div>
    <div class="grid-2">
      <div class="card">
        <div class="chart-head">
          <h3>Epistemic Signal Error Across All 7 Cells (100-Yr Mean)</h3>
          <span class="sub">Cyan = Bank CAR RMSE (pp) · Amber = Wage Error (%) · Purple = ROI Error (pp)</span>
        </div>
        <svg id="errBarsSvg" class="bar" viewBox="0 0 640 315"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Omniscient (E0) vs. Realistic Visibility (E1) &amp; Bureaus (Y1–Y100)</h3>
          <div class="pill-group" id="t1LineGroup">
            <button class="pill-btn active" data-l1="famine_cum">Cum Famines</button>
            <button class="pill-btn" data-l1="bank_failures_cum">Cum Bank Fails</button>
            <button class="pill-btn" data-l1="real_out_pa">Real Y/Ad</button>
            <button class="pill-btn" data-l1="real_gdp_essentials_pa">EssGDP/Ad</button>
            <button class="pill-btn" data-l1="mean_tfp">Mean TFP</button>
            <button class="pill-btn" data-l1="le_yrs">Period LE</button>
            <button class="pill-btn" data-l1="souls">Souls</button>
          </div>
        </div>
        <svg id="t1LineSvg" class="chart" viewBox="0 0 640 315"></svg>
      </div>
    </div>
    <div class="card">
      <div class="chart-head">
        <h3>Paired Visibility Comparison: v6.1 Realistic Visibility (E1) − Legacy Omniscient (E0)</h3>
        <span class="sub">Matched seeds {101, 202, 303} · * p&lt;0.10 · ** p&lt;0.05 · *** p&lt;0.01 (Paired t-Test, df=2)</span>
      </div>
      <div class="tbl-wrap" id="t1TableWrap"></div>
    </div>
    <div class="card" style="display:flex;flex-direction:column;gap:10px;" id="t1Notes"></div>
  </div>

  <!-- TAB 2: MODERN STATE COST-BENEFIT -->
  <div class="tab-panel" id="t2">
    <div class="kpi-grid" id="t2KpiGrid"></div>
    <div class="grid-2">
      <div class="card">
        <div class="chart-head">
          <h3>Bureaucracy Standing Payroll (% GDP) vs. Bank Failures &amp; PCA Saves</h3>
          <span class="sub">Block A Fiat NGDP 4% (E0–E4): Amber = Payroll % GDP · Red = Century Bank Fails · Green = PCA Active Bank-Qtrs</span>
        </div>
        <svg id="cbSvg" class="bar" viewBox="0 0 640 315"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>7-Cell Metric Ranking (Mean ± 1 SD)</h3>
          <select id="rankMetricSel" class="ctrl-sel">
            <option value="bank_failures_total" selected>Century Bank Failures</option>
            <option value="bank_car_report_rmse_avg_pp">Bank CAR Report RMSE (pp)</option>
            <option value="bank_pca_interventions_total">PCA Interventions (Bank-Qtrs)</option>
            <option value="total_bureau_payroll_gdp_pct">Total Bureau Payroll (% GDP)</option>
            <option value="total_bureau_payroll_cum_k">Total Bureau Payroll ($k / 100y)</option>
            <option value="fdic_bailout_cum_k">Cumulative FDIC Bailout ($k)</option>
            <option value="famine_quarters">Century Famine Quarters</option>
            <option value="wage_signal_err_avg_pct">Wage Signal Error (%)</option>
            <option value="roi_signal_err_avg_pp">ROI Signal Error (pp)</option>
            <option value="real_output_per_adult_end">Real Output / Adult (Y100 $)</option>
            <option value="real_gdp_essentials_pa_end">Essentials-Real GDP / Adult (Y100 $)</option>
            <option value="mean_tfp_end">Mean Economy TFP (Y100 ×)</option>
            <option value="med_frontier_tfp_end">Medicine Frontier TFP (Y100 ×)</option>
            <option value="le_end_yrs">Period Life Expectancy (Y100 yrs)</option>
            <option value="souls_end">Year-100 Population (Souls)</option>
            <option value="real_ubi_per_adult_avg">Real Zero-Debt UBI / Adult ($/q)</option>
            <option value="gold_hoard_peak_oz">Peak Gold Hoarding (oz)</option>
            <option value="gold_convertibility_suspended_qtrs">Gold Convertibility Suspended (qtrs)</option>
          </select>
        </div>
        <svg id="rankBarSvg" class="bar" viewBox="0 0 640 315"></svg>
      </div>
    </div>
    <div class="card">
      <div class="chart-head">
        <h3>Modern State Cost-Benefit Matrix (Block A Fiat NGDP 4% Paired Contrasts)</h3>
        <span class="sub">Direct standing civil-service payroll cost vs. financial stability &amp; real macro gains (df=2 paired t-tests)</span>
      </div>
      <div class="tbl-wrap" id="cbTableWrap"></div>
    </div>
    <div class="card" style="display:flex;flex-direction:column;gap:10px;" id="t2Notes"></div>
  </div>

  <!-- TAB 3: GOLD STANDARD BANK-RUN AUDIT STRESS TEST -->
  <div class="tab-panel" id="t3">
    <div class="kpi-grid" id="t3KpiGrid"></div>
    <div class="grid-2">
      <div class="card">
        <div class="chart-head">
          <h3>Gold 40% Household Coin Hoarding (oz) &amp; Vault Cover Ratio (%)</h3>
          <div class="pill-group" id="g1LineGroup">
            <button class="pill-btn active" data-g1="gold_hoard_oz">HH Gold Coin Hoard (oz)</button>
            <button class="pill-btn" data-g1="gold_cover_pct">Actual Gold Cover (%)</button>
          </div>
        </div>
        <svg id="chGold1" class="chart" viewBox="0 0 640 245"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Gold 40% Cumulative Bank Failures &amp; Annual PCA Interventions</h3>
          <div class="pill-group" id="g2LineGroup">
            <button class="pill-btn active" data-g2="bank_failures_cum">Cum Bank Failures</button>
            <button class="pill-btn" data-g2="pca_interventions_yr">Annual PCA Bank-Qtrs</button>
            <button class="pill-btn" data-g2="active_banks">Active Banks</button>
          </div>
        </div>
        <svg id="chGold2" class="chart" viewBox="0 0 640 245"></svg>
      </div>
    </div>
    <div class="grid-2">
      <div class="card">
        <div class="chart-head">
          <h3>Bank-of-England Floating Bank Rate (%) &amp; CAR Disclosure Error (pp)</h3>
          <div class="pill-group" id="g3LineGroup">
            <button class="pill-btn active" data-g3="policy_rate_pct">Policy Bank Rate (%)</button>
            <button class="pill-btn" data-g3="bank_car_rmse_pp">Bank CAR RMSE (pp)</button>
          </div>
        </div>
        <svg id="chGold3" class="chart" viewBox="0 0 640 245"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Gold 40% Real Prosperity, Longevity &amp; Famine Resilience (Y1–Y100)</h3>
          <div class="pill-group" id="g4LineGroup">
            <button class="pill-btn active" data-g4="real_out_pa">Real Y/Ad</button>
            <button class="pill-btn" data-g4="real_gdp_essentials_pa">EssGDP/Ad</button>
            <button class="pill-btn" data-g4="le_yrs">Period LE (y)</button>
            <button class="pill-btn" data-g4="souls">Souls</button>
            <button class="pill-btn" data-g4="famine_cum">Cum Famines</button>
          </div>
        </div>
        <svg id="chGold4" class="chart" viewBox="0 0 640 245"></svg>
      </div>
    </div>
    <div class="card">
      <div class="chart-head">
        <h3>Gold 40% Audit Stress Test: E6 (Audited) − E5 (Un-Audited Lagged CAR)</h3>
        <span class="sub">Matched seeds {101, 202, 303} · 40% Classical Gold Cover + Elastic Mining + Hoarding Runs</span>
      </div>
      <div class="tbl-wrap" id="goldTableWrap"></div>
    </div>
    <div class="card" style="display:flex;flex-direction:column;gap:10px;" id="t3Notes"></div>
  </div>

  <!-- TAB 4: FULL 7-CELL SUMMARY, PAIRED T-TESTS & ALL 21 WORLDS -->
  <div class="tab-panel" id="t4">
    <div class="card">
      <div class="chart-head">
        <h3>Full 7-Cell Century Summary Table (Mean Across 3 Matched Seeds {101, 202, 303})</h3>
        <span class="sub">Zero Crashes · Exact $0.00 SFC Drift · Zero Omniscient Charity ($0.00k) · Modern State Bureaus Off by Default</span>
      </div>
      <div class="tbl-wrap" id="summaryTableWrap"></div>
    </div>
    <div class="card">
      <div class="chart-head">
        <h3>Matched-Seed Paired t-Test Explorer (df=2)</h3>
        <select id="statCompSel" class="ctrl-sel">
          <option value="E1_vs_E0" selected>E1 (v6.1 Realistic Visibility) − E0 (Omniscient v6.0)</option>
          <option value="E2_vs_E1">E2 (Bank Audits) − E1 (v6.1 Default)</option>
          <option value="E3_vs_E1">E3 (Stats Bureau) − E1 (v6.1 Default)</option>
          <option value="E4_vs_E1">E4 (Both Bureaus) − E1 (v6.1 Default)</option>
          <option value="E4_vs_E0">E4 (Both Bureaus) − E0 (Omniscient v6.0)</option>
          <option value="E2_vs_E0">E2 (Bank Audits) − E0 (Omniscient v6.0)</option>
          <option value="E3_vs_E0">E3 (Stats Bureau) − E0 (Omniscient v6.0)</option>
          <option value="E6_vs_E5">E6 (Gold 40% + Bank Audits) − E5 (Gold 40% Un-Audited)</option>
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
        <h3>All 21 Individual Century Worlds (Click Any Column Header to Sort)</h3>
        <select id="worldFilterSel" class="ctrl-sel">
          <option value="ALL" selected>All 21 Worlds</option>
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
  t1Line: 'famine_cum',
  rankMetric: 'bank_failures_total',
  g1Line: 'gold_hoard_oz',
  g2Line: 'bank_failures_cum',
  g3Line: 'policy_rate_pct',
  g4Line: 'real_out_pa',
  statComp: 'E1_vs_E0',
  cpYear: 'Y100',
  worldFilter: 'ALL',
  worldSortKey: 'bfail',
  worldSortDir: -1,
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
function pCell(st, mk, dec, invertGood = false) {
  if (!st || !st[mk]) return '—';
  const [d, , p] = st[mk];
  const cls = invertGood ? (d <= 0 ? 'pos' : 'neg') : (d >= 0 ? 'pos' : 'neg');
  return `<span class="${cls}">${sgn(d, dec)}</span> ${pStars(p)}`;
}

function renderBadges() {
  const integ = D.meta.integrity || {};
  const txM = ((integ.total_tx || 0) / 1e6).toFixed(1);
  document.getElementById('headerBadges').innerHTML = `
    <span class="badge ok">${D.meta.n_ok}/${D.meta.n_worlds} Century Worlds OK · ${integ.crashes || 0} Crashes</span>
    <span class="badge ok">Max SFC Drift $${fmt((integ.max_sfc_drift_cents || 0) / 100, 2)} · ${txM}M Zero-Sum Tx</span>
    <span class="badge cyan">NaN/Inf: ${integ.nan_inf_count || 0} · Zombie Banks: ${integ.zombie_bank_qtrs || 0} · Ghosts: ${integ.ghost_zombie_qtrs || 0}</span>
    <span class="badge gold">Zero-Lag K=4 Local Sampling · 4q Bank CAR Lag + Live Stress Signals</span>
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

function drawLineChart(svgId, fk, cellIds, opts = {}) {
  const svg = document.getElementById(svgId);
  const series = cellIds.map(cid => ({
    cid,
    aud: D.cells[cid].aud,
    vis: D.cells[cid].vis,
    color: D.cells[cid].color,
    vals: getSeries(cid, fk),
  })).filter(s => s.vals.length > 0);
  const W = 640, H = opts.height || 245, padL = 58, padR = 16, padT = 14, padB = 26;
  if (!series.length) { svg.innerHTML = ''; return; }
  const allV = series.flatMap(s => s.vals).filter(Number.isFinite);
  let yMin = opts.zeroMin ? 0 : Math.min(...allV);
  let yMax = Math.max(...allV);
  if (Math.abs(yMax - yMin) < 1e-6) { yMin = Math.max(0, yMin - 1); yMax += 1; }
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
    const lbl = Math.abs(gv) >= 1000 ? fmt(gv, 0) : (Math.abs(gv) >= 10 ? fmt(gv, 1) : fmt(gv, 2));
    html += `<text x="${padL - 6}" y="${gy + 3.5}" fill="#94a3b8" font-size="10" text-anchor="end" font-family="ui-monospace,monospace">${lbl}</text>`;
  }
  [1, 25, 50, 75, 100].forEach(yr => {
    const xi = Math.min(nX - 1, yr - 1);
    html += `<text x="${xOf(xi)}" y="${H - 7}" fill="#94a3b8" font-size="10" text-anchor="middle" font-family="ui-monospace,monospace">Y${yr}</text>`;
  });
  series.forEach(s => {
    const pts = s.vals.map((v, i) => `${xOf(i).toFixed(1)},${yOf(v).toFixed(1)}`).join(' ');
    const sw = s.aud ? 2.4 : 1.85;
    const dash = (!s.vis) ? ' stroke-dasharray="5,3"' : '';
    html += `<polyline fill="none" stroke="${s.color}" stroke-width="${sw}"${dash} points="${pts}" />`;
  });
  const ci = Math.max(0, Math.min(nX - 1, state.year - 1));
  const cx = xOf(ci);
  html += `<line x1="${cx}" y1="${padT}" x2="${cx}" y2="${H - padB}" stroke="#f8fafc" stroke-width="1" stroke-dasharray="3,3" opacity="0.55"/>`;
  series.forEach(s => {
    if (ci < s.vals.length) {
      html += `<circle cx="${cx}" cy="${yOf(s.vals[ci])}" r="3.3" fill="${s.color}" stroke="#0b101b" stroke-width="1"/>`;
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

function renderTab1() {
  const e0 = D.cells['E0_omniscient'].m;
  const e1 = D.cells['E1_v61_base'].m;
  const e2 = D.cells['E2_bank_audits'].m;
  const e3 = D.cells['E3_stats_bureau'].m;
  const st10 = D.stats['E1_vs_E0'] || {};

  document.getElementById('t1KpiGrid').innerHTML = `
    <div class="kpi">
      <div class="k-lbl">Famine Resilience (Zero-Lag K=4 Sampling)</div>
      <div class="k-val" style="color:#34d399;">${fmt(e0.famine_quarters, 1)}q → ${fmt(e1.famine_quarters, 1)}q</div>
      <div class="k-note">Δ = ${pCell(st10, 'famine_quarters', 1, true)} · Y1–20: ${fmt(e0.famine_y1_20, 1)}q vs ${fmt(e1.famine_y1_20, 1)}q · p=${st10.famine_quarters ? pStr(st10.famine_quarters[2]) : '—'}</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Bank CAR Disclosure Error (4q Lag vs Audits)</div>
      <div class="k-val" style="color:#38bdf8;">0.00pp → ${fmt(e1.bank_car_report_rmse_avg_pp, 2)}pp → ${fmt(e2.bank_car_report_rmse_avg_pp, 2)}pp</div>
      <div class="k-note">Omniscient E0 → Un-Audited E1 → Audited E2 (unbiased residual error)</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Local Wage &amp; ROI Sampling Error (Zero Lag)</div>
      <div class="k-val" style="color:#c084fc;">${fmt(e1.wage_signal_err_avg_pct, 2)}% / ${fmt(e1.roi_signal_err_avg_pp, 2)}pp</div>
      <div class="k-note">With Stats Bureau (E3): ${fmt(e3.wage_signal_err_avg_pct, 2)}% wage / ${fmt(e3.roi_signal_err_avg_pp, 2)}pp ROI</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Century Bank Failures (E0 → E1)</div>
      <div class="k-val">${fmt(e0.bank_failures_total, 1)} → ${fmt(e1.bank_failures_total, 1)}</div>
      <div class="k-note">Δ = ${pCell(st10, 'bank_failures_total', 1, true)} · FDIC Bailout: $${fmt(e0.fdic_bailout_cum_k, 0)}k → $${fmt(e1.fdic_bailout_cum_k, 0)}k</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Real Prosperity &amp; Innovation (E0 → E1)</div>
      <div class="k-val">$${fmt(e0.real_output_per_adult_end, 0)} → $${fmt(e1.real_output_per_adult_end, 0)}</div>
      <div class="k-note">TFP: ${fmt(e0.mean_tfp_end, 2)}× → ${fmt(e1.mean_tfp_end, 2)}× · EssGDP: $${fmt(e0.real_gdp_essentials_pa_end, 0)} → $${fmt(e1.real_gdp_essentials_pa_end, 0)}</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Longevity &amp; Population (E0 → E1)</div>
      <div class="k-val">${fmt(e0.le_end_yrs, 1)}y → ${fmt(e1.le_end_yrs, 1)}y</div>
      <div class="k-note">Souls: ${fmt(e0.souls_end, 0)} → ${fmt(e1.souls_end, 0)} · ΔLE = ${pCell(st10, 'le_end_yrs', 1)}</div>
    </div>
  `;

  // Chart 1: Epistemic Signal Error grouped horizontal bars
  const svg1 = document.getElementById('errBarsSvg');
  const cids = D.cell_order.filter(cid => state.visible.has(cid));
  const W = 640, H = 315, padL = 152, padR = 128, padT = 16, padB = 26;
  const maxErr = Math.max(6.0, ...cids.map(id => {
    const m = D.cells[id].m;
    return Math.max(m.bank_car_report_rmse_avg_pp, m.wage_signal_err_avg_pct, m.roi_signal_err_avg_pp);
  })) * 1.15;
  const stepY = (H - padT - padB) / Math.max(1, cids.length);
  const xOf = v => padL + (Math.max(0, v) / maxErr) * (W - padL - padR);
  let h1 = '';
  for (let g = 0; g <= 4; g++) {
    const gv = (maxErr * g) / 4;
    const gx = xOf(gv);
    h1 += `<line x1="${gx}" y1="${padT}" x2="${gx}" y2="${H - padB}" stroke="rgba(148,163,184,0.14)" stroke-dasharray="3,3"/>`;
    h1 += `<text x="${gx}" y="${H - 8}" fill="#94a3b8" font-size="10" text-anchor="middle" font-family="ui-monospace,monospace">${fmt(gv, 1)}</text>`;
  }
  cids.forEach((cid, i) => {
    const c = D.cells[cid], m = c.m;
    const y0 = padT + i * stepY + 4;
    const bh = Math.max(4, Math.min(8, (stepY - 12) / 3));
    const xC = xOf(m.bank_car_report_rmse_avg_pp);
    const xW = xOf(m.wage_signal_err_avg_pct);
    const xR = xOf(m.roi_signal_err_avg_pp);
    h1 += `<text x="${padL - 8}" y="${y0 + bh * 1.9}" fill="#e2e8f0" font-size="10.2" text-anchor="end" font-weight="600">${c.short}</text>`;
    h1 += `<rect x="${padL}" y="${y0}" width="${Math.max(1.5, xC - padL)}" height="${bh}" rx="2" fill="#38bdf8" fill-opacity="0.9"/>`;
    h1 += `<rect x="${padL}" y="${y0 + bh + 1.5}" width="${Math.max(1.5, xW - padL)}" height="${bh}" rx="2" fill="#fbbf24" fill-opacity="0.88"/>`;
    h1 += `<rect x="${padL}" y="${y0 + 2 * (bh + 1.5)}" width="${Math.max(1.5, xR - padL)}" height="${bh}" rx="2" fill="#c084fc" fill-opacity="0.88"/>`;
    const mx = Math.max(xC, xW, xR);
    h1 += `<text x="${mx + 6}" y="${y0 + bh * 1.9}" fill="#e2e8f0" font-size="9.2" font-family="ui-monospace,monospace">CAR ${fmt(m.bank_car_report_rmse_avg_pp, 2)} · W ${fmt(m.wage_signal_err_avg_pct, 1)}% · R ${fmt(m.roi_signal_err_avg_pp, 1)}</text>`;
  });
  svg1.innerHTML = h1;

  // Chart 2: Trajectories
  const t1Cells = D.cell_order.filter(cid => state.visible.has(cid) && D.cells[cid].block === 'fiat_ngdp4');
  drawLineChart('t1LineSvg', state.t1Line, t1Cells.length ? t1Cells : D.cell_order.filter(cid => state.visible.has(cid)), {
    height: 315,
    zeroMin: state.t1Line === 'famine_cum' || state.t1Line === 'bank_failures_cum' || state.t1Line === 'real_out_pa',
  });

  // Table E1 vs E0
  const rows1 = [
    ['Bank CAR Report RMSE (pp)', 'bank_car_report_rmse_avg_pp', 2, true],
    ['Wage Signal Error (%)', 'wage_signal_err_avg_pct', 2, true],
    ['ROI Signal Error (pp)', 'roi_signal_err_avg_pp', 2, true],
    ['Century Famine Quarters (Total)', 'famine_quarters', 1, true],
    ['Supply Famine Quarters', 'supply_famine_quarters', 1, true],
    ['Entitlement Famine Quarters', 'entitlement_famine_quarters', 1, true],
    ['Century Bank Failures', 'bank_failures_total', 1, true],
    ['Cumulative FDIC Bailout ($k)', 'fdic_bailout_cum_k', 0, true],
    ['Uninsured Bail-In Haircuts ($k)', 'bail_in_cum_k', 0, true],
    ['Year-100 Active Banks', 'active_banks_end', 1, false],
    ['Year-100 Mean TFP (×)', 'mean_tfp_end', 2, false],
    ['Year-100 Real Output / Adult ($)', 'real_output_per_adult_end', 0, false],
    ['Year-100 Essentials-Real GDP / Adult ($)', 'real_gdp_essentials_pa_end', 0, false],
    ['Year-100 Period Life Expectancy (yrs)', 'le_end_yrs', 1, false],
    ['Year-100 Population (Souls)', 'souls_end', 0, false],
    ['Century Mean Unemployment (%)', 'unemp_rate_avg_pct', 2, true],
    ['Year-100 Wealth Gini', 'wealth_gini_end', 3, true],
  ];
  let th = '<table><thead><tr><th>Metric</th><th>E0 Omniscient (v6.0)</th><th>E1 v6.1 Realistic Visibility</th><th>Paired Δ (E1 − E0)</th><th>t-stat</th><th>p-value</th></tr></thead><tbody>';
  rows1.forEach(([lbl, mk, dec, inv]) => {
    const st = st10[mk];
    th += `<tr>
      <td><strong>${lbl}</strong></td>
      <td>${fmt(e0[mk], dec)}</td>
      <td>${fmt(e1[mk], dec)}</td>
      <td>${pCell(st10, mk, dec, inv)}</td>
      <td>${st ? sgn(st[1], 2) : '—'}</td>
      <td>${st ? pStr(st[2]) : '—'}</td>
    </tr>`;
  });
  th += '</tbody></table>';
  document.getElementById('t1TableWrap').innerHTML = th;

  document.getElementById('t1Notes').innerHTML = `
    <div class="callout green">
      <strong>1. Zero-Lag Local K=4 Sampling Preserves Famine Resilience Intact:</strong>
      Because workers and apprentices sample <span class="mono">K=4</span> active <em>current-quarter</em> employers rather than lagged historical census bulletins, strong famine farm-wage and vacancy signals propagate immediately in the same quarter: century famines stay <span class="mono">${fmt(e1.famine_quarters, 1)}q</span> under <span class="mono">E1 v6.1 Default</span> vs. <span class="mono">${fmt(e0.famine_quarters, 1)}q</span> under omniscient <span class="mono">E0</span> (Δ = <span class="mono">${st10.famine_quarters ? sgn(st10.famine_quarters[0], 1) : '—'}q</span>, p=${st10.famine_quarters ? pStr(st10.famine_quarters[2]) : '—'}; Y1–20 famines = <span class="mono">${fmt(e1.famine_y1_20, 1)}q</span>), with zero omniscient private charity ($0.00k).
    </div>
    <div class="callout">
      <strong>2. Realistic Bank Solvency Opacity + Live Stress Signals:</strong>
      Without paid standing examiners (<span class="mono">GOV_AUDIT=OFF</span>), staggered 4-quarter accounting disclosures with <span class="mono">±1.5 pp</span> reporting noise and <span class="mono">+0.6 pp</span> weak-bank window-dressing generate a <span class="mono">${fmt(e1.bank_car_report_rmse_avg_pp, 2)} pp</span> mean CAR reporting RMSE (vs. <span class="mono">0.00 pp</span> omniscient), partially offset by immediate live visibility of public bank failures/receiverships and desperation deposit-rate spreads (<span class="mono">&gt;150 bp</span> above median). Century bank failures shift from <span class="mono">${fmt(e0.bank_failures_total, 1)} → ${fmt(e1.bank_failures_total, 1)}</span> (Δ = <span class="mono">${st10.bank_failures_total ? sgn(st10.bank_failures_total[0], 1) : '—'}</span>, p=${st10.bank_failures_total ? pStr(st10.bank_failures_total[2]) : '—'}).
    </div>
  `;
}

function renderTab2() {
  const e0 = D.cells['E0_omniscient'].m;
  const e1 = D.cells['E1_v61_base'].m;
  const e2 = D.cells['E2_bank_audits'].m;
  const e3 = D.cells['E3_stats_bureau'].m;
  const e4 = D.cells['E4_both_bureaus'].m;
  const s21 = D.stats['E2_vs_E1'] || {}, s31 = D.stats['E3_vs_E1'] || {}, s41 = D.stats['E4_vs_E1'] || {};

  document.getElementById('t2KpiGrid').innerHTML = `
    <div class="kpi">
      <div class="k-lbl">Bank Audits Standing Payroll (GOV_AUDIT)</div>
      <div class="k-val" style="color:#fbbf24;">${fmt(e2.gov_audit_payroll_gdp_pct, 3)}% GDP</div>
      <div class="k-note">$${fmt(e2.gov_audit_payroll_cum_k, 0)}k / 100y · ${fmt(e2.gov_auditors_avg_cnt, 1)} avg examiners · CAR RMSE ${fmt(e1.bank_car_report_rmse_avg_pp, 2)}→${fmt(e2.bank_car_report_rmse_avg_pp, 2)}pp</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Bank Audits Stability Payoff (E2 − E1)</div>
      <div class="k-val">${pCell(s21, 'bank_failures_total', 1, true)} Fails</div>
      <div class="k-note">PCA active: ${fmt(e2.bank_pca_interventions_total, 0)} bank-qtrs · ΔFDIC Bailout: ${pCell(s21, 'fdic_bailout_cum_k', 0, true)}k</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Stats Bureau Standing Payroll (GOV_STATS)</div>
      <div class="k-val" style="color:#c084fc;">${fmt(e3.gov_stats_payroll_gdp_pct, 3)}% GDP</div>
      <div class="k-note">$${fmt(e3.gov_stats_payroll_cum_k, 0)}k / 100y · ${fmt(e3.gov_stats_avg_cnt, 1)} avg staff · Wage Err ${fmt(e1.wage_signal_err_avg_pct, 2)}→${fmt(e3.wage_signal_err_avg_pct, 2)}%</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Stats Bureau Macro Payoff (E3 − E1)</div>
      <div class="k-val">${pCell(s31, 'real_output_per_adult_end', 0)} Y/Ad</div>
      <div class="k-note">ΔTFP: ${pCell(s31, 'mean_tfp_end', 2)} · ΔEssGDP: ${pCell(s31, 'real_gdp_essentials_pa_end', 0)} · ΔLE: ${pCell(s31, 'le_end_yrs', 1)}y</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Both Bureaus Combined Cost (E4)</div>
      <div class="k-val">${fmt(e4.total_bureau_payroll_gdp_pct, 3)}% GDP</div>
      <div class="k-note">$${fmt(e4.total_bureau_payroll_cum_k, 0)}k / 100y (${fmt(e4.gov_auditors_avg_cnt, 1)} aud + ${fmt(e4.gov_stats_avg_cnt, 1)} stats) · ΔrUBI: ${pCell(s41, 'real_ubi_per_adult_avg', 2)}</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Both Bureaus Net Macro &amp; Banking (E4 − E1)</div>
      <div class="k-val">${pCell(s41, 'bank_failures_total', 1, true)} BkF · ${pCell(s41, 'souls_end', 0)} Souls</div>
      <div class="k-note">ΔRealY/Ad: ${pCell(s41, 'real_output_per_adult_end', 0)} · ΔLE: ${pCell(s41, 'le_end_yrs', 1)}y · ΔFam: ${pCell(s41, 'famine_quarters', 1, true)}</div>
    </div>
  `;

  // Chart 1: Cost vs Bank Failures & PCA in Block A
  const svg1 = document.getElementById('cbSvg');
  const fiatIds = ['E0_omniscient', 'E1_v61_base', 'E2_bank_audits', 'E3_stats_bureau', 'E4_both_bureaus'];
  const W = 640, H = 315, padL = 152, padR = 138, padT = 16, padB = 26;
  const maxBk = Math.max(10, ...fiatIds.map(id => D.cells[id].m.bank_failures_total)) * 1.2;
  const maxPay = Math.max(0.5, ...fiatIds.map(id => D.cells[id].m.total_bureau_payroll_gdp_pct)) * 1.25;
  const stepY = (H - padT - padB) / fiatIds.length;
  const xBk = v => padL + (Math.max(0, v) / maxBk) * (W - padL - padR);
  const xPy = v => padL + (Math.max(0, v) / maxPay) * (W - padL - padR);
  let hc = '';
  for (let g = 0; g <= 4; g++) {
    const gv = (maxBk * g) / 4;
    const gx = xBk(gv);
    hc += `<line x1="${gx}" y1="${padT}" x2="${gx}" y2="${H - padB}" stroke="rgba(148,163,184,0.14)" stroke-dasharray="3,3"/>`;
    hc += `<text x="${gx}" y="${H - 8}" fill="#94a3b8" font-size="10" text-anchor="middle" font-family="ui-monospace,monospace">${fmt(gv, 0)} fails</text>`;
  }
  fiatIds.forEach((cid, i) => {
    const c = D.cells[cid], m = c.m;
    const y0 = padT + i * stepY + 8;
    const bh = Math.min(16, (stepY - 22) / 2);
    const xb = xBk(m.bank_failures_total);
    const xp = xPy(m.total_bureau_payroll_gdp_pct);
    hc += `<text x="${padL - 8}" y="${y0 + bh + 2}" fill="#e2e8f0" font-size="10.2" text-anchor="end" font-weight="600">${c.short}</text>`;
    hc += `<rect x="${padL}" y="${y0}" width="${Math.max(2, xb - padL)}" height="${bh}" rx="3" fill="#f87171" fill-opacity="0.88"/>`;
    hc += `<text x="${xb + 6}" y="${y0 + bh - 3}" fill="#fecaca" font-size="9.5" font-family="ui-monospace,monospace">${fmt(m.bank_failures_total, 1)} fails (PCA ${fmt(m.bank_pca_interventions_total, 0)})</text>`;
    const y2 = y0 + bh + 4;
    hc += `<rect x="${padL}" y="${y2}" width="${Math.max(2, xp - padL)}" height="${bh}" rx="3" fill="#fbbf24" fill-opacity="0.85"/>`;
    hc += `<text x="${xp + 6}" y="${y2 + bh - 3}" fill="#fde68a" font-size="9.5" font-family="ui-monospace,monospace">${fmt(m.total_bureau_payroll_gdp_pct, 3)}% GDP ($${fmt(m.total_bureau_payroll_cum_k, 0)}k)</text>`;
  });
  svg1.innerHTML = hc;

  // Chart 2: Ranking Bar Chart
  const svgB = document.getElementById('rankBarSvg');
  const mk = state.rankMetric;
  const rows = D.cell_order.filter(cid => state.visible.has(cid)).map(cid => ({
    cid, lbl: D.cells[cid].short, color: D.cells[cid].color,
    val: Number(D.cells[cid].m[mk] || 0),
    sd: Number(D.cells[cid].sd[mk] || 0),
  }));
  const minV = Math.min(0, ...rows.map(r => r.val - r.sd * 0.15));
  const maxV = Math.max(1e-6, ...rows.map(r => r.val + r.sd * 0.3)) * 1.14;
  const padRB = 92;
  const stepYB = (H - padT - padB) / Math.max(1, rows.length);
  const bhB = Math.min(22, stepYB - 5);
  const xB = v => padL + ((v - minV) / Math.max(1e-6, maxV - minV)) * (W - padL - padRB);
  const xZ = xB(0);
  let hb = '';
  for (let g = 0; g <= 4; g++) {
    const gv = minV + ((maxV - minV) * g) / 4;
    const gx = xB(gv);
    hb += `<line x1="${gx}" y1="${padT}" x2="${gx}" y2="${H - padB}" stroke="rgba(148,163,184,0.14)" stroke-dasharray="3,3"/>`;
    hb += `<text x="${gx}" y="${H - 8}" fill="#94a3b8" font-size="10" text-anchor="middle" font-family="ui-monospace,monospace">${Math.abs(gv) >= 100 ? fmt(gv, 0) : fmt(gv, 2)}</text>`;
  }
  rows.forEach((r, i) => {
    const cy = padT + i * stepYB + stepYB / 2;
    const xv = xB(r.val);
    const bx = Math.min(xZ, xv), bw = Math.max(2, Math.abs(xv - xZ));
    const isMoney = mk.includes('gdp_ess') || mk.includes('output') || mk.includes('ubi') || mk.includes('_k');
    const isPct = mk.includes('pct');
    const isTfp = mk.includes('tfp');
    const isPp = mk.includes('_pp');
    const valStr = isMoney ? '$' + fmt(r.val, mk.includes('ubi') ? 1 : 0) + (mk.includes('_k') ? 'k' : '') : (isPct ? fmt(r.val, mk.includes('gdp_pct') ? 3 : 2) + '%' : (isPp ? fmt(r.val, 2) + 'pp' : (isTfp ? fmt(r.val, 2) + '×' : fmt(r.val, 1))));
    hb += `<text x="${padL - 8}" y="${cy + 3.5}" fill="#e2e8f0" font-size="10.2" text-anchor="end" font-weight="600">${r.lbl}</text>`;
    hb += `<rect x="${bx}" y="${cy - bhB / 2}" width="${bw}" height="${bhB}" rx="3" fill="${r.color}" fill-opacity="0.88"/>`;
    if (r.sd > 0) {
      hb += `<line x1="${xB(Math.max(minV, r.val - r.sd))}" y1="${cy}" x2="${xB(Math.min(maxV, r.val + r.sd))}" y2="${cy}" stroke="#f8fafc" stroke-width="1.3" opacity="0.6"/>`;
    }
    hb += `<text x="${Math.max(xZ, xv) + 6}" y="${cy + 3.5}" fill="#f1f5f9" font-size="9.8" font-family="ui-monospace,monospace" font-weight="700">${valStr}</text>`;
  });
  svgB.innerHTML = hb;

  // Cost-Benefit Paired Matrix
  const cbPairs = [
    ['Bank Audits (E2) − v6.1 Default (E1)', 'E2_vs_E1', 'E2_bank_audits'],
    ['Stats Bureau (E3) − v6.1 Default (E1)', 'E3_vs_E1', 'E3_stats_bureau'],
    ['Both Bureaus (E4) − v6.1 Default (E1)', 'E4_vs_E1', 'E4_both_bureaus'],
    ['Both Bureaus (E4) − Omniscient (E0)', 'E4_vs_E0', 'E4_both_bureaus'],
  ];
  let ct = '<table><thead><tr><th>Paired Contrast</th><th>Payroll %GDP</th><th>Payroll $k</th><th>Δ CAR RMSE</th><th>Δ Wage Err</th><th>Δ ROI Err</th><th>PCA Total</th><th>Δ Bank Fails</th><th>Δ FDIC $k</th><th>Δ TFP</th><th>Δ RealY/Ad</th><th>Δ EssGDP</th><th>Δ LE (y)</th><th>Δ Souls</th><th>Δ Fam</th><th>Δ rUBI</th></tr></thead><tbody>';
  cbPairs.forEach(([lbl, sk, cidT]) => {
    const st = D.stats[sk] || {};
    const c = D.cells[cidT], m = c.m;
    ct += `<tr>
      <td><span class="arr-dot" style="background:${c.color};margin-right:6px;"></span><strong>${lbl}</strong></td>
      <td style="color:#fbbf24;">${fmt(m.total_bureau_payroll_gdp_pct, 3)}%</td>
      <td style="color:#fbbf24;">$${fmt(m.total_bureau_payroll_cum_k, 0)}k</td>
      <td>${pCell(st, 'bank_car_report_rmse_avg_pp', 2, true)}</td>
      <td>${pCell(st, 'wage_signal_err_avg_pct', 2, true)}</td>
      <td>${pCell(st, 'roi_signal_err_avg_pp', 2, true)}</td>
      <td>${fmt(m.bank_pca_interventions_total, 0)}</td>
      <td>${pCell(st, 'bank_failures_total', 1, true)}</td>
      <td>${pCell(st, 'fdic_bailout_cum_k', 0, true)}</td>
      <td>${pCell(st, 'mean_tfp_end', 2)}</td>
      <td>${pCell(st, 'real_output_per_adult_end', 0)}</td>
      <td>${pCell(st, 'real_gdp_essentials_pa_end', 0)}</td>
      <td>${pCell(st, 'le_end_yrs', 1)}</td>
      <td>${pCell(st, 'souls_end', 0)}</td>
      <td>${pCell(st, 'famine_quarters', 1, true)}</td>
      <td>${pCell(st, 'real_ubi_per_adult_avg', 2)}</td>
    </tr>`;
  });
  ct += '</tbody></table>';
  document.getElementById('cbTableWrap').innerHTML = ct;

  document.getElementById('t2Notes').innerHTML = `
    <div class="callout green">
      <strong>Bank Audits (GOV_AUDIT, E2 vs E1):</strong>
      Hiring <span class="mono">${fmt(e2.gov_auditors_avg_cnt, 1)}</span> standing examiners costs <span class="mono">$${fmt(e2.gov_audit_payroll_cum_k, 0)}k</span> over 100 years (<span class="mono">${fmt(e2.gov_audit_payroll_gdp_pct, 3)}%</span> of GDP, funded out of Treasury TSA at exact $0.00 SFC), slashing Bank CAR reporting RMSE from <span class="mono">${fmt(e1.bank_car_report_rmse_avg_pp, 2)}pp → ${fmt(e2.bank_car_report_rmse_avg_pp, 2)}pp</span> (${s21.bank_car_report_rmse_avg_pp ? 'p=' + pStr(s21.bank_car_report_rmse_avg_pp[2]) : ''}), executing <span class="mono">${fmt(e2.bank_pca_interventions_total, 0)}</span> bank-quarters of early PCA dividend-freezes &amp; +1.5pp CAR buffers, and shifting century bank failures by <span class="mono">${s21.bank_failures_total ? sgn(s21.bank_failures_total[0], 1) : '—'}</span> (<span class="mono">${fmt(e1.bank_failures_total, 1)} → ${fmt(e2.bank_failures_total, 1)}</span>, p=${s21.bank_failures_total ? pStr(s21.bank_failures_total[2]) : '—'}) and FDIC bailouts by <span class="mono">${s21.fdic_bailout_cum_k ? sgn(s21.fdic_bailout_cum_k[0], 0) : '—'}k</span>.
    </div>
    <div class="callout purple">
      <strong>Labor &amp; Industry Stats Bureau (GOV_STATS, E3 vs E1):</strong>
      Hiring <span class="mono">${fmt(e3.gov_stats_avg_cnt, 1)}</span> statistical staff costs <span class="mono">$${fmt(e3.gov_stats_payroll_cum_k, 0)}k</span> (<span class="mono">${fmt(e3.gov_stats_payroll_gdp_pct, 3)}%</span> of GDP), cutting wage signal error <span class="mono">${fmt(e1.wage_signal_err_avg_pct, 2)}% → ${fmt(e3.wage_signal_err_avg_pct, 2)}%</span> and sector ROI error <span class="mono">${fmt(e1.roi_signal_err_avg_pp, 2)}pp → ${fmt(e3.roi_signal_err_avg_pp, 2)}pp</span>—shifting Year-100 Real Y/Ad by <span class="mono">${s31.real_output_per_adult_end ? sgn(s31.real_output_per_adult_end[0], 0) : '—'}</span> (p=${s31.real_output_per_adult_end ? pStr(s31.real_output_per_adult_end[2]) : '—'}), Mean TFP by <span class="mono">${s31.mean_tfp_end ? sgn(s31.mean_tfp_end[0], 2) : '—'}</span>, and Souls by <span class="mono">${s31.souls_end ? sgn(s31.souls_end[0], 0) : '—'}</span>.
    </div>
  `;
}

function renderTab3() {
  const e5 = D.cells['E5_gold40_v61'].m;
  const e6 = D.cells['E6_gold40_audited'].m;
  const s65 = D.stats['E6_vs_E5'] || {};

  document.getElementById('t3KpiGrid').innerHTML = `
    <div class="kpi">
      <div class="k-lbl">Gold 40% CAR RMSE (Un-Audited → Audited)</div>
      <div class="k-val" style="color:#38bdf8;">${fmt(e5.bank_car_report_rmse_avg_pp, 2)}pp → ${fmt(e6.bank_car_report_rmse_avg_pp, 2)}pp</div>
      <div class="k-note">Δ = ${pCell(s65, 'bank_car_report_rmse_avg_pp', 2, true)} · p=${s65.bank_car_report_rmse_avg_pp ? pStr(s65.bank_car_report_rmse_avg_pp[2]) : '—'} · PCA: ${fmt(e6.bank_pca_interventions_total, 0)} bank-qtrs</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Gold 40% Century Bank Failures (E5 → E6)</div>
      <div class="k-val">${fmt(e5.bank_failures_total, 1)} → ${fmt(e6.bank_failures_total, 1)}</div>
      <div class="k-note">Δ = ${pCell(s65, 'bank_failures_total', 1, true)} · p=${s65.bank_failures_total ? pStr(s65.bank_failures_total[2]) : '—'} · FDIC: $${fmt(e5.fdic_bailout_cum_k, 0)}k → $${fmt(e6.fdic_bailout_cum_k, 0)}k</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Peak Household Gold Hoarding (oz)</div>
      <div class="k-val" style="color:#fbbf24;">${fmt(e5.gold_hoard_peak_oz, 0)}oz → ${fmt(e6.gold_hoard_peak_oz, 0)}oz</div>
      <div class="k-note">Δ = ${pCell(s65, 'gold_hoard_peak_oz', 0, true)} · Peak 1q Run: $${fmt(e5.gold_run_peak_q_k, 0)}k → $${fmt(e6.gold_run_peak_q_k, 0)}k</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Convertibility Suspensions &amp; Min Cover</div>
      <div class="k-val">${fmt(e5.gold_convertibility_suspended_qtrs, 1)}q → ${fmt(e6.gold_convertibility_suspended_qtrs, 1)}q</div>
      <div class="k-note">Min Cover: ${fmt(e5.gold_cover_min_pct, 1)}% → ${fmt(e6.gold_cover_min_pct, 1)}% · Rate Std: ${fmt(e5.policy_rate_std_pct, 1)} → ${fmt(e6.policy_rate_std_pct, 1)}pp</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Gold 40% Standing Audit Payroll</div>
      <div class="k-val">${fmt(e6.gov_audit_payroll_gdp_pct, 3)}% GDP</div>
      <div class="k-note">$${fmt(e6.gov_audit_payroll_cum_k, 0)}k / 100y · ${fmt(e6.gov_auditors_avg_cnt, 1)} avg examiners</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Gold 40% Real Output, LE &amp; Souls</div>
      <div class="k-val">$${fmt(e5.real_output_per_adult_end, 0)} → $${fmt(e6.real_output_per_adult_end, 0)}</div>
      <div class="k-note">LE: ${fmt(e5.le_end_yrs, 1)}y → ${fmt(e6.le_end_yrs, 1)}y · Souls: ${fmt(e5.souls_end, 0)} → ${fmt(e6.souls_end, 0)} · Fam: ${fmt(e5.famine_quarters, 1)}→${fmt(e6.famine_quarters, 1)}q</div>
    </div>
  `;

  const goldIds = ['E5_gold40_v61', 'E6_gold40_audited'];
  drawLineChart('chGold1', state.g1Line, goldIds, { zeroMin: state.g1Line === 'gold_hoard_oz' });
  drawLineChart('chGold2', state.g2Line, goldIds, { zeroMin: true });
  drawLineChart('chGold3', state.g3Line, goldIds, { zeroMin: true });
  drawLineChart('chGold4', state.g4Line, goldIds, { zeroMin: state.g4Line === 'famine_cum' || state.g4Line === 'real_out_pa' });

  const gRows = [
    ['Bank CAR Report RMSE (pp)', 'bank_car_report_rmse_avg_pp', 2, true],
    ['Audit Payroll (% GDP)', 'gov_audit_payroll_gdp_pct', 3, true],
    ['Audit Payroll ($k / 100y)', 'gov_audit_payroll_cum_k', 0, true],
    ['PCA Interventions (Bank-Qtrs)', 'bank_pca_interventions_total', 0, false],
    ['Century Bank Failures', 'bank_failures_total', 1, true],
    ['FDIC Bailouts ($k)', 'fdic_bailout_cum_k', 0, true],
    ['Uninsured Bail-In ($k)', 'bail_in_cum_k', 0, true],
    ['Peak Gold Hoarding (oz)', 'gold_hoard_peak_oz', 0, true],
    ['Peak 1Q Hoarding Run ($k)', 'gold_run_peak_q_k', 1, true],
    ['Convertibility Suspended (qtrs)', 'gold_convertibility_suspended_qtrs', 1, true],
    ['Min Actual Gold Cover (%)', 'gold_cover_min_pct', 1, false],
    ['Policy Rate Std (pp)', 'policy_rate_std_pct', 2, true],
    ['Century Famine Quarters', 'famine_quarters', 1, true],
    ['Year-100 Mean TFP (×)', 'mean_tfp_end', 2, false],
    ['Year-100 Real Output / Adult ($)', 'real_output_per_adult_end', 0, false],
    ['Year-100 Essentials-Real GDP / Ad ($)', 'real_gdp_essentials_pa_end', 0, false],
    ['Year-100 Period LE (yrs)', 'le_end_yrs', 1, false],
    ['Year-100 Population (Souls)', 'souls_end', 0, false],
  ];
  let gt = '<table><thead><tr><th>Gold 40% Metric</th><th>E5 Gold 40% Un-Audited (v6.1)</th><th>E6 Gold 40% + Bank Audits</th><th>Paired Δ (E6 − E5)</th><th>t-stat</th><th>p-value</th></tr></thead><tbody>';
  gRows.forEach(([lbl, mk, dec, inv]) => {
    const st = s65[mk];
    gt += `<tr>
      <td><strong>${lbl}</strong></td>
      <td>${fmt(e5[mk], dec)}</td>
      <td>${fmt(e6[mk], dec)}</td>
      <td>${pCell(s65, mk, dec, inv)}</td>
      <td>${st ? sgn(st[1], 2) : '—'}</td>
      <td>${st ? pStr(st[2]) : '—'}</td>
    </tr>`;
  });
  gt += '</tbody></table>';
  document.getElementById('goldTableWrap').innerHTML = gt;

  document.getElementById('t3Notes').innerHTML = `
    <div class="callout gold">
      <strong>Gold Standard 40% Audit Stress Test Verdict (E6 vs E5):</strong>
      Under a 40% classical Gold Standard with household coin convertibility runs, paid quarterly Bank Audits (<span class="mono">${fmt(e6.gov_auditors_avg_cnt, 1)}</span> examiners, <span class="mono">${fmt(e6.gov_audit_payroll_gdp_pct, 3)}%</span> GDP) cut bank CAR disclosure error from <span class="mono">${fmt(e5.bank_car_report_rmse_avg_pp, 2)}pp → ${fmt(e6.bank_car_report_rmse_avg_pp, 2)}pp</span>, execute <span class="mono">${fmt(e6.bank_pca_interventions_total, 0)}</span> bank-quarters of early PCA intervention, and shift century bank failures from <span class="mono">${fmt(e5.bank_failures_total, 1)} → ${fmt(e6.bank_failures_total, 1)}</span> (Δ = <span class="mono">${s65.bank_failures_total ? sgn(s65.bank_failures_total[0], 1) : '—'}</span>, p=${s65.bank_failures_total ? pStr(s65.bank_failures_total[2]) : '—'}), peak coin hoarding from <span class="mono">${fmt(e5.gold_hoard_peak_oz, 0)} → ${fmt(e6.gold_hoard_peak_oz, 0)} oz</span> (Δ = <span class="mono">${s65.gold_hoard_peak_oz ? sgn(s65.gold_hoard_peak_oz[0], 0) : '—'} oz</span>), and convertibility suspensions from <span class="mono">${fmt(e5.gold_convertibility_suspended_qtrs, 1)} → ${fmt(e6.gold_convertibility_suspended_qtrs, 1)}q</span>.
    </div>
  `;
}

function renderTab4() {
  let html = '<table><thead><tr><th>Cell</th><th>CAR Err</th><th>Wage Err</th><th>ROI Err</th><th>Aud/Sts</th><th>Bur%GDP</th><th>Bur $k</th><th>PCA</th><th>BkFail</th><th>FDIC $k</th><th>HrdPk oz</th><th>SuspQ</th><th>Fam</th><th>RealY/Ad</th><th>EssGDP</th><th>TFP</th><th>MedTFP</th><th>LE_end</th><th>Souls</th><th>Gini</th></tr></thead><tbody>';
  D.cell_order.forEach(cid => {
    const c = D.cells[cid], m = c.m;
    html += `<tr>
      <td><span class="arr-dot" style="background:${c.color};margin-right:6px;"></span><strong>${c.short}</strong></td>
      <td>${fmt(m.bank_car_report_rmse_avg_pp, 2)}pp</td>
      <td>${fmt(m.wage_signal_err_avg_pct, 2)}%</td>
      <td>${fmt(m.roi_signal_err_avg_pp, 2)}pp</td>
      <td>${fmt(m.gov_auditors_avg_cnt, 1)}/${fmt(m.gov_stats_avg_cnt, 1)}</td>
      <td>${fmt(m.total_bureau_payroll_gdp_pct, 3)}%</td>
      <td>$${fmt(m.total_bureau_payroll_cum_k, 0)}k</td>
      <td>${fmt(m.bank_pca_interventions_total, 0)}</td>
      <td><strong>${fmt(m.bank_failures_total, 1)}</strong></td>
      <td>$${fmt(m.fdic_bailout_cum_k, 0)}k</td>
      <td>${fmt(m.gold_hoard_peak_oz, 0)}</td>
      <td>${fmt(m.gold_convertibility_suspended_qtrs, 1)}</td>
      <td>${fmt(m.famine_quarters, 1)}</td>
      <td>$${fmt(m.real_output_per_adult_end, 0)}</td>
      <td>$${fmt(m.real_gdp_essentials_pa_end, 0)}</td>
      <td>${fmt(m.mean_tfp_end, 2)}×</td>
      <td>${fmt(m.med_frontier_tfp_end, 2)}×</td>
      <td>${fmt(m.le_end_yrs, 1)}y</td>
      <td>${fmt(m.souls_end, 0)}</td>
      <td>${fmt(m.wealth_gini_end, 3)}</td>
    </tr>`;
  });
  html += '</tbody></table>';
  document.getElementById('summaryTableWrap').innerHTML = html;

  const compKey = state.statComp;
  const smap = D.stats[compKey] || {};
  let sHtml = `<table><thead><tr><th>Metric (${compKey})</th><th>Paired Δ (Treat − Ctrl)</th><th>t-stat</th><th>p-value</th><th>n (Pairs)</th></tr></thead><tbody>`;
  Object.keys(smap).forEach(mk => {
    const [diff, tstat, pval, nPairs] = smap[mk];
    const dec = (mk.includes('tfp') || mk.includes('gini') || mk.includes('gdp_pct')) ? 3 : (mk.includes('gdp_ess') || mk.includes('souls') || mk.includes('output') || mk.includes('_k') || mk.includes('_oz') ? 1 : 2);
    const goodNeg = mk.includes('famine') || mk.includes('bank_failures') || mk.includes('gini') || mk.includes('err') || mk.includes('rmse') || mk.includes('fdic') || mk.includes('bail_in') || mk.includes('hoard') || mk.includes('suspended') || mk.includes('payroll') || mk.includes('unemp') || mk.includes('std');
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

  const yk = state.cpYear;
  const cpCols = [
    ['bank_car_rmse_pp', 'CARe', 2], ['wage_err_pct', 'WagE%', 2], ['roi_err_pp', 'ROIe', 2],
    ['bank_failures_cum', 'BkFail', 1], ['famine_cum', 'Fam', 1], ['real_out_pa', 'RealY/Ad', 0],
    ['real_gdp_essentials_pa', 'EssGDP', 0], ['mean_tfp', 'TFP', 2], ['le_yrs', 'LE(y)', 1],
    ['souls', 'Souls', 0], ['gold_hoard_oz', 'Hoard oz', 0],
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
    ['cid', 'Cell', null], ['seed', 'Seed', 0], ['car_e', 'CARe', 2], ['w_e', 'WagE%', 2], ['r_e', 'ROIe', 2],
    ['bur_pct', 'Bur%Y', 3], ['pca', 'PCA', 0], ['bfail', 'BkF', 0], ['fdic', 'FDIC$k', 0],
    ['hoard_pk', 'HrdOz', 0], ['susp', 'Susp', 0], ['fam', 'Fam', 0], ['fam_y20', 'Y20F', 0],
    ['out_y', 'Y/Ad', 0], ['ess_y', 'Ess/Ad', 0], ['tfp', 'TFP', 2], ['le_end', 'LE(y)', 1],
    ['souls', 'Souls', 0], ['gini', 'Gini', 3], ['tx', 'Tx(M)', 2],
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
      renderTab4();
    });
  });
}

function renderAll() {
  document.getElementById('yearLbl').textContent = `Y${state.year}`;
  renderChips();
  renderTab1();
  renderTab2();
  renderTab3();
  renderTab4();
}

renderBadges();
const wfSel = document.getElementById('worldFilterSel');
D.cell_order.forEach(cid => {
  const opt = document.createElement('option');
  opt.value = cid;
  opt.textContent = D.cells[cid].lbl;
  wfSel.appendChild(opt);
});
wfSel.addEventListener('change', e => { state.worldFilter = e.target.value; renderTab4(); });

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
    else if (gf === 'FIAT') state.visible = new Set(['E0_omniscient','E1_v61_base','E2_bank_audits','E3_stats_bureau','E4_both_bureaus']);
    else if (gf === 'VIS') state.visible = new Set(['E0_omniscient','E1_v61_base']);
    else if (gf === 'GOLD') state.visible = new Set(['E5_gold40_v61','E6_gold40_audited']);
    renderAll();
  });
});

document.querySelectorAll('#seedModeGroup .pill-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    state.seedMode = btn.dataset.seed;
    document.querySelectorAll('#seedModeGroup .pill-btn').forEach(b => b.classList.toggle('active', b === btn));
    renderTab1();
    renderTab3();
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

document.getElementById('rankMetricSel').addEventListener('change', e => { state.rankMetric = e.target.value; renderTab2(); });
document.getElementById('statCompSel').addEventListener('change', e => { state.statComp = e.target.value; renderTab4(); });

function bindGroup(id, key, attr, fn) {
  document.querySelectorAll(`#${id} .pill-btn`).forEach(btn => {
    btn.addEventListener('click', () => {
      state[key] = btn.dataset[attr];
      document.querySelectorAll(`#${id} .pill-btn`).forEach(b => b.classList.toggle('active', b === btn));
      fn();
    });
  });
}
bindGroup('t1LineGroup', 't1Line', 'l1', renderTab1);
bindGroup('g1LineGroup', 'g1Line', 'g1', renderTab3);
bindGroup('g2LineGroup', 'g2Line', 'g2', renderTab3);
bindGroup('g3LineGroup', 'g3Line', 'g3', renderTab3);
bindGroup('g4LineGroup', 'g4Line', 'g4', renderTab3);
bindGroup('cpYearGroup', 'cpYear', 'cp', renderTab4);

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
    print(f"Wrote Experiment 13 HTML explorer -> {OUT_HTML} ({OUT_HTML.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
