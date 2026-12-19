"""Step definitions for tests/features/investment.feature (pytest-bdd, feature owner-investment)."""
import copy

import numpy as np
import pytest
from pytest_bdd import given, scenarios, then, when

from server import views

scenarios("features/investment.feature")


@pytest.fixture
def ctx():
    return {}




@given("the 2026 to 2050 baseline simulation")
def baseline_sim(baseline, ctx, cfg):
    ctx["baseline"] = baseline


@given("a new world starting in 2026")
def new_world(make_world, ctx):
    ctx["world"] = make_world()


@given("the baseline at year 5")
def year5(baseline_year_5, ctx):
    w = copy.deepcopy(baseline_year_5, {id(baseline_year_5.cfg): baseline_year_5.cfg})
    w.step()
    ctx["world"] = w


@pytest.fixture(scope="module")
def plans(baseline_year_5):
    """Every weekly plan for two years from 2031 (a stretch where money runs short)."""
    w = copy.deepcopy(baseline_year_5, {id(baseline_year_5.cfg): baseline_year_5.cfg})
    out = []
    for _ in range(104):
        w.step()
        out.append(w.inv_plan)
    return w, out


@then("funded spending never exceeds the money for new capital and unspent money is never negative")
def budget_respected(plans, baseline):
    w, ps = plans
    for p in ps:
        assert (p["funded"] >= -1e-12).all()
        assert (p["funded"] <= p["want"] + 1e-9).all()
        assert (p["funded"].sum(1) <= p["budget"] * (1 + 1e-9) + 1e-12).all()
        assert (p["unspent"] >= 0).all()
        np.testing.assert_allclose(p["funded"].sum(1) + p["unspent"], p["budget"], rtol=1e-9, atol=1e-9)
    assert np.isfinite(baseline.series("invest_use.unspent")).all()


@then("when money runs short, the best-first plan funds an option only after every option with a higher return got all it wanted")
def best_first(plans):
    w, ps = plans
    wb = w.cfg.warehouse_b
    short = 0
    for p in ps:
        for r in range(p["want"].shape[0]):
            roi = np.where(np.isfinite(p["roi"][r]), p["roi"][r], -np.inf)
            order = [o for o in np.argsort(-roi, kind="stable") if o != wb]   # warehouses are funded first
            f, wnt = p["ideal"][r, order], p["want"][r, order]
            partial = np.nonzero(f < wnt - 1e-9)[0]
            if len(partial):
                short += 1
                k = partial[0]
                assert np.all(f[k + 1:] <= 1e-12), (r, f, wnt)
    assert short > 0, "expected weeks where money runs short"


@then("each week, every option's share of the money moves only the steering fraction of the way toward its best-first share")
def steering(plans, cfg):
    _, ps = plans
    shift = cfg.params["investment"]["shift_per_week"]
    assert 0 < shift < 1
    moved = 0
    wb = cfg.warehouse_b
    for prev, p in zip(ps, ps[1:]):
        for r in range(p["budget"].shape[0]):
            avail = p["budget"][r] - p["funded"][r, wb]     # after the warehouses, funded first
            if avail <= 0:
                np.testing.assert_array_equal(p["alloc"][r], prev["alloc"][r])
                continue
            ideal_share = p["ideal"][r] / avail
            np.testing.assert_allclose(
                p["alloc"][r], prev["alloc"][r] + shift * (ideal_share - prev["alloc"][r]), atol=1e-12)
            moved += int((np.abs(ideal_share - prev["alloc"][r]) > 1e-3).any())
    assert moved > 0, "expected weeks where the best-first plan differs from last week's spending"


@then("an option earning less than its normal return minus the hurdle band gets nothing")
def hurdle(plans, cfg):
    _, ps = plans
    band = cfg.params["investment"]["hurdle_band"]
    for p in ps:
        low = np.isfinite(p["roi"]) & (p["roi"] < p["hurdle"] - band)
        assert (p["want"][low] == 0).all()
        assert (p["ideal"][low] == 0).all()
        assert (p["funded"][low] == 0).all()


@when("robots earn far above their normal return and could do far more work than the robots that exist")
def robots_profitable(ctx):
    w = ctx["world"]
    B = w.cfg.B
    w.roi_s[:, B] = w.roi0[:, B] + 5.0          # smoothed robot return far above normal
    w.rob_next = w.rob_marg * 0 + 1e6            # the next robot's work pays a lot
    w.rob_target = w.robots * 1000 + 100.0       # far more work than robots
    w.alloc_s = None                             # no spending habit to steer away from


@when("the simulation runs for 1 week")
def run_week(ctx):
    ctx["world"].step()


@then("robots get the smaller of the money for new capital and what owners want for them")
def robots_funded(ctx):
    w = ctx["world"]
    p = w.inv_plan
    B = w.cfg.B
    for r in range(w.cfg.R):
        assert np.nanargmax(np.where(np.isfinite(p["roi"][r]), p["roi"][r], -np.inf)) == B
        avail = p["budget"][r] - p["funded"][r, w.cfg.warehouse_b]     # warehouses are funded first
        assert p["funded"][r, B] == pytest.approx(min(avail, p["want"][r, B]), rel=1e-9, abs=1e-12)


@when("every target is already met and the simulation runs for 1 week")
def targets_met(ctx):
    w = ctx["world"]
    w.need_s = w.need_s * 1e-6                    # demand needs almost nothing ...
    w.trend_s = np.zeros_like(w.trend_s)
    w.rob_target = np.zeros_like(w.robots)        # ... and no robots
    w.stock_comm[:] = 0.0                         # ... and no stock to store (no warehouses needed)
    w.step()


@then("nothing beyond maintenance and robot replacement is bought, the rest is reported as unspent, and money is conserved")
def unspent(ctx):
    w = ctx["world"]
    p = w.inv_plan
    B = w.cfg.B
    assert (p["funded"][:, :B] == 0).all()
    replace = w.cfg.tech["robots"]["retire_rate"]
    assert (p["gap"][:, B] == 0).all()
    np.testing.assert_allclose(p["unspent"] + p["funded"].sum(1), p["budget"], rtol=1e-9)
    assert (p["unspent"] > 0).any()
    assert replace > 0
    assert abs(w.latest("money_check")) < w.money0 * 1e-9
    np.testing.assert_allclose(w.history["invest_use.unspent"][-1][:-1], p["unspent"])


@then("the region view lists warehouses first, then every option in order of return, with wanted and funded spending")
def region_view(ctx):
    w = ctx["world"]
    for reg in w.cfg.regions:
        d = views.investment(w, reg)
        assert d["available"]
        opts = d["funding_order"]
        assert sorted(o["id"] for o in opts) == sorted([*w.cfg.buildings, "robots"])
        assert opts[0]["id"] == "warehouse" and opts[0]["first"]
        rois = [o["roi"] if o["roi"] is not None else -np.inf for o in opts[1:]]
        assert rois == sorted(rois, reverse=True)
        assert all(o["funded"] <= o["want"] * (1 + 1e-3) + 1e-9 for o in opts)


@then("the world view gives each region's funded share for every option")
def world_view(ctx):
    w = ctx["world"]
    d = views.investment(w, None)
    assert len(d["regions"]) == w.cfg.R
    for row in d["regions"]:
        assert len(row["funded_share"]) == w.cfg.B + 1
        assert all(v is None or 0 <= v <= 1 + 1e-6 for v in row["funded_share"])
