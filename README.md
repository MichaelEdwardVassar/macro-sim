# AB-SFC v5.3+ Closed-Economy Simulator & Magistral-24B RLVR World Model

An integer-cent **Agent-Based Stock-Flow Consistent (AB-SFC)** closed macroeconomy (1,000+ overlapping-generations citizens, 9 production sectors, commercial banks with interbank clearing, Basel CAR & statutory Reserve Requirements, corporate bond market, Treasury, and Central Bank) paired with a **3-Stage 24B Post-Training Pipeline** (`SFT -> 1Q Perturbed GRPO -> 4Q Chained GRPO`) using Unsloth, Hugging Face TRL, and colocated vLLM.

## Core Economic Mechanics (First-Principles Architecture)
- **10 Exact Bilateral SFC Financial Identities:** Every wage, consumption purchase, interbank reserve settlement, T-bill trade, **corporate bond issuance/coupon/amortization/default (`corp_bonds` / `corp_bond_liab`)**, mortgage origination/service, foreclosure write-off, and REO recovery obeys exact zero-sum integer-cent double-entry accounting (`sum(legs) == 0` on every transaction and `$0.00` global & bilateral discrepancy across all 10 pairs).
- **Corporate Bond Market & Smooth Household Portfolio Allocation:** Households respond to the best expected risk-adjusted real return on capital (`best_real_return` across deposits, T-bills, default-adjusted corporate bonds, and equity dividends) when choosing consumption vs. savings and labor vs. leisure. Above a liquid checking buffer, households smoothly allocate savings across **bank deposits**, **sovereign T-bills**, and **corporate bonds**. Expanding firms choose or combine retained cash, bank loans, and corporate bonds; bond yields float freely with default-loss EMAs and market excess supply/demand, while bankruptcy handles senior bank loans and pro-rata junior corporate bond write-downs cleanly.
- **Real Multi-Heir Inheritance & Broad `equity_shares` Ownership:** Citizens track `parent_id` and broad `equity_shares` (seeded broadly at bootstrap and minted for VC startup investors). Deceased estates divide **all** financial assets (deposits, T-bills, corporate bonds), land, rental housing, luxury goods, and `equity_shares` **evenly among all living adult children** (or 2 random younger citizens if childless), distributing intact whole homes one-by-one to heirs with fewest homes owned. Corporate and bank dividends flow pro-rata to all living `equity_shares` holders.
- **Illness-Driven Exponential Aging Mortality (No Standalone Age-Death Term):** Illness incidence and severity climb exponentially with adult age while natural immune recovery slows with age; mortality comes strictly from **illness burden + acute malnutrition** (plus a tiny age-independent accident baseline). `MEDICINE` consumption suppresses both acute and age-driven illnesses with potency powered by `med_frontier_tfp`, so advancing medical R&D visibly extends actuarial period life expectancy (`~77–78` yrs at baseline `med_frontier_tfp=1.0` climbing toward `~86–95+` yrs as medical TFP approaches `2.0+`).
- **Order-Driven Physical-Capacity Production (`output = min(cap_l, cap_k)`) & Uncapped Competition:** Replaces Cobb-Douglas's fixed 30% capital share with transparent physical-capacity production (`FOOD` blends cultivated soil quality + farm structures/machinery). Idle physical capital produces `$0` output while still depreciating, naturally driving ROI saturation and boom/bust investment waves. Hardcoded per-firm worker caps, firm-count caps, CapEx speed caps, and fixed wage-step clamps are removed; Bertrand–Edgeworth pricing erodes high markups; tight-pool vacancy bidding raises wages faster when guild labor is scarce; debt-free ghost zombies (`idle_streak >= 2`) are cleanly liquidated; sector switchers sell excess machinery to peer buyers instead of destroying it; **100% of R&D pays `MEDICAL` doctors and `ENG` engineers directly**; and multi-sector guild apprenticeships (`GUILD_SECTORS`) account for wages and R&D earnings across all hiring sectors.
- **50/50 Food Spoilage Split, `FINANCE_BIZ` Commodity-Merchant Grain Arbitrage & 50/50 Household Pantries:** Every `FOOD` harvest splits 50/50 between high-spoilage perishables (`25%/qtr` spoilage) and low-spoilage grain/staples (`3%/qtr` spoilage). Households maintain 50/50 home pantries (`~1.0–1.5 × sub_food_u`) that cushion nutrition through brief harvest dips and price spikes (eating perishables FIFO before staples, inherited evenly across heirs). `FINANCE_BIZ` firms act as commodity merchants buying strictly unsold low-spoilage `food_staple_inv` when real food prices sit cheaply below their 20-quarter trailing benchmark (or during staple gluts) and releasing stored grain during real price spikes or farm shortages, with full inventory-basis accrual accounting (`grain_stock` valued on balance sheet, COGS & 3% storage spoilage recognized cleanly, zero orphaned grain on closure/sector switch).
- **Order-Book Housing, Rent-vs.-Buy Arbitrage, Leveraged BTL & Classic Malthus `sqrt(cultivated_land)` Land Expansion:** Young adults climb a 3-stage tenure ladder (parental co-residence -> rental -> 20%-down/40%-DTI indivisible homebuying with rent-vs.-buy user-cost checks). Individual seller ask prices with persistent `DOM` markdowns drive emergent `VWAP` house-price discovery with zero artificial dollar floors/ceilings. Profitable farms and liquid citizens clear progressively more marginal land beyond the `1,000` prime valley parcels ($q_{\text{marg}}(L) = (1000/L)^{0.45}$) up to the classic Malthus geometric frontier rate of `sqrt(cultivated_land)` parcels/quarter, constrained organically by surplus cash, profitability, and real B2B `CONSTRUCTION` + `MACHINERY` capacity.
- **Profit-Seeking Banks, True Bank Failures (`CAR < 3.0%`) & 4-Tier Costly FDIC Resolution:** Banks price credit for profit (default-loss EMA + risk-based FDIC assessments + CAR scarcity) and carry maturity-transformed bond and mortgage portfolios. Breaching `3.0%` CAR triggers 8-quarter FDIC receivership, equity wipeout + shareholder clawback, uninsured-depositor bail-in (`> $12,000`), `"FDIC"` insurance fund drawdown, and costly Treasury bridge credit repaid via industry assessments.
- **Toggleable Market-Clearing Sovereign Bond Market (`market_clearing_treasury`) & Coupled vs. Decoupled Spending (`coupled_spending`):** Toggle `coupled_spending=False` (`--decoupled-spending`) to fix baseline real government spending (`base_fisc = 1.0`) independent of `tax_mult`. Toggle `market_clearing_treasury=True` (`--market-clearing-treasury`) to replace default Fed monetization with direct primary Treasury auctions to households and commercial banks, surplus debt retirement, discretionary fiscal austerity on auction shortfalls, explicit Emergency Fed Backstop telemetry under Fiscal Dominance, private secondary T-bill clearing, and an unbounded endogenous sovereign yield (`tbill_yield`) that transmits full crowding out across corporate bonds, bank loans (`max(policy_rate, tbill_yield)`), mortgages, bank MTM losses, and VC startup hurdles.
- **8-Quarter AR(1) Learning, HANK Forward Guidance & Multi-Branch Counterfactual Explorer:** Demand, inflation, and house-price expectations use 8Q Hommes–Zhu rolling AR(1) learning; agents front-run pre-announced policy shifts via `announce_next_policy()` / `set_forward_guidance()`; and `explorer_v53.py` records yearly state checkpoints for rewinding and forking counterfactual branches into an interactive HTML dashboard.

