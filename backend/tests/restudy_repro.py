"""Repro: wrong website -> study starts -> owner changes website 2-5s later (Settings autosave or Continue). No calls.
Usage: python tests/restudy_repro.py [autosave|final]"""
import os
import sys
import time
from datetime import datetime, timedelta, timezone
import requests

sys.path.insert(0, os.path.dirname(__file__))
from paid_plan import DB, mark_paid  # noqa: E402

BASE = os.environ.get("API", "http://localhost:8001/api")
PUB = os.environ["PUBLIC_BASE_URL"].rstrip("/")
SITE_A = "valiqai.com"
SITE_B = f"{PUB}/api/demo-site/mikes-plumbing/"


def owner(tag: str) -> dict:
    uid, tok = f"test-restudy-{tag}", f"test_session_restudy_{tag}"
    now = datetime.now(timezone.utc)
    DB.users.update_one({"user_id": uid}, {"$set": {"user_id": uid, "email": f"{uid}@example.com", "name": "Restudy", "is_test": True}}, upsert=True)
    DB.user_sessions.update_one({"session_token": tok}, {"$set": {"session_token": tok, "user_id": uid, "expires_at": now + timedelta(days=5)}}, upsert=True)
    for c in ("businesses", "business_files", "business_cards", "study_runs", "study_sources", "practice", "practice_previews"):
        DB[c].delete_many({"owner_id": uid})
    h = {"Authorization": f"Bearer {tok}"}
    requests.get(f"{BASE}/onboarding", headers=h).raise_for_status()
    return {"uid": uid, "h": h}


def details(h, website, final=True):
    r = requests.put(f"{BASE}/business/details", headers=h, json={"owner_name": "Dana", "business_name": "Test Biz",
                     "cell_phone": "(408) 555-0186", "website": website, "final": final})
    r.raise_for_status()
    return r.json()


def wait_idle(h, limit=240):
    t0 = time.time()
    while time.time() - t0 < limit:
        if not DB.study_runs.find_one({"owner_id": h["uid"], "active": True}):
            return
        time.sleep(2)


def main(mode):
    o = owner(mode)
    h = o["h"]
    details(h, SITE_A)
    mark_paid(BASE, h)
    requests.post(f"{BASE}/onboarding/complete", headers=h).raise_for_status()
    time.sleep(3)
    details(h, SITE_B, final=(mode == "final"))
    r = requests.post(f"{BASE}/study/start", headers=h).json()
    print("study/start after edit returned run", r.get("run_id"), "status", r.get("status"))
    wait_idle(o)
    time.sleep(5)
    wait_idle(o)
    runs = list(DB.study_runs.find({"owner_id": o["uid"]}, {"_id": 0, "run_id": 1, "status": 1, "website": 1, "generation": 1}).sort("started_at", 1))
    card = DB.business_cards.find_one({"owner_id": o["uid"]}, {"_id": 0})
    refs = sorted({(f["source_type"], (f.get("source_ref") or "")[:60]) for f in card["facts"]})
    old = [f for f in card["facts"] if "valiq" in (f.get("source_ref") or "").lower()]
    print("runs:", runs)
    print("card version", card["version"], "last_run_id", card["last_run_id"], "facts", len(card["facts"]))
    print("fact sources:", refs[:12])
    print("OLD-SITE facts on card:", len(old), "| website now:", DB.businesses.find_one({"owner_id": o["uid"]})["website"])
    srcs = DB.study_sources.distinct("source_ref", {"owner_id": o["uid"], "run_id": card["last_run_id"]})
    print("sources for card run:", [s[:60] for s in srcs][:8])


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "final")
