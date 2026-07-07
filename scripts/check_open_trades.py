import sqlite3

con = sqlite3.connect("data/bot.db")
cur = con.cursor()

rows = cur.execute("""
SELECT id,
       symbol,
       direction,
       mode,
       status,
       opened_at,
       pnl
FROM trades
WHERE status='OPEN'
""").fetchall()

if rows:
    print("Operaciones OPEN:")
    for row in rows:
        print(row)
else:
    print("No hay operaciones OPEN.")

con.close()