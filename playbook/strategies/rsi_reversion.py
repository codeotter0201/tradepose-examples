"""Completed-bar RSI reversal recipe for rsi-reversion."""

from collections.abc import Sequence
from typing import Annotated, Self

from pydantic import Field
from tradepose_client import authoring as tp
from tradepose_models.indicators import ATRIndicator, RSIIndicator


class RsiReversionParams(tp.StrategyParams):
    """Typed RSI opportunity inputs and explicitly published search axes."""

    class Primary(tp.Source):
        """Primary completed-bar market used to evaluate RSI reversal opportunities."""

        instrument: str = Field(
            default="PEPPERSTONE:NAS100",
            description="Primary market used to evaluate RSI reversal opportunities.",
        )
        freq: tp.Freq = Field(
            default=tp.Freq.MIN_15,
            description="Completed-bar frequency used by the Base opportunity.",
        )
        purpose: tp.DataPurpose = tp.DataPurpose.BACKTEST
        rsi: tp.RSIIndicator = tp.RSIIndicator(period=14, shift=1)
        # Volatility unit: a simple mean of the True Range. ATRIndicator(period>1) is
        # Wilder's recursive average, which operational rounds cannot reproduce.
        true_range: tp.ATRIndicator = tp.ATRIndicator(period=1, shift=1)
        volatility_unit: tp.SMAIndicator = tp.SMAIndicator(
            period=14, column=tp.input("true_range"), shift=0
        )

    class Opportunity(tp.Opportunity):
        """Thresholds and direction defining one RSI exhaustion episode."""

        direction: tp.TradeDirection = Field(
            default=tp.TradeDirection.LONG,
            description="Trade direction activated by the RSI exhaustion episode.",
        )
        lower_level: float = Field(
            default=30.0,
            ge=0.0,
            le=100.0,
            description="RSI level defining an oversold opportunity.",
        )

    # The only backtest Data role; its field name is stable in Experiments and lineage.
    primary: Primary = Field(default_factory=Primary)
    # Base signal intent; separate from Data roles and Advanced Policy.
    opportunity: Opportunity = Field(default_factory=Opportunity)

    def sweep[P: RsiReversionParams](
        self: P,
        *,
        rsi_periods: Annotated[
            Sequence[int] | None,
            tp.SweepAxis(description="Tests RSI lookback sensitivity."),
        ] = None,
        lower_levels: Annotated[
            Sequence[float] | None,
            tp.SweepAxis(description="Tests oversold opportunity thresholds."),
        ] = None,
    ) -> list[P]:
        """回傳完整且互相隔離的 Params；省略軸保留目前 seed。

        None 表示省略；空集合與重複候選報錯，候選順序保留。
        """

        return self.grid(
            primary={
                "rsi": {
                    "period": (self.primary.rsi.period,)
                    if rsi_periods is None
                    else rsi_periods
                }
            },
            opportunity={
                "lower_level": (self.opportunity.lower_level,)
                if lower_levels is None
                else lower_levels
            },
        ).expand(self)

    def default_search(self) -> list[Self]:
        """明確選用策略的完整預設搜尋範圍。"""

        return self.sweep(
            rsi_periods=range(7, 22, 7),
            lower_levels=tp.frange(20.0, 30.0, 5.0, none=False),
        )


@tp.strategy(RsiReversionParams)
def rsi_reversion(builder: tp.DefinitionBuilder, params: RsiReversionParams) -> None:
    """Trade completed-bar RSI reversals with a True Range distance scale."""

    primary = params.primary
    opportunity = params.opportunity
    rsi = builder.col(primary.rsi)
    long_entry = rsi < opportunity.lower_level
    long_exit = rsi >= 50.0
    short_entry = rsi > (100.0 - opportunity.lower_level)
    short_exit = rsi <= 50.0
    entry, exit = (
        (long_entry, long_exit)
        if opportunity.direction == tp.TradeDirection.LONG
        else (short_entry, short_exit)
    )
    builder.data.set_volatility_scale(builder.col(primary.volatility_unit))
    builder.base(
        direction=opportunity.direction,
        entry=entry,
        exit=exit,
        # Hypothesis labels only: they never change execution or any identity.
        regime=tp.Regime.RANGE,
        edge=tp.Edge.REVERSION,
    )
