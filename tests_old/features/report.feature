Feature: Run reports and automatic checks
  Verifies run report Markdown and JSON generation, indicator completeness,
  yearly size limits, sampling resolutions, and automatic health checks
  (feature run-report).

  Scenario: Reports build cleanly before and after the first simulated week
    Given a new world starting in 2026
    When a report is built before stepping and again after 1 week
    Then both reports serialize cleanly to strict JSON and include all required Markdown sections
    And the initial report records 0 weeks played and the second records 1 week played

  Scenario: Every recorded indicator appears in both JSON and Markdown reports
    Given the 2026 to 2050 baseline simulation
    When the default run report is built
    Then every recorded indicator appears for every region and the world in strict JSON with matching row counts
    And every recorded indicator has its own heading in the Markdown report

  Scenario: Yearly baseline report stays compact enough for a chatbot
    Given the 2026 to 2050 baseline simulation
    When the default run report is built
    Then the sampled dates include one row per year from 2026 through 2050 plus the final week
    And the Markdown report size is below 500000 bytes

  Scenario: Sampling resolutions support week, month, and quarter and reject unknown names
    Given the 2026 to 2050 baseline simulation
    When ticks are sampled at week, month, and quarter resolutions
    Then weekly sampling returns every recorded tick index in order
    And monthly and quarterly sampling return monotonic period-start ticks across the 2026 to 2050 run
    And sampling with an unknown resolution "decade" raises an error

  Scenario: Automatic checks pass without flags on the baseline
    Given the 2026 to 2050 baseline simulation
    When automatic checks are evaluated on the baseline
    Then every automatic check completes with status pass or info

  Scenario: Automatic checks flag missing money
    Given a new world starting in 2026
    When the world loses 1 unit of household money between ticks
    Then the "money is conserved" check is flagged
