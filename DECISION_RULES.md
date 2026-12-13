# AB-SFC v5.3+: Citizen, Landlord, Business & Bank Decision Rules

Every quarter in `MacroEconomyV53`, money moves strictly through zero-sum integer-cent double-entry ledger transactions (`NetSum = 0 cents`, verified across 9 bilateral balance-sheet pairs). Below are the plain-English behavioral rules each agent follows.

---

## 1. Citizens (Households)

### A. Working, Endogenous Leisure (Working Less), Job-Switching & Upskilling
- **Taking a job:** Unemployed healthy adults (`health >= 0.45`) fill open public-sector (`GOV`) slots first, then match into private-sector openings for their skill guild (`UNSKILLED`, `TRADES`, `ENG`, `MEDICAL`, `WHITE_COLLAR`).
- **Endogenous labor–leisure choice (`work_hours_frac`):** Anyone saving for a first home, apprenticing, or carrying substantial mortgage debt (`> 35%` LTV) works `100%` full-time. Once a homeowner is securely housed with low debt, comfortable cash runway (`> 3.5` quarters), and near **luxury goods + luxury housing saturation**, the marginal utility of buying more luxury goods falls below leisure—so they voluntarily reduce work hours (down to `55%`, especially when top marginal tax rates are high), earning and producing pro-rata while gaining a health/recovery bonus from lower work stress.
- **Being poached or quitting:** Workers require a savings-gated raise (`>= 15%` floor when cash-rich, rising sharply when living paycheck-to-paycheck) before switching firms. They only quit voluntarily without an offer lined up if guild market wages sit well above their current pay *and* they hold at least 2 quarters of living expenses.
- **Guild apprenticeships:** Young unskilled adults (ages 18–37) with sufficient literacy, health, and cash runway quit to enter self-funded apprenticeships (4 quarters for `TRADES` / `WHITE_COLLAR`; 8 quarters for `ENG` / `MEDICAL`) whenever skilled wages pay a large enough premium. Skilled workers who spend `> 4` quarters outside their guild experience gradual skill obsolescence as R&D advances the frontier.
- **Retirement & safety net:** Citizens retire at age 65 (`260` quarters) on a government pension; unemployed working-age non-landlords receive a modest subsistence unemployment transfer.

