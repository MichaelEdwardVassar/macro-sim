"""
explorer_v53.py
Deep Micro-Telemetry Collector & Self-Contained Interactive HTML Dashboard Generator for AB-SFC v5.3+.

Captures quarter-by-quarter cross-sectional distributions across:
  1. Demographics, Age Pyramid, Health, Realized Death Ages & Actuarial Period Life Expectancy (e18 + 18)
  2. Food Production, Farm Employment, Buffer Inventories, Land Rents & 4-Band Citizen Nutrition
  3. Housing Tenure, Order-Book Listings/DOM, BTL Mortgages/Fire-Sales & Luxury Estate Size Tiers
  4. All 9 Sectors (Firms, Prices, Workers, Vacancies, Inventory, TFP, ROI) & Mortal-Firm Flows
  5. All 5 Skill Guilds + Public Civil Service (GOV_POLICE, GOV_EDU) & Wage/Leisure Distributions
  6. 9-Pair Zero-Sum SFC Balance Sheets, Wealth Percentiles/Gini, Sovereign T-Bills & Crime

Usage:
  .venv/bin/python explorer_v53.py --years 30 --seed 42
  .venv/bin/python explorer_v53.py --years 30 --seed 42 --schedule "41:fed=12.0,tax_top=45" --serve
"""
from __future__ import annotations
import argparse
import http.server
import json
import math
import socketserver
import statistics
import webbrowser
from pathlib import Path
from typing import Any, Dict, List

from clean_sfc_v5_0 import SECTORS, GUILDS
from manual_policy_sim_v53 import ControllableMacroEconomyV53, parse_policy_schedule


def compute_gini(values: List[float]) -> float:
    vals = sorted(max(0.0, float(v)) for v in values)
    n = len(vals)
    tot = sum(vals)
    if n == 0 or tot <= 1e-9:
        return 0.0
    cum = sum((i + 1) * v for i, v in enumerate(vals))
    return round((2.0 * cum) / (n * tot) - (n + 1.0) / n, 3)


def pctile(sorted_vals: List[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(round(p * (len(sorted_vals) - 1)))))
    return sorted_vals[idx]


def compute_period_life_expectancy_yrs(alive_citizens: List[Any]) -> float:
    """
    Computes actuarial period life expectancy at age 18 (18 + e_18) in years
    from the current cross-sectional health/nutrition state and Gompertz mortality hazard.
    """
    if not alive_citizens:
        return 75.0
    mean_ill = sum(c.illness_severity ** 2 for c in alive_citizens) / len(alive_citizens)
    mean_mal = sum(max(0.0, 0.55 - c.nutrition) for c in alive_citizens) / len(alive_citizens)
    surv = 1.0
    exp_qtrs_above_18 = 0.0
    # Integrate quarterly survival from age 18 (72q) up to age 125 (500q)
    for age_q in range(72, 501):
        age_yrs = age_q / 4.0
        gompertz = 0.00006 * math.exp(0.068 * max(0.0, min(55.0, age_yrs - 44.0)))
        p_die_q = min(0.85, 0.00015 + gompertz + 0.05 * mean_ill + 0.10 * mean_mal)
        exp_qtrs_above_18 += surv
        surv *= (1.0 - p_die_q)
        if surv < 1e-4:
            break
    return round(18.0 + exp_qtrs_above_18 / 4.0, 1)


