# TradePose examples

Runnable examples for [`tradepose-client`](https://pypi.org/project/tradepose-client/):
write a strategy in Python, backtest it on the TradePose cloud, and get every trade
back as a Polars DataFrame / Parquet file.

```text
playbook/strategies/*.py ──► Experiment.preview() ──► Experiment.run() ──► run.wait() ──► result.trades()
   (your strategy code)        (local compile,          (remote backtest     (poll until     (Polars DataFrame
                                no network)              on TradePose)        complete)       → trades.parquet)
```

> **Alpha.** TradePose is in Alpha. APIs, result columns and service limits can change
> between releases. There is no paid plan today.

## What is in this repository

| Path | Purpose |
| --- | --- |
| `playbook/strategies/` | Three strategies generated from the SDK's built-in templates: `rsi_reversion`, `sma_crossover`, `multi_timeframe`. |
| `scripts/run_backtest.py` | Build an Experiment in code → preview → run → wait → save → write `trades.parquet`. |
| `scripts/download_trades.py` | List saved Runs, or reopen one by Run ID and write its trades again (no new work is submitted). |
| `sample/trades.parquet` | Trades from a real run of `rsi_reversion` on 2024, so you can look at the output without an API key. |
| `.github/workflows/check.yml` | Key-free CI: `tradepose doctor`, `strategy check`, and a local preview of every strategy. |

## Prerequisites

- [uv](https://docs.astral.sh/uv/) (it installs Python 3.13 for you if needed)
- Git
- A TradePose API key for the remote backtest: sign up at
  [app.tradepose.com](https://app.tradepose.com/sign-up), then create a key on the
  [API keys](https://app.tradepose.com/dashboard/api-keys) page.
  The local preview steps work without one.

## Quick start

### 1. Clone and install

```bash
git clone https://github.com/codeotter0201/tradepose-examples.git
cd tradepose-examples
uv sync --locked
```

### 2. Preview locally (no API key)

```bash
uv run python scripts/run_backtest.py --preview-only
```

Expected output:

```text
Preview OK: rsi_reversion, 2024, 1 case(s), 1 workload(s), request 79ddeee8f22f
```

The first run recreates the local workspace state in `.tradepose/` (ignored by Git)
and discovers the committed strategy files. The preview compiles the strategy and the
backtest request on your machine; nothing is sent.

### 3. Add your API key

```bash
cp .env.example .env
```

Edit `.env` and set `TRADEPOSE_API_KEY`. `.env` is ignored by Git; never commit it.

```dotenv
TRADEPOSE_API_KEY=your-key
TRADEPOSE_SERVER_URL=https://api.tradepose.com
```

### 4. Run the backtest and download trades

```bash
uv run python scripts/run_backtest.py
```

Expected output (abridged; a 2024 run of `rsi_reversion` takes a few seconds):

```text
Preview OK: rsi_reversion, 2024, 1 case(s), 1 workload(s), request 79ddeee8f22f
Submitted Run c5a506d9-…; waiting for the result...
shape: (177, 6)
┌─────────────────────┬─────────────────────────┬───────────┬─────────────┬────────────┬────────┐
│ entry_time          ┆ exit_time               ┆ direction ┆ entry_price ┆ exit_price ┆ pnl    │
╞═════════════════════╪═════════════════════════╪═══════════╪═════════════╪════════════╪════════╡
│ 2024-01-02 03:00:00 ┆ 2024-01-02 05:15:00 UTC ┆ 1         ┆ 16820.6     ┆ 16828.5    ┆ 7.9    │
│ …                   ┆ …                       ┆ …         ┆ …           ┆ …          ┆ …      │
└─────────────────────┴─────────────────────────┴───────────┴─────────────┴────────────┴────────┘
Wrote 177 trades to output/trades.parquet
Run ID: c5a506d9-…
```

Options: `--strategy sma_crossover`, `--year 2023`, `--output path.parquet`,
`--timeout 600`. Run `uv run python scripts/run_backtest.py --help` for the list.

### 5. Reopen a saved Run later

`run_backtest.py` saves each Run in this checkout's local state. List and reopen them:

```bash
uv run python scripts/download_trades.py
```

```bash
uv run python scripts/download_trades.py <RUN_ID> --output output/my_run.parquet
```

Saved Runs live in `.tradepose/state.sqlite3`, which is not committed, so a Run ID can
be reopened only in the checkout that created it.

## Reading the trades

```python
import polars as pl

trades = pl.read_parquet("sample/trades.parquet")
print(trades.select("entry_time", "exit_time", "direction", "entry_price", "exit_price", "pnl"))
```

One row per trade. The columns you will use first:

| Column | Meaning |
| --- | --- |
| `entry_time`, `exit_time` | Entry and exit timestamps (UTC). `exit_time` is null for a trade still open when the period ends. |
| `direction` | `1` long, `-1` short. |
| `entry_price`, `exit_price` | Fill prices in the instrument's price units. |
| `pnl` | Profit or loss per unit, in price points (no position sizing or fees applied). |
| `mae`, `mfe` | Maximum adverse / favorable excursion while the trade was open, in price points. |
| `holding_bars`, `holding_seconds` | Time in the trade. |
| `entry_reason`, `exit_reason` | Integer codes for why the trade opened and closed. |
| `recipe_name`, `policy_label`, `stop_loss_multiple`, `take_profit_multiple`, … | Which strategy and exit policy produced the row. |
| `run_id`, `definition_ref`, `workload_ref`, … | Evidence that ties each row to the exact Run and compiled definition. |

The full column order and dtypes are documented in the client's
[`docs/RESULTS.md`](https://pypi.org/project/tradepose-client/), shipped inside the
`tradepose_client` package.

## Changing the strategy

Each file in `playbook/strategies/` is plain Python: a typed `StrategyParams` class and
a recipe. Edit the defaults (instrument, bar frequency, indicator periods) and check it
locally before running:

```bash
uv run tradepose strategy check rsi_reversion
```

To add a strategy from a template:

```bash
uv run tradepose strategy new my_strategy --template sma-crossover
```

## How this repository was created

A hand-written `pyproject.toml` that pins `tradepose-client==3.27.0` and
`tradepose-models==2.28.0`, then:

```bash
uv lock
uv run tradepose init .
uv run tradepose strategy new rsi_reversion --template rsi-reversion
uv run tradepose strategy new sma_crossover --template sma-crossover
uv run tradepose strategy new multi_timeframe --template multi-timeframe
```

Versions are pinned in `pyproject.toml` and `uv.lock` so the examples keep working;
update both together when moving to a newer client release.

## License

MIT, see [LICENSE](LICENSE).
