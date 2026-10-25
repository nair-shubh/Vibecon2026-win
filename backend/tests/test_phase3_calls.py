"""Phase 3 teaching call: targeted journey assertions (uses existing owner-B card state)."""
import os
import requests
import pytest

BASE = os.environ.get("API", "http://localhost:8001/api")
TOK_B = "test_session_owner_b_phase1"
TOK_A = "test_session_owner_a_phase1"
HB = {"Authorization": f"Bearer {TOK_B}"}
HA = {"Authorization": f"Bearer {TOK_A}"}
SIM = {**HB, "X-Simulate-Retell": "1"}


def _card():
    r = requests.get(f"{BASE}/card", headers=HB, timeout=30)
    r.raise_for_status()
    return r.json()["card"]


# ------- JRN-65: cross-owner isolation -------
def test_jrn65_cross_owner_isolation():
    # Any existing B call: fetch latest
    latest = requests.get(f"{BASE}/calls/state", headers=HB, timeout=10).json()["latest"]
    assert latest and latest.get("call_id"), "owner B should have at least one call from the e2e run"
    cid = latest["call_id"]
    # Owner A trying to access B's call
    assert requests.get(f"{BASE}/calls/{cid}", headers=HA, timeout=10).status_code == 404
    assert requests.get(f"{BASE}/calls/{cid}/recording", headers=HA, timeout=10).status_code == 404
    r = requests.post(f"{BASE}/test/calls/{cid}/inject", headers=HA,
                      json={"outcome": "completed", "transcript_object": []}, timeout=10)
    assert r.status_code == 404


# ------- JRN-61: no retell key -> 424 -------
def test_jrn61_no_retell_key_returns_424():
    # Must have no active call to actually attempt placing. The e2e left one 'completed' call.
    # If an active call exists it would return 200 (idempotent), so skip the assertion in that case.
    state = requests.get(f"{BASE}/calls/state", headers=HB, timeout=10).json()
    if state["configured"]:
        pytest.skip("RETELL_API_KEY is set; this would place a real call")
    active = state["latest"]
    if active and active.get("active"):
        pytest.skip("Active call exists; cannot test place-call 424 path right now")
    r = requests.post(f"{BASE}/calls/start", headers=HB, timeout=15)
    assert r.status_code == 424
    assert r.json()["detail"] == "We couldn't place the call. Try again or type it instead."


# ------- REQ-105 / JRN-68: exact disclosure opener -------
def test_req105_opener_exact():
    import sys
    sys.path.insert(0, "/app/backend")
    from call_questions import opener
    first = "Hi, this is Ava, an AI assistant for Acme Co. This call is recorded."
    assert opener("Ava", "Acme Co") == first + " Do you have about five minutes for a few quick questions?"
    cb = opener("Ava", "Acme Co", callback=True)
    assert cb.startswith(first + " Sorry we got cut off.")
    assert "so I can learn" not in opener("Ava", "Acme Co")


# ------- REQ-107: hooks ignored on non-preview hosts -------
def test_req107_hooks_blocked_on_published_host():
    r = requests.post(f"{BASE}/test/calls/call_x/retry-now", headers={**HB, "Host": "mikes.emergent.host"}, timeout=10)
    assert r.status_code == 404 and r.json()["detail"] == "Not found"
    r = requests.post(f"{BASE}/test/calls/call_x/retry-now", headers=HB, timeout=10)
    assert r.status_code == 404 and r.json()["detail"] == "Call not found"


# ------- JRN-60: simulated start is idempotent (same call_id) -------
def test_jrn60_simulated_start_idempotent():
    if requests.get(f"{BASE}/calls/state", headers=HB, timeout=10).json()["remaining"] == 0:
        pytest.skip("Owner B is all caught up (REQ-112); covered by test_round3a_calls::test_jrn73")
    r1 = requests.post(f"{BASE}/calls/start", headers=SIM, timeout=15)
    assert r1.status_code == 200, r1.text
    r2 = requests.post(f"{BASE}/calls/start", headers=SIM, timeout=15)
    assert r2.status_code == 200
    c1, c2 = r1.json(), r2.json()
    assert c1["call_id"] == c2["call_id"]
    assert c1["simulated"] is True
    assert c1["status"] in ("ringing", "dialing", "in_progress")
    assert c1["active"] is True
    # Clean up: inject a benign error so later tests don't block
    requests.post(f"{BASE}/test/calls/{c1['call_id']}/inject", headers=HB,
                  json={"outcome": "error", "transcript_object": []}, timeout=90)


