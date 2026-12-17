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
        title="Experiments 4 & 5: 100-Year NGDP Targeting, Gold Standard, Unified Monetary Menu & Docs Hub",
        short_title="10. Exp 4–5: NGDP, Gold & Hub",
        start_step=1187,
        end_step=999999,
        summary=(
            "Building the unified 6-regime Monetary Policy Menu (fixed_rate, ngdp_level, ngdp_growth, "
            "taylor_rule, base_money_growth, gold_standard) plus Treasury-sterilized IOR, running the "
            "60-world 100-year NGDP Century Study (Exp 4) and 42-world Gold Standard vs. History Century "
            "Study (Exp 5), and publishing this 10-report GitHub Pages Hub."
        ),
        commits=["9e8b03b", "d5cc5e0", "a1cfa12"],
        reports=["exp5_gold_standard.html", "exp4_ngdp_century.html"],
        rules_anchors=[("Unified Monetary Regimes & Gold Standard", "sec-monetary-regimes")],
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
    if not txt:
        return None
    rx = re.compile(pattern)
    for idx, line in enumerate(txt.splitlines(), 1):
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
        f'<a class="nav-link nav-gh" href="{GITHUB_REPO}" target="_blank" rel="noopener noreferrer">GitHub Repo ↗</a>'
    )
    return f"""<header class="site-header">
  <div class="header-inner">
    <a class="brand" href="{prefix}index.html">
      <span class="brand-dot"></span>
      <span class="brand-name">Macro-Sim</span>
      <span class="brand-tag">AB-SFC v5.6+</span>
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
{katex}
</head>
<body>
{build_topnav(active)}
{body_html}
<footer class="site-footer">
  <div class="footer-inner">
    <div><strong>Macro-Sim (AB-SFC v5.6+)</strong> · Integer-cent zero-sum Stock-Flow Consistent closed macroeconomy</div>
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
# 1. Reports enhancer (copies & injects top navbar + scrubs any local paths)
# ---------------------------------------------------------------------------
def process_reports(reports_src_dir: Optional[Path], tracked_files: set[str]) -> List[str]:
    REPORTS_OUT_DIR.mkdir(parents=True, exist_ok=True)
    processed: List[str] = []

    for meta in REPORTS:
        dst = REPORTS_OUT_DIR / meta.filename
        src = (reports_src_dir / meta.filename) if reports_src_dir else dst
        if not src.exists():
            if dst.exists():
                src = dst
            else:
                raise FileNotFoundError(f"Missing report HTML: {src}")

        raw = src.read_text(encoding="utf-8")

        # Strip any previous injected navbar so this step is 100% idempotent
        raw = re.sub(
            re.escape(NAV_START) + r".*?" + re.escape(NAV_END) + r"\s*",
            "",
            raw,
            flags=re.S,
        )

        # Scrub any local /Users/ paths if any ever appear
        raw = re.sub(r"file:///Users/[^\s\"'<>]+", "[local-path]", raw, flags=re.IGNORECASE)
        raw = re.sub(r"/Users/[A-Za-z0-9._-]+(?:/[^\s\"'<>]*)?", "[local-path]", raw)

        nav = build_report_injected_nav(meta.filename)
        m_body = re.search(r"<body[^>]*>", raw, flags=re.I)
        if m_body:
            insert_at = m_body.end()
            enhanced = raw[:insert_at] + "\n" + nav + "\n" + raw[insert_at:]
        else:
            enhanced = nav + "\n" + raw

        dst.write_text(enhanced, encoding="utf-8")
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
      overhauls, and 10 systematic experiments behind <strong>Macro-Sim (AB-SFC v5.6+)</strong>.</p>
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
            ],
            [("Ch. 4: Uncapped Labor & Guilds", "ch04-first-principles"), ("Ch. 6: Labor Income Effect", "ch06-policy-grid-sovereign")],
            ["policy_grid_tax_rrr.html", "exp2_v56_tax_rrr.html"],
        ),
        (
            "### B. Stone–Geary Minimum Subsistence",
            "sec-citizens-consumption",
            "1B. Consumption, Housing & Portfolio",
            True,
            [
                ("clean_sfc_v5_3.py", r"# 7\. Order-Book Housing", "step_town: Housing & CES"),
                ("clean_sfc_v5_3.py", r"def _buy_whole_resale_listing", "_buy_whole_resale_listing()"),
                ("clean_sfc_v5_0.py", r"def _household_default_aversion", "_household_default_aversion()"),
                ("clean_sfc_v5_0.py", r"def _household_portfolio_shares", "_household_portfolio_shares()"),
            ],
            [("Ch. 2: Whole-Home & Luxury", "ch02-repo-upgrades"), ("Ch. 7: Default Aversion & HH Services", "ch07-fiscal-ubi-optionc")],
            ["macro_explorer_v53.html", "fiscal_v55_explorer.html"],
        ),
        (
            "### C. Illness-Driven Exponential Aging Mortality",
            "sec-citizens-demographics",
            "1C. Illness Mortality & Inheritance",
            True,
            [
                ("clean_sfc_v5_0.py", r"def _settle_estate_sfc", "_settle_estate_sfc()"),
                ("clean_sfc_v5_0.py", r"def illness_age_params", "illness_age_params()"),
                ("clean_sfc_v5_3.py", r"illness_age_params\(", "Illness Aging Hazard"),
                ("clean_sfc_v5_3.py", r"def _graduate_child", "_graduate_child()"),
            ],
            [("Ch. 4: Illness-Only Aging & Multi-Heir Estates", "ch04-first-principles")],
            ["macro_explorer_v53.html"],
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
                ("clean_sfc_v5_3.py", r"def _effective_capital", "_effective_capital()"),
                ("clean_sfc_v5_3.py", r"# 7\.3 FINANCE_BIZ Commodity Merchant", "Grain Merchant Arbitrage"),
                ("clean_sfc_v5_3.py", r"def _close_firm_sfc", "_close_firm_sfc()"),
                ("clean_sfc_v5_3.py", r"def _spawn_entrant_firm", "_spawn_entrant_firm()"),
            ],
            [("Ch. 4: Replacing Cobb–Douglas", "ch04-first-principles"), ("Ch. 5: 50/50 Grain & Pantries", "ch05-malthus-grain")],
            ["macro_explorer_v53.html"],
        ),
        (
            "## 4. Profit-Seeking Banks",
            "sec-banks-ior-fdic",
            "4. Banks, IOR, Monetary & Fiscal",
            False,
            [
                ("clean_sfc_v5_3.py", r"def _resolve_bank_if_failed", "_resolve_bank_if_failed()"),
                ("clean_sfc_v5_3.py", r"# 1\. Quarterly Interest on Reserves", "Step 1: IOR & Coupons"),
                ("clean_sfc_v5_0.py", r"def set_monetary_regime", "set_monetary_regime()"),
                ("clean_sfc_v5_0.py", r"def _fed_omo_buy_tbills", "_fed_omo_buy_tbills()"),
                ("clean_sfc_v5_0.py", r"def _gold_fed_headroom_cents", "_gold_fed_headroom_cents()"),
                ("clean_sfc_v5_3.py", r"def _step_gold_standard_operations", "_step_gold_standard_operations()"),
                ("clean_sfc_v5_0.py", r"def _auction_treasury_to_private", "_auction_treasury_to_private()"),
                ("clean_sfc_v5_3.py", r"def _execute_sovereign_default_haircut", "_execute_sovereign_default_haircut()"),
            ],
            [
                ("Ch. 6: Sovereign Bond Market", "ch06-policy-grid-sovereign"),
                ("Ch. 7: Zero-Debt UBI & Option C", "ch07-fiscal-ubi-optionc"),
                ("Ch. 9: Exp 1–3 IOR & Fed Dominance", "ch09-exp1-3-ior-fed"),
                ("Ch. 10: Exp 4–5 NGDP & Gold Standard", "ch10-ngdp-gold-hub"),
            ],
            ["exp5_gold_standard.html", "exp4_ngdp_century.html", "exp3_fed_dominance.html", "exp1_ior_rrr.html", "fiscal_v55_explorer.html"],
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
        ("Step 4 · Labor & CES Leisure", "No-caste hiring, return-sensitive CES work hours, public services & physical-capacity orders", "clean_sfc_v5_3.py", r"# 4\. Labor Market"),
        ("Step 5 · Physical Production & B2G", "output = min(cap_l, cap_k), B2B supply chains, pro-rata farm land rent, Estonia-scale B2G", "clean_sfc_v5_3.py", r"# 5\. Physical-Capacity Production"),
        ("Step 6 · Taxes, Transfers & Debt", "Wage-indexed 10–35% income tax on complete income base, pensions/UI, mortgage servicing", "clean_sfc_v5_3.py", r"# 6\. Pensions, Child/Family Allowance"),
        ("Step 7 · Housing, CES & Pantries", "Order-book whole-home resales, rent-vs.-buy, Stone–Geary CES, 50/50 pantries & grain merchants", "clean_sfc_v5_3.py", r"# 7\. Order-Book Housing"),
        ("Step 7.5 · Vice Markets", "Adult-only Walrasian intoxicants & hazardous services (2× legal vs. 5× illegal), vice_habit", "clean_sfc_v5_3.py", r"def _clear_vice_markets"),
        ("Step 8 · Portfolio & Bond Auctions", "Net-worth default aversion, primary sovereign T-bill auctions, secondary corporate bond market", "clean_sfc_v5_3.py", r"# Smooth Household Financial Portfolio"),
        ("Step 8.5 · Monetary Policy OMOs", "Zero-sum SFC Open-Market Purchases/Sales (ZLB QE & Friedman Base Growth rule)", "clean_sfc_v5_3.py", r"# Automatic Monetary Policy Open-Market"),
        ("Step 8.5 · Gold Standard Physics", "Statutory 40%/100% cover cap, price-elastic gold mining, coin-hoarding runs, Bagehot redeposits & 1929/Klondike shocks", "clean_sfc_v5_3.py", r"def _step_gold_standard_operations"),
        ("Step 9 · Sovereign Yield & Default", "Walrasian sovereign yield discovery, No-Backstop restructuring haircuts vs. Option C flight", "clean_sfc_v5_3.py", r"# Endogenous Market-Clearing Sovereign"),
        ("Step 10 · Monetary Rate Update", "Inertial PD+integral NGDP Level/Growth, Taylor Rule, Friedman Base-Money, or Gold Standard Bank-of-England defense rate", "clean_sfc_v5_3.py", r"# Monetary Regime Telemetry"),
        ("Bank Resolution & FDIC Waterfall", "CAR < 3% triggers 8-quarter receivership, insider clawback, uninsured bail-in, FDIC & bridge", "clean_sfc_v5_3.py", r"def _resolve_bank_if_failed"),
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
      <a href="index.html#experiments">→ 10 Interactive Reports</a>
    </div>
  </aside>

  <main class="doc-main">
    <div class="doc-section">
      <h1>Macro-Sim Hyperlinked Instruction System</h1>
      <p>Everything you need to install <strong>Macro-Sim (AB-SFC v5.6+)</strong> locally, explore
      counterfactual policy worlds interactively in your browser, configure all 6 Monetary Policy
      Regimes (including the first-principles Gold Standard) and Fiscal/Vice toggles, audit exact
      double-entry ledgers, and run multi-seed century experiments.</p>
      <div class="pill-row">
        <a class="pill src" href="{src_explorer[1]}" target="_blank" rel="noopener noreferrer">⌥ {src_explorer[0]}</a>
        <a class="pill src" href="{src_manual[1]}" target="_blank" rel="noopener noreferrer">⌥ {src_manual[0]}</a>
        <a class="pill src" href="{src_stress[1]}" target="_blank" rel="noopener noreferrer">⌥ {src_stress[0]}</a>
        <a class="pill exp" href="reports/exp5_gold_standard.html">📊 Latest: Exp 5 Gold Standard Study</a>
        <a class="pill exp" href="reports/exp4_ngdp_century.html">📊 Exp 4 NGDP Century Study</a>
        <a class="pill chat" href="conversation.html#ch10-ngdp-gold-hub">💬 Unified Menu &amp; Gold Design</a>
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
        <li><strong>Branch Counterfactual Worlds from Any Year (<code>POST /api/branch</code>):</strong> Pick any saved parent branch and fork year (e.g., Year 10), change taxes, RRR, sovereign mode, vice legality, IOR sterilization, or Monetary Policy Regime, and overlay both worlds on every chart from the exact same pre-fork micro-state.</li>
        <li><strong>Reset &amp; Seed New Worlds (<code>POST /api/reset</code>):</strong> Clear branches and bootstrap a brand-new world seed with your chosen initial policy menu.</li>
        <li><strong>Inspect Deep Macro &amp; Micro Panels:</strong>
          <ul>
            <li><em>Macro &amp; Prices:</em> Real &amp; Nominal GDP, CPI inflation, unemployment, wages, TFP frontier, and real life expectancy.</li>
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
              <td><strong>Coupled vs. Fixed Spending</strong></td>
              <td><code>--coupled-spending</code> (default)<br/><code>--decoupled-spending</code></td>
              <td>Coupled scales baseline public spending smoothly via <code>0.72 + 0.28 * tax_mult</code>; Decoupled pins baseline real spending at <code>1.0 * gov_spend</code>.</td>
              <td><a href="reports/sovereign_century_2x2.html">Sovereign 2×2</a></td>
            </tr>
            <tr>
              <td><strong>Vice Markets &amp; Legality</strong></td>
              <td><code>--vice-markets</code> (default On)<br/><code>--vice-illegal</code> (default 5×) vs.<br/><code>--vice-legal</code> (2×)</td>
              <td>Adult-only Walrasian intoxicants &amp; hazardous services. Legal adds 10% excise + income tax with 0 seizures; Illegal is untaxed with police seizures/fines &amp; <code>~2.25×</code> street premium.</td>
              <td><a href="rules.html#sec-vice-markets">Rules</a> · <a href="reports/vice_markets_60y.html">Vice 60-Yr</a></td>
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
      <p>Every experiment in our <a href="index.html#experiments">10-Report Atlas</a> has a standalone
      multiprocessing Python runner in the repo root. Pass <code>--smoke</code> on Experiments 1–5 for a
      fast sanity test before launching a full multi-core run:</p>

      <div class="code-box">
        <button class="copy-btn">Copy</button>
<pre><code># Experiment 5: 42-world 100-year Gold Standard vs. Fiat &amp; Historical Shocks Study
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
      <span class="badge amber">10 Interactive Browser Reports</span>
      <span class="badge">Zero Crashes · &gt;2.8B Verified Tx</span>
    </div>
    <h1>Macro-Sim (AB-SFC v5.6+)</h1>
    <p class="lead">
      A penny-exact, bottom-up <strong>Agent-Based Stock-Flow Consistent (AB-SFC)</strong> closed
      macroeconomy—1,000+ overlapping-generations citizens, 9 physical-capacity production sectors,
      profit-seeking commercial banks with costly FDIC resolution, corporate &amp; market-clearing
      sovereign bond markets, adult-only vice &amp; addiction medicine markets, and a unified
      6-regime Monetary Policy Menu (including NGDP Level/Growth Targeting, Taylor Rule, Friedman Base
      Growth, a first-principles Convertible Gold Standard, and Treasury-sterilized IOR)—paired with
      a 24B RLVR world-model pipeline.
    </p>
    <div class="cta-row">
      <a class="btn primary" href="reports/exp5_gold_standard.html">New: Exp 5 Gold Standard vs. History →</a>
      <a class="btn" href="guide.html">Instruction Guide</a>
      <a class="btn" href="#experiments">Browse 10 Reports ↓</a>
      <a class="btn" href="rules.html">Decision Rules</a>
      <a class="btn" href="conversation.html">Conversation ({chapter_count} Ch.)</a>
    </div>
  </section>

  <section class="grid-4">
    <div class="card">
      <span class="badge cyan" style="align-self:flex-start;">Instructions</span>
      <h3>Hyperlinked User Guide</h3>
      <p>Install locally in 60 seconds, launch the live branching browser explorer
      (<code>explorer_v53.py --serve</code>), master every monetary &amp; fiscal toggle, and audit
      double-entry T-accounts.</p>
      <a class="card-link" href="guide.html">Open Instruction Guide →</a>
    </div>
    <div class="card">
      <span class="badge purple" style="align-self:flex-start;">Architecture</span>
      <h3>Decision Rules &amp; Source Map</h3>
      <p>Plain-English behavioral equations for households, firms, banks, sovereign auctions, and
      monetary regimes—every subsystem linked straight to live GitHub source lines.</p>
      <a class="card-link" href="rules.html">Explore Decision Rules →</a>
    </div>
    <div class="card">
      <span class="badge ok" style="align-self:flex-start;">Empirical Atlas</span>
      <h3>10 Interactive Explorers</h3>
      <p>Explore 40-to-100-year controlled macro experiments directly in your browser—including
      Gold Standard vs. History, NGDP Level Targeting, Volcker vs. Neo-Fisherian IOR, Sovereign Default, UBI, and Vice Markets.</p>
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
    <h2>Interactive Experiment Atlas (10 Live Browser Dashboards)</h2>
    <span class="sub">Zero installation required · Every report includes interactive charts, tables &amp; exact stats</span>
  </div>
  <section class="grid-3">
    {''.join(report_cards)}
  </section>

  <div class="callout green" style="margin-top:24px;">
    <strong>New — Experiment 5 (100-Year Gold Standard Century Study) Is Live:</strong> Explore the
    5-tab <a href="reports/exp5_gold_standard.html"><strong>Gold Standard vs. History Scorecard &amp; Shock Lab</strong></a>
    comparing 40% classical cover, 100% Peel's Act full backing, hoarding runs, price-elastic vs. fixed
    mining, 1929–31 external drain &amp; Klondike discovery shocks, and fiscal collisions directly against
    NGDP Level 4%, Friedman Base 4%, Taylor 2%, and Fixed 4.5% across 42 century worlds (283.2M exact zero-sum tx).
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

    # 2. Shared stylesheet
    (ASSETS_OUT_DIR / "style.css").write_text(SHARED_CSS, encoding="utf-8")

    tracked = get_tracked_files()

    # 3. Copy & enhance all 9 interactive reports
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
        f"{turn_count} conversation turns in {chapter_count} chapters, "
        f"index.html, guide.html, rules.html, conversation.html, conversation.md."
    )


if __name__ == "__main__":
    main()
