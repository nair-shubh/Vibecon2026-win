"""Go Live part 1: consented customer list, one-at-a-time sales calls via Retell, outcomes, bookings (no double-booking)."""
import os
import csv
import io
import asyncio
from datetime import datetime, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File, Response
from pydantic import BaseModel
from pymongo.errors import DuplicateKeyError
from core import db, get_current_user, now, now_iso, logger, test_hooks_allowed
from business import get_business
from card_store import get_card, new_id
from validation import normalize_phone, format_phone
from storage import get_object
import retell_client as rc
import practice_routes as pr
import practice_ai as pa
import golive_rules as gr
import golive_pay as gp
import learning
from golive_ai import read_outcome
from call_merge import conversation
from ai_card import norm
from call_questions import disclosure, biz_label
from calls import _copy_recording, NO_ANSWER_REASONS, RECORDING_WAIT
from catalog import DEFAULT_ASSISTANT_NAME
from payments_routes import _origin

router = APIRouter(prefix="/api", tags=["go-live"])
STALE = timedelta(minutes=15)
POLL_S = 3
_busy: set = set()


async def ensure_indexes():
    await db.golive_bookings.create_index([("business_id", 1), ("slot", 1)], unique=True)
    await db.golive_people.create_index([("owner_id", 1), ("phone_e164", 1)], unique=True)
    await db.golive_calls.create_index([("owner_id", 1), ("active", 1)], unique=True, partialFilterExpression={"active": True})


# ---------- gate + context ----------
async def _ctx(user: dict) -> tuple:
    business = await get_business(user)
    card = await get_card(user["user_id"], business["business_id"])
    doc = await db.practice.find_one({"owner_id": user["user_id"]}, {"_id": 0}) or {"runs": []}
    return business, card, doc, pr.golive_state(doc, card)


async def _gate(user: dict) -> tuple:
    business, card, doc, state = await _ctx(user)
    if not state["enabled"]:
        raise HTTPException(status_code=403, detail=state["message"])
    return business, card, doc


async def _free_slots(owner_id: str, business: dict, card: dict, doc: dict) -> tuple:
    ot = await pr._open_times(doc, card) if doc.get("owner_id") else await pa.build_open_times(card)
    taken = {b["slot"] for b in await db.golive_bookings.find({"business_id": business["business_id"]}, {"slot": 1}).to_list(1000)}
    tz = gr.tz_for(business.get("cell_phone_e164"))
    return gr.open_slots(ot["weekly"], tz, now(), taken), tz


# ---------- people ----------
def _person(owner_id, name, phone, note, source, ref=None, email=None) -> dict:
    return {"person_id": new_id("pp"), "owner_id": owner_id, "name": name.strip()[:80] or "Customer", "phone_e164": phone,
            "note": (note or "").strip()[:200], "email": gp.valid_email(email), "source": source, "source_ref": ref, "consent": False, "dnc": False,
            "status": "waiting", "next_call_at": None, "last_call_day": None, "summary": None, "outcome": None,
            "booked_slot": None, "callback_at": None, "last_call_id": None, "transcript_object": [], "has_recording": False,
            "created_at": now_iso()}


async def _add(people: list) -> dict:
    added = 0
    for p in people:
        try:
            await db.golive_people.insert_one(dict(p))
            added += 1
        except DuplicateKeyError:
            pass
    return {"added": added, "duplicates": len(people) - added}


def _parse_rows(text: str, owner_id: str, source: str) -> tuple:
    rows, bad = [], []
    for i, row in enumerate(csv.reader(io.StringIO(text.replace("\t", ",")))):
        cells = [c.strip() for c in row]
        if not any(cells):
            continue
        email = next((c for c in cells if gp.valid_email(c)), None)
        cells = [c for c in cells if c != email]
        name, phone, note = (cells + ["", "", ""])[:2] + [", ".join(c for c in cells[2:] if c)]
        e164 = normalize_phone(phone)
        if not e164:
            if i == 0 and "phone" in ",".join(cells).lower():
                continue
            bad.append({"row": i + 1, "text": ", ".join(cells)[:120], "reason": "Phone number isn't valid"})
            continue
        rows.append(_person(owner_id, name, e164, note, source, email=email))
    return rows, bad


