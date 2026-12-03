# Known limitations and upgrades

## Alpha status

TradePose is Alpha software. The authoring and research interfaces evolve between
releases, and a minor release can be breaking. There is no paid plan today. Installing
`tradepose-client` does not deploy or upgrade a server: each client release targets the
matching `tradepose-models` release and the TradePose service running at the time.

## Known limitations

- Strategy and Experiment modules are trusted Python running on your machine; they are
  not sandboxed.
- Local checks validate structure, completed-bar causality and dependencies. They cannot
  prove that a strategy is profitable or correct, and an unrecognized Polars expression is
  not evidence that a strategy is free of look-ahead.
- Results are in price points per unit. Position sizing, fees and currency conversion are
  not applied to `trades()`.
- Remote results are kept only for a limited retention window after a Run finishes.
  Download them within that window; a saved Run can then be reopened offline.
- A source snapshot proves which strategy bytes and requests were run, not that the whole
  Python environment can be reproduced.
- Agent skills guide authoring, checking and running backtests. They do not rank models
  or give investment advice. The `tradepose-strategy-selection` skill and the scoring,
  sizing and notebook parts of `backtest-research-workflow` use the unpublished
  `tradepose-analyzer` package and do not work from the PyPI packages alone.
- `skills sync` does not merge your edits; it keeps a conflicting file and reports it.

## Upgrading

Upgrade `tradepose-client` and `tradepose-models` together, to the versions a release
names, in a separate Python 3.13+ environment, and keep the old environment until your
open Runs have finished and their results are downloaded:

```bash
uv add 'tradepose-client==<version>' 'tradepose-models==<models-version>'
uv run tradepose --version
uv run tradepose skills sync --agents claude,codex
uv run tradepose skills check
```

- The client's local state is never migrated. A release that changes the local schema
  rejects an older workspace without changing it; keep the old client to read it and
  start a new workspace for new research.
- A breaking release ships an upgrade guide inside the package. List the packaged
  guides with:

  ```python
  from importlib.resources import files

  print(sorted(p.name for p in (files("tradepose_client") / "docs").iterdir() if p.name.startswith("MIGRATION")))
  ```

- The package's `CHANGELOG.md` (in the source distribution on PyPI) lists every release.
- This repository pins one client release in `pyproject.toml` and `uv.lock`. To move to a
  newer release, update both together and rerun the local checks.
