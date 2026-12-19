"""Step definitions for tests/features/sim.feature (pytest-bdd)."""
import copy

import numpy as np
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from server.views import overview, pops, region_detail, regions_summary, trade
from sim import Config, LeverChange, LeverError, World
from sim.run import run
from sim.world import _roles_with_idle, _share_below, _spent_up_to

scenarios("features/sim.feature")


@pytest.fixture
def ctx():
    return {}


def _clone_world_no_history(w: World) -> World:
    """Clone a World's live state without copying thousands of ticks of history."""
    shallow = copy.copy(w)
    shallow.history = {}
    shallow.last = {}
    return copy.deepcopy(shallow, {id(w.cfg): w.cfg})


# ---------------------------------------------------------------- Givens
@given("the 2026 to 2050 baseline simulation")
def given_baseline(baseline, ctx):
    ctx["baseline"] = baseline


@given("a new world starting in 2026")
def given_new_world(make_world, ctx):
    ctx["world"] = make_world()


@given("a newly initialized 2026 world before warmup")
def given_world_before_warmup(cfg, ctx):
    ctx["world"] = World(cfg, warmup=False)


@given(parsers.parse('a new world starting in 2026 with global "{lever}" set to {value:g}'))
def given_ubi_world(make_world, ctx, lever, value):
    ubi = make_world()
    ubi.apply_changes([LeverChange(lever, value)])
    ctx["ubi"] = ubi


@given(parsers.parse('a world with all research progress rates set to 0 and "{region}" agent tech at {level:g}'))
def given_zero_rd_world(cfg, make_world, ctx, region, level):
    c2 = copy.deepcopy(cfg)
    for t in c2.tech["tracks"].values():
        t["rate"] = 0.0
    w = make_world()
    w.cfg = c2
    T = np.ones(c2.R)
    T[c2.ri[region]] = level
    w.T["agent"] = T.copy()
    ctx["world"] = w
    ctx["c2"] = c2
    ctx["frontier_level"] = level


@given("lognormal household budget test cases")
def given_lognormal_cases(ctx):
    ctx["cases"] = ((100.0, 80.0, 0.4), (50.0, 120.0, 0.6), (200.0, 60.0, 1.0))


@given("working agent counts by role and prior role sizes")
def given_working_agents_and_prev(ctx):
    ctx["working"] = np.array([[60.0, 30.0]])
    ctx["prev"] = np.array([[80.0, 30.0]])


@given("a configuration with hardship mortality, famine effects, and health care effects disabled")
def given_no_hardship_cfg(ctx):
    c = Config()
    c.params["people"].update(
        hardship_mortality=1.0,
        famine_deaths_per_year=0.0,
        famine_birth_cut=0.0,
        health_care_effect=0.0,
    )
    ctx["custom_cfg"] = c


@given("a copy of the baseline world prepared for isolated demography checks")
def given_demo_world(baseline, ctx):
    ctx["demo_world"] = _clone_world_no_history(baseline)


@given("a baseline transfer world and a price-shocked transfer world with 50% higher prices and 50% lower wages")
def given_transfer_worlds(cfg, make_world, ctx):
    base = make_world()
    base.apply_changes([LeverChange("unemployment_benefit", 0.4), LeverChange("basic_income", 0.2)])
    shocked = make_world()
    shocked.apply_changes([LeverChange("unemployment_benefit", 0.4), LeverChange("basic_income", 0.2)])
    nonlab = ~cfg.is_labor
    shocked.pg *= 1.5
    shocked.preg[:, nonlab] *= 1.5
    shocked.preg[:, cfg.WG] *= 0.5
    shocked.avg_wage *= 0.5
    ctx["base"] = base
    ctx["shocked"] = shocked