async def _sync_onboarding(owner_id: str):
    known = {p["source_ref"] for p in await db.golive_people.find({"owner_id": owner_id, "source": "onboarding"}, {"source_ref": 1}).to_list(5000)}
    new = [_person(owner_id, c.get("name") or "", c["phone_e164"], c.get("notes") or "", "onboarding", c["contact_id"])
           for c in await db.contacts.find({"owner_id": owner_id}, {"_id": 0}).to_list(5000)
           if c.get("phone_e164") and c["contact_id"] not in known]
    if new:
        await _add(new)


def _public_person(p: dict, at: datetime, owner_e164: str | None) -> dict:
    out = {k: v for k, v in p.items() if k not in ("_id", "owner_id")}
    out["phone_display"] = format_phone(p["phone_e164"])
    tz = gr.tz_for(p["phone_e164"], owner_e164)
    out["timezone"] = tz.key
    out["booked_label"] = gr.slot_label(p["booked_slot"]) if p.get("booked_slot") else None
    out["callback_label"] = (datetime.fromisoformat(p["callback_at"]).astimezone(tz).strftime("%a %-I%p").replace("AM", "am").replace("PM", "pm")
                             if p.get("callback_at") else None)
    eligible = p["consent"] and not p["dnc"] and p["status"] in ("waiting", "callback")
    out["is_owner"] = gr.is_owner_row(p, owner_e164)
    out["owner_calls_left"] = gr.OWNER_DAILY_CAP - gr.owner_calls_today(p, at, tz) if out["is_owner"] else None
    out["waiting_window"] = bool(eligible and not out["is_owner"] and at.astimezone(tz).hour not in range(gr.WINDOW_START, gr.WINDOW_END))
    return out


# ---------- dialer ----------
async def _eligible(owner_id: str, owner_e164: str | None) -> Optional[dict]:
    at = now()
    for p in await db.golive_people.find({"owner_id": owner_id, "consent": True, "dnc": False, "status": {"$in": ["waiting", "callback"]}},
                                         {"_id": 0}).sort("created_at", 1).to_list(5000):
        if p.get("next_call_at") and p["next_call_at"] > at.isoformat():
            continue
        if gr.may_call(p, owner_e164, at):
            return p
    return None


