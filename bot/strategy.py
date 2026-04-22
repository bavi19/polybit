from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Sequence


class Signal(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


@dataclass(frozen=True)
class SignalDecision:
    signal: Signal
    reason: str


def moving_average(values: Sequence[float]) -> float:
    return sum(values) / len(values)


def generate_signal(recent_prices: Sequence[float], has_open_position: bool) -> SignalDecision:
    if len(recent_prices) < 10:
        return SignalDecision(Signal.HOLD, "Waiting for enough price history")

    short_window = recent_prices[-5:]
    long_window = recent_prices[-10:]
    short_ma = moving_average(short_window)
    long_ma = moving_average(long_window)
    momentum = recent_prices[-1] - recent_prices[-4]

    bullish = short_ma > long_ma * 1.001 and momentum > 0
    bearish = short_ma < long_ma * 0.999 and momentum < 0

    if not has_open_position and bullish:
        return SignalDecision(Signal.BUY, "5-period MA crossed above 10-period MA with positive momentum")
    if has_open_position and bearish:
        return SignalDecision(Signal.SELL, "5-period MA crossed below 10-period MA with negative momentum")

    return SignalDecision(Signal.HOLD, "No edge detected")
