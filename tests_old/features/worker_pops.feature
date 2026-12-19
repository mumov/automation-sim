Feature: Data-driven worker pops and retraining
  Worker pops are defined in YAML data rather than hardcoded in simulation
  code (feature worker-pops). These scenarios verify adding a new worker pop via
  data files only, population accounting, retraining rules, and automation
  capability difficulty.

  Scenario: Adding a new worker pop in YAML works without code changes
    Given a world configured in YAML with an extra easier "testers" mental worker pop assigned to research
    When the extra-pop world runs for 12 weeks
    Then the configured pop types include "testers"
    And money is conserved and "testers" population stays finite and positive across all ticks
    And all standard per-pop and per-work indicators are recorded for "testers" and "test_work"
    And research demands "test_work", agents perform part of it, and agents have higher capability in "test_work" than in "knowledge_work"
    And age cohorts sum to each pop's population
    And employment never exceeds population and all pop counts stay nonnegative

  Scenario: Two-pop retraining follows the income gap
    Given two worker pops with people looking for work and roster incomes across two regions
    When weekly retraining is computed
    Then people move only to the pop that pays more, at the gap times the destination's rate, capped at the whole gap
    And no workers retrain into their own pop

  Scenario: Retraining up the pay ladder needs more than the 2026 premium
    Given three worker pops whose roster incomes and 2026 premiums differ
    When weekly retraining is computed with the 2026 premiums and a boost of 2.0
    Then nobody moves up to a pop that pays no more than its usual premium
    And people move up at the gap beyond the premium
    And people move down to a pop that pays more at the raw income gap
    And the boost doubles every flow

  Scenario: Lower capability difficulty makes agents capable earlier
    Given the default agent technology parameters
    When agent capability is evaluated across tech levels
    Then capability with difficulty 0.6 exceeds capability with difficulty 1.0 across tech levels
    And difficulty 1.0 matches the default capability curve