async def _dial(owner_id: str, state: dict):
    business = await db.businesses.find_one({"owner_id": owner_id}, {"_id": 0})
    person = await _eligible(owner_id, business.get("cell_phone_e164"))
    if not person:
        return
    card = await get_card(owner_id, business["business_id"])
    doc = await db.practice.find_one({"owner_id": owner_id}, {"_id": 0}) or {"runs": []}
    if not pr.golive_state(doc, card)["enabled"]:
        await db.golive_state.update_one({"owner_id": owner_id}, {"$set": {"running": False}})
        return
    slots, owner_tz = await _free_slots(owner_id, business, card, doc)
    ptz = gr.tz_for(person["phone_e164"], business.get("cell_phone_e164"))
    self_test = gr.is_owner_row(person, business.get("cell_phone_e164"))
    pb_v = learning.version(doc)
    call = {"call_id": new_id("gl"), "owner_id": owner_id, "business_id": business["business_id"], "person_id": person["person_id"],
            "active": True, "status": "dialing", "simulated": state.get("simulated", False), "free_slots": slots,
            "retell_call_id": None, "self_test": self_test, **learning.stamp(doc, card), "created_at": now_iso()}
    try:
        await db.golive_calls.insert_one(dict(call))
    except DuplicateKeyError:
        return
    # consent/DNC re-checked atomically right before dialing (enforced here, not just in the UI)
    today = now().astimezone(ptz).date().isoformat()
    counts = {"owner_day": today, "owner_count": gr.owner_calls_today(person, now(), ptz) + 1} if self_test else {}
    claimed = await db.golive_people.find_one_and_update(
        {"person_id": person["person_id"], "consent": True, "dnc": False, "status": {"$in": ["waiting", "callback"]}},
        {"$set": {"status": "calling", "last_call_day": today, "last_call_id": call["call_id"], "next_call_at": None, **counts}})
    if not claimed:
        await db.golive_calls.update_one({"call_id": call["call_id"]}, {"$set": {"active": False, "status": "skipped"}})
        return
    assistant = business.get("assistant_name") or DEFAULT_ASSISTANT_NAME
    pay = state.get("payment")
    variables = {"opener": disclosure(assistant, biz_label(business)), "assistant_name": assistant,
                 "payment_instructions": gp.payment_instructions(pay, person.get("email")), "person_email": person.get("email") or "",
                 "pay_amount": gp.money(pay["amount"]) if pay else "", "pay_label": pay["label"] if pay else "",
                 "business_name": business["business_name"], "person_name": person["name"],
                 "person_note": (person["note"] or "(no note)") + (f" Last call with them: {person['summary']}" if person.get("summary") else ""),
                 "owner_first_name": (business.get("owner_name") or "the owner").split()[0], "card_facts": pa.card_facts_text(card),
                 "lessons": "\n".join(f"- {t}" for t in pr.doc_lessons(doc)) or "- (none)",
                 "free_slots": "\n".join(f"- {gr.slot_label(s)} ({owner_tz.key.split('/')[-1].replace('_', ' ')} time)" for s in slots[:40]) or "- (none: say the owner will call to set a time)"}
    try:
        if call["simulated"]:
            fields = {"retell_call_id": f"sim_{call['call_id']}", "status": "ringing"}
        else:
            owner = await db.users.find_one({"user_id": owner_id}, {"_id": 0})
            voice = await rc.voice_for(business.get("voice_preset_id", "friendly_calm"))
            agent = await rc.agent_for(rc.model(), voice, "sales", lessons=variables["lessons"], owner_key=f"{owner_id}:pb{pb_v}")
            r = await rc.create_call(person["phone_e164"], agent, variables, {"owner_id": owner_id, "golive_call_id": call["call_id"]},
                                     owner, state.get("test_request", True))
            fields = {"retell_call_id": r["call_id"], "status": "ringing"}
        await db.golive_calls.update_one({"call_id": call["call_id"]}, {"$set": {**fields, "opener": variables["opener"]}})
    except Exception as e:
        logger.warning(f"Go Live call failed to start for {person['person_id']}: {type(e).__name__}: {e}")
        await db.golive_calls.update_one({"call_id": call["call_id"]}, {"$set": {"active": False, "status": "failed", "error": type(e).__name__}})
        await db.golive_people.update_one({"person_id": person["person_id"]}, {"$set": {
            "status": "failed", "summary": "Couldn't place this call." + (" Real calls are blocked for test accounts." if isinstance(e, rc.RealCallBlocked) else "")}})


async def _payment_for(booking: dict, business: dict):
    """Booked + an amount set → one Stripe Checkout link for this booking, emailed if we have an email."""
    st = await db.golive_state.find_one({"owner_id": booking["owner_id"]}, {"_id": 0}) or {}
    pay, origin = st.get("payment"), st.get("origin")
    if not pay or not origin:
        return
    try:
        payment = await gp.create_link(booking, business, pay, origin)
    except Exception as e:
        logger.warning(f"Payment link failed for {booking['booking_id']}: {type(e).__name__}: {e}")
        payment = {"status": "failed", "amount": pay["amount"], "label": pay["label"], "error": "We couldn't create the payment link."}
    else:
        payment = await gp.send_link(booking, business, payment, booking.get("email"))
    await db.golive_bookings.update_one({"booking_id": booking["booking_id"]}, {"$set": {"payment": payment}})


