"""Step definitions for tests/features/negotiated_wages.feature (pytest-bdd)."""
import numpy as np
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from sim.negotiation import BUY, SELL, Fills, Rules, benefit_claim, bids, least_accepted, meet, offers, revise, urgency, weeks_covered

scenarios("features/negotiated_wages.feature")

RULES = Rules()
N = r"[\d.]+"


@pytest.fixture
def ctx():
    return {"ask": [], "bid": []}


def table(rows):
    """[(price, hours), ...] per participant -> price and hour arrays, short rows padded with zero hours."""
    width = max(len(r) for r in rows)
    padded = [list(r) + [(r[0][0], 0.0)] * (width - len(r)) for r in rows]
    a = np.array(padded, float)
    return a[:, :, 0], a[:, :, 1]


def average(price, hours):
    return (price * hours).sum(1) / hours.sum(1)


# explicit offers
@given(parsers.re(rf"a specialist asks \$(?P<ask>{N}) for an hour"))
@given(parsers.re(rf"a specialist would accept as little as \${N} but asks \$(?P<ask>{N})"))
@given(parsers.re(rf"a pop asks at least \$(?P<ask>{N}) for every hour"))
def one_ask(ctx, ask):
    ctx["ask"].append([(float(ask), 1.0)])


@given(parsers.re(rf"the employer bids \$(?P<bid>{N}) for that hour"))
@given(parsers.re(rf"the employer could pay up to \${N} but bids \$(?P<bid>{N})"))
@given(parsers.re(rf"the employer bids at most \$(?P<bid>{N}) for every hour"))
def one_bid(ctx, bid):
    ctx["bid"].append([(float(bid), 1.0)])


@given(parsers.parse("a pop offers {h1:g} hours at ${p1:g} and {h2:g} hours at ${p2:g}"))
def spread_ask(ctx, h1, p1, h2, p2):
    ctx["ask"].append([(p1, h1), (p2, h2)])


@given(parsers.parse("the only employer bids ${p:g} for {h:g} hours"))
def only_bid(ctx, p, h):
    ctx["bid"].append([(p, h)])


@given(parsers.parse("one pop offers {h1:g} hours at ${p1:g} and another offers {h2:g} hours at ${p2:g}"))
def two_pops(ctx, h1, p1, h2, p2):
    ctx["ask"] += [[(p1, h1)], [(p2, h2)]]


@given(parsers.parse("one employer bids ${p1:g} for {h1:g} hours and another bids ${p2:g} for {h2:g} hours"))
def two_employers(ctx, p1, h1, p2, h2):
    ctx["bid"] += [[(p1, h1)], [(p2, h2)]]


@when("the offers meet")
def offers_meet(ctx):
    ctx["asked"], ctx["wanted"] = table(ctx["ask"]), table(ctx["bid"])
    ctx["sold"], ctx["bought"] = meet(*ctx["asked"], *ctx["wanted"])


@then(parsers.parse("the hour trades at ${p:g}"))
def trades_at(ctx, p):
    assert ctx["sold"].hours.sum() == pytest.approx(1)
    assert ctx["sold"].value.sum() == pytest.approx(p)
    assert ctx["bought"].value.sum() == pytest.approx(p)


@then("this pair trades no hours this round")
@then("both participants observe zero hours traded")
def no_trade(ctx):
    assert ctx["sold"].hours.sum() == 0 and ctx["bought"].hours.sum() == 0


@then("neither observes a settlement price for that round")
def no_price(ctx):
    assert ctx["sold"].value.sum() == 0 and ctx["bought"].value.sum() == 0


@then(parsers.parse("{h:g} hours trade at ${p:g} per hour"))
def hours_trade(ctx, h, p):
    assert ctx["sold"].hours.sum() == pytest.approx(h)
    assert ctx["sold"].value.sum() / h == pytest.approx(p)


@then(parsers.parse("{h:g} hours remain unsold"))
def hours_unsold(ctx, h):
    assert (ctx["asked"][1] - ctx["sold"].hours).sum() == pytest.approx(h)


