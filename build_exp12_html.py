"""
build_exp12_html.py
Generates the self-contained 4-tab interactive HTML explorer for Experiment 12
(Report #18: 27-World 100-Year Landlord Rent Tax Evasion vs. Source-Withheld Flat Tax
Study on Clean v6.0 without Omniscient Private Charity)
from results/exp12_rent_evasion_flat_tax.json -> results/exp12_rent_evasion_flat_tax.html.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List


ROOT = Path(__file__).resolve().parent
IN_JSON = ROOT / "results" / "exp12_rent_evasion_flat_tax.json"
OUT_HTML = ROOT / "results" / "exp12_rent_evasion_flat_tax.html"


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
            "tax": float(c["top_tax_pct"]),
            "prog": float(c["tax_progressivity"]),
            "ev": bool(c["enable_rent_tax_evasion"]),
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
            "group": w["group"],
            "tax": w["top_tax_pct"],
            "prog": w["tax_progressivity"],
            "ev": bool(w["enable_rent_tax_evasion"]),
            "seed": w["world_seed"],
            "tx": m["total_tx"],
            "drift": m["max_sfc_drift_cents"],
            "char": m["private_charity_max_k"],
            "ev_pct": m["rent_evaded_share_pct"],
            "ll_m": m["landlord_marg_tax_avg_pct"],
            "lost": m["rent_tax_lost_cum_k"],
            "fines": m["rent_evasion_fines_cum_k"],
            "disc": m["rent_discount_cum_k"],
            "catches": m["rent_evasion_catches_total"],
            "tgdp": m["tax_rev_gdp_avg_pct"],
            "q1": m["eff_tax_q1_avg_pct"],
            "q5": m["eff_tax_q5_avg_pct"],
            "q5q1": m["tax_q5_minus_q1_avg_pp"],
            "ubi": m["real_ubi_per_adult_avg"],
            "pdebt": m["pub_debt_gdp_end_pct"],
            "gini": m["wealth_gini_end"],
            "gini_avg": m["wealth_gini_avg"],
            "top1": m["top1_wealth_share_end_pct"],
            "top10": m["top10_wealth_share_end_pct"],
            "rent": m["rent_price_ann_end_usd"],
            "own": m["homeownership_end_pct"],
            "out_y": m["real_output_per_adult_end"],
            "ess_y": m["real_gdp_essentials_pa_end"],
            "tfp": m["mean_tfp_end"],
            "med_tfp": m["med_frontier_tfp_end"],
            "le_end": m["le_end_yrs"],
            "le_med": m["le_median_yrs"],
            "souls": m["souls_end"],
            "fam": m["famine_quarters"],
            "kin": m["kin_transfers_total_cnt"],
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
<title>Experiment 12 — Landlord Rent Tax Evasion vs. Source-Withheld Flat Tax (Clean v6.0)</title>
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
  .badge.rose { color: #fb7185; border-color: rgba(251,113,133,0.42); background: rgba(251,113,133,0.09); }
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
  .kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(215px, 1fr)); gap: 10px; }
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
  .callout.rose { background: rgba(244,63,94,0.09); border-left-color: #f43f5e; }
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
        <h1>Experiment 12 — Landlord Rent Tax Evasion vs. Source-Withheld Flat Tax (Clean v6.0)</h1>
        <div class="sub">
          9-Cell Paired Century Study (27 Worlds × 400q = 10,800q) · Clean v6.0 Baseline (Omniscient Private Charity Removed · Kin Sharing Intact · Halved Cold-Chain 0.225 / 12% Floor · 100% Off-the-Books P2P Services &amp; Illegal Vice · NGDP Level 4% · RRR 10% · 4 Dynamic Banks · R&amp;D 1.0×)
        </div>
        <div class="badges" id="headerBadges"></div>
      </div>
    </div>

    <div class="tabs" style="margin-top:12px;">
      <button class="tab-btn active" data-tab="t1">1. Cheating Disparity (Cheat − Honest)</button>
      <button class="tab-btn" data-tab="t2">2. Flat Tax vs. Cheated Graduated Tax Horse Race</button>
      <button class="tab-btn" data-tab="t3">3. Century Trajectories (Y1–Y100) &amp; Famine Check</button>
      <button class="tab-btn" data-tab="t4">4. Full 9-Cell Summary, Paired t-Tests &amp; All 27 Worlds</button>
    </div>

    <div class="arr-bar" id="cellChips"></div>

    <div class="ctrl-bar">
      <span style="font-weight:600;color:var(--muted);">Quick Filter:</span>
      <div class="pill-group" id="groupFilterGroup">
        <button class="pill-btn active" data-gf="ALL">All 9 Cells</button>
        <button class="pill-btn" data-gf="T35">35% Tax (R0–R5)</button>
        <button class="pill-btn" data-gf="T55">55% Tax (R6–R8)</button>
        <button class="pill-btn" data-gf="HORSERACE">Horse Race (Flat Honest vs Grad Cheat)</button>
        <button class="pill-btn" data-gf="CHEAT">Cheating Cells Only (R1/R3/R5/R7)</button>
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

  <!-- TAB 1: CHEATING DISPARITY -->
  <div class="tab-panel active" id="t1">
    <div class="kpi-grid" id="kpiGrid"></div>
    <div class="grid-2">
      <div class="card">
        <div class="chart-head">
          <h3>Landlord Marginal Tax Rate (%) vs. Evaded Rent Share (%)</h3>
          <span class="sub">Translucent bar = Landlord Marginal Tax Rate · Solid bar = Evaded Rent Share (%)</span>
        </div>
        <svg id="evasionRateSvg" class="bar" viewBox="0 0 640 315"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Century Fiscal Leakage: Lost Tax vs. Audit Fines &amp; Tenant Cash Discounts ($k)</h3>
          <span class="sub">Solid = Net Unrecovered Tax Leak · Striped/Mid = Audit Fines Clawed Back · Cyan = Tenant Rent Discount</span>
        </div>
        <svg id="fiscalLeakSvg" class="bar" viewBox="0 0 640 315"></svg>
      </div>
    </div>
    <div class="card">
      <div class="chart-head">
        <h3>Paired Cheating Disparity Matrix (Cheat − Honest Across Matched Seeds {101, 202, 303})</h3>
        <span class="sub">* p&lt;0.10 · ** p&lt;0.05 · *** p&lt;0.01 (Paired t-Test, df=2)</span>
      </div>
      <div class="tbl-wrap" id="disparityTableWrap"></div>
    </div>
    <div class="card" style="display:flex;flex-direction:column;gap:10px;" id="disparityNotes"></div>
  </div>

  <!-- TAB 2: FLAT TAX VS CHEATED GRADUATED TAX HORSE RACE -->
  <div class="tab-panel" id="t2">
    <div class="kpi-grid" id="horseKpiGrid"></div>
    <div class="grid-2">
      <div class="card">
        <div class="chart-head">
          <h3>9-Cell Policy Horse Race Ranking</h3>
          <select id="hrBarMetricSel" class="ctrl-sel">
            <option value="tax_rev_gdp_avg_pct" selected>Tax Revenue / GDP (%)</option>
            <option value="real_output_per_adult_end">Real Output / Adult (Y100)</option>
            <option value="real_gdp_essentials_pa_end">Essentials-Real GDP / Adult (Y100)</option>
            <option value="le_end_yrs">Period Life Expectancy (Y100 yrs)</option>
            <option value="le_median_yrs">Century Median Life Expectancy (yrs)</option>
            <option value="souls_end">Year-100 Population (Souls)</option>
            <option value="famine_quarters">Century Famine Quarters (No Charity)</option>
            <option value="wealth_gini_end">Wealth Gini (Y100)</option>
            <option value="top1_wealth_share_end_pct">Top-1% Wealth Share (Y100 %)</option>
            <option value="tax_q5_minus_q1_avg_pp">Realized Q5 − Q1 Tax Spread (pp)</option>
            <option value="real_ubi_per_adult_avg">Real Zero-Debt UBI / Adult ($/q)</option>
            <option value="rent_price_ann_end_usd">Annual Market Rent (Y100 $)</option>
            <option value="homeownership_end_pct">Homeownership Rate (Y100 %)</option>
            <option value="mean_tfp_end">Mean Economy TFP (Y100 ×)</option>
            <option value="med_frontier_tfp_end">Medicine Frontier TFP (Y100 ×)</option>
            <option value="bank_failures_total">Century Bank Failures</option>
          </select>
        </div>
        <svg id="hrBarSvg" class="bar" viewBox="0 0 640 315"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Equity vs. Prosperity / Fiscal Frontier (All 9 Cells)</h3>
          <div class="pill-group" id="scatterModeGroup">
            <button class="pill-btn active" data-sm="gini_out">Gini vs Real Y/Ad</button>
            <button class="pill-btn" data-sm="gini_le">Gini vs LE (y)</button>
            <button class="pill-btn" data-sm="tgdp_out">Tax/GDP vs Real Y/Ad</button>
          </div>
        </div>
        <svg id="frontierSvg" class="bar" viewBox="0 0 640 315"></svg>
      </div>
    </div>
    <div class="card">
      <div class="chart-head">
        <h3>Direct Head-to-Head Horse Race: Source-Withheld Flat Tax vs. Cheated Graduated Tax</h3>
        <span class="sub">Matched-seed paired differences (Treatment − Control) with df=2 paired t-test p-values</span>
      </div>
      <div class="tbl-wrap" id="horseRaceTableWrap"></div>
    </div>
    <div class="card" style="display:flex;flex-direction:column;gap:10px;" id="horseNotes"></div>
  </div>

  <!-- TAB 3: CENTURY TRAJECTORIES -->
  <div class="tab-panel" id="t3">
    <div class="grid-2">
      <div class="card">
        <div class="chart-head">
          <h3>Rent Tax Evasion &amp; Enforcement Dynamics (Y1–Y100)</h3>
          <div class="pill-group" id="evLineGroup">
            <button class="pill-btn active" data-el="rent_evaded_share_pct">Evaded %</button>
            <button class="pill-btn" data-el="landlord_marg_tax_pct">LL MargTax %</button>
            <button class="pill-btn" data-el="rent_tax_lost_yr_k">Lost Tax $k/y</button>
            <button class="pill-btn" data-el="rent_fines_yr_k">Fines $k/y</button>
            <button class="pill-btn" data-el="rent_discount_yr_k">Discount $k/y</button>
          </div>
        </div>
        <svg id="chEvLine" class="chart" viewBox="0 0 640 245"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Fiscal Revenue, Progressivity &amp; Zero-Debt UBI (Y1–Y100)</h3>
          <div class="pill-group" id="fiscLineGroup">
            <button class="pill-btn active" data-fl="tax_rev_gdp_pct">Tax/GDP %</button>
            <button class="pill-btn" data-fl="tax_q5_minus_q1_pp">Q5−Q1 (pp)</button>
            <button class="pill-btn" data-fl="real_ubi_pa">Real UBI</button>
            <button class="pill-btn" data-fl="pub_debt_gdp_pct">PubDebt/GDP %</button>
          </div>
        </div>
        <svg id="chFiscLine" class="chart" viewBox="0 0 640 245"></svg>
      </div>
    </div>
    <div class="grid-2">
      <div class="card">
        <div class="chart-head">
          <h3>Wealth Inequality &amp; Top-1% Concentration (Y1–Y100)</h3>
          <div class="pill-group" id="ineqLineGroup">
            <button class="pill-btn active" data-iq="wealth_gini">Wealth Gini</button>
            <button class="pill-btn" data-iq="top1_wealth_share_pct">Top-1% Share (%)</button>
          </div>
        </div>
        <svg id="chIneqLine" class="chart" viewBox="0 0 640 245"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Housing Market: Annual Rent &amp; Homeownership (Y1–Y100)</h3>
          <div class="pill-group" id="houseLineGroup">
            <button class="pill-btn active" data-hl="rent_price_ann_usd">Annual Rent ($)</button>
            <button class="pill-btn" data-hl="homeownership_pct">Homeownership (%)</button>
          </div>
        </div>
        <svg id="chHouseLine" class="chart" viewBox="0 0 640 245"></svg>
      </div>
    </div>
    <div class="grid-2">
      <div class="card">
        <div class="chart-head">
          <h3>Longevity, Population, Real Output &amp; TFP (Y1–Y100)</h3>
          <div class="pill-group" id="macroLineGroup">
            <button class="pill-btn active" data-ml="le_yrs">Period LE (y)</button>
            <button class="pill-btn" data-ml="souls">Souls</button>
            <button class="pill-btn" data-ml="real_out_pa">Real Y/Ad</button>
            <button class="pill-btn" data-ml="real_gdp_essentials_pa">EssGDP/Ad</button>
            <button class="pill-btn" data-ml="mean_tfp">Mean TFP</button>
          </div>
        </div>
        <svg id="chMacroLine" class="chart" viewBox="0 0 640 245"></svg>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Famine Resilience Without Omniscient Private Charity &amp; Banking</h3>
          <div class="pill-group" id="famLineGroup">
            <button class="pill-btn active" data-fm="famine_cum">Cum Famines (q)</button>
            <button class="pill-btn" data-fm="bank_failures_cum">Cum Bank Fails</button>
          </div>
        </div>
        <svg id="chFamLine" class="chart" viewBox="0 0 640 245"></svg>
      </div>
    </div>
    <div class="card" id="famineAuditNote"></div>
  </div>

  <!-- TAB 4: FULL 9-CELL SUMMARY, PAIRED T-TESTS & ALL 27 WORLDS -->
  <div class="tab-panel" id="t4">
    <div class="card">
      <div class="chart-head">
        <h3>Full 9-Cell Century Summary Table (Mean Across 3 Matched Seeds {101, 202, 303})</h3>
        <span class="sub">Zero Omniscient Private Charity ($0.00k across all 27 worlds) · Extended-Family Kin Sharing Intact</span>
      </div>
      <div class="tbl-wrap" id="summaryTableWrap"></div>
    </div>
    <div class="card">
      <div class="chart-head">
        <h3>Matched-Seed Paired t-Test Explorer (df=2)</h3>
        <select id="statCompSel" class="ctrl-sel">
          <option value="R1_vs_R0">R1 (35% Std Cheat) − R0 (35% Std Honest)</option>
          <option value="R3_vs_R2" selected>R3 (35% Steep Cheat) − R2 (35% Steep Honest)</option>
          <option value="R5_vs_R4">R5 (35% Flat Cheat) − R4 (35% Flat Honest)</option>
          <option value="R7_vs_R6">R7 (55% Steep Cheat) − R6 (55% Steep Honest)</option>
          <option value="R4_vs_R1">R4 (35% Flat Honest) − R1 (35% Std Cheat)</option>
          <option value="R4_vs_R3">R4 (35% Flat Honest) − R3 (35% Steep Cheat)</option>
          <option value="R5_vs_R3">R5 (35% Flat Cheat) − R3 (35% Steep Cheat)</option>
          <option value="R8_vs_R7">R8 (55% Flat Honest) − R7 (55% Steep Cheat)</option>
          <option value="R3_vs_R1">R3 (35% Steep Cheat) − R1 (35% Std Cheat)</option>
          <option value="R7_vs_R3">R7 (55% Steep Cheat) − R3 (35% Steep Cheat)</option>
          <option value="R2_vs_R0">R2 (35% Steep Honest) − R0 (35% Std Honest)</option>
          <option value="R4_vs_R0">R4 (35% Flat Honest) − R0 (35% Std Honest)</option>
          <option value="R8_vs_R6">R8 (55% Flat Honest) − R6 (55% Steep Honest)</option>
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
        <h3>All 27 Individual Century Worlds (Click Any Column Header to Sort)</h3>
        <select id="worldFilterSel" class="ctrl-sel">
          <option value="ALL" selected>All 27 Worlds</option>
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
  hrBarMetric: 'tax_rev_gdp_avg_pct',
  scatterMode: 'gini_out',
  evLine: 'rent_evaded_share_pct',
  fiscLine: 'tax_rev_gdp_pct',
  ineqLine: 'wealth_gini',
  houseLine: 'rent_price_ann_usd',
  macroLine: 'le_yrs',
  famLine: 'famine_cum',
  statComp: 'R3_vs_R2',
  cpYear: 'Y100',
  worldFilter: 'ALL',
  worldSortKey: 'ev_pct',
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

function renderBadges() {
  const integ = D.meta.integrity || {};
  const txM = ((integ.total_tx || 0) / 1e6).toFixed(1);
  document.getElementById('headerBadges').innerHTML = `
    <span class="badge ok">${D.meta.n_ok}/${D.meta.n_worlds} Century Worlds OK · 0 Crashes</span>
    <span class="badge ok">Max SFC Drift $${fmt((integ.max_sfc_drift_cents || 0) / 100, 2)} · ${txM}M Zero-Sum Tx</span>
    <span class="badge cyan">NaN/Inf: ${integ.nan_inf_count || 0} · Zombie Banks: ${integ.zombie_bank_qtrs || 0} · Ghosts: ${integ.ghost_zombie_qtrs || 0}</span>
    <span class="badge gold">Private Charity Max: $${fmt(integ.private_charity_max_k || 0, 2)}k (Removed · Kin Intact)</span>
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

function renderTab1() {
  const r0 = D.cells['R0_t35_std_honest'].m, r1 = D.cells['R1_t35_std_cheat'].m;
  const r2 = D.cells['R2_t35_steep_honest'].m, r3 = D.cells['R3_t35_steep_cheat'].m;
  const r4 = D.cells['R4_t35_flat_honest'].m, r5 = D.cells['R5_t35_flat_cheat'].m;
  const r6 = D.cells['R6_t55_steep_honest'].m, r7 = D.cells['R7_t55_steep_cheat'].m;
  const st32 = D.stats['R3_vs_R2'] || {};
  const st76 = D.stats['R7_vs_R6'] || {};
  const st10 = D.stats['R1_vs_R0'] || {};
  const st54 = D.stats['R5_vs_R4'] || {};

  document.getElementById('kpiGrid').innerHTML = `
    <div class="kpi">
      <div class="k-lbl">Evaded Rent Escalation (Flat → Steep)</div>
      <div class="k-val" style="color:#f87171;">${fmt(r5.rent_evaded_share_pct, 1)}% → ${fmt(r3.rent_evaded_share_pct, 1)}% → ${fmt(r7.rent_evaded_share_pct, 1)}%</div>
      <div class="k-note">35% Flat (${fmt(r5.landlord_marg_tax_avg_pct, 1)}% mg) · 35% Std ${fmt(r1.rent_evaded_share_pct, 1)}% · 35% Steep · 55% Steep</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Century Tax Lost vs. Audit Fines (55% Steep)</div>
      <div class="k-val" style="color:#fbbf24;">$${fmt(r7.rent_tax_lost_cum_k, 0)}k <span style="font-size:0.78rem">(Fines $${fmt(r7.rent_evasion_fines_cum_k, 0)}k)</span></div>
      <div class="k-note">35% Steep: $${fmt(r3.rent_tax_lost_cum_k, 0)}k lost vs $${fmt(r3.rent_evasion_fines_cum_k, 0)}k fines · 35% Std: $${fmt(r1.rent_tax_lost_cum_k, 0)}k</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Progressivity Erosion Δ(Q5 − Q1)</div>
      <div class="k-val neg">${st76.tax_q5_minus_q1_avg_pp ? sgn(st76.tax_q5_minus_q1_avg_pp[0], 2) : '—'}pp <span style="font-size:0.78rem">(55% Steep)</span></div>
      <div class="k-note">35% Steep: ${st32.tax_q5_minus_q1_avg_pp ? sgn(st32.tax_q5_minus_q1_avg_pp[0], 2) : '—'}pp ${st32.tax_q5_minus_q1_avg_pp ? pStars(st32.tax_q5_minus_q1_avg_pp[2]) : ''} · 35% Std: ${st10.tax_q5_minus_q1_avg_pp ? sgn(st10.tax_q5_minus_q1_avg_pp[0], 2) : '—'}pp</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Tax/GDP Leakage (Cheat − Honest)</div>
      <div class="k-val neg">${st76.tax_rev_gdp_avg_pct ? sgn(st76.tax_rev_gdp_avg_pct[0], 2) : '—'}pp <span style="font-size:0.78rem">(55% Steep)</span></div>
      <div class="k-note">35% Steep: ${st32.tax_rev_gdp_avg_pct ? sgn(st32.tax_rev_gdp_avg_pct[0], 2) : '—'}pp · 35% Std: ${st10.tax_rev_gdp_avg_pct ? sgn(st10.tax_rev_gdp_avg_pct[0], 2) : '—'}pp · 35% Flat: ${st54.tax_rev_gdp_avg_pct ? sgn(st54.tax_rev_gdp_avg_pct[0], 2) : '—'}pp</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Wealth Gini &amp; Top-1% Shift (55% Steep)</div>
      <div class="k-val">${st76.wealth_gini_end ? sgn(st76.wealth_gini_end[0], 3) : '—'} Gini · ${st76.top1_wealth_share_end_pct ? sgn(st76.top1_wealth_share_end_pct[0], 1) : '—'}pp T1</div>
      <div class="k-note">35% Steep: ${st32.wealth_gini_end ? sgn(st32.wealth_gini_end[0], 3) : '—'} Gini, ${st32.top1_wealth_share_end_pct ? sgn(st32.top1_wealth_share_end_pct[0], 1) : '—'}pp T1</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Tenant Cash-Under-Table Rent Discount</div>
      <div class="k-val" style="color:#38bdf8;">$${fmt(r7.rent_discount_cum_k, 0)}k <span style="font-size:0.78rem">(${fmt(r7.rent_discount_share_pct, 1)}%)</span></div>
      <div class="k-note">35% Steep: $${fmt(r3.rent_discount_cum_k, 0)}k (${fmt(r3.rent_discount_share_pct, 1)}%) · 35% Flat: $${fmt(r5.rent_discount_cum_k, 0)}k (${fmt(r5.rent_discount_share_pct, 1)}%)</div>
    </div>
  `;

  // Chart 1: Landlord Marginal Tax vs Evaded Rent Share
  const svg1 = document.getElementById('evasionRateSvg');
  const cids = D.cell_order.filter(cid => state.visible.has(cid));
  const W = 640, H = 315, padL = 148, padR = 128, padT = 16, padB = 26;
  const maxV1 = 100;
  const stepY = (H - padT - padB) / Math.max(1, cids.length);
  const bh = Math.min(22, stepY - 6);
  const xOf1 = v => padL + (Math.max(0, v) / maxV1) * (W - padL - padR);
  let h1 = '';
  for (let g = 0; g <= 4; g++) {
    const gv = g * 25;
    const gx = xOf1(gv);
    h1 += `<line x1="${gx}" y1="${padT}" x2="${gx}" y2="${H - padB}" stroke="rgba(148,163,184,0.14)" stroke-dasharray="3,3"/>`;
    h1 += `<text x="${gx}" y="${H - 8}" fill="#94a3b8" font-size="10" text-anchor="middle" font-family="ui-monospace,monospace">${gv}%</text>`;
  }
  cids.forEach((cid, i) => {
    const c = D.cells[cid], m = c.m;
    const cy = padT + i * stepY + stepY / 2;
    const xMg = xOf1(m.landlord_marg_tax_avg_pct);
    const xEv = xOf1(m.rent_evaded_share_pct);
    h1 += `<text x="${padL - 8}" y="${cy + 3.5}" fill="#e2e8f0" font-size="10.5" text-anchor="end" font-weight="600">${c.short}</text>`;
    h1 += `<rect x="${padL}" y="${cy - bh / 2}" width="${Math.max(2, xMg - padL)}" height="${bh}" rx="3" fill="${c.color}" fill-opacity="0.22" stroke="${c.color}" stroke-width="1"/>`;
    if (m.rent_evaded_share_pct > 0.1) {
      h1 += `<rect x="${padL}" y="${cy - bh / 2 + 2}" width="${Math.max(2, xEv - padL)}" height="${Math.max(4, bh - 4)}" rx="3" fill="${c.color}" fill-opacity="0.92"/>`;
    }
    const maxEnd = Math.max(xMg, xEv);
    h1 += `<text x="${maxEnd + 6}" y="${cy + 3.5}" fill="#f1f5f9" font-size="9.8" font-family="ui-monospace,monospace" font-weight="700">Ev ${fmt(m.rent_evaded_share_pct, 1)}% · Mg ${fmt(m.landlord_marg_tax_avg_pct, 1)}%</text>`;
  });
  svg1.innerHTML = h1;

  // Chart 2: Fiscal Leakage (Lost Tax vs Audit Fines vs Tenant Discount) for Cheating Cells
  const svg2 = document.getElementById('fiscalLeakSvg');
  const cheatIds = ['R5_t35_flat_cheat', 'R1_t35_std_cheat', 'R3_t35_steep_cheat', 'R7_t55_steep_cheat'];
  const maxV2 = Math.max(100, ...cheatIds.map(id => {
    const m = D.cells[id].m;
    return Math.max(m.rent_tax_lost_cum_k, m.rent_discount_cum_k);
  })) * 1.18;
  const xOf2 = v => padL + (Math.max(0, v) / maxV2) * (W - padL - padR);
  const stepY2 = (H - padT - padB) / cheatIds.length;
  let h2 = '';
  for (let g = 0; g <= 4; g++) {
    const gv = (maxV2 * g) / 4;
    const gx = xOf2(gv);
    h2 += `<line x1="${gx}" y1="${padT}" x2="${gx}" y2="${H - padB}" stroke="rgba(148,163,184,0.14)" stroke-dasharray="3,3"/>`;
    h2 += `<text x="${gx}" y="${H - 8}" fill="#94a3b8" font-size="10" text-anchor="middle" font-family="ui-monospace,monospace">$${fmt(gv, 0)}k</text>`;
  }
  cheatIds.forEach((cid, i) => {
    const c = D.cells[cid], m = c.m;
    const yTop = padT + i * stepY2 + 8;
    const barH = Math.min(18, (stepY2 - 22) / 2);
    const netLeak = Math.max(0, m.rent_tax_lost_cum_k - m.rent_evasion_fines_cum_k);
    const xNet = xOf2(netLeak);
    const xTot = xOf2(m.rent_tax_lost_cum_k);
    const xDisc = xOf2(m.rent_discount_cum_k);
    h2 += `<text x="${padL - 8}" y="${yTop + barH + 2}" fill="#e2e8f0" font-size="10.5" text-anchor="end" font-weight="600">${c.short}</text>`;
    // Row 1: Net Unrecovered Tax Leak + Fines Recovered = Gross Tax Lost
    h2 += `<rect x="${padL}" y="${yTop}" width="${Math.max(2, xNet - padL)}" height="${barH}" rx="3" fill="#f43f5e" fill-opacity="0.88"/>`;
    if (xTot > xNet) {
      h2 += `<rect x="${xNet}" y="${yTop}" width="${Math.max(2, xTot - xNet)}" height="${barH}" rx="3" fill="#fbbf24" fill-opacity="0.88"/>`;
    }
    h2 += `<text x="${xTot + 5}" y="${yTop + barH - 4}" fill="#f1f5f9" font-size="9.5" font-family="ui-monospace,monospace">Lost $${fmt(m.rent_tax_lost_cum_k, 0)}k (Fine $${fmt(m.rent_evasion_fines_cum_k, 0)}k)</text>`;
    // Row 2: Tenant Cash Rent Discount
    const y2 = yTop + barH + 5;
    h2 += `<rect x="${padL}" y="${y2}" width="${Math.max(2, xDisc - padL)}" height="${barH}" rx="3" fill="#38bdf8" fill-opacity="0.85"/>`;
    h2 += `<text x="${xDisc + 5}" y="${y2 + barH - 4}" fill="#7dd3fc" font-size="9.5" font-family="ui-monospace,monospace">Tenant Disc $${fmt(m.rent_discount_cum_k, 0)}k (${fmt(m.rent_discount_share_pct, 1)}%)</text>`;
  });
  svg2.innerHTML = h2;

  // Paired Disparity Table
  const pairs = [
    ['35% Flat (p=0.0): R5 − R4', 'R5_vs_R4', 'R5_t35_flat_cheat'],
    ['35% Std (p=1.0): R1 − R0', 'R1_vs_R0', 'R1_t35_std_cheat'],
    ['35% Steep (p=2.0): R3 − R2', 'R3_vs_R2', 'R3_t35_steep_cheat'],
    ['55% Steep (p=2.0): R7 − R6', 'R7_vs_R6', 'R7_t55_steep_cheat'],
  ];
  const pCell = (st, mk, dec, invertGood = false) => {
    if (!st[mk]) return '—';
    const [d, , p] = st[mk];
    const cls = invertGood ? (d <= 0 ? 'pos' : 'neg') : (d >= 0 ? 'pos' : 'neg');
    return `<span class="${cls}">${sgn(d, dec)}</span> ${pStars(p)}`;
  };
  let dt = '<table><thead><tr><th>Paired Regime (Cheat − Honest)</th><th>Evaded %</th><th>LL MgTax</th><th>Lost Tax $k</th><th>Fines $k</th><th>Tenant Disc $k</th><th>Δ Tax/GDP</th><th>Δ Q5−Q1 pp</th><th>Δ Real UBI</th><th>Δ Gini</th><th>Δ Top-1%</th><th>Δ Ann Rent $</th><th>Δ Homeown</th><th>Δ Real Y/Ad</th><th>Δ LE (y)</th><th>Δ Souls</th></tr></thead><tbody>';
  pairs.forEach(([lbl, sk, cidC]) => {
    const st = D.stats[sk] || {};
    const c = D.cells[cidC], m = c.m;
    dt += `<tr>
      <td><span class="arr-dot" style="background:${c.color};margin-right:6px;"></span><strong>${lbl}</strong></td>
      <td><strong>${fmt(m.rent_evaded_share_pct, 1)}%</strong></td>
      <td>${fmt(m.landlord_marg_tax_avg_pct, 1)}%</td>
      <td class="neg">$${fmt(m.rent_tax_lost_cum_k, 0)}k</td>
      <td style="color:#fbbf24;">$${fmt(m.rent_evasion_fines_cum_k, 0)}k</td>
      <td style="color:#38bdf8;">$${fmt(m.rent_discount_cum_k, 0)}k</td>
      <td>${pCell(st, 'tax_rev_gdp_avg_pct', 2)}</td>
      <td>${pCell(st, 'tax_q5_minus_q1_avg_pp', 2)}</td>
      <td>${pCell(st, 'real_ubi_per_adult_avg', 2)}</td>
      <td>${pCell(st, 'wealth_gini_end', 3, true)}</td>
      <td>${pCell(st, 'top1_wealth_share_end_pct', 2, true)}</td>
      <td>${pCell(st, 'rent_price_ann_end_usd', 1, true)}</td>
      <td>${pCell(st, 'homeownership_end_pct', 2)}</td>
      <td>${pCell(st, 'real_output_per_adult_end', 0)}</td>
      <td>${pCell(st, 'le_end_yrs', 1)}</td>
      <td>${pCell(st, 'souls_end', 0)}</td>
    </tr>`;
  });
  dt += '</tbody></table>';
  document.getElementById('disparityTableWrap').innerHTML = dt;

  document.getElementById('disparityNotes').innerHTML = `
    <div class="callout rose">
      <strong>1. Steep Graduated Brackets Trigger Massive Endogenous Rent Evasion:</strong>
      Because landlords evaluate exact finite-difference marginal tax rates at their actual income bracket against modest random audits (<span class="mono">p_audit = min(22%, 4% + 8%·police_ratio)</span>, <span class="mono">2.5×</span> fine, <span class="mono">6%</span> collusion cost), rent cheating escalates monotonically with bracket steepness: from <span class="mono">${fmt(r5.rent_evaded_share_pct, 1)}%</span> under 35% Flat (<span class="mono">${fmt(r5.landlord_marg_tax_avg_pct, 1)}%</span> marginal rate) to <span class="mono">${fmt(r1.rent_evaded_share_pct, 1)}%</span> under 35% Standard, <span class="mono">${fmt(r3.rent_evaded_share_pct, 1)}%</span> under 35% Steep, and <span class="mono">${fmt(r7.rent_evaded_share_pct, 1)}%</span> under 55% Steep (<span class="mono">${fmt(r7.landlord_marg_tax_avg_pct, 1)}%</span> marginal rate)!
    </div>
    <div class="callout gold">
      <strong>2. Realized Progressivity Erosion &amp; Revenue Leakage:</strong>
      Even after stochastic audit fines claw back roughly a quarter-to-third of evaded tax (<span class="mono">$${fmt(r3.rent_evasion_fines_cum_k, 0)}k</span> vs <span class="mono">$${fmt(r3.rent_tax_lost_cum_k, 0)}k</span> lost at 35% Steep; <span class="mono">$${fmt(r7.rent_evasion_fines_cum_k, 0)}k</span> vs <span class="mono">$${fmt(r7.rent_tax_lost_cum_k, 0)}k</span> at 55% Steep), cheating erodes realized <span class="mono">Q5 − Q1</span> progressivity by <span class="mono">${st10.tax_q5_minus_q1_avg_pp ? sgn(st10.tax_q5_minus_q1_avg_pp[0], 2) : '—'}pp</span> (35% Std), <span class="mono">${st32.tax_q5_minus_q1_avg_pp ? sgn(st32.tax_q5_minus_q1_avg_pp[0], 2) : '—'}pp</span> (35% Steep, p=${st32.tax_q5_minus_q1_avg_pp ? pStr(st32.tax_q5_minus_q1_avg_pp[2]) : '—'}), and <span class="mono">${st76.tax_q5_minus_q1_avg_pp ? sgn(st76.tax_q5_minus_q1_avg_pp[0], 2) : '—'}pp</span> (55% Steep, p=${st76.tax_q5_minus_q1_avg_pp ? pStr(st76.tax_q5_minus_q1_avg_pp[2]) : '—'})—and even turns 35% Flat slightly regressive (<span class="mono">${fmt(r5.tax_q5_minus_q1_avg_pp, 2)}pp</span>) when landlords evade while wage earners cannot!
    </div>
    <div class="callout">
      <strong>3. Tenant Cash-Under-the-Table Rent-Discount Pass-Through:</strong>
      Landlords share 30% of net expected evasion gains as an off-the-books cash discount (capped at 18%), transferring <span class="mono">$${fmt(r5.rent_discount_cum_k, 0)}k</span> (${fmt(r5.rent_discount_share_pct, 1)}% of gross rent, 35% Flat), <span class="mono">$${fmt(r1.rent_discount_cum_k, 0)}k</span> (${fmt(r1.rent_discount_share_pct, 1)}%, 35% Std), <span class="mono">$${fmt(r3.rent_discount_cum_k, 0)}k</span> (${fmt(r3.rent_discount_share_pct, 1)}%, 35% Steep), and <span class="mono">$${fmt(r7.rent_discount_cum_k, 0)}k</span> (${fmt(r7.rent_discount_share_pct, 1)}%, 55% Steep) directly back to consenting renters over the century.
    </div>
  `;
}

function renderTab2() {
  const r4 = D.cells['R4_t35_flat_honest'].m, r1 = D.cells['R1_t35_std_cheat'].m, r3 = D.cells['R3_t35_steep_cheat'].m;
  const r8 = D.cells['R8_t55_flat_honest'].m, r7 = D.cells['R7_t55_steep_cheat'].m;
  const s41 = D.stats['R4_vs_R1'] || {}, s43 = D.stats['R4_vs_R3'] || {}, s87 = D.stats['R8_vs_R7'] || {};

  document.getElementById('horseKpiGrid').innerHTML = `
    <div class="kpi">
      <div class="k-lbl">35% Flat Honest vs. 35% Steep Cheat: Tax/GDP</div>
      <div class="k-val">${fmt(r4.tax_rev_gdp_avg_pct, 2)}% vs ${fmt(r3.tax_rev_gdp_avg_pct, 2)}%</div>
      <div class="k-note">Δ = ${s43.tax_rev_gdp_avg_pct ? sgn(s43.tax_rev_gdp_avg_pct[0], 2) : '—'}pp · p=${s43.tax_rev_gdp_avg_pct ? pStr(s43.tax_rev_gdp_avg_pct[2]) : '—'} ${s43.tax_rev_gdp_avg_pct ? pStars(s43.tax_rev_gdp_avg_pct[2]) : ''}</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">35% Flat Honest vs. 35% Steep Cheat: Real Y/Ad</div>
      <div class="k-val">$${fmt(r4.real_output_per_adult_end, 0)} vs $${fmt(r3.real_output_per_adult_end, 0)}</div>
      <div class="k-note">Δ = ${s43.real_output_per_adult_end ? sgn(s43.real_output_per_adult_end[0], 0) : '—'} · EssGDP: $${fmt(r4.real_gdp_essentials_pa_end, 0)} vs $${fmt(r3.real_gdp_essentials_pa_end, 0)}</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">35% Flat Honest vs. 35% Steep Cheat: LE &amp; Souls</div>
      <div class="k-val">${fmt(r4.le_end_yrs, 1)}y vs ${fmt(r3.le_end_yrs, 1)}y</div>
      <div class="k-note">Souls: ${fmt(r4.souls_end, 0)} vs ${fmt(r3.souls_end, 0)} · Fam: ${fmt(r4.famine_quarters, 1)}q vs ${fmt(r3.famine_quarters, 1)}q</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">55% Flat Honest vs. 55% Steep Cheat: Tax/GDP</div>
      <div class="k-val">${fmt(r8.tax_rev_gdp_avg_pct, 2)}% vs ${fmt(r7.tax_rev_gdp_avg_pct, 2)}%</div>
      <div class="k-note">Δ = ${s87.tax_rev_gdp_avg_pct ? sgn(s87.tax_rev_gdp_avg_pct[0], 2) : '—'}pp · p=${s87.tax_rev_gdp_avg_pct ? pStr(s87.tax_rev_gdp_avg_pct[2]) : '—'} ${s87.tax_rev_gdp_avg_pct ? pStars(s87.tax_rev_gdp_avg_pct[2]) : ''}</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">55% Flat Honest vs. 55% Steep Cheat: Real Y/Ad &amp; LE</div>
      <div class="k-val">$${fmt(r8.real_output_per_adult_end, 0)} vs $${fmt(r7.real_output_per_adult_end, 0)}</div>
      <div class="k-note">LE: ${fmt(r8.le_end_yrs, 1)}y vs ${fmt(r7.le_end_yrs, 1)}y · Souls: ${fmt(r8.souls_end, 0)} vs ${fmt(r7.souls_end, 0)}</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Wealth Gini Tradeoff (Flat Honest vs. Steep Cheat)</div>
      <div class="k-val">${fmt(r4.wealth_gini_end, 3)} vs ${fmt(r3.wealth_gini_end, 3)} <span style="font-size:0.75rem">(35%)</span></div>
      <div class="k-note">55%: ${fmt(r8.wealth_gini_end, 3)} vs ${fmt(r7.wealth_gini_end, 3)} · Top-1%: ${fmt(r8.top1_wealth_share_end_pct, 1)}% vs ${fmt(r7.top1_wealth_share_end_pct, 1)}%</div>
    </div>
  `;

  // Bar Chart
  const svgB = document.getElementById('hrBarSvg');
  const mk = state.hrBarMetric;
  const rows = D.cell_order.filter(cid => state.visible.has(cid)).map(cid => ({
    cid, lbl: D.cells[cid].short, color: D.cells[cid].color,
    val: Number(D.cells[cid].m[mk] || 0),
    sd: Number(D.cells[cid].sd[mk] || 0),
  }));
  const W = 640, H = 315, padL = 148, padR = 84, padT = 16, padB = 26;
  const minV = Math.min(0, ...rows.map(r => r.val - r.sd * 0.2));
  const maxV = Math.max(1e-6, ...rows.map(r => r.val + r.sd * 0.35)) * 1.12;
  const stepY = (H - padT - padB) / Math.max(1, rows.length);
  const bh = Math.min(22, stepY - 5);
  const xOf = v => padL + ((v - minV) / Math.max(1e-6, maxV - minV)) * (W - padL - padR);
  const xZero = xOf(0);
  let hb = '';
  for (let g = 0; g <= 4; g++) {
    const gv = minV + ((maxV - minV) * g) / 4;
    const gx = xOf(gv);
    hb += `<line x1="${gx}" y1="${padT}" x2="${gx}" y2="${H - padB}" stroke="rgba(148,163,184,0.14)" stroke-dasharray="3,3"/>`;
    hb += `<text x="${gx}" y="${H - 8}" fill="#94a3b8" font-size="10" text-anchor="middle" font-family="ui-monospace,monospace">${Math.abs(gv) >= 100 ? fmt(gv, 0) : fmt(gv, 1)}</text>`;
  }
  if (minV < 0) {
    hb += `<line x1="${xZero}" y1="${padT}" x2="${xZero}" y2="${H - padB}" stroke="rgba(248,250,252,0.45)" stroke-width="1"/>`;
  }
  rows.forEach((r, i) => {
    const cy = padT + i * stepY + stepY / 2;
    const xv = xOf(r.val);
    const bx = Math.min(xZero, xv), bw = Math.max(2, Math.abs(xv - xZero));
    const isMoney = mk.includes('gdp_ess') || mk.includes('output') || mk.includes('rent_price') || mk.includes('ubi');
    const isPct = mk.includes('pct');
    const isTfp = mk.includes('tfp');
    const isGini = mk.includes('gini');
    const valStr = isMoney ? '$' + fmt(r.val, mk.includes('ubi') ? 1 : 0) : (isPct ? fmt(r.val, 1) + '%' : (isTfp ? fmt(r.val, 2) + '×' : (isGini ? fmt(r.val, 3) : fmt(r.val, 1))));
    hb += `<text x="${padL - 8}" y="${cy + 3.5}" fill="#e2e8f0" font-size="10.5" text-anchor="end" font-weight="600">${r.lbl}</text>`;
    hb += `<rect x="${bx}" y="${cy - bh / 2}" width="${bw}" height="${bh}" rx="3" fill="${r.color}" fill-opacity="0.88"/>`;
    if (r.sd > 0) {
      hb += `<line x1="${xOf(Math.max(minV, r.val - r.sd))}" y1="${cy}" x2="${xOf(Math.min(maxV, r.val + r.sd))}" y2="${cy}" stroke="#f8fafc" stroke-width="1.3" opacity="0.6"/>`;
    }
    hb += `<text x="${Math.max(xZero, xv) + 6}" y="${cy + 3.5}" fill="#f1f5f9" font-size="10" font-family="ui-monospace,monospace" font-weight="700">${valStr}</text>`;
  });
  svgB.innerHTML = hb;

  // Scatter Frontier
  const svgS = document.getElementById('frontierSvg');
  const sm = state.scatterMode;
  const xKey = sm === 'tgdp_out' ? 'tax_rev_gdp_avg_pct' : 'wealth_gini_end';
  const yKey = sm === 'gini_le' ? 'le_end_yrs' : 'real_output_per_adult_end';
  const xLbl = sm === 'tgdp_out' ? 'Century Mean Tax/GDP (%)' : 'Year-100 Wealth Gini (Lower = More Equal)';
  const yLbl = sm === 'gini_le' ? 'Year-100 Period Life Expectancy (yrs)' : 'Year-100 Real Output / Adult ($)';
  const pts = D.cell_order.filter(cid => state.visible.has(cid)).map(cid => ({
    cid, short: D.cells[cid].short.split(' · ')[0], color: D.cells[cid].color, ev: D.cells[cid].ev,
    x: Number(D.cells[cid].m[xKey] || 0), y: Number(D.cells[cid].m[yKey] || 0),
  }));
  const spL = 62, spR = 26, spT = 18, spB = 40;
  let xMin = Math.min(...pts.map(p => p.x)), xMax = Math.max(...pts.map(p => p.x));
  let yMin = Math.min(...pts.map(p => p.y)), yMax = Math.max(...pts.map(p => p.y));
  const dx = Math.max(0.02, (xMax - xMin) * 0.16), dy = Math.max(1, (yMax - yMin) * 0.16);
  xMin -= dx; xMax += dx; yMin -= dy; yMax += dy;
  const sx = v => spL + ((v - xMin) / (xMax - xMin)) * (W - spL - spR);
  const sy = v => spT + (1 - (v - yMin) / (yMax - yMin)) * (H - spT - spB);
  let hs = '';
  for (let g = 0; g <= 4; g++) {
    const gxV = xMin + ((xMax - xMin) * g) / 4;
    const gyV = yMin + ((yMax - yMin) * g) / 4;
    const gx = sx(gxV), gy = sy(gyV);
    hs += `<line x1="${gx}" y1="${spT}" x2="${gx}" y2="${H - spB}" stroke="rgba(148,163,184,0.12)" stroke-dasharray="3,3"/>`;
    hs += `<line x1="${spL}" y1="${gy}" x2="${W - spR}" y2="${gy}" stroke="rgba(148,163,184,0.12)" stroke-dasharray="3,3"/>`;
    hs += `<text x="${gx}" y="${H - spB + 14}" fill="#94a3b8" font-size="9.8" text-anchor="middle" font-family="ui-monospace,monospace">${xKey === 'wealth_gini_end' ? fmt(gxV, 2) : fmt(gxV, 1) + '%'}</text>`;
    hs += `<text x="${spL - 6}" y="${gy + 3.5}" fill="#94a3b8" font-size="9.8" text-anchor="end" font-family="ui-monospace,monospace">${yKey === 'le_end_yrs' ? fmt(gyV, 1) : fmt(gyV, 0)}</text>`;
  }
  hs += `<text x="${(spL + W - spR) / 2}" y="${H - 6}" fill="#cbd5e1" font-size="10.5" text-anchor="middle" font-weight="600">${xLbl}</text>`;
  hs += `<text x="14" y="${(spT + H - spB) / 2}" fill="#cbd5e1" font-size="10.5" text-anchor="middle" font-weight="600" transform="rotate(-90 14 ${(spT + H - spB) / 2})">${yLbl}</text>`;
  // Draw arrows connecting Honest -> Cheat pairs
  [['R0_t35_std_honest','R1_t35_std_cheat'],['R2_t35_steep_honest','R3_t35_steep_cheat'],['R4_t35_flat_honest','R5_t35_flat_cheat'],['R6_t55_steep_honest','R7_t55_steep_cheat']].forEach(([a, b]) => {
    if (state.visible.has(a) && state.visible.has(b)) {
      const pa = D.cells[a].m, pb = D.cells[b].m;
      hs += `<line x1="${sx(pa[xKey])}" y1="${sy(pa[yKey])}" x2="${sx(pb[xKey])}" y2="${sy(pb[yKey])}" stroke="rgba(248,250,252,0.28)" stroke-width="1.3" stroke-dasharray="3,3"/>`;
    }
  });
  pts.forEach(p => {
    const px = sx(p.x), py = sy(p.y);
    hs += `<circle cx="${px}" cy="${py}" r="${p.ev ? 7 : 6}" fill="${p.color}" fill-opacity="${p.ev ? 0.95 : 0.78}" stroke="${p.ev ? '#f8fafc' : '#0b101b'}" stroke-width="${p.ev ? 1.8 : 1.2}"/>`;
    hs += `<text x="${px + 9}" y="${py + 3.5}" fill="#f1f5f9" font-size="10" font-family="ui-monospace,monospace" font-weight="700">${p.short}</text>`;
  });
  svgS.innerHTML = hs;

  // Horse Race Head-to-Head Table
  const hrPairs = [
    ['35% Flat Honest (R4) vs. 35% Std Cheat (R1)', 'R4_vs_R1', '#10b981'],
    ['35% Flat Honest (R4) vs. 35% Steep Cheat (R3)', 'R4_vs_R3', '#10b981'],
    ['35% Flat Cheat (R5) vs. 35% Steep Cheat (R3)', 'R5_vs_R3', '#14b8a6'],
    ['55% Flat Honest (R8) vs. 55% Steep Cheat (R7)', 'R8_vs_R7', '#22c55e'],
  ];
  const pCell2 = (st, mk, dec, inv = false) => {
    if (!st[mk]) return '—';
    const [d, , p] = st[mk];
    const cls = inv ? (d <= 0 ? 'pos' : 'neg') : (d >= 0 ? 'pos' : 'neg');
    return `<span class="${cls}">${sgn(d, dec)}</span> ${pStars(p)}`;
  };
  let ht = '<table><thead><tr><th>Head-to-Head Matchup (Flat − Graduated Cheat)</th><th>Δ Tax/GDP</th><th>Δ Real UBI</th><th>Δ Real Y/Ad</th><th>Δ EssGDP/Ad</th><th>Δ Mean TFP</th><th>Δ MedTFP</th><th>Δ LE_end (y)</th><th>Δ Souls</th><th>Δ Famines</th><th>Δ Gini</th><th>Δ Top-1%</th><th>Δ BkFail</th></tr></thead><tbody>';
  hrPairs.forEach(([lbl, sk, col]) => {
    const st = D.stats[sk] || {};
    ht += `<tr>
      <td><span class="arr-dot" style="background:${col};margin-right:6px;"></span><strong>${lbl}</strong></td>
      <td>${pCell2(st, 'tax_rev_gdp_avg_pct', 2)}</td>
      <td>${pCell2(st, 'real_ubi_per_adult_avg', 2)}</td>
      <td>${pCell2(st, 'real_output_per_adult_end', 0)}</td>
      <td>${pCell2(st, 'real_gdp_essentials_pa_end', 0)}</td>
      <td>${pCell2(st, 'mean_tfp_end', 2)}</td>
      <td>${pCell2(st, 'med_frontier_tfp_end', 2)}</td>
      <td>${pCell2(st, 'le_end_yrs', 1)}</td>
      <td>${pCell2(st, 'souls_end', 0)}</td>
      <td>${pCell2(st, 'famine_quarters', 1, true)}</td>
      <td>${pCell2(st, 'wealth_gini_end', 3, true)}</td>
      <td>${pCell2(st, 'top1_wealth_share_end_pct', 1, true)}</td>
      <td>${pCell2(st, 'bank_failures_total', 1, true)}</td>
    </tr>`;
  });
  ht += '</tbody></table>';
  document.getElementById('horseRaceTableWrap').innerHTML = ht;

  document.getElementById('horseNotes').innerHTML = `
    <div class="callout green">
      <strong>Horse Race Verdict — Source-Withheld Flat Tax vs. Cheated Graduated Tax:</strong>
      At <strong>35% Tax</strong>, Source-Withheld Flat (<span class="mono">R4</span>) delivers <span class="mono">Tax/GDP ${fmt(r4.tax_rev_gdp_avg_pct, 2)}%</span>, <span class="mono">Real Y/Ad $${fmt(r4.real_output_per_adult_end, 0)}</span>, <span class="mono">EssGDP $${fmt(r4.real_gdp_essentials_pa_end, 0)}</span>, <span class="mono">LE ${fmt(r4.le_end_yrs, 1)}y</span>, <span class="mono">Souls ${fmt(r4.souls_end, 0)}</span>, <span class="mono">Fam ${fmt(r4.famine_quarters, 1)}q</span>, and <span class="mono">Gini ${fmt(r4.wealth_gini_end, 3)}</span> vs. Cheated Steep (<span class="mono">R3</span>: <span class="mono">${fmt(r3.tax_rev_gdp_avg_pct, 2)}%</span>, <span class="mono">$${fmt(r3.real_output_per_adult_end, 0)}</span>, <span class="mono">$${fmt(r3.real_gdp_essentials_pa_end, 0)}</span>, <span class="mono">${fmt(r3.le_end_yrs, 1)}y</span>, <span class="mono">${fmt(r3.souls_end, 0)}</span>, <span class="mono">${fmt(r3.famine_quarters, 1)}q</span>, <span class="mono">Gini ${fmt(r3.wealth_gini_end, 3)}</span>) and Cheated Standard (<span class="mono">R1</span>: <span class="mono">${fmt(r1.tax_rev_gdp_avg_pct, 2)}%</span>, <span class="mono">$${fmt(r1.real_output_per_adult_end, 0)}</span>, <span class="mono">${fmt(r1.le_end_yrs, 1)}y</span>, <span class="mono">Gini ${fmt(r1.wealth_gini_end, 3)}</span>).
      At <strong>55% Tax</strong>, Source-Withheld Flat (<span class="mono">R8</span>) records <span class="mono">Tax/GDP ${fmt(r8.tax_rev_gdp_avg_pct, 2)}%</span>, <span class="mono">Real Y/Ad $${fmt(r8.real_output_per_adult_end, 0)}</span>, <span class="mono">LE ${fmt(r8.le_end_yrs, 1)}y</span>, <span class="mono">Souls ${fmt(r8.souls_end, 0)}</span>, <span class="mono">Gini ${fmt(r8.wealth_gini_end, 3)}</span> vs. Cheated 55% Steep (<span class="mono">R7</span>: <span class="mono">${fmt(r7.tax_rev_gdp_avg_pct, 2)}%</span>, <span class="mono">$${fmt(r7.real_output_per_adult_end, 0)}</span>, <span class="mono">${fmt(r7.le_end_yrs, 1)}y</span>, <span class="mono">${fmt(r7.souls_end, 0)}</span>, <span class="mono">Gini ${fmt(r7.wealth_gini_end, 3)}</span>).
    </div>
  `;
}

function drawLineChart(svgId, fk, opts = {}) {
  const svg = document.getElementById(svgId);
  const cids = D.cell_order.filter(cid => state.visible.has(cid));
  const series = cids.map(cid => ({ cid, ev: D.cells[cid].ev, color: D.cells[cid].color, vals: getSeries(cid, fk) })).filter(s => s.vals.length > 0);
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
    const sw = s.ev ? 2.3 : 1.7;
    const dash = s.ev ? '' : ' stroke-dasharray="5,3"';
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

function renderTab3() {
  drawLineChart('chEvLine', state.evLine, { zeroMin: true });
  drawLineChart('chFiscLine', state.fiscLine, { zeroMin: state.fiscLine !== 'tax_q5_minus_q1_pp' });
  drawLineChart('chIneqLine', state.ineqLine, { zeroMin: false });
  drawLineChart('chHouseLine', state.houseLine, { zeroMin: state.houseLine === 'rent_price_ann_usd' });
  drawLineChart('chMacroLine', state.macroLine, { zeroMin: state.macroLine === 'real_out_pa' || state.macroLine === 'real_gdp_essentials_pa' });
  drawLineChart('chFamLine', state.famLine, { zeroMin: true });

  const allFam = D.cell_order.map(id => D.cells[id].m.famine_quarters);
  const avgFam = allFam.reduce((a, b) => a + b, 0) / Math.max(1, allFam.length);
  const r0 = D.cells['R0_t35_std_honest'].m;
  const maxChar = (D.meta.integrity || {}).private_charity_max_k || 0;
  document.getElementById('famineAuditNote').innerHTML = `
    <div class="callout green">
      <strong>Clean v6.0 Famine Resilience Audit (Omniscient Private Charity Stripped Out — Max Private Charity = $${fmt(maxChar, 2)}k across all 27 worlds):</strong>
      Even with omniscient stranger charity completely removed, extended-family <span class="mono">parent_id</span> kin sharing (<span class="mono">${fmt(r0.kin_transfers_total_cnt, 0)}</span> transfers/century in R0) plus the v6.0 natural agro-ecosystem (0.85q initial grain, Livestock, Heirloom Gardens, halved-slope Cold-Chain reaching <span class="mono">${fmt(r0.spoil_food_perish_end_pct, 1)}%/q</span>, Foraging, FFW) keeps century famines at <span class="mono">${fmt(r0.famine_quarters, 1)}q</span> in R0 (<span class="mono">Y1–20: ${fmt(r0.famine_y1_20, 1)}q</span>) and <span class="mono">${fmt(avgFam, 1)}q</span> mean across all 9 tax cells (27 worlds)!
      <em>(Solid trajectory lines = Rent Cheating ON; dashed lines = Honest Rent.)</em>
    </div>
  `;
}

function renderTab4() {
  let html = '<table><thead><tr><th>Cell</th><th>Evad%</th><th>LL Mg%</th><th>Lost $k</th><th>Fines $k</th><th>Disc $k</th><th>T/GDP</th><th>Q1%</th><th>Q5%</th><th>Q5−Q1</th><th>rUBI</th><th>PubD%</th><th>Gini</th><th>Top1%</th><th>Rent $</th><th>Own%</th><th>RealY/Ad</th><th>EssGDP</th><th>TFP</th><th>MedTFP</th><th>LE_end</th><th>Souls</th><th>Fam</th><th>BkF</th></tr></thead><tbody>';
  D.cell_order.forEach(cid => {
    const c = D.cells[cid], m = c.m;
    html += `<tr>
      <td><span class="arr-dot" style="background:${c.color};margin-right:6px;"></span><strong>${c.short}</strong></td>
      <td><strong>${fmt(m.rent_evaded_share_pct, 1)}%</strong></td>
      <td>${fmt(m.landlord_marg_tax_avg_pct, 1)}%</td>
      <td>$${fmt(m.rent_tax_lost_cum_k, 0)}k</td>
      <td>$${fmt(m.rent_evasion_fines_cum_k, 0)}k</td>
      <td>$${fmt(m.rent_discount_cum_k, 0)}k</td>
      <td><strong>${fmt(m.tax_rev_gdp_avg_pct, 2)}%</strong></td>
      <td>${fmt(m.eff_tax_q1_avg_pct, 1)}%</td>
      <td>${fmt(m.eff_tax_q5_avg_pct, 1)}%</td>
      <td>${sgn(m.tax_q5_minus_q1_avg_pp, 1)}pp</td>
      <td>$${fmt(m.real_ubi_per_adult_avg, 1)}</td>
      <td>${fmt(m.pub_debt_gdp_end_pct, 1)}%</td>
      <td>${fmt(m.wealth_gini_end, 3)}</td>
      <td>${fmt(m.top1_wealth_share_end_pct, 1)}%</td>
      <td>$${fmt(m.rent_price_ann_end_usd, 0)}</td>
      <td>${fmt(m.homeownership_end_pct, 1)}%</td>
      <td>$${fmt(m.real_output_per_adult_end, 0)}</td>
      <td>$${fmt(m.real_gdp_essentials_pa_end, 0)}</td>
      <td>${fmt(m.mean_tfp_end, 2)}×</td>
      <td>${fmt(m.med_frontier_tfp_end, 2)}×</td>
      <td>${fmt(m.le_end_yrs, 1)}y</td>
      <td>${fmt(m.souls_end, 0)}</td>
      <td>${fmt(m.famine_quarters, 1)}</td>
      <td>${fmt(m.bank_failures_total, 1)}</td>
    </tr>`;
  });
  html += '</tbody></table>';
  document.getElementById('summaryTableWrap').innerHTML = html;

  const compKey = state.statComp;
  const smap = D.stats[compKey] || {};
  let sHtml = `<table><thead><tr><th>Metric (${compKey})</th><th>Paired Δ (Treat − Ctrl)</th><th>t-stat</th><th>p-value</th><th>n (Pairs)</th></tr></thead><tbody>`;
  Object.keys(smap).forEach(mk => {
    const [diff, tstat, pval, nPairs] = smap[mk];
    const dec = (mk.includes('tfp') || mk.includes('gini')) ? 3 : (mk.includes('gdp_ess') || mk.includes('souls') || mk.includes('output') || mk.includes('lost') || mk.includes('fines') || mk.includes('discount') ? 1 : 2);
    const goodNeg = mk.includes('famine') || mk.includes('bank_failures') || mk.includes('gini') || mk.includes('top1') || mk.includes('pub_debt');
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
    ['rent_evaded_share_pct', 'Evad%', 1], ['tax_rev_gdp_pct', 'T/GDP%', 2], ['tax_q5_minus_q1_pp', 'Q5−Q1', 1],
    ['real_ubi_pa', 'rUBI', 1], ['wealth_gini', 'Gini', 3], ['top1_wealth_share_pct', 'Top1%', 1],
    ['rent_price_ann_usd', 'Rent$', 0], ['homeownership_pct', 'Own%', 1], ['real_out_pa', 'RealY/Ad', 0],
    ['real_gdp_essentials_pa', 'EssGDP', 0], ['mean_tfp', 'TFP', 2], ['med_tfp', 'MedTFP', 2],
    ['le_yrs', 'LE(y)', 1], ['souls', 'Souls', 0], ['famine_cum', 'Fam', 1],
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
    ['cid', 'Cell', null], ['seed', 'Seed', 0], ['ev_pct', 'Evad%', 1], ['ll_m', 'LLMg%', 1],
    ['lost', 'Lost$k', 0], ['fines', 'Fine$k', 0], ['disc', 'Disc$k', 0], ['tgdp', 'T/GDP', 2],
    ['q5q1', 'Q5−Q1', 1], ['ubi', 'rUBI', 1], ['gini', 'Gini', 3], ['top1', 'T1%', 1],
    ['rent', 'Rent$', 0], ['own', 'Own%', 1], ['out_y', 'Y/Ad', 0], ['ess_y', 'Ess/Ad', 0],
    ['tfp', 'TFP', 2], ['le_end', 'LE(y)', 1], ['souls', 'Souls', 0], ['fam', 'Fam', 0],
    ['kin', 'Kin', 0], ['char', 'Char$k', 2], ['bfail', 'BkF', 0], ['tx', 'Tx(M)', 2],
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
    else if (gf === 'T35') state.visible = new Set(['R0_t35_std_honest','R1_t35_std_cheat','R2_t35_steep_honest','R3_t35_steep_cheat','R4_t35_flat_honest','R5_t35_flat_cheat']);
    else if (gf === 'T55') state.visible = new Set(['R6_t55_steep_honest','R7_t55_steep_cheat','R8_t55_flat_honest']);
    else if (gf === 'HORSERACE') state.visible = new Set(['R1_t35_std_cheat','R3_t35_steep_cheat','R4_t35_flat_honest','R7_t55_steep_cheat','R8_t55_flat_honest']);
    else if (gf === 'CHEAT') state.visible = new Set(['R1_t35_std_cheat','R3_t35_steep_cheat','R5_t35_flat_cheat','R7_t55_steep_cheat']);
    renderAll();
  });
});

document.querySelectorAll('#seedModeGroup .pill-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    state.seedMode = btn.dataset.seed;
    document.querySelectorAll('#seedModeGroup .pill-btn').forEach(b => b.classList.toggle('active', b === btn));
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

document.getElementById('hrBarMetricSel').addEventListener('change', e => { state.hrBarMetric = e.target.value; renderTab2(); });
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
bindGroup('scatterModeGroup', 'scatterMode', 'sm', renderTab2);
bindGroup('evLineGroup', 'evLine', 'el', renderTab3);
bindGroup('fiscLineGroup', 'fiscLine', 'fl', renderTab3);
bindGroup('ineqLineGroup', 'ineqLine', 'iq', renderTab3);
bindGroup('houseLineGroup', 'houseLine', 'hl', renderTab3);
bindGroup('macroLineGroup', 'macroLine', 'ml', renderTab3);
bindGroup('famLineGroup', 'famLine', 'fm', renderTab3);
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
    print(f"Wrote Experiment 12 HTML explorer -> {OUT_HTML} ({OUT_HTML.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
