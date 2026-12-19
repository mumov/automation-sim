# Owner spending, saving and giving

**Status:** live
**Date:** 2026-12-12

## Why
Owners consumed a fixed 30% of their income however rich they got, and 2% of their cash pile was drawn every week, about a third of it into consumption. All owner money therefore came back as spending sooner or later. With profits growing 11× in North America by 2044, owners' consumption grew with them and hid the demand problem of a laissez-faire automated economy: workers' spending collapsed while owners' spending kept production running.

Real households spend more as they get richer, but more slowly than their income grows (consumption rises with about the 0.7 power of lifetime income in US data, Straub 2019). Owners now satiate the same way. What they don't spend or invest stays as idle cash, except a share they give away, so a shortfall of demand shows up as money piling up rather than being hidden.

## How it works

### Model
Tick phase: the budgets step of the week (`World.step`), from the settle-in on. Each week, per region:

1. **Owners' spending satiates.** Their consumption budget is
   ```
   C = c0 · (y / y0) ^ η · cpi · owners,   at most their smoothed net income
   ```
   `y` is owners' smoothed net income per owner in real terms (deflated by the region's luxury-tier price index, `_owner_cpi`, so ordinary-goods deflation doesn't distort luxury purchasing power); `y0` is its 2026 value (set at calibration). `c0 = owner_consumption / (owner_consumption + owner_investment) · y0` is their 2026 spending per owner: the old steady state (30% of income plus the consumption share of the cash draw), so the 2026 start is unchanged. `η = owner_luxury_eta` (0.7). It applies to their whole consumption; their needs are a small part of it, and spending is shared over needs, comfort and luxury as for everyone (feature [consumer-goods](consumer-goods.md)).
2. **Income sets plans; spare cash backs profitable projects; available funds limit execution.** Normal investment and R&D are budgeted from income only: the smaller of `owner_investment / (owner_consumption + owner_investment)` of smoothed net income and the income remaining after planned consumption. Idle cash does not increase planned consumption or R&D. Cash above the owner liquidity buffer tops up planned maintenance, and up to `owner_invest_draw` (0.02/week) of the remaining spare cash is offered to `_invest_plan` for profitable projects that clear their ROI hurdle (unused money stays as cash). Commercial restocking and unexpected operating/income shortfalls also use available cash.
   **Shared funding constraint (after settle-in):** consumption, construction, robots, research and commercial restocking together may not exceed opening owner cash plus actual net operating income. Unaffordable consumption, research, restocking and capital budgets are reduced by a common factor; capital is replanned with maintenance first and markets clear again before any payment or delivery is committed. Consumption and pantry demand are recomputed from the reduced budget. If operating losses alone exceed cash, production is curtailed and a share of agents and robots is temporarily switched off (including idle-agent upkeep), with markets cleared again. This is a cash constraint, not borrowing or bankruptcy. Trial reductions are capped at 64 clearing passes. The final passes suspend still-unfunded orders or operations in affected regions and allow the resulting income changes to propagate; failure to find a solvent settlement raises an error rather than committing an overdraft. The liquidity buffer is a planning/lending buffer, not a guarantee against operating losses.
3. **Surplus, wealth giving, and distribution.** `surplus = max(net income − consumption − investment, research and restocking spent, 0)`: what owners would add to their cash this week. They give `owner_giving_share` (0.10) of it away, plus an optional annual share `owner_wealth_giving / 52` of spare cash above `owner_buffer_weeks` (0 in the default; 10%/year for `philanthropists`). Gifts are deducted before checking credit available to the treasury. Money that reaches owners' cash in other ways (bond repayments and interest) is not surplus.
4. **Gifts are paid like basic income, with optional global sharing:** `(1 − owner_giving_global_share)` of each region's gifts goes to working-age people in the owners' home region, and `owner_giving_global_share` of total world gifts is distributed globally by working-age population (default `0.0` = home region only; `0.5` for `philanthropists` = global giving with home-region preference). Within each pop, gifts are split over households with and without a job as `basic_income` pays. They are private money: no tax, not in the government budget.
5. **Calibration.** In 2026 owners spend what they earn by construction, so the surplus and giving start near zero. Today's charity is already in the 2026 data as services and health care demand.

### Data / parameters
- `data/params.yaml` `households`: `owner_luxury_eta: 0.7`, `owner_invest_draw: 0.02`, `owner_giving_share: 0.10`, `owner_wealth_giving: 0.0`, `owner_giving_global_share: 0.0`; `owner_consumption` now only sets owners' 2026 spending; `owner_balance_draw` sets 2026 opening cash and settle-in draw.
- **Start-of-game scenarios** (`scenarios` in `data/params.yaml`): named overrides of params, chosen when a game starts (`sim.run --scenario`, `POST /api/new {seed, scenario}`, the *Owners* choice in the dashboard's New game menu) and fixed for the game: `empire_builders` (η 0, giving 0, spare cash invested), `philanthropists` (100% surplus + 10%/yr spare cash, 50% home / 50% global), `insatiable_owners` (η 1). They are not levers: they are assumptions about behaviour. `Config(scenario=...)` applies them.

### Indicators / API / dashboard
- `owner_spending`, `owner_surplus`, `philanthropy` (bn/week), `owner_cash` (bn) and `owner_cash_to_gdp` (weeks of GDP, the headline measure of the demand gap).
- Pops view: workers' income lists *Philanthropy (owners' gifts)* next to basic income.
- `clock_info` reports the game's `scenario`; the map view lists the scenarios for the New game menu.

## Invariants
- At the 2026 start (`y = y0`) owners spend what they spent before this feature.
- Owners' planned consumption never exceeds their smoothed net income; accumulated cash does not raise that budget. Actual purchases also obey the shared funding constraint.
- After settle-in, owner cash stays nonnegative within floating-point tolerance; cash metrics show the actual ledger without hiding overdrafts.
- Philanthropy equals `owner_giving_share × surplus` (+ `owner_wealth_giving / 52 × spare_cash` when enabled) every week; money is conserved (`tests/test_owner_spending.py`).
- Scenarios only override their params; an unknown scenario is refused.

## Open questions
- **Where gifts go:** basic income for now; later free services (hospitals, schools), other regions, or foundations that hold wealth.
- **What owners' cash does long term:** the planned household-wealth feature gives savings somewhere to go (shares, homes), which may replace idle cash.
- **A small base of giving in 2026** if early-game philanthropy should be visible.
