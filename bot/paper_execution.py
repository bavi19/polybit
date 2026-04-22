from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from bot.db import Database
from bot.risk import size_position
from bot.strategy import Signal


@dataclass(frozen=True)
class ExecutionResult:
    action: str
    message: str
    trade: sqlite3.Row | None = None


def process_signal(
    db: Database,
    symbol: str,
    signal: Signal,
    reason: str,
    current_price: float,
) -> ExecutionResult:
    open_trade = db.get_open_trade(symbol)
    metrics = db.get_trade_metrics(symbol, current_price=current_price)
    equity = float(metrics["equity"])

    if signal == Signal.BUY:
        if open_trade is not None:
            return ExecutionResult("HOLD", "Buy signal ignored because a trade is already open.")

        quantity = size_position(current_price, equity)
        if quantity <= 0:
            return ExecutionResult("HOLD", "Position size evaluated to zero.")

        trade_id = db.open_trade(
            symbol=symbol,
            side="LONG",
            quantity=quantity,
            entry_price=current_price,
            reason=reason,
        )
        trade = db.get_last_trade(symbol)
        return ExecutionResult(
            "OPEN",
            f"Opened paper LONG #{trade_id} at ${current_price:,.2f} for {quantity:.6f} BTC.",
            trade=trade,
        )

    if signal == Signal.SELL:
        if open_trade is None:
            return ExecutionResult("HOLD", "Sell signal ignored because there is no open trade.")

        closed = db.close_trade(int(open_trade["id"]), exit_price=current_price, reason=reason)
        return ExecutionResult(
            "CLOSE",
            (
                f"Closed paper LONG #{closed['id']} at ${current_price:,.2f}. "
                f"PnL: ${float(closed['pnl']):,.2f} ({float(closed['pnl_pct']):.2f}%)."
            ),
            trade=closed,
        )

    return ExecutionResult("HOLD", "Strategy returned HOLD.")
