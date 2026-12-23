import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
 id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL UNIQUE COLLATE NOCASE,
 password_hash TEXT NOT NULL, created_at TEXT NOT NULL,
 review_date TEXT, budget INTEGER CHECK(budget >= 0), target INTEGER NOT NULL DEFAULT 30 CHECK(target BETWEEN 1 AND 100)
);
CREATE TABLE IF NOT EXISTS sessions (
 token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 csrf TEXT NOT NULL, expires INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS sessions_expiry ON sessions(expires);
CREATE TABLE IF NOT EXISTS auth_attempts (
 bucket TEXT PRIMARY KEY, count INTEGER NOT NULL, start INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS accounts (
 id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 name TEXT NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('card','loan')),
 balance INTEGER NOT NULL CHECK(balance >= 0),
 credit_limit INTEGER CHECK(credit_limit > 0),
 due INTEGER NOT NULL CHECK(due >= 0), due_date TEXT,
 as_of TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 1,
 CHECK((kind='card' AND credit_limit IS NOT NULL AND due <= balance) OR
       (kind='loan' AND credit_limit IS NULL)),
 CHECK(due=0 OR due_date IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS accounts_owner ON accounts(user_id);
CREATE TABLE IF NOT EXISTS payments (
 id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 account_id INTEGER REFERENCES accounts(id) ON DELETE SET NULL, account_name TEXT NOT NULL,
 paid_on TEXT NOT NULL, amount INTEGER NOT NULL CHECK(amount > 0),
 request_key TEXT NOT NULL, request_hash TEXT NOT NULL,
 UNIQUE(user_id, request_key)
);
CREATE INDEX IF NOT EXISTS payments_owner ON payments(user_id, paid_on);
CREATE TABLE IF NOT EXISTS scores (
 id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 bureau TEXT NOT NULL CHECK(bureau IN ('CIBIL','Experian','Equifax','CRIF High Mark')),
 observed_on TEXT NOT NULL, score INTEGER NOT NULL CHECK(score BETWEEN 300 AND 900),
 UNIQUE(user_id,bureau,observed_on)
);
CREATE INDEX IF NOT EXISTS scores_owner ON scores(user_id, observed_on);
"""

def path():
    return Path(os.getenv("GULLAK_DB", "data/gullak.sqlite3")).resolve()

@contextmanager
def connect():
    db = sqlite3.connect(path(), timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    try:
        yield db
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally:
        db.close()

def init():
    path().parent.mkdir(parents=True, exist_ok=True)
    with connect() as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript(SCHEMA)
    if os.name == "posix":
        path().chmod(0o600)

def rows(db, sql, params=()):
    return [dict(r) for r in db.execute(sql, params)]
