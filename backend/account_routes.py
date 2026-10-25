"""Delete account: removes everything an owner has. Keeps only a hashed Do Not Call suppression list (no names)."""
import asyncio
import hashlib
import json
import re
from fastapi import APIRouter, Depends, HTTPException, Response
from core import db, get_current_user, now_iso, logger

router = APIRouter(prefix="/api", tags=["account"])
OWNED = ("businesses", "business_cards", "business_files", "study_runs", "study_sources", "contacts", "contact_imports",
         "flagged_rows", "teaching_calls", "golive_calls", "golive_people", "golive_bookings", "golive_state", "practice",
         "practice_previews", "payment_transactions", "nightly_locks", "inbound_sessions", "demo_snapshots")


def phone_hash(e164: str) -> str:
    return hashlib.sha256(f"booked-dnc:{e164}".encode()).hexdigest()


async def suppressed(e164: str | None) -> bool:
    return bool(e164) and bool(await db.suppressed_numbers.find_one({"hash": phone_hash(e164)}, {"_id": 1}))


async def _suppress(uid: str) -> int:
    phones = set(await db.golive_people.distinct("phone_e164", {"owner_id": uid, "dnc": True}))
    for p in filter(None, phones):
        await db.suppressed_numbers.update_one({"hash": phone_hash(p)}, {"$setOnInsert": {"hash": phone_hash(p), "at": now_iso()}}, upsert=True)
    return len(phones)


async def _retell_cleanup(uid: str) -> int:
    """Sales agents/LLMs built for this owner's playbook only (key ...|<uid>:pb<v>). Shared agents and the phone number are never touched."""
    import retell_client as rc
    rows = await db.retell_config.find({"key": {"$regex": rf"\|{re.escape(uid)}:pb\d+$"}}, {"_id": 0}).to_list(100)
    for row in rows:
        for path in (f"/delete-agent/{row.get('agent_id')}", f"/delete-retell-llm/{row.get('llm_id')}"):
            try:
                await rc.retell("DELETE", path)
            except json.JSONDecodeError:
                pass  # 204 No Content
            except Exception as e:
                logger.warning(f"Account delete: Retell {path} failed for {uid}: {type(e).__name__}")
        await db.retell_config.delete_one({"key": row["key"]})
    return len(rows)


async def _cancel_subscriptions(uid: str) -> int:
    import stripe
    subs = await db.payment_transactions.distinct("stripe_subscription_id", {"owner_id": uid, "stripe_subscription_id": {"$ne": None}})
    n = 0
    for sid in filter(None, subs):
        try:
            await asyncio.to_thread(stripe.Subscription.cancel, sid)
            n += 1
        except Exception as e:
            logger.warning(f"Account delete: Stripe cancel {sid} failed for {uid}: {type(e).__name__}: {str(e)[:120]}")
    return n


async def delete_owner(user: dict) -> dict:
    uid, email = user["user_id"], user.get("email") or ""
    out = {"suppressed_numbers": await _suppress(uid), "retell_agents_deleted": await _retell_cleanup(uid),
           "subscriptions_cancelled": await _cancel_subscriptions(uid)}
    call_ids = [c for col in ("teaching_calls", "golive_calls") for c in await db[col].distinct("call_id", {"owner_id": uid})]
    out["call_latency"] = (await db.call_latency.delete_many({"call_id": {"$in": call_ids}})).deleted_count
    # Object storage has no delete API: stored files and recordings are unlinked by removing every record that points at them.
    out["storage_unlinked"] = (await db.business_files.count_documents({"owner_id": uid}) + await db.teaching_calls.count_documents(
        {"owner_id": uid, "recording_path": {"$ne": None}}) + await db.golive_calls.count_documents({"owner_id": uid, "recording_path": {"$ne": None}}))
    for col in OWNED:
        out[col] = (await db[col].delete_many({"owner_id": uid})).deleted_count
    out["access_code_attempts"] = (await db.access_code_attempts.delete_many({"who": f"user:{uid}"})).deleted_count
    out["login_attempts"] = (await db.login_attempts.delete_many({"key": {"$regex": f":{re.escape(email)}$"}})).deleted_count if email else 0
    out["user_sessions"] = (await db.user_sessions.delete_many({"user_id": uid})).deleted_count
    out["users"] = (await db.users.delete_many({"user_id": uid})).deleted_count
    logger.info(f"ACCOUNT_DELETED owner={uid} counts={out}")
    return out


@router.delete("/account", summary="Permanently delete the signed-in owner's account and all their data (not the demo account)")
async def delete_account(response: Response, user=Depends(get_current_user)):
    biz = await db.businesses.find_one({"owner_id": user["user_id"]}, {"_id": 0, "is_demo": 1}) or {}
    if user.get("is_demo") or biz.get("is_demo"):
        raise HTTPException(status_code=403, detail="Use Reset demo instead")
    counts = await delete_owner(user)
    response.delete_cookie("session_token", path="/", secure=True, samesite="none", httponly=True)
    return {"ok": True, "deleted": counts}
