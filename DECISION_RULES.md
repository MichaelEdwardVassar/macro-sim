# AB-SFC v5.3+: Citizen, Landlord, Business & Bank Decision Rules

Every quarter in `MacroEconomyV53`, money moves strictly through zero-sum integer-cent double-entry ledger transactions (`NetSum = 0 cents`, verified across 9 bilateral balance-sheet pairs, deceased estates, and liquidated firms). Below are the plain-English behavioral rules each agent follows.

---

## 1. Citizens (Households)

### A. Working, Wage-Sensitive CES Leisure, Job-Switching & Upskilling
- **Taking a job:** Unemployed healthy adults (`health >= 0.45`) fill open public-sector (`GOV_POLICE`, `GOV_EDU`) slots first, then match into private-sector openings for their skill guild (`UNSKILLED`, `TRADES`, `ENG`, `MEDICAL`, `WHITE_COLLAR`). Guild workers unemployed for `>= 2` quarters accept fallback `UNSKILLED` jobs rather than staying idle on unemployment benefits.
- **Wage-sensitive CES labor–leisure choice (`work_hours_frac`, $\sigma_L = 1.45$):** Anyone saving for a first home, apprenticing, or carrying substantial mortgage debt (`> 35%` LTV) works `100%` full-time. Once a homeowner is securely housed with low debt, comfortable cash runway (`> 3.2` quarters), and near **luxury goods + luxury housing saturation**, they trade off leisure against their **own real after-tax marginal wage**: wealth/saturation and high marginal tax rates pull hours down (to as low as `55%`), whereas surging real guild wages pull hours back up via the substitution effect.
- **Being poached or quitting:** Workers require a savings-gated raise (`>= 15%` floor when cash-rich, rising sharply when living paycheck-to-paycheck) before switching firms. They only quit voluntarily without an offer lined up if guild market wages sit well above their current pay *and* they hold at least 2 quarters of living expenses.
- **Employment-adjusted guild apprenticeships:** Young unskilled adults (ages 18–37) with sufficient literacy, health, and cash runway enter self-funded apprenticeships (4 quarters for `TRADES` / `WHITE_COLLAR`; 8 quarters for `ENG` / `MEDICAL`) when **employment-weighted** skilled wages pay a large enough premium over unskilled wages. Skilled workers who spend `> 4` quarters outside their guild experience gradual skill obsolescence as R&D advances the frontier.
- **Retirement & safety net:** Citizens retire at age 65 (`260` quarters) on a government pension; unemployed working-age non-landlords receive a modest subsistence unemployment transfer.

### B. Stone–Geary Minimum Subsistence, Rent-vs.-Buy Arbitrage & Simultaneous CES Allocation
1. **Taxes, Debt-Free Bank Shopping & Mortgage Servicing:**
   - Citizens pay progressive 4-bracket income taxes, then quarterly mortgage interest + principal (`1/80th` for owner-occupiers; `1/120th` for Buy-To-Let landlords, redeeming T-bills first if cash runs short). If an unemployed owner-occupier or over-leveraged BTL landlord defaults underwater, the bank forecloses, auctions the seized property (`REO`) to a liquid buyer (recording the distressed clearing price on the housing tape), and writes off unpaid debt against bank equity.
   - Debt-free citizens, graduates, and borrowers shop competitively between `BankA` and `BankB` via **noisy logit bank choice** over interest rates and Basel `CAR`, settling deposit transfers dollar-for-dollar in central-bank reserves.
