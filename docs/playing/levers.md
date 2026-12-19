# Levers

Levers are the player's only controls. They are defined in `data/levers.yaml`; the dashboard's Policy tab, the API and the rules text are all generated from that file. Exact ranges and defaults are on the [generated levers page](../reference/levers.md).

- Each lever has a **global value** and optional **per-region overrides**. An override wins for its region; removing it (value `null` in the API) falls back to the global value.
- Some levers have **keys**, one value per pop: `income_tax` per human pop, `automation_tax` for agents and robots.
- Changes take effect at the **next week** and are written to the action log.

## The levers

### `income_tax`
Tax on the income of each human pop: wages and benefits for workers, **profit** for owners (capitalists). It is the government's main revenue at the start.

### `automation_tax`
Tax on what agents and robots earn, taken **before** the earnings reach their owners. Agents are taxed in the region where they **work** (not where their owner lives), so a region with a lower tax attracts mobile agents and importing regions collect revenue when foreign agents displace local workers. Owners count the tax when deciding where and whether to deploy or build machines ([feature government](../features/government.md)).

### `unemployment_benefit`
A weekly benefit for **unworked time**, as a share of the region's **2026** average wage, adjusted for consumer prices ([feature government](../features/government.md), [feature worker-pops](../features/worker-pops.md)). Jobless workers get all of it; employed workers with too few hours get it for their idle time, so short work never pays less than no work. It keeps its buying power when wages fall or prices move.

When the benefit pays more than a full week's wage after tax, workers quit: each week the share equal to the benefit's lead (10% more → 10% quit), and the jobless take such jobs that much more slowly. The default, 0.25, is a little below what a manual job at the default minimum wage pays after income tax (0.3 × (1 − 15%) ≈ 0.255). Knowledge workers and researchers pay 22% income tax, so on the minimum wage they get 0.234 and slowly quit.

### `minimum_wage`
The lowest wage anyone may be paid, as a share of the region's **2026** average wage, adjusted for consumer prices ([feature government](../features/government.md)). Wages never fall below it. Below the floor, jobless people stay jobless instead of undercutting machines, so automation shows up as **unemployment** rather than as a wage collapse. Set it to 0 to see the other outcome. See [Labor, wages and jobs](../world/labor.md#minimum-wage).

### `basic_income`
A weekly payment to every person in the worker pops, as a share of the region's **2026** average wage (adjusted for consumer prices) times participation (so it is roughly per worker, spread over households). It is paid whether or not people have a job.

### `rd_funding`
Government research spending, as a share of tax revenue. It adds to the owners' own R&D **in its own region**, is split over the [technology](../world/technology.md) tracks like the owners' research, and reaches other regions only through spillover.

### `public_spending`
Public services and health care (60% services, 40% health care), **delivered to everyone per person**, where they count toward people's needs. **1 = each region's 2026 real services and health care per person**, scaled by population ([feature government](../features/government.md)). Because it is set in real terms rather than as a share of revenue, new tax revenue (such as an automation tax) frees up budget for transfers instead of being spent automatically on extra services. See [Government](../world/government.md).

### `retraining_subsidy`
Speeds up retraining: people looking for work moving into another worker pop whose roster pays more (0 = normal speed, 1 = four times as fast; the factor is `1 + retrain_subsidy_boost × lever`, with the boost in `data/params.yaml`). See [retraining](../world/labor.md#rosters-quitting-and-retraining).

## How the budget fits together
Revenue (income tax + automation tax) pays for transfers (benefits and basic income), R&D funding and public services. Public services are set in real units per person and transfers are indexed to consumer prices, so spending and revenue stay independent in the general budget; negative cash is debt. See [Government](../world/government.md).
