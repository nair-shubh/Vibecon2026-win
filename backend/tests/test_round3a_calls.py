"""Fix round 3a (JRN-70..77): repeat teaching calls, simulated only (X-Simulate-Retell + inject). Uses owners A and B."""
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
import requests
import pytest
from pymongo import MongoClient

sys.path.insert(0, "/app/backend")
from card_store import new_fact, new_id, fkey  # noqa: E402
from call_merge import apply_answers, spoken_digits, _grounded  # noqa: E402
from call_questions import build_questions, disclosure  # noqa: E402

BASE = os.environ.get("API", "http://localhost:8001/api")
SFX = uuid.uuid4().hex[:8]
B, A = f"r3a-owner-{SFX}", f"r3a-other-{SFX}"
HB = {"Authorization": f"Bearer r3a-tok-b-{SFX}"}
HA = {"Authorization": f"Bearer r3a-tok-a-{SFX}"}
SIM = {**HB, "X-Simulate-Retell": "1"}
DB = MongoClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017"))[os.environ.get("DB_NAME", "test_database")]
COLLS = ["businesses", "business_files", "contacts", "contact_imports", "payment_transactions", "flagged_rows",
         "business_cards", "study_runs", "study_sources", "teaching_calls"]
FIRST = "Hi, this is Ava, an AI assistant for Brightside Cleaning. This call is recorded."
S = {}


def _reset(owner):
    for c in COLLS:
        DB[c].delete_many({"owner_id": owner})


def _users(create):
    for uid, h in ((B, HB), (A, HA)):
        DB.users.delete_many({"user_id": uid})
        DB.user_sessions.delete_many({"user_id": uid})
        if create:
            now = datetime.now(timezone.utc)
            DB.users.insert_one({"user_id": uid, "email": f"{uid}@example.com", "name": "Dana Test", "picture": None, "created_at": now, "updated_at": now})
            DB.user_sessions.insert_one({"session_token": h["Authorization"][7:], "user_id": uid,
                                         "expires_at": now + timedelta(days=1), "created_at": now})


def _seed():
    _users(True)
    requests.get(f"{BASE}/onboarding", headers=HB, timeout=10).raise_for_status()
    DB.businesses.update_one({"owner_id": B}, {"$set": {
        "business_name": "Brightside Cleaning", "assistant_name": "Ava", "owner_name": "Dana Test", "cell_phone_e164": "+14085550199",
        "voice_preset_id": "friendly_calm", "onboarding_completed_at": datetime.now(timezone.utc).isoformat()}})
    biz = DB.businesses.find_one({"owner_id": B})
    opt = lambda v, st, ref: {"option_id": new_id("opt"), "value": v, "source_type": st, "source_ref": ref, "evidence_quote": v, "fact_id": None}
    DB.business_cards.insert_one({
        "card_id": new_id("card"), "owner_id": B, "business_id": biz["business_id"], "dismissed": [], "please_confirm": [],
        "facts": [new_fact("prices", "Standard clean", "$120", "website", "https://example.com/pricing", "Standard clean $120"),
                  new_fact("service_area", "Areas served", "Oakland and Berkeley", "website", "https://example.com/", "Oakland and Berkeley")],
        "conflicts": [{"conflict_id": new_id("conf"), "section": "fees", "label": "Trip fee",
                       "options": [opt("$49", "website", "https://example.com/"), opt("$59", "file", "rates.pdf")]}],
        "missing": [{"missing_id": new_id("miss"), "section": "hours", "label": "Working hours", "text": "No hours listed"},
                    {"missing_id": new_id("miss"), "section": "warranty", "label": "Warranty", "text": "No warranty listed"},
                    {"missing_id": new_id("miss"), "section": "other", "label": "Payment methods", "text": "No payment methods listed"}],
        "confirmed_at": None, "last_run_id": None, "studied_at": None, "version": 0,
        "created_at": datetime.now(timezone.utc).isoformat(), "updated_at": datetime.now(timezone.utc).isoformat()})


