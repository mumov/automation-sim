"""Step definitions for tests/features/owner_spending.feature (pytest-bdd, feature owner-spending)."""
import copy

import numpy as np
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from sim import Config, World

scenarios("features/owner_spending.feature")


@pytest.fixture
def ctx():
    return {}


@given("the 2026 to 2050 baseline simulation")
def baseline_sim(baseline, ctx):
    ctx["world"] = baseline


@given("a new world starting in 2026")
def new_world(make_world, ctx):
    ctx["world"] = make_world()


@given("the game configuration")
def game_config(cfg, ctx):
    ctx["cfg"] = cfg


@given(parsers.parse('a world with the scenario "{name}"'))
def scenario_world(name, ctx):
    ctx["world"] = World(Config(scenario=name))


@when(parsers.parse("the world runs for {weeks:d} weeks"))
def run_weeks(ctx, weeks):
    w = ctx["world"]
    ctx["give"] = []
    for _ in range(weeks):
        w.step()
        ctx["give"].append((np.asarray(w.history["philanthropy"][-1]), np.asarray(w.history["owner_surplus"][-1])))


@then("owners' spending is finite and never negative in any region")
def spending_finite_nonnegative(ctx):
    w = ctx["world"]
    for i, r in enumerate(w.cfg.regions):
        spend = w.series("owner_spending", r)
        assert np.isfinite(spend).all() and (spend >= 0).all(), r


@then("quadrupling income raises planned consumption by 4 to the power eta")
def satiation(ctx):
    from sim.config import CAP
    original = ctx["world"]
    budgets = []
    for income_factor, cash_factor in [(1, 1), (4, 1), (1, 4)]:
        w = copy.deepcopy(original, {id(original.cfg): original.cfg})
        # Ample real funding isolates the desired budget from the solvency constraint.
        w.M_cap[:] = 1e6 * cash_factor
        w.inc_s[:, CAP] *= income_factor
        w.step()
        budgets.append(w.last["budget"][:, CAP].copy())
    ctx["budgets"] = budgets
    eta = original.cfg.params["households"]["owner_luxury_eta"]
    np.testing.assert_allclose(budgets[1] / budgets[0], 4 ** eta)


@then("increasing cash alone does not raise planned consumption")
def cash_does_not_raise_consumption(ctx):
    np.testing.assert_allclose(ctx["budgets"][2], ctx["budgets"][0])


@then("owner cash is nonnegative in every recorded region and week")
def baseline_owner_solvency(ctx):
    assert np.asarray(ctx["world"].history["owner_cash"]).min() >= -1e-8


@then(parsers.parse("every week philanthropy is {pct:d}% of owners' surplus in every region"))
def giving_share(ctx, pct):
    for give, surplus in ctx["give"]:
        assert np.allclose(give, pct / 100 * surplus, rtol=1e-9, atol=1e-12)
    assert any(s[:-1].sum() > 0 for _, s in ctx["give"])


@then(parsers.parse("every week philanthropy is at least {pct:d}% of owners' surplus in every region"))
def giving_at_least_share(ctx, pct):
    for give, surplus in ctx["give"]:
        assert (give >= pct / 100 * surplus - 1e-12).all()
    assert any(g[:-1].sum() > 0 for g, _ in ctx["give"])


@then("money is conserved")
def money(ctx):
    w = ctx["world"]
    assert np.abs(w.series("money_check")).max() < 1e-9 * w.money0


@then(parsers.parse('the scenario "{name}" sets eta {eta:g} and giving {give:g}'))
def scenario_sets(name, eta, give):
    hh = Config(scenario=name).params["households"]
    assert hh["owner_luxury_eta"] == eta and hh["owner_giving_share"] == give


@then(parsers.parse('the scenario "{name}" sets eta {eta:g} and keeps giving at {give:g}'))
def scenario_sets_eta(name, eta, give):
    scenario_sets(name, eta, give)


@then(parsers.parse('the scenario "{name}" keeps eta at {eta:g} and sets giving {give:g}'))
def scenario_sets_give(name, eta, give):
    scenario_sets(name, eta, give)


@then("an unknown scenario is refused")
def unknown_scenario():
    with pytest.raises(AssertionError):
        Config(scenario="no_such_scenario")


@pytest.mark.parametrize("cash,income_multiplier", [(0., 1.), (0.01, 20.)])
def test_owner_orders_share_available_funds(make_world, cash, income_multiplier):
    w = make_world()
    from sim.config import CAP
    w.M_cap[:] = cash
    w.inc_s[:, CAP] *= income_multiplier
    money_before = w.total_money()
    for _ in range(52):
        opening = w.M_cap.copy()
        w.step()
        v = w.last
        purchases = v["cons"][:, CAP] + v["inv_spent_cp"] + v["inv_spent_rb"] + v["rd_spent_cap"] + v["restock_spent"]
        assert (purchases <= opening + v["net_cap"] + 1e-8).all()
        assert (w.M_cap >= -1e-8).all()
    assert w.total_money() == pytest.approx(money_before, rel=1e-10)


def test_owner_spending_tracks_luxury_prices_not_ordinary_cpi(make_world):
    """Ordinary-good price drops should not alter owners' planned consumption when luxury prices are unchanged."""
    from sim.config import CAP
    w1 = make_world()
    w2 = copy.deepcopy(w1, {id(w1.cfg): w1.cfg})
    w1.M_cap[:] = w2.M_cap[:] = 1e6
    # Halve food & clothing prices (ordinary goods only); luxury-tier prices stay unchanged.
    for g in ("food", "clothing", "household_goods"):
        j = w2.cfg.gi[g]
        w2.pg[j] *= 0.5
        w2.preg[:, j] *= 0.5
    w1.step()
    w2.step()
    np.testing.assert_allclose(w2.last["budget"][:, CAP], w1.last["budget"][:, CAP], rtol=1e-9)


def test_unaffordable_machine_operation_is_curtailed(make_world):
    w = make_world()
    w.M_cap[:] = 0
    w.cap[0] = 0
    w.agents[0] *= 1e5
    w.qa[0] *= 1e-9
    money_before = w.total_money()
    w.step()
    assert (w.last["operating_scale"] < 1).any()
    assert (w.M_cap >= -1e-8).all()
    assert w.total_money() == pytest.approx(money_before, rel=1e-10)


def test_philanthropists_give_globally_with_home_preference():
    """When only North America has spare cash, gifts reach all regions but NA workers receive more per person."""
    w = World(Config(scenario="philanthropists"))
    w.M_cap[:] = 0.0
    w.M_cap[0] = 5000.0
    money_before = w.total_money()
    w.step()
    gift = w.last["gift"]                      # (R, NW)
    wa = w.part[:, w.cfg.WI] * w.N[:, w.cfg.WI]
    per_wa = gift.sum(1) / wa.sum(1)
    assert (gift.sum(1) > 0).all()             # every region receives global philanthropy
    assert per_wa[0] > 3 * per_wa[1:].max()    # strong home-region preference for NA
    assert gift.sum() == pytest.approx(w.last["give"].sum(), rel=1e-12)
    assert w.total_money() == pytest.approx(money_before, rel=1e-10)
