import sqlite3
from config import DB_FILE

def connect(path=DB_FILE):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript("""
    CREATE TABLE IF NOT EXISTS signals(id INTEGER PRIMARY KEY AUTOINCREMENT,
      symbol TEXT, market TEXT, strategy TEXT, tf TEXT, side TEXT, entry REAL, sl REAL,
      tp1 REAL, tp2 REAL, bar_end INT, created INT, checked INT, closed INT,
      status TEXT DEFAULT 'ACTIVE', tp1_hit INT DEFAULT 0, gross REAL, net REAL,
      UNIQUE(symbol, tf, strategy, side, bar_end));
    CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);""")
    for column in ("msg_id INT", "confluence INT DEFAULT 1", "tp3 REAL", "score INT"):
        try:
            db.execute(f"ALTER TABLE signals ADD COLUMN {column}")
        except sqlite3.OperationalError:
            pass  # ustun allaqachon bor
    return db
