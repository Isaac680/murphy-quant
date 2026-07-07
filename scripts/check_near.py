import sqlite3

con = sqlite3.connect("data/bot.db")
cur = con.cursor()

rows = cur.execute("""
SELECT id, symbol, mode, status, entry_price, current_price, pnl, pnl_percent, exit_reason, opened_at, closed_at
FROM trades
WHERE symbol = 'NEARUSDT'
ORDER BY id DESC
LIMIT 10
""").fetchall()

for row in rows:
    print(row)

con.close()