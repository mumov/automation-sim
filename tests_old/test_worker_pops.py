"""Step definitions for tests/features/worker_pops.feature (pytest-bdd, feature worker-pops)."""
import shutil
from pathlib import Path

import numpy as np
import pytest
import yaml
from pytest_bdd import given, parsers, scenarios, then, when

from sim import Config, World
from sim.world import _logistic_phi, retraining

scenarios("features/worker_pops.feature")

DATA = Path(__file__).resolve().parent.parent / "data"


def _edit(path: Path, fn):
    d = yaml.safe_load(path.read_text())
    fn(d)
    path.write_text(yaml.safe_dump(d, sort_keys=False))


@pytest.fixture(scope="module")
def extra_pop_world(tmp_path_factory):
    """A test world with an extra mental worker pop that only research employs. No code names it."""
    d = tmp_path_factory.mktemp("data")
    for f in DATA.glob("*.yaml"):
        shutil.copy(f, d / f.name)
    _edit(d / "goods.yaml", lambda g: g["goods"].append({"id": "test_work", "kind": "labor", "scope": "regional"}))

    def pops(p):
        p["workers"]["testers"] = {
            "work": "test_work",
            "kind": "mental",
            "share": [0.01] * 7,
            "output_per_worker": [2000, 1500, 700, 200, 450, 150, 700],
            "difficulty": 0.6,
            "retrain_in": 0.0005,
        }
        p["workers"]["knowledge_workers"]["share"] = [s - 0.01 for s in p["workers"]["knowledge_workers"]["share"]]

    _edit(d / "pops.yaml", pops)

    def levers(lv):
        lv["levers"]["income_tax"]["keys"].append("testers")
        lv["levers"]["income_tax"]["default"]["testers"] = 0.22

    _edit(d / "levers.yaml", levers)
    _edit(d / "needs.yaml", lambda n: n["class_multiplier"].update(testers=1.0))

    def params(p):
        p["households"]["savings"]["testers"] = 0.08
        p["investment"]["rd_work"] = "test_work"

    _edit(d / "params.yaml", params)
    c = Config(d)
    w = World(c)
    for _ in range(12):
        w.step()
    return w


@pytest.fixture
def ctx():
    return {}


@given('a world configured in YAML with an extra easier "testers" mental worker pop assigned to research')
def world_with_extra_pop(extra_pop_world, ctx):
    ctx["world"] = extra_pop_world


@given("two worker pops with people looking for work and roster incomes across two regions")
def two_pop_retraining_inputs(ctx):
    ctx["looking"] = np.array([[5.0, 2.0], [4.0, 3.0]])
    ctx["income"] = np.array([[100.0, 150.0], [300.0, 100.0]])     # region 0: pop 1 pays 50% more; region 1: pop 0 pays 200% more
    ctx["rate"] = np.array([0.003, 0.02])


@given("three worker pops whose roster incomes and 2026 premiums differ")
def three_pop_retraining_inputs(ctx):
    ctx["looking"] = np.array([[10.0, 4.0, 6.0]])
    ctx["income"] = np.array([[200.0, 120.0, 500.0]])   # office, manual, research now
    ctx["premium"] = np.array([[200.0, 100.0, 400.0]])  # their 2026 full-week wages
    ctx["rate"] = np.array([0.003, 0.02, 0.0005])


@given("the default agent technology parameters")
def default_agent_tech(cfg, ctx):
    ctx["agent_tech"] = cfg.tech["agents"]


@when(parsers.parse("the extra-pop world runs for {weeks:d} weeks"))
def extra_pop_world_ran(ctx, weeks):
    assert ctx["world"].tick == weeks


@when("weekly retraining is computed")
def compute_retraining(ctx):
    ctx["rt"] = retraining(ctx["looking"], ctx["income"], ctx["rate"])


@when(parsers.parse("weekly retraining is computed with the 2026 premiums and a boost of {boost:g}"))
def compute_retraining_boosted(ctx, boost):
    ctx["boost"] = boost
    ctx["rt_unboosted"] = retraining(ctx["looking"], ctx["income"], ctx["rate"], premium=ctx["premium"])
    ctx["rt"] = retraining(ctx["looking"], ctx["income"], ctx["rate"], boost=np.array([boost]), premium=ctx["premium"])


@when("agent capability is evaluated across tech levels")
def eval_agent_capability(ctx):
    ctx["tech_levels"] = np.array([1.0, 2.0, 4.0])


@then(parsers.parse('the configured pop types include "{pop}"'))
def pop_types_include(ctx, pop):
    c = ctx["world"].cfg
    assert pop in c.pop_types
    assert pop in c.worker_pops


