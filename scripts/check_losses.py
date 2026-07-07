import sqlite3

con = sqlite3.connect("data/bot.db")
cur = con.cursor()

rows = cur.execute("""
SELECT 
    symbol,
    pnl,
    exit_reason,
    closed_at
FROM trades
WHERE pnl < 0
ORDER BY closed_at DESC
LIMIT 5
""").fetchall()

if rows:
    print("Últimas pérdidas:")
    for row in rows:
        print(row)
else:
    print("No hay pérdidas registradas.")

con.close()
