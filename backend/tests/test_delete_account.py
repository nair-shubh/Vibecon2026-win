"""DELETE /api/account: removes every doc for the owner (except the hashed suppression list), refuses the demo account,
leaves other owners untouched. No real calls or charges: Retell/Stripe are faked."""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
import pytest  # noqa: E402
from fastapi import HTTPException, Response  # noqa: E402
from core import db, now_iso  # noqa: E402
from _loop import LOOP  # noqa: E402
import account_routes as ar  # noqa: E402
import retell_client as rc  # noqa: E402

UID, OTHER = "test-delete-me", "test-delete-other"
PHONE = "+14085550111"


async def _seed(uid: str):
    o = {"owner_id": uid}
    await db.users.update_one({"user_id": uid}, {"$set": {"user_id": uid, "email": f"{uid}@example.com", "is_test": True}}, upsert=True)
    await db.user_sessions.insert_one({"user_id": uid, "session_token": f"tok_{uid}", "expires_at": now_iso()})
    for col in ar.OWNED:
        await db[col].insert_one({**o, "seed": True, "business_id": f"biz_{uid}_{col}", "file_id": f"f_{uid}", "contact_id": f"c_{uid}",
                                  "flag_id": f"fl_{uid}", "call_id": f"seedcall_{uid}", "phone_e164": f"+1408555{len(uid):04d}",
                                  "slot": "2099-01-01T09:00", "session_id": f"seed_{uid}"})
    await db.golive_people.insert_one({**o, "person_id": f"p_{uid}", "phone_e164": PHONE, "dnc": True, "name": "Stop Sam"})
    await db.teaching_calls.insert_one({**o, "call_id": f"call_{uid}", "recording_path": "booked/rec.wav"})
    await db.call_latency.insert_one({"call_id": f"call_{uid}", "duration_ms": 1})
    await db.payment_transactions.insert_one({**o, "session_id": f"cs_{uid}", "stripe_subscription_id": f"sub_{uid}"})
    await db.retell_config.update_one({"key": f"sales:m|v|v2|{uid}:pb3"}, {"$set": {"agent_id": f"agent_{uid}", "llm_id": f"llm_{uid}"}}, upsert=True)
    await db.access_code_attempts.insert_one({"who": f"user:{uid}", "at": now_iso()})
    await db.login_attempts.insert_one({"key": f"1.2.3.4:{uid}@example.com", "fails": 1})


async def _left(uid: str) -> dict:
    out = {c: await db[c].count_documents({"owner_id": uid}) for c in ar.OWNED}
    out.update(users=await db.users.count_documents({"user_id": uid}), sessions=await db.user_sessions.count_documents({"user_id": uid}),
               latency=await db.call_latency.count_documents({"call_id": f"call_{uid}"}),
               retell=await db.retell_config.count_documents({"key": {"$regex": f"{uid}:pb"}}),
               codes=await db.access_code_attempts.count_documents({"who": f"user:{uid}"}),
               logins=await db.login_attempts.count_documents({"key": {"$regex": f"{uid}@example.com"}}))
    return out


def test_delete_account(monkeypatch):
    calls, cancelled = [], []

    async def fake_retell(method, path, json=None):
        calls.append((method, path))
        return {}
    monkeypatch.setattr(rc, "retell", fake_retell)
    import stripe
    monkeypatch.setattr(stripe.Subscription, "cancel", lambda sid: cancelled.append(sid))

    async def go():
        for uid in (UID, OTHER):
            for c in (*ar.OWNED, "user_sessions", "users"):
                await db[c].delete_many({"owner_id": uid} if c in ar.OWNED else {"user_id": uid})
            await _seed(uid)
        await db.suppressed_numbers.delete_many({"hash": ar.phone_hash(PHONE)})
        before_other = await _left(OTHER)
        user = await db.users.find_one({"user_id": UID}, {"_id": 0})
        r = await ar.delete_account(Response(), user)
        assert r["ok"] and r["deleted"]["users"] == 1 and r["deleted"]["golive_people"] == 2 and r["deleted"]["suppressed_numbers"] == 1
        assert all(v == 0 for v in (await _left(UID)).values()), await _left(UID)
        assert await _left(OTHER) == before_other
        assert ("DELETE", f"/delete-agent/agent_{UID}") in calls and ("DELETE", f"/delete-retell-llm/llm_{UID}") in calls
        assert not any(OTHER in p for _, p in calls) and cancelled == [f"sub_{UID}"]
        sup = await db.suppressed_numbers.find_one({"hash": ar.phone_hash(PHONE)}, {"_id": 0})
        assert sup and set(sup) == {"hash", "at"} and PHONE not in str(sup)
        assert await ar.suppressed(PHONE)
        again = await ar.delete_owner(user)  # idempotent
        assert again["users"] == 0 and all(v == 0 for v in (await _left(UID)).values())
        with pytest.raises(HTTPException) as e:
            await ar.delete_account(Response(), {"user_id": "demo-x", "email": "d@example.com", "is_demo": True})
        assert e.value.status_code == 403 and e.value.detail == "Use Reset demo instead"
        for c in (*ar.OWNED, "user_sessions", "users"):
            await db[c].delete_many({"owner_id": OTHER} if c in ar.OWNED else {"user_id": OTHER})
        await db.retell_config.delete_many({"key": {"$regex": f"{OTHER}:pb"}})
        await db.call_latency.delete_many({"call_id": f"call_{OTHER}"})
        await db.access_code_attempts.delete_many({"who": f"user:{OTHER}"})
        await db.login_attempts.delete_many({"key": {"$regex": f"{OTHER}@example.com"}})
        await db.suppressed_numbers.delete_many({"hash": ar.phone_hash(PHONE)})
    LOOP.run_until_complete(go())
