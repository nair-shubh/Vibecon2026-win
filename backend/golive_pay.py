"""Go Live part 2: Stripe Checkout payment links for bookings, emailed via Resend; status by polling + webhook."""
import re
import asyncio
from datetime import datetime, timedelta
from html import escape
import stripe
from core import db, now, now_iso, logger
from emailer import send_email, EmailError
import payments_routes  # noqa: F401  (configures stripe.api_key / api_base from STRIPE_API_KEY)
import golive_rules as gr

PAY_MAX = 5000.0
LINK_TTL = timedelta(hours=24)
POLL_S = 30
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$")
_FITS = re.compile(r"\b(deposit|visit fee|service call|call[- ]?out|diagnostic|trip fee|trip charge|consultation fee|booking fee|"
                   r"inspection fee|assessment fee|appointment fee)\b", re.I)
_AMOUNT = re.compile(r"\$\s?(\d{1,5}(?:,\d{3})*(?:\.\d{2})?)")


def money(amount: float) -> str:
    return f"${amount:,.2f}".replace(".00", "")


def valid_email(e: str | None) -> str | None:
    e = (e or "").strip().lower()
    return e if e and len(e) <= 254 and EMAIL_RE.match(e) else None


def suggest(card: dict) -> dict | None:
    """Prefill only when exactly one card price/fee clearly is a deposit or visit fee with a single amount."""
    hits = []
    for f in card.get("facts") or []:
        if f["section"] not in ("prices", "fees"):
            continue
        amounts = _AMOUNT.findall(f["value"])
        if _FITS.search(f"{f['label']} {f['value']}") and len(amounts) == 1:
            hits.append((f, float(amounts[0].replace(",", ""))))
    if len(hits) != 1 or not 0 < hits[0][1] <= PAY_MAX:
        return None
    f, amt = hits[0]
    return {"amount": amt, "label": f["label"].strip()[:40].lower()}


def payment_instructions(pay: dict | None, email: str | None) -> str:
    if not pay:
        return "No payment is taken on this call. Don't mention payment or payment links."
    line = f'"I\'ve just emailed you a link to pay the {money(pay["amount"])} {pay["label"]}."'
    ask = (f"Their email on file is {email}. Read it back and ask if it's still the best email for the payment link."
           if email else "Ask for the best email to send the payment link to.")
    return (f"After they pick a time, a {money(pay['amount'])} {pay['label']} holds the booking. {ask} Read the email back "
            f'spelled out letter by letter (for example "j, o, e, at gmail dot com") and get a yes. Then say exactly: {line}')


def decide(payment: dict, s) -> dict:
    """What a Checkout session means for a booking's payment. Paid only if Stripe says so and it matches our record."""
    if payment.get("status") == "paid":
        return {}
    meta = dict(s.get("metadata") or {})
    matches = (s.get("amount_total") == payment["amount_cents"] and (s.get("currency") or "").lower() == "usd"
               and meta.get("booking_id") == payment["booking_id"])
    if s.get("payment_status") == "paid" and s.get("status") == "complete":
        if matches:
            return {"status": "paid", "paid_at": now_iso(), "payment_intent": s.get("payment_intent")}
        logger.error(f"Booking session {s.get('id')} paid but doesn't match the booking")
        return {"status": "mismatch"}
    if s.get("status") == "expired":
        return {"status": "expired"}
    return {}


async def create_link(booking: dict, business: dict, pay: dict, origin: str) -> dict:
    cents = int(round(pay["amount"] * 100))
    name = f"{business['business_name']} – {pay['label']} – {gr.slot_label(booking['slot'])}"[:250]
    s = await asyncio.to_thread(
        stripe.checkout.Session.create, mode="payment", payment_method_types=["card"],
        line_items=[{"price_data": {"currency": "usd", "unit_amount": cents, "product_data": {"name": name}}, "quantity": 1}],
        expires_at=int((now() + LINK_TTL).timestamp()),
        success_url=f"{origin}/paid?session_id={{CHECKOUT_SESSION_ID}}", cancel_url=f"{origin}/paid?cancelled=1",
        metadata={"booking_id": booking["booking_id"], "owner_id": booking["owner_id"], "kind": "booking"},
        **({"customer_email": booking["email"]} if booking.get("email") else {}))
    return {"booking_id": booking["booking_id"], "session_id": s.id, "url": s.url, "amount": pay["amount"], "amount_cents": cents,
            "label": pay["label"], "line_item": name, "status": "no_email", "emailed_to": None, "paid_at": None,
            "confirm_sent": False, "expires_at": (now() + LINK_TTL).isoformat(), "created_at": now_iso()}


def _wrap(business_name: str, heading: str, body: str) -> str:
    biz = escape(business_name)
    return ('<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#F8FAFC"><tr><td style="padding:32px 16px">'
            '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;margin:0 auto;background:#ffffff;'
            'border:1px solid #E2E8F0;border-radius:16px"><tr><td style="padding:32px;font-family:Arial,Helvetica,sans-serif;color:#0F172A">'
            f'<p style="font-size:13px;font-weight:bold;letter-spacing:1px;color:#0D9488;margin:0 0 12px">{biz.upper()}</p>'
            f'<h1 style="font-size:22px;margin:0 0 16px">{escape(heading)}</h1>{body}</td></tr>'
            '<tr><td style="padding:16px 32px;border-top:1px solid #E2E8F0;font-family:Arial,Helvetica,sans-serif;font-size:12px;color:#94A3B8">'
            f'Sent for {biz}. We never ask for your password or card details by email.</td></tr></table></td></tr></table>')


