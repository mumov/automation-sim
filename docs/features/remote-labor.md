# International remote labor and productivity

**Status:** draft

**Date:** 2026-12-25

## Why

Can human workers reach international customers before AI takes the
work? Today only agents can sell mental work across regions. Opening
the same markets to people lets us investigate wage convergence, the
distribution of research income and the pace of automation. See the
[regional economy vision](../vision/regional-economy.md).

## How it works

### Who can work remotely?

Human knowledge workers and researchers offer their existing working
time to employers in all seven regions. Physical work stays local.
A remote worker lives, consumes, receives benefits and pays personal
income tax at home. No one moves, changes occupation or acquires a
second time budget by working abroad.

The employer is the production line or research program buying the
work. Its location determines the productive environment and receives
the output. A European investor's factory in Africa hiring a knowledge worker
in South Asia uses Africa as the employer region and South Asia as the
worker's residence. Investor residence has no role in this match.

Keep the [weekly wage negotiations](negotiated-wages.md) and existing
machine placement order. The productivity split, matching order, policy
jurisdiction and reporting below are proposed implementation details.

### Education travels with the worker

For each occupation, split the calibrated `output_per_worker` into an
education factor attached to the worker's home pop and a capital factor
attached to the employer's region. Capital represents access to equipment,
software and organization. Start with equal weights in logarithms.
Let `P` be positive full-week output, `h` home, `e` the employer region and `j` the occupation.

```
education[h,j] = sqrt(P[h,j])
capital[e,j]   = sqrt(P[e,j])
output[h,e,j]  = education[h,j] * capital[e,j]
```

Local output stays exactly at its calibrated value. Equal weights are
an assumption. Wages and education are not independent measurements in
the starting data. Keep the factors separable so a later education model
can change one without rewriting the other. Hold them fixed in this
version. Existing production technology still acts through recipes and
capacity. Do not apply that bonus a second time to remote hours.

Use time measured in fractions of a full working week for offers,
benefits and employment. Buyers demand units of effective work. Convert
between the two using the productivity of each match. In simulation
arrays, retain the existing scale conversion for populations in millions.

### Weekly matching

1. **Place machines.** Agents and robots take their existing share of
   planned work under [worker pops](worker-pops.md). Calculate remaining
   demand by employer and occupation once. Research can request both
   research and supporting knowledge work.
2. **Offer time once.** Each home pop generates the usual distribution
   of asks for its available time. Convert the current domestic ask per
   work unit to a gross ask per unit of time using home productivity.
   Apply the home minimum wage and after-tax benefit floor in time units.
   Keep the same reservation wage for all destinations.
3. **Value work.** Each employer generates its existing bid distribution
   and maximum affordable price per effective unit. Multiply the ceiling
   by the match productivity, then by the geographic factor below.
   Cap the bid in time units at that ceiling. Skip an infeasible match
   even if the worker's floor would otherwise lift the bid above the cap.
4. **Match across regions.** Keep one remaining time balance per seller
   offer and one remaining effective demand per buyer offer. For eligible
   occupations, compare compatible pairs across all regions in a single
   round. The proposed priority is largest bid minus ask per unit of time.
   Share equal offers proportionally to remaining supply and demand,
   capping and redistributing when one side fills. Never give a region
   priority merely because it appears first in the data.
5. **Agree pay.** Use the existing midpoint rule in time units. Trade at
   most `min(time left, work still needed / match productivity)`. Decrement
   both balances immediately. Unmatched sellers remain available to other
   buyers in this round. Keep the domestic matcher for physical work and
   the domestic-only comparison.
6. **Use and settle.** Pool purchased work by employer region and role as
   today. If production scales down, apply its final used fraction to
   the associated matches, including research under the existing pooling
   rule. Pay only for time used. Return unused time to the home pop's
   unworked total. Funding retries restart from the same opening offers.
   Update expectations, claims and payments once after final clearing.
7. **Learn.** Sellers learn from used hours and gross time pay across all
   destinations. Buyers learn from delivered effective work and cost per
   unit across all origins. Convert back to each side's existing units
   before updating expectations. The employer region's machine going
   rate follows the realized human price per effective unit. Preserve the
   existing fallback when no trade occurs.

