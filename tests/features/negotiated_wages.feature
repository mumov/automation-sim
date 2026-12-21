# Draft examples for review against docs/features/negotiated-wages.md
Feature: Negotiating an hour of work

  Scenario: Compatible offers share the difference
    Given a specialist asks $140 for an hour
    And the employer bids $150 for that hour
    When the offers meet
    Then the hour trades at $145

  Scenario: Private limits leave room but the offers miss
    Given a specialist would accept as little as $60 but asks $150
    And the employer could pay up to $160 but bids $140
    When the offers meet
    Then this pair trades no hours this round

  Scenario: Only part of a pop's hours find a buyer
    Given a pop offers 20 hours at $130 and 80 hours at $150
    And the only employer bids $140 for 100 hours
    When the offers meet
    Then 20 hours trade at $135 per hour
    And 80 hours remain unsold
    And the pop earns $2700 in wages

  Scenario: Every unworked hour qualifies for underemployment benefit
    Given a pop has 100 available worker-hours
    And the full benefit is $4 per unworked hour
    When 30 hours sell and the other 70 remain unworked
    Then the pop earns wages for 30 hours
    And its benefit entitlement is $280

  Scenario: Eligible hours can go unclaimed
    Given a pop has 100 available worker-hours
    And the full benefit is $4 per unworked hour
    When it works 30 hours and claims benefits for 20 hours
    Then 50 hours go unclaimed
    And the pop requests $80 in benefits

  Scenario: A successful pop still tests higher wages
    Given a pop sold all its offered hours at its expected wage
    When it offers work again with the same expected wage
    Then it asks for more than that wage on a minority of its offered hours

  Scenario: Less secure workers can open at the same ask but concede faster
    Given three otherwise identical specialist pops each believe $150 is attainable
    And each has a minimum acceptable wage of $10
    And one has no reserves, one has moderate reserves and one has ample reserves
    When all three offer the same hours at the same prices and sell none
    Then the pop with no reserves lowers its average ask the most
    And the pop with ample reserves lowers its average ask the least

  Scenario: A failed round has no realised wage
    Given a pop asks at least $150 for every hour
    And the employer bids at most $80 for every hour
    When the offers meet
    Then both participants observe zero hours traded
    And neither observes a settlement price for that round

  Scenario: An urgent concession can outpace learning
    Given a pop believes $150 is attainable and has exhausted its reserves
    And its offers failed last week
    When it lowers its average ask to $80 to secure immediate income
    Then its revised belief about attainable pay remains above $80
