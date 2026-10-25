"""Practice test owners (is_test, fictional numbers). Usage: python tests/practice_fixtures.py [valiq|plumb|all]
- valiq: READ-ONLY copy of the real ValiqAI card (user_2572d91699a5) into a test owner, confirmed.
- plumb: a plumbing card built by a real study of TXT fixture files, then confirmed."""
import os
import sys
import time
from datetime import datetime, timedelta, timezone
import requests

sys.path.insert(0, os.path.dirname(__file__))
from paid_plan import DB, mark_paid  # noqa: E402

BASE = os.environ.get("API", "http://localhost:8001/api")
REAL = "user_2572d91699a5"
OWNERS = {"valiq": ("test-practice-valiq", "test_session_practice_valiq", "+14085550188"),
          "plumb": ("test-practice-plumb", "test_session_practice_plumb", "+14085550187")}
PLUMB_FILES = {
    "services_and_prices.txt": """Rivera Plumbing & Drain - Services and prices (2026)
Drain cleaning (kitchen or bathroom sink): $149
Main sewer line clearing: $289
Water heater flush: $119
Tank water heater install (40-50 gal, standard): from $1,650
Toilet repair: $129 plus parts
Leak detection: $199
Service call / diagnostic fee: $79, waived if you book the repair
After-hours and weekend surcharge: +$95
""",
    "about_us.txt": """About Rivera Plumbing & Drain
Family-owned plumbing company serving San Jose, Santa Clara, Campbell and Cupertino.
Hours: Monday to Friday 7am to 6pm, Saturday 8am to 2pm. Closed Sunday.
Emergency calls for burst pipes and sewage backups are answered 24/7 for the after-hours surcharge.
Warranty: 1 year on all labor; manufacturer warranty on parts.
We take credit cards, checks and Zelle. Licensed and insured, CA license #998877.
We do not do gas line work or septic tanks.
""",
}


def _owner(key: str) -> dict:
    uid, tok, phone = OWNERS[key]
    now = datetime.now(timezone.utc)
    DB.users.update_one({"user_id": uid}, {"$set": {"user_id": uid, "email": f"{uid}@example.com", "name": f"Test {key}",
                                                    "picture": None, "is_test": True, "updated_at": now},
                                           "$setOnInsert": {"created_at": now}}, upsert=True)
    DB.user_sessions.update_one({"session_token": tok}, {"$set": {"session_token": tok, "user_id": uid,
                                                                  "expires_at": now + timedelta(days=60), "created_at": now}}, upsert=True)
    for c in ("businesses", "business_files", "business_cards", "study_runs", "study_sources", "teaching_calls", "practice"):
        DB[c].delete_many({"owner_id": uid})
    h = {"Authorization": f"Bearer {tok}"}
    requests.get(f"{BASE}/onboarding", headers=h, timeout=10).raise_for_status()
    return {"uid": uid, "h": h, "phone": phone}


def valiq():
    o = _owner("valiq")
    real_b = DB.businesses.find_one({"owner_id": REAL}, {"_id": 0})
    real_c = DB.business_cards.find_one({"owner_id": REAL}, {"_id": 0})
    keep = ("business_name", "assistant_name", "owner_name", "voice_preset_id", "website")
    DB.businesses.update_one({"owner_id": o["uid"]}, {"$set": {**{k: real_b.get(k) for k in keep}, "cell_phone_e164": o["phone"],
                                                               "onboarding_completed_at": datetime.now(timezone.utc).isoformat()}})
    mark_paid(BASE, o["h"])
    biz = DB.businesses.find_one({"owner_id": o["uid"]})
    copy = {k: v for k, v in real_c.items() if k not in ("card_id", "owner_id", "business_id")}
    copy.update(card_id=f"card_{o['uid']}", owner_id=o["uid"], business_id=biz["business_id"], conflicts=[], please_confirm=[],
                confirmed_at=datetime.now(timezone.utc).isoformat())
    DB.business_cards.insert_one(copy)
    print("valiq:", o["uid"], "facts", len(copy["facts"]))


def plumb():
    o = _owner("plumb")
    requests.put(f"{BASE}/business/details", headers=o["h"], json={"owner_name": "Dana Rivera", "business_name": "Rivera Plumbing & Drain",
                 "cell_phone": "(408) 555-0187", "website": "example.com", "final": True}).raise_for_status()
    for name, text in PLUMB_FILES.items():
        requests.post(f"{BASE}/files", headers=o["h"], files={"file": (name, text.encode())}).raise_for_status()
    mark_paid(BASE, o["h"])
    requests.post(f"{BASE}/onboarding/complete", headers=o["h"]).raise_for_status()
    t0 = time.time()
    while requests.get(f"{BASE}/study/current", headers=o["h"]).json()["run"]["active"]:
        time.sleep(2)
    card = requests.get(f"{BASE}/card", headers=o["h"]).json()["card"]
    DB.business_cards.update_one({"owner_id": o["uid"]}, {"$set": {"conflicts": [], "please_confirm": [],
                                                                   "confirmed_at": datetime.now(timezone.utc).isoformat()}})
    print("plumb:", o["uid"], "facts", len(card["facts"]), "study", round(time.time() - t0), "s")


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    if which in ("valiq", "all"):
        valiq()
    if which in ("plumb", "all"):
        plumb()
