import asyncio
from datetime import datetime, timedelta
from typing import Literal, Optional
import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from pymongo.errors import DuplicateKeyError
from core import db, get_current_user, now, now_iso, logger, test_hooks_allowed
from catalog import DEFAULT_ASSISTANT_NAME
from business import get_business
from card_store import get_card, new_id
import business_kind
import card_recheck
from call_questions import build_questions, open_count, checkin_questions, CHECKIN_KINDS, opener, questions_text, card_summary, calls_summary, biz_label
from call_merge import merge_answers, conversation
from storage import put_object, get_object, APP_NAME
import retell_client as rc
import phonenumbers
from validation import format_phone

router = APIRouter(prefix="/api", tags=["teaching call"])
PLACE_ERROR = "We couldn't place the call. Try again or type it instead."
UNREACHABLE = "Still couldn't reach you."
ALL_CAUGHT_UP = "All caught up. Nothing left to ask."
REAL_CALL_BLOCKED = "Real calls are blocked for test accounts, test numbers and test runs."
RETRY_AFTER = timedelta(minutes=10)
STALE_AFTER = timedelta(minutes=15)
RECORDING_WAIT = timedelta(seconds=90)
POLL_S = 3
NO_ANSWER_REASONS = {"dial_no_answer", "dial_busy", "dial_failed", "voicemail_reached", "no_answer"}
NOT_REACHED = {"user_declined": "Your phone declined the call", "network_blocked": "Your carrier blocked the call (it may be flagged as spam)",
               "dial_busy": "Your line was busy", "voicemail_reached": "It went to voicemail"}
DIAL_ERROR_REASONS = {"invalid_destination", "telephony_provider_permission_denied", "telephony_provider_unavailable",
                      "sip_routing_error", "marked_as_spam", "user_declined_by_policy"}
_busy: set = set()


def hooks_on(request: Request) -> bool:
    return test_hooks_allowed(request)


def public_call(c: dict | None) -> dict | None:
    if not c:
        return None
    hidden = {"owner_id", "recording_path", "recording_url", "agent_id"}
    return {**{k: v for k, v in c.items() if k not in hidden}, "has_recording": bool(c.get("recording_path"))}


async def history_of(owner_id: str) -> list:
    """Earlier calls that reached the owner, oldest first (each has its own number, transcript, recording, facts learned)."""
    return await db.teaching_calls.find({"owner_id": owner_id, "number": {"$type": "int"}}, {"_id": 0}).sort("number", 1).to_list(50)


async def _variables(business: dict, questions: list, callback: bool) -> dict:
    first = (business.get("owner_name") or "there").split()[0]
    assistant = business.get("assistant_name") or DEFAULT_ASSISTANT_NAME
    card = await get_card(business["owner_id"], business["business_id"])
    history = await history_of(business["owner_id"])
    topics = (history[-1].get("topics") or [])[:4] if history else None
    return {"owner_first_name": first, "assistant_name": assistant, "business_name": business["business_name"],
            "opener": opener(assistant, biz_label(business), callback, topics, len(questions),
                             checkin=all(q["kind"] in CHECKIN_KINDS for q in questions)),
            "questions": questions_text(questions), "card_summary": card_summary(card), "previous_calls": calls_summary(history)}


async def _dial(call: dict, business: dict, variables: dict) -> dict:
    """Place via Retell with the configured model; if that model's agent/call fails, fall back to the other one."""
    voice_id = await rc.voice_for(business.get("voice_preset_id", "friendly_calm"))
    models = [rc.model()] + [m for m in rc.MODELS if m != rc.model()]
    owner = await db.users.find_one({"user_id": call["owner_id"]}, {"_id": 0})
    for i, m in enumerate(models):
        try:
            agent_id = await rc.agent_for(m, voice_id)
            r = await rc.create_call(call["to_number"], agent_id, variables, {"owner_id": call["owner_id"], "call_id": call["call_id"]},
                                     owner, call.get("test_request", True))
        except rc.RetellError as e:
            if i == len(models) - 1:
                raise
            logger.warning(f"Teaching call {call['call_id']}: model {m} failed ({e}); falling back to {models[i + 1]}")
            continue
        return {"retell_call_id": r["call_id"], "voice_id": voice_id, "agent_id": agent_id, "model": m,
                "status": "ringing" if r.get("call_status") == "registered" else "dialing"}


