"""Go Live part 2: payment amount, Stripe Checkout links (TEST key only), emailed links, status, idempotent confirmation.
Calls are SIMULATED. Emails go only to Resend's test inbox delivered@resend.dev. No real charges."""
import os
import sys
import time
import asyncio
import pytest
import requests
import stripe

sys.path.insert(0, "/app/backend")
sys.path.insert(0, "/app/backend/tests")
from dotenv import load_dotenv  # noqa: E402
load_dotenv("/app/backend/.env")
import golive_pay as gp  # noqa: E402
import golive_rules as gr  # noqa: E402
from test_golive import BASE, DB, SFX, _owner, _view, _by_name, _wait_active, _say, _area_in_window  # noqa: E402

TEST_INBOX = "delivered@resend.dev"
assert not os.environ["STRIPE_API_KEY"].startswith(("sk_live", "rk_live")), "Payment tests must never run with a live Stripe key"


def _fact(section, label, value):
    return {"section": section, "label": label, "value": value}


def test_suggest_only_when_exactly_one_clear_fee():
    one = {"facts": [_fact("prices", "Drain cleaning", "Starts at $150"), _fact("fees", "Service call fee", "$89")]}
    assert gp.suggest(one) == {"amount": 89.0, "label": "service call fee"}
    two = {"facts": one["facts"] + [_fact("fees", "Deposit", "$50 deposit to hold a date")]}
    assert gp.suggest(two) is None
    assert gp.suggest({"facts": [_fact("prices", "Pricing", "No prices listed for now")]}) is None
    assert gp.suggest({"facts": [_fact("fees", "Diagnostic fee", "$99 or $125 after hours")]}) is None


def test_instructions_and_decide():
    pay = {"amount": 49.5, "label": "deposit"}
    assert '"I\'ve just emailed you a link to pay the $49.50 deposit."' in gp.payment_instructions(pay, None)
    assert "spelled out letter by letter" in gp.payment_instructions(pay, None)
    assert "on file is a@b.co" in gp.payment_instructions(pay, "a@b.co")
    assert "Don't mention payment" in gp.payment_instructions(None, None)
    p = {"booking_id": "bk_1", "amount_cents": 4950, "status": "link_sent"}
    ok = {"id": "cs", "status": "complete", "payment_status": "paid", "amount_total": 4950, "currency": "usd", "metadata": {"booking_id": "bk_1"}}
    assert gp.decide(p, ok)["status"] == "paid"
    assert gp.decide(p, {**ok, "amount_total": 100})["status"] == "mismatch"
    assert gp.decide(p, {**ok, "metadata": {"booking_id": "bk_2"}})["status"] == "mismatch"
    assert gp.decide(p, {**ok, "status": "expired", "payment_status": "unpaid"}) == {"status": "expired"}
    assert gp.decide(p, {**ok, "status": "open", "payment_status": "unpaid"}) == {}
    assert gp.decide({**p, "status": "paid"}, ok) == {}
    assert gp.totals([{"payment": {"status": "paid", "amount": 10, "paid_at": "2000-01-01T00:00:00+00:00"}},
                      {"payment": {"status": "link_sent", "amount": 99}}], gr.tz_for("+14155552671")) == {"total": 10, "today": 0, "paid_count": 1}


def test_confirmation_email_sent_once(monkeypatch):
    sent = []

    async def fake_send(**kw):
        sent.append(kw["to"])
        return "id"
    monkeypatch.setattr(gp, "send_email", fake_send)
    bid = f"bk_conf_{SFX}"
    DB.golive_bookings.insert_one({"booking_id": bid, "owner_id": f"tscheck-conf-{SFX}", "business_id": f"biz_conf_{SFX}", "slot": "2099-01-05T09:00",
                                   "payment": {"status": "paid", "amount": 20, "label": "deposit", "confirm_sent": False, "emailed_to": TEST_INBOX}})

    async def run():
        b = DB.golive_bookings.find_one({"booking_id": bid})
        await asyncio.gather(*(gp._confirm(b, {"business_name": "Glow"}) for _ in range(5)))
    try:
        asyncio.run(run())
        assert sent == [TEST_INBOX]
    finally:
        DB.golive_bookings.delete_many({"booking_id": bid})


@pytest.fixture(scope="module")
def env():
    a, b = f"tscheck-pay-a-{SFX}", f"tscheck-pay-b-{SFX}"
    (ha, biz), (hb, _) = _owner(a), _owner(b)
    yield {"a": ha, "b": hb, "biz": biz, "uid": a, "sim": {**ha, "X-Simulate-Retell": "1"}}
    for uid in (a, b):
        DB.users.delete_many({"user_id": uid})
        DB.user_sessions.delete_many({"user_id": uid})
        for c in ("businesses", "business_cards", "practice", "contacts", "golive_people", "golive_calls", "golive_bookings", "golive_state"):
            DB[c].delete_many({"owner_id": uid})


def _put(h, body):
    return requests.put(f"{BASE}/golive/payment", headers=h, json=body, timeout=10)


