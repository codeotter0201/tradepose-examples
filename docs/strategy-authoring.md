# Strategy authoring

A TradePose strategy is a typed Python module. It has two parts:

- a **Params** class (`tp.StrategyParams`) that declares the market data, the indicators
  and the opportunity thresholds, with defaults and validation;
- a **recipe** function decorated with `@tp.strategy(...)` that turns those Params into
  entries and exits on completed bars.

Parameters stay separate from assembly, so one recipe can produce a baseline, a parameter
sweep or a set of exit Policies without changing the code. The three files in
[`playbook/strategies/`](../playbook/strategies/) are complete, working examples generated
from the client's built-in templates (`rsi-reversion`, `sma-crossover`,
`multi-timeframe`).

## Params

```python
from pydantic import Field
from tradepose_client import authoring as tp


class RsiReversionParams(tp.StrategyParams):
    class Primary(tp.Source):
        instrument: str = Field(default="PEPPERSTONE:NAS100")
        freq: tp.Freq = Field(default=tp.Freq.MIN_15)
        purpose: tp.DataPurpose = tp.DataPurpose.BACKTEST
        rsi: tp.RSIIndicator = tp.RSIIndicator(period=14, shift=1)
        true_range: tp.ATRIndicator = tp.ATRIndicator(period=1, shift=1)
        volatility_unit: tp.SMAIndicator = tp.SMAIndicator(
            period=14, column=tp.input("true_range"), shift=0
        )

    class Opportunity(tp.Opportunity):
        direction: tp.TradeDirection = Field(default=tp.TradeDirection.LONG)
        lower_level: float = Field(default=30.0, ge=0.0, le=100.0)

    primary: Primary = Field(default_factory=Primary)
    opportunity: Opportunity = Field(default_factory=Opportunity)
```

- A `tp.Source` subclass is a **data role**: one instrument at one bar frequency, plus the
  indicators computed on it. `tp.input("true_range")` feeds one indicator into another.
- `shift=1` reads the previous completed bar, so a signal never uses a bar that has not
  closed yet.
- A `tp.Opportunity` subclass holds the thresholds and direction of the trade idea.
- Instrument keys such as `PEPPERSTONE:NAS100` come from the workspace instrument catalog
  (see [Workspace, CLI and configuration](workspace.md#instruments)).

## Recipe and the Base opportunity

```python
@tp.strategy(RsiReversionParams)
def rsi_reversion(builder: tp.DefinitionBuilder, params: RsiReversionParams) -> None:
    rsi = builder.col(params.primary.rsi)
    entry = rsi < params.opportunity.lower_level
    exit = rsi >= 50.0
    builder.data.set_volatility_scale(builder.col(params.primary.volatility_unit))
    builder.base(
        direction=params.opportunity.direction,
        entry=entry,
        exit=exit,
        regime=tp.Regime.RANGE,
        edge=tp.Edge.REVERSION,
    )
```

- `builder.col(...)` reads a declared indicator as a Polars expression. Entries and exits
  are ordinary Polars boolean expressions.
- `builder.base(...)` declares the **Base opportunity**: the market event the strategy
  trades, with its direction, entry and exit.
- `builder.data.set_volatility_scale(...)` sets the distance unit that Policies use for
  stop-loss and take-profit multiples.
- `regime` and `edge` are optional hypothesis labels. They never change execution or any
  identity; they let you filter Experiments and results later. `tp.Regime` members combine
  with `&` and `|`, and `tp.Regime.custom("dimension:state")` adds your own states.
- `builder.source(params.primary).close` (also `open`, `high`, `low`, `volume`, `ts`)
  reads raw price fields. `builder.add_col(name, expression)` registers a repeated
  calculation once and returns a short reference to reuse.

## Sweeps

Every Params class can define `sweep(...)`, which returns a list of complete, independent
Params. The template's sweep varies the RSI period and threshold:

```python
seed = RsiReversionParams()
cases = seed.sweep(rsi_periods=(7, 14), lower_levels=(20.0, 30.0))  # 4 Params
```

Pass a list of Params to an Experiment to backtest every case in one Run.

## Exit Policies

A `Policy` is an exit and entry rule applied on top of the Base opportunity: stop-loss,
take-profit, trailing stop, breakeven, timeout or a delayed entry. Distances are
multiples of the volatility scale. Policies are local values; nothing is registered
remotely.

```python
from tradepose_client import ExperimentCase, Policy

policies = Policy.sweep(direction="long", stop_losses=(1.0, 1.5), take_profits=(2.0, 3.0))
single = research.experiments.backtest(
    source=rsi_reversion, params=seed, policies=policies, period=period
)

paired = [ExperimentCase(params=p, policies=policies) for p in cases]
multi = research.experiments.backtest(source=rsi_reversion, cases=paired, period=period)
```

Omitting `policies` runs the Base opportunity alone (baseline only). The baseline is
always kept in the compiled definition, so results can be compared with and without each
Policy. Position sizing is not part of a Policy.

## Checking a strategy locally

```bash
uv run tradepose strategy show rsi_reversion    # the public parameter interface
uv run tradepose strategy check rsi_reversion   # completed-bar causality, dependencies, build
```

`strategy check` and Experiment preview use the same compiler as remote execution, so an
authoring error appears on your machine before anything is submitted. Structural checks
cannot prove that a strategy is profitable or free of every look-ahead mistake; see
[Known limitations](limitations.md).

## Letting an agent write it

`uv run tradepose init . --agents claude,codex` installs agent skills, including
`tradepose-strategy-authoring`, which documents this model in more depth (platform
datasets, multi-timeframe sources, shifted data columns and expression size limits).
