"""Step definitions for tests/features/underemployment.feature (pytest-bdd, feature worker-pops)."""
import copy

import numpy as np
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from sim import LeverChange
from sim.world import K

scenarios("features/underemployment.feature")


@pytest.fixture
def ctx():
    return {}


@given("a new world starting in 2026")
def new_world(make_world, ctx):
    ctx["world"] = make_world()


@given("the baseline at year 5")
def year5(baseline_year_5, ctx):
    w = copy.deepcopy(baseline_year_5, {id(baseline_year_5.cfg): baseline_year_5.cfg})
    w.step()
    ctx["world"] = w


def _benefit_and_full_wage(w, wage):
    """Benefit per worker and full-week wage after tax per worker (R, NW), as the step computed them."""
    c = w.cfg
    pol = w.levers.resolved()
    ref = w.avg_wage0 * (w._cpi(w.last["pb"]) / w.cpi0)
    ben = (pol["unemployment_benefit"] * ref)[:, None]
    t_w = np.stack([pol[f"income_tax.{p}"] for p in c.worker_pops], 1)
    return ben, wage * c.prod_w * (1 - t_w)


@when(parsers.parse("the world runs for {weeks:d} weeks, recording household incomes every {every:d} weeks"))
def run_recording(ctx, weeks, every):
    w = ctx["world"]
    c = w.cfg
    rows = []
    for k in range(weeks):
        wage = w.preg[:, c.WG].copy()                 # the wage this week's pay uses
        w.step()
        if k % every == 0:
            rows.append((w.last["net_hh"][:, c.WI].copy(), w.last["hh_groups"]["people"][:, c.WI].copy(),
                         w.last["ben_lead"].copy()))
    ctx["rows"] = rows


@then("within every worker pop and region where a full week's wage after tax is at least the benefit, "
      "employed households get at least as much per person as jobless ones")
def employed_not_worse(ctx):
    checked = 0
    for net, people, lead in ctx["rows"]:
        ok = (lead == 0) & (people[..., 0] > 0) & (people[..., 1] > 0)
        e = net[..., 0] / np.maximum(people[..., 0], 1e-300)
        j = net[..., 1] / np.maximum(people[..., 1], 1e-300)
        assert (e[ok] >= j[ok] * (1 - 1e-9)).all(), (e[ok], j[ok])
        checked += int(ok.sum())
    assert checked > 0


@when("everyone in every worker pop is put on a roster and the simulation runs for 1 week")
def everyone_on_roster(ctx):
    w = ctx["world"]
    WI = w.cfg.WI
    w.emp[:, WI] = w.N[:, WI] * 0.999                # a few off the roster, so both benefits are paid
    w.fric_share = np.zeros_like(w.fric_share)
    ctx["U"] = w.unemployed_workers()[:, WI].copy()
    ctx["emp0"] = w.emp[:, WI].copy()
    w.step()


@then("the benefit for each idle full-time equivalent equals the benefit for each jobless worker")
def idle_paid_like_jobless(ctx):
    w = ctx["world"]
    c = w.cfg
    lab = w.last["lab"]
    idle_fte = (lab["H"] - lab["emp"]) / (c.prod_w * K)
    assert (idle_fte > 0).any()
    ben_idle = w.last["ben_idle_p"]
    ben_job = w.last["ben_p"][:, c.WI] - ben_idle
    per_idle = ben_idle / np.maximum(idle_fte * K, 1e-300)
    per_job = ben_job / np.maximum(ctx["U"] * K, 1e-300)
    m = (idle_fte > 1e-9) & (ctx["U"] > 1e-9)
    np.testing.assert_allclose(per_idle[m], per_job[m], rtol=1e-9)
    assert w.last["ben_p"].sum() > 0


@then("the rosters shrink only by quits and retraining")
def no_layoffs(ctx):
    w = ctx["world"]
    c = w.cfg
    L = w.last
    assert (L["worked"] < 1 - 1e-6).any()            # there was idle time to fire people for
    left = ctx["emp0"] - L["quits"] - L["rt_out"]
    # births, deaths and retirement move the counts by a few hundredths of a percent after the labor step
    assert (w.emp[:, c.WI] >= left * (1 - 1e-3)).all()
    assert abs(w.latest("money_check")) < w.money0 * 1e-9


@when("the unemployment benefit is raised to 1.5 and the simulation runs for 1 week")
def high_benefit(ctx):
    w = ctx["world"]
    ctx["emp0"] = w.emp[:, w.cfg.WI].copy()
    w.step([LeverChange.from_dict(dict(lever="unemployment_benefit", value=1.5))])


@then("pops whose wage the benefit beats by the weekly cap or more lose the capped share and nobody rejoins them")
def all_quit(ctx):
    w = ctx["world"]
    cap = w.cfg.params["switching"]["max_share"]
    lead, quits = w.last["ben_lead"], w.last["quits"]
    full = lead >= cap
    assert full.any()
    np.testing.assert_allclose(quits[full], cap * ctx["emp0"][full], rtol=1e-9)
    assert (w.last["rejoins"][full] == 0).all()


@then("pops the benefit beats by less lose that share of their roster")
def some_quit(ctx):
    w = ctx["world"]
    lead, quits = w.last["ben_lead"], w.last["quits"]
    part = (lead > 0) & (lead < w.cfg.params["switching"]["max_share"])
    assert part.any(), lead
    np.testing.assert_allclose(quits[part], lead[part] * ctx["emp0"][part], rtol=1e-9)


@then("pops the benefit doesn't beat don't quit")
def none_quit(ctx):
    w = ctx["world"]
    zero = w.last["ben_lead"] == 0
    assert zero.any()
    assert (w.last["quits"][zero] == 0).all()


@when("a fifth of every roster is moved off it and the simulation runs for 1 week")
def fifth_off(ctx):
    w = ctx["world"]
    WI = w.cfg.WI
    w.emp[:, WI] *= 0.8
    NW = w.N[:, WI]
    ctx["free"] = np.maximum(NW - w.emp[:, WI] - w.fric_share * NW, 0)
    w.step()


@then("each pop's rejoins are min(wage lead, weekly cap) of the people off its roster who aren't between jobs")
def rejoin_rule(ctx):
    w = ctx["world"]
    L = w.last
    assert (ctx["free"] > 0).all()
    np.testing.assert_allclose(L["free"], ctx["free"], rtol=1e-12)
    np.testing.assert_allclose(L["rejoins"], np.minimum(L["wage_lead"], w.cfg.params["switching"]["max_share"]) * ctx["free"], rtol=1e-12)
    assert ((L["wage_lead"] > 0) & (L["wage_lead"] < 1)).any() or (L["rejoins"] > 0).all()
