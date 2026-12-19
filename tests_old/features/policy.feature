Feature: Government policy scenarios
  Directional checks that government levers steer research, automation,
  hardship, and fiscal outcomes as designed (feature government, feature research,
  feature population). Every scenario also automatically verifies on every tick
  that money is conserved, all indicators stay finite, and no region collapses
  to zero population or zero real GDP.

  Scenario: High minimum wage pulls research toward robots
    Given a new world starting in 2026
    When "europe" sets lever "minimum_wage" to 0.9
    And the simulation runs for 2 years
    Then "europe" "research_split.robot" is at least 0.03 higher than baseline

  Scenario: Higher unemployment benefits reduce jobless hardship
    Given a new world starting in 2026
    When "north_america" sets lever "unemployment_benefit" to 0.5
    And the simulation runs for 4 years
    Then "north_america" "going_without.jobless" is at least 0.05 lower than baseline

  @slow
  Scenario: Automation tax slows robot fleet growth
    Given a new world starting in 2026
    When global lever "automation_tax" for "agents" is set to 0.5
    And global lever "automation_tax" for "robots" is set to 0.5
    And the simulation runs to 2050
    Then world "robots" is less than 85% of baseline
    And world "real_gdp" is more than 60% of baseline

  Scenario: Taxing agents in one region steers them to other regions
    Given a new world starting in 2026
    When the simulation runs for 5 years
    And we branch off a policy world
    And in the policy world "north_america" sets lever "automation_tax" for "agents" to 0.8
    And both worlds run for 26 weeks
    Then "north_america" has at least 3% fewer deployed agents than the untaxed world
    And other regions have at least 1% more deployed agents than in the untaxed world
    And only "north_america" collects agent work tax

  @slow @calibration
  Scenario: Phased automation tax with UBI reduces hardship while keeping inflation bounded
    Given a new world starting in 2026
    When global lever "automation_tax" for "agents" is set to 0.5
    And global lever "automation_tax" for "robots" is set to 0.5
    And global lever "unemployment_benefit" is set to 0.6
    And the simulation runs to 2035
    And global lever "basic_income" is set to 0.15
    And the simulation runs to 2042
    And global lever "basic_income" is set to 0.30
    And the simulation runs to 2050
    Then peak world "cpi" is below 3.0
    And world "hardship_deaths_total" is less than 90% of baseline
    And world "life_expectancy" is at least 2.5 years higher than baseline
