Feature: Worker pops, retraining and machine capability
  Workers retrain toward better-paying occupations, and each occupation's
  automation difficulty and machine ceiling govern how much of its work
  machines can take over (feature worker-pops, feature human-only-work).

  Scenario: Retraining follows better pay
    Given two worker occupations with people looking for work and different weekly incomes across two regions
    When weekly retraining is computed
    Then people move only toward the occupation that pays more, at the pay gap times the destination's entry rate, capped at the whole gap
    And nobody retrains into their own occupation

  Scenario: Retraining up the pay ladder requires beating the usual 2026 pay gap (temporary)
    Given three worker occupations with different current incomes and usual 2026 pay premiums
    When weekly retraining is computed with those 2026 premiums and a retraining subsidy that doubles flows
    Then nobody moves up to an occupation that pays no more than its usual 2026 premium
    And people move up in proportion to the pay gap beyond that usual premium
    And people move down to a lower-status occupation as soon as it pays more
    And the retraining subsidy doubles every flow

  Scenario: Jobs rated easier for machines to automate reach higher capability sooner
    Given the default AI agent technology curve
    When machine capability is compared across technology levels for a job rated easier for machines to automate (difficulty 0.6) versus a baseline job (difficulty 1.0)
    Then the job rated easier for machines to automate has higher capability at every technology level
    And a baseline automation difficulty of 1.0 matches the default capability curve

  Scenario: Per-job machine ceilings cap automation while uncapped jobs keep full capability
    Given a 2026 world where robots have near-maximum technology and a large active fleet
    When a week passes
    Then uncapped physical work keeps its full robot capability curve
    And service work capability is capped at 80% of the robot curve and robots do at most 80% of service work
    And artisan work has zero robot capability and robots do none of it
