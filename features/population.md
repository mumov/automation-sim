# Population and hardship

**Status:** live
**Date:** 2026-12-08

## Why
A region's population should grow, age, and respond to living conditions—and severe hardship should both cost lives and stay unmistakably visible. Treating each worker pop as one average household hid who was actually going short when unemployment rose, and deaths shrink the living workforce so unemployment alone can make a famine look calm. Splitting employed and jobless households with an income spread tells the model how many people go without basic needs, which drives excess mortality and famine warnings.

## How it works

### Model

**Households and going without:**
1. **Employed and jobless households.** Each worker pop's budget splits proportionally between employed households (after-tax wages) and jobless households (unemployment benefit), with dependents divided in proportion. Both receive basic income, and savings are shared equally per head. Owners remain one group.
2. **Within-group income spread.** Incomes inside each household group follow a log-normal distribution around the group mean, using one spread parameter per region. Each region's spread is calibrated at 2026 so the share unable to afford all basic needs matches `undernourished` (FAO baseline).
3. **Basic-needs priority and shortages.** A household short of its basic basket cuts food, housing, energy, and health care by the same share. Public services count toward needs first ([government](government.md)). Market-wide supply shortages cut everyone's basic fulfilment on top and count toward severe hardship (`< 50%` of basic needs), not toward mild `going_without` (avoiding noisy 2–6% shop shortages flagging 100% of people).
4. **Wellbeing** is the average fulfilment integrated over the income spread.

**Demographics (births, aging, deaths):**
5. **Age groups.** Every pop (owners included) tracks three cohorts: children (0–19), working age (20–64), and retired (65+). Each year 1/20 of children enter working age (as jobless) and 1/45 of working-age people retire (vacating their job and staying as dependents; no pensions yet). Workforce = working-age × calibrated participation rate.
6. **Births.** Driven by working-age people at a rate calibrated to each region's 2026 `birth_rate`; children are born into their parents' pop and household. Severe famine (`< 50%` of basic needs) halves birth rates (`famine_birth_cut: 0.5`).
7. **Deaths and health care.** Each cohort has a baseline death rate calibrated to 2026 `death_rate` and `life_expectancy` (which already includes 2026 undernourishment). More health care per person (bought + public) relative to 2026 lowers death rates (`health_care_effect: 0.3`).
8. **Hardship mortality.** Only hardship beyond 2026 adds deaths:
   - unable to afford all basic needs: `1.5×` normal death rates (`hardship_mortality`);
   - severe famine (`< 50%` of basic needs): `+8%/year` additional mortality (`famine_deaths_per_year`).
   Excess deaths fall on the households experiencing hardship (so jobless households lose more people). No migration yet.

### Data / parameters
- `data/pops.yaml`: per-region `undernourished` (2026 baseline share).
- `data/regions.yaml`: per-region `age_shares`, `birth_rate`, `death_rate`, `life_expectancy`.
- `data/params.yaml`, `people`: `hardship_mortality`, `famine_deaths_per_year`, `famine_birth_cut`, `health_care_effect`.

### Indicators / API / dashboard
- **Hardship:** `going_without`, `going_without_severe`, `going_without.employed`, `going_without.jobless`, `income_per_person.employed`, `income_per_person.jobless`.
- **Demographics:** `population`, `children`, `working_age`, `retired`, `dependency_ratio`, `births`, `deaths`, `deaths_from_hardship`, `life_expectancy` (2026 baseline plus change), `hardship_deaths_total` (cumulative since 2026), `hardship_deaths_share` (share of 2026 population).
- **API:** `/api/state/pops` includes `households` (`employed` / `jobless` headcount, income per person, going without, severely going without) and age groups; `/api/state/overview` includes `population_vs_peak`.
- **Dashboard:**
  - **Overview:** population (with yearly change), life expectancy, going without basic needs (with warning when severe hardship exceeds 2026), deaths from hardship in the past year, and cumulative **Died from hardship since 2026** tile.
  - **Warnings:** active **famine** warning while `> 1%` get `< 50%` of basic needs; **standing** warning once cumulative hardship deaths pass `0.5%` of 2026 population, noting that unemployment and hardship shares count only the living.
  - **World map:** **Deaths** and **Life exp.** views; tooltips show population vs. 2026, hardship deaths, and life expectancy.
  - **Pops tab & Charts:** employed vs. jobless side-by-side cards, age-group breakdown, births/deaths, life expectancy, and hardship deaths.
  - **Events (bad news):** population drops 5%/10% from peak, famine, and `hardship_deaths` crossing 0.1%, 1%, 5%, 10%, 20% of 2026 population.

## Invariants
- **Calibration:** 2026 `going_without` matches `undernourished` within 1 percentage point per region; 2026 births and deaths match data within 5%.
- **Analytical accuracy:** log-normal hardship and purchase formulas match a 100,000-household Monte Carlo sample within 1%.
- **Jobs and policy matter:** when unemployment exceeds 10%, jobless households go without more than employed ones; raising `unemployment_benefit` lowers hardship; more health care lowers death rates; hardship raises deaths and famine cuts births.
- **Conservation:** people change only through births, deaths, and retraining; cohorts sum to pop totals; `hardship_deaths_total` equals the running sum of weekly `deaths_from_hardship`; money is conserved.
- **Demographics without hardship:** with hardship and health-care effects off, Africa grows ~60–85% by 2050, Europe and East Asia shrink, and life expectancy stays within a year of data.
