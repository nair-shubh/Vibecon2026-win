import httpx
from conftest import BASE
from practice_helpers import clone_owner

def test_call_me_now_blocked_for_test_owner_and_headers():
    c, uid, _ = clone_owner("nocall")
    r = c.post("/calls/start")
    assert r.status_code == 403, r.text
    assert "blocked" in r.json()["detail"].lower()
    r2 = c.post("/calls/start", headers={"X-Test-Run": "1"})
    assert r2.status_code == 403, r2.text
