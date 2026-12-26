# Owner investment

**Status:** live
**Date:** 2026-12-11

## Why
Owners decide what to build with their investment money. They used to split it across building types and robots in proportion to the capital they already had, with a return-based boost capped at e⁴ ([decision 5](../design/decisions.md)). Once several options earned well above normal, all of them hit the cap and the split fell back to "keep the current mix". Robots, at about 2% of capital and earning 300%+ a year, then got 2–3% of investment through the 2040s, although North America could have bought 2.5 billion robots a year. Robot capital was also valued at a body cost that falls with technology, which shrank its weight further. Automation was held back by a bookkeeping rule rather than by incentives or capacity.

Owners now invest the way firms plan capacity. Each option has a **target stock**: what demand needs, or for robots, how many robots could be put to profitable work. Owners close part of each gap every week and fund the best-paying gaps first. Money they can't usefully place stays as cash, so a lack of opportunities shows up as idle money and weaker demand instead of buildings nobody needs.

## How it works

### Model
Tick phase: the investment plan in the owners' budget step (`World._invest_plan`), from 2026. Each week, for each region:

1. **Budget (unchanged).** Owners' investment money is `owner_investment` (65%) of their smoothed net income, capped by what remains after planned consumption. Cash above the liquidity buffer can backstop maintenance; the pre-game settle-in retains its cash-draw calibration rule. All orders also obey the shared actual-income/cash constraint in [owner spending](owner-spending.md). **R&D** is taken first (feature research) and **maintenance** of operational buildings second (feature buildings). What remains is the money for new capital, `M`.

2. **Options.** Every building type, plus robots.

3. **Target stock per building type.** Owners plan for the demand their buildings face, not the capital they already have. At the end of each week (`World._track_demand`) each production line's **need**, in capacity units, is the larger of two signals:
   - **Unmet demand:** the line's output × demand ÷ supply of its good. That is the region's own market for regional goods, and the world market for global goods (so each region gets a share in proportion to its output). The ratio counts at most `demand_ratio_max`.
   - **Demand held back by high prices:** where capacity is short, the price rises until demand fits, so demand ÷ supply stays at 1 even though the line earns far above normal. Owners then want the utilization their supply curve asks for at today's margin, `calibration_utilization + supply_slope · (margin − normal margin)`, without the 100% ceiling, up to `expand_max` (the same curve that sets utilization, feature buildings).

   The need is divided by the line's productivity and smoothed (`demand_smoothing`), together with its weekly growth trend (`trend_smoothing`, at most ±`trend_max` a week). Then:
   ```
   target[b] = Σ_lines of b  need_s · (1 + trend_s · planning_horizon)  /  (normal_use[b] · unit capacity[b])
   ```
   `normal_use[b]` is each building type's need ÷ capacity in the first week of 2026. "Full" means *as full as in 2026*, in the same way margins and returns are measured against normal ([decision 4](../design/decisions.md)). A factory adds up the needs of its lines.

