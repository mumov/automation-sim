"""Step definitions for tests/features/gig_labor_market.feature (pytest-bdd, feature worker-pops)."""
import copy

import numpy as np
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from sim import LeverChange
from sim.world import K, switch_share

scenarios("features/gig_labor_market.feature")


@pytest.fixture
def ctx():
    return {}


def _best_margin(w):
    """Each region's robot margin at its best-paid physical work in the week just played (R,)."""
    lab = w.last["lab"]
    return lab["rob_best"] / lab["cost_r"] - 1


@given("the switching sensitivity from the parameters")
def sensitivity(cfg, ctx):
    ctx["s"] = cfg.params["switching"]["sensitivity"]
    ctx["cap"] = cfg.params["switching"]["max_share"]


@given("a new world starting in 2026")
def new_world(make_world, ctx):
    ctx["world"] = make_world()


@when("every region's robot fleet doubles and the simulation runs for 1 week")
def double_fleet(ctx):
    w = ctx["world"]
    ctx["on0"] = w.rob_on.copy()
    w.robots = w.robots * 2
    ctx["idle0"] = w.robots * w.compute_fill - ctx["on0"]
    w.step()
    ctx["margin"] = _best_margin(w)


@when("a 60% automation tax on robots is set and the simulation runs for 1 week")
def robot_tax(ctx):
    w = ctx["world"]
    ctx["on0"] = w.rob_on.copy()
    w.step([LeverChange("automation_tax", 0.6, key="robots")])
    ctx["margin"] = _best_margin(w)


@when("a region's commercial storage is full and the simulation runs for 1 week")
def storage_full(cfg, ctx):
    w = ctx["world"]
    r = cfg.ri["north_america"]
    trade = cfg.stock_trade
    cap = w._storage()["comm"][r]
    held = w.stock_comm[r, trade]
    w.stock_comm[r, trade] = held * (cap - w._robot_space()[r]) / held.sum()
    ctx["r"], ctx["robots0"] = r, w.robots.copy()
    w.step()


@when(parsers.re(r"the simulation runs for (?P<weeks>\d+) weeks?"))
def run_weeks(ctx, weeks):
    for _ in range(int(weeks)):
        ctx["world"].step()


@then("the share that moves is the gain times the sensitivity, capped at the weekly maximum, and nothing without a gain")
def one_rule(ctx):
    s, cap = ctx["s"], ctx["cap"]
    assert 0 < cap <= 1
    gain = np.array([-2.0, -0.1, 0.0, 0.05, cap / s, 1 / s, 3.0, np.inf])
    got = switch_share(gain, s, cap)
    np.testing.assert_allclose(got, np.minimum(s * np.maximum(gain, 0), cap))
    assert got[0] == 0 and got[-1] == cap


@then("robots in service grow by at most min(sensitivity x best margin, weekly cap) of the idle robots")
def entering_bounded(cfg, ctx):
    w = ctx["world"]
    s = cfg.params["switching"]["sensitivity"]
    grew = w.rob_on - ctx["on0"]
    bound = switch_share(ctx["margin"], s, cfg.params["switching"]["max_share"]) * ctx["idle0"]
    assert (grew <= bound * (1 + 1e-9) + 1e-12).all(), (grew, bound)


@then("in a region with idle robots and a positive margin only part of the idle robots enter")
def partly(cfg, ctx):
    w = ctx["world"]
    part = (ctx["margin"] > 0) & (ctx["idle0"] > 1e-6)
    assert part.any(), ctx["margin"]
    grew = (w.rob_on - ctx["on0"])[part]
    assert (grew > 0).all() and (grew < ctx["idle0"][part]).all()


@then("robots in service fall, but not to zero, where the tax leaves them earning more than nothing")
def leaving_gradual(ctx):
    w = ctx["world"]
    m = ctx["margin"]
    hit = (ctx["on0"] > 1e-6) & (m < 0) & (m > -1)
    assert hit.any(), m
    assert (w.rob_on[hit] < ctx["on0"][hit]).all() and (w.rob_on[hit] > 0).all()


@then("that region buys no more robots than the robots wearing out")
def purchases_fit(cfg, ctx):
    w = ctx["world"]
    r = ctx["r"]
    L = w.last
    grb = cfg.gi["robot_bodies"]
    new = L["rb_val"][r] / L["pb"][r, grb] * L["F"][r, grb] / (w.body_cost[r] * K)
    assert new <= cfg.tech["robots"]["retire_rate"] * ctx["robots0"][r] * (1 + 1e-9) + 1e-12


@then("a robot's weekly rent is its storage space times the warehouse cost of space times depreciation plus the warehouses' normal return")
def rent(cfg, ctx):
    w = ctx["world"]
    wb = cfg.warehouse_b
    pb = w._buyer_prices()
    space = cfg.unit_build_cost[wb] / cfg.storage_per_building[wb] * pb[:, cfg.gi["construction_points"]]
    expected = cfg.tech["robots"]["storage_per_robot"] * space * (cfg.depreciation[wb] + w.roi0[:, wb] / 52)
    rent = w._robot_rent(pb)
    np.testing.assert_allclose(rent, expected)
    assert (rent > 0).all()


@then("each robot takes its storage_per_robot of commercial storage, whatever its body costs")
def robot_space(cfg, ctx):
    w = ctx["world"]
    goods = w.stock_comm[:, cfg.storable & cfg.stock_trade].sum(1)
    np.testing.assert_allclose(w._comm_used() - goods, w.robots * cfg.tech["robots"]["storage_per_robot"] * K)
