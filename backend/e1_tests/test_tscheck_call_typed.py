from call_helpers import card, studied_owner

def test_typed_answers_and_confirm_gate():
    c, _, _ = studied_owner("typed")
    qs = c.get("/calls/questions").json()["questions"]
    em = next(q for q in qs if q["kind"] == "emergency")
    r = c.post("/card/confirm"); assert r.status_code >= 400, r.text  # conflicts remain
    r = c.post("/calls/typed", json={"answers": [{"qid": em["qid"], "text": "Yes, 24/7, 75 dollar after-hours charge."}]})
    assert r.status_code == 200, r.text
    cd = card(c)
    assert any(f["source_type"] == "owner" and f["section"] == "fees" for f in cd["facts"])
    for x in cd["conflicts"]:
        cd = c.post(f"/card/conflicts/{x['conflict_id']}/resolve", json={"option_id": x["options"][0]["option_id"]}).json()["card"]
    for p in card(c)["please_confirm"]:
        c.post(f"/card/please-confirm/{p['pc_id']}/resolve", json={"value": "tscheck value"})
    r = c.post("/card/confirm"); assert r.status_code == 200, r.text
    cd = r.json()["card"]; assert cd["confirmed_at"]
    f = cd["facts"][0]
    r = c.patch(f"/card/facts/{f['fact_id']}", json={"value": f["value"] + " (tscheck)"}); assert r.status_code == 200
    assert card(c)["confirmed_at"] is None
