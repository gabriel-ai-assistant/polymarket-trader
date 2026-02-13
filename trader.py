"""Trade executor — places orders and tracks P&L."""

import logging
import math
import sqlite3
from datetime import date, datetime
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from config import cfg

log = logging.getLogger(__name__)

DB_PATH = Path(__file__).parent / "trades.db"


def get_db() -> sqlite3.Connection:
    """Get SQLite connection, creating tables if needed."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE IF NOT EXISTS trades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            market_id TEXT NOT NULL,
            question TEXT,
            side TEXT NOT NULL,
            amount REAL NOT NULL,
            price REAL NOT NULL,
            order_id TEXT,
            status TEXT DEFAULT 'pending',
            pnl REAL DEFAULT 0
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS positions (
            market_id TEXT PRIMARY KEY,
            question TEXT,
            side TEXT NOT NULL,
            size REAL NOT NULL,
            avg_price REAL NOT NULL,
            current_price REAL DEFAULT 0,
            unrealized_pnl REAL DEFAULT 0,
            updated_at TEXT
        )
    """)
    conn.commit()
    return conn


def kelly_size(edge: float, odds: float, bankroll: float) -> float:
    """Kelly criterion position sizing.

    edge: estimated edge (e.g., 0.05 for 5%)
    odds: decimal odds (price to pay, e.g., 0.45)
    bankroll: total bankroll
    """
    if edge <= 0 or odds <= 0 or odds >= 1:
        return 0
    # For binary markets: f* = (p * b - q) / b
    # where p = true prob, q = 1-p, b = net odds
    p = odds + edge  # estimated true probability
    q = 1 - p
    b = (1 - odds) / odds  # net odds (payout ratio)
    if b <= 0:
        return 0
    fraction = (p * b - q) / b
    # Half-Kelly for safety
    fraction = max(0, fraction * 0.5)
    size = bankroll * fraction
    return round(min(size, cfg.max_bet_size), 2)


def daily_pnl(conn: sqlite3.Connection) -> float:
    """Get today's realized P&L."""
    today = date.today().isoformat()
    row = conn.execute(
        "SELECT COALESCE(SUM(pnl), 0) as total FROM trades WHERE timestamp LIKE ?",
        (f"{today}%",),
    ).fetchone()
    return row["total"]


def check_safety(conn: sqlite3.Connection, amount: float) -> tuple[bool, str]:
    """Check safety limits before placing a trade."""
    if amount > cfg.max_bet_size:
        return False, f"Amount ${amount} exceeds max bet size ${cfg.max_bet_size}"

    loss = daily_pnl(conn)
    if loss < -cfg.max_daily_loss:
        return False, f"Daily loss ${loss:.2f} exceeds limit ${cfg.max_daily_loss}"

    return True, "OK"


@dataclass
class TradeResult:
    success: bool
    order_id: str
    message: str
    amount: float
    price: float


def place_order(
    market_id: str,
    side: str,
    amount: float,
    price: Optional[float] = None,
    question: str = "",
) -> TradeResult:
    """Place a limit order on Polymarket.

    In production, this connects to the CLOB API via py-clob-client.
    Currently returns a simulated result for safety.
    """
    conn = get_db()

    # Safety checks
    ok, msg = check_safety(conn, amount)
    if not ok:
        return TradeResult(False, "", msg, amount, price or 0)

    if not cfg.validate():
        # Dry run mode — record but don't execute
        log.warning("API keys not configured — dry run mode")
        order_id = f"DRY-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"

        conn.execute(
            """INSERT INTO trades (timestamp, market_id, question, side, amount, price, order_id, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (datetime.utcnow().isoformat(), market_id, question,
             side, amount, price or 0.5, order_id, "dry_run"),
        )
        conn.commit()
        conn.close()
        return TradeResult(True, order_id, "Dry run — no API keys", amount, price or 0.5)

    # --- Production: uncomment when ready ---
    # from py_clob_client.client import ClobClient
    # client = ClobClient(
    #     host=cfg.clob_api,
    #     key=cfg.api_key,
    #     chain_id=137,
    #     signature_type=2,
    #     funder=cfg.wallet_address,
    # )
    # order = client.create_and_post_order(
    #     OrderArgs(
    #         token_id=market_id,
    #         price=price,
    #         size=amount / price,
    #         side=side.upper(),
    #     )
    # )
    # order_id = order.get("orderID", "unknown")

    order_id = "LIVE-placeholder"
    conn.execute(
        """INSERT INTO trades (timestamp, market_id, question, side, amount, price, order_id, status)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (datetime.utcnow().isoformat(), market_id, question,
         side, amount, price or 0.5, order_id, "submitted"),
    )
    conn.commit()
    conn.close()
    return TradeResult(True, order_id, "Order submitted", amount, price or 0.5)


def get_trades(limit: int = 50) -> list[dict]:
    """Get recent trades."""
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM trades ORDER BY timestamp DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_positions() -> list[dict]:
    """Get current positions."""
    conn = get_db()
    rows = conn.execute("SELECT * FROM positions ORDER BY updated_at DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_pnl_summary() -> dict:
    """Get P&L summary."""
    conn = get_db()
    today = date.today().isoformat()

    daily = conn.execute(
        "SELECT COALESCE(SUM(pnl), 0) FROM trades WHERE timestamp LIKE ?",
        (f"{today}%",),
    ).fetchone()[0]

    total = conn.execute("SELECT COALESCE(SUM(pnl), 0) FROM trades").fetchone()[0]

    trade_count = conn.execute("SELECT COUNT(*) FROM trades").fetchone()[0]
    conn.close()

    return {"daily_pnl": daily, "total_pnl": total, "trade_count": trade_count}
