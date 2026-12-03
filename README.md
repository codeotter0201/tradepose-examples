# TradePose examples

Runnable examples for [`tradepose-client`](https://pypi.org/project/tradepose-client/):
write a strategy in Python, backtest it on TradePose, and get every trade back as a
Polars DataFrame / Parquet file. Four steps take you from sign-up to a trades table and
an equity curve.

```text
playbook/strategies/*.py ──► preview (local) ──► run (TradePose) ──► trades.parquet ──► chart
```

> **Alpha.** TradePose is in Alpha. APIs, result columns and service limits can change
> between releases. There is no paid plan today.

## 1. Create an account and an API key

Sign up at [app.tradepose.com](https://app.tradepose.com/sign-up) with GitHub, Google or
email.

<img src="https://raw.githubusercontent.com/codeotter0201/tradepose-examples/e6bac0262a9b0e3898f47a89b4e210aa7c9a13f6/docs/images/01-sign-up.png" alt="TradePose sign-up form with GitHub, Google and email options" width="420">

Open **API Keys** in the dashboard
([app.tradepose.com/dashboard/api-keys](https://app.tradepose.com/dashboard/api-keys)),
choose **Create New Key**, give it a name and copy the key. The key is shown once.

You only need the key for step 4; steps 2 and 3 run locally.

## 2. Install and check a strategy locally

Prerequisites: [uv](https://docs.astral.sh/uv/) (it installs Python 3.13 if needed) and Git.

```bash
git clone https://github.com/codeotter0201/tradepose-examples.git
cd tradepose-examples
uv sync --locked
uv run tradepose strategy check rsi_reversion
uv run python scripts/run_backtest.py --preview-only
```

![Terminal: uv sync, strategy check reports no warnings, and a local preview of one case and one workload](https://raw.githubusercontent.com/codeotter0201/tradepose-examples/e6bac0262a9b0e3898f47a89b4e210aa7c9a13f6/docs/images/03-local-preview.png)

`playbook/strategies/` holds three strategies generated from the SDK's built-in
templates: `rsi_reversion`, `sma_crossover` and `multi_timeframe`. Each is plain Python:
a typed `StrategyParams` class (instrument, bar frequency, indicator periods) and a
recipe that declares entries and exits on completed bars. Edit the defaults and run
`strategy check` again; the preview compiles the backtest request on your machine and
sends nothing. To start a new strategy from a template:

```bash
uv run tradepose strategy new my_strategy --template sma-crossover
```

## 3. Or let your coding agent write it

The client ships agent skills for Claude Code and Codex. Install them into the project,
then describe the strategy in plain language:

```bash
uv run tradepose init . --agents claude,codex
```

![Terminal: tradepose init installs the agent skills, then an agent writes a Donchian breakout strategy, checks it, runs a 2024 backtest and writes 284 trades](https://raw.githubusercontent.com/codeotter0201/tradepose-examples/e6bac0262a9b0e3898f47a89b4e210aa7c9a13f6/docs/images/04-agent.png)

In our test, Claude Code with only the PyPI packages installed wrote a new strategy
file, passed `strategy check`, previewed, ran the 2024 backtest and saved
`output/trades.parquet`, using the `tradepose-strategy-authoring`,
`tradepose-strategy-style`, `tradepose-task-workflow` and `backtest-research-workflow`
skills. The agent needs the API key in `.env` (step 4) to run the backtest.

The bundled `tradepose-strategy-selection` skill, and the scoring, sizing and notebook
parts of `backtest-research-workflow`, use the `tradepose-analyzer` package, which is
not published. Those steps do not work from the PyPI packages.

## 4. Run the backtest and get the trades

Put your key in `.env` (ignored by Git; never commit it):

```bash
cp .env.example .env
```

```dotenv
TRADEPOSE_API_KEY=your-key
TRADEPOSE_SERVER_URL=https://api.tradepose.com
```

Then run the backtest. A 2024 run of `rsi_reversion` takes a few seconds.

```bash
uv run python scripts/run_backtest.py
```

![Terminal: the backtest is submitted, completes, and prints 177 trades before writing output/trades.parquet](https://raw.githubusercontent.com/codeotter0201/tradepose-examples/e6bac0262a9b0e3898f47a89b4e210aa7c9a13f6/docs/images/05-backtest.png)

One row per trade. The first rows of the committed sample,
[`sample/trades.parquet`](sample/trades.parquet):

| entry_time (UTC) | exit_time (UTC) | direction | entry_price | exit_price | pnl | mae | mfe |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2024-01-02 03:00 | 2024-01-02 05:15 | 1 | 16820.6 | 16828.5 | 7.9 | 6.2 | 4.5 |
| 2024-01-02 11:00 | 2024-01-03 06:30 | 1 | 16785.7 | 16536.7 | -249.0 | 334.5 | 5.5 |
| 2024-01-03 09:15 | 2024-01-03 19:30 | 1 | 16491.1 | 16444.5 | -46.6 | 132.5 | 12.9 |
| 2024-01-04 13:15 | 2024-01-04 15:15 | 1 | 16336.9 | 16359.2 | 22.3 | 57.8 | 13.0 |
| 2024-01-05 06:30 | 2024-01-05 13:30 | 1 | 16261.3 | 16246.8 | -14.5 | 51.8 | 18.2 |

Plot the cumulative pnl from the trades alone:

```bash
uv run python scripts/plot_equity.py output/trades.parquet --output output/equity.png
```

![Cumulative pnl of the rsi_reversion template on PEPPERSTONE:NAS100 15-minute bars in 2024: 176 closed trades, 66% win rate, -1,137 points](https://raw.githubusercontent.com/codeotter0201/tradepose-examples/e6bac0262a9b0e3898f47a89b4e210aa7c9a13f6/docs/images/06-equity.png)

The templates run with their default parameters and are not tuned; the point is the
workflow, not the strategy.

### Columns you will use first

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

Every column group is described in [docs/results.md](docs/results.md); the full dtype
contract is in `docs/RESULTS.md`, shipped inside the `tradepose_client` package.

### Reopen a saved Run

`run_backtest.py` saves each Run in this checkout's local state
(`.tradepose/state.sqlite3`, not committed). List and reopen them without submitting
new work:

```bash
uv run python scripts/download_trades.py
```

```bash
uv run python scripts/download_trades.py <RUN_ID> --output output/my_run.parquet
```

`run_backtest.py` options: `--strategy sma_crossover`, `--year 2023`,
`--output path.parquet`, `--timeout 600`, `--preview-only`.

## Research built with TradePose

[TradePose Research](https://research.tradepose.com) publishes studies that run the
same Experiment, Run and trades workflow at scale. The reports below are drawn by
TradePose's own report tooling from those trades; installing `tradepose-client` gives
you the trades, not these report pages.

[Market benchmarks for 22 instruments](https://research.tradepose.com/en/posts/market-benchmarks/?view=report) asks what simply holding a market earns:
long and short day, week and month holds of 22 indexes, metals, commodities and
currencies, 264 parameter sets in all, as the benchmark a strategy has to beat.

[![Market benchmarks report: summary of 264 parameter sets and the total return of three selected sets from 2022 to 2026](https://raw.githubusercontent.com/codeotter0201/tradepose-examples/b55e9f4ff9baae37c342d3c97027b4d8cc00a92e/docs/images/09-research-benchmarks-summary.png)](https://research.tradepose.com/en/posts/market-benchmarks/?view=report)

[![Market benchmarks report: yearly return of each US100 hold, long and short, by day, week and month](https://raw.githubusercontent.com/codeotter0201/tradepose-examples/b55e9f4ff9baae37c342d3c97027b4d8cc00a92e/docs/images/10-research-benchmarks-yearly.png)](https://research.tradepose.com/en/posts/market-benchmarks/?view=report)

[Why price-only technical indicators are so hard to prove at short horizons](https://research.tradepose.com/en/posts/ohlcv-indicator-strategy-limits/)
tests moving averages, MACD, RSI, SuperTrend and other common indicators on stock
indexes and gold, with holds from minutes to days, and explains how large an edge each
study could rule out.

## What is in this repository

| Path | Purpose |
| --- | --- |
| `playbook/strategies/` | Three template strategies: `rsi_reversion`, `sma_crossover`, `multi_timeframe`. |
| `scripts/run_backtest.py` | Build an Experiment in code → preview → run → wait → save → write `trades.parquet`. |
| `scripts/download_trades.py` | List saved Runs, or reopen one by Run ID and write its trades again. |
| `scripts/plot_equity.py` | Cumulative pnl chart from a trades file. |
| `sample/trades.parquet` | Trades from a real 2024 run of `rsi_reversion`. |
| `docs/` | [Reference guides](docs/README.md): strategy authoring, the Python API, trades columns, CLI and configuration, limitations. |
| `docs/images/` | Screenshots used in this README and the `tradepose-client` PyPI page. |
| `.github/workflows/check.yml` | Key-free CI: `tradepose doctor`, `strategy check`, and a local preview of every strategy. |

Versions are pinned in `pyproject.toml` and `uv.lock`; update both together when moving
to a newer client release. The workspace was created with `uv run tradepose init .` and
`uv run tradepose strategy new <name> --template <template>`.

## License

MIT, see [LICENSE](LICENSE).
