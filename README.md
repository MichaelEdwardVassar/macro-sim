# AB-SFC v5.3 Closed-Economy Simulator & Magistral-24B RLVR World Model

An integer-cent **Agent-Based Stock-Flow Consistent (AB-SFC v5.3)** closed macroeconomy (1,000 overlapping-generations citizens, 180 private firms across 9 sectors, 2 commercial banks with interbank clearing, Basel CAR & statutory Reserve Requirements, Treasury, and Central Bank) paired with a **3-Stage 24B Post-Training Pipeline** (`SFT -> 1Q Perturbed GRPO -> 4Q Chained GRPO`) using Unsloth, Hugging Face TRL, and colocated vLLM.

## Core Economic Mechanics (`v5.3`)
- **9 Bilateral SFC Financial Identities:** Every wage, consumption purchase, interbank reserve settlement, T-bill issuance, mortgage origination/service, foreclosure write-off, and REO recovery obeys exact zero-sum integer-cent double-entry accounting (`sum(legs) == 0` on every transaction and `$0.00` global/bilateral discrepancy).
- **9 Specialized Sectors, Marginal Land Expansion & Two-Pass Accrual ROI:** `FOOD` farms invest intensive CapEx in both `MACHINERY` (`55%` tractors/harvesters) and `CONSTRUCTION` (`45%` irrigation/barns/greenhouses, `0.27` capital elasticity), conduct agronomy R&D, and **expand cultivated acreage (`cultivated_land`) beyond the `1,000` prime parcels onto progressively more marginal land** ($q_{\text{marg}}(L) = (1000/L)^{0.45}$) by paying `CONSTRUCTION` and `MACHINERY` firms to clear terrain when profitable (with gradual sub-marginal rewilding). Two-pass Step 8A/8B accounting credits 100% of current-quarter CapEx/land-clearing/R&D revenues before computing operating profit (subtracting wages, B2B inputs, leased land rent, interest, and replacement depreciation) and **unclamped `expected_roi`** across all 9 sectors.
- **Decoupled Cohen-Levinthal (1989) Absorptive R&D & Unclamped Prices/Mortality:** R&D is **completely decoupled from `MACHINERY` physical inventory** (`50%` skilled researcher wages/bonuses + `50%` `FINANCE_BIZ` technical/research services). All artificial dollar floors/ceilings on goods prices, wages, house prices, seller asks, land prices, and market rents are removed, and adult mortality uses a pure **unclamped constant-exponential Gompertz–Makeham hazard** ($p_{\text{die}} = 1 - e^{-h_q}$).
- **Order-Book Housing Ask Prices, Rent-vs.-Buy Arbitrage & Leveraged Landlord BTL Mortgages:** Zero free starter housing at age 18; young adults co-reside with parents, transition to rental leases, and buy indivisible (`>= 1.0` unit) homes only when passing both a 20%-down + 40%-DTI bank check *and* a **rent-vs.-buy user-cost arbitrage check**. Every whole-home resale listing (`extra` homes, empty-nester `primary_downsize` homes, and distressed `btl_deleverage` fire-sales) carries an **individual seller ask price with quarters-on-market markdowns**, so `house_price` emerges directly from cleared order-book `VWAP` rather than a centralized formula. Landlords finance rental acquisitions with **70%-LTV / 1.25-ICR Buy-To-Let (BTL) mortgages** driven by net rental yield + 8Q extrapolative appreciation, creating endogenous housing booms and Volcker rate-hike fire-sale crashes.
- **Stone–Geary / CES Simultaneous Consumption–Leisure–Savings System:** After covering biological survival subsistence ($\sum p_k \bar{c}_k$), households allocate supernumerary spendable resources simultaneously in closed form ($\sigma = 1.55$) across comfort `FOOD`/`ENERGY`/`TEXTILES`, second-hand vs. new durable `LUXURY` goods, `LUXURY` hospitality vs. `FINANCE_BIZ` services, and target savings (scaling smoothly with real forward yields, continuous 20% down-payment gaps, and regime volatility), while `work_hours_frac` responds to both wealth/luxury saturation and real after-tax marginal wages ($\sigma_L = 1.45$).
- **Profit-Seeking Banks, True Bank Failures (`CAR < 3.0%`) & Costly FDIC Resolution:** Banks price credit for profit (default-loss EMA + quarterly risk-based FDIC assessments + CAR scarcity), refuse new loans to illiquid/negative-ROI zombie firms, and carry maturity-transformed sovereign bond and mortgage books (realizing secondary-market MTM losses under deposit disintermediation). Breaching `3.0%` CAR triggers a **bank failure**, 8-quarter FDIC receivership, shareholder wipeout + insider clawback, **uninsured-depositor bail-in haircut (`> $12,000`)**, `"FDIC"` insurance fund drawdown, and costly emergency Treasury deficit credit repaid dollar-for-dollar via elevated industry FDIC assessments.
- **Crime & Policing, Multi-Firm Public Infrastructure & Coupon-Bearing T-Bills:** Public civil servants split functionally into **`GOV_POLICE`** (suppressing deprivation-driven cash/luxury theft and residential/commercial property destruction) and **`GOV_EDU`** (driving youth literacy and apprenticeship supervision slots). Treasury procures across `CONSTRUCTION` firms to maintain/expand `public_infra` plus public-health `MEDICINE` and municipal `ENERGY`, and pays quarterly coupon interest on T-bills held as `0%`-risk-weight safe assets by commercial banks and liquid landlords.
- **8-Quarter AR(1) Learning, HANK Forward Guidance & Poledna/Minnesota-BVAR Benchmarks:** Firm demand, CPI inflation, and housing capital-gain expectations use **8-quarter Hommes–Zhu rolling AR(1) sample-autocorrelation learning**; households and firms front-run announced rate/tax shifts via **HANK forward-guidance** reactions (`announce_next_policy()` / `set_forward_guidance()`); and both 1-step and 80-quarter evaluation suites benchmark against **`Minnesota BVAR(4)`** and **`Poledna MC-8`**.

