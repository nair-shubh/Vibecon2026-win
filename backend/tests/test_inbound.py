"""Incoming calls: SIGNED simulated Retell payloads only. Never touches the live number's inbound config."""
import os
import sys
import json
import time
import pytest
import requests

sys.path.insert(0, "/app/backend")
sys.path.insert(0, "/app/backend/tests")
from dotenv import load_dotenv  # noqa: E402
load_dotenv("/app/backend/.env")
import inbound  # noqa: E402
import golive_rules as gr  # noqa: E402
from test_golive import BASE, DB, SFX, _owner, _area_in_window  # noqa: E402

pytestmark = pytest.mark.skipif(not os.environ.get("RETELL_API_KEY"), reason="signing needs the Retell key")


def _post(path, body, sig=True, ts=None, extra=None):
    raw = json.dumps(body).encode()
    h = {"Content-Type": "application/json", **(extra or {})}
    if sig:
        h["x-retell-signature"] = inbound.sign(raw, ts)
    return requests.post(f"{BASE}{path}", data=raw, headers=h, timeout=60)


def _tool(name, call_id, from_number, args=None, meta=None):
    r = _post(f"/retell/tools/{name}", {"name": name, "args": args or {}, "call": {"call_id": call_id, "from_number": from_number,
                                                                                    "direction": "inbound", "metadata": meta or {}}})
    assert r.status_code == 200, r.text
    return r.json()["result"]


@pytest.fixture(scope="module")
def env():
    a, b = f"tscheck-in-a-{SFX}", f"tscheck-in-b-{SFX}"
    (ha, _), (hb, _) = _owner(a), _owner(b)
    DB.businesses.update_one({"owner_id": a}, {"$set": {"business_name": f"Sunny Paws {SFX}"}})
    DB.businesses.update_one({"owner_id": b}, {"$set": {"business_name": f"Brightline Bikes {SFX}"}})
    for uid in (a, b):  # the card fingerprint includes the name: re-stamp the passed test
        import practice_routes as pr
        DB.practice.update_one({"owner_id": uid}, {"$set": {"runs.0.card_fp": pr.fingerprint(DB.business_cards.find_one({"owner_id": uid}))}})
    area = _area_in_window()
    yield {"a": a, "b": b, "ha": ha, "hb": hb, "area": area}
    for uid in (a, b):
        DB.users.delete_many({"user_id": uid})
        DB.user_sessions.delete_many({"user_id": uid})
        for c in ("businesses", "business_cards", "practice", "contacts", "golive_people", "golive_calls", "golive_bookings", "golive_state"):
            DB[c].delete_many({"owner_id": uid})
    DB.inbound_sessions.delete_many({"retell_call_id": {"$regex": f"^tsin_{SFX}"}})


def test_signature_required(env):
    body = {"call_inbound": {"from_number": "+14155550000", "to_number": "+14155550001"}}
    assert _post("/retell/inbound", body, sig=False).status_code == 401
    assert _post("/retell/inbound", body, ts=int(time.time() * 1000) - 10 * 60 * 1000).status_code == 401  # too old
    raw = json.dumps(body).encode()
    bad = requests.post(f"{BASE}/retell/inbound", data=raw, headers={"x-retell-signature": inbound.sign(raw + b" "), "Content-Type": "application/json"}, timeout=10)
    assert bad.status_code == 401
    assert _post("/retell/tools/check_times", {"args": {}, "call": {}}, sig=False).status_code == 401
    assert _post("/retell/events", {"event": "call_started", "call": {}}, sig=False).status_code == 401


def test_known_unknown_and_most_recent_business(env):
    area = env["area"]
    known, shared, stranger = f"+1{area}5552681", f"+1{area}5552682", f"+1{area}5552683"
    requests.post(f"{BASE}/golive/people/paste", headers=env["ha"], json={"text": f"Kim Known, {known}, asked about a bath\nSam Shared, {shared}, x"}, timeout=10)
    requests.post(f"{BASE}/golive/people/paste", headers=env["hb"], json={"text": f"Sam Shared, {shared}, bike tune"}, timeout=10)
    r = _post("/retell/inbound", {"event": "call_inbound", "call_inbound": {"from_number": known, "to_number": "+1"}}).json()["call_inbound"]
    v = r["dynamic_variables"]
    assert v["mode"] == "known" and v["caller_name"] == "Kim Known" and v["opener"] == f"Hi, this is Ava, an AI assistant for Sunny Paws {SFX}. This call is recorded."
    assert r["metadata"]["owner_id"] == env["a"] and "Full groom" in v["card_facts"]
    pb = DB.golive_people.find_one({"owner_id": env["b"], "phone_e164": shared})
    DB.golive_calls.insert_one({"call_id": f"gl_tsin_{SFX}", "owner_id": env["b"], "person_id": pb["person_id"], "active": False, "status": "done",
                                "created_at": "2099-01-01T00:00:00+00:00", "outcome": "not_interested", "ended_at": "2099-01-01T00:00:00+00:00"})
    r = _post("/retell/inbound", {"call_inbound": {"from_number": shared}}).json()["call_inbound"]
    assert r["metadata"]["owner_id"] == env["b"] and r["dynamic_variables"]["business_name"] == f"Brightline Bikes {SFX}"
    r = _post("/retell/inbound", {"call_inbound": {"from_number": stranger}}).json()["call_inbound"]
    assert r["dynamic_variables"]["mode"] == "unknown" and r["dynamic_variables"]["opener"] == inbound.NEUTRAL_OPENER and r["metadata"]["owner_id"] is None
    assert "AI assistant" in inbound.NEUTRAL_OPENER and "recorded" in inbound.NEUTRAL_OPENER
    DB.golive_calls.delete_many({"call_id": f"gl_tsin_{SFX}"})


