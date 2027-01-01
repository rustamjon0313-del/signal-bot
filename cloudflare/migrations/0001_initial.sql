CREATE TABLE IF NOT EXISTS users (
  chat_id TEXT PRIMARY KEY, username TEXT, first_name TEXT,
  joined INTEGER NOT NULL, active_until INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'pending'
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS user_strategies (
  chat_id TEXT NOT NULL, strategy TEXT NOT NULL, enabled INTEGER NOT NULL DEFAULT 1,
  PRIMARY KEY(chat_id,strategy)
);
CREATE TABLE IF NOT EXISTS signals (
  id INTEGER PRIMARY KEY AUTOINCREMENT, symbol TEXT NOT NULL, market TEXT NOT NULL,
  strategy TEXT NOT NULL, tf TEXT NOT NULL, side TEXT NOT NULL,
  entry REAL NOT NULL, sl REAL NOT NULL, tp1 REAL NOT NULL, tp2 REAL NOT NULL,
  tp3 REAL, score INTEGER, bar_end INTEGER NOT NULL, created INTEGER NOT NULL,
  checked INTEGER NOT NULL, closed INTEGER, status TEXT NOT NULL DEFAULT 'ACTIVE',
  tp1_hit INTEGER NOT NULL DEFAULT 0, gross REAL, net REAL, msg_id INTEGER,
  confluence INTEGER NOT NULL DEFAULT 1,
  UNIQUE(symbol,tf,strategy,side,bar_end)
);
CREATE TABLE IF NOT EXISTS signal_recipients (
  signal_id INTEGER NOT NULL, chat_id TEXT NOT NULL, msg_id INTEGER,
  PRIMARY KEY(signal_id,chat_id)
);
CREATE TABLE IF NOT EXISTS scan_schedule (tf TEXT PRIMARY KEY,last_run INTEGER);
CREATE TABLE IF NOT EXISTS scan_cursors (
  market TEXT NOT NULL,symbol TEXT NOT NULL,tf TEXT NOT NULL,last_bar_end INTEGER,
  PRIMARY KEY(market,symbol,tf)
);
CREATE TABLE IF NOT EXISTS payments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,chat_id TEXT NOT NULL,amount REAL,
  currency TEXT DEFAULT 'USD',note TEXT,created INTEGER NOT NULL,status TEXT DEFAULT 'pending'
);
INSERT OR IGNORE INTO settings(key,value) VALUES ('global_pause','0');
INSERT OR IGNORE INTO settings(key,value) VALUES ('schema_version','1');
