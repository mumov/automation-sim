# Stockpiling and warehouses

**Status:** live
**Date:** 2026-12-11

## Why
Per-region commercial and household stockpiles—backed by built-in storage on existing buildings and dedicated **warehouses** built through the [buildings](buildings.md) system—give the economy real physical buffers that absorb temporary gluts and shortages, protect households during layoffs or supply disruptions, and unify held capital goods (`robot_bodies`) with physical inventories under a dedicated **Goods** tab.

## How it works

### Model
1. **Storable goods (8 physical traded goods).**
   - Storable goods are marked `storable: true` in `data/goods.yaml`:
     - **Consumer goods (4):** `food`, `clothing`, `household_goods`, `luxury_goods` (held by owners and households).
     - **Input & capital goods (4):** `raw_materials`, `chips`, `machines`, `robot_bodies` (held by owners).
   - Non-storable goods: `energy`, `compute`, all regional goods (`services`, `health_care`, `housing`, `construction_points`), and all kinds of work. Their stocks are always `0`.

2. **Two fungible storage pools backed by discrete buildings.**
   - Storage uses one fungible unit per pool (1 unit of any storable good = 1 unit of storage).
   - Every building type in `data/buildings.yaml` declares `storage_per_building`: storage units provided by each operational building. Derelict buildings and buildings under construction provide none.
   - **Commercial storage** (`storage_comm_cap`): storage of `warehouse` buildings plus on-site storage of every other non-house building. It holds owners' stocks `stock_comm[r, g]` of all 8 storable goods.
   - **Household storage** (`storage_hh_cap`): storage of operational `house` buildings.
     - It is split over the pops in proportion to each pop's share of the region's housing consumption last week (population share before the first week).
     - This gives each pop a cap for its pantry `stock_hh[r, p, g]` of the 4 consumer goods.
   - When storage falls below what is held (buildings fall derelict), nothing is deleted. New deposits are blocked until the stock falls back below capacity through use, sales or spoilage.