def _book(env, person, extra_turns=()):
    requests.patch(f"{BASE}/golive/people/{person['person_id']}", headers=env["a"], json={"consent": True}, timeout=10).raise_for_status()
    c = _wait_active(env["uid"])
    assert c and c["person_id"] == person["person_id"]
    s1 = gr.slot_label(c["free_slots"][0])
    res = requests.post(f"{BASE}/test/golive/calls/active/inject", headers=env["a"], timeout=120, json={"transcript_object": _say(
        c["opener"], "Hi, sure.", f"I have {s1} or {gr.slot_label(c['free_slots'][1])}. Would either work?", f"{s1} please.",
        *extra_turns, "Great, you're booked. Thanks!", "Bye.")}).json()
    assert res["person"]["status"] == "booked", res["person"]
    return DB.golive_bookings.find_one({"person_id": person["person_id"]}, {"_id": 0})


def test_payment_settings_validation_and_prefill(env):
    v = _view(env["a"])
    assert v["payment"] is None and v["payment_suggestion"] is None  # card has one price, no deposit/visit fee
    assert _put(env["a"], {"amount": 0, "label": "deposit"}).status_code == 422
    assert _put(env["a"], {"amount": 9999, "label": "deposit"}).status_code == 422
    assert _put(env["a"], {"amount": 40, "label": ""}).status_code == 422
    assert _put(env["b"], {"amount": 40, "label": "deposit"}).status_code == 200
    assert _view(env["a"])["payment"] is None  # owner isolation


def test_no_amount_means_no_link_then_links_emailed(env):
    area = _area_in_window()
    rows = (f"Nora Amount, {area}5552601, no amount yet\nEve Mail, {area}5552602, {TEST_INBOX}, wants a groom\n"
            f"Sam Spoken, {area}5552603, called last week\nNed Noemail, {area}5552604, wants a trim")
    r = requests.post(f"{BASE}/golive/people/paste", headers=env["a"], json={"text": rows}, timeout=10).json()
    assert r["added"] == 4
    v = _view(env["a"])
    eve = _by_name(v, "Eve Mail")
    assert eve["email"] == TEST_INBOX and eve["note"] == "wants a groom"
    assert requests.patch(f"{BASE}/golive/people/{eve['person_id']}", headers=env["a"], json={"email": "not-an-email"}, timeout=10).status_code == 422
    requests.post(f"{BASE}/golive/start", headers=env["sim"], json={"origin_url": "https://example.com"}, timeout=10).raise_for_status()
    b0 = _book(env, _by_name(v, "Nora Amount"))
    assert b0["payment"] is None
    # amount set → link
    assert _put(env["a"], {"amount": 49.5, "label": "deposit"}).json()["payment"] == {"amount": 49.5, "label": "deposit"}
    b1 = _book(env, eve)
    p = b1["payment"]
    assert p["status"] == "link_sent" and p["emailed_to"] == TEST_INBOX and p["session_id"].startswith("cs_test_"), p
    s = stripe.checkout.Session.retrieve(p["session_id"], expand=["line_items"])
    assert s.amount_total == 4950 and s.mode == "payment" and s.metadata["booking_id"] == b1["booking_id"]
    assert s.line_items.data[0].description == f"Glow Dog Grooming – deposit – {gr.slot_label(b1['slot'])}"
    assert 23 * 3600 < s.expires_at - time.time() <= 24 * 3600
    assert "/paid?session_id=" in s.success_url
    # email captured on the call (spelled out + confirmed)
    sam = _by_name(v, "Sam Spoken")
    b2 = _book(env, sam, ("What's the best email for the payment link?", "It's delivered at resend dot dev.",
                          "Thanks. That's d, e, l, i, v, e, r, e, d, at resend dot dev. Is that right?", "Yes, that's right.",
                          "I've just emailed you a link to pay the $49.50 deposit.", "Thanks."))
    assert DB.golive_people.find_one({"person_id": sam["person_id"]})["email"] == TEST_INBOX
    assert b2["payment"]["status"] == "link_sent" and b2["payment"]["emailed_to"] == TEST_INBOX
    # no email → copy link yourself
    b3 = _book(env, _by_name(v, "Ned Noemail"))
    assert b3["payment"]["status"] == "no_email" and b3["payment"]["url"].startswith("https://")
    v = _view(env["a"])
    shown = {b["booking_id"]: b for b in v["bookings"]}
    assert shown[b1["booking_id"]]["payment"]["status"] == "link_sent" and shown[b3["booking_id"]]["payment"]["status"] == "no_email"
    assert v["money"] == {"total": 0, "today": 0, "paid_count": 0}
    assert len({b["slot"] for b in v["bookings"]}) == len(v["bookings"])  # never double-booked
    # webhook for an unpaid booking session: re-fetched from Stripe, stays unpaid
    r = requests.post(f"{BASE}/webhook/stripe", timeout=20, json={"type": "checkout.session.completed",
                      "data": {"object": {"id": p["session_id"], "metadata": {"booking_id": b1["booking_id"]}, "payment_status": "paid"}}})
    assert r.status_code == 200
    assert DB.golive_bookings.find_one({"booking_id": b1["booking_id"]})["payment"]["status"] == "link_sent"
    assert all(b["booking_id"] not in str(_view(env["b"])["bookings"]) for b in (b1, b2, b3))