# ---------------------------------------------------------------- Whens
@when(parsers.parse("the UBI world runs for {weeks:d} weeks against baseline"))
def when_ubi_runs_against_baseline(baseline, ctx, weeks):
    ubi = ctx["ubi"]
    base_pub = baseline.series("gov_requested.public_services")
    base_cpi = baseline.series("cpi")
    base_unemp = baseline.series("unemployment_rate")
    machines_fill, public, gap = [], [], []
    for t in range(weeks):
        ubi.step()
        machines_fill.append(ubi.latest("producer_fill.machines"))
        req_pub_ubi = ubi.latest("gov_requested.public_services") / max(ubi.latest("cpi"), 1e-9)
        req_pub_base = base_pub[t] / max(base_cpi[t], 1e-9)
        public.append(req_pub_ubi / req_pub_base)
        gap.append(ubi.latest("unemployment_rate") - base_unemp[t])
    ctx["machines_fill"] = machines_fill
    ctx["public_ratio"] = public
    ctx["unemp_gap"] = gap


@when(parsers.parse('global "{lever}" for "{key}" is set to {gval:g} and "{region}" overrides it to {rval:g}'))
def when_global_and_regional_override(ctx, lever, key, gval, region, rval):
    ctx["world"].apply_changes([
        LeverChange(lever, gval, key=key),
        LeverChange(lever, rval, key=key, region=region),
    ])


@when(parsers.parse('the "{region}" override for "{lever}" for "{key}" is cleared'))
def when_clear_regional_override(ctx, region, lever, key):
    ctx["world"].apply_changes([LeverChange(lever, None, key=key, region=region)])


@when(parsers.parse('global lever "{lever}" is set to {value:g} and the world runs for {weeks:d} weeks'))
def when_set_global_and_run(ctx, lever, value, weeks):
    w = ctx["world"]
    w.apply_changes([LeverChange(lever, value)])
    for _ in range(weeks):
        w.step()


@when(parsers.parse('"{region}" sets lever "{lever}" to {value:g} and the world runs for {weeks:d} weeks'))
def when_set_regional_and_run(ctx, region, lever, value, weeks):
    w = ctx["world"]
    w.apply_changes([LeverChange(lever, value, region=region)])
    for _ in range(weeks):
        w.step()


@when(parsers.parse("the world runs for {weeks:d} weeks"))
def when_world_runs_weeks(ctx, weeks):
    for _ in range(weeks):
        ctx["world"].step()


@when(parsers.parse('pop records are fetched for "{region}"'))
def when_fetch_pops(ctx, region):
    ctx["pop_records"] = pops(ctx["baseline"], region)


@when(parsers.parse("the simulation runs to {year:d}"))
def when_run_custom_to_year(ctx, year):
    ctx["custom_world"] = run(year, cfg=ctx["custom_cfg"])


@when("one week of demography is evaluated under calm, shortage, and famine conditions")
def when_eval_hardship_demo(ctx):
    w = ctx["demo_world"]
    R, NP = w.cfg.R, w.N.shape[1]
    health = np.ones(R) * 1e3
    w.demo["health0"] = health.copy()

    def run_week(without, severe):
        v = _clone_world_no_history(w)
        return v._demography(np.full((R, NP, 2), without), np.full((R, NP, 2), severe), health)

    ctx["calm"] = run_week(0.0, 0.0)
    ctx["short"] = run_week(0.5, 0.0)
    ctx["famine"] = run_week(0.5, 0.3)


@when("one week of demography is evaluated at 1x and 2x baseline health care")
def when_eval_health_demo(ctx):
    w = ctx["demo_world"]
    R, NP = w.cfg.R, w.N.shape[1]
    w.demo["health0"] = np.ones(R)
    zero = np.zeros((R, NP, 2))
    ctx["same_health"] = _clone_world_no_history(w)._demography(zero, zero, np.ones(R))
    ctx["more_health"] = _clone_world_no_history(w)._demography(zero, zero, np.full(R, 2.0))


@when(parsers.parse('"{region}" sets lever "{lever}" to {value:g}, non-labor prices double, and the world steps once'))
def when_min_wage_price_double(cfg, ctx, region, lever, value):
    w = ctx["world"]
    w.apply_changes([LeverChange(lever, value, region=region)])
    nonlab = ~cfg.is_labor
    w.pg *= 2.0
    w.preg[:, nonlab] *= 2.0
    w.step()
    ctx["min_wage_value"] = value


