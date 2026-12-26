# Industry and trade view

**Status:** live
**Date:** 2026-12-08

## Why
Regions specialize heavily over a run, and trade flows show where production shifts. This feature computes and displays what each region makes and its net trade on the world market, adding observability without changing model mechanics.

## How it works

### Model
No simulation rules change; net trade is derived from world-market clearing:
- **Nine traded goods** clear on the world market (`food`, `raw_materials`, `chips`, `compute`, `clothing`, `household_goods`, `luxury_goods`, `machines`, `robot_bodies`). Eight physical goods incur freight charges. Compute is a global digital service with no freight charge. Electricity (`energy`) clears within each region because grids are regional. Local goods (`services`, `health_care`, `housing`, `construction_points`) are not traded.
- **Net trade per good** = what a region sells to the world market minus what it buys from it (positive = exports, negative = imports), valued at world prices (imports also show the import surcharge). Because the world market is a single pool, only net trade per good is represented.

### Indicators / API / dashboard
- **Indicators:** `exports`, `imports`, `trade_balance` (bn credits/week at world prices; world `exports == imports`), and `net_exports.<good>` (quantity, bn units/week; world sum = 0) for each traded good.
- **API:**
  - `GET /api/state/regions/{region}`: each industry includes `output_value` (bn credits/week at current prices); region includes `trade` (per-good exports/imports quantity, value, share of production/use, plus totals and balance).
  - `GET /api/state/trade`: every region's trade and output breakdown (by industry and good) for the world view.
- **Dashboard (Industry tab):**
  - *Region selected:* output treemap by industry and good (hover shows value and utilization), followed by side-by-side **Exports** and **Imports** treemaps colored by good kind with a summary line. (Per-building cards live in the `Buildings` tab, [buildings](buildings.md).)
  - *World selected:* world output treemap, followed by **Who exports what** and **Who imports what** treemaps (grouped by region, then good), above the "where things are made" bars.

## Invariants
- **Global trade balance:** for every traded good and every week, regional `net_exports.<good>` sum to zero (within `1e-9`) and match the API `trade` field; world `exports == imports` (`tests/test_server.py` / `tests/test_sim.py`).
- **2026 starting balance:** every region's first-week `trade_balance` is within 2% of its exports.
- **Output conservation:** regional industry `output_value` sums to the value of everything the region produces.
- **API & docs:** both endpoints are documented in `docs/dev/api.md` and covered by tests.

## Open questions
- Two-way trade (simultaneous import and export of the same good) and transport as a real industry are deferred to a future logistics rework.