@then(parsers.parse("the pop earns ${v:g} in wages"))
def wages_earned(ctx, v):
    assert ctx["sold"].value.sum() == pytest.approx(v)


@then(parsers.parse("the ${p1:g} pop sells {h1:g} hours and the ${p2:g} pop sells {h2:g} hours"))
def pops_sell(ctx, p1, h1, p2, h2):
    np.testing.assert_allclose(ctx["sold"].hours.sum(1), [h1, h2])


@then("every hour trades")
def all_trade(ctx):
    np.testing.assert_allclose(ctx["sold"].hours, ctx["asked"][1])
    np.testing.assert_allclose(ctx["bought"].hours, ctx["wanted"][1])


@then(parsers.parse("each employer pays the midpoint of its bid and the ask ${gap:g} below it"))
def pays_midpoint(ctx, gap):
    bought = ctx["bought"]
    np.testing.assert_allclose(bought.value.sum(1) / bought.hours.sum(1), ctx["wanted"][0][:, 0] - gap / 2)


# benefits
@given(parsers.parse("a pop has {h:g} available worker-hours"))
def capacity(ctx, h):
    ctx["capacity"] = h


@given(parsers.parse("the full benefit is ${b:g} per unworked hour"))
def benefit_rate(ctx, b):
    ctx["rate"] = b


@when(parsers.parse("{worked:g} hours sell and the other {rest:g} remain unworked"))
def hours_sell(ctx, worked, rest):
    assert worked + rest == ctx["capacity"]
    ctx["worked"] = worked
    ctx["claim"] = benefit_claim(ctx["capacity"], worked, ctx["rate"])


@when(parsers.parse("it works {worked:g} hours and claims benefits for {claimed:g} hours"))
def claims_some(ctx, worked, claimed):
    ctx["claim"] = benefit_claim(ctx["capacity"], worked, ctx["rate"], claimed)


@then(parsers.parse("the pop earns wages for {h:g} hours"))
def paid_hours(ctx, h):
    _, claimed, unclaimed, _ = ctx["claim"]
    assert ctx["capacity"] - claimed - unclaimed == pytest.approx(h)


@then(parsers.parse("its benefit entitlement is ${v:g}"))
def entitlement(ctx, v):
    assert ctx["claim"][0] == pytest.approx(v)


@then(parsers.parse("{h:g} hours go unclaimed"))
def unclaimed_hours(ctx, h):
    assert ctx["claim"][2] == pytest.approx(h)


@then(parsers.parse("the pop requests ${v:g} in benefits"))
def requested(ctx, v):
    assert ctx["claim"][3] == pytest.approx(v)


# learning and concessions
def sell_nothing(expected, concession, limit, pressure):
    """One week in which nobody bids: next week's expected price and concession."""
    price, hours = offers(expected, limit, concession, 100.0, SELL, RULES)
    sold, _ = meet(price, hours, [[1.0]], [[0.0]])
    return revise(expected, limit, concession, hours, sold, pressure, SELL, RULES)


@given("a pop sold all its offered hours at its expected wage")
def sold_out(ctx):
    expected, concession = np.array([100.0]), np.array([0.0])
    price, hours = offers(expected, 10.0, concession, 100.0, SELL, RULES)
    sold, _ = meet(price, hours, np.full((1, 1), 200.0), np.full((1, 1), 100.0))
    assert sold.hours.sum() == pytest.approx(100)
    ctx["expected"] = expected
    ctx["concession"] = revise(expected, 10.0, concession, hours, sold, 0.0, SELL, RULES)[1]


@when("it offers work again with the same expected wage")
def offers_again(ctx):
    ctx["asked"] = offers(ctx["expected"], 10.0, ctx["concession"], 100.0, SELL, RULES)


@then("it asks for more than that wage on a minority of its offered hours")
def asks_higher(ctx):
    price, hours = ctx["asked"]
    above = hours[price > ctx["expected"] * (1 + 1e-9)].sum() / hours.sum()
    assert 0 < above < 0.5


