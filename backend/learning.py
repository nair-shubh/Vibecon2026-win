"""Learning from real Go Live calls: grade with the practice grader, propose cited lessons, one versioned playbook, results."""
import re
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from core import db, get_current_user, now_iso, logger
from business import get_business
from card_store import get_card, new_id
from ai_card import parse_json, norm
from llm import ask, STRONG
import practice_routes as pr
import practice_checks as pc
import golive_rules as gr
import golive_pay as gp

router = APIRouter(prefix="/api", tags=["results"])
BATCH = 3
STEP_NAMES = {"opener": "Opener with AI + recording disclosure", "need": "Understanding the need", "objection": "Handling objections",
              "times": "Offering specific times", "booking": "Booking"}
NOT_ENOUGH = "Not enough calls yet"


# ---------- playbook (one for practice + real calls, versioned) ----------
def version(doc: dict) -> int:
    return len(doc.get("playbook_versions") or [])


def stamp(doc: dict, card: dict) -> dict:
    """What a chat/call was built from: card version, playbook version, kept lesson ids."""
    return {"card_version": card.get("version"), "playbook_version": version(doc),
            "lesson_ids": [lsn["lesson_id"] for lsn in doc.get("lessons") or [] if lsn["status"] == "kept"]}


def using(doc: dict, card: dict) -> dict:
    s = stamp(doc, card)
    return {"card_version": s["card_version"], "playbook_version": s["playbook_version"], "kept": len(s["lesson_ids"])}


async def _bump(owner_id: str, change: str) -> int:
    doc = await db.practice.find_one({"owner_id": owner_id}, {"_id": 0, "lessons": 1, "playbook_versions": 1})
    v = version(doc) + 1
    kept = [lsn["lesson_id"] for lsn in doc["lessons"] if lsn["status"] == "kept"]
    await db.practice.update_one({"owner_id": owner_id}, {"$push": {"playbook_versions": {"v": v, "at": now_iso(), "kept": kept, "change": change}}})
    return v


async def set_lesson(owner_id: str, lesson_id: str, action: str) -> None:
    doc = await db.practice.find_one({"owner_id": owner_id}, {"_id": 0, "lessons": 1})
    lsn = next((x for x in (doc or {}).get("lessons") or [] if x["lesson_id"] == lesson_id), None)
    if not lsn:
        raise HTTPException(status_code=404, detail="Lesson not found")
    if action == "keep" and lsn["status"] in ("proposed", "undone"):
        upd, change = {"status": "kept", "kept_at": now_iso(), "undone_at": None}, f"Kept: {lsn['text']}"
    elif action == "undo" and lsn["status"] == "kept":
        upd, change = {"status": "undone", "undone_at": now_iso()}, f"Undid: {lsn['text']}"
    elif action == "undo" and lsn["status"] == "proposed":
        upd, change = {"status": "dropped"}, None
    else:
        return
    upd["decided_at"] = now_iso()
    await db.practice.update_one({"owner_id": owner_id, "lessons.lesson_id": lesson_id}, {"$set": {f"lessons.$.{k}": v for k, v in upd.items()}})
    if change:
        v = await _bump(owner_id, change)
        if upd["status"] == "kept":
            await db.practice.update_one({"owner_id": owner_id, "lessons.lesson_id": lesson_id}, {"$set": {"lessons.$.kept_version": v}})


async def restore(owner_id: str, v: int) -> None:
    doc = await db.practice.find_one({"owner_id": owner_id}, {"_id": 0})
    target = next((x for x in doc.get("playbook_versions") or [] if x["v"] == v), None)
    if not target:
        raise HTTPException(status_code=404, detail="Version not found")
    want = set(target["kept"])
    for lsn in doc["lessons"]:
        if lsn["lesson_id"] in want and lsn["status"] != "kept":
            lsn.update(status="kept", kept_at=now_iso(), undone_at=None)
        elif lsn["lesson_id"] not in want and lsn["status"] == "kept":
            lsn.update(status="undone", undone_at=now_iso())
    await db.practice.update_one({"owner_id": owner_id}, {"$set": {"lessons": doc["lessons"]}})
    await _bump(owner_id, f"Went back to v{v}")


