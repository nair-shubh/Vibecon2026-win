"""REQ-118 / JRN-79 / Q-27: real Retell calls are impossible from tests, test owners, test hooks and fictional numbers."""
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
import httpx
import pytest
import requests
from pymongo import MongoClient

sys.path.insert(0, "/app/backend")
import retell_client as rc  # noqa: E402

BASE = os.environ.get("API", "http://localhost:8001/api")
DB = MongoClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017"))[os.environ.get("DB_NAME", "test_database")]
BLOCKED = "Real calls are blocked for test accounts, test numbers and test runs."
SFX = uuid.uuid4().hex[:8]


def _retell_calls() -> list:
    key = next(line.split("=", 1)[1].strip() for line in open("/app/backend/.env") if line.startswith("RETELL_API_KEY="))
    r = httpx.post("https://api.retellai.com/v3/list-calls", headers={"Authorization": f"Bearer {key}"},
                   json={"limit": 1000}, timeout=30)
    r.raise_for_status()
    return sorted(c["call_id"] for c in r.json()["items"])


def _owner(uid: str, email: str, phone: str, is_test: bool = False) -> dict:
    now = datetime.now(timezone.utc)
    tok = f"guard-tok-{uid}"
    DB.users.insert_one({"user_id": uid, "email": email, "name": "Guard Check", "picture": None, "is_test": is_test,
                         "created_at": now, "updated_at": now})
    DB.user_sessions.insert_one({"session_token": tok, "user_id": uid, "expires_at": now + timedelta(hours=2), "created_at": now})
    h = {"Authorization": f"Bearer {tok}"}
    requests.get(f"{BASE}/onboarding", headers=h, timeout=10).raise_for_status()
    biz = DB.businesses.find_one_and_update({"owner_id": uid}, {"$set": {
        "business_name": "Guard Co", "assistant_name": "Ava", "owner_name": "Guard", "cell_phone_e164": phone,
        "voice_preset_id": "friendly_calm", "onboarding_completed_at": now.isoformat()}})
    DB.business_cards.insert_one({"card_id": f"card_{uid}", "owner_id": uid, "business_id": biz["business_id"], "facts": [],
                                  "conflicts": [], "dismissed": [], "please_confirm": [], "confirmed_at": None, "version": 0,
                                  "missing": [{"missing_id": "m1", "section": "hours", "label": "Hours", "text": "No hours listed"}],
                                  "created_at": now.isoformat(), "updated_at": now.isoformat()})
    return h


@pytest.fixture(scope="module")
def retell_before():
    assert rc.configured(), "RETELL_API_KEY must be present for this test"
    before = _retell_calls()
    yield before
    for uid in (f"guard-real-{SFX}", f"tscheck-guard-{SFX}"):
        for c in ("users", "user_sessions"):
            DB[c].delete_many({"user_id": uid})
        for c in ("businesses", "business_cards", "teaching_calls"):
            DB[c].delete_many({"owner_id": uid})
    assert _retell_calls() == before, "A real Retell call was placed during the test run"


def test_under_test_runner_create_call_raises(retell_before):
    assert rc.real_call_block_reason("+14155552671", {"user_id": "user_real", "email": "a@gmail.com"}, False) == "running under a test runner"
    with pytest.raises(rc.RealCallBlocked):
        import asyncio
        asyncio.run(rc.create_call("+14155552671", "agent_x", {}, {}, {"user_id": "user_real", "email": "a@gmail.com"}, False))


def test_each_rule_on_its_own(monkeypatch):
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    monkeypatch.setattr(rc, "sys", type("S", (), {"modules": {}})())
    real = {"user_id": "user_real", "email": "a@gmail.com"}
    assert rc.real_call_block_reason("+14155552671", real, False) is None
    assert rc.real_call_block_reason("+14155552671", real, True) == "test request"
    assert rc.real_call_block_reason("+14155552671", {**real, "is_test": True}, False) == "test owner"
    assert rc.real_call_block_reason("+14155552671", {"user_id": "tscheck-x", "email": "a@gmail.com"}, False) == "test owner"
    assert rc.real_call_block_reason("+14155552671", {"user_id": "u", "email": "x@example.com"}, False) == "test owner"
    assert rc.real_call_block_reason("+14085550199", real, False) == "fictional 555-01xx number"
    monkeypatch.setenv("RETELL_REAL_CALLS_DISABLED", "true")
    assert rc.real_call_block_reason("+14155552671", real, False) == "real calls are turned off"


def test_api_refuses_test_owner(retell_before):
    h = _owner(f"tscheck-guard-{SFX}", f"guard.t.{SFX}@gmail.com", "+14155552671")
    r = requests.post(f"{BASE}/calls/start", headers=h, timeout=20)
    assert r.status_code == 403 and r.json()["detail"] == BLOCKED, r.text


def test_api_refuses_fictional_number_and_test_headers(retell_before):
    h = _owner(f"guard-real-{SFX}", f"guard.{SFX}@gmail.com", "+14085550199")
    r = requests.post(f"{BASE}/calls/start", headers=h, timeout=20)
    assert r.status_code == 403 and r.json()["detail"] == BLOCKED, r.text
    r = requests.post(f"{BASE}/calls/start", headers={**h, "X-Simulate-Retell": "1", "Host": "booked.emergent.host"}, timeout=20)
    assert r.status_code == 403, r.text
    assert DB.teaching_calls.count_documents({"owner_id": f"guard-real-{SFX}", "retell_call_id": {"$ne": None}}) == 0
