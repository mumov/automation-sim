"""Step definitions for tests/features/report.feature (pytest-bdd, feature run-report)."""
import json
import re

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from sim import report

scenarios("features/report.feature")

REQUIRED_SECTIONS = (
    "## About this file",
    "## Known issues",
    "## Policy",
    "## Automatic checks",
    "## Events",
    "## Indicator descriptions",
    "## History",
    "## How the model works",
)


@pytest.fixture
def ctx():
    return {}


@pytest.fixture(scope="module")
def baseline_report_bundle(baseline):
    rep = report.build(baseline)
    md = report.to_markdown(rep)
    return rep, md


@given("a new world starting in 2026")
def new_world(make_world, ctx):
    ctx["world"] = make_world()


@given("the 2026 to 2050 baseline simulation")
def baseline_sim(baseline, ctx):
    ctx["baseline"] = baseline


@when("a report is built before stepping and again after 1 week")
def build_before_and_after(ctx):
    w = ctx["world"]
    first = report.build(w)
    first_md = report.to_markdown(first)
    w.step()
    second = report.build(w)
    second_md = report.to_markdown(second)
    ctx["reports"] = [first, second]
    ctx["markdowns"] = [first_md, second_md]


@when("the default run report is built")
def build_default_report(baseline_report_bundle, ctx):
    ctx["report"], ctx["markdown"] = baseline_report_bundle


@when("ticks are sampled at week, month, and quarter resolutions")
def sample_resolutions(ctx):
    full = ctx["baseline"]
    ctx["week_ticks"] = report.sample_ticks(full, "week")
    ctx["month_ticks"] = report.sample_ticks(full, "month")
    ctx["quarter_ticks"] = report.sample_ticks(full, "quarter")


@when("automatic checks are evaluated on the baseline")
def evaluate_baseline_checks(baseline_report_bundle, ctx):
    ctx["checks"] = baseline_report_bundle[0]["checks"]


@when("the world loses 1 unit of household money between ticks")
def world_loses_money(ctx):
    w = ctx["world"]
    w.step()
    w.M_pop[0, 1] -= 1.0
    w.step()


@then("both reports serialize cleanly to strict JSON and include all required Markdown sections")
def reports_json_and_sections(ctx):
    for rep, md in zip(ctx["reports"], ctx["markdowns"]):
        json.dumps(rep, allow_nan=False)
        for section in REQUIRED_SECTIONS:
            assert section in md, section


@then(parsers.parse("the initial report records {first:d} weeks played and the second records {second:d} week played"))
def check_weeks_played(ctx, first, second):
    assert ctx["reports"][0]["about"]["weeks_played"] == first
    assert ctx["reports"][1]["about"]["weeks_played"] == second


@then("every recorded indicator appears for every region and the world in strict JSON with matching row counts")
def every_indicator_in_json(ctx):
    full = ctx["baseline"]
    rep = ctx["report"]
    json.dumps(rep, allow_nan=False)
    rows = len(rep["history"]["dates"])
    expected_keys = set(full.cfg.regions) | {"world"}
    for name in full.history:
        s = rep["history"]["series"][name]
        assert set(s) == expected_keys, name
        assert all(len(v) == rows for v in s.values()), name


@then("every recorded indicator has its own heading in the Markdown report")
def every_indicator_in_markdown(ctx):
    full = ctx["baseline"]
    md = ctx["markdown"]
    for name in full.history:
        assert re.search(rf"^#### {re.escape(name)}(?:$|\s)", md, flags=re.MULTILINE), name


@then("the sampled dates include one row per year from 2026 through 2050 plus the final week")
def yearly_dates_structure(ctx):
    full = ctx["baseline"]
    rep = ctx["report"]
    dates = rep["history"]["dates"]
    years = [int(d[:4]) for d in dates]
    end_year = full.cfg.end_date.year
    assert years[-2] in (end_year - 1, end_year)
    assert years[:-1] == list(range(2026, years[-2] + 1))
    assert rep["history"]["weeks"][-1] == len(full.history["gdp"]) - 1


@then(parsers.parse("the Markdown report size is below {max_bytes:d} bytes"))
def markdown_size_below(ctx, max_bytes):
    size = len(ctx["markdown"].encode())
    assert size < max_bytes, size


@then("weekly sampling returns every recorded tick index in order")
def weekly_sampling(ctx):
    full = ctx["baseline"]
    assert ctx["week_ticks"] == list(range(len(full.history["gdp"])))


@then("monthly and quarterly sampling return monotonic period-start ticks across the 2026 to 2050 run")
def monthly_and_quarterly_sampling(ctx):
    m = ctx["month_ticks"]
    q = ctx["quarter_ticks"]
    assert m == sorted(set(m)) and 12 * 24 < len(m) < 12 * 26 + 3
    assert q == sorted(set(q)) and 4 * 24 < len(q) < 4 * 26 + 3


@then(parsers.parse('sampling with an unknown resolution "{res}" raises an error'))
def unknown_resolution_raises(ctx, res):
    with pytest.raises(ValueError):
        report.sample_ticks(ctx["baseline"], res)


@then("every automatic check completes with status pass or info")
def baseline_checks_pass(ctx):
    status = {c["check"]: c["status"] for c in ctx["checks"]}
    assert "money is conserved" in status
    assert all(s in ("pass", "info") for s in status.values()), status


@then(parsers.parse('the "{check_name}" check is flagged'))
def check_is_flagged(ctx, check_name):
    status = {c["check"]: c["status"] for c in report.checks(ctx["world"])}
    assert status[check_name] == "flag"
