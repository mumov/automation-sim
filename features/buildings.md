# Buildings and production

**Status:** live
**Date:** 2026-12-12

## Why
Each region's physical capital is tracked as discrete building complexes per region and building type—giving the economy real construction lead times, explicit maintenance, repairable derelicts, and tech-driven building efficiency, while laying the groundwork for sub-regional placement and building-level events. Automated upstream lines also scale throughput per unit of capacity (e.g. 24/7 robotic operation and faster automated buildout), enabling sustained 10%+ annual real GDP growth once automation scales up without adding hidden redistribution.

## How it works

### Model
1. **Per-`(region, type)` aggregate state.** To keep the simulation fast and vectorized, buildings are tracked per `(region, building_type)` rather than as individual object instances:
   - `buildings` (`int`): operational building complexes (large continental-scale complexes: mega-factories, data-centre campuses, housing districts).
   - `build_progress` (`float ≥ 0`): accumulated construction toward the next building(s). Each whole unit (`floor(build_progress)`) comes online as a new operational building, leaving the fractional remainder.
   - `derelicts` (`int`): operational buildings that have fallen into disrepair from missed maintenance. They produce nothing and require no maintenance.
   - `wear` (`float ∈ [0, 1)`): accumulated unmaintained depreciation in building-equivalents. Each whole unit moves a building from `buildings` into `derelicts`.
   - `repair_progress` (`float ≥ 0`): accumulated repair work on derelict buildings. Each whole unit restores a derelict building to `buildings`.
   - `derelict_decay` (`float ∈ [0, 1)`): accumulated decay of unrepaired derelicts. Each whole unit permanently demolishes a derelict building.
