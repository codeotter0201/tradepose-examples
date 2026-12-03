"""Same-instrument multi-timeframe recipe for multi-timeframe.

Only supported downsampling is implied: ``higher_timeframe`` inherits the instrument
from ``primary``. A different instrument must be a direct ``tp.Source`` with an
explicit frequency; non-primary automatic resampling/alignment is not supported.
"""

from collections.abc import Sequence
from typing import Annotated, Self
from zoneinfo import ZoneInfo

from pydantic import Field
from tradepose_client import authoring as tp
from tradepose_models.indicators import ATRIndicator, SMAIndicator


class MultiTimeframeParams(tp.StrategyParams):
    """Typed same-instrument Data roles and one Base opportunity."""

    class Primary(tp.Source):
        """Own the primary decision timeline and its direct declarations."""

        instrument: str = Field(
            default="PEPPERSTONE:NAS100",
            description="Primary backtest market.",
        )
        freq: tp.Freq = Field(
            default=tp.Freq.MIN_15,
            description="Completed-bar Base frequency.",
        )
        purpose: tp.DataPurpose = tp.DataPurpose.BACKTEST
        evaluation_tz: ZoneInfo | None = ZoneInfo("Europe/Athens")
        fast_sma: tp.SMAIndicator = tp.SMAIndicator(period=20, shift=1)
        # Volatility unit: a simple mean of the True Range. ATRIndicator(period>1) is
        # Wilder's recursive average, which operational rounds cannot reproduce.
        true_range: tp.ATRIndicator = tp.ATRIndicator(period=1, shift=1)
        volatility_unit: tp.SMAIndicator = tp.SMAIndicator(
            period=14, column=tp.input("true_range"), shift=0
        )

    class HigherTimeframe(tp.ResampledSource):
        """Own the lower-resolution feature view derived from primary."""

        source: str = Field(default="primary", description="提供重採樣資料的來源角色。")
        freq: tp.Freq = Field(
            default=tp.Freq.HOUR_1,
            description="Supported lower-resolution view derived from primary.",
        )
        slow_sma: tp.SMAIndicator = tp.SMAIndicator(period=100, shift=1)
        previous_close: tp.DataColumn = tp.DataColumn(column="close", shift=1)
        previous_ts: tp.DataColumn = tp.DataColumn(column="ts", shift=1)

    class Opportunity(tp.Opportunity):
        """Own Base direction and opportunity values."""

        direction: tp.TradeDirection = Field(
            default=tp.TradeDirection.LONG,
            description="Base trade direction.",
        )

    # The only backtest Data role; this stable name is used by Experiment lineage.
    primary: Primary = Field(default_factory=Primary)
    # A feature-only lower-resolution view derived from `primary`.
    higher_timeframe: HigherTimeframe = Field(default_factory=HigherTimeframe)
    # Base signal parameters; separate from Data and Advanced Policy.
    opportunity: Opportunity = Field(default_factory=Opportunity)

    def sweep[P: MultiTimeframeParams](
        self: P,
        *,
        higher_frequencies: Annotated[
            Sequence[tp.Freq] | None,
            tp.SweepAxis(description="Tests the same-instrument context horizon."),
        ] = None,
        slow_periods: Annotated[
            Sequence[int] | None,
            tp.SweepAxis(description="Tests resampled trend sensitivity."),
        ] = None,
    ) -> list[P]:
        """回傳完整且互相隔離的 Params；省略軸保留目前 seed。

        None 表示省略；空集合與重複候選報錯，候選順序保留。
        """

        return self.grid(
            higher_timeframe={
                "freq": (self.higher_timeframe.freq,)
                if higher_frequencies is None
                else higher_frequencies,
                "slow_sma": {
                    "period": (self.higher_timeframe.slow_sma.period,)
                    if slow_periods is None
                    else slow_periods
                },
            }
        ).expand(self)

    def default_search(self) -> list[Self]:
        """明確選用策略的完整預設搜尋範圍。"""

        return self.sweep(
            higher_frequencies=(tp.Freq.HOUR_1, tp.Freq.HOUR_4),
            slow_periods=range(50, 151, 50),
        )


@tp.strategy(MultiTimeframeParams)
def multi_timeframe(
    builder: tp.DefinitionBuilder,
    params: MultiTimeframeParams,
) -> None:
    """Trade primary momentum only when the derived trend agrees."""

    fast = builder.col(params.primary.fast_sma)
    slow = builder.col(params.higher_timeframe.slow_sma)
    current_open = builder.source(params.primary).open
    previous_close = builder.col(params.higher_timeframe.previous_close)
    previous_ts = builder.col(params.higher_timeframe.previous_ts)
    visible = previous_ts < builder.source(params.primary).ts
    bullish = (fast > slow) & (current_open > previous_close) & visible
    bearish = (fast < slow) & (current_open < previous_close) & visible
    entry, exit = (
        (bullish, bearish)
        if params.opportunity.direction == tp.TradeDirection.LONG
        else (bearish, bullish)
    )
    builder.data.set_volatility_scale(builder.col(params.primary.volatility_unit))
    builder.base(
        direction=params.opportunity.direction,
        entry=entry,
        exit=exit,
        # Hypothesis labels only: they never change execution or any identity.
        regime=tp.Regime.UPTREND | tp.Regime.DOWNTREND,
        edge=tp.Edge.CONTINUATION,
    )
