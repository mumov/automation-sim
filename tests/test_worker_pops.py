"""Step definitions for tests/features/worker_pops.feature (pytest-bdd)."""

from __future__ import annotations

import numpy as np
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from sim import Config
from sim.world import _logistic_phi, retraining

scenarios("features/worker_pops.feature")


@pytest.fixture
def ctx() -> dict:
    return {}


@given("two worker occupations with people looking for work and different weekly incomes across two regions")
def two_pop_retraining_inputs(ctx: dict) -> None:
    ctx["looking"] = np.array([[5.0, 2.0], [4.0, 3.0]])
    # Region 0: occupation 1 pays 50% more. Region 1: occupation 0 pays 200% more.
    ctx["income"] = np.array([[100.0, 150.0], [300.0, 100.0]])
    ctx["rate"] = np.array([0.003, 0.02])


@given("three worker occupations with different current incomes and usual 2026 pay premiums")
def three_pop_retraining_inputs(ctx: dict) -> None:
    ctx["looking"] = np.array([[10.0, 4.0, 6.0]])
    ctx["income"] = np.array([[200.0, 120.0, 500.0]])   # office, manual, research now
    ctx["premium"] = np.array([[200.0, 100.0, 400.0]])  # usual 2026 full-week wages
    ctx["rate"] = np.array([0.003, 0.02, 0.0005])


@given("the default AI agent technology curve")
def default_agent_tech(ctx: dict) -> None:
    ctx["agent_tech"] = Config().tech["agents"]


@given("a 2026 world where robots have near-maximum technology and a large active fleet")
def high_robot_world(world, ctx: dict) -> None:
    world.T["robot"][:] = 100.0
    world._auto_params()
    world.robots *= 100.0
    world.rob_on = world.robots * world.compute_fill
    ctx["world"] = world


@when("weekly retraining is computed")
def compute_retraining(ctx: dict) -> None:
    ctx["rt"] = retraining(ctx["looking"], ctx["income"], ctx["rate"])


@when("weekly retraining is computed with those 2026 premiums and a retraining subsidy that doubles flows")
def compute_retraining_boosted(ctx: dict) -> None:
    boost = 2.0
    ctx["boost"] = boost
    ctx["rt_unboosted"] = retraining(ctx["looking"], ctx["income"], ctx["rate"], premium=ctx["premium"])
    ctx["rt"] = retraining(
        ctx["looking"], ctx["income"], ctx["rate"], boost=np.array([boost]), premium=ctx["premium"]
    )


@when(
    parsers.parse(
        "machine capability is compared across technology levels for a job rated easier for machines to automate "
        "(difficulty {easy:g}) versus a baseline job (difficulty {base:g})"
    )
)
def eval_agent_capability(ctx: dict, easy: float, base: float) -> None:
    ctx["tech_levels"] = np.array([1.0, 2.0, 4.0])
    ctx["easy"] = easy
    ctx["base"] = base


@when("a week passes")
def one_week(ctx: dict) -> None:
    ctx["world"].step()


@then("people move only toward the occupation that pays more, at the pay gap times the destination's entry rate, capped at the whole gap")
def two_pop_retraining_rule(ctx: dict) -> None:
    rt, looking, rate = ctx["rt"], ctx["looking"], ctx["rate"]
    assert np.isclose(rt[0, 0, 1], looking[0, 0] * 0.5 * rate[1]) and rt[0, 1, 0] == 0
    # A 200% gap is capped at 100% (1.0)
    assert np.isclose(rt[1, 1, 0], looking[1, 1] * 1.0 * rate[0]) and rt[1, 0, 1] == 0


@then("nobody retrains into their own occupation")
def no_self_retraining(ctx: dict) -> None:
    assert (np.diagonal(ctx["rt"], axis1=1, axis2=2) == 0).all()


@then("nobody moves up to an occupation that pays no more than its usual 2026 premium")
def no_move_up_within_premium(ctx: dict) -> None:
    # Office pays 200 / 120 = 1.67x manual, below its usual 2x premium
    assert ctx["rt"][0, 1, 0] == 0


@then("people move up in proportion to the pay gap beyond that usual premium")
def move_up_beyond_premium(ctx: dict) -> None:
    rt, looking, rate, boost = ctx["rt"], ctx["looking"], ctx["rate"], ctx["boost"]
    # Research pays 500 / 200 = 2.5x office against a 2x premium -> 25% gap beyond premium
    assert np.isclose(rt[0, 0, 2], looking[0, 0] * 0.25 * rate[2] * boost)
    # Research pays 500 / 120 = 4.17x manual against a 4x premium
    assert np.isclose(rt[0, 1, 2], looking[0, 1] * (500 / 120 / 4 - 1) * rate[2] * boost)


@then("people move down to a lower-status occupation as soon as it pays more")
def move_down_raw(ctx: dict) -> None:
    rt, looking, rate, boost = ctx["rt"], ctx["looking"], ctx["rate"], ctx["boost"]
    assert rt[0, 0, 1] == 0   # manual pays less than office right now
    assert rt[0, 2, 0] == 0   # office pays less than research right now
    higher_manual = np.array([[200.0, 250.0, 500.0]])  # manual now pays 25% more than office
    rt2 = retraining(looking, higher_manual, rate, boost=np.array([boost]), premium=ctx["premium"])
    assert np.isclose(rt2[0, 0, 1], looking[0, 0] * 0.25 * rate[1] * boost)


@then("the retraining subsidy doubles every flow")
def boost_doubles(ctx: dict) -> None:
    np.testing.assert_allclose(ctx["rt"], ctx["boost"] * ctx["rt_unboosted"])


@then("the job rated easier for machines to automate has higher capability at every technology level")
def easier_job_automated_sooner(ctx: dict) -> None:
    a, T = ctx["agent_tech"], ctx["tech_levels"]
    assert (_logistic_phi(T, a, ctx["easy"]) > _logistic_phi(T, a, ctx["base"])).all()


@then(parsers.parse("a baseline automation difficulty of {base:g} matches the default capability curve"))
def baseline_matches_default(ctx: dict, base: float) -> None:
    a, T = ctx["agent_tech"], ctx["tech_levels"]
    assert np.allclose(_logistic_phi(T, a, base), _logistic_phi(T, a))


@then("uncapped physical work keeps its full robot capability curve")
def uncapped_physical_work(ctx: dict) -> None:
    w = ctx["world"]
    c = w.cfg
    jm = c.worker_pops.index("manual_workers")
    full = _logistic_phi(w.T["robot"], c.tech["robots"], c.difficulty[jm])
    assert np.allclose(w.phi_w[:, jm], full)


@then("service work capability is capped at 80% of the robot curve and robots do at most 80% of service work")
def service_work_capped(ctx: dict) -> None:
    w = ctx["world"]
    c = w.cfg
    js = c.worker_pops.index("service_workers")
    full = _logistic_phi(w.T["robot"], c.tech["robots"], c.difficulty[js])
    assert np.allclose(w.phi_w[:, js], 0.8 * full)
    shares = np.array([w.latest("machine_share.service_work", r) for r in c.regions])
    assert (shares > 0).any(), "expected robots to perform some service work at high robot tech"
    assert (shares <= 0.8 + 1e-9).all(), shares


@then("artisan work has zero robot capability and robots do none of it")
def artisan_work_human_only(ctx: dict) -> None:
    w = ctx["world"]
    c = w.cfg
    ja = c.worker_pops.index("artisans")
    assert (w.phi_w[:, ja] == 0).all()
    shares = np.array([w.latest("machine_share.artisan_work", r) for r in c.regions])
    assert (shares == 0.0).all(), shares
