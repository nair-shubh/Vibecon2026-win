"""Go Live part 1: calling rules (unit) + consent / one-at-a-time / booking / DNC / pause / isolation via SIMULATED calls only."""
import os
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import pytest
import requests
from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError

sys.path.insert(0, "/app/backend")
import golive_rules as gr  # noqa: E402
import practice_routes as pr  # noqa: E402

BASE = os.environ.get("API", "http://localhost:8001/api")
DB = MongoClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017"))[os.environ.get("DB_NAME", "test_database")]
SFX = uuid.uuid4().hex[:8]
LA = ZoneInfo("America/Los_Angeles")
WEEKLY = {d: ([["09:00", "17:00"]] if i < 5 else []) for i, d in enumerate(pr.pa.DAYS)}


def test_timezone_from_area_code():
    assert gr.tz_for("+14155552671").key == "America/Los_Angeles"
    assert gr.tz_for("+12125552671").key == "America/New_York"
    assert gr.tz_for("+16045552671").key == "America/Vancouver"
    assert gr.tz_for("+18085552671").key == "Pacific/Honolulu"
    assert gr.tz_for("+999", "+13125552671").key == "America/Chicago"


def test_window_and_one_call_per_day():
    at = datetime(2026, 10, 27, 7, 30, tzinfo=LA)
    assert not gr.can_call_now(at, LA, None) and gr.next_allowed(at, LA, None) == datetime(2026, 10, 27, 8, 0, tzinfo=LA)
    at = datetime(2026, 10, 27, 21, 5, tzinfo=LA)
    assert gr.next_allowed(at, LA, None) == datetime(2026, 10, 28, 8, 0, tzinfo=LA)
    at = datetime(2026, 10, 27, 12, 0, tzinfo=LA)
    assert gr.can_call_now(at, LA, None) and not gr.can_call_now(at, LA, "2026-10-27")
    assert gr.next_allowed(at, LA, "2026-10-27") == datetime(2026, 10, 28, 8, 0, tzinfo=LA)


def test_slots_hourly_in_open_times_minus_taken():
    at = datetime(2026, 10, 26, 7, 0, tzinfo=LA)  # Monday
    slots = gr.open_slots(WEEKLY, LA, at, {"2026-10-26T10:00"})
    assert slots[:3] == ["2026-10-26T09:00", "2026-10-26T11:00", "2026-10-26T12:00"]
    assert "2026-10-26T17:00" not in slots and not any(s.startswith("2026-10-31") for s in slots)
    assert gr.slot_label("2026-10-27T09:00") == "Tue Oct 27, 9am"


# ---------- API with a throwaway test owner (is_test) and simulated calls ----------
def _area_in_window():
    for area, tz in (("415", "America/Los_Angeles"), ("303", "America/Denver"), ("312", "America/Chicago"), ("212", "America/New_York"),
                     ("808", "Pacific/Honolulu"), ("907", "America/Anchorage"), ("902", "America/Halifax"), ("709", "America/St_Johns"),
                     ("671", "Pacific/Guam")):
        t = datetime.now(ZoneInfo(tz))
        if 8 * 60 <= t.hour * 60 + t.minute < 20 * 60 + 45 and gr.tz_for(f"+1{area}5552671").key == tz:
            return area
    pytest.skip("No US timezone is inside 8am–8pm right now")


