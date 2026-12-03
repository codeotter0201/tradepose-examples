"""Submit one TradePose backtest and write its trades to a Parquet file.

Usage:
    uv run python scripts/run_backtest.py              # preview, run, download
    uv run python scripts/run_backtest.py --preview-only   # local compile only, no API key

Run from the repository root. Credentials are read from `.env`
(`TRADEPOSE_API_KEY`, `TRADEPOSE_SERVER_URL`).
"""

import argparse
from pathlib import Path

import polars as pl
from tradepose_client import Period, ResearchWorkspace
from tradepose_client.strategy_catalog import StrategyCatalog

SUMMARY_COLUMNS = [
    pl.col("entry_time").dt.strftime("%Y-%m-%d %H:%M"),
    pl.col("exit_time").dt.strftime("%Y-%m-%d %H:%M"),
    "direction",
    "entry_price",
    "exit_price",
    "pnl",
]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--strategy",
        default="rsi_reversion",
        help="Strategy Family in playbook/strategies/",
    )
    parser.add_argument(
        "--year", type=int, default=2024, help="Calendar year to backtest"
    )
    parser.add_argument("--output", type=Path, default=Path("output/trades.parquet"))
    parser.add_argument(
        "--timeout", type=float, default=600, help="Seconds to wait for the Run"
    )
    parser.add_argument(
        "--preview-only", action="store_true", help="Stop after the local preview"
    )
    args = parser.parse_args()

    # On a fresh clone, open() recreates the ignored local state in .tradepose/
    # and discovers the committed strategies in playbook/strategies/.
    with ResearchWorkspace.open(".") as research:
        recipe = StrategyCatalog(research.workspace).load_recipe(args.strategy).recipe
        params = recipe.params_type()  # the template's default parameters

        experiment = research.experiments.backtest(
            source=recipe,
            params=params,
            period=Period.from_year(args.year),
        )

        preview = experiment.preview()  # compiled locally, nothing is sent
        print(
            f"Preview OK: {args.strategy}, {args.year}, "
            f"{preview.cases} case(s), {preview.workloads} workload(s), "
            f"request {preview.request_hash[:12]}"
        )
        if args.preview_only:
            return

        run = experiment.run(preview=preview)
        print(f"Submitted Run {run.run_id}; waiting for the result...")
        run.wait(timeout=args.timeout)
        run.save()  # keep the Run so scripts/download_trades.py can reopen it

        trades = run.result().trades()
        print(trades.select(SUMMARY_COLUMNS))

        args.output.parent.mkdir(parents=True, exist_ok=True)
        trades.write_parquet(args.output)
        print(f"Wrote {trades.height} trades to {args.output}")
        print(f"Run ID: {run.run_id}")


if __name__ == "__main__":
    main()
