"""Access code on Step 5: valid / wrong / case+whitespace / 5-per-10-min limit per account and per IP; stripe_test_mode flag only."""
import os
import uuid
from datetime import datetime, timedelta, timezone
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/backend/.env")
BASE = os.environ.get("API", "http://localhost:8001/api")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
CODE = os.environ["ACCESS_CODES"].split(",")[0].strip()
SFX = uuid.uuid4().hex[:8]
MADE = []


def _user(tag):
    uid, now = f"tscheck-ac-{tag}-{SFX}", datetime.now(timezone.utc)
    DB.users.insert_one({"user_id": uid, "email": f"{uid}@example.com", "name": "AC", "is_test": True, "created_at": now, "updated_at": now})
    DB.user_sessions.insert_one({"session_token": f"ac-{uid}", "user_id": uid, "expires_at": now + timedelta(hours=1), "created_at": now})
    MADE.append(uid)
    h = {"Authorization": f"Bearer ac-{uid}"}
    requests.get(f"{BASE}/onboarding", headers=h, timeout=10).raise_for_status()
    return h


def _try(h, code, ip):
    return requests.post(f"{BASE}/onboarding/access-code", json={"code": code}, headers={**h, "X-Forwarded-For": ip}, timeout=10)


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for uid in MADE:
        for c in ("users", "user_sessions"):
            DB[c].delete_many({"user_id": uid})
        DB.businesses.delete_many({"owner_id": uid})
        DB.access_code_attempts.delete_many({"who": f"user:{uid}"})
    DB.access_code_attempts.delete_many({"who": {"$regex": f"^ip:10\\.{int(SFX[:2], 16)}\\."}})


def _ip(n):
    return f"10.{int(SFX[:2], 16)}.0.{n}"


def test_wrong_then_valid_with_case_and_whitespace():
    h = _user("ok")
    r = _try(h, "nope", _ip(1))
    assert r.status_code == 400 and r.json()["detail"] == "That code didn't work"
    r = _try(h, f"  {CODE.upper()}  ", _ip(1))
    assert r.status_code == 200 and r.json()["message"] == "Access code applied - full access unlocked"
    plan = r.json()["business"]["plan"]
    assert plan["plan_id"] == "access_code" and plan["status"] == "active"
    st = requests.get(f"{BASE}/onboarding", headers=h, timeout=10).json()
    assert st["business"]["plan"]["plan_id"] == "access_code" and isinstance(st["stripe_test_mode"], bool)
    assert CODE not in str(st) and "STRIPE_API_KEY" not in str(st) and "sk_" not in str(st)


def test_rate_limit_per_account():
    h = _user("acct")
    for i in range(5):
        assert _try(h, f"bad{i}", _ip(10 + i)).status_code == 400
    r = _try(h, CODE, _ip(20))
    assert r.status_code == 429 and r.json()["detail"] == "Too many tries. Try again in a few minutes."


def test_rate_limit_per_ip():
    ip = _ip(99)
    for i in range(5):
        assert _try(_user(f"ip{i}"), "bad", ip).status_code == 400
    assert _try(_user("ip5"), CODE, ip).status_code == 429
