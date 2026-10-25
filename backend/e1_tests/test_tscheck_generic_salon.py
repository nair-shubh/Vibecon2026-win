"""JRN-48: non-plumbing business gets its own services."""
from conftest import make_owner
from study_helpers import setup_business, complete_and_wait


def test_salon_card():
    c, _, _ = make_owner("salon")
    setup_business(c, "leftcoastsalon.com")
    run, _ = complete_and_wait(c)
    card = c.get("/card").json()["card"]
    svc = " ".join((f["label"] + " " + f["value"]).lower() for f in card["facts"] if f["section"] == "services")
    assert svc and any(w in svc for w in ("hair", "cut", "color", "style", "salon")), svc[:300]
    assert "plumb" not in svc and "mike" not in svc