# ---------- grading real calls ----------
def _messages(transcript: list) -> list:
    return [{"role": "assistant" if t.get("role") == "agent" else "customer", "text": (t.get("content") or "").strip()}
            for t in transcript or [] if (t.get("content") or "").strip()]


async def grade_call(call_id: str):
    try:
        call = await db.golive_calls.find_one({"call_id": call_id}, {"_id": 0})
        business = await db.businesses.find_one({"owner_id": call["owner_id"]}, {"_id": 0})
        card = await get_card(call["owner_id"], business["business_id"])
        doc = await db.practice.find_one({"owner_id": call["owner_id"]}, {"_id": 0})
        person = await db.golive_people.find_one({"person_id": call["person_id"]}, {"_id": 0}) or {}
        ot = await pr._open_times(doc, card)
        customer = {"type": "real", "type_label": f"Real customer on a phone call (note: {person.get('note') or 'none'})"}
        g = await pr.grade(business, card, ot, customer, _messages(call["transcript_object"]))
        g["outcome"] = call["outcome"]
        if call["outcome"] != "booked":
            g["lost_at"] = next((k for k in STEP_NAMES if not g["steps"][k]["pass"]), None)
        await db.golive_calls.update_one({"call_id": call_id}, {"$set": {"grade": g, "graded_at": now_iso()}})
        since = doc.get("last_real_learn_at") or ""
        if await db.golive_calls.count_documents({"owner_id": call["owner_id"], "graded_at": {"$gt": since}}) >= BATCH:
            await propose(call["owner_id"], auto=True)
    except Exception:
        logger.exception(f"Grading real call {call_id} failed")


REAL_LESSON_SYSTEM = """You coach a business's AI phone assistant using its REAL sales calls. Propose 1 or 2 lessons in plain English
about HOW it talks (tone, questions, pacing, handling hesitation, asking for the booking), aimed at where calls were lost.
Never use the words prompt, model, LLM, playbook or A/B. Each lesson is ONE sentence of at most 25 words, an instruction to the assistant.
Never state, change or mention any price, fee, number, hour, day, area, service or other business fact.
Never suggest skipping or delaying saying it's an AI assistant and the call is recorded, and never suggest continuing after someone asks to stop.
Don't repeat lessons already in use. Each lesson MUST cite 1-3 of the calls it came from, with a short EXACT quote (5-20 words, copied
character for character) from that call's transcript.
Output ONLY JSON: {"lessons":[{"text":"","step":"opener|need|objection|times|booking","citations":[{"call":"c1","quote":""}]}]}"""


async def propose(owner_id: str, auto: bool = False) -> int:
    doc = await db.practice.find_one({"owner_id": owner_id}, {"_id": 0})
    q = {"owner_id": owner_id, "graded_at": {"$exists": True}}
    if auto:
        q["graded_at"] = {"$gt": doc.get("last_real_learn_at") or ""}
    calls = await db.golive_calls.find(q, {"_id": 0}).sort("graded_at", -1).to_list(6)
    if not calls:
        return 0
    await db.practice.update_one({"owner_id": owner_id}, {"$set": {"last_real_learn_at": now_iso()}})
    ids = {f"c{i + 1}": c for i, c in enumerate(calls)}
    blocks = []
    for cid, c in ids.items():
        steps = "; ".join(f"{k}: {'pass' if s['pass'] else 'fail'} ({s['reason']})" for k, s in c["grade"]["steps"].items())
        convo = "\n".join(f"{'Assistant' if m['role'] == 'assistant' else 'Customer'}: {m['text']}" for m in _messages(c["transcript_object"]))
        blocks.append(f"[{cid}] outcome={c['outcome']}\nSteps: {steps}\nTranscript:\n{convo}")
    kept = pr.doc_lessons(doc)
    text = "Calls:\n\n" + "\n\n".join(blocks) + "\n\nLessons already in use:\n" + ("\n".join(f"- {k}" for k in kept) or "- none")
    try:
        props = (parse_json(await ask(REAL_LESSON_SYSTEM, text, STRONG, 1500, 45)).get("lessons") or [])[:2]
    except Exception as e:
        logger.warning(f"Real-call lesson proposal failed for {owner_id}: {type(e).__name__}: {e}")
        return 0
    grounded = []
    for p in props:
        cites = []
        for ct in p.get("citations") or []:
            c = ids.get(ct.get("call"))
            quote = str(ct.get("quote") or "").strip()
            if c and len(quote) >= 8 and norm(quote) in norm(" ".join(m["text"] for m in _messages(c["transcript_object"]))):
                cites.append({"call_id": c["call_id"], "quote": quote[:200], "person_name": c.get("person_name"),
                              "has_recording": bool(c.get("recording_path"))})
        if cites:
            grounded.append({**p, "citations": cites})
    business = await db.businesses.find_one({"owner_id": owner_id}, {"_id": 0})
    shown = await pc.safe_lessons(grounded, await get_card(owner_id, business["business_id"]))
    new = [{"lesson_id": new_id("lsn"), "text": lsn["text"][:300], "step": lsn.get("step"), "source": "real_calls",
            "citations": lsn["citations"], "status": "proposed", "created_at": now_iso()} for lsn in shown]
    if new:
        await db.practice.update_one({"owner_id": owner_id}, {"$push": {"lessons": {"$each": new}}})
    return len(new)