def _owner(uid, passed=True):
    now = datetime.now(timezone.utc)
    tok = f"gl-tok-{uid}"
    DB.users.insert_one({"user_id": uid, "email": f"{uid}@example.com", "name": "GL", "is_test": True, "created_at": now, "updated_at": now})
    DB.user_sessions.insert_one({"session_token": tok, "user_id": uid, "expires_at": now + timedelta(hours=1), "created_at": now})
    h = {"Authorization": f"Bearer {tok}"}
    requests.get(f"{BASE}/onboarding", headers=h, timeout=10).raise_for_status()
    biz = DB.businesses.find_one_and_update({"owner_id": uid}, {"$set": {
        "business_name": "Glow Dog Grooming", "assistant_name": "Ava", "owner_name": "Sam Ortiz", "cell_phone_e164": "+14155552600",
        "onboarding_completed_at": now.isoformat()}})
    facts = [{"fact_id": f"f{i}", "section": s, "label": lab, "value": v, "source_type": "owner", "source_ref": None}
             for i, (s, lab, v) in enumerate([("prices", "Full groom (small dog)", "$65"), ("hours", "Hours", "Monday to Friday 9am to 5pm")])]
    card = {"card_id": f"card_{uid}", "owner_id": uid, "business_id": biz["business_id"], "facts": facts, "conflicts": [], "missing": [],
            "dismissed": [], "please_confirm": [], "version": 1, "confirmed_at": now.isoformat(), "created_at": now.isoformat(),
            "updated_at": now.isoformat()}
    DB.business_cards.insert_one(card)
    runs = [{"run_id": f"run_{uid}", "kind": "test", "n": 1, "status": "done", "report": {"passed": True}, "card_fp": pr.fingerprint(card),
             "started_at": now.isoformat(), "conversations": []}] if passed else []
    DB.practice.insert_one({"owner_id": uid, "business_id": biz["business_id"], "runs": runs, "lessons": [], "reminders": [], "customers": [],
                            "hooks": {}, "open_times": {"days": [{"date": "2099-01-01", "weekday": "thursday", "windows": [["09:00", "17:00"]]}],
                                                        "weekly": WEEKLY}, "hours_key": pr._hours_key(card)})
    DB.contacts.insert_one({"contact_id": f"ct_{uid}", "owner_id": uid, "name": "Onboarding Olive", "phone_e164": "+14155552690", "notes": "past customer"})
    return h, biz["business_id"]


@pytest.fixture(scope="module")
def env():
    a, b = f"tscheck-gl-a-{SFX}", f"tscheck-gl-b-{SFX}"
    (ha, biz), (hb, _) = _owner(a), _owner(b, passed=False)
    yield {"a": ha, "b": hb, "biz": biz, "uid": a, "sim": {**ha, "X-Simulate-Retell": "1"}}
    for uid in (a, b):
        DB.users.delete_many({"user_id": uid})
        DB.user_sessions.delete_many({"user_id": uid})
        for c in ("businesses", "business_cards", "practice", "contacts", "golive_people", "golive_calls", "golive_bookings", "golive_state"):
            DB[c].delete_many({"owner_id": uid})


def _view(h):
    return requests.get(f"{BASE}/golive", headers=h, timeout=20).json()


def _by_name(v, name):
    return next(p for p in v["people"] if p["name"] == name)


def _wait_active(uid, secs=12):
    for _ in range(secs * 2):
        c = DB.golive_calls.find_one({"owner_id": uid, "active": True})
        if c:
            return c
        time.sleep(0.5)
    return None


def _say(*turns):
    return [{"role": "agent" if i % 2 == 0 else "user", "content": t} for i, t in enumerate(turns)]


def test_locked_until_driving_test_passed(env):
    assert _view(env["b"]) == {"locked": True, "message": "Pass the driving test first"}
    r = requests.post(f"{BASE}/golive/people/paste", headers=env["b"], json={"text": "A, 4155552671"}, timeout=10)
    assert r.status_code == 403 and r.json()["detail"] == "Pass the driving test first"
    assert requests.post(f"{BASE}/golive/start", headers=env["b"], timeout=10).status_code == 403


