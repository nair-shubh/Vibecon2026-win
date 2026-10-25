"""Card re-check against teaching calls: deterministic apply rules (injected Claude output) + one live Claude run via the test hook.
No real calls. Go Live customer calls are never read."""
import asyncio
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
import requests

sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv  # noqa: E402
load_dotenv("/app/backend/.env")
from card_store import new_fact  # noqa: E402
import card_recheck as cr  # noqa: E402
from test_golive import DB  # noqa: E402

BASE = os.environ["PUBLIC_BASE_URL"].rstrip("/") + "/api"
CALLS = [{"call_id": "call_a", "number": 1, "owner": ["Twenty four hours.", "Sorry. I wanna change really quickly. I'm only open twenty hours.",
                                                       "Uh, no. Not yet. But they can contact me if they have any questions."]},
         {"call_id": "call_b", "number": 2, "owner": ["There's an email and then an actual contact page on the website."]}]


def _card():
    return {"facts": [new_fact("fees", "Emergencies or after-hours work", "Extra $50 after hours", "call", "call_a", "fifty dollars"),
                      new_fact("prices", "Pricing", "$99 a month", "owner")],
            "please_confirm": [{"pc_id": "pc1", "section": "hours", "label": "Support hours", "question": "Support hours?"},
                               {"pc_id": "pc2", "section": "fees", "label": "Emergencies", "question": "After hours?"}],
            "missing": [{"missing_id": "m1", "section": "warranty", "label": "Guarantee", "text": "No guarantee listed"},
                        {"missing_id": "m2", "section": "service_area", "label": "Service area", "text": "No service area listed"},
                        {"missing_id": "m3", "section": "faqs", "label": "FAQs", "text": "No FAQs listed"},
                        {"missing_id": "m4", "section": "contact", "label": "Contact details", "text": "No contact details"},
                        {"missing_id": "m5", "section": "prices", "label": "Pricing", "text": "No pricing"}],
            "conflicts": [], "dismissed": []}


def _run(card, results):
    items = cr.open_items(card)
    ref = {it["ref"]: it["id"] for it in items}
    return cr.apply_recheck(card, items, [{**r, "id": ref[r["ref"]]} for r in results], CALLS)


def test_not_yet_and_contact_me_answers_become_call_tagged_facts():
    card = _card()
    s = _run(card, [{"ref": "m1", "status": "answered", "call": 1, "value": "No guarantee yet; customers can contact the owner",
                     "evidence_quote": "Uh, no. Not yet. But they can contact me if they have any questions."},
                    {"ref": "m4", "status": "answered", "call": 2, "value": "Email or the contact page on the website",
                     "evidence_quote": "There's an email and then an actual contact page on the website."}])
    new = {f["label"]: f for f in card["facts"] if f.get("call_no")}
    assert new["Guarantee"]["call_no"] == 1 and new["Guarantee"]["evidence_quote"].startswith("Uh, no. Not yet")
    assert new["Contact details"]["call_no"] == 2 and new["Contact details"]["source_ref"] == "call_b"
    assert {m["missing_id"] for m in card["missing"]} == {"m2", "m3", "m5"} and s["value_changed"]


def test_existing_fact_closes_item_without_duplicate():
    card = _card()
    fid = card["facts"][0]["fact_id"]
    s = _run(card, [{"ref": "pc2", "status": "on_card", "fact_id": fid}])
    assert [p["pc_id"] for p in card["please_confirm"]] == ["pc1"] and len(card["facts"]) == 2 and not s["value_changed"]
    assert card["facts"][0]["call_no"] == 1  # existing call facts get their Call N tag


def test_latest_answer_24_then_20_spoken_numbers_grounded():
    card = _card()
    _run(card, [{"ref": "pc1", "status": "answered", "call": 1, "value": "Open 20 hours",
                 "evidence_quote": "Sorry. I wanna change really quickly. I'm only open twenty hours."}])
    hours = next(f for f in card["facts"] if f["section"] == "hours")
    assert hours["value"] == "Open 20 hours" and not card["please_confirm"][1:] and card["please_confirm"][0]["pc_id"] == "pc2"