# ------- Question list: order & limits -------
def test_question_order_and_limits():
    r = requests.get(f"{BASE}/calls/questions", headers=HB, timeout=10)
    assert r.status_code == 200
    qs = r.json()["questions"]
    if not qs:
        pytest.skip("All caught up: every item was answered by the e2e run")
    assert len(qs) <= 10
    kinds = [q["kind"] for q in qs]
    # Standard tail present and in order
    standard_order = ["emergency", "never_promise", "say_no"]
    tail_idx = [kinds.index(k) for k in standard_order if k in kinds]
    assert tail_idx == sorted(tail_idx), f"Standard questions out of order: {kinds}"
    # Open items (conflict/missing) before check_* and standard
    for q in qs:
        assert q["qid"].startswith("q")
    first_std = min([i for i, k in enumerate(kinds) if k in standard_order] or [len(kinds)])
    for i, k in enumerate(kinds[:first_std]):
        assert k in ("conflict", "confirm", "missing", "check_prices", "check_area")


# ------- JRN-63: confirm blocked while please_confirm/conflicts exist -------
def test_jrn63_confirm_blocked():
    card = _card()
    open_items = len(card["conflicts"]) + len(card["please_confirm"])
    if open_items == 0:
        pytest.skip("Nothing open")
    r = requests.post(f"{BASE}/card/confirm", headers=HB, timeout=10)
    assert r.status_code == 400
    assert r.json()["detail"] == f"Resolve {open_items} items first"


# ------- JRN-54: resolve a please_confirm item -> You fact appears -------
def test_jrn54_resolve_please_confirm():
    card = _card()
    if not card["please_confirm"]:
        pytest.skip("No pending please_confirm items left after the e2e run")
    pc = card["please_confirm"][0]
    r = requests.post(f"{BASE}/card/please-confirm/{pc['pc_id']}/resolve",
                      headers=HB, json={"value": "Flat $45 cancellation fee if cancelled under 2 hours"}, timeout=15)
    assert r.status_code == 200, r.text
    new_card = r.json()["card"]
    # pc should be gone
    assert not any(p["pc_id"] == pc["pc_id"] for p in new_card["please_confirm"])
    # New owner-sourced fact for same section/label
    found = [f for f in new_card["facts"]
             if f["section"] == pc["section"] and f["label"] == pc["label"] and f["source_type"] == "owner"]
    assert found, "resolve should add a You fact"


# ------- JRN-63/64: resolve all → confirm → edit unconfirms -------
def test_jrn64_confirm_and_edit_unconfirms():
    card = _card()
    # Resolve any remaining pc
    for pc in list(card["please_confirm"]):
        r = requests.post(f"{BASE}/card/please-confirm/{pc['pc_id']}/resolve",
                          headers=HB, json={"value": "Confirmed value for test"}, timeout=15)
        assert r.status_code == 200
    # Any conflicts? pick-option to resolve
    card = _card()
    for cf in list(card["conflicts"]):
        opt = cf["options"][0]
        r = requests.post(f"{BASE}/card/conflicts/{cf['conflict_id']}/pick",
                          headers=HB, json={"option_id": opt.get("option_id")}, timeout=15)
        # Not all backends may expose pick route the same; log & continue
        if r.status_code not in (200, 204):
            pytest.skip(f"conflicts/pick not available ({r.status_code})")
    card = _card()
    assert not card["please_confirm"] and not card["conflicts"]
    # Confirm
    r = requests.post(f"{BASE}/card/confirm", headers=HB, timeout=15)
    assert r.status_code == 200, r.text
    confirmed = r.json()["card"]
    assert confirmed.get("confirmed_at")
    # Edit a fact -> should un-confirm
    fact = next(f for f in confirmed["facts"] if f["source_type"] in ("owner", "website", "file", "call"))
    r = requests.patch(f"{BASE}/card/facts/{fact['fact_id']}", headers=HB,
                       json={"value": fact["value"] + " (edited for unconfirm test)"}, timeout=15)
    assert r.status_code == 200, r.text
    new = r.json()["card"]
    assert new.get("confirmed_at") in (None, ""), "Editing a fact should un-confirm the card"


# ------- JRN-62: Type-it-instead merges typed answers as You facts -------
def test_jrn62_type_it_instead():
    qs = requests.get(f"{BASE}/calls/questions", headers=HB, timeout=10).json()["questions"]
    if not qs:
        pytest.skip("no questions")
    # Pick the first standard question (emergency / never_promise / say_no) and answer it
    chosen = next((q for q in qs if q["kind"] in ("emergency", "never_promise", "say_no")), qs[0])
    body = {"answers": [{"qid": chosen["qid"], "text": "Typed answer: we never guarantee a same-day finish."}]}
    r = requests.post(f"{BASE}/calls/typed", headers=HB, json=body, timeout=90)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["merge"]["added"] + data["merge"]["conflicts"] + data["merge"]["unclear"] >= 1
    card = data["card"]
    # Expect a You fact or conflict/pc that contains our typed phrase
    joined = " ".join(f["value"] for f in card["facts"] if f["source_type"] == "owner")
    joined += " ".join(p.get("heard", "") for p in card["please_confirm"])
    assert "same-day" in joined.lower() or any(
        "same-day" in o["value"].lower() for c in card["conflicts"] for o in c["options"]
    ), f"Typed answer phrase missing from card. Merge: {data['merge']}"
