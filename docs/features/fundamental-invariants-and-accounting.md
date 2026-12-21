# Fundamental Invariants and Accounting

**Status:** draft
**Date:** 2026-12-14

## Why
The simulation models an evolving economy rather than prescribing a desired end state. Its core invariants and accounting rules define the structural laws that must always hold — regardless of parameters, policies, or emergent outcomes — and are verified in isolation rather than by testing end-to-end baseline narratives.

## How it works

### Money, transfers, and government debt
- **Fixed money supply:** Total money in the world stays strictly constant. No money is created or destroyed.
- **Single transfer mechanism:** Money moves between entities (households, owners, and regional governments) exclusively through a dedicated transfer ledger. Every transfer deducts an exact amount from one account and credits the exact same amount to another, guaranteeing money conservation by construction.
- **Temporary debt (negative balances):** Accounts (including regional governments) are permitted to dip below zero rather than hitting abrupt single-week cutoffs that cause spiky economic behavior. Because every transfer still moves an exact amount between two accounts, the sum of all signed balances remains strictly constant. This also handles government deficits and debt directly through the unified ledger rather than requiring a separate bond/reserve-loan reconciliation system for now.
- **Gradual belt-tightening (planned behavioral follow-up):** To prevent runaway debt without cliff-edge shocks, entities in debt progressively tighten their spending the longer or deeper they remain negative:
  - Owners in debt gradually reduce investment and discretionary spending each week.
  - Households in debt gradually reduce consumption each week.
  - Governments in debt gradually raise taxes or reduce spending/benefits each week.

### Goods and trade transfers
- **Single goods transfer mechanism:** Physical goods move between regions or inventories exclusively through transfers that deduct an exact quantity from the sender and add the same quantity to the receiver. Global net exports for every traded good therefore sum to zero by construction.
- **No negative goods:** Unlike money, physical goods cannot go negative. Transfers or removals exceeding available stock are rejected. Production (addition) and consumption/spoilage (removal) are explicit operations.

### Population transitions (humans and agents)
- **Explicit transition operations:** Every change to a population group goes through one of four operations:
  1. **Add** (births for humans; spinning up for agents) — increases population by the exact amount added.
  2. **Remove** (deaths for humans; spinning down for agents) — decreases population by the exact amount removed, and cannot exceed the existing count.
  3. **Internal transition** (aging between cohorts within a group) — preserves total group population.
  4. **Cross-group transfer** (retraining between worker roles, vocation changes for agents, or future migration between regions) — preserves combined population across source and destination, and cannot exceed the source count.
- **Robots as embodied agents (design direction):** Conceptually, a robot is an agent embodying a physical robot rig. Keeping robot rigs as physical goods and agents under the population transition model prepares for future autonomous agents that can change vocation between digital and embodied (robotic) roles.

### Domain boundaries belong to their own domains
- We intentionally do **not** maintain a single catch-all test asserting global numerical bounds (such as finiteness, nonnegativity of every array, positive prices/wages, or integer buildings) across a full simulation run.
- Instead, physical and logical limits are enforced and tested at the level of the **entity and operation** that owns them (for example: deaths cannot exceed living people in demography; deactivating agents cannot exceed existing agents in machines; building counts and wear in buildings).
- Zero agents is explicitly allowed (removing the old assumption that agent counts must always be strictly positive).

### Intentionally not tested as core invariants
- **Determinism:** Nice to have when free, but not a hard invariant (future model additions may be non-deterministic).
- **Provisional week 0 snapshot & end-tick completion:** UI / session conveniences rather than fundamental simulation laws.

## Invariants
- **Money conservation (isolated):** Every transfer between accounts preserves total signed money; negative-amount transfers are rejected (`tests/features/money_and_transfers.feature`). Because all money movement goes through the transfer ledger, no separate end-of-tick money-conservation check is required across unrelated feature tests.
- **Goods conservation (isolated):** Every transfer between inventories preserves total stock and keeps global net exports at zero; transfers or removals exceeding available stock and negative transfers are rejected (`tests/features/goods_and_transfers.feature`).
- **Population conservation & nonnegativity (isolated):** Additions and removals change population by exact amounts; removals and transfers cannot exceed existing counts; internal cohort transitions and cross-group transfers preserve total population (`tests/features/population_transitions.feature`).

## Old tests disposition (Session 1)
- **Transferred to new isolated Gherkin features:**
  - Money conservation (`tests_old/features/sim.feature` and repeated checks across other features) → `tests/features/money_and_transfers.feature`
  - Global traded goods zero net exports (`tests_old/features/sim.feature`) → `tests/features/goods_and_transfers.feature`
  - Population cohort sums and births-minus-deaths accounting (`tests_old/features/sim.feature`, `tests_old/features/worker_pops.feature`) → `tests/features/population_transitions.feature`
- **Deemed unnecessary (to delete from `tests_old/`):**
  - Catch-all baseline finiteness / nonnegative / integer-building / `agents > 0` check (`tests_old/features/sim.feature`)
  - Determinism across identical worlds (`tests_old/features/sim.feature`)
  - Provisional week 0 snapshot replacement (`tests_old/features/sim.feature`)
  - Full baseline run completion at end tick (`tests_old/features/sim.feature`)
  - Central Bank liquidity tests (`tests_old/features/fiscal.feature`) — once CB is removed
- **Deferred to their own domain sessions:**
  - Robot fleet / stockpiling rules → Stockpiling & Machines sessions
  - Building integrality & wear → Buildings session
  - Government spending / taxation behavior → Government session

## Open questions & planned follow-ups
- **Transfer ledger refactor:** Route all money flows through the dedicated transfer ledger.
- **Gradual debt response:** Replace hard solvency cutoffs with smooth, continuous belt-tightening for owners, households, and governments when in debt.
- **Warm-up period:** Re-examine whether the pre-2026 warm-up / settle-in period and its opening "legacy debt" adjustment are still needed once the transfer ledger and gradual debt rules are in place.
