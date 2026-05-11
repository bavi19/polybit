# polyBit

Local-only Telegram paper trading bot for simulated BTC trades.

## What It Does

- Runs on your laptop with `python -m bot.main`
- Polls Telegram locally using your bot token
- Checks BTC every 5 minutes by default
- Executes simulated paper trades only
- Sends Telegram trade alerts
- Tracks PnL, win rate, and trade count
- Stores trades, settings, and market ticks in SQLite
- Supports `/mute` and `/unmute`
- Uses a public BTC price feed when available and falls back to a mock BTC price generator when needed

## Project Structure

```text
bot/
  main.py
  telegram_bot.py
  strategy.py
  risk.py
  paper_execution.py
  db.py
  config.py
  scheduler.py
```

## Commands

- `/start`
- `/help`
- `/status`
- `/pnl`
- `/today`
- `/lasttrade`
- `/mute`
- `/unmute`

## Local Setup

1. Create and activate a virtual environment, then install dependencies:

```bash
pip install -r requirements.txt
```

3. Copy `.env.example` to `.env` and fill in your local values:

```env
TELEGRAM_BOT_TOKEN=your_bot_token
TELEGRAM_CHAT_ID=your_chat_id
DATABASE_PATH=data/polybit.db
CHECK_INTERVAL_MINUTES=5
```

4. Run the bot locally:

```bash
python -m bot.main
```

If you want a one-command startup on Windows that always uses the project virtualenv, use:

```powershell
.\run_bot.ps1
```

The script will create `.venv` if needed, install missing requirements, and then launch the bot.

## Notes

- This project is for paper trading only.
- No real trading or exchange execution is implemented.
- No cloud deployment is included.
- No real API keys are stored in code.
- SQLite data is written under `data/` by default and ignored by git.
