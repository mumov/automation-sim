Feature: Owner spending, saving and giving
  Owners' spending grows with their real income per owner to the power eta (0.7), cash never
  raises their planned consumption, and they give a share of their surplus as basic income in their
  region (feature owner-spending).

  Scenario: Owner consumption budgets respond sublinearly to income, not accumulated cash
    Given a new world starting in 2026
    Then quadrupling income raises planned consumption by 4 to the power eta
    And increasing cash alone does not raise planned consumption

  Scenario: Owners remain solvent throughout the baseline
    Given the 2026 to 2050 baseline simulation
    Then owners' spending is finite and never negative in any region
    And owner cash is nonnegative in every recorded region and week
    And money is conserved

  Scenario: Owners give a share of their surplus, paid to workers like basic income
    Given a new world starting in 2026
    When the world runs for 8 weeks
    Then every week philanthropy is 10% of owners' surplus in every region
    And money is conserved

  Scenario: Start-of-game scenarios change owners' behaviour and nothing else
    Given the game configuration
    Then the scenario "empire_builders" sets eta 0 and giving 0
    And the scenario "insatiable_owners" sets eta 1 and keeps giving at 0.1
    And the scenario "philanthropists" keeps eta at 0.7 and sets giving 1
    And an unknown scenario is refused

  Scenario: Philanthropists give away surplus and wealth with home-region preference
    Given a world with the scenario "philanthropists"
    When the world runs for 8 weeks
    Then every week philanthropy is at least 100% of owners' surplus in every region
    And money is conserved