2. **Order-Book Whole-Home Resales, Rent-vs.-Buy User-Cost Check & Luxury Housing:**
   - **Individual seller ask prices & quarters-on-market (`DOM`) markdowns:** Every intact whole-home listing (`extra` inherited/trade-up homes, empty-nester `primary_downsize` homes, and distressed landlord `btl_deleverage` fire-sales) carries an individual seller reservation ask price and persistent `dom_qtrs`, marking down `-3.2%/qtr` (`-5.5%` to `-6.5%/qtr` when cash-distressed) each quarter it sits unsold. The aggregate `house_price` index emerges directly from cleared transaction `VWAP` and unsold order-book ask pressure—with **no centralized house-price formula**.
   - **Empty-nester choices:** Empty-nesters with excess housing either **(a) rent out spare rooms / an ADU wing** while staying put, OR **(b) list their entire large home** on the order book, pay off any mortgage at closing, and downsize into a cheaper `~1.0u` home or rental.
   - **3-stage entry ladder + Rent-vs.-Buy user-cost arbitrage:** Non-owners either **(1) co-reside rent-free with parents** (ages 18–26, if space allows), **(2) rent**, or **(3) buy an indivisible `>= 1.0`-unit starter home** once they pass both the bank's **20%-down + 40%-DTI** underwriting *and* a **Rent-vs.-Buy user-cost check** (comparing mortgage user cost + net maintenance minus 8Q AR(1) expected appreciation—adjusted for **HANK forward-guidance rate-lock urgency** when rate hikes are announced—against market rent × ownership security value).
   - **Luxury housing upgrades:** As wealth grows, desired home size/quality saturates upward toward **luxury estates (`~2.0u–3.2u`)** via whole-home trade-ups or custom `CONSTRUCTION` expansions.
3. **Simultaneous Closed-Form Stone–Geary / CES Supernumerary Allocation ($\sigma = 1.55$):**
   - Households first cover biological survival subsistence ($\sum p_k \bar{c}_k$ for survival `FOOD`, `ENERGY`, basic `TEXTILES`, shelter rent, and acute `MEDICINE`) using **noisy Plackett–Luce / Gumbel-Max logit supplier choice** across stocked firms.
   - All remaining quarterly spendable supernumerary resources (net disposable income above subsistence + `16%` quarterly wealth effect above precautionary buffers) are allocated **simultaneously in closed form** using price-weighted marginal utilities ($w_i \tilde{p}_i^{1-\sigma}$) across:
     1. Above-subsistence comfort **`FOOD`**, **`ENERGY`**, and **`TEXTILES`**;
     2. **Second-hand durable luxury goods** (`65%` price) vs. **brand-new `LUXURY` factory goods** (`4.5%/qtr` depreciation, saturating smoothly at `4.20 × family_eq`);
     3. **Experiential `LUXURY` hospitality** vs. **`FINANCE_BIZ` personal/concierge services** (competing directly on relative sector prices); and
     4. **Target liquid savings**, whose marginal weight scales continuously with real forward interest rates, actual progress toward a 20% home down payment (replacing flat heuristic cuts), **8-quarter policy-regime volatility**, and **HANK forward-guidance** tax/rate expectations.

### C. Luxury-Driven Fertility, Crime/Policing Exposure & Whole-Property Estates
- **Fertility tied to luxury consumption:** Independent prime-age adults (ages 20–43, `< 3` children, well-nourished) have children along a saturating curve driven by realized discretionary luxury experience per family-equivalent (durable luxury service flow + luxury services + spacious housing).
- **Endogenous Crime Checked by Policing (`GOV_POLICE`):** Acute economic deprivation triggers cash/till theft, durable luxury fencing (`60%` stolen / `40%` destroyed), and residential/commercial capital vandalism, suppressed exponentially by police per capita.
- **Estates & T-Bill Redemption:** Upon death, household T-bills are redeemed, debts settled (or written off against bank equity), a 15% estate tax collected above \$1,000, and cash, luxury goods, land, and intact whole homes transferred to an heir.

---

