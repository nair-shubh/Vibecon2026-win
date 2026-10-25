from call_helpers import card, inject, start, studied_owner, transcript

def test_unclear_and_you_fact_kept():
    c, _, _ = studied_owner("unclear")
    r = c.post("/card/facts", json={"section": "fees", "label": "Emergencies or after-hours work", "value": "No after-hours work at all"})
    assert r.status_code in (200, 201), r.text
    call = start(c); qs = call["questions"]
    miss = next(q for q in qs if q["kind"] == "missing" and "hour" not in q["label"].lower() and "emerg" not in q["label"].lower())
    em = next(q for q in qs if q["kind"] == "emergency")
    ans = {miss["qid"]: "Hmm, I'm not sure, maybe, it depends, let me think about it.",
           em["qid"]: "Yes, we do emergencies 24/7 and after hours there's a 75 dollar extra charge."}
    inject(c, call["call_id"], "completed", transcript(qs, ans))
    cd = card(c)
    assert miss["qid"] in [p["qid"] for p in cd["please_confirm"]], cd["please_confirm"]
    you = [f for f in cd["facts"] if f["source_type"] == "owner" and f["label"] == "Emergencies or after-hours work"]
    assert you and you[0]["value"] == "No after-hours work at all"
    assert any(x["section"] == "fees" and "after-hours" in x["label"].lower() for x in cd["conflicts"]), cd["conflicts"]
