# Indicators and events

## Indicators
The game records about 100 **indicators** every week, for each region and for the world. `GET /api/metrics` lists them; `GET /api/history` returns their history. Every indicator, with its description and unit, is on the [indicators reference page](reference/indicators.md), generated from `data/metrics.yaml`.

World values are sums for amounts (people, money) and weighted averages for rates and prices.

**Money amounts are in current prices**, which fall a lot over the game. To compare output over time, use `real_gdp` and `real_consumption`, at 2026 prices.

Indicators that come per worker pop (`<pop>`) or kind of work (`<work>`) follow the list in `data/pops.yaml` ([feature worker-pops](features/worker-pops.md)).

Indicators exist from the start: before the first week is played, the calibrated start is shown as a provisional week 0, which the first played week replaces.

| Group | Indicators | Read it as |
|---|---|---|
| **Machines** | agents, robots, deployed agents and robots, `automated_share`, `machine_share.<work>`, `labor_fill.<work>` | how far automation has got. `automated_share` counts machines per human worker; the *machine shares* count work done, which is the better measure once one machine does many people's work |
| **People and jobs** | `workers.<pop>`, unemployed, `employment_rate.<pop>`, `underemployment.<pop>`, unemployment_rate, human_workforce | how much of its time each pop sells |
| **Output and income** | gdp, real_gdp, real_consumption, gdp_per_capita, `wage.<work>`, `wage_index.<work>`, labor / capital / automation income, wage_share, owner_income_share, gini | who earns what |
| **Living standards** | `income_per_person.<pop>`, `wellbeing.<pop>`, wellbeing, discontent | how people live (see [Needs and wellbeing](world/needs.md)) |
| **Government** | gov_revenue, gov_spending, gov_transfers, gov_balance, gov_debt, debt_to_gdp, public_provision_per_person, public_share_of_needs | whether policy is affordable, and how much people get from public services |
| **Prices and markets** | cpi, inflation, `price.<good>`, `supply.<good>`, `demand.<good>`, `producer_fill.<good>`, `output.factory.<good>` | what things cost, whether markets clear, and which inputs are bottlenecks |
| **Technology and capital** | `tech.<track>` (per region; world = the leader), `capability.agents`, `capability.robots` and `capability.<work>`, agent cost and output, research share, split and bills, `capacity.<building>`, rd_spending | what drives automation |
| **Checks** | money_check | should stay at 0 (see [money is conserved](world/units.md#money-is-conserved)) |

### Charts tab
The dashboard's Charts tab shows: people and machines (with "without work"), hours worked, hours offered but not sold, wages, GDP with real GDP and real consumption, income shares, wellbeing per pop, the share of work done by machines, prices per good (log scale) and inflation (with a zero line).

## Events
Events are defined in `data/events.yaml`. Each fires **once** per threshold and region when its indicator crosses the threshold, and appears in the Events tab and in `GET /api/events`. The thresholds are on the [events reference page](reference/events.md).

- Agents and robots pass 1% … 500% of the human workforce.
- Unemployment passes 10 / 20 / 30 / 50%.
- Wellbeing falls below 0.6 / 0.45 / 0.3.
- Government debt passes 100 / 200 / 400% of a year's GDP.
- Knowledge or manual wages fall to 50 / 25 / 10% of 2026.