@given(parsers.parse("three otherwise identical specialist pops each believe ${p:g} is attainable"))
def three_pops(ctx, p):
    ctx["expected"], ctx["concession"] = np.full(3, p), np.zeros(3)


@given(parsers.parse("each has a minimum acceptable wage of ${p:g}"))
def minimum(ctx, p):
    ctx["limit"] = p


@given("one has no reserves, one has moderate reserves and one has ample reserves")
def reserves(ctx):
    ctx["pressure"] = urgency([0.0, 4.0, 52.0], RULES)


@when("all three offer the same hours at the same prices and sell none")
def all_fail(ctx):
    before = average(*offers(ctx["expected"], ctx["limit"], ctx["concession"], 100.0, SELL, RULES))
    e, c = sell_nothing(ctx["expected"], ctx["concession"], ctx["limit"], ctx["pressure"])
    ctx["drop"] = before - average(*offers(e, ctx["limit"], c, 100.0, SELL, RULES))


@then("the pop with no reserves lowers its average ask the most")
def poor_most(ctx):
    assert ctx["drop"][0] > ctx["drop"][1]


@then("the pop with ample reserves lowers its average ask the least")
def rich_least(ctx):
    assert ctx["drop"][1] > ctx["drop"][2] > 0


@given(parsers.parse("a pop believes ${p:g} is attainable and has exhausted its reserves"))
def desperate(ctx, p):
    ctx["expected"], ctx["concession"], ctx["limit"] = np.array([p]), np.array([0.0]), 10.0
    ctx["pressure"] = urgency([0.0], RULES)


@given("its offers failed last week")
def failed(ctx):
    ctx["expected"], ctx["concession"] = sell_nothing(ctx["expected"], ctx["concession"], ctx["limit"], ctx["pressure"])


@when(parsers.parse("it lowers its average ask to ${p:g} to secure immediate income"))
def keeps_conceding(ctx, p):
    for _ in range(52):
        if average(*offers(ctx["expected"], ctx["limit"], ctx["concession"], 100.0, SELL, RULES))[0] <= p:
            return
        failed(ctx)
    pytest.fail(f"a pop without reserves never lowers its average ask to {p}")


@then(parsers.parse("its revised belief about attainable pay remains above ${p:g}"))
def belief_above(ctx, p):
    assert ctx["expected"][0] > p


@given(parsers.parse("a worker who accepts no less than ${lo:g} and an employer who pays no more than ${hi:g}"))
def incompatible(ctx, lo, hi):
    ctx["limits"] = lo, hi


@when("their offers keep missing until both have conceded all they can")
def keep_missing(ctx):
    lo, hi = ctx["limits"]
    es, cs, eb, cb = (np.array([x]) for x in (100.0, 0.0, 50.0, 0.0))
    one = np.ones(1)
    ctx["lowest_ask"], ctx["highest_bid"] = np.inf, -np.inf
    for _ in range(260):
        pa, ha = offers(es, lo, cs, 100.0, SELL, RULES)
        pb, hb = offers(eb, hi, cb, 100.0, BUY, RULES)
        sold, bought = meet(pa, ha, pb, hb)
        assert sold.hours.sum() == 0
        ctx["lowest_ask"] = min(ctx["lowest_ask"], pa.min())
        ctx["highest_bid"] = max(ctx["highest_bid"], pb.max())
        es, cs = revise(es, lo, cs, ha, sold, one, SELL, RULES)
        eb, cb = revise(eb, hi, cb, hb, bought, one, BUY, RULES)


@then(parsers.parse("the worker never asks below ${lo:g} and the employer never bids above ${hi:g}"))
def limits_hold(ctx, lo, hi):
    assert ctx["lowest_ask"] >= lo and ctx["highest_bid"] <= hi


# private limits and reserves
@given(parsers.parse("an unworked hour gets a ${b:g} benefit"))
def hourly_benefit(ctx, b):
    ctx["benefit"] = b


