"""Prepare tscheck browser owners for restudy checks: valiqai.com study started right now. Usage: python reset_restudy_browser.py settings|back"""
import sys, datetime
sys.path.insert(0, "/app/backend/e1_tests")
import httpx
from conftest import _db, BASE
from study_helpers import setup_business

tag = sys.argv[1]
uid, tok = f"tscheck-restudy-br-{tag}", f"tscheck-browser-tok-restudy-{tag}"
now = datetime.datetime.now(datetime.timezone.utc)
for col in ("businesses", "business_files", "business_cards", "study_runs", "study_sources", "practice", "practice_previews", "contacts"):
    _db[col].delete_many({"owner_id": uid})
_db.users.update_one({"user_id": uid}, {"$set": {"user_id": uid, "email": f"{uid}@example.com", "name": "TS", "is_test": True}}, upsert=True)
_db.user_sessions.update_one({"session_token": tok}, {"$set": {"session_token": tok, "user_id": uid, "expires_at": now + datetime.timedelta(days=2)}}, upsert=True)
c = httpx.Client(base_url=BASE, headers={"Authorization": f"Bearer {tok}"}, timeout=60)
c.get("/onboarding")
setup_business(c, "https://valiqai.com")
print("complete", c.post("/onboarding/complete").status_code)
r = c.post("/card/facts", json={"section": "other", "label": "tscheck owner note", "value": "We love dogs"})
print("fact", r.status_code)
