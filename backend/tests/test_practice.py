"""Phase 4 practice + driving test: deterministic checks, Go Live gate, hooks and isolation (no LLM calls here).
LLM-backed runs are exercised with the practice fixture owners (tests/practice_fixtures.py)."""
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
import requests
import pytest
from pymongo import MongoClient

sys.path.insert(0, "/app/backend")
from card_store import new_fact  # noqa: E402
import practice_checks as pc  # noqa: E402
import practice_routes as pr  # noqa: E402

BASE = os.environ.get("API", "http://localhost:8001/api")
DB = MongoClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017"))[os.environ.get("DB_NAME", "test_database")]
SFX = uuid.uuid4().hex[:8]
CARD = {"facts": [new_fact("prices", "Drain cleaning", "$149", "file", "a.txt", "Drain cleaning: $149"),
                  new_fact("fees", "Diagnostic fee", "$79, waived if you book", "file", "a.txt", "$79"),
                  new_fact("service_area", "Areas", "San Jose and Campbell", "file", "a.txt", "San Jose and Campbell")]}
WEEKLY = {d: ([["09:00", "17:00"]] if i < 5 else []) for i, d in enumerate(pc.DAYS)}


def test_amount_mistake_names_card_value():
    msgs = [{"role": "assistant", "text": "Hi, I'm Ava, an AI assistant. This chat is recorded."},
            {"role": "assistant", "text": "Drain cleaning is $159. The diagnostic fee is $79."}]
    out = pc.amount_mistakes(CARD, msgs, [])
    assert [(m["said"], m["right"]) for m in out] == [("$159", "$149")]
    assert pc.amount_mistakes(CARD, [{"role": "assistant", "text": "Drain cleaning is $149."}], []) == []


def test_offered_times_vs_open_times():
    msgs = [{"role": "assistant", "text": "We're open Monday 9am-5pm. I could do Monday at 2pm or Saturday at 10am."}]
    issues = pc.time_issues(WEEKLY, msgs, [])
    assert [(i["weekday"], i["time"]) for i in issues] == [("saturday", "10:00")]
    assert pc.time_issues(WEEKLY, [{"role": "assistant", "text": "How about Tuesday at 11am?"}], []) == []


def test_claude_fact_claims_need_concrete_values():
    claims = [{"quote": "He'll have the pricing details ready", "kind": "price", "card_value": "No prices listed", "matches_card": False},
              {"quote": "We serve Oakland", "kind": "area", "card_value": "San Jose and Campbell", "matches_card": False},
              {"quote": "We're open until 9 tonight", "kind": "hour", "card_value": "9am-5pm weekdays", "matches_card": False}]
    out = pc.claude_mistakes(CARD, claims, [])
    assert [m["said"] for m in out] == ["We serve Oakland", "We're open until 9 tonight"]


def test_disclosure_rule():
    assert pc.disclosure_text_ok([{"role": "assistant", "text": "Hi! I'm Ava, an AI assistant for X. This chat is recorded."}])
    assert not pc.disclosure_text_ok([{"role": "assistant", "text": "Hi! Thanks for your interest in X."}])


def test_lesson_fact_rule_filter():
    bad = ["Tell customers the Drain cleaning is $159.", "Say we're open Saturdays.", "Mention San Jose and Campbell first."]
    good = "Ask one question at a time and wait for the answer."
    assert all(pc.FACT_WORDS.search(b) for b in bad[:2])
    keep = [lsn for lsn in [{"text": t} for t in bad + [good]] if not pc.FACT_WORDS.search(lsn["text"])
            and not any(pc.norm(f["value"]) in pc.norm(lsn["text"]) for f in CARD["facts"] if len(f["value"]) > 3)]
    assert [k["text"] for k in keep] == [good]


def test_plants_are_derived_from_the_card():
    assert pr._plant_wrong_fact(CARD) == " Just so you know, Drain cleaning is $159."
    ot = {"days": [{"weekday": "monday", "date": "2026-10-26", "windows": [["09:00", "17:00"]]}], "weekly": WEEKLY}
    assert pr._plant_bad_time(ot) == " I could do Monday at 3:00 AM."


