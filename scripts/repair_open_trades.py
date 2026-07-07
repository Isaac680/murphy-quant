import sqlite3
from datetime import datetime

con = sqlite3.connect("data/bot.db")
cur = con.cursor()

cur.execute("""
UPDATE trades
SET status='CLOSED',
    exit_reason='SYNC_REPAIR_NO_BINANCE_POSITION',
    closed_at=?,
    current_price=COALESCE(current_price, entry_price),
    pnl=COALESCE(pnl, 0),
    pnl_percent=COALESCE(pnl_percent, 0)
WHERE status='OPEN'
  AND mode='REAL'
""", (datetime.now().isoformat(),))

con.commit()

print(f"Filas corregidas: {cur.rowcount}")

con.close()