def test_full_flow_consent_booking_dnc_pause(env):
    area = _area_in_window()
    rows = f"Jordan Lee, ({area}) 555-2671, asked for a quote Tuesday\nPat Kim, {area}-555-2672, wants a nail trim\nBad Row, 12345, x\nRiley Fox, {area}5552673, called last week"
    r = requests.post(f"{BASE}/golive/people/paste", headers=env["a"], json={"text": rows}, timeout=10).json()
    assert r["added"] == 3 and len(r["invalid"]) == 1
    v = _view(env["a"])
    assert not v["locked"] and all(p["consent"] is False for p in v["people"])
    assert _by_name(v, "Onboarding Olive")["source"] == "onboarding"
    assert _by_name(v, "Jordan Lee")["phone_e164"] == f"+1{area}5552671"
    # Start with nobody agreed: nobody is called
    assert requests.post(f"{BASE}/golive/start", headers=env["sim"], timeout=10).status_code == 200
    assert _wait_active(env["uid"], 7) is None
    jordan, pat = _by_name(v, "Jordan Lee"), _by_name(v, "Pat Kim")
    requests.patch(f"{BASE}/golive/people/{jordan['person_id']}", headers=env["a"], json={"consent": True}, timeout=10).raise_for_status()
    requests.patch(f"{BASE}/golive/people/{pat['person_id']}", headers=env["a"], json={"consent": True}, timeout=10).raise_for_status()
    c1 = _wait_active(env["uid"])
    assert c1 and c1["person_id"] == jordan["person_id"] and c1["opener"] == "Hi, this is Ava, an AI assistant for Glow Dog Grooming. This call is recorded."
    assert DB.golive_calls.count_documents({"owner_id": env["uid"], "active": True}) == 1  # one at a time
    s1, s2 = gr.slot_label(c1["free_slots"][0]), gr.slot_label(c1["free_slots"][1])
    res = requests.post(f"{BASE}/test/golive/calls/active/inject", headers=env["a"], timeout=90, json={"transcript_object": _say(
        c1["opener"] + " Is now an okay time?", "Sure, what's up?",
        f"You asked about a quote. I have {s1} or {s2}. Would either work?", f"{s1} works for me.",
        f"Great, you're booked for {s1}. Thanks!", "Thanks, bye.")}).json()
    assert res["person"]["status"] == "booked" and res["person"]["booked_slot"] == c1["free_slots"][0], res["person"]
    b = DB.golive_bookings.find_one({"business_id": env["biz"], "slot": c1["free_slots"][0]})
    assert b and b["name"] == "Jordan Lee"
    with pytest.raises(DuplicateKeyError):
        DB.golive_bookings.insert_one({"business_id": env["biz"], "slot": c1["free_slots"][0], "owner_id": env["uid"]})
    v = _view(env["a"])
    assert v["bookings"][0]["label"] == s1 and _by_name(v, "Jordan Lee")["summary"]
    # next agreed person is called only after the first finished
    c2 = _wait_active(env["uid"])
    assert c2 and c2["person_id"] == pat["person_id"] and c2["free_slots"][0] != c1["free_slots"][0]
    res = requests.post(f"{BASE}/test/golive/calls/active/inject", headers=env["a"], timeout=90, json={"transcript_object": _say(
        c2["opener"], "Please stop calling me and take me off your list.", "I'm sorry about that. You won't be called again. Goodbye.")}).json()
    assert res["person"]["status"] == "dnc" and res["person"]["dnc"] is True
    r = requests.patch(f"{BASE}/golive/people/{pat['person_id']}", headers=env["a"], json={"consent": True}, timeout=10)
    assert r.status_code == 409
    # pause: an agreed person is NOT called while paused
    requests.post(f"{BASE}/golive/pause", headers=env["a"], timeout=10).raise_for_status()
    riley = _by_name(v, "Riley Fox")
    requests.patch(f"{BASE}/golive/people/{riley['person_id']}", headers=env["a"], json={"consent": True}, timeout=10).raise_for_status()
    assert _wait_active(env["uid"], 7) is None
    assert DB.golive_people.find_one({"person_id": pat["person_id"]})["status"] == "dnc"
    # unagreed onboarding contact never called
    assert DB.golive_calls.count_documents({"owner_id": env["uid"], "person_id": _by_name(v, "Onboarding Olive")["person_id"]}) == 0


def test_isolation(env):
    v = _view(env["a"])
    pid = v["people"][0]["person_id"]
    DB.practice.update_one({"owner_id": env["uid"].replace("-a-", "-b-")}, {"$set": {"runs": [{"kind": "test", "status": "done",
                           "report": {"passed": True}, "card_fp": pr.fingerprint(DB.business_cards.find_one({"owner_id": env["uid"].replace("-a-", "-b-")}))}]}})
    vb = _view(env["b"])
    assert not vb["locked"] and all(p["person_id"] != pid for p in vb["people"])
    assert requests.patch(f"{BASE}/golive/people/{pid}", headers=env["b"], json={"consent": False}, timeout=10).status_code == 404
    assert requests.get(f"{BASE}/golive/people/{pid}/recording", headers=env["b"], timeout=10).status_code == 404