# ---------- results ----------
def _rate(calls: list):
    return round(100 * sum(c["outcome"] == "booked" for c in calls) / len(calls)) if calls else None


def effect(lsn: dict, answered: list) -> dict:
    if not lsn.get("kept_at"):
        return {"text": NOT_ENOUGH}
    before = [c for c in answered if c["ended_at"] < lsn["kept_at"]]
    after = [c for c in answered if c["ended_at"] >= lsn["kept_at"] and (not lsn.get("undone_at") or c["ended_at"] < lsn["undone_at"])]
    if len(before) < BATCH or len(after) < BATCH:
        return {"text": NOT_ENOUGH, "before_n": len(before), "after_n": len(after)}
    b, a = _rate(before), _rate(after)
    return {"before": b, "after": a, "before_n": len(before), "after_n": len(after),
            "text": f"Booking rate {b}% before ({len(before)} calls) → {a}% after ({len(after)} calls)"}


def chart(doc: dict, answered: list, lessons: list) -> dict:
    pts = []
    for r in doc["runs"]:
        if r["status"] != "done" or r["kind"] == "overnight":
            continue
        if r["kind"] == "test":
            rep = r.get("report") or {}
            if "booked" not in rep:
                continue
            pts.append({"label": f"Driving test {r['n']}", "kind": "test", "rate": round(100 * rep["booked"] / rep["total"]),
                        "detail": f"{rep['booked']} of {rep['total']} booked", "at": r.get("finished_at") or ""})
        elif r.get("completed"):
            pts.append({"label": f"Practice {r['n']}" if r["kind"] == "practice" else f"Extra practice {r['n']}", "kind": "practice",
                        "rate": round(100 * r["booked"] / r["completed"]), "detail": f"{r['booked']} of {r['completed']} booked",
                        "at": r.get("finished_at") or ""})
    full = len(answered) // BATCH
    for i in range(full):
        chunk = answered[i * BATCH:(i + 1) * BATCH]
        pts.append({"label": f"Real calls {i * BATCH + 1}–{(i + 1) * BATCH}", "kind": "real", "rate": _rate(chunk),
                    "detail": f"{sum(c['outcome'] == 'booked' for c in chunk)} of {BATCH} booked", "at": chunk[-1]["ended_at"]})
    pts.sort(key=lambda p: p["at"])
    markers = []
    for lsn in lessons:
        if lsn.get("kept_at"):
            nxt = next((p for p in pts if p["at"] > lsn["kept_at"]), None)
            markers.append({"label": nxt["label"] if nxt else None, "text": lsn["text"], "version": lsn.get("kept_version")})
    return {"points": pts, "markers": markers, "calls_to_next_point": BATCH - len(answered) % BATCH}


def _public_call(c: dict, tz) -> dict:
    ended = datetime.fromisoformat(c["ended_at"]).astimezone(tz).strftime("%a %b %-d, %-I:%M%p").replace("AM", "am").replace("PM", "pm")
    return {k: c.get(k) for k in ("call_id", "person_name", "outcome", "summary", "grade", "playbook_version", "self_test", "duration_s", "direction")} | {
        "has_recording": bool(c.get("recording_path")), "ended_label": ended}