async def process(call: dict, data: dict):
    if call["call_id"] in _busy:
        return
    _busy.add(call["call_id"])
    try:
        business = await db.businesses.find_one({"owner_id": call["owner_id"]}, {"_id": 0})
        person = await db.golive_people.find_one({"person_id": call["person_id"]}, {"_id": 0})
        ptz = gr.tz_for(person["phone_e164"], business.get("cell_phone_e164"))
        lines = conversation(data.get("transcript_object"))
        reason = data.get("disconnection_reason") or ""
        upd = {"transcript_object": data.get("transcript_object") or [], "callback_at": None, "booked_slot": None,
               "last_direction": call.get("direction") or "outbound"}
        if reason in NO_ANSWER_REASONS or not any(w == "OWNER" for w, _ in lines):
            upd.update(status="no_answer", outcome="no_answer",
                       summary="Reached voicemail." if reason == "voicemail_reached" else "No answer.")
        else:
            labels = {s: gr.slot_label(s) for s in call["free_slots"]}
            res = await read_outcome(lines, call["free_slots"], labels, now().astimezone(ptz).strftime("%A %Y-%m-%d %H:%M"))
            upd.update(summary=res["summary"], outcome=res["outcome"])
            if gp.valid_email(res["email"]):
                upd["email"] = person["email"] = gp.valid_email(res["email"])
            tool_bk = await db.golive_bookings.find_one({"$or": [{"call_id": call["call_id"]}, {"retell_call_id": call.get("retell_call_id") or "-"}]}, {"_id": 0})
            if call.get("direction") == "inbound" and person.get("consent_call") == call.get("retell_call_id") and person.get("consent"):
                if norm(person.get("consent_quote") or "x") not in norm(" ".join(t for w, t in lines if w == "OWNER")):
                    upd.update(consent=False, consent_quote=None)  # consent must be in the caller's own words
            if res["outcome"] == "dnc":
                upd.update(status="dnc", dnc=True, dnc_at=now_iso())
            elif tool_bk:  # booked during the call by the booking tool
                upd.update(status="booked", booked_slot=tool_bk["slot"], outcome="booked")
            elif res["outcome"] == "booked":
                card = await get_card(call["owner_id"], business["business_id"])
                doc = await db.practice.find_one({"owner_id": call["owner_id"]}, {"_id": 0}) or {"runs": []}
                free, _ = await _free_slots(call["owner_id"], business, card, doc)
                booked = None
                if res["slot"] in free:
                    booked = {"booking_id": new_id("bk"), "owner_id": call["owner_id"], "business_id": business["business_id"],
                              "slot": res["slot"], "person_id": person["person_id"], "name": person["name"], "note": person["note"],
                              "email": person.get("email"), "call_id": call["call_id"], "payment": None, "created_at": now_iso()}
                    try:
                        await db.golive_bookings.insert_one(dict(booked))
                    except DuplicateKeyError:
                        booked = None
                if booked:
                    upd.update(status="booked", booked_slot=res["slot"])
                    await _payment_for(booked, business)
                else:
                    nxt = gr.next_allowed(now(), ptz, now().astimezone(ptz).date().isoformat())
                    upd.update(status="callback", outcome="callback", callback_at=nxt.isoformat(), next_call_at=nxt.isoformat(),
                               summary=(res["summary"] + " That time was no longer free, so I'll call back to pick another.").strip())
            elif res["outcome"] == "callback":
                wanted = now()
                try:
                    if res["callback_at"]:
                        wanted = max(now(), datetime.fromisoformat(res["callback_at"]).replace(tzinfo=ptz))
                except ValueError:
                    pass
                nxt = gr.next_allowed(wanted, ptz, now().astimezone(ptz).date().isoformat())
                upd.update(status="callback", callback_at=nxt.isoformat(), next_call_at=nxt.isoformat())
            else:
                upd.update(status="not_interested")
        path = None if call["simulated"] else await _copy_recording(call, data.get("recording_url"))
        upd["has_recording"] = bool(path)
        dur = data.get("duration_ms") or ((data.get("end_timestamp") or 0) - (data.get("start_timestamp") or 0))
        await db.golive_calls.update_one({"call_id": call["call_id"]}, {"$set": {
            "active": False, "inbound_open": False, "status": "done", "recording_path": path, "transcript_object": upd["transcript_object"],
            "outcome": upd["outcome"], "summary": upd["summary"], "ended_at": now_iso(), "disconnection_reason": reason,
            "duration_s": round(max(dur, 0) / 1000, 1), "person_name": person["name"]}})
        await db.golive_people.update_one({"person_id": person["person_id"]}, {"$set": upd})
        if upd["outcome"] != "no_answer":
            asyncio.create_task(learning.grade_call(call["call_id"]))
    except Exception:
        logger.exception(f"Go Live outcome processing failed for {call['call_id']}")
        await db.golive_calls.update_one({"call_id": call["call_id"]}, {"$set": {"active": False, "inbound_open": False, "status": "failed"}})
        await db.golive_people.update_one({"person_id": call["person_id"], "status": "calling"},
                                          {"$set": {"status": "failed", "summary": "Couldn't finish reading this call."}})
    finally:
        _busy.discard(call["call_id"])