## 2. Leveraged Buy-To-Let (BTL) Landlords
- **Income & Rent Setting:** Collect agricultural land rents (35% of farm output), tenant rents, corporate/bank dividends, and T-bill coupons. Market rent rises (`+3.0%/qtr`) when vacancy `< 7%` and falls (`-2.5%/qtr`, bounded by physical maintenance cost) when vacancy `> 14%`.
- **Leveraged BTL Mortgages & Pro-Cyclical Fire-Sales:** Landlords form **8-quarter AR(1) extrapolative house-price expectations** and acquire whole homes using **leveraged Buy-To-Let mortgages** (up to `70%` LTV, `>= 30%` cash down, **Interest Coverage Ratio `ICR >= 1.25`**, `+40 bps` BTL spread) when expected total return beats deposits and borrowing costs. When rate spikes invert leverage carry or squeeze `ICR`, leveraged BTL landlords dump `1.0u` properties onto the order book at distressed fire-sale asks (`btl_deleverage`) to pay down debt, or suffer BTL REO foreclosure—amplifying credit booms and rate-hike housing crashes. When sovereign T-bills out-yield rentals, landlords shift excess cash into **coupon-bearing T-bills**.

---

## 3. Mortal Businesses, Creative Destruction & Logit Competition (9 Sectors)
- **Mortal Firms (Bankruptcy Liquidation + Private-Equity Entrant Spawn):** Zombies are never propped up by partial debt forgiveness. Chronically illiquid or insolvent firms (`age >= 3` quarters) undergo **full SFC bankruptcy liquidation**: workers are released, remaining cash pays down loans, salvageable capital/inventory is auctioned to solvent peer firms, residual bad debt is written off against bank equity (with FDIC backstop), and the firm is removed with `\$0.00` orphan balances. Wealthy households/landlords capitalize **new startup entrants (`F180+`)** via zero-sum venture equity transfers (plus optional bank seed credit and B2B `MACHINERY` purchases) into high-ROI sectors near the public/imitated R&D frontier whenever sector `ROI` clears the risk-free T-bill hurdle.
- **Noisy Logit Market & Bank Competition:** All B2C, B2B (`ENERGY`, `RAW_MAT`, `FINANCE_BIZ`, `MACHINERY`), and B2G procurement uses **imperfect-information logit supplier choice** rather than `$0.01` winner-take-all sorting, and debt-free firms switch commercial banks via **logit bank choice**.
- **8-Quarter Rolling AR(1) Demand Learning:** Each firm forecasts demand from its trailing **8-quarter** B2C/B2B/B2G sales history via **Hommes–Zhu / Poledna sample-autocorrelation AR(1) learning**.
- **Hiring, Production, Pricing & Forward-Looking CapEx/R&D:** Firms equate marginal revenue product to wage + loan interest, adjust prices (`±2.8%`) on stockouts vs. excess inventory, bid up wages on unfilled vacancies, and evaluate **70% CapEx / 30% R&D** against a **HANK forward-looking hurdle rate** (incorporating expected next-quarter rates, pre-hike equipment front-running, and policy-regime volatility) with **Cohen-Levinthal absorptive R&D spillovers**.

---

## 4. Commercial Banks, Treasury, Central Bank & Forward Guidance
- **Commercial Banks (`BankA`, `BankB`):** Compete on spreads and Basel `CAR` for borrowers and depositors, park excess reserves in **`0%`-risk-weight coupon T-bills** (repo-liquidated at the Fed before interbank or discount borrowing), distribute excess equity above `18.5%` `CAR` as bank dividends, and receive Treasury/FDIC recapitalization if losses push `CAR < 4.5%`.
- **Functional Government (`GOV_POLICE` & `GOV_EDU`), Multi-Firm B2G & Coupon T-Bills:** Scales public policing, education, and logit-allocated multi-firm B2G procurement (`CONSTRUCTION` public infrastructure, epidemic-shielding `MEDICINE`, and `ENERGY`) with `tax_mult` and `gov_spend_mult`, while paying quarterly coupons (`0.92 × policy_rate / 4`) on sovereign T-bills.
- **8-Quarter AR(1) Inflation Learning & HANK Forward Guidance:** Macro inflation and housing capital-gain expectations use **8-quarter sample-autocorrelation AR(1) learning**, and micro-agents react immediately to `announce_next_policy()` and `set_forward_guidance()` pre-announcements before future regime shifts hit.
