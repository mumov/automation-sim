# The rules of docs/features/negotiated-wages.md, tested on one market in isolation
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

  Scenario: Cheaper asks and higher bids win when hours are scarce or plentiful
    Given one pop offers 50 hours at $100 and another offers 50 hours at $120
    And one employer bids $130 for 40 hours and another bids $140 for 20 hours
    When the offers meet
    Then the $100 pop sells 50 hours and the $120 pop sells 10 hours

  Scenario: No compatible hours are left stranded
    Given one pop offers 50 hours at $100 and another offers 50 hours at $120
    And one employer bids $110 for 50 hours and another bids $130 for 50 hours
    When the offers meet
    Then every hour trades
    And each employer pays the midpoint of its bid and the ask $10 below it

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

  Scenario: A round without trades moves neither side past its private limit
    Given a worker who accepts no less than $90 and an employer who pays no more than $60
    When their offers keep missing until both have conceded all they can
    Then the worker never asks below $90 and the employer never bids above $60

  Scenario Outline: A pop accepts no less than the benefit after tax or the minimum wage
    Given an unworked hour gets a $40 benefit
    And wages are taxed at 20% and the minimum wage is $<minimum>
    Then the pop accepts no less than $<least> for an hour

    Examples:
      | minimum | least |
      | 30      | 50    |
      | 60      | 60    |

  Scenario: A pop's savings and pantry are its reserves
    Given a pop whose savings and pantry are worth $600 and whose basic needs cost $200 a week
    Then it could wait 3 weeks

  Scenario: An employer's stock is its reserve
    Given an employer with 600 units in stock whose line makes 200 units a week
    Then it could wait 3 weeks

  Scenario: Employers with less stock raise their bids faster
    Given three otherwise identical employers each expect to pay $100
    And each could pay up to $150
    And one has no stock, one has stock for 4 weeks and one has stock for a year
    When all three bid for the same hours and hire none
    Then the employer with no stock raises its average bid the most
    And the employer with the most stock raises its average bid the least

  Scenario: Employers don't bid less than any worker could accept
    Given an employer expects to pay $20 and could pay up to $90
    And the benefit and minimum wage mean no worker accepts less than $50
    When it bids for 100 hours
    Then no bid is below $50 or above $90

  Scenario: A small gap between expectations loses few trades
    Given a pop expects $101 for an hour and an employer expects to pay $100
    When they offer and seek the same 100 hours
    Then fewer than 10 hours fail to trade
