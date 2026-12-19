Feature: Consumer goods line up with the needs tiers
  Clothing is a basic need, household goods (electronics included) are everyday,
  and the luxury tier buys luxury goods, services and housing (feature consumer-goods).

  Scenario: Electronics is gone and the luxury tier buys only luxury goods, services and housing
    Given the game configuration
    Then no good, recipe or need is called "electronics"
    And clothing is a basic need and household goods an everyday need
    And the luxury tier weights are luxury goods 0.50, services 0.35 and housing 0.15
    And factories make luxury goods with craft work as the largest input

  Scenario: A rich household buys ordinary goods only up to its needs plus comfort
    Given a new world starting in 2026
    When owners' consumption budget is multiplied by 100 and then by 1000
    Then owners buy the same food, clothing, household goods, health care, energy and compute at both budgets
    And owners buy more luxury goods, services and housing at the larger budget
