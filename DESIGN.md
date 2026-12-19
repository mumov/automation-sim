# Automation Sim — design

The design document has moved into the **wiki** (`docs/`).

- **Read it in the game:** `http://steamdeck.local:8080/wiki`, or ☰ Menu → Wiki.
- **Source:** [docs/](docs/) (hand-written pages) and [mkdocs.yml](mkdocs.yml) (navigation). The reference pages are generated from `data/` by `tools/gen_docs.py`.

Where the old sections went:

| DESIGN.md draft 3 | Wiki |
|---|---|
| 1 What we are building | [Home](docs/index.md) |
| 2 Architecture, 7 Data, 9 Project layout | [Architecture](docs/dev/architecture.md) |
| 3 Model | *How the world works*: [units](docs/world/units.md), [regions](docs/world/regions.md), [goods](docs/world/goods.md), [buildings](docs/world/buildings.md), [pops](docs/world/pops.md), [needs](docs/world/needs.md), [technology](docs/world/technology.md), [levers](docs/playing/levers.md), [calibration](docs/world/calibration.md) |
| 4 The tick | [The weekly tick](docs/world/tick.md), [owners' decisions](docs/world/owners.md), [labor](docs/world/labor.md), [government](docs/world/government.md) |
| 5 API and dashboard | [API](docs/dev/api.md), [The dashboard](docs/playing/dashboard.md) |
| 6 Indicators and events | [Indicators and events](docs/indicators.md) |
| 8 Determinism and tests | [Running, testing, deploying](docs/dev/running.md) |
| 10–14 Milestones, baseline, known issues, open questions, decision log | *Design history* in [docs/design/](docs/design/) |
| 15 Documentation and change process | [Changing the game (features)](docs/dev/features-process.md) |