@when("both transfer worlds step once")
def when_both_transfer_worlds_step(ctx):
    ctx["base"].step()
    ctx["shocked"].step()


@when(parsers.parse("the world steps once and hardship is evaluated at {pct:g}% basic goods fill"))
def when_eval_hardship_at_fill(cfg, ctx, pct):
    w = ctx["world"]
    w.step()
    without, severe = w._hardship(w.last["hh_groups"], np.full(cfg.R, pct / 100.0))
    ctx["without"] = without
    ctx["severe"] = severe


# ---------------------------------------------------------------- Thens
@then(parsers.parse("initial world unemployment rate is between {lo:g}% and {hi:g}%"))
def then_initial_unemp_range(ctx, lo, hi):
    un0 = ctx["baseline"].history["unemployment_rate"][0][-1]
    assert lo / 100.0 < un0 < hi / 100.0


@then(parsers.parse("initial world CPI is within {tol:g} of 1.0"))
def then_initial_cpi_near_one(ctx, tol):
    cpi0 = ctx["baseline"].history["cpi"][0][-1]
    assert abs(cpi0 - 1.0) < tol


@then("automated share starts below 5% and knowledge work machine share rises from below 5% to above 90%")
def then_automation_shares(ctx):
    b = ctx["baseline"]
    assert b.series("automated_share")[0] < 0.05
    work = b.series("machine_share.knowledge_work")
    assert work[0] < 0.05 and work[-1] > 0.9


@then(parsers.parse("peak world agent count exceeds {mult:g} times its 2026 starting level"))
def then_peak_agents_growth(ctx, mult):
    a = ctx["baseline"].series("agents")
    assert a.max() > mult * a[0]


@then("unknown levers, missing keys, out-of-range values, and unknown regions raise a lever error")
def then_invalid_levers_rejected(ctx):
    w = ctx["world"]
    with pytest.raises(LeverError):
        w.apply_changes([LeverChange("no_such_lever", 0.1)])
    with pytest.raises(LeverError):
        w.apply_changes([LeverChange("income_tax", 0.1)])
    with pytest.raises(LeverError):
        w.apply_changes([LeverChange("basic_income", 99)])
    with pytest.raises(LeverError):
        w.apply_changes([LeverChange("basic_income", 0.1, region="atlantis")])


@then(parsers.parse('resolved "{key}" is {v1:g} in "{r1}" and {v2:g} in "{r2}"'))
def then_resolved_two_regions(cfg, ctx, key, v1, r1, v2, r2):
    pol = ctx["world"].levers.resolved()
    assert pol[key][cfg.ri[r1]] == v1
    assert pol[key][cfg.ri[r2]] == v2


@then(parsers.parse('resolved "{key}" in "{region}" returns to {expected:g}'))
def then_resolved_single_region(cfg, ctx, key, region, expected):
    assert ctx["world"].levers.resolved()[key][cfg.ri[region]] == expected


@then(parsers.parse("machine producer fill stays at least {floor:g} in the UBI world"))
def then_ubi_machine_fill(ctx, floor):
    assert min(ctx["machines_fill"]) >= floor


@then(parsers.parse("requested real public services stay at least {pct:g}% of baseline"))
def then_ubi_public_services(ctx, pct):
    assert min(ctx["public_ratio"]) >= pct / 100.0


@then(parsers.parse("unemployment rate stays within {pp:g} percentage points of baseline"))
def then_ubi_unemployment_gap(ctx, pp):
    assert max(ctx["unemp_gap"]) <= pp / 100.0


@then(parsers.parse("initial public share of needs is between {lo:g}% and {hi:g}%"))
def then_initial_public_share(ctx, lo, hi):
    share = ctx["world"].latest("public_share_of_needs")
    assert lo / 100.0 < share < hi / 100.0


@then(parsers.parse("public share of needs drops below {hi:g}%"))
def then_public_share_drops(ctx, hi):
    assert ctx["world"].latest("public_share_of_needs") < hi / 100.0


