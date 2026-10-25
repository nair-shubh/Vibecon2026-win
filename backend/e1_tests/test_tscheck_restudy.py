"""Phase-2 bug fix: changing website mid-study hard-stops the old run; only the new one counts."""
import os, time
from dotenv import load_dotenv
from conftest import _db, make_owner
from study_helpers import setup_business, wait_run
from practice_helpers import clone_owner, wait_idle

load_dotenv("/app/backend/.env")
PUB = os.environ.get("PUBLIC_BASE_URL", "https://docs-build.preview.emergentagent.com").rstrip("/")
SEC = "other"
SITE_B = f"{PUB}/api/demo-site/mikes-plumbing/"


def details(c, website, final=True, name="tscheck Biz"):
    r = c.put("/business/details", json={"owner_name": "TS Owner", "business_name": name,
              "cell_phone": "(408) 555-0199", "website": website, "final": final})
    assert r.status_code == 200, r.text


def _wait_new_run(c, uid, timeout=300):
    time.sleep(4)
    t0 = time.time()
    while time.time() - t0 < timeout:
        if not _db.study_runs.find_one({"owner_id": uid, "active": True}):
            run = c.get("/study/current").json()["run"]
            if run and not run["active"]:
                return run
        time.sleep(3)
    raise AssertionError("no idle")


def test_mid_study_url_change_and_you_fact(owner):
    c = owner
    uid = c.get("/auth/me").json().get("user_id") if c.get("/auth/me").status_code == 200 else None
    uid = uid or _db.user_sessions.find_one({"session_token": c.headers["Authorization"][7:]})["user_id"]
    _db.users.update_one({"user_id": uid}, {"$set": {"is_test": True}})
    setup_business(c, "https://valiqai.com")
    assert c.post("/onboarding/complete").status_code == 200
    time.sleep(1)
    r = c.post("/card/facts", json={"section": SEC, "label": "tscheck owner note", "value": "We love dogs"})
    assert r.status_code in (200, 201), r.text
    you_ok = True
    time.sleep(2)
    v0 = (c.get("/card").json().get("card") or c.get("/card").json()).get("version", 0)
    details(c, SITE_B)
    rest = _db.businesses.find_one({"owner_id": uid}).get("study_restarting")
    assert rest and "mikes-plumbing" in rest["website"], rest
    run = _wait_new_run(c, uid)
    runs = list(_db.study_runs.find({"owner_id": uid}, {"_id": 0, "run_id": 1, "status": 1, "website": 1}))
    assert any(x["status"] == "cancelled" and "valiq" in (x["website"] or "") for x in runs), runs
    assert run["status"] != "cancelled" and "mikes-plumbing" in (run.get("website") or SITE_B), run
    card = _db.business_cards.find_one({"owner_id": uid})
    refs = [(f["source_type"], f.get("source_ref") or "") for f in card["facts"]]
    assert not [r for r in refs if "valiq" in r[1].lower()], refs
    assert any("mikes-plumbing" in r[1] for r in refs if r[0] == "website"), refs
    assert card["version"] > v0 and card.get("confirmed_at") is None
    assert all("valiq" not in str(cf).lower() for cf in card.get("conflicts", []))
    if you_ok:
        assert any("dogs" in str(f.get("value", "")).lower() for f in card["facts"]), "YOU fact lost"
    print("RUNS", runs, "facts", len(refs), "you_ok", you_ok)


def test_rapid_edits_debounce(owner):
    c = owner
    uid = _db.user_sessions.find_one({"session_token": c.headers["Authorization"][7:]})["user_id"]
    _db.users.update_one({"user_id": uid}, {"$set": {"is_test": True}})
    setup_business(c, SITE_B)
    assert c.post("/onboarding/complete").status_code == 200
    wait_run(c, 300)
    n0 = _db.study_runs.count_documents({"owner_id": uid})
    for i in range(4):
        details(c, SITE_B + f"?v={i}", final=False)
        time.sleep(0.2)
    _wait_new_run(c, uid)
    n1 = _db.study_runs.count_documents({"owner_id": uid})
    assert n1 - n0 == 1, (n0, n1)


def test_practice_round_stopped_on_card_change():
    c, uid, tok = clone_owner("rsprac")
    r = c.post("/practice/rounds"); assert r.status_code == 200, r.text
    rid = r.json()["run_id"]
    time.sleep(3)
    details(c, SITE_B + "?tscheck=1", name="Mike's Plumbing")
    s = wait_idle(c, 120)
    run = next(x for x in s["runs"] if x["run_id"] == rid)
    assert run["status"] == "stopped" and "card changed" in (run.get("error") or ""), run
    assert not [l for l in s.get("lessons", []) if l.get("run_id") == rid or (l.get("round") == run.get("round") and l["status"] == "proposed")]
    print("CHART", s.get("chart"))


def test_isolation_runs():
    a, uida, _ = make_owner("rsisoa"); b, _, _ = make_owner("rsisob")
    setup_business(a, SITE_B)
    assert a.post("/onboarding/complete").status_code == 200
    run, _t = wait_run(a, 300)
    assert "tudied" in str(run) or run["status"] in ("done", "completed", "complete"), run
    r = b.get(f"/study/runs/{run['run_id']}/sources")
    assert r.status_code == 404, r.status_code
