"""Tests for industrial mechanization: production tech shifts manual_work into machines and energy."""
import numpy as np

from sim.config import Config
from sim.world import World


def _line_idx(c: Config, building: str, good: str) -> int:
    return c.lines.index((building, good))


def test_mechanization_zero_at_2026_start():
    """At T_production == 1 (2026), mechanization is 0 and calibration recipes are untouched."""
    c = Config()
    w = World(c)
    assert np.allclose(w.T["production"], 1.0)
    A = w._coefs()
    expected = np.broadcast_to(c.A0, (c.R, c.L, c.G)).copy()
    expected[:, :, c.WG] *= w.sigma[:, None, :]
    assert np.allclose(A, expected)


def test_mechanization_shifts_manual_work_to_machines_and_energy():
    """Higher T_production reduces manual_work and increases machines + energy on eligible lines."""
    c = Config()
    w = World(c)
    na = c.ri["north_america"]
    af = c.ri["africa"]
    A0 = w._coefs()

    # Advance production tech in North America only
    w.T["production"][na] = 2.2
    A1 = w._coefs()

    g_mw = c.gi["manual_work"]
    g_mach = c.gi["machines"]
    g_en = c.gi["energy"]
    prod_f = 2.2 ** c.tech["production_input_exp"]

    # Eligible heavy lines mechanize in NA
    for bn, out in [("mine", "raw_materials"), ("construction_yard", "construction_points"), ("factory", "machines")]:
        l = _line_idx(c, bn, out)
        assert c.line_mechanization_max[l] > 0
        assert A1[na, l, g_mw] < A0[na, l, g_mw] * 0.5
        # Machines and energy exceed what pure prod_f scaling would give
        assert A1[na, l, g_mach] > A0[na, l, g_mach] * prod_f
        assert A1[na, l, g_en] > A0[na, l, g_en] * prod_f

    # Ineligible lines stay unmechanized (manual_work unchanged)
    for bn, out in [("factory", "luxury_goods"), ("service_hub", "services"), ("medical_centre", "health_care")]:
        l = _line_idx(c, bn, out)
        assert c.line_mechanization_max[l] == 0.0
        assert np.isclose(A1[na, l, g_mw], A0[na, l, g_mw])
        assert np.isclose(A1[na, l, g_mach], A0[na, l, g_mach] * prod_f)
        assert np.isclose(A1[na, l, g_en], A0[na, l, g_en] * prod_f)

    # Regional independence: Africa (still at T_production == 1) is unchanged
    assert np.allclose(A1[af], A0[af])
