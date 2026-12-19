Feature: Upstream automation throughput scaling
  Verifies that eligible upstream production lines gain throughput with
  automation while respecting labor limits, and reports throughput in the
  industry view (feature buildings).

  Scenario: Throughput scales with prior automation only on eligible lines and stays flat while frozen
    Given a newly initialized 2026 world before warmup
    When throughput is evaluated at 0%, 50%, and 100% prior automation
    Then at 0% automation every production line has throughput 1.0
    And at 50% automation eligible upstream lines gain half their configured maximum boost while other lines stay at 1.0
    And at 100% automation eligible upstream lines reach their configured maximum throughput while other lines stay at 1.0
    And while frozen during warmup every production line stays at throughput 1.0 even at 100% prior automation

  Scenario: Throughput gains respect labor limits while conserving money
    Given a new world starting in 2026
    When prior automation is set to 1.0 and manual workers and robots are starved to 0
    And the simulation runs for 1 week
    Then "construction_points" output stays below unconstrained capacity in every region
    And money is conserved on the tick

  Scenario: Industry view reports upstream throughput gains and bounded utilization
    Given the 2026 to 2050 baseline simulation
    When the industry view is queried for "north_america"
    Then eligible upstream lines report throughput above 1.0 while non-eligible lines stay at 1.0
    And construction yard utilization stays within normal bounds