### B. Quarterly Spending Waterfall (Strict Priority Order)
1. **Taxes & Mortgage Payments:** Pay progressive 4-bracket income taxes, then quarterly mortgage interest + 1/80th principal. If unemployed, illiquid, and underwater (`debt > 115%` of home value), the bank forecloses and auctions the seized home (`REO`) to a liquid landlord.
2. **Survival Essentials:** Buy **Food** (shortfalls reduce nutrition and raise mortality), residential **Energy**, and **Textiles** (replacing clothing depreciation).
3. **Shelter, Whole-Home Resales, Spare-Room Rentals & Luxury Housing:**
   - **No fractional house-slicing:** Houses are never sliced into fractional resales; resales and inheritances transfer intact whole properties.
   - **Empty-nester choices:** Empty-nesters with more house than they currently desire either **(a) rent out spare rooms / an ADU wing** on the rental market while staying in their home, OR **(b) sell their entire large home** (paying off any remaining mortgage at closing) and downsize into a cheaper `~1.0`-unit home or rental.
   - **3-stage entry ladder:** Non-owners either **(1) co-reside rent-free with parents** (ages 18–26, if space allows) to save, **(2) rent** from landlords / spare-room hosts, or **(3) buy an indivisible `>= 1.0`-unit starter home** (whole resale first, then new `CONSTRUCTION`) once they have **20% cash down**, a job, and pass a **40% debt-to-income (DTI)** bank check.
   - **Luxury housing upgrades:** As wealth grows, desired home size/quality saturates upward toward **luxury estates (`~2.0u–3.2u`)**. Affluent homeowners either **trade up** (buying an empty-nester's whole large home and listing their old whole starter home for first-time buyers) or finance luxury `CONSTRUCTION` additions/custom builds.
4. **Healthcare:** Sick citizens spend up to 65% of remaining deposits on **Medicine**; cure ceiling and potency rise with cumulative `MEDICINE` R&D.
5. **Saturating Durable Luxury Goods (with Depreciation & Resale) + Luxury Services:**
   - **Durable Luxury Goods (`luxury_goods_stock`):** Accumulate over time, **depreciate** at `4.5%/quarter`, and **saturate** at `4.20 × family_eq` units (diminishing marginal utility—once saturated, wealthy households only replace depreciation). Cash-distressed households sell part of their durable luxury stock on a **second-hand resale market** at `65%` of new retail price; buyers shop used stock first before buying brand-new `LUXURY` factory goods.
   - **Experiential Luxury Services (`last_luxury_service_u`):** Non-storable dining/travel/hospitality (`LUXURY`) and personal wealth/concierge services (`FINANCE_BIZ`) consumed in the current quarter, **saturating** at `1.10 × family_eq` units/quarter.
   - Renters actively saving for a 20% home down payment cut both luxury budgets by **65%**; higher real bank deposit rates also curb luxury demand.

### C. Luxury-Driven Fertility & Whole-Property Estates
- **Fertility tied to luxury consumption (not raw income):** Independent prime-age adults (ages 20–43, `< 3` children, well-nourished) have children along a saturating curve driven by their **realized discretionary luxury experience** per family-equivalent (service flow from durable luxury stock + experiential luxury services + spacious/luxury housing above bare shelter). High rents or tight credit that crowd out luxury consumption naturally delay fertility.
- **Estates:** Upon death, debts are repaid from cash (or written off against bank equity), estates above \$1,000 pay a 15% estate tax, and cash, durable luxury goods, and intact whole homes transfer to a generational heir (separate from the heir's existing home if the heir already owns one).

---

## 2. Landlords
- **Income:** Collect agricultural land rents (35% of farm output), residential tenant rents, and corporate dividends.
- **Rent setting:** Market rent rises (`+3.0%/qtr`, bounded by wage affordability) when rental vacancy is `< 7%`, and falls (`-2.5%/qtr`) when vacancy exceeds `14%`.
- **Portfolio rule:** Landlords maintain rental stock and acquire **intact whole resale homes** (or new `>= 1.0u` `CONSTRUCTION` builds) **only** when vacancy is tight (`< 9%`) *and* net rental yield competes with risk-free bank deposit rates.

---

## 3. Businesses (180 Firms Across 9 Sectors)
- **Sector switching:** Firms compare average `ROI` across all 9 sectors; a fraction of firms in lagging sectors (provided `> 8` firms remain) retool into the highest-ROI sector at market price, taking a capital-conversion haircut and adopting 50% of public sector R&D.
- **Hiring, layoffs & poaching:** Firms forecast demand from trailing B2C + B2B sales and set target headcount where marginal revenue product equals wage + working-capital loan interest (`CONSTRUCTION` hires hybrid `TRADES` + `UNSKILLED` crews). Firms lay off excess staff, borrow against physical collateral for payroll if needed, hire from the unemployed pool, and poach from lower-paying rivals when the unemployed pool is empty.
- **B2B inputs & production:** Firms buy **Energy** (shortages cut factory utilization), **Raw Materials** (`CONSTRUCTION`, `MACHINERY`), and **Finance/Business Services**, then produce output scaled by capital, public infrastructure, firm `TFP`, and each worker's health, skill, and `work_hours_frac`.
- **Inventory-driven pricing & vacancy-driven wages:**
  - *Stockout* → raise price (`+2.8%`, up to a wage-indexed markup ceiling). *Excess unsold inventory (`> 65%` of expected demand)* → cut price (`-2.8%`, down to a replacement-cost floor).
  - *Unfilled job vacancies* → bid up wages. *Operating loss + excess inventory* → trim wages (`-0.5%`).
- **CapEx, Absorptive R&D & Dividends:** If `expected_ROI > loan_rate + 2.5%`, firms invest (**70% physical CapEx** buying `MACHINERY`, **30% R&D**). Under **Cohen-Levinthal absorptive capacity**, active R&D both raises internal TFP and unlocks frontier spillovers from within-sector (100% cap) and cross-sector (50% cap) leaders. `40%` of cash above a 2–4× payroll safety buffer is paid out as dividends.

---

## 4. Commercial Banks, Treasury & Central Bank
- **Commercial Banks (`BankA`, `BankB`):** Endogenously create deposits when issuing loans/mortgages, settle cross-bank transfers via Central Bank reserves (interbank or Fed discount window), price loan spreads off the Fed rate + Basel `CAR` + statutory Reserve Requirement Ratio (`RRR`), and receive Treasury/FDIC recapitalization if losses push `CAR < 4.5%`.
- **Treasury & Fed:** Fed sets the policy interest rate; Treasury collects progressive income & estate taxes and issues Fed-cleared T-bills to fund public workers, infrastructure, pensions, and unemployment benefits.
