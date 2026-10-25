import concurrent.futures as cf
from call_helpers import start, studied_owner

def test_one_active_and_not_configured():
    c, _, _ = studied_owner("active")
    if not c.get("/calls/state").json()["configured"]:
        r = c.post("/calls/start")
        assert r.status_code in (424, 502), r.text
        assert "We couldn't place the call. Try again or type it instead." in r.text
    with cf.ThreadPoolExecutor(4) as ex:
        ids = list(ex.map(lambda _: start(c)["call_id"], range(4)))
    assert len(set(ids)) == 1, ids
