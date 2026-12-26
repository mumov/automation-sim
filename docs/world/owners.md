# Owners' decisions

The owners (capitalists) of each region run its buildings, agents and robots. Every decision uses last week's prices and moves only **partway** each week. Each production line and investment option has a **normal margin or return**, measured at the end of the [settle-in period](calibration.md), and decisions react to the **difference from normal** ([decision 4](../design/decisions.md)). The speeds are in `data/params.yaml`.

## Utilization
```
target utilization = 0.95 + 3 · (margin − normal margin)
```

The margin is taken at the list price. If a line loses money once unsold output is counted, that loss is used instead, so it cuts back ([decision 105](../design/decisions.md)).

Utilization moves 10% of the way to its target each week.

## Factory output mix
```
target mix ∝ normal mix · exp((margin − normal margin) / 0.05  +  60 · (1 − producers' fill))
```
The mix moves 3% of the way each week.

The second term (`production.shortage_weight`) pulls factories towards outputs that **other producers are short of**, such as the `machines` good most industries need. Without it, a rise in consumer demand made factories switch from machines to consumer goods, and output fell everywhere before the price of machines could correct it ([decision 18](../design/decisions.md)). The score is capped at ±5.

## Agents
Owners add agents (up to 2% more a week) while their agents earn more **after the work region's automation tax** than they cost and there is knowledge work nobody does that agents could ([feature government](../features/government.md)). Each region's owners grow their fleet by their own after-tax margin. That work is counted at the **planned** output, before a labor shortage cuts it, so a shortage of agents leads to more agents ([decision 24](../design/decisions.md)). The after-tax value robots could earn, which drives investment in robots, is counted the same way. Growth slows as the agent count nears that amount. Idle agents are kept as a paid reserve and trimmed by at most 1% a week (`agents.idle_trim_max`); only robots in service pay running costs ([feature worker-pops](../features/worker-pops.md)). Agent growth is smoothed, because without smoothing it flipped every week ([decision 6](../design/decisions.md)).

## Budgets
- **Workers** spend `(1 − savings rate) × smoothed income + 2% of savings` a week. Savings rates: knowledge workers and researchers 8%, service workers 5%, manual workers and artisans 4%.
- **Owners' spending satiates** ([feature owner-spending](../features/owner-spending.md)): it starts at their 2026 level and grows with their real income per owner to the power **0.7** (`owner_luxury_eta`), never above their income. Ten times richer owners spend about five times more; the rest is saved. In US data, consumption rises with about the 0.7 power of lifetime income (Straub 2019).
- **Owners invest** 65% of their smoothed net income plus the investment share of a 2% weekly draw on their cash. **Cash never funds their consumption**; money they neither spend nor invest stays as idle cash, so a lack of demand shows up as a growing cash pile (`owner_cash`, `owner_cash_to_gdp`).
- **Philanthropy:** owners give 10% (`owner_giving_share`) of what they would add to their cash each week (`owner_surplus`). It is paid like basic income to working-age people in their own region (`philanthropy`).
- **Scenarios** chosen when a game starts change these assumptions: *Owners hoard* (η 0, no giving), *Owners never tire of luxury* (η 1), *Benevolent owners* (give all of the surplus).

## Investment
- **R&D:** 6% of investment in 2026 and at least that afterwards; more when the region's knowledge-work, manual-work and goods-input bills grow faster than investment (at most 30%). It is split over the technology tracks by those bills (see [Technology](technology.md#who-pays-for-research)). R&D buys 70% knowledge work and 30% compute.
- **Maintenance** of operational buildings comes next ([feature buildings](../features/buildings.md)).
- The rest is spent on **gaps to target stocks** ([feature owner-investment](../features/owner-investment.md)):
    - **Target per building type:** the capacity its demand needs, as full as in 2026, plus six months of the demand's growth. Demand is the larger of two signals: unmet demand (demand ÷ supply of what it makes) and demand held back by high prices (the utilization owners would choose at today's margin, without the 100% ceiling, at most twice today's capacity).
    - **Target for robots:** the robots that could be deployed profitably on automatable physical work at planned output. A robot's return counts the rent of its storage space, and owners buy only robots that fit in the free storage ([feature stockpiling](../features/stockpiling.md)).
    - **Target for warehouses:** enough for commercial storage, the robot fleet included, to be 75% full ([Buildings](buildings.md#storage-and-warehouses)). Warehouses are funded first, right after maintenance, outside the ranking.
    - Owners want to close **4% of each gap a week** (and replace retiring robots).
    - **Best return first:** options are ranked by smoothed return and funded in that order until the money runs out. The full expansion plan qualifies at or above its normal (2026) return. The eligible share falls linearly to zero 10 percentage points below normal.
    - **Steering takes weeks:** each option's share of the money moves 20% of the way toward its best-first share each week, so owners need about 10 weeks to turn to a new direction.
    - **Money no gap needs stays as cash**, which owners draw on later (2% a week).
- Building money buys **construction points**, robot money buys **robot bodies**.
- Before 2026 (the settle-in) investment is still split in proportion to existing capital, tilted by returns, so the start is calm.

The **Investment** tab of the dashboard shows each week's funding ladder, target against stock over time, where the investment money went, and (for the world) the share of each gap funded.

!!! note "Not modelled yet"
    Owners investing in another region ([open question 2](../design/open-questions.md)).