def test_non_fitting_dropped_no_quote_stays_open_and_you_fact_not_overwritten():
    card = _card()
    s = _run(card, [{"ref": "m2", "status": "not_applicable"},
                    {"ref": "m3", "status": "answered", "call": 1, "value": "We answer FAQs by email", "evidence_quote": "We answer FAQs by email."},
                    {"ref": "pc1", "status": "answered", "call": 1, "value": "Open 24 hours", "evidence_quote": "Twenty four hours."[:3]},
                    {"ref": "m5", "status": "answered", "call": 2, "value": "Contact page for pricing",
                     "evidence_quote": "There's an email and then an actual contact page on the website."}])
    assert s["dropped"] == ["Service area"] and set(s["ungrounded"]) == {"FAQs", "Support hours"}
    assert {m["missing_id"] for m in card["missing"]} >= {"m3"} and any(p["pc_id"] == "pc1" for p in card["please_confirm"])
    assert next(f for f in card["facts"] if f["label"] == "Pricing")["value"] == "$99 a month"  # "You" fact untouched
    assert card["conflicts"] and card["conflicts"][0]["label"] == "Pricing"


def test_customer_calls_never_close_items():
    uid = f"tscheck-rc-{uuid.uuid4().hex[:6]}"
    DB.golive_calls.insert_one({"owner_id": uid, "call_id": "gl1", "number": 1,
                                "transcript_object": [{"role": "user", "content": "You're open twenty hours and there's no guarantee."}]})
    try:
        async def go():
            import core
            from motor.motor_asyncio import AsyncIOMotorClient
            core.db = cr.db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
            return await cr.teaching_calls(uid)
        assert asyncio.run(go()) == []
    finally:
        DB.golive_calls.delete_many({"owner_id": uid})


def test_live_recheck_via_hook_latest_answer_and_contact():
    uid, tok, now = f"tscheck-rcl-{uuid.uuid4().hex[:6]}", f"tok-{uuid.uuid4().hex}", datetime.now(timezone.utc)
    DB.users.insert_one({"user_id": uid, "email": f"{uid}@example.com", "name": "RC", "is_test": True, "created_at": now, "updated_at": now})
    DB.user_sessions.insert_one({"session_token": tok, "user_id": uid, "expires_at": now + timedelta(hours=1), "created_at": now})
    h = {"Authorization": f"Bearer {tok}"}
    try:
        requests.get(f"{BASE}/onboarding", headers=h, timeout=15).raise_for_status()
        biz = DB.businesses.find_one_and_update({"owner_id": uid}, {"$set": {"business_name": "Brightline Web Tools", "assistant_name": "Ava"}})
        card = {**_card(), "card_id": f"card_{uid}", "owner_id": uid, "business_id": biz["business_id"], "version": 1, "confirmed_at": None}
        card["facts"] = [new_fact("services", "Product", "Online website analytics software", "website", "https://x.test")]
        DB.business_cards.delete_many({"owner_id": uid})
        DB.business_cards.insert_one(card)
        tr = [{"role": "agent", "content": "When can customers reach support?"}, {"role": "user", "content": "Twenty four hours."},
              {"role": "agent", "content": "Got it."}, {"role": "user", "content": "Sorry, I wanna change that. I'm only open twenty hours."},
              {"role": "agent", "content": "Any guarantee?"}, {"role": "user", "content": "Uh, no. Not yet. But they can contact me if they have any questions."}]
        DB.teaching_calls.insert_one({"call_id": f"call_{uid}", "owner_id": uid, "business_id": biz["business_id"], "number": 1,
                                      "status": "completed", "active": False, "transcript_object": tr, "created_at": now.isoformat()})
        r = requests.post(f"{BASE}/test/card/recheck", headers=h, timeout=120)
        assert r.status_code == 200, r.text
        c = r.json()["card"]
        hours = [f for f in c["facts"] if f["section"] == "hours"]
        assert hours and "20" in hours[0]["value"] and "24" not in hours[0]["value"] and hours[0]["call_no"] == 1
        assert any(f["section"] == "warranty" and f["call_no"] == 1 for f in c["facts"])
        assert not any(p["label"] == "Support hours" for p in c["please_confirm"])
        assert not any(m["label"] == "Service area" for m in c["missing"])  # software sold online: dropped
        # idempotent: a second run adds nothing
        again = requests.post(f"{BASE}/test/card/recheck", headers=h, timeout=120).json()
        assert len(again["card"]["facts"]) == len(c["facts"])
    finally:
        for col in ("users", "user_sessions"):
            DB[col].delete_many({"user_id": uid})
        for col in ("businesses", "business_cards", "teaching_calls"):
            DB[col].delete_many({"owner_id": uid})
