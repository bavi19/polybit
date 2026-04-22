from __future__ import annotations

from datetime import datetime, timezone

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

from bot.config import Config
from bot.db import Database


def _is_authorized(update: Update, config: Config) -> bool:
    if config.telegram_chat_id is None:
        return True
    if update.effective_chat is None:
        return False
    return update.effective_chat.id == config.telegram_chat_id


async def _reject_if_unauthorized(update: Update, config: Config) -> bool:
    if _is_authorized(update, config):
        return False

    if update.effective_message is not None:
        await update.effective_message.reply_text("This bot is locked to the configured Telegram chat id.")
    return True


def _latest_price_text(db: Database, symbol: str) -> str:
    tick = db.get_latest_market_tick(symbol)
    if tick is None:
        return "No market data yet"
    return f"${float(tick['price']):,.2f} ({tick['source']})"


def _format_last_trade(trade) -> str:
    if trade is None:
        return "No trades recorded yet."

    if trade["status"] == "OPEN":
        return (
            f"Trade #{trade['id']} is OPEN\n"
            f"Entry: ${float(trade['entry_price']):,.2f}\n"
            f"Qty: {float(trade['quantity']):.6f} BTC\n"
            f"Opened: {trade['entry_time']}\n"
            f"Reason: {trade['reason']}"
        )

    return (
        f"Trade #{trade['id']} closed\n"
        f"Entry: ${float(trade['entry_price']):,.2f}\n"
        f"Exit: ${float(trade['exit_price']):,.2f}\n"
        f"Qty: {float(trade['quantity']):.6f} BTC\n"
        f"PnL: ${float(trade['pnl']):,.2f} ({float(trade['pnl_pct']):.2f}%)\n"
        f"Closed: {trade['exit_time']}\n"
        f"Reason: {trade['reason']}"
    )


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    config: Config = context.application.bot_data["config"]
    if await _reject_if_unauthorized(update, config):
        return

    await update.effective_message.reply_text(
        (
            "polyBit is running locally in paper-trading mode only.\n"
            "Use /help to see commands. No real trading or exchange execution is enabled."
        )
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    config: Config = context.application.bot_data["config"]
    if await _reject_if_unauthorized(update, config):
        return

    await update.effective_message.reply_text(
        (
            "Commands:\n"
            "/start - confirm the bot is online\n"
            "/help - show this help message\n"
            "/status - current bot, market, and open-trade status\n"
            "/pnl - total realized and unrealized PnL\n"
            "/today - today's closed-trade summary\n"
            "/lasttrade - details of the latest trade\n"
            "/mute - stop scheduled trade alerts\n"
            "/unmute - resume scheduled trade alerts"
        )
    )


async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    config: Config = context.application.bot_data["config"]
    db: Database = context.application.bot_data["db"]
    if await _reject_if_unauthorized(update, config):
        return

    latest_tick = db.get_latest_market_tick(config.symbol)
    current_price = float(latest_tick["price"]) if latest_tick else None
    metrics = db.get_trade_metrics(config.symbol, current_price=current_price)
    open_trade = db.get_open_trade(config.symbol)

    lines = [
        "polyBit status",
        f"Symbol: {config.symbol}",
        f"Alerts muted: {'yes' if db.is_muted() else 'no'}",
        f"Latest price: {_latest_price_text(db, config.symbol)}",
        f"Check interval: {config.check_interval_minutes} minutes",
        f"Realized PnL: ${metrics['realized_pnl']:,.2f}",
        f"Unrealized PnL: ${metrics['unrealized_pnl']:,.2f}",
        f"Trade count: {int(metrics['trade_count'])}",
        f"Win rate: {metrics['win_rate']:.2f}%",
    ]
    if open_trade is not None:
        lines.append(
            f"Open trade: LONG {float(open_trade['quantity']):.6f} BTC from ${float(open_trade['entry_price']):,.2f}"
        )
    else:
        lines.append("Open trade: none")

    await update.effective_message.reply_text("\n".join(lines))


async def pnl_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    config: Config = context.application.bot_data["config"]
    db: Database = context.application.bot_data["db"]
    if await _reject_if_unauthorized(update, config):
        return

    latest_tick = db.get_latest_market_tick(config.symbol)
    current_price = float(latest_tick["price"]) if latest_tick else None
    metrics = db.get_trade_metrics(config.symbol, current_price=current_price)
    await update.effective_message.reply_text(
        (
            f"Starting balance: ${metrics['starting_balance']:,.2f}\n"
            f"Realized PnL: ${metrics['realized_pnl']:,.2f}\n"
            f"Unrealized PnL: ${metrics['unrealized_pnl']:,.2f}\n"
            f"Total PnL: ${metrics['total_pnl']:,.2f}\n"
            f"Equity: ${metrics['equity']:,.2f}"
        )
    )


async def today_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    config: Config = context.application.bot_data["config"]
    db: Database = context.application.bot_data["db"]
    if await _reject_if_unauthorized(update, config):
        return

    today = datetime.now(timezone.utc).date().isoformat()
    metrics = db.get_today_metrics(config.symbol, today)
    await update.effective_message.reply_text(
        (
            f"Today's closed trades: {metrics['trade_count']}\n"
            f"Today's PnL: ${metrics['pnl']:,.2f}\n"
            f"Wins: {metrics['wins']}\n"
            f"Losses: {metrics['losses']}\n"
            f"Win rate: {metrics['win_rate']:.2f}%"
        )
    )


async def last_trade_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    config: Config = context.application.bot_data["config"]
    db: Database = context.application.bot_data["db"]
    if await _reject_if_unauthorized(update, config):
        return

    await update.effective_message.reply_text(_format_last_trade(db.get_last_trade(config.symbol)))


async def mute_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    config: Config = context.application.bot_data["config"]
    db: Database = context.application.bot_data["db"]
    if await _reject_if_unauthorized(update, config):
        return

    db.set_muted(True)
    await update.effective_message.reply_text("Scheduled paper-trade alerts are now muted.")


async def unmute_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    config: Config = context.application.bot_data["config"]
    db: Database = context.application.bot_data["db"]
    if await _reject_if_unauthorized(update, config):
        return

    db.set_muted(False)
    await update.effective_message.reply_text("Scheduled paper-trade alerts are now enabled.")


def register_handlers(application: Application) -> None:
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("status", status_command))
    application.add_handler(CommandHandler("pnl", pnl_command))
    application.add_handler(CommandHandler("today", today_command))
    application.add_handler(CommandHandler("lasttrade", last_trade_command))
    application.add_handler(CommandHandler("mute", mute_command))
    application.add_handler(CommandHandler("unmute", unmute_command))