4. **Target robots.** The robots that could be deployed profitably on automatable physical work at planned output (the labor step's deployable robots: work where a robot earns more than its running cost).

   **Target warehouses** ([feature stockpiling](stockpiling.md)). Warehouses make nothing, so their target is the storage owners' stocks need, the whole robot fleet included: enough warehouses for commercial storage to be `warehouse_target_fill` (75%) full, after the on-site storage of other buildings. They are funded first, right after maintenance, outside the ranking and without a hurdle: storage is built as the stocks need it, not as an investment decision.

5. **Gaps and wanted spending.**
   ```
   gap[o]   = max(target[o] − stock[o], 0)        buildings: operational + under construction; robots: robot count
   want[b]  = gap_close_per_week · gap[b] · construction points per building · price
   want[R]  = min(retire_rate · robots + gap_close_per_week · gap[R], free storage room in robots + retire_rate · robots) · body cost · price
   ```
   The CP bought for a building type repair its derelicts first, as before (feature buildings).

6. **Hurdle.** The default band is 10 percentage points of annual return. Five points below normal, half the planned expansion remains eligible for funding. Ten points below normal, none does. Wanted spending is scaled by `clip((roi_s − roi0) / hurdle_band + 1, 0, 1)`: full at or above the option's normal return, fading to zero `hurdle_band` below it, so there is no knife-edge. `roi_s` is the smoothed return already computed, and `roi0` the return at calibration (robots: the capital-weighted average building return). Robots' return is what the **next robot bought** earns after the automation tax at the best work that still has room, minus running cost and **rent** for its storage space, per body bought; with no room left the next robot would sit idle and earns nothing (it also pays no running cost). Rent = `storage_per_robot` × warehouse cost per unit of space × (warehouse depreciation + the warehouses' normal return a week), so robots are bought where they pay for their housing too ([feature stockpiling](stockpiling.md)).

7. **Funding: best return first.** Options are sorted by smoothed return, highest first. Each is funded up to its wanted spending until `M` runs out; the last one is funded in part. This is the **best-first plan**.

7a. **Steering takes weeks.** Owners can't redirect all their investment at once: projects are under way, contracts signed. Each option's share of `M` moves `shift_per_week` (20%) of the way from last week's share toward its share in the best-first plan, so a new direction is about 90% reached after 10 weeks. Each option then gets its share of `M`, at most what it wants; money left over (an option wanting less than its share) goes down the best-first order to options that still want more.

8. **Leftover stays as cash.** Money not spent stays in the owners' cash. The existing cash draw (2% a week, split between consumption and investment) brings it back gradually. Investment no longer has to be spent just because it was budgeted (this addresses [open question 10](../design/open-questions.md)).

9. **Settle-in.** Before 2026 the old rule runs: investment in proportion to each option's capital, tilted by `exp((roi − roi0) / roi_sigma)` capped at ±`max_tilt`, with robots only replaced. This keeps the calibrated start calm. Demand tracking runs during the settle-in, so 2026 starts with smoothed values.

Investment stays in the owners' own region. The [approved international investment specification](international-investment.md) describes the proposed extension.

### Data / parameters
`data/params.yaml` under `investment`:
- `gap_close_per_week`, `planning_horizon`
- `demand_smoothing`, `trend_smoothing`, `trend_max`, `demand_ratio_max`, `expand_max`
- `hurdle_band`, `roi_smoothing`, `shift_per_week`
- settle-in only: `roi_sigma`, `max_tilt`

`seed_capital` is retired.

### Indicators / API / dashboard
- `target.<building>` and `target.robots`: the target stock, next to `buildings.<b>` and `robots`.
- `invest_use.rd`, `.maintenance`, `.buildings`, `.robots`, `.unspent`: where the investment money went (bn credits / week).
- `GET /api/state/investment[?region=]`. For a region: every option in funding order with its return, hurdle, target, stock, gap, wanted and funded spending, plus the money after R&D, maintenance, the budget for new capital and the unspent money. For the world: each region's funded share per option.
- **Investment** tab:
  - **Funding ladder** (region): each option's wanted spending as a bar placed after the options above it, solid where funded and hatched where not, against a line for the budget.
  - **Heatmap** (world): share of each gap funded, region × option.
  - **Target vs. stock**: small charts per option over time.
  - **Investment money by use**: stacked shares over time.

  Hover shows the numbers.


## Invariants
- **Money:** `money_check` stays exact. Funded spending ≤ `M`, and funded + unspent = `M`; unspent ≥ 0 stays with the owners (`tests/test_investment.py`).
- **Best return first:** when `M` is short, the best-first plan funds an option only after every option with a higher smoothed return got all it wanted.
- **Steering:** each option's share of `M` moves exactly `shift_per_week` of the way toward its best-first share each week.
- **Hurdle:** an option earning less than `roi0 − hurdle_band` gets nothing beyond maintenance.
- **Robots follow the work:** with a positive robot gap, the highest return and no earlier spending to steer away from, robots receive `min(M, want)`, however little robot capital exists.
- **Nothing to do, nothing bought:** with every target met, only maintenance and robot replacement are bought and the rest is reported as unspent.
- **Rounding is not neglect:** a maintenance shortfall below one part in 10⁹ of what was needed causes no wear.

## Open questions
- **Deflation.** With the faster buildout, consumer prices fall to about 0.3 of 2026 by 2050: real output grows faster than money. This is intended; the fiscal test that kept consumer prices between 0.5 and 2 was removed.
- **Regional slumps.** In the baseline South Asia's owners make losses for a few months in late 2038 and invest nothing, which breaks the "research stays at its 2026 share" floor. To be checked: whether rich regions' expansion of world-market goods takes South Asia's market faster than prices can adjust.
- **Order flips.** Without steering, two options with nearly equal returns swapped places week to week and the lower one got nothing (East Asia's robots and factories, 2038, which fed South Asia's slump). Steering (7a) spreads such flips over weeks.
- **Houses and other low-return types.** Some types' normal return is about zero or negative (houses, ~−0.5%). The hurdle then lets them be built at a small loss, as in 2026.
- **Acquisitions.** How should owners buy existing assets abroad? The [approved specification](international-investment.md) covers new investment only.
