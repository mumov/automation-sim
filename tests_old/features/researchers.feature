Feature: Researchers and research work
  Researchers are their own mental worker pop performing research work
  (feature research). These scenarios verify 2026 calibration and R&D spending,
  agents automating research before general office work, research output
  growth and downstream technology progress, and post-automation stability.

  Scenario: Researchers start with calibrated 2026 shares and do mental research work
    Given a newly initialized 2026 world before warmup
    Then researchers make up each region's calibrated share of non-owner workers
    And researchers perform mental "research_work"

  Scenario: 2026 research spending follows regional R&D data and keeps researchers employed
    Given a new world starting in 2026
    Then each region's initial research investment share is within configured bounds and varies by region
    And research spending buys both research work and support work in every region
    And researcher employment is within 7 percentage points of each region's calibrated 2026 employment and research labor fill is above 97%

  @calibration
  Scenario: Agents automate research work before general office work
    Given a new world starting in 2026
    And the 2026 to 2050 baseline simulation
    Then agents start with higher capability in "research_work" than in "knowledge_work" in every region
    And in the baseline "research_work" reaches 96% capability before "knowledge_work" in every region and worldwide

  @calibration
  Scenario: Research output more than doubles once agents take on research
    Given the 2026 to 2050 baseline simulation
    Then during 2035 agents perform more than 50% of research work in every region
    And average 2035 research output is more than 2 times 2026 levels worldwide and in every region

  Scenario: Higher research funding produces more research output and faster technology growth
    Given a new world starting in 2026
    When "europe" sets lever "rd_funding" to 0.2 and both funded and unfunded worlds run for 1 year
    Then "europe" produces more research units than the unfunded world
    And "europe" reaches higher agent, robot, and production tech levels than the unfunded world

  Scenario: Displaced researchers remain numerically stable and shrink after automation
    Given the 2026 to 2050 baseline simulation
    Then researcher wages stay finite and positive and employment stays within 0 to 100% through 2050 in every region
    And the worldwide researcher workforce shrinks by 2050 after research automates