## Quick Start

```bash
# 1. Run 50-seed ZLB (0.5%) / Volcker (16%) stress gate (for default Fed mode or --both-treasury-modes)
.venv/bin/python stress_test_v5_0.py --both-treasury-modes

# 2. Run 10-year manual policy simulation (with optional --market-clearing-treasury and --decoupled-spending)
.venv/bin/python manual_policy_sim_v53.py --years 10 --fed 4.5 --tax-top 38 --reserve-req 10 --gov-spend 1.0
.venv/bin/python manual_policy_sim_v53.py --years 10 --fed 4.0 --tax-top 15 --market-clearing-treasury --decoupled-spending

# 3. Run scheduled mid-decade policy shock (e.g. Volcker + Reserve hike + Fiscal austerity at Q21)
.venv/bin/python manual_policy_sim_v53.py --years 10 --fed 3.0 --tax-top 38 --reserve-req 10 --gov-spend 1.1 \
    --schedule "21:fed=14.0,tax_top=24,rrr=20,gov=0.55"

# 4. Run 30-year baseline & 130-year century simulations with yearly checkpoints + counterfactual forks
.venv/bin/python explorer_v53.py --reset-branches --branch baseline --years 30 --seed 42
.venv/bin/python explorer_v53.py --branch century_v54 --years 130 --seed 42
.venv/bin/python explorer_v53.py --fork-from baseline:10 --branch volcker_y10 --years 30 --fed 16.5 --tax-top 46

# 5. Run 100-year (400-quarter) 2x2 Sovereign Bond & Fiscal-Coupling comparative experiment (36 worlds)
.venv/bin/python run_sovereign_century.py --workers 10 --out-json results/sovereign_century_2x2.json

# 6. Inspect individual double-entry transactions & entity T-accounts
.venv/bin/python tx_inspector_v53.py --years 10 --inspect-quarter 20 --category CORP_BOND
```

