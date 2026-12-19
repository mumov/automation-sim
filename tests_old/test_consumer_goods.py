"""Step definitions for tests/features/consumer_goods.feature (pytest-bdd, feature consumer-goods)."""
import numpy as np
import pytest
from pytest_bdd import given, scenarios, then, when

from sim.world import CAP

scenarios("features/consumer_goods.feature")


@pytest.fixture
def ctx():
    return {}


@given("the game configuration")
def game_config(cfg, ctx):
    ctx["cfg"] = cfg


@given("a new world starting in 2026")
def new_world(make_world, ctx):
    ctx["world"] = make_world()


@then('no good, recipe or need is called "electronics"')
def no_electronics(ctx):
    cfg = ctx["cfg"]
    assert "electronics" not in cfg.goods       # recipes can only name known goods (unknown ones fail at load)
    needs = cfg.raw["needs"]
    assert "electronics" not in needs["tiers"]["basic"] and "electronics" not in needs["tiers"]["everyday"]
    assert "electronics" not in needs["luxury"]


@then("clothing is a basic need and household goods an everyday need")
def tiers(ctx):
    cfg = ctx["cfg"]
    assert cfg.need_basic[cfg.gi["clothing"]] > 0 and cfg.need_everyday[cfg.gi["clothing"]] == 0
    assert cfg.need_everyday[cfg.gi["household_goods"]] > 0 and cfg.need_basic[cfg.gi["household_goods"]] == 0


@then("the luxury tier weights are luxury goods 0.50, services 0.35 and housing 0.15")
def luxury_weights(ctx):
    cfg = ctx["cfg"]
    want = {"luxury_goods": 0.50, "services": 0.35, "housing": 0.15}
    for g in cfg.goods:
        assert cfg.luxury[cfg.gi[g]] == pytest.approx(want.get(g, 0.0))


@then("factories make luxury goods with craft work as the largest input")
def luxury_recipe(ctx):
    cfg = ctx["cfg"]
    l = [i for i, (bn, g) in enumerate(cfg.lines) if g == "luxury_goods"]
    assert len(l) == 1 and cfg.lines[l[0]][0] == "factory"
    row = cfg.A0[l[0]]
    craft = row[cfg.gi["artisan_work"]] if "artisan_work" in cfg.gi else row[cfg.gi["manual_work"]]
    assert craft == row.max() and craft >= 0.35


@when("owners' consumption budget is multiplied by 100 and then by 1000")
def rich_owners(ctx):
    w = ctx["world"]
    budget = np.maximum(w.inc_s, 0) * 0.3
    pb = w._seller_prices()
    qs = []
    for f in (100, 1000):
        b = budget.copy()
        b[:, CAP] *= f
        qs.append(w._consume(b, pb, w.prov_pp)[0])
    ctx["q"] = tuple(qs)


@then("owners buy the same food, clothing, household goods, health care, energy and compute at both budgets")
def same_ordinary(ctx):
    w = ctx["world"]
    cfg = w.cfg
    q0, q1 = ctx["q"]
    for g in ("food", "clothing", "household_goods", "health_care", "energy", "compute"):
        j = cfg.gi[g]
        # 100x owners are past needs and comfort, so 10x more money buys (almost) no more of these
        assert np.allclose(q1[:, CAP, j], q0[:, CAP, j], rtol=1e-2), g   # the income spread leaves a few households short (10x money buys < 1% more)


@then("owners buy more luxury goods, services and housing at the larger budget")
def more_luxury(ctx):
    w = ctx["world"]
    cfg = w.cfg
    q0, q1 = ctx["q"]
    for g in ("luxury_goods", "services", "housing"):
        j = cfg.gi[g]
        assert (q1[:, CAP, j] > 2 * q0[:, CAP, j]).all(), g