@then("initial real GDP is within 2% of nominal GDP and final real GDP exceeds initial real GDP")
def then_real_gdp_basics(ctx):
    b = ctx["baseline"]
    gdp, real = b.series("gdp"), b.series("real_gdp")
    assert abs(real[0] / gdp[0] - 1) < 0.02
    assert real[-1] > real[0]


@then(parsers.parse("final real GDP growth tracks deflated nominal GDP within {pct:g}%"))
def then_real_gdp_tracks_deflated(ctx, pct):
    b = ctx["baseline"]
    gdp, real, cpi = (b.series(m) for m in ("gdp", "real_gdp", "cpi"))
    assert abs((real[-1] / real[0]) / ((gdp[-1] / gdp[0]) / (cpi[-1] / cpi[0])) - 1) < pct / 100.0


@then(parsers.parse('"{region}" knowledge worker employment drops below {pct:g}% during the run'))
def then_knowledge_emp_drops(ctx, region, pct):
    emp = ctx["baseline"].series("employment_rate.knowledge_workers", region)
    low = np.argmax(emp < pct / 100.0)
    assert emp[low] < pct / 100.0, f"expected mass knowledge-work unemployment in {region}"


@then(parsers.parse('final "{region}" knowledge work wage index is below half its starting value'))
def then_knowledge_wage_drops(ctx, region):
    wage = ctx["baseline"].series("wage_index.knowledge_work", region)
    assert wage[-1] < 0.5 * wage[0]


@then(parsers.parse('every labor wage in "{region}" stays at or above {pct:g}% of initial average wage'))
def then_min_wage_floor(cfg, ctx, region, pct):
    w = ctx["world"]
    i = cfg.ri[region]
    floor = (pct / 100.0) * w.avg_wage0[i]
    assert (w.preg[i, cfg.WG] * cfg.prod_w[i] >= floor * (1 - 1e-9)).all()


@then(parsers.parse("no region and work type stays below {pct:g}% labor fill for more than {max_weeks:d} consecutive weeks"))
def then_no_hidden_labor_shortage(ctx, pct, max_weeks):
    w = ctx["baseline"]
    for r in w.cfg.regions:
        for kind in w.cfg.works:
            short = w.series(f"labor_fill.{kind}", r) < pct / 100.0
            run_len = longest = 0
            for s in short:
                run_len = run_len + 1 if s else 0
                longest = max(longest, run_len)
            assert longest <= max_weeks, f"{r} {kind}: {longest} weeks below {pct}% planned work"


@then("every region starts at its calibrated research investment share with the configured agent, robot, and production split")
def then_research_starts_as_today(ctx):
    w = ctx["baseline"]
    split = {k: t["rd_share"] for k, t in w.cfg.tech["tracks"].items()}
    for i, r in enumerate(w.cfg.regions):
        assert abs(w.series("research_share", r)[0] - w.rd_share0[i]) < 0.002, r
        for k, share in split.items():
            assert abs(w.series(f"research_split.{k}", r)[0] - share) < 0.01, (r, k)


@then(parsers.parse("world frontier agent capability crosses {pct:g}% between {start:d} and {end:d}"))
def then_frontier_capability_pace(ctx, pct, start, end):
    cap = ctx["baseline"].series("capability.agents")
    year = 2026 + np.argmax(cap > pct / 100.0) / 52
    assert cap.max() > pct / 100.0 and start <= year <= end, year


@then(parsers.parse('"{region}" closes the configured yearly spillover share of its agent tech gap to the frontier'))
def then_spillover_closes_gap(ctx, region):
    c2 = ctx["c2"]
    gap = ctx["frontier_level"] - ctx["world"].T["agent"][c2.ri[region]]
    expected = (1 - c2.tech["spillover_per_year"]) * (ctx["frontier_level"] - 1.0)
    assert abs(gap - expected) < 0.02 * (ctx["frontier_level"] - 1.0), (gap, expected)


