"""Phase 4: (re)create fixed-token tscheck practice browser owners as fresh clones of the plumbing fixture. Run before re-running practice browser checks."""
import datetime
from conftest import _db
import copy
now = datetime.datetime.now(datetime.timezone.utc)
for s, confirmed in [("plive", True), ("punconf", False)]:
    uid = f"tscheck-browser-{s}"; tok = f"tscheck-browser-tok-{s}"
    for c in ["businesses", "business_cards", "practice", "teaching_calls"]: _db[c].delete_many({"owner_id": uid})
    _db.users.update_one({"user_id": uid}, {"$set": {"user_id": uid, "email": f"{uid}@example.com", "name": "TS " + s, "is_test": True, "picture": None, "created_at": now, "updated_at": now}}, upsert=True)
    _db.user_sessions.update_one({"session_token": tok}, {"$set": {"user_id": uid, "expires_at": now + datetime.timedelta(days=30), "created_at": now}}, upsert=True)
    b = copy.deepcopy(_db.businesses.find_one({"owner_id": "test-practice-plumb"}, {"_id": 0})); bid = f"biz_{uid}"
    b.update(owner_id=uid, business_id=bid, owner_email=f"{uid}@example.com", cell_phone_e164="+14085550199"); _db.businesses.insert_one(b)
    card = copy.deepcopy(_db.business_cards.find_one({"owner_id": "test-practice-plumb"}, {"_id": 0}))
    card.update(owner_id=uid, business_id=bid, card_id=f"card_{uid}", confirmed_at=card["confirmed_at"] if confirmed else None); _db.business_cards.insert_one(card)
print("practice browser owners ok")