async def _log_latency(call: dict, data: dict):
    lat = data.get("latency") or {}
    row = {"call_id": call["call_id"], "retell_call_id": call.get("retell_call_id"), "model": call["model"], "at": now_iso(),
           "duration_ms": data.get("duration_ms"), **{f"{k}_{s}": (lat.get(k) or {}).get(s) for k in ("e2e", "llm") for s in ("p50", "p90")}}
    await db.call_latency.insert_one(dict(row))
    logger.info(f"CALL_LATENCY model={row['model']} call={row['call_id']} e2e_p50={row['e2e_p50']}ms e2e_p90={row['e2e_p90']}ms "
                f"llm_p50={row['llm_p50']}ms duration_ms={row['duration_ms']}")


async def place_call(owner_id: str, business: dict, questions: list, kind: str, session_id: str, simulated: bool,
                     test_request: bool = True) -> dict:
    call = {"call_id": new_id("call"), "owner_id": owner_id, "business_id": business["business_id"], "session_id": session_id,
            "kind": kind, "status": "dialing", "active": True, "simulated": simulated, "questions": questions, "test_request": test_request,
            "to_number": business.get("cell_phone_e164"), "model": rc.model(), "retell_call_id": None,
            "card_version": (await get_card(owner_id, business["business_id"])).get("version"),
            "message": None, "retry_pending": False, "retry_at": None, "created_at": now_iso(), "ended_at": None}
    variables = await _variables(business, questions, kind == "callback")
    call.update(opener=variables["opener"], context={k: variables[k] for k in ("card_summary", "previous_calls")})
    try:
        await db.teaching_calls.insert_one(dict(call))
    except DuplicateKeyError:
        return await db.teaching_calls.find_one({"owner_id": owner_id, "active": True}, {"_id": 0})
    try:
        if simulated:
            fields = {"retell_call_id": f"sim_{call['call_id']}", "status": "ringing"}
        else:
            fields = await _dial(call, business, variables)
    except (rc.RetellNotConfigured, rc.RetellError, rc.RealCallBlocked, httpx.HTTPError, KeyError, TypeError) as e:
        logger.error(f"Teaching call {call['call_id']} not placed: {type(e).__name__}: {e}")
        fields = {"status": "failed", "active": False, "message": PLACE_ERROR, "error": type(e).__name__, "ended_at": now_iso()}
    await db.teaching_calls.update_one({"call_id": call["call_id"]}, {"$set": fields})
    return {**call, **fields}


async def _copy_recording(call: dict, url: str) -> Optional[str]:
    if not url or not url.startswith("https://"):
        return None
    try:
        async with httpx.AsyncClient(timeout=60, follow_redirects=True) as c:
            r = await c.get(url)
        r.raise_for_status()
        path = f"{APP_NAME}/recordings/{call['owner_id']}/{call['call_id']}.wav"
        return (await put_object(path, r.content, r.headers.get("content-type", "audio/wav")))["path"]
    except Exception as e:
        logger.warning(f"Recording copy failed for {call['call_id']}: {e}")
        return None


async def _recheck(owner_id: str, call: dict):
    """After a teaching call: re-check every open Please-confirm/Missing item against all of the owner's teaching calls."""
    try:
        await card_recheck.recheck(owner_id, call["business_id"])
    except Exception as e:
        logger.warning(f"Card re-check after {call['call_id']} failed: {type(e).__name__}: {e}")


