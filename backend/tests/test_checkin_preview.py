"""Check-in call (nothing open) and practice persona preview cache."""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
from card_store import new_fact  # noqa: E402
from call_questions import checkin_questions, opener  # noqa: E402
from call_merge import apply_answers  # noqa: E402
import practice_routes as pr  # noqa: E402


def _card():
    return {"facts": [new_fact("prices", "Drain cleaning", "$149", "website", "https://x.test"),
                      new_fact("hours", "Weekdays", "8am-6pm", "owner", None),
                      new_fact("service_area", "Area", "Springfield", "website", "https://x.test"),
                      new_fact("services", "Repairs", "Leak repair", "website", "https://x.test")],
            "conflicts": [], "please_confirm": [], "missing": [], "covered": [], "business_kind": {"applies": {}}}


def test_checkin_questions_and_opener():
    qs = checkin_questions(_card())
    assert [q["kind"] for q in qs] == ["checkin", "checkin", "checkin", "anything_new"]
    assert [q["section"] for q in qs[:3]] == ["prices", "hours", "service_area"]
    assert qs[-1]["text"] == "Anything changed or new since we last talked?"
    line = opener("Ava", "Bob's Pipes", checkin=True)
    assert line.startswith("Hi, this is Ava, an AI assistant for Bob's Pipes. This call is recorded.") and "check-in" in line


def test_checkin_yes_adds_nothing_and_never_overwrites_you():
    card = _card()
    qs = checkin_questions(card)
    owner = ["yep thats right", "actually weekdays are 7am-5pm now", "we now do water heaters too"]
    answers = {qs[0]["qid"]: {"status": "answered", "facts": []},
               qs[1]["qid"]: {"status": "answered", "facts": [{"section": "hours", "label": "Weekdays", "value": "7am-5pm", "evidence_quote": "weekdays are 7am-5pm now"}]},
               qs[3]["qid"]: {"status": "answered", "facts": [{"section": "services", "label": "Water heaters", "value": "Water heater installs", "evidence_quote": "we now do water heaters too"}]}}
    stats = apply_answers(card, qs, answers, owner, "call", "call_x", 2)
    assert card["please_confirm"] == []
    assert any(f["label"] == "Weekdays" and f["value"] == "8am-6pm" and f["source_type"] == "owner" for f in card["facts"])
    assert len(card["conflicts"]) == 1 and stats["conflicts"] == 1
    assert any(f["label"] == "Water heaters" and f["source_type"] == "call" for f in card["facts"])


class _Col:
    def __init__(self):
        self.docs = []

    async def find_one(self, q, proj=None):
        return next((d for d in self.docs if all(d.get(k) == v for k, v in q.items())), None)

    async def delete_many(self, q):
        self.docs = [d for d in self.docs if d.get("owner_id") != q["owner_id"]]

    async def insert_one(self, d):
        self.docs.append(d)


def test_preview_cached_per_card_version_and_hidden_on_failure(monkeypatch):
    calls = {"n": 0}
    card = {"version": 3}

    async def gen(*a, **k):
        calls["n"] += 1
        if calls["n"] == 3:
            raise ValueError("boom")
        return "plumber", [{"name": "Dana R.", "type": "price_shopper", "type_label": "Price shopper", "wants": "Cheapest drain fix"}], []

    async def biz(u):
        return {"business_id": "b1", "business_name": "X"}

    async def get_card(*a):
        return card

    class DB:
        practice_previews = _Col()
    monkeypatch.setattr(pr, "db", DB)
    monkeypatch.setattr(pr, "get_business", biz)
    monkeypatch.setattr(pr, "get_card", get_card)
    monkeypatch.setattr(pr.pa, "generate_customers", gen)
    u = {"user_id": "u1"}
    a = asyncio.run(pr.practice_preview(u))
    b = asyncio.run(pr.practice_preview(u))
    assert a == b and calls["n"] == 1 and a["customers"][0]["type_label"] == "Price shopper"
    card["version"] = 4
    asyncio.run(pr.practice_preview(u))
    assert calls["n"] == 2
    card["version"] = 5
    assert asyncio.run(pr.practice_preview(u)) == {"customers": []}