def _p(text: str) -> str:
    return f'<p style="font-size:15px;line-height:24px;color:#475569;margin:0 0 16px">{text}</p>'


async def email_link(booking: dict, business: dict, payment: dict, to: str) -> str:
    when, amt = escape(gr.slot_label(booking["slot"])), escape(money(payment["amount"]))
    body = (_p(f"You're booked for <strong>{when}</strong>. To hold it, please pay the {amt} {escape(payment['label'])}.") +
            f'<p style="margin:0 0 16px"><a href="{escape(payment["url"])}" style="display:inline-block;background:#0F766E;color:#ffffff;'
            f'padding:12px 22px;border-radius:999px;font-weight:bold;text-decoration:none">Pay {amt}</a></p>' +
            _p("The link works for 24 hours. Payment is handled securely by Stripe."))
    return await send_email(to=to, subject=f"{business['business_name']}: pay {money(payment['amount'])} to hold {gr.slot_label(booking['slot'])}",
                            html=_wrap(business["business_name"], "Your booking", body))


async def send_link(booking: dict, business: dict, payment: dict, email: str | None) -> dict:
    if not email:
        return {**payment, "status": "no_email"}
    try:
        await email_link(booking, business, payment, email)
        return {**payment, "status": "link_sent", "emailed_to": email, "emailed_at": now_iso()}
    except (EmailError, ValueError) as e:
        logger.warning(f"Payment link email failed for {booking['booking_id']}: {e}")
        return {**payment, "status": "not_sent", "emailed_to": email, "email_error": "We couldn't send the email."}


async def _confirm(booking: dict, business: dict):
    """Exactly one confirmation email: claim the flag atomically first."""
    claimed = await db.golive_bookings.find_one_and_update(
        {"booking_id": booking["booking_id"], "payment.status": "paid", "payment.confirm_sent": False},
        {"$set": {"payment.confirm_sent": True, "payment.confirm_at": now_iso()}})
    to = claimed and claimed["payment"].get("emailed_to")
    if not to:
        return
    p = claimed["payment"]
    body = _p(f"Thanks! We received your payment of <strong>{escape(money(p['amount']))}</strong> ({escape(p['label'])}).") + \
        _p(f"Your booking with {escape(business['business_name'])} is confirmed for <strong>{escape(gr.slot_label(claimed['slot']))}</strong>.")
    try:
        await send_email(to=to, subject=f"{business['business_name']}: payment received, see you {gr.slot_label(claimed['slot'])}",
                         html=_wrap(business["business_name"], "Payment received", body))
    except (EmailError, ValueError) as e:
        logger.warning(f"Confirmation email failed for {booking['booking_id']}: {e}")
        await db.golive_bookings.update_one({"booking_id": booking["booking_id"]}, {"$set": {"payment.confirm_error": "We couldn't send the email."}})


async def refresh(booking: dict) -> dict:
    p = booking.get("payment")
    if not p or not p.get("session_id") or p["status"] in ("paid", "expired", "mismatch"):
        return booking
    try:
        s = await asyncio.to_thread(stripe.checkout.Session.retrieve, p["session_id"])
    except stripe.error.StripeError as e:
        logger.warning(f"Stripe refresh failed for {booking['booking_id']}: {e}")
        return booking
    upd = decide(p, s.to_dict() if hasattr(s, "to_dict") else dict(s))
    if not upd:
        return booking
    res = await db.golive_bookings.update_one({"booking_id": booking["booking_id"], "payment.status": {"$nin": ["paid", "expired", "mismatch"]}},
                                              {"$set": {f"payment.{k}": v for k, v in upd.items()}})
    if res.modified_count and upd["status"] == "paid":
        business = await db.businesses.find_one({"owner_id": booking["owner_id"]}, {"_id": 0})
        await _confirm(booking, business)
    return await db.golive_bookings.find_one({"booking_id": booking["booking_id"]}, {"_id": 0})


async def refresh_session(session_id: str):
    b = await db.golive_bookings.find_one({"payment.session_id": session_id}, {"_id": 0})
    if b:
        await refresh(b)


async def refresh_owner(owner_id: str):
    unpaid = await db.golive_bookings.find({"owner_id": owner_id, "payment.status": {"$in": ["link_sent", "no_email", "not_sent"]}},
                                           {"_id": 0}).to_list(200)
    await asyncio.gather(*(refresh(b) for b in unpaid))


def totals(bookings: list, tz) -> dict:
    today = now().astimezone(tz).date()
    paid = [b["payment"] for b in bookings if (b.get("payment") or {}).get("status") == "paid"]
    return {"total": round(sum(p["amount"] for p in paid), 2),
            "today": round(sum(p["amount"] for p in paid if datetime.fromisoformat(p["paid_at"]).astimezone(tz).date() == today), 2),
            "paid_count": len(paid)}


async def pay_worker():
    while True:
        await asyncio.sleep(POLL_S)
        try:
            for b in await db.golive_bookings.find({"payment.status": {"$in": ["link_sent", "no_email", "not_sent"]}}, {"_id": 0}).to_list(1000):
                await refresh(b)
        except Exception:
            logger.exception("Payment poll failed")