def test_tools_book_move_cancel_consent_stop_and_logged_call(env):
    area = env["area"]
    stranger, other = f"+1{area}5552684", f"+1{area}5552685"
    c1, c2 = f"tsin_{SFX}_1", f"tsin_{SFX}_2"
    assert "couldn't find" in _tool("check_times", c1, stranger)[:0] + _tool("identify_business", c1, stranger, {"business_name": "Nope Nothing Inc"})
    found = _tool("identify_business", c1, stranger, {"business_name": f"sunny paws {SFX}"})
    assert found.startswith(f"Found it. You answer for Sunny Paws {SFX}")
    times = _tool("check_times", c1, stranger)
    first = times.split("Open times: ")[1].split("; ")[0]
    assert _tool("book_time", c1, stranger, {"time": first, "caller_name": "Nia New"}) == f"Booked {first}."
    # a second caller can't take the same slot
    _tool("identify_business", c2, other, {"business_name": f"Sunny Paws {SFX}"})
    assert "just taken" in _tool("book_time", c2, other, {"time": first, "caller_name": "Otto Other"}) or "isn't open" in _tool("book_time", c2, other, {"time": first})
    second = times.split("Open times: ")[1].split("; ")[1]
    assert _tool("move_booking", c1, stranger, {"time": second}) == f"Moved to {second}."
    assert DB.golive_bookings.count_documents({"owner_id": env["a"], "name": "Nia New"}) == 1
    assert "no open payment link" in _tool("resend_payment_link", c1, stranger)
    assert _tool("save_caller", c1, stranger, {"name": "Nia New", "need": "bath for a poodle", "ok_to_call_back": "yes", "their_words": "Yes, that's fine, call me back"}) == "Saved."
    nia = DB.golive_people.find_one({"owner_id": env["a"], "phone_e164": stranger})
    assert nia["source"] == "inbound" and nia["consent"] and nia["consent_quote"] and nia["consent_at"]
    # Otto: said no to call-backs → not agreed
    _tool("save_caller", c2, other, {"name": "Otto Other", "need": "price", "ok_to_call_back": "no", "their_words": "No thanks"})
    assert DB.golive_people.find_one({"owner_id": env["a"], "phone_e164": other})["consent"] is False
    # call events log the incoming call like outgoing ones; simulated finish
    sim = {"X-Simulate-Retell": "1"}
    assert _post("/retell/events", {"event": "call_started", "call": {"call_id": c1, "direction": "inbound", "from_number": stranger}}, extra=sim).status_code == 200
    gl = DB.golive_calls.find_one({"retell_call_id": c1})
    assert gl and gl["direction"] == "inbound" and gl["owner_id"] == env["a"] and gl["inbound_open"]
    t = [{"role": "agent", "content": gl["opener"]}, {"role": "user", "content": f"Hi, I'm Nia. I'd like a bath for my poodle, {first} please."},
         {"role": "agent", "content": f"Booked. Actually I moved you to {second}. Is it OK if we call you back about this?"},
         {"role": "user", "content": "Yes, that's fine, call me back."}, {"role": "agent", "content": "Thanks, bye."}]
    r = requests.post(f"{BASE}/test/inbound/calls/{c1}/inject", headers=env["ha"], json={"transcript_object": t}, timeout=120).json()
    assert r["call"]["outcome"] == "booked" and r["person"]["status"] == "booked" and r["person"]["consent"] is True, r
    assert DB.golive_bookings.count_documents({"owner_id": env["a"], "name": "Nia New"}) == 1  # not booked twice
    # consent words not actually said on the call → consent removed
    _post("/retell/events", {"event": "call_started", "call": {"call_id": c2, "direction": "inbound", "from_number": other}}, extra=sim)
    _tool("save_caller", c2, other, {"name": "Otto Other", "need": "price", "ok_to_call_back": "yes", "their_words": "sure call me anytime"})
    t2 = [{"role": "agent", "content": "Hi"}, {"role": "user", "content": "How much is a groom? Ok bye."}]
    r = requests.post(f"{BASE}/test/inbound/calls/{c2}/inject", headers=env["ha"], json={"transcript_object": t2}, timeout=120).json()
    assert r["person"]["consent"] is False
    # stop → Do Not Call forever
    assert "never be called again" in _tool("stop_calling", c2, other)
    assert DB.golive_people.find_one({"owner_id": env["a"], "phone_e164": other})["dnc"] is True
    assert _tool("cancel_booking", c1, stranger).startswith("Cancelled")
    res = requests.get(f"{BASE}/results", headers=env["ha"], timeout=20).json()
    assert any(c["direction"] == "inbound" for c in res["recent"]) and res["stats"]["calls"] >= 2
    assert all(c["direction"] != "inbound" for c in requests.get(f"{BASE}/results", headers=env["hb"], timeout=20).json()["recent"])  # isolation


def test_tests_cannot_change_shared_number(env):
    before = DB.retell_config.find_one({"key": "inbound:connected"}, {"_id": 0})
    assert requests.post(f"{BASE}/golive/incoming/connect", headers=env["ha"], timeout=10).status_code == 403
    assert DB.retell_config.find_one({"key": "inbound:connected"}, {"_id": 0}) == before
    assert gr.slot_label("2026-10-27T09:00") == "Tue Oct 27, 9am"
