from call_helpers import studied_owner
ORDER = {"conflict": 0, "missing": 1, "check_prices": 2, "check_area": 2, "emergency": 3, "never_promise": 3, "say_no": 3}

def test_question_order_and_opener():
    c, _, _ = studied_owner("questions")
    r = c.get("/calls/questions"); assert r.status_code == 200, r.text
    qs = r.json()["questions"]
    assert 1 <= len(qs) <= 10
    ranks = [ORDER[q["kind"]] for q in qs]
    assert ranks == sorted(ranks), [q["kind"] for q in qs]
    assert [q["kind"] for q in qs][-3:] == ["emergency", "never_promise", "say_no"]
    assert qs[0]["kind"] == "conflict"
    import sys
    sys.path.insert(0, "/app/backend")
    from call_questions import opener
    assert opener("Ava", "tscheck Biz").startswith("Hi, this is Ava, an AI assistant for tscheck Biz. This call is recorded.")
