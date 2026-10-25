"""Judge / demo login: email + password for ONE demo owner (from env), bcrypt-hashed, rate-limited. No open signup."""
import os
import uuid
import secrets
from datetime import timedelta
import bcrypt
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field
from core import db, now, logger
from models import User
from auth_routes import _set_cookie, SESSION_DAYS

router = APIRouter(prefix="/api/auth", tags=["auth"])
MAX_FAILS, LOCK_MIN = 5, 15
FAIL_MSG = "That email and password don't match."


class PasswordIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=200)


def demo_email() -> str | None:
    e = os.environ.get("DEMO_OWNER_EMAIL")
    return e.strip().lower() if e else None


def _hash(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()


def _ok(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode(), hashed.encode())
    except ValueError:
        return False


async def ensure_demo_user() -> dict | None:
    """Create the demo owner if missing; refresh its hash if the env password changed. Idempotent."""
    email, pw = demo_email(), os.environ.get("DEMO_OWNER_PASSWORD")
    if not email or not pw:
        return None
    u = await db.users.find_one({"email": email}, {"_id": 0})
    if not u:
        u = {"user_id": f"user_{uuid.uuid4().hex[:12]}", "email": email, "name": "Demo owner", "picture": None,
             "is_demo": True, "password_hash": _hash(pw), "created_at": now(), "updated_at": now()}
        await db.users.insert_one(dict(u))
        logger.info("Demo owner account created")
    elif not u.get("password_hash") or not _ok(pw, u["password_hash"]):
        await db.users.update_one({"email": email}, {"$set": {"password_hash": _hash(pw), "is_demo": True}})
    await db.login_attempts.create_index("key")
    return await db.users.find_one({"email": email}, {"_id": 0, "password_hash": 0})


@router.post("/password", response_model=User, summary="Judge / demo login (the one demo owner only), rate-limited")
async def password_login(body: PasswordIn, request: Request, response: Response):
    email = body.email.strip().lower()
    key = f"{request.client.host if request.client else '?'}:{email}"
    att = await db.login_attempts.find_one({"key": key}, {"_id": 0})
    if att and att.get("locked_until") and att["locked_until"] > now().isoformat():
        raise HTTPException(status_code=429, detail="Too many tries. Please wait 15 minutes.")
    u = await db.users.find_one({"email": email, "is_demo": True}, {"_id": 0}) if email == demo_email() else None
    if not u or not u.get("password_hash") or not _ok(body.password, u["password_hash"]):
        fails = (att or {}).get("fails", 0) + 1
        lock = (now() + timedelta(minutes=LOCK_MIN)).isoformat() if fails >= MAX_FAILS else None
        await db.login_attempts.update_one({"key": key}, {"$set": {"key": key, "fails": 0 if lock else fails, "locked_until": lock}}, upsert=True)
        raise HTTPException(status_code=401, detail=FAIL_MSG)
    await db.login_attempts.delete_many({"key": key})
    token = f"pw_{secrets.token_urlsafe(32)}"
    await db.user_sessions.insert_one({"session_token": token, "user_id": u["user_id"], "expires_at": now() + timedelta(days=SESSION_DAYS),
                                       "created_at": now()})
    _set_cookie(response, token)
    u.pop("password_hash", None)
    return User(**u)
