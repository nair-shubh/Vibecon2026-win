"""Incoming calls on the shared Retell number: signed inbound webhook (caller lookup → dynamic variables), signed custom
functions (times / book / move / cancel / resend link / save caller / identify business / stop), signed call events
(log + post-call polling like outgoing calls), and the owner's one-click "Connect incoming calls"."""
import os
import re
import hmac
import json
import time
import hashlib
from fastapi import APIRouter, Depends, HTTPException, Request
from pymongo.errors import DuplicateKeyError
from core import db, get_current_user, now, now_iso, logger, test_hooks_allowed
from card_store import get_card, new_id
from ai_card import norm
from validation import normalize_phone
from call_questions import disclosure, card_summary
from catalog import DEFAULT_ASSISTANT_NAME
import retell_client as rc
import practice_routes as pr
import golive_rules as gr
import golive_pay as gp
import golive
import learning


def _unused_get_user():
    return Depends, get_current_user

router = APIRouter(prefix="/api", tags=["incoming calls"])
NEUTRAL_OPENER = "Hi, you've reached an AI assistant. This call is recorded."
SIG_WINDOW_MS = 5 * 60 * 1000
INBOUND_VERSION = 1
INBOUND_PROMPT = """You answer incoming phone calls as an AI assistant. Your first line (AI assistant + this call is recorded) was already said.
Mode: {{mode}}
- "known": the caller is {{caller_name}}, a customer of {{business_name}}. You are {{assistant_name}} for {{business_name}}. Greet them
  by name. Their last call: {{last_call}}. Their booking: {{booking}}.
- "unknown": you don't know which business they want. Ask their name, what they need and which business they're calling
  about, then call identify_business. If it's found, say which business you answer for (from the result) and continue using
  ONLY the facts in that result. If not found, take a message.
- "message", or if any tool fails or says it's unavailable: take a message (name, what they need, best number) and say the
  owner will follow up. Never invent anything.
Rules:
- Use ONLY the business facts given. If you don't know, say "the owner will follow up". Never invent prices, times or promises.
- Booking: call check_times, offer 2 specific times, then book_time with the one they pick and repeat it back.
  They can also move (move_booking) or cancel (cancel_booking) a booking, or ask you to resend the payment link (resend_payment_link).
- New callers: before ending, ask "Is it OK if we call you back about this?" and call save_caller with their name, what they
  need, their yes/no and their exact words.
- If they say stop, don't call me, or take me off your list: call stop_calling, apologise, confirm, and end the call.
- Keep turns short, warm and plain.
Business facts: {{card_facts}}
How {{business_name}} wants you to talk: {{lessons}}
Payment: {{payment_instructions}}"""
DEFAULTS = {"mode": "message", "opener": NEUTRAL_OPENER, "business_name": "the business", "assistant_name": "the assistant",
            "caller_name": "the caller", "last_call": "none", "booking": "none", "card_facts": "- (not available)",
            "lessons": "- (none)", "payment_instructions": "Don't mention payment."}
TOOLS = {
    "identify_business": ("Find the business the caller is calling about, by name.", {"business_name": "Business name the caller said"}),
    "check_times": ("Get the open booking times.", {}),
    "book_time": ("Book the caller into one open time.", {"time": "The open time exactly as listed", "caller_name": "Caller's name"}),
    "move_booking": ("Move the caller's booking to another open time.", {"time": "The new open time exactly as listed"}),
    "cancel_booking": ("Cancel the caller's booking.", {}),
    "resend_payment_link": ("Email the payment link for the caller's booking again.", {}),
    "save_caller": ("Save a new caller to the customer list.", {"name": "Their name", "need": "What they need, short",
                    "ok_to_call_back": "yes or no", "their_words": "Their exact words when answering the call-back question"}),
    "stop_calling": ("The caller asked not to be contacted again.", {}),
}


def base_url() -> str:
    url = (os.environ.get("PUBLIC_BASE_URL") or "").strip().rstrip("/")
    if not url.startswith("https://"):
        raise HTTPException(status_code=424, detail="PUBLIC_BASE_URL isn't set for this app.")
    return url


def sign(raw: bytes, ts_ms: int | None = None) -> str:
    ts = ts_ms or int(time.time() * 1000)
    return f"v={ts},d={hmac.new(rc._key().encode(), raw + str(ts).encode(), hashlib.sha256).hexdigest()}"