def _start():
    r = requests.post(f"{BASE}/calls/start", headers=SIM, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()


def _inject(call_id, turns):
    t = [{"role": "agent" if i % 2 == 0 else "user", "content": x} for i, x in enumerate(turns)]
    r = requests.post(f"{BASE}/test/calls/{call_id}/inject", headers=HB, json={"outcome": "completed", "transcript_object": t}, timeout=240)
    assert r.status_code == 200, r.text
    return r.json()["call"], t


def _card():
    return requests.get(f"{BASE}/card", headers=HB, timeout=15).json()["card"]


def _hours(card):
    return [f for f in card["facts"] if f["section"] == "hours"]


@pytest.fixture(scope="module", autouse=True)
def calls():
    _seed()
    c1 = _start()
    kinds = [q["kind"] for q in c1["questions"]]
    assert kinds[0] == "conflict" and "check_prices" in kinds and "say_no" in kinds, kinds
    assert c1["opener"] == FIRST + " Do you have about five minutes for a few quick questions?"
    S["c1"], S["t1"] = _inject(c1["call_id"], [
        c1["opener"], "Yes, go ahead.",
        "For Trip fee, I found $49 on your website and $59 in rates.pdf. Which one is right?", "The trip fee is fifty nine dollars.",
        "What are your working hours?", "We're open from eight in the morning to six at night, Monday to Saturday.",
        "Quick check on your main prices. I have Standard clean: $120. Is that right?", "Yes, that's right.",
        "Quick check on where you work. I have Oakland and Berkeley. Is that right?", "Yes, correct.",
        "Do you take emergency or after-hours jobs?", "No, we don't do emergency jobs.",
        "Is there anything I should never promise a customer?", "Never promise same day service.",
        "What usually makes customers say no?", "Usually the price feels too high.",
        "Thanks, that's everything for today. Bye!", "Bye."])
    # JRN-72: owner fills a Missing item on the website between calls
    pay = next(m for m in _card()["missing"] if m["label"] == "Payment methods")
    r = requests.post(f"{BASE}/card/missing/{pay['missing_id']}/fill", headers=HB, json={"value": "Cash and card"}, timeout=15)
    assert r.status_code == 200, r.text
    S["hours_after_1"] = _hours(_card())
    c2 = _start()
    S["c2_start"] = c2
    S["c2"], S["t2"] = _inject(c2["call_id"], [
        c2["opener"], "Sure.", "Is there a warranty I should tell customers about?", "We give a one year warranty on all our work.",
        "Great, that's all. Thanks!", "Thanks, bye."])
    yield
    _reset(B)
    _reset(A)
    _users(False)


def test_root_cause_spoken_numbers_ground():
    assert spoken_digits("we're open twenty hours") == "we're open 20 hours"
    assert spoken_digits("twenty four hours, fifty dollars, one hundred and fifty") == "24 hours, 50 dollars, 150"
    lines = ["i'm only open twenty hours."]
    assert _grounded({"value": "Open 20 hours", "evidence_quote": "I'm only open twenty hours"}, lines)
    assert not _grounded({"value": "Open 24 hours", "evidence_quote": "I'm only open twenty hours"}, lines)


def test_call1_hours_saved():
    h = S["hours_after_1"]
    assert h and h[0]["source_type"] == "call" and "8" in h[0]["value"] and "6" in h[0]["value"], h
    assert S["c1"]["number"] == 1


def test_jrn70_call2_skips_answered_and_has_context():
    qs = S["c2_start"]["questions"]
    assert [q["label"] for q in qs] == ["Warranty"], qs
    ctx = S["c2_start"]["context"]
    assert "Call 1" in ctx["previous_calls"] and "trip fee" in ctx["previous_calls"].lower()
    assert S["hours_after_1"][0]["value"] in ctx["card_summary"] and "$120" in ctx["card_summary"]


def test_jrn71_opener_disclosure_then_welcome_back():
    o = S["c2_start"]["opener"]
    assert o.startswith(FIRST + " Welcome back. Last time we covered "), o
    assert "I just have 1 quick thing left." in o


def test_jrn72_website_edit_not_reasked_and_used():
    assert all(q["label"] != "Payment methods" for q in S["c2_start"]["questions"])
    assert "Cash and card" in S["c2_start"]["context"]["card_summary"]


def test_jrn73_all_caught_up_no_call():
    card = DB.business_cards.find_one({"owner_id": B})
    assert build_questions(card) == [] or all(q["kind"] in ("confirm", "missing") for q in build_questions(card))
    DB.business_cards.update_one({"owner_id": B}, {"$set": {"missing": [], "conflicts": [], "please_confirm": []}})
    st = requests.get(f"{BASE}/calls/state", headers=HB, timeout=10).json()
    assert st["remaining"] == 0
    n = DB.teaching_calls.count_documents({"owner_id": B})
    r = requests.post(f"{BASE}/calls/start", headers=SIM, timeout=15)
    assert r.status_code == 409 and r.json()["detail"] == "All caught up. Nothing left to ask."
    assert DB.teaching_calls.count_documents({"owner_id": B}) == n


def test_jrn74_history_keeps_both_calls():
    card = _card()
    assert _hours(card) and _hours(card)[0]["fact_id"] == S["hours_after_1"][0]["fact_id"]
    assert any(f["section"] == "warranty" and f["source_ref"] == S["c2"]["call_id"] for f in card["facts"])
    calls = requests.get(f"{BASE}/calls/history", headers=HB, timeout=10).json()["calls"]
    by_no = {c["number"]: c for c in calls if c.get("number")}
    assert set(by_no) == {1, 2}
    assert by_no[1]["transcript_object"] == S["t1"] and by_no[2]["transcript_object"] == S["t2"]
    assert by_no[1]["created_at"] != by_no[2]["created_at"]
    assert any(x["section"] == "hours" for x in by_no[1]["merge"]["learned"])
    assert any(x["section"] == "warranty" for x in by_no[2]["merge"]["learned"])


def test_jrn75_later_call_updates_with_tag():
    old = new_fact("hours", "Working hours", "Open 20 hours a day", "call", "call_one", "open twenty hours a day")
    keep = new_fact("other", "Never promise", "Same day service", "call", "call_one", "never promise same day service")
    card = {"facts": [old, keep], "conflicts": [], "missing": [], "please_confirm": [], "dismissed": []}
    q = [{"qid": "q1", "kind": "confirm", "section": "hours", "label": "Working hours", "text": "Hours?", "key": fkey("hours", "Working hours")}]
    ans = {"q1": {"qid": "q1", "status": "answered", "facts": [{"section": "hours", "label": "Working hours", "value": "Open 18 hours a day",
                                                               "evidence_quote": "now we're open eighteen hours a day"}]}}
    apply_answers(card, q, ans, ["actually now we're open eighteen hours a day"], "call", "call_two", 2)
    hours = [f for f in card["facts"] if f["section"] == "hours"]
    assert len(hours) == 1 and hours[0]["value"] == "Open 18 hours a day"
    assert hours[0]["updated_on_call"] == 2 and hours[0]["previous_value"] == "Open 20 hours a day"
    assert keep in card["facts"]


def test_jrn76_unmentioned_call1_fact_unchanged():
    after = [f for f in _card()["facts"] if f["fact_id"] == S["hours_after_1"][0]["fact_id"]]
    assert after == S["hours_after_1"]


def test_jrn77_cross_owner_history_denied():
    hist = requests.get(f"{BASE}/calls/history", headers=HA, timeout=10).json()["calls"]
    assert all(c["call_id"] not in (S["c1"]["call_id"], S["c2"]["call_id"]) for c in hist)
    assert requests.get(f"{BASE}/calls/{S['c1']['call_id']}", headers=HA, timeout=10).status_code == 404
    assert requests.get(f"{BASE}/calls/{S['c1']['call_id']}/recording", headers=HA, timeout=10).status_code == 404


def test_disclosure_unchanged():
    assert disclosure("Ava", "Brightside Cleaning") == FIRST
