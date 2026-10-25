def test_lessons_keep_undo_and_used(practice_flow):
    props = practice_flow["props"]
    assert 1 <= len(props) <= 2, props
    assert practice_flow["keep"].status_code == 200
    kept_id = props[0]["lesson_id"]
    after = practice_flow["after_decide"]["lessons"]
    assert any(l["lesson_id"] == kept_id and l["status"] == "kept" for l in after)
    if len(props) > 1:
        assert practice_flow["drop"].status_code == 200
        assert not any(l["lesson_id"] == props[1]["lesson_id"] for l in after)
    used = practice_flow["r2"].get("lessons_used") or []
    assert props[0]["text"] in used, used
    if len(props) > 1:
        assert props[1]["text"] not in used

def test_fact_changing_lesson_filtered(practice_flow):
    assert practice_flow["r1"]["lessons_dropped_unsafe"] >= 1, practice_flow["r1"]["lessons_dropped_unsafe"]

def test_chart_matches_outcomes(practice_flow):
    s = practice_flow["s3"]
    for r in [x for x in s["runs"] if x["kind"] == "practice"]:
        pt = next(p for p in s["chart"] if p["round"] == r["n"])
        assert pt["booked"] == sum(c["status"] == "done" and c["grade"]["outcome"] == "booked" for c in r["conversations"])

def test_generation_failure_round_completes(practice_flow):
    r = practice_flow["r2"]
    assert r["status"] == "done"
    assert r["conversations"][0]["status"] != "done", r["conversations"][0]["status"]
