Feature: Wiki and documentation consistency
  The wiki stays in sync with the game's levers, indicators and API routes,
  keeps all documentation inside docs/ (except README.md), and builds cleanly
  in strict mode: no broken links, no missing pages in the navigation, and no
  pages (such as a new feature or vision note) left out of it.

  Scenario: Every lever is explained on the levers page
    Given the game configuration
    Then every configured lever has a section on the levers documentation page

  Scenario: Every recorded indicator is described once in metrics metadata and every entry is live and complete
    Given the list of indicators recorded by the simulation
    Then every recorded indicator matches exactly one entry in metrics metadata
    And every metrics metadata entry matches at least one recorded indicator
    And every metrics metadata entry defines group, description, unit, and world fields

  Scenario: Every public API route is documented
    Given the game server API routes
    Then every API route appears on the developer API documentation page

  Scenario: All documentation lives inside docs except README.md
    Given the repository markdown files
    Then no tracked markdown file lives outside docs except README.md

  Scenario: The wiki builds cleanly in strict mode
    Given the generated reference and feature wiki pages
    When mkdocs builds the wiki in strict mode
    Then the wiki build succeeds without errors
