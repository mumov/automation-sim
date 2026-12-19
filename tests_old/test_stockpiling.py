"""Step definitions for tests/features/stockpiling.feature (pytest-bdd, feature stockpiling)."""

import numpy as np
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from server import views
from sim import Config, World
from sim.config import K

scenarios("features/stockpiling.feature")

STOCK_ATTRS = ("stock_comm", "stock_hh", "use_s", "cons_s", "hh_drawn", "hh_short", "house_share")


@pytest.fixture
def ctx():
    return {}


# ------------------------------------------------------------------ given
@given("a newly calibrated 2026 world")
def calibrated_world(cfg, ctx):
    ctx["world"] = World(cfg, warmup=False)


@given("a new world starting in 2026")
def new_world(make_world, ctx):
    ctx["world"] = make_world()


@given("the 2026 to 2050 baseline simulation")
def baseline_sim(baseline, ctx):
    ctx["world"] = baseline


@given("a calibrated world with stockpiling switched off")
def world_stock_off(ctx):
    c = Config()
    c.params["stockpiling"]["enabled"] = False
    c._load_stockpiling()
    ctx["world"] = World(c)


# ------------------------------------------------------------------ when
@when(parsers.re(r"the simulation runs for (?P<weeks>\d+) weeks?"))
def run_weeks(ctx, weeks):
    for _ in range(int(weeks)):
        ctx["world"].step()


@when("a region's commercial storage is filled above capacity and the simulation runs for 1 week")
def fill_storage(cfg, ctx):
    w = ctx["world"]
    r = 0
    cap = w._storage()["comm"][r]
    trade = cfg.stock_trade
    used_other = w.stock_comm[r, cfg.storable & ~trade].sum()
    held = w.stock_comm[r, trade]
    w.stock_comm[r, trade] = held * (1.2 * cap - used_other) / held.sum()   # over full, as after buildings fall derelict
    ctx["r"], ctx["before"] = r, w.stock_comm[r].copy()
    w.step()


@when(parsers.parse('manual workers in "{region}" lose most of their income for 1 week'))
def income_drop(cfg, ctx, region):
    w = ctx["world"]
    r, k = cfg.ri[region], cfg.pop_types.index("manual_workers")
    w.inc_s[r, k] *= 0.3
    w.M_pop[r, k] = 0.0
    ctx["r"], ctx["k"] = r, k
    w.step()


@when("most of the world's farms fall derelict and the simulation runs for 1 week")
def farms_fall(cfg, ctx):
    w = ctx["world"]
    b = cfg.buildings.index("farm")
    fell = w.buildings[:, b] * 3 // 4
    w.buildings[:, b] -= fell
    w.derelicts[:, b] += fell
    w.cap = w.buildings * cfg.unit_capacity[None, :]
    ctx["food_before"] = w.stock_comm[:, cfg.gi["food"]].sum()
    w.step()


@when("half of each region's robots are idle and the simulation runs for 1 week")
def idle_robots(cfg, ctx):
    w = ctx["world"]
    w.robots = w.robots * 2.0          # the extra bodies find no work this week
    ctx["robots_before"] = w.robots.copy()
    w.step()


@when("commercial storage is emptier than target in one region and fuller in another")
def set_fill(cfg, ctx):
    w = ctx["world"]
    cap = w._storage()["comm"]
    full, empty = 0, 1
    trade = cfg.stock_trade
    rest = w._robot_space()
    for r, fill in ((full, 1.0), (empty, 0.2)):
        held = w.stock_comm[r, trade]
        w.stock_comm[r, trade] = held * max(fill * cap[r] - rest[r], 0) / held.sum()
    ctx["full"], ctx["empty"] = full, empty
    w.step()


# ------------------------------------------------------------------ then
@then("only the eight storable goods are held and households hold only the four consumer goods")
def check_storable(cfg, ctx):
    w = ctx["world"]
    assert sorted(np.array(cfg.goods)[cfg.storable]) == sorted(
        ["food", "clothing", "household_goods", "luxury_goods", "raw_materials", "chips", "machines", "robot_bodies"])
    assert sorted(np.array(cfg.goods)[cfg.pantry]) == sorted(["food", "clothing", "household_goods", "luxury_goods"])
    assert (w.stock_comm[:, ~cfg.storable] == 0).all() and (w.stock_hh[:, :, ~cfg.pantry] == 0).all()
    assert (w.stock_comm[:, cfg.stock_trade] > 0).all() and (w.stock_hh[:, :, cfg.pantry].sum(1) > 0).all()


