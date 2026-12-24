# Getting started

1. Open `http://steamdeck.local:8080` in a browser on the same Wi-Fi as the Steam Deck.
2. The game starts paused on 1 January 2026. Press **space** (or ▶) to let time run, or step with **+1 week** / **+1 year**.
3. Click a region on the map to see it in the side panel; click the empty sea, or "World", to go back to the whole world.
4. Change policy in the **Policy** tab. Changes take effect at the next week.
5. Watch the **Charts** tab and the **Events** tab to see what happens.

## What to expect if you change nothing

Without any policy change, AI agents take over most knowledge work first, and robots follow with manual work. Unemployment rises and wages fall. Real output keeps growing, but most of the income goes to the owners. The **Charts** tab shows when and where it happens in your game.

## Things to try

- Raise `automation_tax` and `unemployment_benefit` together: tax what machines earn and hand it to people without a job.
- Turn on `basic_income`. It is paid by borrowing, and it raises prices: wages don't follow prices yet ([known issue](../design/known-issues.md)).
- Remove the `minimum_wage` (set it to 0) and watch automation show up as falling wages instead of unemployment.
- Set a lever for one region only and compare it with the others.

The full list, with what each lever does, is on the [Levers](levers.md) page.

## One shared game

The game holds **one running world**. Everyone connected, including the AI agent once it is connected, sees and acts on the same game. Starting a new game replaces it for everyone. Games can't be saved: restarting the server starts again from 2026.
