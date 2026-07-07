import sqlite3

con = sqlite3.connect("data/bot.db")
cur = con.cursor()

print("=== TABLA trades ===")
for row in cur.execute("PRAGMA table_info(trades)"):
    print(row)

con.close()