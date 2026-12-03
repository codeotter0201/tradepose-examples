# Results and trades columns

`run.result()` returns a Result only when every requested piece of remote work succeeded
and every artifact was downloaded with intact bytes. There is no partial success: a
failed or incomplete Run raises an error instead of returning a smaller table.

For a backtest the Result is a `BacktestRunResult`:

| Method | Returns |
| --- | --- |
| `trades()` | Polars DataFrame, one row per trade per case |
| `cases()` | One row per member, case, Policy and Period, including cases with zero trades |
| `policies()` | The exact Policies that were executed |
| `raw_frame()` | The physical frame before cases are expanded (advanced use) |
| `evidence()` | Typed description of what was run |

The committed [`sample/trades.parquet`](../sample/trades.parquet) is a real `trades()`
output you can open without an API key.

## Units

Prices are in the instrument's price units. `pnl`, `mae` and `mfe` are in price points
per unit: no position size, fees or currency conversion are applied. A percentage return
can be derived as `pnl / entry_price`.

## Column groups

`trades()` orders its columns by group, in this order:

| Group | Columns |
| --- | --- |
| Case | `case_name`, `member_id`, `recipe_name`, `occurrence_index`, `regime`, `edge` |
| Policy | `policy_label`, `policy_kind`, `effective_direction`, `entry_kind`, `entry_distance_multiple`, `stop_loss_multiple`, `take_profit_multiple`, `trailing_stop_multiple`, `breakeven_threshold`, `breakeven_distance`, `timeout_bars` |
| Period | `period_index`, `period_start_at`, `period_end_at`, `execution_start_at`, `execution_end_at` |
| Trade facts | `entry_time`, `exit_time`, `base_entry_time`, `direction`, `status`, `entry_price`, `exit_price`, `base_entry_price`, `holding_seconds`, `holding_bars`, `entry_reason`, `exit_reason`, `is_adv_triggered` |
| Performance | `pnl`, `mae`, `mfe`, `g_mfe`, `mae_lv1`, `mhl` |
| Physical detail | Remaining columns of the artifact: indices, hypothetical prices, strategy codes, volatility and optional facts |
| Evidence | `resolved_params`, `case_id`, `selection_id`, `definition_ref`, `source_revision_hash`, `policy_ref`, `workload_ref`, `run_id`, `request_ref`, `physical_row_index` |

## Columns you will use first

| Column | Meaning |
| --- | --- |
| `entry_time`, `exit_time` | Entry and exit timestamps, `Datetime("ms", "UTC")`. `exit_time` is null for a trade still open when the period ends |
| `direction` | `1` long, `-1` short (`Int16`) |
| `status` | `True` for a trade still open when the period ends, `False` once closed (`Boolean`) |
| `entry_price`, `exit_price` | Fill prices (`Float64`) |
| `pnl` | Profit or loss per unit in price points |
| `mae`, `mfe` | Maximum adverse and favorable excursion while the trade was open, in price points |
| `holding_bars`, `holding_seconds` | Time in the trade |
| `entry_reason`, `exit_reason` | Integer codes for why the trade opened and closed |
| `policy_label` | Readable name of the exit Policy that produced the row |
| `resolved_params` | The complete Params of the case, as JSON |

`trades().schema` shows every dtype. A Result with zero trades keeps exactly the same
columns and dtypes.

## Cases and grouping

When several cases share the same physical computation, `trades()` repeats each trade once
per case: two cases sharing 100 physical trades give 200 rows in `trades()` and 100 rows
in `raw_frame()`. Group by `member_id`, `case_id`, `policy_ref` and `period_index` when
you aggregate; do not deduplicate equal trades across cases. The rows of the baseline
(no Policy) have a null `selection_id`.

```python
import polars as pl

summary = trades.group_by("case_name", "policy_label").agg(
    pl.len().alias("trades"),
    pl.col("pnl").sum().alias("pnl_points"),
    (pl.col("pnl") > 0).mean().alias("win_rate"),
)
```

## When there is no Result

`RunResultUnavailableError.kind` says why:

| Kind | Meaning |
| --- | --- |
| `INCOMPLETE` | Remote work or downloads are still running |
| `FAILED` | At least one requested piece of work failed or was rejected |
| `UNAVAILABLE` | A completed artifact is not retained locally and could not be confirmed remotely |
| `EXPIRED` | The remote retention window has passed |
| `CORRUPT` | A stored record or artifact failed its integrity check |
| `INCOMPATIBLE` | Wrong Result kind, or an unsupported schema |

Remote results are kept for a limited retention window after a Run finishes. Download
them within that window; once downloaded, a saved Run can be reopened offline.

## What verification means

Verification checks that the bytes you hold are the ones TradePose produced, that they
belong to this Run, and that their schema is supported. It is not proof that a strategy
is correct or profitable.