@given(parsers.parse("wages are taxed at {tax:g}% and the minimum wage is ${minimum:g}"))
def tax_and_minimum(ctx, tax, minimum):
    ctx["tax"], ctx["minimum"] = tax / 100, minimum


@then(parsers.parse("the pop accepts no less than ${least:g} for an hour"))
def accepts_no_less(ctx, least):
    assert least_accepted(ctx["benefit"], ctx["tax"], ctx["minimum"]) == pytest.approx(least)


@given(parsers.parse("a pop whose savings and pantry are worth ${held:g} and whose basic needs cost ${weekly:g} a week"))
@given(parsers.parse("an employer with {held:g} units in stock whose line makes {weekly:g} units a week"))
def reserves_held(ctx, held, weekly):
    ctx["weeks"] = weeks_covered(held, weekly)


@then(parsers.parse("it could wait {weeks:g} weeks"))
def could_wait(ctx, weeks):
    assert ctx["weeks"] == pytest.approx(weeks)


@given(parsers.parse("three otherwise identical employers each expect to pay ${p:g}"))
def three_employers(ctx, p):
    ctx["expected"], ctx["concession"] = np.full(3, p), np.zeros(3)


@given(parsers.parse("each could pay up to ${p:g}"))
def maximum(ctx, p):
    ctx["limit"] = p


@given("one has no stock, one has stock for 4 weeks and one has stock for a year")
def stocks(ctx):
    ctx["pressure"] = urgency([0.0, 4.0, 52.0], RULES)


@when("all three bid for the same hours and hire none")
def hire_none(ctx):
    price, hours = offers(ctx["expected"], ctx["limit"], ctx["concession"], 100.0, BUY, RULES)
    none = Fills(np.zeros_like(hours), np.zeros_like(hours))
    e, c = revise(ctx["expected"], ctx["limit"], ctx["concession"], hours, none, ctx["pressure"], BUY, RULES)
    ctx["rise"] = average(*offers(e, ctx["limit"], c, 100.0, BUY, RULES)) - average(price, hours)


@then("the employer with no stock raises its average bid the most")
def empty_most(ctx):
    assert ctx["rise"][0] > ctx["rise"][1]


@then("the employer with the most stock raises its average bid the least")
def full_least(ctx):
    assert ctx["rise"][1] > ctx["rise"][2] > 0


@given(parsers.parse("an employer expects to pay ${expected:g} and could pay up to ${limit:g}"))
def low_expectation(ctx, expected, limit):
    ctx["expected"], ctx["limit"] = expected, limit


@given(parsers.parse("the benefit and minimum wage mean no worker accepts less than ${known:g}"))
def known_least(ctx, known):
    ctx["known"] = known


@when(parsers.parse("it bids for {h:g} hours"))
def place_bids(ctx, h):
    price, hours = bids(ctx["expected"], ctx["limit"], ctx["known"], 0.0, h, RULES)
    assert hours.sum() == pytest.approx(h)
    ctx["prices"] = price[hours > 0]


@then(parsers.parse("no bid is below ${lo:g} or above ${hi:g}"))
def bids_between(ctx, lo, hi):
    assert lo <= ctx["prices"].min() and ctx["prices"].max() <= hi


@given(parsers.parse("a pop expects ${ask:g} for an hour and an employer expects to pay ${bid:g}"))
def expectations(ctx, ask, bid):
    ctx["expects"] = ask, bid


@when(parsers.parse("they offer and seek the same {h:g} hours"))
def same_hours(ctx, h):
    ask, bid = ctx["expects"]
    ctx["asked"] = offers(ask, 10.0, 0.0, h, SELL, RULES)
    ctx["sold"], _ = meet(*ctx["asked"], *offers(bid, 1000.0, 0.0, h, BUY, RULES))


@then(parsers.parse("fewer than {h:g} hours fail to trade"))
def few_lost(ctx, h):
    assert (ctx["asked"][1] - ctx["sold"].hours).sum() < h
