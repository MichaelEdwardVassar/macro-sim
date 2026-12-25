#!/usr/bin/env python3
"""
Repeatable static-site generator for MichaelEdwardVassar/macro-sim GitHub Pages (/docs).

Generates:
  - docs/.nojekyll
  - docs/assets/style.css
  - docs/index.html                (Hub Home + Quick Start + 10-Report Interactive Experiment Atlas)
  - docs/guide.html                (Hyperlinked Instruction System & Policy Toggle Reference)
  - docs/rules.html                (Hyperlinked DECISION_RULES.md + dynamic GitHub source line map)
  - docs/conversation.html         (Sanitized, searchable, 10-chapter interactive conversation archive)
  - docs/conversation.md           (Sanitized, chapter-indexed Markdown archive for GitHub)
  - docs/assets/conversation_sanitized.json (Sanitized turn store for repeatable rebuilds)
  - docs/reports/*.html            (All interactive HTML reports with scoped top navbar + path scrubbing)

Usage:
  # Full build from staged reports + transcript_full.jsonl:
  python scripts/build_docs.py --reports-dir /path/to/reports --transcript /path/to/transcript_full.jsonl

  # Repeatable rebuild in-place (uses existing docs/reports/*.html & docs/assets/conversation_sanitized.json):
  python scripts/build_docs.py
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = REPO_ROOT / "docs"
REPORTS_OUT_DIR = DOCS_DIR / "reports"
ASSETS_OUT_DIR = DOCS_DIR / "assets"
DATA_OUT_DIR = ASSETS_OUT_DIR

GITHUB_REPO = "https://github.com/MichaelEdwardVassar/macro-sim"
GITHUB_BLOB = f"{GITHUB_REPO}/blob/main"
PAGES_URL = "https://michaeledwardvassar.github.io/macro-sim/"

NAV_START = "<!-- MACRO_SIM_NAV_START -->"
NAV_END = "<!-- MACRO_SIM_NAV_END -->"
GLOSS_HEAD_START = "<!-- MACRO_SIM_GLOSSARY_HEAD_START -->"
GLOSS_HEAD_END = "<!-- MACRO_SIM_GLOSSARY_HEAD_END -->"
GLOSS_BODY_START = "<!-- MACRO_SIM_GLOSSARY_BODY_START -->"
GLOSS_BODY_END = "<!-- MACRO_SIM_GLOSSARY_BODY_END -->"


@dataclass
class ReportMeta:
    filename: str
    short_label: str
    title: str
    category: str
    accent: str
    scale: str
    commit: str
    runner: str
    chapter_id: str
    rules_anchor: str
    finding: str


# Chronological reverse (newest flagship experiments first) for the Atlas
REPORTS: List[ReportMeta] = [
    ReportMeta(
        filename="exp15_eras_speculator_credit.html",
        short_label="Exp 15: Historical Eras & Speculator Credit",
        title="Experiment 15 — Three-Era Endogenous Historical Regimes, Speculator Permissive Banks, Usury Caps & Underground Tracks (v6.3)",
        category="Historical Eras & Credit (v6.3)",
        accent="purple",
        scale="24 paired century worlds (9,600q) · 353.3M zero-sum tx · 0 crashes · 0 ghost zombies · $0.00 drift",
        commit="6d260b7",
        runner="scripts/run_exp15_eras_speculator_credit.py",
        chapter_id="ch10-ngdp-gold-hub",
        rules_anchor="sec-banks-ior-fdic",
        finding=(
            "8-cell paired century study (24 worlds × 400q = 9,600q, 100% exact per-bank loan attribution, 0 zombie bank "
            "quarters across 23/24 worlds & 12/12 endogenous worlds minCAR >= 11.09%, 9 transient Y89 low-CAR quarters in 1 "
            "locked Gold+Spec seed L1s s=303) spanning Block A Endogenous 3-Era Evolution × Usury Cap Sweep (H0 No-Spec, "
            "H1 15%, H2 36% v6.3 Default, H3 100%) and Block B Locked Single-Era Baselines (L1 19th-C High-Equity Gold ± "
            "Speculator Banks, L2 Bretton Woods, L3 Modern Fiat): (1) 12/12 endogenous worlds organically traverse Era 1 → Era 2 "
            "(Q69–90, mean Q77.8, triggered by depression/deflation + gold/banking strain, par gold-coin settlement) and "
            "Era 2 → Era 3 (Q113–149, mean Q126.8, stagflation/fiscal squeeze/stagnation) with zero hardcoded dates. "
            "(2) Usury-Cap Laffer Curve: Moderate 15% cap (H1, 3,057 rejects p=0.0097***, APR 14.8%) cuts total bank fails −52% "
            "(211.0→101.3), achieves 0.0q riots & 0.0q famines in 3/3 worlds, cuts vice −31% (p=0.0656*), and leads Real Output/Ad "
            "($523 vs $339) & Homeownership (73.9%); loosening to 36% (H2) and 100% (H3, APR 48.2%) unleashes $180k/$150k unsecured "
            "credit, quadruples pawn foreclosures (75→306/209, H3−H1 p=0.0033***, cutting H2 homeownership −21.3pp p=0.0918*), "
            "doubles irreversible repayment_unintended underground exits (14.3→33.0/33.3), raises spec bank fails (22.7→32.7→43.3, "
            "p=0.0488** vs H0) & bail-ins (+$15.0M H2−H1 p=0.0795*), lifts H3 criminal record (0.104, +0.011 vs H2 p=0.0811*), and "
            "drags H3 Real Output/Ad −41% vs H1 ($310, p=0.0708*). (3) 19th-C High-Equity Gold Rehab & Locked Eras: Replacing v6.2 "
            "thin-CAR Gold (G2: 189.7 bank fails, 22.7q riots, $559.7k merch loss) with 19th-C 20%-CAR Gold (L1_nospec) cuts bank "
            "fails −61% (73.3), riots −65% (8.0q), and merch loss −62% ($214.2k); adding Speculator Banks (L1s) hits 0.0q riots & "
            "famines at the price of 102.7 pawn foreclosures (p=0.0010***) & 16.7 underground exits (p=0.0028***). Across locked "
            "eras, Era 2 Bretton Woods (L2) dominates (40.3 bank fails, 92.4y LE +7.3y vs L1 p=0.0013***, 5,146 souls, $519 Real Y/Ad, "
            "0.068 crim record p=0.0236**), while Era 3 Modern Fiat (L3) suffers 200.3 bank fails (+160 vs L2 p=0.0534*), 14.0q riots, "
            "0.677 Gini, and −52% Essentials GDP (p=0.0546*)."
        ),
    ),
    ReportMeta(
        filename="exp14_active_survival_riots.html",
        short_label="Exp 14: Active Survival & Food Riots",
        title="Experiment 14 — Active Survival Economy & Endogenous Food Riots (v6.2: Fiat NGDPLT vs. Gold 40%)",
        category="Active Survival & Riots (v6.2)",
        accent="red",
        scale="18 paired century worlds (7,200q) · 228.2M zero-sum tx · 0 crashes · 0 ghost zombies · $0.00 drift",
        commit="46c6b89",
        runner="scripts/run_exp14_active_survival_riots.py",
        chapter_id="ch10-ngdp-gold-hub",
        rules_anchor="sec-citizens-consumption",
        finding=(
            "6-cell paired century study on clean v6.1 baseline (Tax 35%, RRR 10%, 4 Dynamic Banks, Realistic Visibility ON, "
            "Modern State Bureaus & Food Relief OFF, $0.00k private charity) across Fiat NGDP Level 4% (S0–S2) and Gold "
            "Standard 40% Cover + Hoarding Runs (G0–G2), verifying 100% bit-exact v6.1 parity when v6.2 toggles are OFF: "
            "(1) Fiat NGDPLT 4% (S0→S1→S2): Active Survival (S1) significantly slashes total famines −58% (8.0→3.3q, p=0.0339**) "
            "via 887u same-quarter gig food (p=0.0378**) and relieves kin transfers −2,799 (p=0.0190**); Full v6.2 (S2) slashes "
            "total famines −96% (8.0→0.3q [0/1/0], p=0.0491**), eliminates supply famines (5.3→0.0q), cuts uninsured bail-ins "
            "−60% (−$1,774k, p=0.051*), and stays calm with only 0.7q riots [0/2/0] ($9.0k merchant loss, $14.7k damage). "
            "(2) Gold 40% Stress Test (G0→G1→G2): Active Survival alone (G1) cuts Entitlement Famines −65% (27.3→9.7q, reaching "
            "0.0q in 2/3 worlds [29/0/0]), cuts bank failures −34% (173.7→114.7), and lifts LE +14.7y (72.5→87.2y), Real Y/Ad "
            "+55% ($384→$594), TFP 2.36→3.33×, and Souls +979 (2,916→3,895). Adding Food Riots (G2) erupts in 3/3 Gold worlds "
            "(22.7q [26/5/37]), pushing Entitlement Famines down −81% (27.3→5.3q) and keeping LE at 84.2y (+11.7y vs G0), "
            "but exposes leveraged FINANCE_BIZ grain hoarders to $559.7k direct seizure losses ([$453k/$106k/$1,120k] — 62× Fiat!, "
            "directly sizing the upcoming Finance Speculator / JEB riot-prediction & corruption agent budget) plus $534.4k "
            "collateral damage, 2,136 casualties, 30.3q of +150bp CapEx chills, and 189.7 bank failures—erasing G1's output & TFP gains."
        ),
    ),
    ReportMeta(
        filename="exp13_visibility_modern_state.html",
        short_label="Exp 13: Visibility & Modern State",
        title="Experiment 13 — Epistemic Visibility & Modern State Bureaucracies (v6.1: Bank Audits & Stats Bureau)",
        category="Epistemic Visibility (v6.1)",
        accent="cyan",
        scale="21 paired century worlds (8,400q) · 248.7M zero-sum tx · 0 crashes · 0 zombie banks · $0.00 drift",
        commit="170b411",
        runner="run_visibility_audits_experiment.py",
        chapter_id="ch10-ngdp-gold-hub",
        rules_anchor="sec-banks-ior-fdic",
        finding=(
            "7-cell paired century study on clean v6.0/v6.1 (NO omniscient charity, halved cold-chain 12% floor, "
            "100% off-the-books P2P services & illegal vice, Tax 35%, RRR 10%, 4 Dynamic Banks) across Fiat NGDP "
            "Level 4% (E0–E4) and Gold Standard 40% Cover + Hoarding Runs (E5–E6), verifying 100% bit-for-bit v6.0 "
            "parity when realistic visibility is toggled off: (1) Zero-lag current-quarter local K=4 sampling "
            "(E1 vs E0) keeps famine resilience 100% intact (8.0q vs 9.7q, p=0.87; Y1–20 = 0.0q), while 4q lagged/"
            "noisy bank disclosures (CAR RMSE +3.88pp, p=0.010**; Wage Err +11.76%, p=0.0037***; ROI Err +5.10pp, "
            "p=0.0024***) raise Fiat bank failures +59% (52.3→83.3) and FDIC bailouts $115.9k→$558.7k. (2) Paid "
            "Modern State bureaucracies (all default OFF, funded from hard-budget TSA at $0.00 SFC) deliver strong "
            "stability dividends: Bank Audits (E2, GOV_AUDIT, 0.767% GDP / $5,485k, 1,822 PCA bank-qtrs) slash CAR "
            "RMSE −90% (3.88→0.40pp, p=0.0127**), cut bank failures −49% (83.3→42.7), FDIC bailouts −74% ($559k→"
            "$145k), and famines −83% (8.0→1.3q) while lifting TFP (5.45→5.75×), Essentials GDP (+16.4%), LE (+2.8y "
            "to 98.5y), and Souls (+227); Stats Bureau (E3, GOV_STATS, 0.422% GDP / $3,523k) cuts Wage/ROI errors "
            "−92% (p<=0.0044***), significantly slashes bank failures −56% (83.3→36.3, p=0.0091***) and uninsured "
            "bail-ins −75% (−$2,217k, p=0.052*) by curbing malinvestment loan waves; Both Bureaus (E4, 0.771% GDP) "
            "achieves the fewest bank failures (32.7), lowest FDIC bailouts ($101.2k), and significantly calmer "
            "policy rates (−3.72pp Std, p=0.0292**). (3) Gold 40% Audit Stress Test (E6 vs E5): Paid quarterly Bank "
            "Audits (1.367% GDP, 979 PCA bank-qtrs) significantly slash peak household gold-coin hoarding runs −42.8% "
            "(22,564→12,911 oz, down in all 3 seeds, t=−13.19, p=0.0057***), cut bail-ins −40% and FDIC bailouts "
            "−36%, and lift Year-100 Gold-Standard Period LE +12.2 years (72.5→84.7y)."
        ),
    ),
    ReportMeta(
        filename="exp12_rent_evasion_flat_tax.html",
        short_label="Exp 12: Rent Tax Evasion vs. Flat Tax",
        title="Experiment 12 — Landlord Rent Tax Evasion vs. Source-Withheld Flat Tax (Clean v6.0, No Omniscient Charity)",
        category="Tax Compliance & Evasion",
        accent="red",
        scale="27 paired century worlds (10,800q) · 343.1M zero-sum tx · 0 crashes · $0.00 drift · $0.00k private charity",
        commit="a58d336",
        runner="run_rent_evasion_experiment.py",
        chapter_id="ch10-ngdp-gold-hub",
        rules_anchor="sec-citizens-consumption",
        finding=(
            "9-cell paired century study (NGDP Level 4%, RRR 10%, 4 Dynamic Banks, R&D 1.0×, halved cold-chain "
            "0.225 / 12% floor, 100% off-the-books P2P services & illegal vice, omniscient private charity REMOVED "
            "with private_charity_k == $0.00k everywhere while extended-family kin sharing stays intact) comparing "
            "endogenous tenant-landlord cash-under-the-table rent tax evasion (enable_rent_tax_evasion) across "
            "35% Flat/Std/Steep & 55% Flat/Steep brackets: (1) Evasion scales steeply with marginal tax brackets—"
            "42.3% evaded at 35% Flat (23.0% mg, p<0.0001***, cutting Tax/GDP −2.43pp p=0.0033*** and turning "
            "Q5−Q1 slightly regressive −0.08pp p=0.0019***), 61.0% at 35% Std (Mean TFP −0.61× p=0.042**, Avg Gini "
            "+0.030 p=0.012**), 70.6% at 35% Steep ($1,539k tax lost vs $452k audit fines, $287k tenant cash "
            "discounts, slashing Real UBI −$46.6 p=0.0034***, lifting Top-1% +7.01pp p=0.043**, dragging Mean TFP "
            "−2.60× p=0.087*, MedTFP −0.83× p=0.073*, EssGDP −$1,766 p=0.084*), and 85.6% at 55% Steep (cutting "
            "Tax/GDP −8.09pp p=0.032**, $652k lost vs $209k fines, 10.7% tenant discount share). (2) Horse Race: "
            "At 35% tax, Source-Withheld Flat (R4) decisively beats Cheated Steep (R3) on Mean TFP (+1.28×, "
            "p=0.0007***), MedTFP (+0.46×, p=0.053*), Period LE (+6.1y, 100.4y vs 94.3y, p=0.053*), Essentials GDP "
            "(+$3,596, p=0.073*), and Year-100 equality (Gini 0.403 vs 0.472, Top-1% 15.4% vs 21.6%), and beats "
            "Cheated Std (R1) on Essentials GDP (+$2,695, p=0.024**) & Rent (−$66/yr, p=0.028**)—at the cost of "
            "−10.09pp lower Tax/GDP (p=0.008***) & 329% PubDebt/GDP. At 55% tax, Cheated Steep (R7) still beats "
            "55% Flat Honest (R8) on Tax/GDP (+15.79pp, p=0.027**), debt-free UBI (+$80.9, p=0.058*), Avg Gini "
            "(−0.060, p=0.061*), LE (99.2y vs 92.4y), and souls (4,853 vs 4,177) because non-rent top-bracket "
            "revenue stays large while 55% Flat taxes Q1 at 36.2% (+12.85pp, p=0.032**). (3) Clean v6.0 famine "
            "resilience holds without omniscient charity: 0.0q Y1–20 famines in 8/9 cells and 4.6q century mean."
        ),
    ),
    ReportMeta(
        filename="exp11_v60_famine_resilience.html",
        short_label="Exp 11: v6.0 Food Resilience",
        title="Experiment 11 — v6.0 Food Resilience Ecosystem & Calibrated R&D (0.5× / 1.0× / 2.0×)",
        category="v6.0 Agro-Ecosystem",
        accent="green",
        scale="24 paired century worlds (9,600q) · 279.2M zero-sum tx · 0 crashes · $0.00 drift",
        commit="45d2176",
        runner="run_v60_famine_resilience_experiment.py",
        chapter_id="ch10-ngdp-gold-hub",
        rules_anchor="sec-firms-production",
        finding=(
            "8-cell paired century study (NGDP Level 4%, Tax 35%, RRR 10%, Built-In Deep Uncapped Grain Futures) "
            "evaluating v6.0 calibrated R&D (rd_speed_mult=1.0 default = legacy 25% power; 0.5×/1.0×/2.0×) and "
            "the complete natural/private food-resilience agro-ecosystem—0.85q initial merchant grain stock, "
            "Livestock Herds & Feed/Vice Diversion + Emergency Slaughter, Heirloom Gardens (2× labor, no FarmTFP, "
            "emergency conversion & 1q remediation), Consumer-Durables Cold-Chain Spoilage (25%→6% floor), ρ=0.82 "
            "correlated weather shocks, Seasonal Food-for-Work, Wild Foraging, Extended-Family Kin Sharing & "
            "Private Charity—plus optional Targeted Means-Tested Public Food Relief (default OFF; 100% bit-exact "
            "v5.10 parity when legacy flags set): Natural/private v6.0 (V4) slashes total famines −84.5% vs. v5.10 "
            "control (34.3→5.3q, p=0.080*), eliminates Decade 1–2 bootstrap famines 100% (19.3→0.0q, p=0.0293**), "
            "cuts entitlement famines 8.3→2.0q (p=0.0696*), plunges perishable spoilage 25.0%→7.4% (p=0.0005***), "
            "lifts Year-100 base-year real output/adult +79% (659→1,181, p=0.0453**) and population +1,337 souls "
            "(3,792→5,129), and prevents starvation even through an episodic Y33–35 zero-debt banking panic (0 "
            "famines during the panic). Adding optional Targeted Food Relief (V5, $125.6k/century) achieves absolute "
            "0.0 famines across all 1,200 quarters (3/3 worlds, −34.3q, p=0.0380**; TFP 5.86×, MedTFP 2.73×, LE "
            "96.0y, Y100 Gini 0.357). Even at 0.5× slow R&D (V6), famines stay 4.3q/century (Spoil 12.1%); at 2.0× "
            "fast R&D (V7), supply famines hit 0.0q with TFP 9.13×, LE 113.8y, 6,609 souls, and 6.0% spoilage floor."
        ),
    ),
    ReportMeta(
        filename="exp10_rd_futures_century.html",
        short_label="Exp 10: R&D & Deep Futures",
        title="Experiment 10 — R&D Power Calibration (25–100%) & Deep Uncapped Grain Futures (Joseph-in-Egypt)",
        category="R&D & Food Security",
        accent="amber",
        scale="30 paired century worlds (12,000q) · 281.4M zero-sum tx · 0 crashes · $0.00 drift",
        commit="ece0b50",
        runner="run_rd_futures_experiment.py",
        chapter_id="ch10-ngdp-gold-hub",
        rules_anchor="sec-firms-production",
        finding=(
            "10-cell paired century study (NGDP Level 4%, Tax 35%, RRR 10%, full v5.9) sweeping non-rival R&D "
            "power (rd_power_mult = 25% / 50% / 75% / 100%) across Stage-1 Capped Futures, Deep Uncapped "
            "Multi-Quarter Futures (enable_deep_futures: 3.0q target warehouse cover, 70%-LTV bank inventory "
            "credit, 1–4q forward curve with 40% upfront advances, uncapped shortage scarcity clearing & "
            "household crisis bond/credit liquidity), and Pure No-Futures (100% bit-exact v5.9 parity when "
            "rd=1.0, deep=False): Deep Futures slashes total famines −57.0% vs. Stage-1 (65.2→28.0q, t=−4.37, "
            "p=0.0011***) and −56.6% vs. No-Futures (78.0→33.8q, p=0.0108**), cuts physical supply famines "
            "−63.2% (p=0.0009***) with ZERO entitlement-famine surge (p=0.473), swings merchant grain P&L from "
            "−$3,289k losses to +$8,893k profits (p<0.0001***) at 1.85×–2.45× average scarcity markups (peaks "
            "6.1×–7.0×), lifts Year-100 souls +1,825 (+54%, p=0.0002***) and TFP +1.32× (p=0.0423**), and cuts "
            "bank failures −36% (13.9→8.9, p=0.0742*). Reveals a clean Joseph-in-Egypt level-shift in century-avg "
            "Wealth Gini (+0.030 vs. No-Fut, p=0.0059***; +0.042, p=0.0025*** & Top-1% +4.00 pp, p=0.0332** at "
            "R&D 25%) without a runaway linear dose-response across seeds (r=+0.207, p=0.41) thanks to broad "
            "working-age survival + 35% progressive taxes + multi-heir estates. Calibrating rd_power_mult=0.25 "
            "with Deep Futures (B_rd25_deep: Mean TFP 4.28×, MedTFP 2.32×, LE 78.1→91.1y, 3,792 souls, 34.3q "
            "famines) closely tracks 20th-century Western economic history (~2×–4× TFP)."
        ),
    ),
    ReportMeta(
        filename="exp9_structural_realism_s2.html",
        short_label="Exp 9: Stage 2 & 3k Scale",
        title="Experiment 9 — First-Principles Structural Realism (Stage 2 & 3,000-Adult Scale)",
        category="Structural Realism",
        accent="green",
        scale="19 century worlds (7,600q, incl. 3,000-adult town) · 248.5M zero-sum tx · 0 crashes · $0.00 drift",
        commit="01568c9",
        runner="run_structural_realism_s2.py",
        chapter_id="ch10-ngdp-gold-hub",
        rules_anchor="sec-banks-ior-fdic",
        finding=(
            "7-cell century decomposition (NGDP Level 4%, Tax 35%, RRR 10%, all v5.8 Stage 1 ON) of the v5.9 Stage 2 "
            "first-principles upgrades—Dynamic Multi-Bank System (Bank1..BankN + citizen-syndicate ROE entry & P&A "
            "merger exits), Smooth Concave school_quality (0.35 floor) + Low-Schooling Crime + Uncapped fisc_scale, "
            "Walrasian Gig Market Clearing + Guild Skill Scarring + 45% Informal Leakage, and Smooth CapEx + Biological "
            "Fertility (18–46) + Luxury-Housing 4+ Kids + Job-Switch Knowledge Diffusion—plus a 3× town scale test "
            "(3,000 adults, 6 init banks, Seed 101), proving 100% bit-for-bit v5.8 reproducibility when toggled off: "
            "Full v5.9 (T5) lifts Essentials-real GDP/adult +53.5% ($5,299→$8,134), CPI-real GDP/adult +$2,459, slashes "
            "bank failures −63.5% (20.0→7.3 across 10.7 active banks, +10.0 entries/−3.3 P&A exits, p=0.0108**), lifts "
            "Period LE +5.4y (102.1→107.5y, med 84.0y), cuts Wealth Gini −0.186 (0.490→0.304, p=0.0972*), drives 7,278 "
            "job-switch knowledge transfers (p=0.0016***) & 93 peak 4+ kid luxury families (p=0.0290**); while the "
            "3,000-adult town (T6) grows cleanly to 13,058 souls (3.11×), trims famines (39→37q), food volatility "
            "(14.09→13.74%), and per-capita firm liquidations (−17%), and unlocks a +29% TFP / +44% MedTFP / +20.1y LE "
            "(127.9y) non-rival R&D scale boost."
        ),
    ),
    ReportMeta(
        filename="exp8_structural_realism_s1.html",
        short_label="Exp 8: Stage 1 Realism",
        title="Experiment 8 — First-Principles Structural Realism (Stage 1) 100-Year Decomposition",
        category="Structural Realism",
        accent="green",
        scale="18 paired century worlds (7,200q) · 194.0M zero-sum tx · 0 crashes · $0.00 drift",
        commit="4f01c44",
        runner="run_structural_realism_s1.py",
        chapter_id="ch10-ngdp-gold-hub",
        rules_anchor="sec-firms-production",
        finding=(
            "6-way paired century decomposition (NGDP Level 4%, Tax 35%, RRR 10%) of the four v5.8 Stage 1 "
            "first-principles upgrades—Non-Rival R&D (stop dividing by firm capital), Empirical U.S. BEA "
            "Depreciation, Pre-Harvest Agricultural Grain Futures (50% cash advances), and Going-Concern "
            "Distressed M&A + Multi-Buyer Liquidation Auction—while proving 100% bit-for-bit legacy reproducibility: "
            "All 4 combined (S5 v5.8 Default) generate massive super-additive synergy, lifting Year-100 real "
            "output/adult 6.6× (313.9→2,065.8), CPI-real GDP/adult 2.45× ($1,055→$2,589), Essentials-real "
            "GDP/adult 2.63× ($2,012→$5,299), Homes/adult 4.3× (2.435→10.560), Mean TFP 4.2× (1.61→6.71×, "
            "p=0.0227**), MedTFP (1.45→3.96×, p=0.0092***), FarmTFP (2.00→9.48×, p=0.0597*), Souls 2.57× "
            "(2,409→6,187, p=0.0207**), Period LE 76.8→102.1y (median +7.2y, p=0.0596*), and slashing famines "
            "−59% (82.7→33.7q, p=0.0364**), while S4 M&A alone cuts bank failures −65% (21.7→7.7) across 285 "
            "rescues (87.4% auction salvage recovery) and S3 Grain Futures cuts food YoY volatility 13.5→12.1%."
        ),
    ),
    ReportMeta(
        filename="exp7_tax_progressivity.html",
        short_label="Exp 7: Tax Progressivity",
        title="Experiment 7 — 100-Year Tax Progressivity & Century Pareto Frontier Study",
        category="Tax Progressivity",
        accent="purple",
        scale="36 paired century worlds (14,400q) · 300.6M zero-sum tx · 0 crashes · $0.00 drift",
        commit="f2d458f",
        runner="run_tax_progressivity_experiment.py",
        chapter_id="ch10-ngdp-gold-hub",
        rules_anchor="sec-citizens-consumption",
        finding=(
            "Sweeps continuous revenue-pivoted tax_progressivity (-0.5 Regressive → 0.0 Flat → 1.0 Std → "
            "2.0 Postwar Steep → 2.5 Ultra, r_pivot=0.250, Tax/GDP flat within 0.6–1.0 pp over 100y) across "
            "Tax 35%/55% and the Block B Pareto Frontier (NGDP 6% + Sterilized IOR + 0% RRR + 2× Pantry): "
            "reveals sharp regime dependence—at 35% + tight credit, flatter/regressive brackets lead "
            "(A_t35_p-0.5: 2,870 souls, 80.6y LE, 68.3 famines; Flat TFP 2.042); on the Block B Pareto "
            "Frontier, bank failures plunge −65% to −74% (7.7–14.0 vs 26–38), Postwar Steep (p=2.0) breaks "
            "the population crown (2,942 mean souls, Seed 303 = 3,409, +1,112 vs Std p=0.054*), Standard "
            "(p=1.0) maximizes TFP (MedTFP 2.018, Mean TFP 3.104), and Ultra Steep (p=2.5) compresses Wealth "
            "Gini to 0.3183 (Top-1% 4.5%) and hits 96.0y LE (97.4y peak) on Seed 303 while triggering a "
            "backward-bending specialist leisure drag (−0.023, p=0.022**)."
        ),
    ),
    ReportMeta(
        filename="ngdp_vs_le_trajectories.html",
        short_label="NGDP vs. LE Trajectories",
        title="Nominal GDP vs. Life Expectancy Over a Century — 35-Model Trajectory Explorer",
        category="Century Synthesis",
        accent="cyan",
        scale="51 paired century worlds (20,400 quarters) · 17 flagship trajectories + 35 unique models · $0.00 drift",
        commit="5114c6a",
        runner="run_longevity_century_experiment.py",
        chapter_id="ch10-ngdp-gold-hub",
        rules_anchor="sec-citizens-demographics",
        finding=(
            "Unifies 100-year (Y1→Y100) Nominal GDP vs. Life Expectancy phase-space trajectories, "
            "synchronized dual time-series (with Log/Linear/Indexed toggles, 3-seed mean or individual "
            "seeds 101/202/303, and 4-yr smoothing), and the complete 35-model cross-section across "
            "Experiments 4, 5 & 6—contrasting healthy NGDPLT, Taylor, Gold Standard, and Longevity "
            "frontiers against Sargent–Wallace hyperinflationary collapses."
        ),
    ),
    ReportMeta(
        filename="exp6_longevity_century.html",
        short_label="Exp 6: Longevity & Pop",
        title="Experiment 6 — 100-Year Longevity & Population Century Study",
        category="Longevity & Pop",
        accent="green",
        scale="21 paired century worlds (400q each) · 165.9M zero-sum tx · 0 crashes · $0.00 drift",
        commit="482c4ed",
        runner="run_longevity_century_experiment.py",
        chapter_id="ch10-ngdp-gold-hub",
        rules_anchor="sec-citizens-demographics",
        finding=(
            "Maps the 100-year longevity vs. population frontier across 7 policy arrangements under NGDP "
            "Level Targeting: uncovers the Great Century Reversal (high gov_spend 1.45–1.65 leads "
            "Years 1–25, then pushes policy rates +2.3–4.4 pp higher, shrinks Zero-Debt UBI, and loses "
            "−1,080 to −1,151 souls by Year 100, p=0.027–0.048); #6 Exp 4 UBI Control retains the "
            "longevity/science crown (87.7y LE, Seed 202 peak 101.4y, 2.115 MedTFP, 5.503 FarmTFP), "
            "while #3 High-Growth (2,335 souls) and #5 Low-Tax Free-Banking (2,333 souls, 98 famines, "
            "9.3 bank fails) lead population and cut bank failures 3.8× via Sterilized IOR + 0% RRR."
        ),
    ),
    ReportMeta(
        filename="exp5_gold_standard.html",
        short_label="Exp 5: Gold Standard",
        title="Experiment 5 — 100-Year Gold Standard Century Study & Historical Scorecard",
        category="Gold Standard",
        accent="amber",
        scale="42 paired century worlds (400q each) · 283.2M zero-sum tx · $0.00 drift · $0.00 monetization",
        commit="a1cfa12",
        runner="run_gold_standard_experiment.py",
        chapter_id="ch10-ngdp-gold-hub",
        rules_anchor="sec-monetary-regimes",
        finding=(
            "Reproduces every major domestic & shock pathology of the historical Gold Standard from "
            "first principles: secular deflation (179q, CPI +0.70%/yr vs NGDPLT +3.22%, p=0.043), "
            "5.7× Fisher debt-deflation foreclosure jump in deflation quarters (976 vs 393, p=0.041), "
            "violent 0%→41.8% Bank Rate whipsaws (Std 11.6%, p=0.0065), 1.68% GDP Friedman mining "
            "resource cost (p=0.015), 1929 drain 229q cover breach (p=0.0013), Klondike +24.3 pp "
            "inflation surge, and 2× bank failures under Tax=15% deficits with $0.00 Fed monetization."
        ),
    ),
    ReportMeta(
        filename="exp4_ngdp_century.html",
        short_label="Exp 4: 100-Yr NGDP",
        title="Experiment 4 — 100-Year NGDP Targeting & Monetary Policy Regime Century Study",
        category="Monetary Regimes",
        accent="cyan",
        scale="60 paired century worlds (400q each) · 3 matched seeds · $0.00 drift",
        commit="9e8b03b",
        runner="run_ngdp_century_experiment.py",
        chapter_id="ch10-ngdp-gold-hub",
        rules_anchor="sec-monetary-regimes",
        finding=(
            "NGDP Level Targeting (4%) wins the 5-way century horse race with the tightest nominal "
            "anchor (LogRMS 28.7%, beating NGDP Growth by −86.1 pp & Fixed Rate by −85.8 pp), while "
            "confirming Sargent–Wallace fiscal dominance under Fed backstop and eliminating "
            "Neo-Fisherian inflation via Treasury-sterilized IOR."
        ),
    ),
    ReportMeta(
        filename="exp3_fed_dominance.html",
        short_label="Exp 3: Fed Dominance",
        title="Experiment 3 — Volcker Disinflation vs. Neo-Fisherian IOR & Fiscal Dominance",
        category="Monetary × Fiscal",
        accent="red",
        scale="90 paired 40-yr worlds · 291.9M zero-sum tx · 0 crashes · $0.00 drift",
        commit="cdc846f",
        runner="run_fed_dominance_experiment.py",
        chapter_id="ch09-exp1-3-ior-fed",
        rules_anchor="sec-banks-ior-fdic",
        finding=(
            "Hiking the Fed rate from 0.5% to 16% produces textbook Volcker disinflation "
            "(CPI 7.08% → 4.36%, output −10.2%) when IOR is Off, but flips sign to +4.66 pp "
            "Neo-Fisherian inflation (DiD +7.38 pp, p = 0.005) when unsterilized IOR prints 14.4% reserve windfalls."
        ),
    ),
    ReportMeta(
        filename="exp2_v56_tax_rrr.html",
        short_label="Exp 2: v5.6 5×5 Grid",
        title="Experiment 2 — Full v5.6 5×5 Tax Rate × Reserve Requirement Map",
        category="Fiscal × Banking",
        accent="purple",
        scale="105 paired 40-yr worlds · 370.8M zero-sum tx · 0 crashes · $0.00 drift",
        commit="d673c08",
        runner="run_v56_tax_rrr_grid.py",
        chapter_id="ch09-exp1-3-ior-fed",
        rules_anchor="sec-fiscal-tax-ubi",
        finding=(
            "Maps the complete v5.6 architecture ($0 initial debt, 11–35% Tax/GDP, Zero-Debt UBI, "
            "Market-Clearing Treasury, IOR On, Vice Markets) across 5 tax levels × 5 reserve ratios "
            "(0%–80%), confirming IOR resolves the Reserve-Tax Paradox while tracing the Mid-Tax vs. High-Tax/UBI frontier."
        ),
    ),
    ReportMeta(
        filename="exp1_ior_rrr.html",
        short_label="Exp 1: IOR × RRR",
        title="Experiment 1 — Interest on Reserves (IOR) × Narrow Banking (0%–80% RRR)",
        category="Banking & IOR",
        accent="green",
        scale="80 paired 40-yr worlds + 150-world stress gate · 594.6M tx · $0.00 drift",
        commit="6386d52",
        runner="run_ior_rrr_experiment.py",
        chapter_id="ch09-exp1-3-ior-fed",
        rules_anchor="sec-banks-ior-fdic",
        finding=(
            "Paying IOR drops bank failures to 0.00 at 10% RRR and lifts real output across every "
            "reserve tier (p < 0.0001); at 80% near-narrow banking + IOR, 51.5% of corporate debt "
            "shifts cleanly into household corporate bonds with lower bank insolvency risk."
        ),
    ),
    ReportMeta(
        filename="vice_markets_60y.html",
        short_label="Vice & Addiction",
        title="Hazardous / Vice Markets, Addiction Medicine & UBI (60-Year Study)",
        category="Vice & Health",
        accent="amber",
        scale="27 paired 60-yr worlds + 200-world stress gate · 621.8M tx · $0.00 drift",
        commit="5149480",
        runner="run_vice_experiment.py",
        chapter_id="ch08-vice-markets",
        rules_anchor="sec-vice-markets",
        finding=(
            "Prohibition (5× aversion + police seizures) cuts addiction ~6× while sustaining a ~2.25× "
            "street-price premium; Zero-Debt UBI at Tax 55% slashes distressed vice service supply by "
            "78–80%, and advancing MEDICINE frontier TFP actively cures sticky vice_habit."
        ),
    ),
    ReportMeta(
        filename="fiscal_v55_explorer.html",
        short_label="v5.5 Fiscal & UBI",
        title="Macro-Sim v5.5 — Zero Initial Debt, UBI, Sovereign Default vs. Option C & Private Debt",
        category="Sovereign Debt",
        accent="cyan",
        scale="45 paired 60-yr worlds + 150-world 3-mode gate · 575.9M tx · $0.00 drift",
        commit="efdd74e",
        runner="run_sovereign_century.py",
        chapter_id="ch07-fiscal-ubi-optionc",
        rules_anchor="sec-sovereign-bonds",
        finding=(
            "Starting at $0 debt with Estonia/Switzerland-scale spending (~25% GDP) and 10–35% "
            "wage-indexed taxes separates hard-budget sovereign restructuring (fed_backstop=False), "
            "Option C monetization inflation (fed_backstop=True), and Zero-Debt UBI surpluses while private debt stays bounded at 50–110% GDP."
        ),
    ),
    ReportMeta(
        filename="sovereign_century_2x2.html",
        short_label="Sovereign 100-Yr",
        title="100-Year 2×2 Structural Comparison: Sovereign Bond Market × Coupled Spending",
        category="Sovereign Debt",
        accent="purple",
        scale="36 century worlds (400q each) · 434.2M zero-sum tx · 0 crashes · $0.00 drift",
        commit="27e1400",
        runner="run_sovereign_century.py",
        chapter_id="ch06-policy-grid-sovereign",
        rules_anchor="sec-sovereign-bonds",
        finding=(
            "Private bond vigilantes reprice chronic low-tax deficits past 20–25% sovereign yields, "
            "crowding out corporate bonds and slowing century R&D accumulation, whereas high-tax "
            "balanced budgets hold borrowing costs near ~4%."
        ),
    ),
    ReportMeta(
        filename="policy_grid_tax_rrr.html",
        short_label="v5.4 Tax × RRR Grid",
        title="Systematic Policy Grid: Tax Rate × Reserve Requirement (v5.4 Pre-IOR)",
        category="Banking & Fiscal",
        accent="amber",
        scale="150 paired 40-yr worlds · 459.8M zero-sum tx · 0 crashes · $0.00 drift",
        commit="ccb4a16",
        runner="run_policy_grid.py",
        chapter_id="ch06-policy-grid-sovereign",
        rules_anchor="sec-banks-ior-fdic",
        finding=(
            "Uncovered the Unremunerated Reserve-Tax Paradox (t = +5.32): raising 0%-yield statutory "
            "RRR from 0% → 50% increased bank failures 10× and FDIC bailouts 11× by squeezing bank "
            "NIM—directly motivating the v5.5–v5.6 IOR and Sovereign Bond Market upgrades."
        ),
    ),
    ReportMeta(
        filename="macro_explorer_v53.html",
        short_label="Grain & Malthus",
        title="Macro-Sim Explorer — Grain Arbitrage, Pantries & Malthusian Frontier",
        category="Real Economy",
        accent="green",
        scale="50-seed stress gate + multi-branch micro-telemetry · 101.2M tx · $0.00 drift",
        commit="47989c3",
        runner="explorer_v53.py",
        chapter_id="ch05-malthus-grain",
        rules_anchor="sec-firms-production",
        finding=(
            "Splitting harvests 50/50 (perishable vs. low-spoilage grain), adding 50/50 household "
            "pantries, FINANCE_BIZ grain-storage arbitrage, and Malthus sqrt(L) land expansion cut "
            "famine life-expectancy dips (<70y) by 68–77% while lifting peak life expectancy to 86.9y."
        ),
    ),
]


@dataclass
class ChapterDef:
    chapter_id: str
    number: int
    title: str
    short_title: str
    start_step: int
    end_step: int
    summary: str
    commits: List[str] = field(default_factory=list)
    reports: List[str] = field(default_factory=list)
    rules_anchors: List[Tuple[str, str]] = field(default_factory=list)


CHAPTERS: List[ChapterDef] = [
    ChapterDef(
        chapter_id="ch01-origin",
        number=1,
        title="Origin, PDF Ingestion & Model TL;DR",
        short_title="1. Origin & Model TL;DR",
        start_step=75,
        end_step=274,
        summary=(
            "Ingesting the 163-page source specification, assembling the initial 10-module AB-SFC v5.3 "
            "engine, passing the first 50-seed stress gate (36.67M zero-sum transactions), writing the "
            "model TL;DR for Kelvin, and authoring the first plain-English DECISION_RULES.md."
        ),
        rules_anchors=[("Citizens", "sec-citizens-labor"), ("Decision Rules", "top")],
    ),
    ChapterDef(
        chapter_id="ch02-repo-upgrades",
        number=2,
        title="Repo Setup, Whole-Home Housing & Project Comparison Upgrades",
        short_title="2. Repo & Early Upgrades",
        start_step=275,
        end_step=658,
        summary=(
            "Replacing fractional house-slicing with whole-home downsizing and spare-room rentals, "
            "adding durable luxury saturation & fertility coupling, publishing MichaelEdwardVassar/macro-sim "
            "on GitHub, and implementing Project Comparison upgrades (crime/policing, Minnesota BVAR(4), "
            "Poledna MC-8 ceiling, mortal firms, order-book housing, and 8-quarter AR(1) learning)."
        ),
        commits=["7bc9ad0"],
        rules_anchors=[("Housing & Luxury", "sec-citizens-consumption")],
    ),
    ChapterDef(
        chapter_id="ch03-explorer-banks",
        number=3,
        title="30-Year Runs, Branching Explorer, Bank Failures & Century Audit",
        short_title="3. Explorer, Banks & Century Run",
        start_step=659,
        end_step=913,
        summary=(
            "Running the first 10-year and 30-year trajectories, building the multi-branch yearly-checkpointing "
            "explorer (explorer_v53.py), removing early hardcoded clamps, adding 4-tier costly FDIC bank "
            "resolution, establishing the background-subagent workflow, and extending a random world to Year 130."
        ),
        rules_anchors=[("Banks & FDIC", "sec-banks-ior-fdic")],
    ),
    ChapterDef(
        chapter_id="ch04-first-principles",
        number=4,
        title="First-Principles Overhaul: Corporate Bonds, Inheritance, Illness Aging & Physical Capacity",
        short_title="4. First-Principles Overhaul",
        start_step=914,
        end_step=962,
        summary=(
            "Diagnosing persistent 31% machinery ROI, flat life expectancy, wealth concentration, and "
            "Cobb–Douglas production limits—then replacing them with the 10th bilateral SFC pair "
            "(corporate bonds), real multi-heir estates, broad equity_shares, illness-only exponential "
            "aging mortality, and order-driven physical-capacity production output = min(cap_l, cap_k)."
        ),
        commits=["e88d8c8"],
        rules_anchors=[
            ("Corporate Bonds", "sec-corp-bonds-land"),
            ("Illness-Only Aging", "sec-citizens-demographics"),
            ("Physical Capacity Firms", "sec-firms-production"),
        ],
    ),
    ChapterDef(
        chapter_id="ch05-malthus-grain",
        number=5,
        title="Malthusian Land Frontier, 50/50 Food Spoilage & Grain Merchant Arbitrage",
        short_title="5. Malthus & Grain Storage",
        start_step=963,
        end_step=984,
        summary=(
            "Splitting harvests 50/50 between 25%/qtr perishables and 3%/qtr grain staples, adding "
            "50/50 household pantries, turning FINANCE_BIZ firms into counter-cyclical commodity-merchant "
            "grain arbiters, and implementing classic Malthus sqrt(cultivated_land) marginal land clearing."
        ),
        commits=["47989c3"],
        reports=["macro_explorer_v53.html"],
        rules_anchors=[("Grain Storage & Pantries", "sec-firms-production"), ("Malthus Frontier", "sec-corp-bonds-land")],
    ),
    ChapterDef(
        chapter_id="ch06-policy-grid-sovereign",
        number=6,
        title="Tax × Reserve Policy Grid & Market-Clearing Sovereign Bond Market",
        short_title="6. Policy Grid & Sovereign Bonds",
        start_step=985,
        end_step=1057,
        summary=(
            "Running the 150-world Tax × Reserve grid (discovering the Unremunerated Reserve-Tax Paradox "
            "and income-vs.-substitution labor effect), auditing sovereign interest flows, and building "
            "toggleable private T-bill auctions + coupled/decoupled spending tested in a 100-year 2×2 study."
        ),
        commits=["ccb4a16", "27e1400"],
        reports=["policy_grid_tax_rrr.html", "sovereign_century_2x2.html"],
        rules_anchors=[("Sovereign Bond Market", "sec-sovereign-bonds")],
    ),
    ChapterDef(
        chapter_id="ch07-fiscal-ubi-optionc",
        number=7,
        title="Fiscal Calibration, Zero Initial Debt, UBI & Option C vs. Sovereign Default",
        short_title="7. Fiscal v5.5, UBI & Option C",
        start_step=1058,
        end_step=1117,
        summary=(
            "Broadening wage-indexed income tax brackets to 10%–35% of GDP, starting every world at $0 "
            "public debt with Estonia/Switzerland-scale public spending (~25% GDP), adding Zero-Debt UBI, "
            "direct household personal services, net-worth-rising default-risk aversion, private-vs.-public "
            "debt telemetry, and No-Backstop Sovereign Restructuring vs. Option C real-asset-flight inflation."
        ),
        commits=["efdd74e"],
        reports=["fiscal_v55_explorer.html"],
        rules_anchors=[("Fiscal, Tax & UBI", "sec-fiscal-tax-ubi"), ("Sovereign Default vs. Option C", "sec-sovereign-bonds")],
    ),
    ChapterDef(
        chapter_id="ch08-vice-markets",
        number=8,
        title="Hazardous / Vice Markets, Addiction (vice_habit) & Improving Medicine",
        short_title="8. Vice Markets & Addiction",
        start_step=1118,
        end_step=1134,
        summary=(
            "Modeling adult-only Walrasian intoxicant & hazardous-service markets with 2× (legal) vs. 5× "
            "(illegal) provider aversion, policing/seizures vs. 10% excise taxation, sticky vice_habit "
            "treated by improving MEDICINE frontier TFP, and a 60-year controlled comparison."
        ),
        commits=["5149480"],
        reports=["vice_markets_60y.html"],
        rules_anchors=[("Vice Markets & Addiction", "sec-vice-markets")],
    ),
    ChapterDef(
        chapter_id="ch09-exp1-3-ior-fed",
        number=9,
        title="Experiments 1–3: IOR × Narrow Banking, v5.6 5×5 Map & Fed Dominance",
        short_title="9. Exp 1–3: IOR & Fed Dominance",
        start_step=1135,
        end_step=1186,
        summary=(
            "Sequencing and executing the three core banking-monetary-fiscal experiments: Experiment 1 "
            "(IOR × 0%–80% RRR narrow banking), Experiment 2 (full v5.6 5×5 Tax × RRR surface), and "
            "Experiment 3 (0.5%→16% Fed Policy Rate dominance showing Volcker disinflation vs. Neo-Fisherian IOR flip)."
        ),
        commits=["6386d52", "d673c08", "cdc846f"],
        reports=["exp1_ior_rrr.html", "exp2_v56_tax_rrr.html", "exp3_fed_dominance.html"],
        rules_anchors=[("Banks, IOR & Narrow Banking", "sec-banks-ior-fdic")],
    ),
    ChapterDef(
        chapter_id="ch10-ngdp-gold-hub",
        number=10,
        title="Experiments 4–15: NGDP, Gold, Longevity, Tax, Realism, v6.0 Food, Evasion, v6.1 Visibility, v6.2 Riots & v6.3 Historical Eras",
        short_title="10. Exp 4–15: NGDP, v6.0–v6.3",
        start_step=1187,
        end_step=999999,
        summary=(
            "Building the unified 6-regime Monetary Policy Menu (fixed_rate, ngdp_level, ngdp_growth, "
            "taylor_rule, base_money_growth, gold_standard), Treasury-sterilized IOR, continuous "
            "spending_coupling (0.0–3.0), continuous revenue-pivoted tax_progressivity (-0.5–2.5, r_pivot=0.250), "
            "toggleable realistic_init_demographics, Non-Perishable Food & Housing real GDP/income numéraires, "
            "2× default non-perishable staple_pantry_mult, toggleable 1-quarter food_price_extrapolation, "
            "the four v5.8 Stage 1 upgrades (Non-Rival R&D, BEA Depreciation, Grain Futures, Going-Concern M&A), "
            "the v5.9 Stage 2 upgrades (Dynamic Multi-Bank Entry/P&A Exit, Smooth Concave Schooling & Uncapped Fiscal, "
            "Walrasian Gig Clearing & Skill Scarring, Smooth CapEx / Biological Fertility / Job-Switch Diffusion, and "
            "3,000-adult scaling), v6.0 calibrated R&D speed (rd_speed_mult=1.0 default = legacy 25% power), permanent "
            "built-in Deep Uncapped Multi-Quarter Grain Futures, the clean v6.0 natural food-resilience agro-ecosystem "
            "(0.85q initial grain stock, Livestock Buffer, Heirloom Gardens, halved-slope Cold-Chain Spoilage, ρ=0.82 "
            "correlated shocks, Seasonal Food-for-Work, Wild Foraging, Extended-Family Kin Sharing with omniscient "
            "private charity removed & optional Modern State Targeted Food Relief), 100% off-the-books P2P services, "
            "endogenous tenant-landlord Rent Tax Evasion (enable_rent_tax_evasion), v6.1 Epistemic Visibility "
            "(4q lagged/noisy bank solvency disclosures + live stress signals + HTM dealer solvency + zero-lag local "
            "K=4 sampling) & optional paid Modern State Bank Audits (GOV_AUDIT + Early PCA) and Stats Bureau "
            "(GOV_STATS), v6.2 Active Survival Economy & Endogenous Food Riots + speculator_riot_policy_fn hook, "
            "v6.3 Three-Era Endogenous Historical Regimes (19th-C High-Equity Gold -> Bretton Woods -> Modern Fiat), "
            "Speculator-Chartered Permissive Banks, Statutory Usury Caps, Formal-Wage-Only Garnishment, Irreversible "
            "Repayment Tracks, Home Pawn Foreclosures & Criminal Record Scarring, "
            "and the interactive 75-term glossary; running Exp 4–15 (340 century worlds); and publishing "
            "this 21-report GitHub Pages Hub."
        ),
        commits=["9e8b03b", "d5cc5e0", "a1cfa12", "482c4ed", "992fd1a", "164f2a6", "f2d458f", "4f01c44", "01568c9", "ece0b50", "45d2176", "b7d1522", "58038a5", "a58d336", "170b411", "46c6b89", "6d260b7"],
        reports=["exp15_eras_speculator_credit.html", "exp14_active_survival_riots.html", "exp13_visibility_modern_state.html", "exp12_rent_evasion_flat_tax.html", "exp11_v60_famine_resilience.html", "exp10_rd_futures_century.html", "exp9_structural_realism_s2.html", "exp8_structural_realism_s1.html", "exp7_tax_progressivity.html", "ngdp_vs_le_trajectories.html", "exp6_longevity_century.html", "exp5_gold_standard.html", "exp4_ngdp_century.html"],
        rules_anchors=[("Unified Monetary Regimes & Gold Standard", "sec-monetary-regimes"), ("Dynamic Multi-Banking, Visibility & Bank Audits", "sec-banks-ior-fdic"), ("Firms, v6.0 Agro-Ecosystem & Deep Futures", "sec-firms-production"), ("Illness Aging & Bio Fertility", "sec-citizens-demographics"), ("Labor, Local Sampling & Stats Bureau", "sec-citizens-labor"), ("Tax Progressivity & Rent Evasion", "sec-citizens-consumption")],
    ),
]


# ---------------------------------------------------------------------------
# Git-tracked file set (so we never emit broken GitHub links for gitignored files)
# ---------------------------------------------------------------------------
def get_tracked_files() -> set[str]:
    git_bin = REPO_ROOT / ".tools" / "git-env" / "bin" / "git"
    cmd = [str(git_bin) if git_bin.exists() else "git", "-C", str(REPO_ROOT), "ls-files"]
    try:
        out = subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL)
        return {line.strip() for line in out.splitlines() if line.strip()}
    except Exception:
        return {
            "DECISION_RULES.md",
            "README.md",
            "clean_sfc_v5_0.py",
            "clean_sfc_v5_2_patch.py",
            "clean_sfc_v5_3.py",
            "explorer_v53.py",
            "manual_policy_sim_v53.py",
            "stress_test_v5_0.py",
            "tx_inspector_v53.py",
            "run_policy_grid.py",
            "run_sovereign_century.py",
            "run_vice_experiment.py",
            "run_ior_rrr_experiment.py",
            "run_v56_tax_rrr_grid.py",
            "run_fed_dominance_experiment.py",
            "run_ngdp_century_experiment.py",
            "run_gold_standard_experiment.py",
            "run_longevity_century_experiment.py",
            "build_exp6_html.py",
            "run_tax_progressivity_experiment.py",
            "build_exp7_html.py",
            "run_structural_realism_s1.py",
            "build_exp8_html.py",
            "run_structural_realism_s2.py",
            "build_exp9_html.py",
            "run_rd_futures_experiment.py",
            "build_exp10_html.py",
            "run_v60_famine_resilience_experiment.py",
            "build_exp11_html.py",
            "run_rent_evasion_experiment.py",
            "build_exp12_html.py",
            "run_visibility_audits_experiment.py",
            "build_exp13_html.py",
            "scripts/run_exp14_active_survival_riots.py",
            "build_exp14_html.py",
            "scripts/run_exp15_eras_speculator_credit.py",
            "build_exp15_html.py",
            "build_dataset_v51.py",
            "eval_v51_benchmarks.py",
            "eval_v51_rollout_80q.py",
            "train_24b_grpo.py",
            "run_all.sh",
            "setup_cloud_gpu.sh",
            "deploy_v53_h100.sh",
            "init_github_repo.sh",
            "requirements.txt",
            "results/exp4_ngdp_century.json",
            "results/exp5_gold_standard.json",
            "results/exp6_longevity_century.json",
            "results/exp7_tax_progressivity.json",
            "results/exp7_tax_progressivity.html",
            "results/structural_realism_s1.json",
            "results/exp8_structural_realism_s1.html",
            "results/structural_realism_s2.json",
            "results/exp9_structural_realism_s2.html",
            "results/exp10_rd_futures_century.json",
            "results/exp10_rd_futures_century.html",
            "results/exp11_v60_famine_resilience.json",
            "results/exp11_v60_famine_resilience.html",
            "results/exp12_rent_evasion_flat_tax.json",
            "results/exp12_rent_evasion_flat_tax.html",
            "results/exp13_visibility_modern_state.json",
            "results/exp13_visibility_modern_state.html",
            "results/exp14_active_survival_riots.json",
            "results/exp14_active_survival_riots.html",
            "results/exp15_eras_speculator_credit.json",
            "results/exp15_eras_speculator_credit.html",
        }


# ---------------------------------------------------------------------------
# Dynamic source-code symbol finder (reads HEAD so line links always match
# pushed GitHub main even if another task is editing working-tree .py files)
# ---------------------------------------------------------------------------
_HEAD_CACHE: Dict[str, Optional[str]] = {}


def _read_head_or_disk(relpath: str) -> Optional[str]:
    if relpath in _HEAD_CACHE:
        return _HEAD_CACHE[relpath]
    git_bin = REPO_ROOT / ".tools" / "git-env" / "bin" / "git"
    cmd = [str(git_bin) if git_bin.exists() else "git", "-C", str(REPO_ROOT), "show", f"HEAD:{relpath}"]
    try:
        out = subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL)
        _HEAD_CACHE[relpath] = out
        return out
    except Exception:
        p = REPO_ROOT / relpath
        if p.exists():
            txt = p.read_text(encoding="utf-8", errors="replace")
            _HEAD_CACHE[relpath] = txt
            return txt
        _HEAD_CACHE[relpath] = None
        return None


def find_line(relpath: str, pattern: str) -> Optional[int]:
    txt = _read_head_or_disk(relpath)
    rx = re.compile(pattern)
    if txt:
        for idx, line in enumerate(txt.splitlines(), 1):
            if rx.search(line):
                return idx
    p = REPO_ROOT / relpath
    if p.exists():
        for idx, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if rx.search(line):
                return idx
    return None


def gh_source_link(relpath: str, pattern: Optional[str] = None, label: Optional[str] = None) -> Tuple[str, str]:
    ln = find_line(relpath, pattern) if pattern else None
    if ln:
        return (label or f"{relpath}#L{ln}", f"{GITHUB_BLOB}/{relpath}#L{ln}")
    return (label or relpath, f"{GITHUB_BLOB}/{relpath}")


# ---------------------------------------------------------------------------
# Privacy & link sanitizer for conversation transcript and reports
# ---------------------------------------------------------------------------
REPORT_FILENAMES = {r.filename for r in REPORTS}


def sanitize_text(text: str, tracked_files: set[str]) -> str:
    """Rewrite all local file:// and /Users/ paths, redact PII/auth codes, clean conversation:// links."""
    s = text

    # 1. Rewrite [label](file:///Users/.../brain/<uuid>/<name>.html) -> [label](reports/<name>.html)
    def repl_md_file_link(m: re.Match[str]) -> str:
        label = m.group(1)
        url = m.group(2)

        # Brain report HTML
        mb = re.match(
            r"file:///Users/[^/]+/\.gemini/antigravity/brain/[0-9a-f-]+/([A-Za-z0-9_.-]+\.html)(#[^\s\)]*)?$",
            url,
        )
        if mb:
            fname = mb.group(1)
            frag = mb.group(2) or ""
            return f"[{label}](reports/{fname}{frag})"

        # Repo file (with optional #L... fragment)
        mr = re.match(
            r"file:///Users/[^/]+/\.gemini/antigravity/scratch/ab-sfc-v53(?:/([^\s\)#]*))?(#[^\s\)]*)?$",
            url,
        )
        if mr:
            rel = (mr.group(1) or "").strip("/")
            frag = mr.group(2) or ""
            if not rel:
                return f"[{label}]({GITHUB_REPO})"
            # If it's a results/<report>.html that exists in our hosted reports/, link directly there!
            if rel.startswith("results/") and Path(rel).name in REPORT_FILENAMES:
                return f"[{label}](reports/{Path(rel).name}{frag})"
            if rel in tracked_files:
                return f"[{label}]({GITHUB_BLOB}/{rel}{frag})"
            # Untracked local generated output (e.g. results/*.json, data/*.jsonl) -> inline code, no 404
            return f"`{rel}` *(local run artifact)*"

        # Downloads / source PDF
        if "/Downloads/" in url:
            clean_name = Path(url.split("file://", 1)[-1]).name.replace("%20", " ")
            return f"`{clean_name}` *(local source file)*"

        return f"`{label}`"

    s = re.sub(r"\[([^\]]+)\]\((file://[^\)]+)\)", repl_md_file_link, s)

    # 2. Rewrite [label](conversation://<uuid>) -> **label** *(internal subagent session)*
    s = re.sub(
        r"\[([^\]]+)\]\(conversation://[^\)]+\)",
        r"**\1** *(internal subagent session)*",
        s,
    )

    # 3. Rewrite bare file:// URLs (not inside markdown links)
    s = re.sub(
        r"file:///Users/[^/\s]+/\.gemini/antigravity/brain/[0-9a-f-]+/([A-Za-z0-9_.-]+\.html)",
        r"reports/\1",
        s,
    )

    def repl_bare_repo_file(m: re.Match[str]) -> str:
        rel = (m.group(1) or "").strip("/")
        frag = m.group(2) or ""
        if not rel:
            return GITHUB_REPO
        if rel.startswith("results/") and Path(rel).name in REPORT_FILENAMES:
            return f"reports/{Path(rel).name}{frag}"
        if rel in tracked_files:
            return f"{GITHUB_BLOB}/{rel}{frag}"
        return rel

    s = re.sub(
        r"file:///Users/[^/\s]+/\.gemini/antigravity/scratch/ab-sfc-v53(?:/([^\s\)\"'`<>#]*))?(#[^\s\)\"'`<>]*)?",
        repl_bare_repo_file,
        s,
    )
    s = re.sub(r"file:///Users/[^\s\)\"'`<>]+", "[local-path]", s)

    # 4. Bare local filesystem paths (prose & code blocks)
    s = re.sub(
        r"/Users/[^/\s]+/\.gemini/antigravity/brain/[0-9a-f-]+/([A-Za-z0-9_.-]+\.html)",
        r"reports/\1",
        s,
    )
    s = re.sub(
        r"/Users/[^/\s]+/\.gemini/antigravity/scratch/ab-sfc-v53/([^\s\)\"'`<>]+)",
        r"\1",
        s,
    )
    s = re.sub(
        r"/Users/[^/\s]+/\.gemini/antigravity/scratch/ab-sfc-v53\b",
        "macro-sim",
        s,
    )
    s = re.sub(r"/Users/[^/\s]+/Downloads/([^\s\)\"'`<>]+)", r"\1", s)
    s = re.sub(r"/Users/[A-Za-z0-9._-]+(?:/[^\s\)\"'`<>]*)?", "[local-path]", s)

    # 5. Redact emails, Drive doc IDs, and one-time GitHub device auth codes
    s = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "[redacted-email]", s)
    s = re.sub(r"https?://(?:docs|drive)\.google\.com/[^\s\)\"<>]+", "[redacted-drive-link]", s)
    s = re.sub(r"(?<=one-time code \*\*`)[A-Z0-9]{4}-[A-Z0-9]{4}(?=`\*\*)", "[redacted-device-code]", s)

    # 6. Clean accidental escaped dollar signs inside inline backtick code spans (e.g. `\$0.00` -> `$0.00`)
    s = re.sub(r"`([^`\n]+)`", lambda m: "`" + m.group(1).replace(r"\$", "$") + "`", s)

    return s


# ---------------------------------------------------------------------------
# Clean stdlib Markdown -> HTML renderer (tables, fenced code, lists, headings,
# blockquotes, links, bold/italic, inline code, safe KaTeX math vs literal $)
# ---------------------------------------------------------------------------
def _protect_math_and_escape_inline(text: str) -> str:
    """Format inline markdown cleanly while preserving genuine LaTeX math and literal $."""
    # Protect inline code spans first
    code_spans: List[str] = []

    def save_code(m: re.Match[str]) -> str:
        idx = len(code_spans)
        code_spans.append(f"<code>{html.escape(m.group(1))}</code>")
        return f"\x00CODE{idx}\x00"

    s = re.sub(r"`([^`\n]+)`", save_code, text)

    # Protect escaped literal dollars \$ BEFORE math parsing
    s = s.replace(r"\$", "\x00DLR\x00")

    # Protect explicit \( ... \) and \[ ... \] math
    math_spans: List[str] = []

    def save_math(expr: str, display: bool = False) -> str:
        idx = len(math_spans)
        esc = html.escape(expr)
        if display:
            math_spans.append(f'<span class="math-display">\\[{esc}\\]</span>')
        else:
            math_spans.append(f'<span class="math-inline">\\({esc}\\)</span>')
        return f"\x00MATH{idx}\x00"

    s = re.sub(r"\\\((.+?)\\\)", lambda m: save_math(m.group(1), False), s)
    s = re.sub(r"\$\$(.+?)\$\$", lambda m: save_math(m.group(1), True), s)

    # Detect genuine inline $...$ LaTeX math (only when clearly mathematical, never currency ranges!)
    def maybe_inline_math(m: re.Match[str]) -> str:
        inner = m.group(1)
        # Skip if it looks like currency (starts with digit and has no LaTeX commands/scripts)
        if re.match(r"^\d", inner.strip()) and not re.search(r"[\\_^{}=<>]", inner):
            return m.group(0)
        if re.search(r"(\\[a-zA-Z]+|[_^{}]|[=<>≤≥]|\\sigma|\\text|\\ln|\\min|\\max|\\sum)", inner):
            return save_math(inner, False)
        return m.group(0)

    s = re.sub(r"\$([^$\n]{1,180}?)\$", maybe_inline_math, s)

    # Protect markdown links [text](url)
    links: List[str] = []

    def save_link(m: re.Match[str]) -> str:
        idx = len(links)
        lbl = _format_emph_only(html.escape(m.group(1)))
        url = m.group(2).strip()
        # Restore any placeholders inside label
        lbl = _restore_placeholders(lbl, code_spans, math_spans, [])
        ext = ' target="_blank" rel="noopener noreferrer"' if url.startswith("http") else ""
        links.append(f'<a href="{html.escape(url, quote=True)}"{ext}>{lbl}</a>')
        return f"\x00LINK{idx}\x00"

    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", save_link, s)

    # HTML-escape remaining text
    s = html.escape(s)

    # Auto-link bare https:// URLs
    def save_bare_url(m: re.Match[str]) -> str:
        url = m.group(1)
        trail = ""
        while url and url[-1] in ".,;:!?)":
            trail = url[-1] + trail
            url = url[:-1]
        return f'<a href="{url}" target="_blank" rel="noopener noreferrer">{url}</a>{trail}'

    s = re.sub(r"(https?://[^\s<>&\"']+)", save_bare_url, s)

    # Bold & italic
    s = _format_emph_only(s)

    # Restore links, math, code, literal $
    s = _restore_placeholders(s, code_spans, math_spans, links)
    return s


def _format_emph_only(s: str) -> str:
    s = re.sub(r"\*\*([^\n*]+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![A-Za-z0-9_])\*([^*\n]+?)\*(?![A-Za-z0-9_])", r"<em>\1</em>", s)
    return s


def _restore_placeholders(
    s: str,
    code_spans: List[str],
    math_spans: List[str],
    links: List[str],
) -> str:
    for idx, val in enumerate(links):
        s = s.replace(f"\x00LINK{idx}\x00", val)
    for idx, val in enumerate(math_spans):
        s = s.replace(f"\x00MATH{idx}\x00", val)
    for idx, val in enumerate(code_spans):
        s = s.replace(f"\x00CODE{idx}\x00", val)
    s = s.replace("\x00DLR\x00", "$")
    return s


def render_markdown(md_text: str, heading_id_prefix: str = "") -> str:
    """Convert Markdown text into clean, semantic HTML."""
    lines = md_text.replace("\r\n", "\n").split("\n")
    out: List[str] = []
    i = 0
    n = len(lines)

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        # Fenced code block
        if stripped.startswith("```"):
            lang = stripped[3:].strip()
            code_lines: List[str] = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            if i < n:
                i += 1
            lang_cls = f' class="lang-{html.escape(lang)}"' if lang else ""
            out.append(f"<pre><code{lang_cls}>{html.escape(chr(10).join(code_lines))}</code></pre>")
            continue

        # Standalone display math block $$ ... $$
        if stripped.startswith("$$"):
            if stripped.endswith("$$") and len(stripped) > 4:
                expr = stripped[2:-2].strip()
                out.append(f'<div class="math-block">\\[{html.escape(expr)}\\]</div>')
                i += 1
                continue
            math_lines = [stripped[2:]]
            i += 1
            while i < n and not lines[i].strip().endswith("$$"):
                math_lines.append(lines[i])
                i += 1
            if i < n:
                math_lines.append(lines[i].strip()[:-2])
                i += 1
            expr = "\n".join(math_lines).strip()
            out.append(f'<div class="math-block">\\[{html.escape(expr)}\\]</div>')
            continue

        # Horizontal rule
        if re.match(r"^([-*_])\1{2,}$", stripped):
            out.append("<hr />")
            i += 1
            continue

        # Heading
        mh = re.match(r"^(#{1,6})\s+(.*)$", line)
        if mh:
            lvl = len(mh.group(1))
            raw_h = mh.group(2).strip()
            slug = re.sub(r"[^a-z0-9]+", "-", raw_h.lower()).strip("-")[:60]
            hid = f'{heading_id_prefix}{slug}' if slug else ""
            id_attr = f' id="{hid}"' if hid else ""
            out.append(f"<h{lvl}{id_attr}>{_protect_math_and_escape_inline(raw_h)}</h{lvl}>")
            i += 1
            continue

        # Blockquote
        if stripped.startswith(">"):
            bq_lines: List[str] = []
            while i < n and lines[i].strip().startswith(">"):
                bq_lines.append(re.sub(r"^\s*>\s?", "", lines[i]))
                i += 1
            out.append(f"<blockquote>{render_markdown(chr(10).join(bq_lines), heading_id_prefix)}</blockquote>")
            continue

        # Markdown Table
        if "|" in line and i + 1 < n and re.match(r"^\s*\|?[\s:|-]+\|[\s:|-]*$", lines[i + 1]):
            def split_row(r: str) -> List[str]:
                r = r.strip()
                if r.startswith("|"):
                    r = r[1:]
                if r.endswith("|"):
                    r = r[:-1]
                return [c.strip() for c in r.split("|")]

            headers = split_row(line)
            i += 2  # skip header + separator
            rows: List[List[str]] = []
            while i < n and "|" in lines[i] and lines[i].strip():
                rows.append(split_row(lines[i]))
                i += 1
            th_html = "".join(f"<th>{_protect_math_and_escape_inline(h)}</th>" for h in headers)
            tr_html = []
            for r in rows:
                tds = "".join(f"<td>{_protect_math_and_escape_inline(c)}</td>" for c in r)
                tr_html.append(f"<tr>{tds}</tr>")
            out.append(
                f'<div class="tbl-wrap"><table><thead><tr>{th_html}</tr></thead>'
                f'<tbody>{"".join(tr_html)}</tbody></table></div>'
            )
            continue

        # Lists (unordered or ordered, supporting 1 level of nested sub-items)
        if re.match(r"^\s*([-*•]|\d+\.)\s+", line):
            ordered = bool(re.match(r"^\s*\d+\.\s+", line))
            tag = "ol" if ordered else "ul"
            base_indent = len(line) - len(line.lstrip(" "))
            items: List[str] = []
            while i < n:
                cur = lines[i]
                if not cur.strip():
                    # Look ahead: does the list continue?
                    if i + 1 < n and re.match(r"^\s*([-*•]|\d+\.)\s+", lines[i + 1]):
                        i += 1
                        continue
                    break
                cur_indent = len(cur) - len(cur.lstrip(" "))
                m_item = re.match(r"^\s*(?:[-*•]|\d+\.)\s+(.*)$", cur)
                if m_item and cur_indent <= base_indent + 1:
                    is_ord = bool(re.match(r"^\s*\d+\.\s+", cur))
                    if is_ord != ordered and items:
                        break
                    item_parts = [_protect_math_and_escape_inline(m_item.group(1))]
                    i += 1
                    # Collect nested lines / indented sublists / display math inside list item
                    sub_lines: List[str] = []
                    while i < n:
                        nxt = lines[i]
                        if not nxt.strip():
                            if i + 1 < n and (len(lines[i + 1]) - len(lines[i + 1].lstrip(" "))) >= base_indent + 2:
                                sub_lines.append("")
                                i += 1
                                continue
                            break
                        nxt_indent = len(nxt) - len(nxt.lstrip(" "))
                        if nxt_indent >= base_indent + 2:
                            sub_lines.append(nxt[base_indent + 2 :] if len(nxt) >= base_indent + 2 else nxt.lstrip())
                            i += 1
                        else:
                            break
                    if sub_lines:
                        item_parts.append(render_markdown("\n".join(sub_lines), heading_id_prefix))
                    items.append(f"<li>{''.join(item_parts)}</li>")
                else:
                    break
            out.append(f"<{tag}>{''.join(items)}</{tag}>")
            continue

        # Paragraph
        para_lines = [line]
        i += 1
        while i < n:
            nxt = lines[i]
            nst = nxt.strip()
            if (
                not nst
                or nst.startswith("```")
                or nst.startswith("$$")
                or nst.startswith(">")
                or re.match(r"^#{1,6}\s+", nxt)
                or re.match(r"^([-*_])\1{2,}$", nst)
                or re.match(r"^\s*([-*•]|\d+\.)\s+", nxt)
                or ("|" in nxt and i + 1 < n and re.match(r"^\s*\|?[\s:|-]+\|[\s:|-]*$", lines[i + 1]))
            ):
                break
            para_lines.append(nxt)
            i += 1
        out.append(f"<p>{_protect_math_and_escape_inline(' '.join(p.strip() for p in para_lines))}</p>")

    return "\n".join(out)


# ---------------------------------------------------------------------------
# Shared Layout Helpers (Navbar, Head, Footer, CSS)
# ---------------------------------------------------------------------------
def build_topnav(active: str, prefix: str = "") -> str:
    links = [
        ("index", f"{prefix}index.html", "Hub & Atlas"),
        ("guide", f"{prefix}guide.html", "Instruction Guide"),
        ("rules", f"{prefix}rules.html", "Decision Rules"),
        ("conversation", f"{prefix}conversation.html", "Conversation"),
    ]
    items_html = []
    for key, href, label in links:
        cls = " active" if active == key else ""
        items_html.append(f'<a class="nav-link{cls}" href="{href}">{label}</a>')
    items_html.append(
        '<button type="button" class="nav-link nav-gloss" '
        'onclick="if(window.MacroSimGlossary)window.MacroSimGlossary.open()" '
        'title="Open interactive 75-term economics glossary">Glossary</button>'
    )
    items_html.append(
        f'<a class="nav-link nav-gh" href="{GITHUB_REPO}" target="_blank" rel="noopener noreferrer">GitHub Repo ↗</a>'
    )
    return f"""<header class="site-header">
  <div class="header-inner">
    <a class="brand" href="{prefix}index.html">
      <span class="brand-dot"></span>
      <span class="brand-name">Macro-Sim</span>
      <span class="brand-tag">AB-SFC v6.3</span>
    </a>
    <nav class="site-nav" aria-label="Main navigation">
      {''.join(items_html)}
    </nav>
  </div>
</header>"""


def build_report_injected_nav(current_filename: str) -> str:
    """Compact, scoped top bar injected into docs/reports/*.html without conflicting with report CSS."""
    opts = []
    for r in REPORTS:
        sel = " selected" if r.filename == current_filename else ""
        opts.append(f'<option value="{r.filename}"{sel}>{html.escape(r.short_label)}</option>')
    return f"""{NAV_START}
<style>
  .ms-topnav {{
    max-width: 1380px; margin: 0 auto 14px auto; padding: 9px 14px;
    background: rgba(15, 23, 42, 0.94); border: 1px solid #263248; border-radius: 10px;
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px;
    font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, sans-serif;
    font-size: 13px; line-height: 1.3; position: sticky; top: 8px; z-index: 9999;
    backdrop-filter: blur(8px); box-shadow: 0 6px 24px rgba(0, 0, 0, 0.35);
  }}
  .ms-topnav a {{
    color: #cbd5e1; text-decoration: none; padding: 4px 9px; border-radius: 6px;
    font-weight: 500; transition: background 0.15s, color 0.15s;
  }}
  .ms-topnav a:hover {{ background: rgba(56, 189, 248, 0.14); color: #38bdf8; }}
  .ms-topnav a.ms-home {{ color: #38bdf8; font-weight: 700; padding-left: 4px; }}
  .ms-topnav .ms-links {{ display: flex; flex-wrap: wrap; align-items: center; gap: 4px; }}
  .ms-topnav .ms-sep {{ color: #475569; user-select: none; }}
  .ms-topnav .ms-gloss-btn {{
    background: rgba(56, 189, 248, 0.12); color: #7dd3fc; border: 1px solid rgba(56, 189, 248, 0.34);
    border-radius: 6px; padding: 4px 10px; font-size: 12.5px; font-weight: 600; cursor: pointer;
    font-family: inherit; transition: background 0.15s, color 0.15s, border-color 0.15s;
  }}
  .ms-topnav .ms-gloss-btn:hover {{ background: rgba(56, 189, 248, 0.22); color: #e0f2fe; border-color: #38bdf8; }}
  .ms-topnav .ms-right {{ display: flex; align-items: center; gap: 8px; }}
  .ms-topnav select {{
    background: #172033; color: #f1f5f9; border: 1px solid #334155; border-radius: 6px;
    padding: 4px 8px; font-size: 12px; cursor: pointer;
  }}
</style>
<nav class="ms-topnav" aria-label="Macro-Sim Docs Navigation">
  <div class="ms-links">
    <a class="ms-home" href="../index.html">← Macro-Sim Hub</a>
    <span class="ms-sep">|</span>
    <a href="../guide.html">Guide</a>
    <a href="../rules.html">Decision Rules</a>
    <a href="../conversation.html">Conversation</a>
    <button type="button" class="ms-gloss-btn" onclick="if(window.MacroSimGlossary)window.MacroSimGlossary.open()" title="Open interactive 75-term economics glossary">Glossary</button>
    <a href="{GITHUB_REPO}" target="_blank" rel="noopener noreferrer">GitHub Repo ↗</a>
  </div>
  <div class="ms-right">
    <label for="ms-report-jump" style="color:#94a3b8;font-size:12px;">Jump to Report:</label>
    <select id="ms-report-jump" onchange="if(this.value) window.location.href=this.value;">
      {''.join(opts)}
    </select>
  </div>
</nav>
{NAV_END}"""


KATEX_HEAD = """<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css" crossorigin="anonymous">
<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js" crossorigin="anonymous"></script>
<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js" crossorigin="anonymous"
  onload="renderMathInElement(document.body, {delimiters:[{left:'\\\\[',right:'\\\\]',display:true},{left:'\\\\(',right:'\\\\)',display:false}],throwOnError:false});"></script>"""


def page_shell(
    title: str,
    active: str,
    body_html: str,
    include_katex: bool = False,
    extra_js: str = "",
) -> str:
    katex = KATEX_HEAD if include_katex else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{html.escape(title)} · Macro-Sim</title>
<link rel="stylesheet" href="assets/style.css" />
<link rel="stylesheet" href="assets/glossary.css" />
{katex}
</head>
<body>
{build_topnav(active)}
{body_html}
<footer class="site-footer">
  <div class="footer-inner">
    <div><strong>Macro-Sim (AB-SFC v6.3)</strong> · Integer-cent zero-sum Stock-Flow Consistent closed macroeconomy</div>
    <div class="footer-links">
      <a href="index.html">Hub</a>
      <a href="guide.html">Guide</a>
      <a href="rules.html">Decision Rules</a>
      <a href="conversation.html">Conversation</a>
      <a href="conversation.md">Markdown Archive</a>
      <a href="{GITHUB_REPO}" target="_blank" rel="noopener noreferrer">GitHub ↗</a>
    </div>
  </div>
</footer>
<script>
document.querySelectorAll('.copy-btn').forEach(btn => {{
  btn.addEventListener('click', () => {{
    const pre = btn.closest('.code-box')?.querySelector('pre');
    if (!pre) return;
    navigator.clipboard.writeText(pre.innerText).then(() => {{
      const orig = btn.textContent;
      btn.textContent = 'Copied!';
      setTimeout(() => btn.textContent = orig, 1400);
    }});
  }});
}});
</script>
{extra_js}
<script>window.__MACRO_SIM_GLOSSARY_BASE__ = '';</script>
<script defer src="assets/glossary.js"></script>
</body>
</html>
"""


SHARED_CSS = """:root {
  --bg: #0b101b;
  --surface: #111827;
  --surface-2: #172033;
  --surface-3: #1e293b;
  --border: #263248;
  --text: #f1f5f9;
  --muted: #94a3b8;
  --cyan: #38bdf8;
  --green: #34d399;
  --amber: #fbbf24;
  --red: #f87171;
  --purple: #a78bfa;
  --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  --sans: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, sans-serif;
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0; background: var(--bg); color: var(--text);
  font-family: var(--sans); font-size: 15px; line-height: 1.62;
}
a { color: var(--cyan); text-decoration: none; }
a:hover { text-decoration: underline; }
code {
  font-family: var(--mono); font-size: 0.86em;
  background: var(--surface-2); border: 1px solid rgba(148,163,184,0.16);
  padding: 0.12em 0.42em; border-radius: 5px; color: #e2e8f0;
}
pre {
  margin: 12px 0; padding: 14px 16px; border-radius: 10px;
  background: #070b13; border: 1px solid var(--border);
  overflow-x: auto; font-family: var(--mono); font-size: 13px; line-height: 1.5; color: #e2e8f0;
}
pre code { background: none; border: none; padding: 0; font-size: inherit; }
hr { border: none; border-top: 1px solid var(--border); margin: 24px 0; }
blockquote {
  margin: 14px 0; padding: 10px 16px;
  background: rgba(56,189,248,0.06); border-left: 3px solid var(--cyan);
  border-radius: 0 8px 8px 0; color: #cbd5e1;
}
blockquote p:first-child { margin-top: 0; }
blockquote p:last-child { margin-bottom: 0; }

/* Header */
.site-header {
  position: sticky; top: 0; z-index: 1000;
  background: rgba(11, 16, 27, 0.9); backdrop-filter: blur(10px);
  border-bottom: 1px solid var(--border);
}
.header-inner {
  max-width: 1340px; margin: 0 auto; padding: 12px 22px;
  display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px;
}
.brand { display: inline-flex; align-items: center; gap: 9px; color: var(--text); font-weight: 700; font-size: 16px; }
.brand:hover { text-decoration: none; }
.brand-dot {
  width: 10px; height: 10px; border-radius: 50%;
  background: linear-gradient(135deg, var(--cyan), var(--green));
  box-shadow: 0 0 12px rgba(56,189,248,0.7);
}
.brand-tag {
  font-family: var(--mono); font-size: 11px; font-weight: 600;
  padding: 2px 8px; border-radius: 999px;
  background: rgba(56,189,248,0.12); color: var(--cyan); border: 1px solid rgba(56,189,248,0.3);
}
.site-nav { display: flex; flex-wrap: wrap; align-items: center; gap: 4px; }
.nav-link {
  color: var(--muted); padding: 6px 11px; border-radius: 8px; font-size: 14px; font-weight: 500;
  transition: background 0.15s, color 0.15s;
}
.nav-link:hover { background: var(--surface-2); color: var(--text); text-decoration: none; }
.nav-link.active { background: rgba(56,189,248,0.14); color: var(--cyan); font-weight: 600; }
.nav-gloss {
  background: rgba(56,189,248,0.10); border: 1px solid rgba(56,189,248,0.34);
  color: #7dd3fc; cursor: pointer; font-family: inherit; margin-left: 4px;
}
.nav-gloss:hover { background: rgba(56,189,248,0.20); color: #e0f2fe; border-color: var(--cyan); }
.nav-gh { border: 1px solid var(--border); margin-left: 6px; color: var(--text); }

/* Container & Layout */
.container { max-width: 1300px; margin: 0 auto; padding: 28px 22px 56px; }
.docs-layout {
  max-width: 1340px; margin: 0 auto; padding: 24px 22px 56px;
  display: grid; grid-template-columns: 270px minmax(0, 1fr); gap: 28px; align-items: start;
}
.sidebar {
  position: sticky; top: 74px; max-height: calc(100vh - 94px); overflow-y: auto;
  background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 14px;
}
.sidebar h3 {
  margin: 0 0 10px; font-size: 11px; text-transform: uppercase; letter-spacing: 0.08em;
  color: var(--muted);
}
.toc-list { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 3px; }
.toc-list a {
  display: block; padding: 6px 9px; border-radius: 7px; font-size: 13px; color: var(--muted);
  line-height: 1.35;
}
.toc-list a:hover { background: var(--surface-2); color: var(--text); text-decoration: none; }
.toc-list a.toc-sub { padding-left: 20px; font-size: 12.5px; }
.toc-list a.active { background: rgba(56,189,248,0.12); color: var(--cyan); font-weight: 600; }

/* Hero */
.hero {
  background: radial-gradient(1100px 420px at 15% -15%, rgba(56,189,248,0.16), transparent 60%),
              radial-gradient(900px 380px at 85% 0%, rgba(167,139,250,0.13), transparent 55%),
              var(--surface);
  border: 1px solid var(--border); border-radius: 16px; padding: 34px 32px; margin-bottom: 26px;
}
.hero h1 { margin: 0 0 10px; font-size: 2.05rem; line-height: 1.18; letter-spacing: -0.025em; }
.hero .lead { margin: 0 0 18px; color: #cbd5e1; font-size: 1.03rem; max-width: 920px; }
.badges { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 18px; }
.badge {
  font-family: var(--mono); font-size: 12px; padding: 4px 10px; border-radius: 999px;
  background: var(--surface-2); border: 1px solid var(--border); color: var(--text);
}
.badge.ok { color: var(--green); border-color: rgba(52,211,153,0.35); background: rgba(52,211,153,0.08); }
.badge.cyan { color: var(--cyan); border-color: rgba(56,189,248,0.35); background: rgba(56,189,248,0.08); }
.badge.purple { color: var(--purple); border-color: rgba(167,139,250,0.35); background: rgba(167,139,250,0.08); }
.badge.amber { color: var(--amber); border-color: rgba(251,191,36,0.35); background: rgba(251,191,36,0.08); }
.badge.red { color: var(--red); border-color: rgba(248,113,113,0.35); background: rgba(248,113,113,0.08); }

.cta-row { display: flex; flex-wrap: wrap; gap: 10px; }
.btn {
  display: inline-flex; align-items: center; gap: 7px; padding: 9px 16px; border-radius: 9px;
  font-size: 14px; font-weight: 600; border: 1px solid var(--border); background: var(--surface-2); color: var(--text);
  transition: transform 0.1s, border-color 0.15s, background 0.15s;
}
.btn:hover { text-decoration: none; border-color: var(--cyan); background: var(--surface-3); }
.btn.primary { background: var(--cyan); color: #06101f; border-color: transparent; }
.btn.primary:hover { background: #7dd3fc; }

/* Cards & Grids */
.section-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline; gap: 10px; margin: 30px 0 14px; }
.section-head h2 { margin: 0; font-size: 1.35rem; letter-spacing: -0.015em; }
.section-head .sub { color: var(--muted); font-size: 13.5px; }
.grid-4 { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 16px; }
.grid-3 { display: grid; grid-template-columns: repeat(auto-fit, minmax(350px, 1fr)); gap: 16px; }
.grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(400px, 1fr)); gap: 16px; }

.card {
  background: var(--surface); border: 1px solid var(--border); border-radius: 13px; padding: 20px;
  display: flex; flex-direction: column; gap: 10px;
}
.card h3 { margin: 0; font-size: 1.04rem; line-height: 1.3; }
.card p { margin: 0; color: #cbd5e1; font-size: 14px; }
.card-link { display: inline-flex; align-items: center; gap: 5px; font-weight: 600; font-size: 13.5px; margin-top: auto; padding-top: 6px; }

.report-card { transition: border-color 0.15s, transform 0.12s; }
.report-card:hover { border-color: rgba(56,189,248,0.55); transform: translateY(-1px); }
.report-meta { font-family: var(--mono); font-size: 11.5px; color: var(--muted); }
.report-actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: auto; padding-top: 8px; border-top: 1px solid rgba(148,163,184,0.12); }

/* Pills */
.pill-row { display: flex; flex-wrap: wrap; gap: 6px; margin: 8px 0 14px; }
.pill {
  display: inline-flex; align-items: center; gap: 5px;
  font-family: var(--mono); font-size: 11.5px; padding: 3px 9px; border-radius: 999px;
  background: var(--surface-2); border: 1px solid var(--border); color: #cbd5e1;
}
.pill:hover { border-color: var(--cyan); color: var(--cyan); text-decoration: none; }
.pill.src { border-color: rgba(56,189,248,0.35); color: #7dd3fc; background: rgba(56,189,248,0.08); }
.pill.chat { border-color: rgba(167,139,250,0.35); color: #c4b5fd; background: rgba(167,139,250,0.08); }
.pill.exp { border-color: rgba(52,211,153,0.35); color: #6ee7b7; background: rgba(52,211,153,0.08); }

/* Code box with copy button */
.code-box { position: relative; }
.code-box .copy-btn {
  position: absolute; top: 10px; right: 10px;
  background: var(--surface-2); color: var(--muted); border: 1px solid var(--border);
  border-radius: 6px; padding: 4px 10px; font-size: 12px; cursor: pointer; font-family: var(--sans);
}
.code-box .copy-btn:hover { color: var(--text); border-color: var(--cyan); }

/* Content article */
.doc-main { min-width: 0; }
.doc-section {
  background: var(--surface); border: 1px solid var(--border); border-radius: 14px;
  padding: 24px 26px; margin-bottom: 20px; scroll-margin-top: 82px;
}
.doc-section h1 { margin: 0 0 8px; font-size: 1.7rem; line-height: 1.25; }
.doc-section h2 { margin: 0 0 10px; font-size: 1.3rem; color: var(--text); border-bottom: 1px solid rgba(148,163,184,0.14); padding-bottom: 8px; scroll-margin-top: 82px; }
.doc-section h3 { margin: 20px 0 8px; font-size: 1.06rem; color: #e2e8f0; scroll-margin-top: 82px; }
.doc-section ul, .doc-section ol { padding-left: 22px; margin: 8px 0 12px; }
.doc-section li { margin: 5px 0; color: #dbe5f1; }
.doc-section p { margin: 8px 0 12px; color: #dbe5f1; }

/* Tables */
.tbl-wrap { overflow-x: auto; margin: 12px 0; border: 1px solid var(--border); border-radius: 10px; }
table { width: 100%; border-collapse: collapse; font-size: 13.5px; }
th, td { padding: 9px 12px; border-bottom: 1px solid rgba(148,163,184,0.14); text-align: left; vertical-align: top; }
th { background: var(--surface-2); color: var(--muted); font-weight: 600; font-size: 12.5px; text-transform: uppercase; letter-spacing: 0.03em; }
tr:last-child td { border-bottom: none; }
tr:hover td { background: rgba(56,189,248,0.04); }

/* Callouts */
.callout {
  background: rgba(56,189,248,0.08); border: 1px solid rgba(56,189,248,0.28);
  border-left: 4px solid var(--cyan); border-radius: 10px; padding: 13px 16px; margin: 14px 0; font-size: 14px;
}
.callout.green { background: rgba(52,211,153,0.08); border-color: rgba(52,211,153,0.28); border-left-color: var(--green); }
.callout.amber { background: rgba(251,191,36,0.08); border-color: rgba(251,191,36,0.28); border-left-color: var(--amber); }

/* Search & Filter bar */
.search-bar {
  display: flex; flex-wrap: wrap; align-items: center; gap: 10px;
  background: var(--surface); border: 1px solid var(--border); border-radius: 12px;
  padding: 12px 14px; margin-bottom: 18px; position: sticky; top: 68px; z-index: 50;
}
.search-input {
  flex: 1; min-width: 220px; background: #070b13; color: var(--text);
  border: 1px solid var(--border); border-radius: 8px; padding: 8px 12px; font-size: 14px;
}
.search-input:focus { outline: none; border-color: var(--cyan); }
.filter-chk { display: inline-flex; align-items: center; gap: 6px; font-size: 13px; color: var(--muted); cursor: pointer; user-select: none; }
.match-stat { font-family: var(--mono); font-size: 12px; color: var(--cyan); }

/* Conversation Turns */
.chapter-banner {
  background: linear-gradient(135deg, rgba(56,189,248,0.11), rgba(167,139,250,0.08));
  border: 1px solid var(--border); border-radius: 13px; padding: 18px 20px; margin: 28px 0 14px;
  scroll-margin-top: 132px;
}
.chapter-banner:first-of-type { margin-top: 0; }
.chapter-num { font-family: var(--mono); font-size: 11.5px; color: var(--cyan); text-transform: uppercase; letter-spacing: 0.08em; }
.chapter-banner h2 { margin: 4px 0 6px; font-size: 1.25rem; border: none; padding: 0; }
.chapter-banner p { margin: 0 0 8px; color: #cbd5e1; font-size: 14px; }

.turn {
  background: var(--surface); border: 1px solid var(--border); border-radius: 12px;
  padding: 16px 18px; margin-bottom: 12px; scroll-margin-top: 132px;
}
.turn.user {
  background: rgba(56,189,248,0.06); border-color: rgba(56,189,248,0.3);
}
.turn.progress {
  background: rgba(23, 32, 51, 0.55); border-style: dashed; padding: 12px 16px;
}
.turn-head {
  display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px;
  margin-bottom: 8px; padding-bottom: 6px; border-bottom: 1px solid rgba(148,163,184,0.12);
}
.turn-role {
  font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em;
  padding: 2px 9px; border-radius: 999px;
}
.turn.user .turn-role { background: rgba(56,189,248,0.18); color: var(--cyan); }
.turn.asst .turn-role { background: rgba(52,211,153,0.16); color: var(--green); }
.turn.progress .turn-role { background: rgba(148,163,184,0.16); color: var(--muted); }
.turn-meta { font-family: var(--mono); font-size: 11.5px; color: var(--muted); display: flex; gap: 10px; }
.turn-body p:first-child { margin-top: 0; }
.turn-body p:last-child { margin-bottom: 0; }
.turn-body h3, .turn-body h4 { margin: 14px 0 6px; font-size: 1rem; color: #f8fafc; }
.turn-body h2 { margin: 16px 0 8px; font-size: 1.1rem; border: none; padding: 0; }
.math-block { overflow-x: auto; margin: 10px 0; text-align: center; }

/* Footer */
.site-footer { border-top: 1px solid var(--border); background: #080c15; padding: 20px 22px; margin-top: 32px; }
.footer-inner {
  max-width: 1300px; margin: 0 auto; display: flex; flex-wrap: wrap;
  justify-content: space-between; align-items: center; gap: 12px; font-size: 13px; color: var(--muted);
}
.footer-links { display: flex; flex-wrap: wrap; gap: 14px; }
.footer-links a { color: var(--muted); }
.footer-links a:hover { color: var(--cyan); }

@media (max-width: 960px) {
  .docs-layout { grid-template-columns: 1fr; }
  .sidebar { position: static; max-height: none; }
  .hero { padding: 22px 18px; }
  .hero h1 { font-size: 1.55rem; }
  .grid-3, .grid-2 { grid-template-columns: 1fr; }
}
"""


# ---------------------------------------------------------------------------
# 0. Clickable Multi-Tab Abbreviation Glossary (docs/assets/glossary.css + .js)
# ---------------------------------------------------------------------------
GLOSSARY_CSS = """/* Macro-Sim Interactive Multi-Tab Abbreviation Glossary (Scoped & Theme-Safe) */
.abbr-chip {
  display: inline;
  padding: 0 2px;
  border-radius: 4px;
  border-bottom: 1.5px dotted rgba(56, 189, 248, 0.78);
  background: rgba(56, 189, 248, 0.08);
  color: inherit;
  font: inherit;
  cursor: pointer;
  transition: background 0.14s ease, border-color 0.14s ease, box-shadow 0.14s ease;
}
.abbr-chip:hover,
.abbr-chip:focus-visible {
  background: rgba(56, 189, 248, 0.22);
  border-bottom-color: #38bdf8;
  border-bottom-style: solid;
  outline: none;
  box-shadow: 0 0 0 2px rgba(56, 189, 248, 0.22);
}

/* Floating Viewport-Clamped Hover/Focus Tooltip */
#ms-glossary-tip {
  position: fixed;
  z-index: 100020;
  max-width: 340px;
  min-width: 220px;
  padding: 11px 13px;
  border-radius: 11px;
  background: rgba(15, 23, 42, 0.97);
  color: #f1f5f9;
  border: 1px solid rgba(56, 189, 248, 0.42);
  box-shadow: 0 14px 36px rgba(0, 0, 0, 0.52);
  backdrop-filter: blur(10px);
  font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, sans-serif;
  font-size: 13px;
  line-height: 1.45;
  pointer-events: none;
  opacity: 0;
  transform: translateY(4px);
  transition: opacity 0.12s ease, transform 0.12s ease;
  box-sizing: border-box;
  text-align: left;
  white-space: normal;
}
#ms-glossary-tip.visible {
  opacity: 1;
  transform: translateY(0);
}
#ms-glossary-tip .ms-tip-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 4px;
}
#ms-glossary-tip .ms-tip-abbr {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 11.5px;
  font-weight: 700;
  padding: 2px 7px;
  border-radius: 999px;
  background: rgba(56, 189, 248, 0.16);
  color: #38bdf8;
  border: 1px solid rgba(56, 189, 248, 0.36);
}
#ms-glossary-tip .ms-tip-cat {
  font-size: 10.5px;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: #94a3b8;
  font-weight: 600;
}
#ms-glossary-tip .ms-tip-name {
  font-weight: 700;
  font-size: 13.5px;
  color: #f8fafc;
  margin-bottom: 4px;
}
#ms-glossary-tip .ms-tip-def {
  color: #cbd5e1;
  font-size: 12.5px;
  margin-bottom: 6px;
}
#ms-glossary-tip .ms-tip-cta {
  font-size: 11.5px;
  font-weight: 600;
  color: #38bdf8;
}

/* Modal Backdrop & 4-Tab Drawer */
#ms-glossary-backdrop {
  position: fixed;
  inset: 0;
  z-index: 100050;
  background: rgba(2, 6, 23, 0.72);
  backdrop-filter: blur(4px);
  display: none;
  align-items: center;
  justify-content: center;
  padding: 18px;
  box-sizing: border-box;
}
#ms-glossary-backdrop.open {
  display: flex;
}
#ms-glossary-modal {
  width: 100%;
  max-width: 780px;
  max-height: min(86vh, 760px);
  display: flex;
  flex-direction: column;
  background: #0f172a;
  color: #f1f5f9;
  border: 1px solid #263248;
  border-radius: 16px;
  box-shadow: 0 24px 64px rgba(0, 0, 0, 0.65);
  overflow: hidden;
  font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, sans-serif;
  font-size: 14px;
  line-height: 1.55;
  box-sizing: border-box;
  text-align: left;
}
#ms-glossary-modal * { box-sizing: border-box; }
.msg-header {
  padding: 16px 20px 12px;
  border-bottom: 1px solid #263248;
  background: linear-gradient(135deg, rgba(56, 189, 248, 0.11), rgba(167, 139, 250, 0.08));
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}
.msg-title-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-bottom: 4px;
}
.msg-abbr-badge {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 13px;
  font-weight: 700;
  padding: 3px 10px;
  border-radius: 999px;
  background: rgba(56, 189, 248, 0.16);
  color: #38bdf8;
  border: 1px solid rgba(56, 189, 248, 0.4);
}
.msg-cat-badge {
  font-size: 11px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  padding: 3px 9px;
  border-radius: 999px;
  background: rgba(148, 163, 184, 0.14);
  color: #cbd5e1;
  border: 1px solid rgba(148, 163, 184, 0.25);
}
.msg-fullname {
  margin: 0;
  font-size: 1.16rem;
  font-weight: 700;
  color: #f8fafc;
  line-height: 1.25;
}
.msg-close {
  flex-shrink: 0;
  width: 32px;
  height: 32px;
  border-radius: 8px;
  border: 1px solid #334155;
  background: #172033;
  color: #cbd5e1;
  font-size: 18px;
  line-height: 1;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: background 0.14s, color 0.14s, border-color 0.14s;
}
.msg-close:hover {
  background: rgba(248, 113, 113, 0.16);
  border-color: #f87171;
  color: #fecaca;
}

.msg-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  padding: 10px 20px;
  background: #0b1120;
  border-bottom: 1px solid #263248;
}
.msg-tab {
  border: 1px solid #263248;
  background: #172033;
  color: #94a3b8;
  padding: 6px 12px;
  border-radius: 8px;
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  font-family: inherit;
  transition: background 0.14s, color 0.14s, border-color 0.14s;
}
.msg-tab:hover {
  color: #f1f5f9;
  border-color: rgba(56, 189, 248, 0.5);
}
.msg-tab.active {
  background: #38bdf8;
  color: #06101f;
  border-color: transparent;
}

.msg-body {
  padding: 18px 20px 22px;
  overflow-y: auto;
  flex: 1;
}
.msg-section-lbl {
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: #94a3b8;
  margin: 0 0 6px;
}
.msg-p {
  margin: 0 0 14px;
  color: #e2e8f0;
  font-size: 14px;
}
.msg-box {
  background: #172033;
  border: 1px solid #263248;
  border-left: 3px solid #38bdf8;
  border-radius: 0 10px 10px 0;
  padding: 11px 14px;
  margin: 0 0 14px;
  color: #cbd5e1;
  font-size: 13.5px;
}
.msg-box.green { border-left-color: #34d399; background: rgba(52, 211, 153, 0.07); }
.msg-box.purple { border-left-color: #a78bfa; background: rgba(167, 139, 250, 0.08); }
.msg-formula {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 12.5px;
  background: #070b13;
  border: 1px solid #263248;
  border-radius: 9px;
  padding: 11px 13px;
  color: #7dd3fc;
  margin: 0 0 14px;
  white-space: pre-wrap;
  word-break: break-word;
}
.msg-chip-row {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
  margin: 6px 0 14px;
}
.msg-rel-chip {
  border: 1px solid rgba(56, 189, 248, 0.35);
  background: rgba(56, 189, 248, 0.1);
  color: #7dd3fc;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  font-family: inherit;
  transition: background 0.14s, color 0.14s, border-color 0.14s;
}
.msg-rel-chip:hover {
  background: rgba(56, 189, 248, 0.24);
  border-color: #38bdf8;
  color: #f0f9ff;
}
.msg-link-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  border-radius: 8px;
  font-size: 12.5px;
  font-weight: 600;
  text-decoration: none !important;
  border: 1px solid #334155;
  background: #172033;
  color: #e2e8f0 !important;
  transition: border-color 0.14s, background 0.14s, color 0.14s;
}
.msg-link-btn:hover {
  border-color: #38bdf8;
  background: #1e293b;
  color: #38bdf8 !important;
}
.msg-link-btn.src {
  border-color: rgba(56, 189, 248, 0.36);
  background: rgba(56, 189, 248, 0.1);
  color: #7dd3fc !important;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 12px;
}
.msg-link-btn.exp {
  border-color: rgba(52, 211, 153, 0.38);
  background: rgba(52, 211, 153, 0.1);
  color: #6ee7b7 !important;
}
.msg-link-btn.chat {
  border-color: rgba(167, 139, 250, 0.38);
  background: rgba(167, 139, 250, 0.1);
  color: #c4b5fd !important;
}
.msg-code-pill {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 11.5px;
  padding: 2px 8px;
  border-radius: 6px;
  background: #070b13;
  border: 1px solid #334155;
  color: #e2e8f0;
}
.msg-findings-list {
  margin: 0 0 14px;
  padding-left: 19px;
  color: #e2e8f0;
}
.msg-findings-list li {
  margin: 6px 0;
}

/* Tab 4: Searchable A-Z Directory */
.msg-search-wrap {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-bottom: 12px;
}
.msg-search-input {
  width: 100%;
  padding: 9px 12px;
  border-radius: 9px;
  border: 1px solid #334155;
  background: #070b13;
  color: #f1f5f9;
  font-size: 13.5px;
  font-family: inherit;
}
.msg-search-input:focus {
  outline: none;
  border-color: #38bdf8;
}
.msg-cat-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}
.msg-cat-pill {
  border: 1px solid #263248;
  background: #172033;
  color: #94a3b8;
  padding: 3px 9px;
  border-radius: 999px;
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
  font-family: inherit;
}
.msg-cat-pill.active {
  background: rgba(56, 189, 248, 0.18);
  border-color: #38bdf8;
  color: #38bdf8;
}
.msg-dir-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: 8px;
}
.msg-dir-card {
  text-align: left;
  padding: 10px 12px;
  border-radius: 10px;
  border: 1px solid #263248;
  background: #172033;
  color: #f1f5f9;
  cursor: pointer;
  font-family: inherit;
  display: flex;
  flex-direction: column;
  gap: 3px;
  transition: border-color 0.14s, background 0.14s, transform 0.1s;
}
.msg-dir-card:hover {
  border-color: #38bdf8;
  background: #1e293b;
  transform: translateY(-1px);
}
.msg-dir-card.current {
  border-color: #38bdf8;
  background: rgba(56, 189, 248, 0.12);
}
.msg-dir-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 6px;
}
.msg-dir-abbr {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-weight: 700;
  font-size: 12.5px;
  color: #38bdf8;
}
.msg-dir-cat {
  font-size: 10px;
  color: #94a3b8;
  text-transform: uppercase;
  letter-spacing: 0.04em;
}
.msg-dir-name {
  font-size: 12.5px;
  font-weight: 600;
  color: #f8fafc;
}
.msg-dir-short {
  font-size: 11.5px;
  color: #94a3b8;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

@media (max-width: 640px) {
  #ms-glossary-backdrop { padding: 8px; align-items: flex-end; }
  #ms-glossary-modal { max-height: 90vh; border-radius: 14px 14px 8px 8px; }
  .msg-header { padding: 13px 14px 10px; }
  .msg-tabs { padding: 8px 14px; }
  .msg-body { padding: 14px; }
  .msg-dir-grid { grid-template-columns: 1fr; }
}
"""


def build_glossary_terms() -> List[Dict[str, Any]]:
    """Builds the curated 70-term glossary with dynamically resolved HEAD GitHub source line anchors."""
    report_labels = {r.filename: r.short_label for r in REPORTS}
    chapter_labels = {c.chapter_id: f"Ch. {c.number}: {c.short_title}" for c in CHAPTERS}

    def src(relpath: str, pattern: str, label: str) -> Dict[str, str]:
        ln = find_line(relpath, pattern)
        if ln is None:
            raise RuntimeError(f"Glossary source anchor failed to resolve: {relpath} :: {pattern}")
        return {"label": f"{label} ({relpath}#L{ln})", "href": f"{GITHUB_BLOB}/{relpath}#L{ln}"}

    def rep(filename: str) -> Dict[str, str]:
        if filename not in report_labels:
            raise RuntimeError(f"Glossary references unknown report: {filename}")
        return {"label": report_labels[filename], "path": f"reports/{filename}"}

    def ch(cid: str) -> Dict[str, str]:
        if cid not in chapter_labels:
            raise RuntimeError(f"Glossary references unknown chapter: {cid}")
        return {"label": chapter_labels[cid], "path": f"conversation.html#{cid}"}

    return [
        {
            "id": "SFC",
            "abbr": "SFC",
            "matches": ["SFC"],
            "ci": False,
            "full": "Stock-Flow Consistent Accounting",
            "category": "Accounting",
            "short": "Double-entry accounting discipline where every payment is an exact inflow to one agent and outflow from another, and every financial asset matches a counterparty liability penny-for-penny.",
            "plain": "Stock-Flow Consistency means money can never appear out of thin air or vanish through a rounding error. Every dollar spent by a buyer is received by a seller, and every loan, deposit, or bond on one balance sheet is recorded as an equal opposite liability on another.",
            "intuition": "Think of the entire economy as one giant spreadsheet where every single row (transaction) and every single column (asset/liability pair) must sum to exactly $0.00 at the end of every quarter.",
            "model_rule": "MacroEconomyV53 enforces integer-cent double-entry postings (sum(legs) == 0 on every tx) and verifies all 10 exact bilateral pairs in validate_sfc() every quarter: deposits, bank loans, mortgages, reserves, interbank claims, Fed discount loans, Treasury TSA, T-bills, bank equity, and corporate bonds.",
            "formula": "∀ tx: Σ legs_cents == 0   and   ∀ pair k ∈ {1..10}: Σ_entities balance(entity, asset_k) + balance(entity, liab_k) == 0",
            "identifiers": ["validate_sfc()", "Ledger.post()", "sfc_net_cents"],
            "rules_anchor": "sec-overview",
            "rules_label": "Overview & 10-Pair Zero-Sum SFC",
            "sources": [
                src("clean_sfc_v5_3.py", r"def validate_sfc", "validate_sfc()"),
                src("clean_sfc_v5_0.py", r"class Ledger", "Ledger"),
            ],
            "findings": [
                "Over 3.0 billion simulated zero-sum transactions across Experiments 1–6 and 50-seed stress gates maintain exact $0.00 global and bilateral drift.",
                "Strict SFC discipline uncovered real macro mechanisms—like unsterilized IOR reserve creation (Exp 3) and sovereign haircut bank-equity transmission (v5.5)—that reduced-form models routinely miss.",
            ],
            "reports": [rep("exp6_longevity_century.html"), rep("exp5_gold_standard.html"), rep("fiscal_v55_explorer.html")],
            "chapters": [ch("ch01-origin"), ch("ch04-first-principles")],
            "related": ["AB-SFC", "TSA", "FDIC", "SovD"],
        },
        {
            "id": "AB-SFC",
            "abbr": "AB-SFC",
            "matches": ["AB-SFC"],
            "ci": False,
            "full": "Agent-Based Stock-Flow Consistent Model",
            "category": "Accounting",
            "short": "A bottom-up macroeconomic simulation combining heterogeneous individual agents (citizens, firms, banks, Treasury, Central Bank) with penny-exact Stock-Flow Consistent balance sheets.",
            "plain": "Instead of assuming one 'representative household' and one 'representative firm', an AB-SFC model simulates 1,000+ distinct people with different ages, skills, health, homes, and wealth interacting with competing firms and profit-seeking banks on an airtight double-entry ledger.",
            "intuition": "It merges the realism of an individual-level video-game economy with the accounting rigor of a central bank's balance-sheet audit.",
            "model_rule": "MacroEconomyV53 simulates 1,000+ overlapping-generations citizens across 5 skill guilds, 9 physical-capacity production sectors, 2 commercial banks, Treasury auctions, and a 6-regime Central Bank in quarterly time steps.",
            "formula": "Macro outcomes = emergent aggregate of micro agent decisions subject to exact integer-cent SFC balance-sheet constraints",
            "identifiers": ["MacroEconomyV53", "ClosedMacroEconomyV50", "step_town()"],
            "rules_anchor": "sec-overview",
            "rules_label": "Full Architecture Overview",
            "sources": [
                src("clean_sfc_v5_3.py", r"class MacroEconomyV53", "MacroEconomyV53"),
                src("clean_sfc_v5_0.py", r"class ClosedMacroEconomyV50", "ClosedMacroEconomyV50"),
            ],
            "findings": [
                "Because every macro aggregate is built bottom-up, policy shocks propagate simultaneously through wages, housing order books, bank CAR, R&D incentives, fertility, and illness-driven mortality.",
            ],
            "reports": [rep("macro_explorer_v53.html"), rep("exp6_longevity_century.html"), rep("exp4_ngdp_century.html")],
            "chapters": [ch("ch01-origin"), ch("ch04-first-principles")],
            "related": ["SFC", "HANK", "GDP", "TFP"],
        },
        {
            "id": "NGDP",
            "abbr": "NGDP",
            "matches": ["NGDP"],
            "ci": False,
            "full": "Nominal Gross Domestic Product",
            "category": "Monetary",
            "short": "Total dollar spending on final goods and services in current prices (Real Output × Price Level), measuring total nominal aggregate demand.",
            "plain": "Nominal GDP measures the total dollar size of the economy—combining both how much real stuff is produced and what prices it sells for. Because wages, mortgages, and business debts are written in dollars, stable NGDP keeps debt burdens and payrolls predictable.",
            "intuition": "If real output doubles while prices stay flat, NGDP doubles; if output stays flat while prices double (inflation), NGDP also doubles.",
            "model_rule": "Computed every quarter as exact Value-Added nominal GDP (gross sales minus B2B intermediate inputs plus public payroll), summed over a 4-quarter rolling window as ngdp_ann_k for monetary targeting.",
            "formula": "NGDP_q = GrossOutput_nom − B2B_inputs_nom + GovWages_nom   |   NGDP_ann = Σ_{j=0..3} NGDP_{t−j}",
            "identifiers": ["va_gdp_q_cents", "ngdp_ann_k", "ngdp_yoy_pct", "ngdp_gap_pct"],
            "rules_anchor": "sec-monetary-regimes",
            "rules_label": "Monetary Policy Regimes",
            "sources": [
                src("clean_sfc_v5_3.py", r"va_gdp_q_cents", "VA NGDP Accounting"),
                src("clean_sfc_v5_3.py", r"# Monetary Regime Telemetry", "Monetary Telemetry"),
            ],
            "findings": [
                "Anchoring NGDP along a 4%–6% level path prevents Fisher debt-deflation foreclosure spirals while allowing real supply shocks (like rising FarmTFP) to lower real prices without triggering monetary tightening.",
            ],
            "reports": [rep("exp4_ngdp_century.html"), rep("exp5_gold_standard.html"), rep("exp6_longevity_century.html")],
            "chapters": [ch("ch10-ngdp-gold-hub")],
            "related": ["NGDPLT", "NGDPRT", "GDP", "VA", "CPI", "LogRMS"],
        },
        {
            "id": "NGDPLT",
            "abbr": "NGDPLT",
            "matches": ["NGDPLT"],
            "ci": False,
            "full": "Nominal GDP Level Targeting",
            "category": "Monetary",
            "short": "A monetary rule that steers total dollar spending (NGDP) back onto a predetermined trend line—making up for past shortfalls or overshoots rather than letting base drift accumulate.",
            "plain": "Under NGDP Level Targeting, the Central Bank commits to a fixed path growing at g% per year (e.g., 4% or 6%). If a recession knocks spending below the path, policy stays loose until nominal income catches back up—giving borrowers and firms confidence that deflation won't permanently crush revenues.",
            "intuition": "Like cruise control synced to a timetable: if traffic slows you down, you speed up slightly afterward to get back on schedule rather than accepting permanent lateness.",
            "model_rule": "Anchors Y*_t = Y_0 · (1 + g*)^((t − t_0)/4) at Year 1 (q == 4), adjusts policy_rate via smooth inertial PD + anti-windup integral control on log level gap e_lvl = ln(Y_t / Y*_t) and growth gap e_gr, sets regime-aware expectations, and runs zero-sum ZLB OMO/QE when policy_rate ≤ 0.25% and e_lvl < −1%.",
            "formula": "Y*_t = Y_0 · (1 + g*)^((t − t_0)/4)   |   e_lvl = ln(Y_t / Y*_t)   |   policy_rate ≥ 0 (uncapped upside)",
            "identifiers": ["monetary_regime='ngdp_level'", "ngdp_target_ann_k", "ngdp_gap_pct"],
            "rules_anchor": "sec-monetary-regimes",
            "rules_label": "NGDP Level Targeting Rule",
            "sources": [
                src("clean_sfc_v5_0.py", r'if reg == "ngdp_level":', "ngdp_level expectations"),
                src("clean_sfc_v5_3.py", r"# Monetary Regime Telemetry", "NGDPLT rate controller"),
            ],
            "findings": [
                "Experiment 4 winner: 4% NGDPLT achieved the tightest 100-year nominal anchor (LogRMS 28.7%), beating NGDP Growth by −86.1 pp and Fixed Rate by −85.8 pp.",
                "Experiment 5: Beat the Gold Standard decisively on CPI stability (+3.22%/yr vs deflationary +0.70%/yr), 5.7× lower deflation foreclosure surges, and dramatically smoother policy rates.",
                "Experiment 6: 6% NGDPLT with Tax 55% & gov_spend=1.00 delivered 87.7y century life expectancy (Seed 202 peak 101.4y).",
            ],
            "reports": [rep("exp4_ngdp_century.html"), rep("exp5_gold_standard.html"), rep("exp6_longevity_century.html")],
            "chapters": [ch("ch10-ngdp-gold-hub")],
            "related": ["NGDP", "NGDPRT", "Taylor Rule", "Friedman k%", "LogRMS", "ZLB", "OMO"],
        },
        {
            "id": "NGDPRT",
            "abbr": "NGDPRT",
            "matches": ["NGDPRT"],
            "ci": False,
            "full": "Nominal GDP Rate (Growth) Targeting",
            "category": "Monetary",
            "short": "A monetary rule targeting year-over-year NGDP growth rate rather than its cumulative level—letting 'bygones be bygones' after recessions or booms.",
            "plain": "Unlike level targeting, NGDP Growth Targeting only cares about how fast nominal GDP grew over the past 12 months. If a crash cuts dollar spending by 10%, the Central Bank simply targets 4% growth from the new lower base, allowing permanent level drift over a century.",
            "intuition": "Like cruise control on speed alone (60 mph) without trying to make up lost time after a traffic jam.",
            "model_rule": "Uses the identical inertial controller as ngdp_level but sets level-error gain k_lvl = 0, responding strictly to the YoY NGDP growth gap e_gr with ZLB QE triggered only by growth shortfalls.",
            "formula": "k_lvl = 0   |   e_gr = ln(Y_t / Y_{t−4}) − ln(1 + g*)",
            "identifiers": ["monetary_regime='ngdp_growth'", "ngdp_yoy_pct"],
            "rules_anchor": "sec-monetary-regimes",
            "rules_label": "NGDP Growth Targeting Rule",
            "sources": [
                src("clean_sfc_v5_0.py", r'if reg == "ngdp_growth":', "ngdp_growth expectations"),
                src("clean_sfc_v5_3.py", r"# Monetary Regime Telemetry", "NGDP controller"),
            ],
            "findings": [
                "Experiment 4: Because base drift compounds over 100 years, NGDP Growth suffered 114.8% LogRMS path error—86.1 pp worse than NGDPLT (28.7%).",
            ],
            "reports": [rep("exp4_ngdp_century.html")],
            "chapters": [ch("ch10-ngdp-gold-hub")],
            "related": ["NGDPLT", "NGDP", "LogRMS", "YoY", "Taylor Rule"],
        },
        {
            "id": "IOR",
            "abbr": "IOR",
            "matches": ["IORB", "IOR"],
            "ci": False,
            "full": "Interest on Reserves (IORB)",
            "category": "Banking",
            "short": "Interest paid by the Central Bank to commercial banks on their reserve balances—protecting bank solvency at high reserve ratios, but creating Neo-Fisherian reserve printing unless sterilized by Treasury.",
            "plain": "When banks hold cash reserves at the Central Bank, IOR pays them an interest rate close to the policy rate. Without IOR, forcing banks to hold large reserves acts like a punitive tax that crushes bank profits and causes failures. However, if the Central Bank pays IOR by printing new reserves at very high interest rates, it injects fresh money every quarter.",
            "intuition": "Unsterilized IOR turns a high interest rate into a giant money faucet paid to banks; Treasury-sterilized IOR pays the exact same interest out of taxes/bond auctions with zero money printing.",
            "model_rule": "In Step 1, pays quarterly r_ior = max(0, 0.90 × policy_rate) on net unborrowed reserves max(0, reserves + fed_borrowing). When sterilize_ior=False, Fed creates new reserves; when sterilize_ior=True, Treasury funds IOR strictly out of tsa_fed with zero net base-money creation.",
            "formula": "r_ior = 0.90 · policy_rate   |   IOR_q = (r_ior / 4) · max(0, reserves + fed_borrowing)",
            "identifiers": ["pay_ior", "sterilize_ior", "ior_paid_k", "ior_sterilized_cents"],
            "rules_anchor": "sec-banks-ior-fdic",
            "rules_label": "Banks, IOR & Treasury Sterilization",
            "sources": [
                src("clean_sfc_v5_3.py", r"# 1\. Quarterly Interest on Reserves", "Step 1: IOR Payment"),
                src("clean_sfc_v5_0.py", r"def set_monetary_regime", "set_monetary_regime()"),
            ],
            "findings": [
                "Experiment 1: Paying IOR eliminates the Reserve-Tax Paradox—dropping bank failures to 0.00 at 10% RRR and lifting real output across every reserve tier (p < 0.0001).",
                "Experiment 3: Unsterilized IOR flips a 0.5%→16% Volcker rate hike from disinflation into +4.66 pp Neo-Fisherian inflation (DiD +7.38 pp, p = 0.005).",
                "Experiment 4 & 6: Treasury-sterilized IOR eliminates the Neo-Fisherian channel while cutting century bank failures 3.8× (9.3–9.7 vs 36.7 in Exp 6).",
            ],
            "reports": [rep("exp1_ior_rrr.html"), rep("exp3_fed_dominance.html"), rep("exp4_ngdp_century.html"), rep("exp6_longevity_century.html")],
            "chapters": [ch("ch09-exp1-3-ior-fed"), ch("ch10-ngdp-gold-hub")],
            "related": ["RRR", "TSA", "CAR", "FDIC", "SVB"],
        },
        {
            "id": "RRR",
            "abbr": "RRR",
            "matches": ["RRR"],
            "ci": False,
            "full": "Reserve Requirement Ratio",
            "category": "Banking",
            "short": "The minimum fraction (0%–100%) of customer deposits that commercial banks must hold as liquid Central Bank reserves rather than lending out.",
            "plain": "A 10% reserve requirement means a bank with $100 in checking deposits must keep at least $10 in reserves at the Central Bank. Raising RRR toward 80%–100% ('narrow banking') restricts bank credit creation and pushes firm borrowing into direct household corporate bonds.",
            "intuition": "Higher RRR makes banks more liquid, but if reserves earn 0% interest (IOR Off), forcing banks to lock up cash starves their net interest margin and actually makes them MORE fragile.",
            "model_rule": "Supports the entire 0%–100% spectrum cleanly: protects required reserves in interbank settlement, widens loan spreads near the statutory floor, and gates unborrowed deposit expansion smoothly to 0 at 100% narrow banking.",
            "formula": "ReqReserves = reserve_req_rate · (−deposit_liab)   |   reserve_req_pct ∈ [0%, 100%]",
            "identifiers": ["reserve_req_rate", "_required_reserves_cents()", "actual_reserve_ratio_avg_pct"],
            "rules_anchor": "sec-banks-ior-fdic",
            "rules_label": "Narrow Banking & High-RRR Mechanics",
            "sources": [
                src("manual_policy_sim_v53.py", r"def _required_reserves_cents", "_required_reserves_cents()"),
                src("clean_sfc_v5_3.py", r"# 1\. Quarterly Interest on Reserves", "Step 1: Reserve Settlement"),
            ],
            "findings": [
                "v5.4 Policy Grid: Uncovered the Unremunerated Reserve-Tax Paradox (t = +5.32)—raising 0%-yield RRR from 0%→50% increased bank failures 10× and FDIC bailouts 11×.",
                "Experiment 1 & 2: Pairing 80% RRR with IOR On shifts 51.5% of corporate debt into household corporate bonds (BSh) with lower bank insolvency risk.",
                "Experiment 6: 0% RRR + Sterilized IOR produced the lowest century bank failures (9.3–9.7 fails across 100 years).",
            ],
            "reports": [rep("policy_grid_tax_rrr.html"), rep("exp1_ior_rrr.html"), rep("exp2_v56_tax_rrr.html"), rep("exp6_longevity_century.html")],
            "chapters": [ch("ch06-policy-grid-sovereign"), ch("ch09-exp1-3-ior-fed")],
            "related": ["IOR", "BSh", "CAR", "FDIC", "Peel's Act"],
        },
        {
            "id": "CAR",
            "abbr": "CAR",
            "matches": ["CAR"],
            "ci": False,
            "full": "Capital Adequacy Ratio (Basel CAR)",
            "category": "Banking",
            "short": "A bank's equity cushion divided by its risk-weighted assets (loans + 50% mortgages); breaching 3.0% triggers immediate FDIC bank failure and receivership.",
            "plain": "CAR measures how much loss a bank's own shareholders can absorb before depositors get hurt. When loans default or bond prices fall during a rate spike, bank equity shrinks—pushing CAR down toward insolvency.",
            "intuition": "Think of CAR as a bank's safety airbag: healthy banks sit above 8%–12%, widen loan spreads when capital gets scarce, and fail if losses punch CAR below 3.0%.",
            "model_rule": "Computed as bank_equity / (loans + 0.50 × mortgages). Falling below 3.0% triggers _resolve_bank_if_failed(): 8-quarter FDIC receivership and the 4-tier zero-sum recapitalization waterfall up to 8.5% target CAR.",
            "formula": "CAR = BankEquity / max($1, Loans + 0.50 · Mortgages)   |   Failure threshold: CAR < 3.0%",
            "identifiers": ["_bank_car()", "bank_car_pct", "_resolve_bank_if_failed()"],
            "rules_anchor": "sec-banks-ior-fdic",
            "rules_label": "Bank Solvency & FDIC Resolution",
            "sources": [
                src("clean_sfc_v5_0.py", r"def _bank_car", "_bank_car()"),
                src("clean_sfc_v5_3.py", r"def _resolve_bank_if_failed", "_resolve_bank_if_failed()"),
            ],
            "findings": [
                "During sharp Fed hikes or sovereign haircuts, mark-to-market bond losses erode CAR directly—replicating Silicon Valley Bank (SVB)-style duration insolvency.",
                "Under the Gold Standard (Exp 5), low bank CAR directly triggers household physical gold-coin hoarding runs.",
            ],
            "reports": [rep("exp1_ior_rrr.html"), rep("exp3_fed_dominance.html"), rep("exp5_gold_standard.html")],
            "chapters": [ch("ch03-explorer-banks"), ch("ch09-exp1-3-ior-fed")],
            "related": ["FDIC", "SVB", "RRR", "IOR", "REO"],
        },
        {
            "id": "TFP",
            "abbr": "TFP",
            "matches": ["TFP"],
            "ci": False,
            "full": "Total Factor Productivity",
            "category": "Real Economy",
            "short": "The technological efficiency multiplier converting physical labor and capital into output—driven endogenously by firm R&D paid directly to doctors and engineers.",
            "plain": "TFP captures how smart and productive the economy's technology is. Two farms with the exact same acres, tractors, and workers produce far more food when TFP is 3.0 than when TFP is 1.0.",
            "intuition": "TFP is the engine of real long-run prosperity: higher TFP lowers real prices, raises living standards, breaks Malthusian land limits, and cures aging illnesses.",
            "model_rule": "Each firm combines intra-sector and cross-sector knowledge stocks into tfp(), multiplying both labor capacity (cap_L) and capital capacity (cap_K). Frontier breakthroughs follow Jones (1995) difficulty scaling with Cohen–Levinthal absorptive diffusion, funded 100% directly to MEDICAL and ENG specialists.",
            "formula": "Y = min(cap_L, cap_K) where cap_L ∝ L · TFP_out and cap_K ∝ K_eff · TFP_out",
            "identifiers": ["economy_mean_tfp", "med_frontier_tfp", "farm_frontier_tfp", "rd_active_firms"],
            "rules_anchor": "sec-firms-production",
            "rules_label": "Physical Capacity & Direct R&D",
            "sources": [
                src("clean_sfc_v5_3.py", r"def _effective_capital", "_effective_capital()"),
                src("clean_sfc_v5_3.py", r"rd_budget", "Direct R&D Budget"),
            ],
            "findings": [
                "Experiment 6: Over 100 years, crowding out private R&D with gov_spend=1.50 cut economy mean TFP nearly in half (1.508 vs 2.943 in #6 Exp 4 UBI Control).",
                "Sovereign 100-Yr Study: High chronic sovereign yields crowd out corporate bonds and slow century TFP compounding.",
            ],
            "reports": [rep("exp6_longevity_century.html"), rep("sovereign_century_2x2.html"), rep("macro_explorer_v53.html")],
            "chapters": [ch("ch04-first-principles"), ch("ch10-ngdp-gold-hub")],
            "related": ["MedTFP", "FarmTFP", "R&D", "CapEx", "GDP"],
        },
        {
            "id": "MedTFP",
            "abbr": "MedTFP",
            "matches": ["MedTFP"],
            "ci": False,
            "full": "Medicine Frontier Total Factor Productivity",
            "category": "Demographics",
            "short": "The leading-edge technological productivity of the MEDICINE sector—directly powering both the cure rate of age-driven illnesses and medical remission of vice addiction.",
            "plain": "MedTFP measures how advanced medical technology is in the economy. As doctors perform medical R&D and push MedTFP upward from 1.0 toward 2.0–3.0+, medicine becomes dramatically better at curing both aging illnesses and substance addiction, extending human lifespan.",
            "intuition": "Because people in Macro-Sim do not die of 'old age'—only from rising age-related illness—MedTFP is the single strongest lever driving century life expectancy past 85–100+ years.",
            "model_rule": "Powers illness suppression via cure_frac = 1 − exp(−0.85 · med_frontier_tfp^0.85 · coverage) and vice addiction remission via cure_rate = min(0.65, 0.18 · med_frontier_tfp^0.90 · med_access).",
            "formula": "cure_frac = 1 − exp(−0.85 · MedTFP^0.85 · med_coverage)",
            "identifiers": ["med_frontier_tfp", "med_cure_fraction()", "med_coverage_pct"],
            "rules_anchor": "sec-citizens-demographics",
            "rules_label": "Illness-Driven Aging & Medicine",
            "sources": [
                src("clean_sfc_v5_0.py", r"def med_cure_fraction", "med_cure_fraction()"),
                src("clean_sfc_v5_0.py", r"def illness_age_params", "illness_age_params()"),
            ],
            "findings": [
                "Experiment 6: #6 Exp 4 UBI Control hit 2.115 mean MedTFP (Seed 202: 3.05 MedTFP → 101.4-year period life expectancy!), whereas crowded-out #7 stalled at 1.337 MedTFP.",
                "Vice 60-Yr Study: Rising MedTFP organically accelerates addiction remission across decades.",
            ],
            "reports": [rep("exp6_longevity_century.html"), rep("vice_markets_60y.html"), rep("macro_explorer_v53.html")],
            "chapters": [ch("ch04-first-principles"), ch("ch08-vice-markets"), ch("ch10-ngdp-gold-hub")],
            "related": ["LE", "TFP", "FarmTFP", "R&D"],
        },
        {
            "id": "FarmTFP",
            "abbr": "FarmTFP",
            "matches": ["FarmTFP"],
            "ci": False,
            "full": "Agricultural (FOOD) Frontier Total Factor Productivity",
            "category": "Real Economy",
            "short": "The leading-edge technological productivity of the FOOD sector—enabling farms to multiply harvest yields per acre and outrun Malthusian diminishing soil quality.",
            "plain": "As population grows past the initial 1,000 prime valley parcels, new farmland cleared on the frontier has poorer soil quality. FarmTFP measures agricultural breakthroughs (mechanization, agronomy, seeds) that raise output per parcel so growing populations stay fed without famine.",
            "intuition": "FarmTFP is the Green Revolution inside the simulator: without it, Malthusian diminishing soil fertility caps population growth.",
            "model_rule": "Maximum frontier TFP among active FOOD firms; multiplies both farm labor capacity and effective farm capital K_eff = L_soil^0.45 · S^0.22 · M^0.33.",
            "formula": "Y_farm = min(cap_L, cap_K) with K_eff = L_soil^0.45 · S^0.22 · M^0.33 and q_marg(L) = (1000 / L)^0.45",
            "identifiers": ["farm_frontier_tfp_end", "cultivated_land", "marginal_soil_q"],
            "rules_anchor": "sec-firms-production",
            "rules_label": "Farm Capacity, Soil Quality & Grain",
            "sources": [
                src("clean_sfc_v5_3.py", r"def _effective_capital", "_effective_capital()"),
                src("run_longevity_century_experiment.py", r'"farm_frontier_tfp_end": farm_tfp_end', "Exp 6 FarmTFP tracking"),
            ],
            "findings": [
                "Experiment 6: #6 Exp 4 UBI Control (5.503 FarmTFP) and #3 High-Growth (5.116 FarmTFP) achieved 2.7×–2.9× higher agricultural frontier productivity than #7 Nordic-Science Fusion (1.900), sustaining 2,150–3,400+ souls.",
            ],
            "reports": [rep("exp6_longevity_century.html"), rep("macro_explorer_v53.html")],
            "chapters": [ch("ch05-malthus-grain"), ch("ch10-ngdp-gold-hub")],
            "related": ["TFP", "MedTFP", "LE", "CapEx", "R&D"],
        },
        {
            "id": "CPI",
            "abbr": "CPI",
            "matches": ["CPI"],
            "ci": False,
            "full": "Consumer Price Index (Inflation)",
            "category": "Monetary",
            "short": "A basket-weighted index tracking the average dollar cost of household consumer goods (food, energy, textiles, medicine, luxury), used to measure inflation and deflate real metrics.",
            "plain": "CPI measures how expensive everyday living is compared to Year 1 (CPI = 100). Rising CPI means inflation (each dollar buys less); falling CPI means deflation (goods get cheaper, but fixed dollar debts get heavier in real terms).",
            "intuition": "CPI is the yardstick converting 'nominal dollars' into 'real purchasing power'—and the target variable inside the Taylor Rule.",
            "model_rule": "Updated quarterly from market-clearing consumer sector prices (self.price_index, base 100.0) with annualized inflation inflation_ann_pct = 100 · (CPI_t / CPI_{t−4} − 1); feeds expectations, gold-mining real profitability, and real UBI/output deflation.",
            "formula": "CPI_YoY = 100 · (price_index_t / price_index_{t−4} − 1)",
            "identifiers": ["price_index", "inflation_ann_pct", "cpi_inflation_cagr_pct"],
            "rules_anchor": "sec-monetary-regimes",
            "rules_label": "Inflation & Monetary Rules",
            "sources": [
                src("clean_sfc_v5_3.py", r"self\.price_index", "CPI price_index"),
                src("run_policy_grid.py", r"cpi_inflation_cagr_pct", "CPI CAGR calculation"),
            ],
            "findings": [
                "Experiment 3: Raising Fed rate 0.5%→16% cut CPI from 7.08% to 4.36% (IOR Off), but raised CPI by +4.66 pp when unsterilized IOR was On.",
                "Experiment 5: Gold Standard produced 179 deflation quarters (+0.70%/yr CPI vs NGDPLT +3.22%/yr, p = 0.043) and a +24.3 pp Klondike discovery inflation burst.",
            ],
            "reports": [rep("exp3_fed_dominance.html"), rep("exp5_gold_standard.html"), rep("exp4_ngdp_century.html")],
            "chapters": [ch("ch09-exp1-3-ior-fed"), ch("ch10-ngdp-gold-hub")],
            "related": ["NGDP", "Taylor Rule", "CAGR", "YoY", "Option C", "Golden Fetters"],
        },
        {
            "id": "ZLB",
            "abbr": "ZLB",
            "matches": ["ZLB"],
            "ci": False,
            "full": "Zero Lower Bound",
            "category": "Monetary",
            "short": "The 0.0% floor on nominal Central Bank policy interest rates—where conventional rate cuts run out of room and unconventional Open-Market QE must take over.",
            "plain": "Nominal interest rates cannot easily fall below 0% because people can simply hold zero-interest cash or deposits instead of lending at a guaranteed loss. When a recession pushes desired rates to 0%, the economy hits the Zero Lower Bound.",
            "intuition": "Hitting the ZLB is like pressing the gas pedal all the way to the floorboard—if the car is still slowing down, you need a secondary boost (QE / Open Market Purchases).",
            "model_rule": "All monetary rules enforce policy_rate >= 0.0 naturally (with no arbitrary upper cap). Under ngdp_level / ngdp_growth, when policy_rate ≤ 0.25% and nominal spending stays >1% below target, the Fed triggers zero-sum ZLB Open-Market QE purchases.",
            "formula": "policy_rate = max(0.0, target_rate)   |   ZLB QE triggers when policy_rate ≤ 0.25% ∧ gap < −1%",
            "identifiers": ["policy_rate", "_fed_omo_buy_tbills()"],
            "rules_anchor": "sec-monetary-regimes",
            "rules_label": "ZLB & Unconventional QE",
            "sources": [
                src("clean_sfc_v5_3.py", r"# Automatic Monetary Policy Open-Market", "ZLB OMO / QE trigger"),
                src("clean_sfc_v5_0.py", r"def _fed_omo_buy_tbills", "_fed_omo_buy_tbills()"),
            ],
            "findings": [
                "50-seed adversarial stress gates test every mode across extreme 0.5% ZLB-to-16% Volcker rate swings with 0 crashes and $0.00 SFC drift.",
                "Experiment 4: ZLB OMO + level-target expectations allow 4% NGDPLT to escape deflation traps cleanly without permanent base drift.",
            ],
            "reports": [rep("exp4_ngdp_century.html"), rep("exp3_fed_dominance.html")],
            "chapters": [ch("ch09-exp1-3-ior-fed"), ch("ch10-ngdp-gold-hub")],
            "related": ["QE", "OMO", "NGDPLT", "Taylor Rule"],
        },
        {
            "id": "OMO",
            "abbr": "OMO",
            "matches": ["OMOs", "OMO"],
            "ci": False,
            "full": "Open Market Operations",
            "category": "Monetary",
            "short": "Central Bank purchases or sales of sovereign T-bills in exchange for commercial bank reserves—expanding or contracting the monetary base via exact zero-sum SFC asset swaps.",
            "plain": "When the Central Bank wants to inject liquidity into the banking system, it buys Treasury bills from banks or households and pays with newly created reserves. To drain liquidity, it sells T-bills back and absorbs reserves.",
            "intuition": "An OMO is a pure asset swap (swapping government bonds for central bank cash)—no private agent's net worth is conjured out of thin air, keeping double-entry accounting exact.",
            "model_rule": "Executed in Step 8.5 via _fed_omo_buy_tbills() (buying private T-bills first, with a zero-debt Friedman monetary-dividend fallback if private T-bills are exhausted) and _fed_omo_sell_tbills() to unwind excess reserves under NGDPLT, Friedman k%, or Gold Standard cover defense.",
            "formula": "OMO Buy: Fed.tbills += Δ, Bank.tbills −= Δ, Bank.reserves += Δ, Fed.reserve_liab −= Δ   (NetSum = 0)",
            "identifiers": ["_fed_omo_buy_tbills()", "fed_omo_cents", "base_money_k"],
            "rules_anchor": "sec-monetary-regimes",
            "rules_label": "Step 8.5 Monetary Policy OMOs",
            "sources": [
                src("clean_sfc_v5_0.py", r"def _fed_omo_buy_tbills", "_fed_omo_buy_tbills()"),
                src("clean_sfc_v5_3.py", r"# Automatic Monetary Policy Open-Market", "Step 8.5 OMO Execution"),
            ],
            "findings": [
                "Experiment 4: Exact zero-sum OMOs power both ZLB QE under NGDPLT and steady base-money expansion under the Friedman k% rule with $0.00 SFC drift.",
                "Experiment 5: Under the Gold Standard, breaching statutory cover triggers contractionary OMO T-bill sales and discount-window recalls.",
            ],
            "reports": [rep("exp4_ngdp_century.html"), rep("exp5_gold_standard.html")],
            "chapters": [ch("ch10-ngdp-gold-hub")],
            "related": ["QE", "ZLB", "Friedman k%", "NGDPLT", "SFC"],
        },
        {
            "id": "QE",
            "abbr": "QE",
            "matches": ["QE"],
            "ci": False,
            "full": "Quantitative Easing",
            "category": "Monetary",
            "short": "Large-scale Central Bank Open-Market asset purchases conducted at the Zero Lower Bound (0% interest rates) to inject bank reserves and restore nominal demand.",
            "plain": "When interest rates hit 0% (the ZLB) and the economy is still depressed, the Central Bank uses QE—buying government bonds in exchange for bank reserves (or issuing a zero-debt monetary dividend when bonds are scarce) to keep credit and spending flowing.",
            "intuition": "QE is monetary policy's backup engine once interest-rate cuts hit zero, automatically unwinding again once the economy recovers above target.",
            "model_rule": "Under ngdp_level (when e_lvl < −1%) or ngdp_growth (when e_gr < −1%) at policy_rate ≤ 0.25%, the Fed buys private T-bills via _fed_omo_buy_tbills(allow_helicopter_fallback=True) and sells them back once e_lvl > +1%.",
            "formula": "QE_target = proportional to NGDP shortfall when policy_rate ≤ 0.25%",
            "identifiers": ["_fed_omo_buy_tbills()", "fed_omo_cents"],
            "rules_anchor": "sec-monetary-regimes",
            "rules_label": "ZLB QE & Automatic Unwind",
            "sources": [
                src("clean_sfc_v5_3.py", r"# Automatic Monetary Policy Open-Market", "ZLB QE Trigger"),
                src("clean_sfc_v5_0.py", r"def _fed_omo_buy_tbills", "_fed_omo_buy_tbills()"),
            ],
            "findings": [
                "Experiment 4: Automatic ZLB QE + unwind under NGDPLT prevents prolonged deflationary slumps without creating permanent balance-sheet bloat.",
            ],
            "reports": [rep("exp4_ngdp_century.html")],
            "chapters": [ch("ch10-ngdp-gold-hub")],
            "related": ["OMO", "ZLB", "NGDPLT", "Option C"],
        },
        {
            "id": "UBI",
            "abbr": "UBI",
            "matches": ["UBI"],
            "ci": False,
            "full": "Universal Basic Income (Zero-Debt UBI Dividend)",
            "category": "Fiscal",
            "short": "A tax-free equal cash dividend paid automatically to every living adult citizen whenever Treasury has $0 public debt and excess cash above its lean working buffer.",
            "plain": "In high-tax economies, if the government simply hoards budget surpluses forever, it drains cash out of the private sector like a vacuum cleaner. Instead, once Treasury pays off 100% of public debt, every extra surplus dollar is returned evenly to all living adults as a Zero-Debt UBI.",
            "intuition": "Think of Alaska's Permanent Fund dividend funded strictly by genuine budget surpluses—never by borrowing or printing money.",
            "model_rule": "After Step 6 taxes and transfers, Treasury first retires all outstanding T-bills. Once tbill_liab == 0 and tsa_fed > 0.85 × non_interest_outlays, the excess cash is divided evenly across all living adult citizens via zero-sum bank-reserve transfers.",
            "formula": "If T-bills == $0 and TSA > 0.85 · Outlays:  UBI_adult = (TSA − 0.85 · Outlays) / N_adults",
            "identifiers": ["ubi_per_adult_usd", "ubi_k", "real_ubi_per_adult_avg"],
            "rules_anchor": "sec-fiscal-tax-ubi",
            "rules_label": "Surplus Debt Retirement & Zero-Debt UBI",
            "sources": [
                src("clean_sfc_v5_3.py", r"# Zero-Debt UBI Surplus Distribution", "Zero-Debt UBI Distribution"),
                src("clean_sfc_v5_3.py", r"ubi_per_adult_usd", "UBI Telemetry"),
            ],
            "findings": [
                "Vice 60-Yr Study: Zero-Debt UBI at Tax 55% slashes distressed hazardous vice-service supply by 78%–80% while lowering wealth inequality.",
                "Experiment 6: #6 Exp 4 UBI Control ($53.8 real UBI/adult, Tax 55%, gov_spend=1.00) delivered the century's lowest Gini (0.3497) and highest longevity (87.7y LE); diverting that surplus into gov_spend=1.50 cut UBI 6× ($8.9) and lowered century TFP & population.",
            ],
            "reports": [rep("exp6_longevity_century.html"), rep("vice_markets_60y.html"), rep("fiscal_v55_explorer.html"), rep("exp2_v56_tax_rrr.html")],
            "chapters": [ch("ch07-fiscal-ubi-optionc"), ch("ch08-vice-markets"), ch("ch10-ngdp-gold-hub")],
            "related": ["TSA", "Gini", "Spending Coupling", "B2G"],
        },
        {
            "id": "TSA",
            "abbr": "TSA",
            "matches": ["TSA"],
            "ci": False,
            "full": "Treasury Single Account (tsa_fed)",
            "category": "Fiscal",
            "short": "The government's checking account held at the Central Bank—receiving all tax revenues and bond auction proceeds, and paying all public payroll, B2G procurement, transfers, and debt service.",
            "plain": "Just as citizens hold checking deposits at commercial banks, the Treasury holds its cash in the Treasury Single Account (TSA) at the Central Bank. Under a hard budget constraint (No Fed Backstop), Treasury can only spend what it actually has in its TSA.",
            "intuition": "TSA is the government's real-time checkbook: taxes and T-bill sales refill it; teachers, police, pensions, T-bill coupons, UBI, and sterilized IOR draw from it.",
            "model_rule": "Bilateral SFC pair ('Treasury', 'tsa_fed') ↔ ('Fed', 'tsa_liab'), starting at exactly $0 at t=0. When fed_backstop=False, mandatory outlays pro-rate to available TSA if private T-bill auctions fall short; when sterilize_ior=True, IOR is paid strictly out of TSA.",
            "formula": "Ledger('Treasury', 'tsa_fed') + Ledger('Fed', 'tsa_liab') == 0   (exact penny identity)",
            "identifiers": ["tsa_fed", "tsa_liab", "sterilize_ior"],
            "rules_anchor": "sec-sovereign-bonds",
            "rules_label": "Treasury TSA & Hard Budget Constraint",
            "sources": [
                src("clean_sfc_v5_3.py", r"tsa_fed", "TSA Ledger Usage"),
                src("clean_sfc_v5_0.py", r"def _auction_treasury_to_private", "Primary T-Bill Auction"),
            ],
            "findings": [
                "Experiment 4: Routing IOR through Treasury TSA (sterilize_ior=True) guarantees zero net base-money creation, eliminating Neo-Fisherian inflation completely.",
                "v5.5 Fiscal Study: Separating TSA cash solvency from Fed monetization cleanly distinguishes sovereign restructuring (No Backstop) from Option C inflation.",
            ],
            "reports": [rep("fiscal_v55_explorer.html"), rep("exp4_ngdp_century.html"), rep("sovereign_century_2x2.html")],
            "chapters": [ch("ch07-fiscal-ubi-optionc"), ch("ch10-ngdp-gold-hub")],
            "related": ["SFC", "IOR", "UBI", "SovD", "Option C", "B2G"],
        },
        {
            "id": "FDIC",
            "abbr": "FDIC",
            "matches": ["FDIC"],
            "ci": False,
            "full": "Federal Deposit Insurance Corporation (4-Tier Resolution)",
            "category": "Banking",
            "short": "The industry-funded bank failure resolution agency protecting household deposits up to $12,000 while imposing costly shareholder wipeouts, uninsured bail-ins, and assessment surcharges.",
            "plain": "When a commercial bank goes insolvent (CAR < 3%), the FDIC takes it into 8-quarter receivership so payments don't freeze, but resolution is genuinely costly: shareholders are wiped out, large uninsured depositors take haircuts above $12,000, the industry FDIC fund pays next, and any Treasury bridge loan must be repaid via higher bank fees.",
            "intuition": "No magic free bailouts: every dollar used to recapitalize a failed bank comes from real agents on the double-entry ledger.",
            "model_rule": "Triggered when CAR < 3.0% in _resolve_bank_if_failed(): (1) equity wipeout + insider equity_shares clawback (≤20% of gap), (2) uninsured depositor bail-in (≤18% above $12k cap), (3) FDIC insurance fund drawdown, (4) Treasury bridge credit (fdic_deficit_cents) freezing bank dividends until repaid.",
            "formula": "RecapGap = max($25k, 8.5% · RWA) − BankEquity   →   Tier1(Shareholders) → Tier2(Uninsured) → Tier3(FDIC Fund) → Tier4(Bridge)",
            "identifiers": ["_resolve_bank_if_failed()", "FDIC_INSURANCE_CAP_CENTS", "fdic_fund_k", "fdic_deficit_k"],
            "rules_anchor": "sec-banks-ior-fdic",
            "rules_label": "4-Tier Costly FDIC Resolution",
            "sources": [
                src("clean_sfc_v5_3.py", r"def _resolve_bank_if_failed", "_resolve_bank_if_failed()"),
            ],
            "findings": [
                "v5.4 Grid: Raising unremunerated RRR 0%→50% increased FDIC bailouts 11×.",
                "Experiment 1: Turning IOR On dropped bank failures to 0.00 at 10% RRR and eliminated chronic FDIC deficits.",
            ],
            "reports": [rep("policy_grid_tax_rrr.html"), rep("exp1_ior_rrr.html"), rep("exp3_fed_dominance.html")],
            "chapters": [ch("ch03-explorer-banks"), ch("ch09-exp1-3-ior-fed")],
            "related": ["CAR", "SVB", "IOR", "RRR", "SFC"],
        },
        {
            "id": "LE",
            "abbr": "LE",
            "matches": ["LE"],
            "ci": False,
            "full": "Period Life Expectancy (18 + e18)",
            "category": "Demographics",
            "short": "Actuarial expected total lifespan (in years) implied by current age-specific illness and malnutrition mortality hazards, computed via an exact Markov survival life table from age 18.",
            "plain": "Period Life Expectancy asks: 'If a newly minted 18-year-old lived their entire life under this quarter's medical technology, health care coverage, and food availability, how old would they live on average?'",
            "intuition": "Unlike raw average death age (which lags decades behind breakthroughs), Period LE responds immediately to medical TFP gains and drops sharply during famines.",
            "model_rule": "Computed in compute_period_life_expectancy_yrs() by integrating exact quarterly survival probabilities across age brackets using illness_age_params() and current med_frontier_tfp / nutrition hazards—with zero hardcoded age-death cap.",
            "formula": "LE = 18 + e_18 = 18 + (1/4) · Σ_{a=72..480} S(a),   S(a+1) = S(a) · exp(−h_q(a))",
            "identifiers": ["period_life_exp_yrs", "le_end_yrs", "le_last5y_avg_yrs", "compute_period_life_expectancy_yrs()"],
            "rules_anchor": "sec-citizens-demographics",
            "rules_label": "Illness-Driven Aging & Mortality",
            "sources": [
                src("explorer_v53.py", r"def compute_period_life_expectancy_yrs", "compute_period_life_expectancy_yrs()"),
                src("clean_sfc_v5_0.py", r"def illness_age_params", "illness_age_params()"),
            ],
            "findings": [
                "Grain & Malthus Upgrade: Adding 50/50 grain storage, pantries, and merchant arbitrage cut famine LE dips (<70y) by 68%–77%.",
                "Experiment 6: #6 Exp 4 UBI Control averaged 87.7y LE at Year 100 and reached 101.4y in Seed 202 (MedTFP 3.05).",
            ],
            "reports": [rep("exp6_longevity_century.html"), rep("macro_explorer_v53.html"), rep("vice_markets_60y.html")],
            "chapters": [ch("ch04-first-principles"), ch("ch05-malthus-grain"), ch("ch10-ngdp-gold-hub")],
            "related": ["MedTFP", "FarmTFP", "CoRes", "UBI"],
        },
        {
            "id": "Gini",
            "abbr": "Gini",
            "matches": ["Gini"],
            "ci": False,
            "full": "Wealth Gini Coefficient",
            "category": "Metrics",
            "short": "Standard 0-to-1 measure of household net-worth inequality, where 0.00 means every adult holds identical net worth and 1.00 means one person holds 100% of wealth.",
            "plain": "The Gini coefficient summarizes the entire wealth ladder in one number. Values around 0.35–0.45 indicate a relatively broad middle class; values climbing above 0.65–0.80 signal heavy wealth concentration among top owners.",
            "intuition": "Watch Gini alongside multi-heir inheritance, broad equity ownership, progressive taxes, and Zero-Debt UBI.",
            "model_rule": "Computed across all living adult citizens' comprehensive net worth (deposits + T-bills + corporate bonds + housing + land + gold coins + equity shares minus loans/mortgages) in compute_gini().",
            "formula": "Gini = Σ_i Σ_j |w_i − w_j| / (2 · N · Σ_i w_i) ∈ [0, 1]",
            "identifiers": ["wealth_gini", "networth_gini", "top1_wealth_share_pct", "compute_gini()"],
            "rules_anchor": "sec-citizens-demographics",
            "rules_label": "Multi-Heir Estates & Broad Equity",
            "sources": [
                src("explorer_v53.py", r"def compute_gini", "compute_gini()"),
                src("clean_sfc_v5_0.py", r"def _settle_estate_sfc", "_settle_estate_sfc()"),
            ],
            "findings": [
                "First-Principles Overhaul (Ch. 4): Multi-heir estate splitting and broad equity_shares ended runaway landlord-caste concentration.",
                "Experiment 6: #6 Exp 4 UBI Control achieved the century's lowest wealth inequality (Gini = 0.3497) while leading TFP and longevity.",
            ],
            "reports": [rep("exp6_longevity_century.html"), rep("exp2_v56_tax_rrr.html"), rep("fiscal_v55_explorer.html")],
            "chapters": [ch("ch04-first-principles"), ch("ch07-fiscal-ubi-optionc")],
            "related": ["UBI", "MPC", "CoRes", "LE"],
        },
        {
            "id": "CoRes",
            "abbr": "CoRes",
            "matches": ["CoRes"],
            "ci": False,
            "full": "Parental Co-Residence Share",
            "category": "Demographics",
            "short": "The percentage of adults (specifically young adults ages 18–26) living rent-free in a parent's owned home while saving for rent or a 20% down payment.",
            "plain": "When home prices or rents jump relative to entry-level wages, young adults can't immediately afford a 20%-down mortgage or standalone apartment—so more stay with their parents until they build savings.",
            "intuition": "CoRes is a real-time housing-affordability thermometer: high CoRes signals tight starter-home supply or high mortgage barriers.",
            "model_rule": "Young non-owners (18–26) climb a 3-stage housing ladder: (1) parental co-residence (living_with_parent_id), (2) renting from landlords, or (3) buying an indivisible ≥1.0-unit starter home once passing 20%-down, 40%-DTI, and Rent-vs.-Buy user-cost checks.",
            "formula": "CoRes% = 100 · count(c.living_with_parent_id is not None) / N_adults",
            "identifiers": ["living_with_parent_id", "co_residing_young_adults", "cores_end_pct"],
            "rules_anchor": "sec-citizens-consumption",
            "rules_label": "3-Stage Housing Ladder",
            "sources": [
                src("clean_sfc_v5_3.py", r"living_with_parent_id", "Parental Co-Residence"),
                src("clean_sfc_v5_3.py", r"def _buy_whole_resale_listing", "_buy_whole_resale_listing()"),
            ],
            "findings": [
                "Experiment 6 tracks CoRes across 100 years alongside fertility and homeownership: faster credit & housing expansion (#3 High-Growth) eases household formation bottlenecks.",
            ],
            "reports": [rep("exp6_longevity_century.html"), rep("macro_explorer_v53.html")],
            "chapters": [ch("ch02-repo-upgrades")],
            "related": ["DOM", "REO", "LE", "Gini"],
        },
        {
            "id": "BSh",
            "abbr": "BSh",
            "matches": ["BSh"],
            "ci": False,
            "full": "Corporate Bond Share of Firm Debt",
            "category": "Banking",
            "short": "The percentage of total business debt funded directly by households via the corporate bond market rather than through commercial bank loans.",
            "plain": "Firms can finance factories and tractors either by borrowing from commercial banks or by issuing corporate bonds directly to saving households. BSh measures how much corporate credit has 'disintermediated' out of the banking system into direct bond markets.",
            "intuition": "When statutory reserve requirements (RRR) rise toward narrow banking (80%–100%), bank loans shrink and BSh rises naturally as households lend straight to firms.",
            "model_rule": "Computed from the 10th bilateral SFC pair (corp_bonds / corp_bond_liab) vs. firm bank loans (loan_liab): primary and secondary bond clearing uses two-pointer matching and net-worth-rising household default aversion.",
            "formula": "BSh% = 100 · CorpBonds / max($1, FirmBankLoans + CorpBonds)",
            "identifiers": ["bond_share_of_firm_debt_end_pct", "corp_bonds_k", "corp_bond_yield_pct"],
            "rules_anchor": "sec-corp-bonds-land",
            "rules_label": "Corporate Bond Market (10th SFC Pair)",
            "sources": [
                src("clean_sfc_v5_0.py", r"def _match_two_pointer_corp_bonds", "_match_two_pointer_corp_bonds()"),
                src("clean_sfc_v5_0.py", r"def _household_default_aversion", "_household_default_aversion()"),
            ],
            "findings": [
                "Experiment 1: At 80% near-narrow banking + IOR On, BSh surged to 51.5%—proving household corporate bonds smoothly absorb credit disintermediation with lower bank failure risk.",
                "Moderate-wealth households supply ~75%–90% of corporate bond credit due to net-worth-rising default aversion.",
            ],
            "reports": [rep("exp1_ior_rrr.html"), rep("exp2_v56_tax_rrr.html"), rep("policy_grid_tax_rrr.html")],
            "chapters": [ch("ch04-first-principles"), ch("ch09-exp1-3-ior-fed")],
            "related": ["RRR", "IOR", "SFC", "CapEx"],
        },
        {
            "id": "DS/Tx",
            "abbr": "DS/Tx",
            "matches": ["DS/Tx"],
            "ci": False,
            "full": "Sovereign Debt Service / Tax Revenue Ratio",
            "category": "Fiscal",
            "short": "Quarterly government T-bill interest payments divided by total tax revenue—the sharpest early warning gauge of a sovereign debt spiral or fiscal dominance.",
            "plain": "Debt-to-GDP alone doesn't tell you whether a government can pay its bills—interest rates matter too. DS/Tx asks: what slice of every tax dollar collected is immediately consumed just paying interest on existing government debt?",
            "intuition": "At 5% DS/Tx, interest is a minor line item; past 40%–100%+ DS/Tx, bond vigilantes demand ever-higher yields and the Treasury approaches default or monetization.",
            "model_rule": "Measured across experiments as 100 × (quarterly Treasury T-bill coupon interest) / (quarterly tax revenue collected).",
            "formula": "DS/Tx% = 100 · TBillInterest_q / max($0.01, TaxRevenue_q)",
            "identifiers": ["debt_service_to_tax_avg_pct", "debt_service_to_tax_end_pct", "tbills_total_k"],
            "rules_anchor": "sec-sovereign-bonds",
            "rules_label": "Sovereign Yields & Debt Sustainability",
            "sources": [
                src("run_sovereign_century.py", r"debt_service_to_tax_end_pct =", "DS/Tx Calculation"),
                src("run_ngdp_century_experiment.py", r'"debt_service_to_tax_avg_pct"', "Exp 4 DS/Tx Metric"),
            ],
            "findings": [
                "Sovereign 100-Yr Study: Low-tax chronic deficits under market-clearing auctions push sovereign yields above 20%–25%, driving DS/Tx into fiscal stress.",
                "Experiment 4: Under Fed Backstop (Option C), spiking DS/Tx forces monetization and breaks NGDPLT (Sargent–Wallace unpleasant monetarist arithmetic).",
            ],
            "reports": [rep("sovereign_century_2x2.html"), rep("fiscal_v55_explorer.html"), rep("exp4_ngdp_century.html")],
            "chapters": [ch("ch06-policy-grid-sovereign"), ch("ch07-fiscal-ubi-optionc")],
            "related": ["SovD", "Option C", "TSA", "GDP"],
        },
        {
            "id": "HANK",
            "abbr": "HANK",
            "matches": ["HANK"],
            "ci": False,
            "full": "Heterogeneous-Agent New Keynesian (Forward Guidance)",
            "category": "Monetary",
            "short": "Macroeconomic framework where rich vs. liquidity-constrained households respond differently to interest rates, fiscal transfers, and pre-announced future policy shifts.",
            "plain": "In real economies, a paycheck-to-paycheck renter spends almost every extra dollar immediately, while a wealthy saver rebalances bonds and times home purchases around announced future rate hikes. HANK models capture these rich distributional transmission channels.",
            "intuition": "Announcing a rate hike one quarter ahead makes aspiring homebuyers rush to lock in mortgages today (rate-lock urgency) while savers shift into higher-yield T-bills.",
            "model_rule": "Citizens observe pre-announced next-quarter policy via announce_next_policy() / set_forward_guidance(), feeding directly into Rent-vs.-Buy mortgage rate-lock urgency, Stone–Geary intertemporal savings, and portfolio allocation across heterogeneous wealth tiers.",
            "formula": "Forward rate gap Δr_fwd = E[r_{t+1}] − r_t shifts homebuying urgency & savings relative price rp_save",
            "identifiers": ["announce_next_policy()", "exp_next_rate", "set_forward_guidance()"],
            "rules_anchor": "sec-citizens-consumption",
            "rules_label": "HANK Forward Guidance & Savings",
            "sources": [
                src("clean_sfc_v5_0.py", r"def announce_next_policy", "announce_next_policy()"),
                src("clean_sfc_v5_0.py", r"def _household_portfolio_shares", "_household_portfolio_shares()"),
            ],
            "findings": [
                "Experiment 4: Regime-aware forward expectations make NGDPLT dramatically more credible—agents anticipate counter-cyclical policy before inflation or deflation snowballs.",
            ],
            "reports": [rep("exp4_ngdp_century.html"), rep("fiscal_v55_explorer.html")],
            "chapters": [ch("ch01-origin"), ch("ch07-fiscal-ubi-optionc")],
            "related": ["AB-SFC", "MPC", "NGDPLT", "CPI"],
        },
        {
            "id": "DOM",
            "abbr": "DOM",
            "matches": ["DOM"],
            "ci": False,
            "full": "Days / Quarters on Market (Housing Order Book)",
            "category": "Real Economy",
            "short": "How long an individual unsold whole-home listing has sat on the housing order book—driving progressive seller ask-price markdowns with zero artificial price floors.",
            "plain": "Just like real estate listings on Zillow, a house that sits unsold quarter after quarter has to cut its asking price until an actual buyer clears the order book. Cash-distressed sellers mark down faster than patient empty-nesters.",
            "intuition": "Rising average DOM signals a frozen or cooling housing market before headline transaction prices fully adjust.",
            "model_rule": "Every listed whole home (inherited, empty-nester downsize, or BTL fire-sale) tracks persistent dom_qtrs and cuts its reservation ask price by −3.2%/qtr (−5.5% to −6.5%/qtr when distressed) with no hardcoded floor; cleared sales set VWAP house_price.",
            "formula": "ask_{t+1} = ask_t · (1 − δ_markdown),   δ = 3.2%/qtr (5.5%–6.5%/qtr distressed)",
            "identifiers": ["dom_qtrs", "avg_listing_dom_qtrs", "unsold_home_listings"],
            "rules_anchor": "sec-citizens-consumption",
            "rules_label": "Order-Book Whole-Home Resales",
            "sources": [
                src("clean_sfc_v5_3.py", r"dom_qtrs", "DOM Markdowns"),
                src("clean_sfc_v5_3.py", r"def _buy_whole_resale_listing", "_buy_whole_resale_listing()"),
            ],
            "findings": [
                "Removing hardcoded house-price floors and using DOM-driven order books allowed genuine rate-hike housing corrections and BTL deleveraging waves.",
            ],
            "reports": [rep("macro_explorer_v53.html"), rep("exp5_gold_standard.html")],
            "chapters": [ch("ch02-repo-upgrades"), ch("ch03-explorer-banks")],
            "related": ["REO", "CoRes", "CAR"],
        },
        {
            "id": "REO",
            "abbr": "REO",
            "matches": ["REO"],
            "ci": False,
            "full": "Real Estate Owned (Foreclosed Bank Collateral)",
            "category": "Banking",
            "short": "Foreclosed homes seized by commercial banks after borrower mortgage defaults—liquidated into the housing market to recover unpaid mortgage principal.",
            "plain": "When a homeowner or leveraged landlord cannot pay their mortgage, the bank forecloses on the property. The home becomes 'Real Estate Owned' (REO) collateral that the bank sells off to recoup part of its loss, writing off any remaining shortfall directly against bank equity.",
            "intuition": "During deflation or severe rate spikes, waves of REO foreclosures simultaneously depress home prices and eat into bank CAR.",
            "model_rule": "In Step 6 mortgage servicing, insolvent borrowers default, transferring housing collateral into bank REO recovery at market clearing values while posting exact zero-sum mortgage write-offs against bank_equity.",
            "formula": "BankLoss = max(0, MortgageLiab − REO_Recovery)   →   deducted directly from BankEquity",
            "identifiers": ["foreclosures", "btl_foreclosures", "reo_recovery"],
            "rules_anchor": "sec-citizens-consumption",
            "rules_label": "Mortgage Defaults & REO Recovery",
            "sources": [
                src("clean_sfc_v5_3.py", r"reo_", "REO Foreclosure Recovery"),
                src("clean_sfc_v5_3.py", r"def _resolve_bank_if_failed", "Bank Equity Solvency"),
            ],
            "findings": [
                "Experiment 5 (Gold Standard): Secular deflation triggered a 5.7× Fisher debt-deflation foreclosure surge in deflation quarters (976 vs 393 under NGDPLT, p = 0.041).",
            ],
            "reports": [rep("exp5_gold_standard.html"), rep("macro_explorer_v53.html")],
            "chapters": [ch("ch02-repo-upgrades"), ch("ch10-ngdp-gold-hub")],
            "related": ["DOM", "CAR", "FDIC", "Golden Fetters"],
        },
        {
            "id": "CapEx",
            "abbr": "CapEx",
            "matches": ["CapEx"],
            "ci": False,
            "full": "Capital Expenditure",
            "category": "Real Economy",
            "short": "Business spending to purchase physical structures (factories, barns) and machinery (tractors, equipment) that expand productive capacity.",
            "plain": "CapEx is real investment in physical tools and buildings. Unlike payroll or raw materials consumed immediately, CapEx adds durable capital that produces output over many future quarters while gradually depreciating.",
            "intuition": "High ROI and affordable credit spur CapEx booms; idle capital produces $0 output while still depreciating, naturally generating realistic boom-and-bust investment cycles.",
            "model_rule": "Firms set desired structures and machinery in cost-minimizing proportions from profitable order gaps with zero hardcoded CapEx speed cap—bounded organically by cash, bank loans, corporate bonds, and physical CONSTRUCTION/MACHINERY inventory.",
            "formula": "K_eff = S^0.40 · M^0.60 (non-farm)   |   Depreciates 4.0%/qtr (machinery), 1.25%/qtr (structures)",
            "identifiers": ["capex_rd_k", "real_capex_rd_per_adult_avg", "_effective_capital()"],
            "rules_anchor": "sec-firms-production",
            "rules_label": "Uncapped Physical CapEx",
            "sources": [
                src("clean_sfc_v5_3.py", r"# 5\. Physical-Capacity Production", "Physical Capacity & CapEx"),
                src("clean_sfc_v5_3.py", r"def _effective_capital", "_effective_capital()"),
            ],
            "findings": [
                "First-Principles Overhaul (Ch. 4): Replacing Cobb–Douglas with physical-capacity CapEx eliminated artificial 31% machinery ROI and drove realistic capital deepening.",
            ],
            "reports": [rep("macro_explorer_v53.html"), rep("policy_grid_tax_rrr.html")],
            "chapters": [ch("ch04-first-principles")],
            "related": ["TFP", "R&D", "BSh", "FarmTFP"],
        },
        {
            "id": "R&D",
            "abbr": "R&D",
            "matches": ["R&D"],
            "ci": False,
            "full": "Research & Development",
            "category": "Real Economy",
            "short": "Firm investment paid 100% directly to doctors (MEDICAL) and engineers (ENG) to push out technological TFP frontiers and diffuse innovations.",
            "plain": "Profitable firms allocate a share of revenues to R&D—paying doctors to discover better medical treatments (MedTFP) and engineers to invent better tractors, energy, and machines (FarmTFP & Mean TFP).",
            "intuition": "Because R&D competes for the same skilled labor and financing pool as public payroll and sovereign borrowing, policies that crowd out private investment slow down century-long technological progress.",
            "model_rule": "MEDICINE firms pay 100% of rd_budget directly to MEDICAL specialists; the other 8 sectors pay 100% directly to ENG specialists. Frontier gains follow Jones (1995) difficulty scaling with Cohen–Levinthal absorptive diffusion.",
            "formula": "ΔTFP_frontier ∝ (R&D_effort)^λ / (TFP_frontier)^φ   (Jones 1995 + Cohen–Levinthal diffusion)",
            "identifiers": ["rd_budget", "rd_active_firms", "economy_mean_tfp", "med_frontier_tfp"],
            "rules_anchor": "sec-firms-production",
            "rules_label": "100% Direct Doctor & Engineer R&D",
            "sources": [
                src("clean_sfc_v5_3.py", r"rd_budget", "Direct R&D Allocation"),
            ],
            "findings": [
                "Experiment 6: Over-scaling gov_spend to 1.45–1.65 forced NGDP targeting to hold interest rates +2.3 to +4.4 pp higher and crowded out private R&D, stalling Mean TFP at 1.508 vs 2.943 in #6 Exp 4 UBI Control.",
            ],
            "reports": [rep("exp6_longevity_century.html"), rep("sovereign_century_2x2.html")],
            "chapters": [ch("ch04-first-principles"), ch("ch10-ngdp-gold-hub")],
            "related": ["TFP", "MedTFP", "FarmTFP", "CapEx"],
        },
        {
            "id": "LogRMS",
            "abbr": "LogRMS",
            "matches": ["LogRMS"],
            "ci": False,
            "full": "Log Root-Mean-Square Path Error",
            "category": "Metrics",
            "short": "Percentage root-mean-square deviation of log actual NGDP (or base money) from its deterministic target trajectory across an entire 100-year simulation—penalizing cumulative base drift.",
            "plain": "If a Central Bank promises 4% nominal growth per year over a century, LogRMS measures how tightly actual dollar GDP actually hugged that target line across all 400 quarters. Smaller is strictly better.",
            "intuition": "Using logs treats +50% overshoot and −33% undershoot symmetrically, exposing 'bygones-be-bygones' base drift that single-year YoY averages hide.",
            "model_rule": "Computed over all post-Year-1 quarters (q = 5..400) in Experiment 4 and Experiment 6 from quarterly log gaps e_lvl = ln(NGDP_t / NGDP*_t).",
            "formula": "LogRMS% = 100 · sqrt( (1/T) · Σ_t [ ln(Y_t / Y*_t) ]² )",
            "identifiers": ["ngdp_log_gap_rms_pct", "base_money_log_gap_rms_pct"],
            "rules_anchor": "sec-monetary-regimes",
            "rules_label": "Nominal Anchor Performance Metric",
            "sources": [
                src("run_ngdp_century_experiment.py", r"ngdp_log_gap_rms =", "LogRMS Formula"),
            ],
            "findings": [
                "Experiment 4: 4% NGDPLT achieved 28.7% century LogRMS, crushing NGDP Growth (114.8%, −86.1 pp), Fixed Rate (114.5%, −85.8 pp), Taylor Rule, and Friedman Base Growth.",
            ],
            "reports": [rep("exp4_ngdp_century.html"), rep("exp6_longevity_century.html")],
            "chapters": [ch("ch10-ngdp-gold-hub")],
            "related": ["NGDPLT", "NGDPRT", "NGDP", "CAGR", "YoY"],
        },
        {
            "id": "CAGR",
            "abbr": "CAGR",
            "matches": ["CAGR"],
            "ci": False,
            "full": "Compound Annual Growth Rate",
            "category": "Metrics",
            "short": "The smoothed constant annual percentage growth rate connecting a starting value to an ending value over a multi-year or 100-year horizon.",
            "plain": "Instead of averaging bumpy quarter-to-quarter swings, CAGR tells you the exact steady yearly rate (like +3.2%/yr inflation or +4.0%/yr NGDP) that would take the economy from Year 1 to Year 100.",
            "intuition": "A 2% difference in CAGR looks tiny in one year, but over a 100-year century run it compounds into a 7.2× difference in nominal scale!",
            "model_rule": "Computed across 40-year, 60-year, and 100-year experiment horizons for CPI inflation, NGDP, real output, and base money.",
            "formula": "CAGR% = 100 · ( (X_end / X_start)^(1 / Years) − 1 )",
            "identifiers": ["cpi_inflation_cagr_pct", "ngdp_cagr_pct"],
            "rules_anchor": "sec-monetary-regimes",
            "rules_label": "Long-Run Growth & Inflation",
            "sources": [
                src("run_policy_grid.py", r"cpi_inflation_cagr_pct", "CPI CAGR"),
                src("run_ngdp_century_experiment.py", r"ngdp_cagr_pct", "NGDP CAGR"),
            ],
            "findings": [
                "Experiment 5: Gold Standard averaged +0.70%/yr century CPI CAGR vs. +3.22%/yr under 4% NGDPLT (p = 0.043).",
            ],
            "reports": [rep("exp4_ngdp_century.html"), rep("exp5_gold_standard.html"), rep("policy_grid_tax_rrr.html")],
            "chapters": [ch("ch10-ngdp-gold-hub")],
            "related": ["YoY", "CPI", "NGDP", "LogRMS"],
        },
        {
            "id": "YoY",
            "abbr": "YoY",
            "matches": ["YoY"],
            "ci": False,
            "full": "Year-over-Year (4-Quarter Change)",
            "category": "Metrics",
            "short": "Percentage change in a macro metric compared to the exact same quarter one year (4 quarters) earlier—eliminating single-quarter noise.",
            "plain": "Because the simulator steps in quarters, comparing Quarter 40 to Quarter 36 gives the clean trailing 12-month ('Year-over-Year') rate of inflation or nominal GDP growth.",
            "intuition": "Central banks look at YoY CPI and YoY NGDP growth so one noisy harvest quarter doesn't trigger whipsaw policy moves.",
            "model_rule": "Used directly as the inflation input to the Taylor Rule (inflation_ann_pct) and the growth-gap input to NGDP Level / Growth Targeting (ngdp_yoy_pct).",
            "formula": "YoY% = 100 · (X_t / X_{t−4} − 1)",
            "identifiers": ["ngdp_yoy_pct", "inflation_ann_pct"],
            "rules_anchor": "sec-monetary-regimes",
            "rules_label": "Quarterly Monetary Feedback",
            "sources": [
                src("clean_sfc_v5_3.py", r"ngdp_yoy_pct", "ngdp_yoy_pct"),
            ],
            "findings": [
                "Experiment 4: Targeting YoY growth alone (NGDPRT) allows cumulative level drift, whereas pairing YoY feedback with a level anchor (NGDPLT) keeps century tracking tight.",
            ],
            "reports": [rep("exp4_ngdp_century.html"), rep("exp5_gold_standard.html")],
            "chapters": [ch("ch10-ngdp-gold-hub")],
            "related": ["CAGR", "CPI", "NGDPRT", "Taylor Rule"],
        },
        {
            "id": "MPC",
            "abbr": "MPC",
            "matches": ["MPC"],
            "ci": False,
            "full": "Marginal Propensity to Consume",
            "category": "Real Economy",
            "short": "The fraction of an additional dollar of income or liquid cash that a household spends on goods and services rather than saving—tapering smoothly as net worth rises.",
            "plain": "Low- and middle-wealth households spend most of an extra dollar on food, clothes, medicine, and services (high MPC), while ultra-wealthy households save most of an extra dollar in financial assets or real estate (low goods MPC).",
            "intuition": "Wealth-tapering MPC is why transferring cash broadly (UBI or Option C flight by moderate-wealth households) moves consumer goods demand far more than windfalls to the top 1%.",
            "model_rule": "In Step 7 Stone–Geary / CES supernumerary allocation (σ = 1.55), spendable cash propensity tapers smoothly with household net worth while savings weight rises with best_real_return and falls under Option C monetization.",
            "formula": "ΔConsumption = MPC(NetWorth, r_real) · ΔResources   (MPC declines smoothly with NW / w_nat)",
            "identifiers": ["work_hours_frac", "best_real_return", "supernumerary"],
            "rules_anchor": "sec-citizens-consumption",
            "rules_label": "Stone–Geary / CES & Wealth-Tapering MPC",
            "sources": [
                src("clean_sfc_v5_3.py", r"# Single-Pass Stone-Geary Subsistence", "Stone–Geary / CES Allocation"),
            ],
            "findings": [
                "v5.5 Fiscal Study: Under Option C monetization, higher-MPC moderate-wealth households spend down nominal cash buffers into real goods—driving real CPI inflation that erodes Debt/GDP.",
            ],
            "reports": [rep("fiscal_v55_explorer.html"), rep("exp2_v56_tax_rrr.html")],
            "chapters": [ch("ch07-fiscal-ubi-optionc")],
            "related": ["HANK", "Gini", "UBI", "Option C"],
        },
        {
            "id": "SVB",
            "abbr": "SVB",
            "matches": ["SVB"],
            "ci": False,
            "full": "Silicon Valley Bank (Duration-Mismatch Crisis Benchmark)",
            "category": "Banking",
            "short": "The March 2023 failure of Silicon Valley Bank—our canonical real-world benchmark for maturity-transformed bank bond books suffering mark-to-market losses during sharp rate hikes.",
            "plain": "Banks borrow short-term deposits and invest in longer-term Treasury bonds and mortgages. When interest rates jump abruptly, legacy low-yield bonds lose market value; if depositors pull cash and the bank must sell underwater bonds at mark-to-market prices, equity evaporates—just like SVB in 2023.",
            "intuition": "Holding long-duration bonds funded by runnable deposits creates hidden interest-rate risk even when the bonds themselves never default.",
            "model_rule": "Commercial banks carry rolling sovereign bond (9%/qtr rollover) and mortgage (10%/qtr rollover) books; when reserves run tight, _liquidate_bank_tbills_mtm() realizes secondary-market MTM losses directly against bank_equity, potentially breaching 3.0% CAR.",
            "formula": "MTM_Price ≈ 1 / (1 + dur · (y_spot − y_book))   |   Realized MTM loss hits BankEquity directly",
            "identifiers": ["_liquidate_bank_tbills_mtm()", "bank_bond_yield", "_resolve_bank_if_failed()"],
            "rules_anchor": "sec-banks-ior-fdic",
            "rules_label": "Bank Duration Mismatch & MTM Losses",
            "sources": [
                src("clean_sfc_v5_0.py", r"def _liquidate_bank_tbills_mtm", "_liquidate_bank_tbills_mtm()"),
                src("clean_sfc_v5_3.py", r"def _resolve_bank_if_failed", "_resolve_bank_if_failed()"),
            ],
            "findings": [
                "Experiment 1 & 3: Paying IOR protects banks from chasing low-spread bond duration—under pay_ior=True, banks only buy T-bills when spot_tbill_yield > r_ior + 20 bps, eliminating SVB-style forced MTM insolvencies.",
            ],
            "reports": [rep("exp1_ior_rrr.html"), rep("exp3_fed_dominance.html"), rep("policy_grid_tax_rrr.html")],
            "chapters": [ch("ch03-explorer-banks"), ch("ch09-exp1-3-ior-fed")],
            "related": ["CAR", "FDIC", "IOR", "RRR"],
        },
        {
            "id": "Option C",
            "abbr": "Option C",
            "matches": ["Option C"],
            "ci": False,
            "full": "Emergency Fed Monetization & Real-Asset Flight Regime",
            "category": "Fiscal",
            "short": "The fed_backstop=True regime under market-clearing Treasury auctions: if private buyers refuse to fund deficits, the Fed monetizes the shortfall—triggering real-asset flight and inflation.",
            "plain": "When a government runs chronic deficits that private bond markets won't finance, there are two exits: either default/restructure (No Backstop, default), or force the Central Bank to print money to pay the Treasury's bills ('Option C'). Monetization avoids nominal default, but households lose faith in paper money and flee into real goods, houses, and land—causing inflation.",
            "intuition": "Option C is Sargent–Wallace 'fiscal dominance' in action: you pay every nominal bond dollar, but inflate away its real purchasing power.",
            "model_rule": "When market_clearing_treasury=True and fed_backstop=True, mandatory TSA shortfalls are absorbed by the Fed (last_fed_monetized_cents > 0), raising _tbill_monet_ema, reducing household confidence in deposits/T-bills, and shifting moderate-wealth cash into real goods (CPI inflation) and wealthy capital into housing/land.",
            "formula": "fed_backstop=True → Fed absorbs TSA shortfall → ↑_tbill_monet_ema → Real-Asset Flight & CPI Inflation",
            "identifiers": ["fed_backstop", "_tbill_monet_ema", "last_fed_monetized_cents"],
            "rules_anchor": "sec-sovereign-bonds",
            "rules_label": "Sovereign Default vs. Option C",
            "sources": [
                src("clean_sfc_v5_3.py", r"_tbill_monet_ema", "Option C Monetization EMA"),
                src("clean_sfc_v5_3.py", r"def _execute_sovereign_default_haircut", "Contrast: No-Backstop Default"),
            ],
            "findings": [
                "v5.5 Fiscal Study: Option C cleanly eliminates nominal sovereign haircuts while eroding real Debt/GDP via real-asset-flight CPI inflation.",
                "Experiment 4: Confirmed Sargent–Wallace collision—when Tax=15% + Option C meets 4% NGDPLT, chronic monetization overwhelms monetary targeting.",
            ],
            "reports": [rep("fiscal_v55_explorer.html"), rep("exp4_ngdp_century.html")],
            "chapters": [ch("ch07-fiscal-ubi-optionc"), ch("ch10-ngdp-gold-hub")],
            "related": ["SovD", "TSA", "DS/Tx", "CPI", "MPC"],
        },
        {
            "id": "Peel's Act",
            "abbr": "Peel's Act",
            "matches": ["Peel's Act", "Peel’s Act"],
            "ci": False,
            "full": "Bank Charter Act of 1844 (100% Gold Backing)",
            "category": "Monetary",
            "short": "Historical British monetary law requiring 100% marginal gold-bullion backing for bank notes—modeled in Macro-Sim via --monetary-regime gold_standard --gold-cover-pct 100.",
            "plain": "Sir Robert Peel's Bank Charter Act of 1844 aimed to stop over-issuance of paper money by requiring the Bank of England to hold a pound of gold for every marginal pound of notes issued. It prevented inflation, but made banking panics violently illiquid—forcing Parliament to suspend the Act repeatedly (1847, 1857, 1866).",
            "intuition": "Comparing 40% fractional cover (1913 Federal Reserve Act) vs. 100% Peel's Act cover tests how hard a bullion straitjacket amplifies financial stress.",
            "model_rule": "Sets gold_cover_pct = 100.0 so maximum Central Bank monetary liabilities L_max = (fed_gold_oz · $20.67) / 1.00, leaving zero fractional-reserve elasticity for discount-window liquidity during runs.",
            "formula": "L_max = (fed_gold_oz · $20.67) / (gold_cover_pct / 100)   |   Peel's Act: gold_cover_pct = 100%",
            "identifiers": ["gold_cover_pct=100.0", "_gold_fed_headroom_cents()", "gold_wall_hits"],
            "rules_anchor": "sec-monetary-regimes",
            "rules_label": "Gold Standard Statutory Cover Ceiling",
            "sources": [
                src("clean_sfc_v5_0.py", r"def _gold_fed_headroom_cents", "_gold_fed_headroom_cents()"),
                src("clean_sfc_v5_3.py", r"def _step_gold_standard_operations", "_step_gold_standard_operations()"),
            ],
            "findings": [
                "Experiment 5: 100% Peel's Act cover intensified bullion-wall liquidity bottlenecks and severe Bank Rate spikes compared to 40% fractional cover, reproducing 19th-century British panics.",
            ],
            "reports": [rep("exp5_gold_standard.html")],
            "chapters": [ch("ch10-ngdp-gold-hub")],
            "related": ["Golden Fetters", "RRR", "CPI", "REO"],
        },
        {
            "id": "Golden Fetters",
            "abbr": "Golden Fetters",
            "matches": ["Golden Fetters", "golden fetters"],
            "ci": False,
            "full": "Golden Fetters (Deflationary Gold-Standard Constraint)",
            "category": "Monetary",
            "short": "Barry Eichengreen's term for how rigid gold-cover rules forced central banks during 1929–33 to hike interest rates into a slump to defend bullion vaults—turning recessions into depressions.",
            "plain": "Under a Gold Standard, if foreign drains or domestic coin-hoarding shrink the Central Bank's gold vault, the 'Rules of the Game' forbid cutting interest rates or printing emergency liquidity. Instead, the Central Bank must hike Bank Rate sky-high to defend gold convertibility—crushing credit and triggering debt-deflation foreclosures.",
            "intuition": "Golden Fetters are literally handcuffs on the Central Bank: the worse a panic gets, the tighter policy is forced to squeeze.",
            "model_rule": "Modeled directly under monetary_regime='gold_standard' (especially gold_shock_mode='drain_1929': −30% vault bullion drain over Q160–167), combining hard cover caps, household coin hoarding runs, and Bank-of-England defense rate surcharges (0.05·cover_gap + 0.22·breach_gap).",
            "formula": "r_BoE = r_clear + 0.05·max(0, c*−c) + 0.22·max(0, c*−c)_breach   |   drain_1929: −30% vault oz Q160–167",
            "identifiers": ["gold_shock_mode='drain_1929'", "gold_cover_actual_pct", "gold_convertibility_suspended_qtrs"],
            "rules_anchor": "sec-monetary-regimes",
            "rules_label": "Gold Standard Physics & 1929 Drain",
            "sources": [
                src("clean_sfc_v5_3.py", r'if self\.gold_shock_mode == "drain_1929"', "1929 External Drain Shock"),
                src("clean_sfc_v5_3.py", r"def _step_gold_standard_operations", "_step_gold_standard_operations()"),
            ],
            "findings": [
                "Experiment 5: Reproduces 1929–31 Golden Fetters from first principles—229 quarters of cover breach (p = 0.0013), violent 0%→41.8% Bank Rate whipsaws (Std 11.6%, p = 0.0065), and a 5.7× Fisher debt-deflation foreclosure surge.",
            ],
            "reports": [rep("exp5_gold_standard.html")],
            "chapters": [ch("ch10-ngdp-gold-hub")],
            "related": ["Peel's Act", "CPI", "REO", "NGDPLT"],
        },
        {
            "id": "GDP",
            "abbr": "GDP",
            "matches": ["GDP"],
            "ci": False,
            "full": "Gross Domestic Product (Value-Added)",
            "category": "Real Economy",
            "short": "The total value of final goods and services produced inside the closed economy—measured cleanly on a Value-Added basis without double-counting B2B intermediate inputs.",
            "plain": "GDP measures the total economic pie produced in a quarter or year. Real GDP adjusts for price changes (measuring physical stuff & services), while Nominal GDP (NGDP) measures the pie in current dollars.",
            "intuition": "GDP is the denominator for Tax/GDP, Public Debt/GDP, Private Debt/GDP, and Gold Mining Resource Cost (% GDP).",
            "model_rule": "Computed in exact Value-Added form: gross firm output minus B2B intermediate purchases (RAW_MAT, ENERGY, etc.) plus public civil-service payroll (GOV_POLICE + GOV_EDU) and formal legal services.",
            "formula": "VA_GDP = Σ GrossSales − Σ B2B_Inputs + GovPayroll",
            "identifiers": ["va_gdp_q_cents", "va_gdp_ann_k", "pub_debt_gdp_pct", "priv_debt_gdp_pct"],
            "rules_anchor": "sec-firms-production",
            "rules_label": "Production & Value-Added Accounting",
            "sources": [
                src("clean_sfc_v5_3.py", r"va_gdp_q_cents", "VA GDP Calculation"),
            ],
            "findings": [
                "v5.5 Calibration: Baseline public spending equals ~24%–26% of VA-GDP (Estonia/Switzerland scale), Tax/GDP spans ~10% (Tax 15%) to ~35% (Tax 55%), and private debt stays organically bounded at 50%–110% of GDP.",
            ],
            "reports": [rep("fiscal_v55_explorer.html"), rep("exp2_v56_tax_rrr.html"), rep("exp4_ngdp_century.html")],
            "chapters": [ch("ch07-fiscal-ubi-optionc")],
            "related": ["VA", "NGDP", "TFP", "B2G", "DS/Tx"],
        },
        {
            "id": "VA",
            "abbr": "VA",
            "matches": ["VA"],
            "ci": False,
            "full": "Value-Added (GDP Accounting Basis)",
            "category": "Accounting",
            "short": "Output net of intermediate business-to-business (B2B) inputs—preventing double-counting of raw materials and energy embedded inside finished goods.",
            "plain": "If a miner sells $10 of ore to a factory that turns it into a $40 tractor, total gross sales are $50, but actual Value-Added GDP is $40 ($10 mining + $30 manufacturing). Using VA avoids inflating GDP whenever supply chains lengthen.",
            "intuition": "VA-GDP matches national accounts (BEA/Eurostat) so our Tax/GDP and Debt/GDP ratios compare apples-to-apples with real countries.",
            "model_rule": "Every quarter, MacroEconomyV53 tracks exact gross sales, B2B intermediate input spending, and public wages to compute va_gdp_q_cents for tax calibration, debt ratios, and monetary targeting.",
            "formula": "VA = GrossOutput − B2B_IntermediateInputs + GovWages",
            "identifiers": ["va_gdp_q_cents", "va_gdp_ann_k", "tax_rev_gdp_pct"],
            "rules_anchor": "sec-firms-production",
            "rules_label": "Value-Added Production & Tax Base",
            "sources": [
                src("clean_sfc_v5_3.py", r"va_gdp_q_cents", "va_gdp_q_cents"),
            ],
            "findings": [
                "Broadening the taxable income base to capture Steps 7–8 capital, rent, R&D, and personal service earnings brought taxable income to 85%–95% of VA-GDP.",
            ],
            "reports": [rep("fiscal_v55_explorer.html"), rep("policy_grid_tax_rrr.html")],
            "chapters": [ch("ch07-fiscal-ubi-optionc")],
            "related": ["GDP", "NGDP", "SFC", "B2G"],
        },
        {
            "id": "B2G",
            "abbr": "B2G",
            "matches": ["B2G"],
            "ci": False,
            "full": "Business-to-Government Procurement",
            "category": "Fiscal",
            "short": "Real goods and services purchased by the government directly from private firms across CONSTRUCTION (infrastructure), MEDICINE (public health), ENERGY, MACHINERY, and FINANCE_BIZ.",
            "plain": "Governments don't just pay teachers, police, and pensions—they also buy roads, hospital supplies, electricity, equipment, and digital services from private businesses. Those public orders are B2G procurement.",
            "intuition": "B2G builds real public_infra and funds public medicine, scaling directly with gov_spend_mult and Spending Coupling—and tightening automatically under hard-budget austerity if Treasury cash runs low.",
            "model_rule": "In Step 5, Treasury purchases real physical units across 5 sectors proportional to pop_scale × fisc_scale_eff (capped by available TSA when market_clearing_treasury=True and fed_backstop=False).",
            "formula": "B2G_target(sector) ∝ pop_scale · fisc_scale_eff   (feeds public_infra & public medical coverage)",
            "identifiers": ["gov_buy_sector()", "public_infra", "effective_fisc_scale", "gov_outlays_k"],
            "rules_anchor": "sec-fiscal-tax-ubi",
            "rules_label": "Estonia-Scale Public Sector & B2G",
            "sources": [
                src("clean_sfc_v5_3.py", r"got_pub_med = gov_buy_sector", "Step 5 B2G Procurement"),
            ],
            "findings": [
                "Experiment 6: Pushing B2G + payroll to gov_spend=1.45–1.65 builds high Year 10–25 infrastructure and schools, but over a century drains Zero-Debt UBI and crowds out private R&D.",
            ],
            "reports": [rep("exp6_longevity_century.html"), rep("fiscal_v55_explorer.html"), rep("sovereign_century_2x2.html")],
            "chapters": [ch("ch07-fiscal-ubi-optionc"), ch("ch10-ngdp-gold-hub")],
            "related": ["Spending Coupling", "TSA", "UBI", "GDP"],
        },
        {
            "id": "SovD",
            "abbr": "SovD",
            "matches": ["SovD"],
            "ci": False,
            "full": "Sovereign Default / Pro-Rata Restructuring Haircut",
            "category": "Fiscal",
            "short": "An exact zero-sum debt restructuring under hard budget constraints (fed_backstop=False) when private T-bill auctions cannot cover maturing sovereign coupons or principal.",
            "plain": "If a government with no central-bank printing press runs chronic deficits until private investors refuse to lend more, it eventually misses bond payments. Rather than crashing the simulator or printing fake money, Treasury executes a realistic sovereign restructuring—writing down T-bills pro-rata across bondholders and banks.",
            "intuition": "Sovereign default is painful—it hits household savers and bank equity, and spikes sovereign risk premiums—yet solvent private credit can eventually decouple from junk sovereign yields.",
            "model_rule": "In _execute_sovereign_default_haircut(), unpaid sovereign debt triggers a penny-exact pro-rata haircut across household and bank T-bill holdings, updates sovereign_loss_ema, and re-coupons restructured debt while Fed.tbills stays strictly $0.00.",
            "formula": "Haircut_i = pro_rata(TBills_i)   |   Private benchmark = max(policy_rate, tbill_yield − 4·sovereign_loss_ema)",
            "identifiers": ["_execute_sovereign_default_haircut()", "sovereign_default_qtrs", "sovereign_defaults_k", "sovereign_loss_ema"],
            "rules_anchor": "sec-sovereign-bonds",
            "rules_label": "No-Backstop Sovereign Default",
            "sources": [
                src("clean_sfc_v5_3.py", r"def _execute_sovereign_default_haircut", "_execute_sovereign_default_haircut()"),
            ],
            "findings": [
                "v5.5 Fiscal Study: Cleanly separates hard-budget restructuring (fed_backstop=False) from Option C monetization inflation.",
                "Experiment 6: Early restructurings in #3 and #4 (6–8 qtrs around Y10) cleared debt cleanly to ~0% by Y100, whereas #6 Control and #7 Fusion ran 0.0 sovereign default quarters across the entire century.",
            ],
            "reports": [rep("fiscal_v55_explorer.html"), rep("exp6_longevity_century.html"), rep("sovereign_century_2x2.html")],
            "chapters": [ch("ch07-fiscal-ubi-optionc")],
            "related": ["Option C", "DS/Tx", "TSA", "CAR", "SFC"],
        },
        {
            "id": "Spending Coupling",
            "abbr": "Spending Coupling",
            "matches": ["Spending Coupling", "spending coupling"],
            "ci": True,
            "full": "Continuous Tax-to-Public-Spending Coupling (0.0–3.0)",
            "category": "Fiscal",
            "short": "A continuous policy dial (0.0 to 3.0, default 1.0) controlling how strongly baseline public services, infrastructure B2G, and social transfers scale up or down with the top tax rate.",
            "plain": "When you raise or lower taxes in an experiment, should government public services (schools, police, roads, pensions) automatically expand and shrink with tax rates, or stay fixed so you can isolate pure deficit vs. surplus effects? Spending Coupling lets you dial that link smoothly from 0.0× (fully fixed/decoupled) to 1.0× (standard baseline) up to 3.0× (strongly amplified).",
            "intuition": "At 0.0×, changing taxes isolates pure tax-wedge & deficit mechanics; at 1.0×–3.0×, higher taxes progressively buy more teachers, schools, infrastructure, and transfers (reducing surplus UBI).",
            "model_rule": "Sets base_fisc = 1.0 at c = 0.0, bit-exact 0.72 + 0.28 · tax_mult at c = 1.0, and max(0.10, 1.0 + c · 0.28 · (tax_mult − 1.0)) for any c ∈ [0.0, 3.0]; multiplied by gov_spend_mult and clamped to [0.35, 1.85]. Backwards-compatible with legacy coupled_spending=False/True.",
            "formula": "base_fisc(c) = 1.0 (c=0) | 0.72 + 0.28·tax_mult (c=1) | max(0.10, 1 + c·0.28·(tax_mult − 1))",
            "identifiers": ["spending_coupling", "--spending-coupling", "effective_fisc_scale", "coupled_spending"],
            "rules_anchor": "sec-fiscal-tax-ubi",
            "rules_label": "Continuous Spending Coupling Rule",
            "sources": [
                src("clean_sfc_v5_3.py", r"c_sc = 0\.0 if not self\.coupled_spending", "Spending Coupling Formula"),
                src("explorer_v53.py", r"spendingCouplingSlider", "Explorer Coupling Slider"),
            ],
            "findings": [
                "Sovereign 100-Yr 2×2 Study compared 0.0× (Decoupled) vs. 1.0× (Standard) across 100 years, separating deficit crowding-out from public-goods scaling.",
                "Generalized in v5.6+ to a continuous 0.0–3.0 slider with 6 quick presets (Off, Mild, Standard, Strong, High, Full) and 100% bit-exact backwards compatibility at 0.0 and 1.0.",
            ],
            "reports": [rep("sovereign_century_2x2.html"), rep("fiscal_v55_explorer.html"), rep("exp6_longevity_century.html")],
            "chapters": [ch("ch06-policy-grid-sovereign"), ch("ch10-ngdp-gold-hub")],
            "related": ["B2G", "UBI", "TSA", "GDP"],
        },
        {
            "id": "Taylor Rule",
            "abbr": "Taylor Rule",
            "matches": ["Taylor Rule", "Taylor rule"],
            "ci": False,
            "full": "Taylor Rule (Inflation & Employment-Gap Targeting)",
            "category": "Monetary",
            "short": "An automatic interest-rate rule that raises the policy rate more than 1-for-1 when CPI inflation exceeds target (Taylor Principle) and cuts it when unemployment rises.",
            "plain": "Proposed by John Taylor (1993), this classic central-bank rule sets interest rates by adding a neutral real rate plus target inflation, then adjusting upward if inflation runs hot and downward if workers are unemployed.",
            "intuition": "Unlike NGDPLT, the Taylor Rule treats supply-driven deflation or inflation like a demand error and doesn't make up for past price-level misses.",
            "model_rule": "Inertial Taylor rule targeting YoY CPI inflation (pi_target = monetary_target_pct / 100, e.g. 2.0%) and unemployment gap (u* − u), anchored to trailing real GDP growth EMA as neutral r* (policy_rate ≥ 0, uncapped upside).",
            "formula": "r_target = r*_ema + π_t + 0.5·(π_t − π*) + 0.5·(u* − u_t)   |   smoothed inertially",
            "identifiers": ["monetary_regime='taylor_rule'", "monetary_target_pct"],
            "rules_anchor": "sec-monetary-regimes",
            "rules_label": "Taylor Rule Specification",
            "sources": [
                src("clean_sfc_v5_3.py", r"taylor_rule", "Taylor Rule Controller"),
                src("clean_sfc_v5_0.py", r"def set_monetary_regime", "set_monetary_regime()"),
            ],
            "findings": [
                "Experiment 4 & 5: Taylor 2% outperformed Fixed Rate and Gold Standard on rate smoothness, but lagged 4% NGDPLT on long-run nominal path stability (LogRMS).",
            ],
            "reports": [rep("exp4_ngdp_century.html"), rep("exp5_gold_standard.html")],
            "chapters": [ch("ch10-ngdp-gold-hub")],
            "related": ["CPI", "NGDPLT", "NGDPRT", "Friedman k%", "ZLB"],
        },
        {
            "id": "Friedman k%",
            "abbr": "Friedman k%",
            "matches": ["Friedman k%-Rule", "Friedman k%-rule", "Friedman k%"],
            "ci": False,
            "full": "Friedman k%-Rule (Constant Monetary-Base Growth)",
            "category": "Monetary",
            "short": "Milton Friedman's proposal to abolish discretionary interest-rate setting and instead grow the unborrowed monetary base at a fixed k% per year via Open Market Operations while letting interest rates float freely.",
            "plain": "Instead of a committee guessing the 'right' interest rate every quarter, the Central Bank puts bank reserves on autopilot—growing unborrowed base money by a steady k% (e.g. 4%) every year while market supply and demand determine the interest rate.",
            "intuition": "Simple and immune to discretionary politics, but vulnerable to shifts in money velocity (how fast people spend each dollar) compared to NGDP Level Targeting.",
            "model_rule": "Under monetary_regime='base_money_growth', targets unborrowed bank reserves R*_t = R_0 · (1 + k)^((t − t_0)/4) via exact zero-sum Step 8.5 OMOs (buying private T-bills first, zero-debt monetary dividend fallback if T-bills are exhausted), while policy_rate floats endogenously to clear reserve demand.",
            "formula": "R*_t = R_0 · (1 + k)^((t − t_0)/4)   |   OMO_t steers R_t → R*_t; policy_rate clears reserve demand",
            "identifiers": ["monetary_regime='base_money_growth'", "base_money_k", "base_money_target_k", "base_money_gap_pct"],
            "rules_anchor": "sec-monetary-regimes",
            "rules_label": "Friedman k%-Rule Specification",
            "sources": [
                src("clean_sfc_v5_3.py", r"base_money_growth", "Friedman k% OMO Rule"),
                src("clean_sfc_v5_0.py", r"def _fed_omo_buy_tbills", "_fed_omo_buy_tbills()"),
            ],
            "findings": [
                "Experiment 4: Grew unborrowed base money faithfully along the 4% path, but shifts in velocity caused wider NGDP drift than 4% NGDPLT.",
                "Experiment 5: Served as a clean fiat-quantity benchmark against the convertible Gold Standard.",
            ],
            "reports": [rep("exp4_ngdp_century.html"), rep("exp5_gold_standard.html")],
            "chapters": [ch("ch10-ngdp-gold-hub")],
            "related": ["OMO", "NGDPLT", "Taylor Rule", "Peel's Act", "Golden Fetters"],
        },
        {
            "id": "Essentials Index",
            "abbr": "Essentials Index",
            "matches": ["Essentials Index", "Essentials-Real", "EssIdx"],
            "ci": False,
            "full": "50/50 Non-Perishable Food & Housing Essentials Price Index",
            "category": "Metrics",
            "short": "A geometric 50/50 price deflator combining low-spoilage Staple Food prices with Housing (Home Purchase or Annual Rent) to measure real GDP and household income purchasing power in physical essentials.",
            "plain": "Headline CPI blends luxury goods, energy, textiles, and services alongside food and shelter. The Essentials Index isolates the two irreducible physical pillars of household security—non-perishable staple food and housing (tracked both by whole-home purchase price and annual rent)—so you can see how many staple meals, whole homes, and rent-years per adult an economy actually delivers.",
            "intuition": "If nominal wages double while luxury gadgets stay cheap (low CPI), yet staple food and homes triple in price, the Essentials Index immediately exposes the real living-standard squeeze.",
            "model_rule": "Pure read-only telemetry computed at the end of step_town() with zero RNG calls or behavioral mutations: anchors Quarter-1 staple food, whole-home, and rent prices at 100.0, computes geometric 50/50 indices essentials_price_idx (Staple Food + Home) and essentials_rent_idx (Staple Food + Rent), and deflates annualized per-adult nominal GDP and household gross income alongside physical units (gdp_in_staple_food_pa, gdp_in_homes_pa, gdp_in_rent_yrs_pa).",
            "formula": "EssIdx_home = 100 · √((p_staple / p_staple,0) · (p_house / p_house,0))   |   Real_Ess = Nominal / (EssIdx / 100)",
            "identifiers": ["essentials_price_idx", "essentials_rent_idx", "real_gdp_essentials_pa", "real_inc_essentials_pa", "gdp_in_homes_pa", "gdp_in_rent_yrs_pa"],
            "rules_anchor": "sec-banks-ior-fdic",
            "rules_label": "Non-Perishable Food & Housing Real Numéraires",
            "sources": [
                src("clean_sfc_v5_3.py", r"essentials_price_idx_raw =", "Essentials Index Computation"),
                src("explorer_v53.py", r"Purchasing Power: Non-Perishable Food", "Explorer Purchasing Power Charts"),
            ],
            "findings": [
                "Separating Staple Food units/adult, Whole Homes/adult/yr, and Rent-Years/adult distinguishes real housing abundance (rising homes/adult as construction TFP grows) from acute agricultural shortages during Malthusian stress.",
                "Adds zero RNG calls or ledger changes—preserving 100% bit-for-bit reproducibility across every historical experiment.",
            ],
            "reports": [rep("macro_explorer_v53.html"), rep("exp6_longevity_century.html")],
            "chapters": [ch("ch05-malthus-grain"), ch("ch10-ngdp-gold-hub")],
            "related": ["Staple Food", "CPI", "GDP", "NGDP", "DOM"],
        },
        {
            "id": "Staple Food",
            "abbr": "Staple Food",
            "matches": ["Staple Food", "Non-Perishable Food", "food_staple_inv"],
            "ci": False,
            "full": "Non-Perishable (Low-Spoilage) Staple Food & Grain Numéraire",
            "category": "Real Economy",
            "short": "The low-spoilage (3%/qtr) grain/staple half of every FOOD harvest—storable in household pantries and FINANCE_BIZ merchant granaries—used as a direct physical purchasing-power numéraire.",
            "plain": "Every farm harvest splits 50/50 between fragile fresh perishables (25%/qtr spoilage) and storable non-perishable staples like grain (3%/qtr spoilage). Because non-perishable staples can be stored across seasons by both families and commodity merchants, their market clearing price provides a clean real-calorie yardstick for GDP and household income.",
            "intuition": "Dividing annual per-adult GDP or household income by the non-perishable staple food price tells you directly how many storable food units one adult's annual output or earnings can buy.",
            "model_rule": "At the end of each quarter, staple_food_price_usd computes the inventory-weighted clearing price across active FOOD firms holding food_staple_inv > 0 and active selling FINANCE_BIZ commodity merchants holding grain_stock > 0 (falling back cleanly to market FOOD price if shelves clear), powering gdp_in_staple_food_pa, inc_in_staple_food_pa, and both 50/50 Essentials Indices.",
            "formula": "p_staple = (Σ_farms inv_staple · p_farm + Σ_merchants grain_stock · ask_m) / (Σ inv_staple + Σ grain_stock)",
            "identifiers": ["staple_food_price_usd", "gdp_in_staple_food_pa", "inc_in_staple_food_pa", "food_staple_inv", "grain_stock"],
            "rules_anchor": "sec-firms-production",
            "rules_label": "50/50 Perishable vs. Staple Food & Grain Arbitrage",
            "sources": [
                src("clean_sfc_v5_3.py", r"staple_food_price_cents =", "Staple Food Clearing Price"),
                src("clean_sfc_v5_0.py", r"SPOIL_FOOD_STAPLE =", "SPOIL_FOOD_STAPLE (3%/qtr)"),
            ],
            "findings": [
                "Splitting harvests 50/50 and enabling FINANCE_BIZ grain arbitrage plus household staple pantries cut famine life-expectancy dips (<70y) by 68%–77%.",
                "Tracking gdp_in_staple_food_pa alongside CPI immediately flags real agricultural bottlenecks even when broad CPI stays moderate.",
            ],
            "reports": [rep("macro_explorer_v53.html"), rep("exp6_longevity_century.html")],
            "chapters": [ch("ch05-malthus-grain"), ch("ch10-ngdp-gold-hub")],
            "related": ["Essentials Index", "Staple Pantry", "Food-Price Extrapolation", "FarmTFP", "CPI", "GDP"],
        },
        {
            "id": "Staple Pantry",
            "abbr": "Staple Pantry",
            "matches": ["Staple Pantry", "staple_pantry_mult", "pantry_staple", "Staple Pantry Mult"],
            "ci": False,
            "full": "Household Non-Perishable Staple Food Pantry (Default 2.0× Holdings)",
            "category": "Real Economy",
            "short": "Household home reserves of low-spoilage (3%/qtr) grain and staples, scaled by staple_pantry_mult (default 2.0×; 1.0× reproduces legacy bit-for-bit) to buffer nutrition through harvest dips and food-price spikes.",
            "plain": "Every household splits home food storage into a fresh fridge (perishables spoiling at 25%/qtr) and a dry pantry of non-perishable staples like grain (spoiling at just 3%/qtr). Doubling the default non-perishable staple target (staple_pantry_mult = 2.0) lets families hold deeper dry-goods cushions without bloating high-spoilage fridge waste—dramatically reducing famine quarters and lifting long-run population.",
            "intuition": "Because dry grain loses only 3% per quarter versus 25% for fresh produce, holding a 2× non-perishable staple reserve is cheap insurance against multi-quarter droughts or agricultural price spikes.",
            "model_rule": "At t=0, _bootstrap() scales initial pantry_staple by staple_pantry_mult (keeping pantry_perish unchanged). Each quarter in Step 7.2 (after all households finish immediate Step 7.1 consumption), liquid households top up toward tgt_staple = 0.50 * staple_pantry_mult * pantry_mult * r_sub_food from farms' food_staple_inv and selling FINANCE_BIZ merchants, with pantry_bgt_frac scaling smoothly from 0.45 (at 1×) up to 0.70. Setting staple_pantry_mult=1.0 with food_price_extrapolation=False reproduces pre-change legacy runs 100% bit-for-bit.",
            "formula": "tgt_staple = 0.50 · staple_pantry_mult · pantry_mult · (0.78 · fam_eq)   |   spoilage = 3%/qtr",
            "identifiers": ["staple_pantry_mult", "pantry_staple", "mean_pantry_staple_u", "mean_pantry_perish_u", "--staple-pantry-mult"],
            "rules_anchor": "sec-citizens-consumption",
            "rules_label": "Household Food Pantries & Restocking",
            "sources": [
                src("clean_sfc_v5_0.py", r"init_pantry_staple =", "t=0 Staple Pantry Scaling"),
                src("clean_sfc_v5_3.py", r"staple_mult_cfg =", "Step 7.2 Staple Pantry Restocking"),
                src("explorer_v53.py", r"staplePantrySlider", "Explorer Staple Pantry Slider"),
            ],
            "findings": [
                "12-world 100-year paired 2×2 study (NGDP Level 4%, Tax 35%, $0.00 drift): default 2.0× non-perishable pantries (Extrap Off) double realized holdings cleanly (0.366u → 0.743u/adult, p=0.0134), cut famine quarters −25% (110.3 → 82.7q, lower in all 3 seeds), and lift Year-100 population +432 souls (1,977 → 2,409) with higher terminal LE (69.6 → 72.9y).",
                "Setting staple_pantry_mult=1.0 and food_price_extrapolation=False matches legacy HEAD bit-for-bit across every transaction, ledger balance, and pre-existing diagnostic key.",
            ],
            "reports": [rep("macro_explorer_v53.html"), rep("exp6_longevity_century.html")],
            "chapters": [ch("ch05-malthus-grain"), ch("ch10-ngdp-gold-hub")],
            "related": ["Staple Food", "Food-Price Extrapolation", "Essentials Index", "FarmTFP"],
        },
        {
            "id": "Food-Price Extrapolation",
            "abbr": "Food-Price Extrapolation",
            "matches": ["Food-Price Extrapolation", "Food Price Extrapolation", "food_price_extrapolation", "FoodExtrap"],
            "ci": False,
            "full": "Toggleable 1-Quarter AR(1) Food-Price Trend Extrapolation (Default Off)",
            "category": "Expectations",
            "short": "An optional toggle (food_price_extrapolation, default False) allowing households to extrapolate 1-quarter-ahead food-price log growth via 8Q AR(1) learning and compare it against non-perishable storage carry (~4%/qtr).",
            "plain": "By default, households restock non-perishable pantries using value shopping against a 20-quarter real benchmark (buying more when food is cheap, holding off when prices spike). Turning on Food-Price Extrapolation makes households chase 1-quarter food-price momentum: if food prices are projected to rise faster than storage carry (~3% spoilage + ~1% deposit interest), families conserve stored grain and stockpile extra staples now; if prices are falling, they eat down their pantry and wait for cheaper food next quarter.",
            "intuition": "Trend extrapolation tests a classic macro question: does speculative household stockpiling stabilize food prices or trigger pro-cyclical hoarding waves that crowd out professional grain merchants?",
            "model_rule": "Tracks 8-quarter rolling log food-price growth (food_price_growth_history) and forecasts 1-quarter-ahead growth exp_food_p_growth_q via sac_ar1_forecast() (bounded to [-0.50, +0.80]). When food_price_extrapolation=True, households compare exp_food_p_growth_q against carry_q = SPOIL_FOOD_STAPLE + r_dep / 4: if net_food_signal > 0, they skip voluntary Step 7.1 staple drawdown (preserving survival fallback) and scale Step 7.2 tgt_staple by exp(min(1.10, 3.5 * net_food_signal)); if exp_food_p_growth_q < 0, they draw down staple pantry faster in Step 7.1 (below −2%/qtr) and scale tgt_staple by exp(max(-1.20, 3.5 * exp_food_p_growth_q)) while leaving perishables untouched.",
            "formula": "carry_q = 0.03 + r_dep/4   |   net = E[Δln p_food] − carry_q   |   extrap_mult = exp(3.5 · signal)",
            "identifiers": ["food_price_extrapolation", "food_price_growth_history", "exp_food_p_growth_q_pct", "--food-price-extrapolation"],
            "rules_anchor": "sec-citizens-consumption",
            "rules_label": "1-Quarter Food-Price Trend Extrapolation",
            "sources": [
                src("clean_sfc_v5_3.py", r"food_price_growth_history\.append", "8Q Food-Price Log Growth & AR(1) Signal"),
                src("clean_sfc_v5_3.py", r"net_food_signal =", "Step 7.2 Extrapolative Staple Restocking"),
                src("explorer_v53.py", r"foodExtrapToggle", "Explorer Food-Price Extrapolation Toggle"),
            ],
            "findings": [
                "12-world 100-year paired 2×2 study uncovers a sharp pantry-depth interaction: at 1× depth, trend extrapolation mildly dampens YoY food-price volatility (13.85% → 11.88%, −1.97 pp, p=0.053).",
                "At deeper 2× pantries, however, trend extrapolation turns pro-cyclical: synchronized pantry drawdowns and hoarding waves significantly reduce average household staple holdings (0.743u → 0.593u, p=0.0201), crowd out FINANCE_BIZ merchant grain stocks by −54% (447u → 204u), raise YoY food-price volatility (+1.17 pp), and worsen famines (82.7 → 97.3q)—validating default Off.",
            ],
            "reports": [rep("macro_explorer_v53.html"), rep("exp6_longevity_century.html")],
            "chapters": [ch("ch05-malthus-grain"), ch("ch10-ngdp-gold-hub")],
            "related": ["Staple Pantry", "Staple Food", "Essentials Index", "HANK", "CPI", "FarmTFP"],
        },
        {
            "id": "Realistic Init Demographics",
            "abbr": "Realistic Init Demographics",
            "matches": ["Realistic Init Demographics", "Realistic Age Pyramid", "realistic_init_demographics"],
            "ci": False,
            "full": "Toggleable Stationary Starting Population Pyramid (t=0, Default Off)",
            "category": "Demographics",
            "short": "An optional t=0 initialization toggle (default OFF for 100% bit-exact legacy compatibility) that samples starting adults (18–98) and initial illness directly from the model's exact stationary illness-mortality survival curve.",
            "plain": "The original t=0 bootstrap started adults uniformly up to age 63, skipped ages 63–65, packed retirees into ages 65–80 with zero initial illness, and created a large 0–17 child bulge—causing an artificial Decade-1 death-wave transient. Turning on Realistic Init Demographics starts Year 0 on a smooth, realistic stationary age pyramid (ages 0–98) with matching child cohort density and age-appropriate baseline illness.",
            "intuition": "Starting from the model's own stationary survival curve eliminates artificial Year 1–10 demographic wobble so early-decade trajectories reflect real economic policy instead of bootstrap artifacts.",
            "model_rule": "When realistic_init_demographics=False (default), _bootstrap() and MacroEconomyV53.__init__() execute identically to legacy runs (0 RNG changes). When True (--realistic-init-demographics or the Explorer UI toggle), stationary_adult_age_illness_model() integrates the exact Markov chain over quarters [72..392] (ages 18–98, baseline MedTFP=1.0, med_coverage=0.90), draws 1,000 adult ages & age-conditional illness_severity, matches 0–17 dependent cohort density to age-18 density across parents aged 20–45, weights 50 landlords toward established older adults, and verifies $0.00 exact SFC.",
            "formula": "Adult ages a ∈ [72..392] ~ S(a)   |   illness | a ~ stationary Markov PMF   |   N_kids(0–17) ≈ 72 · (1000 / Σ S(a))",
            "identifiers": ["realistic_init_demographics", "--realistic-init-demographics", "stationary_adult_age_illness_model()"],
            "rules_anchor": "sec-citizens-demographics",
            "rules_label": "Realistic Starting Age Pyramid & Illness Aging",
            "sources": [
                src("clean_sfc_v5_0.py", r"def stationary_adult_age_illness_model", "stationary_adult_age_illness_model()"),
                src("explorer_v53.py", r"realisticDemoToggle", "Explorer Realistic Age Pyramid Toggle"),
            ],
            "findings": [
                "Eliminates the legacy 63–65 age gap (0 → 28 adults) and removes the artificial Decade-1 death surge (Q1–8 vs Q21–40 deaths drift drops from +124% to +5.6%), while cutting age-18 graduation volatility 3.4×.",
                "Default False remains 100% bit-for-bit identical across every ledger balance, transaction count, and diagnostic series.",
            ],
            "reports": [rep("exp6_longevity_century.html"), rep("macro_explorer_v53.html")],
            "chapters": [ch("ch04-first-principles"), ch("ch10-ngdp-gold-hub")],
            "related": ["LE", "MedTFP", "CoRes", "SFC"],
        },
        {
            "id": "Tax Progressivity",
            "abbr": "Tax Progressivity",
            "matches": ["Tax Progressivity", "tax_progressivity", "TaxProg", "revenue-pivoted"],
            "ci": False,
            "full": "Continuous Revenue-Pivoted Income Tax Bracket Slope (-0.5 to 2.5, Default 1.0)",
            "category": "Fiscal",
            "short": "A continuous policy dial (-0.5 Regressive → 0.0 Flat → 1.0 Standard [Default] → 2.0 Postwar Steep → 2.5 Ultra) that rotates all 4 income tax brackets around a revenue-neutral pivot (r_pivot = 0.250) without confounding fiscal spending level.",
            "plain": "Raising top tax rates in a standard schedule changes both how much total revenue the government collects AND how steeply rich vs. poor households are taxed. Tax Progressivity cleanly separates tax shape from tax level: pivoting around 25.0% keeps century Tax/GDP virtually constant (~0.6–1.0 pp span) while sweeping the realized Top-20% minus Bottom-20% effective tax spread from −5.3 pp (Regressive) through exact 0.0 pp (Flat) up to +42.5 pp (Ultra Steep).",
            "intuition": "Because moderate-wealth households supply ~75–90% of corporate bond credit while top earners drive capital accumulation and specialist hours, steepening brackets shifts corporate credit from banks into bonds and tests the backward-bending labor-supply tradeoff.",
            "model_rule": "At default tax_progressivity=1.0, progressive_tax() executes the exact legacy rates (0.165, 0.240, 0.315, 0.380) * tax_mult (100% bit-for-bit identical). For p ≠ 1.0, bracket i has marginal rate clamp((0.250 + p*(base_i - 0.250)) * tax_mult, 0.0, 0.90) with open top cap max(gross_cents, 10**12). Feeds Step 4 CES leisure (work_hours_frac), Step 6 tax collection, and Step 7 legal vice supply (marg_tax_est), while base_fisc (spending_coupling) remains strictly tied to tax_mult. Logs realized Q1/Q5 effective rates (eff_tax_q1_pct, eff_tax_q5_pct, tax_q5_minus_q1_pp) and specialist_work_hours_avg.",
            "formula": "r_i(p) = clamp((0.250 + p · (base_i − 0.250)) · tax_mult, 0, 0.90)   |   base = (16.5%, 24.0%, 31.5%, 38.0%)",
            "identifiers": ["tax_progressivity", "--tax-progressivity", "eff_tax_q1_pct", "eff_tax_q5_pct", "tax_q5_minus_q1_pp", "specialist_work_hours_avg"],
            "rules_anchor": "sec-citizens-consumption",
            "rules_label": "Revenue-Pivoted Progressive Income Tax",
            "sources": [
                src("clean_sfc_v5_0.py", r"def progressive_tax", "progressive_tax() & tax_bracket_rates()"),
                src("clean_sfc_v5_3.py", r"step6_adult_tax_pairs", "Step 6 Quintile Tax Telemetry"),
                src("explorer_v53.py", r"taxProgSlider", "Explorer Tax Progressivity Slider & 4-Bracket Preview"),
            ],
            "findings": [
                "Experiment 7 (36 century worlds, 300.6M tx, 0 crashes, $0.00 drift): r_pivot=0.250 holds century Tax/GDP within 0.6–1.0 pp across p ∈ [-0.5, 2.5] (Block A 35%: 21.2%–22.2%; Block B Pareto: 34.5%–35.4%).",
                "Sharp regime dependence: under Tax 35% + tight credit (NGDP 4%, 10% RRR), flatter/regressive schedules lead (A_t35_p-0.5: 2,870 souls, 80.6y LE, 68.3 famines; Flat TFP 2.042); under Block B Pareto (NGDP 6% + Tax 55% + Sterilized IOR + 0% RRR + 2× Pantry), Postwar Steep (p=2.0) breaks the population crown (2,942 mean souls, Seed 303 = 3,409, +1,112 vs Std p=0.054*), Standard (p=1.0) wins science/TFP (MedTFP 2.018, TFP 3.104), and Ultra Steep (p=2.5) cuts Wealth Gini to 0.3183 (Top-1% 4.5%) and hits 96.0y LE (97.4y peak) on Seed 303 while inducing a backward-bending specialist leisure drag (−0.023, p=0.022**).",
            ],
            "reports": [rep("exp7_tax_progressivity.html"), rep("macro_explorer_v53.html"), rep("exp6_longevity_century.html")],
            "chapters": [ch("ch10-ngdp-gold-hub")],
            "related": ["Spending Coupling", "Gini", "UBI", "MedTFP", "Essentials Index", "LE"],
        },
        {
            "id": "Grain Futures",
            "abbr": "Grain Futures",
            "matches": ["Grain Futures", "Agricultural Grain Futures", "enable_grain_futures", "open_futures", "p_fut"],
            "ci": False,
            "full": "Pre-Harvest Agricultural Grain Futures Market (v5.8 Default On)",
            "category": "Real Economy",
            "short": "A 1-quarter pre-harvest forward contract market (enable_grain_futures=True default) where solvent FINANCE_BIZ dealers lock up to ~45% of farms' planned staple harvest with 50% working-capital cash advances before Step 4 hiring and take physical delivery at harvest.",
            "plain": "Farmers normally have to pay wages before they harvest or sell a single bushel, leaving cash-strapped farms unable to plant enough during food squeezes. With Grain Futures enabled, commodity dealers quote a 1-quarter forward grain price that rises to a contango premium whenever town grain warehouses run low—and pay farms a 50% cash advance up front before hiring begins, letting farms hire workers, clear land, and expand harvests before a shortage turns into a famine.",
            "intuition": "Forward contracting solves two classic agricultural bottlenecks at once: pre-harvest working-capital credit and forward scarcity price signals, while exposing dealers to genuine counterparty crop-failure risk.",
            "model_rule": "At the start of Step 4 (before farm hiring), solvent FINANCE_BIZ dealers quote p_fut from spot farm prices scaled by trailing inflation (expected_infl/4) and town staple-grain tightness (up to +32% contango scarcity premium when inventories sit below 65% of town subsistence demand, or down to −12% discount in gluts). Participating FOOD farms lock in up to 45% of planned staple output (0.50 * expected_output) and receive an immediate 50% cash advance via zero-sum _transfer, feeding into Step 4 hiring/delivery floors and Step 8A CapEx & land-clearing margins. At end of Step 5 (post-harvest), farms physically deliver food_staple_inv into dealers' grain_stock and settle the remaining cash balance—or refund unfulfilled advances up to available cash on crop failures. Setting enable_grain_futures=False restores legacy behavior bit-for-bit.",
            "formula": "p_fut = p_food_ref · (1 + π_exp/4 + tight_prem)   |   advance = 0.50 · q · p_fut   |   due = q_deliv · p_fut − advance",
            "identifiers": ["enable_grain_futures", "open_futures", "futures_contracts_cnt", "futures_deliv_u", "futures_fwd_price_usd", "futures_adv_k"],
            "rules_anchor": "sec-firms-production",
            "rules_label": "Pre-Harvest Agricultural Grain Futures",
            "sources": [
                src("clean_sfc_v5_3.py", r"# 4A\. Pre-Harvest Agricultural Grain Futures", "Step 4A: Pre-Harvest Contracting"),
                src("clean_sfc_v5_3.py", r"# 5B\. Physical Delivery & Final Settlement", "Step 5B: Harvest Delivery & Settlement"),
                src("explorer_v53.py", r"--enable-grain-futures", "Explorer Grain Futures CLI Flag"),
            ],
            "findings": [
                "Experiment 8 (18 century worlds, $0.00 drift): Alone (S3), dealers execute 1,681 forward contracts (18,701u delivered), lowering YoY food-price volatility (13.51% → 12.15%), cutting century famines −26% (82.7 → 61.0q), and reducing bank failures −28% (21.7 → 15.7).",
                "Combined with Non-Rival R&D, BEA Depreciation & Going-Concern M&A (S5 v5.8 Default), futures volume scales to 99,021u delivered across 2,182 contracts, eliminating late-century famine crashes and helping lift Year-100 LE to 102.1y (+25.3y vs legacy).",
            ],
            "reports": [rep("exp8_structural_realism_s1.html"), rep("exp10_rd_futures_century.html"), rep("macro_explorer_v53.html")],
            "chapters": [ch("ch05-malthus-grain"), ch("ch10-ngdp-gold-hub")],
            "related": ["Deep Grain Futures", "Entitlement Famine", "Staple Food", "Staple Pantry", "FarmTFP", "SFC", "Essentials Index"],
        },
        {
            "id": "BEA Depreciation",
            "abbr": "BEA Depreciation",
            "matches": ["BEA Depreciation", "use_bea_depreciation", "BEA_DEPR_HOUSING", "BEA_DEPR_STRUCT", "BEA_DEPR_MACH", "BEA_DEPR_INFRA"],
            "ci": False,
            "full": "Empirical U.S. BEA Fixed Assets Geometric Depreciation Rates (v5.8 Default On)",
            "category": "Real Economy",
            "short": "Replaces legacy accelerated asset decay with official U.S. Bureau of Economic Analysis (BEA) Fixed Assets geometric depreciation rates across all physical decay and forward user-cost/yield/CapEx formulas (use_bea_depreciation=True default).",
            "plain": "In earlier versions, homes and commercial buildings rotted at 5% per year (20-year lifespans) and public highways decayed at 8% per year—forcing the economy to spend far too much labor just rebuilding worn-out houses and roads. BEA Depreciation calibrates housing (1.59%/yr), nonresidential structures (2.57%/yr), public infrastructure (2.77%/yr), and industrial machinery (11.1%/yr) directly to empirical U.S. BEA Fixed Assets tables, updating both actual physical decay and every agent's user-cost, rental-yield, and CapEx calculation consistently.",
            "intuition": "Realistic asset durability frees construction and manufacturing capacity from endless replacement churn, allowing true net wealth accumulation, cheaper homes, and sustained capital deepening.",
            "model_rule": "When use_bea_depreciation=True (v5.8 default), _sync_depreciation_rates() sets quarterly rates self.depr_housing=0.0040 (1.59%/yr), self.depr_struct=0.0065 (2.57%/yr), self.depr_infra=0.0070 (2.77%/yr), and self.depr_mach=0.0290 (11.1%/yr), keeping empirically accurate luxury (4.5%/qtr) and wardrobe (8.0%/qtr) rates unchanged. Every single physical decay and forward expectation formula (natural_wage_est, landlord maintenance, rent-vs-buy user cost, BTL net rental yield, CapEx full unit cost, and firm accrual profit) reads these instance attributes. Setting use_bea_depreciation=False restores legacy rates (1.25%/1.25%/2.0%/4.0%) bit-for-bit.",
            "formula": "Annual decay = 1 − (1 − d_q)^4   |   Housing 0.40%/q (1.59%/y) · Struct 0.65%/q (2.57%/y) · Infra 0.70%/q (2.77%/y) · Mach 2.90%/q (11.1%/y)",
            "identifiers": ["use_bea_depreciation", "--use-bea-depreciation", "BEA_DEPR_HOUSING", "BEA_DEPR_STRUCT", "BEA_DEPR_MACH", "BEA_DEPR_INFRA"],
            "rules_anchor": "sec-firms-production",
            "rules_label": "Empirical U.S. BEA Depreciation Rates",
            "sources": [
                src("clean_sfc_v5_0.py", r"BEA_DEPR_HOUSING =", "BEA Depreciation Constants"),
                src("clean_sfc_v5_0.py", r"def _sync_depreciation_rates", "_sync_depreciation_rates()"),
                src("explorer_v53.py", r"beaDeprToggle", "Explorer BEA Depreciation Toggle"),
            ],
            "findings": [
                "Experiment 8 (18 century worlds, $0.00 drift): Alone (S2), empirical BEA durability lifts Year-100 base-year real output/adult +48.6% (313.9 → 466.4, t=+11.58, p=0.0074***), CPI-real GDP/adult +35.3% ($1,055 → $1,427), and nearly doubles Year-100 population (+94%, 2,409 → 4,672 souls, p=0.0262**) while cutting famines −24% (82.7 → 62.7q).",
                "Combined with Non-Rival R&D, Grain Futures & Going-Concern M&A (S5), BEA housing durability helps boost Year-100 housing purchasing power 4.3× (2.435 → 10.560 Homes/adult/yr).",
            ],
            "reports": [rep("exp8_structural_realism_s1.html"), rep("macro_explorer_v53.html")],
            "chapters": [ch("ch04-first-principles"), ch("ch10-ngdp-gold-hub")],
            "related": ["TFP", "R&D", "CapEx", "Essentials Index", "Going-Concern M&A", "SFC"],
        },
        {
            "id": "Going-Concern M&A",
            "abbr": "Going-Concern M&A",
            "matches": ["Going-Concern M&A", "Going-Concern Distressed M&A", "enable_going_concern_ma", "going_concern_firm_acqs", "going_concern_indiv_acqs", "Multi-Buyer Liquidation"],
            "ci": False,
            "full": "Two-Stage Distressed Going-Concern Acquisition & Multi-Buyer Liquidation Auction (v5.8 Default On)",
            "category": "Firms & Credit",
            "short": "Upgrades firm bankruptcy resolution (_close_firm_sfc, enable_going_concern_ma=True default) so distressed productive firms are first offered intact as going concerns to solvent peer firms or wealthy individuals before falling back to a multi-buyer piecewise liquidation auction.",
            "plain": "Previously, any bankrupt firm was broken up immediately in a fire sale to a single buyer capped at 1/3 of its cash—scrapping 30–35% of physical plant, destroying firm know-how, and inflicting harsh bank loan losses. With Going-Concern M&A, failing productive firms are valued at the higher of 50% of tangible book value or 35% of trailing 10-year annual revenue: either a solvent same-sector competitor buys and absorbs 100% of intact plant, inventory, land, and technical know-how, OR a wealthy citizen restructures the firm through a Chapter 11 / Section 363 creditor waterfall and injects fresh working capital so the business and its workers survive intact. If no going-concern buyer steps up, all solvent firms bid sequentially in a multi-buyer liquidation auction with realistic 15–20% retooling friction.",
            "intuition": "Distressed M&A and competitive multi-buyer auctions reflect real-world insolvency resolution: bad balance sheets are restructured without destroying productive factories, organizational know-how, or commercial bank solvency.",
            "model_rule": "Every FirmV5 tracks rolling 40-quarter revenue (rev_history_40q). In _close_firm_sfc() when enable_going_concern_ma=True: Stage A computes acq_price = max(0.50 * tangible_book, 0.35 * avg_ann_rev_10y). Path 1 checks solvent same-sector peers with excess cash above 2× payroll + acq_price; buyer absorbs 100% of intact structures, machinery, land, inventory (50/50 food preserved), grain_stock, and max(intra_know, cross_know) while acq_price funds the exact creditor waterfall. Path 2 checks wealthy living citizens (redeeming T-bills if needed) who fund acq_price through the creditor waterfall + inject <=25% fresh working capital so the firm & workers survive intact while rescuer receives renormalized equity_shares (conserving total shares). Stage B runs a sequential multi-buyer liquidation auction across ALL solvent firms (same-sector first, 1.5× payroll buffer, 15% machinery / 20% structures friction, zero $2k cliff or 1/3 cash cap). Exact $0.00 SFC drift; False restores legacy single-buyer liquidation bit-for-bit.",
            "formula": "acq_price = max(0.50 · Book_tang, 0.35 · Rev_10y_ann)   |   Stage A (Peer Firm / Sec. 363 Indiv) → Stage B (Multi-Buyer Auction)",
            "identifiers": ["enable_going_concern_ma", "rev_history_40q", "going_concern_firm_acqs", "going_concern_indiv_acqs", "multi_buyer_liq_buyers", "salvage_recovery_pct"],
            "rules_anchor": "sec-firms-production",
            "rules_label": "Going-Concern M&A & Multi-Buyer Liquidation",
            "sources": [
                src("clean_sfc_v5_3.py", r"def _close_firm_sfc", "_close_firm_sfc() Two-Stage Resolution"),
                src("clean_sfc_v5_3.py", r"def _settle_firm_creditor_waterfall", "_settle_firm_creditor_waterfall()"),
                src("explorer_v53.py", r"goingConcernMaToggle", "Explorer Going-Concern M&A Toggle"),
            ],
            "findings": [
                "Experiment 8 (18 century worlds, $0.00 drift): Alone (S4), distressed resolution executes 285 going-concern rescues/century (51 peer-firm absorptions + 234 individual turnarounds), lifts liquidation auction salvage recovery to 87.4%, and slashes century bank failures −65% (21.7 → 7.7).",
                "Combined with Non-Rival R&D, BEA Depreciation & Grain Futures (S5 v5.8 Default), preserves industry know-how across 169 rescues (50 peer + 119 individual, 88.3% salvage recovery) while holding bank failures below legacy (20.0 vs 21.7) even at 6.6× higher real output.",
            ],
            "reports": [rep("exp8_structural_realism_s1.html"), rep("macro_explorer_v53.html")],
            "chapters": [ch("ch04-first-principles"), ch("ch10-ngdp-gold-hub")],
            "related": ["SFC", "FDIC", "CAR", "TFP", "CapEx", "BEA Depreciation"],
        },
        {
            "id": "Dynamic Banking",
            "abbr": "Dynamic Banking",
            "matches": ["Dynamic Banking", "Dynamic Multi-Bank", "enable_dynamic_banking", "init_banks", "active_banks_cnt", "P&A Merger", "Purchase & Assumption"],
            "ci": False,
            "full": "Dynamic Multi-Bank System with Endogenous Citizen-Syndicate Entry & Purchase-and-Assumption (P&A) Exit (v5.9 Default On)",
            "category": "Banking & IOR",
            "short": "Replaces the fixed BankA/BankB duopoly with an endogenous multi-bank system (Bank1..BankN, default 4 at 1k adults / 6 at 3k) featuring citizen-syndicate ROE entry, Purchase & Assumption (P&A) mergers for insolvent banks, earning-asset-scaled deposit pricing, and a 3.5% Basel III Tier-1 leverage dividend floor.",
            "plain": "Earlier simulator versions always had exactly two commercial banks (BankA and BankB) that could never multiply in boom times or merge out of existence when insolvent. With Dynamic Banking, the economy starts with 4 competing banks (or 6 in a 3,000-adult town), wealthy citizen syndicates can charter brand-new banks whenever solvent banking ROE exceeds policy_rate + 8% with real lending demand, and repeatedly insolvent banks are cleanly acquired by a well-capitalized peer (CAR >= 9%) in an exact zero-sum Purchase & Assumption merger—migrating every customer, deposit, loan, mortgage, T-bill, reserve, and equity claim while zeroing out the exited bank.",
            "intuition": "Competitive banking structure evolves endogenously with the economy: high profitability attracts new bank capital, weak banks consolidate into stronger peers rather than lingering forever, and banks price checking deposits off earning assets instead of bleeding equity on idle zero-yield reserves.",
            "model_rule": "Controlled by enable_dynamic_banking=True (False reproduces fixed BankA/BankB bit-for-bit) and init_banks (auto 4 at 1,000 adults, 6 at 3,000 adults). Multilateral interbank clearing, logit bank choice, T-bill auctions, and single-borrower concentration caps work across any len(self.banks). Step 8B-4 tracks solvent ROE EMA (with negative feedback when all banks fail); if len(banks) < 12, bank_roe_ema > policy_rate + 0.08, fdic_deficit == 0, no failures this quarter, and aggregate credit/deposits >= 15%, _spawn_entrant_bank() raises >=15% of mean incumbent equity from liquid citizens via exact zero-sum SFC deposit->reserves/equity transfers and proportional equity_shares. After _resolve_bank_if_failed(), _process_bank_pa_exits() merges severely/repeatedly insolvent banks into the largest healthy peer (CAR >= 9%, post-CAR >= 8.5%, sufficient equity & deposit scale) whenever len(banks) > 2; validate_sfc() verifies every exited bank has strictly $0 across all ledger accounts. Deposit rates scale by each bank's earning-asset ratio (0.08 + 0.92 * earn_ratio), dividends obey a 3.5% Tier-1 leverage floor, and routine FDIC premiums never push a solvent bank below 6.5% CAR.",
            "formula": "Entry: ROE_ema > r_pol + 8% ∧ Credit/Dep ≥ 15%   |   Exit (P&A): CAR_acq ≥ 9% ∧ PostCAR ≥ 8.5% ∧ N_banks > 2",
            "identifiers": ["enable_dynamic_banking", "init_banks", "active_banks_cnt", "bank_entries_q", "bank_exits_q", "bank_roe_ema_pct"],
            "rules_anchor": "sec-banks-ior-fdic",
            "rules_label": "Dynamic Multi-Bank System (Entry & P&A Exit)",
            "sources": [
                src("clean_sfc_v5_3.py", r"def _execute_bank_pa_merger", "_execute_bank_pa_merger() Zero-Sum P&A"),
                src("clean_sfc_v5_3.py", r"def _spawn_entrant_bank", "_spawn_entrant_bank() Syndicate Charter"),
                src("clean_sfc_v5_0.py", r"def _deposit_rate", "_deposit_rate() Earning-Asset Pricing"),
                src("explorer_v53.py", r"dynBanksToggle", "Explorer Dynamic Banks Toggle"),
            ],
            "findings": [
                "Experiment 9 (19 century worlds, 248.5M tx, $0.00 drift): Alone (T1), Dynamic Multi-Banking grows organically from 4 to 10.0 active banks (+9.3 entries / −3.3 P&A exits, p=0.0085***), slashes bank failures −68.3% (20.0 → 6.3), lifts Essentials-real GDP/adult +36% ($5,299 → $7,210), Mean TFP 6.71× → 8.07×, and cuts Wealth Gini 0.490 → 0.400.",
                "In full v5.9 (T5), ends at 10.7 active banks (+10.0 entries / −3.3 exits) with only 7.3 century bank failures (−63.5% vs v5.8); in the 3,000-adult town (T6), scales cleanly from 6 to 8 banks (+9/−7, 11 failures) with exact $0.00 SFC drift.",
            ],
            "reports": [rep("exp9_structural_realism_s2.html"), rep("macro_explorer_v53.html")],
            "chapters": [ch("ch03-explorer-banks"), ch("ch10-ngdp-gold-hub")],
            "related": ["CAR", "FDIC", "RRR", "IOR", "SFC", "Going-Concern M&A"],
        },
        {
            "id": "Gig Clearing",
            "abbr": "Gig Clearing",
            "matches": ["Gig Clearing", "Market-Clearing Gig", "enable_gig_clearing", "hh_serv_clear_price_usd", "informal_gig_share_pct", "gig_crime_incidents"],
            "ci": False,
            "full": "Walrasian Market-Clearing Household Part-Time (Gig) Services, Informal Tax Leakage & Dispute Friction (v5.9 Default On)",
            "category": "Labor & Markets",
            "short": "Replaces formula-priced household personal services with O(N log N) Walrasian bisection price clearing, 45% off-the-books informal cash leakage (55% taxed, 100% exact SFC), and policing-sensitive informal dispute/crime friction.",
            "plain": "In v5.8, side-hustle household services traded at a fixed wage formula regardless of how many unemployed workers were competing for odd jobs. With Gig Clearing, unemployed and part-time adults post reservation prices that drop when their cash runway is tight, and a Walrasian auction finds the exact market-clearing gig price each quarter—so during downturns, gig prices fall smoothly to keep jobless workers earning survival cash. Because informal household-to-household services lack any state reporting mechanism, 100% of gig earnings stay off the books (zero income taxation and excluded from official measured NGDP—just like illegal vice—while 100% still clears in exact zero-sum transfers), and informal transactions carry a small policing-sensitive dispute/crime risk.",
            "intuition": "Flexible gig prices act as an automatic micro-stabilizer during recessions (slashing unemployment and famines), while keeping informal P2P work completely off the books and policing-sensitive captures the real fiscal and institutional trade-offs of untaxed shadow service sectors.",
            "model_rule": "Controlled by enable_gig_clearing=True (False uses legacy formula-priced HH services). In _clear_gig_market(), adult providers (spare_cap = 1.0 if unemployed else 1.0 - 0.65 * work_hours_frac) set reservation prices scaling with runway/unemployment stress & edu_score; O(N log N) Walrasian bisection clears supply against households' Tier-2 personal-service budgets (b_shh) at p_hh_clear (edu-scaled p_hh_clear * (0.75 + 0.65 * edu_score)). Transfers are 100% exact zero-sum SFC and remain 100% off the books (0% enters last_gross_cents, excluded from official va_gdp_q_cents); disputes occur with probability scaling inversely with police_ratio and rising with informal_gig_share.",
            "formula": "p_prov = p_hh_clear · (0.75 + 0.65 · edu_score)   |   Taxable = 0% (off-the-books)   |   p_dispute ∝ informal_share / police_ratio",
            "identifiers": ["enable_gig_clearing", "hh_serv_clear_price_usd", "informal_gig_share_pct", "gig_crime_incidents", "_clear_gig_market"],
            "rules_anchor": "sec-citizens-consumption",
            "rules_label": "Walrasian Gig Clearing & Informal Leakage",
            "sources": [
                src("clean_sfc_v5_3.py", r"def _clear_gig_market", "_clear_gig_market() Walrasian Bisection"),
                src("explorer_v53.py", r"gigClearingToggle", "Explorer Gig Clearing Toggle"),
            ],
            "findings": [
                "Experiment 9 (19 century worlds, $0.00 drift): Alone (T3), Walrasian Gig Clearing + Scarring cuts unemployment (18.5% → 13.4%) and famines (33.7 → 25.0q), cuts food YoY volatility (−0.66 pp, p=0.0430**), and lifts Year-100 Real Output/adult +72% ($2,066 → $3,552), Mean TFP 6.71× → 10.92×, LE 102.1 → 132.7y, and Souls +2,075 (p=0.0202**), while generating 2,556 policing-sensitive gig disputes (p=0.0183**).",
                "In full v5.9 (T5), stabilizes informal gig share at 46.3% (−5.3 pp vs v5.8, p=0.0409**) and keeps unemployment below v5.8 (16.8% vs 18.5%).",
            ],
            "reports": [rep("exp9_structural_realism_s2.html"), rep("macro_explorer_v53.html")],
            "chapters": [ch("ch07-fiscal-ubi-optionc"), ch("ch10-ngdp-gold-hub")],
            "related": ["Skill Scarring", "MPC", "SFC", "UBI", "Tax Progressivity"],
        },
        {
            "id": "Skill Scarring",
            "abbr": "Skill Scarring",
            "matches": ["Skill Scarring", "guild_proficiency", "mean_guild_proficiency", "Proficiency Decay"],
            "ci": False,
            "full": "Out-of-Guild Specialist Human-Capital Depreciation & Productivity/Wage Scarring (v5.9 Default On)",
            "category": "Labor & Markets",
            "short": "Specialists (MEDICAL, ENG, TRADES, WHITE_COLLAR) unemployed or working outside their guild decay guild_proficiency by −2.5%/qtr down to a 0.60 floor (recovering +0.06/qtr once re-employed in-guild), directly scaling effective labor productivity and wage offers.",
            "plain": "When a doctor, engineer, tradesperson, or financial analyst spends years unemployed or doing informal gig work outside their specialty, their technical edge dulls. Under Skill Scarring, working-age specialists not employed inside their guild lose 2.5% of their proficiency every quarter (down to a 0.60 floor), reducing both their actual output and starting wage until they re-enter an in-guild job and rebuild proficiency (+0.06/qtr back up to 1.00).",
            "intuition": "Coupled with Gig Clearing, Skill Scarring creates a realistic trade-off: informal side work cushions survival income during recessions, but protracted detachment from formal skilled firms erodes human capital and slows post-recession productivity recovery.",
            "model_rule": "Active whenever enable_gig_clearing=True (False restores legacy +0.4%/qtr drift up to 1.50 bit-for-bit). At end of Step 8, working-age specialists (MEDICAL, ENG, TRADES, WHITE_COLLAR) employed inside GUILD_SECTORS[guild] recover guild_proficiency = min(1.0, guild_proficiency + 0.06); those out-of-guild decay guild_proficiency = max(0.60, guild_proficiency * 0.975). Directly scales Step 5 effective labor (eff_l) and Step 4 / _worker_current_wage offers for in-guild hires and poaching.",
            "formula": "Out-of-guild: prof' = max(0.60, 0.975 · prof)   |   In-guild: prof' = min(1.0, prof + 0.06)",
            "identifiers": ["guild_proficiency", "mean_guild_proficiency", "GUILD_SECTORS", "enable_gig_clearing"],
            "rules_anchor": "sec-citizens-labor",
            "rules_label": "Guild Apprenticeships & Skill Scarring",
            "sources": [
                src("clean_sfc_v5_3.py", r"c\.guild_proficiency = max\(0\.60", "Quarterly Specialist Skill Scarring"),
                src("clean_sfc_v5_2_patch.py", r"c\.guild_proficiency", "Proficiency-Scaled Wage Offers"),
            ],
            "findings": [
                "Experiment 9 (19 century worlds): Holds century-average specialist proficiency cleanly at 0.892 (T3) and 0.894 in both 1,000-adult (T5) and 3,000-adult (T6) v5.9 worlds (scale-invariant to 0.006!), replacing v5.8's drifting ceiling.",
            ],
            "reports": [rep("exp9_structural_realism_s2.html"), rep("macro_explorer_v53.html")],
            "chapters": [ch("ch04-first-principles"), ch("ch10-ngdp-gold-hub")],
            "related": ["Gig Clearing", "TFP", "MedTFP", "R&D"],
        },
        {
            "id": "Biological Fertility",
            "abbr": "Biological Fertility",
            "matches": ["Biological Fertility", "Biological Fertility Clock", "_bio_fertility_age_mult", "large_families_4plus_cnt", "enable_organic_dynamics", "Job-Switch Knowledge"],
            "ci": False,
            "full": "Smooth Biological Fertility Clock (Ages 18–46) & Luxury-Housing Large Families (4+ Kids) + Organic CapEx/Knowledge Spillovers (v5.9 Default On)",
            "category": "Demographics & Macro",
            "short": "Replaces the flat age 20–43 fertility box and hard 3-child ceiling with a smooth ages 18–46 biological curve peaking at 21–29 and uncapped 4+ child families whenever households hold spacious luxury housing, paired with smooth CapEx scaling and job-switching specialist knowledge spillovers.",
            "plain": "Previously, fertility was an artificial flat box (equal odds from age 20 to 43, zero at 44) with a rigid 3-child ceiling regardless of how big a family's home was. Biological Fertility replaces that box with a smooth biological clock over ages 18–46 (peaking in the 20s, tapering through the 30s, and declining smoothly across 40–46 to 0.03) and removes the 3-child cap whenever a household owns genuinely spacious luxury housing—allowing prosperous estates to raise 4+ children organically while preventing unrealistic late-life baby booms. Bundled under enable_organic_dynamics=True alongside smooth utilization-scaled firm CapEx (removing the binary 0.78 cliff) and 18% specialist knowledge spillovers when workers switch employers.",
            "intuition": "Eliminates arbitrary step-function cliffs across demographics, investment, and innovation so family size responds naturally to housing abundance and ideas travel between competing firms via mobile doctors, engineers, tradespeople, and analysts.",
            "model_rule": "Controlled by enable_organic_dynamics=True (False reproduces legacy 80..172 box, <3 kid cap, binary 0.78 CapEx cliff, and static diffusion bit-for-bit). _bio_fertility_age_mult(age_qtrs) spans 72..184q (ages 18–46): ramps 0.80→1.22 (18–21), peaks 1.22 (21–29), tapers 1.08→0.50 (30–39), drops 0.38→0.03 (40–46), 0 after 46. Households may add 4+ simultaneous dependents whenever effective_shelter >= 1.25 * (1.0 + 0.45 * (n_kids + 1)), modulated by 0.72 ** max(0, n_kids - 2). Step 8A scales CapEx smoothly via clamp((k_util - 0.62)/0.23, 0, 1) with proactive 0.50 boost on high-margin stock-outs when k_util >= 0.62. Specialists hired/poached transfer 18% of carried_know_val gap into same-sector firms (6% cross-sector for ENG).",
            "formula": "Fert(a): peak 1.22 (21–29) → 0.50 (39) → 0.03 (46)   |   4+ Kids if Shelter ≥ 1.25 · (1 + 0.45(n+1))   |   ΔKnow = 0.18 · gap",
            "identifiers": ["enable_organic_dynamics", "_bio_fertility_age_mult", "large_families_4plus_cnt", "job_switch_know_transfers_q", "carried_know_val"],
            "rules_anchor": "sec-citizens-demographics",
            "rules_label": "Biological Fertility, Luxury 4+ Kids & Organic Dynamics",
            "sources": [
                src("clean_sfc_v5_3.py", r"def _bio_fertility_age_mult", "_bio_fertility_age_mult() Biological Clock"),
                src("clean_sfc_v5_3.py", r"util_scale_capex =", "Smooth CapEx Utilization Scaling"),
                src("clean_sfc_v5_3.py", r"carried_know_sec", "Job-Switching Knowledge Spillovers"),
                src("explorer_v53.py", r"organicDynToggle", "Explorer Organic Dynamics Toggle"),
            ],
            "findings": [
                "Experiment 9 (19 century worlds): Alone (T4), transfers specialist know-how 6,219 times/century (p=0.0027***), lifts Mean TFP 6.71× → 7.95× (p=0.0799*) and Essentials-real GDP/adult +28% ($5,299 → $6,804), raises peak 4+ kid luxury families 3× (22 → 65, p=0.0877*), and moderates explosive population growth (6,187 → 3,366 souls, p=0.0259**).",
                "In full v5.9 (T5), drives 7,278 job-switch transfers (p=0.0016***) and 93 peak 4+ kid families (p=0.0290**); scales to 18,748 transfers and 185 peak 4+ kid families in the 3,000-adult town (T6).",
            ],
            "reports": [rep("exp9_structural_realism_s2.html"), rep("macro_explorer_v53.html")],
            "chapters": [ch("ch04-first-principles"), ch("ch10-ngdp-gold-hub")],
            "related": ["LE", "TFP", "CapEx", "R&D", "BEA Depreciation"],
        },
        {
            "id": "R&D Power",
            "abbr": "R&D Power",
            "matches": ["R&D Power", "R&D Speed", "R&D Power Multiplier", "rd_speed_mult", "rd_power_mult"],
            "ci": False,
            "full": "Calibrated Non-Rival R&D Speed Multiplier (v6.0 rd_speed_mult = 1.0 Default = Legacy 25% Power)",
            "category": "Real Economy",
            "short": "A calibrated innovation-speed dial (v6.0 rd_speed_mult, default 1.00 = legacy rd_power_mult 0.25; Explorer presets 0.5×, 1.0× Default, 1.5×, 2.0×) scaling how rapidly non-rival researcher effort pushes out firm technological frontiers under Jones (1995) difficulty.",
            "plain": "Once v5.8 switched to non-rival R&D (stopping the bug of dividing research output by firm capital stock), uncalibrated TFP multiplied 6.6×–8.6× over 100 years. Experiment 10 showed that 25% of that raw constant (~0.0050 base) matches real-world 20th-century Western economic history (~2×–5× TFP). In v6.0, that calibrated pace becomes the clean 1.0× default (rd_speed_mult=1.0), with intuitive presets from 0.5× (Half) up to 2.0× (Fast Biotech Frontier) and automatic backwards mapping for legacy rd_power_mult scripts.",
            "intuition": "Same endogenous research incentives, same direct doctor/engineer wages, and same Jones difficulty diminishing returns—now centered cleanly at 1.0× = realistic 20th-century innovation speed.",
            "model_rule": "In ClosedMacroEconomyV50._record_within_firm_rd(), whenever rd_divide_by_capital=False (v5.8+ default), delta_rd = (0.0050 * rd_speed_mult * last_rd_intensity) / (1.0 + 0.45 * intra_frontier[s]). Passing legacy rd_power_mult without rd_speed_mult auto-maps rd_speed_mult = 4.0 * rd_power_mult; rd_speed_mult == 4.0 preserves exact IEEE-754 v5.10 legacy parity. Wired across MacroEconomyV53, ControllableMacroEconomyV53 (--rd-speed-mult), InstrumentedPolicyEconomyV53, and explorer_v53.py (0.25–4.00 slider + 0.5×/1.0×/1.5×/2.0× presets).",
            "formula": "Δknow_rd = (0.0050 · rd_speed_mult · intensity) / (1 + 0.45 · frontier_s)   [1.0× = legacy 25%]",
            "identifiers": ["rd_speed_mult", "--rd-speed-mult", "rd_power_mult", "RD_FIXED_SCALE_NORM", "rdSpeedSlider"],
            "rules_anchor": "sec-firms-production",
            "rules_label": "Calibrated Non-Rival R&D Speed",
            "sources": [
                src("clean_sfc_v5_0.py", r"def _record_within_firm_rd", "_record_within_firm_rd() Calibrated R&D"),
                src("clean_sfc_v5_0.py", r"self\.rd_speed_mult:", "rd_speed_mult Parameter"),
                src("explorer_v53.py", r"rdSpeedSlider", "Explorer R&D Speed Slider"),
            ],
            "findings": [
                "Experiment 10 (30 century worlds): Calibrating to legacy 25% (= v6.0 1.0×) with Deep Futures hits 4.28× Mean TFP, 2.32× MedTFP, LE 78.1→91.1y—closely matching 20th-century Western economic history.",
                "Experiment 11 (24 century worlds): Under full v6.0 food resilience, sweeping R&D Speed 0.5× (V6) → 1.0× Default (V4) → 2.0× (V7) scales Mean TFP cleanly 3.12× → 5.21× → 9.13× (MedTFP 1.72× → 2.33× → 3.82×; LE 85.6y → 86.0y → 113.8y; Souls 3,598 → 5,129 → 6,609; Perish Spoilage 12.1% → 7.4% → 6.0% floor) while keeping famines <= 5.3q/century at every innovation pace.",
            ],
            "reports": [rep("exp11_v60_famine_resilience.html"), rep("exp10_rd_futures_century.html"), rep("exp8_structural_realism_s1.html"), rep("macro_explorer_v53.html")],
            "chapters": [ch("ch04-first-principles"), ch("ch10-ngdp-gold-hub")],
            "related": ["R&D", "TFP", "MedTFP", "FarmTFP", "LE", "Deep Grain Futures", "Cold-Chain Spoilage"],
        },
        {
            "id": "Deep Grain Futures",
            "abbr": "Deep Grain Futures",
            "matches": ["Deep Grain Futures", "Deep Uncapped Futures", "Joseph-in-Egypt", "enable_deep_futures", "merchant_grain_qtrs_cover", "futures_open_backlog_u", "merchant_grain_sell_markup"],
            "ci": False,
            "full": "Built-In Deep Multi-Quarter Uncapped Grain Futures & Leveraged Warehouse Market (v6.0 Default)",
            "category": "Real Economy",
            "short": "Permanent built-in v6.0 commodity-market engine (enable_deep_futures=True default; init_merchant_grain_qtrs=0.85) providing 3.0-quarter strategic reserves, 70%-LTV bank inventory credit, a 1–4 quarter forward curve (40% upfront advances), uncapped shortage scarcity clearing, and household crisis liquidity.",
            "plain": "In Stage-1 Grain Futures, merchants faced an artificial 1.00×–1.04× selling-price cap, could only contract 1 quarter ahead, and were limited to 40% of idle cash—causing merchants to lose $1.9M–$4.4M/century holding grain and limiting reserves to ~0.65 quarters of town food. Deep Grain Futures—promoted in v6.0 to a permanent built-in default seeded with 0.85 quarters of initial commercial grain stock—lets solvent commodity dealers borrow bank warehouse loans to stockpile up to 3 full quarters of town grain during bumper years, lock 1–4 quarter forward contracts with 40% upfront cash advances to farms, and sell into droughts at an uncapped scarcity clearing price while cash-short households liquidate T-bills/bonds or borrow emergency subsistence credit.",
            "intuition": "Genuine intertemporal speculation turns chronic famine insurance into a profitable business—dramatically slashing physical famines and providing the commercial backbone beneath v6.0's biological & social food-resilience buffers.",
            "model_rule": "Default ON in v6.0 (enable_grain_futures=True, enable_deep_futures=True, init_merchant_grain_qtrs=0.85; CLI/script overrides still reproduce Stage-1 and v5.10 bit-for-bit). Raises target town grain reserves from 0.65q to 3.0q; lets solvent FINANCE_BIZ dealers take collateralized bank warehouse loans (up to 70% LTV, 2.2× equity cap, respecting bank CAR/RRR via zero-sum _create_loan) in Step 4A (advances), Step 5B (harvest settlement), and Step 7.3 (bumper-harvest stockpiling). Opens multi-quarter forward contracts across maturities h ∈ {0,1,2,3} (up to 60% quarterly staple harvest, 40% upfront cash advance). In Step 7.1, quotes uncapped scarcity clearing scarcity_mult = 1 + 2.8d + 4.5d² + 1.2·depl·d while malnourished households liquidate T-bills/corporate bonds or take emergency credit. Exact $0.00 SFC drift.",
            "formula": "scarcity_mult = 1 + 2.8d + 4.5d² + 1.2·depl·d   |   h ∈ {0..3}q (40% adv)   |   Init = 0.85q · TownSub   |   Target = 3.0q",
            "identifiers": ["enable_deep_futures", "init_merchant_grain_qtrs", "merchant_grain_qtrs_cover", "futures_open_backlog_u", "merchant_grain_sell_markup", "merchant_grain_profit_k"],
            "rules_anchor": "sec-firms-production",
            "rules_label": "Built-In Deep Uncapped Multi-Quarter Grain Futures",
            "sources": [
                src("clean_sfc_v5_3.py", r"deep_fut_on =", "Step 4A: 1–4Q Forward Book & 70%-LTV Credit"),
                src("clean_sfc_v5_3.py", r"deep_scarcity_mult_71 =", "Step 7.1: Uncapped Scarcity Clearing Curve"),
                src("clean_sfc_v5_3.py", r"merchant_grain_qtrs_cover_tel =", "Warehouse Cover & Backlog Telemetry"),
                src("explorer_v53.py", r"Deep Grain Futures: Built-In", "Explorer Built-In Deep Futures Badge"),
            ],
            "findings": [
                "Experiment 10 (30 century worlds): Slashes total famines −57.0% vs. Stage-1 (65.2→28.0q, p=0.0011***) and physical supply famines −63.2% (p=0.0009***) with zero entitlement-famine spike (p=0.473), swinging merchant P&L to +$8.9M/century (p<0.0001***) and lifting Year-100 souls +1,825 (p=0.0002***).",
                "Experiment 11 (24 century worlds): Adding 0.85q initial commercial warehouses + v6.0 natural buffers eliminates Decade 1–2 bootstrap famines completely (19.3→0.0q, p=0.0293**) and cuts century famines another −84.5% (34.3→5.3q in V4; 0.0q in V5 with Targeted Relief).",
            ],
            "reports": [rep("exp11_v60_famine_resilience.html"), rep("exp10_rd_futures_century.html"), rep("exp8_structural_realism_s1.html"), rep("macro_explorer_v53.html")],
            "chapters": [ch("ch05-malthus-grain"), ch("ch10-ngdp-gold-hub")],
            "related": ["Grain Futures", "Entitlement Famine", "R&D Power", "Livestock Buffer", "Heirloom Gardens", "Cold-Chain Spoilage", "Wild Foraging"],
        },
        {
            "id": "Entitlement Famine",
            "abbr": "Entitlement Famine",
            "matches": ["Entitlement Famine", "Entitlement Famines", "Supply Famine", "Supply Famines", "entitlement_famine_flag", "supply_famine_flag"],
            "ci": False,
            "full": "Sen Entitlement (Affordability) Famine vs. Physical Food-Supply Famine",
            "category": "Demographics",
            "short": "Separates quarters where average town nutrition falls below 0.85 into physical Supply Famines (total farm + warehouse food < town subsistence) versus Sen Entitlement Famines (adequate physical food exists in town, but prices or low liquidity block households from buying it).",
            "plain": "Amartya Sen (1981) famously showed that famines can happen even when warehouses hold enough grain—if sudden price spikes or collapsed wages strip poor households of purchasing power ('entitlement failure'). Tracking Supply Famines and Entitlement Famines separately lets Macro-Sim test whether removing price caps on grain merchants creates affordability famines and how extended-family kin sharing, seasonal food-for-work, wild foraging, and optional targeted relief close every remaining gap.",
            "intuition": "A Supply Famine means the granary is genuinely empty; an Entitlement Famine means grain is sitting on the shelf, but families cannot afford the asking price.",
            "model_rule": "Pure read-only quarterly diagnostic (zero behavioral impact when logged). At the start of Step 7.1 shopping, supply_famine_flag = (total_farm_food_avail + total_merchant_grain) < town_sub_food_u. After Step 7.1 nutrition accounting (and v6.0 foraging, extended-family kin sharing, and optional targeted relief), entitlement_famine_flag = (mean_nutrition < 0.85) and (not supply_famine_flag).",
            "formula": "SupplyFam = (FarmFood + MerchGrain < TownSub)   |   EntitlementFam = (MeanNutr < 0.85) ∧ ¬SupplyFam",
            "identifiers": ["entitlement_famine_flag", "supply_famine_flag", "mean_nutrition", "town_sub_food_u"],
            "rules_anchor": "sec-firms-production",
            "rules_label": "Supply vs. Entitlement Famine Decomposition",
            "sources": [
                src("clean_sfc_v5_3.py", r"supply_famine_flag_71 =", "Step 7.1 Physical Supply Famine Flag"),
                src("clean_sfc_v5_3.py", r"entitlement_famine_flag_tel =", "Entitlement Famine Diagnostic"),
            ],
            "findings": [
                "Experiment 10 (30 century worlds): Deep Uncapped Futures cuts physical supply famines −63.2% vs. Stage-1 (p=0.0009***) while keeping entitlement famines flat (p=0.473).",
                "Experiment 11 (24 century worlds): v6.0 natural/private buffers (V4) cut supply famines 26.0→3.3q and entitlement famines 8.3→2.0q (p=0.0696*); adding optional Targeted Food Relief (V5) drives BOTH supply and entitlement famines to 0.0q across all 3 century worlds (0/1,200 quarters).",
            ],
            "reports": [rep("exp11_v60_famine_resilience.html"), rep("exp10_rd_futures_century.html"), rep("macro_explorer_v53.html")],
            "chapters": [ch("ch05-malthus-grain"), ch("ch10-ngdp-gold-hub")],
            "related": ["Deep Grain Futures", "Livestock Buffer", "Heirloom Gardens", "Wild Foraging", "Targeted Food Relief", "Gini", "LE"],
        },
        {
            "id": "Livestock Buffer",
            "abbr": "Livestock Buffer",
            "matches": ["Livestock Buffer", "Livestock Herds", "Emergency Slaughter", "Feed-Grain Diversion", "enable_v60_livestock", "livestock_head", "livestock_slaughter_meat_u", "feed_grain_diverted_u"],
            "ci": False,
            "full": "Livestock Herds, Milk/Wool Joint Production, Feed-Grain & Vice Diversion, and Emergency Slaughter (v6.0)",
            "category": "Real Economy",
            "short": "Biological food-storage capital on FOOD farms (enable_v60_livestock=True default): in normal quarters herds eat surplus staple grain to breed and produce milk & B2B wool; in droughts farms cut feed grain & vice brewing and slaughter excess herd above a 25% breeding nucleus into emergency meat.",
            "plain": "Historically, livestock acted as a living 'walking granary' and caloric shock absorber. In good harvests, feeding surplus grain to cattle and sheep builds biological capital that yields steady dairy protein and wool for textile mills. When a drought hits and food prices jump, cutting grain feed instantly redirects 3×–5× more human calories straight back to the bread market, while counter-cyclical slaughter converts herd inventory into high-calorie meat before breeding stocks naturally rebuild in the following bumper years.",
            "intuition": "Animals turn cheap bumper-year grain into milk, wool, and a living emergency meat reserve—giving the food system elastic biological capacity without needing infinite concrete silos.",
            "model_rule": "Active when enable_v60_livestock=True (default ON in v6.0; False for bit-exact v5.10 parity). Seeded at t=0 across FOOD firms (~0.55 head/adult proportional to land, carrying capacity max_herd = 0.65 * eff_farm_land; strictly 0.0 on non-FOOD firms and conserved on liquidation/M&A). Normal times (cur_rfp <= 1.20 * bench_rfp and no shortage): farms feed feed_u = min(0.20 * food_staple_inv, 0.14 * head), herds grow +4%–7%/qtr toward carrying capacity, adding 0.18 * head milk to food_perish_inv and selling 0.12 * head wool to solvent TEXTILES firms via zero-sum _transfer. Drought/spike (>1.20× RFP or shortage): feed drops to 0, vice-goods brewing/labor diversion dials back, and farms slaughter 15%–30% of herd above a 25% breeding nucleus, adding 2.4 * slaughter_head units of meat into food_perish_inv.",
            "formula": "Normal: Milk = 0.18·H, Wool = 0.12·H, Feed ≤ 0.14·H   |   Drought: Feed = 0, Meat = 2.4 · Slaughter(H > 0.25·H_max)",
            "identifiers": ["enable_v60_livestock", "livestock_head", "livestock_milk_u", "livestock_slaughter_meat_u", "feed_grain_diverted_u", "wool_rev_k"],
            "rules_anchor": "sec-firms-production",
            "rules_label": "Livestock Herds, Feed Diversion & Emergency Slaughter",
            "sources": [
                src("clean_sfc_v5_0.py", r"livestock_head: float = 0\.0", "FirmV5 livestock_head State"),
                src("clean_sfc_v5_3.py", r"# 5A-ii\. Livestock Herds:", "Step 5A-ii: Breeding, Milk, Wool & Drought Slaughter"),
                src("explorer_v53.py", r"v60LivestockToggle", "Explorer Livestock Buffer Toggle"),
            ],
            "findings": [
                "Experiment 11 (24 century worlds): Alone (V1), sustains ~846 head on average, produces 58,683u of milk and $3,783k of B2B textile wool, diverts 3,975u of feed grain and 8,777u of emergency slaughter meat during spikes, cuts physical supply famines 26.0→19.0q, and raises Year-100 base-year real output/adult +86% (659→1,226) and LE 89.9→94.3y.",
                "In full v6.0 (V4), livestock combines with Cold-Chain Spoilage (preserving fresh milk and slaughter meat at 7.4%/qtr spoilage instead of 25%) and Heirloom Gardens to deliver 55,049u milk, 8,354u emergency meat, and $5,005k wool over 100 years.",
            ],
            "reports": [rep("exp11_v60_famine_resilience.html"), rep("macro_explorer_v53.html")],
            "chapters": [ch("ch05-malthus-grain"), ch("ch10-ngdp-gold-hub")],
            "related": ["Heirloom Gardens", "Cold-Chain Spoilage", "Deep Grain Futures", "Wild Foraging", "Entitlement Famine"],
        },
        {
            "id": "Heirloom Gardens",
            "abbr": "Heirloom Gardens",
            "matches": ["Heirloom Gardens", "Heirloom Garden", "Heirloom Food", "enable_v60_heirloom", "heirloom_share", "heirloom_converted", "heirloom_remediation_qtrs", "heirloom_food_u"],
            "ci": False,
            "full": "Dual Food-Luxury Heirloom Gardens with Emergency Market Conversion & 1-Quarter Remediation (v6.0)",
            "category": "Real Economy",
            "short": "Dedicated 18% farm share (enable_v60_heirloom=True default) producing labor-intensive luxury heirloom food (2× labor cost, strictly no FarmTFP R&D benefit) that grants dual nutrition + luxury + health utility in normal times, converts immediately to market food in droughts (>=1.28× RFP), and requires 1 quarter of remediation to switch back.",
            "plain": "Wealthy economies devote substantial farmland and labor to artisanal, organic, and heirloom foods—costing much more labor per calorie without benefiting from industrial monoculture R&D, yet prized by prosperous households as both food and a health-enhancing luxury. During a severe food-price spike, that luxury agricultural capacity acts as a huge latent calorie reserve: farms convert heirloom acreage directly into standard market food, then take a full quarter of soil/crop remediation when prices normalize before resuming premium heirloom production.",
            "intuition": "Artisanal luxury gardens give prosperous economies a productive use for surplus farm labor in good times—and an immediately convertible land & labor buffer when droughts strike.",
            "model_rule": "Active when enable_v60_heirloom=True (default ON in v6.0; False for bit-exact v5.10 parity). FOOD firms allocate heirloom_share = 0.18 of capacity at 2× labor cost per unit (0.50× labor productivity) and strictly tfp = 1.0 (no FarmTFP benefit). In Heirloom Mode, prosperous households buy heirloom_inv at market-clearing luxury premium heirloom_price_cents—earning 1-for-1 nutrition, direct luxury comfort (lux_per_eq), AND a +0.015/qtr health bonus. When cur_rfp >= 1.28 * bench_rfp or farm shortage occurs, heirloom_converted flips True to produce standard food_perish_inv (at 2× labor, tfp = 1.0); once cur_rfp <= 1.05 * bench_rfp with no shortage, farms enter heirloom_remediation_qtrs = 1 (1 full quarter producing standard food/remediating) before resuming premium heirloom food.",
            "formula": "Heirloom Mode: 2× labor, TFP=1.0, Dual(Nutr + Lux + 0.015 Health)   |   Convert ≥ 1.28× RFP   |   Remediate 1q ≤ 1.05× RFP",
            "identifiers": ["enable_v60_heirloom", "heirloom_share", "heirloom_converted", "heirloom_remediation_qtrs", "heirloom_food_u", "heirloom_price_usd"],
            "rules_anchor": "sec-firms-production",
            "rules_label": "Heirloom Gardens, Conversion & 1Q Remediation",
            "sources": [
                src("clean_sfc_v5_0.py", r"heirloom_converted: bool = False", "FirmV5 Heirloom Garden State"),
                src("clean_sfc_v5_3.py", r"# 5A-i\. Heirloom Gardens:", "Step 5A-i: Heirloom Production, Conversion & Remediation"),
                src("explorer_v53.py", r"v60HeirloomToggle", "Explorer Heirloom Gardens Toggle"),
            ],
            "findings": [
                "Experiment 11 (24 century worlds): Paired with Cold-Chain Spoilage (V2), heirloom gardens produce 41,780u of premium dual-utility food over 100 years, convert into emergency market calories in 112 farm-quarters (9 remediations), cut physical supply famines 26.0→15.0q, and raise Essentials-real GDP/adult 2.4× ($2,421→$5,856).",
                "In full v6.0 (V4), heirloom gardens produce 44,079u/century with 151 emergency conversion farm-quarters and 16 remediations, scaling cleanly across 0.5× (49,256u) to 2.0× (51,070u) R&D speeds.",
            ],
            "reports": [rep("exp11_v60_famine_resilience.html"), rep("macro_explorer_v53.html")],
            "chapters": [ch("ch05-malthus-grain"), ch("ch10-ngdp-gold-hub")],
            "related": ["Livestock Buffer", "Cold-Chain Spoilage", "FarmTFP", "Deep Grain Futures", "LE"],
        },
        {
            "id": "Cold-Chain Spoilage",
            "abbr": "Cold-Chain Spoilage",
            "matches": ["Cold-Chain Spoilage", "Cold Chain", "Cold-Chain", "enable_v60_cold_chain", "spoil_food_perish_eff", "spoil_food_perish_pct"],
            "ci": False,
            "full": "Endogenous Consumer-Durables & Engineering Cold-Chain Perishable Food Spoilage Reduction (v6.0)",
            "category": "Real Economy",
            "short": "Perishable food spoilage (enable_v60_cold_chain=True default) starts at 25.0%/qtr at t=0 and declines smoothly toward a 6.0%/qtr floor as LUXURY consumer-durables and MACHINERY engineering R&D invent refrigeration and canning.",
            "plain": "Before canning, icehouses, and electric refrigeration, roughly a quarter of fresh produce, dairy, and meat spoiled every season—forcing pre-industrial towns to rely almost exclusively on dry grain. In v6.0, as consumer-durables (LUXURY) and engineering (MACHINERY) technology advances, quarterly perishable food spoilage drops endogenously across both farm cold storage and household refrigerators, directly compounding the food-security payoff of livestock milk/meat and fresh crops.",
            "intuition": "Better appliances and engineering don't just make nicer gadgets—they preserve fresh milk, meat, and produce from rotting before families can eat them.",
            "model_rule": "Active when enable_v60_cold_chain=True (default ON in v6.0; False keeps fixed 25.0%/qtr for bit-exact v5.10 parity). Every quarter computes dur_tech = max(0.0, intra_frontier['LUXURY'] + 0.50 * intra_frontier['MACHINERY'] + 0.50 * pub_cross_base['LUXURY']) and updates self.spoil_food_perish_eff = max(0.12, 0.25 / (1.0 + 0.225 * dur_tech)) (tuned to half the original Exp 11 slope so fresh perishables retain a realistic 12%/qtr floor — 4× dry grain's 3%/qtr), applied identically to FirmV5.spoil_food() (farm food_perish_inv & heirloom_inv) and household pantry_perish spoilage. Logged quarterly via spoil_food_perish_pct.",
            "formula": "spoil_perish(t) = max(6.0%,  25.0% / (1 + 0.45 · dur_tech))",
            "identifiers": ["enable_v60_cold_chain", "spoil_food_perish_eff", "spoil_food_perish_pct", "SPOIL_FOOD_PERISH"],
            "rules_anchor": "sec-firms-production",
            "rules_label": "Consumer-Durables Cold-Chain Spoilage",
            "sources": [
                src("clean_sfc_v5_3.py", r"self\.spoil_food_perish_eff =", "Quarterly Cold-Chain Spoilage Update"),
                src("clean_sfc_v5_0.py", r"def spoil_food", "FirmV5.spoil_food() Dynamic Perish Decay"),
                src("explorer_v53.py", r"v60ColdChainToggle", "Explorer Cold-Chain Toggle"),
            ],
            "findings": [
                "Experiment 11 (24 century worlds): Slashes Year-100 perishable food spoilage from 25.0% → 7.4%/qtr in full v6.0 (V4, t=−44.81, p=0.0005***) and 25.0% → 8.3%/qtr in V2 (p=0.0051***).",
                "Tracks innovation pace monotonically: declines to 12.1%/qtr under slow 0.5× R&D (V6), 7.4%/qtr at calibrated 1.0× default (V4), and hits the 6.0%/qtr fresh-produce floor under fast 2.0× R&D (V7, p<0.0001***).",
            ],
            "reports": [rep("exp11_v60_famine_resilience.html"), rep("macro_explorer_v53.html")],
            "chapters": [ch("ch05-malthus-grain"), ch("ch10-ngdp-gold-hub")],
            "related": ["Livestock Buffer", "Heirloom Gardens", "R&D Power", "Staple Pantry", "TFP"],
        },
        {
            "id": "Wild Foraging",
            "abbr": "Wild Foraging",
            "matches": ["Wild Foraging", "Foraging Commons", "Food-for-Work", "Kin Sharing", "enable_v60_social_forage", "foraging_food_u", "ffw_food_u", "kin_food_transfers_cnt"],
            "ci": False,
            "full": "High-Correlation (ρ=0.82) Shocks, Wild Foraging Commons, Seasonal Food-for-Work & Extended-Family Kin Sharing (v6.0)",
            "category": "Demographics",
            "short": "Decentralized ecological & social resilience stack (enable_v60_social_forage=True default): combines ρ=0.82 correlated farm weather shocks with in-kind seasonal harvest Food-for-Work, diminishing-returns wild fisheries/foraging commons, and extended-family (parent_id) kin grain/cash transfers (omniscient stranger charity removed).",
            "plain": "Even before modern welfare states, real towns did not sit passively and starve when cash markets froze. Unemployed workers took seasonal harvest shifts paid directly in food (bypassing cash-in-advance bottlenecks); distressed families fished or foraged an uncorrelated wild commons (inefficient in boom times, life-saving in droughts); and living parents, adult children, and siblings shared pantry grain or emergency cash via parent_id family ties—all operating under realistic ρ=0.82 regional farm weather shocks without requiring omniscient wealthy strangers to see every hungry household.",
            "intuition": "Decentralized physical & extended-family coping mechanisms eliminate cash-constraint and acute-tail famines organically—without printing money, omniscient charity, or rigid central control.",
            "model_rule": "Active when enable_v60_social_forage=True (default ON in v6.0; False for bit-exact v5.10 parity). (1) Farm harvests draw ρ=0.82 correlated weather shocks z_f = 0.82·z_common + sqrt(1−0.82²)·z_idio_f. (2) During tight food quarters (>=1.20× RFP or shortage), FOOD firms with spare capacity accept unemployed adults for in-kind harvest Food-for-Work paid directly into household pantries. (3) Unemployed low-runway (<1.5q) or residual malnourished (<0.80 nutrition) adults forage an uncorrelated diminishing-returns commons: yield = 0.65 / sqrt(1 + n_foragers / commons_cap). (4) Before Step 7 mortality checks, living parents, adult children, and siblings share surplus pantry_staple or transfer emergency food cash (_transfer). Omniscient stranger private charity has been removed (private_charity_k == 0.0). Exact $0.00 SFC drift.",
            "formula": "z_f = 0.82·z_c + 0.572·z_i   |   Forage = 0.65 / √(1 + n / cap)   |   Extended-Family (parent_id) Kin Pantry/Cash",
            "identifiers": ["enable_v60_social_forage", "foraging_food_u", "ffw_food_u", "kin_food_transfers_cnt"],
            "rules_anchor": "sec-firms-production",
            "rules_label": "Foraging Commons, Seasonal Food-for-Work & Extended-Family Kin Sharing",
            "sources": [
                src("clean_sfc_v5_3.py", r"# 5A-iii\. Flexible Seasonal Harvest Food-for-Work", "Step 5A-iii: In-Kind Seasonal Food-for-Work"),
                src("clean_sfc_v5_3.py", r"# Pass 7A-v6\.0 Natural Social & Ecological Food Resilience Buffers", "Step 7A-v6.0: Wild Foraging & Extended-Family Kin Sharing"),
                src("explorer_v53.py", r"v60SocialForageToggle", "Explorer Kin / Forage / FFW Toggle"),
            ],
            "findings": [
                "Experiment 11 (24 century worlds): Alone with 0.85q initial grain stock (V3), this decentralized social/foraging stack is the single largest famine killer—slashing total famines −91.3% (34.3→3.0q, p=0.0643*), eliminating Decade 1–2 famines (19.3→0.0q, p=0.0293**) and entitlement famines (8.3→0.0q, p=0.0741*), lifting souls +1,435 (3,792→5,226), and cutting bank failures −50% (9.3→4.7).",
                "Experiment 12 (27 century worlds, omniscient private charity completely stripped out, private_charity_k == $0.00k everywhere): Extended-family kin sharing (958–12,787 transfers/century) plus wild foraging, FFW, and v6.0 natural buffers still hold Decade 1–2 famines at 0.0q in 8 of 9 tax cells and keep century famines to just 4.6q mean across all 27 worlds.",
            ],
            "reports": [rep("exp12_rent_evasion_flat_tax.html"), rep("exp11_v60_famine_resilience.html"), rep("macro_explorer_v53.html")],
            "chapters": [ch("ch05-malthus-grain"), ch("ch10-ngdp-gold-hub")],
            "related": ["Entitlement Famine", "Targeted Food Relief", "Livestock Buffer", "Deep Grain Futures", "SFC"],
        },
        {
            "id": "Targeted Food Relief",
            "abbr": "Targeted Food Relief",
            "matches": ["Targeted Food Relief", "Emergency Food Relief", "Food Relief", "enable_targeted_food_relief", "targeted_food_relief_k"],
            "ci": False,
            "full": "Optional Means-Tested Public Emergency Food Vouchers (enable_targeted_food_relief, Default OFF)",
            "category": "Fiscal Policy",
            "short": "A toggleable Modern State fiscal safety net (enable_targeted_food_relief, default OFF) where Treasury pays means-tested emergency food vouchers strictly to households STILL below 0.80 nutrition after markets, wild foraging, and extended-family kin sharing—funded cleanly out of Treasury TSA under hard-budget rules ($0.00 SFC).",
            "plain": "Grouped under Modern State Features (Default: Off) — policies requiring standing state bureaucracies or individual-need reporting/surveillance. Macro-Sim keeps Targeted Food Relief OFF by default so researchers can first see how far pure decentralized market, biological, and extended-family buffers go on their own (keeping century famines to ~4.6–5.3q). Turning it ON tests the marginal fiscal cost and impact of a strictly last-resort, means-tested public food voucher aimed solely at households who still fall short of subsistence after every private mechanism has run.",
            "intuition": "Because natural and extended-family buffers already handle ~85% of the crisis load, a strictly means-tested last-resort food voucher costs a tiny fraction of GDP yet closes the final residual tail to zero famines.",
            "model_rule": "Active only when enable_targeted_food_relief=True (default False). Runs in Step 7A-Relief strictly after market shopping, wild foraging, and extended-family kin sharing: identifies any living citizen still at nutrition < 0.80, buys emergency staple/perishable food up to subsistence via zero-sum Treasury TSA disbursement (_gov_pay) strictly bounded by available TSA under normal hard-budget constraints (zero Fed monetization when fed_backstop=False). Logged quarterly via targeted_food_relief_k.",
            "formula": "Voucher_i = min(TSA_avail,  p_food · max(0, sub_i − nutr_i))   strictly for nutr_i < 0.80 post-private",
            "identifiers": ["enable_targeted_food_relief", "--enable-targeted-food-relief", "targeted_food_relief_k", "v60FoodReliefToggle"],
            "rules_anchor": "sec-firms-production",
            "rules_label": "Optional Targeted Means-Tested Food Relief",
            "sources": [
                src("clean_sfc_v5_3.py", r"# Pass 7A-Relief:", "Step 7A-Relief: Hard-Budget Means-Tested Vouchers"),
                src("explorer_v53.py", r"v60FoodReliefToggle", "Explorer Targeted Food Relief Toggle"),
            ],
            "findings": [
                "Experiment 11 (24 century worlds): Adding Targeted Food Relief on top of full v6.0 (V5 vs V4) costs only $125.6k cumulative over 100 years (~$1.26k/yr, leaving Year-100 PubDebt/GDP at 0.0% in all 3 seeds!) yet drives BOTH supply and entitlement famines to absolute 0.0 across all 1,200 quarters (3/3 century worlds, −34.3q vs V0, p=0.0380**).",
                "V5 also boosts Year-100 Mean TFP to 5.86×, MedTFP to 2.73×, Essentials-real GDP/adult to $6,373, LE to 96.0y (vs 86.0y in V4), and lowers Year-100 Wealth Gini from 0.463 → 0.357.",
            ],
            "reports": [rep("exp11_v60_famine_resilience.html"), rep("macro_explorer_v53.html")],
            "chapters": [ch("ch10-ngdp-gold-hub")],
            "related": ["Entitlement Famine", "Wild Foraging", "Livestock Buffer", "UBI", "SFC", "TSA"],
        },
        {
            "id": "Rent Tax Evasion",
            "abbr": "Rent Tax Evasion",
            "matches": ["Rent Tax Evasion", "Rent Tax Cheating", "enable_rent_tax_evasion", "rent_evaded_share_pct", "rent_tax_lost_k", "rent_evasion_fines_k", "landlord_marg_tax_avg_pct"],
            "ci": False,
            "full": "Endogenous Tenant-Landlord Cash-Under-the-Table Rent Tax Cheating & Stochastic Audits (enable_rent_tax_evasion)",
            "category": "Fiscal Policy",
            "short": "Toggleable Allingham–Sandmo landlord tax compliance mechanism (enable_rent_tax_evasion, default OFF; CLI --rent-tax-evasion): landlords compare their exact finite-difference marginal bracket rate against random police/registry audits (2.5× fine) plus 6% collusion cost; when profitable, landlord & tenant split savings via an off-the-books cash rent discount (up to 18%) at exact $0.00 SFC drift.",
            "plain": "Unlike formal firm payroll where taxes are easily withheld at the source, residential rent is paid person-to-person—creating a natural collusion incentive when wealthy landlords face steep top marginal income tax brackets. If the landlord's marginal tax savings exceed expected audit penalties plus cash-collusion friction, the landlord offers the tenant a cash-under-the-table rent discount so both parties cooperate to keep the payment off the tax books, unless caught by a random audit.",
            "intuition": "Steep top income tax brackets amplify the payoff to informal collusion: at a 43%–67% marginal rate, hiding rent pays far more than at a 23% flat rate, eroding realized progressivity and compounding rentier wealth.",
            "model_rule": "Active when enable_rent_tax_evasion=True (default False for clean baseline parity). In Step 7A, each landlord computes exact finite-difference marginal tax rate m_ll = [progressive_tax(est_gross + rent) − progressive_tax(est_gross)] / rent at their actual taxable bracket (step6_non_rent_gross + last_gross_cents). Audit probability p_audit = min(0.22, 0.04 + 0.08·police_ratio_now) with 2.5× evaded-tax penalty and collusion_cost = 0.06 gives net_gain = m_ll − 2.5·p_audit·m_ll − 0.06. When net_gain > 0, collusion occurs with smooth probability p_cheat = min(0.95, 1 − exp(−5.5·net_gain)): tenant receives discount disc = min(0.18, 0.30·net_gain), pays rent_eff = rent·(1 − disc) via zero-sum _transfer, rent_eff is NOT added to ll_c.last_gross_cents, and with probability p_audit Treasury collects min(deposit, 2.5·rent_eff·m_ll) via zero-sum _collect_tax ($0.00 SFC). Read-only quintile telemetry tracks true gross income (reported + evaded) so Q5−Q1 measures true realized progressivity erosion.",
            "formula": "net_gain = m_ll·(1 − 2.5·p_audit) − 0.06   |   p_cheat = min(0.95, 1 − e^(−5.5·net_gain))   |   disc = min(0.18, 0.30·net_gain)",
            "identifiers": ["enable_rent_tax_evasion", "--rent-tax-evasion", "rent_evaded_share_pct", "rent_tax_lost_k", "rent_evasion_fines_k", "landlord_marg_tax_avg_pct", "rentEvasionToggle"],
            "rules_anchor": "sec-citizens-consumption",
            "rules_label": "Progressive Taxes & Endogenous Rent Tax Cheating",
            "sources": [
                src("clean_sfc_v5_3.py", r"if self\.enable_rent_tax_evasion:", "Step 7A: Endogenous Tenant-Landlord Rent Tax Cheating"),
                src("explorer_v53.py", r"rentEvasionToggle", "Explorer Rent Tax Cheating Toggle"),
            ],
            "findings": [
                "Experiment 12 (27 paired century worlds, Clean v6.0 without omniscient private charity): Evaded rent escalates steeply with bracket slope—42.3% at 35% Flat (turning Q5−Q1 regressive −0.08pp p=0.0019***, Tax/GDP −2.43pp p=0.0033***), 61.0% at 35% Std (Mean TFP −0.61× p=0.042**, Avg Gini +0.030 p=0.012**), 70.6% at 35% Steep ($1,539k lost vs $452k fines, Real UBI −$46.6 p=0.0034***, Top-1% +7.01pp p=0.043**, TFP −2.60× p=0.087*), and 85.6% at 55% Steep (Tax/GDP −8.09pp p=0.032**, 10.7% tenant discount share).",
                "Horse Race: At 35% tax, Source-Withheld Flat (R4) beats Cheated Steep (R3) on Mean TFP (+1.28× p=0.0007***), MedTFP (+0.46× p=0.053*), Period LE (+6.1y, 100.4y vs 94.3y, p=0.053*), Essentials GDP (+$3,596 p=0.073*), and Year-100 Gini (0.403 vs 0.472), though collecting −10.09pp less Tax/GDP (p=0.008***). At 55% tax, Cheated Steep (R7) still outperforms 55% Flat Honest (R8) on Tax/GDP (+15.79pp p=0.027**), UBI (+$80.9 p=0.058*), and Avg Gini (−0.060 p=0.061*) because non-rent top-bracket tax still funds huge debt-free UBI while 55% Flat taxes Q1 at 36.2%.",
            ],
            "reports": [rep("exp12_rent_evasion_flat_tax.html"), rep("exp7_tax_progressivity.html"), rep("macro_explorer_v53.html")],
            "chapters": [ch("ch07-fiscal-ubi-optionc"), ch("ch10-ngdp-gold-hub")],
            "related": ["Tax Progressivity", "Gini", "UBI", "Gig Clearing", "SFC", "TSA"],
        },
        {
            "id": "Perceived CAR",
            "abbr": "Perceived CAR",
            "matches": ["Perceived CAR", "bank_reported_car", "bank_car_report_rmse_pp", "_perceived_bank_car", "enable_realistic_visibility", "Realistic Visibility"],
            "ci": False,
            "full": "Lagged & Noisy Public Bank Solvency Perception + Live Market Stress Signals (v6.1)",
            "category": "Banking & Credit",
            "short": "Under v6.1 Realistic Visibility (enable_realistic_visibility=True default), depositors and Gold-Standard coin hoarders observe 4-quarter lagged/noisy bank_reported_car (±1.5 pp noise + +0.6 pp weak-bank window-dressing) updated immediately by live public failure/receivership events and desperation deposit-rate spreads (>150 bp above median)—never real-time omniscient bank books.",
            "plain": "In the real world, depositors cannot see a bank's live mark-to-market balance sheet every afternoon. Without paid quarterly examiners, banks publish annual accounting statements that can be stale or mildly window-dressed when capital gets thin. Depositors only realize trouble immediately when a bank publicly enters FDIC receivership, suffers a recent failure/bail-in, or begins offering suspiciously desperate deposit rates far above peers to stem reserve withdrawals.",
            "intuition": "Delayed accounting disclosure creates sudden confidence cliffs (SVB-style delayed runs) when hidden capital erosion finally surfaces—while live market stress signals prevent depositors from staying completely blind after a public failure.",
            "model_rule": "In _perceived_bank_car(bank), when enable_realistic_visibility=False the simulator returns exact _bank_car(bank) bit-for-bit (v6.0 parity). When True: (1) starts from bank_reported_car[b] (updated every 4q with N(0, 1.5pp) noise + +0.6pp window-dressing when actual CAR < 9% unless Bank Audits are ON); (2) if bank is in FDIC receivership or failed within the past 4q (bank_last_fail_q >= q − 4), clamps immediately to min(rep_car, max(0, actual_car)); (3) if r_dep(b) − median_r_dep > 150 bp, docks perceived CAR by 1.5× excess spread. Used in depositor logit choice, bank switching, and Gold-Standard coin hoarding (never replacing true legal solvency checks in _resolve_bank_if_failed). Voluntary dealer T-bill sales also enforce Held-to-Maturity (HTM) solvency.",
            "formula": "CAR_perc = max(0, CAR_rep − 1.5·max(0, r_dep − med(r_dep) − 1.5%))   [clamped to actual CAR on recent fail/receivership]",
            "identifiers": ["_perceived_bank_car", "bank_reported_car", "bank_car_report_rmse_pp", "enable_realistic_visibility", "realisticVisToggle"],
            "rules_anchor": "sec-banks-ior-fdic",
            "rules_label": "Lagged & Noisy Bank Solvency Disclosure & Live Stress Signals",
            "sources": [
                src("clean_sfc_v5_0.py", r"def _perceived_bank_car", "_perceived_bank_car(): Lagged CAR + Live Signals"),
                src("clean_sfc_v5_0.py", r"# Voluntary dealer sales respect Held-to-Maturity", "HTM Dealer Solvency Guard"),
                src("clean_sfc_v5_3.py", r"# v6\.1 Bank Solvency Disclosure", "Step 1: Disclosure Schedule, Audits & PCA"),
                src("explorer_v53.py", r"realisticVisToggle", "Explorer Realistic Visibility Toggle"),
            ],
            "findings": [
                "Experiment 13 (21 paired century worlds, v6.1): Replacing omniscient visibility (E0) with 4q lagged/noisy bank disclosures + zero-lag local K=4 sampling (E1) creates a +3.88 pp CAR RMSE (p=0.0103**), raising Fiat bank failures +59% (52.3→83.3) and FDIC bailouts $115.9k→$558.7k—while zero-lag K=4 local sampling preserves famine resilience 100% intact (8.0q vs 9.7q, p=0.87; Y1–20 = 0.0q).",
                "Under a 40% Gold Standard with coin hoarding runs (E5), 4q bank opacity drives 3.82 pp CAR RMSE, 173.7 century bank failures, and 22,564 oz peak household gold hoarding.",
            ],
            "reports": [rep("exp13_visibility_modern_state.html"), rep("exp5_gold_standard.html"), rep("macro_explorer_v53.html")],
            "chapters": [ch("ch10-ngdp-gold-hub")],
            "related": ["Bank Audits", "Stats Bureau", "CAR", "FDIC", "SVB", "Dynamic Banking", "Golden Fetters"],
        },
        {
            "id": "Bank Audits",
            "abbr": "Bank Audits",
            "matches": ["Bank Audits", "GOV_AUDIT", "enable_bank_audits", "gov_auditors_cnt", "gov_audit_payroll_k", "bank_pca_interventions_q", "Early PCA", "Prompt Corrective Action"],
            "ci": False,
            "full": "Modern State Standing Bank Examiners (GOV_AUDIT), Quarterly Solvency Audits & Early Prompt Corrective Action (PCA)",
            "category": "Banking & Credit",
            "short": "Optional Modern State bureaucracy (enable_bank_audits=False default): hires standing civil-service bank examiners (GOV_AUDIT, ~1.5 per bank at 1.35× unskilled wage from hard-budget TSA, $0.00 SFC) who cut bank CAR reporting lag 4q→1q with unbiased residual audit error (~0.40 pp RMSE) and trigger Early PCA dividend freezes + +1.5 pp CAR floors below 6.5% CAR / 3.8% leverage.",
            "plain": "Grouped under Modern State Features (Default: Off). Rather than granting citizens free omniscient visibility into bank balance sheets, Bank Audits require the state to recruit and pay real standing examiners out of Treasury taxes every quarter. In exchange, examiners audit every commercial bank quarterly (removing window-dressing bias while retaining realistic residual audit noise) and intervene early via Prompt Corrective Action—freezing bank shareholder dividends and tightening lending capital floors before a weakened bank collapses into FDIC receivership.",
            "intuition": "Auditing is neither free nor magical: it draws skilled workers out of the private sector and costs ~0.77%–1.37% of GDP in Treasury payroll, yet under both Fiat NGDPLT and a 40% Gold Standard it dramatically tames banking panics and coin-hoarding runs.",
            "model_rule": "Active when enable_bank_audits=True (default False). In Step 4, Treasury hires target_audit = max(3, round(1.5·N_banks)) standing GOV_AUDIT workers paid 1.35× avg_unskilled_w via hard-budget _gov_pay ($0.00 SFC, pro-rated if TSA runs tight). Scaled by staffing coverage audit_cov = min(1, n_aud / target_audit), Step 1 updates bank_reported_car every quarter with unbiased error σ = 0.4pp + 1.1pp·(1 − audit_cov) and activates Early PCA whenever audit_cov >= 0.50 and audited CAR < 6.5% or Tier-1 leverage < 3.8% (4q window until CAR >= 9.5% and leverage >= 4.8%), freezing dividends and adding +1.5 pp to _bank_lending_car_floor().",
            "formula": "target_audit = max(3, round(1.5·N_banks)) @ 1.35w   |   σ_audit = 0.4pp + 1.1pp·(1−cov)   |   PCA: CAR < 6.5% or Lev < 3.8%",
            "identifiers": ["enable_bank_audits", "--enable-bank-audits", "GOV_AUDIT", "gov_auditors_cnt", "gov_audit_payroll_k", "bank_pca_interventions_q", "bankAuditsToggle"],
            "rules_anchor": "sec-banks-ior-fdic",
            "rules_label": "Modern State Bank Audits & Early Prompt Corrective Action",
            "sources": [
                src("clean_sfc_v5_3.py", r"# v6\.1 Bank Solvency Disclosure", "Step 1: Quarterly Bank Audits & Early PCA"),
                src("clean_sfc_v5_0.py", r"def _bank_lending_car_floor", "_bank_lending_car_floor(): +1.5 pp PCA Capital Floor"),
                src("clean_sfc_v5_3.py", r'hire\.employed_at, hire\.job_tenure_qtrs = "GOV_AUDIT"', "Step 4: GOV_AUDIT Civil-Service Hiring"),
                src("explorer_v53.py", r"bankAuditsToggle", "Explorer Bank Audits Toggle (Modern State)"),
            ],
            "findings": [
                "Experiment 13 — Fiat NGDP 4% (E2 vs E1): Paying 11.2 standing examiners (0.767% GDP, $5,485k/100y) slashes Bank CAR RMSE −90% (3.88→0.40pp, p=0.0127**), executes 1,822 PCA bank-quarters (p=0.092*), cuts century bank failures −49% (83.3→42.7), FDIC bailouts −74% ($559k→$145k), and famines −83% (8.0→1.3q), while lifting TFP (5.45→5.75×), Essentials GDP (+16.4%), LE (+2.8y to 98.5y), and Souls (+227).",
                "Experiment 13 — Gold Standard 40% Stress Test (E6 vs E5): Paying 15.1 examiners (1.367% GDP, $3,543k/100y, 979 PCA bank-qtrs) SIGNIFICANTLY slashes peak household gold-coin hoarding runs −42.8% (22,564→12,911 oz, down in all 3 seeds, t=−13.19, p=0.0057***), trims bail-ins −40% ($9,935k→$5,989k) and FDIC bailouts −36%, and lifts Year-100 Gold-Standard Period LE +12.2 years (72.5→84.7y).",
            ],
            "reports": [rep("exp13_visibility_modern_state.html"), rep("exp5_gold_standard.html"), rep("macro_explorer_v53.html")],
            "chapters": [ch("ch10-ngdp-gold-hub")],
            "related": ["Perceived CAR", "Stats Bureau", "CAR", "FDIC", "SVB", "Golden Fetters", "Dynamic Banking"],
        },
        {
            "id": "Stats Bureau",
            "abbr": "Stats Bureau",
            "matches": ["Stats Bureau", "GOV_STATS", "enable_mkt_stats_bureau", "gov_stats_cnt", "gov_stats_payroll_k", "wage_signal_err_pct", "roi_signal_err_pp"],
            "ci": False,
            "full": "Modern State Labor & Industry Statistical Bureau (GOV_STATS) vs. Zero-Lag Local K=4 Sampling (v6.1)",
            "category": "Fiscal Policy",
            "short": "Optional Modern State bureaucracy (enable_mkt_stats_bureau=False default): hires standing civil-service statistical staff (GOV_STATS, ~6·pop_scale workers at 1.25× unskilled wage from hard-budget TSA, $0.00 SFC) who replace noisy zero-lag K=4 firm sampling with published current-quarter town surveys (~0.9% wage / ~0.42 pp ROI residual error).",
            "plain": "Grouped under Modern State Features (Default: Off). Without a public statistics agency, workers choosing apprenticeships or voluntary quits and entrepreneurs choosing which sector to enter sample only K = 4 local current-quarter firms—fast enough to catch famine wage spikes immediately with zero lag, yet noisy enough (±11.8% wage error, ±5.1 pp ROI error) to cause sector malinvestment waves. Paying standing GOV_STATS staff publishes low-noise current-quarter labor and industry surveys (still retaining realistic residual survey error).",
            "intuition": "Accurate current-quarter sector-ROI bulletins turn out to be a surprisingly potent macro-prudential stabilizer: even without Bank Audits, cutting ROI noise −92% prevents entrepreneurs and lenders from piling into misread sectors—slashing century bank failures by more than half!",
            "model_rule": "Active when enable_mkt_stats_bureau=True (default False). In Step 4, Treasury hires target_stats = max(4, round(6.0·pop_scale)) standing GOV_STATS workers paid 1.25× avg_unskilled_w via hard-budget _gov_pay ($0.00 SFC). Scaled smoothly by stats_cov = min(1, n_stats / target_stats), Step 2/8B sector-ROI sampling and Step 3/4 guild wage & vacancy sampling expand effective sample size from K = 4 toward full active-firm coverage and shrink residual estimation noise to ±1.0% wage / ±0.5 pp ROI (zero time lag in both modes; statutory government payroll/tax formulas always read the deterministic ledger).",
            "formula": "target_stats = max(4, round(6·pop_scale)) @ 1.25w   |   σ_wage → 1.0%, σ_ROI → 0.5pp as cov → 1",
            "identifiers": ["enable_mkt_stats_bureau", "--enable-mkt-stats-bureau", "GOV_STATS", "gov_stats_cnt", "gov_stats_payroll_k", "wage_signal_err_pct", "roi_signal_err_pp", "statsBureauToggle"],
            "rules_anchor": "sec-citizens-labor",
            "rules_label": "Zero-Lag Local Market Sampling vs. Modern State Stats Bureau",
            "sources": [
                src("clean_sfc_v5_3.py", r"if self\.enable_realistic_visibility and self\.enable_mkt_stats_bureau:", "Step 2: Sector-ROI Local K=4 vs. Stats Bureau Survey"),
                src("clean_sfc_v5_3.py", r'hire\.employed_at, hire\.job_tenure_qtrs = "GOV_STATS"', "Step 4: GOV_STATS Civil-Service Hiring"),
                src("explorer_v53.py", r"statsBureauToggle", "Explorer Stats Bureau Toggle (Modern State)"),
            ],
            "findings": [
                "Experiment 13 — Fiat NGDP 4% (E3 vs E1): Paying 9.1 standing statistical staff (0.422% GDP, $3,523k/100y, p=0.0087***) slashes wage error −92% (11.76%→0.90%, p=0.0044***) and sector-ROI error −92% (5.10→0.42pp, p=0.0028***), SIGNIFICANTLY cutting century bank failures −56% (83.3→36.3, t=−10.42, p=0.0091***) and uninsured bail-in haircuts −75% ($2,959k→$742k, p=0.0524*) while lifting Real Y/Ad ($1,269→$1,310), TFP (5.45→5.64×), and LE (95.7→97.8y).",
                "Combining BOTH bureaus (E4: Bank Audits + Stats Bureau, 0.771% GDP) yields the lowest bank failures (32.7), lowest FDIC bailouts ($101.2k), and significantly calmer policy rates (−3.72 pp Std, p=0.0292**).",
            ],
            "reports": [rep("exp13_visibility_modern_state.html"), rep("macro_explorer_v53.html")],
            "chapters": [ch("ch10-ngdp-gold-hub")],
            "related": ["Perceived CAR", "Bank Audits", "Targeted Food Relief", "TFP", "SFC", "TSA"],
        },
        {
            "id": "Active Survival",
            "abbr": "Active Survival",
            "matches": ["Active Survival", "enable_active_survival", "Work-for-Food", "gig_food_bought_u", "wff_food_u", "wff_helpers_cnt", "wff_cash_k", "crime_food_stolen_u"],
            "ci": False,
            "full": "Active Survival Economy — Same-Quarter Gig Food, Work-for-Food Barter & Edible Pilfering (v6.2)",
            "category": "Food & Famine",
            "short": "Default-ON organic survival behavior (enable_active_survival=True): lets hungry adults spend same-quarter gig earnings immediately on food before mortality, widens desperate gig participation down to health >= 0.30, enables direct household work-for-food domestic barter, and makes survival food theft edible (85% calories / 15% spoilage).",
            "plain": "Grouped under Organic Survival & Civil Unrest (Default: On — NOT a Modern State program). Real unemployed people do not wait passively to starve while holding cash earned from odd jobs that same quarter, nor do they destroy 100% of the food they steal. Active Survival adds three first-principles survival channels before mortality runs: (1) immediate same-quarter spending of gig earnings on calories with wider desperate participation (health >= 0.30), (2) informal household work-for-food domestic chores settled via spare staple pantry barter or modest cash-for-food transfers, and (3) edible survival food pilfering from farms and grain warehouses (85% eaten, 15% lost to spoilage).",
            "intuition": "Before mobs ever storm granaries, desperate families exhaust every non-violent margin: hustling odd jobs, converting fresh gig cash straight into bread, trading domestic chores for spare pantry staples, and quietly pilfering calories from fields or granaries.",
            "model_rule": "Active when enable_active_survival=True (default True; 100% bit-exact v6.1 parity when False). In Step 7: (A) desperate/unemployed adults down to health >= 0.30 enter hh_service_providers, and right after _clear_gig_market() hungry citizens (< 0.85 nutrition) with liquid deposits immediately call buy_food() before mortality; (B) non-retired adults (< 0.82 nutrition, deposit < 1.0x wage, health >= 0.30) match with well-fed households (>= 0.90 nutrition) holding spare staple pantry (> 0.75x sub) or surplus cash (> max(2.2x wage, min_prec_floor)), capped at 2 helpers/employer with diminishing marginal utility (+0.25x units domestic service credit, exact $0.00 SFC); (C) still-hungry low-wealth adults may pilfer 1.0%-3.5% (capped at 1.5x fam_eq) from FOOD farms or FINANCE_BIZ grain stocks (85% eaten/pantry, 15% spoiled).",
            "formula": "formal jobs → cash gigs → same-qtr gig food → foraging & kin → work-for-food → edible pilfering → food riots → mortality",
            "identifiers": ["enable_active_survival", "--enable-active-survival", "gig_food_bought_u", "wff_food_u", "wff_helpers_cnt", "wff_cash_k", "crime_food_stolen_u", "activeSurvivalToggle"],
            "rules_anchor": "sec-citizens-consumption",
            "rules_label": "Active Survival Economy & Informal Food Buffers",
            "sources": [
                src("clean_sfc_v5_3.py", r"if self\.enable_active_survival:", "Step 7: Active Survival Economy (Gig-Food, Work-for-Food & Edible Pilfering)"),
                src("explorer_v53.py", r"activeSurvivalToggle", "Explorer Active Survival Toggle"),
            ],
            "findings": [
                "All three channels settle strictly off-the-books with exact $0.00 SFC drift and exact physical food conservation across farms, merchant granaries, and household pantries.",
                "Experiment 14 (18 paired century worlds, v6.2): Under Fiat NGDPLT 4% (S1 vs S0), Active Survival alone significantly cuts total famines −58% (8.0→3.3q, p=0.0339**) via 887u same-quarter gig food (p=0.0378**) while relieving kin transfers −2,799 (p=0.0190**). Under Gold 40% (G1 vs G0), Active Survival alone cuts Entitlement Famines −65% (27.3→9.7q, hitting 0.0q in 2/3 worlds), lifts Year-100 LE +14.7y (72.5→87.2y), Real Output/Ad +55% ($384→$594), and Souls +979.",
            ],
            "reports": [rep("exp14_active_survival_riots.html"), rep("macro_explorer_v53.html")],
            "chapters": [ch("ch10-ngdp-gold-hub")],
            "related": ["Food Riots", "Gig Clearing", "Wild Foraging", "Entitlement Famine", "Targeted Food Relief", "SFC"],
        },
        {
            "id": "Food Riots",
            "abbr": "Food Riots",
            "matches": ["Food Riots", "Granary Storming", "enable_food_riots", "riot_triggered", "riot_risk_prob", "riot_mob_cnt", "riot_merch_seized_u", "riot_farm_seized_u", "riot_merch_loss_k", "riot_damage_k", "riot_casualties", "riot_chill_qtrs", "last_riot_obs"],
            "ci": False,
            "full": "Endogenous Food Riots, Granary Storming & Non-Omniscient Riot-Risk Observation (v6.2)",
            "category": "Food & Famine",
            "short": "Default-ON collective civil unrest mechanism (enable_food_riots=True): when hungry non-retired adult share crosses the policing suppression threshold—amplified by visible merchant/farm food hoards and unrest momentum—mobs storm FINANCE_BIZ grain warehouses then FOOD farms (85% eaten, 15% spilled), inflict collateral physical damage & police/mob clashes, and trigger a 3-quarter CapEx/loan chill (+150 bp).",
            "plain": "Grouped under Organic Survival & Civil Unrest (Default: On). When an entitlement depression leaves a large share of working-age adults hungry while commercial grain warehouses sit visibly full, policing can no longer keep order. A collective tipping-point hazard fires endogenous food riots BEFORE mortality runs: mobs seize stored merchant grain first (exposing leveraged grain speculators to real insolvency risk!) and surplus farm food second, cause collateral damage to infrastructure, firms, and affluent homes, clash with police, and chill corporate investment and lending for 3 quarters.",
            "intuition": "Hoarding grain while the town starves carries genuine tail risk—not through arbitrary government confiscation, but through angry crowds breaking open the warehouse doors.",
            "model_rule": "Active when enable_food_riots=True (default True; 100% bit-exact v6.1 parity when False). Before mortality, computes hungry_share among non-retired adults (health >= 0.30, nutrition < 0.80, deposit < 0.75x wage), police_per_100, and hoard_ratio = (merch_grain + farm_food) / town_sub_food_u. Above suppress_thr = 0.055 + 0.032*police_per_100, riot_pressure = excess_hunger*(1 + 0.65*min(2.5, hoard_ratio)) + 0.25*momentum yields riot_prob = 1 - exp(-7.5 * riot_pressure^1.35). Records strictly non-omniscient last_riot_obs and invokes optional speculator_riot_policy_fn prior to dice roll. On trigger: mob storms FINANCE_BIZ warehouses then FOOD farms (85% calories up to 0.95 nutrition / excess staple, 15% spilled), damages public_infra/firms/affluent stocks, injures rioters & police, sets riot_chill_qtrs = 3 (+150 bp corporate loan spread & 0.78x CapEx dampening), and increments momentum (decays x0.65 in calm quarters). Exact $0.00 SFC.",
            "formula": "suppress_thr = 0.055 + 0.032·police/100   |   P(riot) = 1 − exp(−7.5·pressure^1.35)   |   Chill = 3q (+150 bp)",
            "identifiers": ["enable_food_riots", "--enable-food-riots", "riot_triggered", "riot_risk_prob", "riot_mob_cnt", "riot_merch_seized_u", "riot_merch_loss_k", "riot_damage_k", "riot_casualties", "riot_chill_qtrs", "speculator_riot_policy_fn", "foodRiotsToggle"],
            "rules_anchor": "sec-citizens-consumption",
            "rules_label": "Endogenous Food Riots & Granary Storming",
            "sources": [
                src("clean_sfc_v5_3.py", r"if self\.enable_food_riots:", "Step 7: Endogenous Food Riots & Granary Storming"),
                src("clean_sfc_v5_3.py", r"def _apply_voluntary_grain_dole", "Speculator Pre-Riot Voluntary Grain Dole Hook"),
                src("explorer_v53.py", r"foodRiotsToggle", "Explorer Food Riots Toggle"),
            ],
            "findings": [
                "Exposes leveraged FINANCE_BIZ grain hoarders to real warehouse seizure risk while keeping all existing loans/futures liabilities on the balance sheet ($0.00 SFC).",
                "Experiment 14 (18 paired century worlds, v6.2): Under Fiat NGDPLT 4% (S2), riots stay rare (0.7q [0/2/0], $9.0k merchant loss) while total famines plunge −96% (8.0→0.3q, p=0.0491**). Under Gold 40% (G2), riots erupt in 3/3 worlds (22.7q [26/5/37]), driving Entitlement Famines down −81% (27.3→5.3q) but inflicting $559.7k direct speculator seizure losses ([$453k/$106k/$1,120k] — 62× Fiat, sizing the JEB agent budget), $534.4k collateral damage, 2,136 casualties, 30.3q of +150bp chills, and 189.7 bank failures.",
            ],
            "reports": [rep("exp14_active_survival_riots.html"), rep("macro_explorer_v53.html")],
            "chapters": [ch("ch10-ngdp-gold-hub")],
            "related": ["Active Survival", "Entitlement Famine", "Deep Grain Futures", "Golden Fetters", "SFC"],
        },
        {
            "id": "Historical Eras",
            "abbr": "Historical Eras",
            "matches": ["Historical Eras", "enable_historical_eras", "historical_era_mode", "current_era", "era_tenure_qtrs", "era_transition_event", "era1_gold", "era2_bretton_woods", "era3_modern_fiat"],
            "ci": False,
            "full": "Three-Era Endogenous Historical U.S. Fiscal-Monetary Regimes (v6.3)",
            "category": "Policy & Regimes",
            "short": "Default-ON endogenous regime evolution (enable_historical_eras=True) across Era 1 (Pre-1933 Classical Gold Standard with 20% CAR / 12% leverage / 22% deposit pass-through / 38% double-liability clawback & lean balanced budgets), Era 2 (1933-1970 New Deal / Bretton Woods progressive stabilization & postwar debt paydown), and Era 3 (1971+ Modern Pure Fiat Taylor 2.0% + IOR & asymmetric deficit ratchet), transitioning strictly on rolling 8q structural crisis triggers with zero hardcoded dates.",
            "plain": "Instead of holding one fixed policy rule forever, Historical Eras lets an economy evolve across the three major historical U.S. fiscal-monetary regimes purely in response to endogenous structural crises. Era 1 mirrors pre-1933 Classical Gold banking (thick 20% CAR equity, 12% leverage floor, low 22% deposit pass-through, 38% double-liability shareholder clawback, lean pro-cyclical balanced budgets). When >=2 of 3 rolling 8-quarter crisis triggers hit (depression/deflation, gold/banking strain, social crisis), the economy smoothly depegs gold (settling household gold coins back into deposits at par with $0.00 SFC drift) into Era 2 (New Deal / Bretton Woods progressive taxes & symmetric Keynesian stabilization). When >=2 of 3 rolling 8-quarter stagflation/fiscal/stagnation triggers hit, it transitions into Era 3 (Modern Pure Fiat Taylor 2.0% + sterilized IOR, flatter post-1986 taxes, and an asymmetric political deficit ratchet).",
            "intuition": "Monetary and fiscal institutions are themselves endogenous responses to macro crises: 19th-century gold orthodoxy survived through high bank equity until a multi-front depression forced depegging, and postwar progressive stabilization gave way to modern fiat & deficits after stagflation.",
            "model_rule": "Active when enable_historical_eras=True (default True; 100% bit-exact v6.2 parity when False). Modes: endogenous, era1_gold, era2_bretton_woods, era3_modern_fiat. Era 1 -> Era 2 (tenure >= 16q): >=2 of {avg_8q_unemp >= 20% or avg_8q_cpi <= -1.5%, bank_fails_8q >= 4 or gold_stress_8q >= 3 or avg_8q_r >= 12%, riots_8q >= 2 or famines_8q >= 3}. Era 2 -> Era 3 (tenure >= 40q): >=2 of {(cpi >= 5.5% & unemp >= 12%) or cpi >= 8.5%, PubDebt/GDP >= 85% or austerity_8q >= 3 or (tbill >= 9.5% & PubDebt/GDP >= 45%), real_gdp_g <= -1.5% or riots_8q >= 2 or unemp >= 22%}. Exact $0.00 SFC.",
            "formula": "Era 1 (Gold 40%, CAR 20%, pass 0.22)  --[crisis >=2/3]-->  Era 2 (Taylor 2.5%, Prog 1.75)  --[stagfl/fiscal >=2/3]-->  Era 3 (Taylor 2.0%+IOR, Prog 0.85, ratchet)",
            "identifiers": ["enable_historical_eras", "historical_era_mode", "current_era", "era_tenure_qtrs", "era_transition_event", "era_transitions_cum", "historicalErasToggle"],
            "rules_anchor": "sec-banks-ior-fdic",
            "rules_label": "Three-Era Historical Regimes & Endogenous Transitions",
            "sources": [
                src("clean_sfc_v5_0.py", r"def _init_historical_era_state", "Era 1/2/3 Initialization & Banking Parameters"),
                src("clean_sfc_v5_3.py", r"def _transition_historical_era", "Endogenous Era Transitions & Gold Coin Par Settlement"),
                src("explorer_v53.py", r"historicalErasToggle", "Explorer Historical Eras Control"),
            ],
            "findings": [
                "Experiment 15 (24 paired century worlds, v6.3): 12/12 endogenous worlds organically traverse Era 1 -> Era 2 (Q69–Q90, mean Q77.8) and Era 2 -> Era 3 (Q113–Q149, mean Q126.8) with zero hardcoded dates. 19th-century high-equity Gold (L1_nospec) cuts century bank failures −61% (189.7→73.3) and riots −65% (22.7→8.0q) vs. old v6.2 thin-CAR Gold (G2), while Locked Era 2 Bretton Woods (L2) leads all eras on LE (92.4y, +7.3y vs L1 p=0.0013***), Souls (5,146), Real Y/Ad ($519), and low bank failures (40.3 vs 200.3 in L3 Fiat, p=0.0534*).",
            ],
            "reports": [rep("exp15_eras_speculator_credit.html"), rep("macro_explorer_v53.html")],
            "chapters": [ch("ch10-ngdp-gold-hub")],
            "related": ["Golden Fetters", "Taylor Rule", "Speculator Banks", "Dynamic Banking", "IOR", "SFC"],
        },
        {
            "id": "Speculator Banks",
            "abbr": "Speculator Banks",
            "matches": ["Speculator Banks", "enable_speculator_banks", "speculator_banks_cnt", "spec_unsec_issued_k", "spec_pawn_issued_k", "spec_garnished_k", "spec_voluntary_dole_u", "repayment_track", "repay_intended_cnt", "repay_unintended_cnt"],
            "ci": False,
            "full": "Speculator-Chartered Permissive Banks, Dual Survival Loans & Irreversible Repayment Tracks (v6.3)",
            "category": "Banking & Credit",
            "short": "Default-ON permissive credit ecosystem (enable_speculator_banks=True): wealthy speculators endogenously charter up to 3 permissive banks (6% CAR floor, profitability gated by usury_cap_pct) offering Type A unsecured formal-wage-garnished loans (30% on-the-books garnishment ONLY) and Type B home-equity pawn loans (85% LTV) before riots & mortality, plus irreversible borrower repayment tracks and voluntary bread-dole fallback.",
            "plain": "When conservative banks refuse hungry unemployed households, wealthy speculators have a strong profit and self-preservation incentive to charter permissive survival banks—provided the external usury cap leaves lending profitable. Speculator banks issue two survival products right before riots and mortality: (A) unsecured high-APR loans garnished strictly from on-the-books formal wages (never off-the-books gig, work-for-food, vice, or crime!), and (B) home-equity pawn loans up to 85% combined LTV. Borrowers make a one-time irreversible commitment to either repayment_intended (stay formal and pay off debt) or repayment_unintended (permanently exit formal wage labor into off-the-books gigs/vice and strategically default). When usury caps choke lending and riot risk exceeds 25%, merchants fall back to voluntary bread doles whenever cheaper than expected granary seizure losses.",
            "intuition": "Permissive survival credit converts acute hunger riots into cash-flow bridges—at the price of predatory debt traps, formal-work exit into the underground economy, pawned home losses, and Minsky instability on speculator banks.",
            "model_rule": "Active when enable_speculator_banks=True (default True; 100% bit-exact v6.2 parity when False). Charter trigger: riot_prob >= 8% or unmet_borrowers >= 8 or (0 spec banks & Q >= 8), gated by usury_cap >= r_policy + 8% + exp_loss. Type A rate = min(cap, max(r+14%, r_loan+10%) + 1.4*loss), hurdle r+7%+1.1*loss; Type B rate = min(cap, max(r+8%, r_loan+5%) + 0.9*loss), hurdle r+4%+0.7*loss. Garnishment hits ONLY formal_wage_paid_q (30% above 0.45x natural wage). Repayment track is set once on origination and NEVER reverses. Exact $0.00 SFC.",
            "formula": "r_unsec = min(cap, max(r+14%, r_loan+10%) + 1.4·loss)   |   Garnish = 30% × max(0, formal_wage − 0.45·w_nat)",
            "identifiers": ["enable_speculator_banks", "speculator_banks_cnt", "spec_unsec_issued_k", "spec_pawn_issued_k", "spec_garnished_k", "spec_voluntary_dole_u", "repay_intended_cnt", "repay_unintended_cnt", "speculatorBanksToggle"],
            "rules_anchor": "sec-banks-ior-fdic",
            "rules_label": "Speculator Permissive Banks & Irreversible Repayment Tracks",
            "sources": [
                src("clean_sfc_v5_3.py", r"def _spawn_speculator_bank", "Endogenous Speculator Bank Chartering"),
                src("clean_sfc_v5_3.py", r"def _assign_repayment_track_if_needed", "Irreversible Dual Repayment Track Assignment"),
                src("explorer_v53.py", r"speculatorBanksToggle", "Explorer Speculator Banks Control"),
            ],
            "findings": [
                "Experiment 15 (24 paired century worlds, v6.3): On Era 1 Gold (L1s vs L1), speculator banks eliminate food riots (8.0→0.0q) and famines (0.7→0.0q) via $38.4k unsecured (p=0.0021***) + $54.4k pawn credit (p=0.0241**) at 29.2% APR, at the price of 102.7 pawn foreclosures (p=0.0010***) and 16.7 irreversible repayment_unintended underground exits (p=0.0028***). Across endogenous 3-era worlds, 36%–100% caps trigger 32.7–43.3 speculator bank failures (p<=0.049**) and 33.0–33.3 underground exits.",
            ],
            "reports": [rep("exp15_eras_speculator_credit.html"), rep("macro_explorer_v53.html")],
            "chapters": [ch("ch10-ngdp-gold-hub")],
            "related": ["Usury Cap", "Pawn Foreclosure", "Criminal Record", "Food Riots", "SFC"],
        },
        {
            "id": "Usury Cap",
            "abbr": "Usury Cap",
            "matches": ["Usury Cap", "usury_cap_pct", "spec_usury_cap_binding", "spec_usury_rejected_cnt"],
            "ci": False,
            "full": "External Statutory Usury Cap on Permissive Survival Loans (v6.3)",
            "category": "Policy & Regimes",
            "short": "External statutory APR ceiling (usury_cap_pct, default 36.0%) capping speculator bank interest rates; binding tight caps (e.g. 12-15%) choke off high-risk unsecured lending and chartering, trading fewer debt traps & underground exits for higher acute riot/bread-dole reliance.",
            "plain": "Governments frequently cap maximum legal consumer interest rates (usury laws). Because survival loans to hungry unemployed citizens carry substantial default risk, setting the statutory cap below a bank's funding cost plus expected loss rate forces speculator banks either to reject risky unsecured borrowers or not charter at all—testing the classic tradeoff between preventing predatory debt traps and cutting off emergency survival liquidity.",
            "intuition": "Tight usury caps protect vulnerable households from compounding 36%+ debt traps that push them permanently underground, but when crisis hits they also dry up emergency credit unless public relief or merchant bread doles step in.",
            "model_rule": "Parameter usury_cap_pct (default 36.0%; CLI --usury-cap-pct). Caps both Type A unsecured and Type B pawn APRs; lending is rejected whenever capped APR falls below bank hurdle rate (r + 7% + 1.1*loss for unsecured; r + 4% + 0.7*loss for pawn), and new speculator bank charters require cap >= r + 8% + exp_loss. Flags spec_usury_cap_binding and counts spec_usury_rejected_cnt each quarter.",
            "formula": "r_offered = min(usury_cap, r_desired)   ;   approved iff r_offered >= r_hurdle",
            "identifiers": ["usury_cap_pct", "--usury-cap-pct", "spec_usury_cap_binding", "spec_usury_rejected_cnt", "usuryCapSlider"],
            "rules_anchor": "sec-banks-ior-fdic",
            "rules_label": "Statutory Usury Cap & Credit Rationing",
            "sources": [
                src("clean_sfc_v5_3.py", r"usury_cap = self\.usury_cap_pct / 100\.0", "Step 7: Usury Cap Rate Ceiling & Rationing Gate"),
                src("explorer_v53.py", r"usuryCapSlider", "Explorer Usury Cap Slider & Presets"),
            ],
            "findings": [
                "Experiment 15 Usury-Cap Laffer Curve (H0→H1 15%→H2 36%→H3 100%): A moderate 15% cap (H1, 3,057 rejections p=0.0097***, APR 14.8%) cuts bank failures −52% (211→101), hits 0.0q riots/famines, cuts vice −31% (p=0.0656*), and maximizes Year-100 Real Output/Adult ($523); raising the cap to 100% (H3, APR 48.2%) surges pawn foreclosures (+133, p=0.0033***), spec bank failures (43.3), bail-ins (+$7.7M, p=0.060*), and drags Real Output/Adult down −41% ($310, p=0.0708*).",
            ],
            "reports": [rep("exp15_eras_speculator_credit.html"), rep("macro_explorer_v53.html")],
            "chapters": [ch("ch10-ngdp-gold-hub")],
            "related": ["Speculator Banks", "Pawn Foreclosure", "Food Riots"],
        },
        {
            "id": "Pawn Foreclosure",
            "abbr": "Pawn Foreclosure",
            "matches": ["Pawn Foreclosure", "spec_pawn_foreclosures_cnt", "spec_pawn_housing_seized_u", "spec_pawn_wo_k"],
            "ci": False,
            "full": "Collateralized Home/Land Pawn Foreclosure & Speculator Rental Concentration (v6.3)",
            "category": "Housing & Real Assets",
            "short": "Default resolution on Type B collateralized survival pawn loans after 3 missed quarters: seizes pledged housing units into wealthy speculator shareholders' rental_housing_stock (paying REO cash recovery to the speculator bank) and writes off any net shortfall against bank equity ($0.00 SFC).",
            "plain": "Cash-poor homeowners who cannot qualify for conservative mortgages can pledge unencumbered home equity (up to 85% combined LTV) to a speculator bank to buy food or bridge distress. If they miss 3 quarters of pawn payments, the speculator bank forecloses the pledged housing fraction, transferring real housing stock into the rental portfolios of wealthy equity shareholders (who pay cash REO recovery into the bank) and writing off the defaulted loan principal cleanly.",
            "intuition": "Pawn survival credit turns short-term distress among small homeowners into secular wealth and rental-housing concentration among liquid speculators—while still exposing the bank to real equity losses whenever house prices fall.",
            "model_rule": "Triggered in Step 6 when spec_pawn_missed_q >= 3: seized_u = min(c.housing_stock, (pawn_debt * 1.10) / house_price_cents) transfers physically into top equity shareholder's rental_housing_stock; buyer pays min(0.82 * seized_u * house_price, dep // 3) to speculator bank equity, and pawn principal is written off via _write_off_bank_claim. Exact $0.00 SFC.",
            "formula": "seized_u = min(housing_stock, 1.10 · pawn_debt / P_house)   ->   speculator rental_housing_stock",
            "identifiers": ["spec_pawn_foreclosures_cnt", "spec_pawn_housing_seized_u", "spec_pawn_wo_k", "spec_pawn_issued_k"],
            "rules_anchor": "sec-banks-ior-fdic",
            "rules_label": "Collateralized Home Pawn Lending & Foreclosure",
            "sources": [
                src("clean_sfc_v5_3.py", r"spec_pawn_missed_q >= 3", "Step 6: Pawn Loan Foreclosure & REO Transfer"),
            ],
            "findings": [
                "Experiment 15 (24 paired century worlds, v6.3): Pawn foreclosures jump from 75.3 (19.6u seized) at a 15% usury cap to 306.3 (347.5u seized, cutting homeownership −21.3pp, p=0.0918*) at 36% and 208.7 (+133 vs 15%, p=0.0033***) at 100%, while on Era 1 Gold (L1s) 102.7 foreclosures (p=0.0010***, 78.7u seized) transfer housing from distressed owner-occupiers into speculator landlords at exact $0.00 SFC.",
            ],
            "reports": [rep("exp15_eras_speculator_credit.html"), rep("macro_explorer_v53.html")],
            "chapters": [ch("ch10-ngdp-gold-hub")],
            "related": ["Speculator Banks", "Usury Cap", "Gini", "SFC"],
        },
        {
            "id": "Criminal Record",
            "abbr": "Criminal Record",
            "matches": ["Criminal Record", "enable_criminal_record", "avg_criminal_record", "high_crim_record_cnt", "crime_rev_to_dmg_ratio"],
            "ci": False,
            "full": "Gradual Criminal Record Accumulation, Formal-Hiring Scarring & Crime Professionalism (v6.3)",
            "category": "Labor & Crime",
            "short": "Default-ON labor-scarring and illicit-skill accumulation (enable_criminal_record=True): illegal vice trading (+0.045/qtr, +0.16 on police seizure) and property crime (+0.07/incident) build criminal_record, raising formal hiring rejection & disqualifying GOV_* jobs while shifting crime from clumsy vandalism toward higher revenue-to-damage extraction.",
            "plain": "Operating in illegal vice markets or committing property crimes gradually builds a criminal record and street proficiency. On the formal labor side, background checks increasingly reject repeat offenders at private firms and bar them from civil-service GOV_* roles once crim_eff >= 0.30—locking them into informal gigs, vice, and crime. On the illicit side, experience makes property crime far more efficient: higher cash/till extraction and luxury fencing recovery (58% -> 90%) with up to 62% less clumsy structural and housing collateral destruction.",
            "intuition": "Formal labor scarring and criminal learning-by-doing form a self-reinforcing underground hysteresis loop: once debt traps or prohibition push a worker into illegal trade, returning to formal payrolls gets harder every quarter while illicit returns rise.",
            "model_rule": "Active when enable_criminal_record=True (default True; 100% bit-exact v6.2 parity when False). Accumulation: +0.045/qtr for illegal vice provision, +0.16 on vice seizure/fine, +0.07 per 7A-Crime incident. Index crim_eff = 1 - exp(-1.15 * criminal_record). Formal scarring: private hiring reject_prob = min(0.88, 0.78 * crim_eff); GOV_* disqualifies at crim_eff >= 0.30. Crime efficiency: victim cash steal 5.5%->9.5% (0.42->0.65x wage), firm till 1/28->1/15 (0.38->0.62x wage), luxury fence 58%->90%, collateral damage scaled by (1 - 0.62 * crim_eff).",
            "formula": "crim_eff = 1 − exp(−1.15 · record)   |   P_reject = min(0.88, 0.78·crim_eff)   |   dmg_scale = 1 − 0.62·crim_eff",
            "identifiers": ["enable_criminal_record", "--enable-criminal-record", "avg_criminal_record", "high_crim_record_cnt", "crime_rev_to_dmg_ratio", "criminalRecordToggle"],
            "rules_anchor": "sec-citizens-consumption",
            "rules_label": "Criminal Record Scarring & Crime Efficiency",
            "sources": [
                src("clean_sfc_v5_0.py", r"def _crim_eff", "Criminal Record Scarring / Proficiency Index"),
                src("clean_sfc_v5_3.py", r"rej_p = min\(0\.88, 0\.78 \* self\._crim_eff", "Step 4: Formal Hiring Background-Check Rejection"),
                src("explorer_v53.py", r"criminalRecordToggle", "Explorer Criminal Record Toggle"),
            ],
            "findings": [
                "Experiment 15 (24 paired century worlds, v6.3): High-APR 100% usury cap (H3) lifts avg_criminal_record to 0.104 (+0.011 vs H2 36%, p=0.0811*) and high_crim_record_cnt >=0.35 by +22.3 vs H0 (p=0.0565*); across locked eras, Era 2 Bretton Woods slashes avg_criminal_record −44% vs Era 1 Gold (0.121→0.068, p=0.0236**) whereas Era 3 Modern Fiat rebounds +56% (0.106, p=0.0596*) with the highest crime revenue-to-damage ratio (1.71×).",
            ],
            "reports": [rep("exp15_eras_speculator_credit.html"), rep("macro_explorer_v53.html")],
            "chapters": [ch("ch10-ngdp-gold-hub")],
            "related": ["Speculator Banks", "Usury Cap", "Gig Clearing", "Skill Scarring", "Food Riots"],
        },
    ]


GLOSSARY_JS_TEMPLATE = r"""/* Macro-Sim Interactive Multi-Tab Abbreviation Glossary (Zero-Dependency, Offline & Pages Safe) */
(function () {
  if (window.__MACRO_SIM_GLOSSARY_LOADED__) return;
  window.__MACRO_SIM_GLOSSARY_LOADED__ = true;

  const TERMS = __GLOSSARY_TERMS_JSON__;
  const BY_ID = Object.create(null);
  const TOKEN_TO_ID = Object.create(null);
  const TOKEN_CI_TO_ID = Object.create(null);
  const RAW_TOKENS = [];

  for (let i = 0; i < TERMS.length; i++) {
    const t = TERMS[i];
    BY_ID[t.id] = t;
    const ms = t.matches || [t.abbr];
    for (let j = 0; j < ms.length; j++) {
      const tok = ms[j];
      RAW_TOKENS.push({ tok: tok, ci: Boolean(t.ci), id: t.id });
      if (t.ci) TOKEN_CI_TO_ID[tok.toLowerCase()] = t.id;
      else TOKEN_TO_ID[tok] = t.id;
    }
  }

  // Sort longest match first so AB-SFC matches before SFC, NGDPLT before NGDP before GDP, MedTFP before TFP
  RAW_TOKENS.sort(function (a, b) { return b.tok.length - a.tok.length; });

  function escRe(s) {
    return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  }

  // Build single combined regex (case-insensitive flag so we check exact casing cleanly in JS!)
  const UNIQUE_PAT = [];
  const SEEN_PAT = Object.create(null);
  for (let i = 0; i < RAW_TOKENS.length; i++) {
    const lc = RAW_TOKENS[i].tok.toLowerCase();
    if (!SEEN_PAT[lc]) {
      SEEN_PAT[lc] = true;
      UNIQUE_PAT.push(escRe(RAW_TOKENS[i].tok));
    }
  }
  const MATCH_RE = new RegExp(UNIQUE_PAT.join('|'), 'gi');

  function isWordChar(ch) {
    if (!ch) return false;
    const c = ch.charCodeAt(0);
    return (c >= 48 && c <= 57) || (c >= 65 && c <= 90) || (c >= 97 && c <= 122) || c === 95;
  }

  function escHtml(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function getBasePrefix() {
    if (typeof window.__MACRO_SIM_GLOSSARY_BASE__ === 'string') {
      return window.__MACRO_SIM_GLOSSARY_BASE__;
    }
    try {
      const p = String(window.location.pathname || '');
      if (p.indexOf('/reports/') !== -1) return '../';
    } catch (_) {}
    return '';
  }

  function resolveHref(relPath) {
    if (!relPath) return '#';
    if (/^https?:\/\//i.test(relPath)) return relPath;
    const base = getBasePrefix();
    return base + relPath;
  }

  function isExternalHref(href) {
    return /^https?:\/\//i.test(href);
  }

  const SKIP_TAGS = {
    SCRIPT: 1, STYLE: 1, CODE: 1, PRE: 1, TEXTAREA: 1, INPUT: 1,
    SELECT: 1, OPTION: 1, SVG: 1, MATH: 1, A: 1, BUTTON: 1,
    NOSCRIPT: 1, IFRAME: 1, CANVAS: 1, TITLE: 1, HEAD: 1
  };

  function shouldSkipElement(el) {
    let cur = el;
    while (cur && cur.nodeType === 1) {
      if (SKIP_TAGS[cur.tagName]) return true;
      const id = cur.id || '';
      if (id === 'ms-glossary-modal' || id === 'ms-glossary-tip' || id === 'ms-glossary-backdrop') return true;
      const cl = cur.classList;
      if (cl && (
        cl.contains('abbr-chip') ||
        cl.contains('ms-gloss-skip') ||
        cl.contains('katex') ||
        cl.contains('katex-html') ||
        cl.contains('math-inline') ||
        cl.contains('math-block') ||
        cl.contains('brand')
      )) return true;
      cur = cur.parentElement;
    }
    return false;
  }

  function annotateTextNode(node) {
    const txt = node.nodeValue;
    if (!txt || txt.length < 2) return false;
    MATCH_RE.lastIndex = 0;
    let m;
    let lastEnd = 0;
    let frag = null;

    while ((m = MATCH_RE.exec(txt)) !== null) {
      const matched = m[0];
      const idx = m.index;
      const end = idx + matched.length;

      // Exact boundary guard (no lookbehind required -> 100% browser/WebView compatible)
      const prevCh = idx > 0 ? txt.charAt(idx - 1) : '';
      const nextCh = end < txt.length ? txt.charAt(end) : '';
      if (isWordChar(prevCh) || isWordChar(nextCh)) continue;

      // Resolve exact cased match or case-insensitive phrase match
      let termId = TOKEN_TO_ID[matched];
      if (!termId) termId = TOKEN_CI_TO_ID[matched.toLowerCase()];
      if (!termId) continue;

      if (!frag) frag = document.createDocumentFragment();
      if (idx > lastEnd) {
        frag.appendChild(document.createTextNode(txt.slice(lastEnd, idx)));
      }
      const chip = document.createElement('span');
      chip.className = 'abbr-chip';
      chip.setAttribute('role', 'button');
      chip.setAttribute('tabindex', '0');
      chip.setAttribute('data-term', termId);
      chip.setAttribute('aria-label', BY_ID[termId].abbr + ': ' + BY_ID[termId].full + ' (click for glossary)');
      chip.textContent = matched;
      frag.appendChild(chip);
      lastEnd = end;
    }

    if (!frag) return false;
    if (lastEnd < txt.length) {
      frag.appendChild(document.createTextNode(txt.slice(lastEnd)));
    }
    if (node.parentNode) {
      node.parentNode.replaceChild(frag, node);
      return true;
    }
    return false;
  }

  let isAnnotating = false;
  function annotate(root) {
    if (isAnnotating) return;
    const target = root || document.body;
    if (!target) return;
    isAnnotating = true;
    try {
      const walker = document.createTreeWalker(target, NodeFilter.SHOW_TEXT, {
        acceptNode: function (node) {
          if (!node.nodeValue || node.nodeValue.trim().length < 2) return NodeFilter.FILTER_REJECT;
          if (!node.parentElement || shouldSkipElement(node.parentElement)) return NodeFilter.FILTER_REJECT;
          return NodeFilter.FILTER_ACCEPT;
        }
      });
      const nodes = [];
      let n;
      while ((n = walker.nextNode()) !== null) nodes.push(n);
      for (let i = 0; i < nodes.length; i++) {
        annotateTextNode(nodes[i]);
      }
    } finally {
      isAnnotating = false;
    }
  }

  // ---- Floating Viewport-Clamped Tooltip ----
  let tipEl = null;
  let tipHideTimer = null;

  function ensureTip() {
    if (tipEl) return tipEl;
    tipEl = document.createElement('div');
    tipEl.id = 'ms-glossary-tip';
    tipEl.setAttribute('role', 'tooltip');
    document.body.appendChild(tipEl);
    return tipEl;
  }

  function showTip(chip) {
    if (modalOpen) return;
    const tid = chip.getAttribute('data-term');
    const t = BY_ID[tid];
    if (!t) return;
    if (tipHideTimer) { clearTimeout(tipHideTimer); tipHideTimer = null; }
    const tip = ensureTip();
    tip.innerHTML =
      '<div class="ms-tip-head">' +
        '<span class="ms-tip-abbr">' + escHtml(t.abbr) + '</span>' +
        '<span class="ms-tip-cat">' + escHtml(t.category) + '</span>' +
      '</div>' +
      '<div class="ms-tip-name">' + escHtml(t.full) + '</div>' +
      '<div class="ms-tip-def">' + escHtml(t.short) + '</div>' +
      '<div class="ms-tip-cta">Click for 4-tab deep dive &rarr;</div>';

    tip.style.left = '0px';
    tip.style.top = '0px';
    tip.classList.add('visible');

    const rect = chip.getBoundingClientRect();
    const tw = tip.offsetWidth || 300;
    const th = tip.offsetHeight || 110;
    const pad = 10;
    let left = rect.left + rect.width / 2 - tw / 2;
    left = Math.max(pad, Math.min(window.innerWidth - tw - pad, left));
    let top = rect.bottom + 8;
    if (top + th + pad > window.innerHeight && rect.top - th - 8 >= pad) {
      top = rect.top - th - 8;
    } else {
      top = Math.max(pad, Math.min(window.innerHeight - th - pad, top));
    }
    tip.style.left = Math.round(left) + 'px';
    tip.style.top = Math.round(top) + 'px';
  }

  function hideTip(immediate) {
    if (!tipEl) return;
    if (tipHideTimer) { clearTimeout(tipHideTimer); tipHideTimer = null; }
    if (immediate) {
      tipEl.classList.remove('visible');
    } else {
      tipHideTimer = setTimeout(function () {
        if (tipEl) tipEl.classList.remove('visible');
      }, 90);
    }
  }

  // ---- 4-Tab "Find Out More" Drawer / Modal ----
  let backdropEl = null;
  let modalOpen = false;
  let currentTermId = TERMS[0] ? TERMS[0].id : 'SFC';
  let currentTab = 'plain';
  let dirQuery = '';
  let dirCategory = 'All';

  const CATEGORIES = ['All'];
  (function () {
    const seen = Object.create(null);
    for (let i = 0; i < TERMS.length; i++) {
      const c = TERMS[i].category;
      if (!seen[c]) { seen[c] = true; CATEGORIES.push(c); }
    }
  })();

  function ensureModal() {
    if (backdropEl) return backdropEl;
    backdropEl = document.createElement('div');
    backdropEl.id = 'ms-glossary-backdrop';
    backdropEl.innerHTML =
      '<div id="ms-glossary-modal" role="dialog" aria-modal="true" aria-labelledby="msg-modal-title">' +
        '<div class="msg-header">' +
          '<div style="min-width:0;">' +
            '<div class="msg-title-row">' +
              '<span id="msg-abbr" class="msg-abbr-badge"></span>' +
              '<span id="msg-cat" class="msg-cat-badge"></span>' +
            '</div>' +
            '<h2 id="msg-modal-title" class="msg-fullname"></h2>' +
          '</div>' +
          '<button type="button" id="msg-close-btn" class="msg-close" aria-label="Close glossary">&times;</button>' +
        '</div>' +
        '<div class="msg-tabs" role="tablist" aria-label="Glossary views">' +
          '<button type="button" role="tab" class="msg-tab" data-gtab="plain">1. Plain English</button>' +
          '<button type="button" role="tab" class="msg-tab" data-gtab="model">2. In This Model</button>' +
          '<button type="button" role="tab" class="msg-tab" data-gtab="exp">3. Experiments &amp; Findings</button>' +
          '<button type="button" role="tab" class="msg-tab" data-gtab="all">4. All Terms (' + TERMS.length + ')</button>' +
        '</div>' +
        '<div id="msg-body" class="msg-body"></div>' +
      '</div>';

    backdropEl.addEventListener('click', function (ev) {
      if (ev.target === backdropEl) closeModal();
    });
    backdropEl.querySelector('#msg-close-btn').addEventListener('click', closeModal);
    backdropEl.querySelectorAll('.msg-tab').forEach(function (btn) {
      btn.addEventListener('click', function () {
        currentTab = btn.getAttribute('data-gtab') || 'plain';
        renderModal();
      });
    });
    document.body.appendChild(backdropEl);
    return backdropEl;
  }

  function renderLinkBtn(label, href, extraCls) {
    const ext = isExternalHref(href) ? ' target="_blank" rel="noopener noreferrer"' : '';
    return '<a class="msg-link-btn ' + (extraCls || '') + '" href="' + escHtml(href) + '"' + ext + '>' + escHtml(label) + '</a>';
  }

  function renderModal() {
    const bd = ensureModal();
    const t = BY_ID[currentTermId] || TERMS[0];
    bd.querySelector('#msg-abbr').textContent = currentTab === 'all' ? (TERMS.length + ' Terms') : t.abbr;
    bd.querySelector('#msg-cat').textContent = currentTab === 'all' ? 'Macro-Sim Glossary' : t.category;
    bd.querySelector('#msg-modal-title').textContent = currentTab === 'all'
      ? 'Interactive Economics & Simulator Glossary'
      : t.full;

    bd.querySelectorAll('.msg-tab').forEach(function (btn) {
      const on = btn.getAttribute('data-gtab') === currentTab;
      btn.classList.toggle('active', on);
      btn.setAttribute('aria-selected', on ? 'true' : 'false');
    });

    const body = bd.querySelector('#msg-body');
    if (currentTab === 'plain') {
      const relHtml = (t.related || []).filter(function (rid) { return Boolean(BY_ID[rid]); }).map(function (rid) {
        const rt = BY_ID[rid];
        return '<button type="button" class="msg-rel-chip" data-jump="' + escHtml(rid) + '">' +
          escHtml(rt.abbr) + ' &middot; ' + escHtml(rt.full) + '</button>';
      }).join('');
      body.innerHTML =
        '<div class="msg-section-lbl">Plain-English Explanation</div>' +
        '<p class="msg-p">' + escHtml(t.plain) + '</p>' +
        '<div class="msg-box"><strong>Real-World Intuition:</strong> ' + escHtml(t.intuition) + '</div>' +
        (relHtml ? '<div class="msg-section-lbl">Related Terms (Click to Jump)</div><div class="msg-chip-row">' + relHtml + '</div>' : '');
    } else if (currentTab === 'model') {
      const idHtml = (t.identifiers || []).map(function (code) {
        return '<span class="msg-code-pill">' + escHtml(code) + '</span>';
      }).join('');
      const rulesHref = resolveHref('rules.html#' + t.rules_anchor);
      const srcHtml = (t.sources || []).map(function (s) {
        return renderLinkBtn('Source: ' + s.label + ' ↗', s.href, 'src');
      }).join('');
      body.innerHTML =
        '<div class="msg-section-lbl">How It Works Inside MacroEconomyV53</div>' +
        '<p class="msg-p">' + escHtml(t.model_rule) + '</p>' +
        (t.formula ? '<div class="msg-section-lbl">Exact Formula / Accounting Identity</div><div class="msg-formula">' + escHtml(t.formula) + '</div>' : '') +
        (idHtml ? '<div class="msg-section-lbl">Simulator Parameters &amp; Telemetry Keys</div><div class="msg-chip-row">' + idHtml + '</div>' : '') +
        '<div class="msg-section-lbl">Decision Rules &amp; Live GitHub Source Code</div>' +
        '<div class="msg-chip-row">' +
          renderLinkBtn('Decision Rules: ' + t.rules_label + (isExternalHref(rulesHref) ? ' ↗' : ' →'), rulesHref, '') +
          srcHtml +
        '</div>';
    } else if (currentTab === 'exp') {
      const findsHtml = (t.findings || []).map(function (f) {
        return '<li>' + escHtml(f) + '</li>';
      }).join('');
      const repHtml = (t.reports || []).map(function (r) {
        const href = resolveHref(r.path);
        return renderLinkBtn('Report: ' + r.label + (isExternalHref(href) ? ' ↗' : ' →'), href, 'exp');
      }).join('');
      const chHtml = (t.chapters || []).map(function (c) {
        const href = resolveHref(c.path);
        return renderLinkBtn('Discussion: ' + c.label + (isExternalHref(href) ? ' ↗' : ' →'), href, 'chat');
      }).join('');
      body.innerHTML =
        '<div class="msg-section-lbl">Empirical Findings (Experiments 1–10)</div>' +
        '<ul class="msg-findings-list">' + findsHtml + '</ul>' +
        (repHtml ? '<div class="msg-section-lbl">Explore Live Interactive Reports</div><div class="msg-chip-row">' + repHtml + '</div>' : '') +
        (chHtml ? '<div class="msg-section-lbl">Design Discussion in Conversation Archive</div><div class="msg-chip-row">' + chHtml + '</div>' : '');
    } else {
      const catHtml = CATEGORIES.map(function (c) {
        return '<button type="button" class="msg-cat-pill' + (dirCategory === c ? ' active' : '') + '" data-gcat="' + escHtml(c) + '">' + escHtml(c) + '</button>';
      }).join('');
      body.innerHTML =
        '<div class="msg-search-wrap">' +
          '<input id="msg-dir-search" class="msg-search-input" type="search" value="' + escHtml(dirQuery) + '" placeholder="Search all ' + TERMS.length + ' terms (e.g. NGDPLT, IOR, MedTFP, Gold, UBI, Spending Coupling)..." />' +
          '<div class="msg-cat-pills">' + catHtml + '</div>' +
        '</div>' +
        '<div id="msg-dir-grid" class="msg-dir-grid"></div>';
      renderDirectoryCards();
      const inp = body.querySelector('#msg-dir-search');
      if (inp) {
        inp.addEventListener('input', function () {
          dirQuery = inp.value || '';
          renderDirectoryCards();
        });
        setTimeout(function () { inp.focus(); }, 20);
      }
      body.querySelectorAll('.msg-cat-pill').forEach(function (btn) {
        btn.addEventListener('click', function () {
          dirCategory = btn.getAttribute('data-gcat') || 'All';
          body.querySelectorAll('.msg-cat-pill').forEach(function (x) {
            x.classList.toggle('active', x.getAttribute('data-gcat') === dirCategory);
          });
          renderDirectoryCards();
        });
      });
    }

    body.querySelectorAll('[data-jump]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        const jid = btn.getAttribute('data-jump');
        if (jid && BY_ID[jid]) {
          currentTermId = jid;
          currentTab = 'plain';
          renderModal();
        }
      });
    });
  }

  function renderDirectoryCards() {
    const bd = ensureModal();
    const grid = bd.querySelector('#msg-dir-grid');
    if (!grid) return;
    const q = (dirQuery || '').trim().toLowerCase();
    const sorted = TERMS.slice().sort(function (a, b) { return a.abbr.localeCompare(b.abbr); });
    const filtered = sorted.filter(function (t) {
      if (dirCategory !== 'All' && t.category !== dirCategory) return false;
      if (!q) return true;
      const hay = (t.abbr + ' ' + t.full + ' ' + t.short + ' ' + t.category + ' ' + (t.identifiers || []).join(' ')).toLowerCase();
      return hay.indexOf(q) !== -1;
    });

    if (!filtered.length) {
      grid.innerHTML = '<div style="color:#94a3b8;font-size:13px;padding:10px 2px;">No glossary terms match "' + escHtml(dirQuery) + '".</div>';
      return;
    }

    grid.innerHTML = filtered.map(function (t) {
      return '<button type="button" class="msg-dir-card' + (t.id === currentTermId ? ' current' : '') + '" data-pick="' + escHtml(t.id) + '">' +
        '<div class="msg-dir-top"><span class="msg-dir-abbr">' + escHtml(t.abbr) + '</span><span class="msg-dir-cat">' + escHtml(t.category) + '</span></div>' +
        '<div class="msg-dir-name">' + escHtml(t.full) + '</div>' +
        '<div class="msg-dir-short">' + escHtml(t.short) + '</div>' +
      '</button>';
    }).join('');

    grid.querySelectorAll('[data-pick]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        const pid = btn.getAttribute('data-pick');
        if (pid && BY_ID[pid]) {
          currentTermId = pid;
          currentTab = 'plain';
          renderModal();
        }
      });
    });
  }

  function openModal(termId, tab) {
    hideTip(true);
    if (termId && BY_ID[termId]) {
      currentTermId = termId;
      currentTab = tab || 'plain';
    } else {
      currentTab = tab || 'all';
    }
    const bd = ensureModal();
    modalOpen = true;
    bd.classList.add('open');
    renderModal();
  }

  function closeModal() {
    if (!backdropEl) return;
    modalOpen = false;
    backdropEl.classList.remove('open');
  }

  // ---- Delegated Interaction Listeners ----
  document.addEventListener('mouseover', function (ev) {
    const chip = ev.target && ev.target.closest ? ev.target.closest('.abbr-chip') : null;
    if (chip) showTip(chip);
  });
  document.addEventListener('mouseout', function (ev) {
    const chip = ev.target && ev.target.closest ? ev.target.closest('.abbr-chip') : null;
    if (chip) hideTip(false);
  });
  document.addEventListener('focusin', function (ev) {
    const chip = ev.target && ev.target.closest ? ev.target.closest('.abbr-chip') : null;
    if (chip) showTip(chip);
  });
  document.addEventListener('focusout', function (ev) {
    const chip = ev.target && ev.target.closest ? ev.target.closest('.abbr-chip') : null;
    if (chip) hideTip(true);
  });
  document.addEventListener('click', function (ev) {
    const chip = ev.target && ev.target.closest ? ev.target.closest('.abbr-chip') : null;
    if (chip) {
      ev.preventDefault();
      ev.stopPropagation();
      openModal(chip.getAttribute('data-term'), 'plain');
    }
  });
  document.addEventListener('keydown', function (ev) {
    if (ev.key === 'Escape') {
      hideTip(true);
      if (modalOpen) closeModal();
      return;
    }
    if ((ev.key === 'Enter' || ev.key === ' ') && ev.target && ev.target.classList && ev.target.classList.contains('abbr-chip')) {
      ev.preventDefault();
      openModal(ev.target.getAttribute('data-term'), 'plain');
    }
  });
  window.addEventListener('scroll', function () { hideTip(true); }, { passive: true });

  // Debounced MutationObserver so dynamically rendered tabs/tables in reports & explorer get chips automatically
  let obsTimer = null;
  function startObserver() {
    if (typeof MutationObserver === 'undefined' || !document.body) return;
    const obs = new MutationObserver(function (mutations) {
      if (isAnnotating) return;
      let shouldRun = false;
      for (let i = 0; i < mutations.length; i++) {
        const t = mutations[i].target;
        if (!t) continue;
        if (t.nodeType === 1 && (
          t.id === 'ms-glossary-tip' ||
          t.id === 'ms-glossary-modal' ||
          t.id === 'ms-glossary-backdrop' ||
          (t.closest && (t.closest('#ms-glossary-modal') || t.closest('#ms-glossary-tip')))
        )) continue;
        if (mutations[i].addedNodes && mutations[i].addedNodes.length > 0) {
          shouldRun = true;
          break;
        }
      }
      if (!shouldRun) return;
      if (obsTimer) clearTimeout(obsTimer);
      obsTimer = setTimeout(function () { annotate(document.body); }, 55);
    });
    obs.observe(document.body, { childList: true, subtree: true });
  }

  function boot() {
    annotate(document.body);
    startObserver();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }

  window.MacroSimGlossary = {
    terms: TERMS,
    byId: BY_ID,
    open: openModal,
    close: closeModal,
    annotate: annotate
  };
})();
"""


def build_glossary_assets() -> int:
    """Writes docs/assets/glossary.css and docs/assets/glossary.js with verified HEAD source anchors."""
    terms = build_glossary_terms()
    # Sanity-check every related ID refers to a valid glossary term
    valid_ids = {t["id"] for t in terms}
    for t in terms:
        for rid in t.get("related", []):
            if rid not in valid_ids:
                raise RuntimeError(f"Glossary term {t['id']} references unknown related term {rid!r}")

    payload = json.dumps(terms, ensure_ascii=False, separators=(",", ":"))
    js_out = GLOSSARY_JS_TEMPLATE.replace("__GLOSSARY_TERMS_JSON__", payload)
    (ASSETS_OUT_DIR / "glossary.css").write_text(GLOSSARY_CSS, encoding="utf-8")
    (ASSETS_OUT_DIR / "glossary.js").write_text(js_out, encoding="utf-8")
    return len(terms)


# ---------------------------------------------------------------------------
# 1. Reports enhancer (copies & injects top navbar + glossary + scrubs local paths)
# ---------------------------------------------------------------------------
def process_reports(reports_src_dir: Optional[Path], tracked_files: set[str]) -> List[str]:
    REPORTS_OUT_DIR.mkdir(parents=True, exist_ok=True)
    processed: List[str] = []

    gloss_head_snip = (
        f"{GLOSS_HEAD_START}\n"
        f'<link rel="stylesheet" href="../assets/glossary.css" />\n'
        f"{GLOSS_HEAD_END}"
    )
    gloss_body_snip = (
        f"{GLOSS_BODY_START}\n"
        f"<script>window.__MACRO_SIM_GLOSSARY_BASE__ = '../';</script>\n"
        f'<script defer src="../assets/glossary.js"></script>\n'
        f"{GLOSS_BODY_END}"
    )

    for meta in REPORTS:
        dst = REPORTS_OUT_DIR / meta.filename
        src = (reports_src_dir / meta.filename) if reports_src_dir else dst
        if not src.exists():
            if dst.exists():
                src = dst
            elif (REPO_ROOT / "results" / meta.filename).exists():
                src = REPO_ROOT / "results" / meta.filename
            else:
                raise FileNotFoundError(f"Missing report HTML: {src}")

        raw = src.read_text(encoding="utf-8")

        # Strip any previous injected navbar or glossary tags so this step is 100% idempotent
        for s_tag, e_tag in (
            (NAV_START, NAV_END),
            (GLOSS_HEAD_START, GLOSS_HEAD_END),
            (GLOSS_BODY_START, GLOSS_BODY_END),
        ):
            raw = re.sub(
                re.escape(s_tag) + r".*?" + re.escape(e_tag) + r"\s*",
                "",
                raw,
                flags=re.S,
            )

        # Scrub any local /Users/ paths if any ever appear
        raw = re.sub(r"file:///Users/[^\s\"'<>]+", "[local-path]", raw, flags=re.IGNORECASE)
        raw = re.sub(r"/Users/[A-Za-z0-9._-]+(?:/[^\s\"'<>]*)?", "[local-path]", raw)

        # Inject glossary CSS into <head>
        m_head = re.search(r"</head>", raw, flags=re.I)
        if m_head:
            raw = raw[: m_head.start()] + gloss_head_snip + "\n" + raw[m_head.start() :]
        else:
            raw = gloss_head_snip + "\n" + raw

        # Inject scoped top navbar right after <body>
        nav = build_report_injected_nav(meta.filename)
        m_body = re.search(r"<body[^>]*>", raw, flags=re.I)
        if m_body:
            insert_at = m_body.end()
            raw = raw[:insert_at] + "\n" + nav + "\n" + raw[insert_at:]
        else:
            raw = nav + "\n" + raw

        # Inject glossary JS right before </body>
        m_end_body = re.search(r"</body>", raw, flags=re.I)
        if m_end_body:
            raw = raw[: m_end_body.start()] + gloss_body_snip + "\n" + raw[m_end_body.start() :]
        else:
            raw = raw + "\n" + gloss_body_snip

        dst.write_text(raw, encoding="utf-8")
        processed.append(meta.filename)

    return processed


# ---------------------------------------------------------------------------
# 2. Conversation Extractor & Renderer (docs/conversation.html + docs/conversation.md)
# ---------------------------------------------------------------------------
def extract_user_text(raw_content: str) -> str:
    m = re.search(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", raw_content, flags=re.S)
    return m.group(1).strip() if m else raw_content.strip()


def load_or_extract_conversation(
    transcript_path: Optional[Path], tracked_files: set[str]
) -> List[Dict[str, Any]]:
    cache_path = DATA_OUT_DIR / "conversation_sanitized.json"

    if transcript_path and transcript_path.exists():
        raw_turns: List[Dict[str, Any]] = []
        with transcript_path.open("r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                obj = json.loads(line)
                t = obj.get("type")
                step = int(obj.get("step_index", -1))
                ts = str(obj.get("created_at", ""))
                content = obj.get("content") or ""

                # Skip pre-project private Google Drive troubleshooting turns (steps 0..74)
                # so zero third-party Drive doc metadata or personal emails enter the archive.
                if step < 75:
                    continue

                if t == "USER_INPUT":
                    txt = extract_user_text(content)
                    if not txt or txt.startswith("<CONTEXT_SUMMARY>"):
                        continue
                    raw_turns.append(
                        {
                            "role": "USER",
                            "step": step,
                            "ts": ts,
                            "content": sanitize_text(txt, tracked_files),
                        }
                    )
                elif t == "PLANNER_RESPONSE" and content.strip():
                    raw_turns.append(
                        {
                            "role": "ASST",
                            "step": step,
                            "ts": ts,
                            "content": sanitize_text(content.strip(), tracked_files),
                        }
                    )

        # Mark intermediate short assistant progress updates (when followed immediately by another ASST turn)
        for idx, turn in enumerate(raw_turns):
            is_progress = (
                turn["role"] == "ASST"
                and idx + 1 < len(raw_turns)
                and raw_turns[idx + 1]["role"] == "ASST"
                and len(turn["content"]) < 1400
            )
            turn["is_progress"] = is_progress
            turn["turn_id"] = f"t{idx + 1:03d}"

        DATA_OUT_DIR.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps(raw_turns, indent=2, ensure_ascii=False), encoding="utf-8")
        return raw_turns

    if cache_path.exists():
        return json.loads(cache_path.read_text(encoding="utf-8"))

    raise FileNotFoundError(
        "No --transcript provided and docs/assets/conversation_sanitized.json does not exist."
    )


def assign_chapter(step: int) -> ChapterDef:
    for ch in CHAPTERS:
        if ch.start_step <= step <= ch.end_step:
            return ch
    return CHAPTERS[-1]


def build_conversation_pages(turns: List[Dict[str, Any]]) -> Tuple[int, int]:
    # Group turns by chapter
    by_chapter: Dict[str, List[Dict[str, Any]]] = {ch.chapter_id: [] for ch in CHAPTERS}
    for t in turns:
        ch = assign_chapter(t["step"])
        by_chapter[ch.chapter_id].append(t)

    # --- Build docs/conversation.md ---
    md_parts: List[str] = [
        "# Macro-Sim — Annotated Research & Development Conversation Archive\n",
        f"> **Live Interactive Version (with search, chapter sidebar & rendered math):** "
        f"[conversation.html]({PAGES_URL}conversation.html) · "
        f"[Macro-Sim Hub]({PAGES_URL}) · [Instruction Guide]({PAGES_URL}guide.html) · "
        f"[Decision Rules]({PAGES_URL}rules.html)\n",
        "> **Privacy & Sanitization Note:** Six brief opening messages troubleshooting a Google Drive "
        "export before loading the simulation PDF have been omitted to avoid publishing private Google "
        "Drive metadata or unrelated third-party documents. All raw tool-call traces, internal scratchpad "
        "thoughts, personal emails, and local `/Users/...` filesystem paths have been stripped or rewritten "
        "into live GitHub and interactive report links.\n",
        f"**Archive Stats:** {len(turns)} visible turns "
        f"({sum(1 for t in turns if t['role'] == 'USER')} User · "
        f"{sum(1 for t in turns if t['role'] == 'ASST')} Assistant) across **{len(CHAPTERS)} chapters**.\n",
        "## Chapters\n",
    ]
    for ch in CHAPTERS:
        cnt = len(by_chapter[ch.chapter_id])
        md_parts.append(f"- [{ch.number}. {ch.title}](#{ch.chapter_id}) *({cnt} turns)*")
    md_parts.append("\n---\n")

    for ch in CHAPTERS:
        ch_turns = by_chapter[ch.chapter_id]
        md_parts.append(f'<a id="{ch.chapter_id}"></a>')
        md_parts.append(f"## Chapter {ch.number}: {ch.title}\n")
        md_parts.append(f"*{ch.summary}*\n")
        ref_bits = []
        for rfile in ch.reports:
            ref_bits.append(f"[Interactive Report: `{rfile}`](reports/{rfile})")
        for csha in ch.commits:
            ref_bits.append(f"[Commit `{csha}`]({GITHUB_REPO}/commit/{csha})")
        for rlbl, ranc in ch.rules_anchors:
            ref_bits.append(f"[Decision Rules: {rlbl}](rules.html#{ranc})")
        if ref_bits:
            md_parts.append("**Cross-links:** " + " · ".join(ref_bits) + "\n")

        for t in ch_turns:
            ts_disp = t["ts"][:16].replace("T", " ") + " UTC" if t["ts"] else ""
            if t["role"] == "USER":
                speaker = "User"
            elif t.get("is_progress"):
                speaker = "Assistant (Progress Update)"
            else:
                speaker = "Assistant"
            md_parts.append(f"### {speaker} · `{t['turn_id']}` · {ts_disp}\n")
            md_parts.append(t["content"] + "\n")
        md_parts.append("---\n")

    (DOCS_DIR / "conversation.md").write_text("\n".join(md_parts), encoding="utf-8")

    # --- Build docs/conversation.html ---
    toc_items = []
    for ch in CHAPTERS:
        cnt = len(by_chapter[ch.chapter_id])
        toc_items.append(
            f'<li><a href="#{ch.chapter_id}">{html.escape(ch.short_title)} '
            f'<span style="color:#64748b;font-family:var(--mono);font-size:11px;">({cnt})</span></a></li>'
        )

    chapters_html: List[str] = []
    for ch in CHAPTERS:
        ch_turns = by_chapter[ch.chapter_id]
        pills: List[str] = []
        for rfile in ch.reports:
            rmeta = next((r for r in REPORTS if r.filename == rfile), None)
            lbl = rmeta.short_label if rmeta else rfile
            pills.append(f'<a class="pill exp" href="reports/{rfile}">📊 {html.escape(lbl)}</a>')
        for rlbl, ranc in ch.rules_anchors:
            pills.append(f'<a class="pill src" href="rules.html#{ranc}">📐 Rules: {html.escape(rlbl)}</a>')
        for csha in ch.commits:
            pills.append(
                f'<a class="pill chat" href="{GITHUB_REPO}/commit/{csha}" target="_blank" '
                f'rel="noopener noreferrer">⎇ Commit {csha}</a>'
            )

        turns_html: List[str] = []
        for t in ch_turns:
            role_cls = "user" if t["role"] == "USER" else ("asst progress" if t.get("is_progress") else "asst")
            role_lbl = "User" if t["role"] == "USER" else ("Progress Update" if t.get("is_progress") else "Assistant")
            ts_disp = t["ts"][:16].replace("T", " ") + " UTC" if t["ts"] else ""
            body_rendered = render_markdown(t["content"], heading_id_prefix=f"{t['turn_id']}-")
            turns_html.append(
                f'<article class="turn {role_cls}" id="{t["turn_id"]}" data-role="{t["role"].lower()}" '
                f'data-progress="{"1" if t.get("is_progress") else "0"}" data-chapter="{ch.chapter_id}">'
                f'<div class="turn-head">'
                f'<span class="turn-role">{role_lbl}</span>'
                f'<div class="turn-meta"><span>{ts_disp}</span><a href="#{t["turn_id"]}">#{t["turn_id"]}</a></div>'
                f'</div>'
                f'<div class="turn-body">{body_rendered}</div>'
                f'</article>'
            )

        chapters_html.append(
            f'<section class="chapter-group" data-chapter-group="{ch.chapter_id}">'
            f'<div class="chapter-banner" id="{ch.chapter_id}">'
            f'<div class="chapter-num">Chapter {ch.number} of {len(CHAPTERS)} · {len(ch_turns)} turns</div>'
            f'<h2>{html.escape(ch.title)}</h2>'
            f'<p>{html.escape(ch.summary)}</p>'
            f'<div class="pill-row">{"".join(pills)}</div>'
            f'</div>'
            f'{"".join(turns_html)}'
            f'</section>'
        )

    u_cnt = sum(1 for t in turns if t["role"] == "USER")
    a_cnt = sum(1 for t in turns if t["role"] == "ASST")
    p_cnt = sum(1 for t in turns if t.get("is_progress"))

    body = f"""<div class="docs-layout">
  <aside class="sidebar">
    <h3>Conversation Chapters</h3>
    <ul class="toc-list">{''.join(toc_items)}</ul>
    <hr />
    <div style="font-size:12px;color:var(--muted);line-height:1.45;">
      <strong>{len(turns)}</strong> turns ({u_cnt} User · {a_cnt} Assistant)<br/>
      <a href="conversation.md">Download / Read Markdown →</a>
    </div>
  </aside>
  <main class="doc-main">
    <div class="doc-section" style="margin-bottom:16px;">
      <h1>Annotated Research Conversation Archive</h1>
      <p>Complete chronological dialogue documenting the design, bug diagnostics, first-principles
      overhauls, and 10 systematic experiments (16 interactive reports) behind <strong>Macro-Sim (AB-SFC v5.9+)</strong>.</p>
      <div class="callout amber" style="margin-bottom:0;">
        <strong>Privacy &amp; Archival Note:</strong> Six brief opening messages locating the source PDF
        in Google Drive have been omitted to avoid publishing private Drive metadata or unrelated
        third-party documents. Raw tool dumps, internal model thoughts, emails, and local machine paths
        have been scrubbed; all code and report links point to live GitHub source lines and hosted
        <code>reports/*.html</code> explorers.
      </div>
    </div>

    <div class="search-bar">
      <input id="conv-search" class="search-input" type="search"
             placeholder="Filter conversation (e.g. 'Gold Standard', 'NGDP', 'Neo-Fisherian', 'Malthus', 'vice_habit', 'UBI')..." />
      <label class="filter-chk">
        <input id="chk-progress" type="checkbox" checked />
        Show {p_cnt} build updates
      </label>
      <label class="filter-chk">
        <input id="chk-user-only" type="checkbox" />
        User turns only
      </label>
      <span id="conv-stat" class="match-stat">{len(turns)} / {len(turns)} turns</span>
    </div>

    {''.join(chapters_html)}
  </main>
</div>"""

    extra_js = """<script>
(function() {
  const input = document.getElementById('conv-search');
  const chkProg = document.getElementById('chk-progress');
  const chkUser = document.getElementById('chk-user-only');
  const stat = document.getElementById('conv-stat');
  const turns = Array.from(document.querySelectorAll('.turn'));
  const groups = Array.from(document.querySelectorAll('.chapter-group'));

  function applyFilter() {
    const q = (input.value || '').trim().toLowerCase();
    const showProg = chkProg.checked;
    const userOnly = chkUser.checked;
    let shown = 0;

    turns.forEach(el => {
      const role = el.dataset.role;
      const isProg = el.dataset.progress === '1';
      let vis = true;
      if (userOnly && role !== 'user') vis = false;
      if (!showProg && isProg) vis = false;
      if (vis && q) {
        if (!el.innerText.toLowerCase().includes(q)) vis = false;
      }
      el.style.display = vis ? '' : 'none';
      if (vis) shown++;
    });

    groups.forEach(g => {
      const anyVisible = Array.from(g.querySelectorAll('.turn')).some(t => t.style.display !== 'none');
      g.style.display = anyVisible ? '' : 'none';
    });

    stat.textContent = shown + ' / ' + turns.length + ' turns';
  }

  input.addEventListener('input', applyFilter);
  chkProg.addEventListener('change', applyFilter);
  chkUser.addEventListener('change', applyFilter);
})();
</script>"""

    html_out = page_shell(
        title="Annotated Conversation Archive",
        active="conversation",
        body_html=body,
        include_katex=True,
        extra_js=extra_js,
    )
    (DOCS_DIR / "conversation.html").write_text(html_out, encoding="utf-8")
    return len(turns), len(CHAPTERS)


# ---------------------------------------------------------------------------
# 3. Hyperlinked Decision Rules & Source Code Map (docs/rules.html)
# ---------------------------------------------------------------------------
def build_rules_page() -> None:
    dr_path = REPO_ROOT / "DECISION_RULES.md"
    raw_md = dr_path.read_text(encoding="utf-8")

    # Map major headings in DECISION_RULES.md to stable anchors + dynamic GitHub source links + chat/report pills
    # Each entry: (heading_substring, anchor_id, toc_label, is_sub, [(src_file, regex, lbl)], [(chat_lbl, ch_id)], [report_file])
    SECTION_META = [
        (
            "### A. Working, Return- & Wage-Sensitive CES Leisure",
            "sec-citizens-labor",
            "1A. Labor, Leisure & Guilds",
            True,
            [
                ("clean_sfc_v5_3.py", r"# 4\. Labor Market", "step_town: Labor Market"),
                ("clean_sfc_v5_3.py", r"# 3\. Multi-Sector Guild", "step_town: Guild Apprenticeships"),
                ("clean_sfc_v5_3.py", r"def _guild_weighted_wage", "_guild_weighted_wage()"),
                ("clean_sfc_v5_3.py", r"if self\.enable_realistic_visibility and self\.enable_mkt_stats_bureau:", "Zero-Lag K=4 Sampling vs. GOV_STATS"),
                ("clean_sfc_v5_3.py", r'hire\.employed_at, hire\.job_tenure_qtrs = "GOV_STATS"', "GOV_STATS Civil-Service Hiring"),
            ],
            [("Ch. 4: Uncapped Labor & Guilds", "ch04-first-principles"), ("Ch. 6: Labor Income Effect", "ch06-policy-grid-sovereign"), ("Ch. 10: Exp 13 Visibility & Stats Bureau", "ch10-ngdp-gold-hub")],
            ["exp13_visibility_modern_state.html", "policy_grid_tax_rrr.html", "exp2_v56_tax_rrr.html"],
        ),
        (
            "### B. Stone–Geary Minimum Subsistence",
            "sec-citizens-consumption",
            "1B. Consumption, Housing & Portfolio",
            True,
            [
                ("clean_sfc_v5_3.py", r"# 7\. Order-Book Housing", "step_town: Housing & CES"),
                ("clean_sfc_v5_0.py", r"def progressive_tax", "progressive_tax() (r_pivot=0.250)"),
                ("clean_sfc_v5_3.py", r"if self\.enable_rent_tax_evasion:", "Endogenous Rent Tax Cheating"),
                ("clean_sfc_v5_3.py", r"staple_mult_cfg =", "2× Staple Pantry & Extrap"),
                ("clean_sfc_v5_3.py", r"def _buy_whole_resale_listing", "_buy_whole_resale_listing()"),
                ("clean_sfc_v5_0.py", r"def _household_default_aversion", "_household_default_aversion()"),
                ("clean_sfc_v5_0.py", r"def _household_portfolio_shares", "_household_portfolio_shares()"),
                ("clean_sfc_v5_3.py", r"if self\.enable_active_survival:", "Active Survival Economy (v6.2)"),
                ("clean_sfc_v5_3.py", r"if self\.enable_food_riots:", "Endogenous Food Riots (v6.2)"),
                ("clean_sfc_v5_3.py", r"def _apply_voluntary_grain_dole", "Speculator Riot Hook (v6.2)"),
                ("clean_sfc_v5_0.py", r"def _crim_eff", "Criminal Record Scarring (v6.3)"),
            ],
            [("Ch. 2: Whole-Home & Luxury", "ch02-repo-upgrades"), ("Ch. 7: Default Aversion & HH Services", "ch07-fiscal-ubi-optionc"), ("Ch. 10: Exp 7, 12, 14 & 15 Tax, Riots & Criminal Record", "ch10-ngdp-gold-hub")],
            ["exp15_eras_speculator_credit.html", "exp14_active_survival_riots.html", "exp12_rent_evasion_flat_tax.html", "exp7_tax_progressivity.html", "macro_explorer_v53.html"],
        ),
        (
            "### C. Illness-Driven Exponential Aging Mortality",
            "sec-citizens-demographics",
            "1C. Illness Mortality & Inheritance",
            True,
            [
                ("clean_sfc_v5_0.py", r"def _settle_estate_sfc", "_settle_estate_sfc()"),
                ("clean_sfc_v5_0.py", r"def illness_age_params", "illness_age_params()"),
                ("clean_sfc_v5_0.py", r"def stationary_adult_age_illness_model", "stationary_adult_age_illness_model()"),
                ("clean_sfc_v5_3.py", r"illness_age_params\(", "Illness Aging Hazard"),
                ("clean_sfc_v5_3.py", r"def _graduate_child", "_graduate_child()"),
            ],
            [("Ch. 4: Illness-Only Aging & Multi-Heir Estates", "ch04-first-principles"), ("Ch. 10: Exp 6 Longevity Century", "ch10-ngdp-gold-hub")],
            ["ngdp_vs_le_trajectories.html", "exp6_longevity_century.html", "macro_explorer_v53.html"],
        ),
        (
            "### D. Toggleable Adult-Only Hazardous / Vice Luxury Markets",
            "sec-vice-markets",
            "1D. Vice Markets & Addiction",
            True,
            [
                ("clean_sfc_v5_3.py", r"def _clear_single_vice_market", "_clear_single_vice_market()"),
                ("clean_sfc_v5_3.py", r"def _clear_vice_markets", "_clear_vice_markets()"),
            ],
            [("Ch. 8: Vice Markets & Addiction Medicine", "ch08-vice-markets")],
            ["vice_markets_60y.html", "exp2_v56_tax_rrr.html"],
        ),
        (
            "## 2. Corporate Bond Market",
            "sec-corp-bonds-land",
            "2. Corporate Bonds, Land & BTL",
            False,
            [
                ("clean_sfc_v5_0.py", r"def _match_two_pointer_corp_bonds", "_match_two_pointer_corp_bonds()"),
                ("clean_sfc_v5_0.py", r"def _write_off_corp_bonds", "_write_off_corp_bonds()"),
                ("clean_sfc_v5_3.py", r"# Secondary Corporate Bond Market", "Secondary Corp Bond Clearing"),
            ],
            [("Ch. 4: Corporate Bonds", "ch04-first-principles"), ("Ch. 5: Malthus sqrt(L) Land", "ch05-malthus-grain")],
            ["macro_explorer_v53.html", "exp1_ior_rrr.html"],
        ),
        (
            "## 3. Physical-Capacity Firms",
            "sec-firms-production",
            "3. Firms, Physical Capacity & Grain",
            False,
            [
                ("clean_sfc_v5_3.py", r"# 5\. Physical-Capacity Production", "step_town: Physical Capacity"),
                ("clean_sfc_v5_0.py", r"def _record_within_firm_rd", "Calibrated Non-Rival R&D (rd_speed_mult)"),
                ("clean_sfc_v5_0.py", r"BEA_DEPR_HOUSING =", "BEA Depreciation Rates"),
                ("clean_sfc_v5_3.py", r"# 4A\. Pre-Harvest Agricultural Grain Futures", "Built-In Deep Futures & 1–4Q Forward Book"),
                ("clean_sfc_v5_3.py", r"self\.spoil_food_perish_eff =", "Cold-Chain Perishable Spoilage"),
                ("clean_sfc_v5_3.py", r"# 5A-i\. Heirloom Gardens:", "Heirloom Gardens & Conversion"),
                ("clean_sfc_v5_3.py", r"# 5A-ii\. Livestock Herds:", "Livestock Herds, Feed Div & Slaughter"),
                ("clean_sfc_v5_3.py", r"# 5A-iii\. Flexible Seasonal Harvest Food-for-Work", "Seasonal Harvest Food-for-Work"),
                ("clean_sfc_v5_3.py", r"# Pass 7A-v6\.0 Natural Social & Ecological Food Resilience Buffers", "Wild Foraging & Extended-Family Kin"),
                ("clean_sfc_v5_3.py", r"# Pass 7A-Relief:", "Optional Targeted Food Relief"),
                ("clean_sfc_v5_3.py", r"deep_scarcity_mult_71 =", "Deep Futures Uncapped Scarcity Clearing"),
                ("clean_sfc_v5_3.py", r"def _effective_capital", "_effective_capital()"),
                ("clean_sfc_v5_3.py", r"# 7\.3 FINANCE_BIZ Commodity Merchant", "Grain Merchant Arbitrage & 3.0q Reserves"),
                ("clean_sfc_v5_3.py", r"def _close_firm_sfc", "Going-Concern M&A & Auction"),
                ("clean_sfc_v5_3.py", r"def _spawn_entrant_firm", "_spawn_entrant_firm()"),
            ],
            [("Ch. 4: Replacing Cobb–Douglas", "ch04-first-principles"), ("Ch. 5: 50/50 Grain & Pantries", "ch05-malthus-grain"), ("Ch. 10: Exp 8–11 Realism, Deep Futures & v6.0", "ch10-ngdp-gold-hub")],
            ["exp11_v60_famine_resilience.html", "exp10_rd_futures_century.html", "exp8_structural_realism_s1.html", "macro_explorer_v53.html"],
        ),
        (
            "## 4. Profit-Seeking Banks",
            "sec-banks-ior-fdic",
            "4. Banks, IOR, Monetary & Fiscal",
            False,
            [
                ("clean_sfc_v5_3.py", r"def _resolve_bank_if_failed", "_resolve_bank_if_failed()"),
                ("clean_sfc_v5_0.py", r"def _perceived_bank_car", "_perceived_bank_car() (v6.1 Visibility)"),
                ("clean_sfc_v5_0.py", r"# Voluntary dealer sales respect Held-to-Maturity", "HTM Dealer Solvency Guard"),
                ("clean_sfc_v5_3.py", r"# v6\.1 Bank Solvency Disclosure", "Step 1: Bank Audits (GOV_AUDIT) & Early PCA"),
                ("clean_sfc_v5_0.py", r"def _bank_lending_car_floor", "_bank_lending_car_floor() (+1.5pp PCA)"),
                ("clean_sfc_v5_3.py", r"def _execute_bank_pa_merger", "Dynamic Bank P&A Merger"),
                ("clean_sfc_v5_3.py", r"def _spawn_entrant_bank", "Citizen-Syndicate Bank Entry"),
                ("clean_sfc_v5_3.py", r"# 1\. Quarterly Interest on Reserves", "Step 1: IOR & Coupons"),
                ("clean_sfc_v5_0.py", r"def set_monetary_regime", "set_monetary_regime()"),
                ("clean_sfc_v5_0.py", r"def _fed_omo_buy_tbills", "_fed_omo_buy_tbills()"),
                ("clean_sfc_v5_0.py", r"def _gold_fed_headroom_cents", "_gold_fed_headroom_cents()"),
                ("clean_sfc_v5_3.py", r"def _step_gold_standard_operations", "_step_gold_standard_operations()"),
                ("clean_sfc_v5_0.py", r"def _auction_treasury_to_private", "_auction_treasury_to_private()"),
                ("clean_sfc_v5_3.py", r"def _execute_sovereign_default_haircut", "_execute_sovereign_default_haircut()"),
                ("clean_sfc_v5_0.py", r"def _init_historical_era_state", "Three-Era Historical Regimes (v6.3)"),
                ("clean_sfc_v5_3.py", r"def _transition_historical_era", "Endogenous Era Transitions (v6.3)"),
                ("clean_sfc_v5_3.py", r"def _spawn_speculator_bank", "Speculator Permissive Banks (v6.3)"),
                ("clean_sfc_v5_3.py", r"def _assign_repayment_track_if_needed", "Irreversible Repayment Tracks (v6.3)"),
                ("clean_sfc_v5_3.py", r"c_sc = 0\.0 if not self\.coupled_spending", "Spending Coupling (0.0–3.0)"),
                ("clean_sfc_v5_3.py", r"essentials_price_idx_raw =", "Food & Housing Real Numéraires"),
            ],
            [
                ("Ch. 6: Sovereign Bond Market", "ch06-policy-grid-sovereign"),
                ("Ch. 7: Zero-Debt UBI & Option C", "ch07-fiscal-ubi-optionc"),
                ("Ch. 9: Exp 1–3 IOR & Fed Dominance", "ch09-exp1-3-ior-fed"),
                ("Ch. 10: Exp 4–15 NGDP, Gold & v6.3 Eras", "ch10-ngdp-gold-hub"),
            ],
            ["exp15_eras_speculator_credit.html", "exp13_visibility_modern_state.html", "exp9_structural_realism_s2.html", "exp6_longevity_century.html", "exp5_gold_standard.html", "exp4_ngdp_century.html", "exp3_fed_dominance.html", "exp1_ior_rrr.html", "fiscal_v55_explorer.html"],
        ),
    ]

    # Split DECISION_RULES.md cleanly into sections by top/sub headings and inject cross-link pill strips
    lines = raw_md.splitlines()
    blocks: List[Tuple[str, Optional[Tuple[Any, ...]], List[str]]] = []
    cur_title = "Overview"
    cur_meta: Optional[Tuple[Any, ...]] = None
    cur_lines: List[str] = []

    def match_meta(line: str) -> Optional[Tuple[Any, ...]]:
        for m in SECTION_META:
            if line.startswith(m[0]):
                return m
        return None

    for line in lines:
        if line.startswith("# "):
            continue  # rendered in hero banner
        mm = match_meta(line)
        if mm or line.startswith("## 1. "):
            if cur_lines:
                blocks.append((cur_title, cur_meta, cur_lines))
            cur_title = line.lstrip("# ").strip()
            cur_meta = mm
            cur_lines = [line]
        else:
            cur_lines.append(line)
    if cur_lines:
        blocks.append((cur_title, cur_meta, cur_lines))

    def render_pill_strip(meta: Tuple[Any, ...]) -> str:
        _, _, _, _, srcs, chats, exps = meta
        pills: List[str] = []
        for sfile, spat, slbl in srcs:
            txt_lbl, href = gh_source_link(sfile, spat, slbl)
            pills.append(
                f'<a class="pill src" href="{href}" target="_blank" rel="noopener noreferrer">'
                f'⌥ {html.escape(txt_lbl)}</a>'
            )
        for clbl, cid in chats:
            pills.append(f'<a class="pill chat" href="conversation.html#{cid}">💬 {html.escape(clbl)}</a>')
        for rfile in exps:
            rmeta = next((r for r in REPORTS if r.filename == rfile), None)
            rlbl = rmeta.short_label if rmeta else rfile
            pills.append(f'<a class="pill exp" href="reports/{rfile}">📊 {html.escape(rlbl)}</a>')
        return f'<div class="pill-row">{"".join(pills)}</div>'

    # Render each section card with searchable class
    sections_html: List[str] = []
    for title_txt, meta, sec_lines in blocks:
        sec_id = meta[1] if meta else ("sec-citizens-top" if "Citizens" in title_txt else "sec-overview")
        extra_anchors = ""
        if sec_id == "sec-banks-ior-fdic":
            # Add convenient jump anchors inside Section 4 for Monetary Regimes, Fiscal/UBI, Sovereign Bonds
            extra_anchors = (
                '<span id="sec-monetary-regimes"></span>'
                '<span id="sec-fiscal-tax-ubi"></span>'
                '<span id="sec-sovereign-bonds"></span>'
            )
        heading_line = sec_lines[0] if sec_lines and sec_lines[0].startswith("#") else ""
        rest_md = "\n".join(sec_lines[1:] if heading_line else sec_lines)
        heading_html = render_markdown(heading_line) if heading_line else ""
        pill_html = render_pill_strip(meta) if meta else ""
        body_rendered = render_markdown(rest_md)

        sections_html.append(
            f'<section class="doc-section rule-block" id="{sec_id}">'
            f"{extra_anchors}{heading_html}{pill_html}{body_rendered}"
            f"</section>"
        )

    # Build dynamic Source Code Map table (12 steps of step_town + key v5.0 accounting methods)
    code_map_rows = [
        ("10-Pair SFC Invariant Auditor", "validate_sfc() checks all 10 exact bilateral balance-sheet pairs to $0.00 drift", "clean_sfc_v5_3.py", r"def validate_sfc"),
        ("Step 1 · IOR, Coupons & FDIC", "Pays IOR (unsterilized or Treasury-sterilized), T-bill coupons, deposit interest, FDIC assessments", "clean_sfc_v5_3.py", r"# 1\. Quarterly Interest on Reserves"),
        ("Step 2 · Sector Switching", "Retools unprofitable firms; sells up to 60% of excess machinery to peers with zero destruction", "clean_sfc_v5_3.py", r"# 2\. Sector Switching"),
        ("Step 3 · Guild Apprenticeships", "Multi-sector GUILD_SECTORS retraining weighted by wages + direct R&D earnings", "clean_sfc_v5_3.py", r"# 3\. Multi-Sector Guild"),
        ("Step 4 · Labor & CES Leisure", "No-caste hiring, return-sensitive CES work hours, continuous spending_coupling (0.0–3.0) public services & physical-capacity orders", "clean_sfc_v5_3.py", r"# 4\. Labor Market"),
        ("Step 4A · Grain Futures Contracting", "FINANCE_BIZ dealers lock 1q forward staple contracts with 50% pre-harvest cash advances before farm hiring (v5.8 default ON)", "clean_sfc_v5_3.py", r"# 4A\. Pre-Harvest Agricultural Grain Futures"),
        ("Continuous Spending Coupling", "Scales baseline real public services & transfers smoothly across [0.0, 3.0] (0.0=fixed, 1.0=bit-exact 0.72+0.28*tax_mult, 3.0=full)", "clean_sfc_v5_3.py", r"c_sc = 0\.0 if not self\.coupled_spending"),
        ("Step 5 · Physical Production & B2G", "output = min(cap_l, cap_k), BEA geometric depreciation, B2B supply chains, pro-rata farm land rent, Step 5B futures harvest delivery & B2G", "clean_sfc_v5_3.py", r"# 5\. Physical-Capacity Production"),
        ("Non-Rival Direct R&D & R&D Power", "Normalizes real researcher effort by fixed t=0 baseline scale (28.0) scaled by rd_power_mult (0.10–1.50, default 1.00 = bit-exact v5.9)", "clean_sfc_v5_0.py", r"def _record_within_firm_rd"),
        ("Deep Multi-Quarter Grain Futures", "Optional enable_deep_futures (default False): 3.0q target warehouse reserves, 70%-LTV bank inventory loans, 1–4q forward curve (40% adv), uncapped scarcity clearing & household crisis liquidity", "clean_sfc_v5_3.py", r"deep_scarcity_mult_71 ="),
        ("Supply vs. Entitlement Famine Telemetry", "Separates physical food shortages (supply_famine_flag) from Sen affordability/price-spike famines (entitlement_famine_flag)", "clean_sfc_v5_3.py", r"entitlement_famine_flag_tel ="),
        ("Empirical U.S. BEA Depreciation", "Official BEA Fixed Assets geometric rates (housing 0.40%/q, structures 0.65%/q, infra 0.70%/q, machinery 2.90%/q; use_bea_depreciation=True)", "clean_sfc_v5_0.py", r"BEA_DEPR_HOUSING ="),
        ("Going-Concern M&A & Liquidation", "Two-stage distressed firm resolution: peer firm absorption or Sec. 363 individual turnaround at max(50% book, 35% 10y rev), then multi-buyer auction", "clean_sfc_v5_3.py", r"def _close_firm_sfc"),
        ("Step 6 · Taxes, Transfers & Debt", "Wage-indexed 4-bracket progressive income tax with continuous revenue-pivoted tax_progressivity (-0.5..2.5, r_pivot=0.250), pensions/UI, mortgage servicing", "clean_sfc_v5_3.py", r"# 6\. Pensions, Child/Family Allowance"),
        ("Revenue-Pivoted Tax Progressivity", "Rotates 4 tax brackets around r_pivot=0.250 (-0.5 Regr → 0.0 Flat → 1.0 Bit-Exact Std → 2.5 Ultra) with Q1/Q5 effective rate & specialist work-hours telemetry", "clean_sfc_v5_0.py", r"def progressive_tax"),
        ("Endogenous Rent Tax Evasion", "Optional enable_rent_tax_evasion (default OFF): landlords compare exact marginal bracket rate against 2.5× random audits + 6% collusion cost, splitting savings via cash-under-the-table rent discounts ($0.00 SFC)", "clean_sfc_v5_3.py", r"if self\.enable_rent_tax_evasion:"),
        ("Step 7 · Housing, CES & Pantries", "Order-book whole-home resales, rent-vs.-buy, Stone–Geary CES, 50/50 pantries & grain merchants", "clean_sfc_v5_3.py", r"# 7\. Order-Book Housing"),
        ("Active Survival Economy (v6.2)", "Default-ON off-the-books pre-mortality survival margins: health>=0.30 desperate gigs + same-quarter gig-to-food spend, household work-for-food barter, and 85% edible survival pilfering ($0.00 SFC)", "clean_sfc_v5_3.py", r"if self\.enable_active_survival:"),
        ("Endogenous Food Riots & Speculator Hook (v6.2)", "Default-ON collective hunger tipping-point hazard vs. policing + visible hoards: storms FINANCE_BIZ granaries then farms, collateral damage, casualties, 3q +150bp CapEx chill, non-omniscient last_riot_obs & speculator_riot_policy_fn", "clean_sfc_v5_3.py", r"if self\.enable_food_riots:"),
        ("Three-Era Endogenous Historical Regimes (v6.3)", "Default-ON endogenous regime evolution across Era 1 (19th-C 20%-CAR Classical Gold), Era 2 (New Deal / Bretton Woods Taylor 2.5%, Prog 1.75), and Era 3 (Modern Pure Fiat Taylor 2.0%+IOR, asymmetric deficit ratchet) on rolling 8q >=2/3 crisis triggers with par gold-coin settlement ($0.00 SFC)", "clean_sfc_v5_3.py", r"def _transition_historical_era"),
        ("Speculator Banks, Usury Caps & Pawn Foreclosures (v6.3)", "Endogenous speculator bank charters gated by usury_cap_pct (default 36%), Type A formal-wage-only garnished loans, Type B 85%-LTV home pawn loans (3q default REO seizure into speculator rentals), irreversible repayment_intended/unintended tracks & bread-dole fallback ($0.00 SFC)", "clean_sfc_v5_3.py", r"def _spawn_speculator_bank"),
        ("Criminal Record Scarring & Crime Professionalism (v6.3)", "Gradual criminal_record from illegal vice & property crime (crim_eff = 1 - exp(-1.15*rec)): background-check formal hiring rejection, GOV_* disqualification >=0.30, higher cash/till/fence extraction & up to −62% collateral damage", "clean_sfc_v5_0.py", r"def _crim_eff"),
        ("Step 7.5 · Vice Markets", "Adult-only Walrasian intoxicants & hazardous services (2× legal vs. 5× illegal), vice_habit", "clean_sfc_v5_3.py", r"def _clear_vice_markets"),
        ("Step 8 · Portfolio & Bond Auctions", "Net-worth default aversion, primary sovereign T-bill auctions, secondary corporate bond market", "clean_sfc_v5_3.py", r"# Smooth Household Financial Portfolio"),
        ("Step 8.5 · Monetary Policy OMOs", "Zero-sum SFC Open-Market Purchases/Sales (ZLB QE & Friedman Base Growth rule)", "clean_sfc_v5_3.py", r"# Automatic Monetary Policy Open-Market"),
        ("Step 8.5 · Gold Standard Physics", "Statutory 40%/100% cover cap, price-elastic gold mining, coin-hoarding runs, Bagehot redeposits & 1929/Klondike shocks", "clean_sfc_v5_3.py", r"def _step_gold_standard_operations"),
        ("Step 9 · Sovereign Yield & Default", "Walrasian sovereign yield discovery, No-Backstop restructuring haircuts vs. Option C flight", "clean_sfc_v5_3.py", r"# Endogenous Market-Clearing Sovereign"),
        ("Step 10 · Monetary Rate Update", "Inertial PD+integral NGDP Level/Growth, Taylor Rule, Friedman Base-Money, or Gold Standard Bank-of-England defense rate", "clean_sfc_v5_3.py", r"# Monetary Regime Telemetry"),
        ("Bank Resolution & FDIC Waterfall", "CAR < 3% triggers 8-quarter receivership, insider clawback, uninsured bail-in, FDIC & bridge", "clean_sfc_v5_3.py", r"def _resolve_bank_if_failed"),
        ("Dynamic Multi-Bank Entry & P&A Exit", "Endogenous Bank1..BankN charters (citizen-syndicate ROE entry) & zero-sum P&A mergers for insolvent peers (v5.9 default ON)", "clean_sfc_v5_3.py", r"def _execute_bank_pa_merger"),
        ("Walrasian Gig Clearing & Skill Scarring", "O(N log N) market-clearing HH gig services (45% informal leakage, policing-sensitive disputes) + out-of-guild specialist proficiency scarring", "clean_sfc_v5_3.py", r"def _clear_gig_market"),
        ("Smooth Concave Schooling & Uncapped Fiscal", "school_quality = 0.35 + 0.75 * t/(t+0.048) anchored to actual dependent kids + low-schooling crime penalty + uncapped fisc_scale", "clean_sfc_v5_3.py", r"enable_smooth_fiscal_school"),
        ("Organic CapEx, Bio Fertility & Job-Switch Know", "Smooth k_util>=0.62 CapEx ramp, ages 18–46 biological fertility clock, luxury-housing 4+ kid families & 18% specialist job-switch diffusion", "clean_sfc_v5_3.py", r"def _bio_fertility_age_mult"),
        ("Realistic Starting Age Pyramid", "Optional t=0 stationary illness-mortality survival curve (ages 18–98), age-conditional illness & matched 0–17 cohort density (default OFF)", "clean_sfc_v5_0.py", r"def stationary_adult_age_illness_model"),
        ("Food & Housing Real Numéraires", "Read-only Staple Food clearing price, Whole-Home / Rent-Year purchasing power & 50/50 Essentials Indices for GDP & HH income", "clean_sfc_v5_3.py", r"essentials_price_idx_raw ="),
        ("Multi-Heir Estate Settlement", "Splits all financial assets, land, rentals, pantries & equity_shares evenly across adult heirs", "clean_sfc_v5_0.py", r"def _settle_estate_sfc"),
    ]
    map_tr = []
    for name, desc, sfile, pat in code_map_rows:
        lbl, href = gh_source_link(sfile, pat)
        map_tr.append(
            f'<tr><td><strong>{html.escape(name)}</strong></td>'
            f'<td>{html.escape(desc)}</td>'
            f'<td><a class="pill src" href="{href}" target="_blank" rel="noopener noreferrer">{html.escape(lbl)}</a></td></tr>'
        )

    code_map_html = f"""<section class="doc-section rule-block" id="sec-source-map">
  <h2>Master Source Code &amp; Accounting Architecture Map</h2>
  <p>Direct line-accurate links into the live GitHub repository (automatically resolved by <code>scripts/build_docs.py</code> from
  <a href="{GITHUB_BLOB}/clean_sfc_v5_3.py" target="_blank" rel="noopener noreferrer">clean_sfc_v5_3.py</a> and
  <a href="{GITHUB_BLOB}/clean_sfc_v5_0.py" target="_blank" rel="noopener noreferrer">clean_sfc_v5_0.py</a>).</p>
  <div class="tbl-wrap">
    <table>
      <thead><tr><th>Subsystem / Step</th><th>Behavioral &amp; Accounting Mechanism</th><th>Exact Source Location</th></tr></thead>
      <tbody>{''.join(map_tr)}</tbody>
    </table>
  </div>
</section>"""

    toc_links = [
        '<li><a href="#sec-overview">Overview &amp; Zero-Sum SFC</a></li>',
        '<li><a href="#sec-citizens-labor" class="toc-sub">1A. Labor, Leisure &amp; Guilds</a></li>',
        '<li><a href="#sec-citizens-consumption" class="toc-sub">1B. Housing, CES &amp; Portfolio</a></li>',
        '<li><a href="#sec-citizens-demographics" class="toc-sub">1C. Illness Aging &amp; Estates</a></li>',
        '<li><a href="#sec-vice-markets" class="toc-sub">1D. Vice Markets &amp; Addiction</a></li>',
        '<li><a href="#sec-corp-bonds-land">2. Corporate Bonds &amp; Malthus Land</a></li>',
        '<li><a href="#sec-firms-production">3. Firms, Physical Capacity &amp; Grain</a></li>',
        '<li><a href="#sec-banks-ior-fdic">4. Banks, IOR, Monetary &amp; Fiscal</a></li>',
        '<li><a href="#sec-source-map">5. Live Source Code Map</a></li>',
    ]

    body = f"""<div class="docs-layout" id="top">
  <aside class="sidebar">
    <h3>Decision Rules Index</h3>
    <ul class="toc-list">{''.join(toc_links)}</ul>
    <hr />
    <div style="font-size:12px;color:var(--muted);line-height:1.5;">
      Source: <a href="{GITHUB_BLOB}/DECISION_RULES.md" target="_blank" rel="noopener noreferrer">DECISION_RULES.md ↗</a><br/>
      Every blue pill jumps straight to the exact line in GitHub source code.
    </div>
  </aside>
  <main class="doc-main">
    <div class="doc-section" style="margin-bottom:16px;">
      <h1>Hyperlinked Decision Rules &amp; Source Code Map</h1>
      <p>Plain-English behavioral equations for every citizen, business, bond investor, commercial bank,
      Treasury auction, and Central Bank rule in <code>MacroEconomyV53</code>—cross-linked directly to
      <span class="pill src">⌥ GitHub Source Lines</span>,
      <span class="pill chat">💬 Design Discussions</span>, and
      <span class="pill exp">📊 Interactive Experiments</span>.</p>
    </div>

    <div class="search-bar">
      <input id="rules-search" class="search-input" type="search"
             placeholder="Filter decision rules (e.g. 'gold_standard', 'sterilize_ior', 'NGDP', 'vice_habit', 'aversion', 'FDIC', 'Malthus', 'UBI')..." />
      <span id="rules-stat" class="match-stat">All sections shown</span>
    </div>

    {''.join(sections_html)}
    {code_map_html}
  </main>
</div>"""

    extra_js = """<script>
(function() {
  const input = document.getElementById('rules-search');
  const stat = document.getElementById('rules-stat');
  const blocks = Array.from(document.querySelectorAll('.rule-block'));
  input.addEventListener('input', () => {
    const q = (input.value || '').trim().toLowerCase();
    let shown = 0;
    blocks.forEach(b => {
      const hit = !q || b.innerText.toLowerCase().includes(q);
      b.style.display = hit ? '' : 'none';
      if (hit) shown++;
    });
    stat.textContent = q ? (shown + ' / ' + blocks.length + ' sections match') : 'All sections shown';
  });
})();
</script>"""

    (DOCS_DIR / "rules.html").write_text(
        page_shell("Hyperlinked Decision Rules", "rules", body, include_katex=True, extra_js=extra_js),
        encoding="utf-8",
    )


# ---------------------------------------------------------------------------
# 4. Hyperlinked Instruction System (docs/guide.html)
# ---------------------------------------------------------------------------
def build_guide_page() -> None:
    src_explorer = gh_source_link("explorer_v53.py", r"def main", "explorer_v53.py")
    src_api = gh_source_link("explorer_v53.py", r"def do_POST", "explorer_v53.py (Live API)")
    src_manual = gh_source_link("manual_policy_sim_v53.py", r"def main", "manual_policy_sim_v53.py")
    src_regime = gh_source_link("clean_sfc_v5_0.py", r"def set_monetary_regime", "set_monetary_regime()")
    src_omo = gh_source_link("clean_sfc_v5_0.py", r"def _fed_omo_buy_tbills", "_fed_omo_buy_tbills()")
    src_tx = gh_source_link("tx_inspector_v53.py", r"def main", "tx_inspector_v53.py")
    src_stress = gh_source_link("stress_test_v5_0.py", r"def run_50_seed_stress_suite", "stress_test_v5_0.py")

    toc = [
        ("install", "1. Install & Verify Locally"),
        ("explorer", "2. Interactive Browser Explorer"),
        ("monetary-menu", "3. Unified Monetary Regime Menu"),
        ("fiscal-toggles", "4. Fiscal, Sovereign & Vice Toggles"),
        ("batch-experiments", "5. Running & Extending Experiments"),
        ("tx-audit", "6. Auditing Ledgers & T-Accounts"),
        ("rebuild-docs", "7. Rebuilding This Docs Hub"),
    ]
    toc_html = "".join(f'<li><a href="#{tid}">{html.escape(lbl)}</a></li>' for tid, lbl in toc)

    body = f"""<div class="docs-layout">
  <aside class="sidebar">
    <h3>Instruction System</h3>
    <ul class="toc-list">{toc_html}</ul>
    <hr />
    <div style="font-size:12px;color:var(--muted);line-height:1.5;">
      Looking for the economic equations?<br/>
      <a href="rules.html">→ Hyperlinked Decision Rules</a><br/>
      <a href="index.html#experiments">→ 21 Interactive Reports</a>
    </div>
  </aside>

  <main class="doc-main">
    <div class="doc-section">
      <h1>Macro-Sim Hyperlinked Instruction System</h1>
      <p>Everything you need to install <strong>Macro-Sim (AB-SFC v6.3)</strong> locally, explore
      counterfactual policy worlds interactively in your browser, configure all 6 Monetary Policy
      Regimes (including the first-principles Gold Standard), calibrated Non-Rival R&amp;D Speed
      (<code>rd_speed_mult</code> = <code>1.0×</code> default), permanent Built-In Deep Grain Futures,
      the complete <strong>v6.0 Natural Food-Resilience Agro-Ecosystem</strong> (0.85q Initial Warehouses,
      Livestock Buffer, Heirloom Gardens, Cold-Chain Spoilage, ρ=0.82 Shocks, Seasonal Food-for-Work, Wild
      Foraging &amp; Extended-Family Kin Sharing), <strong>v6.1 Epistemic Visibility</strong> (4q lagged/noisy
      bank disclosures + live stress signals + zero-lag local <code>K=4</code> sampling), <strong>v6.2 Organic
      Survival &amp; Civil Unrest</strong> (<strong>Active Survival</strong> &amp; endogenous <strong>Food
      Riots</strong> + <code>speculator_riot_policy_fn</code>), <strong>v6.3 Three-Era Endogenous Historical
      Regimes, Speculator Permissive Banks, Statutory Usury Caps &amp; Criminal Record Scarring</strong>, optional
      <strong>Modern State Features (Default: Off)</strong> (Targeted Food Relief, Bank Audits
      <code>GOV_AUDIT</code> &amp; Stats Bureau <code>GOV_STATS</code>), endogenous <strong>Rent Tax
      Evasion</strong>, v5.8/v5.9 Structural Realism toggles, and Fiscal/Vice dials, audit exact double-entry
      ledgers, and run multi-seed century experiments.</p>
      <div class="pill-row">
        <a class="pill src" href="{src_explorer[1]}" target="_blank" rel="noopener noreferrer">⌥ {src_explorer[0]}</a>
        <a class="pill src" href="{src_manual[1]}" target="_blank" rel="noopener noreferrer">⌥ {src_manual[0]}</a>
        <a class="pill src" href="{src_stress[1]}" target="_blank" rel="noopener noreferrer">⌥ {src_stress[0]}</a>
        <a class="pill exp" href="reports/exp15_eras_speculator_credit.html">📊 New: Exp 15 Historical Eras &amp; Speculator Credit</a>
        <a class="pill exp" href="reports/exp14_active_survival_riots.html">📊 Exp 14 Active Survival &amp; Food Riots</a>
        <a class="pill exp" href="reports/exp13_visibility_modern_state.html">📊 Exp 13 Visibility &amp; Modern State</a>
        <a class="pill exp" href="reports/exp12_rent_evasion_flat_tax.html">📊 Exp 12 Rent Tax Evasion</a>
        <a class="pill exp" href="reports/exp11_v60_famine_resilience.html">📊 Exp 11 v6.0 Food Resilience</a>
        <a class="pill exp" href="reports/exp10_rd_futures_century.html">📊 Exp 10 R&amp;D &amp; Deep Futures</a>
        <a class="pill exp" href="reports/exp9_structural_realism_s2.html">📊 Exp 9 Stage 2 &amp; 3k Scale</a>
        <a class="pill exp" href="reports/exp8_structural_realism_s1.html">📊 Exp 8 Stage 1 Realism</a>
        <a class="pill exp" href="reports/exp7_tax_progressivity.html">📊 Exp 7 Tax Progressivity</a>
        <a class="pill exp" href="reports/ngdp_vs_le_trajectories.html">📊 NGDP vs. LE Trajectories</a>
        <a class="pill exp" href="reports/exp6_longevity_century.html">📊 Exp 6 Longevity &amp; Pop</a>
        <a class="pill exp" href="reports/exp5_gold_standard.html">📊 Exp 5 Gold Standard Study</a>
        <a class="pill exp" href="reports/exp4_ngdp_century.html">📊 Exp 4 NGDP Century Study</a>
        <a class="pill chat" href="conversation.html#ch10-ngdp-gold-hub">💬 Unified Menu, Gold &amp; Exp 6</a>
      </div>
    </div>

    <section class="doc-section" id="install">
      <h2>1. Install &amp; Verify Locally (macOS / Linux / Windows)</h2>
      <p><strong>Requirements:</strong> Python <strong>3.11+</strong> (CPU-only runs require only
      <code>numpy</code>; the simulator uses zero heavy ML frameworks for macroeconomic runs).</p>

      <h3>macOS &amp; Linux</h3>
      <div class="code-box">
        <button class="copy-btn">Copy</button>
<pre><code>git clone {GITHUB_REPO}.git
cd macro-sim
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip &amp;&amp; pip install -r requirements.txt

# Quick 10-year sanity check (~1 second, verifies exact $0.00 SFC drift)
python manual_policy_sim_v53.py --years 10 --fed 4.0 --tax-top 35 --market-clearing-treasury</code></pre>
      </div>

      <h3>Windows (PowerShell)</h3>
      <div class="code-box">
        <button class="copy-btn">Copy</button>
<pre><code>git clone {GITHUB_REPO}.git
cd macro-sim
py -3.11 -m venv .venv
.venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
python manual_policy_sim_v53.py --years 10 --fed 4.0 --tax-top 35 --market-clearing-treasury</code></pre>
      </div>

      <h3>Run the 50-Seed Adversarial Verification Gate</h3>
      <p>Verify zero crashes, zero NaN/Inf, and exact <code>$0.00</code> Stock-Flow Consistency across
      all 10 bilateral balance-sheet pairs under extreme ZLB (0.5%) and Volcker (16%) shocks:</p>
      <div class="code-box">
        <button class="copy-btn">Copy</button>
<pre><code># Test all 3 Treasury modes (Legacy Fed, Market-Clearing No-Backstop, Option C Backstop)
python stress_test_v5_0.py --all-treasury-modes

# Add Interest on Reserves or test both Vice modes (Illegal 5x vs Legal 2x)
python stress_test_v5_0.py --all-treasury-modes --pay-ior
python stress_test_v5_0.py --market-clearing-treasury --no-fed-backstop --both-vice-modes</code></pre>
      </div>
    </section>

    <section class="doc-section" id="explorer">
      <h2>2. Using the Interactive Browser Explorer (<code>explorer_v53.py</code>)</h2>
      <div class="pill-row">
        <a class="pill src" href="{src_explorer[1]}" target="_blank" rel="noopener noreferrer">⌥ {src_explorer[0]}</a>
        <a class="pill src" href="{src_api[1]}" target="_blank" rel="noopener noreferrer">⌥ Live HTTP API (/api/*)</a>
        <a class="pill exp" href="reports/macro_explorer_v53.html">📊 Example Explorer Output</a>
        <a class="pill chat" href="conversation.html#ch03-explorer-banks">💬 Explorer Architecture Discussion</a>
      </div>
      <p><code>explorer_v53.py</code> builds a self-contained HTML dashboard with yearly serialized
      checkpoints (<code>results/checkpoints/&lt;branch&gt;/year_N.pkl</code>). Passing <code>--serve</code>
      launches a local HTTP server (<code>http://127.0.0.1:8765/macro_explorer_v53.html</code>) backed by
      live endpoints so you can step forward, fork counterfactual branches from any year, switch monetary
      regimes, and compare trajectories side by side directly in your browser.</p>

      <div class="code-box">
        <button class="copy-btn">Copy</button>
<pre><code># 1. Start a fresh 30-year baseline and launch the live interactive web app
python explorer_v53.py --reset-branches --branch baseline --years 30 --seed 42 \\
  --market-clearing-treasury --serve

# 2. Or branch counterfactuals from the CLI starting from an exact saved Year-10 micro-state:
python explorer_v53.py --fork-from baseline:10 --branch ngdp4_y10 --years 40 \\
  --monetary-regime ngdp_level --monetary-target-pct 4.0

python explorer_v53.py --fork-from baseline:10 --branch volcker_y10 --years 40 \\
  --fed 16.0 --tax-top 35 --no-pay-ior

# 3. List or remove saved branches
python explorer_v53.py --list-branches
python explorer_v53.py --delete-branch volcker_y10</code></pre>
      </div>

      <h3>What You Can Do Inside the Live Browser Explorer</h3>
      <ul>
        <li><strong>Step Quarters Forward (<code>POST /api/step</code>):</strong> Extend the active branch by any number of quarters while optionally updating policy parameters mid-run.</li>
        <li><strong>Branch Counterfactual Worlds from Any Year (<code>POST /api/branch</code>):</strong> Pick any saved parent branch and fork year (e.g., Year 10), change taxes, <strong>continuous Tax Progressivity (<code>-0.50–2.50</code> slider + 7 presets + live <code>B1/B2/B3/B4</code> preview)</strong>, RRR, <strong>continuous Spending Coupling (<code>0.00–3.00</code> slider + 6 quick presets)</strong>, sovereign mode, vice legality, IOR sterilization, or Monetary Policy Regime, and overlay both worlds on every chart from the exact same pre-fork micro-state.</li>
        <li><strong>Interactive 75-Term Abbreviation Glossary:</strong> Hover any underlined economic abbreviation (such as <code>SFC</code>, <code>NGDPLT</code>, <code>IOR</code>, <code>RRR</code>, <code>CAR</code>, <code>MedTFP</code>, <code>Historical Eras</code>, <code>Speculator Banks</code>, <code>Usury Cap</code>, <code>Pawn Foreclosure</code>, <code>Criminal Record</code>, <code>Active Survival</code>, <code>Food Riots</code>, <code>Perceived CAR</code>, <code>Bank Audits</code>, <code>Stats Bureau</code>, <code>Rent Tax Evasion</code>, <code>Livestock Buffer</code>, <code>Heirloom Gardens</code>, <code>Cold-Chain Spoilage</code>, <code>Wild Foraging</code>, <code>Targeted Food Relief</code>, <code>Deep Grain Futures</code>, <code>Dynamic Banking</code>, <code>Gig Clearing</code>, <code>Skill Scarring</code>, <code>Biological Fertility</code>, <code>BEA Depreciation</code>, <code>Going-Concern M&amp;A</code>, <code>Option C</code>, <code>Spending Coupling</code>, <code>Tax Progressivity</code>, <code>Essentials Index</code>, or <code>Staple Pantry</code>) for an instant tooltip, or click it (or the top-bar <strong>Glossary</strong> button) to open the 4-tab drawer with plain-English intuition, exact simulator formulas &amp; source links, empirical findings, and a searchable A–Z directory.</li>
        <li><strong>Reset &amp; Seed New Worlds (<code>POST /api/reset</code>):</strong> Clear branches and bootstrap a brand-new world seed with your chosen initial policy menu (including the optional <strong>Realistic Age Pyramid (t=0)</strong> toggle, default OFF).</li>
        <li><strong>Inspect Deep Macro &amp; Micro Panels:</strong>
          <ul>
            <li><em>Purchasing Power (Non-Perishable Food &amp; Housing) &amp; Macro:</em> Nominal vs. CPI-Real vs. <strong>50/50 Staple Food + Housing Essentials-Real</strong> GDP &amp; household income per adult, physical <strong>Staple Food units/adult</strong>, <strong>Whole Homes/adult/yr</strong>, and <strong>Rent-Years/adult</strong>, plus CPI inflation, unemployment, wages, TFP frontier, and real life expectancy.</li>
            <li><em>Government vs. Private Debt (% of GDP &amp; $k):</em> Side-by-side tracking of sovereign T-bills against the 3 private debt pillars—<strong>Firm Bank Loans</strong>, <strong>Household Mortgages</strong>, and <strong>Corporate Bonds</strong>—plus sovereign yields, defaults, and Zero-Debt UBI.</li>
            <li><em>Bank Solvency &amp; FDIC Resolution:</em> Individual bank Basel CAR, reserves vs. statutory requirements, IOR payouts, and 4-tier FDIC receivership events.</li>
            <li><em>Real Economy, Pantries &amp; Vice:</em> Cultivated Malthusian land parcels, <code>FINANCE_BIZ</code> grain storage arbitrage, household food pantries, vice street prices, addiction prevalence (<code>vice_habit</code>), and medical recovery.</li>
          </ul>
        </li>
      </ul>
    </section>

    <section class="doc-section" id="monetary-menu">
      <h2>3. Unified Monetary Policy Regime Menu</h2>
      <div class="pill-row">
        <a class="pill src" href="{src_regime[1]}" target="_blank" rel="noopener noreferrer">⌥ {src_regime[0]}</a>
        <a class="pill src" href="{src_omo[1]}" target="_blank" rel="noopener noreferrer">⌥ {src_omo[0]}</a>
        <a class="pill src" href="rules.html#sec-monetary-regimes">📐 Monetary &amp; Gold Rules</a>
        <a class="pill exp" href="reports/exp5_gold_standard.html">📊 Exp 5: Gold Standard vs. History</a>
        <a class="pill exp" href="reports/exp4_ngdp_century.html">📊 Exp 4: 5-Way Century Horse Race</a>
        <a class="pill exp" href="reports/exp3_fed_dominance.html">📊 Exp 3: IOR &amp; Volcker Dominance</a>
      </div>
      <p>All automatic targeting regimes live on <strong>one unified selector</strong> (<code>--monetary-regime</code>
      in CLI and the <em>Monetary Policy Regime</em> dropdown in <code>explorer_v53.py</code>) and default
      to <strong><code>fixed_rate</code> (Off)</strong> for 100% bit-for-bit backwards compatibility.</p>

      <div class="tbl-wrap">
        <table>
          <thead>
            <tr>
              <th>Regime / Toggle</th>
              <th>CLI Flag &amp; Value</th>
              <th>Mechanism</th>
              <th>Empirically Tested In</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td><strong>Fixed Rate (Off — Default)</strong></td>
              <td><code>--monetary-regime fixed_rate</code><br/><code>--fed 4.0</code></td>
              <td>Manual or stochastic Fed rate; zero automatic OMO or targeting feedback.</td>
              <td><a href="reports/exp3_fed_dominance.html">Exp 3</a> · <a href="reports/exp4_ngdp_century.html">Exp 4</a></td>
            </tr>
            <tr>
              <td><strong>NGDP Level Targeting</strong></td>
              <td><code>--monetary-regime ngdp_level</code><br/><code>--monetary-target-pct 4.0</code></td>
              <td>Tracks deterministic level path \\(Y^*_t = Y_0 (1+g^*)^{{(t-t_0)/4}}\\) via inertial PD+integral rate rule (ZLB \\(\\ge 0\\), uncapped upside), regime-aware expectations, and ZLB Open-Market QE + unwind.</td>
              <td><a href="reports/exp4_ngdp_century.html">Exp 4 (Winner: 28.7% LogRMS)</a></td>
            </tr>
            <tr>
              <td><strong>NGDP Growth Targeting</strong></td>
              <td><code>--monetary-regime ngdp_growth</code><br/><code>--monetary-target-pct 4.0</code></td>
              <td>Same inertial rule with \\(k_{{\\text{{lvl}}}} = 0\\): responds purely to YoY NGDP growth gap (bygones are bygones; base drift accumulates over a century).</td>
              <td><a href="reports/exp4_ngdp_century.html">Exp 4 (Horse Race)</a></td>
            </tr>
            <tr>
              <td><strong>Taylor Rule (Inflation)</strong></td>
              <td><code>--monetary-regime taylor_rule</code><br/><code>--monetary-target-pct 2.0</code></td>
              <td>Inertial Taylor rule targeting YoY CPI inflation + unemployment gap anchored to trailing real GDP growth EMA as neutral \\(r^*\\).</td>
              <td><a href="reports/exp4_ngdp_century.html">Exp 4 (Horse Race)</a></td>
            </tr>
            <tr>
              <td><strong>Friedman Base Growth</strong></td>
              <td><code>--monetary-regime base_money_growth</code><br/><code>--monetary-target-pct 4.0</code></td>
              <td>Grows unborrowed bank reserves \\(R^*_t = R_0 (1+k)^{{(t-t_0)/4}}\\) via exact zero-sum SFC OMOs while <code>policy_rate</code> floats endogenously to clear reserve demand.</td>
              <td><a href="reports/exp4_ngdp_century.html">Exp 4</a> · <a href="reports/exp5_gold_standard.html">Exp 5</a></td>
            </tr>
            <tr>
              <td><strong>Gold Standard (Convertible Bullion)</strong></td>
              <td><code>--monetary-regime gold_standard</code><br/><code>--gold-cover-pct 40</code> (or <code>100</code>)<br/><code>--gold-mining-mode elastic|fixed</code><br/><code>--gold-hoarding-runs</code><br/><code>--gold-shock-mode none|drain_1929|discovery_boom</code></td>
              <td>Hard physical bullion reserve ceiling (\\(40\\%\\) 1913 Fed vs. \\(100\\%\\) Peel's Act), strictly \\(\\$0.00\\) Fed monetization, price-elastic endogenous gold mining (~3-yr lag &amp; Friedman real labor cost), household physical coin hoarding runs with Bagehot redeposits, floating Bank-of-England gold-defense rate, and optional historical bullion shocks.</td>
              <td><a href="reports/exp5_gold_standard.html">Exp 5 (Gold vs. History)</a></td>
            </tr>
            <tr>
              <td><strong>Pay Interest on Reserves</strong></td>
              <td><code>--pay-ior</code> / <code>--no-pay-ior</code><br/><em>(default: Off)</em></td>
              <td>Pays quarterly Central Bank IOR at \\(0.90 \\times \\text{{policy\\_rate}}\\) on net unborrowed reserves. Eliminates the Reserve-Tax Paradox at high RRR; when unsterilized at high rates, prints reserve income (Neo-Fisherian channel).</td>
              <td><a href="reports/exp1_ior_rrr.html">Exp 1</a> · <a href="reports/exp3_fed_dominance.html">Exp 3</a></td>
            </tr>
            <tr>
              <td><strong>Treasury-Sterilized IOR</strong></td>
              <td><code>--sterilize-ior</code> / <code>--no-sterilize-ior</code><br/><em>(default: Off)</em></td>
              <td>Funds IOR strictly out of Treasury <code>tsa_fed</code> (financed by taxes / private T-bill auctions) with <strong>zero net base-money creation</strong>, completely eliminating Neo-Fisherian reserve-printing feedback.</td>
              <td><a href="reports/exp4_ngdp_century.html">Exp 4 (Sterilization Sweep)</a></td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <section class="doc-section" id="fiscal-toggles">
      <h2>4. Fiscal, Sovereign Bond &amp; Structural Toggles</h2>
      <div class="tbl-wrap">
        <table>
          <thead>
            <tr>
              <th>Toggle</th>
              <th>CLI Flags (Default)</th>
              <th>Behavior</th>
              <th>Docs &amp; Evidence</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td><strong>Market-Clearing Treasury</strong></td>
              <td><code>--market-clearing-treasury</code><br/><em>(default: False in core; True in Exp 1–4)</em></td>
              <td>Treasury funds deficits via private primary T-bill auctions to households &amp; banks with endogenous Walrasian sovereign yield discovery instead of automatic Fed monetization.</td>
              <td><a href="rules.html#sec-sovereign-bonds">Rules</a> · <a href="reports/sovereign_century_2x2.html">Sovereign 2×2</a></td>
            </tr>
            <tr>
              <td><strong>Fed Backstop (Option C)</strong></td>
              <td><code>--no-fed-backstop</code> (default)<br/><code>--fed-backstop</code></td>
              <td><strong>Off (default):</strong> Zero Fed monetization (<code>Fed.tbills == $0</code>), hard budget constraint + zero-sum pro-rata sovereign restructuring haircuts.<br/><strong>On (Option C):</strong> Emergency Fed monetization on shortfalls triggers real-asset flight &amp; CPI inflation.</td>
              <td><a href="reports/fiscal_v55_explorer.html">v5.5 Study</a> · <a href="reports/exp4_ngdp_century.html">Exp 4 Collision</a></td>
            </tr>
            <tr>
              <td><strong>Continuous Spending Coupling</strong></td>
              <td><code>--spending-coupling &lt;0.0..3.0&gt;</code> (default <code>1.0</code>)<br/><em>Legacy aliases:</em> <code>--coupled-spending</code> (1.0) · <code>--decoupled-spending</code> (0.0)</td>
              <td>Controls how strongly baseline public services, B2G procurement, and transfers scale with tax rates: <code>1.0</code> at <code>0.0</code> (Off/Fixed), bit-exact <code>0.72 + 0.28 * tax_mult</code> at <code>1.0</code> (Standard), and <code>max(0.10, 1 + c * 0.28 * (tax_mult - 1))</code> for any continuous strength <code>c ∈ [0.0, 3.0]</code> (slider + presets <code>0.0 Off</code>, <code>0.5 Mild</code>, <code>1.0 Standard</code>, <code>1.5 Strong</code>, <code>2.0 High</code>, <code>3.0 Full</code> in <code>explorer_v53.py</code>).</td>
              <td><a href="rules.html#sec-fiscal-tax-ubi">Rules</a> · <a href="reports/sovereign_century_2x2.html">Sovereign 2×2</a> · <a href="reports/exp6_longevity_century.html">Exp 6</a></td>
            </tr>
            <tr>
              <td><strong>Revenue-Pivoted Tax Progressivity</strong></td>
              <td><code>--tax-progressivity &lt;-0.5..2.5&gt;</code><br/><em>(default: <code>1.0</code> Standard, bit-exact)</em></td>
              <td>Rotates all 4 income tax brackets around revenue-neutral pivot <code>r_pivot = 0.250</code>: <code>-0.5</code> Regressive, <code>0.0</code> Flat, <code>1.0</code> Standard (exact legacy rates), <code>2.0</code> Postwar Steep, <code>2.5</code> Ultra Steep—keeping century <code>Tax/GDP</code> within <code>0.6–1.0 pp</code> while steering Step 4 leisure, Step 6 taxes, and Step 7 vice without confounding <code>spending_coupling</code> (slider + 7 presets + live <code>B1/B2/B3/B4</code> preview in <code>explorer_v53.py</code>).</td>
              <td><a href="rules.html#sec-citizens-consumption">Rules</a> · <a href="reports/exp7_tax_progressivity.html">Exp 7 (36 Worlds)</a> · <a href="reports/exp12_rent_evasion_flat_tax.html">Exp 12 (27 Worlds)</a></td>
            </tr>
            <tr>
              <td><strong>Endogenous Rent Tax Cheating</strong></td>
              <td><code>--rent-tax-evasion</code><br/><em>(default: False / Off)</em></td>
              <td>Landlords evaluate their exact finite-difference marginal bracket tax rate against random police/registry audits (<code>p_audit = min(22%, 4% + 8%·police_ratio)</code>, <code>2.5×</code> penalty) plus <code>6%</code> collusion friction; when profitable, tenant &amp; landlord collude via a cash-under-the-table rent discount (up to <code>18%</code>) keeping rent off <code>last_gross_cents</code> at exact <code>$0.00</code> SFC drift.</td>
              <td><a href="rules.html#sec-citizens-consumption">Rules</a> · <a href="reports/exp12_rent_evasion_flat_tax.html">Exp 12 (27 Worlds)</a></td>
            </tr>
            <tr>
              <td><strong>Vice Markets &amp; Legality</strong></td>
              <td><code>--vice-markets</code> (default On)<br/><code>--vice-illegal</code> (default 5×) vs.<br/><code>--vice-legal</code> (2×)</td>
              <td>Adult-only Walrasian intoxicants &amp; hazardous services. Legal adds 10% excise + income tax with 0 seizures; Illegal is untaxed with police seizures/fines &amp; <code>~2.25×</code> street premium.</td>
              <td><a href="rules.html#sec-vice-markets">Rules</a> · <a href="reports/vice_markets_60y.html">Vice 60-Yr</a></td>
            </tr>
            <tr>
              <td><strong>Realistic Init Demographics</strong></td>
              <td><code>--realistic-init-demographics</code><br/><em>(default: False / Off)</em></td>
              <td>Samples starting <code>t=0</code> adults (ages 18–98) &amp; initial <code>illness_severity</code> directly from the model's exact stationary illness-mortality Markov chain with matching <code>0–17</code> child cohort density and older established landlords—eliminating the legacy 63–65 gap &amp; Decade-1 death wave while preserving exact <code>$0.00</code> SFC (default OFF is 100% bit-for-bit identical).</td>
              <td><a href="rules.html#sec-citizens-demographics">Rules</a> · <a href="{src_explorer[1]}" target="_blank" rel="noopener noreferrer">Explorer Toggle</a></td>
            </tr>
            <tr>
              <td><strong>Non-Perishable Staple Pantry Mult</strong></td>
              <td><code>--staple-pantry-mult &lt;0.5..4.0&gt;</code><br/><em>(default: <code>2.0</code>; <code>1.0</code> = legacy)</em></td>
              <td>Scales household initial <code>t=0</code> and Step 7.2 target non-perishable staple food reserves (<code>3%/qtr</code> spoilage, leaving high-spoilage <code>25%/qtr</code> perishables unchanged). Default <code>2.0×</code> doubles realized staple holdings (<code>0.366u → 0.743u/ad</code>, <code>p=0.0134</code>), cuts century famine quarters <code>−25%</code>, and lifts Year-100 population <code>+432</code> souls; setting <code>1.0</code> with extrapolation OFF reproduces legacy runs 100% bit-for-bit.</td>
              <td><a href="rules.html#sec-citizens-consumption">Rules</a> · <a href="{src_explorer[1]}" target="_blank" rel="noopener noreferrer">Explorer Slider</a></td>
            </tr>
            <tr>
              <td><strong>Food-Price Extrapolation (1q)</strong></td>
              <td><code>--food-price-extrapolation</code><br/><em>(default: False / Off)</em></td>
              <td>When ON, households forecast 1-quarter food-price log growth via 8Q AR(1) against storage carry (<code>~4%/qtr</code>): conserving &amp; stockpiling non-perishable staples when expected price growth beats carry, and drawing down &amp; deferring restocking when prices fall. Dampens volatility at <code>1×</code> (<code>−1.97 pp</code>, <code>p=0.053</code>), but turns pro-cyclical at <code>2×</code> (crowding out merchant grain <code>−54%</code> and cutting mean staple holdings <code>−0.150u</code>, <code>p=0.020</code>).</td>
              <td><a href="rules.html#sec-citizens-consumption">Rules</a> · <a href="{src_explorer[1]}" target="_blank" rel="noopener noreferrer">Explorer Toggle</a></td>
            </tr>
            <tr>
              <td><strong>v5.8 Stage 1 Structural Realism (4 Toggles)</strong></td>
              <td><code>--no-rd-divide-by-capital</code> (default)<br/><code>--use-bea-depreciation</code> (default)<br/><code>--enable-grain-futures</code> (default)<br/><code>--enable-going-concern-ma</code> (default)<br/><em>Legacy exact:</em> flip all 4 flags</td>
              <td>Enables Non-Rival R&amp;D (fixed <code>28.0</code> unit norm), U.S. BEA geometric depreciation (<code>0.40%/0.65%/0.70%/2.90%</code> per qtr), Pre-Harvest Agricultural Grain Futures (<code>50%</code> cash advances + harvest delivery), and Going-Concern Distressed M&amp;A (peer firm or Sec. 363 individual turnaround) + Multi-Buyer Liquidation Auction. Flipping all 4 reproduces legacy <code>v5.7</code> runs 100% bit-for-bit.</td>
              <td><a href="rules.html#sec-firms-production">Rules</a> · <a href="reports/exp8_structural_realism_s1.html">Exp 8 (18 Worlds)</a></td>
            </tr>
            <tr>
              <td><strong>v5.9 Stage 2 Structural Realism &amp; Town Scale (6 Controls)</strong></td>
              <td><code>--enable-dynamic-banking</code> (default) · <code>--init-banks 4</code><br/><code>--enable-smooth-fiscal-school</code> (default)<br/><code>--enable-gig-clearing</code> (default)<br/><code>--enable-organic-dynamics</code> (default)<br/><code>--init-adults 1000</code> (or <code>3000</code>)<br/><em>v5.8 exact:</em> flip all 4 toggles OFF</td>
              <td>Enables Dynamic Multi-Bank Entry &amp; P&amp;A Merger Exit (<code>Bank1..BankN</code>), Smooth Concave <code>school_quality</code> (<code>0.35</code> floor) + Low-Schooling Crime + Uncapped <code>fisc_scale</code>, Walrasian Gig Clearing + Specialist Skill Scarring + <code>45%</code> Informal Leakage, Smooth CapEx + Biological Fertility (<code>18–46</code>) + Luxury-Housing <code>4+</code> Kids + Job-Switch Know Diffusion, and proportional <code>1,000–3,000</code> adult town scaling (1-click <code>v5.9 Default</code> / <code>v5.8</code> / <code>v5.7 Legacy</code> presets in <code>explorer_v53.py</code>).</td>
              <td><a href="rules.html#sec-banks-ior-fdic">Rules</a> · <a href="reports/exp9_structural_realism_s2.html">Exp 9 (19 Worlds)</a></td>
            </tr>
            <tr>
              <td><strong>v6.0 Calibrated R&amp;D Speed &amp; Built-In Deep Futures</strong></td>
              <td><code>--rd-speed-mult &lt;0.25..4.0&gt;</code><br/><em>(default: <code>1.00×</code> = legacy <code>25%</code> power; presets <code>0.5×/1.0×/1.5×/2.0×</code>; legacy alias <code>--rd-power-mult</code>)</em><br/><code>--enable-deep-futures</code> <em>(built-in default ON)</em></td>
              <td>Calibrates non-rival R&amp;D baseline to <code>0.0050 * rd_speed_mult</code> so <code>1.0×</code> matches 20th-century TFP (~<code>3×–5×</code>) and promotes <code>3.0q</code> leveraged Deep Uncapped Multi-Quarter Grain Futures (<code>1–4q</code> forward curve, <code>40%</code> upfront advances, <code>70%</code>-LTV bank inventory credit, uncapped scarcity clearing) to a permanent built-in feature. Passing <code>--rd-speed-mult 4.0 --no-enable-deep-futures</code> plus turning v6.0 buffers off reproduces <code>v5.10</code> 100% bit-for-bit.</td>
              <td><a href="rules.html#sec-firms-production">Rules</a> · <a href="reports/exp11_v60_famine_resilience.html">Exp 11 (24 Worlds)</a> · <a href="reports/exp10_rd_futures_century.html">Exp 10 (30 Worlds)</a></td>
            </tr>
            <tr>
              <td><strong>v6.0 Natural Food-Resilience Agro-Ecosystem (5 Controls)</strong></td>
              <td><code>--init-merchant-grain-qtrs 0.85</code> (default)<br/><code>--enable-v60-livestock</code> (default)<br/><code>--enable-v60-heirloom</code> (default)<br/><code>--enable-v60-cold-chain</code> (default)<br/><code>--enable-v60-social-forage</code> (default)</td>
              <td>Seeds <code>0.85q</code> commercial grain warehouses at <code>t=0</code> (eliminating Decade 1–2 bootstrap famines <code>19.3→0.0q</code>, <code>p=0.029**</code>), adds Livestock Herds (milk, wool B2B, drought feed/vice diversion &amp; emergency meat slaughter), Heirloom Gardens (<code>2×</code> labor, no FarmTFP, dual food+luxury+health, emergency conversion &amp; <code>1q</code> remediation), Consumer-Durables Cold-Chain Spoilage (<code>25%→12%</code> halved-slope floor), and <code>ρ=0.82</code> correlated farm shocks + Seasonal Food-for-Work + Wild Foraging + Extended-Family (<code>parent_id</code>) Kin Sharing (omniscient private charity removed)—keeping century famines down at <code>~4.6–5.3q</code> via pure natural/kin buffers.</td>
              <td><a href="rules.html#sec-firms-production">Rules</a> · <a href="reports/exp11_v60_famine_resilience.html">Exp 11 (24 Worlds)</a> · <a href="reports/exp12_rent_evasion_flat_tax.html">Exp 12 (27 Worlds)</a></td>
            </tr>
            <tr>
              <td><strong>Targeted Means-Tested Food Relief (Modern State)</strong></td>
              <td><code>--enable-targeted-food-relief</code><br/><em>(default: False / Off)</em></td>
              <td>Optional last-resort Treasury food vouchers strictly for households still below <code>0.80</code> nutrition after markets, foraging, and extended-family kin sharing (hard-budget TSA, exact <code>$0.00</code> SFC). In Exp 11 (V5), costs just <code>$125.6k</code>/century (<code>0.0%</code> terminal PubDebt/GDP) while eliminating <strong>100% of famines (<code>0.0q</code> across all 1,200 quarters, <code>p=0.038**</code>)</strong>.</td>
              <td><a href="rules.html#sec-firms-production">Rules</a> · <a href="reports/exp11_v60_famine_resilience.html">Exp 11 (V5 vs V4)</a></td>
            </tr>
            <tr>
              <td><strong>v6.1 Realistic Epistemic Visibility</strong></td>
              <td><code>--enable-realistic-visibility</code><br/><em>(default: True / On; <code>--no-enable-realistic-visibility</code> = exact v6.0 parity)</em></td>
              <td>Replaces omniscient balances &amp; census stats with (1) 4-quarter lagged/noisy <code>bank_reported_car</code> (<code>±1.5pp</code> noise + <code>+0.6pp</code> window-dressing) offset immediately by live receivership/failure events &amp; desperation deposit-rate spreads (<code>&gt;150bp</code>) + HTM dealer solvency, and (2) <strong>zero-lag</strong> current-quarter local <code>K=4</code> firm sampling for wages, vacancies &amp; sector ROIs—preserving famine resilience (<code>8.0q</code> vs <code>9.7q</code>) while making bank opacity real (<code>3.88pp</code> CAR RMSE).</td>
              <td><a href="rules.html#sec-banks-ior-fdic">Rules</a> · <a href="reports/exp13_visibility_modern_state.html">Exp 13 (21 Worlds)</a></td>
            </tr>
            <tr>
              <td><strong>Modern State: Bank Audits (<code>GOV_AUDIT</code>)</strong></td>
              <td><code>--enable-bank-audits</code><br/><em>(default: False / Off inside collapsed Modern State menu)</em></td>
              <td>Hires standing civil-service bank examiners (<code>max(3, round(1.5·N_banks))</code> @ <code>1.35w</code> via hard-budget TSA, <code>$0.00</code> SFC) cutting bank CAR reporting lag <code>4q→1q</code> (<code>0.40pp</code> unbiased RMSE) + <strong>Early PCA</strong> dividend freeze &amp; <code>+1.5pp</code> CAR floor below <code>6.5%</code> CAR / <code>3.8%</code> leverage. Cuts Fiat bank failures <code>−49%</code> &amp; FDIC bailouts <code>−74%</code>, and slashes Gold-40% peak coin hoarding <strong><code>−42.8%</code> (<code>p=0.0057***</code>)</strong> while lifting Gold LE <code>+12.2y</code>.</td>
              <td><a href="rules.html#sec-banks-ior-fdic">Rules</a> · <a href="reports/exp13_visibility_modern_state.html">Exp 13 (E2 &amp; E6)</a></td>
            </tr>
            <tr>
              <td><strong>Modern State: Stats Bureau (<code>GOV_STATS</code>)</strong></td>
              <td><code>--enable-mkt-stats-bureau</code><br/><em>(default: False / Off inside collapsed Modern State menu)</em></td>
              <td>Hires standing statistical staff (<code>max(4, round(6·pop_scale))</code> @ <code>1.25w</code> via hard-budget TSA, <code>$0.00</code> SFC) replacing local <code>K=4</code> sampling with current-quarter low-noise town surveys (<code>0.90%</code> wage / <code>0.42pp</code> ROI residual error). At <code>0.422%</code> GDP payroll, significantly cuts Fiat century bank failures <strong><code>−56%</code> (<code>p=0.0091***</code>)</strong> and bail-in haircuts <code>−75%</code> (<code>p=0.052*</code>).</td>
              <td><a href="rules.html#sec-citizens-labor">Rules</a> · <a href="reports/exp13_visibility_modern_state.html">Exp 13 (E3 &amp; E4)</a></td>
            </tr>
            <tr>
              <td><strong>v6.2 Active Survival Economy</strong></td>
              <td><code>--enable-active-survival</code><br/><em>(default: True / On under Organic Survival &amp; Civil Unrest; <code>--no-enable-active-survival</code> = exact v6.1 parity)</em></td>
              <td>Adds three off-the-books pre-mortality survival margins at exact <code>$0.00</code> SFC: (1) desperate gig entry down to <code>health &gt;= 0.30</code> + immediate same-quarter gig-to-food buying, (2) household work-for-food domestic barter (spare staple pantry or cash-for-chores, max 2 helpers/employer), and (3) <code>85%</code> edible survival food pilfering from farms/granaries. Significantly cuts Fiat famines <strong><code>−58%</code> (<code>p=0.0339**</code>)</strong> and Gold-40% Entitlement Famines <code>−65%</code> (<code>0.0q</code> in 2/3 worlds, <code>+14.7y</code> LE).</td>
              <td><a href="rules.html#sec-citizens-consumption">Rules</a> · <a href="reports/exp14_active_survival_riots.html">Exp 14 (S1 &amp; G1)</a></td>
            </tr>
            <tr>
              <td><strong>v6.2 Endogenous Food Riots &amp; Speculator Hook</strong></td>
              <td><code>--enable-food-riots</code><br/><em>(default: True / On under Organic Survival &amp; Civil Unrest; <code>--no-enable-food-riots</code> = exact v6.1 parity)</em></td>
              <td>Collective hunger tipping-point hazard vs. policing (<code>0.055 + 0.032·police/100</code>) amplified by visible hoards &amp; momentum; exposes non-omniscient <code>last_riot_obs</code> and <code>speculator_riot_policy_fn</code> prior to dice roll. Mobs storm leveraged <code>FINANCE_BIZ</code> granaries then farms (<code>85%</code> eaten / <code>15%</code> spilled), cause collateral damage &amp; casualties, and trigger a 3q <code>+150 bp</code> CapEx/lending chill. Rare in Fiat (<code>0.7q</code>, <code>$9k</code> loss), severe in Gold 40% (<code>22.7q</code>, <code>$559.7k</code> speculator loss, <code>$534.4k</code> damage).</td>
              <td><a href="rules.html#sec-citizens-consumption">Rules</a> · <a href="reports/exp14_active_survival_riots.html">Exp 14 (S2 &amp; G2)</a></td>
            </tr>
            <tr>
              <td><strong>v6.3 Three-Era Historical Regimes</strong></td>
              <td><code>--enable-historical-eras</code><br/><code>--historical-era-mode endogenous</code><br/><em>(modes: <code>endogenous</code>, <code>era1_gold</code>, <code>era2_bretton_woods</code>, <code>era3_modern_fiat</code>; <code>--no-enable-historical-eras</code> = exact v6.2 parity)</em></td>
              <td>Evolves organically from <strong>Era 1</strong> (19th-C 20%-CAR Classical Gold, 22% deposit pass-through, 38% double-liability clawback, lean balanced budget) → <strong>Era 2</strong> (New Deal / Bretton Woods Taylor 2.5%, Prog 1.75, symmetric stabilization &amp; postwar paydown) → <strong>Era 3</strong> (Modern Pure Fiat Taylor 2.0%+IOR, Prog 0.85, asymmetric deficit ratchet) strictly on rolling 8q <code>≥2/3</code> crisis triggers with par gold-coin settlement (<code>$0.00</code> SFC). Rehabilitates Classical Gold bank failures <code>−61%</code> vs. old thin-CAR Gold (<code>189.7→73.3</code>).</td>
              <td><a href="rules.html#sec-banks-ior-fdic">Rules</a> · <a href="reports/exp15_eras_speculator_credit.html">Exp 15 (24 Worlds)</a></td>
            </tr>
            <tr>
              <td><strong>v6.3 Speculator Permissive Banks &amp; Usury Cap</strong></td>
              <td><code>--enable-speculator-banks</code><br/><code>--usury-cap-pct 36.0</code><br/><em>(default: True, 36.0% APR; <code>--no-enable-speculator-banks</code> = exact v6.2 parity)</em></td>
              <td>Endogenous speculator bank charters (profitability gated by external <code>usury_cap_pct</code>) issuing Type A unsecured formal-wage-only garnished loans (<code>30%</code> of <code>formal_wage_paid_q</code> above <code>0.45w</code>, never off-the-books gig/vice/crime) and Type B <code>85%</code>-LTV home pawn loans (3q default REO seizure into speculator rentals), with irreversible <code>repayment_intended/unintended</code> tracks &amp; bread-dole fallback. In Exp 15, a moderate <code>15%</code> cap peaks Real Output/Ad (<code>$523</code>) with <code>0.0q</code> riots/famines, while <code>36%–100%</code> unleashes pawn foreclosures (<code>306/209</code>), underground exits (<code>33</code>), and spec bank failures (<code>32.7–43.3</code>).</td>
              <td><a href="rules.html#sec-banks-ior-fdic">Rules</a> · <a href="reports/exp15_eras_speculator_credit.html">Exp 15 (H0–H3 &amp; L1s)</a></td>
            </tr>
            <tr>
              <td><strong>v6.3 Criminal Record Scarring &amp; Professionalism</strong></td>
              <td><code>--enable-criminal-record</code><br/><em>(default: True / On; <code>--no-enable-criminal-record</code> = exact v6.2 parity)</em></td>
              <td>Illegal vice trading (<code>+0.045/q</code>, <code>+0.16</code> on seizure) and property crime (<code>+0.07/inc</code>) accumulate <code>criminal_record</code> (<code>crim_eff = 1 − exp(−1.15·rec)</code>), increasing private formal-hiring rejection (up to <code>88%</code>), barring <code>GOV_*</code> jobs at <code>crim_eff &gt;= 0.30</code>, and professionalizing crime toward higher revenue-to-damage ratios (<code>−62%</code> clumsy vandalism).</td>
              <td><a href="rules.html#sec-citizens-consumption">Rules</a> · <a href="reports/exp15_eras_speculator_credit.html">Exp 15</a></td>
            </tr>
            <tr>
              <td><strong>Manual Policy &amp; Schedules</strong></td>
              <td><code>--tax-top 35 --reserve-req 10 --gov-spend 1.0</code><br/><code>--schedule "21:fed=14.0,tax_top=24,rrr=20,gov=0.55"</code></td>
              <td>Pin top tax bracket (~10%/23%/35% Tax/GDP at 15/35/55), statutory RRR (<code>0%–100%</code> narrow banking), government scale, or schedule mid-run regime shifts. Use <code>--interactive</code> in <code>manual_policy_sim_v53.py</code> for a live quarter-by-quarter REPL.</td>
              <td><a href="{src_manual[1]}" target="_blank" rel="noopener noreferrer">manual_policy_sim_v53.py</a></td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <section class="doc-section" id="batch-experiments">
      <h2>5. Running &amp; Extending Batch Experiments</h2>
      <p>Every experiment in our <a href="index.html#experiments">21-Report Atlas</a> has a standalone
      multiprocessing Python runner. Pass <code>--smoke</code> on Experiments 1–7 for a
      fast sanity test before launching a full multi-core run:</p>

      <div class="code-box">
        <button class="copy-btn">Copy</button>
<pre><code># Experiment 15: 24-world 100-year v6.3 Three-Era Historical Regimes, Speculator Banks, Usury Caps &amp; Underground Tracks
python scripts/run_exp15_eras_speculator_credit.py --workers 6 --out-json results/exp15_eras_speculator_credit.json

# Experiment 14: 18-world 100-year v6.2 Active Survival Economy &amp; Endogenous Food Riots (Fiat NGDPLT 4% vs. Gold 40%)
python scripts/run_exp14_active_survival_riots.py --workers 6 --out-json results/exp14_active_survival_riots.json

# Experiment 13: 21-world 100-year v6.1 Epistemic Visibility &amp; Modern State Bureaucracies (Bank Audits &amp; Stats Bureau)
python run_visibility_audits_experiment.py --workers 12 --out-json results/exp13_visibility_modern_state.json

# Experiment 12: 27-world 100-year Landlord Rent Tax Evasion vs. Source-Withheld Flat Tax (Clean v6.0)
python run_rent_evasion_experiment.py --workers 12 --out-json results/exp12_rent_evasion_flat_tax.json

# Experiment 11: 24-world 100-year v6.0 Food Resilience Ecosystem &amp; Calibrated R&amp;D (0.5× / 1.0× / 2.0×)
python run_v60_famine_resilience_experiment.py --workers 12 --out-json results/exp11_v60_famine_resilience.json

# Experiment 10: 30-world 100-year R&amp;D Power (25–100%) &amp; Deep Uncapped Grain Futures (Joseph-in-Egypt)
python run_rd_futures_experiment.py --workers 12 --out-json results/exp10_rd_futures_century.json

# Experiment 9: 19-world 100-year Stage 2 Structural Realism &amp; 3,000-Adult Scale Study
python run_structural_realism_s2.py --workers 12 --out-json results/structural_realism_s2.json

# Experiment 8: 18-world 100-year Stage 1 Structural Realism 6-Way Decomposition Study
python run_structural_realism_s1.py --workers 12 --out-json results/structural_realism_s1.json

# Experiment 7: 36-world 100-year Tax Progressivity (-0.5..2.5) &amp; Century Pareto Frontier Study
python run_tax_progressivity_experiment.py --smoke
python run_tax_progressivity_experiment.py --workers 12 --out-json results/exp7_tax_progressivity.json

# Experiment 6: 21-world 100-year Longevity &amp; Population Century Study (7 arrangements)
python run_longevity_century_experiment.py --smoke
python run_longevity_century_experiment.py --workers 12 --out-json results/exp6_longevity_century.json

# Experiment 5: 42-world 100-year Gold Standard vs. Fiat &amp; Historical Shocks Study
python run_gold_standard_experiment.py --smoke
python run_gold_standard_experiment.py --workers 12 --out-json results/exp5_gold_standard.json

# Experiment 4: 60-world 100-year NGDP Targeting, 5-way Regime Horse Race &amp; Sterilized IOR
python run_ngdp_century_experiment.py --smoke
python run_ngdp_century_experiment.py --workers 12 --out-json results/exp4_ngdp_century.json

# Experiment 3: Fed Policy Rate (0.5%–16%) x Tax Dominance &amp; Neo-Fisherian IOR
python run_fed_dominance_experiment.py --workers 10 --out-json results/exp3_fed_dominance.json

# Experiment 2: Full v5.6 5x5 Tax x Reserve Requirement Grid (105 worlds)
python run_v56_tax_rrr_grid.py --workers 10 --out-json results/exp2_v56_tax_rrr_grid.json

# Experiment 1: IOR (Off vs On) x Narrow Banking (0%–80% RRR)
python run_ior_rrr_experiment.py --workers 10 --out-json results/exp1_ior_rrr.json

# Vice Markets (Off vs Illegal 5x vs Legal 2x) x Tax 15/35/55 (60 years)
python run_vice_experiment.py --years 60 --workers 10 --out-json results/vice_legal_vs_illegal_60y.json

# Sovereign Bond Market 2x2 Century Comparison
python run_sovereign_century.py --years 100 --workers 10 --out-json results/sovereign_century_2x2.json

# Baseline Policy Grid (Tax x RRR)
python run_policy_grid.py --workers 10 --out-json results/policy_grid_tax_rrr.json</code></pre>
      </div>

      <div class="callout green">
        <strong>Optional 24B World-Model Pipeline:</strong> To generate RLVR transition datasets and
        evaluate statistical baselines (<code>Poledna MC-8 Ceiling</code>, <code>Persistence</code>,
        <code>Ridge</code>, <code>Minnesota BVAR(4)</code>), see
        <a href="{GITHUB_BLOB}/build_dataset_v51.py" target="_blank" rel="noopener noreferrer">build_dataset_v51.py</a>,
        <a href="{GITHUB_BLOB}/eval_v51_benchmarks.py" target="_blank" rel="noopener noreferrer">eval_v51_benchmarks.py</a>,
        <a href="{GITHUB_BLOB}/eval_v51_rollout_80q.py" target="_blank" rel="noopener noreferrer">eval_v51_rollout_80q.py</a>, and
        <a href="{GITHUB_BLOB}/train_24b_grpo.py" target="_blank" rel="noopener noreferrer">train_24b_grpo.py</a>.
      </div>
    </section>

    <section class="doc-section" id="tx-audit">
      <h2>6. Auditing Double-Entry Ledgers &amp; Entity T-Accounts</h2>
      <div class="pill-row">
        <a class="pill src" href="{src_tx[1]}" target="_blank" rel="noopener noreferrer">⌥ {src_tx[0]}</a>
        <a class="pill src" href="rules.html#sec-source-map">📐 validate_sfc()</a>
      </div>
      <p>Every single cash flow, loan origination, mortgage payment, corporate bond issuance, tax transfer,
      sovereign haircut, and Fed OMO logs exact integer-cent double-entry legs whose sum equals
      <code>0 cents</code>. Inspect any quarter, entity (<code>H12</code>, <code>F3</code>, <code>BankA</code>,
      <code>Treasury</code>, <code>Fed</code>), or transaction category with <code>tx_inspector_v53.py</code>:</p>
      <div class="code-box">
        <button class="copy-btn">Copy</button>
<pre><code># Audit all corporate bond postings in Quarter 20
python tx_inspector_v53.py --years 10 --inspect-quarter 20 --category CORP_BOND

# Inspect every posting touching BankA in Quarter 12 and export full JSONL journal
python tx_inspector_v53.py --years 10 --inspect-quarter 12 --entity BankA --export-jsonl results/tx_journal_q.jsonl</code></pre>
      </div>
    </section>

    <section class="doc-section" id="rebuild-docs">
      <h2>7. Adding New Experiments &amp; Rebuilding This Docs Hub</h2>
      <p>This entire GitHub Pages site is generated reproducibly by
      <a href="{GITHUB_BLOB}/scripts/build_docs.py" target="_blank" rel="noopener noreferrer">scripts/build_docs.py</a>
      (100% Python standard library, zero extra dependencies). To add a new interactive report (e.g., Experiment 6):</p>
      <ol>
        <li>Drop the new self-contained HTML report into <code>docs/reports/</code> (or pass <code>--reports-dir</code>).</li>
        <li>Add a <code>ReportMeta(...)</code> entry at the top of <code>scripts/build_docs.py</code>.</li>
        <li>Re-run <code>python scripts/build_docs.py</code> — it automatically injects the top navbar, refreshes dynamic line numbers in <code>rules.html</code>, updates the Atlas in <code>index.html</code>, and keeps all cross-links in sync.</li>
      </ol>
      <div class="code-box">
        <button class="copy-btn">Copy</button>
<pre><code>python scripts/build_docs.py</code></pre>
      </div>
    </section>
  </main>
</div>"""

    (DOCS_DIR / "guide.html").write_text(
        page_shell("Hyperlinked Instruction Guide", "guide", body, include_katex=True),
        encoding="utf-8",
    )


# ---------------------------------------------------------------------------
# 5. Hub Home (docs/index.html)
# ---------------------------------------------------------------------------
def build_index_page(turn_count: int, chapter_count: int) -> None:
    report_cards: List[str] = []
    for idx, r in enumerate(REPORTS, 1):
        runner_url = f"{GITHUB_BLOB}/{r.runner}"
        commit_url = f"{GITHUB_REPO}/commit/{r.commit}"
        report_cards.append(
            f"""<article class="card report-card">
  <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
    <span class="badge {r.accent}">{html.escape(r.category)}</span>
    <span class="report-meta">#{len(REPORTS) - idx + 1} · <a href="{commit_url}" target="_blank" rel="noopener noreferrer">{r.commit}</a></span>
  </div>
  <h3><a href="reports/{r.filename}" style="color:var(--text);">{html.escape(r.title)}</a></h3>
  <div class="report-meta">{html.escape(r.scale)}</div>
  <p>{html.escape(r.finding)}</p>
  <div class="report-actions">
    <a class="btn primary" style="padding:6px 12px;font-size:12.5px;" href="reports/{r.filename}">Open Interactive Report →</a>
    <a class="pill chat" href="conversation.html#{r.chapter_id}">💬 Chapter</a>
    <a class="pill src" href="rules.html#{r.rules_anchor}">📐 Rules</a>
    <a class="pill" href="{runner_url}" target="_blank" rel="noopener noreferrer">⌥ {html.escape(r.runner)}</a>
  </div>
</article>"""
        )

    body = f"""<div class="container">
  <section class="hero">
    <div class="badges">
      <span class="badge ok">Exact $0.00 SFC Drift</span>
      <span class="badge cyan">10 Exact Bilateral Pairs</span>
      <span class="badge purple">Unified 6-Regime Monetary Menu</span>
      <span class="badge amber">21 Interactive Browser Reports</span>
      <span class="badge cyan">75-Term Interactive Glossary</span>
      <span class="badge">Zero Crashes · &gt;5.4B Verified Tx</span>
    </div>
    <h1>Macro-Sim (AB-SFC v6.3)</h1>
    <p class="lead">
      A penny-exact, bottom-up <strong>Agent-Based Stock-Flow Consistent (AB-SFC)</strong> closed
      macroeconomy—scalable 1,000–3,000+ overlapping-generations citizens, 9 physical-capacity production
      sectors with calibrated non-rival R&amp;D speed (<code>rd_speed_mult=1.0</code> default = legacy 25% power),
      empirical U.S. BEA depreciation, permanent built-in <strong>Deep Uncapped Multi-Quarter Grain Futures</strong>
      (<code>3.0q</code> leveraged warehouses &amp; <code>0.85q</code> initial grain stock), the clean
      <strong>v6.0 Natural Food-Resilience Agro-Ecosystem</strong> (<strong>Livestock Buffer</strong> &amp;
      feed/vice diversion + emergency slaughter, <strong>Heirloom Gardens</strong> with emergency conversion &amp;
      1q remediation, consumer-durables <strong>Cold-Chain Spoilage</strong> falling <code>25%→12%</code>,
      <code>ρ=0.82</code> correlated shocks, seasonal Food-for-Work, <strong>Wild Foraging</strong>, and
      extended-family <code>parent_id</code> kin sharing—with omniscient private charity removed),
      <strong>v6.1 Epistemic Visibility</strong> (4q lagged/noisy <strong>Perceived CAR</strong> + live stress
      signals + zero-lag local <code>K=4</code> sampling), <strong>v6.2 Organic Survival &amp; Civil Unrest</strong>
      (<strong>Active Survival</strong> — same-quarter gig food, household Work-for-Food barter, edible pilfering —
      and endogenous <strong>Food Riots</strong> &amp; granary storming with non-omniscient
      <code>speculator_riot_policy_fn</code> hook), <strong>v6.3 Three-Era Endogenous Historical Regimes</strong>
      (<strong>Historical Eras</strong> evolving organically across 19th-C 20%-CAR Gold → Bretton Woods → Modern Fiat),
      <strong>Speculator Banks</strong> &amp; external <strong>Usury Cap</strong> (formal-wage-only garnishment,
      <strong>Pawn Foreclosure</strong>, irreversible underground tracks &amp; gradual <strong>Criminal Record</strong>
      scarring/professionalization), optional paid <strong>Modern State Features
      (Default: Off)</strong> (<strong>Targeted Food Relief</strong>, <strong>Bank Audits</strong>
      <code>GOV_AUDIT</code> + Early PCA, and <strong>Stats Bureau</strong> <code>GOV_STATS</code>), going-concern
      distressed M&amp;A + multi-buyer auctions, Dynamic Banking (<code>Bank1..BankN</code>), Smooth Schooling
      &amp; Uncapped Fiscal, 100% off-the-books Walrasian Gig Clearing &amp; Skill Scarring, Biological Fertility (<code>18–46</code>),
      corporate &amp; market-clearing sovereign bond markets, continuous Spending Coupling, Tax Progressivity &amp;
      endogenous <strong>Rent Tax Evasion</strong>,
      adult-only vice &amp; addiction medicine markets, and a unified 6-regime Monetary Policy Menu—paired with a
      24B RLVR world-model pipeline. Hover or click any underlined economic abbreviation anywhere on this hub for
      an instant tooltip &amp; 4-tab deep dive.
    </p>
    <div class="cta-row">
      <a class="btn primary" href="reports/exp15_eras_speculator_credit.html">New: Exp 15 Historical Eras &amp; Speculator Credit →</a>
      <a class="btn" href="reports/exp14_active_survival_riots.html">Exp 14 Active Survival &amp; Riots</a>
      <a class="btn" href="reports/exp13_visibility_modern_state.html">Exp 13 Visibility &amp; Modern State</a>
      <a class="btn" href="reports/exp12_rent_evasion_flat_tax.html">Exp 12 Rent Tax Evasion</a>
      <a class="btn" href="reports/exp11_v60_famine_resilience.html">Exp 11 v6.0 Food Resilience</a>
      <a class="btn" href="reports/exp10_rd_futures_century.html">Exp 10 R&amp;D &amp; Deep Futures</a>
      <a class="btn" href="reports/exp9_structural_realism_s2.html">Exp 9 Stage 2 Realism &amp; 3k Scale</a>
      <a class="btn" href="reports/exp8_structural_realism_s1.html">Exp 8 Stage 1 Realism</a>
      <a class="btn" href="reports/exp7_tax_progressivity.html">Exp 7 Tax Progressivity</a>
      <a class="btn" href="reports/ngdp_vs_le_trajectories.html">NGDP vs. LE Trajectories (35 Models)</a>
      <a class="btn" href="guide.html">Instruction Guide</a>
      <a class="btn" href="#experiments">Browse 21 Reports ↓</a>
      <a class="btn" href="rules.html">Decision Rules</a>
      <a class="btn" href="conversation.html">Conversation ({chapter_count} Ch.)</a>
    </div>
  </section>

  <section class="grid-4">
    <div class="card">
      <span class="badge cyan" style="align-self:flex-start;">Instructions</span>
      <h3>Hyperlinked User Guide</h3>
      <p>Install locally in 60 seconds, launch the live branching browser explorer
      (<code>explorer_v53.py --serve</code>), master every monetary, fiscal &amp; v6.0 food-resilience toggle,
      and audit double-entry T-accounts.</p>
      <a class="card-link" href="guide.html">Open Instruction Guide →</a>
    </div>
    <div class="card">
      <span class="badge purple" style="align-self:flex-start;">Architecture</span>
      <h3>Decision Rules &amp; Source Map</h3>
      <p>Plain-English behavioral equations for households, firms, agro-ecosystem buffers, banks, sovereign auctions,
      and monetary regimes—every subsystem linked straight to live GitHub source lines.</p>
      <a class="card-link" href="rules.html">Explore Decision Rules →</a>
    </div>
    <div class="card">
      <span class="badge ok" style="align-self:flex-start;">Empirical Atlas</span>
      <h3>21 Interactive Explorers</h3>
      <p>Explore 40-to-100-year controlled macro experiments directly in your browser—including
      Three-Era Historical Regimes, Speculator Permissive Banks &amp; Usury Caps (Exp 15), Active Survival Economy &amp; Endogenous Food Riots (Exp 14), Epistemic Visibility &amp; Modern State Bureaucracies (Exp 13), Rent Tax Evasion vs. Source-Withheld Flat Tax (Exp 12), v6.0 Food Resilience Ecosystem &amp; Calibrated R&amp;D (Exp 11), R&amp;D Power &amp; Deep Uncapped Grain Futures (Exp 10), Stage 2 Structural Realism &amp; 3,000-Adult Scale (Exp 9), Stage 1 Structural Realism (Exp 8), Tax Progressivity &amp; Pareto Frontier (Exp 7), NGDP vs. Life Expectancy Trajectories (35 Models), Longevity &amp; Population (Exp 6), Gold Standard vs. History (Exp 5), NGDP Level Targeting, Volcker vs. Neo-Fisherian IOR, Sovereign Default, UBI, and Vice Markets.</p>
      <a class="card-link" href="#experiments">Jump to Experiment Atlas ↓</a>
    </div>
    <div class="card">
      <span class="badge amber" style="align-self:flex-start;">Full History</span>
      <h3>Annotated Conversation</h3>
      <p>Read the complete sanitized {turn_count}-turn research dialogue across {chapter_count}
      searchable chapters tracing every bug diagnosis, overhaul, and empirical surprise.</p>
      <a class="card-link" href="conversation.html">Read Conversation Archive →</a>
    </div>
  </section>

  <div class="section-head">
    <h2>Quick Start (Run Locally in 60 Seconds)</h2>
    <span class="sub">Python 3.11+ · CPU-only · <a href="guide.html#install">Full macOS / Linux / Windows setup →</a></span>
  </div>
  <div class="code-box">
    <button class="copy-btn">Copy</button>
<pre><code>git clone {GITHUB_REPO}.git
cd macro-sim
python3 -m venv .venv &amp;&amp; source .venv/bin/activate
pip install -r requirements.txt

# Launch the live multi-branch interactive explorer in your browser
python explorer_v53.py --reset-branches --branch baseline --years 30 --market-clearing-treasury --serve</code></pre>
  </div>

  <div class="section-head" id="experiments" style="scroll-margin-top:80px;">
    <h2>Interactive Experiment Atlas (21 Live Browser Dashboards)</h2>
    <span class="sub">Zero installation required · Every report includes interactive charts, tables, exact stats &amp; clickable glossary chips</span>
  </div>
  <section class="grid-3">
    {''.join(report_cards)}
  </section>

  <div class="callout green" style="margin-top:24px;">
    <strong>New — Experiment 15: v6.3 Three-Era Historical Regimes, Speculator Permissive Banks, Usury Caps &amp; Underground Tracks (Report #21) &amp; 75-Term Interactive Glossary Are Live:</strong>
    Explore the 5-tab Plotly <a href="reports/exp15_eras_speculator_credit.html"><strong>Experiment 15 Historical Eras &amp; Speculator Credit Dashboard</strong></a>
    across 24 paired century worlds (353.3M zero-sum tx, 0 crashes, 0 NaN/Inf, 0 ghost zombies, $0.00 drift, 100% exact
    per-bank loan attribution, 0 zombie bank quarters in 23/24 worlds &amp; 12/12 endogenous worlds):
    <strong>(1) Endogenous 3-Era Evolution:</strong> <code>12/12</code> Block A worlds organically traverse
    <code>Era 1 → Era 2</code> (<code>Q69–90</code>, mean <code>Q77.8</code>, depression/deflation + gold/banking strain,
    par gold-coin settlement) and <code>Era 2 → Era 3</code> (<code>Q113–149</code>, mean <code>Q126.8</code>, stagflation /
    fiscal squeeze / stagnation) with zero hardcoded dates.
    <strong>(2) The Usury-Cap Laffer Curve (<code>H0 → H1 15% → H2 36% → H3 100%</code>):</strong> A moderate
    <code>15%</code> cap (<code>H1</code>, <code>3,057</code> rejects <code>p=0.0097***</code>, APR <code>14.8%</code>) cuts
    total bank failures <code>−52%</code> (<code>211.0→101.3</code>), achieves <code>0.0q</code> riots &amp; <code>0.0q</code>
    famines in 3/3 worlds, cuts vice <code>−31%</code> (<code>p=0.0656*</code>), and peaks Year-100 Real Output/Adult
    (<code>$523</code> vs <code>$339</code>) &amp; Homeownership (<code>73.9%</code>); loosening to <code>36%</code>
    (<code>H2</code>) and <code>100%</code> (<code>H3</code>, APR <code>48.2%</code>) quadruples <strong>Pawn Foreclosures</strong>
    (<code>75→306/209</code>, <code>H3−H1 p=0.0033***</code>, cutting <code>H2</code> homeownership <code>−21.3pp</code>),
    doubles irreversible <code>repayment_unintended</code> underground exits (<code>14.3→33.0/33.3</code>), escalates spec
    bank failures (<code>22.7→32.7→43.3</code>, <code>p=0.0488**</code>) &amp; bail-ins (<code>+$15.0M</code>), lifts
    <code>H3</code> <strong>Criminal Record</strong> (<code>0.104</code>, <code>p=0.0811*</code> vs <code>H2</code>), and drags
    <code>H3</code> Real Output/Adult down <code>−41%</code> vs <code>H1</code> (<code>$310</code>, <code>p=0.0708*</code>).
    <strong>(3) 19th-Century Classical Gold Rehab &amp; Locked Eras:</strong> 19th-C 20%-CAR Gold (<code>L1_nospec</code>)
    slashes bank failures <strong><code>−61%</code> (<code>189.7→73.3</code>)</strong> and riots <code>−65%</code>
    (<code>22.7→8.0q</code>) vs. old <code>v6.2</code> thin-CAR Gold (<code>G2</code>), while Locked Era 2 Bretton Woods
    (<code>L2</code>) dominates all locked eras (<code>40.3</code> bank fails, <code>92.4y</code> LE <code>+7.3y p=0.0013***</code>,
    <code>5,146</code> souls, <code>$519</code> Real Y/Ad, <code>0.068</code> crim record <code>p=0.0236**</code>) vs. Era 3
    Modern Fiat (<code>L3</code>: <code>200.3</code> bank fails <code>p=0.0534*</code>, <code>14.0q</code> riots,
    <code>0.677</code> Gini)—alongside <a href="reports/exp14_active_survival_riots.html"><strong>Exp 14 Active Survival &amp; Food Riots</strong></a>
    and <a href="reports/exp13_visibility_modern_state.html"><strong>Exp 13 Visibility &amp; Modern State</strong></a>, with 75
    clickable glossary terms across the entire Hub &amp; all 21 reports.
  </div>
</div>"""

    (DOCS_DIR / "index.html").write_text(
        page_shell("Hub & Interactive Experiment Atlas", "index", body, include_katex=False),
        encoding="utf-8",
    )


# ---------------------------------------------------------------------------
# Main entrypoint
# ---------------------------------------------------------------------------
def main() -> None:
    ap = argparse.ArgumentParser(description="Build Macro-Sim GitHub Pages /docs site.")
    ap.add_argument(
        "--reports-dir",
        type=Path,
        default=None,
        help="Optional directory containing raw HTML experiment reports to copy into docs/reports/.",
    )
    ap.add_argument(
        "--transcript",
        type=Path,
        default=None,
        help="Optional path to transcript_full.jsonl to re-extract & sanitize the conversation archive.",
    )
    args = ap.parse_args()

    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    ASSETS_OUT_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_OUT_DIR.mkdir(parents=True, exist_ok=True)
    DATA_OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Disable Jekyll processing on GitHub Pages
    (DOCS_DIR / ".nojekyll").write_text("", encoding="utf-8")

    # 2. Shared stylesheet + interactive 70-term abbreviation glossary assets
    (ASSETS_OUT_DIR / "style.css").write_text(SHARED_CSS, encoding="utf-8")
    glossary_count = build_glossary_assets()

    tracked = get_tracked_files()

    # 3. Copy & enhance all 20 interactive reports (navbar + glossary)
    processed_reports = process_reports(args.reports_dir, tracked)

    # 4. Extract / load & build conversation archive
    turns = load_or_extract_conversation(args.transcript, tracked)
    turn_count, chapter_count = build_conversation_pages(turns)

    # 5. Build hyperlinked rules, guide, and index pages
    build_rules_page()
    build_guide_page()
    build_index_page(turn_count, chapter_count)

    print(
        f"Built docs/ successfully: {len(processed_reports)} reports, "
        f"{glossary_count} interactive glossary terms, "
        f"{turn_count} conversation turns in {chapter_count} chapters, "
        f"index.html, guide.html, rules.html, conversation.html, conversation.md."
    )


if __name__ == "__main__":
    main()
