# AB-SFC v5.3 Closed-Economy Simulator & Magistral-24B RLVR World Model

An integer-cent **Agent-Based Stock-Flow Consistent (AB-SFC v5.3)** closed macroeconomy (1,000 overlapping-generations citizens, 180 private firms across 9 sectors, 2 commercial banks with interbank clearing, Basel CAR & statutory Reserve Requirements, Treasury, and Central Bank) paired with a **3-Stage 24B Post-Training Pipeline** (`SFT -> 1Q Perturbed GRPO -> 4Q Chained GRPO`) using Unsloth, Hugging Face TRL, and colocated vLLM.

## Core Economic Mechanics (`v5.3`)
- **9 Bilateral SFC Financial Identities:** Every wage, consumption purchase, interbank reserve settlement, T-bill issuance, mortgage origination/service, foreclosure write-off, and REO recovery obeys exact zero-sum integer-cent double-entry accounting (`sum(legs) == 0` on every transaction and `$0.00` global/bilateral discrepancy).
- **9 Specialized Sectors & Hybrid Guilds:** `FOOD` (Ricardian diminishing returns on 1,000 fixed land parcels + competitive land rent), `RAW_MAT`, `ENERGY` (non-storable upstream input), `CONSTRUCTION` (hybrid `TRADES` + `UNSKILLED` two-factor crews), `MACHINERY`, `TEXTILES`, `LUXURY`, `MEDICINE` (R&D-driven curative ceiling & potency + 8-quarter doctor-trains-doctor residency bottleneck), and `FINANCE_BIZ`.
- **Cohen-Levinthal (1989) Absorptive Capacity R&D:** Codified R&D never depreciates; firms absorb within-sector (100% cap, 10%/qtr base speed) and cross-sector (50% cap, 2%/qtr speed) spillovers strictly in proportion to their own active R&D intensity, while embodied guild human capital vanishes at retirement/death and atrophies after >4 quarters out of guild.
- **Three-Stage Housing Ladder, Whole-Home Resales & Luxury Housing:** Zero free starter housing at age 18; young adults co-reside with parents, transition to rental leases, and buy indivisible (`>= 1.0` unit) homes via a 20% cash down payment + 80% LTV / 40% DTI mortgage check. Empty-nesters never sell fractional slices of a home—they either **rent out spare rooms/ADUs** or **sell their entire large home and downsize into a cheaper `~1.0u` home**, while affluent households trade up into **luxury housing (`~2.0u–3.2u`)**.
- **Saturating Durable Luxury Goods, Luxury Services, Endogenous Leisure & Luxury-Driven Fertility:** Households accumulate durable luxury goods (`4.5%/qtr` depreciation + peer-to-peer second-hand resale at 65% price) alongside non-storable luxury services (`LUXURY` + `FINANCE_BIZ`), both exhibiting strict diminishing-utility saturation. Securely housed workers near luxury saturation voluntarily reduce working hours (`work_hours_frac` down to `55%`) in favor of leisure (amplified by higher top marginal taxes), and household fertility responds directly to realized discretionary luxury consumption rather than raw income.
- **Crime & Policing, Multi-Firm Public Infrastructure & Coupon-Bearing T-Bills:** Public civil servants split functionally into **`GOV_POLICE`** (suppressing deprivation-driven cash/luxury theft and residential/commercial property destruction) and **`GOV_EDU`** (driving youth literacy and apprenticeship supervision slots). Treasury procures across all `CONSTRUCTION` firms to maintain/expand `public_infra` plus public-health `MEDICINE` and municipal `ENERGY`, and pays quarterly coupon interest on T-bills held as `0%`-risk-weight safe assets by commercial banks and liquid landlords.
- **Poledna et al. (2023) Empirical Forecasting Extensions:** Firm demand and household inflation expectations use **Hommes–Zhu rolling AR(1) sample-autocorrelation learning**, and both 1-step and 80-quarter evaluation suites benchmark against a **4-lag Litterman-Minnesota Bayesian VAR (`BVAR(4)`)** alongside the **multi-seed conditional ABM Monte Carlo ceiling (`Poledna MC-8`)**.

