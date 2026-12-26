import numpy as np
import pytest


def test_agent_decisions_discount_supplier_friction_and_foreign_bias_once(world):
    c = world.cfg
    na, af = c.ri["north_america"], c.ri["africa"]
    pol = world.levers.resolved()
    pol["automation_tax.agents"] = np.full(c.R, 0.2)
    placement = world._place_machines(world.last["lab"]["D"], world._buyer_prices(), pol)
    gross = world.qa[:, None, None] * (c.prod_w * world.preg[:, c.WG])[None, :, c.mental]
    for owner, work, discount in [(na, na, .005), (na, af, .025), (af, na, .05), (af, af, .03)]:
        expected = gross[owner, work] * .8 * (1 - discount)
        assert placement["v_net"][owner, work] == pytest.approx(expected)


def test_agent_pay_and_tax_use_full_going_rate(world):
    c = world.cfg
    pol = world.levers.resolved()
    pol["automation_tax.agents"] = np.full(c.R, 0.2)
    pb = world._buyer_prices()
    Q, A = world.last["Q"], world._coefs()
    demand = world._work_demand(Q, A)
    placement = world._place_machines(demand, pb, pol)
    lab = world._labor(Q, A, np.zeros_like(demand), pb, pol, placement, world.capacity())
    gross = (lab["M"][:, c.mental] * world.preg[:, c.WG][:, c.mental]).sum(1)
    assert gross.sum() > 0
    assert lab["agent_rev_owner"].sum() == pytest.approx(gross.sum())
    assert lab["agent_tax_work"] == pytest.approx(gross * .2)
    assert lab["agent_rev_net_owner"].sum() == pytest.approx(gross.sum() * .8)
