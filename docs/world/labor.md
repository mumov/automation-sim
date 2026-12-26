# Labor, wages and jobs

## Who does the work
Every production line needs some kinds of work (knowledge, manual, service and artisan work, see [Buildings](buildings.md)); research buys research work (from researchers and agents) and knowledge work for support staff ([feature research](../features/research.md)). Each kind of work is sold by one [worker pop](pops.md#worker-pops-are-a-list) and is **mental** or **physical**. Each week:

### Machines
- **Agents are owned by a region and work worldwide.** Each region's agents carry its [agent technology](technology.md#machines-carry-their-owners-technology), and each compares earnings after the work region’s automation tax and a discount for doing business. The discount combines the owner region’s friction with a 2% preference for home when working abroad. It affects placement and fleet growth. Actual earnings still follow the going rate: agents do mental work, and an agent picks a region and a kind of mental work, earning `q_agent[owner] · output_per_worker[region, work] · wage[region, work] · (1 − automation_tax.agents[region])` and costs its compute and energy ([feature government](../features/government.md)). In a region where agents from several owners work, agents can do at most the share of the work the most capable of them can do.
- **Agents stay where they work, and move by the gain.** An agent keeps its placement while the work is there; each week the share `min(better / current − 1, 1)` moves to the best placement that still has room (a placement paying 10% more draws 10% a week). Agents whose work is gone look elsewhere at once.
- **Robots** do physical work in their owners' region (the best-paid physical work first), earn after `automation_tax.robots`, and cost compute, energy and machines.
- **Machines switch gradually:** a machine's margin is `earnings after tax / running cost − 1`. Each week `min(margin, 1)` of the idle machines enters service while the margin is positive, and `min(−margin, 1)` of those in service leaves while it is negative; machines left without any work leave at once. So a fleet doesn't switch on or off all at once ([feature worker-pops](../features/worker-pops.md)). Every weekly move in the labor market, human or machine, uses this rule; its sensitivity (1) is `switching.sensitivity` in `data/params.yaml`, and no move takes more than `switching.max_share` (25%) of its pool a week, so a full move takes about a month. The exception is idle agents: with enough margin, all of them can enter service in one week, so new work is filled from the reserve before low-paying regions are drained. Machines are placed once a week, against the work this week's plans need, and keep that placement through the week; output is cut only to what they and all available humans can do.
- **Robots live in storage:** every robot body takes commercial storage, in service or idle, like people need housing. Owners buy only robots that fit, count the rent of their space in a robot's return, and robots without room wear out 10 times faster ([Goods](goods.md)).
- In each region machines can do at most a share **φ** (their *capability*) of each kind of work demanded. φ grows with [technology](technology.md), depends on how hard the work is for machines, and reaches 100%, except where a ceiling per machine pop caps it: robots can do at most 80% of service work and none of artisans' work ([feature human-only-work](../features/human-only-work.md)).

### Humans
- **Humans fill the rest**, as far as employers and pops agree on a wage (below). Nobody is fired: employers buy hours.
- If employers hire fewer hours than they need, output falls to what they have ([Buildings](buildings.md#how-much-gets-produced)). The `labor_fill.<work>` indicators show the share of the planned work that got done; the dashboard warns when it drops below 95%.

## Wages
Wages are negotiated every week, one market per kind of work and region ([feature negotiated-wages](../features/negotiated-wages.md)):

1. Each pop asks for its hours at a spread of prices around the wage it expects.
2. Production lines and research bid the same way for the hours machines leave.
3. Where a bid meets an ask, they trade at the midpoint. Cheap asks and high bids go first.
4. Hours that don't trade stay unworked and get the benefit.

Both sides learn from their own results. A pop that can't sell lowers its asks, and the emptier its pantry and purse, the faster. A pop that sells everything goes back to asking for what it thinks it is worth, and keeps testing a little more on a few hours. Employers mirror this.

The least a pop accepts is what the benefit pays for the same time after tax. The most a line pays is the wage at which its owners would stop it.

Machines earn the **going rate**, which follows the agreed wages by 10% a week.

The wage indices (`wage_index.<work>`) compare wages with 2026.

## Minimum wage
No hour of human work sells below `minimum_wage × the region's 2026 average wage × consumer prices (2026 = 1)` (the [`minimum_wage` lever](../playing/levers.md#minimum_wage), default 0.3; [feature government](../features/government.md)). Hours worth less to employers go unsold instead of undercutting machines, so automation shows up as **unemployment**. Without a floor, humans were rehired at a few percent of the 2026 wage, cheaper than robots, and automation showed up as a wage collapse instead ([decision 15](../design/decisions.md)).

## Unsold hours and retraining
- **Between jobs:** a share of each pop's time is never offered, set by 2026 unemployment. The settle-in before 2026 fits the rest to the work there is, so 2026 starts with almost nothing unsold.
- **Unsold hours** (`underemployment.<pop>`) and time between jobs are paid by the [unemployment benefit](../playing/levers.md#unemployment_benefit). The pop shares wages and benefits.
- **Retraining by income:** people with unsold hours, counted full-time, move to a pop whose offered hours pay more, counting unsold ones at the benefit. The share a week is `min(gap, 1) ×` the destination's entry rate `retrain_in`: 0.3% a week into knowledge work, 2% into manual work, 0.05% into research. Moving up the pay ladder needs more than the 2026 pay premium, which stands in for the cost of training; moving down needs only a real gain (`retrains.<pop>`). The [`retraining_subsidy`](../playing/levers.md#retraining_subsidy) lever speeds this up to four times. Savings, age mix and pantries move with the people. Only humans retrain: machines move between the kinds of work they can do.
- **Unemployment** (`unemployment_rate`) is the share of all hours not worked.

Entry rates are in `data/pops.yaml`.
