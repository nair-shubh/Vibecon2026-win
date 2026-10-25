from practice_helpers import clone_owner

def test_unconfirmed_card_blocks():
    c, *_ = clone_owner("unconf", confirmed=False)
    r = c.post("/practice/rounds")
    assert r.status_code == 400 and r.json()["detail"] == "Confirm your card first"
    assert c.get("/practice").json()["card_confirmed"] is False

def test_confirmed_open_times_from_card_hours():
    c, *_ = clone_owner("otimes")
    s = c.get("/practice").json()
    assert s["card_confirmed"] is True
    w = s["open_times"]["weekly"]
    # plumbing card: Mon-Fri 7-6, Sat 8-2, closed Sunday
    assert w["monday"] and w["monday"][0][0] == "07:00", w
    assert w["sunday"] == [], w
    c2, *_ = clone_owner("otv", src="test-practice-valiq")
    s2 = c2.get("/practice").json()
    assert s2["open_times"].get("default_used") is True and "9" in s2["open_times"]["note"]