@then("every region's research investment share stays at or above its 2026 starting share throughout the run")
def then_research_share_floor(ctx):
    w = ctx["baseline"]
    for i, r in enumerate(w.cfg.regions):
        share = w.series("research_share", r)
        assert share.min() > w.rd_share0[i] - 1e-6, r


@then(parsers.parse("no region and work type has a single-week labor fill dip of {pct:g} percentage points or more relative to neighboring weeks"))
def then_no_one_week_crashes(ctx, pct):
    w = ctx["baseline"]
    limit = pct / 100.0
    for r in w.cfg.regions:
        for kind in w.cfg.works:
            f = w.series(f"labor_fill.{kind}", r)
            dip = np.minimum(f[:-2], f[2:]) - f[1:-1]
            assert dip.max() < limit, f"{r} {kind}: a {dip.max():.2f} dip in week {int(dip.argmax()) + 1}"


@then("every week world agent output per week stays between the lowest and highest regional values")
def then_world_agent_output_bounded(ctx):
    h = np.array(ctx["baseline"].history["agent_output_per_week"])
    regions, world = h[:, :-1], h[:, -1]
    assert (world >= regions.min(1) - 1e-9).all() and (world <= regions.max(1) + 1e-9).all()


@then(
    "every region's initial going-without share is within 1 percentage point of calibrated undernourishment, "
    "or above it only where even the narrowest income spread leaves the jobless short"
)
def then_2026_hardship_matches(ctx):
    w = ctx["baseline"]
    for i, r in enumerate(w.cfg.regions):
        got = w.series("going_without", r)[0]
        target = w.cfg.undernourished[i]
        if abs(got - target) < 0.01:
            continue
        # the benefit is too low for the jobless to afford basic needs: the spread calibration
        # bottoms out at its narrowest value (0.02) and going without stays above the target
        assert got > target and w.spread[i] < 0.021, (r, got, w.spread[i])


@then(parsers.parse("analytical share-below and spent-up-to formulas match {samples:d} sampled households within 1%"))
def then_spread_matches_monte_carlo(ctx, samples):
    rng = np.random.default_rng(3)
    for m, d, sig in ctx["cases"]:
        b = m * np.exp(sig * rng.standard_normal(samples) - sig * sig / 2)
        assert abs(float(_share_below(m, d, sig)) - (b < d).mean()) < 0.01
        assert abs(float(_spent_up_to(m, d, sig)) / np.minimum(b, d).mean() - 1) < 0.01


@given("the baseline at year 5")
def baseline_at_year_5(baseline_year_5, ctx):
    ctx["world"] = copy.deepcopy(baseline_year_5, {id(baseline_year_5.cfg): baseline_year_5.cfg})


@when(parsers.parse("the world runs for {weeks:d} weeks, recording households with and without a job every {every:d} weeks"))
def run_recording_households(ctx, weeks, every):
    w = ctx["world"]
    ctx["households"] = []
    for k in range(weeks):
        w.step()
        if k % every == 0:
            ctx["households"].append((w.last["hh_groups"]["m"].copy(), w.last["hh_without"].copy()))


@then(
    "within every worker pop and region, whenever jobless households can spend at least 1% less per person "
    "than employed ones, they go without at least as much"
)
def then_jobless_go_without_more(ctx):
    WI = ctx["world"].cfg.WI
    checked = 0
    for m, without in ctx["households"]:
        emp_m, job_m = m[:, WI, 0], m[:, WI, 1]
        emp_w, job_w = without[:, WI, 0], without[:, WI, 1]
        poorer = (job_m > 0) & (job_m < emp_m * 0.99)
        checked += int(poorer.sum())
        assert (job_w[poorer] >= emp_w[poorer] - 1e-9).all(), (job_m[poorer], emp_m[poorer], job_w[poorer], emp_w[poorer])
    assert checked > 0, "expected jobless households that can spend less than employed ones"


