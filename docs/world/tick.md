# The weekly tick, step by step

`World.step(changes)` in `sim/world.py` advances the world one week, in this order. Each step links to the page that explains it.

### 1. Apply actions
Queued [lever](../playing/levers.md) changes take effect and are written to the action log.

### 2. Technology
Last week's R&D advances each region's tracks, and regions behind the leader catch up by spillover. Agent and robot numbers (q, compute, φ, body cost) are recomputed per region. → [Technology](technology.md)

### 3. Owners' decisions (per region)
Utilization, factory mix, agent numbers, budgets, investment and the government's plan, all from last week's prices. → [Owners' decisions](owners.md), [Government](government.md)

### 4. Labor
Machines in service work where they pay; employers and pops negotiate the hours that leaves. → [Labor](labor.md#who-does-the-work)

### 5. Goods and production
Markets clear (producers first), output is limited by the scarcest input, unsold output is lost. → [Goods and markets](goods.md), [Buildings and production](buildings.md)

### 6. Income and government
- **Workers:** agreed wages minus income tax, unemployment benefit, basic income.
- **Owners:** sales − input costs − wages + agents' and robots' earnings − automation tax − machine running costs + logistics income, minus income tax on profit. Agents' earnings are shared out by where agents are owned.
- **Government:** the treasury records tax receipts and outlays. In financing trials, trial orders clear before commitments are made so actual receipts and available credit can cover payments. The treasury then settles debt and reserve loans. → [Government](government.md#balance-and-debt)
- **Money check:** total money stays constant to rounding. → [Units](units.md#money-is-conserved)

### 7. Prices and wages
Prices move towards balancing their markets; employers and pops learn from this week's round of wage offers; import surcharges are updated. → [Goods](goods.md#prices), [Labor](labor.md#wages)

Public services the government received this week are shared out per person for next week. → [Government](government.md#public-services-reach-people)

### 8. Pops adapt
People with unsold hours retrain; wellbeing is updated. → [Labor](labor.md#unsold-hours-and-retraining), [Needs and wellbeing](needs.md)

### 9. Build, retire, record
Construction points become capacity; capacity depreciates. Robot bodies become robots; 0.2% of robots retire. Indicators are recorded and events checked. → [Indicators and events](../indicators.md)
