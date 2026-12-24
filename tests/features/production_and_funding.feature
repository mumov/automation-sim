Feature: Production, funding and their indicators
  Output respects delivered inputs, owners react to losses, and indicators
  describe what actually happened.

  Scenario: No line produces beyond the inputs it was delivered
    Given a 2026 world with few factories and no spare machines
    When three weeks pass, checking every line's inputs each week
    Then the machine shortage still shows in the producers' fill

  Scenario: A line that loses money on what it sells cuts back
    Given a line that earns its normal margin at list price
    When almost none of its output sold last week
    Then it plans less output than if everything had sold

  Scenario: Machines' share is measured against completed work
    Given a world with many agents and few human researchers
    When a week passes
    Then machines' share of each kind of work is their part of the work done

  Scenario: Restocking a pantry is not consumption
    Given a world where household pantries are half empty
    When a week passes
    Then real consumption is what households used, not all they bought
    And real GDP still counts everything delivered

  Scenario: Drawing on a pantry is consumption
    Given North American manual workers lose their savings and most income
    When a week passes
    Then their region's real consumption includes what came from pantries

  Scenario: Research share stays consistent when owners run out of money
    Given North American owners plan to spend more than they have
    When a week passes
    Then research share compares the reduced research and investment budgets

  Scenario: Tax-mode switches appear in the run report
    Given a 2026 world
    When Europe switches to manual income tax and the world back to automatic
    Then both switches are in the action log and the run report

  Scenario: Robots change kind of work gradually
    Given robots doing service work while manual work pays more
    When a week passes
    Then at most the weekly switching share has moved to manual work

  Scenario: Idle agents fill open work before a low-paying region is left short
    Given idle agents, and new work in a region that pays more than another
    When agents are placed for the week
    Then the lower-paying region keeps all the agents its work needs

  Scenario: Stock put on sale stays on sale while lines cut back
    Given a world short of chips where Africa's stock is empty and the others hold less than they aim for
    When lines cut back by the share of chips they miss, round after round
    Then supply meets the chips lines still want within ten rounds

  Scenario: Machines go back to work after a week of shortage
    Given a world with many agents and a normal week behind it
    When a power failure stops most lines for one week and then ends
    Then agents do about as much work as before the failure