@then("every worker pop reports employed and jobless households with valid severe hardship ordering")
def then_worker_pops_have_households(ctx):
    b = ctx["baseline"]
    for rec in ctx["pop_records"]["pops"]:
        if rec["pop"] in b.cfg.worker_pops:
            hh = rec["households"]
            assert set(hh) == {"employed", "jobless"}
            # hardship follows smoothed income, so near-ties in this week's income can go either way
            if hh["employed"]["income_per_person_week"] > 1.05 * hh["jobless"]["income_per_person_week"]:
                assert hh["jobless"]["going_without"] >= hh["employed"]["going_without"]
            assert 0 <= rec["going_without_severe"] <= rec["going_without"] <= 1


@then(parsers.parse(
    'machine pops for the world and "{region}" match agent reserves, working agents, working robots, '
    'earnings, idle robot bodies, and held capital'
))
def then_machine_pops_by_role(ctx, region):
    baseline = ctx["baseline"]
    c, last = baseline.cfg, baseline.last
    lab = last["lab"]
    for reg in (None, region):
        ix = slice(None) if reg is None else [c.ri[reg]]
        d = pops(baseline, reg)
        mach = [p for p in d["pops"] if p["kind"] != "human"]
        # human-only work has no machine pop (feature human-only-work)
        assert [p["pop"] for p in mach] == [n for j, n in enumerate(c.machine_pops) if c.phi_cap[j] > 0]
        agents = [p for p in mach if p["kind"] == "agent"]
        assert sum(p["people_m"] for p in agents) == pytest.approx(baseline.agents[ix].sum(), rel=1e-3)
        assert sum(p["machine"]["working_m"] for p in agents) == pytest.approx(lab["dep_oj"][ix].sum(), rel=1e-3)
        robots = [p for p in mach if p["kind"] == "robot"]
        assert sum(p["people_m"] for p in robots) == pytest.approx(lab["robots_dep"][ix].sum(), rel=1e-3)
        for ps, rev in ((agents, last["agent_rev"]), (robots, last["robot_rev"])):
            earned = sum(
                i["per_person_week"] * p["people_m"] * 1e-3
                for p in ps for i in p["income"]
                if i["source"].startswith("Earnings")
            )
            assert earned == pytest.approx(rev[ix].sum(), rel=1e-3)
        assert d["idle_robot_bodies_m"] == pytest.approx(
            np.maximum(baseline.robots[ix] - lab["robots_dep"][ix], 0).sum(), rel=1e-3, abs=1e-6
        )
        for p in d["pops"]:
            if p.get("headcount_metric"):
                assert p["headcount_metric"] in baseline.history, p["pop"]
    held = next(g for g in region_detail(baseline, region)["goods_stock"] if g["good"] == "robot_bodies")
    assert held["robots"]["total_m"] == pytest.approx(float(baseline.robots[c.ri[region]]), rel=1e-3)


@then("idle agent allocation keeps agents in roles that shrank and spreads extra idle agents proportionally")
def then_idle_agents_keep_role(ctx):
    working, prev = ctx["working"], ctx["prev"]
    assert _roles_with_idle(working, np.array([110.0]), prev).tolist() == [[80.0, 30.0]]
    assert _roles_with_idle(working, np.array([101.0]), prev).tolist() == [[71.0, 30.0]]
    assert _roles_with_idle(working, np.array([119.0]), prev).ravel() == pytest.approx([86.0, 33.0])
    assert _roles_with_idle(working, np.array([90.0]), None).tolist() == [[60.0, 30.0]]


@then("upstream compute demand covers all agents plus working robots and machine maintenance covers only working robots")
def then_idle_robots_cost_nothing(ctx):
    w = ctx["world"]
    lab, q_up, c = w.last["lab"], w.last["q_up"], w.cfg
    assert q_up[:, c.gi["compute"]] == pytest.approx((w.agents * w.ca + lab["robots_dep"] * w.cr) * 1e-3, rel=1e-9)
    assert q_up[:, c.gi["machines"]] == pytest.approx(lab["robots_dep"] * w.mr * 1e-3, rel=1e-9)


