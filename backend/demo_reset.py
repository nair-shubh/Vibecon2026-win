"""Demo account snapshot + "Reset demo" (demo account only; Do Not Call list kept across resets)."""
from fastapi import APIRouter, Depends, HTTPException
from core import db, get_current_user, now_iso, logger

router = APIRouter(prefix="/api/demo", tags=["demo"])
PRACTICE_KEYS = ("runs", "lessons", "playbook_versions", "reminders", "customers", "open_times", "hours_key")


async def snapshot(owner_id: str):
    card = await db.business_cards.find_one({"owner_id": owner_id}, {"_id": 0})
    doc = await db.practice.find_one({"owner_id": owner_id}, {"_id": 0})
    doc["runs"] = [r for r in doc["runs"] if r["kind"] != "overnight"]
    doc["lessons"] = [x for x in doc.get("lessons") or [] if x.get("source") not in ("real_calls", "overnight")]
    await db.demo_snapshots.update_one({"owner_id": owner_id}, {"$set": {
        "owner_id": owner_id, "card": card, "practice": {k: doc.get(k) for k in PRACTICE_KEYS}, "at": now_iso()}}, upsert=True)
    logger.info("Demo snapshot saved")


async def reset(owner_id: str) -> dict:
    snap = await db.demo_snapshots.find_one({"owner_id": owner_id}, {"_id": 0})
    if not snap:
        raise HTTPException(status_code=409, detail="The demo is still being set up. Try again in a few minutes.")
    busy = await db.golive_calls.find_one({"owner_id": owner_id, "$or": [{"active": True}, {"inbound_open": True}]}, {"_id": 0, "call_id": 1})
    if busy:
        await db.golive_state.update_one({"owner_id": owner_id}, {"$set": {"paused": True}})
        raise HTTPException(status_code=409, detail="A call is in progress. Calling is paused; reset again when it ends.")
    await db.golive_state.update_one({"owner_id": owner_id}, {"$set": {"running": False, "paused": False, "payment": None}})
    counts = {
        "calls": (await db.golive_calls.delete_many({"owner_id": owner_id})).deleted_count,  # recordings stay in storage, unlinked
        "bookings": (await db.golive_bookings.delete_many({"owner_id": owner_id})).deleted_count,
        "customers": (await db.golive_people.delete_many({"owner_id": owner_id, "dnc": {"$ne": True}})).deleted_count,
    }
    await db.golive_people.update_many({"owner_id": owner_id, "dnc": True}, {"$set": {  # Do Not Call stays forever
        "consent": False, "summary": None, "transcript_object": [], "last_call_id": None, "has_recording": False, "recording_path": None}})
    await db.inbound_sessions.delete_many({"owner_id": owner_id})
    await db.nightly_locks.delete_many({"owner_id": owner_id})
    await restore(owner_id, snap)
    return {"reset": True, **counts}


async def restore(owner_id: str, snap: dict | None = None):
    snap = snap or await db.demo_snapshots.find_one({"owner_id": owner_id}, {"_id": 0})
    await db.business_cards.replace_one({"owner_id": owner_id}, snap["card"])
    await db.practice.update_one({"owner_id": owner_id}, {"$set": {**snap["practice"], "last_real_learn_at": None},
                                                           "$unset": {"overnight_last": ""}})


@router.post("/reset", summary="Reset the demo account to its seeded state (demo account only)")
async def reset_route(user=Depends(get_current_user)):
    if not user.get("is_demo"):
        raise HTTPException(status_code=403, detail="Only the demo account can be reset.")
    return await reset(user["user_id"])
