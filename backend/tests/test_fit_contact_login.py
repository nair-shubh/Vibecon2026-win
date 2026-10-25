"""Fix 3b: teaching questions fit the business type. Fix 4: contact info said on a call becomes a Contact fact.
Judge login: only the demo account can use passwords, wrong passwords are rate-limited (the demo account itself is never used here)."""
import sys
import uuid
import requests

sys.path.insert(0, "/app/backend")
sys.path.insert(0, "/app/backend/tests")
from test_golive import BASE, DB, SFX, _owner  # noqa: E402

SIM = {"X-Simulate-Retell": "1"}


def _f(section, label, value):
    return {"fact_id": f"f_{uuid.uuid4().hex[:6]}", "section": section, "label": label, "value": value, "source_type": "website",
            "source_ref": "https://example.com", "evidence_quote": value}


def _m(section, label, text):
    return {"missing_id": f"m_{uuid.uuid4().hex[:6]}", "section": section, "label": label, "text": text}


MISSING = [_m("service_area", "Service area", "No service area listed"), _m("fees", "After-hours or emergency fee", "No after-hours or emergency fee listed"),
           _m("other", "Contact details", "No phone, email, or contact details listed")]
CARDS = {
    "software": ("Valiq Software", [_f("services", "Accessibility audits", "Automated WCAG accessibility scanning for websites, sold as a SaaS subscription"),
                                    _f("services", "Compliance reports", "Downloadable ADA compliance reports for web apps"),
                                    _f("other", "Delivery", "100% online software, no on-site visits")]),
    "plumber": ("Kingwood Plumbing", [_f("services", "Drain cleaning", "Drain cleaning for homes"), _f("services", "Water heaters", "Water heater repair and install"),
                                      _f("prices", "Drain cleaning", "Starts at $150")]),
}


def _setup(kind):
    uid = f"tscheck-fit-{kind}-{SFX}"
    h, _ = _owner(uid, passed=False)
    name, facts = CARDS[kind]
    DB.businesses.update_one({"owner_id": uid}, {"$set": {"business_name": name}})
    DB.business_cards.update_one({"owner_id": uid}, {"$set": {"facts": facts, "missing": [dict(m) for m in MISSING], "confirmed_at": None,
                                                              "business_kind": None}})
    return uid, h


def _cleanup(uid):
    DB.users.delete_many({"user_id": uid})
    DB.user_sessions.delete_many({"user_id": uid})
    for c in ("businesses", "business_cards", "practice", "contacts", "teaching_calls"):
        DB[c].delete_many({"owner_id": uid})


def test_questions_fit_software_vs_trade():
    (su, sh), (pu, ph) = _setup("software"), _setup("plumber")
    try:
        sq = requests.get(f"{BASE}/calls/questions", headers=sh, timeout=60).json()["questions"]
        pq = requests.get(f"{BASE}/calls/questions", headers=ph, timeout=60).json()["questions"]
        skinds = {q["kind"] for q in sq}
        stext = " ".join(q["text"].lower() for q in sq)
        assert "emergency" not in skinds and "after-hours" not in stext and "service area" not in stext, sq
        assert "emergency" in {q["kind"] for q in pq} and any(q["section"] == "service_area" for q in pq), pq
        scard, pcard = DB.business_cards.find_one({"owner_id": su}), DB.business_cards.find_one({"owner_id": pu})
        assert scard["business_kind"]["applies"]["service_area"] is False and scard["business_kind"]["applies"]["emergency"] is False
        assert {m["section"] for m in scard["missing"]} == {"contact"}  # non-applicable Missing items dropped from the card
        assert {"service_area", "fees", "contact"} <= {m["section"] for m in pcard["missing"]}
        assert any(q["section"] == "contact" for q in sq) and any(q["section"] == "contact" for q in pq)  # contact is now asked
    finally:
        _cleanup(su)
        _cleanup(pu)


def test_contact_said_on_call_becomes_contact_fact():
    uid, h = _setup("software")
    try:
        r = requests.post(f"{BASE}/calls/start", headers={**h, **SIM}, timeout=60)
        assert r.status_code == 200, r.text
        call = r.json()
        call = call.get("call") or call
        qs = call["questions"]
        cq = next(q for q in qs if q["section"] == "contact")
        t = [{"role": "agent", "content": "Hi, this is Ava, an AI assistant for Valiq Software. This call is recorded."},
             {"role": "agent", "content": cq["text"]},
             {"role": "user", "content": "Customers can email us at hello at valiq dot io, or use the contact page on our website. "
                                         "Our phone is four one five, five five five, two six seven one."}]
        r = requests.post(f"{BASE}/test/calls/{call['call_id']}/inject", headers=h, json={"outcome": "completed", "transcript_object": t}, timeout=180)
        assert r.status_code == 200, r.text
        card = DB.business_cards.find_one({"owner_id": uid})
        contact = [f for f in card["facts"] if f["section"] == "contact"]
        assert contact and all(f["source_type"] == "call" for f in contact), card["facts"]
        vals = " ".join(f["value"].lower() for f in contact)
        assert "contact page" in vals or "valiq.io" in vals or "hello" in vals
        assert not [m for m in card["missing"] if m["section"] == "contact"]
    finally:
        _cleanup(uid)


def test_password_login_only_demo_and_rate_limited():
    email = f"tscheck-nobody-{SFX}@example.com"
    for _ in range(5):
        r = requests.post(f"{BASE}/auth/password", json={"email": email, "password": "wrong"}, timeout=10)
        assert r.status_code == 401 and r.json()["detail"] == "That email and password don't match."
    assert requests.post(f"{BASE}/auth/password", json={"email": email, "password": "wrong"}, timeout=10).status_code == 429
    DB.login_attempts.delete_many({"key": {"$regex": email}})
    # a normal (Google) account can't sign in with a password
    uid = f"tscheck-pw-{SFX}"
    DB.users.insert_one({"user_id": uid, "email": f"{uid}@example.com", "name": "x", "is_test": True})
    try:
        assert requests.post(f"{BASE}/auth/password", json={"email": f"{uid}@example.com", "password": "x"}, timeout=10).status_code == 401
    finally:
        DB.users.delete_many({"user_id": uid})
        DB.login_attempts.delete_many({"key": {"$regex": uid}})
    assert DB.users.count_documents({"is_demo": True}) <= 1
