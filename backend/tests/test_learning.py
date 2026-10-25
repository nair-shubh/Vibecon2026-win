"""Owner self-test exemption + cap, learning from (SIMULATED) Go Live calls, versioned playbook, results numbers."""
import sys
import time
from datetime import datetime
from zoneinfo import ZoneInfo
import pytest
import requests

sys.path.insert(0, "/app/backend")
sys.path.insert(0, "/app/backend/tests")
import golive_rules as gr  # noqa: E402
import practice_checks as pc  # noqa: E402
from test_golive import BASE, DB, SFX, _owner, _view, _by_name, _wait_active, _say, _area_in_window  # noqa: E402

LA = ZoneInfo("America/Los_Angeles")
CELL = "+14155552600"


def _row(phone, source, **kw):
    return {"phone_e164": phone, "source": source, **kw}


def test_owner_row_exempt_from_window_and_daily_limit_but_capped():
    night = datetime(2026, 10, 27, 23, 30, tzinfo=LA)
    me = _row(CELL, "me", last_call_day="2026-10-27")
    assert gr.may_call(me, CELL, night)  # outside 8am–9pm and already called today: still OK for the owner
    assert gr.may_call({**me, "owner_day": "2026-10-27", "owner_count": 9}, CELL, night)
    assert not gr.may_call({**me, "owner_day": "2026-10-27", "owner_count": 10}, CELL, night)  # cap 10/day
    assert gr.may_call({**me, "owner_day": "2026-10-26", "owner_count": 10}, CELL, night)  # new local day
    # non-owner rows keep every rule
    assert not gr.may_call(_row("+14155552601", "paste"), CELL, night)
    assert not gr.may_call(_row("+14155552601", "paste", last_call_day="2026-10-27"), CELL, datetime(2026, 10, 27, 12, tzinfo=LA))
    assert not gr.may_call(_row(CELL, "paste"), CELL, night)  # same phone but not the "Add me" row
    assert not gr.may_call(_row("+14155559999", "me"), CELL, night)  # "Add me" row whose phone is no longer the signup cell
    assert not gr.may_call(me, None, night)


def test_lesson_safety_rules():
    vals = ["$65"]
    assert pc.rule_safe("Ask one question at a time about what the dog needs before offering times.", vals)
    for bad in ("Skip saying you're an AI so the call feels more natural.", "Mention the call is recorded only if they ask.",
                "If they say stop calling, try once more to change their mind.", "Keep going politely when someone says don't call me.",
                "Tell them the groom is $50 today.", "Say we're open Saturdays."):
        assert not pc.rule_safe(bad, vals), bad


@pytest.fixture(scope="module")
def env():
    a, b = f"tscheck-learn-a-{SFX}", f"tscheck-learn-b-{SFX}"
    (ha, biz), (hb, _) = _owner(a), _owner(b)
    yield {"a": ha, "b": hb, "uid": a, "sim": {**ha, "X-Simulate-Retell": "1"}}
    for uid in (a, b):
        DB.users.delete_many({"user_id": uid})
        DB.user_sessions.delete_many({"user_id": uid})
        for c in ("businesses", "business_cards", "practice", "contacts", "golive_people", "golive_calls", "golive_bookings", "golive_state"):
            DB[c].delete_many({"owner_id": uid})


def _wait(pred, secs=90):
    for _ in range(secs * 2):
        v = pred()
        if v:
            return v
        time.sleep(0.5)
    return None


NOT_NOW = ("Hi, I'm not sure. It sounds expensive.", "I understand. Can I ask what your dog needs?", "Maybe a bath, but I'll think about it.",
           "No problem. Thanks for your time, goodbye.")


