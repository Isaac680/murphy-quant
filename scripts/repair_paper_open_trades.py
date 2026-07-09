import sqlite3
from datetime import datetime

con = sqlite3.connect("data/bot.db")
cur = con.cursor()

cur.execute("""
UPDATE trades
SET status='CLOSED',
    exit_reason='MANUAL_REPAIR_PAPER_GHOST',
    closed_at=?,
    current_price=COALESCE(current_price, entry_price),
    pnl=COALESCE(pnl, 0),
    pnl_percent=COALESCE(pnl_percent, 0)
WHERE status='OPEN'
  AND mode='PAPER'
""", (datetime.now().isoformat(),))

con.commit()

print(f"Filas PAPER corregidas: {cur.rowcount}")

con.close()