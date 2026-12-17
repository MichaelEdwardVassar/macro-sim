# AB-SFC v5.3+ Closed-Economy Simulator & Magistral-24B RLVR World Model

> ### 🌐 Live Interactive Documentation Hub, 9 Experiment Reports & Conversation Archive
> **[Open the Macro-Sim GitHub Pages Hub →](https://michaeledwardvassar.github.io/macro-sim/)** *(no installation required)*
>
> | Section | Link |
> | :--- | :--- |
> | **Hyperlinked Instruction System** | [Install, Explorer, Monetary Menu & Toggle Guide](https://michaeledwardvassar.github.io/macro-sim/guide.html) |
> | **Hyperlinked Decision Rules & Source Map** | [Behavioral Equations Linked to Exact Source Lines](https://michaeledwardvassar.github.io/macro-sim/rules.html) |
> | **Annotated Conversation Archive** | [10-Chapter Interactive Searchable Archive](https://michaeledwardvassar.github.io/macro-sim/conversation.html) · [Markdown (`docs/conversation.md`)](docs/conversation.md) |
> | **Interactive Experiment Atlas (9 Reports)** | [Exp 4: 100-Yr NGDP & Monetary Regimes](https://michaeledwardvassar.github.io/macro-sim/reports/exp4_ngdp_century.html) · [Exp 3: Fed Dominance & Neo-Fisherian IOR](https://michaeledwardvassar.github.io/macro-sim/reports/exp3_fed_dominance.html) · [Exp 2: v5.6 5×5 Tax × RRR Map](https://michaeledwardvassar.github.io/macro-sim/reports/exp2_v56_tax_rrr.html) · [Exp 1: IOR × Narrow Banking](https://michaeledwardvassar.github.io/macro-sim/reports/exp1_ior_rrr.html) · [Vice Markets & Addiction (60-Yr)](https://michaeledwardvassar.github.io/macro-sim/reports/vice_markets_60y.html) · [v5.5 Fiscal, UBI & Option C](https://michaeledwardvassar.github.io/macro-sim/reports/fiscal_v55_explorer.html) · [Sovereign 100-Yr 2×2](https://michaeledwardvassar.github.io/macro-sim/reports/sovereign_century_2x2.html) · [v5.4 Tax × RRR Policy Grid](https://michaeledwardvassar.github.io/macro-sim/reports/policy_grid_tax_rrr.html) · [Grain Arbitrage & Malthus Explorer](https://michaeledwardvassar.github.io/macro-sim/reports/macro_explorer_v53.html) |

An integer-cent **Agent-Based Stock-Flow Consistent (AB-SFC)** closed macroeconomy (1,000+ overlapping-generations citizens, 9 production sectors, commercial banks with interbank clearing, Basel CAR & statutory Reserve Requirements, corporate bond market, Treasury, and Central Bank) paired with a **3-Stage 24B Post-Training Pipeline** (`SFT -> 1Q Perturbed GRPO -> 4Q Chained GRPO`) using Unsloth, Hugging Face TRL, and colocated vLLM.

## Core Economic Mechanics (First-Principles Architecture)
- **10 Exact Bilateral SFC Financial Identities:** Every wage, consumption purchase, interbank reserve settlement, T-bill trade, **corporate bond issuance/coupon/amortization/default (`corp_bonds` / `corp_bond_liab`)**, mortgage origination/service, foreclosure write-off, and REO recovery obeys exact zero-sum integer-cent double-entry accounting (`sum(legs) == 0` on every transaction and `$0.00` global & bilateral discrepancy across all 10 pairs).
- **Corporate Bond Market & Net-Worth-Rising Default-Risk Aversion:** Households respond to the best expected risk-adjusted real return on capital (`best_real_return`) and smoothly allocate investable wealth across **bank deposits**, **sovereign T-bills**, and **corporate bonds** using **per-household net-worth-rising default-risk aversion** (`0.55 + 0.65 * log1p(nw_ratio)`). Moderate-wealth savers supply the majority (`~75%–90%`) of private corporate bond credit while ultra-wealthy capital preserves wealth in safe assets, real estate/land, and skilled services with smoothly tapering basic-goods MPC.
- **Slower Engineering-Driven Luxury Saturation & Direct Household Personal Services:** Durable luxury-good saturation is concave and expands continuously with Engineering frontier R&D (`MACHINERY` + `LUXURY` TFP). High-education `FINANCE_BIZ`/`LUXURY` services saturate slowly (logarithmically), paired with a **Direct Household-to-Household Part-Time Personal Service Market** where unemployed and part-time working-age citizens offer health- and education-weighted personal services directly to hiring households via zero-sum double-entry transfers.
- **Real Multi-Heir Inheritance & Broad `equity_shares` Ownership:** Citizens track `parent_id` and broad `equity_shares` (seeded broadly at bootstrap and minted for VC startup investors). Deceased estates divide **all** financial assets (deposits, T-bills, corporate bonds), land, rental housing, luxury goods, and `equity_shares` **evenly among all living adult children** (or 2 random younger citizens if childless), distributing intact whole homes one-by-one to heirs with fewest homes owned. Corporate and bank dividends flow pro-rata to all living `equity_shares` holders.
- **Illness-Driven Exponential Aging Mortality (No Standalone Age-Death Term):** Illness incidence and severity climb exponentially with adult age while natural immune recovery slows with age; mortality comes strictly from **illness burden + acute malnutrition** (plus a tiny age-independent accident baseline). `MEDICINE` consumption suppresses both acute and age-driven illnesses with potency powered by `med_frontier_tfp`, so advancing medical R&D visibly extends actuarial period life expectancy (`~77–78` yrs at baseline `med_frontier_tfp=1.0` climbing toward `~86–95+` yrs as medical TFP approaches `2.0+`).
- **Order-Driven Physical-Capacity Production (`output = min(cap_l, cap_k)`) & Uncapped Competition:** Replaces Cobb-Douglas's fixed 30% capital share with transparent physical-capacity production (`FOOD` blends cultivated soil quality + farm structures/machinery). Idle physical capital produces `$0` output while still depreciating, naturally driving ROI saturation and boom/bust investment waves. Hardcoded per-firm worker caps, firm-count caps, CapEx speed caps, and fixed wage-step clamps are removed; Bertrand–Edgeworth pricing erodes high markups; tight-pool vacancy bidding raises wages faster when guild labor is scarce; debt-free ghost zombies (`idle_streak >= 2`) are cleanly liquidated; sector switchers sell excess machinery to peer buyers instead of destroying it; **100% of R&D pays `MEDICAL` doctors and `ENG` engineers directly**; and multi-sector guild apprenticeships (`GUILD_SECTORS`) account for wages and R&D earnings across all hiring sectors.
- **50/50 Food Spoilage Split, `FINANCE_BIZ` Commodity-Merchant Grain Arbitrage & 50/50 Household Pantries:** Every `FOOD` harvest splits 50/50 between high-spoilage perishables (`25%/qtr` spoilage) and low-spoilage grain/staples (`3%/qtr` spoilage). Households maintain 50/50 home pantries (`~1.0–1.5 × sub_food_u`) that cushion nutrition through brief harvest dips and price spikes (eating perishables FIFO before staples, inherited evenly across heirs). `FINANCE_BIZ` firms act as commodity merchants buying strictly unsold low-spoilage `food_staple_inv` when real food prices sit cheaply below their 20-quarter trailing benchmark (or during staple gluts) and releasing stored grain during real price spikes or farm shortages, with full inventory-basis accrual accounting (`grain_stock` valued on balance sheet, COGS & 3% storage spoilage recognized cleanly, zero orphaned grain on closure/sector switch).
- **Order-Book Housing, Rent-vs.-Buy Arbitrage, Leveraged BTL & Classic Malthus `sqrt(cultivated_land)` Land Expansion:** Young adults climb a 3-stage tenure ladder (parental co-residence -> rental -> 20%-down/40%-DTI indivisible homebuying with rent-vs.-buy user-cost checks). Individual seller ask prices with persistent `DOM` markdowns drive emergent `VWAP` house-price discovery with zero artificial dollar floors/ceilings. Profitable farms and liquid citizens clear progressively more marginal land beyond the `1,000` prime valley parcels ($q_{\text{marg}}(L) = (1000/L)^{0.45}$) up to the classic Malthus geometric frontier rate of `sqrt(cultivated_land)` parcels/quarter, constrained organically by surplus cash, profitability, and real B2B `CONSTRUCTION` + `MACHINERY` capacity.
- **Profit-Seeking Banks, Toggleable Interest on Reserves (`pay_ior`), Treasury-Sterilized IOR (`sterilize_ior`), Narrow Banking (`0%..100%` RRR) & Costly FDIC Resolution:** Banks price credit for profit (default-loss EMA + risk-based FDIC assessments + CAR scarcity) and carry maturity-transformed bond and mortgage portfolios. Breaching `3.0%` CAR triggers 8-quarter FDIC receivership, equity wipeout + shareholder clawback, uninsured-depositor bail-in (`> $12,000`), `"FDIC"` insurance fund drawdown, and costly Treasury bridge credit repaid via industry assessments. Enabling `--pay-ior` (`pay_ior=True`, default `False`) pays quarterly Central Bank Interest on Reserves (`r_ior = 0.90 * policy_rate`) on net unborrowed bank reserves via exact zero-sum SFC accounting (`ior_paid_k`); adding `--sterilize-ior` (`sterilize_ior=True`, default `False`) funds IOR strictly out of `("Treasury", "tsa_fed")` (`ZERO` net base-money creation, financed by taxes/private T-bill auctions and pro-rated if TSA is cash-constrained under `fed_backstop=False`), eliminating Neo-Fisherian reserve-printing feedback loops.
- **Unified Toggleable Monetary Policy Regime Menu (`monetary_regime`, default `"fixed_rate"` = Off):** All automatic targeting rules default OFF for 100% bit-for-bit backwards compatibility. One unified selector supports: **(1) `fixed_rate`** (default manual/stochastic Fed rate), **(2) `ngdp_level`** (NGDP Level Targeting tracking $Y^*_t = Y_0 (1+g^*)^{(t-t_0)/4}$ via smooth inertial PD+integral control, natural ZLB `>= 0.0`, no upper rate cap, regime-aware forward expectations, and ZLB Open-Market Operations / QE), **(3) `ngdp_growth`** (NGDP Growth-Rate Targeting responding strictly to YoY growth gap $e_{\text{gr}}$ with `k_lvl=0`, letting bygones be bygones), **(4) `taylor_rule`** (inertial Taylor rule targeting CPI inflation `monetary_target_pct` and unemployment gap anchored to trailing real GDP growth EMA as neutral `r_star`), and **(5) `base_money_growth`** (Friedman $k\%$-rule growing unborrowed bank reserves at `k%`/yr via exact zero-sum SFC Open Market Operations while `policy_rate` floats endogenously to clear reserve demand). Exposed on one unified menu in `explorer_v53.py` (CLI + live `/api/step`, `/api/branch`, `/api/reset` endpoints).
- **Zero Initial Government Debt (`$0` at `t=0`), Estonia/Switzerland-Scale Government (`~24%–26%` GDP), Wage-Indexed `10%–35%` Tax Schedule & Zero-Debt UBI:** All Treasury modes start at `$0` sovereign debt (`tbill_liab = 0`, `tsa_fed = 0`). Step 7–8 capital, rent, R&D, and personal service income rolls cleanly into Step 6 progressive income taxation (~85%–95% of VA-GDP taxable), using broadened wage-indexed brackets (`0.62w / 1.70w / 3.50w / ∞`, `16.5% / 24.0% / 31.5% / 38.0% × tax_mult`) calibrated to **`~10%` of GDP** (`top_tax=15%`), **`~23%`** (`35%`), and **`~35%`** (`55%`). Baseline non-interest outlays (`~24%–26%` of GDP) balance near Mid Tax; surpluses first retire T-bills to `$0`, then pay excess cash evenly to all living adult citizens as a **tax-free Zero-Debt UBI dividend**.
- **Toggleable Market-Clearing Sovereign Bond Market (`market_clearing_treasury`) & `fed_backstop` (`False` Default vs. Option C):** Toggle `--decoupled-spending` (`coupled_spending=False`) to pin baseline real spending (`1.0`) vs. coupled (`0.72 + 0.28 * tax_mult`). Under `--market-clearing-treasury`:
  - **`--no-fed-backstop` (Default):** **Zero Fed monetization (`Fed.tbills == $0` always)**, hard budget constraint with pro-rata mandatory outlays when cash runs short, and exact zero-sum pro-rata **sovereign default/restructuring haircuts** across households and banks (updating `sovereign_loss_ema` while solvent private credit prices off risk-adjusted `max(policy_rate, tbill_yield - 4 * sovereign_loss_ema)`).
  - **`--fed-backstop` (Option C):** Emergency Fed monetization on mandatory shortfalls triggers **real-asset flight & CPI inflation** (moderate-wealth households spend down nominal cash into real goods, eroding real Debt/GDP, while high-wealth households shift into real estate, land, and skilled services).
- **Toggleable Adult-Only Hazardous / Vice Luxury Markets (`enable_vice_markets`, `vice_legal`):** Models two adult-only (`age >= 18`, non-retired, `health >= 0.45`) Walrasian-clearing vice markets—**Intoxicants (`vice_goods`)** and **Hazardous Personal Services (`vice_services`)**—with **`2×` (legal) vs. `5×` (illegal)** provider aversion scaling sharply with net worth, literacy/guild, policing intensity, and Zero-Debt UBI security while acute financial distress lowers entry hurdles. Legal markets collect a `10%` excise tax plus progressive income taxes with zero seizures; illegal markets are untaxed informal transfers subject to `GOV_POLICE` seizures, fines, and enforcement crime (`~2.2×` illegal street-price premium). Intoxicants build sticky `vice_habit` treatable by advancing **`MEDICINE` (`med_frontier_tfp`)**, while both providers and consumers incur real productivity (`1 - 0.18 * vice_habit`), illness/mortality, and fertility penalties.
- **8-Quarter AR(1) Learning, HANK Forward Guidance & Multi-Branch Counterfactual Explorer:** Demand, inflation, and house-price expectations use 8Q Hommes–Zhu rolling AR(1) learning; agents front-run pre-announced policy shifts via `announce_next_policy()` / `set_forward_guidance()`; and `explorer_v53.py` records yearly checkpoints + dedicated **Government vs. Private Debt (% of GDP & $k)** and **Vice Markets, Addiction & Demographics** panels in `results/macro_explorer_v53.html`.

## Quick Start

```bash
# 1. Run 50-seed ZLB (0.5%) / Volcker (16%) stress gate across ALL 3 Treasury modes (with or without --pay-ior) or BOTH Vice modes
.venv/bin/python stress_test_v5_0.py --all-treasury-modes
.venv/bin/python stress_test_v5_0.py --all-treasury-modes --pay-ior
.venv/bin/python stress_test_v5_0.py --market-clearing-treasury --no-fed-backstop --both-vice-modes

# 2. Run 10-year manual policy simulation (default illegal vice 5x, legal vice 2x, --pay-ior, or near-narrow banking --reserve-req 80)
.venv/bin/python manual_policy_sim_v53.py --years 10 --fed 4.5 --tax-top 35 --reserve-req 10 --gov-spend 1.0 --vice-illegal
.venv/bin/python manual_policy_sim_v53.py --years 10 --fed 4.0 --tax-top 35 --reserve-req 80 --market-clearing-treasury --fed-backstop --pay-ior
.venv/bin/python manual_policy_sim_v53.py --years 10 --fed 4.0 --tax-top 15 --market-clearing-treasury --fed-backstop --decoupled-spending

# 3. Run scheduled mid-decade policy shock (e.g. Volcker + Reserve hike + Fiscal austerity at Q21)
.venv/bin/python manual_policy_sim_v53.py --years 10 --fed 3.0 --tax-top 35 --reserve-req 10 --gov-spend 1.1 \
    --schedule "21:fed=14.0,tax_top=24,rrr=20,gov=0.55"

# 4. Run 30-year baseline & counterfactual forks with Private vs. Government Debt dashboard
.venv/bin/python explorer_v53.py --reset-branches --branch baseline --years 30 --seed 42
.venv/bin/python explorer_v53.py --fork-from baseline:10 --branch volcker_y10 --years 30 --fed 16.5 --tax-top 46

# 5. Run controlled comparative Sovereign Bond, Vice Legal vs. Illegal, or IOR x Reserve Requirement experiments
.venv/bin/python run_sovereign_century.py --years 60 --workers 10 \
    --modes mkt_coupled,mkt_fixed,mkt_optc_cpl,mkt_optc_fix,fed_coupled \
    --out-json results/fiscal_v55_comparison.json
.venv/bin/python run_vice_experiment.py --years 60 --workers 10 --out-json results/vice_legal_vs_illegal_60y.json
.venv/bin/python run_ior_rrr_experiment.py --workers 10 --out-json results/exp1_ior_rrr.json
.venv/bin/python run_fed_dominance_experiment.py --workers 10 --out-json results/exp3_fed_dominance.json
.venv/bin/python run_ngdp_century_experiment.py --workers 12 --out-json results/exp4_ngdp_century.json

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
| `run_policy_grid.py` | Paired multi-seed Tax × Reserve Requirement policy grid runner (`--market-clearing-treasury`, `--decoupled-spending`, `--pay-ior`) |
| `run_ior_rrr_experiment.py` | Paired 40-year IOR (Off vs. On) × Reserve Requirement (`0%..80%`) experiment across Option C & No-Backstop modes |
| `run_v56_tax_rrr_grid.py` | Experiment 2: 5×5 Tax × RRR factorial grid & fiscal/sovereign slice runner |
| `run_fed_dominance_experiment.py` | Experiment 3: Fed Policy Rate (`0.5%–16%`) × Tax Regime dominance, IOR & backstop runner |
| `run_ngdp_century_experiment.py` | Experiment 4: 60-world 100-year (400q) NGDP Targeting, 5-way Regime Horse Race, Fiscal Collision & Sterilized IOR sweep |
| `run_sovereign_century.py` | 100-year (400-quarter) 2×2 comparative experiment (Fed vs. Market-Clearing Treasury × Coupled vs. Fixed Spending) |
| `run_vice_experiment.py` | 60-year (240-quarter) controlled comparative experiment: Vice Off vs. Illegal (5×) vs. Legal (2×) × Tax 15%/35%/55% |
| `stress_test_v5_0.py` | 50-seed extreme ZLB (0.5%) / Volcker (16%) stress verification gate (`--both-treasury-modes`, `--both-vice-modes`) |
| `build_dataset_v51.py` | Multi-seed dataset builder with state jitter & 4Q chained episodes |
| `train_24b_grpo.py` | Unsloth + colocated vLLM + TRL 3-stage 24B post-training script |
| `eval_v51_benchmarks.py` | 1-step Normal & Extreme-Shock benchmark (Poledna MC-8 Ceiling, Persistence, Ridge, Minnesota BVAR-4, 24B) |
| `eval_v51_rollout_80q.py` | 80-quarter (20-year) closed-loop rollout evaluator |
| `setup_cloud_gpu.sh` | CUDA 12.x / 13.0 auto-detect & `uv` GPU environment installer |
| `run_all.sh` | End-to-end execution harness with cloud backup & auto-poweroff |
| `deploy_v53_h100.sh` | Single-file self-extracting bundle for H100/A100 pod execution |
| `init_github_repo.sh` | Initializes local Git repo and optionally pushes private repo via `gh` |
| `scripts/build_docs.py` | Repeatable stdlib generator for the GitHub Pages hub, hyperlinked rules, 9 reports & conversation archive |
| `docs/` | Published GitHub Pages static site (`index.html`, `guide.html`, `rules.html`, `conversation.html`, `reports/*.html`) |