@then("week 0 regional births and deaths match calibrated rates within 5% and life expectancy matches within 0.5 years")
def then_2026_demo_matches(cfg, ctx):
    b = ctx["baseline"]
    pop = np.array(b.history["population"][0][:cfg.R])
    births = np.array(b.history["births"][0][:cfg.R])
    deaths = np.array(b.history["deaths"][0][:cfg.R])
    assert np.allclose(births, cfg.birth_rate * pop, rtol=0.05)
    assert np.allclose(deaths, cfg.death_rate * pop, rtol=0.05)
    assert np.allclose(b.history["life_expectancy"][0][:cfg.R], cfg.life_expectancy, atol=0.5)


@then(parsers.parse('"{grow_reg}" grows by {lo:g} to {hi:g} times while "{s1}" and "{s2}" shrink'))
def then_no_hardship_pop_trends(ctx, grow_reg, lo, hi, s1, s2):
    w = ctx["custom_world"]
    growth = lambda r: w.series("population", r)[-1] / w.series("population", r)[0]
    assert lo <= growth(grow_reg) <= hi
    assert growth(s1) < 1 and growth(s2) < 1


@then("life expectancy stays within 1 year of 2026 values with zero hardship deaths")
def then_no_hardship_le_and_deaths(ctx):
    w = ctx["custom_world"]
    c = ctx["custom_cfg"]
    assert np.abs(np.array(w.history["life_expectancy"][-1][:c.R]) - c.life_expectancy).max() < 1.0
    assert np.abs(w.series("deaths_from_hardship")).max() < 1e-6


@then("shortage raises deaths and lowers life expectancy without cutting births")
def then_shortage_demo(ctx):
    calm, short = ctx["calm"], ctx["short"]
    assert (short["deaths"] > calm["deaths"]).all()
    assert np.allclose(short["births"], calm["births"])
    assert (short["life_expectancy"] < calm["life_expectancy"]).all()


@then("famine raises deaths further, cuts births, and lowers life expectancy further")
def then_famine_demo(ctx):
    short, famine = ctx["short"], ctx["famine"]
    assert (famine["deaths"] > short["deaths"]).all()
    assert (famine["births"] < short["births"]).all()
    assert (famine["life_expectancy"] < short["life_expectancy"]).all()


@then(parsers.parse("doubled health care lowers deaths and raises life expectancy by {lo:g} to {hi:g} years in every region"))
def then_health_care_effect(ctx, lo, hi):
    same, more = ctx["same_health"], ctx["more_health"]
    gain = more["life_expectancy"] - same["life_expectancy"]
    assert (more["deaths"] < same["deaths"]).all()
    assert ((gain > lo) & (gain < hi)).all()


@then(parsers.parse("every region's week 0 trade balance magnitude is within {pct:g}% of its week 0 exports"))
def then_2026_trade_balances(cfg, ctx, pct):
    b = ctx["baseline"]
    ex = np.array(b.history["exports"][0][:cfg.R])
    bal = np.array(b.history["trade_balance"][0][:cfg.R])
    assert (np.abs(bal) <= (pct / 100.0) * ex).all()


@then(parsers.parse('"{region}" region detail matches trade indicators, industry output value, and net export goods'))
def then_region_detail_trade(cfg, ctx, region):
    w = ctx["baseline"]
    i = cfg.ri[region]
    d = region_detail(w, region)
    t = d["trade"]
    assert t["exports"] == pytest.approx(w.latest("exports", region), rel=1e-3)
    assert t["balance"] == pytest.approx(
        t["exports"] - t["imports"], rel=1e-3, abs=1e-3 * max(t["exports"], t["imports"], 1.0)
    )
    ps = w._seller_prices()[i]
    made = sum(w.last["Q"][i, l] * ps[cfg.line_output[l]] for l in range(cfg.L))
    assert abs(sum(ind["output_value"] for ind in d["industries"]) - made) < 1e-3 * made
    for g in t["goods"]:
        sign = 1 if g["direction"] == "export" else -1
        assert sign * g["quantity"] == pytest.approx(w.latest(f"net_exports.{g['good']}", region), rel=1e-3)


@then("the trade view lists every region with non-empty output")
def then_trade_api_lists_regions(cfg, ctx):
    all_ = trade(ctx["baseline"])
    assert [r["region"] for r in all_["regions"]] == list(cfg.regions)
    assert all(r["output"] for r in all_["regions"])