@then("every region has warehouses and commercial storage starts about 70% full")
def check_warehouses(cfg, ctx):
    w = ctx["world"]
    assert (w.cap[:, cfg.warehouse_b] > 0).all()
    fill = w._comm_used() / w._storage(frozen=True)["comm"]
    assert (fill <= cfg.stock["init_fill"] + 0.02).all() and (fill > cfg.stock["init_fill"] - 0.1).all(), fill


@then("pantries fit within each pop's share of household storage")
def check_pantries_fit(ctx):
    w = ctx["world"]
    cap_pop = w._hh_cap_pop(w._storage(frozen=True)["hh"])
    assert (w.stock_hh.sum(-1) <= cap_pop * (1 + 1e-9)).all()


@then("stocks are never negative and non-storable goods are never held")
def check_nonneg(cfg, ctx):
    w = ctx["world"]
    for name, series in w.history.items():
        if name.startswith(("stock_comm.", "stock_hh.", "storage_")):
            assert np.nanmin(np.array(series)) >= -1e-9, name
    assert (w.stock_comm >= 0).all() and (w.stock_hh >= 0).all()
    assert (w.stock_comm[:, ~cfg.storable] == 0).all() and (w.stock_hh[:, :, ~cfg.pantry] == 0).all()


@then("the whole robot fleet is always the owners' robot_bodies stock and the fleet is in service plus idle")
def check_robot_identity(cfg, ctx):
    w = ctx["world"]
    rb = cfg.rb_good
    np.testing.assert_allclose(w.stock_comm[:, rb], w.robots * w.body_cost * K, rtol=1e-12)
    fleet = np.array(w.history["robots"])[:, :cfg.R]
    on = np.array(w.history["robots_deployed"])[:, :cfg.R]
    idle = np.array(w.history["robots_idle"])[:, :cfg.R]
    # idle = the fleet after this week's wear beyond the robots that worked this week
    np.testing.assert_allclose(idle, np.maximum(fleet - on, 0), rtol=1e-9, atol=1e-12)


@then("commercial storage stays at or below about full in every region")
def check_storage_bound(cfg, ctx):
    w = ctx["world"]
    used = np.array(w.history["storage_comm_used"])[:, :cfg.R]
    cap = np.array(w.history["storage_comm_cap"])[:, :cfg.R]
    assert (used <= cap * 1.05).all(), (used / cap).max()


@then("weeks of cover stay within a sane range for every storable good")
def check_weeks(cfg, ctx):
    w = ctx["world"]
    for g in np.array(cfg.goods)[cfg.stock_trade]:
        wk = w.series(f"stock_weeks.{g}")
        assert (wk >= 0).all() and wk.max() < 4 * (cfg.target_weeks_comm[cfg.gi[g]] + cfg.target_weeks_hh[cfg.gi[g]]), g


@then("that region's commercial stocks of traded goods do not grow")
def check_no_deposit(cfg, ctx):
    w = ctx["world"]
    r, trade = ctx["r"], cfg.stock_trade
    assert (w.stock_comm[r, trade] <= ctx["before"][trade] + 1e-12).all()
    f = w.last["stock_flows"]
    assert f["stored"][r, trade].sum() == 0 and f["restocked"][r, trade].sum() == 0


@then("they draw on their pantries and consume more than they buy of the storable consumer goods")
def check_pantry_draw(cfg, ctx):
    w = ctx["world"]
    r, k = ctx["r"], ctx["k"]
    f = w.last["stock_flows"]
    pan = cfg.pantry
    assert f["hh_drawn"][r, k, pan].sum() > 0
    assert f["hh_restocked"][r, k, pan].sum() == pytest.approx(0.0, abs=1e-12)
    assert f["hh_consumed"][r, k, pan].sum() > f["hh_bought"][r, k, pan].sum()


@then("owners sell food from their stocks and food stocks fall")
def check_release(cfg, ctx):
    w = ctx["world"]
    g = cfg.gi["food"]
    assert w.last["stock_flows"]["sold"][:, g].sum() > 0
    assert w.stock_comm[:, g].sum() < ctx["food_before"]


@then("money is conserved on every tick")
def check_money(ctx):
    w = ctx["world"]
    assert np.abs(w.series("money_check")).max() < w.money0 * 1e-9


@then("commercial food stocks lost their spoilage share and raw materials lost none")
def check_spoilage(cfg, ctx):
    w = ctx["world"]
    f = w.last["stock_flows"]
    food, raw = cfg.gi["food"], cfg.gi["raw_materials"]
    rate = cfg.spoilage[food]
    assert rate > 0
    np.testing.assert_allclose(f["spoiled"][:, food], (w.stock_comm[:, food] + f["spoiled"][:, food]) * rate, rtol=1e-9)
    assert (f["spoiled"][:, raw] == 0).all()
    assert (f["hh_spoiled"][:, :, food] > 0).any()