async def _poll(call: dict):
    try:
        data = await rc.get_call(call["retell_call_id"])
    except Exception as e:
        logger.warning(f"Go Live get-call failed for {call['call_id']}: {e}")
        return
    if data.get("call_status") in ("registered", "ongoing"):
        if data["call_status"] == "ongoing" and call["status"] != "in_progress":
            await db.golive_calls.update_one({"call_id": call["call_id"]}, {"$set": {"status": "in_progress"}})
        return
    ended = data.get("end_timestamp")
    waited = ended and now() - datetime.fromtimestamp(ended / 1000, tz=now().tzinfo) > RECORDING_WAIT
    if data.get("call_status") == "ended" and not data.get("recording_url") and not waited and data.get("transcript_object"):
        return
    await process(call, data)


async def _tick():
    for c in await db.golive_calls.find({"inbound_open": True, "simulated": False}, {"_id": 0}).to_list(200):
        if c["call_id"] not in _busy:
            asyncio.create_task(_poll(c))
    for c in await db.golive_calls.find({"active": True}, {"_id": 0}).to_list(500):
        if datetime.fromisoformat(c["created_at"]) < now() - STALE:
            await db.golive_calls.update_one({"call_id": c["call_id"]}, {"$set": {"active": False, "status": "failed", "error": "stale"}})
            await db.golive_people.update_one({"person_id": c["person_id"], "status": "calling"},
                                              {"$set": {"status": "failed", "summary": "The call didn't finish."}})
        elif not c["simulated"] and c.get("retell_call_id") and c["call_id"] not in _busy:
            asyncio.create_task(_poll(c))
    for st in await db.golive_state.find({"running": True, "paused": False}, {"_id": 0}).to_list(500):
        if not await db.golive_calls.find_one({"owner_id": st["owner_id"], "active": True}):
            await _dial(st["owner_id"], st)


async def golive_worker():
    await ensure_indexes()
    while True:
        try:
            await _tick()
        except Exception:
            logger.exception("Go Live worker tick failed")
        await asyncio.sleep(POLL_S)


# ---------- routes ----------
@router.get("/golive", summary="Go Live screen: lock state, people with statuses, upcoming bookings")
async def golive_view(user=Depends(get_current_user)):
    business, card, doc, state = await _ctx(user)
    if not state["enabled"]:
        return {"locked": True, "message": state["message"]}
    await _sync_onboarding(user["user_id"])
    await gp.refresh_owner(user["user_id"])
    st = await db.golive_state.find_one({"owner_id": user["user_id"]}, {"_id": 0}) or {"running": False, "paused": False}
    at = now()
    owner_tz = gr.tz_for(business.get("cell_phone_e164"))
    people = await db.golive_people.find({"owner_id": user["user_id"]}, {"_id": 0}).sort("created_at", 1).to_list(5000)
    active = await db.golive_calls.find_one({"owner_id": user["user_id"], "active": True}, {"_id": 0, "person_id": 1, "status": 1})
    all_b = await db.golive_bookings.find({"owner_id": user["user_id"]}, {"_id": 0}).sort("slot", 1).to_list(2000)
    upcoming = [b for b in all_b if b["slot"] >= at.astimezone(owner_tz).strftime("%Y-%m-%dT%H:00")]
    for b in upcoming:
        p = b.get("payment")
        if p and p.get("paid_at"):
            p["paid_label"] = datetime.fromisoformat(p["paid_at"]).astimezone(owner_tz).strftime("%a %b %-d, %-I:%M%p").replace("AM", "am").replace("PM", "pm")
    return {"locked": False, "using": learning.using(doc, card), "running": st["running"], "paused": st["paused"], "assistant_name": business["assistant_name"],
            "active_person_id": active["person_id"] if active else None,
            "payment": st.get("payment"), "payment_suggestion": None if st.get("payment") else gp.suggest(card),
            "money": gp.totals(all_b, owner_tz),
            "people": [_public_person(p, at, business.get("cell_phone_e164")) for p in people],
            "bookings": [{**b, "label": gr.slot_label(b["slot"])} for b in upcoming]}


