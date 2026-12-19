Feature: Stockpiling and warehouses
  Owners hold commercial stocks of the eight storable goods in warehouses and on-site storage,
  households keep pantries of the four storable consumer goods in their houses, and the robot
  fleet is owners' stock of robot_bodies: every robot takes commercial storage, in service or idle. Stocks buffer
  shortages and income drops, spoil, respect storage, and conserve money and robot bodies (feature stockpiling).

  Scenario: 2026 starts with modest stocks and warehouses sized to fill commercial storage to target
    Given a newly calibrated 2026 world
    Then only the eight storable goods are held and households hold only the four consumer goods
    And every region has warehouses and commercial storage starts about 70% full
    And pantries fit within each pop's share of household storage

  Scenario: Stocks stay within their rules over the whole baseline run
    Given the 2026 to 2050 baseline simulation
    Then stocks are never negative and non-storable goods are never held
    And the whole robot fleet is always the owners' robot_bodies stock and the fleet is in service plus idle
    And commercial storage stays at or below about full in every region
    And weeks of cover stay within a sane range for every storable good

  Scenario: No new deposits while commercial storage is over full
    Given a new world starting in 2026
    When a region's commercial storage is filled above capacity and the simulation runs for 1 week
    Then that region's commercial stocks of traded goods do not grow

  Scenario: Pantries cushion a sudden income drop
    Given a new world starting in 2026
    When manual workers in "south_asia" lose most of their income for 1 week
    Then they draw on their pantries and consume more than they buy of the storable consumer goods

  Scenario: Commercial stocks are released in a world shortage
    Given a new world starting in 2026
    When most of the world's farms fall derelict and the simulation runs for 1 week
    Then owners sell food from their stocks and food stocks fall
    And money is conserved on every tick

  Scenario: Food spoils and durable goods keep
    Given a new world starting in 2026
    When the simulation runs for 1 week
    Then commercial food stocks lost their spoilage share and raw materials lost none

  Scenario: Working robots wear out, idle robots with room don't, robots without room wear fast
    Given a new world starting in 2026
    When half of each region's robots are idle and the simulation runs for 1 week
    Then the robot fleet loses the retire rate of the robots at work and the unhoused wear of the robots without room

  Scenario: Warehouses are funded first, outside the ranking by return
    Given a new world starting in 2026
    When commercial storage is emptier than target in one region and fuller in another
    Then the fuller region's warehouses get what owners want for them before any other option, and the emptier region wants none

  Scenario: With stockpiling switched off nothing is stocked and there are no warehouses
    Given a calibrated world with stockpiling switched off
    When the simulation runs for 4 weeks
    Then only robot bodies are held and there are no warehouses
    And money is conserved on every tick

  Scenario: The API and dashboard data show storage and stocks
    Given a new world starting in 2026
    When the simulation runs for 2 weeks
    Then region detail shows storage and the stock of every storable good with robot bodies split into in service and idle
    And the goods view shows world stockpiles and every region's storage fill
    And the markets view shows weeks of stock for storable goods
    And stock indicators are recorded in history