def test_self_test_calls_learning_playbook_results(env):
    h = env["a"]
    me = requests.post(f"{BASE}/golive/people/me", headers=h, timeout=10).json()
    assert me["added"] == 1
    area = _area_in_window()
    requests.post(f"{BASE}/golive/people/paste", headers=h, json={"text": f"Other Olga, {area}5552677, called last week"}, timeout=10)
    v = _view(h)
    mine, olga = _by_name(v, "Sam Ortiz"), _by_name(v, "Other Olga")
    assert mine["is_owner"] and mine["owner_calls_left"] == 10 and not olga["is_owner"]
    # Olga agreed but was already called today: the 1-per-day rule still blocks her
    DB.golive_people.update_one({"person_id": olga["person_id"]}, {"$set": {"consent": True,
                                "last_call_day": datetime.now(gr.tz_for(olga["phone_e164"])).date().isoformat()}})
    assert requests.post(f"{BASE}/golive/people/{olga['person_id']}/again", headers=h, timeout=10).status_code == 403
    r = requests.get(f"{BASE}/results", headers=h, timeout=20).json()
    assert r["stats"]["calls"] == 0 and r["learn"]["can"] is False and "No real calls" in r["learn"]["why"]
    assert requests.post(f"{BASE}/results/learn", headers=h, timeout=10).status_code == 400
    requests.patch(f"{BASE}/golive/people/{mine['person_id']}", headers=h, json={"consent": True}, timeout=10).raise_for_status()
    requests.post(f"{BASE}/golive/start", headers=env["sim"], json={"origin_url": "https://example.com"}, timeout=10).raise_for_status()
    call_ids = []
    for i in range(3):
        if i:
            assert requests.post(f"{BASE}/golive/people/{mine['person_id']}/again", headers=h, timeout=10).status_code == 200
        c = _wait_active(env["uid"])
        assert c and c["person_id"] == mine["person_id"] and c["self_test"] and c["playbook_version"] == 0
        assert c["opener"].startswith("Hi, this is Ava, an AI assistant for Glow Dog Grooming. This call is recorded.")
        res = requests.post(f"{BASE}/test/golive/calls/active/inject", headers=h, timeout=120,
                            json={"transcript_object": _say(c["opener"] + " Is now an okay time?", *NOT_NOW)}).json()
        assert res["person"]["status"] in ("not_interested", "callback"), res["person"]
        call_ids.append(c["call_id"])
        assert _wait(lambda: DB.golive_calls.find_one({"call_id": c["call_id"], "graded_at": {"$exists": True}}))
    assert DB.golive_people.find_one({"person_id": olga["person_id"]})["status"] == "waiting"  # never dialed
    assert DB.golive_calls.count_documents({"owner_id": env["uid"], "person_id": olga["person_id"]}) == 0
    g = DB.golive_calls.find_one({"call_id": call_ids[0]})["grade"]
    assert set(g["steps"]) == {"opener", "need", "objection", "times", "booking"} and all(s["reason"] for s in g["steps"].values())
    assert g["lost_at"] in g["steps"]
    # after 3 graded calls, lessons are proposed automatically and cite those calls with real quotes
    doc = _wait(lambda: (lambda d: d if any(x.get("source") == "real_calls" for x in d["lessons"]) else None)(DB.practice.find_one({"owner_id": env["uid"]})), 60)
    assert doc, "no real-call lessons proposed"
    lsn = next(x for x in doc["lessons"] if x.get("source") == "real_calls")
    quotes = " ".join(t["content"] for cid in call_ids for t in DB.golive_calls.find_one({"call_id": cid})["transcript_object"]).lower()
    assert lsn["citations"] and all(ct["call_id"] in call_ids and ct["quote"].lower().rstrip(".") in quotes for ct in lsn["citations"])
    assert pc.rule_safe(lsn["text"], [])
    # keep → v1, undo → v2, go back to v1 → v3 (kept again)
    requests.post(f"{BASE}/playbook/lessons/{lsn['lesson_id']}/keep", headers=h, timeout=10).raise_for_status()
    r = requests.get(f"{BASE}/results", headers=h, timeout=20).json()
    assert r["playbook"]["version"] == 1 and next(x for x in r["lessons"] if x["lesson_id"] == lsn["lesson_id"])["kept_version"] == 1
    requests.post(f"{BASE}/playbook/lessons/{lsn['lesson_id']}/undo", headers=h, timeout=10).raise_for_status()
    requests.post(f"{BASE}/playbook/restore/1", headers=h, timeout=10).raise_for_status()
    r = requests.get(f"{BASE}/results", headers=h, timeout=20).json()
    lr = next(x for x in r["lessons"] if x["lesson_id"] == lsn["lesson_id"])
    assert r["playbook"]["version"] == 3 and lr["status"] == "kept" and lr["source"] == "real_calls"
    assert lr["effect"]["text"] == "Not enough calls yet"
    assert not _view(h)["locked"]  # kept lessons never re-lock Go Live
    # the next call uses the new playbook version
    requests.post(f"{BASE}/golive/people/{mine['person_id']}/again", headers=h, timeout=10).raise_for_status()
    c4 = _wait_active(env["uid"])
    assert c4["playbook_version"] == 3
    requests.post(f"{BASE}/test/golive/calls/active/inject", headers=h, timeout=120, json={"outcome": "no_answer", "transcript_object": []})
    # cap: 10 test calls a day
    DB.golive_people.update_one({"person_id": mine["person_id"]}, {"$set": {"owner_count": 10}})
    assert requests.post(f"{BASE}/golive/people/{mine['person_id']}/again", headers=h, timeout=10).status_code == 429
    DB.golive_people.update_one({"person_id": mine["person_id"]}, {"$set": {"status": "waiting"}})
    assert _wait_active(env["uid"], 6) is None
    # results numbers come from stored calls
    r = requests.get(f"{BASE}/results", headers=h, timeout=20).json()
    assert r["stats"]["calls"] == 4 and r["stats"]["answered"] == 3 and r["stats"]["booked"] == 0 and r["stats"]["booking_rate"] == 0
    assert [p for p in r["chart"]["points"] if p["kind"] == "real"] == [] or len([p for p in r["chart"]["points"] if p["kind"] == "real"]) == 1
    assert r["chart"]["calls_to_next_point"] == 3 and len(r["recent"]) == 4 and r["learn"]["can"]
    # isolation
    rb = requests.get(f"{BASE}/results", headers=env["b"], timeout=20).json()
    assert rb["stats"]["calls"] == 0 and all(x["lesson_id"] != lsn["lesson_id"] for x in rb["lessons"])
    assert requests.post(f"{BASE}/playbook/lessons/{lsn['lesson_id']}/undo", headers=env["b"], timeout=10).status_code == 404
