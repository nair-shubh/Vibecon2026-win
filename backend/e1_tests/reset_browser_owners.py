"""Create/reset tscheck browser owners (fixed tokens). Run before re-running browser checks."""
import datetime
from conftest import _db
now=datetime.datetime.now(datetime.timezone.utc)
for s in ["landing","details","files","csv","voiceplan","stripe","complete","iso"]:
    uid=f"tscheck-browser-{s}"; tok=f"tscheck-browser-tok-{s}"
    for c in ['businesses','business_files','contacts','contact_imports','payment_transactions']: _db[c].delete_many({"owner_id":uid})
    _db.users.update_one({"user_id":uid},{"$set":{"user_id":uid,"email":f"{uid}@example.com","name":"TS "+s,"picture":None,"created_at":now,"updated_at":now}},upsert=True)
    _db.user_sessions.update_one({"session_token":tok},{"$set":{"user_id":uid,"expires_at":now+datetime.timedelta(days=30),"created_at":now}},upsert=True)
print("ok")

# Phase 2 browser owners
P2 = ["study", "edits"]
for s in P2:
    uid=f"tscheck-browser-{s}"; tok=f"tscheck-browser-tok-{s}"
    for c in ['businesses','business_files','contacts','contact_imports','payment_transactions','flagged_rows','business_cards','study_runs','study_sources']: _db[c].delete_many({"owner_id":uid})
    _db.users.update_one({"user_id":uid},{"$set":{"user_id":uid,"email":f"{uid}@example.com","name":"TS "+s,"picture":None,"created_at":now,"updated_at":now}},upsert=True)
    _db.user_sessions.update_one({"session_token":tok},{"$set":{"user_id":uid,"expires_at":now+datetime.timedelta(days=30),"created_at":now}},upsert=True)
for c in ['flagged_rows','business_cards','study_runs','study_sources']: _db[c].delete_many({"owner_id":"tscheck-browser-complete"})
# edits owner: pre-studied card with a fee conflict
import httpx
from study_helpers import pick_site, setup_business, complete_and_wait
cl = httpx.Client(base_url="http://localhost:8001/api", headers={"Authorization": "Bearer tscheck-browser-tok-edits"}, timeout=60)
setup_business(cl, pick_site(), [("tscheck_fee.txt", b"Service and diagnostic fee: $99\n"), ("tscheck_fee_old.txt", b"Old flyer\nService and diagnostic fee: $125\n")])
complete_and_wait(cl)
print("p2 ok")

from call_helpers import FILES
# Phase 3 browser owners: studied cards, no calls
P3 = ["call", "typed"]
for s in P3:
    uid=f"tscheck-browser-{s}"; tok=f"tscheck-browser-tok-{s}"
    for c in ['businesses','business_files','contacts','contact_imports','payment_transactions','flagged_rows','business_cards','study_runs','study_sources','teaching_calls']: _db[c].delete_many({"owner_id":uid})
    _db.users.update_one({"user_id":uid},{"$set":{"user_id":uid,"email":f"{uid}@example.com","name":"TS "+s,"picture":None,"created_at":now,"updated_at":now}},upsert=True)
    _db.user_sessions.update_one({"session_token":tok},{"$set":{"user_id":uid,"expires_at":now+datetime.timedelta(days=30),"created_at":now}},upsert=True)
    cl = httpx.Client(base_url="http://localhost:8001/api", headers={"Authorization": f"Bearer {tok}"}, timeout=60)
    setup_business(cl, pick_site(), FILES)
    complete_and_wait(cl)
print("p3 ok")
