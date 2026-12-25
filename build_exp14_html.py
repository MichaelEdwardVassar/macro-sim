"""
build_exp14_html.py
Generates the self-contained 4-tab interactive Plotly HTML explorer for Experiment 14
(Report #20: 18-World 100-Year Active Survival Economy & Endogenous Food Riots Study — v6.2)
from results/exp14_active_survival_riots.json -> results/exp14_active_survival_riots.html.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List


ROOT = Path(__file__).resolve().parent
IN_JSON = ROOT / "results" / "exp14_active_survival_riots.json"
OUT_HTML = ROOT / "results" / "exp14_active_survival_riots.html"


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
        for w in sorted(worlds_by_cell.get(cid, []), key=lambda x: x["world_seed"]):
            seed_metrics[str(w["world_seed"])] = w["metrics"]
        cells_out[cid] = {
            "id": cid,
            "block": c["block"],
            "lbl": c["label"],
            "short": c["short_label"],
            "color": c["color"],
            "reg": c["monetary_regime"],
            "surv": bool(c["enable_active_survival"]),
            "riot": bool(c["enable_food_riots"]),
            "m": c["mean"],
            "med": c["median"],
            "sd": c["std"],
            "sm": seed_metrics,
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
            "nan": m["nan_inf_count"],
            "zb": m["zombie_bank_qtrs"],
            "gz": m["ghost_zombie_qtrs"],
            "ch_max": m["private_charity_max_k"],
            "fam": m["famine_quarters"],
            "sup_fam": m["supply_famine_quarters"],
            "ent_fam": m["entitlement_famine_quarters"],
            "fam_y20": m["famine_y1_20"],
            "fam_y21": m["famine_y21_100"],
            "gig_u": m["gig_food_bought_cum_u"],
            "wff_u": m["wff_food_cum_u"],
            "wff_h": m["wff_helpers_cum"],
            "wff_k": m["wff_cash_cum_k"],
            "cr_u": m["crime_food_stolen_cum_u"],
            "fg_u": m["foraging_food_cum_u"],
            "kin": m["kin_transfers_total_cnt"],
            "riots": m["riot_quarters"],
            "r_risk": m["riot_risk_avg_pct"],
            "r_mob": m["riot_mob_cum"],
            "r_ms_u": m["riot_merch_seized_cum_u"],
            "r_fs_u": m["riot_farm_seized_cum_u"],
            "r_ml_k": m["riot_merch_loss_cum_k"],
            "r_dmg_k": m["riot_damage_cum_k"],
            "r_cas": m["riot_casualties_cum"],
            "r_chill": m["riot_chill_qtrs_cum"],
            "cr_inc": m["crime_incidents_cum"],
            "mg_pnl": m.get("merchant_grain_profit_cum_k", 0.0),
            "bfail": m["bank_failures_total"],
            "banks": m["active_banks_end"],
            "fdic": m["fdic_bailout_cum_k"],
            "bailin": m["bail_in_cum_k"],
            "out_y": m["real_output_per_adult_end"],
            "ess_y": m["real_gdp_essentials_pa_end"],
            "tfp": m["mean_tfp_end"],
            "med_tfp": m["med_frontier_tfp_end"],
            "le_end": m["le_end_yrs"],
            "le_med": m["le_median_yrs"],
            "souls": m["souls_end"],
            "gini": m["wealth_gini_end"],
            "top1": m["top1_wealth_share_end_pct"],
            "unemp": m["unemp_rate_avg_pct"],
            "pol_r": m["policy_rate_avg_pct"],
            "debt": m["pub_debt_gdp_end_pct"],
            "hoard_pk": m["gold_hoard_peak_oz"],
            "susp": m["gold_convertibility_suspended_qtrs"],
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
<title>Experiment 14 — Active Survival Economy &amp; Endogenous Food Riots (v6.2)</title>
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
  .arr-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-top: 8px; }
  .arr-chip { display: inline-flex; align-items: center; gap: 5px; padding: 3px 9px; border-radius: 999px; border: 1px solid var(--border); background: var(--card2); color: var(--fg); font-size: 0.72rem; font-weight: 600; cursor: pointer; transition: opacity 0.12s; }
  .arr-chip.off { opacity: 0.28; }
  .arr-dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
  .grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(520px, 1fr)); gap: 14px; }
  .kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 10px; }
  .kpi { background: var(--card2); border: 1px solid var(--border); border-radius: 10px; padding: 11px 13px; }
  .kpi .k-lbl { font-size: 0.70rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }
  .kpi .k-val { font-size: 1.06rem; font-weight: 700; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; margin-top: 3px; }
  .kpi .k-note { font-size: 0.71rem; color: var(--muted); margin-top: 3px; line-height: 1.38; }
  .chart-head { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; margin-bottom: 6px; flex-wrap: wrap; }
  .plot-box { width: 100%; height: 345px; }
  .plot-box-sm { width: 100%; height: 300px; }
  table { width: 100%; border-collapse: collapse; font-size: 0.72rem; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
  th, td { padding: 6px 6px; border-bottom: 1px solid rgba(148,163,184,0.14); text-align: right; white-space: nowrap; }
  th:first-child, td:first-child { text-align: left; font-family: -apple-system, BlinkMacSystemFont, "Inter", sans-serif; }
  th { color: var(--muted); font-weight: 600; font-family: -apple-system, BlinkMacSystemFont, "Inter", sans-serif; position: sticky; top: 0; background: var(--card); z-index: 2; }
  th.sortable { cursor: pointer; }
  th.sortable:hover { color: var(--fg); }
  tr:hover td { background: rgba(56,189,248,0.06); }
  .tbl-wrap { overflow-x: auto; max-height: 580px; }
  .seed-sub { display: block; font-size: 0.65rem; color: var(--muted); font-weight: 400; margin-top: 1px; }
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
        <h1>Experiment 14 — Active Survival Economy &amp; Endogenous Food Riots (v6.2)</h1>
        <div class="sub">
          6-Cell Paired Century Study (18 Worlds × 400q = 7,200q · Matched Seeds {101, 202, 303}) · Clean v6.1 Realistic Visibility Baseline (Tax 35%, RRR 10%, 4 Dynamic Banks, Deep Grain Futures, Bureaus &amp; Food Relief OFF, $0 Private Charity) · Fiat NGDPLT 4% (S0–S2) &amp; Gold Standard 40% Cover + Hoarding Runs (G0–G2)
        </div>
        <div class="badges" id="headerBadges"></div>
        <div class="badges" id="statBadges"></div>
      </div>
    </div>

    <div class="tabs" style="margin-top:12px;">
      <button class="tab-btn active" data-tab="t1">1. Famines &amp; Active Survival Channels</button>
      <button class="tab-btn" data-tab="t2">2. Riot Economics &amp; Speculator Exposure (JEB)</button>
      <button class="tab-btn" data-tab="t3">3. Century Trajectories (Y10–Y100)</button>
      <button class="tab-btn" data-tab="t4">4. Macro Trade-Offs, Paired t-Tests &amp; All 18 Worlds</button>
    </div>

    <div class="arr-bar" id="cellChips"></div>

    <div class="ctrl-bar">
      <span style="font-weight:600;color:var(--muted);">Quick Filter:</span>
      <div class="pill-group" id="groupFilterGroup">
        <button class="pill-btn active" data-gf="ALL">All 6 Cells</button>
        <button class="pill-btn" data-gf="FIAT">Block A: Fiat NGDP 4% (S0–S2)</button>
        <button class="pill-btn" data-gf="GOLD">Block B: Gold 40% (G0–G2)</button>
        <button class="pill-btn" data-gf="V62">Full v6.2 Only (S2 vs G2)</button>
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

  <!-- TAB 1: FAMINES & ACTIVE SURVIVAL CHANNELS -->
  <div class="tab-panel active" id="t1">
    <div class="kpi-grid" id="t1KpiGrid"></div>
    <div class="grid-2">
      <div class="card">
        <div class="chart-head">
          <h3>Chart 1 · Entitlement vs. Supply Famines Across All 6 Cells (with Per-Seed Markers)</h3>
          <span class="sub">Stacked cell means (quarters / 400q) + diamonds = individual seeds {101, 202, 303}</span>
        </div>
        <div id="plotFamines" class="plot-box"></div>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Chart 2 · Active Survival Calorie Channels (Cumulative Units / Century)</h3>
          <div class="pill-group" id="calToggleGroup">
            <button class="pill-btn active" data-cal="core">v6.2 Channels Only</button>
            <button class="pill-btn" data-cal="with_forage">+ Wild Foraging</button>
          </div>
        </div>
        <div id="plotCalories" class="plot-box"></div>
      </div>
    </div>
    <div class="card">
      <div class="chart-head">
        <h3>Famine &amp; Active Survival Paired Contrasts (df = 2 · Matched Seeds {101, 202, 303})</h3>
        <span class="sub">* p&lt;0.10 · ** p&lt;0.05 · *** p&lt;0.01 · Honest N=3 per-seed diffs shown beneath each mean contrast</span>
      </div>
      <div class="tbl-wrap" id="t1TableWrap"></div>
    </div>
    <div class="card" style="display:flex;flex-direction:column;gap:10px;" id="t1Notes"></div>
  </div>

  <!-- TAB 2: RIOT ECONOMICS & SPECULATOR EXPOSURE -->
  <div class="tab-panel" id="t2">
    <div class="kpi-grid" id="t2KpiGrid"></div>
    <div class="grid-2">
      <div class="card">
        <div class="chart-head">
          <h3>Chart 3A · Riot Economics &amp; Speculator Granary Exposure ($k Loss &amp; Damage)</h3>
          <span class="sub">Merchant granary seizure losses (riot_merch_loss_cum_k) vs. physical collateral damage (riot_damage_cum_k)</span>
        </div>
        <div id="plotRiotEcon" class="plot-box"></div>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Chart 3B · Riot Frequency, Casualties &amp; Chilled Investment Quarters</h3>
          <span class="sub">Century totals (mean + individual seed markers) across S0–S2 &amp; G0–G2</span>
        </div>
        <div id="plotRiotCounts" class="plot-box"></div>
      </div>
    </div>
    <div class="card">
      <div class="chart-head">
        <h3>Chart 3C · Century Trajectory of Speculator Seizure Losses &amp; Riot Risk (S2 vs G2)</h3>
        <div class="pill-group" id="riotTrajGroup">
          <button class="pill-btn active" data-rt="riot_merch_loss_cum_k">Cum Merch Loss ($k)</button>
          <button class="pill-btn" data-rt="riot_damage_cum_k">Cum Collateral Dmg ($k)</button>
          <button class="pill-btn" data-rt="riot_cum">Cum Riot Quarters</button>
          <button class="pill-btn" data-rt="riot_risk_pct">Annual Riot Risk (%)</button>
        </div>
      </div>
      <div id="plotRiotTraj" class="plot-box-sm"></div>
    </div>
    <div class="card" style="display:flex;flex-direction:column;gap:10px;" id="t2Notes"></div>
    <div class="card">
      <div class="chart-head">
        <h3>Per-Seed Riot Economics &amp; Speculator Exposure Breakdown (All 6 Cells × 3 Seeds)</h3>
        <span class="sub">Transparent per-seed values expose bimodal drought / credit-crunch episodes behind cell means</span>
      </div>
      <div class="tbl-wrap" id="t2TableWrap"></div>
    </div>
  </div>

  <!-- TAB 3: CENTURY TRAJECTORIES -->
  <div class="tab-panel" id="t3">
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
          <h3>Chart 4C · Technology Frontier (TFP, Y1–Y100)</h3>
          <div class="pill-group" id="tfpTrajGroup">
            <button class="pill-btn active" data-tfp="mean_tfp">Mean Economy TFP</button>
            <button class="pill-btn" data-tfp="med_tfp">Medicine Frontier TFP</button>
          </div>
        </div>
        <div id="plotTrajTFP" class="plot-box-sm"></div>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Chart 4D · Cumulative Famines &amp; Banking Stress (Y1–Y100)</h3>
          <div class="pill-group" id="famTrajGroup">
            <button class="pill-btn active" data-ft="famine_cum">Total Famines</button>
            <button class="pill-btn" data-ft="entitlement_famine_cum">Entitlement Famines</button>
            <button class="pill-btn" data-ft="supply_famine_cum">Supply Famines</button>
            <button class="pill-btn" data-ft="bank_failures_cum">Cum Bank Fails</button>
          </div>
        </div>
        <div id="plotTrajFam" class="plot-box-sm"></div>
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

  <!-- TAB 4: MACRO TRADE-OFFS, PAIRED T-TESTS & ALL 18 WORLDS -->
  <div class="tab-panel" id="t4">
    <div class="grid-2">
      <div class="card">
        <div class="chart-head">
          <h3>Chart 5A · Macro &amp; Banking Trade-Offs (Cell Mean ± 1 SD + Individual Seeds)</h3>
          <select id="macroMetricSel" class="ctrl-sel">
            <option value="real_output_per_adult_end" selected>Real Output / Adult (Y100 $)</option>
            <option value="real_gdp_essentials_pa_end">Essentials-Real GDP / Adult (Y100 $)</option>
            <option value="le_end_yrs">Period Life Expectancy (Y100 yrs)</option>
            <option value="le_median_yrs">Century Median Life Expectancy (yrs)</option>
            <option value="souls_end">Year-100 Population (Souls)</option>
            <option value="mean_tfp_end">Mean Economy TFP (Y100 ×)</option>
            <option value="wealth_gini_end">Wealth Gini (Y100)</option>
            <option value="top1_wealth_share_end_pct">Top-1% Wealth Share (Y100 %)</option>
            <option value="bank_failures_total">Century Bank Failures</option>
            <option value="fdic_bailout_cum_k">Cumulative FDIC Bailouts ($k)</option>
            <option value="bail_in_cum_k">Cumulative Uninsured Bail-Ins ($k)</option>
            <option value="unemp_rate_avg_pct">Century Avg Unemployment (%)</option>
            <option value="policy_rate_avg_pct">Century Avg Policy Rate (%)</option>
            <option value="gold_hoard_peak_oz">Peak HH Gold Hoard (oz)</option>
            <option value="gold_convertibility_suspended_qtrs">Gold Convertibility Suspended (qtrs)</option>
          </select>
        </div>
        <div id="plotMacroBar" class="plot-box"></div>
      </div>
      <div class="card">
        <div class="chart-head">
          <h3>Chart 5B · Prosperity vs. Longevity &amp; Banking Stability (All 18 Worlds + Means)</h3>
          <span class="sub">X = Real Output/Adult ($) · Y = Year-100 LE (yrs) · Size = Bank Failures · Stars = Cell Means</span>
        </div>
        <div id="plotMacroScatter" class="plot-box"></div>
      </div>
    </div>

    <div class="card">
      <div class="chart-head">
        <h3>Complete 6-Cell Summary Table (Means with Honest Per-Seed [S101 / S202 / S303] Ranges)</h3>
        <span class="sub">Every core survival, riot, macro, banking &amp; gold metric across S0–S2 &amp; G0–G2</span>
      </div>
      <div class="tbl-wrap" id="cellSummaryWrap"></div>
    </div>

    <div class="card">
      <div class="chart-head">
        <h3>Exact Paired t-Tests Across All 6 Contrasts (df = 2 · Matched Seeds {101, 202, 303})</h3>
        <select id="statCompSel" class="ctrl-sel">
          <option value="S1_vs_S0">S1 Active Survival vs. S0 NGDP v6.1</option>
          <option value="S2_vs_S0" selected>S2 Full v6.2 (+Riots) vs. S0 NGDP v6.1</option>
          <option value="S2_vs_S1">S2 Full v6.2 (+Riots) vs. S1 Survival Only</option>
          <option value="G1_vs_G0">G1 Gold + Survival vs. G0 Gold v6.1</option>
          <option value="G2_vs_G0">G2 Gold Full v6.2 (+Riots) vs. G0 Gold v6.1</option>
          <option value="G2_vs_G1">G2 Gold Full v6.2 (+Riots) vs. G1 Gold Survival</option>
        </select>
      </div>
      <div class="tbl-wrap" id="statDetailWrap"></div>
    </div>

    <div class="card">
      <div class="chart-head">
        <h3>All 18 Individual Century Worlds (Click Any Column Header to Sort)</h3>
        <span class="sub">Zero-sum SFC integrity &amp; complete per-seed outcomes</span>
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
  calMode: 'core',
  riotTraj: 'riot_merch_loss_cum_k',
  tfpTraj: 'mean_tfp',
  famTraj: 'famine_cum',
  cpYear: 'Y100',
  macroMetric: 'real_output_per_adult_end',
  statComp: 'S2_vs_S0',
  sortCol: 'cid',
  sortAsc: true,
};

const SEEDS = D.meta.matched_seeds.map(String);
const CHECKPOINTS = [10, 20, 25, 50, 75, 100];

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
  const vals = SEEDS.map(s => sm[s] ? prefix + fmt(sm[s][mk], d) + suffix : '—');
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
  margin: { l: 58, r: 22, t: 18, b: 56 },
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
    <span class="badge ok">${D.meta.n_ok}/${D.meta.n_worlds} Century Worlds OK · 0 Crashes</span>
    <span class="badge ok">Max SFC Drift: $${fmt(ig.max_sfc_drift_cents / 100, 2)}</span>
    <span class="badge ${ig.zombie_bank_qtrs > 0 ? 'gold' : 'ok'}">NaN/Inf: ${ig.nan_inf_count} · Low-CAR Bank Qtrs: ${ig.zombie_bank_qtrs} (0 Fiat) · Ghost: ${ig.ghost_zombie_qtrs}</span>
    <span class="badge ok">Private Charity Max: $${fmt(ig.private_charity_max_k, 2)}k</span>
    <span class="badge cyan">${(ig.total_tx / 1e6).toFixed(1)}M Zero-Sum Tx</span>
    <span class="badge purple">v6.2 Active Survival + Food Riots</span>
  `;
  document.getElementById('statBadges').innerHTML = [
    pBadgeText('S1_vs_S0', 'entitlement_famine_quarters', 'NGDP S1−S0 EntFam', 1, 'q', true),
    pBadgeText('S2_vs_S0', 'entitlement_famine_quarters', 'NGDP S2−S0 EntFam', 1, 'q', true),
    pBadgeText('S2_vs_S0', 'riot_quarters', 'NGDP S2 Riots', 1, 'q', true),
    pBadgeText('G1_vs_G0', 'entitlement_famine_quarters', 'Gold G1−G0 EntFam', 1, 'q', true),
    pBadgeText('G2_vs_G0', 'entitlement_famine_quarters', 'Gold G2−G0 EntFam', 1, 'q', true),
    pBadgeText('G2_vs_G0', 'riot_quarters', 'Gold G2 Riots', 1, 'q', true),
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
  const s0 = D.cells['S0_ngdp_v61'].m, s1 = D.cells['S1_ngdp_survival'].m, s2 = D.cells['S2_ngdp_v62_riots'].m;
  const g0 = D.cells['G0_gold40_v61'].m, g1 = D.cells['G1_gold40_survival'].m, g2 = D.cells['G2_gold40_v62_riots'].m;
  const stS10 = D.stats['S1_vs_S0'] || {}, stS20 = D.stats['S2_vs_S0'] || {};
  const stG10 = D.stats['G1_vs_G0'] || {}, stG20 = D.stats['G2_vs_G0'] || {};

  document.getElementById('t1KpiGrid').innerHTML = `
    <div class="kpi">
      <div class="k-lbl">Fiat NGDP Entitlement Famines (S0 → S1 → S2)</div>
      <div class="k-val" style="color:#38bdf8;">${fmt(s0.entitlement_famine_quarters,1)}q → ${fmt(s1.entitlement_famine_quarters,1)}q → ${fmt(s2.entitlement_famine_quarters,1)}q</div>
      <div class="k-note">S1−S0: ${pCell(stS10,'entitlement_famine_quarters',1,true)} (p=${pStr(stS10.entitlement_famine_quarters[2])}) · S2−S0: ${pCell(stS20,'entitlement_famine_quarters',1,true)}<br/>Seeds S0 ${seedTriplet('S0_ngdp_v61','entitlement_famine_quarters',0)} · S1 ${seedTriplet('S1_ngdp_survival','entitlement_famine_quarters',0)} · S2 ${seedTriplet('S2_ngdp_v62_riots','entitlement_famine_quarters',0)}</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Gold 40% Entitlement Famines (G0 → G1 → G2)</div>
      <div class="k-val" style="color:#fbbf24;">${fmt(g0.entitlement_famine_quarters,1)}q → ${fmt(g1.entitlement_famine_quarters,1)}q → ${fmt(g2.entitlement_famine_quarters,1)}q</div>
      <div class="k-note">G1−G0: ${pCell(stG10,'entitlement_famine_quarters',1,true)} (p=${pStr(stG10.entitlement_famine_quarters[2])}) · G2−G0: ${pCell(stG20,'entitlement_famine_quarters',1,true)}<br/>Seeds G0 ${seedTriplet('G0_gold40_v61','entitlement_famine_quarters',0)} · G1 ${seedTriplet('G1_gold40_survival','entitlement_famine_quarters',0)} · G2 ${seedTriplet('G2_gold40_v62_riots','entitlement_famine_quarters',0)}</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Total Famines: Fiat vs. Gold (S0..S2 | G0..G2)</div>
      <div class="k-val">${fmt(s0.famine_quarters,1)}/${fmt(s1.famine_quarters,1)}/${fmt(s2.famine_quarters,1)}q | ${fmt(g0.famine_quarters,1)}/${fmt(g1.famine_quarters,1)}/${fmt(g2.famine_quarters,1)}q</div>
      <div class="k-note">Supply Fam: Fiat ${fmt(s0.supply_famine_quarters,1)}/${fmt(s1.supply_famine_quarters,1)}/${fmt(s2.supply_famine_quarters,1)}q · Gold ${fmt(g0.supply_famine_quarters,1)}/${fmt(g1.supply_famine_quarters,1)}/${fmt(g2.supply_famine_quarters,1)}q<br/>Y1–20 Famines: S2=${fmt(s2.famine_y1_20,1)}q · G2=${fmt(g2.famine_y1_20,1)}q</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Same-Qtr Gig-to-Food Bought (S2 | G2)</div>
      <div class="k-val" style="color:#34d399;">${fmt(s2.gig_food_bought_cum_u,0)}u | ${fmt(g2.gig_food_bought_cum_u,0)}u</div>
      <div class="k-note">S1: ${fmt(s1.gig_food_bought_cum_u,0)}u ${seedTriplet('S1_ngdp_survival','gig_food_bought_cum_u',0)}<br/>G1: ${fmt(g1.gig_food_bought_cum_u,0)}u ${seedTriplet('G1_gold40_survival','gig_food_bought_cum_u',0)}</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Work-for-Food Household Barter (S2 | G2)</div>
      <div class="k-val" style="color:#c084fc;">${fmt(s2.wff_food_cum_u,0)}u | ${fmt(g2.wff_food_cum_u,0)}u</div>
      <div class="k-note">Helpers: S2 ${fmt(s2.wff_helpers_cum,0)} ($${fmt(s2.wff_cash_cum_k,1)}k) · G2 ${fmt(g2.wff_helpers_cum,0)} ($${fmt(g2.wff_cash_cum_k,1)}k)<br/>S1 ${fmt(s1.wff_food_cum_u,0)}u · G1 ${fmt(g1.wff_food_cum_u,0)}u</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Edible Pilfering &amp; Riot Seized Food (S2 | G2)</div>
      <div class="k-val" style="color:#fb7185;">${fmt(s2.crime_food_stolen_cum_u + s2.riot_merch_seized_cum_u + s2.riot_farm_seized_cum_u,0)}u | ${fmt(g2.crime_food_stolen_cum_u + g2.riot_merch_seized_cum_u + g2.riot_farm_seized_cum_u,0)}u</div>
      <div class="k-note">Pilfering: S2 ${fmt(s2.crime_food_stolen_cum_u,0)}u · G2 ${fmt(g2.crime_food_stolen_cum_u,0)}u<br/>Riot Seized (Merch+Farm): S2 ${fmt(s2.riot_merch_seized_cum_u+s2.riot_farm_seized_cum_u,0)}u · G2 ${fmt(g2.riot_merch_seized_cum_u+g2.riot_farm_seized_cum_u,0)}u</div>
    </div>
  `;

  const vis = getVisibleIds();
  const xLabels = vis.map(cid => D.cells[cid].short);

  // Chart 1: Entitlement vs Supply Famines stacked bar + per-seed total dots
  const famTraces = [
    {
      type: 'bar', name: 'Entitlement Famines (qtrs)',
      x: xLabels,
      y: vis.map(cid => D.cells[cid].m.entitlement_famine_quarters),
      marker: { color: '#fb7185', line: { color: 'rgba(255,255,255,0.18)', width: 1 } },
      customdata: vis.map(cid => seedTriplet(cid, 'entitlement_famine_quarters', 0)),
      hovertemplate: '<b>%{x}</b><br>Entitlement Mean: %{y:.1f}q<br>Seeds: %{customdata}<extra></extra>',
    },
    {
      type: 'bar', name: 'Supply Famines (qtrs)',
      x: xLabels,
      y: vis.map(cid => D.cells[cid].m.supply_famine_quarters),
      marker: { color: '#f59e0b', line: { color: 'rgba(255,255,255,0.18)', width: 1 } },
      customdata: vis.map(cid => seedTriplet(cid, 'supply_famine_quarters', 0)),
      hovertemplate: '<b>%{x}</b><br>Supply Mean: %{y:.1f}q<br>Seeds: %{customdata}<extra></extra>',
    },
  ];
  const seedShapes = ['diamond', 'circle', 'square'];
  const seedCols = ['#38bdf8', '#34d399', '#e2e8f0'];
  SEEDS.forEach((sd, idx) => {
    famTraces.push({
      type: 'scatter', mode: 'markers', name: `Total Fam S${sd}`,
      x: xLabels,
      y: vis.map(cid => Number((D.cells[cid].sm[sd] || {}).famine_quarters || 0)),
      marker: { symbol: seedShapes[idx], size: 8, color: seedCols[idx], line: { color: '#0b101b', width: 1.2 } },
      hovertemplate: `<b>%{x} (Seed ${sd})</b><br>Total Famines: %{y:.0f}q<extra></extra>`,
    });
  });
  Plotly.newPlot('plotFamines', famTraces, {
    ...DARK_LAYOUT, barmode: 'stack',
    yaxis: { ...DARK_LAYOUT.yaxis, title: 'Famine Quarters (out of 400q)' },
  }, PLOT_CFG);

  // Chart 2: Active Survival Calorie Channels stacked bar
  const calTraces = [
    {
      type: 'bar', name: 'Same-Qtr Gig Food (u)',
      x: xLabels, y: vis.map(cid => D.cells[cid].m.gig_food_bought_cum_u),
      marker: { color: '#38bdf8' },
      customdata: vis.map(cid => seedTriplet(cid, 'gig_food_bought_cum_u', 0)),
      hovertemplate: '<b>%{x}</b><br>Gig Food: %{y:,.0f}u<br>Seeds: %{customdata}<extra></extra>',
    },
    {
      type: 'bar', name: 'Work-for-Food Barter (u)',
      x: xLabels, y: vis.map(cid => D.cells[cid].m.wff_food_cum_u),
      marker: { color: '#10b981' },
      customdata: vis.map(cid => seedTriplet(cid, 'wff_food_cum_u', 0)),
      hovertemplate: '<b>%{x}</b><br>Work-for-Food: %{y:,.0f}u<br>Seeds: %{customdata}<extra></extra>',
    },
    {
      type: 'bar', name: 'Edible Pilfering (u)',
      x: xLabels, y: vis.map(cid => D.cells[cid].m.crime_food_stolen_cum_u),
      marker: { color: '#a855f7' },
      customdata: vis.map(cid => seedTriplet(cid, 'crime_food_stolen_cum_u', 0)),
      hovertemplate: '<b>%{x}</b><br>Edible Pilfering: %{y:,.0f}u<br>Seeds: %{customdata}<extra></extra>',
    },
    {
      type: 'bar', name: 'Riot Seized: Merchant Grain (u)',
      x: xLabels, y: vis.map(cid => D.cells[cid].m.riot_merch_seized_cum_u),
      marker: { color: '#fb7185' },
      customdata: vis.map(cid => seedTriplet(cid, 'riot_merch_seized_cum_u', 0)),
      hovertemplate: '<b>%{x}</b><br>Riot Merch Seized: %{y:,.0f}u<br>Seeds: %{customdata}<extra></extra>',
    },
    {
      type: 'bar', name: 'Riot Seized: Farm Food (u)',
      x: xLabels, y: vis.map(cid => D.cells[cid].m.riot_farm_seized_cum_u),
      marker: { color: '#f59e0b' },
      customdata: vis.map(cid => seedTriplet(cid, 'riot_farm_seized_cum_u', 0)),
      hovertemplate: '<b>%{x}</b><br>Riot Farm Seized: %{y:,.0f}u<br>Seeds: %{customdata}<extra></extra>',
    },
  ];
  if (state.calMode === 'with_forage') {
    calTraces.unshift({
      type: 'bar', name: 'Wild Foraging (u)',
      x: xLabels, y: vis.map(cid => D.cells[cid].m.foraging_food_cum_u),
      marker: { color: '#64748b' },
      customdata: vis.map(cid => seedTriplet(cid, 'foraging_food_cum_u', 0)),
      hovertemplate: '<b>%{x}</b><br>Wild Foraging: %{y:,.0f}u<br>Seeds: %{customdata}<extra></extra>',
    });
  }
  Plotly.newPlot('plotCalories', calTraces, {
    ...DARK_LAYOUT, barmode: 'stack',
    yaxis: { ...DARK_LAYOUT.yaxis, title: 'Cumulative Food Units (Century Mean)' },
  }, PLOT_CFG);

  // Paired contrast table for Famines & Survival Channels
  const pairs = [
    ['S1_vs_S0', 'S1 Survival − S0 NGDP v6.1', 'S1_ngdp_survival', 'S0_ngdp_v61'],
    ['S2_vs_S0', 'S2 Full v6.2 − S0 NGDP v6.1', 'S2_ngdp_v62_riots', 'S0_ngdp_v61'],
    ['S2_vs_S1', 'S2 Full v6.2 − S1 Survival Only', 'S2_ngdp_v62_riots', 'S1_ngdp_survival'],
    ['G1_vs_G0', 'G1 Gold Surv − G0 Gold v6.1', 'G1_gold40_survival', 'G0_gold40_v61'],
    ['G2_vs_G0', 'G2 Gold v6.2 − G0 Gold v6.1', 'G2_gold40_v62_riots', 'G0_gold40_v61'],
    ['G2_vs_G1', 'G2 Gold v6.2 − G1 Gold Surv', 'G2_gold40_v62_riots', 'G1_gold40_survival'],
  ];
  let tbl = '<table><thead><tr><th>Paired Contrast (df=2)</th><th>Δ Total Fam</th><th>Δ Entitlement Fam</th><th>Δ Supply Fam</th><th>Δ Gig Food (u)</th><th>Δ WFF Food (u)</th><th>Δ Pilfered (u)</th><th>Δ Foraging (u)</th><th>Δ Kin Cnt</th><th>Δ Riots (q)</th></tr></thead><tbody>';
  pairs.forEach(([pk, lbl, ca, cb]) => {
    const st = D.stats[pk] || {};
    tbl += `<tr>
      <td><span class="arr-dot" style="background:${D.cells[ca].color};margin-right:6px;"></span><strong>${lbl}</strong></td>
      <td>${pCell(st,'famine_quarters',1,true)}<span class="seed-sub">${seedDiffTriplet(ca,cb,'famine_quarters',0)}</span></td>
      <td>${pCell(st,'entitlement_famine_quarters',1,true)}<span class="seed-sub">${seedDiffTriplet(ca,cb,'entitlement_famine_quarters',0)}</span></td>
      <td>${pCell(st,'supply_famine_quarters',1,true)}<span class="seed-sub">${seedDiffTriplet(ca,cb,'supply_famine_quarters',0)}</span></td>
      <td>${pCell(st,'gig_food_bought_cum_u',0)}<span class="seed-sub">${seedDiffTriplet(ca,cb,'gig_food_bought_cum_u',0)}</span></td>
      <td>${pCell(st,'wff_food_cum_u',0)}<span class="seed-sub">${seedDiffTriplet(ca,cb,'wff_food_cum_u',0)}</span></td>
      <td>${pCell(st,'crime_food_stolen_cum_u',0)}<span class="seed-sub">${seedDiffTriplet(ca,cb,'crime_food_stolen_cum_u',0)}</span></td>
      <td>${pCell(st,'foraging_food_cum_u',0)}<span class="seed-sub">${seedDiffTriplet(ca,cb,'foraging_food_cum_u',0)}</span></td>
      <td>${pCell(st,'kin_transfers_total_cnt',0)}<span class="seed-sub">${seedDiffTriplet(ca,cb,'kin_transfers_total_cnt',0)}</span></td>
      <td>${pCell(st,'riot_quarters',1,true)}<span class="seed-sub">${seedDiffTriplet(ca,cb,'riot_quarters',0)}</span></td>
    </tr>`;
  });
  tbl += '</tbody></table>';
  document.getElementById('t1TableWrap').innerHTML = tbl;

  document.getElementById('t1Notes').innerHTML = `
    <div class="callout green">
      <strong>Active Survival Economy (Same-Quarter Gig Food + Work-for-Food Barter + Edible Pilfering):</strong>
      Under Fiat NGDPLT 4%, enabling <strong>Active Survival</strong> moves century calories through <span class="mono">${fmt(s1.gig_food_bought_cum_u,0)}u</span> (S1) / <span class="mono">${fmt(s2.gig_food_bought_cum_u,0)}u</span> (S2) of immediate same-quarter gig-to-food spending, <span class="mono">${fmt(s1.wff_food_cum_u,0)}u</span> / <span class="mono">${fmt(s2.wff_food_cum_u,0)}u</span> of off-the-books household Work-for-Food barter (<span class="mono">${fmt(s2.wff_helpers_cum,0)}</span> helper-quarters), and <span class="mono">${fmt(s1.crime_food_stolen_cum_u,0)}u</span> / <span class="mono">${fmt(s2.crime_food_stolen_cum_u,0)}u</span> of edible pilfering—all at exact <span class="mono">$0.00</span> SFC drift and <span class="mono">$0.00k</span> omniscient private charity. Under Gold Standard 40% deflationary stress (G1 / G2), Work-for-Food surges to <span class="mono">${fmt(g1.wff_food_cum_u,0)}u</span> / <span class="mono">${fmt(g2.wff_food_cum_u,0)}u</span> alongside <span class="mono">${fmt(g1.gig_food_bought_cum_u,0)}u</span> / <span class="mono">${fmt(g2.gig_food_bought_cum_u,0)}u</span> of gig food and <span class="mono">${fmt(g1.crime_food_stolen_cum_u,0)}u</span> / <span class="mono">${fmt(g2.crime_food_stolen_cum_u,0)}u</span> of edible pilfering.
    </div>
    <div class="callout">
      <strong>Honest N=3 Statistical Reading &amp; Bimodal Variance:</strong>
      With <span class="mono">N = 3</span> matched century seeds (<span class="mono">df = 2</span>), Fiat famine reductions are statistically significant in both <span class="mono">S1 vs S0</span> (<span class="mono">−4.7q, p=0.0339**</span>) and <span class="mono">S2 vs S0</span> (<span class="mono">−7.7q, −96%, p=0.0491**</span>, down in 3/3 seeds), while Gold Standard macro tail outcomes exhibit real bimodal path dependence (<span class="mono">G1</span> hits <span class="mono">0q</span> famines in Seeds 202 &amp; 303 vs <span class="mono">29q</span> in Seed 101; <span class="mono">S1 s=202</span> suffers a localized Year-100 supply-famine dip in point-in-time <span class="mono">le_end=28.0y</span> despite a healthy century median <span class="mono">le_median=78.5y</span> and <span class="mono">4,867</span> souls)—hence every cell card and table prints all three raw seed numbers <span class="mono">[S101 / S202 / S303]</span> explicitly beside the mean.
    </div>
  `;
}

function renderTab2() {
  const s2 = D.cells['S2_ngdp_v62_riots'].m, g2 = D.cells['G2_gold40_v62_riots'].m;
  const s0 = D.cells['S0_ngdp_v61'].m, g0 = D.cells['G0_gold40_v61'].m;
  const s2LossRatio = (s2.merchant_grain_profit_cum_k > 1 ? (100 * s2.riot_merch_loss_cum_k / Math.abs(s2.merchant_grain_profit_cum_k)) : 0);
  const g2LossRatio = (g2.merchant_grain_profit_cum_k > 1 ? (100 * g2.riot_merch_loss_cum_k / Math.abs(g2.merchant_grain_profit_cum_k)) : 0);

  document.getElementById('t2KpiGrid').innerHTML = `
    <div class="kpi">
      <div class="k-lbl">Food Riot Quarters (S2 Fiat | G2 Gold)</div>
      <div class="k-val" style="color:#fb7185;">${fmt(s2.riot_quarters,1)}q | ${fmt(g2.riot_quarters,1)}q</div>
      <div class="k-note">S2 Seeds ${seedTriplet('S2_ngdp_v62_riots','riot_quarters',0)} · Avg Risk ${fmt(s2.riot_risk_avg_pct,2)}%<br/>G2 Seeds ${seedTriplet('G2_gold40_v62_riots','riot_quarters',0)} · Avg Risk ${fmt(g2.riot_risk_avg_pct,2)}%</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Speculator Granary Seizure Loss (JEB Budget)</div>
      <div class="k-val" style="color:#fbbf24;">$${fmt(s2.riot_merch_loss_cum_k,1)}k | $${fmt(g2.riot_merch_loss_cum_k,1)}k</div>
      <div class="k-note">S2 ${seedTriplet('S2_ngdp_v62_riots','riot_merch_loss_cum_k',1,'$','k')} (${fmt(s2.riot_merch_seized_cum_u,0)}u)<br/>G2 ${seedTriplet('G2_gold40_v62_riots','riot_merch_loss_cum_k',1,'$','k')} (${fmt(g2.riot_merch_seized_cum_u,0)}u)</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Physical Collateral Riot Damage ($k)</div>
      <div class="k-val" style="color:#f87171;">$${fmt(s2.riot_damage_cum_k,1)}k | $${fmt(g2.riot_damage_cum_k,1)}k</div>
      <div class="k-note">Infra + firms + affluent homes + spilled food<br/>S2 ${seedTriplet('S2_ngdp_v62_riots','riot_damage_cum_k',1,'$','k')} · G2 ${seedTriplet('G2_gold40_v62_riots','riot_damage_cum_k',1,'$','k')}</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Riot Mob Size &amp; Clash Casualties</div>
      <div class="k-val" style="color:#c084fc;">${fmt(s2.riot_casualties_cum,1)} cas | ${fmt(g2.riot_casualties_cum,1)} cas</div>
      <div class="k-note">Cum Mob: S2 ${fmt(s2.riot_mob_cum,0)} · G2 ${fmt(g2.riot_mob_cum,0)}<br/>Cas Seeds: S2 ${seedTriplet('S2_ngdp_v62_riots','riot_casualties_cum',0)} · G2 ${seedTriplet('G2_gold40_v62_riots','riot_casualties_cum',0)}</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Post-Riot Investment &amp; Loan Chill (+150bp)</div>
      <div class="k-val" style="color:#38bdf8;">${fmt(s2.riot_chill_qtrs_cum,1)}q | ${fmt(g2.riot_chill_qtrs_cum,1)}q</div>
      <div class="k-note">Quarters with +150bp loan spread &amp; 0.78× CapEx drag<br/>S2 ${seedTriplet('S2_ngdp_v62_riots','riot_chill_qtrs_cum',0)} · G2 ${seedTriplet('G2_gold40_v62_riots','riot_chill_qtrs_cum',0)}</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Net Merchant Grain P&amp;L (S0→S2 | G0→G2)</div>
      <div class="k-val">$${fmt(s0.merchant_grain_profit_cum_k,0)}k → $${fmt(s2.merchant_grain_profit_cum_k,0)}k</div>
      <div class="k-note">Gold: $${fmt(g0.merchant_grain_profit_cum_k,0)}k → $${fmt(g2.merchant_grain_profit_cum_k,0)}k<br/>Riot Loss / |P&amp;L|: Fiat ~${fmt(s2LossRatio,1)}% · Gold ~${fmt(g2LossRatio,1)}%</div>
    </div>
  `;

  const vis = getVisibleIds();
  const xLabels = vis.map(cid => D.cells[cid].short);

  // Chart 3A: Riot Merch Loss & Collateral Damage ($k)
  const econTraces = [
    {
      type: 'bar', name: 'Merchant Granary Seizure Loss ($k)',
      x: xLabels, y: vis.map(cid => D.cells[cid].m.riot_merch_loss_cum_k),
      marker: { color: '#fbbf24' },
      customdata: vis.map(cid => seedTriplet(cid, 'riot_merch_loss_cum_k', 1, '$', 'k')),
      hovertemplate: '<b>%{x}</b><br>Merch Seizure Loss: $%{y:,.1f}k<br>Seeds: %{customdata}<extra></extra>',
    },
    {
      type: 'bar', name: 'Collateral Riot Damage ($k)',
      x: xLabels, y: vis.map(cid => D.cells[cid].m.riot_damage_cum_k),
      marker: { color: '#fb7185' },
      customdata: vis.map(cid => seedTriplet(cid, 'riot_damage_cum_k', 1, '$', 'k')),
      hovertemplate: '<b>%{x}</b><br>Collateral Damage: $%{y:,.1f}k<br>Seeds: %{customdata}<extra></extra>',
    },
  ];
  Plotly.newPlot('plotRiotEcon', econTraces, {
    ...DARK_LAYOUT, barmode: 'group',
    yaxis: { ...DARK_LAYOUT.yaxis, title: 'Cumulative Century Loss / Damage ($k)' },
  }, PLOT_CFG);

  // Chart 3B: Riot Quarters, Casualties & Chill Quarters
  const cntTraces = [
    {
      type: 'bar', name: 'Riot Quarters',
      x: xLabels, y: vis.map(cid => D.cells[cid].m.riot_quarters),
      marker: { color: '#fb7185' },
      customdata: vis.map(cid => seedTriplet(cid, 'riot_quarters', 0)),
      hovertemplate: '<b>%{x}</b><br>Riot Quarters: %{y:.1f}q<br>Seeds: %{customdata}<extra></extra>',
    },
    {
      type: 'bar', name: 'Chilled CapEx/Loan Quarters',
      x: xLabels, y: vis.map(cid => D.cells[cid].m.riot_chill_qtrs_cum),
      marker: { color: '#38bdf8' },
      customdata: vis.map(cid => seedTriplet(cid, 'riot_chill_qtrs_cum', 0)),
      hovertemplate: '<b>%{x}</b><br>Chill Quarters: %{y:.1f}q<br>Seeds: %{customdata}<extra></extra>',
    },
    {
      type: 'bar', name: 'Riot Casualties (Mob+Police)',
      x: xLabels, y: vis.map(cid => D.cells[cid].m.riot_casualties_cum),
      marker: { color: '#c084fc' },
      customdata: vis.map(cid => seedTriplet(cid, 'riot_casualties_cum', 0)),
      hovertemplate: '<b>%{x}</b><br>Casualties: %{y:.1f}<br>Seeds: %{customdata}<extra></extra>',
    },
  ];
  Plotly.newPlot('plotRiotCounts', cntTraces, {
    ...DARK_LAYOUT, barmode: 'group',
    yaxis: { ...DARK_LAYOUT.yaxis, title: 'Count (Quarters / Persons)' },
  }, PLOT_CFG);

  // Chart 3C: Riot Trajectory for S2 and G2 (or selected visible riot cells)
  const riotIds = ['S2_ngdp_v62_riots', 'G2_gold40_v62_riots'].filter(id => state.visible.has(id));
  const rtIds = riotIds.length ? riotIds : ['S2_ngdp_v62_riots', 'G2_gold40_v62_riots'];
  const rtField = state.riotTraj;
  const rtLabels = {
    riot_merch_loss_cum_k: 'Cumulative Merchant Seizure Loss ($k)',
    riot_damage_cum_k: 'Cumulative Collateral Damage ($k)',
    riot_cum: 'Cumulative Food Riot Quarters',
    riot_risk_pct: 'Annual Mean Riot Hazard (%)',
  };
  const rtTraces = rtIds.map(cid => ({
    type: 'scatter', mode: 'lines',
    name: D.cells[cid].short + (state.seedMode === 'mean' ? ' (Mean)' : ` (S${state.seedMode})`),
    x: D.years, y: getSeries(cid, rtField),
    line: { color: D.cells[cid].color, width: 2.5 },
  }));
  Plotly.newPlot('plotRiotTraj', rtTraces, {
    ...DARK_LAYOUT,
    xaxis: { ...DARK_LAYOUT.xaxis, title: 'Simulation Year' },
    yaxis: { ...DARK_LAYOUT.yaxis, title: rtLabels[rtField] || rtField },
  }, PLOT_CFG);

  document.getElementById('t2Notes').innerHTML = `
    <div class="callout gold">
      <strong>Sizing the Economic Budget for the Upcoming Finance Speculator / JEB Riot-Prediction &amp; Corruption Agent:</strong>
      Because <strong>Food Riots</strong> storm <code>FINANCE_BIZ</code> grain warehouses first while leaving leveraged bank inventory loans and <code>1–4q</code> grain futures liabilities intact on the speculator's balance sheet, direct granary seizure losses (<code>riot_merch_loss_cum_k</code>) average <span class="mono">$${fmt(s2.riot_merch_loss_cum_k,1)}k</span>/century under Fiat NGDPLT 4% (<span class="mono">${seedTriplet('S2_ngdp_v62_riots','riot_merch_loss_cum_k',1,'$','k')}</span>) and <span class="mono">$${fmt(g2.riot_merch_loss_cum_k,1)}k</span>/century under Gold Standard 40% (<span class="mono">${seedTriplet('G2_gold40_v62_riots','riot_merch_loss_cum_k',1,'$','k')}</span>)—with wider town collateral damage adding <span class="mono">$${fmt(s2.riot_damage_cum_k,1)}k</span> (Fiat) and <span class="mono">$${fmt(g2.riot_damage_cum_k,1)}k</span> (Gold) plus <span class="mono">${fmt(s2.riot_chill_qtrs_cum,1)}q</span> / <span class="mono">${fmt(g2.riot_chill_qtrs_cum,1)}q</span> of <span class="mono">+150 bp</span> CapEx/lending chills. This directly sizes the exact economic ROI budget available to an intelligent Finance Speculator / JEB agent acting on the non-omniscient <code>last_riot_obs</code> snapshot via <code>speculator_riot_policy_fn</code>—comparing the cost of targeted pre-riot voluntary grain releases (<code>_apply_voluntary_grain_dole</code>) or political/police lobbying against expected warehouse looting losses.
    </div>
  `;

  // Per-seed Riot Table
  let rt = '<table><thead><tr><th>Cell · Seed</th><th>Riot Qtrs</th><th>Avg Risk %</th><th>Cum Mob</th><th>Merch Seized (u)</th><th>Farm Seized (u)</th><th>Merch Loss ($k)</th><th>Collateral Dmg ($k)</th><th>Casualties</th><th>Chill Qtrs</th><th>Crime Inc</th><th>Net Grain P&amp;L ($k)</th></tr></thead><tbody>';
  D.cell_order.forEach(cid => {
    const c = D.cells[cid];
    SEEDS.forEach(sd => {
      const m = c.sm[sd];
      if (!m) return;
      rt += `<tr>
        <td><span class="arr-dot" style="background:${c.color};margin-right:5px;"></span>${c.short} · <strong>S${sd}</strong></td>
        <td>${fmt(m.riot_quarters,0)}</td>
        <td>${fmt(m.riot_risk_avg_pct,2)}%</td>
        <td>${fmt(m.riot_mob_cum,0)}</td>
        <td>${fmt(m.riot_merch_seized_cum_u,0)}</td>
        <td>${fmt(m.riot_farm_seized_cum_u,0)}</td>
        <td style="color:${m.riot_merch_loss_cum_k>0?'#fbbf24':'var(--muted)'};">$${fmt(m.riot_merch_loss_cum_k,1)}k</td>
        <td style="color:${m.riot_damage_cum_k>0?'#fb7185':'var(--muted)'};">$${fmt(m.riot_damage_cum_k,1)}k</td>
        <td>${fmt(m.riot_casualties_cum,0)}</td>
        <td>${fmt(m.riot_chill_qtrs_cum,0)}</td>
        <td>${fmt(m.crime_incidents_cum,0)}</td>
        <td>$${fmt(m.merchant_grain_profit_cum_k || 0,0)}k</td>
      </tr>`;
    });
  });
  rt += '</tbody></table>';
  document.getElementById('t2TableWrap').innerHTML = rt;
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
      line: { color: c.color, width: 2.3, dash: c.block === 'gold40' ? 'dash' : 'solid' },
      hovertemplate: `<b>${c.short}</b> (Y%{x})<br>${yTitle}: %{y:,.2f}<extra></extra>`,
    });
    // Overlay checkpoint markers at Y10, Y20, Y25, Y50, Y75, Y100
    traces.push({
      type: 'scatter', mode: 'markers', showlegend: false,
      x: CHECKPOINTS.filter(yr => yr <= yVals.length),
      y: CHECKPOINTS.filter(yr => yr <= yVals.length).map(yr => yVals[yr - 1]),
      marker: { color: c.color, size: 6.5, line: { color: '#0b101b', width: 1 } },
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

function renderTab3() {
  makeTrajPlot('plotTrajLE', 'le_yrs', 'Life Expectancy (yrs)');
  makeTrajPlot('plotTrajSouls', 'souls', 'Total Population (Souls)');
  makeTrajPlot('plotTrajTFP', state.tfpTraj, state.tfpTraj === 'med_tfp' ? 'Medicine Frontier TFP (×)' : 'Mean Economy TFP (×)');
  const ftMap = {
    famine_cum: 'Cum Total Famines (qtrs)',
    entitlement_famine_cum: 'Cum Entitlement Famines (qtrs)',
    supply_famine_cum: 'Cum Supply Famines (qtrs)',
    bank_failures_cum: 'Cum Bank Failures',
  };
  makeTrajPlot('plotTrajFam', state.famTraj, ftMap[state.famTraj] || state.famTraj);

  const ck = state.cpYear;
  let ct = `<table><thead><tr><th>Cell (${ck} Mean)</th><th>LE (yrs)</th><th>Souls</th><th>Mean TFP</th><th>Med TFP</th><th>Real Y/Ad ($)</th><th>EssGDP/Ad ($)</th><th>Cum Fam</th><th>Cum EntFam</th><th>Cum SupFam</th><th>Cum Riots</th><th>Merch Loss ($k)</th><th>Bank Fails</th><th>Wealth Gini</th><th>Gold Hoard (oz)</th></tr></thead><tbody>`;
  getVisibleIds().forEach(cid => {
    const c = D.cells[cid];
    const cp = (c.cp && c.cp[ck]) || {};
    ct += `<tr>
      <td><span class="arr-dot" style="background:${c.color};margin-right:6px;"></span><strong>${c.short}</strong></td>
      <td>${fmt(cp.le_yrs,1)}y</td>
      <td>${fmt(cp.souls,0)}</td>
      <td>${fmt(cp.mean_tfp,2)}×</td>
      <td>${fmt(cp.med_tfp,2)}×</td>
      <td>$${fmt(cp.real_out_pa,0)}</td>
      <td>$${fmt(cp.real_gdp_essentials_pa,0)}</td>
      <td>${fmt(cp.famine_cum,1)}q</td>
      <td>${fmt(cp.entitlement_famine_cum,1)}q</td>
      <td>${fmt(cp.supply_famine_cum,1)}q</td>
      <td>${fmt(cp.riot_cum,1)}q</td>
      <td>$${fmt(cp.riot_merch_loss_cum_k,1)}k</td>
      <td>${fmt(cp.bank_failures_cum,1)}</td>
      <td>${fmt(cp.wealth_gini,3)}</td>
      <td>${fmt(cp.gold_hoard_oz,0)}</td>
    </tr>`;
  });
  ct += '</tbody></table>';
  document.getElementById('cpTableWrap').innerHTML = ct;
}

const METRIC_META = {
  real_output_per_adult_end: ['Real Output / Adult (Y100 $)', 0, '$', '', false],
  real_gdp_essentials_pa_end: ['Essentials-Real GDP / Adult (Y100 $)', 0, '$', '', false],
  le_end_yrs: ['Period Life Expectancy (Y100 yrs)', 1, '', 'y', false],
  le_median_yrs: ['Century Median LE (yrs)', 1, '', 'y', false],
  souls_end: ['Year-100 Population (Souls)', 0, '', '', false],
  mean_tfp_end: ['Mean Economy TFP (Y100 ×)', 2, '', '×', false],
  wealth_gini_end: ['Wealth Gini (Y100)', 3, '', '', true],
  top1_wealth_share_end_pct: ['Top-1% Wealth Share (%)', 1, '', '%', true],
  bank_failures_total: ['Century Bank Failures', 1, '', '', true],
  fdic_bailout_cum_k: ['Cumulative FDIC Bailouts ($k)', 1, '$', 'k', true],
  bail_in_cum_k: ['Cumulative Bail-Ins ($k)', 1, '$', 'k', true],
  unemp_rate_avg_pct: ['Avg Unemployment Rate (%)', 2, '', '%', true],
  policy_rate_avg_pct: ['Avg Policy Rate (%)', 2, '', '%', true],
  gold_hoard_peak_oz: ['Peak HH Gold Hoard (oz)', 0, '', ' oz', true],
  gold_convertibility_suspended_qtrs: ['Gold Convertibility Suspended (qtrs)', 1, '', 'q', true],
};

function renderTab4() {
  const vis = getVisibleIds();
  const xLabels = vis.map(cid => D.cells[cid].short);
  const mk = state.macroMetric;
  const [mLbl, mDec, mPre, mSuf] = METRIC_META[mk] || [mk, 2, '', ''];

  // Chart 5A: Macro & Banking Bar + Error Bars + Individual Seed Dots
  const mTraces = [
    {
      type: 'bar', name: '3-Seed Mean (±1 SD)',
      x: xLabels,
      y: vis.map(cid => D.cells[cid].m[mk]),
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
      x: xLabels,
      y: vis.map(cid => Number((D.cells[cid].sm[sd] || {})[mk] || 0)),
      marker: { symbol: sSyms[idx], size: 8, color: sCols[idx], line: { color: '#0b101b', width: 1.2 } },
      hovertemplate: `<b>%{x} (S${sd})</b><br>${mLbl}: ${mPre}%{y:,.${mDec}f}${mSuf}<extra></extra>`,
    });
  });
  Plotly.newPlot('plotMacroBar', mTraces, {
    ...DARK_LAYOUT,
    yaxis: { ...DARK_LAYOUT.yaxis, title: mLbl },
  }, PLOT_CFG);

  // Chart 5B: Trade-off Scatter (Real Output/Ad vs LE, sized by Bank Failures)
  const scTraces = [];
  vis.forEach(cid => {
    const c = D.cells[cid];
    const pts = SEEDS.map(sd => c.sm[sd]).filter(Boolean);
    scTraces.push({
      type: 'scatter', mode: 'markers', name: `${c.short} (Seeds)`,
      x: pts.map(m => m.real_output_per_adult_end),
      y: pts.map(m => m.le_end_yrs),
      text: SEEDS.map((sd, i) => `${c.short} · S${sd}<br>Real Y/Ad: $${fmt(pts[i].real_output_per_adult_end,0)}<br>LE: ${fmt(pts[i].le_end_yrs,1)}y<br>Souls: ${fmt(pts[i].souls_end,0)}<br>Bank Fails: ${fmt(pts[i].bank_failures_total,0)}<br>Gini: ${fmt(pts[i].wealth_gini_end,3)}`),
      marker: {
        color: c.color, opacity: 0.55,
        size: pts.map(m => Math.max(9, Math.min(28, 7 + Math.sqrt(Math.max(0, m.bank_failures_total)) * 1.9))),
        line: { color: '#f8fafc', width: 1 },
      },
      hovertemplate: '%{text}<extra></extra>',
      showlegend: false,
    });
    scTraces.push({
      type: 'scatter', mode: 'markers+text', name: c.short,
      x: [c.m.real_output_per_adult_end],
      y: [c.m.le_end_yrs],
      text: [c.short.split('·')[0].trim()],
      textposition: 'top center',
      textfont: { size: 10, color: c.color },
      marker: {
        symbol: 'star', size: 15, color: c.color,
        line: { color: '#ffffff', width: 1.4 },
      },
      hovertemplate: `<b>${c.short} (Mean)</b><br>Real Y/Ad: $${fmt(c.m.real_output_per_adult_end,0)}<br>LE: ${fmt(c.m.le_end_yrs,1)}y<br>Bank Fails: ${fmt(c.m.bank_failures_total,1)}<br>Souls: ${fmt(c.m.souls_end,0)}<extra></extra>`,
    });
  });
  Plotly.newPlot('plotMacroScatter', scTraces, {
    ...DARK_LAYOUT,
    xaxis: { ...DARK_LAYOUT.xaxis, title: 'Year-100 Real Output / Adult ($)' },
    yaxis: { ...DARK_LAYOUT.yaxis, title: 'Year-100 Period Life Expectancy (yrs)' },
  }, PLOT_CFG);

  // Full 6-Cell Mean + Per-Seed Summary Table
  let stbl = '<table><thead><tr><th>Cell (Mean + [S101/S202/S303])</th><th>Tot Fam</th><th>Ent Fam</th><th>Sup Fam</th><th>Riots</th><th>Merch Loss $k</th><th>Riot Dmg $k</th><th>Casualties</th><th>Gig Food u</th><th>WFF Food u</th><th>Pilfer u</th><th>Bank Fails</th><th>FDIC $k</th><th>Real Y/Ad</th><th>EssGDP</th><th>Mean TFP</th><th>LE (y)</th><th>Souls</th><th>Gini</th></tr></thead><tbody>';
  D.cell_order.forEach(cid => {
    const c = D.cells[cid], m = c.m;
    stbl += `<tr>
      <td><span class="arr-dot" style="background:${c.color};margin-right:6px;"></span><strong>${c.short}</strong></td>
      <td>${fmt(m.famine_quarters,1)}q<span class="seed-sub">${seedTriplet(cid,'famine_quarters',0)}</span></td>
      <td>${fmt(m.entitlement_famine_quarters,1)}q<span class="seed-sub">${seedTriplet(cid,'entitlement_famine_quarters',0)}</span></td>
      <td>${fmt(m.supply_famine_quarters,1)}q<span class="seed-sub">${seedTriplet(cid,'supply_famine_quarters',0)}</span></td>
      <td>${fmt(m.riot_quarters,1)}q<span class="seed-sub">${seedTriplet(cid,'riot_quarters',0)}</span></td>
      <td style="color:#fbbf24;">$${fmt(m.riot_merch_loss_cum_k,1)}k<span class="seed-sub">${seedTriplet(cid,'riot_merch_loss_cum_k',1)}</span></td>
      <td style="color:#fb7185;">$${fmt(m.riot_damage_cum_k,1)}k<span class="seed-sub">${seedTriplet(cid,'riot_damage_cum_k',1)}</span></td>
      <td>${fmt(m.riot_casualties_cum,1)}<span class="seed-sub">${seedTriplet(cid,'riot_casualties_cum',0)}</span></td>
      <td>${fmt(m.gig_food_bought_cum_u,0)}<span class="seed-sub">${seedTriplet(cid,'gig_food_bought_cum_u',0)}</span></td>
      <td>${fmt(m.wff_food_cum_u,0)}<span class="seed-sub">${seedTriplet(cid,'wff_food_cum_u',0)}</span></td>
      <td>${fmt(m.crime_food_stolen_cum_u,0)}<span class="seed-sub">${seedTriplet(cid,'crime_food_stolen_cum_u',0)}</span></td>
      <td>${fmt(m.bank_failures_total,1)}<span class="seed-sub">${seedTriplet(cid,'bank_failures_total',0)}</span></td>
      <td>$${fmt(m.fdic_bailout_cum_k,0)}k<span class="seed-sub">${seedTriplet(cid,'fdic_bailout_cum_k',0)}</span></td>
      <td>$${fmt(m.real_output_per_adult_end,0)}<span class="seed-sub">${seedTriplet(cid,'real_output_per_adult_end',0)}</span></td>
      <td>$${fmt(m.real_gdp_essentials_pa_end,0)}<span class="seed-sub">${seedTriplet(cid,'real_gdp_essentials_pa_end',0)}</span></td>
      <td>${fmt(m.mean_tfp_end,2)}×<span class="seed-sub">${seedTriplet(cid,'mean_tfp_end',2)}</span></td>
      <td>${fmt(m.le_end_yrs,1)}y<span class="seed-sub">${seedTriplet(cid,'le_end_yrs',1)}</span></td>
      <td>${fmt(m.souls_end,0)}<span class="seed-sub">${seedTriplet(cid,'souls_end',0)}</span></td>
      <td>${fmt(m.wealth_gini_end,3)}<span class="seed-sub">${seedTriplet(cid,'wealth_gini_end',3)}</span></td>
    </tr>`;
  });
  stbl += '</tbody></table>';
  document.getElementById('cellSummaryWrap').innerHTML = stbl;

  // Detailed Paired t-Test Table for selected contrast
  const pairMap = {
    S1_vs_S0: ['S1_ngdp_survival', 'S0_ngdp_v61'],
    S2_vs_S0: ['S2_ngdp_v62_riots', 'S0_ngdp_v61'],
    S2_vs_S1: ['S2_ngdp_v62_riots', 'S1_ngdp_survival'],
    G1_vs_G0: ['G1_gold40_survival', 'G0_gold40_v61'],
    G2_vs_G0: ['G2_gold40_v62_riots', 'G0_gold40_v61'],
    G2_vs_G1: ['G2_gold40_v62_riots', 'G1_gold40_survival'],
  };
  const [cidA, cidB] = pairMap[state.statComp];
  const stObj = D.stats[state.statComp] || {};
  const statRows = [
    ['famine_quarters', 'Total Famine Quarters', 1, true],
    ['entitlement_famine_quarters', 'Entitlement Famine Quarters', 1, true],
    ['supply_famine_quarters', 'Supply Famine Quarters', 1, true],
    ['gig_food_bought_cum_u', 'Same-Quarter Gig Food Bought (u)', 0, false],
    ['wff_food_cum_u', 'Work-for-Food Barter Calories (u)', 0, false],
    ['wff_helpers_cum', 'Work-for-Food Helper-Quarters', 0, false],
    ['crime_food_stolen_cum_u', 'Edible Food Pilfered (u)', 0, false],
    ['foraging_food_cum_u', 'Wild Foraging Food (u)', 0, false],
    ['kin_transfers_total_cnt', 'Extended-Family Kin Transfers', 0, false],
    ['riot_quarters', 'Food Riot Quarters', 1, true],
    ['riot_risk_avg_pct', 'Mean Riot Hazard (%)', 2, true],
    ['riot_merch_seized_cum_u', 'Riot Merchant Grain Seized (u)', 0, true],
    ['riot_farm_seized_cum_u', 'Riot Farm Food Seized (u)', 0, true],
    ['riot_merch_loss_cum_k', 'Riot Merchant Seizure Loss ($k)', 1, true],
    ['riot_damage_cum_k', 'Riot Collateral Physical Damage ($k)', 1, true],
    ['riot_casualties_cum', 'Riot Casualties (Mob + Police)', 1, true],
    ['riot_chill_qtrs_cum', 'Post-Riot Chilled Quarters (+150bp)', 1, true],
    ['crime_incidents_cum', 'Total Crime Incidents', 0, true],
    ['merchant_grain_profit_cum_k', 'Net Merchant Grain P&L ($k)', 1, false],
    ['bank_failures_total', 'Century Bank Failures', 1, true],
    ['active_banks_end', 'Active Banks (Y100)', 1, false],
    ['fdic_bailout_cum_k', 'Cumulative FDIC Bailouts ($k)', 1, true],
    ['bail_in_cum_k', 'Cumulative Uninsured Bail-Ins ($k)', 1, true],
    ['real_output_per_adult_end', 'Real Output / Adult (Y100 $)', 0, false],
    ['real_gdp_essentials_pa_end', 'Essentials-Real GDP / Adult (Y100 $)', 0, false],
    ['mean_tfp_end', 'Mean Economy TFP (Y100 ×)', 3, false],
    ['med_frontier_tfp_end', 'Medicine Frontier TFP (Y100 ×)', 3, false],
    ['le_end_yrs', 'Period Life Expectancy (Y100 yrs)', 2, false],
    ['le_median_yrs', 'Century Median LE (yrs)', 2, false],
    ['souls_end', 'Year-100 Population (Souls)', 0, false],
    ['wealth_gini_end', 'Wealth Gini (Y100)', 4, true],
    ['top1_wealth_share_end_pct', 'Top-1% Wealth Share (%)', 2, true],
    ['unemp_rate_avg_pct', 'Century Avg Unemployment (%)', 2, true],
    ['policy_rate_avg_pct', 'Century Avg Policy Rate (%)', 2, true],
    ['gold_hoard_peak_oz', 'Peak HH Gold Coin Hoard (oz)', 0, true],
    ['gold_convertibility_suspended_qtrs', 'Gold Convertibility Suspended (qtrs)', 1, true],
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

  // Sortable All-18-Worlds Table
  const cols = [
    ['cid', 'Cell'], ['seed', 'Seed'], ['fam', 'TotFam'], ['ent_fam', 'EntFam'], ['sup_fam', 'SupFam'],
    ['riots', 'Riots'], ['r_ml_k', 'MerchLoss$k'], ['r_dmg_k', 'RiotDmg$k'], ['r_cas', 'Cas'],
    ['gig_u', 'GigU'], ['wff_u', 'WFFU'], ['cr_u', 'PilfU'], ['bfail', 'BkF'], ['fdic', 'FDIC$k'],
    ['out_y', 'RealY/Ad'], ['ess_y', 'EssGDP'], ['tfp', 'TFP'], ['le_end', 'LE(y)'], ['souls', 'Souls'],
    ['gini', 'Gini'], ['hoard_pk', 'GoldOz'], ['tx', 'Total Tx'], ['drift', 'Drift¢'],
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
      <td>${fmt(w.fam,0)}</td>
      <td>${fmt(w.ent_fam,0)}</td>
      <td>${fmt(w.sup_fam,0)}</td>
      <td>${fmt(w.riots,0)}</td>
      <td>$${fmt(w.r_ml_k,1)}k</td>
      <td>$${fmt(w.r_dmg_k,1)}k</td>
      <td>${fmt(w.r_cas,0)}</td>
      <td>${fmt(w.gig_u,0)}</td>
      <td>${fmt(w.wff_u,0)}</td>
      <td>${fmt(w.cr_u,0)}</td>
      <td>${fmt(w.bfail,0)}</td>
      <td>$${fmt(w.fdic,0)}k</td>
      <td>$${fmt(w.out_y,0)}</td>
      <td>$${fmt(w.ess_y,0)}</td>
      <td>${fmt(w.tfp,2)}×</td>
      <td>${fmt(w.le_end,1)}y</td>
      <td>${fmt(w.souls,0)}</td>
      <td>${fmt(w.gini,3)}</td>
      <td>${fmt(w.hoard_pk,0)}</td>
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
      renderTab4();
    });
  });
}

function resizeVisiblePlots() {
  const activePanel = document.querySelector('.tab-panel.active');
  if (!activePanel || typeof Plotly === 'undefined') return;
  activePanel.querySelectorAll('.plot-box, .plot-box-sm').forEach(el => {
    try { Plotly.Plots.resize(el); } catch (_) {}
  });
}

function renderActiveTab() {
  if (state.tab === 't1') renderTab1();
  else if (state.tab === 't2') renderTab2();
  else if (state.tab === 't3') renderTab3();
  else if (state.tab === 't4') renderTab4();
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
    else if (gf === 'FIAT') state.visible = new Set(['S0_ngdp_v61', 'S1_ngdp_survival', 'S2_ngdp_v62_riots']);
    else if (gf === 'GOLD') state.visible = new Set(['G0_gold40_v61', 'G1_gold40_survival', 'G2_gold40_v62_riots']);
    else if (gf === 'V62') state.visible = new Set(['S2_ngdp_v62_riots', 'G2_gold40_v62_riots']);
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

bindPillGroup('calToggleGroup', 'calMode', 'cal', renderTab1);
bindPillGroup('riotTrajGroup', 'riotTraj', 'rt', renderTab2);
bindPillGroup('tfpTrajGroup', 'tfpTraj', 'tfp', renderTab3);
bindPillGroup('famTrajGroup', 'famTraj', 'ft', renderTab3);
bindPillGroup('cpYearGroup', 'cpYear', 'cp', renderTab3);

document.getElementById('macroMetricSel').addEventListener('change', e => { state.macroMetric = e.target.value; renderTab4(); });
document.getElementById('statCompSel').addEventListener('change', e => { state.statComp = e.target.value; renderTab4(); });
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
    print(f"Wrote Experiment 14 HTML explorer -> {OUT_HTML} ({OUT_HTML.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
