# Python research API

`ResearchWorkspace` is the single Python entry point for building, previewing, running
and reading backtests. It works the same in scripts and in Jupyter notebooks (including
inside an existing notebook event loop). [`scripts/run_backtest.py`](../scripts/run_backtest.py)
is a complete working example.

## The shape of a session

```python
from tradepose_client import Period, ResearchWorkspace
from playbook.strategies.rsi_reversion import RsiReversionParams, rsi_reversion

with ResearchWorkspace.open(".") as research:
    experiment = research.experiments.backtest(
        source=rsi_reversion,
        params=RsiReversionParams(),
        period=Period.from_year(2024),
    )
    preview = experiment.preview()          # local compile, nothing is sent
    run = experiment.run(preview=preview)   # submits remote work
    run.wait(timeout=1_800)
    run.save()                              # keep this Run after the session ends
    trades = run.result().trades()          # Polars DataFrame
```

`ResearchWorkspace.open(path, *, api_key=None, server_url=None)` reads credentials from
`TRADEPOSE_API_KEY` and `TRADEPOSE_SERVER_URL` (or a `.env` file) when they are not
passed. Use it as a context manager.

## Experiments

An Experiment fixes what to test: a strategy recipe, typed Params and one or more
`Period`s.

| Call | What it does |
| --- | --- |
| `research.experiments.backtest(source=..., params=..., period=...)` | One recipe; `params` may be one Params or a list of Params |
| `backtest(..., policies=[...])` | Add exit Policies to the Base opportunity |
| `backtest(source=..., cases=[ExperimentCase(...), ...], period=...)` | Pair each Params with its own Policies |
| `backtest(members=[ExperimentMember(...), ...], period=...)` | Several strategies in one Experiment |
| `experiment.save(name)` / `research.experiments.get(name)` | Save the settings under a name and reopen them later |

Creating an Experiment captures the strategy source, the instrument catalog and the
Params at that moment. Editing the strategy file afterwards does not change an existing
Experiment, including after `save()` and `get()`. `Period.from_year(2024)` covers one
calendar year in UTC.

## Preview and run

- `experiment.preview()` compiles the complete request locally. It reports cases,
  Workloads and the `request_hash`. It never contacts TradePose.
- `experiment.run(preview=...)` submits the request and returns a `RunHandle` as soon as
  TradePose has **accepted** it. Acceptance is not completion.
- `experiment.prepare(save=True)` creates the Run locally without submitting it.

Running the same Experiment again creates a new Run, even when the request is identical.

## Waiting, saving and reopening

| Call | What it does |
| --- | --- |
| `run.wait(timeout=...)` | Wait for remote completion and the downloads; a timeout only stops waiting |
| `run.result()` | The complete, verified Result; see [Results and trades columns](results.md) |
| `run.save()` | Keep this Run in local state under the same Run ID |
| `experiment.run(save=True)` | Save the Run before the first remote call |
| `research.runs.list(kind=..., status=..., limit=20)` | List saved Runs, newest first |
| `research.runs.open(run_id, kind=ExperimentKind.BACKTEST)` | Reopen one saved Run without submitting anything |
| `run.resume()` | Retry a captured submission with the same bytes and key; never creates a new Run |

Runs live in memory by default. Only saved Runs survive the end of the Python process or
notebook kernel. Saving keeps the same Run ID and can happen before, during or after
execution.

Closing a handle or workspace, pressing Ctrl-C, or a wait timeout stops local observation.
It does **not** cancel remote work that was already accepted. Reopen a saved Run and call
`wait()` again to continue.

Network failures are retried within bounded budgets. A submission whose outcome is
unknown is retried only with the exact original request and idempotency key, so it can
never create duplicate remote work.

## Reading results

```python
from tradepose_client import ExperimentKind

with ResearchWorkspace.open(".") as research:
    latest = research.runs.list(kind=ExperimentKind.BACKTEST, limit=1)[0]
    result = research.runs.open(latest.run_id, kind=ExperimentKind.BACKTEST).result()
    trades = result.trades()     # one row per trade per case
    cases = result.cases()       # one row per case, also when it has zero trades
```

`run.evidence()` and `result.evidence()` describe exactly what was run: periods, members,
Params, source revisions and requests. `preview.compare(run)` reports named differences
between a new Preview and an earlier Run. In a notebook, `display(preview)`,
`display(run)` and `display(result)` show this metadata without downloading anything.

## Errors

| Error | Meaning |
| --- | --- |
| `RunSubmissionError` | Submission failed or its outcome is unknown; carries `run_id`, and `resume()` can retry |
| `RunAuthenticationError` | TradePose refused the API key; renew it and call `resume()` |
| `RunWaitTimeoutError` | The local wait ended; remote work continues |
| `RunFailedError` | The remote execution failed or was rejected |
| `RunResultUnavailableError` | No Result is available; `.kind` says why (see [results](results.md#when-there-is-no-result)) |
| `RunMemoryLimitError` | A download exceeded `memory_limit_bytes` (512 MiB by default); save the Run and wait again |

A failure never turns into an empty DataFrame.
