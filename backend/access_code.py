import os
from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from core import db, get_current_user, now, now_iso, logger
from business import update_business

router = APIRouter(prefix="/api", tags=["onboarding"])
WINDOW = timedelta(minutes=10)
MAX_TRIES = 5
TOO_MANY = "Too many tries. Try again in a few minutes."
WRONG = "That code didn't work"


class CodeIn(BaseModel):
    code: str = Field(max_length=100)


def _codes() -> set:
    return {c.strip().lower() for c in os.environ.get("ACCESS_CODES", "").split(",") if c.strip()}


def client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for") or ""
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


async def _limited(user_id: str, ip: str) -> bool:
    since = (now() - WINDOW).isoformat()
    for who in (f"user:{user_id}", f"ip:{ip}"):
        if await db.access_code_attempts.count_documents({"who": who, "at": {"$gte": since}}) >= MAX_TRIES:
            return True
    return False


@router.post("/onboarding/access-code", summary="Apply an access code: full access, no charge (5 tries / 10 min per account and IP)")
async def apply_access_code(body: CodeIn, request: Request, user=Depends(get_current_user)):
    ip = client_ip(request)
    if await _limited(user["user_id"], ip):
        raise HTTPException(status_code=429, detail=TOO_MANY)
    ts = now_iso()
    await db.access_code_attempts.insert_many([{"who": f"user:{user['user_id']}", "at": ts}, {"who": f"ip:{ip}", "at": ts}])
    if body.code.strip().lower() not in _codes():
        logger.info(f"Access code rejected for {user['user_id']}")
        raise HTTPException(status_code=400, detail=WRONG)
    business = await update_business(user["user_id"], {"plan": {
        "plan_id": "access_code", "label": "Access code (full access)", "status": "active", "stripe_session_id": None,
        "paid_at": None, "activated_at": ts}})
    logger.info(f"Access code applied for {user['user_id']}")
    return {"business": business, "message": "Access code applied - full access unlocked"}