def collect_simulation_telemetry(
    years: int = 30,
    seed: int = 42,
    fed: float | None = None,
    tax_top: float | None = None,
    reserve_req: float = 10.0,
    gov_spend: float = 1.0,
    schedule_spec: str = "",
) -> Dict[str, Any]:
    total_quarters = years * 4
    sim = ControllableMacroEconomyV53(
        world_seed=seed,
        nat_seed=seed + 90_000,
        init_reserve_req_pct=reserve_req,
        init_gov_spend_mult=gov_spend,
    )
    if fed is not None or tax_top is not None or gov_spend != 1.0:
        sim.set_manual_policy(
            fed_rate_pct=fed,
            top_tax_pct=tax_top,
            reserve_req_pct=reserve_req,
            gov_spend_mult=gov_spend,
        )

    sched = parse_policy_schedule(schedule_spec)
    known_alive = {k for k, c in sim.citizens.items() if c.alive}
    all_death_ages: List[float] = []
    rolling_deaths_window: List[List[float]] = []
    quarters_data: List[Dict[str, Any]] = []

    for q in range(1, total_quarters + 1):
        if q in sched:
            sim.set_manual_policy(**sched[q])
        if (q + 1) in sched:
            nxt = sched[q + 1]
            sim.set_forward_guidance(
                fed_rate_pct=nxt.get("fed_rate_pct"),
                top_tax_pct=nxt.get("top_tax_pct"),
            )

        prev_pop = len(known_alive)
        prev_kids = sum(len(sim.citizens[k].dependents_qtrs) for k in known_alive)
        state, diag = sim.step_town()

        cur_alive_ids = {k for k, c in sim.citizens.items() if c.alive}
        just_died = known_alive - cur_alive_ids
        just_graduated = cur_alive_ids - known_alive
        q_death_ages = [round(sim.citizens[hid].age_qtrs / 4.0, 2) for hid in just_died]
        all_death_ages.extend(q_death_ages)
        rolling_deaths_window.append(q_death_ages)
        if len(rolling_deaths_window) > 20:
            rolling_deaths_window.pop(0)
        known_alive = cur_alive_ids

        alive_c = [sim.citizens[hid] for hid in cur_alive_ids]
        n_adults = len(alive_c)
        n_kids = sum(len(c.dependents_qtrs) for c in alive_c)
        births_est = max(0, n_kids - (prev_kids - len(just_graduated)))
        n_retirees = sum(1 for c in alive_c if c.retired)
        n_working_age = n_adults - n_retirees
        n_landlords = sum(1 for c in alive_c if c.is_landlord)

        # Age brackets: Kids (<18), 18-29, 30-44, 45-64, 65-79, 80+
        age_bins = {
            "0_17": n_kids,
            "18_29": sum(1 for c in alive_c if 72 <= c.age_qtrs < 120),
            "30_44": sum(1 for c in alive_c if 120 <= c.age_qtrs < 180),
            "45_64": sum(1 for c in alive_c if 180 <= c.age_qtrs < 260),
            "65_79": sum(1 for c in alive_c if 260 <= c.age_qtrs < 320),
            "80_plus": sum(1 for c in alive_c if c.age_qtrs >= 320),
        }
        adult_ages_yrs = sorted(c.age_qtrs / 4.0 for c in alive_c)
        recent_deaths = [a for sub in rolling_deaths_window for a in sub]
        recent_deaths_sorted = sorted(recent_deaths)
        period_le = compute_period_life_expectancy_yrs(alive_c)

        # Food & Nutrition telemetry
        nutr_vals = [c.nutrition for c in alive_c]
        nutr_bands = {
            "severe_lt_70": sum(1 for x in nutr_vals if x < 0.70),
            "econ_70_85": sum(1 for x in nutr_vals if 0.70 <= x < 0.85),
            "healthy_85_98": sum(1 for x in nutr_vals if 0.85 <= x < 0.98),
            "gourmet_ge_98": sum(1 for x in nutr_vals if x >= 0.98),
        }
        food_firms = [f for f in sim.firms.values() if f.sector == "FOOD"]
        p_food_avg = round(
            (sum(f.price_cents for f in food_firms) / max(1, len(food_firms))) / 100.0, 2
        )
        food_inv = round(sum(f.inventory for f in food_firms), 1)
        food_workers = sum(len(f.workers) for f in food_firms)

        # Housing & Luxury Estate Tiers
        owners = [c for c in alive_c if c.housing_stock >= 0.20]
        owner_stocks = sorted(c.housing_stock for c in owners)
        house_tiers = {
            "non_owners": n_adults - len(owners),
            "starter_lt_1_25": sum(1 for h in owner_stocks if h < 1.25),
            "comfort_1_25_1_5": sum(1 for h in owner_stocks if 1.25 <= h < 1.50),
            "spacious_1_5_2_0": sum(1 for h in owner_stocks if 1.50 <= h < 2.00),
            "luxury_2_0_3_0": sum(1 for h in owner_stocks if 2.00 <= h < 3.00),
            "mega_ge_3_0": sum(1 for h in owner_stocks if h >= 3.00),
        }
        tot_owner_u = round(sum(owner_stocks), 1)
        tot_extra_u = round(sum(sum(c.extra_whole_homes) for c in alive_c), 1)
        tot_rental_u = round(sum(c.rental_housing_stock for c in alive_c), 1)

        # Wealth & Durable Luxury Distributions
        deposits_usd = sorted(
            (sim.ledger.get(c.hid, "deposit") + sim.ledger.get(c.hid, "tbills")) / 100.0
            for c in alive_c
        )
        net_worths_usd = sorted(
            (
                sim.ledger.get(c.hid, "deposit")
                + sim.ledger.get(c.hid, "tbills")
                + sim.ledger.get(c.hid, "loan_liab")
                + sim.ledger.get(c.hid, "mortgage_liab")
                + int((c.housing_stock + sum(c.extra_whole_homes) + c.rental_housing_stock) * sim.house_price_cents)
                + int(c.land_parcels * sim.land_price_cents)
            ) / 100.0
            for c in alive_c
        )

        # 9-Sector Cross-Section
        sector_rows: Dict[str, Dict[str, Any]] = {}
        for s in SECTORS:
            sf = [f for f in sim.firms.values() if f.sector == s]
            n_sf = len(sf)
            sector_rows[s] = {
                "firms": n_sf,
                "workers": sum(len(f.workers) for f in sf),
                "vacancies": sum(f.open_vacancies + f.open_vacancies_unskilled for f in sf),
                "avg_price": round((sum(f.price_cents for f in sf) / max(1, n_sf)) / 100.0, 2) if n_sf else 0.0,
                "inventory": round(sum(f.inventory for f in sf), 1),
                "mean_tfp": round(sum(f.tfp() for f in sf) / max(1, n_sf), 4) if n_sf else 1.0,
                "mean_roi_pct": round(100.0 * sum(f.expected_roi for f in sf) / max(1, n_sf), 1) if n_sf else 0.0,
            }

        # 5-Guild Labor Cross-Section
        guild_rows: Dict[str, Dict[str, Any]] = {}
        avg_unsk_w = round(
            (sum(f.unskilled_wage_cents for f in sim.firms.values()) / max(1, len(sim.firms))) / 100.0, 2
        )
        from clean_sfc_v5_0 import GUILD_HOME_SECTOR
        for g in GUILDS:
            gc = [c for c in alive_c if not c.retired and not c.is_landlord and c.guild == g]
            emp_gc = sum(1 for c in gc if c.employed_at is not None)
            app_gc = sum(1 for c in alive_c if c.apprentice_in == g)
            unemp_gc = sum(1 for c in gc if c.employed_at is None and c.apprentice_in is None and c.health >= 0.45)
            if g == "UNSKILLED":
                w_usd = avg_unsk_w
            else:
                hs = GUILD_HOME_SECTOR[g]
                hf = [f for f in sim.firms.values() if f.sector == hs]
                w_usd = round((sum(f.guild_wage_cents for f in hf) / max(1, len(hf))) / 100.0, 2) if hf else 0.0
            guild_rows[g] = {
                "members": len(gc),
                "employed": emp_gc,
                "unemployed": unemp_gc,
                "apprentices": app_gc,
                "wage_usd": w_usd,
            }

        # SFC Bank & Macro Balance Sheet Snapshot ($k USD)
        bal = sim.ledger.balances
        sfc_net_cents = sum(bal.values())
        banks_snap = {}
        for b in sim.banks:
            banks_snap[b] = {
                "deposits_k": round(-sim.ledger.get(b, "deposit_liab") / 100_000.0, 1),
                "loans_k": round(sim.ledger.get(b, "loans") / 100_000.0, 1),
                "mortgages_k": round(sim.ledger.get(b, "mortgages") / 100_000.0, 1),
                "reserves_k": round(sim.ledger.get(b, "reserves") / 100_000.0, 1),
                "tbills_k": round(sim.ledger.get(b, "tbills") / 100_000.0, 1),
                "equity_k": round(-sim.ledger.get(b, "bank_equity") / 100_000.0, 1),
                "car_pct": round(100.0 * sim._bank_car(b), 2),
                "loan_rate_pct": round(100.0 * sim._loan_rate(b), 2),
            }

        quarters_data.append({
            "q": q,
            "year": round(q / 4.0, 2),
            "state": state,
            "diag": diag,
            "pop": {
                "adults": n_adults,
                "kids": n_kids,
                "total_souls": n_adults + n_kids,
                "working_age": n_working_age,
                "retirees": n_retirees,
                "landlords": n_landlords,
                "births": births_est,
                "deaths": len(q_death_ages),
                "graduated": len(just_graduated),
                "mean_adult_age": round(sum(adult_ages_yrs) / max(1, n_adults), 1),
                "max_adult_age": round(adult_ages_yrs[-1], 1) if adult_ages_yrs else 0.0,
                "mean_health": round(sum(c.health for c in alive_c) / max(1, n_adults), 3),
                "sick_share_pct": round(100.0 * sum(1 for c in alive_c if c.illness_severity > 0.05) / max(1, n_adults), 1),
                "period_life_exp_yrs": period_le,
                "rolling_death_age_mean": round(statistics.mean(recent_deaths_sorted), 1) if recent_deaths_sorted else None,
                "rolling_death_age_median": round(statistics.median(recent_deaths_sorted), 1) if recent_deaths_sorted else None,
                "rolling_death_age_p90": round(pctile(recent_deaths_sorted, 0.90), 1) if recent_deaths_sorted else None,
                "age_bins": age_bins,
            },
            "food": {
                "farms": len(food_firms),
                "farmworkers": food_workers,
                "avg_price_usd": p_food_avg,
                "end_inventory_u": food_inv,
                "mean_nutrition": round(sum(nutr_vals) / max(1, len(nutr_vals)), 3),
                "bands": nutr_bands,
            },
            "housing_detail": {
                "owners_count": len(owners),
                "tot_owner_u": tot_owner_u,
                "tot_extra_u": tot_extra_u,
                "tot_rental_u": tot_rental_u,
                "median_owner_u": round(pctile(owner_stocks, 0.50), 2),
                "p90_owner_u": round(pctile(owner_stocks, 0.90), 2),
                "max_owner_u": round(owner_stocks[-1], 2) if owner_stocks else 0.0,
                "luxury_15_plus": house_tiers["spacious_1_5_2_0"] + house_tiers["luxury_2_0_3_0"] + house_tiers["mega_ge_3_0"],
                "luxury_20_plus": house_tiers["luxury_2_0_3_0"] + house_tiers["mega_ge_3_0"],
                "tiers": house_tiers,
            },
            "wealth": {
                "liquid_p10": round(pctile(deposits_usd, 0.10), 1),
                "liquid_p50": round(pctile(deposits_usd, 0.50), 1),
                "liquid_p90": round(pctile(deposits_usd, 0.90), 1),
                "networth_p50": round(pctile(net_worths_usd, 0.50), 1),
                "networth_p90": round(pctile(net_worths_usd, 0.90), 1),
                "networth_gini": compute_gini(net_worths_usd),
            },
            "sectors": sector_rows,
            "guilds": guild_rows,
            "banks": banks_snap,
            "sfc_net_cents": sfc_net_cents,
        })

    all_d_sorted = sorted(all_death_ages)
    summary = {
        "seed": seed,
        "years": years,
        "total_quarters": total_quarters,
        "total_tx": sim.ledger.tx_seq,
        "total_deaths": len(all_d_sorted),
        "all_deaths_mean_yrs": round(statistics.mean(all_d_sorted), 1) if all_d_sorted else 0.0,
        "all_deaths_median_yrs": round(statistics.median(all_d_sorted), 1) if all_d_sorted else 0.0,
        "all_deaths_p90_yrs": round(pctile(all_d_sorted, 0.90), 1) if all_d_sorted else 0.0,
        "all_deaths_max_yrs": round(all_d_sorted[-1], 1) if all_d_sorted else 0.0,
    }
    return {"summary": summary, "quarters": quarters_data}


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>AB-SFC v5.3+ Macro & Micro Explorer</title>
  <script src="https://www.gstatic.com/antigravity/web/dev/tailwindcss.min.js"></script>
