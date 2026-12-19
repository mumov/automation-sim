Feature: Government financing and debt
  Verifies regional government budgets, debt limits, interest arrears,
  reserve loans, and the budget API (feature government).

  Scenario: Primary spending scales back under financing limits while accounts reconcile
    Given a new world with government financing enabled
    When global lever "basic_income" is set to 1.5
    And the debt limit is lowered to 2% of annual GDP
    And the simulation runs for 24 weeks
    Then every week borrowing stays within available credit
    And every week debt, reserve loans, interest arrears, and treasury cash reconcile with weekly flows
    And every week government revenue equals total tax receipts plus reserve interest
    And every week treasury cash stays nonnegative
    And every week actual basic income does not exceed requested basic income
    And every week primary spending is scaled down due to funding limits
    And the government borrows during the run
    And money is conserved on every tick
    And the requested "basic_income" lever setting stays at 1.5

  Scenario: Settlement waterfall accrues bond interest arrears under cash shortfall and clears them once funds return
    Given a new world with government financing enabled
    And annual GDP falls to 1% of its starting level with bonds equal to GDP and owners owing 100 in reserve loans to the treasury
    Then no new credit is available even when owners hold 5000 in cash
    When owners and the treasury both have 0 cash and 1 in bond interest is due to owners
    Then unpaid bond interest accrues as 1 in arrears
    And owners' reserve loans remain at 100 with 0 principal repaid
    And total money is unchanged by settlement
    When owners hold 1 in cash and another 1 in bond interest is due to owners
    Then owners' reserve loan repayments into the treasury fund the bond interest paid
    And no bond principal is repaid
    And total money is unchanged by settlement
    When the treasury holds 3 in cash and another 1 in bond interest is due to owners
    Then all bond interest arrears are cleared
    And all outstanding bond interest is paid to owners
    And owners also repay reserve loan principal to the treasury
    And total money is unchanged by settlement

  Scenario: Budget API aggregates regional budgets and keeps spending levers independent of taxes
    Given a new world with government financing enabled
    When global lever "automation_tax" for "robots" is set to 0.5 and the simulation advances 1 week
    Then requested spending levers are unchanged
    And the budget API reports active financing and itemized flows for the world
    And the budget API returns 404 for an unknown region
    And world budget totals equal the sum of all regional budgets
    And world debt-to-GDP equals world government debt divided by world annual GDP

  Scenario: Laissez-faire balanced-budget rule adjusts income tax scale and yields to manual mode
    Given a new world with government financing enabled
    When global lever "basic_income" is set to 0.1
    And the simulation runs for 12 weeks
    Then the regional tax scale rises above 1.0 to fund the deficit
    When automatic taxation is switched to manual mode
    Then the regional tax scale resets to 1.0 under manual control
    When automatic taxation is switched back to automatic mode
    Then automatic taxation is active again
