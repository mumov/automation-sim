"""HTTP + WebSocket API and static dashboard.

Run:  .venv/bin/uvicorn server.app:app --host 0.0.0.0 --port 8080
"""
from __future__ import annotations

import asyncio
import datetime as dt
import os
import re
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from sim import LeverError, report
from sim.version import version_info

from . import views
from .game import Game, GameError

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
WIKI_DIR = Path(__file__).resolve().parent.parent / "site"   # built by mkdocs (see docs/dev/running.md)
game: Game | None = None
# The version of the code this process runs, read once at startup: later changes to the checkout
# don't change what is running until the server restarts.
VERSION = {**version_info(), "started_at": dt.datetime.now().astimezone().isoformat(timespec="seconds")}
BOOT_ID = str(int(dt.datetime.now().timestamp()))
RESTART_DELAY = 0.5   # seconds: lets the response and the "restarting" message go out first


@asynccontextmanager
async def lifespan(app: FastAPI):
    global game
    game = Game()
    game.start_clock()
    yield


app = FastAPI(title="Automation Sim", version="0.1", lifespan=lifespan)


def _region(region: str | None):
    if region is not None and region not in game.cfg.ri:
        raise HTTPException(404, f"unknown region '{region}'. Regions: {', '.join(game.cfg.regions)}")
    return region


def _err(e: Exception):
    raise HTTPException(400, str(e))


# ------------------------------------------------------------------ state
@app.get("/api/state/overview")
async def overview(region: str | None = None):
    return views.overview(game.world, _region(region))


@app.get("/api/state/budget")
async def budget(region: str | None = None):
    return views.budget(game.world, _region(region))


@app.get("/api/state/regions")
async def regions():
    c = game.cfg
    return [{"id": r, "name": n} for r, n in zip(c.regions, c.region_names)]


@app.get("/api/state/map")
async def map_state():
    return views.regions_summary(game.world)


@app.get("/api/state/regions/{region}")
async def region_detail(region: str):
    return views.region_detail(game.world, _region(region))


@app.get("/api/state/pops")
async def pops(region: str | None = None):
    """Every pop (owners, knowledge/manual workers, agents, robots) in one record format."""
    return views.pops(game.world, _region(region))


@app.get("/api/state/trade")
async def trade():
    """Every region's net trade in the goods traded on the world market, and what it makes."""
    return views.trade(game.world)


@app.get("/api/state/investment")
async def investment(region: str | None = None):
    """Owners' investment plan this week (feature owner-investment): per region, every option in funding
    order with its return, hurdle, target, stock and wanted vs. funded spending; for the world, the
    share of each region's wanted spending that was funded."""
    return views.investment(game.world, _region(region))


@app.get("/api/state/goods")
async def goods():
    """Stocks of storable goods: world totals and weeks of cover, and each region's reserves and storage fill."""
    return views.goods(game.world)


@app.get("/api/state/markets")
async def markets():
    return views.markets(game.world)


@app.get("/api/metrics")
async def metrics():
    return views.metric_list(game.world)


@app.get("/api/history")
async def history(metric: str, region: str | None = None, start: int = Query(0, alias="from"),
                  end: int | None = Query(None, alias="to"), points: int = Query(200, ge=2, le=2000)):
    try:
        return views.history(game.world, metric, _region(region), start, end, points)
    except KeyError:
        raise HTTPException(404, f"unknown metric '{metric}' (see /api/metrics)")


@app.get("/api/history/multi")
async def history_multi(metrics: str, region: str | None = None, points: int = Query(200, ge=2, le=2000)):
    names = [m for m in metrics.split(",") if m]
    missing = [m for m in names if m not in game.world.history]
    if missing and game.world.history.get("gdp"):
        raise HTTPException(404, f"unknown metrics {missing} (see /api/metrics)")
    names = [m for m in names if m in game.world.history]
    return views.history_multi(game.world, names, _region(region), points)


@app.get("/api/events")
async def events(since: int = 0, limit: int = Query(100, ge=1, le=1000)):
    return views.events(game.world, since, limit)


@app.get("/api/briefing")
async def briefing(since: int | None = None):
    return views.briefing(game.world, since)


# ------------------------------------------------------------------ run report (feature run-report)
def _report(resolution: str):
    if resolution not in report.RESOLUTIONS:
        raise HTTPException(400, f"resolution must be one of {', '.join(report.RESOLUTIONS)}")
    return report.build(game.world, resolution)


def _attachment(ext: str) -> dict:
    return {"Content-Disposition": f'attachment; filename="automation-sim-{game.world.date.isoformat()}.{ext}"'}


@app.get("/api/report", response_class=PlainTextResponse)
async def run_report(resolution: str = "year"):
    """Everything about the game so far as one Markdown file: policy, checks, events, every indicator for
    every region (yearly by default; resolution = year, quarter, month or week) and the model rules."""
    return PlainTextResponse(report.to_markdown(_report(resolution)), media_type="text/markdown; charset=utf-8",
                             headers=_attachment("md"))


