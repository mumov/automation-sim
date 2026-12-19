"""Step definitions for tests/features/buildings.feature (pytest-bdd, feature buildings)."""
import copy

import numpy as np
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from server import views
from sim import World

scenarios("features/buildings.feature")

@pytest.fixture
def ctx():
    return {}


@given("a newly calibrated 2026 world")
def calibrated_world(cfg, ctx):
    ctx["world"] = World(cfg, warmup=False)


@given("a new world starting in 2026")
def new_world(make_world, ctx):
    ctx["world"] = make_world()


@when("production tech is doubled and prior automation is set to 1.0")
def double_prod_tech(ctx):
    w = ctx["world"]
    w.T["production"][:] = 2.0
    w.auto_share_prev[:] = 1.0
    A = w._coefs()
    ctx["be"] = w._building_efficiency(frozen=False)
    ctx["auto_t"] = w._auto_throughput(A, frozen=False)
    ctx["prod"] = w._productivity(A, frozen=False)


@when("construction points are plentiful and maintenance is fully funded for 1 week")
def plentiful_maintenance(cfg, ctx):
    w = ctx["world"]
    # Give every region plenty of construction_yard capacity and just enough owner income to
    # comfortably fund maintenance + modest new construction without saturating construction supply.
    cy = cfg.buildings.index("construction_yard")
    w.buildings[:, cy] *= 3
    w.cap = w.buildings * cfg.unit_capacity[None, :]
    pb = w._buyer_prices()
    maint = (w.buildings * cfg.unit_build_cost[None, :] * cfg.depreciation[None, :]).sum(1) * pb[:, cfg.gi["construction_points"]]
    # Ensure non-R&D investment >= 1.2 * maintenance while staying well below 3x construction capacity.
    need_inv = maint * 1.4
    # Smoothed income is a forecast, not money: fund the orders with actual cash too.
    w.M_cap[:] = 10 * need_inv
    w.inc_s[:, 0] = need_inv / cfg.params["households"]["owner_investment"]
    w.wear[:] = 0.0
    ctx["derelicts_before"] = w.derelicts.copy()
    w.step()
    assert np.allclose(w.fill_last[:, cfg.gi["construction_points"]], 1.0)


@when("a region suffers maintenance shortfalls until buildings become derelict")
def cause_derelicts(cfg, ctx):
    w = ctx["world"]
    r = 0
    b = cfg.buildings.index("factory")
    ctx["r"], ctx["b"] = r, b
    ctx["op_before"] = int(w.buildings[r, b])
    ctx["der_before"] = int(w.derelicts[r, b])
    # Starve investment & construction points in region 0 so maintenance falls short.
    w.wear[r, b] = 0.99
    w.M_cap[r] = 0.0
    w.inc_s[r, 0] = 0.0
    w.step()
    assert w.derelicts[r, b] > ctx["der_before"]


@when("construction points above maintenance arrive for that building type")
def repair_before_build(cfg, ctx):
    w = ctx["world"]
    r, b = ctx["r"], ctx["b"]
    # Give region 0 ample construction capacity and owner investment so surplus CP arrives.
    cy = cfg.buildings.index("construction_yard")
    w.buildings[r, cy] *= 10
    w.cap = w.buildings * cfg.unit_capacity[None, :]
    w.M_cap[r] = 5000.0
    w.inc_s[r, 0] = 500.0
    # Ensure at least 2 derelicts and zero build/repair progress so we can verify repair priority.
    w.derelicts[r, b] = 3
    w.repair_progress[r, b] = 0.0
    w.build_progress[r, b] = 0.0
    ctx["der_pre_rep"] = int(w.derelicts[r, b])
    ctx["op_pre_rep"] = int(w.buildings[r, b])
    # Two copies of the same week, to price repair against new building: one with more derelicts
    # than the surplus can repair (it all goes to repair), one with none (it all goes to building).
    # Derelicts change nothing before construction, so both get the same construction points.
    repair_all, build_all = (copy.deepcopy(w, {id(w.cfg): w.cfg}) for _ in range(2))
    repair_all.derelicts[r, b] = 1000
    build_all.derelicts[r, b] = 0
    for x in (repair_all, build_all):
        x.wear[r, b] = 0.0
        x.step()
    ctx["repair_all"], ctx["build_all"] = repair_all, build_all
    w.step()


@when("derelicts are left unrepaired with high decay")
def decay_derelicts(cfg, ctx):
    w = ctx["world"]
    r, b = ctx["r"], ctx["b"]
    w.derelicts[r, b] = 2
    w.derelict_decay[r, b] = 0.999
    w.M_cap[r] = 0.0
    w.inc_s[r, 0] = 0.0
    ctx["der_pre_decay"] = int(w.derelicts[r, b])
    w.step()