@then("the robot fleet loses the retire rate of the robots at work and the unhoused wear of the robots without room")
def check_robot_wear(cfg, ctx):
    w = ctx["world"]
    L = w.last
    grb = cfg.gi["robot_bodies"]
    before = ctx["robots_before"]
    act = np.minimum(L["lab"]["robots_dep"], before)
    assert (before - act > 0).any()                                     # some robots were idle
    new = L["rb_val"] / L["pb"][:, grb] * L["F"][:, grb] / (w.body_cost * K)
    stored = L["stock_flows"]["stored"][:, grb] / (w.body_cost * K)
    idle_wear = cfg.stock["idle_robot_wear"]
    unh = np.clip(before - w._storage()["comm"] / (w.body_cost * K), 0, before)
    np.testing.assert_allclose(w.rob_unhoused, unh)
    housed = 1 - unh / before
    expected = (before - housed * (act * cfg.tech["robots"]["retire_rate"] + (before - act) * idle_wear)
                - unh * cfg.tech["robots"]["unhoused_wear"] + new + stored)
    np.testing.assert_allclose(w.robots, expected, rtol=1e-12)


@then("the fuller region's warehouses get what owners want for them before any other option, and the emptier region wants none")
def warehouses_first(cfg, ctx):
    w = ctx["world"]
    p = w.inv_plan
    wb = cfg.warehouse_b
    full, empty = ctx["full"], ctx["empty"]
    assert p["want"][full, wb] > 0
    assert p["funded"][full, wb] == pytest.approx(min(p["want"][full, wb], p["budget"][full]), rel=1e-9)
    assert p["want"][empty, wb] == 0


@then("only robot bodies are held and there are no warehouses")
def check_off(cfg, ctx):
    w = ctx["world"]
    assert not cfg.stock_on or not w.cfg.stock_on
    assert (w.stock_comm[:, cfg.stock_trade] == 0).all() and (w.stock_hh == 0).all()
    assert (w.buildings[:, cfg.warehouse_b] == 0).all() and (w.build_progress[:, cfg.warehouse_b] == 0).all()
    assert (w.stock_comm[:, cfg.rb_good] >= 0).all()


@then("region detail shows storage and the stock of every storable good with robot bodies split into in service and idle")
def check_region_view(cfg, ctx):
    w = ctx["world"]
    d = views.region_detail(w, "north_america")
    st = d["storage"]
    assert st["commercial"]["capacity"] == pytest.approx(st["commercial"]["warehouses"] + st["commercial"]["on_site"], rel=1e-3)
    assert 0 < st["commercial"]["fill"] < 1.1 and 0 < st["household"]["fill"] < 1.1
    goods = {g["good"]: g for g in d["goods_stock"]}
    assert set(goods) == set(np.array(cfg.goods)[cfg.storable])
    assert set(goods["food"]["household_by_pop"]) == set(cfg.pop_types)
    assert {"stored", "restocked", "sold", "spoiled", "household_drawn", "net"} <= set(goods["food"]["flows_week"])
    rb = goods["robot_bodies"]["robots"]
    assert rb["active_m"] + rb["idle_m"] == pytest.approx(rb["total_m"], rel=1e-3, abs=2e-3)   # each rounded to 0.001
    wh = next(i for i in d["industries"] if i["building"] == "warehouse")
    assert wh["storage"] > 0 and wh["capacity"] is None and wh["outputs"] == []


@then("the goods view shows world stockpiles and every region's storage fill")
def check_goods_view(cfg, ctx):
    g = views.goods(ctx["world"])
    assert len(g["regions"]) == cfg.R and len(g["goods"]) == int(cfg.storable.sum())
    for r in g["regions"]:
        assert r["storage"]["commercial"]["fill"] is not None
    food = next(x for x in g["goods"] if x["good"] == "food")
    assert food["weeks_of_cover"] > 0


@then("the markets view shows weeks of stock for storable goods")
def check_markets(cfg, ctx):
    m = views.markets(ctx["world"])
    for row in m["goods"]:
        if row["storable"]:
            assert row["stock_weeks"] is not None, row["good"]
        else:
            assert "stock_weeks" not in row


@then("stock indicators are recorded in history")
def check_indicators(cfg, ctx):
    h = ctx["world"].history
    for g in np.array(cfg.goods)[cfg.storable]:
        assert f"stock_comm.{g}" in h and f"stock_weeks.{g}" in h
    for g in np.array(cfg.goods)[cfg.pantry]:
        assert f"stock_hh.{g}" in h
    for k in ("storage_comm_cap", "storage_comm_used", "storage_hh_cap", "storage_hh_used", "buildings.warehouse"):
        assert k in h
