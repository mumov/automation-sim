# International investment and ownership

**Status:** approved

**Date:** 2026-12-26

## Why

Can a region industrialize with foreign capital and still lose resident
income when its factories automate? The [regional economy vision](../vision/regional-economy.md)
requires us to distinguish production from ownership. Today the
[owner investment plan](owner-investment.md) spends only at home.
The approved design extends it to new capacity worldwide.

## How it works

### Scope and ownership

Seven investor groups independently decide where to spend their budgets.
They compete to fund the same opportunities. A building uses its host
region's technology, labor market, power and construction services.
Equivalent shares of the same building type in the same place earn the
same operating return. Owners do not run competing production lines yet.

The agreed scope is greenfield investment. There is no sale of existing
assets. Oversubscribed projects divide available capacity in proportion to
requested spending, with no domestic priority. The accounting
and calibration rules below remain proposals for review.

Track claims in building equivalents by investor, host and building type.
Give each investor a distinct identifier, a home region and a beneficiary
pop. Initially each region has one investor. Use residence for home bias
and personal income tax. Use asset location for corporate profit tax. Use investor identity for budgets, claims and settlement so
future investors sharing a region can pursue different interests.
The host's [building counts](buildings.md) remain authoritative. Track
claims separately for operating buildings, unfinished construction and
derelicts. A share in an unfinished project earns nothing.

All productive capital is eligible for foreign ownership, including
housing, installed robots and warehouses. Future policies may restrict
eligibility. Track a robot's owner separately from its installation region.
Its work, storage and wear stay local. The buyer of an imported body
owns the robot independently of whoever owns the factory using it.
Keep one shared host limit on fleet expansion based on available space.
Investors cannot each reserve the same storage. AI fleets retain their
existing owner region and international placement rules.

### Shared warehouse funding

Keep the [storage rule](stockpiling.md) and [priority decision](../design/decisions.md)
for each host. Compute one target from actual commercial use, including
installed robots, subtract on-site storage and count construction already
under way. Fund the weekly warehouse order after maintenance and before
ranked expansion. A warehouse has no direct sales. The storage allowance
in robot ROI estimates a cost and transfers no rent.

Apportion the host's priority order among investors by the
storage their fleets and inventories occupy there. Credit delivered
construction to the contributors. Apply ordinary maintenance to their
warehouse claims. Retain one shared storage pool. Record any unfunded
share explicitly. This permits foreign funding without requiring a
warehouse rental market or charging local owners for all foreign fleets.

### Opening ownership

