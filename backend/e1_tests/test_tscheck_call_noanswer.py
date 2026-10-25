from call_helpers import inject, start, studied_owner, wait_latest

def test_no_answer_retry_then_give_up():
    c, _, _ = studied_owner("noans")
    call = start(c)
    res = inject(c, call["call_id"], "no_answer")
    assert res["call"]["status"] == "no_answer" and res["call"]["retry_at"], res["call"]
    r = c.post(f"/test/calls/{call['call_id']}/retry-now"); assert r.status_code == 200, r.text
    retry = wait_latest(c, lambda l: l["kind"] == "retry")
    c.post(f"/test/calls/{call['call_id']}/retry-now")
    res = inject(c, retry["call_id"], "voicemail")
    assert "Still couldn't reach you" in (res["call"]["message"] or ""), res["call"]
    calls = c.get("/calls/state").json()["latest"]
    assert calls["call_id"] == retry["call_id"]  # exactly one retry, no third call
