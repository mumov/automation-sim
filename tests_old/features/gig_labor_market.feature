Feature: Gig labor market and gradual switching
  Work is bought by the hour and every weekly move, human or machine, follows one rule: the share
  of a pool that moves is min(sensitivity x relative gain, max_share), a quarter a week at most. Robots live in commercial storage,
  and owners count its rent in what a robot earns (feature worker-pops, feature stockpiling).

  Scenario: One rule for every move
    Given the switching sensitivity from the parameters
    Then the share that moves is the gain times the sensitivity, capped at the weekly maximum, and nothing without a gain

  Scenario: Idle robots enter service at their margin, not all at once
    Given a new world starting in 2026
    When every region's robot fleet doubles and the simulation runs for 1 week
    Then robots in service grow by at most min(sensitivity x best margin, weekly cap) of the idle robots
    And in a region with idle robots and a positive margin only part of the idle robots enter

  Scenario: Robots leave service gradually when a tax makes them unprofitable
    Given a new world starting in 2026
    When a 60% automation tax on robots is set and the simulation runs for 1 week
    Then robots in service fall, but not to zero, where the tax leaves them earning more than nothing

  Scenario: Robot purchases fit the free storage and rent is part of a robot's return
    Given a new world starting in 2026
    When a region's commercial storage is full and the simulation runs for 1 week
    Then that region buys no more robots than the robots wearing out
    And a robot's weekly rent is its storage space times the warehouse cost of space times depreciation plus the warehouses' normal return
    And each robot takes its storage_per_robot of commercial storage, whatever its body costs
