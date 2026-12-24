# Labor and worker pops

**Status:** live
**Date:** 2026-12-12

## Why
Worker pops and the kinds of work they sell are defined in data rather than hardcoded, so adding a new occupation (like `researchers`, or future roles) requires minimal code changes. The default world is laissez-faire: work is bought by the hour like any good, nobody is laid off, each pop shares available hours over a **roster**, and the unemployment benefit pays for all unworked time (both off-roster and idle roster hours) so short work never pays less than no work. Every weekly move in the labor market—quitting, rejoining, retraining, and machines switching on, off, or between placements—follows **one gradual switching rule**: the bigger the relative gain, the faster the move, capped per week so pools adjust over roughly a month instead of swinging all at once. Wages adjust to labor demand and partly track consumer prices, with a real minimum wage floor.

## How it works

### Model
Per region and worker pop (`pw` = work units one person does in a full week; `s` = `switching.sensitivity` = 1; `max_share` = `switching.max_share` = 0.25).

1. **Data-driven worker pops.** `data/pops.yaml` defines an ordered list of worker pops. Each worker pop sells one unique kind of work (`knowledge_workers → knowledge_work`, `manual_workers → manual_work`, `researchers → research_work`). Owners (capitalists) remain a separate non-working pop.
2. **Mental vs. physical work.** Each kind of work is tagged `mental` (local humans, or **agents** from any region) or `physical` (local humans, or **robots** in that region).
3. **One gradual switching rule.** Every weekly move (quitting, rejoining, retraining, machines entering, leaving, or changing placement) moves `min(s × gain, max_share)` of its pool per week (zero when `gain ≤ 0`). At full speed (`max_share = 0.25`), ~68% of a pool moves in 4 weeks and ~90% in 8. The one exception is idle agents entering service, which have no `max_share` limit (step 5). The unwilling share in wage setting (step 4) is not a move and stays uncapped at `min(s × lead, 1)`.
4. **Rosters, underemployment benefit, quitting, and rejoining.**
   - **Rosters:** Every worker pop has a **roster** of people who take hours when there is work. The hours production lines need (after machines, step 5) are shared equally over the roster; the rest is **idle time**. Nobody is laid off: people leave a roster only by quitting, retraining, or death, and new adults join it.
   - **Underemployment benefit:** The `unemployment_benefit` lever (`rate × 2026 average wage × consumer prices`, [government](government.md)) is paid for every worker off the roster and for the roster's idle time `(work the roster could do − work it did) / pw` in full-time equivalents. Households on a roster ("employed") receive after-tax wages plus benefit for their idle time; households off it ("jobless") receive the full benefit. Both are paid from `unemployment_benefits` (scaled if the government cannot finance full outlays).
   - **Between jobs (frictional unemployment):** In the pre-2026 settle-in, rosters hold exactly the people the work needs so 2026 starts without idle time. The share off the rosters at 2026 is **between jobs**: each pop keeps that share off the roster, and they neither offer hours nor rejoin or retrain.
   - **Quitting:** `lead_b = max(benefit per worker / full-week wage after income tax − 1, 0)` (using the benefit actually paid and this week's wage). The unwilling share `min(s × lead_b, 1)` withholds its hours from wage setting (step 8); `min(s × lead_b, max_share)` of the roster quits and moves off the roster each week.
   - **Rejoining:** `lead_w = max(full-week wage after income tax / benefit per worker − 1, 0)`. Each week `min(s × lead_w, max_share)` of off-roster people not between jobs rejoins the roster (up to `max_share`, or all when there is no benefit).
5. **Machine allocation and gradual switching.** Agents choose the `(region, mental work)` pair with the highest after-tax earnings; robots choose among physical works in their own region, best-paid first. Machines move freely between kinds of work they are capable of without retraining:
   - **Placed once a week:** Agents and robots choose their placement once, at the start of the week, against last week's planned work (`D_want`); every labor pass of the week uses that placement, and output is cut only to what the placed machines and all available humans can do.
   - **Entering, leaving, and moving:** With margin `m = earnings after automation tax / running cost − 1`, while the best work with room has `m > 0`, `min(s × m, max_share)` of idle robots and `min(s × m, 1)` of idle agents enter service (a reserve goes back to work at once, so openings don't pull working agents out of low-paying regions while others sit idle); at work with `m < 0`, `min(s × −m, max_share)` of machines in service leave it; machines left without any work leave service at once. Machines in service work up to the `φ × work` limit; their work goes first and humans share the rest. An agent moves to a better placement with room at `min(s × (better / current − 1), max_share)` per week (movers finding no room return).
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
8. **Wages and price pass-through.** Work is priced like any good: each week, wages move with `(planned work − supply) / supply` — where supply is the machines' work plus willing roster hours `roster hours × (1 − unwilling share)` — plus `wages.price_link × ΔCPI/CPI` (default `0.7`), floored at the indexed minimum wage (`minimum_wage × 2026 regional average wage × CPI`, [government](government.md)).
9. **Retraining by income gap.** Each roster pays `income = worked share × full-week wage after tax + idle share × benefit` (off the roster: the benefit). People looking for other work (`looking[a]` = idle roster time in full-time equivalents plus people off the roster not between jobs) move from pop `a` to pop `b` at:
   ```
   movers = looking[a] × min(s × gap, max_share) × retrain_in[b] × (1 + retrain_subsidy_boost × retraining_subsidy)
   ```
   split proportionally across destinations, with `gap = max(income[b] / income[a] / r − 1, 0)` and `r = max(premium[b] / premium[a], 1)` where each pop's 2026 full-week after-tax wage is its `premium` (standing in for training costs when moving up the pay ladder; moving down needs only a real gain). Movers join `b`'s roster with their savings, age mix, and pantries.
10. **Living standard and labor shortage threshold.** Regional living standard scales from one named pop's 2026 output per worker (`living_standard_pop: manual_workers`, ÷ 850). A labor fill counts as short only below `1 − 1e-9` to avoid floating-point rounding knife-edges locking goods shortages in as labor shortages.

### Data / parameters
- `data/pops.yaml`: `workers` map (`work`, `kind`, `share`, `output_per_worker`, `difficulty`, `retrain_in`) and `living_standard_pop`. Every worker pop must have matching entries in `households.savings`, `income_tax`, and `needs.class_multiplier` (missing entries fail at load).
- `data/goods.yaml`: every `work` named in `workers` is a labor good.
- `data/params.yaml`: `wages.price_link`, `switching.sensitivity`, `switching.max_share`, `labor.retrain_subsidy_boost`, `investment.rd_work_share`.
- `data/tech.yaml`: `agents.growth_max`, `agents.idle_trim_max`, `robots.retire_rate`, `robots.storage_per_robot`, `robots.unhoused_wear`.

### Indicators / API / dashboard
- Generic dotted indicators generated over `workers`: `workers.<pop>`, `employment_rate.<pop>`, `underemployment.<pop>` (idle share of roster working time), `quits.<pop>`, `rejoins.<pop>`, `retrains.<pop>`, `wage.<work>`, `wage_index.<work>`, `labor_fill.<work>`, `machine_share.<work>`, `capability.<work>` (plus general `capability.agents`, `capability.robots`), and `research_bill.mental` / `research_bill.physical`.
- `unemployment_rate`: `(idle roster time in full-time equivalents + people off the rosters) ÷ labor force`. `income_per_person.employed` includes the benefit for idle roster time.
- Region and map APIs expose worker pops and labor entries generically so the dashboard, charts, and run report build from the list.
- **Machine pops by role.** The Pops tab and `/api/state/pops` show machines as one pop per worker pop they stand in for, named by kind: `agentic_<pop>` for mental work (*Agentic knowledge workers*, *Agentic researchers*) and `robotic_<pop>` for physical work (*Robotic manual workers*), counted where their owners live, with their earnings and automation tax for that work. Roles are a view of the week's placement, not separate stocks (machines still switch work freely, step 5).
  - An agent role pop holds the agents doing that work and the **idle agents that last did it**, with the share at work (`machine_working_share.<pop>`), like a human pop's employment rate. Agents a role lost since last week are idle in that role first; other idle agents are spread by the working shares. The agent role pops add up to all agents.
  - A robot role pop holds the robots in service on that work.
  - Indicators `machines.<pop>` give each pop's size history.
- **Robot bodies as capital.** Idle robot bodies (`robots_idle`) are listed under the Pops tab's machines as a muted line, not a pop, and in the Goods tab as owners' stock of `robot_bodies` ([stockpiling](stockpiling.md)): in service, idle, and without storage (`robots_unhoused`). `robots` counts all bodies and `robots_deployed` those in service.
- **Pops treemap** sizes every tile by its true share, with no minimum tile size; pops under 0.5% of the population get no tile, so the map has no slivers. The list below it shows every pop.

## Invariants
- **One switching rule:** every weekly move (quit, rejoin, retrain, machines on, off, between placements) is `min(sensitivity × relative gain, max_share)` of its pool, and zero when the gain is zero (`tests/test_gig_labor_market.py`). Idle agents entering service are not held to `max_share` (`tests/features/production_and_funding.feature`).
- **Nobody is laid off:** rosters shrink only by quits, retraining, and deaths; nobody quits when `lead_b == 0` and nobody rejoins when `lead_w == 0` (`tests/test_underemployment.py`).
- **Short work never pays less than no work:** whenever a full week's after-tax wage is at least the benefit, employed income per worker ≥ jobless benefit per worker; requested `unemployment_benefits` equals `rate × reference wage × (jobless workers + idle full-time equivalents)` (`tests/test_underemployment.py`).
- **Running costs:** every agent pays running costs, idle ones included; of the robots, only those in service do (`tests/test_sim.py::test_idle_robots_cost_nothing`).
- **Role pops add up:** agent role pops to all agents, robot role pops to the robots in service; idle agents stay in the role they lost (`test_machine_pops_by_role`, `test_idle_agents_keep_their_role`).
- **Data-only extensibility:** adding a new worker pop solely in config runs cleanly with conserved money and people, machine participation, and generated indicators (`tests/test_worker_pops.py`).
- **Difficulty curve:** a work with `difficulty < 1` has a higher `φ` at the same `T`.

## Open questions
- **Training cost and pipeline:** the 2026 wage-premium rule (step 9) is a stand-in until a household-wealth feature prices education and training time (people in training not working until graduation).
- **Employment contracts:** firms currently pay nothing for idle roster time; a future policy lever (employment protection / contracts guaranteeing hours) would make layoffs a real firm decision.
- **Wage-setting under persistent idle time:** every willing idle hour pushes wages down while labor demand does not respond directly to wages, so persistent idle time pushes wages down until the benefit's lead withdraws enough hours.