Use the [industry ownership shares](../assets/industry-ownership-2026.csv) derived
from the [OECD Analytical AMNE bilateral output matrix](https://www.oecd.org/en/data/datasets/global-value-chain-data-across-trade-multinationals-and-services.html).
The 2023 observations describe gross output by location and controlling
parent. They approximate ownership of productive capacity and omit much
minority ownership. They do not measure asset values in 2026.

1. Use the [regional mapping and economy-wide comparison](../assets/ownership-proxy-2026.csv).
   Within each host and building type, sum output over the listed ISIC
   industries and countries by parent region before dividing by total
   mapped output. A German parent operating in France counts as European
   ownership in Europe. Exclude unmapped hosts and parents. The industry
   file gives fractions, while the economy-wide comparison gives percentages.
2. Normalize each row after rounding. Keep the mapping and overrides
   configurable. Flag empty or invalid rows for review. Electronics
   approximates chip fabs, IT services approximate data centres and real
   estate activities provisionally approximate housing. Review thin sectors
   and housing before release. A large foreign share in a small industry
   creates no additional capacity.
3. For installed robots, weight the host industries' ownership shares by
   robots employed in each industry. For warehouses, weight investors
   by local fleet and inventory storage use after assigning robot ownership.
   If no usage is observed, provisionally use the host's economy-wide
   shares and flag the fallback. Preserve existing agent owner counts.
4. Assign claims to the calibrated physical stock without a purchase,
   cash transfer or change in capacity. Include distributed earnings in
   settle-in income and opening budgets. Check the resulting ownership
   against the target at the first playable week. Keep an all-domestic
   fixture for comparison.

### Weekly investment decisions

1. **Find the gap once.** Each host computes demand, target capacity,
   construction already in progress, local build cost and smoothed
   annual return once per type. Use the existing demand signal for each
   good. A world shortage cannot create seven copies of a host's project.
2. **Reserve funds.** Each investor follows the [owner budget](owner-spending.md)
   for consumption, research, maintenance and liquidity. Reserve [viable maintenance](#maintenance-and-disrepair)
   before discretionary expansion. The host’s priority
   storage order remains outside the international ranking.
3. **Rank current opportunities.** Use the live planner's smoothed estimate
   of annual ROI from recent operating margins, sales, productivity and
   construction prices. Rank projects on the expected annual return
   once operational, after host corporate tax, host friction and any
   foreign home bias. Construction still requires delivered construction
   points. Unfinished assets earn nothing. Discounting for the wait until
   production starts belongs to the [forecasting feature](../design/open-questions.md).
   The 2026 return and the live 10-point hurdle band play no part in
   scoring or limiting expansion. Keep the demand-based weekly project
   limit. A return estimate alone cannot justify unlimited construction.
4. **Allocate greedily in simultaneous rounds.** Each investor offers
   its entire remaining budget to its best remaining opportunity. For
   equal scores, split the offer in proportion to remaining project costs.
   Each project accepts at most its remaining cost, prorating by the
   amounts offered before capping. Only accepted amounts consume budgets.
   Repeat with unspent balances and remaining gaps. Stop when no investor
   has both money and an eligible opportunity. Keep the balance as cash.
   Smooth the return estimate only. Carry forward work already paid for,
   without reserving new spending for last week's favorites.
5. **Clear purchases in the host.** Sum funded orders in local construction
   units. Apply the host's actual fill proportionally to contributors.
   Recompute joint allocations on cash-constrained funding retries.
   Only the final accepted pass moves money or changes ownership.
6. **Commission capacity.** Credit delivered construction to contributors
   at the host price. When a whole building opens, move claims from
   progress to operating stock in the contributors' proportions. Start
   paying them from the next production cycle. Dereliction moves only the affected
   owner’s claims, repair restores them and demolition cancels them. Repair cannot buy someone else's property.

For investor `i`, host `h` and type `b`, returns are decimal annual rates.

```
after_tax_roi = roi_s[h,b] - corporate_profit_tax[h] * max(roi_s[h,b], 0)
score = after_tax_roi - friction[h] - home_bias * (i != h)
```

Invest only when the adjusted annual return is finite and strictly exceeds
the annual return the investor can earn by holding cash. At a tie, keep
cash. Idle cash currently earns zero. If monetary policy later changes
the rate paid on cash, use that rate for the same period and investor. Both deductions affect decisions
only. With zero corporate tax, a 14% project with 3 points of local friction scores 11% locally
and 9% abroad. Either investor can finance the entire available project.

An investor with 100 and successive gaps of 40, 90 and 50 at adjusted
returns of 12%, 5% and 2% commits 40, 60 and zero. With 150 it commits
40, 90 and 20. Additional money reaches lower-ranked projects without
changing the available capacity.

### Maintenance and disrepair

Owners prioritize upkeep of economically viable capacity before new
investment. Use smoothed recent operating earnings to tolerate temporary
losses. Sustained losses lead to gradual withdrawal of maintenance. An
owner may still operate a deteriorating asset while it covers variable
costs. Reassess weekly so upkeep can resume if earnings recover.

Proposed first implementation for review:

1. For each host and building type, estimate weekly earnings before
   maintenance per operating building from settled sales less delivered
   inputs and labor. Include unsold output and low demand in the result.
   Use the same estimate for equivalent assets. Exclude capacity idled
   solely by owner funding limits from the denominator. With no observable
   capacity, retain the last estimate and flag it as stale.
2. Smooth that estimate with the existing return smoothing weight. Compare
   it with the local cost of full weekly upkeep per building. Start at
   full upkeep. Each week move the planned share a fraction of the way
   toward full upkeep when earnings cover it, or toward zero otherwise.
   This adjustment speed needs calibration. Keep the existing separate
   storage rule for warehouses, which have no direct sales.
3. Apply the planned share to each investor's own maintenance need,
   including idle operational claims. Limit orders by that investor's
   funds. Record planned withdrawal, cash shortfall and undelivered
   construction separately. Only delivered upkeep prevents wear.
4. Track wear by owner. Missed upkeep moves only that owner's capacity
   toward dereliction. Keep repair orders separate from expansion so
   new construction cannot automatically reverse a deliberate withdrawal.
   Reconsider repairs when the asset is viable again. Charge upkeep once
   and never debit an owner for work left undone.

Comparing the lifetime value of upkeep with new investment belongs to
[future forecasting work](../design/open-questions.md). The current
26-week demand projection continues to inform capacity gaps.

### Earnings, losses and geography

Each investor covers operating losses from worldwide earnings and cash.
If spending cuts cannot restore solvency, curtail only that investor's
participation in loss-making production. Re-clear markets before settling.
Idle capacity remains owned. It cannot earn a share of someone else's output.

For each host production line, weight each investor's opening capacity
by the fraction it finances for operation. Sum these contributions to
determine available capacity. Apply shared utilization and input limits
once. Divide realized sales, variable input costs and labor costs in
proportion to contributions. If nobody operates, there is no variable
result to distribute. Settle delivered maintenance separately with its owner.
No investor covers another's unpaid bills. Prices and demand can still
change for everyone when aggregate output falls.

Keep stock sales, logistics, agent and robot earnings in their existing
accounts. Reconcile all distributions to aggregate operating income.

### Corporate profit and personal income taxes

The host government collects corporate tax where production takes place.
The remaining earnings accrue to the owners. Their home governments
apply the existing personal capital income tax to positive net owner
income, including those after-tax earnings. Apply both stages to domestic
and foreign owners alike. If both governments are the same, record both
receipts separately. Distributions add no second output or goods trade.
Production and construction count toward host GDP.

The proposed regional lever `corporate_profit_tax` defaults to zero
under laissez-faire. Keep it independent of automatic personal income
tax adjustment. Include receipts in the host budget and show them
separately from automation tax. Expose pre-tax and after-tax ROI in
the investment view. Apply the current host rate before geographic
preferences when ranking projects. The formula above estimates the
tax on a profitable standalone project. Actual settlement uses realized
profits. Neither friction nor home bias is a deductible expense.

Pool building, AI agent and robot profits and losses for each investor in
each host region each week. Deduct delivered maintenance once when
calculating taxable profit. The expense is already paid through the
construction account, so the deduction creates no second payment.
New investment receives no immediate deduction. Tax only positive
balances. Losses cannot offset another investor's income or profits
in another region. No refunds or loss carryforwards.

For agents and robots the host is the region buying the work. Retain
gross machine earnings by investor and work region until settlement.
Deduct that region's automation tax and attributable running costs before
pooling the machine result with local building earnings. Apply the
corporate rate once to the positive combined balance. The employer's
labor bill already includes machine pay. These deductions do not trigger
a second cash payment.

Proposed cost allocation for review: assign actual agent compute and
energy bills by the fraction of the investor's running fleet deployed in
each work region. Assign the unplaced reserve's share to the investor's
home region, including when the entire fleet is idle. Robot running costs
stay where robots operate. Reconcile assigned costs to actual bills once
per investor. Settle all taxes only on the final funding pass.

Residence stays fixed. A later migration feature could let owners
compare personal taxes across places to live independently of where
they build. Moving residence would leave the factory's tax jurisdiction
unchanged.

### Shared parameters and development

Use `economic_friction.regional` and `economic_friction.home_bias` in
`data/params.yaml` for both employment and investment. One regional rate applies
to all investors. Only the foreign comparison adds home bias.

Investment, [remote labor](remote-labor.md) and [agents](worker-pops.md)
share one decreasing curve from absolute annual real GDP per capita to
target friction. Regions at the same level receive the same target,
regardless of their starting income or the world leader's performance.
Keep home bias constant. This is a temporary proxy for business conditions
and can overstate institutional gains in automated export economies.

Proposed calibration: annualize the last completed week's regional real
GDP by multiplying by 52 and divide by resident population in matching
units. Use constant prices across regions and years. Verify the regional
measure before calibration. The current `real_gdp` indicator counts final
domestic deliveries and omits net exports. A production-based measure
must credit exports to their producer and exclude imported output.

Fit shared configurable curve points against the starting economies.
Bound the target between zero and 5%. Start from configured regional
rates and close half the remaining gap every two years. Freeze during
settle-in and retain the prior rate for missing data or zero population.
Keep a static mode for comparisons. The curve, bounds and adjustment
speed need testing before release.

### What the player can inspect

#### First release

Keep the existing funding, target and spending views. Add two ways into
the same settled weekly records in the Investment tab and
`/api/state/investment`.

- **Who owns production here?** Show a matrix with host regions as rows
  and investor home regions as columns. Filter by industry or asset type.
  Each cell shows the share and replacement value of installed assets.
  Include idle operational claims. Show unfinished and derelict claims
  separately. An empty host has no ownership percentage. Use replacement
  values to aggregate unlike assets and label which assets are included.
- **Why did capital go there?** Select an investor and host to see ranked
  opportunities by industry. Trace the capacity gap, pre-tax ROI, host
  tax, regional friction, home bias, adjusted ROI and cash alternative.
  Show available budget, amount requested, allocation after competition,
  actual delivery and unspent balance. Distinguish rejected returns,
  exhausted budgets, oversubscription and construction shortages. Show
  priority orders separately so a warehouse never appears to win on ROI.

Preserve a path from a matrix cell to the underlying investor and host
records. A funding order can explain new ownership only after delivery.
An existing holding can pay income in a week with no new investment.

#### Regional history and accounting

Expose the following weekly series through the dashboard, history API
and [run reports](run-report.md). Include a weekly decision snapshot
in the state API and a closing snapshot in reports.

- Domestic investment, inward and outward investment delivered, income
  paid abroad and received from abroad, net investment income and host
  corporate tax from foreign investors.
- Share of local productive capital owned abroad, share of resident
  investors' portfolios located abroad, and foreign ownership of installed
  robots. Report the foreign-owned share of agent work separately because
  agents can change work regions without moving installed capital.
- GDP and GNI per resident, GNI divided by GDP, and real consumption per
  resident. Mark ratios with a zero denominator as unavailable.

Attribute GDP to production in the host. Reconcile domestic final spending
with net exports, inventory changes and cross-border services, using
consistent prices. Attribute construction to its location regardless of
the payer. GNI equals GDP plus primary income received from abroad less
primary income paid abroad. Use investment earnings after host corporate
tax and before personal tax. Count each machine income flow once. Include
cross-border labor compensation when remote work ships. Keep capital
purchases separate from income transfers. Audit downstream uses of GDP,
including fiscal limits and dynamic friction, before switching series.

#### Later visualization work

Defer interactive flow maps, playback of ownership changes, dependency
networks and identification of strategic assets. Retain the regional
history needed to investigate changes from the first release.

## Invariants

Verify with isolated examples before comparing long runs. Operating
examples below assume zero taxes unless rates are given.

- On 100 of taxable profit at 30% host corporate tax and 20% home
  personal tax, with no other income, the host receives 30, the home
  treasury receives 14 and the owner retains 56. For a domestic owner
  the same treasury receives 44.
- For one investor in one host, weekly profits of 100 and 50 and a loss
  of 80 after maintenance yield 21 in tax at 30%. Moving the loss to a
  different host or investor raises the original tax bill to 45.
- An agent earns 100 abroad, pays 10 in automation tax and incurs 30 in
  upkeep. A loss of 20 on the same investor's buildings in that host
  leaves 40 taxable there. At 30% corporate tax the host receives 12
  in corporate tax plus 10 in automation tax.
- A loss generates no corporate refund. A zero corporate rate reproduces
  the personal-only tax base. A positive host rate lowers the score of
  a profitable project without changing its pre-tax ROI.

- With commercial storage usage split 20/50/30, a warehouse order of
  100 costs the investors 20/50/30 at full delivery. At half delivery,
  each pays half and receives claims only for the work delivered.
  A non-user receives no bill or new claim.
- Two investors request 80 and 40 against a gap of 90. They receive 60
  and 30 regardless of iteration order. At half delivery they pay 30
  and 15 and gain claims only on that work.
- With capacity shares of 50/30/20 and the last investor operating only
  half its share, contributions are 50/30/10. At unchanged unit margins,
  a total operating profit of 90 pays 50/30/10. A loss of 90 charges
  the same amounts. Ownership stays 50/30/20.
- A 75/25 split of active capacity earning 100 pays 75 and 25. A loss of 20 charges 15 and 5.
  No operating claims means no distribution. Zero output can still incur costs.
- A brief loss that leaves smoothed earnings above upkeep triggers no
  withdrawal. Sustained shortfalls reduce planned upkeep. Recovery
  restores it gradually. Unfunded maintenance on one owner's share
  cannot degrade a fully maintained co-owner's share.
- Claims reconcile to physical totals through completion, wear, repair and
  demolition. No negative claims, duplicate orders or purchases of old stock.
- Populated ownership rows sum to 100%. Domestic and foreign shares
  reconcile to the same asset totals as the filtered detail view.
- A foreign investor finances 50 of local construction. Host investment
  records 50 and investor outflows record 50. Neither region records
  primary income from the financing itself. A later distribution of 8
  lowers host GNI relative to GDP by 8 and raises investor-region GNI
  by 8, all else equal. World GNI equals world GDP.
- Each cross-border debit has one matching credit. Net worldwide investment
  income transfers sum to zero. Rejected trials change no balances or claims.
- With zero cash interest, a positive adjusted return qualifies and zero
  does not. With cash earning 2%, reject 1% and 2% and accept 3%.
- Holding current gaps, budgets and ROI fixed, changing historical returns
  cannot change allocations. Splitting one investor into identical groups
  with the same combined budget and preferences leaves total funding
  unchanged. With offers of 200 and 100 on a gap of 90, allocate 60 and
  30 even if the first investor submits two identical offers of 100.
- Equal real GDP per person gives equal targets. With a fixed target,
  the gap halves after 104 weeks at the proposed speed. Nominal inflation
  and growth in another region alone cannot change a region's target.

## Open questions

- Check low-return housing and ensure maintenance and depreciation are counted once.
- Review indirect calibration effects in capacity targets, reference
  margins and robot storage rent separately from project ranking.
- Calibrate maintenance adjustment speed. How should owners assess
  repairs when no operating examples remain? How should fractional wear
  reconcile with whole building counts without shifting losses to others?
- Confirm the allocation of idle agent costs. Should stock sales and
  logistics also enter the corporate base?
- What happens when a warehouse contributor cannot pay its share?
- Review the housing and thin-sector proxies and zero-usage fallback before release.
- Compare static and dynamic friction under low growth and rapid automation.
  Can viable projects in poorer hosts attract funds?
- Revisit acquisitions, company-specific research, ownership by other pops
  and political restrictions in separate features.
