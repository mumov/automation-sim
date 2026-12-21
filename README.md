# Automation Sim

An economic simulation of 2026–2050 in which human work is taken over by AI agents and robots. You (and an AI agent) steer government policy and watch what happens. It runs on a Steam Deck and is played in a browser on the local network.

- **Wiki:** how the game works, served by the game at `/wiki` (`http://steamdeck.local:8080/wiki`). Source in [docs/](docs/); reference pages are generated from `data/`. The code and `data/` are the source of truth; the wiki explains them.
- **Vision** explores [possible directions for the simulation](docs/vision/index.md). These ideas can change as we learn.
- **Changes:** every change in behaviour starts as a feature document in [docs/features/](docs/features/) (one per feature, named for it; see `_template.md` and [the process](docs/dev/features-process.md)).

## Run
```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn server.app:app --host 0.0.0.0 --port 8080   # then open http://localhost:8080
.venv/bin/python -m pytest                                    # tests
.venv/bin/python -m sim.run --out out/baseline                # headless 2026–2050 run with CSV and plots
.venv/bin/python tools/gen_docs.py && .venv/bin/mkdocs build  # build the wiki into site/ (served at /wiki)
```

## Deploy to the Steam Deck
Commit, then `./deploy.sh`: it pushes to the Deck's checkout (`~/automation-sim`), builds the wiki there and restarts `automation-sim.service` (see `deploy/`).