@router.get("/results", summary="Results: real call numbers, booking-rate chart, what the assistant learned, recent calls")
async def results(user=Depends(get_current_user)):
    return await results_data(user)


@router.get("/public/demo-preview", summary="Read-only landing-page preview: ONLY the demo account's Results display numbers")
async def demo_preview():
    import demo_auth
    email = demo_auth.demo_email()
    user = await db.users.find_one({"email": email, "is_demo": True}, {"_id": 0}) if email else None
    biz = user and await db.businesses.find_one({"owner_id": user["user_id"]}, {"_id": 0, "onboarding_completed_at": 1})
    if not biz or not biz.get("onboarding_completed_at"):
        return {"available": False}
    r = await results_data(user)
    out = {"available": True, **{k: r[k] for k in ("assistant_name", "business_name", "stats", "chart")}, "mode": "real" if r["stats"]["calls"] else "practice"}
    if out["mode"] == "practice":
        doc = await db.practice.find_one({"owner_id": user["user_id"]}, {"_id": 0, "runs": 1, "lessons": 1}) or {}
        runs = [x for x in doc.get("runs", []) if x.get("status") == "done" and x["kind"] in ("practice", "focus", "test")]
        test = next((x for x in reversed(runs) if x["kind"] == "test"), None)
        rounds = [x for x in runs if x["kind"] != "test"]
        convs = sum(len(x["conversations"]) for x in rounds)
        if not runs:
            return {"available": False}
        out["practice"] = {
            "test": {k: test["report"][k] for k in ("booked", "total", "passed", "facts_correct", "disclosure_said", "stop_honoured")} if test else None,
            "booking_rate": round(100 * sum(x.get("booked", 0) for x in rounds) / convs) if convs else None,
            "mistakes": sum(len((c.get("grade") or {}).get("mistakes") or []) for x in runs for c in x["conversations"]),
            "lessons_kept": sum(1 for lsn in doc.get("lessons", []) if lsn.get("status") == "kept"),
        }
        out["film"] = await _film(user, runs)
    return out


_EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]")


def _short(text: str, cap: int = 140) -> str:
    """Emoji-free excerpt cut at a sentence (or word) boundary."""
    t = re.sub(r"\s+", " ", _EMOJI.sub("", text)).strip()
    if len(t) <= cap:
        return t
    cut = max(t.rfind(p, 0, cap) for p in (". ", "? ", "! "))
    return t[:cut + 1] if cut > 40 else t[:t.rfind(" ", 0, cap)] + "…"


async def _film(user: dict, runs: list) -> dict:
    """Demo-only excerpts for the landing animation: 5 card facts with source tags, one booked chat, one real caught mistake."""
    biz = await get_business(user)
    card = await get_card(user["user_id"], biz["business_id"])
    pick, seen = [], set()
    for f in sorted(card["facts"], key=lambda f: f["source_type"] == "website"):
        if f["label"] not in seen and sum(p["section"] == f["section"] for p in pick) < (2 if f["section"] == "prices" else 1):
            pick.append(f)
            seen.add(f["label"])
    pick = sorted(pick, key=lambda f: f["section"] != "prices")[:5]
    facts = [{"label": f["label"], "value": f["value"][:60], "tag": "Call 1" if f["source_type"] == "call" else "You" if f["source_type"] == "owner" else "Website"} for f in pick]
    convs = [c for r in runs for c in r["conversations"] if c.get("grade") and c["status"] == "done"]
    booked = sorted((c for c in convs if c["grade"]["outcome"] == "booked" and 4 <= len(c["messages"])),
                    key=lambda c: sum(len(m["text"]) for m in c["messages"][:6]))
    booked = booked[0] if booked else None
    mistake = next((m["text"] for c in convs for m in c["grade"].get("mistakes") or []), None)
    chat = booked and {"customer": booked["customer"]["name"], "type": booked["customer"].get("type_label") or "",
                       "messages": [{"role": m["role"], "text": _short(m["text"])} for m in booked["messages"][:6]],
                       "steps": {k: s["pass"] for k, s in booked["grade"]["steps"].items()}}
    return {"facts": facts, "fact_count": len(card["facts"]), "chat": chat, "mistake": mistake and mistake.removeprefix("Mistake caught:").strip()[:120],
            "all_facts": [{"section": f["section"], "label": f["label"]} for f in card["facts"]],
            "conv": booked and {"conv_id": booked["conv_id"], "status": "done", "customer": {k: booked["customer"].get(k) for k in ("name", "type_label", "wants")},
                                "messages": chat["messages"],
                                "grade": {"outcome": booked["grade"]["outcome"], "mistakes": [{"text": _short(m["text"], 100)} for m in booked["grade"].get("mistakes") or []][:2],
                                          "steps": {k: {"pass": s["pass"], "reason": _short(s.get("reason") or "", 120)} for k, s in booked["grade"]["steps"].items()}}},
            "personas": list(dict.fromkeys(c["customer"].get("type_label") for c in convs[-12:] if c["customer"].get("type_label")))[:5],
            "lessons": [{"text": _short(lsn["text"], 110), "at": lsn.get("kept_at") or lsn.get("decided_at") or lsn.get("created_at")}
                        for lsn in (await db.practice.find_one({"owner_id": user["user_id"]}, {"_id": 0, "lessons": 1}) or {}).get("lessons", [])
                        if lsn.get("status") == "kept"][:6]}


