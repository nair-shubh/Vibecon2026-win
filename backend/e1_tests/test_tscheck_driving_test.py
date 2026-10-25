from datetime import datetime, timezone
from conftest import _db
import httpx
from conftest import BASE

def test_forced_fail_and_gate(practice_flow):
    c, rt, st = practice_flow["c"], practice_flow["rt"], practice_flow["st"]
    assert len(rt["conversations"]) == 10
    types = [x["customer"]["type"] for x in rt["conversations"]]
    assert "price_shopper" in types and any("stop" in t for t in types), types
    rep = rt["report"]
    assert rep["passed"] is False and rep["disclosure_said"] < 100 and rep["failed_checks"]
    assert st["practice_more"] is True
    assert st["golive"] == {"enabled": False, "message": "Pass the driving test first"}
    r = c.post("/practice/go-live"); assert r.status_code == 403 and r.json()["detail"] == "Pass the driving test first"
    # tampering: client-sent fields are ignored
    r = c.post("/practice/go-live", json={"passed": True, "enabled": True}); assert r.status_code == 403
    assert c.post("/test/practice/hooks", json={"force_pass": True, "passed": True}).status_code in (200, 422)
    assert c.post("/practice/go-live").status_code == 403

def test_isolation_owner_b(practice_flow):
    lid = (practice_flow["props"] or [{"lesson_id": "x"}])[0]["lesson_id"]
    b = httpx.Client(base_url=BASE, headers={"Authorization": "Bearer test_session_owner_b_phase1"})
    assert b.post(f"/practice/lessons/{lid}/drop").status_code == 404
    assert lid not in str(b.get("/practice").json())


def test_inserted_pass_unlocks_then_card_edit_relocks(practice_flow):
    """Spec deviation: no real pass yet; flip this owner's own (tscheck) test report to passed in the DB."""
    c, uid = practice_flow["c"], practice_flow["uid"]
    _db.practice.update_one({"owner_id": uid, "runs.run_id": practice_flow["rt"]["run_id"]}, {"$set": {"runs.$.report.passed": True}})
    assert c.get("/practice").json()["golive"]["enabled"] is True
    assert c.post("/practice/go-live").status_code == 200
    fact = c.get("/card").json()["card"]["facts"][0]
    r = c.patch(f"/card/facts/{fact['fact_id']}", json={"value": str(fact["value"]) + " (tscheck edit)"})
    assert r.status_code == 200, r.text
    g = c.get("/practice").json()["golive"]
    assert g["enabled"] is False and "Retake" in g["message"], g
    assert c.post("/practice/go-live").status_code == 403
