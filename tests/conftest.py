"""Shared fixtures."""
import copy

import pytest

from sim import Config, World


@pytest.fixture(scope="session")
def _warm_world():
    return World(Config())


@pytest.fixture
def world(_warm_world):
    """An isolated 2026 world, cloned so tests don't each repeat the settle-in period."""
    return copy.deepcopy(_warm_world, {id(_warm_world.cfg): _warm_world.cfg})