@when(parsers.re(r"the simulation runs for (?P<weeks>\d+) weeks?"))
def run_weeks(ctx, weeks):
    for _ in range(int(weeks)):
        ctx["world"].step()


@then("every local-good sector has at least 1 operational building in every region")
def check_local_buildings(cfg, ctx):
    w = ctx["world"]
    local_buildings = {cfg.line_building[l] for l in range(cfg.L) if not cfg.is_global[cfg.line_output[l]]}
    for b in local_buildings:
        assert (w.buildings[:, b] >= 1).all(), f"{cfg.buildings[b]} has 0 buildings in some region"


@then("building efficiency increases by 2 to the power of production_capacity_exp")
def check_building_efficiency(cfg, ctx):
    expected = 2.0 ** cfg.tech["production_capacity_exp"]
    np.testing.assert_allclose(ctx["be"], expected)


@then("combined productivity equals building efficiency times automation throughput")
def check_combined_productivity(ctx):
    np.testing.assert_allclose(ctx["prod"], ctx["be"][:, None] * ctx["auto_t"])


@then("wear stays 0 and no new derelicts are created in well-funded regions")
def check_maintenance_conservation(ctx):
    w = ctx["world"]
    np.testing.assert_array_equal(w.wear, 0.0)
    assert (w.derelicts <= ctx["derelicts_before"]).all()
    np.testing.assert_allclose(w.maint_fill, 1.0)


@then("derelict count increases while operational count decreases")
def check_derelict_created(ctx):
    w = ctx["world"]
    r, b = ctx["r"], ctx["b"]
    assert w.derelicts[r, b] > ctx["der_before"]
    assert w.buildings[r, b] < ctx["op_before"]
    assert 0.0 <= w.wear[r, b] < 1.0


@then("derelicts are repaired before new construction advances, at repair_cost_share of the cost of building new")
def check_repair_priority(cfg, ctx):
    w = ctx["world"]
    r, b = ctx["r"], ctx["b"]
    # Either some derelicts were restored/partially repaired (with build_progress == 0 if derelicts remain),
    # or all derelicts were restored and leftover CP flowed into build_progress.
    progressed = (w.derelicts[r, b] < ctx["der_pre_rep"]) or (w.repair_progress[r, b] > 0)
    assert progressed
    if w.derelicts[r, b] > 0:
        assert w.build_progress[r, b] == pytest.approx(0.0)
    # The same construction points restore 1 / repair_cost_share times as many buildings as they build.
    rep, new = ctx["repair_all"], ctx["build_all"]
    assert rep.maint_fill[r, b] == 1.0 and new.maint_fill[r, b] == 1.0     # no wear in either copy
    assert rep.derelicts[r, b] > 0 and rep.build_progress[r, b] == 0.0    # all surplus went to repair
    restored = rep.buildings[r, b] - ctx["op_pre_rep"] + rep.repair_progress[r, b]
    built = new.buildings[r, b] - ctx["op_pre_rep"] + new.build_progress[r, b]
    assert built > 0
    share = cfg.params["investment"]["repair_cost_share"]
    assert restored * share == pytest.approx(built, rel=1e-9), (restored, built, share)


@then("derelict decay permanently removes derelict buildings")
def check_derelict_decay(ctx):
    w = ctx["world"]
    r, b = ctx["r"], ctx["b"]
    assert w.derelicts[r, b] < ctx["der_pre_decay"]
    assert 0.0 <= w.derelict_decay[r, b] < 1.0


@then("region detail and map views include discrete building fields")
def check_api_views(cfg, ctx):
    w = ctx["world"]
    reg = cfg.regions[0]
    detail = views.region_detail(w, reg)
    required = {"buildings", "under_construction", "derelicts", "repair_progress",
                "unit_capacity", "building_efficiency", "maintenance_fill", "capacity"}
    assert len(detail["industries"]) == cfg.B
    for ind in detail["industries"]:
        assert required <= set(ind)
        assert isinstance(ind["buildings"], int)
        assert isinstance(ind["derelicts"], int)
    m = views.regions_summary(w)
    assert len(m["regions"]) == cfg.R
    for r_row in m["regions"]:
        assert set(r_row["buildings"]) == set(cfg.buildings)
        assert set(r_row["derelicts"]) == set(cfg.buildings)
        assert set(r_row["under_construction"]) == set(cfg.buildings)
        assert "house" in r_row["buildings"]


@then("building indicators are recorded in history")
def check_indicators(cfg, ctx):
    w = ctx["world"]
    for b in cfg.buildings:
        assert f"buildings.{b}" in w.history
        assert f"buildings_derelict.{b}" in w.history
        assert f"buildings_progress.{b}" in w.history
    for b in (b for j, b in enumerate(cfg.buildings) if cfg.has_lines[j]):     # warehouses make nothing
        assert f"capacity.{b}" in w.history
