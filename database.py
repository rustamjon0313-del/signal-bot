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
    CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
    CREATE TABLE IF NOT EXISTS scan_cursors(
      market TEXT, symbol TEXT, tf TEXT, last_bar_end INT,
      PRIMARY KEY(market, symbol, tf));
    CREATE TABLE IF NOT EXISTS scan_schedule(
      tf TEXT PRIMARY KEY, last_run INT);
    CREATE TABLE IF NOT EXISTS users(
      chat_id TEXT PRIMARY KEY, username TEXT, first_name TEXT, joined INT,
      active_until INT DEFAULT 0, status TEXT DEFAULT 'pending');
    CREATE TABLE IF NOT EXISTS user_strategies(
      chat_id TEXT, strategy TEXT, enabled INT DEFAULT 1,
      PRIMARY KEY(chat_id, strategy));
    CREATE TABLE IF NOT EXISTS user_markets(
      chat_id TEXT, market TEXT, enabled INT DEFAULT 1,
      PRIMARY KEY(chat_id, market));
    CREATE TABLE IF NOT EXISTS user_timeframes(
      chat_id TEXT, timeframe TEXT, enabled INT DEFAULT 1,
      PRIMARY KEY(chat_id, timeframe));
    CREATE TABLE IF NOT EXISTS user_setup(
      chat_id TEXT PRIMARY KEY, confirmed INT DEFAULT 0, updated INT DEFAULT 0);
    CREATE TABLE IF NOT EXISTS signal_recipients(
      signal_id INT, chat_id TEXT, msg_id INT,
      PRIMARY KEY(signal_id, chat_id));
    CREATE TABLE IF NOT EXISTS payments(
      id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id TEXT, amount REAL,
      currency TEXT DEFAULT 'USD', note TEXT, created INT, status TEXT DEFAULT 'pending');
    """)
    for column in ("msg_id INT", "confluence INT DEFAULT 1", "tp3 REAL", "score INT"):
        try:
            db.execute(f"ALTER TABLE signals ADD COLUMN {column}")
        except sqlite3.OperationalError:
            pass  # ustun allaqachon bor
    db.execute("INSERT OR IGNORE INTO settings(key,value) VALUES('stats_start',?)", (str(int(__import__("time").time())),))
    return db

def scan_due(db, tf, now):
    row = db.execute("SELECT last_run FROM scan_schedule WHERE tf=?", (tf,)).fetchone()
    if row:
        return now - row["last_run"] >= __import__("config").TIMEFRAMES[tf]
    step = max(1, __import__("config").TIMEFRAMES[tf] // 300)
    return (now // 300) % step == 0


def mark_scan(db, tf, now):
    db.execute("INSERT OR REPLACE INTO scan_schedule(tf,last_run) VALUES(?,?)", (tf, now))


def get_scan_cursor(db, market, symbol, tf):
    row = db.execute(
        "SELECT last_bar_end FROM scan_cursors WHERE market=? AND symbol=? AND tf=?",
        (market, symbol, tf)).fetchone()
    return row["last_bar_end"] if row else None


def set_scan_cursor(db, market, symbol, tf, bar_end):
    db.execute(
        "INSERT OR REPLACE INTO scan_cursors(market,symbol,tf,last_bar_end) VALUES(?,?,?,?)",
        (market, symbol, tf, bar_end))


def bars_to_scan(bars, last_bar_end, limit=48):
    if not bars:
        return []
    if last_bar_end is None:
        return [len(bars) - 1]
    indices = [i for i, bar in enumerate(bars) if bar.end > last_bar_end]
    return indices[:limit]
