from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DATABASE_PATH = ROOT_DIR / "data" / "polybit.db"


@dataclass(frozen=True)
class Config:
    telegram_bot_token: str
    telegram_chat_id: int | None
    database_path: Path
    check_interval_minutes: int
    starting_balance: float = 10_000.0
    symbol: str = "BTCUSD"


def load_config() -> Config:
    load_dotenv()

    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id_raw = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    database_path_raw = os.getenv("DATABASE_PATH", "").strip()
    check_interval_raw = os.getenv("CHECK_INTERVAL_MINUTES", "5").strip()

    database_path = Path(database_path_raw) if database_path_raw else DEFAULT_DATABASE_PATH
    if not database_path.is_absolute():
        database_path = ROOT_DIR / database_path
    database_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        interval = max(1, int(check_interval_raw))
    except ValueError as exc:
        raise ValueError("CHECK_INTERVAL_MINUTES must be an integer.") from exc

    chat_id = None
    if chat_id_raw:
        try:
            chat_id = int(chat_id_raw)
        except ValueError as exc:
            raise ValueError("TELEGRAM_CHAT_ID must be an integer chat id.") from exc

    return Config(
        telegram_bot_token=token,
        telegram_chat_id=chat_id,
        database_path=database_path,
        check_interval_minutes=interval,
    )
