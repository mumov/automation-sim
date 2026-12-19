Feature: Owner investment by target stock
  Owners invest the way firms plan capacity: each building type and robots have a target
  stock, owners close part of each gap a week, rank the best returns first while an option
  earns its normal return, steer their spending toward that ranking over several weeks, and
  keep money no gap needs as cash (feature owner-investment).

  Scenario: Every week's plan respects the budget, ranks the best returns first and steers gradually
    Given the 2026 to 2050 baseline simulation
    Then funded spending never exceeds the money for new capital and unspent money is never negative
    And when money runs short, the best-first plan funds an option only after every option with a higher return got all it wanted
    And each week, every option's share of the money moves only the steering fraction of the way toward its best-first share
    And an option earning less than its normal return minus the hurdle band gets nothing

  Scenario: Robots are funded by the work they could do, not by the robot capital that exists
    Given a new world starting in 2026
    When robots earn far above their normal return and could do far more work than the robots that exist
    And the simulation runs for 1 week
    Then robots get the smaller of the money for new capital and what owners want for them

  Scenario: Money no gap needs stays with the owners
    Given a new world starting in 2026
    When every target is already met and the simulation runs for 1 week
    Then nothing beyond maintenance and robot replacement is bought, the rest is reported as unspent, and money is conserved

  Scenario: The investment view shows the funding order and the world heatmap
    Given the baseline at year 5
    Then the region view lists warehouses first, then every option in order of return, with wanted and funded spending
    And the world view gives each region's funded share for every option
