from __future__ import annotations

import random
from datetime import datetime, timezone

import requests
from telegram.ext import ContextTypes

from bot.config import Config
from bot.db import Database
from bot.paper_execution import process_signal
from bot.risk import should_exit_position
from bot.strategy import Signal, generate_signal


COINGECKO_URL = "https://api.coingecko.com/api/v3/simple/price?ids=bitcoin&vs_currencies=usd"


class TradingScheduler:
    def __init__(self, db: Database, config: Config) -> None:
        self.db = db
        self.config = config

    def get_btc_price(self) -> tuple[float, str]:
        try:
            response = requests.get(COINGECKO_URL, timeout=10)
            response.raise_for_status()
            payload = response.json()
            price = float(payload["bitcoin"]["usd"])
            return price, "coingecko"
        except Exception:
            latest_tick = self.db.get_latest_market_tick(self.config.symbol)
            last_price = float(latest_tick["price"]) if latest_tick else 65_000.0

            seed = int(datetime.now(timezone.utc).strftime("%Y%m%d%H%M"))
            generator = random.Random(seed)
            drift = generator.uniform(-0.006, 0.006)
            price = max(last_price * (1 + drift), 100.0)
            return round(price, 2), "mock"

    async def run_cycle(self, context: ContextTypes.DEFAULT_TYPE) -> None:
        current_price, source = self.get_btc_price()
        self.db.record_market_tick(self.config.symbol, current_price, source)

        open_trade = self.db.get_open_trade(self.config.symbol)
        if open_trade is not None:
            should_exit, exit_reason = should_exit_position(open_trade, current_price)
            if should_exit:
                result = process_signal(
                    db=self.db,
                    symbol=self.config.symbol,
                    signal=Signal.SELL,
                    reason=exit_reason,
                    current_price=current_price,
                )
                await self._maybe_alert(context, result.message)
                return

        prices = self.db.get_recent_prices(self.config.symbol, limit=30)
        signal = generate_signal(prices, has_open_position=open_trade is not None)
        result = process_signal(
            db=self.db,
            symbol=self.config.symbol,
            signal=signal.signal,
            reason=signal.reason,
            current_price=current_price,
        )

        if result.action in {"OPEN", "CLOSE"}:
            trade_reason = signal.reason
            if result.trade is not None and result.trade["reason"]:
                trade_reason = str(result.trade["reason"])

            alert = (
                f"polyBit {result.action}\n"
                f"Symbol: {self.config.symbol}\n"
                f"Price: ${current_price:,.2f}\n"
                f"Source: {source}\n"
                f"Reason: {trade_reason}\n"
                f"{result.message}"
            )
            await self._maybe_alert(context, alert)

    async def _maybe_alert(self, context: ContextTypes.DEFAULT_TYPE, message: str) -> None:
        if self.db.is_muted():
            return
        if self.config.telegram_chat_id is None:
            return
        await context.bot.send_message(chat_id=self.config.telegram_chat_id, text=message)


def schedule_jobs(application, scheduler: TradingScheduler, interval_minutes: int) -> None:
    if application.job_queue is None:
        raise RuntimeError("Job queue is unavailable. Install python-telegram-bot[job-queue].")

    application.job_queue.run_repeating(
        scheduler.run_cycle,
        interval=interval_minutes * 60,
        first=1,
        name="paper-trading-loop",
    )
