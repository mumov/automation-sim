# Labor and worker pops

**Status:** live
**Date:** 2026-12-24

## Why
Worker pops and the kinds of work they sell are defined in data rather than hardcoded, so adding a new occupation (like `researchers`, or future roles) requires minimal code changes. The default world is laissez-faire: work is bought by the hour like any good, nobody is laid off, and the unemployment benefit pays for all unworked time, so short work never pays less than no work. Pay and hours worked come from [negotiated wages](negotiated-wages.md). Retraining and machines switching on, off, or between placements follow **one gradual switching rule**: the bigger the relative gain, the faster the move, capped per week so pools adjust over roughly a month instead of swinging all at once.

## How it works

### Model
Per region and worker pop (`pw` = work units one person does in a full week; `s` = `switching.sensitivity` = 1; `max_share` = `switching.max_share` = 0.25).

1. **Data-driven worker pops.** `data/pops.yaml` defines an ordered list of worker pops. Each worker pop sells one unique kind of work (`knowledge_workers → knowledge_work`, `manual_workers → manual_work`, `researchers → research_work`). Owners (capitalists) remain a separate non-working pop.
2. **Mental vs. physical work.** Each kind of work is tagged `mental` (local humans, or **agents** from any region) or `physical` (local humans, or **robots** in that region).
3. **One gradual switching rule.** Every weekly move (retraining, machines entering, leaving, or changing placement) moves `min(s × gain, max_share)` of its pool per week (zero when `gain ≤ 0`). At full speed (`max_share = 0.25`), ~68% of a pool moves in 4 weeks and ~90% in 8. The one exception is idle agents entering service, which have no `max_share` limit (step 5).
4. **Hours.** Every pop sells its hours as one, for whatever amount the market takes. Who gets how many hours, at what wage, and what the benefit pays for the rest is in [negotiated wages](negotiated-wages.md).
5. **Machine allocation and gradual switching.** Agents choose the `(region, mental work)` pair with the highest perceived after-tax earnings. Multiply after-tax earnings by `1 − friction[owner] − home_bias × (owner ≠ work region)`. The owner region supplies the service. This discount applies once to placement, switching and growth decisions for all mental work. Actual pay and automation tax use the full going rate. The initial regional rates are provisional and fixed until a development rule is specified. The planned remote human labor market will use the worker's residence as the supplier region and discount the employer's bid ceiling by the same fraction. For now, humans work locally and robots choose among physical works in their own region, best-paid first. Machines move freely between kinds of work they are capable of without retraining:
   - **Placed once a week:** Agents and robots choose their placement once, at the start of the week, against the work this week's plans need, before any shortage of goods or money; every labor pass of the week uses that placement, and output is cut only to what the placed machines and all available humans can do.
   - **Entering, leaving, and moving:** With margin `m = perceived earnings after automation tax / running cost − 1`, while the best work with room has `m > 0`, `min(s × m, max_share)` of idle robots and `min(s × m, 1)` of idle agents enter service (a reserve goes back to work at once, so openings don't pull working agents out of low-paying regions while others sit idle); at work with `m < 0`, `min(s × −m, max_share)` of machines in service leave it; machines left without any work leave service at once. Machines in service work up to the `φ × work` limit; their work goes first and humans share the rest. An agent moves to a better placement with room at `min(s × (better / current − 1), max_share)` per week (movers finding no room return).
6. **Idle machines.**
   - **Agents** are added gradually: owners add up to `agents.growth_max` (2%) a week while there is profitable work nobody does. Agents left without work after placement are **idle**: a reserve owners keep and pay for in full (compute and energy), ready to work again as soon as work returns. If owners cannot pay operating costs from receipts and cash, a share of agents and robots is temporarily switched off and incurs no upkeep that week (the funding constraint in [owner spending](owner-spending.md)). While there are idle agents, the fleet shrinks by at most `agents.idle_trim_max` (1%) a week.
   - **Robots** are bodies, capital bought with `robot_bodies`. Only robots in service pay running costs (compute, energy, machines) and retire at `robots.retire_rate` a week; an idle body is switched off, costs nothing, and wears at `idle_robot_wear` (`0` by default). Every body lives in commercial storage ([stockpiling](stockpiling.md)); robots without room wear at `robots.unhoused_wear`. Idle bodies are capital, not a pop.
   - The 2026 calibration assumes every machine works; the first weeks settle the difference.
7. **Per-work capability.** Machine tech level `T` sets a general logistic curve; each kind of work scales its midpoint by `difficulty`:
   ```
   φ[work] = φ_max / (1 + exp(−k · (ln T − ln(phi_half · difficulty[work]))))
   ```
   A machine pop can have its own ceiling instead of `φ_max` (`phi_max_by_pop` in `data/tech.yaml`, feature [human-only-work](human-only-work.md)); 0 makes the work human-only.
   Output per machine (`q`), compute, and energy remain per machine. Where agents from multiple owners work on the same kind of work in a region, the most capable sets `φ`.
8. **Wages.** Humans are paid the wage they negotiate. Machines earn the going rate, which follows it ([negotiated wages](negotiated-wages.md)).
9. **Retraining by income gap.** An hour offered pays `income = sold share × full-week wage after tax + unsold share × benefit`. People with unsold hours, counted full-time (`looking[a]`), move from pop `a` to pop `b` at:
   ```
   movers = looking[a] × min(s × gap, max_share) × retrain_in[b] × (1 + retrain_subsidy_boost × retraining_subsidy)
   ```
   split proportionally across destinations, with `gap = max(income[b] / income[a] / r − 1, 0)` and `r = max(premium[b] / premium[a], 1)` where each pop's 2026 full-week after-tax wage is its `premium` (standing in for training costs when moving up the pay ladder; moving down needs only a real gain). Movers join `b` with their savings, age mix, and pantries.
10. **Living standard and labor shortage threshold.** Regional living standard scales from one named pop's 2026 output per worker (`living_standard_pop: manual_workers`, ÷ 850). A labor fill counts as short only below `1 − 1e-9` to avoid floating-point rounding knife-edges locking goods shortages in as labor shortages.

### Data / parameters
- `data/pops.yaml`: `workers` map (`work`, `kind`, `share`, `output_per_worker`, `difficulty`, `retrain_in`) and `living_standard_pop`. Every worker pop must have matching entries in `households.savings`, `income_tax`, and `needs.class_multiplier` (missing entries fail at load).
- `data/goods.yaml`: every `work` named in `workers` is a labor good.
- `data/params.yaml`: `wages.price_link`, `switching.sensitivity`, `switching.max_share`, `labor.retrain_subsidy_boost`, `investment.rd_work_share`.
- `data/tech.yaml`: `agents.growth_max`, `agents.idle_trim_max`, `robots.retire_rate`, `robots.storage_per_robot`, `robots.unhoused_wear`.

### Indicators / API / dashboard
- Generic dotted indicators generated over `workers`: `workers.<pop>`, `employment_rate.<pop>`, `underemployment.<pop>` (share of offered hours unsold), `retrains.<pop>`, `wage.<work>`, `wage_index.<work>`, `labor_fill.<work>`, `machine_share.<work>`, `capability.<work>` (plus general `capability.agents`, `capability.robots`), and `research_bill.mental` / `research_bill.physical`.
- `unemployment_rate`: hours not worked ÷ all hours of the worker pops. The wage and hours indicators are in [negotiated wages](negotiated-wages.md).
- Region and map APIs expose worker pops and labor entries generically so the dashboard, charts, and run report build from the list.
- **Machine pops by role.** The Pops tab and `/api/state/pops` show machines as one pop per worker pop they stand in for, named by kind: `agentic_<pop>` for mental work (*Agentic knowledge workers*, *Agentic researchers*) and `robotic_<pop>` for physical work (*Robotic manual workers*), counted where their owners live, with their earnings and automation tax for that work. Roles are a view of the week's placement, not separate stocks (machines still switch work freely, step 5).
  - An agent role pop holds the agents doing that work and the **idle agents that last did it**, with the share at work (`machine_working_share.<pop>`), like a human pop's employment rate. Agents a role lost since last week are idle in that role first; other idle agents are spread by the working shares. The agent role pops add up to all agents.
  - A robot role pop holds the robots in service on that work.
  - Indicators `machines.<pop>` give each pop's size history.
- **Robot bodies as capital.** Idle robot bodies (`robots_idle`) are listed under the Pops tab's machines as a muted line, not a pop, and in the Goods tab as owners' stock of `robot_bodies` ([stockpiling](stockpiling.md)): in service, idle, and without storage (`robots_unhoused`). `robots` counts all bodies and `robots_deployed` those in service.
- **Pops treemap** sizes every tile by its true share, with no minimum tile size; pops under 0.5% of the population get no tile, so the map has no slivers. The list below it shows every pop.

## Invariants
- **One switching rule:** every weekly move (retrain, machines on, off, between placements) is `min(sensitivity × relative gain, max_share)` of its pool, and zero when the gain is zero (`tests/test_gig_labor_market.py`). Idle agents entering service are not held to `max_share` (`tests/features/production_and_funding.feature`).
- **Running costs:** every agent pays running costs, idle ones included; of the robots, only those in service do (`tests/test_sim.py::test_idle_robots_cost_nothing`).
- **Role pops add up:** agent role pops to all agents, robot role pops to the robots in service; idle agents stay in the role they lost (`test_machine_pops_by_role`, `test_idle_agents_keep_their_role`).
- **Data-only extensibility:** adding a new worker pop solely in config runs cleanly with conserved money and people, machine participation, and generated indicators (`tests/test_worker_pops.py`).
- **Difficulty curve:** a work with `difficulty < 1` has a higher `φ` at the same `T`.

## Open questions
- **Training cost and pipeline:** the 2026 wage-premium rule (step 9) is a stand-in until a household-wealth feature prices education and training time (people in training not working until graduation).
- **Employment contracts:** firms pay nothing for hours they don't buy; a future policy lever (employment protection / contracts guaranteeing hours) would make layoffs a real firm decision.
