"""Phase 3 round 3a: JRN-70..77 repeat-call continuity, website edits, all caught up, history, updated fact, isolation."""
import re
from conftest import make_owner, _db
from call_helpers import card, inject, start, transcript, SIM
from study_helpers import setup_business, complete_and_wait

FILES = [("tscheck_fee.txt", b"Service and diagnostic fee: $99\nWe serve Kingwood, Humble and Spring, TX.\nDrain cleaning starts at $150.\n"),
         ("tscheck_prices.txt", b"Price sheet 2026\nService and diagnostic fee: $125\nDrain cleaning starts at $150.\n")]


def _q(qs, pred):
    return next((q for q in qs if pred(q)), None)


def test_repeat_calls_end_to_end():
    c, uid, _ = make_owner("repeat")
    setup_business(c, "tscheck-nosite.invalid", FILES)
    complete_and_wait(c)
    _db.businesses.update_one({"owner_id": uid}, {"$set": {"assistant_name": "Ava"}})

    # ---- call 1 ----
    c1 = start(c); qs1 = c1["questions"]
    conf = _q(qs1, lambda q: q["kind"] == "conflict")
    hours = _q(qs1, lambda q: q["kind"] == "missing" and q["section"] == "hours")
    ah = _q(qs1, lambda q: q["kind"] == "missing" and "after-hours" in q["label"].lower())
    warr = _q(qs1, lambda q: q["kind"] == "missing" and q["section"] == "warranty")
    assert conf and hours and ah and warr, [(q["kind"], q["label"]) for q in qs1]
    ans = {conf["qid"]: "The right one is 125 dollars.", hours["qid"]: "I am only open twenty hours.",
           ah["qid"]: "The after-hours fee is fifty dollars."}
    tr1 = transcript(qs1, ans)
    inject(c, c1["call_id"], "dropped", tr1)  # hung up after 3 answers
    cd = card(c)
    vals = " | ".join(f"{f['label']}={f['value']}" for f in cd["facts"])
    assert "$50" in vals, vals
    soft = [] if re.search(r"\b20\b", vals) else [f"JRN-74 hours 20 not saved as fact: {vals} / pc={cd.get('please_confirm')}"]
    fee50 = next(f for f in cd["facts"] if "$50" in f["value"])
    call1_facts = {f["fact_id"] for f in cd["facts"] if f["source_type"] == "call"}

    # cancel any auto-callback so we can start a fresh call
    _db.teaching_calls.update_many({"owner_id": uid, "active": True}, {"$set": {"active": False, "status": "dropped"}})

    # ---- website edit between calls (JRN-72) ----
    wm = next(m for m in cd["missing"] if m["section"] == "warranty")
    r = c.post(f"/card/missing/{wm['missing_id']}/fill", json={"value": "One year on labor"})
    assert r.status_code == 200, r.text

    # ---- call 2 ----
    c2 = start(c); qs2 = c2["questions"]
    keys2 = {q["key"] for q in qs2}
    for q in (conf, ah, warr) + (() if soft else (hours,)):
        assert q["key"] not in keys2, (q["key"], keys2)
    doc = _db.teaching_calls.find_one({"call_id": c2["call_id"]})
    assert doc["opener"].startswith("Hi, this is Ava, an AI assistant for tscheck Biz. This call is recorded."), doc["opener"]
    assert re.search(r"Welcome back\. Last time we covered .+ I just have \d+ quick things? left", doc["opener"]), doc["opener"]
    ctx = doc.get("context") or {}
    assert "$50" in ctx.get("card_summary", "") and "One year" in ctx.get("card_summary", ""), ctx
    assert "first teaching call" not in ctx.get("previous_calls", "").lower(), ctx

    ans2 = {q["qid"]: "Yes, that's right." for q in qs2}
    canc = _q(qs2, lambda q: "cancellation" in q["label"].lower())
    if canc:
        ans2[canc["qid"]] = "Cancellation fee is twenty five dollars with less than a day notice."
    tr2 = transcript(qs2, ans2, [{"role": "agent", "content": "Anything else?"},
                                 {"role": "user", "content": "Yes, the after-hours fee is now seventy five dollars, not fifty."}])
    inject(c, c2["call_id"], "completed", tr2)
    cd2 = card(c)
    ids2 = {f["fact_id"]: f for f in cd2["facts"]}
    # JRN-75: replaced, labelled updated on call 2
    fee = ids2.get(fee50["fact_id"]) or next((f for f in cd2["facts"] if "after-hours" in f["label"].lower()), None)
    if not (fee and "$75" in fee["value"] and not any("$50" in f["value"] for f in cd2["facts"])):
        soft.append(f"JRN-75 call-2 value not replacing call-1 fact: {[(f['label'], f['value']) for f in cd2['facts']]}")
    # JRN-76: nothing else from call 1 lost
    lost = [i for i in call1_facts if i not in ids2 and i != fee50["fact_id"]]
    assert not lost, lost

    # ---- history (JRN-74) ----
    h = c.get("/calls/history"); assert h.status_code == 200, h.text
    hj = h.json(); calls = hj.get("calls", hj) if isinstance(hj, dict) else hj
    mine = {x["call_id"]: x for x in calls}
    assert c1["call_id"] in mine and c2["call_id"] in mine, list(mine)
    h1 = mine[c1["call_id"]]
    t1 = h1.get("transcript_object") or h1.get("transcript")
    assert t1 and len(t1) == len(tr1), h1
    hist_txt = str(hj)
    if not any("JRN-75" in x for x in soft):
      assert "Updated on call 2" in hist_txt or "updated on call 2" in str(cd2).lower() or "call 2" in str(fee).lower(), fee

    # ---- JRN-77 isolation ----
    b, _, _ = make_owner("repeatb")
    hb = b.get("/calls/history").json()
    assert c1["call_id"] not in str(hb)
    assert b.get(f"/calls/{c1['call_id']}").status_code == 404

    # ---- all caught up (JRN-73): resolve everything left then start -> 409 ----
    for _ in range(4):
        cd = card(c)
        for m in cd["missing"]:
            c.post(f"/card/missing/{m['missing_id']}/fill", json={"value": "tscheck filled"})
        for x in cd["conflicts"]:
            c.post(f"/card/conflicts/{x['conflict_id']}/resolve", json={"option_id": x["options"][0]["option_id"]})
        for p in cd.get("please_confirm") or []:
            c.post(f"/card/please-confirm/{p['pc_id']}/resolve", json={"value": "ok"})
        r = c.post("/calls/start", headers=SIM)
        if r.status_code == 409:
            break
        cl = r.json(); inject(c, cl["call_id"], "completed", transcript(cl["questions"], {q["qid"]: "Yes, that's right." for q in cl["questions"]}))
    assert r.status_code == 409 and "All caught up" in r.text, r.text
    n = _db.teaching_calls.count_documents({"owner_id": uid})
    assert c.post("/calls/start", headers=SIM).status_code == 409
    assert _db.teaching_calls.count_documents({"owner_id": uid}) == n
    assert not soft, soft
