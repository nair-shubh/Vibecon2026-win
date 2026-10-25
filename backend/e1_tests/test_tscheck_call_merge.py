from call_helpers import card, inject, start, studied_owner, transcript
from study_helpers import norm

def test_completed_call_merges_grounded():
    c, _, _ = studied_owner("merge")
    call = start(c); qs = call["questions"]
    conf = next(q for q in qs if q["kind"] == "conflict")
    miss = next(q for q in qs if q["kind"] == "missing")
    ans = {}
    for q in qs:
        ans[q["qid"]] = {"conflict": "The right one is 125 dollars, that's what we charge now.",
                         "missing": "All our work comes with a one year warranty on labor.",
                         "never_promise": "Never promise a same-day finish.",
                         "say_no": "Usually the price is what makes them say no."}.get(q["kind"], "Yes, that's right.")
    ans[miss["qid"]] = "All our work comes with a one year warranty on labor." if miss["label"] == "Warranty" else "We charge 50 dollars for that."
    tr = transcript(qs, ans, [{"role": "agent", "content": "We also offer a free lifetime warranty on everything."},
                              {"role": "user", "content": "Okay, thanks, bye."}])
    res = inject(c, call["call_id"], "completed", tr)
    assert res["call"]["status"] == "completed", res["call"]
    cd = card(c)
    assert conf["ref_id"] not in [x["conflict_id"] for x in cd["conflicts"]]
    assert miss["ref_id"] not in [m["missing_id"] for m in cd["missing"]]
    owner_lines = [norm(t["content"]) for t in tr if t["role"] == "user"]
    cf = [f for f in cd["facts"] if f["source_type"] == "call"]
    assert cf, cd["facts"]
    for f in cf:
        assert any(norm(f["evidence_quote"]) in l for l in owner_lines), f
    assert not any("lifetime" in f["value"].lower() for f in cd["facts"])
    kinds = {f.get("kind") for f in cf}
    assert {"never_promise", "say_no"} <= kinds, [(f["label"], f.get("kind")) for f in cf]
    full = c.get(f"/calls/{call['call_id']}").json()
    full = full.get("call", full)
    assert len(full.get("transcript_object") or []) == len(tr)
