"""Reopen a saved TradePose Run and write its trades to a Parquet file.

Usage:
    uv run python scripts/download_trades.py              # list saved backtest Runs
    uv run python scripts/download_trades.py RUN_ID [--output PATH]

Run from the repository root, in the checkout where scripts/run_backtest.py
saved the Run. No new work is submitted.
"""

import argparse
from pathlib import Path

import polars as pl
from tradepose_client import ResearchWorkspace
from tradepose_client.experiment import ExperimentKind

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
    parser.add_argument("run_id", nargs="?", help="Run ID printed by run_backtest.py")
    parser.add_argument(
        "--output", type=Path, default=None, help="Defaults to output/<RUN_ID>.parquet"
    )
    args = parser.parse_args()

    with ResearchWorkspace.open(".") as research:
        if args.run_id is None:
            records = research.runs.list(kind=ExperimentKind.BACKTEST)
            if not records:
                print("No saved backtest Runs yet. Run scripts/run_backtest.py first.")
            for record in records:
                print(
                    f"{record.run_id}  {record.status.value}  {record.created_at:%Y-%m-%d %H:%M} UTC"
                )
            return

        run = research.runs.open(args.run_id, kind=ExperimentKind.BACKTEST)
        trades = run.result().trades()
        print(trades.select(SUMMARY_COLUMNS))

        output = args.output or Path("output") / f"{args.run_id}.parquet"
        output.parent.mkdir(parents=True, exist_ok=True)
        trades.write_parquet(output)
        print(f"Wrote {trades.height} trades to {output}")


if __name__ == "__main__":
    main()
