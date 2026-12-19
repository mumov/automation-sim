Feature: Human-only work
  Service workers and artisans sell work machines can do only partly or not at all
  (feature human-only-work).

  Scenario: Service and craft work start with the 2026 work that moved to them
    Given a new world starting in 2026
    Then medical centres and service hubs buy mostly service work and luxury goods buy artisan work
    And service workers are between 25% and 45% and artisans under 5% of each region's non-owner people
    And knowledge, manual, service and artisan workers together are as many people as knowledge and manual workers were

  Scenario: Robots never do more than 80% of service work and never artisans' work
    Given the 2026 to 2050 baseline simulation
    Then in every region and week machines do at most 80% of service work and none of artisan work
    And capability for service work is 80% of the robots' general curve and 0 for artisan work

  Scenario: Without ceilings the capability cap changes nothing
    Given the game configuration with every machine ceiling at the default
    Then every kind of work's capability equals its uncapped curve
