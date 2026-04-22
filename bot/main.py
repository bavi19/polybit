from __future__ import annotations

import logging

from telegram.ext import Application

from bot.config import load_config
from bot.db import Database
from bot.scheduler import TradingScheduler, schedule_jobs
from bot.telegram_bot import register_handlers


logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)


def main() -> None:
    config = load_config()
    if not config.telegram_bot_token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is required. Set it in your local .env file.")

    db = Database(config.database_path, starting_balance=config.starting_balance)
    db.initialize()

    application = Application.builder().token(config.telegram_bot_token).build()
    application.bot_data["config"] = config
    application.bot_data["db"] = db

    register_handlers(application)
    schedule_jobs(application, TradingScheduler(db, config), config.check_interval_minutes)

    application.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
