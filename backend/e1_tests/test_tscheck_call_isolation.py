from call_helpers import inject, start, studied_owner
from conftest import make_owner

def test_owner_b_cannot_see_a_calls():
    a, _, _ = studied_owner("callisoa")
    call = start(a)
    inject(a, call["call_id"], "completed", [{"role": "agent", "content": "Hi"}, {"role": "user", "content": "Bye"}])
    b, _, _ = make_owner("callisob")
    for p in (f"/calls/{call['call_id']}", f"/calls/{call['call_id']}/recording"):
        r = b.get(p); assert r.status_code == 404, (p, r.status_code)
    r = b.post(f"/test/calls/{call['call_id']}/inject", json={"outcome": "error"}); assert r.status_code == 404
    assert (b.get("/calls/state").json().get("latest")) is None
