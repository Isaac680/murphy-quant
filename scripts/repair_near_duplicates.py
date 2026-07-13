import sqlite3
from datetime import datetime

DB_PATH = "data/bot.db"
KEEP_REAL_ID = 15

con = sqlite3.connect(DB_PATH)
cur = con.cursor()
now = datetime.now().isoformat()

# Cerrar registros REAL duplicados, conservando el original.
cur.execute(
    """
    UPDATE trades
    SET status = 'CLOSED',
        exit_reason = 'DUPLICATE_REAL_RECONSTRUCTION',
        closed_at = ?,
        pnl = 0,
        pnl_percent = 0
    WHERE symbol = 'NEARUSDT'
      AND mode = 'REAL'
      AND status = 'OPEN'
      AND id <> ?
    """,
    (now, KEEP_REAL_ID),
)

real_fixed = cur.rowcount

# Cerrar la copia PAPER del mismo símbolo.
cur.execute(
    """
    UPDATE trades
    SET status = 'CLOSED',
        exit_reason = 'DUPLICATE_PAPER_WHILE_REAL_OPEN',
        closed_at = ?,
        pnl = 0,
        pnl_percent = 0
    WHERE symbol = 'NEARUSDT'
      AND mode = 'PAPER'
      AND status = 'OPEN'
    """,
    (now,),
)

paper_fixed = cur.rowcount

con.commit()
con.close()

print(f"REAL duplicados cerrados: {real_fixed}")
print(f"PAPER duplicados cerrados: {paper_fixed}")
print(f"Se conserva OPEN el trade REAL ID {KEEP_REAL_ID}.")