2. **Unit capacity, building efficiency, and automation throughput.**
   - Each building type in `data/buildings.yaml` defines `unit_capacity` (output units/week per building at 2026 technology `T_production = 1`), scaled so major regions start in 2026 with roughly **50–200 operational buildings per type**.
   - One building costs `unit_build_cost = unit_capacity × build_cost` construction points.
   - **Building efficiency:** production technology increases output per building via a modest multiplier:
     ```
     building_efficiency = T_production ^ production_capacity_exp
     ```
     stacking with `T_production`'s non-labor input reduction (`production_input_exp`).
   - **Per-line automation throughput:** each output line in `data/buildings.yaml` has a `throughput_max` (default `1.0`). The six upstream input and capital lines (`energy`, `raw_materials`, `chips`, `compute`, `machines`, `construction_points`) are set to **`1.5`**; other lines stay at `1.0` (a factory's `machines` line scales independently of its consumer goods lines). With `automation` as the prior week's regional labor-weighted automation share for that line, combined weekly productivity is:
     ```
     productivity = building_efficiency × (1 + (throughput_max − 1) × automation)
     ```
   - **Where `productivity` applies:**
     - **Planned output:** base capacity is `cap_base = buildings × unit_capacity`, and `Q0 = cap_base × util × mix × productivity`. Each extra unit of output still requires its full labor and material recipe, and market clearing still determines actual output and sales.
     - **Investment ROI:** scales margin per unit of capacity by `productivity`.
     - **Competitive margin benchmark:** utilization and factory output-mix use `mrel_ref = mrel0 / productivity` (a building producing `P×` as much per unit of capacity needs `1/P` the unit margin to earn its normal return on capital; leaving `mrel0` unscaled falsely throttles high-productivity lines).
3. **2026 calibration.**
   - Calibration computes each region's target 2026 base capacity `cap0` as before, then converts to building units `raw = cap0 / unit_capacity`.
   - `buildings = floor(raw)` and `build_progress = raw − buildings` (so the fractional remainder starts as a building partway through construction). `derelicts`, `wear`, `repair_progress`, and `derelict_decay` start at `0`.
4. **Maintenance, repair, construction, and decay (tick Phase 4 & Phase 9).**
   - **Maintenance first:** Each operational building requires `unit_build_cost × depreciation` construction points per week to stay maintained. In Phase 4 (investment), non-R&D investment is split between construction and robots by ROI and capital weight (using `buildings × unit_build_cost` as existing building capital); within construction spending, owners reserve spending for maintenance before allocating the remainder across building types by ROI (if construction investment cannot cover full maintenance, maintenance spending is scaled proportionally across types). In Phase 9, delivered construction points (`cp_got`) cover maintenance first.
   - **Disrepair (derelicts):** Any maintenance shortfall for type `b` adds `shortfall_cp / unit_build_cost` to `wear`. Whenever `wear ≥ 1`, `n = min(buildings, floor(wear))` buildings move from `buildings` to `derelicts` and `wear -= n`. (When `buildings == 0`, `wear = 0`.)
   - **New investment & repair priority:** Remaining investment is allocated across building types by ROI and capital weight (using `buildings × unit_build_cost` as existing capital, just as before). When construction points arrive for type `b`:
     - If `derelicts > 0`, points go to **repair first** at `repair_cost_share = 0.30` of `unit_build_cost`. Each whole unit of `repair_progress` restores one building from `derelicts` to `buildings`. Once all derelicts of type `b` are restored, any leftover points flow into `build_progress`.
     - Otherwise, points advance `build_progress` by `cp / unit_build_cost`. Each whole unit brings a new building online (`buildings += 1`).
   - **Derelict decay:** Unrepaired derelicts decay at the building type's normal `depreciation` rate (`derelict_decay += derelicts × depreciation`). Each whole unit permanently removes a derelict building (`derelicts -= 1`). When `derelicts == 0`, `derelict_decay = 0` and `repair_progress = 0`.
   - **Money conservation:** All construction spending (maintenance, repair, and new builds) buys `construction_points` on the local market through the existing investment channel, so `money_check` holds identically.

### Data / parameters
- `data/buildings.yaml`: `unit_capacity` per building type (tuned for ~50–200 operational buildings per type in major regions in 2026) and `throughput_max` per output line (`1.5` for the six upstream lines, `1.0` default).
- `data/params.yaml` (under `investment` or `buildings`): `repair_cost_share: 0.30`.
- `data/tech.yaml`: `production_capacity_exp: 0.09` (modest positive exponent tuned on the baseline 2026–2050 run).

### Indicators / API / dashboard
- **Indicators (`data/metrics.yaml`):**
  - `buildings.<type>`: operational building count (per region and world total).
  - `buildings_derelict.<type>`: derelict building count.
  - `buildings_progress.<type>`: fractional construction progress toward the next building.
  - Existing `capacity.<type>` remains recorded (effective capacity `buildings × unit_capacity × building_efficiency`) for chart and report continuity.
- **API:**
  - `GET /api/state/regions/{region}`: each entry in `industries` includes `buildings`, `under_construction` (`build_progress`), `derelicts`, `repair_progress`, `unit_capacity`, `building_efficiency`, and `maintenance_fill` (`0–1`), alongside existing capacity, utilization, throughput, jobs, and outputs.
  - `GET /api/state/map`: each region includes `buildings` (and `derelicts`) per type for the world Buildings view.
- **Dashboard:**
  - **New `Buildings` tab** placed right after `Pops` (`Overview` · `Pops` · `Buildings` · `Industry` · `Charts` · `Markets` · `Budget` · `Policy` · `Events`).
  - *Region selected:* Displays each building type's operational count, under-construction progress bar, derelict count (and repair progress when active), maintenance warning if under-maintained, capacity, tech efficiency / throughput, utilization, jobs, margin, and factory output mix.
  - *World selected:* Regional breakdown by building type showing operational counts, under construction, and derelicts across all regions (including housing).
  - **`Industry` tab** ([industry-and-trade-view.md](industry-and-trade-view.md)): Keeps the output treemap and trade treemaps (exports/imports), removing the duplicated building cards (idle robot bodies are in the `Goods` tab, [feature stockpiling](stockpiling.md)).
  - Map overlay chips are unchanged.

## Invariants
- **Non-negative integers:** `buildings` and `derelicts` are always non-negative integers (checked every week of the baseline); `wear` and `derelict_decay` stay in `[0, 1)`; `build_progress` and `repair_progress` are non-negative.
- **Discrete completion:** capacity only increases in whole-building steps (plus continuous `building_efficiency` growth) when `build_progress` or `repair_progress` crosses an integer threshold.
- **Maintenance conservation:** when construction points clear (`F == 1`) and owners fund full maintenance, `wear` stays 0 and no buildings become derelict.
- **Repair cheaper than building:** restoring a derelict costs `repair_cost_share` (30%) of `unit_build_cost` (the same construction points restore 1 / `repair_cost_share` times as many buildings as they build) and takes priority over new construction for the same building type.
- **Targeted throughput scaling:** automation throughput scales with prior-week automation, applies only to lines with `throughput_max > 1`, remains bounded by labor and material inputs, and keeps utilization and factory `machines` mix centered at `mrel_ref = mrel0 / productivity` without throttling (`tests/test_throughput.py`).
- **Money conservation:** `money_check` stays within tolerance every week.
- **Baseline stability:** default 2026–2050 run sustains 10%+ annual real GDP growth once automation scales, remains well-calibrated with readable CPI and no new run-report check failures, and starts every local-good sector with at least 1 operational building in every region.

## Open questions
- Future follow-up: sub-regional placement (countries/states/cities) and building-level events/modifiers once regions are subdivided.