</head>
<body class="bg-[var(--background)] text-[var(--foreground)] antialiased p-3 sm:p-5 m-0">
  <div class="max-w-7xl mx-auto space-y-4 min-w-0">
    <!-- Header & Quarter Scrubber -->
    <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-3.5 sm:p-4 space-y-3">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <div class="min-w-0">
          <div class="flex items-center gap-2 flex-wrap">
            <h1 class="text-base sm:text-lg font-semibold tracking-tight">AB-SFC v5.3+ Closed-Economy Explorer</h1>
            <span id="sfcBadge" class="text-xs px-2 py-0.5 rounded-full font-mono bg-[var(--secondary)] text-[var(--success)]">SFC $0.00</span>
          </div>
          <p id="subHeader" class="text-xs text-[var(--muted-foreground)] mt-0.5"></p>
        </div>
        <div class="flex items-center gap-1.5 flex-wrap text-xs" id="quickJumps"></div>
      </div>

      <div class="flex flex-wrap sm:flex-nowrap items-center gap-3 pt-1 border-t border-[var(--border)]">
        <button id="playBtn" class="px-3 py-1.5 rounded-lg text-xs font-medium bg-[var(--primary)] text-[var(--primary-foreground)] shrink-0">Play</button>
        <input id="qSlider" type="range" min="1" max="120" value="120" class="w-full accent-[var(--primary)] cursor-pointer" />
        <span id="qReadout" class="font-mono text-xs sm:text-sm font-semibold tabular-nums shrink-0">Q120 (Yr 30.0)</span>
      </div>
    </div>

    <!-- Top KPI Strip for Selected Quarter -->
    <div id="kpiGrid" class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5"></div>

    <!-- Navigation Tabs -->
    <div class="flex items-center gap-1.5 overflow-x-auto whitespace-nowrap pb-1 border-b border-[var(--border)] text-xs font-medium" id="tabBar">
      <button data-tab="overview" class="tab-btn px-3 py-1.5 rounded-lg">1. Macro & Cycles</button>
      <button data-tab="pop" class="tab-btn px-3 py-1.5 rounded-lg">2. Population & Life Expectancy</button>
      <button data-tab="food" class="tab-btn px-3 py-1.5 rounded-lg">3. Food, Land & Nutrition</button>
      <button data-tab="housing" class="tab-btn px-3 py-1.5 rounded-lg">4. Housing & Luxury Estates</button>
      <button data-tab="firms" class="tab-btn px-3 py-1.5 rounded-lg">5. Sectors, Mortal Firms & Guilds</button>
      <button data-tab="sfc" class="tab-btn px-3 py-1.5 rounded-lg">6. SFC Ledger, Wealth & Public</button>
    </div>

    <!-- Tab Panels -->
    <div id="tabContent" class="space-y-4 min-w-0"></div>
  </div>

  <script>
    const DATA = __TELEMETRY_JSON__;
    const Q = DATA.quarters;
    const N = Q.length;
    let curIdx = N - 1;
    let activeTab = 'overview';
    let playTimer = null;

    function cssVar(name, fallback) {
      const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
      return v || fallback;
    }

    function fmtNum(v, d = 1) {
      if (v === null || v === undefined || Number.isNaN(v)) return '—';
      return Number(v).toLocaleString(undefined, { minimumFractionDigits: d, maximumFractionDigits: d });
    }

    function makeSvgChart({ series, height = 185, yFmt = (v) => fmtNum(v, 1), stacked = false }) {
      const W = 640, H = height;
      const padL = 48, padR = 14, padT = 14, padB = 24;
      const plotW = W - padL - padR, plotH = H - padT - padB;
      const fg = cssVar('--muted-foreground', '#888');
      const gridC = cssVar('--border', '#333');
      const markerC = cssVar('--primary', '#3b82f6');

      let minY = Infinity, maxY = -Infinity;
      if (stacked) {
        minY = 0;
        for (let i = 0; i < N; i++) {
          let s = 0;
          for (const sr of series) s += (sr.values[i] || 0);
          if (s > maxY) maxY = s;
        }
      } else {
        for (const sr of series) {
          for (const v of sr.values) {
            if (v !== null && v !== undefined) {
              if (v < minY) minY = v;
              if (v > maxY) maxY = v;
            }
          }
        }
      }
      if (!Number.isFinite(minY)) { minY = 0; maxY = 1; }
      if (Math.abs(maxY - minY) < 1e-6) { maxY = minY + 1; }
      const spanY = maxY - minY;
      const xAt = (i) => padL + (i / Math.max(1, N - 1)) * plotW;
      const yAt = (v) => padT + plotH - ((v - minY) / spanY) * plotH;

      let gridHtml = '';
      for (let g = 0; g <= 3; g++) {
        const val = minY + (spanY * g) / 3;
        const y = yAt(val).toFixed(1);
        gridHtml += `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="${gridC}" stroke-dasharray="3,3" stroke-width="0.8" />`;
        gridHtml += `<text x="${padL - 5}" y="${Number(y) + 3.5}" text-anchor="end" fill="${fg}" font-size="12">${yFmt(val)}</text>`;
      }
      const xTicks = [0, Math.floor((N - 1) / 3), Math.floor((2 * (N - 1)) / 3), N - 1];
      for (const ti of xTicks) {
        const x = xAt(ti).toFixed(1);
        gridHtml += `<text x="${x}" y="${H - 5}" text-anchor="middle" fill="${fg}" font-size="12">Q${Q[ti].q}</text>`;
      }

      let pathsHtml = '';
      if (stacked) {
        const cum = new Array(N).fill(0);
        for (const sr of series) {
          const topPts = [];
          const botPts = [];
          for (let i = 0; i < N; i++) {
            const y0 = cum[i];
            const y1 = y0 + (sr.values[i] || 0);
            cum[i] = y1;
            topPts.push(`${xAt(i).toFixed(1)},${yAt(y1).toFixed(1)}`);
            botPts.unshift(`${xAt(i).toFixed(1)},${yAt(y0).toFixed(1)}`);
          }
          const d = `M ${topPts.join(' L ')} L ${botPts.join(' L ')} Z`;
          pathsHtml += `<path d="${d}" fill="${sr.color}" fill-opacity="0.55" stroke="${sr.color}" stroke-width="1.3" />`;
        }
      } else {
        for (const sr of series) {
          const pts = [];
          for (let i = 0; i < N; i++) {
            const v = sr.values[i];
            if (v !== null && v !== undefined) {
              pts.push(`${pts.length === 0 ? 'M' : 'L'} ${xAt(i).toFixed(1)} ${yAt(v).toFixed(1)}`);
            }
          }
          pathsHtml += `<path d="${pts.join(' ')}" fill="none" stroke="${sr.color}" stroke-width="2" />`;
          const cv = sr.values[curIdx];
          if (cv !== null && cv !== undefined) {
            pathsHtml += `<circle cx="${xAt(curIdx).toFixed(1)}" cy="${yAt(cv).toFixed(1)}" r="3.8" fill="${sr.color}" />`;
          }
        }
      }

      const mx = xAt(curIdx).toFixed(1);
      const markerHtml = `<line x1="${mx}" y1="${padT}" x2="${mx}" y2="${padT + plotH}" stroke="${markerC}" stroke-width="1.4" stroke-dasharray="4,2" />`;

      const legendHtml = series.map(sr => {
        const cv = sr.values[curIdx];
        return `<span class="inline-flex items-center gap-1.5 text-xs"><span class="w-2.5 h-2.5 rounded-sm inline-block" style="background:${sr.color}"></span><span class="text-[var(--muted-foreground)]">${sr.label}:</span><span class="font-mono font-medium">${cv !== null && cv !== undefined ? yFmt(cv) : '—'}</span></span>`;
      }).join('');

      return `
        <div class="space-y-1.5">
          <div class="flex flex-wrap items-center gap-x-3 gap-y-1">${legendHtml}</div>
          <svg viewBox="0 0 ${W} ${H}" class="w-full h-auto select-none cursor-crosshair chart-svg">
            ${gridHtml}
            ${pathsHtml}
            ${markerHtml}
          </svg>
        </div>`;
    }

    function hBarList(items, maxVal, fmtFn = (v) => v) {
      const m = Math.max(1e-6, maxVal);
      return items.map(it => {
        const pct = Math.min(100, Math.max(0, (it.value / m) * 100)).toFixed(1);
        return `
          <div class="space-y-1">
            <div class="flex justify-between text-xs">
              <span class="text-[var(--muted-foreground)]">${it.label}</span>
              <span class="font-mono tabular-nums font-medium">${fmtFn(it.value)}${it.sub ? ` <span class="text-[var(--muted-foreground)]">(${it.sub})</span>` : ''}</span>
            </div>
            <div class="w-full h-2.5 rounded-full bg-[var(--secondary)] overflow-hidden">
              <div class="h-full rounded-full" style="width:${pct}%; background:${it.color}"></div>
            </div>
          </div>`;
      }).join('');
    }

    function card(title, bodyHtml, subtitle = '') {
      return `
        <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-3.5 space-y-2.5 min-w-0">
          <div class="flex items-baseline justify-between gap-2">
            <h3 class="text-xs sm:text-sm font-semibold">${title}</h3>
            ${subtitle ? `<span class="text-xs text-[var(--muted-foreground)] font-mono">${subtitle}</span>` : ''}
          </div>
          ${bodyHtml}
        </div>`;
    }

    function renderKpis(d) {
      const kpis = [
        { label: 'Total Population', val: `${d.pop.total_souls.toLocaleString()}`, sub: `${d.pop.adults} adults + ${d.pop.kids} kids` },
        { label: 'Life Expectancy (e18)', val: `${fmtNum(d.pop.period_life_exp_yrs, 1)} yrs`, sub: `Med death: ${d.pop.rolling_death_age_median ? fmtNum(d.pop.rolling_death_age_median, 1) + 'y' : '—'}` },
        { label: 'Food & Nutrition', val: `$${fmtNum(d.food.avg_price_usd, 2)}`, sub: `Mean nutr: ${fmtNum(d.food.mean_nutrition * 100, 1)}% (${d.food.farms} farms)` },
        { label: 'House Price / Rent', val: `$${fmtNum(d.state.house_price_usd, 0)}`, sub: `Rent $${fmtNum(d.diag.market_rent_usd, 2)}/q | Own ${d.diag.homeownership_pct}%` },
        { label: 'Luxury Estates (>=1.5u)', val: `${d.housing_detail.luxury_15_plus}`, sub: `${d.housing_detail.luxury_20_plus} estates >=2.0u (max ${fmtNum(d.housing_detail.max_owner_u, 2)}u)` },
        { label: 'Labor, Firms & TFP', val: `${d.state.unemployed}U / ${d.state.unfilled_vacancies}V`, sub: `${d.diag.active_firms} firms | TFP ${fmtNum(d.state.economy_mean_tfp, 4)}` },
      ];
      document.getElementById('kpiGrid').innerHTML = kpis.map(k => `
        <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-2.5 sm:p-3 min-w-0">
          <div class="text-xs text-[var(--muted-foreground)] truncate">${k.label}</div>
          <div class="text-sm sm:text-base font-semibold font-mono tabular-nums mt-0.5">${k.val}</div>
          <div class="text-xs text-[var(--muted-foreground)] truncate mt-0.5">${k.sub}</div>
        </div>`).join('');
    }

    function bindChartClicks() {
      document.querySelectorAll('.chart-svg').forEach(svg => {
        svg.addEventListener('click', (ev) => {
          const rect = svg.getBoundingClientRect();
          const relX = ((ev.clientX - rect.left) / Math.max(1, rect.width)) * 640;
          const frac = Math.min(1, Math.max(0, (relX - 48) / (640 - 48 - 14)));
          curIdx = Math.round(frac * (N - 1));
          document.getElementById('qSlider').value = Q[curIdx].q;
          renderAll();
        });
      });
    }

    function renderTabContent(d) {
      const c1 = cssVar('--chart-1', '#3b82f6');
      const c2 = cssVar('--chart-2', '#10b981');
      const c3 = cssVar('--chart-3', '#f59e0b');
      const c4 = cssVar('--chart-4', '#ef4444');
      const c5 = cssVar('--chart-5', '#8b5cf6');
      const c6 = cssVar('--chart-6', '#06b6d4');
      const el = document.getElementById('tabContent');

      if (activeTab === 'overview') {
        el.innerHTML = `
          <div class="grid grid-cols-1 lg:grid-cols-2 gap-3.5">
            ${card('Monetary & Fiscal Policy Path', makeSvgChart({
              series: [
                { label: 'Fed Rate %', values: Q.map(x => x.state.fed_rate_pct), color: c1 },
                { label: 'Top Tax %', values: Q.map(x => x.state.top_tax_pct), color: c3 },
                { label: 'Annual CPI Infl %', values: Q.map(x => x.state.inflation_ann_pct), color: c4 }
              ],
              yFmt: v => fmtNum(v, 1) + '%'
            }), 'Click any chart to scrub quarter')}
            ${card('Order-Book House Price vs. Agricultural Land ($ USD)', makeSvgChart({
              series: [
                { label: 'House Price $', values: Q.map(x => x.state.house_price_usd), color: c2 },
                { label: 'Land Parcel $', values: Q.map(x => x.state.land_price_usd), color: c5 }
              ],
              yFmt: v => '$' + fmtNum(v, 0)
            }), `Rent $${fmtNum(d.diag.market_rent_usd, 2)}/q`)}
            ${card('Beveridge Dynamics: Unemployed vs. Unfilled Vacancies', makeSvgChart({
              series: [
                { label: 'Unemployed', values: Q.map(x => x.state.unemployed), color: c4 },
                { label: 'Unfilled Vacancies', values: Q.map(x => x.state.unfilled_vacancies), color: c1 },
                { label: 'Choosing Leisure', values: Q.map(x => x.diag.leisure_reducers), color: c2 }
              ],
              yFmt: v => fmtNum(v, 0)
            }), `Avg work hours: ${d.diag.avg_work_hours_pct}%`)}
            ${card('Endogenous Absorptive R&D Productivity (TFP)', makeSvgChart({
              series: [
                { label: 'Economy Mean TFP', values: Q.map(x => x.state.economy_mean_tfp), color: c2 },
                { label: 'Medicine Frontier TFP', values: Q.map(x => x.state.med_frontier_tfp), color: c5 }
              ],
              yFmt: v => fmtNum(v, 4)
            }), `${d.diag.rd_active_firms} R&D-active firms`)}
          </div>`;
      } else if (activeTab === 'pop') {
        const ab = d.pop.age_bins;
        const maxBin = Math.max(ab['0_17'], ab['18_29'], ab['30_44'], ab['45_64'], ab['65_79'], ab['80_plus'], 1);
        const pyramid = hBarList([
          { label: 'Children (<18 yrs, co-residing dependents)', value: ab['0_17'], sub: `${fmtNum(100 * ab['0_17'] / d.pop.total_souls, 1)}%`, color: c6 },
          { label: 'Young Adults (18–29 yrs)', value: ab['18_29'], sub: `${fmtNum(100 * ab['18_29'] / d.pop.total_souls, 1)}%`, color: c1 },
          { label: 'Prime Working (30–44 yrs)', value: ab['30_44'], sub: `${fmtNum(100 * ab['30_44'] / d.pop.total_souls, 1)}%`, color: c2 },
          { label: 'Mature Working (45–64 yrs)', value: ab['45_64'], sub: `${fmtNum(100 * ab['45_64'] / d.pop.total_souls, 1)}%`, color: c3 },
          { label: 'Retirees (65–79 yrs)', value: ab['65_79'], sub: `${fmtNum(100 * ab['65_79'] / d.pop.total_souls, 1)}%`, color: c5 },
          { label: 'Elderly (80+ yrs, max ' + fmtNum(d.pop.max_adult_age, 1) + 'y)', value: ab['80_plus'], sub: `${fmtNum(100 * ab['80_plus'] / d.pop.total_souls, 1)}%`, color: c4 },
        ], maxBin);

        el.innerHTML = `
          <div class="grid grid-cols-1 lg:grid-cols-2 gap-3.5">
            ${card('Total Souls Stacked: Working-Age, Retirees & Children', makeSvgChart({
              stacked: true,
              series: [
                { label: 'Working-Age (18–64)', values: Q.map(x => x.pop.working_age), color: c1 },
                { label: 'Retirees (65+)', values: Q.map(x => x.pop.retirees), color: c5 },
                { label: 'Dependent Kids (<18)', values: Q.map(x => x.pop.kids), color: c6 }
              ],
              yFmt: v => fmtNum(v, 0)
            }), `Q${d.q}: ${d.pop.total_souls} total souls`)}
            ${card('Life Expectancy & Realized Longevity (Years)', makeSvgChart({
              series: [
                { label: 'Period Life Exp (18 + e18)', values: Q.map(x => x.pop.period_life_exp_yrs), color: c2 },
                { label: 'Rolling 5yr Median Death Age', values: Q.map(x => x.pop.rolling_death_age_median), color: c3 },
                { label: 'Rolling 5yr p90 Death Age', values: Q.map(x => x.pop.rolling_death_age_p90), color: c5 },
                { label: 'Mean Living Adult Age', values: Q.map(x => x.pop.mean_adult_age), color: c1 }
              ],
              yFmt: v => fmtNum(v, 1) + 'y'
            }), `30yr max age at death: ${DATA.summary.all_deaths_max_yrs}y (${DATA.summary.total_deaths} deaths)`)}
            ${card(`Age Distribution Pyramid at Q${d.q} (Year ${d.year})`, `<div class="space-y-2.5">${pyramid}</div>`, `Mean adult age: ${d.pop.mean_adult_age}y`)}
            ${card('Quarterly Births, Age-18 Graduations, Deaths & Mean Health', makeSvgChart({
              series: [
                { label: 'Births / qtr', values: Q.map(x => x.pop.births), color: c2 },
                { label: 'Turned 18 / qtr', values: Q.map(x => x.pop.graduated), color: c1 },
                { label: 'Deaths / qtr', values: Q.map(x => x.pop.deaths), color: c4 }
              ],
              yFmt: v => fmtNum(v, 0)
            }), `Mean health: ${fmtNum(d.pop.mean_health * 100, 1)}% | Sick (>5%): ${d.pop.sick_share_pct}%`)}
          </div>`;
      } else if (activeTab === 'food') {
        const nb = d.food.bands;
        const totA = Math.max(1, d.pop.adults);
        const nutrBars = hBarList([
          { label: 'Full Gourmet Nutrition (>= 0.98)', value: nb.gourmet_ge_98, sub: `${fmtNum(100 * nb.gourmet_ge_98 / totA, 1)}%`, color: c2 },
          { label: 'Healthy Comfort Nutrition (0.85 – 0.98)', value: nb.healthy_85_98, sub: `${fmtNum(100 * nb.healthy_85_98 / totA, 1)}%`, color: c1 },
          { label: 'CES Subsistence Economizing (0.70 – 0.85, zero mortality penalty)', value: nb.econ_70_85, sub: `${fmtNum(100 * nb.econ_70_85 / totA, 1)}%`, color: c3 },
          { label: 'Acute Malnutrition (< 0.70, elevated illness/mortality risk)', value: nb.severe_lt_70, sub: `${fmtNum(100 * nb.severe_lt_70 / totA, 1)}%`, color: c4 },
        ], totA);

        el.innerHTML = `
          <div class="grid grid-cols-1 lg:grid-cols-2 gap-3.5">
            ${card('Food Price ($/unit) & Mean Citizen Nutrition Index', makeSvgChart({
              series: [
                { label: 'Food Price ($)', values: Q.map(x => x.food.avg_price_usd), color: c3 },
                { label: 'Mean Nutrition (x100)', values: Q.map(x => x.food.mean_nutrition * 100), color: c2 }
              ],
              yFmt: v => fmtNum(v, 1)
            }), `Fixed Ricardian Land = 1,000 parcels`)}
            ${card('Citizen Nutrition Tiers Over Time (Stacked Adults)', makeSvgChart({
              stacked: true,
              series: [
                { label: 'Full (>=0.98)', values: Q.map(x => x.food.bands.gourmet_ge_98), color: c2 },
                { label: 'Healthy (0.85–0.98)', values: Q.map(x => x.food.bands.healthy_85_98), color: c1 },
                { label: 'Subsistence Econ (0.70–0.85)', values: Q.map(x => x.food.bands.econ_70_85), color: c3 },
                { label: 'Malnourished (<0.70)', values: Q.map(x => x.food.bands.severe_lt_70), color: c4 }
              ],
              yFmt: v => fmtNum(v, 0)
            }), `Q${d.q} Mean nutrition: ${fmtNum(d.food.mean_nutrition, 3)}`)}
            ${card(`Nutrition Distribution at Q${d.q} (${d.pop.adults} Adults)`, `<div class="space-y-2.5">${nutrBars}</div>`, `${d.food.farms} active farms`)}
            ${card('Agricultural Labor & Ending Food Buffer Inventory', makeSvgChart({
              series: [
                { label: 'Farmworkers Employed', values: Q.map(x => x.food.farmworkers), color: c1 },
                { label: 'Ending Food Buffer (units)', values: Q.map(x => x.food.end_inventory_u), color: c6 },
                { label: 'Active FOOD Firms', values: Q.map(x => x.food.farms), color: c5 }
              ],
              yFmt: v => fmtNum(v, 0)
            }), `FOOD TFP: ${fmtNum(d.sectors.FOOD.mean_tfp, 4)}`)}
          </div>`;
      } else if (activeTab === 'housing') {
        const ht = d.housing_detail.tiers;
        const totA = Math.max(1, d.pop.adults);
        const hBars = hBarList([
          { label: 'Non-Owners (Tenants: ' + d.diag.active_tenants + ', Co-Residing w/ Parents: ' + d.diag.co_residing_young_adults + ')', value: ht.non_owners, sub: `${fmtNum(100 * ht.non_owners / totA, 1)}%`, color: c4 },
          { label: 'Starter Homes (< 1.25u)', value: ht.starter_lt_1_25, sub: `${fmtNum(100 * ht.starter_lt_1_25 / totA, 1)}%`, color: c1 },
          { label: 'Comfort Family Homes (1.25u – 1.50u)', value: ht.comfort_1_25_1_5, sub: `${fmtNum(100 * ht.comfort_1_25_1_5 / totA, 1)}%`, color: c6 },
          { label: 'Spacious Homes (1.50u – 2.00u)', value: ht.spacious_1_5_2_0, sub: `${fmtNum(100 * ht.spacious_1_5_2_0 / totA, 1)}%`, color: c2 },
          { label: 'Luxury Estates (2.00u – 3.00u)', value: ht.luxury_2_0_3_0, sub: `${fmtNum(100 * ht.luxury_2_0_3_0 / totA, 1)}%`, color: c3 },
          { label: 'Mega-Estates (>= 3.00u, max ' + fmtNum(d.housing_detail.max_owner_u, 2) + 'u)', value: ht.mega_ge_3_0, sub: `${fmtNum(100 * ht.mega_ge_3_0 / totA, 1)}%`, color: c5 },
        ], totA);

        el.innerHTML = `
          <div class="grid grid-cols-1 lg:grid-cols-2 gap-3.5">
            ${card('Physical Housing Stock Accumulation (Units)', makeSvgChart({
              stacked: true,
              series: [
                { label: 'Owner-Occupied Stock (u)', values: Q.map(x => x.housing_detail.tot_owner_u), color: c2 },
                { label: 'Landlord BTL Rental Stock (u)', values: Q.map(x => x.housing_detail.tot_rental_u), color: c1 },
                { label: 'Listed Extra Whole Homes (u)', values: Q.map(x => x.housing_detail.tot_extra_u), color: c3 }
              ],
              yFmt: v => fmtNum(v, 0) + 'u'
            }), `Median owner: ${d.housing_detail.median_owner_u}u | p90: ${d.housing_detail.p90_owner_u}u`)}
            ${card('Accumulation of Luxury Housing (Owners by Estate Size)', makeSvgChart({
              series: [
                { label: 'Spacious+ (>= 1.5u)', values: Q.map(x => x.housing_detail.luxury_15_plus), color: c2 },
                { label: 'Luxury Estates (>= 2.0u)', values: Q.map(x => x.housing_detail.luxury_20_plus), color: c5 },
                { label: 'Mega-Estates (>= 3.0u)', values: Q.map(x => x.housing_detail.tiers.mega_ge_3_0), color: c3 }
              ],
              yFmt: v => fmtNum(v, 0)
            }), `Mean durable luxury goods: ${d.diag.mean_luxury_goods_stock}u`)}
            ${card(`Housing & Luxury Estate Ladder at Q${d.q}`, `<div class="space-y-2.5">${hBars}</div>`, `Unsold: ${d.diag.unsold_home_listings} @ ${d.diag.avg_listing_dom_qtrs}q DOM`)}
            ${card('Order-Book Activity, Rent-vs.-Buy Deferrals & BTL Fire-Sales', makeSvgChart({
              series: [
                { label: '1st-Time Buyers', values: Q.map(x => x.diag.first_time_homebuyers), color: c2 },
                { label: 'Whole-Home Resales', values: Q.map(x => x.diag.whole_homes_resold), color: c1 },
                { label: 'Rent-vs-Buy Deferrals', values: Q.map(x => x.diag.rent_vs_buy_deferrals), color: c3 },
                { label: 'BTL Fire-Sale Listings', values: Q.map(x => x.diag.btl_fire_sale_listings), color: c4 }
              ],
              yFmt: v => fmtNum(v, 0)
            }), `Vacancy: ${d.diag.rental_vacancy_pct}% | Spare-room supply: ${d.diag.spare_room_rental_supply_u}u`)}
          </div>`;
      } else if (activeTab === 'firms') {
        const secOrder = Object.keys(d.sectors);
        const secTable = `
          <div class="overflow-x-auto">
            <table class="w-full text-xs text-left border-collapse">
              <thead>
                <tr class="border-b border-[var(--border)] text-[var(--muted-foreground)]">
                  <th class="py-1.5 pr-2">Sector</th>
                  <th class="py-1.5 px-2 text-right">Firms</th>
                  <th class="py-1.5 px-2 text-right">Workers</th>
                  <th class="py-1.5 px-2 text-right">Vac</th>
                  <th class="py-1.5 px-2 text-right">Avg Price</th>
                  <th class="py-1.5 px-2 text-right">End Inv</th>
                  <th class="py-1.5 px-2 text-right">TFP</th>
                  <th class="py-1.5 pl-2 text-right">ROI%</th>
                </tr>
              </thead>
              <tbody class="font-mono tabular-nums">
                ${secOrder.map(s => {
                  const r = d.sectors[s];
                  return `<tr class="border-b border-[var(--border)]/50">
                    <td class="py-1.5 pr-2 font-sans font-medium">${s}</td>
                    <td class="py-1.5 px-2 text-right">${r.firms}</td>
                    <td class="py-1.5 px-2 text-right">${r.workers}</td>
                    <td class="py-1.5 px-2 text-right">${r.vacancies}</td>
                    <td class="py-1.5 px-2 text-right">$${fmtNum(r.avg_price, 2)}</td>
                    <td class="py-1.5 px-2 text-right">${fmtNum(r.inventory, 1)}</td>
                    <td class="py-1.5 px-2 text-right">${fmtNum(r.mean_tfp, 4)}</td>
                    <td class="py-1.5 pl-2 text-right">${fmtNum(r.mean_roi_pct, 1)}%</td>
                  </tr>`;
                }).join('')}
              </tbody>
            </table>
          </div>`;

        const gOrder = Object.keys(d.guilds);
        const gTable = `
          <div class="overflow-x-auto">
            <table class="w-full text-xs text-left border-collapse">
              <thead>
                <tr class="border-b border-[var(--border)] text-[var(--muted-foreground)]">
                  <th class="py-1.5 pr-2">Skill Guild</th>
                  <th class="py-1.5 px-2 text-right">Adults</th>
                  <th class="py-1.5 px-2 text-right">Employed</th>
                  <th class="py-1.5 px-2 text-right">Unemp</th>
                  <th class="py-1.5 px-2 text-right">Apprentices</th>
                  <th class="py-1.5 pl-2 text-right">Mkt Wage/q</th>
                </tr>
              </thead>
              <tbody class="font-mono tabular-nums">
                ${gOrder.map(g => {
                  const r = d.guilds[g];
                  return `<tr class="border-b border-[var(--border)]/50">
                    <td class="py-1.5 pr-2 font-sans font-medium">${g}</td>
                    <td class="py-1.5 px-2 text-right">${r.members}</td>
                    <td class="py-1.5 px-2 text-right">${r.employed}</td>
                    <td class="py-1.5 px-2 text-right">${r.unemployed}</td>
                    <td class="py-1.5 px-2 text-right">${r.apprentices}</td>
                    <td class="py-1.5 pl-2 text-right">$${fmtNum(r.wage_usd, 2)}</td>
                  </tr>`;
                }).join('')}
                <tr class="text-[var(--muted-foreground)]">
                  <td class="py-1.5 pr-2 font-sans">Public Civil Service</td>
                  <td class="py-1.5 px-2 text-right" colspan="5">Police: ${d.diag.gov_police} | Teachers: ${d.diag.gov_teachers}</td>
                </tr>
              </tbody>
            </table>
          </div>`;

        el.innerHTML = `
          <div class="grid grid-cols-1 lg:grid-cols-2 gap-3.5">
            ${card(`9-Sector Production & Pricing Snapshot at Q${d.q}`, secTable, `${d.diag.active_firms} total firms`)}
            ${card(`5-Guild Labor Market & Apprenticeships at Q${d.q}`, gTable, `Poaches: ${d.diag.poached_switches} | Edu quits: ${d.diag.edu_quits}`)}
            ${card('Creative Destruction: Active Firms, Liquidations & VC Entrants', makeSvgChart({
              series: [
                { label: 'Active Firms', values: Q.map(x => x.diag.active_firms), color: c1 },
                { label: 'VC Entrants (x10)', values: Q.map(x => x.diag.firm_entrants * 10), color: c2 },
                { label: 'Bankruptcies (x10)', values: Q.map(x => x.diag.firm_liquidations * 10), color: c4 }
              ],
              yFmt: v => fmtNum(v, 0)
            }), `Bank switches this qtr: ${d.diag.bank_switches}`)}
            ${card('CapEx + R&D Investment ($k/qtr) & Foreclosures', makeSvgChart({
              series: [
                { label: 'CapEx + R&D ($k)', values: Q.map(x => x.state.capex_rd_k), color: c2 },
                { label: 'Total Mortgages ($100k)', values: Q.map(x => x.state.mortgages_total_k / 100), color: c5 },
                { label: 'Foreclosures + Defaults', values: Q.map(x => x.state.foreclosures), color: c4 }
              ],
              yFmt: v => fmtNum(v, 1)
            }), `CES Cons Share: ${d.diag.luxury_mpc_pct}%`)}
          </div>`;
      } else if (activeTab === 'sfc') {
        const bA = d.banks.BankA, bB = d.banks.BankB;
        const bankTable = `
          <div class="overflow-x-auto">
            <table class="w-full text-xs text-left border-collapse">
              <thead>
                <tr class="border-b border-[var(--border)] text-[var(--muted-foreground)]">
                  <th class="py-1.5 pr-2">Bank</th>
                  <th class="py-1.5 px-2 text-right">Deposits</th>
                  <th class="py-1.5 px-2 text-right">Loans</th>
                  <th class="py-1.5 px-2 text-right">Mortgages</th>
                  <th class="py-1.5 px-2 text-right">Reserves</th>
                  <th class="py-1.5 px-2 text-right">T-Bills</th>
                  <th class="py-1.5 px-2 text-right">Equity</th>
                  <th class="py-1.5 pl-2 text-right">CAR / Rate</th>
                </tr>
              </thead>
              <tbody class="font-mono tabular-nums">
                ${[['BankA', bA], ['BankB', bB]].map(([nm, b]) => `
                  <tr class="border-b border-[var(--border)]/50">
                    <td class="py-1.5 pr-2 font-sans font-medium">${nm}</td>
                    <td class="py-1.5 px-2 text-right">$${fmtNum(b.deposits_k, 1)}k</td>
                    <td class="py-1.5 px-2 text-right">$${fmtNum(b.loans_k, 1)}k</td>
                    <td class="py-1.5 px-2 text-right">$${fmtNum(b.mortgages_k, 1)}k</td>
                    <td class="py-1.5 px-2 text-right">$${fmtNum(b.reserves_k, 1)}k</td>
                    <td class="py-1.5 px-2 text-right">$${fmtNum(b.tbills_k, 1)}k</td>
                    <td class="py-1.5 px-2 text-right">$${fmtNum(b.equity_k, 1)}k</td>
                    <td class="py-1.5 pl-2 text-right">${fmtNum(b.car_pct, 1)}% @ ${fmtNum(b.loan_rate_pct, 2)}%</td>
                  </tr>`).join('')}
              </tbody>
            </table>
          </div>`;

        el.innerHTML = `
          <div class="grid grid-cols-1 lg:grid-cols-2 gap-3.5">
            ${card(`Commercial Bank Balance Sheets & Competition at Q${d.q}`, bankTable, `Global Ledger NetSum = ${d.sfc_net_cents} cents`)}
            ${card('Household Net Worth & Liquid Wealth Inequality', makeSvgChart({
              series: [
                { label: 'p90 Net Worth ($)', values: Q.map(x => x.wealth.networth_p90), color: c5 },
                { label: 'Median Net Worth ($)', values: Q.map(x => x.wealth.networth_p50), color: c2 },
                { label: 'Median Liquid Cash+TBills ($)', values: Q.map(x => x.wealth.liquid_p50), color: c1 }
              ],
              yFmt: v => '$' + fmtNum(v, 0)
            }), `Net-Worth Gini: ${fmtNum(d.wealth.networth_gini, 3)}`)}
            ${card('Sovereign Debt (T-Bills $k) & Private Safe-Asset Crowding', makeSvgChart({
              series: [
                { label: 'Total Treasury T-Bills ($k)', values: Q.map(x => x.diag.tbills_total_k), color: c3 },
                { label: 'Private Bank+Household T-Bills ($k)', values: Q.map(x => x.diag.tbills_private_k), color: c1 }
              ],
              yFmt: v => '$' + fmtNum(v, 0) + 'k'
            }), `Quarterly T-bill coupons: $${fmtNum(d.diag.tbill_interest_k, 2)}k`)}
            ${card('Public Infrastructure, Policing & Endogenous Crime', makeSvgChart({
              series: [
                { label: 'Public Infrastructure', values: Q.map(x => x.diag.public_infra), color: c2 },
                { label: 'Crime Incidents (x20)', values: Q.map(x => x.diag.crime_incidents * 20), color: c4 },
                { label: 'Police Headcount (x20)', values: Q.map(x => x.diag.gov_police * 20), color: c1 }
              ],
              yFmt: v => fmtNum(v, 0)
            }), `Q${d.q} Stolen: $${fmtNum(d.diag.crime_stolen_usd, 0)} | Destroyed: $${fmtNum(d.diag.crime_destroyed_usd, 0)}`)}
          </div>`;
      }
      bindChartClicks();
    }

    function renderAll() {
      const d = Q[curIdx];
      document.getElementById('qReadout').textContent = `Q${d.q} (Yr ${fmtNum(d.year, 2)})`;
      document.getElementById('sfcBadge').textContent = `SFC Net = $${fmtNum(d.sfc_net_cents / 100, 2)}`;
      document.getElementById('subHeader').textContent =
        `Seed ${DATA.summary.seed} • ${DATA.summary.total_quarters} Quarters (${DATA.summary.years} Years) • ${DATA.summary.total_tx.toLocaleString()} Zero-Sum Double-Entry Transactions`;

      document.querySelectorAll('.tab-btn').forEach(btn => {
        const active = btn.dataset.tab === activeTab;
        btn.className = 'tab-btn px-3 py-1.5 rounded-lg transition-colors ' + (
          active
            ? 'bg-[var(--primary)] text-[var(--primary-foreground)]'
            : 'bg-[var(--card)] text-[var(--muted-foreground)] border border-[var(--border)]'
        );
      });

      renderKpis(d);
      renderTabContent(d);
    }

    // Init controls
    const slider = document.getElementById('qSlider');
    slider.min = Q[0].q;
    slider.max = Q[N - 1].q;
    slider.value = Q[curIdx].q;
    slider.addEventListener('input', () => {
      const qv = Number(slider.value);
      curIdx = Math.max(0, Math.min(N - 1, qv - Q[0].q));
      renderAll();
    });

    const jumps = [1, 40, 60, 65, 80, 95, 120].filter(q => q <= Q[N - 1].q);
    document.getElementById('quickJumps').innerHTML = jumps.map(jq =>
      `<button data-jq="${jq}" class="jump-btn px-2 py-1 rounded-md border border-[var(--border)] bg-[var(--secondary)] text-[var(--foreground)] font-mono">Q${jq}</button>`
    ).join('');
    document.querySelectorAll('.jump-btn').forEach(b => {
      b.addEventListener('click', () => {
        const jq = Number(b.dataset.jq);
        curIdx = Math.max(0, Math.min(N - 1, jq - Q[0].q));
        slider.value = Q[curIdx].q;
        renderAll();
      });
    });

    document.querySelectorAll('.tab-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        activeTab = btn.dataset.tab;
        renderAll();
      });
    });

    const playBtn = document.getElementById('playBtn');
    playBtn.addEventListener('click', () => {
      if (playTimer) {
        clearInterval(playTimer);
        playTimer = null;
        playBtn.textContent = 'Play';
      } else {
        if (curIdx >= N - 1) curIdx = 0;
        playBtn.textContent = 'Pause';
        playTimer = setInterval(() => {
          curIdx++;
          if (curIdx >= N) {
            curIdx = N - 1;
            clearInterval(playTimer);
            playTimer = null;
            playBtn.textContent = 'Play';
          }
          slider.value = Q[curIdx].q;
          renderAll();
        }, 140);
      }
    });

    window.addEventListener('themechange', renderAll);
    renderAll();
  </script>