async def process_outcome(call: dict, data: dict):
    """Applies a finished Retell call (or injected outcome): no answer -> one retry; dropped -> one callback; else merge."""
    if call["call_id"] in _busy:
        return
    _busy.add(call["call_id"])
    try:
        reason = data.get("disconnection_reason") or ""
        lines = conversation(data.get("transcript_object"))
        owner_spoke = any(who == "OWNER" for who, _ in lines)
        in_vm = bool((data.get("call_analysis") or {}).get("in_voicemail"))
        base = {"retell_status": data.get("call_status"), "disconnection_reason": reason,
                "transcript_object": data.get("transcript_object") or [], "latency": data.get("latency"),
                "duration_ms": data.get("duration_ms"), "ended_at": now_iso(), "active": False}
        owner_id = call["owner_id"]
        business = await db.businesses.find_one({"owner_id": owner_id}, {"_id": 0})
        if not call["simulated"] and data.get("latency"):
            await _log_latency(call, data)
        if data.get("call_status") == "error" or reason in DIAL_ERROR_REASONS:
            fields = {**base, "status": "failed", "message": PLACE_ERROR}
        elif data.get("call_status") == "not_connected" or reason in NO_ANSWER_REASONS or in_vm or not owner_spoke:
            if call["kind"] == "retry":
                fields = {**base, "status": "unreachable", "message": UNREACHABLE}
            else:
                retry_at = (now() + RETRY_AFTER).isoformat()
                fields = {**base, "status": "no_answer", "message": NOT_REACHED.get(reason, "No answer"), "retry_pending": True, "retry_at": retry_at}
        else:
            await db.teaching_calls.update_one({"call_id": call["call_id"]}, {"$set": {"status": "processing"}})
            path = await _copy_recording(call, data.get("recording_url"))
            number = await db.teaching_calls.count_documents({"owner_id": owner_id, "number": {"$type": "int"}}) + 1
            merge = await merge_answers(owner_id, call["business_id"], call["questions"], lines, "call", call["call_id"], number)
            remaining = [q for q in call["questions"] if q["qid"] in merge["remaining"]]
            fields = {**base, "status": "completed", "merge": merge, "recording_path": path, "recording_url": data.get("recording_url"),
                      "number": number, "topics": merge["topics"]}
            if remaining and reason != "agent_hangup" and call["kind"] != "callback":
                fields.update(status="dropped", message=f"We got cut off. Calling you back for the last {len(remaining)} questions.")
                await db.teaching_calls.update_one({"call_id": call["call_id"]}, {"$set": fields})
                await _recheck(owner_id, call)
                await place_call(owner_id, business, [{**q, "qid": f"q{i + 1}"} for i, q in enumerate(remaining)],
                                 "callback", call["session_id"], call["simulated"], call.get("test_request", True))
                return
        await db.teaching_calls.update_one({"call_id": call["call_id"]}, {"$set": fields})
        if fields.get("status") == "completed":
            await _recheck(owner_id, call)
    except Exception as e:
        logger.exception(f"Processing teaching call {call['call_id']} failed")
        await db.teaching_calls.update_one({"call_id": call["call_id"]}, {"$set": {
            "status": "failed", "active": False, "message": "We couldn't process the call. Try again or type it instead.",
            "error": type(e).__name__, "ended_at": now_iso()}})
    finally:
        _busy.discard(call["call_id"])


async def _poll(call: dict):
    try:
        data = await rc.get_call(call["retell_call_id"])
    except (rc.RetellNotConfigured, rc.RetellError, httpx.HTTPError) as e:
        logger.warning(f"get-call failed for {call['call_id']}: {e}")
        return
    status = data.get("call_status")
    if status in ("registered", "ongoing"):
        new = "in_progress" if status == "ongoing" else "ringing"
        if call["status"] != new:
            await db.teaching_calls.update_one({"call_id": call["call_id"]}, {"$set": {"status": new}})
        return
    ended_ms = data.get("end_timestamp")
    waited = ended_ms and now() - datetime.fromtimestamp(ended_ms / 1000, tz=now().tzinfo) > RECORDING_WAIT
    if status == "ended" and not data.get("recording_url") and not waited:
        return
    await process_outcome(call, data)


async def _tick():
    for c in await db.teaching_calls.find({"active": True}, {"_id": 0}).to_list(200):
        if c["call_id"] in _busy:
            continue
        if datetime.fromisoformat(c["created_at"]) < now() - STALE_AFTER:
            await db.teaching_calls.update_one({"call_id": c["call_id"], "active": True}, {"$set": {
                "status": "failed", "active": False, "message": PLACE_ERROR, "error": "stale", "ended_at": now_iso()}})
        elif not c["simulated"] and c.get("retell_call_id"):
            asyncio.create_task(_poll(c))
    while True:
        due = await db.teaching_calls.find_one_and_update(
            {"retry_pending": True, "retry_at": {"$lte": now_iso()}}, {"$set": {"retry_pending": False}}, projection={"_id": 0})
        if not due:
            break
        business = await db.businesses.find_one({"owner_id": due["owner_id"]}, {"_id": 0})
        await place_call(due["owner_id"], business, due["questions"], "retry", due["session_id"], due["simulated"],
                         due.get("test_request", True))