3. **Warehouses are built first, as needed.**
   - `warehouse` is a discrete building type with `outputs: {}` (no production lines, no `capacity.warehouse` indicator) and `storage_per_building` equal to its `unit_capacity`.
     - It is built from `construction_points`.
     - It follows the same maintenance, wear, derelict, repair and decay rules as every other building ([buildings.md](buildings.md)).
   - Owners fund the warehouses commercial storage needs **first, right after maintenance**, outside the ranking by return and without a hurdle ([owner-investment](owner-investment.md)). The target is enough warehouses for commercial storage to sit at `warehouse_target_fill`; owners close `gap_close_per_week` of the gap a week, like any other gap.
   - Their normal return `roi0[r, warehouse]` (the region's capital-weighted average return on its production buildings in the first week) only prices the space a robot takes (rent, [owner-investment](owner-investment.md)) and keeps their share of investment in the settle-in.
   - **As built (2026-12-12):** warehouses first ranked against other options on a fill-rate return, `roi0 + warehouse_roi_slope × (fill − warehouse_target_fill)`. That return could never be much above normal, so in a capital-starved economy warehouses lost the ranking: from 2036 commercial storage in the rich regions was full 40–100% of weeks, warehouses got 0–12% of what they wanted, goods buffers were scaled down and robot purchases blocked. Storage is rarely what limits growth in a real economy, so it is no longer an investment decision. With warehouses first, storage is full in at most 2% of weeks.

4. **Commercial stocks (target buffers, local-first release).**
   - Each region tracks a smoothed weekly use `use_s[r, g]` (`use_smoothing`) of each storable good. Use counts what its buyers got, net of restocking demand and pantry purchases.
   - The target buffer is `target_comm[r, g] = target_weeks_comm[g] * use_s[r, g]`.
     - Targets are scaled down together when they don't fit the commercial storage left beside the robot fleet.
   - **Restocking demand:** owners below target buy `lambda_restock * (target_comm - stock_comm)`.
     - It is scaled by a gate on last week's fill of the good: full at fill 1, nothing at `restock_fill_floor` (0.95) or below. Stocks are not rebuilt in a shortage.
     - It is capped by free commercial storage.
     - It is paid from owners' cash (`M_cap`), so money moves from buying owners to sellers.
     - It adds to the good's demand like any other purchase.
   - **Release** (global storable goods except `robot_bodies`; restocking demand never draws stocks):
     - *Local first:* stock above target covers the region's own imports (its demand beyond its own output, excluding restocking), with no import surcharge.
     - *Buffers in a shortage:* while the world market is short, each region draws its stock, below target too, to cover its own buyers' share of the shortage.
     - *Exports:* while the world is still short, stock above target is offered to the world, `lambda_release` of it a week. It offers all of it when even producers' input demand exceeds supply. Offers are capped at the remaining shortage.
     - *Stays on sale:* stock offered against the week's plans stays on sale while production lines cut back, until the shortage is covered.
     - Released stock is added to the region's supply, sold at the clearing price and credited to its owners, so it shows in `net_exports.<good>`.
   - **Unsold output:** after the markets clear, unsold output of a storable good (other than released stock) is stored.
     - Storage is capped at free commercial storage (shared proportionally between goods) and at `max_stock_multiple` × the good's target.
     - The rest is lost as before. The multiple cap stops goods in a lasting glut from filling every warehouse.
   - **Price feedback (indirect only):** prices move only through excess demand in the market. Restocking adds to demand and released stock to supply; there is no direct price nudge from stock levels.

5. **Household pantries.**
   - Each pop holds `stock_hh[r, p, g]` of the 4 consumer goods.
     - The target pantry is `target_weeks_hh[g]` × the pop's smoothed consumption `cons_s` (`consumption_smoothing`), scaled down to fit the pop's household storage.
   - **Building the pantry:** a pop below target buys `lambda_hh_restock * (target_hh - stock_hh)` on top of what it consumes, paid out of its consumption budget.
     - This is capped by its free household storage and by a fifth of its budget.
     - It is gated on last week's fill like commercial restocking.
     - It is not bought at all while the pop is short of its normal consumption, so empty pantries are rebuilt only once budgets and shops are back to normal.
   - **Drawing down:** pops draw `min(stock_hh, shortfall)` from their pantry, where the shortfall counts both:
     - what the shops couldn't deliver (`F < 1`);
     - any fall of their budget below their normal consumption (layoffs, price rises).
   - Draws that cover a shop shortage raise the effective fill of basic and everyday needs. Draws that cover a budget shortfall count as extra budget, worth their value at this week's prices. Wellbeing, going without, and hardship deaths read both.

6. **Robot bodies in the stock system.**
   - The fleet `robots[r]` (millions) is every robot body a region owns.
     - Robots at work are the *Robotic worker* pops.
     - The whole fleet is owners' stock: `stock_comm[r, robot_bodies] = robots × body cost` in units. **Robots live in storage** like people need housing: every robot uses `robots.storage_per_robot` of commercial storage, in service or idle (not its body units).
   - New bodies bought join the fleet and enter service gradually while profitable ([worker-pops](worker-pops.md) step 3). Owners buy only what fits in the free room (plus the place of the robots wearing out), and that room is reserved before goods restocking: robots keep their place and goods deposits wait.
   - Unsold `robot_bodies` output a region made joins its owners' idle fleet while there is free room, instead of being lost.
   - **Wear:**
     - Robots in service retire at `robots.retire_rate` and pay running costs.
     - Idle bodies pay nothing and wear at `idle_robot_wear` (0).
     - Robots without room (storage shrank, or the fleet outgrew it) stay in the fleet but wear at `robots.unhoused_wear` (0.02 a week) instead, until the fleet fits.

7. **Spoilage.**
   - Each week a per-good `spoilage` share of `stock_comm` and `stock_hh` is lost (`data/goods.yaml`):
     - food 0.025;
     - clothing, household goods and luxury goods 0.003;
     - chips 0.004;
     - raw materials, machines and robot bodies 0.
   - Spoilage removes units only; no money is created or destroyed.

8. **2026 calibration & money conservation.**
   - Calibration sets starting stocks:
     - `init_weeks_comm` weeks of each region's use held by owners;
     - `init_weeks_hh` weeks of each pop's consumption in its pantry, scaled down to fit its household storage once houses are whole buildings.
   - It sizes each region's warehouses (whole buildings) so commercial storage, the robot fleet included, starts at most `init_fill` (0.70) full, after on-site storage.
   - Every purchase and sale clears through existing owner and household cash (`M_cap`, `M_pop`); `money_check` holds.

### Data / parameters
- `data/goods.yaml`: per good, `storable: true | false` and `spoilage` (weekly share lost).
- `data/buildings.yaml`:
  - A `warehouse` building type (`build_cost`, `depreciation`, `unit_capacity` = `storage_per_building`, `outputs: {}`).
  - `storage_per_building` on every building type (`house` for household storage, the rest on-site commercial storage).
- `data/params.yaml` (under `stockpiling`):
  - `enabled`: with `false`, the game reproduces the run before stockpiling exactly.
  - `target_weeks_comm` (per good), `lambda_restock`, `lambda_release`, `max_stock_multiple`, `restock_fill_floor`, `use_smoothing`.
  - `target_weeks_hh` (per consumer good), `lambda_hh_restock`, `consumption_smoothing`.
  - `warehouse_target_fill` (0.75).
  - `init_weeks_comm`, `init_weeks_hh`, `init_fill` for 2026 calibration.
  - `idle_robot_wear`; `robots.unhoused_wear` in `data/tech.yaml`.

### Indicators / API / dashboard
- **Indicators (`data/metrics.yaml`, group *Stocks*):**
  - `stock_comm.<good>`: bn units held by owners; for `robot_bodies`, the whole robot fleet.
  - `robots_unhoused`: robots without commercial storage.
  - `stock_hh.<good>`: bn units in pantries, consumer goods only.
  - `stock_weeks.<good>`: weeks of the region's normal use held, commercial and household.
  - `storage_comm_cap`, `storage_comm_used`, `storage_hh_cap`, `storage_hh_used`.
  - `buildings.warehouse`, `buildings_derelict.warehouse`, `buildings_progress.warehouse` (via [buildings.md](buildings.md)).
- **API:**
  - `GET /api/state/regions/{region}`:
    - Adds `storage`: `commercial` and `household` capacity, used and fill, with the warehouse vs. on-site split.
    - Adds `goods_stock`: per storable good, commercial stock, household stock with a per-pop breakdown, target weeks, weeks of cover, spoilage, and this week's flows (stored, restocked, sold, spoiled, drawn by households). `robot_bodies` adds `robots`, with in service, idle and without storage.
    - Industries gain `storage_per_building`, `storage` and `storage_kind`; warehouses have no `capacity`.
  - `GET /api/state/goods`: world storage and stocks per good with weeks of cover, and every region's storage and stocks, for the world **Goods** view.
  - `GET /api/state/markets`: rows gain `storable`, `stock` and `stock_weeks`.
- **Dashboard:**
  - **`Buildings` tab:** **Warehouses** appear as a building (operational count, under construction, derelicts, maintenance, storage provided); other buildings show their built-in storage.
  - **`Goods` tab**, right after `Buildings`:
    - Region and world look alike: commercial and household storage bars (warehouse vs. on-site), then a list of the 8 storable goods grouped into **Consumer goods**, **Inputs** and **Capital goods**, each with owners' stock, pantries, weeks of cover against target and this week's net change. The world adds each region's reserves and storage fill.
    - Clicking a good opens its page, like a pop's: stocks, weeks of cover, spoilage, this week's flows (stored, bought to restock, sold, drawn from and refilled into pantries, spoiled), pantries per pop, robots at work vs. idle for `robot_bodies`, and charts of stocks, weeks of cover and price. In the world view it adds each region's stocks of the good; clicking a region opens the same good there.
  - **`Industry` tab:** `Capital held` is gone (idle robot bodies are in `Goods`).
  - **`Markets` tab:** a weeks-of-stock column for storable goods.

## Invariants
- **Non-negative stocks:** `stock_comm ≥ 0` and `stock_hh ≥ 0` every week; non-storable goods always remain `0`.
- **Storage headroom respected:** No new deposits are added to commercial or household stock once the pool is at or above capacity (`storage_comm_cap` / each pop's share of `storage_hh_cap`).
- **Robot body conservation:** the fleet is robots in service plus idle bodies, and all of it is `stock_comm[robot_bodies]` every week; only robots in service pay running costs and retire at `retire_rate`; robots over the room wear at `unhoused_wear`.
- **Money conservation:** `money_check` stays within tolerance every week across commercial restocking, local-first release, export sales, household pantry purchases, and spoilage.
- **Toggle parity:** With `stockpiling.enabled: false`, the simulation reproduces the pre-stockpiling baseline identically.
- **Baseline stability:** the default 2026–2050 run remains free of inventory-cycle blowups and passes all run-report checks.

## Open questions
- **Government strategic reserves:** policy lever for state food/energy stockpiles once the government sector expands.
- **Storage priority:** when robots and goods compete for room, robots keep their place and goods deposits wait; review if goods storage gets tight.
- **Storage rent (set aside 2026-12-11):** a regional price for commercial storage was drafted when robots took their body cost in space, then set aside once `robots.storage_per_robot` removed the bottleneck. Trial runs showed a goods-style moving rent oscillates against slow warehouse construction, whereas a direct fill curve `(space wanted / target)^4` kept big regions 60–100% full. Revisit if goods storage gets tight or when savers own separate assets.