</body>
</html>
"""


def build_explorer_html(telemetry: Dict[str, Any], out_html: Path) -> None:
    out_html.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(telemetry, separators=(",", ":"))
    html = HTML_TEMPLATE.replace("__TELEMETRY_JSON__", payload)
    out_html.write_text(html, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Interactive Macro & Micro Explorer for AB-SFC v5.3+")
    parser.add_argument("--years", type=int, default=30, help="Horizon in years (default: 30 = 120 quarters)")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--fed", type=float, default=None)
    parser.add_argument("--tax-top", type=float, default=None)
    parser.add_argument("--reserve-req", type=float, default=10.0)
    parser.add_argument("--gov-spend", type=float, default=1.0)
    parser.add_argument("--schedule", type=str, default="")
    parser.add_argument("--out-json", type=str, default="results/explorer_telemetry.json")
    parser.add_argument("--out-html", type=str, default="results/macro_explorer_v53.html")
    parser.add_argument("--serve", action="store_true", help="Serve dashboard locally over HTTP and open in browser")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()

    print(f"Simulating {args.years} years ({args.years * 4} quarters, seed={args.seed}) with full micro-telemetry...")
    telemetry = collect_simulation_telemetry(
        years=args.years,
        seed=args.seed,
        fed=args.fed,
        tax_top=args.tax_top,
        reserve_req=args.reserve_req,
        gov_spend=args.gov_spend,
        schedule_spec=args.schedule,
    )

    out_j = Path(args.out_json)
    out_j.parent.mkdir(parents=True, exist_ok=True)
    out_j.write_text(json.dumps(telemetry, indent=2), encoding="utf-8")

    out_h = Path(args.out_html)
    build_explorer_html(telemetry, out_h)

    q_last = telemetry["quarters"][-1]
    print(
        f"Wrote telemetry JSON ({out_j}) & interactive HTML dashboard ({out_h}, {out_h.stat().st_size:,} bytes)\n"
        f"Terminal Q{q_last['q']}: Souls={q_last['pop']['total_souls']} ({q_last['pop']['adults']} adults + {q_last['pop']['kids']} kids) | "
        f"Period LifeExp={q_last['pop']['period_life_exp_yrs']}y | Food=${q_last['food']['avg_price_usd']} (mean nutr={q_last['food']['mean_nutrition']}) | "
        f"Luxury Homes >=1.5u={q_last['housing_detail']['luxury_15_plus']} (>=2.0u={q_last['housing_detail']['luxury_20_plus']})"
    )

    if args.serve:
        directory = str(out_h.parent.resolve())
        filename = out_h.name

        class Handler(http.server.SimpleHTTPRequestHandler):
            def __init__(self, *a: Any, **kw: Any) -> None:
                super().__init__(*a, directory=directory, **kw)

        with socketserver.TCPServer(("127.0.0.1", args.port), Handler) as httpd:
            url = f"http://127.0.0.1:{args.port}/{filename}"
            print(f"Serving interactive explorer at {url} (Ctrl+C to stop)...")
            webbrowser.open(url)
            httpd.serve_forever()


if __name__ == "__main__":
    main()