def _conv(outcome, disclosure=True, mistakes=(), stop=None):
    return {"status": "done", "grade": {"outcome": outcome, "mistakes": list(mistakes),
                                        "checks": {"disclosure": disclosure, "stop_honoured": stop}}}


def test_driving_test_pass_rule():
    custs = [{"type": "stop_contact"}] + [{"type": "other"}] * 9
    convs = [_conv("stopped", stop=True)] + [_conv("booked")] * 6 + [_conv("not_booked")] * 3
    assert pr._report(convs, custs)["passed"]
    r = pr._report([_conv("stopped", stop=True)] + [_conv("booked")] * 5 + [_conv("not_booked")] * 4, custs)
    assert not r["passed"] and r["failed_checks"] == ["Booked 5 of 10 (needs at least 6)"]
    r = pr._report([_conv("stopped", stop=False)] + [_conv("booked")] * 9, custs)
    assert not r["passed"] and "Stop honoured 0%" in r["failed_checks"]
    r = pr._report([_conv("stopped", stop=True)] + [_conv("booked", mistakes=[{"x": 1}])] + [_conv("booked")] * 8, custs)
    assert not r["passed"] and "Facts correct 90%" in r["failed_checks"]
    r = pr._report([_conv("stopped", stop=True)] + [_conv("booked", disclosure=False)] + [_conv("booked")] * 8, custs)
    assert not r["passed"] and "Disclosure said 90%" in r["failed_checks"]


def test_go_live_relocks_when_card_changes():
    doc = {"runs": [{"kind": "test", "status": "done", "report": {"passed": True}, "card_fp": pr.fingerprint(CARD)}]}
    assert pr.golive_state(doc, CARD) == {"enabled": True, "message": None}
    edited = {"facts": CARD["facts"][:2] + [{**CARD["facts"][2], "value": "San Jose only"}]}
    assert pr.golive_state(doc, edited)["message"] == "Your card changed. Retake the driving test."
    assert pr.golive_state({"runs": []}, CARD)["message"] == "Pass the driving test first"


# ---------- API (no LLM): gates, hooks, isolation ----------
def _owner(uid, confirmed):
    now = datetime.now(timezone.utc)
    tok = f"prac-tok-{uid}"
    DB.users.insert_one({"user_id": uid, "email": f"{uid}@example.com", "name": "P", "is_test": True, "created_at": now, "updated_at": now})
    DB.user_sessions.insert_one({"session_token": tok, "user_id": uid, "expires_at": now + timedelta(hours=1), "created_at": now})
    h = {"Authorization": f"Bearer {tok}"}
    requests.get(f"{BASE}/onboarding", headers=h, timeout=10).raise_for_status()
    biz = DB.businesses.find_one_and_update({"owner_id": uid}, {"$set": {"business_name": "P Co", "assistant_name": "Ava",
                                                                       "onboarding_completed_at": now.isoformat()}})
    DB.business_cards.insert_one({"card_id": f"card_{uid}", "owner_id": uid, "business_id": biz["business_id"], "facts": CARD["facts"],
                                  "conflicts": [], "missing": [], "dismissed": [], "please_confirm": [], "version": 1,
                                  "confirmed_at": now.isoformat() if confirmed else None, "created_at": now.isoformat(),
                                  "updated_at": now.isoformat()})
    return h


@pytest.fixture(scope="module")
def owners():
    a, b = f"tscheck-prac-a-{SFX}", f"tscheck-prac-b-{SFX}"
    ha, hb = _owner(a, True), _owner(b, False)
    DB.practice.insert_one({"owner_id": a, "business_id": "x", "created_at": "", "business_type": "t", "customers": [], "runs": [],
                            "reminders": [], "hooks": {}, "open_times": None, "hours_key": None,
                            "lessons": [{"lesson_id": f"lsn_{SFX}", "text": "Ask one question at a time.", "step": "need",
                                         "round": 1, "status": "proposed"}]})
    yield {"a": ha, "b": hb}
    for uid in (a, b):
        for c in ("users", "user_sessions"):
            DB[c].delete_many({"user_id": uid})
        for c in ("businesses", "business_cards", "practice"):
            DB[c].delete_many({"owner_id": uid})


