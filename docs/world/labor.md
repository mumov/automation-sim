# Labor, wages and jobs

## Who does the work
Every production line needs some kinds of work (knowledge, manual, service and artisan work, see [Buildings](buildings.md)); research buys research work (from researchers and agents) and knowledge work for support staff ([feature research](../features/research.md)). Each kind of work is sold by one [worker pop](pops.md#worker-pops-are-a-list) and is **mental** or **physical**. Each week:

### Machines
- **Agents are owned by a region and work worldwide.** Each region's agents carry its [agent technology](technology.md#machines-carry-their-owners-technology), and each goes where it earns most **after the work region's automation tax**: agents do mental work, and an agent picks a region and a kind of mental work, earning `q_agent[owner] · output_per_worker[region, work] · wage[region, work] · (1 − automation_tax.agents[region])` and costs its compute and energy ([feature government](../features/government.md)). In a region where agents from several owners work, agents can do at most the share of the work the most capable of them can do.
- **Agents stay where they work, and move by the gain.** An agent keeps its placement while the work is there; each week the share `min(better / current − 1, 1)` moves to the best placement that still has room (a placement paying 10% more draws 10% a week). Agents whose work is gone look elsewhere at once.
- **Robots** do physical work in their owners' region (the best-paid physical work first), earn after `automation_tax.robots`, and cost compute, energy and machines.
- **Machines switch gradually:** a machine's margin is `earnings after tax / running cost − 1`. Each week `min(margin, 1)` of the idle machines enters service while the margin is positive, and `min(−margin, 1)` of those in service leaves while it is negative; machines left without any work leave at once. So a fleet doesn't switch on or off all at once ([feature worker-pops](../features/worker-pops.md)). Every weekly move in the labor market, human or machine, uses this rule; its sensitivity (1) is `switching.sensitivity` in `data/params.yaml`, and no move takes more than `switching.max_share` (25%) of its pool a week, so a full move takes about a month. The exception is idle agents: with enough margin, all of them can enter service in one week, so new work is filled from the reserve before low-paying regions are drained. Machines are placed once a week, against last week's planned work, and keep that placement through the week; output is cut only to what they and all available humans can do.
- **Robots live in storage:** every robot body takes commercial storage, in service or idle, like people need housing. Owners buy only robots that fit, count the rent of their space in a robot's return, and robots without room wear out 10 times faster ([Goods](goods.md)).
- In each region machines can do at most a share **φ** (their *capability*) of each kind of work demanded. φ grows with [technology](technology.md), depends on how hard the work is for machines, and reaches 100%, except where a ceiling per machine pop caps it: robots can do at most 80% of service work and none of artisans' work ([feature human-only-work](../features/human-only-work.md)).

### Humans
- **Humans on the rosters fill the rest**, sharing the hours equally, up to what the people on the rosters can do. Nobody is fired; rosters change at the end of the week (below).
- If labor is short, output falls to what the available labor allows ([Buildings](buildings.md#how-much-gets-produced)). The `labor_fill.<work>` indicators show the share of the planned work that got done; the dashboard warns when it drops below 95%.

## Wages
Each region has a knowledge wage and a manual wage. They move with the labor market and partly with consumer prices ([feature worker-pops](../features/worker-pops.md)):

```
w ← w · (1 + 0.02 · clip((D − supply) / supply, −0.3, +0.3) + price_link · ΔCPI / CPI)
```

where **D is the planned labor demand**: the work needed for the output that goods allow, before any labor shortage cuts it. So a shortage raises wages instead of hiding itself: measured on the cut-back output, the work needed always looked covered ([decision 24](../design/decisions.md)). Work is priced like any good: **supply = machine labor + the hours the rosters are willing to offer**, so every idle willing hour pushes the wage down. Hours are withheld by the share of a roster that would rather take the benefit (below), so the benefit acts as a soft floor. The price pass-through share is `wages.price_link` (0.7) in `data/params.yaml`.

The wage indices (`wage_index.<work>`) compare wages with 2026.

## Minimum wage
Wages never fall below `minimum_wage × the region's 2026 average wage × consumer prices (2026 = 1)` (the [`minimum_wage` lever](../playing/levers.md#minimum_wage), default 0.3; [feature government](../features/government.md)). Below the floor, idle people stay idle instead of undercutting machines, so automation shows up as **unemployment**. Only hours people are willing to work at the current wage push it down: when the benefit pays more, the same share that would quit holds back. Without a floor, humans were rehired at a few percent of the 2026 wage, cheaper than robots, and automation showed up as a wage collapse instead ([decision 15](../design/decisions.md)).

## Rosters, quitting and retraining
At the end of each week, per worker pop. Work is bought by the hour, like any good ([feature worker-pops](../features/worker-pops.md)):

- **Rosters, no layoffs:** each pop has a roster of people who take hours when there is work, and the hours are shared over it. Firms pay only for hours worked, so firing changes nothing and nobody is fired. Hours nobody needs are **idle time**, paid by the [unemployment benefit](../playing/levers.md#unemployment_benefit) (`underemployment.<pop>`). New adults join the roster.
- **Quitting:** when the benefit pays more than a full week's wage after tax, the share of the roster equal to the benefit's lead quits it each week (`quits.<pop>`).
- **Rejoining:** when a full week's wage after tax beats the benefit, the share of the people off the roster equal to the wage's lead rejoins each week, all of them at a 100% lead (`rejoins.<pop>`).
- **Between jobs:** the people off the rosters when 2026 starts are between jobs: each pop keeps that share off its roster (frictional unemployment). The settle-in before 2026 fits the rosters to the work, so 2026 starts without idle time.
- **Retraining by income:** people looking for work (idle time counted in full-time people, and people off the roster) move to a pop whose roster pays more, counting idle time at the benefit. The share a week is `min(gap, 1) ×` the destination's entry rate `retrain_in`: 0.3% a week into knowledge work, 2% into manual work, 0.05% into research. Moving up the pay ladder needs more than the 2026 pay premium, which stands in for the cost of training; moving down needs only a real gain (`retrains.<pop>`). The [`retraining_subsidy`](../playing/levers.md#retraining_subsidy) lever speeds this up to four times. Savings, age mix and pantries move with the people. Only humans retrain: machines move between the kinds of work they can do.
- **Unemployment** (`unemployment_rate`) counts idle time in full-time people plus everyone off a roster.

The sensitivity of every move is `switching.sensitivity` in `data/params.yaml`; entry rates are in `data/pops.yaml`.
