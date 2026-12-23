import hashlib
import json
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from threading import RLock

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "twiggy_genie_v1"
db = sqlite3.connect(
    os.getenv("DB_PATH", str(ROOT / "twiggy.db")), check_same_thread=False
)
db.row_factory = sqlite3.Row
lock = RLock()


def now():
    return int(time.time() * 1000)


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def seed():
    with lock, db:
        db.executescript("""
  CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,email TEXT UNIQUE,salt TEXT,password BLOB,state TEXT);
  CREATE TABLE IF NOT EXISTS sessions(hash TEXT PRIMARY KEY,uid INTEGER,expires INTEGER);
  CREATE TABLE IF NOT EXISTS restaurants(id TEXT PRIMARY KEY,payload TEXT);
  CREATE TABLE IF NOT EXISTS dishes(id TEXT PRIMARY KEY,payload TEXT);
  """)
        for name in ("restaurants", "dishes"):
            rows = json.loads((DATA / f"{name}.json").read_text(encoding="utf8"))
            db.execute(f"DELETE FROM {name}")
            for row in rows:
                row.pop("description", None)
            db.executemany(
                f"INSERT INTO {name} VALUES (?,?)",
                [(r["id"], json.dumps(r)) for r in rows],
            )


def catalogue(name):
    if name not in ("restaurants", "dishes"):
        raise ValueError(name)
    return {
        r["id"]: json.loads(r["payload"])
        for r in db.execute(f"SELECT * FROM {name} ORDER BY id")
    }


def create(profile, email=None, salt=None, key=None):
    state = {"profile": profile, "cart": [], "orders": []}
    with lock, db:
        return db.execute(
            "INSERT INTO users(email,salt,password,state) VALUES(?,?,?,?)",
            (email, salt, key, json.dumps(state)),
        ).lastrowid


def session(uid):
    token = secrets.token_hex(32)
    with lock, db:
        db.execute(
            "INSERT INTO sessions VALUES (?,?,?)",
            (digest(token), uid, now() + 86400000),
        )
    return {"token": token}


def identify(header):
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token:
        return
    with lock:
        row = db.execute(
            "SELECT uid FROM sessions WHERE hash=? AND expires>?",
            (digest(token), now()),
        ).fetchone()
        if row:
            return row[0]


@contextmanager
def user(uid):
    with lock, db:
        db.execute("BEGIN IMMEDIATE")
        before = db.execute("SELECT state FROM users WHERE id=?", (uid,)).fetchone()[0]
        state = json.loads(before)
        yield state
        after = json.dumps(state)
        if before != after:
            db.execute("UPDATE users SET state=? WHERE id=?", (after, uid))
