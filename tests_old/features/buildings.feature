Feature: Discrete buildings, maintenance, derelicts, and tech efficiency
  Verifies that buildings are tracked as discrete operational complexes per
  region and type with construction progress, maintenance-first allocation,
  repairable derelicts, derelict decay, production-tech building efficiency,
  and API/indicator reporting (feature buildings). Building counts and state are
  checked for every week of the baseline in the core simulation invariants.

  Scenario: 2026 calibration gives every region the buildings to make its local goods
    Given a newly calibrated 2026 world
    Then every local-good sector has at least 1 operational building in every region

  Scenario: Building efficiency scales with production tech and stacks with automation throughput
    Given a newly calibrated 2026 world
    When production tech is doubled and prior automation is set to 1.0
    Then building efficiency increases by 2 to the power of production_capacity_exp
    And combined productivity equals building efficiency times automation throughput

  Scenario: Full maintenance prevents wear and derelicts
    Given a new world starting in 2026
    When construction points are plentiful and maintenance is fully funded for 1 week
    Then wear stays 0 and no new derelicts are created in well-funded regions

  Scenario: Maintenance shortfall causes wear, derelicts, repair priority, and derelict decay
    Given a new world starting in 2026
    When a region suffers maintenance shortfalls until buildings become derelict
    Then derelict count increases while operational count decreases
    When construction points above maintenance arrive for that building type
    Then derelicts are repaired before new construction advances, at repair_cost_share of the cost of building new
    When derelicts are left unrepaired with high decay
    Then derelict decay permanently removes derelict buildings

  Scenario: API views and indicators expose discrete building state
    Given a new world starting in 2026
    When the simulation runs for 2 weeks
    Then region detail and map views include discrete building fields
    And building indicators are recorded in history
