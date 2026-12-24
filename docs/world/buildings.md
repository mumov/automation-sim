# Buildings and production

Buildings are defined in `data/buildings.yaml`; every recipe is on the [buildings reference page](../reference/buildings.md).

| Building | Outputs |
|---|---|
| 🌾 [farm](../reference/buildings.md#farm) | 🍞 food |
| ⛏️ [mine](../reference/buildings.md#mine) | 🪨 raw_materials |
| ⚡ [power_plant](../reference/buildings.md#power_plant) | ⚡ energy |
| 💽 [chip_fab](../reference/buildings.md#chip_fab) | 💾 chips |
| 🖥️ [data_centre](../reference/buildings.md#data_centre) | 🖥️ compute |
| 🏭 [**factory**](../reference/buildings.md#factory) | 👕 clothing, 🧺 household_goods, 💎 luxury_goods, ⚙️ machines, 🦾 robot_bodies: it chooses its mix |
| 🏥 [medical_centre](../reference/buildings.md#medical_centre) | 🏥 health_care |
| 🏬 [service_hub](../reference/buildings.md#service_hub) | 🏬 services |
| 🏗️ [construction_yard](../reference/buildings.md#construction_yard) | 🏗️ construction_points |
| 🏠 [house](../reference/buildings.md#house) | 🏠 housing (rent) |
| 📦 [**warehouse**](../reference/buildings.md#warehouse) | nothing: commercial storage ([feature stockpiling](../features/stockpiling.md)) |

Each building type has, per region:

- a count of operational **buildings** (continental-scale complexes), plus fractional construction progress, **derelicts**, wear, and repair progress ([feature buildings](../features/buildings.md));
- a **unit capacity**: output units/week per building at 2026 technology (`T_production = 1`);
- a **recipe** per output: inputs per unit of output, including knowledge and manual work;
- a **build cost** in construction points per unit of capacity (`unit_build_cost = unit_capacity × build_cost` per building);
- a weekly **depreciation** rate (which sets weekly maintenance needs and derelict decay).

All buildings belong to the region's owners. The factory chooses its mix by margins, and also makes more of what other producers are short of (see [Owners' decisions](owners.md#factory-output-mix)). The service hub isn't in the original sector list; it stands for retail, hospitality, finance, education and so on, where most human jobs are ([decision 1](../design/decisions.md)).

## How much gets produced
1. **Planned output** per line = `buildings × unit_capacity × utilization × mix × building_efficiency × automation_throughput` (the mix only matters for the factory). Owners set utilization and the mix (see [Owners' decisions](owners.md)).
2. **Limits:** each line is limited by its scarcest input. Output tightens monotonically across passes until every active line receives all of its material inputs and labor (no line produces beyond delivered inputs; [decision 99](../design/decisions.md)). Planned input fill (`producer_fill.*`) and planned labor demand (`labor_fill.*`) are still measured before the cut so bottlenecks send signals to factory mix, wages, and machine building.
3. Production technology lowers every non-labor input by `T_production^−0.3` and increases output per building by `T_production^production_capacity_exp` (see [Technology](technology.md)).

## Building, maintenance, and derelicts
Owners reserve construction spending for **maintenance** first (`buildings × unit_build_cost × depreciation` construction points per week), then allocate remaining investment across building types and robots by ROI. Delivered construction points cover maintenance first; any shortfall accumulates as wear and moves whole buildings into **derelicts** (which produce nothing and require no maintenance). Leftover construction points repair derelicts first at 30% of full build cost, then advance new construction (`build_progress`), bringing new buildings online in whole-building steps. Unrepaired derelicts decay at the building's normal depreciation rate. Robot investment buys robot bodies instead, which become robots ([Pops](pops.md#agents-and-robots)).

## Storage and warehouses
Every operational building also stores goods: `storage_per_building` units of any storable good ([feature stockpiling](../features/stockpiling.md), [Goods](goods.md#stocks-and-storage)).

- Houses give **household** storage (pantries).
- Every other building gives on-site **commercial** storage.
- **Warehouses** are buildings that only store (20 units each). They are built, maintained, fall derelict and are repaired like any other building.
- Owners build the warehouses storage needs first, right after maintenance and before ranking other investments by return: their target is enough warehouses for commercial storage to be 75% full (`stockpiling.warehouse_target_fill`, [feature owner-investment](../features/owner-investment.md)).
- Derelict buildings store nothing. When storage falls below what is held, nothing is thrown away, but nothing new is stored until there is room.