Priority by surplus is a proposal. It can leave feasible work unmatched
when one worker has several options and another has only one. Compare
against the existing volume-maximizing rule on small examples before
selecting the final algorithm. Keep computation at pop and offer level.

### The same geographic preference for people and agents

Read the common parameters and development rule from
[international investment](international-investment.md#shared-parameters-and-development).

```
factor = 1 - friction[supplier] - home_bias * (supplier != employer)
```

Use the worker's home for a human supplier and the owner's region for
an AI supplier. Apply this factor once to the human buyer's ceiling
or to the agent's perceived after-tax placement value. The live agent
rule already makes this adjustment. Keep actual agent settlement unchanged.
There is no further remote productivity penalty, shipping charge or
deduction from agreed wages. Investment uses percentage points of annual
return. Employment uses a relative discount.

### One worker, two employers

Suppose a worker produces 100 units per week at home and the foreign
employer's local benchmark is 400. A full remote week produces 200.
The worker offers one week and first sells a quarter at home, producing
25 units. At most three quarters remain, worth 150 remote units.

A foreign buyer values work at up to 1 credit per unit. With 3% supplier
friction and 2% home bias its ceiling is 190 credits per week. If it bids
that ceiling and the worker asks 110, they agree on 150 per week. A
purchase of 100 effective units consumes half a week and costs 75.
The remaining quarter is unworked if no other order arrives. The home
government pays benefits on that quarter under the existing rules.

### Settlement and reporting

Debit the employer's payroll and credit the worker's gross home income
once. Route personal income tax to the home government and benefits from
it. Charge research wages to the hiring program and apply progress to
its region's technology under [research](research.md). Research spillovers
remain separate. Keep output where production occurs. Report cross-border
compensation separately from goods exports and investment income.
Feed the home pop's combined earnings and used time into retraining,
consumption, hardship and saving.

Expose residence and workplace views of hours, effective work and gross
pay by occupation. Show foreign earnings as a share of resident earnings
and foreign hours as a share of hours purchased. Show agent work separately.
Use time-weighted wages for workers and cost per effective unit for buyers.
A region with no hours has no observed wage for that breakdown.

## Invariants

- Domestic productivity reproduces every configured occupation. With
  remote work disabled and friction zero, existing wage tests still pass.
- In the worked example, total time used is 0.75 weeks. No employer can
  buy the same quarter twice. A second buyer sees the reduced time budget.
- Dropping use of the remote purchase by half reduces remote output to 50,
  remote gross pay to 37.5 and total time used to half a week. Benefit
  claims cover exactly the other half. Rejected funding trials pay nothing.
- Foreign physical work never matches. A foreign-owned local employer
  hiring a local worker pays no home bias. Equal domestic and foreign
  ceilings differ only by the specified preference at equal productivity
  and supplier friction.
- One gross payroll debit equals the worker's net receipt plus home tax.
  Worldwide cross-border pay received equals pay sent. No additional
  population, goods shipment or research credit appears at home.
- Test zero offers, zero demand, unaffordable asks, tied bids, reordered
  regions, a fully automated occupation and a partial production shutdown.

## Open questions

**Resume the design review at weekly matching.** The choice is open.
Should the market coordinate compatible offers to maximize traded hours
or let participants take their best available deals? With equal productivity,
two one-hour asks of 10 and 20 and bids of 15 and 25 can fill both hours.
Pairing 10 with 25 first fills only one. Compare both approaches again
when productivity depends on the match and hours and output can diverge.
See [decision 109](../design/decisions.md) for the domestic precedent.

- Does the midpoint and priority rule preserve enough feasible trade?
  Compare matched time, unmet effective demand and simulation speed.
- Should remote contracts also observe the employer's minimum wage?
  The draft uses the worker's home rules only.
- Test sensitivity to the education weight and the size of the first
  week shift in wages. Record any warm-up assumptions explicitly.
- Leave migration, occupation-specific remote eligibility, changing
  education quality and company-specific capital to separate features.
