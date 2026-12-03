"""Plot cumulative pnl from a trades Parquet file.

Usage:
    uv run python scripts/plot_equity.py                         # sample/trades.parquet
    uv run python scripts/plot_equity.py output/trades.parquet --output output/equity.png

Uses only the trades table: pnl is per unit in price points, summed in exit order.
"""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import polars as pl


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "trades", type=Path, nargs="?", default=Path("sample/trades.parquet")
    )
    parser.add_argument("--output", type=Path, default=Path("output/equity.png"))
    args = parser.parse_args()

    trades = pl.read_parquet(args.trades)
    closed = (
        trades.filter(pl.col("exit_time").is_not_null())
        .sort("exit_time")
        .with_columns(pl.col("pnl").cum_sum().alias("cumulative_pnl"))
    )
    wins = closed.filter(pl.col("pnl") > 0).height
    title = (
        f"{closed['recipe_name'][0]} · {closed.height} closed trades · "
        f"win rate {wins / closed.height:.0%} · total {closed['pnl'].sum():+,.1f} pts"
    )

    fig, ax = plt.subplots(figsize=(9, 3.6), dpi=160)
    ax.plot(
        closed["exit_time"], closed["cumulative_pnl"], color="#2563eb", linewidth=1.6
    )
    ax.fill_between(
        closed["exit_time"], closed["cumulative_pnl"], 0, color="#2563eb", alpha=0.08
    )
    ax.axhline(0, color="#9ca3af", linewidth=0.8)
    ax.set_title(title, fontsize=10, loc="left")
    ax.set_ylabel("Cumulative pnl (points)")
    ax.grid(axis="y", color="#e5e7eb", linewidth=0.6)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.tight_layout()

    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output)
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
