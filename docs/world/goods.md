# Goods and markets

Goods are defined in `data/goods.yaml`; see the [goods reference](../reference/goods.md) for the full list.

| Goods | Market | Used for |
|---|---|---|
| 🍞 food, 🪨 raw_materials, 💾 chips, 👕 clothing, 🧺 household_goods, 💎 luxury_goods, ⚙️ machines, 🦾 robot_bodies | **global**: one world price | consumption, production inputs, agent and robot running costs, investment |
| ⚡ energy | **regional grid** | power plants supply local households, production and machine upkeep |
| 🖥️ compute | **global digital service** | data centres use local power and sell worldwide without freight |
| 🏬 services, 🏥 health_care, 🏠 housing, 🏗️ construction_points | **regional**: a price per region | consumption, public spending, investment (construction) |
| 💼 knowledge_work, 🔧 manual_work, 🔬 research_work | a **wage** per region | labor inputs (see [Labor](labor.md)) |

Agents sell knowledge work in any region from one worldwide pool, so knowledge work behaves almost like a global market even though each region has its own wage.

## Who buys what, and who gets served first
Demand for a good is the sum of households' baskets, production inputs, public spending, investment, R&D compute, and agent and robot running costs.

**Producers get their inputs first**, together with the **running needs of agents and robots** (compute, energy, machines). Households, the government and investment share whatever is left. A surge in household demand therefore leaves shoppers short instead of shutting factories down or switching machines off ([decisions 14 and 19](../design/decisions.md)). Unsold output of a storable good goes into stock while there is room (below); the rest is lost.

The `producer_fill.<good>` indicators compare available supply with the inputs needed for planned production at the available staffing level, including machine upkeep. Values below one identify material bottlenecks even after factories cut output to match deliveries.

## Stocks and storage
Eight goods are **storable** (`storable: true` in `data/goods.yaml`): food, clothing, household goods, luxury goods, raw materials, chips, machines and robot bodies ([feature stockpiling](../features/stockpiling.md)). Everything else is made and used in the same week.

- **Storage.** Each region has two pools of storage, counted in units of any storable good:
    - *commercial* storage: warehouses, plus on-site storage at its other buildings;
    - *household* storage: its houses, shared between the pops by their share of the housing.
  Every building type has a `storage_per_building` ([Buildings](buildings.md#storage-and-warehouses)).
- **Robots live in storage.** The whole robot fleet, in service or idle, is owners' stock of robot bodies and takes commercial storage, like people need housing: 1,000 units a robot (`robots.storage_per_robot`), however cheap bodies get. Owners buy only robots that fit in the free room, robots keep their place before goods deposits, and robots without room wear out at 2% a week instead of 0.2% ([feature stockpiling](../features/stockpiling.md)).
- **Owners' stocks** (`stock_comm.<good>`):
    - Owners aim to hold a few weeks of the region's use of each good (`target_weeks_comm`).
    - Below that, they buy a tenth of the gap a week. They don't buy while the good was short last week.
    - Output nobody bought is stored, up to twice the target and while there is room.
- **Selling from stock.** Stocks are sold in three ways:
    - Stock above target first covers the region's own imports, with no import surcharge.
    - When the world market is short of a good, each region draws its stock, below target too, to cover its own buyers' share of the shortage.
    - Stock still above target is then offered to the world.
  Stock sold is ordinary supply at the market price, so it counts in `net_exports.<good>`.
- **Household pantries** (`stock_hh.<good>`, food, clothing, household goods and luxury goods):
    - Each pop keeps a few weeks of its normal consumption (`target_weeks_hh`). It refills its pantry out of its budget only while it isn't short.
    - It draws on the pantry when the shops run short or its budget falls below its normal consumption (lost hours, a price rise). The pantry softens hardship for a few weeks.
- **Spoilage.** A share of every stock is lost each week (`spoilage`): food 2.5%, manufactured goods 0.3–0.4%, raw materials, machines and robot bodies nothing.
- **Robot bodies.** Idle robot bodies are owners' stock of `robot_bodies`. They take storage space and don't wear out ([Pops](pops.md#agents-and-robots)).

`stock_weeks.<good>` is how many weeks of the region's normal use is held, and the **Goods** tab shows all of it. With `stockpiling.enabled: false` in `data/params.yaml`, nothing is stored and the game runs as before stockpiling.

## Prices
Each week every price moves towards balancing its market:

```
p ← p · (1 + 0.04 · clip((D − S) / S, −0.3, +0.3))
```

per world market (global goods) or per region (regional goods). The speed and the clip are in `data/params.yaml` (`prices.eta`, `prices.clip`).

## Import surcharge
Buyers of a globally traded physical good pay

```
p · (1 + 0.03 · import share · average distance)
```

where the import share is how much of the region's demand it doesn't produce itself, and the distance comes from `data/regions.yaml`. The surcharge is income for the importing region's owners (logistics), so no money disappears ([decision 7](../design/decisions.md)).

## Trade
Nine goods trade globally (`scope: global` in `data/goods.yaml`), including food, raw materials, chips, compute, clothing, household goods, luxury goods, machines and robot bodies. Each region starts with power generation calibrated to its own demand. Electricity, services, health care, housing and construction stay in their region.

A region's **trade** in a good is what it sells to the world market minus what it receives from it ([feature industry-and-trade-view](../features/industry-and-trade-view.md)): more sold, it **exports** the difference; less, it **imports** it. Values are at world prices; physical imports also pay the surcharge above. The world market is one pool, so only **net** trade is known: a region either exports or imports each good, never both. Indicators: `exports`, `imports`, `trade_balance` and `net_exports.<good>`. In 2026 every region's trade balances within about 6% (owners' stocks are traded too).

## Consumer prices and inflation
`cpi` is the price of the basic and everyday basket against 2026 (1.0 = 2026 prices). `inflation` compares it with 52 weeks earlier. Machines make goods cheaper to produce, but prices also depend on demand: in the baseline they fall to about 0.6–0.8 of 2026 in the 2040s and swing from year to year.

## Real output
Because one unit of every good is worth 1 credit at 2026 prices, counting the final goods actually delivered gives **GDP at 2026 prices**: `real_gdp`, and `real_consumption` for households' part. When prices fall, `gdp` falls with them even if as much is made; `real_gdp` doesn't.
