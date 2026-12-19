Feature: Underemployment, quitting and rejoining
  Work is bought by the hour: nobody is fired, the hours there are are shared over each pop's
  roster, workers quit when the benefit pays more than a full week's wage and rejoin when the wage
  pays more (at most a quarter of a pool a week), and the unemployment benefit pays for unworked time, on a roster or off it
  (feature worker-pops).

  Scenario: Working never pays less than the benefit while a full week's wage beats it
    Given the baseline at year 5
    When the world runs for 104 weeks, recording household incomes every 4 weeks
    Then within every worker pop and region where a full week's wage after tax is at least the benefit, employed households get at least as much per person as jobless ones

  Scenario: Idle hours are paid like joblessness and nobody is laid off
    Given a new world starting in 2026
    When everyone in every worker pop is put on a roster and the simulation runs for 1 week
    Then the benefit for each idle full-time equivalent equals the benefit for each jobless worker
    And the rosters shrink only by quits and retraining

  Scenario: Workers quit in proportion to the benefit's lead over their wage
    Given a new world starting in 2026
    When the unemployment benefit is raised to 1.5 and the simulation runs for 1 week
    Then pops whose wage the benefit beats by the weekly cap or more lose the capped share and nobody rejoins them
    And pops the benefit beats by less lose that share of their roster
    And pops the benefit doesn't beat don't quit

  Scenario: People off a roster rejoin in proportion to the wage's lead over the benefit
    Given a new world starting in 2026
    When a fifth of every roster is moved off it and the simulation runs for 1 week
    Then each pop's rejoins are min(wage lead, weekly cap) of the people off its roster who aren't between jobs
