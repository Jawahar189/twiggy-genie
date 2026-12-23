"""Durable user state across Vercel instances. The catalogue is bundled separately."""

import json
from contextlib import contextmanager

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from .database import DATABASE_URL

pool = ConnectionPool(
    DATABASE_URL,
    min_size=0,
    max_size=4,
    timeout=12,
    max_idle=30,
    kwargs={"row_factory": dict_row, "prepare_threshold": None, "connect_timeout": 8},
    check=ConnectionPool.check_connection,
)


def initialize():
    with pool.connection() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(182745932)")
        conn.execute("""CREATE TABLE IF NOT EXISTS twiggy_users(
           id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
           email text UNIQUE, salt text, password bytea, state text NOT NULL
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS twiggy_sessions(
           hash text PRIMARY KEY, uid bigint REFERENCES twiggy_users(id) ON DELETE CASCADE,
           expires bigint NOT NULL
        )""")


def create_user(email, salt, key, state):
    with pool.connection() as conn:
        row = conn.execute(
            """INSERT INTO twiggy_users(email,salt,password,state)
        VALUES (%s,%s,%s,%s) ON CONFLICT (email) DO NOTHING RETURNING id""",
            (email, salt, key, state),
        ).fetchone()
        if not row:
            raise FileExistsError("Email already registered")
        return row["id"]


def find_user(email):
    with pool.connection() as conn:
        return conn.execute(
            "SELECT id,salt,password FROM twiggy_users WHERE email=%s", (email,)
        ).fetchone()


def save_session(digest, uid, expires):
    with pool.connection() as conn:
        conn.execute(
            "INSERT INTO twiggy_sessions(hash,uid,expires) VALUES (%s,%s,%s)",
            (digest, uid, expires),
        )


def find_session(digest, now):
    with pool.connection() as conn:
        row = conn.execute(
            "SELECT uid FROM twiggy_sessions WHERE hash=%s AND expires>%s",
            (digest, now),
        ).fetchone()
        return row["uid"] if row else None


@contextmanager
def locked_user(uid):
    with pool.connection() as conn:
        before = conn.execute(
            "SELECT state FROM twiggy_users WHERE id=%s FOR UPDATE", (uid,)
        ).fetchone()["state"]
        state = json.loads(before)
        yield state
        after = json.dumps(state)
        if before != after:
            conn.execute("UPDATE twiggy_users SET state=%s WHERE id=%s", (after, uid))
