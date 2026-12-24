"""Step definitions for tests/features/labor_switching.feature (pytest-bdd)."""

from __future__ import annotations

import numpy as np
import pytest
from pytest_bdd import given, scenarios, then, when

from sim import Config, LeverChange
from sim.world import switch_share

scenarios("features/labor_switching.feature")


@pytest.fixture
def ctx() -> dict:
    return {}


def _best_margin(w) -> np.ndarray:
    """Each region's robot margin at its best-paid physical work in the week just played (R,)."""
    lab = w.last["lab"]
    return lab["rob_best"] / lab["cost_r"] - 1


@given("the weekly switching sensitivity and weekly cap from the simulation parameters")
def switching_params(ctx: dict) -> None:
    p = Config().params["switching"]
    ctx["s"] = p["sensitivity"]
    ctx["cap"] = p["max_share"]


@given("a 2026 world")
def a_2026_world(world, ctx: dict) -> None:
    ctx["world"] = world


@when("weekly switching shares are computed for negative, zero, small, and very large relative gains")
def compute_switching_shares(ctx: dict) -> None:
    s, cap = ctx["s"], ctx["cap"]
    ctx["non_positive"] = np.array([-2.0, -0.1, 0.0])
    ctx["small_positive"] = np.array([0.05, 0.5 * cap / s])
    ctx["large_positive"] = np.array([cap / s, 1.0 / s, 3.0, np.inf])
    ctx["out_non_positive"] = switch_share(ctx["non_positive"], s, cap)
    ctx["out_small"] = switch_share(ctx["small_positive"], s, cap)
    ctx["out_large"] = switch_share(ctx["large_positive"], s, cap)


@when("every region's robot fleet doubles and a week passes")
def double_fleet(ctx: dict) -> None:
    w = ctx["world"]
    ctx["on0"] = w.rob_on.copy()
    w.robots = w.robots * 2
    ctx["idle0"] = w.robots * w.compute_fill - ctx["on0"]
    w.step()
    ctx["margin"] = _best_margin(w)


@when("a 60% automation tax on robots is set and a week passes")
def robot_tax(ctx: dict) -> None:
    w = ctx["world"]
    ctx["on0"] = w.rob_on.copy()
    w.step([LeverChange("automation_tax", 0.6, key="robots")])
    ctx["margin"] = _best_margin(w)


@then("nothing moves when the gain is zero or negative")
def nothing_moves_without_gain(ctx: dict) -> None:
    assert (ctx["out_non_positive"] == 0.0).all()


@then("a positive gain moves a share equal to sensitivity times the gain")
def proportional_to_gain(ctx: dict) -> None:
    s = ctx["s"]
    np.testing.assert_allclose(ctx["out_small"], s * ctx["small_positive"])


@then("no gain ever moves more than the weekly cap")
def capped_at_weekly_max(ctx: dict) -> None:
    cap = ctx["cap"]
    assert 0 < cap <= 1
    np.testing.assert_allclose(ctx["out_large"], cap)


@then("robots in service grow by at most the gradual switching share of the idle robots")
def entering_bounded(ctx: dict) -> None:
    w = ctx["world"]
    p = w.cfg.params["switching"]
    grew = w.rob_on - ctx["on0"]
    bound = switch_share(ctx["margin"], p["sensitivity"], p["max_share"]) * ctx["idle0"]
    assert (grew <= bound * (1 + 1e-9) + 1e-12).all(), (grew, bound)


@then("in regions with idle robots and a positive margin, only part of the idle robots enter in one week")
def partly_entering(ctx: dict) -> None:
    w = ctx["world"]
    part = (ctx["margin"] > 0) & (ctx["idle0"] > 1e-6)
    assert part.any(), ctx["margin"]
    grew = (w.rob_on - ctx["on0"])[part]
    assert (grew > 0).all() and (grew < ctx["idle0"][part]).all()


@then("robots in service fall, but not to zero, where the tax still leaves them earning more than nothing")
def leaving_gradual(ctx: dict) -> None:
    w = ctx["world"]
    m = ctx["margin"]
    hit = (ctx["on0"] > 1e-6) & (m < 0) & (m > -1)
    assert hit.any(), m
    assert (w.rob_on[hit] < ctx["on0"][hit]).all() and (w.rob_on[hit] > 0).all()
