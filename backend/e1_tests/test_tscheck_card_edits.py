"""JRN-41..47: owner edits, conflict resolve, missing fill, re-study, save failure, isolation."""
from conftest import make_owner
from study_helpers import pick_site, setup_business, complete_and_wait, wait_run


def test_edits_restudy_failure_isolation():
    c, _, _ = make_owner("edit")
    setup_business(c, pick_site(), [("tscheck_fee.txt", b"Service and diagnostic fee: $99\n"), ("tscheck_fee_old.txt", b"Old flyer\nService and diagnostic fee: $125\n")])
    run, _ = complete_and_wait(c)
    card = c.get("/card").json()["card"]
    facts = [f for f in card["facts"] if f["source_type"] != "owner"]
    filef = [f for f in facts if f["source_type"] == "file"]
    f1 = filef[0] if filef else facts[0]
    f2 = next(f for f in facts if f["fact_id"] != f1["fact_id"])
    r = c.patch(f"/card/facts/{f1['fact_id']}", json={"value": "tscheck edited value"}); assert r.status_code == 200, r.text
    r = c.post("/card/facts", json={"section": "other", "label": "tscheck added", "value": "tscheck new fact"}); assert r.status_code in (200, 201), r.text
    r = c.delete(f"/card/facts/{f2['fact_id']}"); assert r.status_code in (200, 204), r.text
    # save failure hook
    r = c.patch(f"/card/facts/{f1['fact_id']}", json={"value": "should not save"}, headers={"X-Simulate-Save-Failure": "1"})
    assert r.status_code == 503 and "Couldn't save. Try again." in r.text
    card = c.get("/card").json()["card"]
    by = {f["fact_id"]: f for f in card["facts"]}
    assert by[f1["fact_id"]]["value"] == "tscheck edited value" and by[f1["fact_id"]]["source_type"] == "owner"
    assert f2["fact_id"] not in by
    assert any(f["value"] == "tscheck new fact" and f["source_type"] == "owner" for f in card["facts"])
    # conflict pick keeps original source
    assert card["conflicts"], "expected fee conflict"
    cf = card["conflicts"][0]; opt = cf["options"][0]
    r = c.post(f"/card/conflicts/{cf['conflict_id']}/resolve", json={"option_id": opt["option_id"]}); assert r.status_code == 200, r.text
    card = c.get("/card").json()["card"]
    assert cf["conflict_id"] not in {x["conflict_id"] for x in card["conflicts"]}
    assert any(f["value"] == opt["value"] and f["source_ref"] == opt["source_ref"] and f["source_type"] == opt["source_type"] for f in card["facts"])
    # missing fill
    m = card["missing"][0]
    r = c.post(f"/card/missing/{m['missing_id']}/fill", json={"value": "tscheck filled"}); assert r.status_code == 200, r.text
    card = c.get("/card").json()["card"]
    assert any(f["value"] == "tscheck filled" and f["section"] == m["section"] and f["source_type"] == "owner" for f in card["facts"])
    # edit the file-sourced fact produced by the conflict pick (deterministic re-study disagreement)
    rf = next(f for f in card["facts"] if f["value"] == opt["value"] and f["source_ref"] == opt["source_ref"])
    r = c.patch(f"/card/facts/{rf['fact_id']}", json={"value": "tscheck fee edited"}); assert r.status_code == 200, r.text
    # isolation
    b, _, _ = make_owner("iso")
    rb = b.get(f"/study/runs/{run['run_id']}/sources"); assert rb.status_code == 404, rb.status_code
    rb = b.patch(f"/card/facts/{f1['fact_id']}", json={"value": "hijack"}); assert rb.status_code == 404, rb.status_code
    # re-study keeps edits
    r = c.post("/study/start"); assert r.status_code == 200, r.text
    wait_run(c, 240)
    card = c.get("/card").json()["card"]
    vals = [f["value"] for f in card["facts"]]
    assert "tscheck edited value" in vals and "tscheck new fact" in vals and "tscheck filled" in vals, vals[:10]
    assert f2["fact_id"] not in {f["fact_id"] for f in card["facts"]}
    # edited fact vs re-read website value should surface under Conflicts
    assert any(any(o["value"] == "tscheck edited value" for o in x["options"]) for x in card["conflicts"]) or any(any(o["value"] == "tscheck fee edited" for o in x["options"]) for x in card["conflicts"]), card["conflicts"]
    assert "tscheck fee edited" in vals
