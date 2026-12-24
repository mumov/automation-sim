# API

The dashboard and the AI agent use the same HTTP + WebSocket API on port 8080. FastAPI also serves interactive documentation of every endpoint at `/docs`; the [generated endpoint list](../reference/api.md) is built from the same routes.

- Errors are HTTP **400** (bad request, e.g. a lever out of range) or **404** (unknown region or metric), with a `detail` message.
- Most responses include a short `summary` text, so an agent can read the state without parsing every number.
- Region ids are the ids in `data/regions.yaml` (`north_america`, `europe`, …); `GET /api/state/regions` lists them.

## State

| Endpoint | Returns |
|---|---|
| `GET /api/state/overview?region=` | headline numbers and a summary text, for the world or one region |
| `GET /api/state/budget?region=` | weekly regional budget or world totals. The `metrics` object gives itemized tax receipts, `gov_requested.*` and `gov_actual.*` spending, balance, financing flows, treasury and debt stocks, and `debt_to_gdp`. Flows are in bn credits per week, stocks in bn credits. `itemized_flows_available` is false before any week has recorded itemized accounting. `financing_active` indicates whether bond and reserve financing applies. |
| `GET /api/state/map` | per-region summary for the map, including `buildings`, `under_construction`, and `derelicts` per building type |
| `GET /api/state/regions` | region ids and names |
| `GET /api/state/regions/{region}` | pops, automation, labor (one entry per kind of work: demand, machines' and humans' jobs, capability, wage), industries (with discrete `buildings`, `under_construction`, `derelicts`, `repair_progress`, `unit_capacity`, `building_efficiency`, `maintenance_fill`, effective `capacity` (null for warehouses), `storage_per_building`, `storage` and `storage_kind`, jobs per kind of work, and `output_value` at this week's prices, also per good), prices, government, levers, and `trade`: exports, imports, balance, and per traded good its direction, quantity, value and share of the region's production or use (imports also with the surcharge), plus `storage` (commercial and household capacity and use) and `goods_stock` (as in `/api/state/goods`) |
| `GET /api/state/trade` | every region's `trade` (as above) and `output` (what it makes, by industry and good, at this week's prices), for the world view |
| `GET /api/state/pops?region=` | every pop (humans, and machines by role: `agentic_<pop>` / `robotic_<pop>` with the `role` work they do, agent roles with `machine.working_m` and `working_share`) in one record format, each with the `headcount_metric` that charts its size, plus `idle_robot_bodies_m` (capital, not a pop); human pops have `age_groups` (`children_m`, `working_age_m`, `retired_m`), `going_without` and `going_without_severe`, and worker pops an `hours` field with the shares of their time `offered`, `worked` and `unsold`, and the agreed and expected full-week wage |
| `GET /api/state/investment[?region=]` | owners' investment plan this week ([feature owner-investment](../features/owner-investment.md)): per region every option in funding order with return, hurdle, target, stock, wanted and funded spending; for the world the share of each region's wanted spending funded per option |
| `GET /api/state/markets` | prices, supply, demand, and per good `storable`, `stock` and `stock_weeks` |
| `GET /api/state/goods` | stocks of storable goods: world `storage` (commercial and household capacity, use and fill), `goods` (per good its commercial and household stock, target weeks, weeks of cover, spoilage and this week's `flows_week`; `robot_bodies` adds `robots`, active and idle), and `regions` with each region's storage and stocks |

## History and events

| Endpoint | Returns |
|---|---|
| `GET /api/metrics` | the names of all [indicators](../indicators.md) |
| `GET /api/history?metric=&region=&from=&to=&points=` | one indicator over time (down-sampled to `points`) |
| `GET /api/history/multi?metrics=a,b&region=&points=` | several indicators at once |
| `GET /api/events?since=&limit=` | the event log |
| `GET /api/briefing?since=` | what changed since a given week: meant for agents |
| `GET /api/rules` | the model rules as plain text, generated from the data files |
| `GET /api/report?resolution=` | the run report: everything about the game so far in one Markdown file (policy, lever changes, automatic checks, events, every indicator for every region, the model rules). `resolution` = `year` (default, about 300 KB for a full game), `quarter`, `month` or `week` (about 15 MB). See [feature run-report](../features/run-report.md) |
| `GET /api/report.json?resolution=` | the same report as JSON |

## Actions

| Endpoint | Body | Does |
|---|---|---|
| `GET /api/levers` | | current lever values, ranges and overrides; `income_tax` also has `tax_auto`, `tax_scale` and the `effective` rates actually charged, per region |
| `POST /api/levers` | `{changes: [{lever, value, key?, region?}]}` | changes levers from next week; `value: null` removes a regional override |
| `POST /api/tax_mode` | `{auto, region?}` | switches income tax between automatic (the government scales the rates to balance its budget) and manual (the rates you set are charged as they are), for one region or all; see [feature government](../features/government.md) |
| `GET /api/time` | | date, week, whether time is running, speed and the available speeds |
| `POST /api/time` | `{action: pause\|resume\|speed\|advance, value}` | controls the clock |
| `POST /api/new` | `{seed, scenario?}` | starts a new game (for everyone); `scenario` is a start-of-game scenario from `data/params.yaml` (`empire_builders`, `philanthropists`, `insatiable_owners`; none = default), see [feature owner-spending](../features/owner-spending.md) |
| `GET /api/version` | | the code version this server runs: `commit`, `date`, `modified`, `label` and `started_at`, read when the server started |
| `POST /api/restart` | | restarts the server process with the code now on disk and a new game from 2026 (for everyone; the game in memory is lost). 409 if uvicorn didn't start the server |

## Live updates
`WS /ws` sends JSON messages: `time`, `tick`, `levers`, `new_game`, `finished` and `restarting`. The dashboard refreshes from them; on `restarting` it waits for the server to come back and reloads the page.

## MCP for the agent (planned, milestone 5)
Same concepts as REST: `get_briefing`, `get_overview`, `get_region`, `get_pops`, `get_markets`, `get_history`, `get_levers` / `set_levers`, time control, `get_rules`, and these wiki pages. Every response is compact JSON with a short `summary`. Open decisions: a shared or a separate game for the agent, whether it may advance time, and how the agent's service connects.