def verify(raw: bytes, signature: str) -> bool:
    m = re.fullmatch(r"v=(\d+),d=([0-9a-f]{64})", signature or "")
    if not m or abs(int(time.time() * 1000) - int(m.group(1))) > SIG_WINDOW_MS:
        return False
    want = hmac.new(rc._key().encode(), raw + m.group(1).encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(want, m.group(2))


async def _signed(request: Request) -> dict:
    raw = await request.body()
    if not rc.configured() or not verify(raw, request.headers.get("x-retell-signature", "")):
        raise HTTPException(status_code=401, detail="Bad signature")
    return json.loads(raw or b"{}")


# ---------- who is calling ----------
async def _eligible(owner_id: str) -> tuple | None:
    business = await db.businesses.find_one({"owner_id": owner_id}, {"_id": 0})
    if not business or rc.blocked_business(business.get("business_name"), business.get("website")):
        return None
    card = await get_card(owner_id, business["business_id"])
    doc = await db.practice.find_one({"owner_id": owner_id}, {"_id": 0})
    if not card or not doc or not pr.golive_state(doc, card)["enabled"]:
        return None
    return business, card, doc


async def lookup(from_number: str) -> tuple:
    """(owner_id, person) for a known caller; the business with the most recent call to that number wins."""
    phone = normalize_phone(from_number or "")
    best = None
    for p in await db.golive_people.find({"phone_e164": phone}, {"_id": 0}).to_list(50) if phone else []:
        if not await _eligible(p["owner_id"]):
            continue
        last = await db.golive_calls.find_one({"person_id": p["person_id"]}, {"_id": 0, "created_at": 1}, sort=[("created_at", -1)])
        key = (last or {}).get("created_at") or p.get("created_at") or ""
        if not best or key > best[0]:
            best = (key, p)
    return (best[1]["owner_id"], best[1]) if best else (None, None)


async def context(owner_id: str, person: dict | None) -> dict:
    business, card, doc = await _eligible(owner_id)
    slots, tz = await golive._free_slots(owner_id, business, card, doc)
    assistant = business.get("assistant_name") or DEFAULT_ASSISTANT_NAME
    pay = (await db.golive_state.find_one({"owner_id": owner_id}, {"_id": 0}) or {}).get("payment")
    v = {**DEFAULTS, "mode": "known" if person else "unknown", "opener": disclosure(assistant, business["business_name"]),
         "business_name": business["business_name"], "assistant_name": assistant, "card_facts": card_summary(card),
         "lessons": "\n".join(f"- {x}" for x in pr.doc_lessons(doc)) or "- (none)",
         "payment_instructions": gp.payment_instructions(pay, (person or {}).get("email")),
         "free_slots": "; ".join(gr.slot_label(s) for s in slots[:12]) or "none"}
    if person:
        bk = await _booking(owner_id, person)
        v.update(caller_name=person["name"], last_call=person.get("summary") or "none",
                 booking=gr.slot_label(bk["slot"]) if bk else "none")
    return v


async def _booking(owner_id: str, person: dict) -> dict | None:
    return await db.golive_bookings.find_one({"owner_id": owner_id, "person_id": person["person_id"],
                                              "slot": {"$gte": now().strftime("%Y-%m-%dT00:00")}}, {"_id": 0}, sort=[("slot", 1)])


async def _agent_id() -> str | None:
    cfg = await db.retell_config.find_one({"key": "inbound:connected"}, {"_id": 0})
    return cfg["agent_id"] if cfg else None


@router.post("/retell/inbound", summary="Retell inbound call webhook (signed): who is calling → dynamic variables")
async def inbound_webhook(request: Request):
    data = await _signed(request)
    ci = data.get("call_inbound") or data
    owner_id, person = await lookup(ci.get("from_number"))
    v = await context(owner_id, person) if owner_id else {**DEFAULTS, "mode": "unknown"}
    out = {"dynamic_variables": v, "metadata": {"owner_id": owner_id, "person_id": (person or {}).get("person_id"), "kind": "inbound"}}
    agent = await _agent_id()
    if agent:
        out["override_agent_id"] = agent
    return {"call_inbound": out}


# ---------- tools ----------
async def _session(call: dict) -> dict:
    rid = call.get("call_id")
    s = await db.inbound_sessions.find_one({"retell_call_id": rid}, {"_id": 0})
    if not s:
        meta = call.get("metadata") or {}
        s = {"retell_call_id": rid, "owner_id": meta.get("owner_id"), "person_id": meta.get("person_id"),
             "from_number": normalize_phone(call.get("from_number") or ""), "created_at": now_iso()}
        await db.inbound_sessions.update_one({"retell_call_id": rid}, {"$setOnInsert": s}, upsert=True)
    return s


async def _person_for(s: dict, name: str | None = None) -> dict:
    if s.get("person_id"):
        p = await db.golive_people.find_one({"person_id": s["person_id"]}, {"_id": 0})
        if p:
            return p
    p = await db.golive_people.find_one({"owner_id": s["owner_id"], "phone_e164": s["from_number"]}, {"_id": 0})
    if not p:
        p = golive._person(s["owner_id"], name or "Caller", s["from_number"], "", "inbound")
        p["status"] = "called_in"
        try:
            await db.golive_people.insert_one(dict(p))
        except DuplicateKeyError:
            p = await db.golive_people.find_one({"owner_id": s["owner_id"], "phone_e164": s["from_number"]}, {"_id": 0})
    await db.inbound_sessions.update_one({"retell_call_id": s["retell_call_id"]}, {"$set": {"person_id": p["person_id"]}})
    return p


def _match_slot(text: str, slots: list) -> str | None:
    t = norm(text or "")
    return next((s for s in slots if t in (norm(gr.slot_label(s)), norm(s))), None)


async def _book(s: dict, slot: str, person: dict, business: dict, call: dict) -> dict:
    gl = await db.golive_calls.find_one({"retell_call_id": call.get("call_id")}, {"_id": 0, "call_id": 1})
    bk = {"booking_id": new_id("bk"), "owner_id": s["owner_id"], "business_id": business["business_id"], "slot": slot,
          "person_id": person["person_id"], "name": person["name"], "note": person.get("note") or "", "email": person.get("email"),
          "call_id": (gl or {}).get("call_id"), "retell_call_id": call.get("call_id"), "payment": None, "created_at": now_iso()}
    await db.golive_bookings.insert_one(dict(bk))
    return bk


async def run_tool(name: str, args: dict, call: dict) -> str:
    s = await _session(call)
    if name == "identify_business":
        want = norm(args.get("business_name") or "")
        hits = []
        for b in await db.businesses.find({"business_name": {"$nin": ["", None]}}, {"_id": 0}).to_list(2000):
            bn = norm(b["business_name"])
            if want and len(want) >= 3 and (want in bn or bn in want) and await _eligible(b["owner_id"]):
                hits.append(b)
        if len(hits) != 1:
            return "I couldn't find that business. Take a message: name, what they need and the best number."
        await db.inbound_sessions.update_one({"retell_call_id": s["retell_call_id"]}, {"$set": {"owner_id": hits[0]["owner_id"]}})
        v = await context(hits[0]["owner_id"], None)
        return (f"Found it. You answer for {v['business_name']} and your name is {v['assistant_name']}. Facts:\n{v['card_facts']}\n"
                f"How to talk:\n{v['lessons']}\nOpen times: {v['free_slots']}")
    if not s.get("owner_id") or not (ctx := await _eligible(s["owner_id"])):
        return "Unavailable. Take a message: name, what they need and the best number. The owner will follow up."
    business, card, doc = ctx
    slots, _ = await golive._free_slots(s["owner_id"], business, card, doc)
    if name == "check_times":
        return "Open times: " + ("; ".join(gr.slot_label(x) for x in slots[:12]) or "none this week. Offer to have the owner follow up.")
    if name == "save_caller":
        p = await _person_for(s, args.get("name"))
        upd = {"name": (args.get("name") or p["name"]).strip()[:80], "note": (args.get("need") or p.get("note") or "").strip()[:200],
               "source": p.get("source") if p.get("source") != "inbound" else "inbound"}
        if str(args.get("ok_to_call_back", "")).lower().startswith("y") and not p["dnc"] and args.get("their_words"):
            upd.update(consent=True, consent_at=now_iso(), consent_quote=str(args["their_words"])[:200], consent_call=s["retell_call_id"])
        await db.golive_people.update_one({"person_id": p["person_id"]}, {"$set": upd})
        return "Saved."
    p = await _person_for(s, args.get("caller_name"))
    if name == "stop_calling":
        await db.golive_people.update_one({"person_id": p["person_id"]}, {"$set": {"dnc": True, "consent": False, "status": "dnc", "dnc_at": now_iso()}})
        return "Done. They will never be called again. Apologise and end the call."
    if name == "book_time":
        slot = _match_slot(args.get("time"), slots)
        if not slot:
            return "That time isn't open. Open times: " + "; ".join(gr.slot_label(x) for x in slots[:8])
        try:
            bk = await _book(s, slot, p, business, call)
        except DuplicateKeyError:
            return "That time was just taken. Offer another open time."
        await golive._payment_for(bk, business)
        return f"Booked {gr.slot_label(slot)}."
    bk = await _booking(s["owner_id"], p)
    if not bk:
        return "They have no upcoming booking."
    if name == "cancel_booking":
        await db.golive_bookings.delete_one({"booking_id": bk["booking_id"]})
        return f"Cancelled {gr.slot_label(bk['slot'])}."
    if name == "move_booking":
        slot = _match_slot(args.get("time"), slots)
        if not slot:
            return "That time isn't open. Open times: " + "; ".join(gr.slot_label(x) for x in slots[:8])
        try:
            await db.golive_bookings.update_one({"booking_id": bk["booking_id"]}, {"$set": {"slot": slot, "retell_call_id": call.get("call_id")}})
        except DuplicateKeyError:
            return "That time was just taken. Offer another open time."
        return f"Moved to {gr.slot_label(slot)}."
    if name == "resend_payment_link":
        pay = bk.get("payment") or {}
        if not pay.get("url") or pay.get("status") in ("paid", "expired"):
            return "There's no open payment link for this booking. The owner will follow up."
        if not p.get("email"):
            return "There's no email on file. Ask for it, read it back spelled out, and tell them the owner will send the link."
        new = await gp.send_link(bk, business, pay, p["email"])
        await db.golive_bookings.update_one({"booking_id": bk["booking_id"]}, {"$set": {"payment": new}})
        return "Sent." if new["status"] == "link_sent" else "Couldn't send it. The owner will follow up."
    return "Unknown tool."


@router.post("/retell/tools/{name}", summary="Retell custom function for incoming calls (signed)")
async def tool(name: str, request: Request):
    data = await _signed(request)
    if name not in TOOLS:
        raise HTTPException(status_code=404, detail="Unknown tool")
    try:
        return {"result": await run_tool(name, data.get("args") or {}, data.get("call") or {})}
    except Exception:
        logger.exception(f"Inbound tool {name} failed")
        return {"result": "Unavailable. Take a message. The owner will follow up."}


# ---------- call events → log like outgoing calls ----------
@router.post("/retell/events", summary="Retell call events (signed): log incoming calls and process them after they end")
async def events(request: Request):
    data = await _signed(request)
    call = data.get("call") or {}
    if call.get("direction") != "inbound" or data.get("event") not in ("call_started", "call_ended"):
        return {"ok": True}
    if await db.golive_calls.find_one({"retell_call_id": call.get("call_id")}, {"_id": 0, "call_id": 1}):
        return {"ok": True}
    s = await _session(call)
    if not s.get("owner_id") or not (ctx := await _eligible(s["owner_id"])):
        await db.inbound_unmatched.update_one({"retell_call_id": call.get("call_id")}, {"$set": {"from_number": s["from_number"], "at": now_iso()}}, upsert=True)
        return {"ok": True}
    business, card, doc = ctx
    p = await _person_for(s)
    slots, _ = await golive._free_slots(s["owner_id"], business, card, doc)
    await db.golive_calls.insert_one({
        "call_id": new_id("gl"), "owner_id": s["owner_id"], "business_id": business["business_id"], "person_id": p["person_id"],
        "direction": "inbound", "active": False, "inbound_open": True, "status": "in_progress",
        "simulated": test_hooks_allowed(request) and request.headers.get("X-Simulate-Retell") == "1",
        "free_slots": slots, "retell_call_id": call.get("call_id"), "self_test": False, "playbook_version": learning.version(doc),
        "opener": disclosure(business.get("assistant_name") or DEFAULT_ASSISTANT_NAME, business["business_name"]), "created_at": now_iso()})
    return {"ok": True}


@router.post("/test/inbound/calls/{retell_call_id}/inject", summary="TEST HOOK: finish a simulated incoming call with a transcript")
async def inject_inbound(retell_call_id: str, body: golive.InjectIn, request: Request):
    if not test_hooks_allowed(request):
        raise HTTPException(status_code=404, detail="Not found")
    c = await db.golive_calls.find_one({"retell_call_id": retell_call_id, "inbound_open": True, "simulated": True}, {"_id": 0})
    if not c:
        raise HTTPException(status_code=409, detail="No open simulated incoming call")
    await golive.process(c, {"call_status": "ended", "disconnection_reason": "user_hangup", "transcript_object": body.transcript_object})
    return {"call": await db.golive_calls.find_one({"call_id": c["call_id"]}, {"_id": 0, "transcript_object": 0}),
            "person": await db.golive_people.find_one({"person_id": c["person_id"]}, {"_id": 0})}


# ---------- connect the shared number to THIS app ----------
async def ensure_agent(url: str) -> str:
    key = f"inbound:{url}|{rc.model()}|v{INBOUND_VERSION}"
    cached = await db.retell_config.find_one({"key": key}, {"_id": 0})
    if cached:
        return cached["agent_id"]
    tools = [{"type": "end_call", "name": "end_call", "description": "End the call when the caller is done or asks to stop."}]
    for n, (desc, params) in TOOLS.items():
        tools.append({"type": "custom", "name": n, "url": f"{url}/api/retell/tools/{n}", "description": desc, "speak_during_execution": False,
                      "timeout_ms": 8000, "parameters": {"type": "object", "properties": {k: {"type": "string", "description": d} for k, d in params.items()},
                                                         "required": list(params)}})
    llm = await rc.retell("POST", "/create-retell-llm", {"model": rc.model(), "start_speaker": "agent", "general_prompt": INBOUND_PROMPT,
                                                         "begin_message": "{{opener}}", "general_tools": tools, "default_dynamic_variables": DEFAULTS})
    agent = await rc.retell("POST", "/create-agent", {
        "response_engine": {"type": "retell-llm", "llm_id": llm["llm_id"]}, "voice_id": await rc.voice_for("friendly_calm"),
        "agent_name": f"Incoming calls ({rc.model()})", "language": "en-US", "max_call_duration_ms": rc.MAX_CALL_MS,
        "end_call_after_silence_ms": 30000, "webhook_url": f"{url}/api/retell/events"})
    await db.retell_config.update_one({"key": key}, {"$set": {"key": key, "llm_id": llm["llm_id"], "agent_id": agent["agent_id"], "at": now_iso()}}, upsert=True)
    return agent["agent_id"]


def _refuse_tests(user: dict, request: Request):
    if user.get("is_test") or os.environ.get("PYTEST_CURRENT_TEST") or any(h.lower().startswith(("x-simulate", "x-test")) for h in request.headers):
        raise HTTPException(status_code=403, detail="Test accounts can't change the shared number.")


@router.get("/golive/incoming", summary="Is the shared number's incoming calls pointed at this app?")
async def incoming_status(user=Depends(get_current_user)):
    cfg = await db.retell_config.find_one({"key": "inbound:connected"}, {"_id": 0}) or {}
    here = (os.environ.get("PUBLIC_BASE_URL") or "").rstrip("/")
    return {"connected_here": bool(cfg) and cfg.get("base_url") == here, "connected_at": cfg.get("at"), "public_base_url_set": bool(here)}


@router.post("/golive/incoming/connect", summary="Connect incoming calls: point the shared number's inbound agent + webhook at THIS app")
async def connect(request: Request, user=Depends(get_current_user)):
    _refuse_tests(user, request)
    await golive._gate(user)
    url = base_url()
    agent = await ensure_agent(url)
    number = await rc.from_number()
    await rc.retell("PATCH", f"/update-phone-number/{number}", {"inbound_agents": [{"agent_id": agent, "weight": 1}],
                                                                 "inbound_webhook_url": f"{url}/api/retell/inbound"})
    await db.retell_config.update_one({"key": "inbound:connected"}, {"$set": {"key": "inbound:connected", "agent_id": agent, "base_url": url,
                                                                              "at": now_iso(), "by": user["user_id"]}}, upsert=True)
    return {"connected": True}
