# Running, testing, deploying

## Run locally
```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn server.app:app --host 0.0.0.0 --port 8080   # then open http://localhost:8080
```

## Build the wiki
```sh
.venv/bin/python tools/gen_docs.py     # writes docs/reference/ and docs/features/index.md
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

All active test suites are written in Gherkin (`tests/features/*.feature`, run via `pytest-bdd`) and published to the wiki's [Test scenarios](../reference/scenarios.md) page so they can be read without opening code. See [Testing philosophy](testing-philosophy.md) for how isolated tests are written and how legacy suites in `tests_old/` are being migrated domain by domain.

- `tests/features/money_and_transfers.feature` (`tests/test_money_and_transfers.py`): isolated money conservation and transfer ledger rules.
- `tests/features/goods_and_transfers.feature` (`tests/test_goods_and_transfers.py`): isolated goods inventory conservation and global net-export rules.
- `tests/features/population_transitions.feature` (`tests/test_population_transitions.py`): isolated population additions, removals, and cohort/group transitions.
- `tests/features/negotiated_wages.feature`: (`tests/test_negotiated_wages.py`): the wage market in isolation.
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