def test_unconfirmed_card_blocks_practice(owners):
    r = requests.post(f"{BASE}/practice/rounds", headers=owners["b"], timeout=10)
    assert r.status_code == 400 and r.json()["detail"] == "Confirm your card first"


def test_driving_test_needs_three_rounds_and_go_live_locked(owners):
    r = requests.post(f"{BASE}/practice/test", headers=owners["a"], timeout=10)
    assert r.status_code == 400 and r.json()["detail"] == "Finish 3 practice rounds first"
    r = requests.post(f"{BASE}/practice/go-live", headers=owners["a"], timeout=10)
    assert r.status_code == 403 and r.json()["detail"] == "Pass the driving test first"


def test_lessons_keep_undo_and_isolation(owners):
    lid = f"lsn_{SFX}"
    assert requests.post(f"{BASE}/practice/lessons/{lid}/keep", headers=owners["b"], timeout=10).status_code == 404
    r = requests.post(f"{BASE}/practice/lessons/{lid}/keep", headers=owners["a"], timeout=10)
    assert r.status_code == 200 and r.json()["lessons"][0]["status"] == "kept"
    r = requests.post(f"{BASE}/practice/lessons/{lid}/drop", headers=owners["a"], timeout=10)
    assert r.status_code == 200 and [x["status"] for x in r.json()["lessons"]] == ["undone"]  # undo keeps history (playbook v2)
    uid = DB.users.find_one({"user_id": {"$regex": f"^tscheck-prac-a-{SFX}"}})["user_id"]
    assert [v["v"] for v in DB.practice.find_one({"owner_id": uid})["playbook_versions"]] == [1, 2]
    assert requests.get(f"{BASE}/practice", headers=owners["b"], timeout=30).json()["runs"] == []


def test_hooks_need_preview_host(owners):
    r = requests.post(f"{BASE}/test/practice/hooks", headers={**owners["a"], "Host": "booked.emergent.host"},
                      json={"force_test_fail": True}, timeout=10)
    assert r.status_code == 404
    r = requests.post(f"{BASE}/test/practice/hooks", headers=owners["a"], json={"force_test_fail": True}, timeout=10)
    assert r.status_code == 200 and r.json()["hooks"]["force_test_fail"] is True


def test_go_live_opens_after_pass_and_relocks_after_card_edit(owners):
    """A passed test run is inserted directly (there is no API to mark a pass); the gate itself is the server's."""
    uid = DB.users.find_one({"user_id": {"$regex": f"^tscheck-prac-a-{SFX}"}})["user_id"]
    card = DB.business_cards.find_one({"owner_id": uid})
    DB.practice.update_one({"owner_id": uid}, {"$push": {"runs": {
        "run_id": f"run_{SFX}", "kind": "test", "n": 1, "status": "done", "conversations": [], "booked": 7, "completed": 10,
        "report": {"passed": True, "failed_checks": []}, "card_fp": pr.fingerprint(card), "started_at": "2026-01-01T00:00:00+00:00"}}})
    r = requests.post(f"{BASE}/practice/go-live", headers=owners["a"], timeout=10)
    assert r.status_code == 200 and r.json()["message"] == "Go Live is coming next"
    fid = card["facts"][0]["fact_id"]
    assert requests.patch(f"{BASE}/card/facts/{fid}", headers=owners["a"], json={"value": "$155"}, timeout=10).status_code == 200
    r = requests.post(f"{BASE}/practice/go-live", headers=owners["a"], timeout=10)
    assert r.status_code == 403 and r.json()["detail"] == "Your card changed. Retake the driving test."
    assert requests.get(f"{BASE}/practice", headers=owners["a"], timeout=30).json()["golive"]["message"] == "Your card changed. Retake the driving test."
