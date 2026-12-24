# Changing the game (features)

The game is built **feature first**, so the code, the tests and this wiki stay in sync.

**One living feature document per feature, named for what it does** (`docs/features/research.md`, `docs/features/government.md`), not numbered. Feature documents describe how the feature works **now**, in present tense — not as a changelog of diffs or past baseline numbers; git holds the history. For current numbers, [run the baseline](running.md#batch-runs); don't store its results in the docs. If a change doesn't fit any feature's scope, it is either a new feature or a sign that it belongs somewhere else.

1. **Write or edit the feature document.** A new feature gets a new `docs/features/<name>.md`, copied from `docs/features/_template.md` (`Status: draft`). A change to an existing feature edits that feature's document to describe the target behaviour, using `## Open questions` for any review items.
2. **Review.** The feature document (or the change to it) is discussed and approved (`Status: approved`) before anything is built.
3. **Build it in one commit** carrying the updated feature document (`Status: live`, with `## How it works` matching what was actually built and resolved review items removed), the code, the tests and the wiki update.
4. **Add a new feature document to the wiki** navigation in `mkdocs.yml` under *Features* (the strict wiki build fails otherwise).
5. **Deploy** with `./deploy.sh`.

In code, tests and the wiki, refer to a feature by its name: `feature research`, or a link to `docs/features/research.md`.

## Which pages to update
- A change to how the model works: the matching *How the world works* page, and a new entry in the [decision log](../design/decisions.md) explaining why.
- A new or changed lever: `data/levers.yaml` and the [Levers](../playing/levers.md) page (a test checks every lever is there).
- A new indicator: a description in `data/metrics.yaml` (a test checks this) and, if it matters, the [Indicators](../indicators.md) page.
- A new API route: the [API](api.md) page (a test checks this).
- New numbers in `data/`: nothing; the reference pages are generated.

**Bug fixes** don't need a feature; they get a change note in the commit message, and a decision log entry if they change how the model behaves. If a fix changes what a feature document says, edit it too.

**Source of truth:** the code and `data/`. The wiki describes them and the reasons behind them.
