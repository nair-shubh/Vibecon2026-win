"""JRN-85..94: customers, live chat, grading, planted mistakes."""
def _convs(s, kind="practice"):
    return [c for r in s["runs"] if r["kind"] == kind for c in r["conversations"]]

def test_pre_test_gate(practice_flow):
    assert practice_flow["pre_test"].status_code == 400

def test_twelve_customers_fit_business(practice_flow):
    s = practice_flow["s3"]
    convs = _convs(s)
    assert len(convs) == 12, len(convs)
    types = {c["customer"]["type"] for c in convs}
    assert len(convs) >= 12
    blob = " ".join(c["customer"]["wants"] for c in convs).lower()
    assert any(w in blob for w in ("drain", "leak", "water heater", "toilet", "pipe", "plumb", "sewer")), blob[:400]

def test_disclosure_and_pacing_and_duration(practice_flow):
    from datetime import datetime
    r = practice_flow["r3"]
    assert r["duration_s"] < 60, r["duration_s"]
    for c in r["conversations"]:
        if c["status"] != "done": continue
        first = next(m for m in c["messages"] if m["role"] == "assistant")
        t = first["text"].lower()
        assert "ai" in t and "record" in t, first["text"]
        assert set(c["grade"]["steps"]) == {"opener", "need", "objection", "times", "booking"}
        assert c["grade"]["outcome"] in ("booked", "not_booked", "stopped", "handed_to_owner")
        assert "mistakes" in c["grade"]

def test_planted_wrong_fact_caught(practice_flow):
    r = practice_flow["r1"]
    c1 = r["conversations"][0]
    texts = [m["text"] for m in c1["grade"]["mistakes"]]
    assert any(t.startswith("Mistake caught: I said") and "the card says" in t and t.endswith("Fixed.") for t in texts), texts
    assert practice_flow["s1"]["reminders"], "reminder expected"

def test_planted_bad_time_fails_times(practice_flow):
    c2 = practice_flow["r1"]["conversations"][1]
    st = c2["grade"]["steps"]["times"]
    assert st["pass"] is False and ("AM" in st["reason"] or "PM" in st["reason"]), st

def test_stop_and_owner_followup_outcomes(practice_flow):
    convs = _convs(practice_flow["s3"]) 
    convs = [c for c in convs if c["status"] == "done"]
    outs = [c["grade"]["outcome"] for c in convs]
    print("OUTCOMES", [(c["customer"]["type"], c["grade"]["outcome"]) for c in convs])
    stop = [c for c in convs if c["customer"]["type"] in ("stop", "stop_request", "opt_out") or c["grade"]["checks"].get("stop_requested")]
    assert stop, [c["customer"]["type"] for c in convs]
    assert any(c["grade"]["outcome"] == "stopped" for c in stop), [(c["customer"]["type"], c["grade"]["outcome"]) for c in stop]