## Quick Start

```bash
# 1. Run 50-seed ZLB (0.5%) / Volcker (16%) stress gate + dataset build + 80Q CPU baselines
./run_all.sh --cpu-smoke

# 2. Run 10-year manual policy simulation (Interest, Top Tax, Reserve Req, Gov Spending)
.venv/bin/python manual_policy_sim_v53.py --years 10 --fed 4.5 --tax-top 38 --reserve-req 10 --gov-spend 1.0

# 3. Run scheduled mid-decade policy shock (e.g. Volcker + Reserve hike + Fiscal austerity at Q21)
.venv/bin/python manual_policy_sim_v53.py --years 10 --fed 3.0 --tax-top 38 --reserve-req 10 --gov-spend 1.1 \
    --schedule "21:fed=14.0,tax_top=24,rrr=20,gov=0.55"

# 4. Run 30-year baseline with yearly checkpoints + fork counterfactual branches from any past year
.venv/bin/python explorer_v53.py --branch baseline --years 30 --seed 42
.venv/bin/python explorer_v53.py --fork-from baseline:10 --branch low_rate_boom_y10 --years 30 --fed 0.8 --tax-top 25 --gov-spend 1.2
.venv/bin/python explorer_v53.py --fork-from low_rate_boom_y10:18 --branch volcker_crunch_y18 --years 30 --fed 17.5 --tax-top 48 --reserve-req 14

# 5. Inspect individual double-entry transactions & entity T-accounts
.venv/bin/python tx_inspector_v53.py --years 10 --inspect-quarter 20 --category MORTGAGE

# 5. Provision 80GB H100/A100 & run full 3-stage 24B SFT + GRPO + 80Q rollout evaluation
./setup_cloud_gpu.sh && source .venv/bin/activate
./run_all.sh

# Or upload the single self-extracting bundle to any fresh H100 VM and run:
chmod +x deploy_v53_h100.sh && ./deploy_v53_h100.sh
```

## Repository Structure

| File | Role |
| :--- | :--- |
| `DECISION_RULES.md` | Plain-English summary of citizen, landlord, business & bank decision rules |
| `clean_sfc_v5_0.py` | Core zero-sum integer-cent double-entry ledger & base 9-sector closed economy |
| `clean_sfc_v5_2_patch.py` | Savings-gated job poaching (`>=15%` floor), voluntary quits & hybrid crew helpers |
| `clean_sfc_v5_3.py` | Indivisible 20%-down homebuying, parental co-residence, Landlord rentals & REO |
| `manual_policy_sim_v53.py` | Manual / scheduled / REPL policy desk for Fed interest, progressive tax & reserve ratio |
| `explorer_v53.py` | Multi-branch yearly-checkpointing counterfactual simulator & self-contained HTML explorer |
| `tx_inspector_v53.py` | Transaction-level double-entry journal & entity T-account auditor |
| `stress_test_v5_0.py` | 50-seed extreme ZLB (0.5%) / Volcker (16%) stress verification gate |
| `build_dataset_v51.py` | Multi-seed 11-key dataset builder with 35% state jitter & 4Q chained episodes |
| `train_24b_grpo.py` | Unsloth + colocated vLLM + TRL 3-stage 24B post-training script |
| `eval_v51_benchmarks.py` | 1-step Normal & Extreme-Shock benchmark (Poledna MC-8 Ceiling, Persistence, Ridge, Minnesota BVAR-4, Base/GRPO-24B) |
| `eval_v51_rollout_80q.py` | 80-quarter (20-year) closed-loop rollout evaluator (MC-8 Ceiling, Persistence, Ridge, BVAR-4, Base/GRPO-24B) |
| `setup_cloud_gpu.sh` | CUDA 12.x / 13.0 auto-detect & `uv` GPU environment installer |
| `run_all.sh` | End-to-end execution harness with cloud backup (GCS / Drive / HF) & auto-poweroff |
| `deploy_v53_h100.sh` | Single-file self-extracting 13-file bundle for one-command H100/A100 pod execution |
| `init_github_repo.sh` | Initializes local Git repo and optionally pushes private repo via `gh` |