class PayIn(BaseModel):
    amount: Optional[float] = None
    label: str = ""


@router.put("/golive/payment", summary="What customers pay when they book (amount + short label). amount=null turns links off")
async def set_payment(body: PayIn, user=Depends(get_current_user)):
    await _gate(user)
    if body.amount is None:
        pay = None
    else:
        label = " ".join(body.label.split())[:40]
        if not 0.5 <= body.amount <= gp.PAY_MAX:
            raise HTTPException(status_code=422, detail=f"Enter an amount between $0.50 and {gp.money(gp.PAY_MAX)}.")
        if len(label) < 2:
            raise HTTPException(status_code=422, detail="Add a short label, like deposit or visit fee.")
        pay = {"amount": round(body.amount, 2), "label": label}
    await db.golive_state.update_one({"owner_id": user["user_id"]}, {"$set": {"owner_id": user["user_id"], "payment": pay},
                                                                    "$setOnInsert": {"running": False, "paused": False}}, upsert=True)
    return {"payment": pay}


class PasteIn(BaseModel):
    text: str


class ConsentIn(BaseModel):
    consent: Optional[bool] = None
    email: Optional[str] = None


class StartIn(BaseModel):
    origin_url: Optional[str] = None


@router.post("/golive/people/import", summary="Upload a CSV of people (name, phone, note). Everyone starts NOT agreed")
async def import_people(file: UploadFile = File(...), user=Depends(get_current_user)):
    await _gate(user)
    rows, bad = _parse_rows((await file.read()).decode("utf-8-sig", errors="replace"), user["user_id"], "csv")
    return {**await _add(rows), "invalid": bad}


@router.post("/golive/people/paste", summary="Paste rows: name, phone, note (one per line). Everyone starts NOT agreed")
async def paste_people(body: PasteIn, user=Depends(get_current_user)):
    await _gate(user)
    rows, bad = _parse_rows(body.text[:50000], user["user_id"], "paste")
    return {**await _add(rows), "invalid": bad}


@router.post("/golive/people/me", summary="Add me as a test customer (my name + signup cell), NOT agreed until I tick the box")
async def add_me(user=Depends(get_current_user)):
    business, _, _ = await _gate(user)
    if not business.get("cell_phone_e164"):
        raise HTTPException(status_code=400, detail="Add your cell number in setup first")
    if business["cell_phone_e164"] == normalize_phone(os.environ.get("RETELL_PHONE_NUMBER") or ""):
        raise HTTPException(status_code=400, detail="This account's number is the calling line itself. Paste your own name and number below instead.")
    return await _add([_person(user["user_id"], business.get("owner_name") or user.get("name") or "Me", business["cell_phone_e164"],
                               "Owner test call", "me")])


@router.patch("/golive/people/{person_id}", summary="Tick / untick 'This person agreed to be contacted', or set their email")
async def set_consent(person_id: str, body: ConsentIn, user=Depends(get_current_user)):
    await _gate(user)
    p = await db.golive_people.find_one({"person_id": person_id, "owner_id": user["user_id"]}, {"_id": 0})
    if not p:
        raise HTTPException(status_code=404, detail="Person not found")
    upd = {}
    if body.email is not None:
        email = gp.valid_email(body.email)
        if body.email.strip() and not email:
            raise HTTPException(status_code=422, detail="That email doesn't look right.")
        upd["email"] = email
    if body.consent is not None:
        if p["dnc"] and body.consent:
            raise HTTPException(status_code=409, detail="This person asked not to be called. They can't be called again.")
        upd.update(consent=body.consent, consent_at=now_iso())
    if upd:
        await db.golive_people.update_one({"person_id": person_id}, {"$set": upd})
    return {"ok": True}


