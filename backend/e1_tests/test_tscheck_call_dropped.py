from call_helpers import card, inject, start, studied_owner, transcript

def test_dropped_callback_remaining_only():
    c, _, _ = studied_owner("dropped")
    call = start(c); qs = call["questions"]
    conf = qs[0]; assert conf["kind"] == "conflict"
    two = {qs[0]["qid"]: "The right one is 125 dollars, that's what we charge now.",
           qs[1]["qid"]: "All our work comes with a one year warranty on labor."}
    res = inject(c, call["call_id"], "dropped", transcript(qs, two))
    cb = res["latest"]
    assert cb["kind"] == "callback" and cb["call_id"] != call["call_id"], cb
    keys = [q["key"] for q in cb["questions"]]
    assert qs[0]["key"] not in keys and qs[1]["key"] not in keys
    rem = res["call"]["merge"]["remaining"]
    assert keys == [q["key"] for q in qs if q["qid"] in rem], (keys, rem)
    assert len(keys) >= len(qs) - 3, keys
    cd = card(c)
    assert conf["ref_id"] not in [x["conflict_id"] for x in cd["conflicts"]]
    # second start must not create another call (only one callback active)
    again = start(c); assert again["call_id"] == cb["call_id"]
    import sys
    sys.path.insert(0, "/app/backend")
    from call_questions import opener
    o = opener("Ava", "Biz", True)
    assert o != opener("Ava", "Biz", False) and "sorry" in o.lower(), o
    assert o.startswith("Hi, this is Ava, an AI assistant for Biz. This call is recorded. Sorry"), o