## Repository Structure

| File | Role |
| :--- | :--- |
| `DECISION_RULES.md` | Plain-English summary of citizen, business, corporate bond, investor & bank decision rules |
| `clean_sfc_v5_0.py` | Core zero-sum integer-cent ledger, physical-capacity & illness-aging primitives, multi-heir estates |
| `clean_sfc_v5_2_patch.py` | Savings-gated job poaching (`>=15%` floor), voluntary quits & wage-lookup helpers |
| `clean_sfc_v5_3.py` | Canonical 10-pair SFC engine (corporate bonds, portfolio choice, physical capacity, order-book housing, FDIC) |
| `manual_policy_sim_v53.py` | Manual / scheduled / REPL policy desk for Fed interest, progressive tax, reserve ratio & gov spending |
| `explorer_v53.py` | Multi-branch yearly-checkpointing counterfactual simulator, Markov life expectancy & HTML explorer |
| `tx_inspector_v53.py` | Transaction-level double-entry journal & entity T-account auditor (all 10 bilateral pairs) |
| `run_policy_grid.py` | Paired multi-seed Tax × Reserve Requirement policy grid runner (`--market-clearing-treasury`, `--decoupled-spending`) |
| `run_sovereign_century.py` | 100-year (400-quarter) 2×2 comparative experiment (Fed vs. Market-Clearing Treasury × Coupled vs. Fixed Spending) |
| `stress_test_v5_0.py` | 50-seed extreme ZLB (0.5%) / Volcker (16%) stress verification gate (`--both-treasury-modes`) |
| `build_dataset_v51.py` | Multi-seed dataset builder with state jitter & 4Q chained episodes |
| `train_24b_grpo.py` | Unsloth + colocated vLLM + TRL 3-stage 24B post-training script |
| `eval_v51_benchmarks.py` | 1-step Normal & Extreme-Shock benchmark (Poledna MC-8 Ceiling, Persistence, Ridge, Minnesota BVAR-4, 24B) |
| `eval_v51_rollout_80q.py` | 80-quarter (20-year) closed-loop rollout evaluator |
| `setup_cloud_gpu.sh` | CUDA 12.x / 13.0 auto-detect & `uv` GPU environment installer |
| `run_all.sh` | End-to-end execution harness with cloud backup & auto-poweroff |
| `deploy_v53_h100.sh` | Single-file self-extracting bundle for H100/A100 pod execution |
| `init_github_repo.sh` | Initializes local Git repo and optionally pushes private repo via `gh` |
