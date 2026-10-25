"""Clone the plumbing / valiq practice fixture (read-only) into a fresh tscheck owner, then drive rounds over HTTP."""
import time, uuid, datetime, copy
from conftest import _db, make_owner

def clone_owner(slug, src="test-practice-plumb", confirmed=True):
    c, uid, tok = make_owner(slug)
    _db.users.update_one({"user_id": uid}, {"$set": {"is_test": True}})
    b = _db.businesses.find_one({"owner_id": src}, {"_id": 0})
    card = _db.business_cards.find_one({"owner_id": src}, {"_id": 0})
    bid = f"biz_{uid}"
    b = copy.deepcopy(b); b.update(owner_id=uid, business_id=bid, owner_email=f"{uid}@example.com", cell_phone_e164="+14085550199")
    _db.businesses.insert_one(b)
    card = copy.deepcopy(card); card.update(owner_id=uid, business_id=bid, card_id=f"card_{uid}")
    if not confirmed:
        card["confirmed_at"] = None
    _db.business_cards.insert_one(card)
    return c, uid, tok

def wait_idle(c, timeout=240):
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = c.get("/practice").json()
        if not s["running"]:
            return s
        time.sleep(2)
    raise AssertionError("round still running after timeout")

def run(c, path, hooks=None, tries=4):
    for i in range(tries):
        s, r = _run(c, path, hooks)
        if r['status'] != 'failed':
            return s, r
        time.sleep(5)
    return s, r

def _run(c, path, hooks=None):
    if hooks:
        r = c.post("/test/practice/hooks", json=hooks); assert r.status_code == 200, r.text
    t0 = time.time()
    r = c.post(path); assert r.status_code == 200, (path, r.status_code, r.text)
    rid = r.json()["run_id"]
    s = wait_idle(c)
    run_ = next(x for x in s["runs"] if x["run_id"] == rid)
    run_["_elapsed"] = time.time() - t0
    return s, run_
