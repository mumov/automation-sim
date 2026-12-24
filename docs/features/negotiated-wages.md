# Negotiated wages and underemployment

**Status:** live

**Date:** 2026-12-24

## Why

Workers sell hours. A failed negotiation leaves hours unworked and gives
both sides evidence for the next round. Wages come out of weekly offers
rather than a formula, so a pop's savings, its benefit and what an hour
is worth to an employer all shape its pay. The reasoning is in the
[wage negotiation vision](../vision/wage-negotiation.md).

## How it works

### Hours and benefits

A pop acts as one. It sells the hours of its participating workers, whatever
amount the market takes, and earns and spends together. Nobody joins, quits
or is laid off. Losing work does not change occupation; people with unsold
hours can [retrain](worker-pops.md).

- **Offered.** A pop offers all its hours except the share that is between
  jobs. That share is set by 2026 unemployment and stays fixed.
- **Worked.** Hours an employer bought and used. Each earns the agreed wage.
- **Unworked.** Everything else, sold or not. Every unworked hour gets the
  [unemployment benefit](government.md), and pops claim all of it. Basic
  income requires no claim against time.

For example, 30 hours worked out of 100 at $4 benefit per unworked hour
gives $280 in benefits.

Hardship within a pop comes from the income spread in
[population](population.md), not from who lost their hours.

### Who negotiates

Each kind of work in each region is one market, held once a week.

1. [Machines](worker-pops.md) are placed first and take the work they can do.
2. Every production line, and research, bids for the human hours that leaves
   at its planned output.
3. The pop that sells this work asks for its offered hours.
4. Owners use the hours they bought on whichever of their lines need them. If
   hours are short, all lines that need that work slow down together.

**The least a pop accepts** is what the benefit pays for the same time after
tax, or the minimum wage if that is higher. Both follow consumer prices.

**The most a line pays** is the wage at which its owners would stop it, by the
same rule that sets their output. No bid goes more than `bid_reach` (50%) above
the wage the employer expects. The benefit and minimum wage are public, so
employers expect and bid at least the least a pop could accept.

### Offers

Each side submits hours at a distribution of prices. The average lies some way
from the wage it expects towards its private limit; how far is its **concession**.
Offers are spread around that average, and a tenth of hours tests better terms.
The spread is smooth, so a small gap between two sides' expectations loses
a few trades instead of a whole block of hours.

A bid at or above the ask trades at their midpoint. As many compatible hours
trade as can. The cheapest asks and highest bids win a place. Among the winners,
dearer asks go to higher bids. Equal prices share the available hours in
proportion. There are no counteroffers within the week.

### Learning

Each side sees only its own sales: how many hours traded at each of its prices,
and for how much. Private limits stay private. Both follow mirrored rules.

- **Concession.** Unsold hours deepen it and sold hours withdraw it. If nothing
  sells, it deepens by 3% of the remaining way a week with ample reserves and
  35% with none.
- **Expected wage.** It moves 5 to 15% of the way towards the price obtained,
  weighted by the share traded. The share that failed moves it slightly towards
  the other side. It also follows `wages.price_link` of consumer price changes.
- **Reserves.** A pop's reserves are its savings and pantry, in weeks of basic
  needs. An employer's reserve is its region's stock of the good, in weeks of the
  line's planned output: how long customers can be served while the line stands
  still. Goods that can't be stored, such as services and energy, give none, so
  those employers concede fastest. Research sells nothing and can wait.

A pop with an empty pantry can still open at the wage it believes in. After
rejection it concedes faster than a secure one, and faster than it revises what
it believes it is worth. Hours that were agreed but not needed, because goods
ran short, count as unsold.

### The going rate

Machines earn a **going rate** for the work they do, and owners plan with it.
It follows agreed wages by `going_rate_speed` (10%) a week. Once machines do
nearly all of a kind of work, a handful of human hours would otherwise swing
the price of all of it from week to week.

### Before 2026

The settle-in before 2026 keeps an automatic wage rule (`wages` in
`data/params.yaml`) and fits the hours offered to the work there is. Both sides
start 2026 expecting the wages it ends with, without concessions.

### Data / parameters

`negotiation` in `data/params.yaml`. The market itself is `sim/negotiation.py`,
which knows nothing about the rest of the world.

### Indicators / API / dashboard

- `employment_rate.<pop>` (share of all hours worked), `hours_offered.<pop>`,
  `underemployment.<pop>` (share of offered hours unsold), `unemployment_rate`
  (hours not worked, over all pops).
- `wage.<work>` and `wage_index.<work>` are the wages agreed this week.
  `expected_wage.<work>`, `wage_concession.<work>` and `wage_floor.<work>` show
  why they move.
- The Pops tab and `/api/state/pops` show each pop's hours offered, worked
  and unsold, with its agreed and expected wage (`hours`).

## Invariants

- Worked and claimed hours exhaust capacity without overlap.
- Benefit requests equal the rate times unworked hours.
- Only compatible offers trade. Each matched pair settles at its midpoint.
- No hour sells below the benefit after tax or the minimum wage.
- Financial pressure speeds up concessions without revealing private reserves
  or pushing an ask below the pop's minimum.
- The more reserves either side has, the slower it concedes.
- Money is conserved.

Tested in `tests/features/negotiated_wages.feature`.

## Open questions

- Should an owner's cash affect how long it can wait, and in which direction?
- Should pops choose to offer fewer hours? Leisure could share the luxury budget
  after comfort, or start competing once everyday needs are met.
- What does claiming cost in time or effort? The market can already handle
  unclaimed hours, but pops claim everything.
- What does working cost, such as extra food? It would raise the least a pop
  accepts.
