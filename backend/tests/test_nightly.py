"""Nightly practice on hard calls: ranking, PII scrub + verification, X/Y math, empty state, button + scheduler.
Graded real-call records are SEEDED (no Retell)."""
import sys
import time
import asyncio
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import pytest
import requests

sys.path.insert(0, "/app/backend")
sys.path.insert(0, "/app/backend/tests")
import nightly  # noqa: E402
from test_golive import BASE, DB, SFX, _owner  # noqa: E402

STEPS = ["opener", "need", "objection", "times", "booking"]
PEOPLE = [("Bartholomew Quince", "+14155552691", "bart.quince@example.com"), ("Philippa Okonkwo", "+14155552692", None),
          ("Desmond Ashgrove", "+14155552693", "dash@example.com"), ("Rosalind Vantreight", "+14155552694", None)]


def _grade(npass, outcome):
    steps = {k: {"pass": i < npass, "reason": "Did this well." if i < npass else "Missed this step."} for i, k in enumerate(STEPS)}
    return {"steps": steps, "outcome": outcome, "lost_at": None if outcome == "booked" else STEPS[npass] if npass < 5 else None}


def test_pick_order_scrub_and_leaks():
    t0 = datetime(2026, 10, 1, tzinfo=timezone.utc)
    calls = [{"call_id": "a", "grade": _grade(3, "not_interested"), "outcome": "not_interested", "ended_at": t0.isoformat()},
             {"call_id": "b", "grade": _grade(1, "booked"), "outcome": "booked", "ended_at": t0.isoformat()},
             {"call_id": "c", "grade": _grade(1, "not_interested"), "outcome": "not_interested", "ended_at": t0.isoformat()},
             {"call_id": "d", "grade": _grade(1, "not_interested"), "outcome": "not_interested", "ended_at": (t0 + timedelta(days=1)).isoformat()}]
    assert [c["call_id"] for c in nightly.pick(calls)] == ["d", "c", "b", "a"]  # fewest passed, not booked first, newest
    terms = nightly.pii_terms({"name": "Bartholomew Quince", "phone_e164": "+14155552691", "email": "bart.quince@example.com"})
    s = nightly.scrub("Hi Bartholomew, is 415-555-2691 or bart.quince@example.com best? Mr QUINCE called.", terms)
    assert "bartholomew" not in s.lower() and "quince" not in s.lower() and "5552691" not in s.replace("-", "") and "@" not in s
    assert nightly.leaks({"name": "Bart Q", "wants": "call 4155552691"}, terms) and not nightly.leaks({"name": "Sam T"}, terms)


@pytest.fixture(scope="module")
def env():
    uid = f"tscheck-night-{SFX}"
    h, biz = _owner(uid)
    yield {"uid": uid, "h": h, "biz": biz}
    DB.users.delete_many({"user_id": uid})
    DB.user_sessions.delete_many({"user_id": uid})
    for c in ("businesses", "business_cards", "practice", "contacts", "golive_people", "golive_calls", "golive_bookings", "golive_state", "nightly_locks"):
        DB[c].delete_many({"owner_id": uid})


def _seed_call(uid, i, npass, outcome):
    name, phone, email = PEOPLE[i]
    pid = f"pp_night_{SFX}_{i}"
    DB.golive_people.insert_one({"person_id": pid, "owner_id": uid, "name": name, "phone_e164": phone, "email": email, "note": f"{name.split()[0]} asked about a groom",
                                 "source": "paste", "consent": True, "dnc": False, "status": outcome, "created_at": "2026-10-01T00:00:00+00:00"})
    first = name.split()[0]
    t = [{"role": "agent", "content": f"Hi {first}, this is Ava, an AI assistant for Glow Dog Grooming. This call is recorded."},
         {"role": "user", "content": f"Yes this is {name}. Honestly $65 feels like a lot, I'm not sure. You can reach me at {phone[2:5]}-{phone[5:8]}-{phone[8:]}" + (f" or {email}" if email else "") + "."},
         {"role": "agent", "content": "I understand. What does your dog need?"}, {"role": "user", "content": "I'll think about it. Bye."}]
    DB.golive_calls.insert_one({"call_id": f"gl_night_{SFX}_{i}", "owner_id": uid, "person_id": pid, "person_name": name, "direction": "outbound",
                                "status": "done", "active": False, "outcome": outcome, "summary": "x", "transcript_object": t,
                                "grade": _grade(npass, outcome), "graded_at": f"2026-10-0{i + 1}T00:00:00+00:00",
                                "ended_at": f"2026-10-0{i + 1}T00:00:00+00:00", "created_at": f"2026-10-0{i + 1}T00:00:00+00:00"})


