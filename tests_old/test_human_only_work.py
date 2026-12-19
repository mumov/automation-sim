"""Step definitions for tests/features/human_only_work.feature (pytest-bdd, feature human-only-work)."""
import copy

import numpy as np
import pytest
from pytest_bdd import given, scenarios, then

from sim import World
from sim.world import _logistic_phi

scenarios("features/human_only_work.feature")


@pytest.fixture
def ctx():
    return {}


@given("a new world starting in 2026")
def new_world(make_world, ctx):
    ctx["world"] = make_world()


@given("the 2026 to 2050 baseline simulation")
def baseline_sim(baseline, ctx):
    ctx["world"] = baseline


@given("the game configuration with every machine ceiling at the default")
def uncapped(cfg, ctx):
    c = copy.copy(cfg)
    c.phi_cap = np.ones(cfg.NW)
    ctx["world"] = World(c, warmup=False)


def _line(c, good):
    return [l for l, (_, g) in enumerate(c.lines) if g == good][0]


@then("medical centres and service hubs buy mostly service work and luxury goods buy artisan work")
def recipes(ctx):
    c = ctx["world"].cfg
    s, k, m, a = (c.gi[g] for g in ("service_work", "knowledge_work", "manual_work", "artisan_work"))
    for good in ("health_care", "services"):
        row = c.A0[_line(c, good)]
        assert row[s] > 4 * (row[k] + row[m]), good
    lux = c.A0[_line(c, "luxury_goods")]
    assert lux[a] == pytest.approx(0.35) and lux[a] == lux.max()


@then("service workers are between 25% and 45% and artisans under 5% of each region's non-owner people")
def shares(ctx):
    c = ctx["world"].cfg
    sw = c.worker_share[:, c.worker_pops.index("service_workers")]
    ar = c.worker_share[:, c.worker_pops.index("artisans")]
    assert ((sw > 0.25) & (sw < 0.45)).all(), sw
    assert ((ar > 0) & (ar < 0.05)).all(), ar


@then("knowledge, manual, service and artisan workers together are as many people as knowledge and manual workers were")
def same_people(ctx):
    c = ctx["world"].cfg
    j = [c.worker_pops.index(p) for p in ("knowledge_workers", "manual_workers", "service_workers", "artisans")]
    r = c.worker_pops.index("researchers")
    assert np.allclose(c.worker_share[:, j].sum(1) + c.worker_share[:, r], 1.0)


@then("in every region and week machines do at most 80% of service work and none of artisan work")
def machine_share(ctx):
    w = ctx["world"]
    for r in w.cfg.regions:
        assert np.nanmax(w.series("machine_share.service_work", r)) <= 0.8 + 1e-9, r
        assert np.nanmax(w.series("machine_share.artisan_work", r)) == 0.0, r


@then("capability for service work is 80% of the robots' general curve and 0 for artisan work")
def capability(ctx):
    w = ctx["world"]
    c = w.cfg
    js, ja = c.worker_pops.index("service_workers"), c.worker_pops.index("artisans")
    full = _logistic_phi(w.T["robot"], c.tech["robots"], c.difficulty[js])
    assert np.allclose(w.phi_w[:, js], 0.8 * full)
    assert (w.phi_w[:, ja] == 0).all()


@then("every kind of work's capability equals its uncapped curve")
def uncapped_curves(ctx):
    w = ctx["world"]
    c = w.cfg
    for j in range(c.NW):
        d = c.tech["agents"] if c.mental[j] else c.tech["robots"]
        T = w.T["agent"] if c.mental[j] else w.T["robot"]
        assert np.allclose(w.phi_w[:, j], _logistic_phi(T, d, c.difficulty[j]))
