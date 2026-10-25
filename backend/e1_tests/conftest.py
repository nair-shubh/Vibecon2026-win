import uuid, datetime, httpx, pytest
from pymongo import MongoClient
import os
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
BASE = "http://localhost:8001/api"
_db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]

def make_owner(slug):
    sfx = uuid.uuid4().hex[:8]
    uid = f"tscheck-{slug}-{sfx}"
    tok = f"tscheck-tok-{slug}-{sfx}"
    now = datetime.datetime.now(datetime.timezone.utc)
    _db.users.insert_one({"user_id": uid, "email": f"{uid}@example.com", "name": "TS Check", "picture": None, "created_at": now, "updated_at": now})
    _db.user_sessions.insert_one({"session_token": tok, "user_id": uid, "expires_at": now + datetime.timedelta(days=2), "created_at": now})
    return httpx.Client(base_url=BASE, headers={"Authorization": f"Bearer {tok}"}, timeout=60), uid, tok

@pytest.fixture
def owner(request):
    c, uid, tok = make_owner(request.node.name[:12].replace("_", ""))
    yield c
    c.close()

# ---- Phase 4 practice: one shared plumbing-clone owner that goes through 3 rounds + a forced-fail driving test
_PR = {}
@pytest.fixture(scope="session")
def practice_flow():
    if _PR:
        return _PR
    from practice_helpers import clone_owner, run
    c, uid, tok = clone_owner("prac")
    _PR.update(c=c, uid=uid, tok=tok)
    _PR["pre_test"] = c.post("/practice/test")
    s1, r1 = run(c, "/practice/rounds", {"plant_wrong_fact": True, "plant_bad_time": True, "plant_fact_lesson": True})
    _PR.update(s1=s1, r1=r1)
    props = [l for l in s1["lessons"] if l["status"] == "proposed" and l["round"] == 1]
    _PR["props"] = props
    if props:
        _PR["keep"] = c.post(f"/practice/lessons/{props[0]['lesson_id']}/keep")
    if len(props) > 1:
        _PR["drop"] = c.post(f"/practice/lessons/{props[1]['lesson_id']}/drop")
    _PR["after_decide"] = c.get("/practice").json()
    s2, r2 = run(c, "/practice/rounds", {"fail_generation": True}); _PR.update(s2=s2, r2=r2)
    s3, r3 = run(c, "/practice/rounds"); _PR.update(s3=s3, r3=r3)
    st, rt = run(c, "/practice/test", {"force_test_fail": True}); _PR.update(st=st, rt=rt)
    return _PR
