"""Step definitions for tests/features/production_and_funding.feature (pytest-bdd)."""
import copy
import json

import numpy as np
import pytest
from pytest_bdd import given, scenarios, then, when

from sim import report
from sim.config import K

scenarios("features/production_and_funding.feature")

NA = "north_america"


@pytest.fixture
def ctx():
    return {}


def household_flows(w):
    """Per region: goods bought, goods bought to use now, goods taken from pantries, other final goods."""
    L, goods = w.last, ~w.cfg.is_labor
    bought = (L["qc"].sum(1) * L["F"])[:, goods].sum(1)
    used = (L["qc_eat"].sum(1) * L["F"])[:, goods].sum(1)
    other = ((L["q_pub"] + L["q_inv"] + L["q_rd"]) * L["F"])[:, goods].sum(1) + (L["rd_w"] * L["lab"]["f"]).sum(1)
    return bought, used, w.hh_drawn.sum((1, 2)), other


def by_region(w, metric):
    return np.array([w.latest(metric, r) for r in w.cfg.regions])


@given("a 2026 world")
def plain_world(world):
    pass


@when("a week passes")
def one_week(world):
    world.step()


# inputs limit output
@given("a 2026 world with few factories and no spare machines")
def machine_shortage(world):
    c = world.cfg
    b = c.buildings.index("factory")
    world.buildings[:, b] = np.maximum(world.buildings[:, b] // 6, 1)
    world.cap = world.buildings * c.unit_capacity[None, :]
    world.stock_comm[:, c.gi["machines"]] = 0.0


@when("three weeks pass, checking every line's inputs each week")
def three_weeks(world):
    c = world.cfg
    for _ in range(3):
        world.step()
        L = world.last
        need = (world._coefs() > 0) & ~c.is_labor
        fill = np.where(need, L["Fin"][:, None, :], 1.0).min(-1)
        active = L["Q"] > 1e-6
        assert active.any()
        assert fill[active].min() >= 1 - 1e-4


@then("the machine shortage still shows in the producers' fill")
def shortage_signal(world):
    assert world.series("producer_fill.machines").min() < 0.99


# losses
@given("a line that earns its normal margin at list price")
def normal_line(world, ctx):
    ctx["sold_out"] = copy.deepcopy(world, {id(world.cfg): world.cfg})


@when("almost none of its output sold last week")
def unsold(world, ctx):
    g = world.cfg.gi["household_goods"]
    world.sell_last[:, g] = 0.05
    ctx["sold_out"].sell_last[:, g] = 1.0
    world.step()
    ctx["sold_out"].step()


@then("it plans less output than if everything had sold")
def cuts_back(world, ctx):
    lines = world.cfg.line_output == world.cfg.gi["household_goods"]
    assert (world.util[:, lines] < ctx["sold_out"].util[:, lines]).all()


# machines' share
@given("a world with many agents and few human researchers")
def researcher_shortage(world):
    c = world.cfg
    world.T["agent"][:] = 2.0
    world.agents *= 5.0
    world.offered[:, c.works.index("research_work")] *= 0.1
    world.M_cap *= 5.0
    world.inc_s[:, 0] *= 5.0


@then("machines' share of each kind of work is their part of the work done")
def share_of_done(world):
    lab = world.last["lab"]
    done = lab["M"] + lab["emp"]
    assert ((lab["D"] > done + 1e-6) & (lab["M"] > 1e-6)).any(), "expected a labor shortage"
    share = np.where(done > 1e-12, lab["M"] / np.maximum(done, 1e-12), 0.0)
    np.testing.assert_allclose(world.auto_share_prev, share, rtol=1e-9, atol=1e-12)
    for j, work in enumerate(world.cfg.works):
        np.testing.assert_allclose(by_region(world, f"machine_share.{work}"), share[:, j], rtol=1e-9, atol=1e-12)


# pantries
@given("a world where household pantries are half empty")
def half_empty(world):
    world.stock_hh *= 0.5


@then("real consumption is what households used, not all they bought")
def consumption_without_restock(world):
    bought, used, drawn, _ = household_flows(world)
    assert (bought > used + 1e-3).any(), "expected restocking"
    np.testing.assert_allclose(by_region(world, "real_consumption"), used + drawn, rtol=1e-9)


@then("real GDP still counts everything delivered")
def gdp_delivered(world):
    bought, _, _, other = household_flows(world)
    np.testing.assert_allclose(by_region(world, "real_gdp"), bought + other, rtol=1e-9)


@given("North American manual workers lose their savings and most income")
def poor_workers(world):
    na, mw = world.cfg.ri[NA], world.cfg.pop_types.index("manual_workers")
    world.inc_s[na, mw] *= 0.2
    world.M_pop[na, mw] = 0.0


@then("their region's real consumption includes what came from pantries")
def consumption_with_draw(world):
    na = world.cfg.ri[NA]
    _, used, drawn, _ = household_flows(world)
    assert drawn[na] > 1e-3
    assert world.latest("real_consumption", NA) == pytest.approx(used[na] + drawn[na], rel=1e-9)


# owner funding
@given("North American owners plan to spend more than they have")
def short_owners(world):
    na = world.cfg.ri[NA]
    world.M_cap[na] = 0.0
    world.inc_s[na, 0] *= 3.0


@then("research share compares the reduced research and investment budgets")
def research_share(world):
    L, na = world.last, world.cfg.ri[NA]
    assert L["attempt"] > 0, "expected owners' spending to be cut"
    assert L["invest"][na] > 0
    share = world.latest("research_share", NA)
    assert share == pytest.approx(L["rd_cap"][na] / L["invest"][na], rel=1e-9)
    assert share <= world.cfg.params["investment"]["rd_max"] + 1e-6


# tax mode
@when("Europe switches to manual income tax and the world back to automatic")
def switch_tax(world):
    world.step()
    world.set_tax_auto(False, region="europe")
    world.step()
    world.set_tax_auto(True)


@then("both switches are in the action log and the run report")
def tax_reported(world):
    log = [e for e in world.action_log if e.get("action") == "tax_mode"]
    assert [(e["mode"], e["region"]) for e in log] == [("manual", "europe"), ("auto", None)]
    rep = report.build(world)
    json.dumps(rep, allow_nan=False)
    assert rep["policy"]["tax_mode"]["europe"] == "auto"
    md = report.to_markdown(rep)
    assert "tax_mode manual (europe)" in md and "tax_mode auto (world)" in md


# robots
def _physical(c, work):
    return list(np.where(~c.mental)[0]).index(c.works.index(work))


@given("robots doing service work while manual work pays more")
def service_robots(world):
    c, na = world.cfg, world.cfg.ri[NA]
    world.T["robot"][na] = 4.0
    world.robots[na] = world.rob_on[na] = 5.0
    world.rob_dep_prev = np.zeros((c.R, int((~c.mental).sum())))
    world.rob_dep_prev[na, _physical(c, "service_work")] = 5.0
    world.preg[na, c.gi["manual_work"]] = 5.0
    world.preg[na, c.gi["service_work"]] = 1.0


@then("at most the weekly switching share has moved to manual work")
def moved_gradually(world):
    c = world.cfg
    placed = world.last["lab"]["robots_dep_w"][c.ri[NA]]
    cap = c.params["switching"]["max_share"]
    assert placed[_physical(c, "service_work")] >= 5.0 * (1 - cap) - 1e-6
    assert placed[_physical(c, "manual_work")] <= 5.0 * cap + 1e-6


# idle agents
@given("idle agents, and new work in a region that pays more than another")
def idle_agents(world, ctx):
    c = world.cfg
    na, sa, g = c.ri[NA], c.ri["south_asia"], c.works.index("knowledge_work")
    m = list(np.where(c.mental)[0]).index(g)
    ctx.update(na=na, sa=sa, m=m)
    world.agents = np.zeros(c.R)
    world.agents[na] = 10.0
    world.avail_prev = world.agents * world.compute_fill
    world.preg[na, c.gi["knowledge_work"]] = 1000.0
    world.preg[sa, c.gi["knowledge_work"]] = 500.0
    # 2 agents work in North America, 4 in South Asia and 4 are idle; each region has work for 4
    world.dep_prev = np.zeros((c.R, c.R, int(c.mental.sum())))
    world.dep_prev[na, na, m] = 2.0
    world.dep_prev[na, sa, m] = 4.0
    ctx["work"] = np.zeros((c.R, c.NW))
    for r in (na, sa):
        ctx["work"][r, g] = 4.0 * world.qa[na] * c.prod_w[r, g] * K / world.phi_w[na, g]


@when("agents are placed for the week")
def place_agents(world, ctx):
    ctx["placed"] = world._place_machines(ctx["work"], world._buyer_prices(), world.levers.resolved())["dep_oj"]


@then("the lower-paying region keeps all the agents its work needs")
def low_pay_region_staffed(ctx):
    by_region = ctx["placed"][ctx["na"], :, ctx["m"]]
    assert by_region[ctx["na"]] == pytest.approx(4.0)
    assert by_region[ctx["sa"]] == pytest.approx(4.0)


# shortages end
@given("a world short of chips where Africa's stock is empty and the others hold less than they aim for")
def chips_short(world, ctx):
    c, g = world.cfg, world.cfg.gi["chips"]
    ones = np.ones((c.R, c.G))
    avail, target = ones * 50.0, ones * 100.0
    avail[c.ri["africa"], g] = 0.0
    ctx["stk"] = dict(avail=avail, target=target, own=ones * 0.0)
    ctx["made"], ctx["want"] = ones * 90.0, ones * 100.0


@when("lines cut back by the share of chips they miss, round after round")
def cut_back(world, ctx):
    g = world.cfg.gi["chips"]
    want, ctx["fill"] = ctx["want"], []
    for _ in range(10):
        rel = world._release(want, want, ctx["made"], ctx["stk"])
        fill = min((ctx["made"] + rel)[:, g].sum() / want[:, g].sum(), 1.0)
        ctx["fill"].append(fill)
        want = want * fill


@then("supply meets the chips lines still want within ten rounds")
def shortage_closes(ctx):
    assert ctx["fill"][0] < 1
    assert ctx["fill"][-1] >= 1 - 1e-9


@given("a world with many agents and a normal week behind it")
def agents_at_work(world, ctx):
    world.agents = world.agents * 5
    for _ in range(8):
        world.step()
    ctx["before"] = world.last["lab"]["M"].sum()


@when("a power failure stops most lines for one week and then ends")
def power_failure(world, ctx):
    c = world.cfg
    line = [o for _, o in c.lines].index("energy")
    b = c.line_building[line]
    cap, stock = world.cap.copy(), world.stock_comm.copy()
    world.cap[:, b] *= 0.05
    world.stock_comm[:] = 0.0
    q = world.last["Q"].sum()
    world.step()
    assert world.last["Q"].sum() < 0.5 * q
    world.cap, world.stock_comm = cap, stock
    world.step()


@then("agents do about as much work as before the failure")
def back_to_work(world, ctx):
    assert world.last["lab"]["M"].sum() > 0.8 * ctx["before"]
