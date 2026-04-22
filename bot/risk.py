from __future__ import annotations

import sqlite3


STOP_LOSS_PCT = 0.01
TAKE_PROFIT_PCT = 0.02
MAX_POSITION_NOTIONAL_PCT = 0.20
RISK_PER_TRADE_PCT = 0.01


def size_position(current_price: float, equity: float) -> float:
    if current_price <= 0 or equity <= 0:
        return 0.0

    risk_budget = equity * RISK_PER_TRADE_PCT
    stop_distance = current_price * STOP_LOSS_PCT
    if stop_distance <= 0:
        return 0.0

    quantity_by_risk = risk_budget / stop_distance
    quantity_by_notional = (equity * MAX_POSITION_NOTIONAL_PCT) / current_price
    quantity = min(quantity_by_risk, quantity_by_notional)
    return round(max(quantity, 0.0), 6)


def should_exit_position(open_trade: sqlite3.Row, current_price: float) -> tuple[bool, str]:
    entry_price = float(open_trade["entry_price"])
    stop_price = entry_price * (1 - STOP_LOSS_PCT)
    take_profit_price = entry_price * (1 + TAKE_PROFIT_PCT)

    if current_price <= stop_price:
        return True, "Stop loss hit"
    if current_price >= take_profit_price:
        return True, "Take profit hit"
    return False, ""