async def call_worker():
    while True:
        try:
            await _tick()
        except Exception:
            logger.exception("Teaching call worker tick failed")
        await asyncio.sleep(POLL_S)


async def _latest(owner_id: str):
    return await db.teaching_calls.find_one({"owner_id": owner_id}, {"_id": 0}, sort=[("created_at", -1)])


@router.get("/calls/state", summary="Teaching call panel state: active/latest call, questions left and Retell config status")
async def call_state(user=Depends(get_current_user)):
    business = await get_business(user)
    left = len(build_questions(await business_kind.ensure(user["user_id"], business)))
    cell = business.get("cell_phone_e164")
    return {"configured": rc.configured(), "model": rc.model(), "remaining": left, "latest": public_call(await _latest(user["user_id"])),
            "dial_number": cell, "dial_label": format_phone(cell) if cell else None}


class CellIn(BaseModel):
    cell_phone: str = Field(max_length=40)


def valid_cell(raw: str):
    """E.164 via phonenumbers (US default for 10-digit input); None if not a valid number."""
    try:
        n = phonenumbers.parse(raw.strip(), None if raw.strip().startswith("+") else "US")
    except phonenumbers.NumberParseException:
        return None
    return phonenumbers.format_number(n, phonenumbers.PhoneNumberFormat.E164) if phonenumbers.is_valid_number(n) else None


@router.post("/calls/number", summary="Change the cell the teaching call dials (also the signup cell + the owner's own Go Live row)")
async def set_cell(body: CellIn, user=Depends(get_current_user)):
    e164 = valid_cell(body.cell_phone)
    if not e164:
        raise HTTPException(status_code=422, detail="Enter a valid phone number")
    business = await get_business(user)
    old = business.get("cell_phone_e164")
    await db.businesses.update_one({"owner_id": user["user_id"]}, {"$set": {"cell_phone": format_phone(e164), "cell_phone_e164": e164, "updated_at": now_iso()}})
    if old and old != e164:
        try:
            await db.golive_people.update_many({"owner_id": user["user_id"], "source": "me", "phone_e164": old}, {"$set": {"phone_e164": e164}})
        except DuplicateKeyError:
            logger.info(f"Owner row for {user['user_id']} not moved: new cell already in their list")
    return {"dial_number": e164, "dial_label": format_phone(e164)}


@router.get("/calls/history", summary="Every teaching call for this owner, newest first (date, recording, transcript, facts learned)")
async def call_history(user=Depends(get_current_user)):
    calls = await db.teaching_calls.find({"owner_id": user["user_id"]}, {"_id": 0}).sort("created_at", -1).to_list(100)
    return {"calls": [public_call(c) for c in calls]}


@router.get("/calls/questions", summary="The current teaching-call question list (also used by 'Type it instead')")
async def call_questions(user=Depends(get_current_user)):
    business = await get_business(user)
    card = await business_kind.ensure(user["user_id"], business)
    qs = build_questions(card)
    return {"questions": qs, "more": max(open_count(card) - len(qs), 0)}


@router.post("/calls/start", summary="'Call me now': place the teaching call (one active call per owner)")
async def start_call(request: Request, user=Depends(get_current_user)):
    business = await get_business(user)
    if not business.get("onboarding_completed_at"):
        raise HTTPException(status_code=400, detail="Please finish setup first")
    active = await db.teaching_calls.find_one({"owner_id": user["user_id"], "active": True}, {"_id": 0})
    if active:
        return public_call(active)
    simulated = hooks_on(request) and request.headers.get("X-Simulate-Retell") == "1"
    test_request = any(h.lower().startswith(("x-simulate", "x-test")) for h in request.headers.keys())
    card = await business_kind.ensure(user["user_id"], business)
    questions = build_questions(card) or checkin_questions(card)
    if not simulated and rc.configured():
        reason = rc.real_call_block_reason(business.get("cell_phone_e164"), user, test_request)
        if reason:
            logger.warning(f"Call me now refused for {user['user_id']}: {reason}")
            raise HTTPException(status_code=403, detail=REAL_CALL_BLOCKED)
    await db.teaching_calls.update_many({"owner_id": user["user_id"], "retry_pending": True}, {"$set": {"retry_pending": False}})
    call = await place_call(user["user_id"], business, questions, "initial", new_id("sess"), simulated, test_request)
    if call["status"] == "failed":
        raise HTTPException(status_code=424, detail=PLACE_ERROR)
    return public_call(call)