def _wait_done(h, secs=200):
    for _ in range(secs // 3):
        s = requests.get(f"{BASE}/nightly", headers=h, timeout=20).json()
        if s["last"] and not s["running"]:
            return s
        time.sleep(3)
    return None


def test_empty_state_then_button_then_scheduler(env):
    uid, h = env["uid"], env["h"]
    _seed_call(uid, 0, 1, "not_interested")
    _seed_call(uid, 1, 2, "not_interested")
    s = requests.get(f"{BASE}/nightly", headers=h, timeout=20).json()
    assert s["can"] is False and s["why"] == "Not enough real calls yet" and s["last"] is None
    assert requests.post(f"{BASE}/nightly/run", headers=h, timeout=10).status_code == 400
    _seed_call(uid, 2, 4, "booked")
    _seed_call(uid, 3, 3, "callback")
    assert requests.post(f"{BASE}/nightly/run", headers=h, timeout=10).json() == {"started": True}
    assert requests.post(f"{BASE}/nightly/run", headers=h, timeout=10).status_code == 409  # one run per business at a time
    s = _wait_done(h)
    assert s and s["last"]["status"] == "done", s
    last = s["last"]
    assert last["n"] == 4 and last["real_rate"] == 25  # 1 of the 4 real calls was booked
    doc = DB.practice.find_one({"owner_id": uid})
    run = next(r for r in doc["runs"] if r["run_id"] == last["run_id"])
    assert run["kind"] == "overnight" and run["source_calls"][0] == f"gl_night_{SFX}_0"  # fewest steps passed first
    assert last["practice_rate"] == round(100 * run["booked"] / run["completed"])
    assert len(run["preset_customers"]) == 4 and all(c["type"] == "hard_call" for c in run["preset_customers"])
    terms = [t for p in PEOPLE for t in nightly.pii_terms({"name": p[0], "phone_e164": p[1], "email": p[2]})]
    assert not nightly.leaks(run["preset_customers"], terms)
    assert not nightly.leaks([[m["text"] for m in cv["messages"]] for cv in run["conversations"]], terms)
    assert all(lsn["source"] == "overnight" and lsn["status"] == "proposed" for lsn in doc["lessons"] if lsn.get("round") == run["n"] and lsn.get("source") == "overnight")
    assert not any(r["kind"] == "overnight" for r in requests.get(f"{BASE}/practice", headers=h, timeout=20).json()["runs"])
    # scheduler: already ran tonight → not due; next local night after 2am → due and runs
    tz = ZoneInfo("America/Los_Angeles")
    tonight = datetime.now(tz).replace(hour=3, minute=0)
    assert asyncio.run(_due(uid, tonight + timedelta(hours=0))) == (DB.practice.find_one({"owner_id": uid})["overnight_last"]["night"] != tonight.date().isoformat())
    r = requests.post(f"{BASE}/test/nightly/tick", headers=h, params={"at": (tonight + timedelta(days=1)).replace(hour=1).isoformat()}, timeout=20).json()
    assert r == {"due": False, "status": None}  # 1am: too early
    r = requests.post(f"{BASE}/test/nightly/tick", headers=h, params={"at": (tonight + timedelta(days=1)).isoformat()}, timeout=280).json()
    assert r == {"due": True, "status": "done"}
    assert DB.practice.find_one({"owner_id": uid})["overnight_last"]["trigger"] == "nightly"


async def _due(uid, at):
    from motor.motor_asyncio import AsyncIOMotorClient
    import core
    core.db = AsyncIOMotorClient(core.os.environ["MONGO_URL"])[core.os.environ["DB_NAME"]]
    nightly.db = core.db
    return uid in await nightly.due_owners(at)
