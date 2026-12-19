# Running, testing, deploying

## Run locally
```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn server.app:app --host 0.0.0.0 --port 8080   # then open http://localhost:8080
```

## Build the wiki
```sh
.venv/bin/python tools/gen_docs.py     # writes docs/reference/ and docs/features/
.venv/bin/mkdocs build                 # writes site/, served by the game at /wiki
.venv/bin/mkdocs serve                 # or: live preview on http://localhost:8000
```

## Tests
```sh
.venv/bin/python -m pytest                   # full suite
.venv/bin/python -m pytest -m "not slow"     # skip multi-decade runs
.venv/bin/python -m pytest -m "not calibration"  # skip checks of where the tuned baseline lands
```

Scenarios tagged `@calibration` check that the baseline tells the story it was tuned to tell (when automation takes off, how many die of hardship). They are expected to need updating when the model is rebalanced; a failure there means the story changed, not that a rule broke. The game has no saves, so features need no save or migration tests.

All test suites are written in Gherkin (`tests/features/*.feature`, run via `pytest-bdd`) and published to the wiki's [Test scenarios](../reference/scenarios.md) page so they can be read without opening code:

- `tests/features/policy.feature` (`tests/test_policy.py`): readable policy scenarios (minimum wage pulling robot research, unemployment benefits reducing hardship, automation tax slowing robots, regional agent-tax competition, phased automation tax + UBI).
- `tests/features/fiscal.feature` (`tests/test_fiscal.py`): government financing limits, weekly budget reconciliation, interest arrears and reserve loans, and `/api/state/budget`.
- `tests/features/researchers.feature` (`tests/test_researchers.py`): readable researcher scenarios (2026 calibration, regional R&D spending, research automating before office work, research output growth and downstream tech progress, and post-automation stability).
- `tests/features/sim.feature` (`tests/test_sim.py`): core simulation invariants — full run, exact money conservation, no NaN or negative values (buildings included, every week), calm start, automation takeoff, determinism, lever validation, wages and minimum-wage floor, research spillover, hardship and population dynamics, and trade balance.
- `tests/features/worker_pops.feature` (`tests/test_worker_pops.py`): data-driven worker pops (adding a new pop in YAML only), retraining rules, and capability difficulty.
- `tests/features/underemployment.feature` (`tests/test_underemployment.py`): the benefit pays for idle time like joblessness, working never pays less than the benefit while a full week's wage beats it, quitting in proportion to the benefit's lead.
- `tests/features/gig_labor_market.feature` (`tests/test_gig_labor_market.py`): rosters, the one switching rule for people and machines, rejoining and retraining, robots in service, and robots in storage.
- `tests/features/investment.feature` (`tests/test_investment.py`): owner investment by target stock — budget respected, warehouses first, best return first, hurdle, robots funded by the work they could do, unspent money kept, and the investment view.
- `tests/features/throughput.feature` (`tests/test_throughput.py`): upstream automation throughput scaling, material/labor limits, and industry view.
- `tests/features/stockpiling.feature` (`tests/test_stockpiling.py`): storable goods and storage pools, 2026 stocks and warehouses, robot bodies as stock, stock never negative and storage limits respected, money conservation, release and pantry draws in shortages, spoilage, parity with stockpiling switched off, and the Goods API.
- `tests/features/report.feature` (`tests/test_report.py`): run report Markdown/JSON generation, size cap, resolutions, and automatic checks.
- `tests/features/game.feature` (`tests/test_game.py`): game stepping, atomic lever-batch validation, and concurrent dashboard reads.
- `tests/features/server.feature` (`tests/test_server.py`): the server reports its code version (`/api/version`) and restarts itself with the same command (`/api/restart`).
- `tests/features/docs.feature` (`tests/test_docs.py`): every lever is explained on the [Levers](../playing/levers.md) page, every indicator has a description in `data/metrics.yaml` (and every description still matches an indicator), every API route is on the [API](api.md) page, and the wiki builds with `mkdocs build --strict` (no broken links, no missing pages in the navigation, and no page, such as a new feature, left out of it).

## Batch runs
```sh
.venv/bin/python -m sim.run --out out/NAME [--policy FILE]
```
writes `indicators.csv`, `events.json`, `summary.txt` and `overview.png` for a headless 2026–2050 run.

Add `--report` to also write the [run report](../features/run-report.md) as `report.md` and `report.json`, and `--resolution quarter` (or `month`, `week`) for more detail than the default yearly tables.

## Deploy to the Steam Deck
The game runs in `~/automation-sim` on the Deck, a git checkout with its own Python virtual environment, as the systemd user service `automation-sim.service` (`deploy/automation-sim.service`; restarts on failure; user lingering is enabled). Port 3000 on the Deck belongs to the agent's own dashboard.

To deploy: **commit**, then run `./deploy.sh`. It

1. pushes the commit to the Deck's checkout,
2. builds the wiki there (`gen_docs.py`, then `mkdocs build --strict`), stopping if the build fails,
3. restarts the service.

The version shown under the logo in the dashboard (and at `/api/version`) is the commit the server is running; `+modified` means the checkout had uncommitted changes when it started. To load code that is already on the Deck without deploying (e.g. after a `git pull` there), use **Restart server** in the menu.

Only committed code reaches the Deck. If `requirements.txt` changed, install the new packages into the Deck's environment first.
