import sqlite3

con = sqlite3.connect("data/bot.db")
con.row_factory = sqlite3.Row
cur = con.cursor()

row = cur.execute("SELECT * FROM trades WHERE id=10").fetchone()

if row:
    print(dict(row))
else:
    print("No existe trade id=10")

con.close()