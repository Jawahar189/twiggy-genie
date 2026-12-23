import hashlib
import hmac
import secrets
import sqlite3

from fastapi import APIRouter, HTTPException, Request

from ..database import create, db, lock, session, user
from ..mcp.tools import run
from ..schemas import Login, Signup

router = APIRouter()


def derive(password, salt):
    return hashlib.scrypt(
        password.encode(), salt=salt.encode(), n=16384, r=8, p=1, dklen=64
    )


@router.post("/signup")
def signup(body: Signup):
    salt = secrets.token_hex(32)
    try:
        uid = create(
            body.model_dump(exclude={"email", "password"}, exclude_none=True),
            body.email.lower(),
            salt,
            derive(body.password, salt),
        )
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Email already registered")
    return session(uid)


@router.post("/login")
def login(body: Login):
    with lock:
        row = db.execute(
            "SELECT * FROM users WHERE email=?", (body.email.lower(),)
        ).fetchone()
    key = derive(body.password, row["salt"] if row else secrets.token_hex(32))
    if not row or not hmac.compare_digest(row["password"], key):
        raise HTTPException(401, "Invalid credentials")
    return session(row["id"])


@router.get("/me")
async def me(request: Request):
    with user(request.scope["uid"]) as u:
        return {
            "profile": u["profile"],
            "cart": run(u, "view_cart"),
            "latest": run(u, "track_order") if u["orders"] else None,
        }
