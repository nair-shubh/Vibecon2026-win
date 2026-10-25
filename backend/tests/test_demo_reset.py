"""Reset demo: demo-only (403 otherwise), restores the snapshot, clears judge data, keeps Do Not Call, refuses mid-call. No calls placed."""
import asyncio
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
import pytest
import requests

sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv  # noqa: E402
load_dotenv("/app/backend/.env")
from test_golive import DB  # noqa: E402
import demo_seed  # noqa: E402

BASE = os.environ["PUBLIC_BASE_URL"].rstrip("/") + "/api"
UID = f"tscheck-reset-{uuid.uuid4().hex[:6]}"


def _run(coro):
    import core
    from motor.motor_asyncio import AsyncIOMotorClient
    async def go():
        core.db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
        import demo_reset
        demo_reset.db = core.db
        return await coro(demo_reset)
    return asyncio.run(go())


@pytest.fixture()
def owner():
    snap_card = {"owner_id": UID, "card_id": "c1", "facts": [{"label": "Hours", "value": "8am to 6pm"}], "version": 3}
    snap_practice = {"runs": [{"run_id": "t1", "kind": "test", "status": "done", "report": {"passed": True, "booked": 8}}],
                     "lessons": [{"lesson_id": "l1", "status": "kept", "source": "practice"}], "playbook_versions": [{"v": 1}],
                     "reminders": [], "customers": [], "open_times": {}, "hours_key": "k"}
    DB.demo_snapshots.insert_one({"owner_id": UID, "card": snap_card, "practice": snap_practice})
    DB.business_cards.insert_one({**snap_card, "facts": [{"label": "Hours", "value": "changed by judge"}], "version": 9})
    DB.practice.insert_one({"owner_id": UID, **snap_practice, "runs": snap_practice["runs"] + [{"run_id": "n1", "kind": "overnight"}],
                            "lessons": snap_practice["lessons"] + [{"lesson_id": "l2", "status": "kept", "source": "real_calls"}]})
    DB.golive_people.insert_many([{"owner_id": UID, "person_id": "p1", "phone_e164": "+14155550101", "dnc": False, "consent": True},
                                  {"owner_id": UID, "person_id": "p2", "phone_e164": "+14155550102", "dnc": True, "consent": True, "recording_path": "x/rec.wav"}])
    DB.golive_calls.insert_one({"owner_id": UID, "call_id": "c1", "active": False})
    DB.golive_bookings.insert_one({"owner_id": UID, "booking_id": "b1", "payment": {"url": "https://checkout.stripe.com/x"}})
    DB.golive_state.insert_one({"owner_id": UID, "running": True, "paused": False})
    yield
    for c in ("demo_snapshots", "business_cards", "practice", "golive_people", "golive_calls", "golive_bookings", "golive_state"):
        DB[c].delete_many({"owner_id": UID})


def test_reset_restores_snapshot_keeps_dnc_and_is_idempotent(owner):
    for _ in range(2):
        out = _run(lambda m: m.reset(UID))
        assert out["reset"] is True
        people = list(DB.golive_people.find({"owner_id": UID}))
        assert [p["person_id"] for p in people] == ["p2"] and people[0]["dnc"] and not people[0]["consent"] and not people[0]["recording_path"]
        assert DB.golive_calls.count_documents({"owner_id": UID}) == 0 and DB.golive_bookings.count_documents({"owner_id": UID}) == 0
        assert DB.business_cards.find_one({"owner_id": UID})["facts"][0]["value"] == "8am to 6pm"
        doc = DB.practice.find_one({"owner_id": UID})
        assert [r["run_id"] for r in doc["runs"]] == ["t1"] and [x["lesson_id"] for x in doc["lessons"]] == ["l1"]
        assert DB.golive_state.find_one({"owner_id": UID})["running"] is False


def test_reset_refuses_mid_call_and_pauses(owner):
    DB.golive_calls.update_one({"owner_id": UID}, {"$set": {"active": True}})
    with pytest.raises(Exception) as e:
        _run(lambda m: m.reset(UID))
    assert getattr(e.value, "status_code", None) == 409
    assert DB.golive_state.find_one({"owner_id": UID})["paused"] is True
    assert DB.golive_people.count_documents({"owner_id": UID}) == 2  # nothing cleared


def test_reset_route_403_for_other_accounts():
    uid, tok, now = f"tscheck-r403-{uuid.uuid4().hex[:6]}", f"tok-{uuid.uuid4().hex}", datetime.now(timezone.utc)
    DB.users.insert_one({"user_id": uid, "email": f"{uid}@example.com", "name": "X", "is_test": True, "created_at": now, "updated_at": now})
    DB.user_sessions.insert_one({"session_token": tok, "user_id": uid, "expires_at": now + timedelta(hours=1), "created_at": now})
    try:
        r = requests.post(f"{BASE}/demo/reset", headers={"Authorization": f"Bearer {tok}"}, timeout=15)
        assert r.status_code == 403
        assert requests.post(f"{BASE}/demo/reset", timeout=15).status_code == 401
    finally:
        DB.users.delete_many({"user_id": uid})
        DB.user_sessions.delete_many({"user_id": uid})


def test_seed_stop_target_is_stricter_than_pass_rule():
    ok = {"passed": True, "booked": 8, "facts_correct": 100, "disclosure_said": 100, "stop_honoured": 100}
    assert demo_seed.strong(ok)
    assert not demo_seed.strong({**ok, "booked": 7}) and not demo_seed.strong({**ok, "facts_correct": 90})
    assert not demo_seed.strong({**ok, "passed": False})
    run = {"conversations": [{"grade": {"steps": {"times": {"pass": False}, "booking": {"pass": False}, "need": {"pass": True}}}},
                             {"grade": {"steps": {"times": {"pass": False}, "objection": {"pass": False}, "need": {"pass": True}}}}]}
    assert "times" in demo_seed.weakest_steps(run) and "need" not in demo_seed.weakest_steps(run)