## Quick Start

```bash
# 1. Run 50-seed ZLB (0.5%) / Volcker (16%) stress gate + dataset build + 80Q CPU baselines
./run_all.sh --cpu-smoke

# 2. Run 10-year manual policy simulation (Interest, Top Tax, Reserve Req, Gov Spending)
.venv/bin/python manual_policy_sim_v53.py --years 10 --fed 4.5 --tax-top 38 --reserve-req 10 --gov-spend 1.0

# 3. Run scheduled mid-decade policy shock (e.g. Volcker + Reserve hike + Fiscal austerity at Q21)
.venv/bin/python manual_policy_sim_v53.py --years 10 --fed 3.0 --tax-top 38 --reserve-req 10 --gov-spend 1.1 \
    --schedule "21:fed=14.0,tax_top=24,rrr=20,gov=0.55"

# 4. Inspect individual double-entry transactions & entity T-accounts
.venv/bin/python tx_inspector_v53.py --years 10 --inspect-quarter 20 --category MORTGAGE

# 5. Provision 80GB H100/A100 & run full 3-stage 24B SFT + GRPO + 80Q rollout evaluation
./setup_cloud_gpu.sh && source .venv/bin/activate
./run_all.sh

# Or build a standalone script locally. This step only packages files.
python3 build_deploy_bundle.py

# Upload dist/deploy_v53_h100.sh to an empty directory on the target VM.
# To extract the files without starting setup or training, run there
bash deploy_v53_h100.sh --unpack-only
# For CPU checks use --cpu-smoke. For GPU setup and training omit the flag.
```

## Repository Structure

| File | Role |
| :--- | :--- |
| `DECISION_RULES.md` | Plain-English summary of citizen, landlord, business & bank decision rules |
| `clean_sfc_v5_0.py` | Core zero-sum integer-cent double-entry ledger & base 9-sector closed economy |
| `clean_sfc_v5_2_patch.py` | Savings-gated job poaching (`>=15%` floor), voluntary quits & hybrid crew helpers |
| `clean_sfc_v5_3.py` | Indivisible 20%-down homebuying, parental co-residence, Landlord rentals & REO |
| `manual_policy_sim_v53.py` | Manual / scheduled / REPL policy desk for Fed interest, progressive tax & reserve ratio |
| `tx_inspector_v53.py` | Transaction-level double-entry journal & entity T-account auditor |
| `stress_test_v5_0.py` | 50-seed extreme ZLB (0.5%) / Volcker (16%) stress verification gate |
| `build_dataset_v51.py` | Multi-seed 11-key dataset builder with 35% state jitter & 4Q chained episodes |
| `train_24b_grpo.py` | Unsloth + colocated vLLM + TRL 3-stage 24B post-training script |
| `eval_v51_benchmarks.py` | 1-step Normal & Extreme-Shock benchmark (Poledna MC-8 Ceiling, Persistence, Ridge, Minnesota BVAR-4, Base/GRPO-24B) |
| `eval_v51_rollout_80q.py` | 80-quarter (20-year) closed-loop rollout evaluator (MC-8 Ceiling, Persistence, Ridge, BVAR-4, Base/GRPO-24B) |
| `setup_cloud_gpu.sh` | CUDA 12.x / 13.0 auto-detect & `uv` GPU environment installer |
| `run_all.sh` | End-to-end execution harness with cloud backup (GCS / Drive / HF) & auto-poweroff |
| `build_deploy_bundle.py` | Builds `dist/deploy_v53_h100.sh` from an explicit list of checked-out files. Rebuild after editing sources. |
| `deploy_v53_h100.sh` | Checkout launcher. Use `--build-only` to produce the uploadable script without running it. |
| `init_github_repo.sh` | Initializes local Git repo and optionally pushes private repo via `gh` |