@then(parsers.parse('money is conserved and "{pop}" population stays finite and positive across all ticks'))
def money_and_pop_positive(ctx, pop):
    w = ctx["world"]
    assert np.abs(w.series("money_check")).max() < 1e-6 * w.series("gdp").max()
    pop_series = w.series(f"workers.{pop}")
    assert np.isfinite(pop_series).all() and (pop_series > 0).all()


@then(parsers.parse('all standard per-pop and per-work indicators are recorded for "{pop}" and "{work}"'))
def standard_indicators_recorded(ctx, pop, work):
    w = ctx["world"]
    for m in (
        f"employment_rate.{pop}",
        f"wage.{work}",
        f"wage_index.{work}",
        f"capability.{work}",
        f"machine_share.{work}",
        f"labor_fill.{work}",
        f"income_per_person.{pop}",
        f"wellbeing.{pop}",
    ):
        assert m in w.history, m


@then(parsers.parse(
    'research demands "{work}", agents perform part of it, and agents have higher capability in "{work}" than in "{other}"'
))
def research_demands_and_agents_capable(ctx, work, other):
    w = ctx["world"]
    c = w.cfg
    j = c.works.index(work)
    assert w.last["lab"]["D"][:, j].sum() > 0
    assert w.last["lab"]["M"][:, j].sum() > 0
    assert (w.phi_w[:, j] > w.phi_w[:, c.works.index(other)]).all()


@then("age cohorts sum to each pop's population")
def age_cohorts_sum(ctx):
    w = ctx["world"]
    assert np.allclose(w.age.sum(2), w.N)


@then("employment never exceeds population and all pop counts stay nonnegative")
def employment_and_pop_bounds(ctx):
    w = ctx["world"]
    assert (w.emp <= w.N + 1e-9).all() and (w.N >= 0).all()


@then("people move only to the pop that pays more, at the gap times the destination's rate, capped at the whole gap")
def two_pop_retraining_rule(ctx):
    rt, looking, inc, rate = ctx["rt"], ctx["looking"], ctx["income"], ctx["rate"]
    assert np.isclose(rt[0, 0, 1], looking[0, 0] * 0.5 * rate[1]) and rt[0, 1, 0] == 0
    assert np.isclose(rt[1, 1, 0], looking[1, 1] * 1.0 * rate[0]) and rt[1, 0, 1] == 0    # a 200% gap counts as 100%


@then("no workers retrain into their own pop")
def no_self_retraining(ctx):
    assert (np.diagonal(ctx["rt"], axis1=1, axis2=2) == 0).all()


@then("nobody moves up to a pop that pays no more than its usual premium")
def no_move_up_within_premium(ctx):
    # office pays 200 / 120 = 1.67x manual, below its 2x premium
    assert ctx["rt"][0, 1, 0] == 0


@then("people move up at the gap beyond the premium")
def move_up_beyond_premium(ctx):
    rt, looking, rate, boost = ctx["rt"], ctx["looking"], ctx["rate"], ctx["boost"]
    # research pays 500 / 200 = 2.5x office against a 2x premium: a 25% gap
    assert np.isclose(rt[0, 0, 2], looking[0, 0] * 0.25 * rate[2] * boost)
    # and 500 / 120 = 4.17x manual against a 4x premium
    assert np.isclose(rt[0, 1, 2], looking[0, 1] * (500 / 120 / 4 - 1) * rate[2] * boost)


@then("people move down to a pop that pays more at the raw income gap")
def move_down_raw(ctx):
    rt, looking, inc, rate, boost = ctx["rt"], ctx["looking"], ctx["income"], ctx["rate"], ctx["boost"]
    assert rt[0, 0, 1] == 0                                  # manual pays less than office now
    assert rt[0, 2, 0] == 0                                  # office pays less than research now
    ctx["income"] = np.array([[200.0, 250.0, 500.0]])        # manual now pays more than office
    rt2 = retraining(ctx["looking"], ctx["income"], rate, boost=np.array([boost]), premium=ctx["premium"])
    assert np.isclose(rt2[0, 0, 1], looking[0, 0] * 0.25 * rate[1] * boost)


@then("the boost doubles every flow")
def boost_doubles(ctx):
    np.testing.assert_allclose(ctx["rt"], ctx["boost"] * ctx["rt_unboosted"])


@then(parsers.parse("capability with difficulty {easy:g} exceeds capability with difficulty {base:g} across tech levels"))
def lower_difficulty_capable_earlier(ctx, easy, base):
    a, T = ctx["agent_tech"], ctx["tech_levels"]
    assert (_logistic_phi(T, a, easy) > _logistic_phi(T, a, base)).all()


@then(parsers.parse("difficulty {base:g} matches the default capability curve"))
def unit_difficulty_matches_default(ctx, base):
    a, T = ctx["agent_tech"], ctx["tech_levels"]
    assert np.allclose(_logistic_phi(T, a, base), _logistic_phi(T, a))