@then("cumulative hardship deaths equal the cumulative weekly integral of hardship death rates")
def then_hardship_deaths_integral(ctx):
    w = ctx["baseline"]
    wk = 7 / 365.25
    rate = np.array(w.history["deaths_from_hardship"])
    total = np.array(w.history["hardship_deaths_total"])
    assert np.allclose(total, np.cumsum(rate, 0) * wk, rtol=1e-9, atol=1e-9)


@then("hardship deaths share equals cumulative deaths over 2026 population")
def then_hardship_deaths_share(ctx):
    w = ctx["baseline"]
    total = np.array(w.history["hardship_deaths_total"])
    pop0 = np.array(w.history["population"][0])
    assert np.allclose(np.array(w.history["hardship_deaths_share"][-1]), total[-1] / pop0)


@then(parsers.parse(
    "hardship deaths since 2026 total between {lo:g} and {hi:g} million and the global hardship deaths event fires"
))
def then_hardship_deaths_range_and_event(ctx, lo, hi):
    w = ctx["baseline"]
    assert lo < w.history["hardship_deaths_total"][-1][-1] < hi
    assert any(e["id"] == "hardship_deaths" and e["region"] is None for e in w.events)


@then("the overview includes hardship deaths total above 100 million and mentions hardship deaths in its summary")
def then_overview_shows_deaths(ctx):
    o = overview(ctx["baseline"])
    assert o["metrics"]["hardship_deaths_total"]["value"] > 100
    assert "died from hardship since 2026" in o["summary"]


@then("the regions map includes hardship deaths share and life expectancy with nonnegative shares")
def then_map_shows_deaths(ctx):
    m = regions_summary(ctx["baseline"])
    assert "hardship_deaths_share" in m["map_metrics"] and "life_expectancy" in m["map_metrics"]
    assert all(r["metrics"]["hardship_deaths_share"] >= 0 for r in m["regions"])


@then(parsers.parse('"{region}" CPI rises above {cpi_min:g} and every labor wage meets the CPI-indexed minimum wage floor'))
def then_real_min_wage_follows_cpi(cfg, ctx, region, cpi_min):
    w = ctx["world"]
    i = cfg.ri[region]
    cpi_idx = w._cpi(w._buyer_prices())[i] / w.cpi0[i]
    expected_floor = ctx["min_wage_value"] * w.avg_wage0[i] * cpi_idx
    assert cpi_idx > cpi_min
    assert (w.preg[i, cfg.WG] * cfg.prod_w[i] >= expected_floor * (1 - 1e-9)).all()


@then(parsers.parse("CPI rises by {lo:g}% to {hi:g}% and both benefits and UBI scale with CPI within {tol:g}%"))
def then_transfers_keep_real_value(ctx, lo, hi, tol):
    base, shocked = ctx["base"], ctx["shocked"]
    cpi_ratio = shocked.latest("cpi") / base.latest("cpi")
    assert 1.0 + lo / 100.0 < cpi_ratio < 1.0 + hi / 100.0
    # the benefit for jobless workers (both worlds start with the same jobless); the benefit for idle
    # time also depends on how much work there was, which the wage shock changes (feature worker-pops)
    jobless_ben = lambda w: (w.last["ben_p"][:, w.cfg.WI] - w.last["ben_idle_p"]).sum()
    ben_ratio = jobless_ben(shocked) / jobless_ben(base)
    ubi_ratio = shocked.last["ubi"].sum() / base.last["ubi"].sum()
    assert abs(ben_ratio / cpi_ratio - 1.0) < tol / 100.0
    assert abs(ubi_ratio / cpi_ratio - 1.0) < tol / 100.0


@then("going-without is at least severe going-without everywhere and mean severe hardship exceeds 50%")
def then_hardship_ordering_under_shortage(ctx):
    assert (ctx["without"] >= ctx["severe"] - 1e-12).all()
    assert ctx["severe"].mean() > 0.5