@router.post("/golive/start", summary="Start calling agreed people one at a time (within 8am–9pm their time)")
async def start(request: Request, body: Optional[StartIn] = None, user=Depends(get_current_user)):
    await _gate(user)
    simulated = test_hooks_allowed(request) and request.headers.get("X-Simulate-Retell") == "1"
    test_request = any(h.lower().startswith(("x-simulate", "x-test")) for h in request.headers.keys())
    if not simulated and not rc.configured():
        raise HTTPException(status_code=424, detail="Calling isn't set up yet.")
    origin = _origin(body.origin_url) if body and body.origin_url else _origin(request.headers.get("origin") or str(request.base_url))
    await db.golive_state.update_one({"owner_id": user["user_id"]}, {"$set": {
        "owner_id": user["user_id"], "running": True, "paused": False, "simulated": simulated, "test_request": test_request,
        "origin": origin, "started_at": now_iso()}}, upsert=True)
    return {"running": True, "paused": False}


@router.post("/golive/pause", summary="Pause all: no new calls start (a call in progress finishes)")
async def pause(user=Depends(get_current_user)):
    await db.golive_state.update_one({"owner_id": user["user_id"]}, {"$set": {"owner_id": user["user_id"], "paused": True}}, upsert=True)
    return {"paused": True}


@router.post("/golive/people/{person_id}/again", summary="Owner self-test row only: queue another test call (max 10 a day)")
async def call_me_again(person_id: str, user=Depends(get_current_user)):
    business, _, _ = await _gate(user)
    p = await db.golive_people.find_one({"person_id": person_id, "owner_id": user["user_id"]}, {"_id": 0})
    if not p:
        raise HTTPException(status_code=404, detail="Person not found")
    if not gr.is_owner_row(p, business.get("cell_phone_e164")):
        raise HTTPException(status_code=403, detail="Only your own test row can be called again.")
    if p["dnc"]:
        raise HTTPException(status_code=409, detail="You asked not to be called. This number can't be called again.")
    if gr.owner_calls_today(p, now(), gr.tz_for(p["phone_e164"])) >= gr.OWNER_DAILY_CAP:
        raise HTTPException(status_code=429, detail="That's 10 test calls today. Try again tomorrow.")
    await db.golive_people.update_one({"person_id": person_id, "status": {"$nin": ["calling"]}, "dnc": False},
                                      {"$set": {"status": "waiting", "next_call_at": None}})
    return {"ok": True}


@router.get("/golive/calls/{call_id}/recording", summary="Recording of one Go Live call")
async def call_recording(call_id: str, user=Depends(get_current_user)):
    c = await db.golive_calls.find_one({"call_id": call_id, "owner_id": user["user_id"]}, {"_id": 0})
    if not c or not c.get("recording_path"):
        raise HTTPException(status_code=404, detail="No recording")
    return Response(content=await get_object(c["recording_path"]), media_type="audio/wav")


@router.get("/golive/people/{person_id}/recording", summary="Recording of this person's latest call")
async def recording(person_id: str, user=Depends(get_current_user)):
    p = await db.golive_people.find_one({"person_id": person_id, "owner_id": user["user_id"]}, {"_id": 0})
    c = p and await db.golive_calls.find_one({"call_id": p.get("last_call_id"), "owner_id": user["user_id"]}, {"_id": 0})
    if not c or not c.get("recording_path"):
        raise HTTPException(status_code=404, detail="No recording")
    data = await get_object(c["recording_path"])
    return Response(content=data, media_type="audio/wav")


class InjectIn(BaseModel):
    outcome: str = "completed"
    transcript_object: list = []


@router.post("/test/golive/calls/active/inject", summary="TEST HOOK: finish the owner's active simulated Go Live call")
async def inject(body: InjectIn, request: Request, user=Depends(get_current_user)):
    if not test_hooks_allowed(request):
        raise HTTPException(status_code=404, detail="Not found")
    call = await db.golive_calls.find_one({"owner_id": user["user_id"], "active": True}, {"_id": 0})
    if not call or not call["simulated"]:
        raise HTTPException(status_code=409, detail="No active simulated call")
    reason = {"no_answer": "dial_no_answer", "voicemail": "voicemail_reached"}.get(body.outcome, "user_hangup")
    await process(call, {"call_status": "ended", "disconnection_reason": reason, "transcript_object": body.transcript_object})
    return {"person": await db.golive_people.find_one({"person_id": call["person_id"]}, {"_id": 0}), "free_slots": call["free_slots"]}
