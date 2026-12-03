"""Direct-source Strategy Authoring recipe for sma-crossover."""

from collections.abc import Sequence
from typing import Annotated, Self
from zoneinfo import ZoneInfo

from pydantic import Field
from tradepose_client import authoring as tp
from tradepose_models.indicators import ATRIndicator, SMAIndicator


class SmaCrossoverParams(tp.StrategyParams):
    """Typed Base inputs with recipe-owned defaults and discoverable sweep axes."""

    class Primary(tp.Source):
        """Own the backtest timeline, indicators, and Data calculations."""

        instrument: str = Field(
            default="PEPPERSTONE:NAS100",
            description="Primary market used to evaluate moving-average crossovers.",
        )
        freq: tp.Freq = Field(
            default=tp.Freq.MIN_15,
            description="Completed-bar frequency used by the Base opportunity.",
        )
        purpose: tp.DataPurpose = tp.DataPurpose.BACKTEST
        evaluation_tz: ZoneInfo | None = Field(
            default=ZoneInfo("Europe/Athens"),
            description="Timezone used to evaluate session and calendar boundaries.",
        )

        fast_sma: tp.SMAIndicator = tp.SMAIndicator(period=20, shift=1)
        slow_sma: tp.SMAIndicator = tp.SMAIndicator(period=50, shift=1)
        # Volatility unit: a simple mean of the True Range. ATRIndicator(period>1) is
        # Wilder's recursive average, which operational rounds cannot reproduce.
        true_range: tp.ATRIndicator = tp.ATRIndicator(period=1, shift=1)
        volatility_unit: tp.SMAIndicator = tp.SMAIndicator(
            period=14, column=tp.input("true_range"), shift=0
        )

    class Opportunity(tp.Opportunity):
        """Describe the Base opportunity independently from Advanced policies."""

        direction: tp.TradeDirection = Field(
            default=tp.TradeDirection.LONG,
            description="Trade direction activated by the moving-average crossover.",
        )

    # The only backtest Data role; its field name is stable in Experiments and lineage.
    primary: Primary = Field(default_factory=Primary)
    # Base signal intent; separate from Data roles and Advanced Policy.
    opportunity: Opportunity = Field(default_factory=Opportunity)

    def sweep[P: SmaCrossoverParams](
        self: P,
        *,
        fast_periods: Annotated[
            Sequence[int] | None,
            tp.SweepAxis(description="Tests fast trend sensitivity."),
        ] = None,
        slow_periods: Annotated[
            Sequence[int] | None,
            tp.SweepAxis(description="Tests slow trend confirmation."),
        ] = None,
        volatility_periods: Annotated[
            Sequence[int] | None,
            tp.SweepAxis(description="Tests the volatility unit window."),
        ] = None,
    ) -> list[P]:
        """回傳完整且互相隔離的 Params；省略軸保留目前 seed。

        None 表示省略；空集合與重複候選報錯，候選順序保留。
        """

        return self.grid(
            primary={
                "fast_sma": {
                    "period": (self.primary.fast_sma.period,)
                    if fast_periods is None
                    else fast_periods
                },
                "slow_sma": {
                    "period": (self.primary.slow_sma.period,)
                    if slow_periods is None
                    else slow_periods
                },
                "volatility_unit": {
                    "period": (self.primary.volatility_unit.period,)
                    if volatility_periods is None
                    else volatility_periods
                },
            }
        ).expand(self)

    def default_search(self) -> list[Self]:
        """明確選用策略的完整預設搜尋範圍。"""

        return self.sweep(
            fast_periods=(10, 20),
            slow_periods=(50, 100),
            volatility_periods=(14,),
        )


@tp.strategy(SmaCrossoverParams)
def sma_crossover(builder: tp.DefinitionBuilder, params: SmaCrossoverParams) -> None:
    """Construct Base expressions from automatically registered Params."""

    primary = params.primary
    opportunity = params.opportunity

    # These declarations explicitly select one completed owning-source bar via shift=1.
    fast = builder.col(primary.fast_sma)
    slow = builder.col(primary.slow_sma)
    # Simple comparisons stay inline; add_col is useful for genuinely repeated subtrees.
    bullish = (fast > slow) & (fast.shift(1) <= slow.shift(1))
    bearish = (fast < slow) & (fast.shift(1) >= slow.shift(1))
    entry, exit = (
        (bullish, bearish)
        if opportunity.direction == tp.TradeDirection.LONG
        else (bearish, bullish)
    )

    # Volatility scale is Data-owned and is referenced by every Advanced distance policy.
    builder.data.set_volatility_scale(builder.col(primary.volatility_unit))
    builder.base(
        direction=opportunity.direction,
        entry=entry,
        exit=exit,
        # Hypothesis labels only: they never change execution or any identity.
        regime=tp.Regime.UPTREND | tp.Regime.DOWNTREND,
        edge=tp.Edge.CONTINUATION,
    )
