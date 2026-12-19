"""Step definitions for tests/features/researchers.feature (pytest-bdd, feature research)."""
import numpy as np
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from sim import LeverChange, World


scenarios("features/researchers.feature")

LEGACY_FIELDS = (
    "age", "lfp", "part", "demo", "pop_peak", "inc_pp_s", "spread",
    "rd_split", "bill_s", "bill0", "rd_budget0", "fin_last", "prov_pp", "pub_pp0",
)


@pytest.fixture
def ctx():
    return {}


@given("a newly initialized 2026 world before warmup")
def world_before_warmup(cfg, ctx):
    ctx["world"] = World(cfg, warmup=False)


@given("a new world starting in 2026")
def world_starting_2026(make_world, ctx):
    ctx["world"] = make_world()


@given("the 2026 to 2050 baseline simulation")
def baseline_sim(baseline, ctx):
    ctx["baseline"] = baseline


@when(parsers.re(
    r'"(?P<region>[^"]+)" sets lever "(?P<lever>[^"]+)" to (?P<value>\d+(?:\.\d+)?) '
    r'and both funded and unfunded worlds run for (?P<years>\d+) years?'
))
def run_funded_vs_unfunded(baseline, ctx, region, lever, value, years):
    funded = ctx["world"]
    funded.apply_changes([LeverChange(lever, float(value), region=region)])
    for _ in range(int(years) * 52):
        funded.step()
    ctx["funded"] = funded
    ctx["baseline"] = baseline


@then("researchers make up each region's calibrated share of non-owner workers")
def researchers_calibrated_share(cfg, ctx):
    w = ctx["world"]
    j = cfg.worker_pops.index("researchers")
    non_owners = w.N[:, cfg.WI].sum(1)
    assert np.allclose(w.N[:, cfg.WI[j]] / non_owners, cfg.worker_share[:, j])


@then(parsers.parse('researchers perform mental "{work}"'))
def researchers_perform_mental_work(cfg, work):
    j = cfg.worker_pops.index("researchers")
    assert cfg.works[j] == work and cfg.works[cfg.rd_work] == work and cfg.mental[j]


@then("each region's initial research investment share is within configured bounds and varies by region")
def initial_rd_share_bounds(cfg, ctx):
    w = ctx["world"]
    ip = cfg.params["investment"]
    assert ((w.rd_share0 >= ip["rd_min"]) & (w.rd_share0 <= ip["rd_max"])).all()
    assert ((w.rd_res_share > 0) & (w.rd_res_share <= 1)).all()
    assert len(set(np.round(w.rd_share0, 4))) > 1


@then("research spending buys both research work and support work in every region")
def rd_buys_research_and_support(cfg, ctx):
    w = ctx["world"]
    assert (w.last["rd_w"][:, cfg.rd_work] > 0).all()
    assert (w.last["rd_w"][:, cfg.rd_support] > 0).all()


@then(parsers.parse(
    "researcher employment is within {tol_pp:g} percentage points of each region's calibrated 2026 employment "
    "and research labor fill is above {fill_pct:g}%"
))
def researcher_employment_and_fill(cfg, ctx, tol_pp, fill_pct):
    w = ctx["world"]
    emp = w.emp[:, cfg.WI[cfg.rd_work]] / w.N[:, cfg.WI[cfg.rd_work]]
    expected = 1.0 - cfg.unemployed_share
    assert np.allclose(emp, expected, atol=tol_pp / 100.0), (emp, expected)
    assert (w.last["lab"]["f"][:, cfg.rd_work] > fill_pct / 100.0).all()


@then(parsers.parse(
    'agents start with higher capability in "{work_a}" than in "{work_b}" in every region'
))
def agents_higher_initial_capability(cfg, ctx, work_a, work_b):
    w = ctx["world"]
    ja, jb = cfg.works.index(work_a), cfg.works.index(work_b)
    assert (w.phi_w[:, ja] > w.phi_w[:, jb]).all()


@then(parsers.parse(
    'in the baseline "{work_a}" reaches {pct:g}% capability before "{work_b}" in every region and worldwide'
))
def baseline_capability_order(cfg, ctx, work_a, work_b, pct):
    a = ctx["baseline"].history
    threshold = pct / 100.0
    first_week = lambda m, r: next((t for t, row in enumerate(a[m]) if row[r] >= threshold), None)
    for r in range(cfg.R + 1):
        ta = first_week(f"capability.{work_a}", r)
        tb = first_week(f"capability.{work_b}", r)
        assert ta is not None and (tb is None or ta < tb), (cfg.regions + ["world"])[r]


@then(parsers.parse("during {year:d} agents perform more than {pct:g}% of research work in every region"))
def agents_perform_majority_of_research(cfg, ctx, year, pct):
    hist = ctx["baseline"].history["machine_share.research_work"]
    ticks = [t for t in range(len(hist)) if cfg.date_of(t).year == year]
    assert ticks, f"no ticks recorded for {year}"
    ms = np.asarray([hist[t] for t in ticks])
    assert (ms[:, :-1].mean(0) > pct / 100.0).all(), ms[:, :-1].mean(0)


@then(parsers.parse(
    "average {year:d} research output is more than {mult:g} times 2026 levels worldwide and in every region"
))
def research_units_growth_all_regions(cfg, ctx, year, mult):
    hist = ctx["baseline"].history["research_units"]
    ticks = [t for t in range(len(hist)) if cfg.date_of(t).year == year]
    assert ticks, f"no ticks recorded for {year}"
    ru = np.asarray([hist[t] for t in ticks]).mean(0)
    assert (ru > mult).all(), ru


@then(parsers.parse('"{region}" produces more research units than the unfunded world'))
def funded_more_research_units(ctx, region):
    idx = len(ctx["funded"].history["research_units"]) - 1
    assert ctx["funded"].series("research_units", region)[idx] > ctx["baseline"].series("research_units", region)[idx]


@then(parsers.parse('"{region}" reaches higher agent, robot, and production tech levels than the unfunded world'))
def funded_higher_tech_levels(ctx, region):
    idx = len(ctx["funded"].history["gdp"]) - 1
    for track in ("tech.agent", "tech.robot", "tech.production"):
        assert ctx["funded"].series(track, region)[idx] > ctx["baseline"].series(track, region)[idx], track


@then(parsers.parse(
    "researcher wages stay finite and positive and employment stays within 0 to 100% through 2050 in every region"
))
def post_automation_stability(ctx):
    w = ctx["baseline"]
    wages = np.asarray(w.history["wage.research_work"])[:, :-1]
    emp = np.asarray(w.history["employment_rate.researchers"])[:, :-1]
    assert np.isfinite(wages).all() and (wages > 0).all()
    assert np.isfinite(emp).all() and (emp >= 0).all() and (emp <= 1.0 + 1e-9).all()


@then("the worldwide researcher workforce shrinks by 2050 after research automates")
def worldwide_researchers_shrink(ctx):
    workers = ctx["baseline"].series("workers.researchers")
    assert workers[-1] < workers[0], (workers[0], workers[-1])


@then("age cohorts sum to each pop's population")
def age_cohorts_sum_to_population(ctx):
    b = ctx["loaded"]
    assert np.allclose(b.age.sum(2), b.N)

