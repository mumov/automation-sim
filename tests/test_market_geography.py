import numpy as np
import pytest


def test_only_compute_can_reach_a_distant_buyer_from_a_power_plant_and_data_centre(world):
    c = world.cfg
    energy, compute = c.gi["energy"], c.gi["compute"]
    output = np.zeros((c.R, c.L))
    orders = np.zeros((c.R, c.G))
    for good in (energy, compute):
        output[0, np.asarray(c.line_output) == good] = 100
        orders[1, good] = 100
    # Isolate clearing from production costs and stock releases.
    _, _, _, fill, sold, _, _ = world._clear(
        output, np.zeros_like(world._coefs()), orders, np.zeros_like(orders))
    assert fill[1, energy] == sold[0, energy] == 0
    assert fill[1, compute] == sold[0, compute] == 1


def test_freight_and_local_agent_power_cost(world):
    c = world.cfg
    world.step()
    assert np.all(world.sur[:, c.gi["compute"]] == 0)
    assert np.any(world.sur[:, c.gi["chips"]] > 0)
    pb = world._buyer_prices()
    pb[0, c.gi["energy"]] *= 2
    placement = world._place_machines(world.last["lab"]["D"], pb, world.levers.resolved())
    expected = world.ca * pb[:, c.gi["compute"]] + world.ea * pb[:, c.gi["energy"]]
    assert placement["cost_a"] == pytest.approx(expected)
