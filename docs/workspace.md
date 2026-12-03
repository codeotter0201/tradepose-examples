# Workspace, CLI and configuration

A TradePose workspace is an ordinary project directory created with
`uv run tradepose init .`. Strategies live in `playbook/strategies/`, local state in
`.tradepose/` and downloaded results in `results/`. `tradepose init` writes a managed
`.gitignore` block that keeps `.env`, the local state database, generated files and
downloaded results out of version control.

## Health check

```bash
uv run tradepose --version
uv run tradepose doctor          # versions, readiness and suggested next actions
uv run tradepose doctor --json
```

## Strategies and Experiments

```bash
uv run tradepose strategy new my_strategy --template sma-crossover
uv run tradepose strategy show my_strategy
uv run tradepose strategy check my_strategy

uv run tradepose experiment new my_2024 --source working:my_strategy --year 2024
uv run tradepose experiment check my_2024
uv run tradepose experiment preview my_2024 --verbose
uv run tradepose experiment show my_2024
uv run tradepose experiment history my_2024
uv run tradepose experiment diff my_2024
uv run tradepose experiment clone my_2024 --as my_2025
```

Everything above runs locally. Experiments are revisioned rather than overwritten, so
`history` and `diff` show how the settings changed.

## Runs

```bash
uv run tradepose experiment run my_2024     # the only command here that submits remote work
uv run tradepose run list
uv run tradepose run show <run-id> --verbose
uv run tradepose run resume <run-id>
uv run tradepose run export <run-id> --output evidence.json
```

`experiment run` shows the exact amount of remote work and asks for confirmation before
submitting. `--yes` skips the prompt; use it only in automation that has already reviewed
the preview. Remote execution is subject to the usage limits of your account.

## Local state and cleanup

Workspace metadata is in `.tradepose/state.sqlite3`; downloaded artifacts are under
`results/runs/<run-id>/`. Back them up together.

A finished Run that you have not protected becomes eligible for local cleanup after
seven days by default:

```bash
uv run tradepose run keep <run-id> --reason "selected for forward evaluation"
uv run tradepose run unkeep <run-id>
uv run tradepose state info
uv run tradepose state clean            # previews what would be removed
```

`state clean` only previews unless you explicitly apply it, and removing local files never
cancels remote work.

Local state is never migrated between client releases that change its schema: a
workspace created by an older client is rejected without changes. Keep the old
environment to read old Runs, and create a new workspace for new research. See
[Known limitations and upgrades](limitations.md#upgrading).

## Instruments

The workspace instrument catalog supplies canonical instrument keys and market metadata.
Synchronizing it needs an API key:

```bash
uv run tradepose instruments sync
uv run tradepose instruments status
```

Read the catalog offline, with editor completion:

```python
from tradepose_client import load_instruments

instruments = load_instruments()
key = instruments.PEPPERSTONE.NAS100  # "PEPPERSTONE:NAS100" if present in your catalog
```

For completion in VS Code, open the workspace root, select the project's Python
interpreter and enable Pylance and Jupyter. New workspaces configure the generated type
stubs automatically; for an existing workspace, preview and then apply the change:

```bash
uv run tradepose instruments configure-pyright --json
uv run tradepose instruments configure-pyright --apply --json
```

After a sync, restart the Python language server if completion has not refreshed, and
call `load_instruments()` again to refresh runtime values.

## Agent skills

```bash
uv run tradepose skills install --agents claude,codex
uv run tradepose skills check
uv run tradepose skills sync --agents claude,codex   # after upgrading the client
```

Skills are local guidance files for coding agents. They do not submit research or grant
an agent permission to run remote work. `skills sync` never overwrites a file you
edited; it reports the conflict instead.

## Configuration

Credentials and settings come from constructor arguments first, then `TRADEPOSE_`
environment variables, then a `.env` file, then defaults.

| Setting | Default | Purpose |
| --- | --- | --- |
| `TRADEPOSE_API_KEY` | none | API key from the dashboard; needed only to run backtests and sync instruments |
| `TRADEPOSE_SERVER_URL` | `https://api.tradepose.com` | TradePose API endpoint |
| `TRADEPOSE_TIMEOUT` | 30 seconds | Ordinary HTTP calls (1–600) |
| `TRADEPOSE_POLL_INTERVAL` | 2 seconds | How often a waiting Run polls |
| `TRADEPOSE_POLL_TIMEOUT` | 300 seconds | Default observation timeout (10–3600) |
| `TRADEPOSE_MAX_CONNECTIONS` | 100 | HTTP connection pool size |
| `TRADEPOSE_MAX_KEEPALIVE_CONNECTIONS` | 20 | Idle connections kept open |
| `memory_limit_bytes` (argument to `run()`) | 512 MiB | Memory budget for one Run's downloads |

These are local settings. They cannot raise server-side limits. Never commit an API key;
keep it in `.env` (ignored by Git) or your shell environment.