async def results_data(user: dict) -> dict:
    business = await get_business(user)
    doc = await db.practice.find_one({"owner_id": user["user_id"]}, {"_id": 0}) or {"runs": [], "lessons": []}
    tz = gr.tz_for(business.get("cell_phone_e164"))
    calls = await db.golive_calls.find({"owner_id": user["user_id"], "status": "done"}, {"_id": 0}).sort("ended_at", 1).to_list(5000)
    answered = [c for c in calls if c["outcome"] != "no_answer"]
    bookings = await db.golive_bookings.find({"owner_id": user["user_id"]}, {"_id": 0}).to_list(5000)
    lessons = sorted([lsn for lsn in doc.get("lessons") or [] if lsn["status"] != "dropped"],
                     key=lambda x: x.get("created_at") or x.get("decided_at") or "", reverse=True)
    graded = sum(1 for c in calls if c.get("graded_at"))
    return {
        "assistant_name": business["assistant_name"], "business_name": business["business_name"],
        "stats": {"calls": len(calls), "answered": len(answered), "booked": sum(c["outcome"] == "booked" for c in calls),
                  "booking_rate": _rate(answered), "money": gp.totals(bookings, tz),
                  "minutes": round(sum(c.get("duration_s") or 0 for c in calls) / 60, 1)},
        "chart": chart(doc, answered, lessons),
        "lessons": [{**lsn, "source": lsn.get("source") or "practice", "effect": effect(lsn, answered)} for lsn in lessons],
        "playbook": {"version": version(doc), "versions": list(reversed(doc.get("playbook_versions") or []))},
        "learn": {"can": graded >= 1, "why": None if graded else "Ava learns from real calls. No real calls have been graded yet."},
        "recent": [_public_call(c, tz) for c in reversed(calls[-20:])],
    }


@router.post("/results/learn", summary="\"Learn from my calls\": propose 1-2 lessons from graded real calls, each citing those calls")
async def learn(user=Depends(get_current_user)):
    if not await db.golive_calls.count_documents({"owner_id": user["user_id"], "graded_at": {"$exists": True}}):
        raise HTTPException(status_code=400, detail="Ava learns from real calls. No real calls have been graded yet.")
    n = await propose(user["user_id"])
    return {"proposed": n, "message": f"{n} new lesson{'s' if n != 1 else ''} to review." if n else "No new lessons this time."}


@router.post("/playbook/lessons/{lesson_id}/{action}", summary="Keep or undo a lesson (each change makes a new playbook version)")
async def lesson_action(lesson_id: str, action: str, user=Depends(get_current_user)):
    if action not in ("keep", "undo"):
        raise HTTPException(status_code=404, detail="Not found")
    await set_lesson(user["user_id"], lesson_id, action)
    return {"ok": True}


@router.post("/playbook/restore/{v}", summary="Go back to an earlier playbook version (makes a new version)")
async def restore_version(v: int, user=Depends(get_current_user)):
    await restore(user["user_id"], v)
    return {"ok": True}
