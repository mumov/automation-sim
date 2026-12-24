Feature: Gradual labor and machine switching
  Weekly adjustments in the labor market — such as retraining or robots
  entering and leaving service — happen gradually rather than all at once.
  The bigger the relative gain, the larger the share of a pool that moves
  in a week, up to a weekly cap (feature worker-pops).

  Scenario: Gradual weekly switching moves a larger share when the gain is bigger, up to a weekly cap
    Given the weekly switching sensitivity and weekly cap from the simulation parameters
    When weekly switching shares are computed for negative, zero, small, and very large relative gains
    Then nothing moves when the gain is zero or negative
    And a positive gain moves a share equal to sensitivity times the gain
    And no gain ever moves more than the weekly cap

  Scenario: Idle robots enter service gradually, not all at once
    Given a 2026 world
    When every region's robot fleet doubles and a week passes
    Then robots in service grow by at most the gradual switching share of the idle robots
    And in regions with idle robots and a positive margin, only part of the idle robots enter in one week

  Scenario: Robots leave service gradually when an automation tax makes them unprofitable
    Given a 2026 world
    When a 60% automation tax on robots is set and a week passes
    Then robots in service fall, but not to zero, where the tax still leaves them earning more than nothing
