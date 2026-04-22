from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class Database:
    def __init__(self, path: Path, starting_balance: float = 10_000.0) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.starting_balance = starting_balance

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        try:
            yield connection
            connection.commit()
        finally:
            connection.close()

    def initialize(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS trades (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    side TEXT NOT NULL,
                    status TEXT NOT NULL,
                    quantity REAL NOT NULL,
                    entry_price REAL NOT NULL,
                    exit_price REAL,
                    entry_time TEXT NOT NULL,
                    exit_time TEXT,
                    pnl REAL DEFAULT 0,
                    pnl_pct REAL DEFAULT 0,
                    reason TEXT
                );

                CREATE TABLE IF NOT EXISTS market_ticks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    price REAL NOT NULL,
                    source TEXT NOT NULL,
                    recorded_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                """
            )
            conn.execute(
                """
                INSERT OR IGNORE INTO settings(key, value)
                VALUES('muted', '0')
                """
            )

    def get_setting(
        self,
        key: str,
        default: str | None = None,
        conn: sqlite3.Connection | None = None,
    ) -> str | None:
        owns_connection = conn is None
        if owns_connection:
            with self.connect() as owned:
                return self.get_setting(key, default=default, conn=owned)

        row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default

    def set_setting(self, key: str, value: str, conn: sqlite3.Connection | None = None) -> None:
        owns_connection = conn is None
        if owns_connection:
            with self.connect() as owned:
                self.set_setting(key, value, conn=owned)
            return

        conn.execute(
            """
            INSERT INTO settings(key, value)
            VALUES(?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
            """,
            (key, value),
        )

    def is_muted(self) -> bool:
        return self.get_setting("muted", "0") == "1"

    def set_muted(self, muted: bool) -> None:
        self.set_setting("muted", "1" if muted else "0")

    def record_market_tick(self, symbol: str, price: float, source: str, recorded_at: str | None = None) -> None:
        timestamp = recorded_at or utc_now_iso()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO market_ticks(symbol, price, source, recorded_at)
                VALUES(?, ?, ?, ?)
                """,
                (symbol, price, source, timestamp),
            )

    def get_latest_market_tick(self, symbol: str) -> sqlite3.Row | None:
        with self.connect() as conn:
            return conn.execute(
                """
                SELECT symbol, price, source, recorded_at
                FROM market_ticks
                WHERE symbol = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (symbol,),
            ).fetchone()

    def get_recent_prices(self, symbol: str, limit: int = 30) -> list[float]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT price
                FROM market_ticks
                WHERE symbol = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (symbol, limit),
            ).fetchall()
        return [float(row["price"]) for row in reversed(rows)]

    def get_open_trade(self, symbol: str) -> sqlite3.Row | None:
        with self.connect() as conn:
            return conn.execute(
                """
                SELECT *
                FROM trades
                WHERE symbol = ? AND status = 'OPEN'
                ORDER BY id DESC
                LIMIT 1
                """,
                (symbol,),
            ).fetchone()

    def open_trade(
        self,
        symbol: str,
        side: str,
        quantity: float,
        entry_price: float,
        reason: str,
        entry_time: str | None = None,
    ) -> int:
        timestamp = entry_time or utc_now_iso()
        with self.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO trades(symbol, side, status, quantity, entry_price, entry_time, reason)
                VALUES(?, ?, 'OPEN', ?, ?, ?, ?)
                """,
                (symbol, side, quantity, entry_price, timestamp, reason),
            )
            return int(cursor.lastrowid)

    def close_trade(
        self,
        trade_id: int,
        exit_price: float,
        reason: str,
        exit_time: str | None = None,
    ) -> sqlite3.Row:
        timestamp = exit_time or utc_now_iso()
        with self.connect() as conn:
            trade = conn.execute("SELECT * FROM trades WHERE id = ?", (trade_id,)).fetchone()
            if trade is None:
                raise ValueError(f"Trade {trade_id} not found.")

            pnl = (exit_price - float(trade["entry_price"])) * float(trade["quantity"])
            pnl_pct = ((exit_price - float(trade["entry_price"])) / float(trade["entry_price"])) * 100

            conn.execute(
                """
                UPDATE trades
                SET status = 'CLOSED',
                    exit_price = ?,
                    exit_time = ?,
                    pnl = ?,
                    pnl_pct = ?,
                    reason = ?
                WHERE id = ?
                """,
                (exit_price, timestamp, pnl, pnl_pct, reason, trade_id),
            )
            return conn.execute("SELECT * FROM trades WHERE id = ?", (trade_id,)).fetchone()

    def get_last_trade(self, symbol: str) -> sqlite3.Row | None:
        with self.connect() as conn:
            return conn.execute(
                """
                SELECT *
                FROM trades
                WHERE symbol = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (symbol,),
            ).fetchone()

    def get_trade_metrics(self, symbol: str, current_price: float | None = None) -> dict[str, float]:
        with self.connect() as conn:
            summary = conn.execute(
                """
                SELECT
                    COUNT(*) AS closed_count,
                    COALESCE(SUM(pnl), 0) AS realized_pnl,
                    COALESCE(SUM(CASE WHEN pnl > 0 THEN 1 ELSE 0 END), 0) AS wins
                FROM trades
                WHERE symbol = ? AND status = 'CLOSED'
                """,
                (symbol,),
            ).fetchone()
            open_trade = conn.execute(
                """
                SELECT *
                FROM trades
                WHERE symbol = ? AND status = 'OPEN'
                ORDER BY id DESC
                LIMIT 1
                """,
                (symbol,),
            ).fetchone()

        closed_count = int(summary["closed_count"])
        realized_pnl = float(summary["realized_pnl"])
        wins = int(summary["wins"])
        win_rate = (wins / closed_count * 100) if closed_count else 0.0
        unrealized_pnl = 0.0
        if open_trade is not None and current_price is not None:
            unrealized_pnl = (current_price - float(open_trade["entry_price"])) * float(open_trade["quantity"])

        return {
            "starting_balance": self.starting_balance,
            "realized_pnl": realized_pnl,
            "unrealized_pnl": unrealized_pnl,
            "total_pnl": realized_pnl + unrealized_pnl,
            "closed_trades": closed_count,
            "trade_count": closed_count + (1 if open_trade is not None else 0),
            "win_rate": win_rate,
            "equity": self.starting_balance + realized_pnl + unrealized_pnl,
        }

    def get_today_metrics(self, symbol: str, day_prefix: str) -> dict[str, float]:
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT
                    COUNT(*) AS trade_count,
                    COALESCE(SUM(pnl), 0) AS pnl,
                    COALESCE(SUM(CASE WHEN pnl > 0 THEN 1 ELSE 0 END), 0) AS wins,
                    COALESCE(SUM(CASE WHEN pnl <= 0 THEN 1 ELSE 0 END), 0) AS losses
                FROM trades
                WHERE symbol = ?
                  AND status = 'CLOSED'
                  AND substr(exit_time, 1, 10) = ?
                """,
                (symbol, day_prefix),
            ).fetchone()

        trade_count = int(row["trade_count"])
        wins = int(row["wins"])
        losses = int(row["losses"])
        return {
            "trade_count": trade_count,
            "pnl": float(row["pnl"]),
            "wins": wins,
            "losses": losses,
            "win_rate": (wins / trade_count * 100) if trade_count else 0.0,
        }