@app.get("/api/report.json")
async def run_report_json(resolution: str = "year"):
    """The run report as JSON (same content as /api/report)."""
    return JSONResponse(_report(resolution), headers=_attachment("json"))


@app.get("/api/rules", response_class=PlainTextResponse)
async def rules():
    return game.cfg.rules_text()


# ------------------------------------------------------------------ levers
class LeverChanges(BaseModel):
    changes: list[dict]


class TaxMode(BaseModel):
    auto: bool
    region: str | None = None


@app.get("/api/levers")
async def get_levers():
    return game.world.describe_levers()


@app.post("/api/levers")
async def set_levers(body: LeverChanges):
    try:
        return await game.set_levers(body.changes)
    except (GameError, LeverError) as e:
        _err(e)


@app.post("/api/tax_mode")
async def set_tax_mode(body: TaxMode):
    try:
        return await game.set_tax_mode(body.auto, body.region)
    except (GameError, LeverError) as e:
        _err(e)


# ------------------------------------------------------------------ time
class TimeAction(BaseModel):
    action: str
    value: int | None = None


@app.get("/api/time")
async def get_time():
    return game.time_info()


@app.post("/api/time")
async def time_action(body: TimeAction):
    try:
        return await game.time_action(body.action, body.value)
    except GameError as e:
        _err(e)


# ------------------------------------------------------------------ sessions
class NewGame(BaseModel):
    seed: int = 1
    scenario: str | None = None     # feature owner-spending: a key of params.yaml `scenarios`, or none for the default


@app.post("/api/new")
async def new_game(body: NewGame):
    if body.scenario and body.scenario not in game.cfg.scenarios:
        raise HTTPException(400, f"unknown scenario {body.scenario}")
    return await game.new_game(body.seed, body.scenario)


# ------------------------------------------------------------------ server
@app.get("/api/version")
async def version():
    """The code version this server runs (git commit and date) and when it started."""
    return VERSION


def _restart_argv() -> list[str] | None:
    """The command that started this server, to run again; None if uvicorn didn't start it (e.g. tests)."""
    if Path(sys.argv[0]).name == "uvicorn" or sys.argv[0].endswith(os.path.join("uvicorn", "__main__.py")):
        return [sys.executable, "-m", "uvicorn", *sys.argv[1:]]
    return None


def _exec(argv: list[str]):
    sys.stdout.flush()
    sys.stderr.flush()
    os.execv(argv[0], argv)


def _schedule_restart(argv: list[str]):
    asyncio.get_running_loop().call_later(RESTART_DELAY, _exec, argv)


@app.post("/api/restart")
async def restart():
    """Restarts the server process with the code now on disk. The game in memory is lost."""
    argv = _restart_argv()
    if argv is None:
        raise HTTPException(409, "this server wasn't started by uvicorn, so it can't restart itself")
    game.running = False
    game._publish({"type": "restarting", "version": VERSION})
    _schedule_restart(argv)
    return {"ok": True, "version": VERSION}


# ------------------------------------------------------------------ live updates
@app.websocket("/ws")
async def ws(socket: WebSocket):
    await socket.accept()
    q = game.subscribe()
    try:
        await socket.send_json(game.time_info())
        while True:
            await socket.send_json(await q.get())
    except WebSocketDisconnect:
        pass
    finally:
        game.unsubscribe(q)


# ------------------------------------------------------------------ dashboard
class _RevalidatingStaticFiles(StaticFiles):
    """Force browsers to revalidate static assets via ETag so edits and rebuilds show up immediately."""
    async def get_response(self, path: str, scope):
        resp = await super().get_response(path, scope)
        resp.headers.setdefault("Cache-Control", "no-cache")
        return resp


@app.get("/")
async def index():
    html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
    html = re.sub(r'(/static/[^"\'?]+)', rf'\1?v={BOOT_ID}', html)
    return HTMLResponse(html, headers={"Cache-Control": "no-store"})


app.mount("/static", _RevalidatingStaticFiles(directory=WEB_DIR), name="static")


# ------------------------------------------------------------------ wiki
@app.get("/wiki", include_in_schema=False)
async def wiki_root():
    return RedirectResponse("/wiki/")


if (WIKI_DIR / "index.html").exists():
    app.mount("/wiki", _RevalidatingStaticFiles(directory=WIKI_DIR, html=True), name="wiki")
else:
    @app.get("/wiki/", include_in_schema=False)
    async def wiki_missing():
        return HTMLResponse("<p>The wiki hasn't been built. Run <code>tools/gen_docs.py</code> and "
                            "<code>mkdocs build</code>, then restart the game.</p>", status_code=404)