class TypedAnswer(BaseModel):
    qid: str = Field(max_length=10)
    text: str = Field("", max_length=1000)


class TypedIn(BaseModel):
    answers: list[TypedAnswer] = Field(max_length=20)


@router.post("/calls/typed", summary="'Type it instead': merge typed answers into the card (source: You)")
async def typed_answers(body: TypedIn, user=Depends(get_current_user)):
    business = await get_business(user)
    questions = build_questions(await business_kind.ensure(user["user_id"], business))
    texts = {a.qid: a.text.strip() for a in body.answers if a.text.strip()}
    asked = [q for q in questions if q["qid"] in texts]
    if not asked:
        raise HTTPException(status_code=422, detail="Please answer at least one question")
    lines = [line for q in asked for line in (("ASSISTANT", q["text"]), ("OWNER", texts[q["qid"]]))]
    merge = await merge_answers(user["user_id"], business["business_id"], asked, lines, "owner", None)
    return {"merge": merge, "card": await get_card(user["user_id"], business["business_id"])}


async def _owned_call(call_id: str, user: dict) -> dict:
    c = await db.teaching_calls.find_one({"call_id": call_id, "owner_id": user["user_id"]}, {"_id": 0})
    if not c:
        raise HTTPException(status_code=404, detail="Call not found")
    return c


@router.get("/calls/{call_id}", summary="One teaching call with transcript (owner only)")
async def get_teaching_call(call_id: str, user=Depends(get_current_user)):
    return public_call(await _owned_call(call_id, user))


@router.get("/calls/{call_id}/recording", summary="Call recording copied to object storage (owner only)")
async def call_recording(call_id: str, user=Depends(get_current_user)):
    c = await _owned_call(call_id, user)
    if not c.get("recording_path"):
        raise HTTPException(status_code=404, detail="No recording")
    return Response(content=await get_object(c["recording_path"]), media_type="audio/wav")


class InjectIn(BaseModel):
    outcome: Literal["completed", "no_answer", "voicemail", "dropped", "error"]
    transcript_object: list = Field(default_factory=list)
    recording_url: Optional[str] = None


@router.post("/test/calls/{call_id}/inject", summary="TEST HOOK (ENABLE_TEST_HOOKS=true): inject a call outcome")
async def inject_outcome(call_id: str, body: InjectIn, request: Request, user=Depends(get_current_user)):
    if not hooks_on(request):
        raise HTTPException(status_code=404, detail="Not found")
    call = await _owned_call(call_id, user)
    if not call["simulated"]:
        raise HTTPException(status_code=409, detail="Only simulated calls accept injected outcomes")
    if not call["active"]:
        raise HTTPException(status_code=409, detail="Call already finished")
    data = {"completed": {"call_status": "ended", "disconnection_reason": "agent_hangup"},
            "dropped": {"call_status": "ended", "disconnection_reason": "user_hangup"},
            "no_answer": {"call_status": "not_connected", "disconnection_reason": "dial_no_answer"},
            "voicemail": {"call_status": "ended", "disconnection_reason": "voicemail_reached", "call_analysis": {"in_voicemail": True}},
            "error": {"call_status": "error", "disconnection_reason": "error_unknown"}}[body.outcome]
    data.update(transcript_object=body.transcript_object, recording_url=body.recording_url, latency=None, duration_ms=None)
    await process_outcome(call, data)
    return {"call": public_call(await _owned_call(call_id, user)), "latest": public_call(await _latest(user["user_id"]))}


@router.post("/test/calls/{call_id}/retry-now", summary="TEST HOOK: make a scheduled no-answer retry due now")
async def retry_now(call_id: str, request: Request, user=Depends(get_current_user)):
    if not hooks_on(request):
        raise HTTPException(status_code=404, detail="Not found")
    call = await _owned_call(call_id, user)
    await db.teaching_calls.update_one({"call_id": call["call_id"], "retry_pending": True}, {"$set": {"retry_at": now_iso()}})
    return {"ok": True}
