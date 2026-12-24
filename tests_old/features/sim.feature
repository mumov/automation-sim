Feature: Core simulation invariants and dynamics
  Core simulation checks covering baseline completion, money conservation,
  numerical bounds (including buildings), automation takeoff, determinism,
  lever validation, wages and minimum wage, research and spillovers, hardship
  and households, machine pops, population dynamics, trade balance, and
  real-terms indexation. Scenarios tagged @calibration check that the baseline
  tells the story it was tuned to tell; they are expected to need updating
  when the model is rebalanced.

  Scenario: Warmup leaves 2026 near calibrated unemployment and CPI
    Given the 2026 to 2050 baseline simulation
    Then initial world unemployment rate is between 5% and 11%
    And initial world CPI is within 0.05 of 1.0

  @calibration
  Scenario: Automation takes off over the 2026 to 2050 baseline
    Given the 2026 to 2050 baseline simulation
    Then automated share starts below 5% and knowledge work machine share rises from below 5% to above 90%
    And peak world agent count exceeds 50 times its 2026 starting level

  Scenario: Invalid lever changes are rejected
    Given a newly initialized 2026 world before warmup
    Then unknown levers, missing keys, out-of-range values, and unknown regions raise a lever error

  Scenario: Regional lever overrides take precedence and clear back to global values
    Given a newly initialized 2026 world before warmup
    When global "automation_tax" for "robots" is set to 0.2 and "europe" overrides it to 0.5
    Then resolved "automation_tax.robots" is 0.5 in "europe" and 0.2 in "africa"
    When the "europe" override for "automation_tax" for "robots" is cleared
    Then resolved "automation_tax.robots" in "europe" returns to 0.2

  Scenario: Basic income preserves machine fill, requested real public services, and jobs
    Given a new world starting in 2026 with global "basic_income" set to 0.3
    When the UBI world runs for 104 weeks against baseline
    Then machine producer fill stays at least 0.80 in the UBI world
    And requested real public services stay at least 95% of baseline
    And unemployment rate stays within 12 percentage points of baseline

  Scenario: Public services cover a substantial share of needs and drop when cut
    Given a new world starting in 2026
    Then initial public share of needs is between 20% and 60%
    When global lever "public_spending" is set to 0.0 and the world runs for 4 weeks
    Then public share of needs drops below 5%

  Scenario: Real output is measured at 2026 prices and grows with automation
    Given the 2026 to 2050 baseline simulation
    Then initial real GDP is within 2% of nominal GDP and final real GDP exceeds initial real GDP
    And final real GDP growth tracks deflated nominal GDP within 70%

  @calibration
  Scenario: Mass knowledge-work unemployment pushes knowledge wages down
    Given the 2026 to 2050 baseline simulation
    Then "north_america" knowledge worker employment drops below 30% during the run
    And final "north_america" knowledge work wage index is below half its starting value

  Scenario: Minimum wage enforces a regional wage floor
    Given a new world starting in 2026
    When "europe" sets lever "minimum_wage" to 0.9 and the world runs for 10 weeks
    Then every labor wage in "europe" stays at or above 90% of initial average wage

  Scenario: No region suffers a hidden labor shortage below 50% fill for more than 26 weeks
    Given the 2026 to 2050 baseline simulation
    Then no region and work type stays below 50% labor fill for more than 26 consecutive weeks

  Scenario: 2026 research share and track split match calibration
    Given the 2026 to 2050 baseline simulation
    Then every region starts at its calibrated research investment share with the configured agent, robot, and production split

  @calibration
  Scenario: Frontier agent capability reaches 96% between 2031 and 2036
    Given the 2026 to 2050 baseline simulation
    Then world frontier agent capability crosses 96% between 2031 and 2036

  Scenario: Technology spillover closes the configured share of the frontier gap per year without research
    Given a world with all research progress rates set to 0 and "north_america" agent tech at 2.0
    When the world runs for 52 weeks
    Then "africa" closes the configured yearly spillover share of its agent tech gap to the frontier

  Scenario: Regional research share never falls below its 2026 floor
    Given the 2026 to 2050 baseline simulation
    Then every region's research investment share stays at or above its 2026 starting share throughout the run

  Scenario: Agent stickiness prevents single-week labor fill crashes
    Given the 2026 to 2050 baseline simulation
    Then no region and work type has a single-week labor fill dip of 35 percentage points or more relative to neighboring weeks

  Scenario: World agent output per week lies between regional minimum and maximum
    Given the 2026 to 2050 baseline simulation
    Then every week world agent output per week stays between the lowest and highest regional values

  Scenario: 2026 hardship matches calibrated undernourishment within one percentage point
    Given the 2026 to 2050 baseline simulation
    Then every region's initial going-without share is within 1 percentage point of calibrated undernourishment, or above it only where even the narrowest income spread leaves a pop short

  Scenario: Household lognormal spread formulas match Monte Carlo sampling
    Given lognormal household budget test cases
    Then analytical share-below and spent-up-to formulas match 100000 sampled households within 1%

  Scenario: Machine pops appear by role with accurate counts, earnings, and idle robot capital
    Given the 2026 to 2050 baseline simulation
    Then machine pops for the world and "north_america" match agent reserves, working agents, working robots, earnings, idle robot bodies, and held capital

  Scenario: Idle agents stay in roles that lost work before spreading by working share
    Given working agent counts by role and prior role sizes
    Then idle agent allocation keeps agents in roles that shrank and spreads extra idle agents proportionally

  Scenario: Idle robots incur no running costs while all agents pay compute costs
    Given a new world starting in 2026
    When the world runs for 3 weeks
    Then upstream compute demand covers all agents plus working robots and machine maintenance covers only working robots

  Scenario: 2026 births, deaths, and life expectancy match calibrated demographic data
    Given the 2026 to 2050 baseline simulation
    Then week 0 regional births and deaths match calibrated rates within 5% and life expectancy matches within 0.5 years

  @slow @calibration
  Scenario: Without hardship or health care effects, populations follow demographic trends
    Given a configuration with hardship mortality, famine effects, and health care effects disabled
    When the simulation runs to 2050
    Then "africa" grows by 1.60 to 1.85 times while "europe" and "east_asia" shrink
    And life expectancy stays within 1 year of 2026 values with zero hardship deaths

  Scenario: Going without increases deaths and famine cuts births and life expectancy
    Given a copy of the baseline world prepared for isolated demography checks
    When one week of demography is evaluated under calm, shortage, and famine conditions
    Then shortage raises deaths and lowers life expectancy without cutting births
    And famine raises deaths further, cuts births, and lowers life expectancy further

  Scenario: Higher health care per person lowers deaths and raises life expectancy
    Given a copy of the baseline world prepared for isolated demography checks
    When one week of demography is evaluated at 1x and 2x baseline health care
    Then doubled health care lowers deaths and raises life expectancy by 0.5 to 6 years in every region

  Scenario: Every region's trade is balanced within 7% of exports in week 0
    Given the 2026 to 2050 baseline simulation
    Then every region's week 0 trade balance magnitude is within 7% of its week 0 exports

  Scenario: Region detail and trade views report consistent trade and industry output values
    Given the 2026 to 2050 baseline simulation
    Then "north_america" region detail matches trade indicators, industry output value, and net export goods
    And the trade view lists every region with non-empty output

  Scenario: Hardship deaths total accumulates weekly hardship deaths
    Given the 2026 to 2050 baseline simulation
    Then cumulative hardship deaths equal the cumulative weekly integral of hardship death rates
    And hardship deaths share equals cumulative deaths over 2026 population

  @calibration
  Scenario: Baseline hardship deaths land in the expected range and fire the global event
    Given the 2026 to 2050 baseline simulation
    Then hardship deaths since 2026 total between 150 and 600 million and the global hardship deaths event fires

  Scenario: Overview and map views display hardship deaths since 2026
    Given the 2026 to 2050 baseline simulation
    Then the overview includes hardship deaths total above 100 million and mentions hardship deaths in its summary
    And the regions map includes hardship deaths share and life expectancy with nonnegative shares

  Scenario: Real minimum wage scales up when prices double
    Given a new world starting in 2026
    When "europe" sets lever "minimum_wage" to 0.9, non-labor prices double, and the world steps once
    Then "europe" CPI rises above 1.8 and every labor wage meets the CPI-indexed minimum wage floor

  Scenario: Unemployment benefits and UBI preserve real value under inflation and falling wages
    Given a baseline transfer world and a price-shocked transfer world with 50% higher prices and 50% lower wages
    When both transfer worlds step once
    Then CPI rises by 45% to 55% and both benefits and UBI scale with CPI within 2%

  Scenario: Going-without share is never below severe going-without under extreme shop shortages
    Given a new world starting in 2026
    When the world steps once and hardship is evaluated at 20% basic goods fill
    Then going-without is at least severe going-without everywhere and mean severe hardship exceeds 50%
