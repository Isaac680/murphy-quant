import sqlite3
from pathlib import Path
from datetime import datetime, date


class Database:

    def last_loss_for_symbol(self, symbol):
        conn = self.connect()
        cur = conn.cursor()

        row = cur.execute("""
            SELECT closed_at, pnl, exit_reason
            FROM trades
            WHERE symbol = ?
              AND status = 'CLOSED'
              AND pnl < 0
              AND closed_at IS NOT NULL
            ORDER BY closed_at DESC
            LIMIT 1
        """, (symbol,)).fetchone()

        conn.close()
        return row

    def __init__(self, db_file: str):
        self.db_file = db_file
        Path(db_file).parent.mkdir(exist_ok=True)
        self.init()

    def open_real_trade_by_symbol(self, symbol):
        conn = self.connect()
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()

        row = cur.execute(
            """
            SELECT *
            FROM trades
            WHERE symbol = ?
              AND mode = 'REAL'
              AND status = 'OPEN'
            ORDER BY id ASC
            LIMIT 1
            """,
            (symbol,),
        ).fetchone()

        conn.close()

        return dict(row) if row else None



    def connect(self):
        return sqlite3.connect(self.db_file)

    def init(self):
        conn = self.connect()
        cur = conn.cursor()

        cur.execute("""
            CREATE TABLE IF NOT EXISTS trades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                direction TEXT NOT NULL,
                mode TEXT NOT NULL,
                entry_price REAL NOT NULL,
                current_price REAL DEFAULT NULL,
                position_usdt REAL NOT NULL,
                margin_required REAL DEFAULT 0,
                quantity REAL DEFAULT 0,
                leverage INTEGER DEFAULT 1,
                stop_loss REAL NOT NULL,
                tp1 REAL NOT NULL,
                tp2 REAL NOT NULL,
                tp3 REAL NOT NULL,
                status TEXT DEFAULT 'OPEN',
                pnl REAL DEFAULT 0,
                pnl_percent REAL DEFAULT 0,
                max_profit REAL DEFAULT 0,
                max_drawdown REAL DEFAULT 0,
                exit_reason TEXT DEFAULT NULL,
                score INTEGER DEFAULT 0,
                rr_ratio REAL DEFAULT 0,
                fee REAL DEFAULT 0,
                atr REAL DEFAULT 0,
                duration_minutes REAL DEFAULT 0,
                opened_at TEXT NOT NULL,
                closed_at TEXT DEFAULT NULL,
                binance_order_id TEXT DEFAULT NULL,
                binance_sl_order_id TEXT DEFAULT NULL,
                binance_tp_order_id TEXT DEFAULT NULL,
                reconstructed INTEGER DEFAULT 0,
                break_even_done INTEGER DEFAULT 0
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS analysis_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                symbol TEXT NOT NULL,
                structure TEXT NOT NULL,
                direction TEXT NOT NULL,
                score INTEGER NOT NULL,
                ema_score INTEGER NOT NULL,
                rsi_score INTEGER NOT NULL,
                macd_score INTEGER NOT NULL,
                volume_score INTEGER NOT NULL,
                rsi_value REAL,
                atr REAL,
                rr_ratio REAL,
                result TEXT
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS risk_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                event TEXT NOT NULL,
                detail TEXT
            )
        """)

        for col, definition in [
            ("quantity", "REAL DEFAULT 0"),
            ("margin_required", "REAL DEFAULT 0"),
            ("binance_order_id", "TEXT DEFAULT NULL"),
            ("binance_sl_order_id", "TEXT DEFAULT NULL"),
            ("binance_tp_order_id", "TEXT DEFAULT NULL"),
            ("reconstructed", "INTEGER DEFAULT 0"),
            ("break_even_done", "INTEGER DEFAULT 0"),
        ]:
            self.ensure_column(cur, "trades", col, definition)

        conn.commit()
        conn.close()

    def ensure_column(self, cur, table, column, definition):
        cur.execute(f"PRAGMA table_info({table})")
        cols = [row[1] for row in cur.fetchall()]
        if column not in cols:
            cur.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")

    def save_trade(self, trade: dict) -> int:
        conn = self.connect()
        cur = conn.cursor()

        cur.execute("""
            INSERT INTO trades (
                symbol, direction, mode, entry_price, current_price,
                position_usdt, margin_required, quantity, leverage,
                stop_loss, tp1, tp2, tp3,
                score, rr_ratio, fee, atr,
                opened_at,
                binance_order_id, binance_sl_order_id, binance_tp_order_id,
                reconstructed, break_even_done
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            trade["symbol"], trade["direction"], trade["mode"],
            trade["entry_price"], trade.get("current_price", trade["entry_price"]),
            trade["position_usdt"], trade.get("margin_required", 0),
            trade.get("quantity", 0), trade.get("leverage", 1),
            trade["stop_loss"], trade["tp1"], trade["tp2"], trade["tp3"],
            trade.get("score", 0), trade.get("rr_ratio", 0),
            trade.get("fee", 0), trade.get("atr", 0),
            trade["opened_at"],
            trade.get("binance_order_id"),
            trade.get("binance_sl_order_id"),
            trade.get("binance_tp_order_id"),
            1 if trade.get("reconstructed") else 0,
            1 if trade.get("break_even_done") else 0,
        ))

        trade_id = cur.lastrowid
        conn.commit()
        conn.close()
        return trade_id

    def close_trade(self, trade: dict, exit_reason: str, current_price: float, pnl: float, pnl_percent: float):
        closed_at = datetime.now()
        opened_at = datetime.fromisoformat(trade["opened_at"])
        duration_minutes = round((closed_at - opened_at).total_seconds() / 60, 2)

        conn = self.connect()
        cur = conn.cursor()
        cur.execute("""
            UPDATE trades
            SET current_price=?, status='CLOSED', pnl=?, pnl_percent=?,
                max_profit=?, max_drawdown=?, exit_reason=?,
                duration_minutes=?, closed_at=?
            WHERE id=?
        """, (
            current_price, pnl, pnl_percent,
            trade.get("max_profit", 0), trade.get("max_drawdown", 0),
            exit_reason, duration_minutes, closed_at.isoformat(), trade["id"]
        ))
        conn.commit()
        conn.close()

    def update_orders(self, trade: dict):
        if "id" not in trade:
            return
        conn = self.connect()
        cur = conn.cursor()
        cur.execute("""
            UPDATE trades
            SET stop_loss=?, binance_sl_order_id=?, binance_tp_order_id=?, break_even_done=?
            WHERE id=?
        """, (
            trade.get("stop_loss"),
            trade.get("binance_sl_order_id"),
            trade.get("binance_tp_order_id"),
            1 if trade.get("break_even_done") else 0,
            trade["id"],
        ))
        conn.commit()
        conn.close()

    def save_analysis(self, row: dict):
        conn = self.connect()
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO analysis_log (
                timestamp, symbol, structure, direction, score,
                ema_score, rsi_score, macd_score, volume_score,
                rsi_value, atr, rr_ratio, result
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            datetime.now().isoformat(),
            row["symbol"], row["structure"], row["direction"], row["score"],
            row["ema_score"], row["rsi_score"], row["macd_score"], row["volume_score"],
            row.get("rsi_value"), row.get("atr"), row.get("rr_ratio"), row.get("result")
        ))
        conn.commit()
        conn.close()

    def log_risk(self, event: str, detail: str = ""):
        conn = self.connect()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO risk_log (timestamp, event, detail) VALUES (?, ?, ?)",
            (datetime.now().isoformat(), event, detail)
        )
        conn.commit()
        conn.close()

    def mark_old_testnet_closed(self) -> int:
        conn = self.connect()
        cur = conn.cursor()
        cur.execute("""
            UPDATE trades
            SET status='CLOSED',
                exit_reason='IGNORED_TESTNET_FOR_REAL',
                closed_at=COALESCE(closed_at, ?)
            WHERE status='OPEN' AND mode='TESTNET'
        """, (datetime.now().isoformat(),))
        count = cur.rowcount
        conn.commit()
        conn.close()
        return count

    def today_real_pnl(self) -> float:
        today = date.today().isoformat()
        conn = self.connect()
        cur = conn.cursor()
        cur.execute("""
            SELECT COALESCE(SUM(pnl), 0)
            FROM trades
            WHERE status='CLOSED' AND mode='REAL' AND DATE(closed_at)=?
        """, (today,))
        pnl = float(cur.fetchone()[0] or 0)
        conn.close()
        return pnl

    def last_trades(self, limit=10):
        conn = self.connect()
        cur = conn.cursor()
        cur.execute("""
            SELECT opened_at, symbol, direction, mode, status, pnl, pnl_percent, exit_reason
            FROM trades
            ORDER BY id DESC
            LIMIT ?
        """, (limit,))
        rows = cur.fetchall()
        conn.close()
        return rows

    def all_closed_trades(self):
        conn = self.connect()
        cur = conn.cursor()
        cur.execute("""
            SELECT symbol, direction, mode, pnl, pnl_percent, duration_minutes, score, exit_reason
            FROM trades
            WHERE status='CLOSED'
        """)
        rows = cur.fetchall()
        conn.close()
        return rows
