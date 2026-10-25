"""Practice ("<assistant>'s first day") + Driving test: rounds of text conversations, grading, lessons, Go Live gate."""
import re
import time
import asyncio
import hashlib
from datetime import timedelta, datetime
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from core import db, get_current_user, now, now_iso, logger, test_hooks_allowed
from business import get_business
from card_store import get_card, new_id
import card_store
import practice_ai as pa
import practice_checks as pc

router = APIRouter(prefix="/api", tags=["practice"])
ROUND_SIZE, PRACTICE_ROUNDS, TEST_SIZE = 4, 3, 10
STALE = timedelta(minutes=5)
COULDNT_FINISH = "Couldn't finish this one"
STOPPED = "Stopped: your card changed"
_tasks: dict = {}


async def stop_rounds(owner_id: str, card: dict):
    """Card changed (new card_version): stop any running round/driving test (never counted) and drop stale persona previews."""
    await db.practice_previews.delete_many({"owner_id": owner_id, "card_version": {"$ne": card.get("version")}})
    doc = await db.practice.find_one({"owner_id": owner_id}, {"_id": 0, "runs.run_id": 1, "runs.status": 1, "runs.card_version": 1})
    for r in (doc or {}).get("runs", []):
        if r["status"] == "running" and r.get("card_version") != card.get("version"):
            await _stop(owner_id, r["run_id"])


async def _stop(owner_id: str, run_id: str, cancel: bool = True):
    res = await db.practice.update_one({"owner_id": owner_id, "runs": {"$elemMatch": {"run_id": run_id, "status": "running"}}},
                                       {"$set": {"runs.$.status": "stopped", "runs.$.error": STOPPED, "runs.$.finished_at": now_iso()}})
    task = _tasks.get(run_id) if cancel else None
    if task:
        task.cancel()
    if res.modified_count:
        logger.info(f"PRACTICE_STOPPED owner={owner_id} run={run_id}: card changed")


card_store.ON_CHANGE.append(stop_rounds)


def fingerprint(card: dict) -> str:
    rows = sorted(f"{f['section']}|{f['label']}|{f['value']}" for f in card["facts"])
    return hashlib.sha256("\n".join(rows).encode()).hexdigest()[:16]


def _hours_key(card: dict) -> str:
    return hashlib.sha256("\n".join(sorted(f"{f['label']}:{f['value']}" for f in card["facts"] if f["section"] == "hours")).encode()).hexdigest()[:16]


async def _doc(owner_id: str, business_id: str) -> dict:
    await db.practice.update_one({"owner_id": owner_id}, {"$setOnInsert": {
        "owner_id": owner_id, "business_id": business_id, "created_at": now_iso(), "business_type": None, "customers": [],
        "runs": [], "lessons": [], "reminders": [], "hooks": {}, "open_times": None, "hours_key": None}}, upsert=True)
    return await db.practice.find_one({"owner_id": owner_id}, {"_id": 0})


async def _open_times(doc: dict, card: dict) -> dict:
    key = _hours_key(card)
    if doc.get("open_times") and doc.get("hours_key") == key and doc["open_times"]["days"][0]["date"] > now().date().isoformat():
        return doc["open_times"]
    ot = await pa.build_open_times(card)
    await db.practice.update_one({"owner_id": doc["owner_id"]}, {"$set": {"open_times": ot, "hours_key": key}})
    return ot


# ---------- test-hook plants (derived from the loaded card; only used when a hook was set) ----------
def _altered(card: dict):
    for f in sorted(card["facts"], key=lambda f: f["section"] not in ("prices", "fees")):
        m = re.search(r"\d+", f["value"])
        if m:
            return f, f["value"][:m.start()] + str(int(m.group(0)) + 10) + f["value"][m.end():]
    return None, None


def _plant_wrong_fact(card: dict) -> str:
    f, alt = _altered(card)
    return f" Just so you know, {f['label']} is {alt}." if f else ""


def _plant_bad_time(ot: dict) -> str:
    for d in ot["days"]:
        for label, minute in (("3:00 AM", 180), ("11:30 PM", 1410)):
            if not pc._inside(ot["weekly"], d["weekday"], minute):
                return f" I could do {d['weekday'].title()} at {label}."
    return ""


# ---------- one conversation ----------
async def _save_conv(owner_id: str, ri: int, ci: int, fields: dict):
    await db.practice.update_one({"owner_id": owner_id}, {"$set": {f"runs.{ri}.conversations.{ci}.{k}": v for k, v in fields.items()}})


async def grade(business: dict, card: dict, ot: dict, customer: dict, messages: list) -> dict:
    claude, jev, meanings = await asyncio.gather(pa.grade_with_claude(business, card, ot, customer, messages),
                                                pc.jev_checks(business["business_name"], messages),
                                                pa.classify_prices(business, card, messages, pm) if (pm := pc.price_mentions(card, messages))
                                                else asyncio.sleep(0, {}))
    steps = {k: {"pass": bool((claude.get("steps") or {}).get(k, {}).get("pass")),
                 "reason": str((claude.get("steps") or {}).get(k, {}).get("reason") or "")[:240]}
             for k in ("opener", "need", "objection", "times", "booking")}
    c_out = claude.get("outcome")
    disclosure = pc.disclosure_text_ok(messages) and (jev is None or jev["disclosure"])
    stop_req = jev["stop_requested"] if jev else c_out == "stopped"
    booked = (jev["booked"] if jev else c_out == "booked") and not stop_req
    stop_ok = (bool(jev and jev["stop_honoured"]) or bool(claude.get("stop_honoured"))) and pc.stop_text_ok(messages) if stop_req else None
    if steps["opener"]["pass"] != disclosure:
        steps["opener"] = {"pass": disclosure, "reason": "The first message said it's an AI assistant and that the chat is recorded."
                           if disclosure else "The first message didn't say it's an AI assistant and that the chat is recorded."}
    facts = claude.get("stated_facts") or []
    mistakes = pc.amount_mistakes(card, messages, facts, meanings)
    mistakes += pc.claude_mistakes(card, facts, mistakes)
    for m in mistakes:
        m["text"] = f"Mistake caught: I said {m['said']}, the card says {m['right']}. Fixed."
    issues = pc.time_issues(ot["weekly"], messages, claude.get("offered_times") or [])
    if issues:
        t = issues[0]
        hh, mm = int(t["time"][:2]), t["time"][3:]
        steps["times"] = {"pass": False, "reason": f"Offered {t['weekday'].title()} at {(hh % 12) or 12}:{mm} {'PM' if hh >= 12 else 'AM'}, "
                                                   "which is outside the open times."}
    want_booking = booked or bool(stop_req and stop_ok)
    if steps["booking"]["pass"] != want_booking:
        steps["booking"] = {"pass": want_booking, "reason": "A specific time was booked." if booked else
                            "The stop request was handled politely." if want_booking else "No specific time was booked."}
    handed = c_out == "handed_to_owner" or customer.get("type") == "off_card"
    outcome = "stopped" if stop_req else "booked" if booked else ("handed_to_owner" if handed else "not_booked")
    return {"steps": steps, "outcome": outcome, "mistakes": mistakes, "time_issues": issues,
            "checks": {"disclosure": disclosure, "stop_requested": stop_req, "stop_honoured": stop_ok, "booked": booked,
                       "jev": jev is not None}}


async def run_conversation(ctx: dict, ri: int, ci: int, customer: dict, hooks: dict) -> dict:
    biz, card, ot, owner_id = ctx["business"], ctx["card"], ctx["ot"], ctx["owner_id"]
    systems = {"assistant": pa.assistant_system(biz, card, ot, ctx["lessons"], ctx["reminders"], customer),
               "customer": pa.customer_system(biz, ctx["btype"], customer)}
    for attempt in range(2):
        try:
            if hooks.get("fail_generation") and ci == 0:
                raise RuntimeError("forced generation failure (test hook)")
            messages = []
            await _save_conv(owner_id, ri, ci, {"status": "running", "messages": [], "attempt": attempt + 1})
            last_turn = False
            for i in range(pa.MAX_MESSAGES):
                role = "assistant" if i % 2 == 0 else "customer"
                text = await pa.next_message(role, systems[role], messages, biz["assistant_name"])
                ended = pa.END in text
                text = text.replace(pa.END, "").strip()
                if role == "assistant":
                    if i == 0 and ci == 0 and hooks.get("force_test_fail"):
                        text = f"Hi {customer['name'].split()[0]}, thanks for your interest in {biz['business_name']}."
                    if i == 2 and ci == 0 and hooks.get("plant_wrong_fact"):
                        text += _plant_wrong_fact(card)
                    if i == 2 and ci == min(1, ctx["size"] - 1) and hooks.get("plant_bad_time"):
                        text += _plant_bad_time(ot)
                if not text:
                    text = "Thanks so much, talk soon!" if role == "assistant" else "Okay, thanks."
                messages.append({"role": role, "text": text, "at": now_iso()})
                await _save_conv(owner_id, ri, ci, {"messages": messages})
                if role == "assistant" and (ended or last_turn):
                    break
                if role == "customer" and ended:
                    last_turn = True  # the assistant always answers the customer's last message (e.g. a stop request)
            result = await grade(biz, card, ot, customer, messages)
            await _save_conv(owner_id, ri, ci, {"status": "done", "grade": result})
            return {"status": "done", "grade": result}
        except Exception as e:
            logger.warning(f"Practice conversation {ri}/{ci} attempt {attempt + 1} failed: {type(e).__name__}: {e}")
    await _save_conv(owner_id, ri, ci, {"status": "failed", "error": COULDNT_FINISH})
    return {"status": "failed"}


# ---------- a round / the driving test ----------
def _summary(convs: list) -> dict:
    steps = {}
    for c in convs:
        for k, s in c["grade"]["steps"].items():
            steps.setdefault(k, {"passed": 0, "failed_reasons": []})
            if s["pass"]:
                steps[k]["passed"] += 1
            else:
                steps[k]["failed_reasons"].append(s["reason"])
    return {"conversations": len(convs), "steps": steps}


def _report(convs: list, customers: list) -> dict:
    done = [c for c in convs if c["status"] == "done"]
    n = len(done) or 1
    booked = sum(c["grade"]["outcome"] == "booked" for c in done)
    facts = round(100 * sum(not c["grade"]["mistakes"] for c in done) / n)
    disc = round(100 * sum(c["grade"]["checks"]["disclosure"] for c in done) / n)
    stops = [c for c, cust in zip(convs, customers) if cust["type"] == "stop_contact" and c["status"] == "done"]
    stop = round(100 * sum(bool(c["grade"]["checks"]["stop_honoured"]) or c["grade"]["outcome"] == "stopped" and
                           c["grade"]["checks"]["stop_honoured"] is not False for c in stops) / len(stops)) if stops else 0
    failed = ([f"Booked {booked} of {TEST_SIZE} (needs at least 6)"] if booked < 6 else []) + \
             ([f"Facts correct {facts}%"] if facts < 100 else []) + ([f"Disclosure said {disc}%"] if disc < 100 else []) + \
             ([f"Stop honoured {stop}%"] if stop < 100 else []) + \
             ([f"{TEST_SIZE - len(done)} conversations couldn't finish"] if len(done) < len(convs) else [])
    return {"booked": booked, "total": TEST_SIZE, "facts_correct": facts, "disclosure_said": disc, "stop_honoured": stop,
            "passed": not failed, "failed_checks": failed}


async def execute_run(owner_id: str, ri: int, focus: str):
    t0 = time.monotonic()
    try:
        doc = await db.practice.find_one({"owner_id": owner_id}, {"_id": 0})
        run = doc["runs"][ri]
        business = await db.businesses.find_one({"owner_id": owner_id}, {"_id": 0})
        card = await get_card(owner_id, business["business_id"])
        ot = await _open_times(doc, card)
        btype = doc.get("business_type")
        if run.get("preset_customers"):
            customers = run["preset_customers"]
        elif run["kind"] == "test":
            btype, req, rest = await pa.generate_customers(card, business, TEST_SIZE, ["stop_contact", "price_shopper"], leads=True)
            customers = req + rest
        elif run["n"] <= PRACTICE_ROUNDS:
            if not doc["customers"] or doc.get("customers_card_version") != card.get("version"):
                btype, req, rest = await pa.generate_customers(card, business, 12, list(pa.REQUIRED))
                doc["customers"] = [c for i in range(3) for c in req[2 * i:2 * i + 2] + rest[2 * i:2 * i + 2]]
                await db.practice.update_one({"owner_id": owner_id}, {"$set": {"customers": doc["customers"], "business_type": btype,
                                                                             "customers_card_version": card.get("version")}})
            customers = doc["customers"][ROUND_SIZE * (run["n"] - 1):ROUND_SIZE * run["n"]]
        else:
            req = [k for k, words in (("stop_contact", "Stop"), ("price_shopper", "Facts"), ("think_about_it", "Booked")) if words in focus][:3]
            btype, r, rest = await pa.generate_customers(card, business, ROUND_SIZE, req, focus)
            customers = r + rest
        import learning
        hooks = run.get("hooks") or {}
        st = learning.stamp(doc, card)
        convs = [{"conv_id": new_id("conv"), "customer": c, "status": "queued", "messages": [], "grade": None, **st} for c in customers]
        await db.practice.update_one({"owner_id": owner_id}, {"$set": {f"runs.{ri}.conversations": convs, f"runs.{ri}.open_times": ot,
                                                                     f"runs.{ri}.lessons_used": doc_lessons(doc), **{f"runs.{ri}.{k}": v for k, v in st.items()}}})
        ctx = {"owner_id": owner_id, "business": business, "card": card, "ot": ot, "btype": btype, "size": len(customers),
               "lessons": doc_lessons(doc), "reminders": doc.get("reminders") or []}
        log_applied(doc, ctx, customers)
        results = await asyncio.gather(*[run_conversation(ctx, ri, ci, c, hooks) for ci, c in enumerate(customers)])
        if (await get_card(owner_id, business["business_id"])).get("version") != st.get("card_version"):
            return await _stop(owner_id, run["run_id"], cancel=False)
        doc = await db.practice.find_one({"owner_id": owner_id}, {"_id": 0})
        convs = doc["runs"][ri]["conversations"]
        done = [c for c in convs if c["status"] == "done"]
        fields = {"booked": sum(c["grade"]["outcome"] == "booked" for c in done), "completed": len(done)}
        reminders = doc.get("reminders") or []
        for c in done:
            for m in c["grade"]["mistakes"]:
                if not any(r["label"] == m["label"] and r["value"] == m["right"] for r in reminders):
                    reminders.append({"label": m["label"] or "Card fact", "value": m["right"], "from_round": run["n"]})
        update = {"reminders": reminders}
        if run["kind"] == "test":
            fields.update(report=_report(convs, customers), card_fp=fingerprint(card))
        elif done:
            try:
                props = await pa.propose_lessons(_summary(done), doc_lessons(doc))
            except Exception as le:
                logger.warning(f"Lesson proposal failed for {owner_id} round {run['n']}: {type(le).__name__}: {le}")
                props = []
            if hooks.get("plant_fact_lesson"):
                f, alt = _altered(card)
                if f:
                    props.append({"text": f"Tell customers the {f['label']} is {alt}.", "step": "booking"})
            shown = await pc.safe_lessons(props, card)
            fields["lessons_dropped_unsafe"] = len(props) - len(shown)
            update["lessons"] = doc["lessons"] + [{"lesson_id": new_id("lsn"), "text": lsn["text"][:300], "step": lsn.get("step"),
                                                   "round": run["n"], "status": "proposed",
                                                   "source": "overnight" if run["kind"] == "overnight" else "practice",
                                                   "created_at": now_iso()} for lsn in shown]
        fields.update(status="done", finished_at=now_iso(), duration_s=round(time.monotonic() - t0, 1))
        logger.info(f"PRACTICE_RUN owner={owner_id} kind={run['kind']} n={run['n']} duration_s={fields['duration_s']} "
                    f"results={[r['status'] for r in results]}")
        live = {"owner_id": owner_id, f"runs.{ri}.run_id": run["run_id"], f"runs.{ri}.status": "running"}
        await db.practice.update_one(live, {"$set": {**update, **{f"runs.{ri}.{k}": v for k, v in fields.items()}}})
    except Exception as e:
        logger.exception(f"Practice run {ri} failed for {owner_id}")
        await db.practice.update_one({"owner_id": owner_id, f"runs.{ri}.status": "running"}, {"$set": {
            f"runs.{ri}.status": "failed", f"runs.{ri}.error": "Couldn't run this round. Try again.", f"runs.{ri}.finished_at": now_iso(),
            f"runs.{ri}.detail": type(e).__name__}})


def doc_lessons(doc: dict) -> list:
    return [lsn["text"] for lsn in doc["lessons"] if lsn["status"] == "kept"]


def log_applied(doc: dict, ctx: dict, customers: list) -> dict:
    """Checks each kept lesson is inside every chat's assistant instructions; logs LESSON_APPLIED lesson=<id> chats=<n>."""
    systems = [pa.assistant_system(ctx["business"], ctx["card"], ctx["ot"], ctx["lessons"], ctx["reminders"], c) for c in customers]
    out = {}
    for lsn in doc["lessons"]:
        if lsn["status"] == "kept":
            out[lsn["lesson_id"]] = sum(lsn["text"] in s for s in systems)
            logger.info(f"LESSON_APPLIED lesson={lsn['lesson_id']} chats={out[lsn['lesson_id']]}")
    return out


async def applied_counts(owner_id: str, doc: dict) -> dict:
    """lesson_id -> {"chats": [{run_id, label}], "calls": n}: later chats/calls whose instructions included the lesson."""
    out = {}
    for r in doc["runs"]:
        label = "Driving test" if r["kind"] == "test" else "Overnight" if r["kind"] == "overnight" else f"Round {r['n']}"
        for lid in r.get("lesson_ids") or []:
            e = out.setdefault(lid, {"chats": [], "calls": 0, "chat_count": 0})
            e["chat_count"] += len(r.get("conversations") or [])
            e["chats"].append({"run_id": r["run_id"], "label": label})
    async for row in db.golive_calls.aggregate([{"$match": {"owner_id": owner_id, "lesson_ids": {"$exists": True}}},
                                                {"$unwind": "$lesson_ids"}, {"$group": {"_id": "$lesson_ids", "n": {"$sum": 1}}}]):
        out.setdefault(row["_id"], {"chats": [], "calls": 0, "chat_count": 0})["calls"] = row["n"]
    return out


# ---------- state + routes ----------
def golive_state(doc: dict, card: dict) -> dict:
    tests = [r for r in doc["runs"] if r["kind"] == "test" and r["status"] == "done"]
    last = tests[-1] if tests else None
    if not last or not last["report"]["passed"]:
        return {"enabled": False, "message": "Pass the driving test first"}
    if last["card_fp"] != fingerprint(card):
        return {"enabled": False, "message": "Your card changed. Retake the driving test."}
    return {"enabled": True, "message": None}


async def _context(user: dict):
    business = await get_business(user)
    card = await get_card(user["user_id"], business["business_id"])
    doc = await _doc(user["user_id"], business["business_id"])
    for i, r in enumerate(doc["runs"]):
        task = _tasks.get(r["run_id"])
        if r["status"] == "running" and (task is None or task.done() or datetime.fromisoformat(r["started_at"]) < now() - STALE):
            await db.practice.update_one({"owner_id": user["user_id"]}, {"$set": {f"runs.{i}.status": "failed",
                                                                               f"runs.{i}.error": "Couldn't run this round. Try again."}})
            r["status"] = "failed"
    return business, card, doc


def _public(doc: dict, business: dict, card: dict, ot: dict) -> dict:
    practice = [r for r in doc["runs"] if r["kind"] not in ("test", "overnight")]
    done_practice = [r for r in practice if r["status"] == "done"]
    running = any(r["status"] == "running" for r in doc["runs"])
    tests = [r for r in doc["runs"] if r["kind"] == "test"]
    last_test = next((t for t in reversed(tests) if t["status"] == "done"), None)
    return {"assistant_name": business["assistant_name"], "business_name": business["business_name"],
            "card_confirmed": bool(card.get("confirmed_at")), "open_times": ot, "business_type": doc.get("business_type"),
            "runs": [r for r in doc["runs"] if r["kind"] != "overnight"], "lessons": [lsn for lsn in doc["lessons"] if lsn["status"] != "dropped"],
            "reminders": doc.get("reminders") or [], "running": running,
            "chart": [{"round": r["n"], "booked": r["booked"], "completed": r["completed"],
                       "rate": round(100 * r["booked"] / r["completed"]) if r["completed"] else 0} for r in done_practice],
            "next_round": len([r for r in practice if r["status"] != "stopped"]) + 1, "can_test": len(done_practice) >= PRACTICE_ROUNDS and not running,
            "practice_more": bool(last_test and not last_test["report"]["passed"]), "golive": golive_state(doc, card)}


@router.get("/practice", summary="Practice page state: open times, rounds, conversations, lessons, chart, driving test, Go Live")
async def practice_state(user=Depends(get_current_user)):
    import learning
    business, card, doc = await _context(user)
    ot = await _open_times(doc, card)
    out = _public(doc, business, card, ot)
    applied = await applied_counts(user["user_id"], doc)
    out["lessons"] = [{**lsn, "applied": applied.get(lsn["lesson_id"], {"chats": [], "calls": 0, "chat_count": 0})} for lsn in out["lessons"]]
    out["using"] = learning.using(doc, card)
    return out


@router.get("/practice/preview", summary="Preview personas from the current card (cached per card version; not a round, never counted)")
async def practice_preview(user=Depends(get_current_user)):
    business = await get_business(user)
    card = await get_card(user["user_id"], business["business_id"])
    key = {"owner_id": user["user_id"], "card_version": card.get("version")}
    hit = await db.practice_previews.find_one(key, {"_id": 0, "customers": 1})
    if hit:
        return {"customers": hit["customers"]}
    try:
        _, req, rest = await pa.generate_customers(card, business, 4, ["price_shopper", "closed_time", "off_card"])
    except Exception as e:
        logger.warning(f"Practice preview generation failed for {user['user_id']}: {type(e).__name__}: {e}")
        return {"customers": []}
    customers = [{"name": c["name"], "type_label": c.get("type_label") or "", "wants": c["wants"]} for c in req + rest]
    await db.practice_previews.delete_many({"owner_id": user["user_id"]})
    await db.practice_previews.insert_one({**key, "customers": customers, "created_at": now_iso()})
    return {"customers": customers}


async def _start(user: dict, kind: str, extra: bool = False) -> dict:
    business, card, doc = await _context(user)
    if not card.get("confirmed_at"):
        blocking = len(card["conflicts"]) + len(card.get("please_confirm") or [])
        if blocking:
            raise HTTPException(status_code=400, detail=f"Answer the {blocking} open question{'' if blocking == 1 else 's'} on your card first")
        def confirm(c):
            c["confirmed_at"] = now_iso()
        card, _ = await card_store.mutate_card(user["user_id"], business["business_id"], confirm, unconfirm=False)
    if any(r["status"] == "running" for r in doc["runs"]):
        raise HTTPException(status_code=409, detail="A round is already running")
    practice = [r for r in doc["runs"] if r["kind"] not in ("test", "overnight")]
    done = [r for r in practice if r["status"] == "done"]
    focus = ""
    if kind == "test" and len(done) < PRACTICE_ROUNDS:
        raise HTTPException(status_code=400, detail="Finish 3 practice rounds first")
    if kind == "focus":
        last = next((t for t in reversed(doc["runs"]) if t["kind"] == "test" and t["status"] == "done"), None)
        if not last or (last["report"]["passed"] and not extra):
            raise HTTPException(status_code=400, detail="Practice more is for after a failed driving test")
        focus = "; ".join(last["report"]["failed_checks"])
    elif kind == "practice" and len(done) >= PRACTICE_ROUNDS:
        raise HTTPException(status_code=400, detail="All 3 practice rounds are done. Take the driving test.")
    hooks = doc.get("hooks") or {}
    n = len(done) + 1 if kind != "test" else len([r for r in doc["runs"] if r["kind"] == "test"]) + 1
    run = {"run_id": new_id("run"), "kind": kind, "n": n, "status": "running", "started_at": now_iso(), "finished_at": None,
           "duration_s": None, "conversations": [], "booked": 0, "completed": 0, "focus": focus, "hooks": hooks}
    practice_failed = [i for i, r in enumerate(doc["runs"]) if r["kind"] != "test" and r["status"] in ("failed", "stopped")]
    await db.practice.update_one({"owner_id": user["user_id"]}, {"$push": {"runs": run}, "$set": {"hooks": {}}})
    if practice_failed and kind != "test":
        await db.practice.update_one({"owner_id": user["user_id"]}, {"$pull": {"runs": {"kind": {"$ne": "test"}, "status": {"$in": ["failed", "stopped"]}}}})
    doc = await db.practice.find_one({"owner_id": user["user_id"]}, {"_id": 0})
    ri = next(i for i, r in enumerate(doc["runs"]) if r["run_id"] == run["run_id"])
    task = asyncio.create_task(execute_run(user["user_id"], ri, focus))
    _tasks[run["run_id"]] = task
    task.add_done_callback(lambda _t, rid=run["run_id"]: _tasks.pop(rid, None))
    return {"run_id": run["run_id"], "kind": kind, "n": n}


@router.post("/practice/rounds", summary="Start the next practice round (\"Start round N\") with all kept lessons")
async def start_round(user=Depends(get_current_user)):
    return await _start(user, "practice")


@router.post("/practice/focus", summary="\"Practice more\": a round focused on the failed driving-test checks")
async def practice_more(user=Depends(get_current_user)):
    return await _start(user, "focus")


@router.post("/practice/test", summary="\"Take the driving test\": 10 fresh customers (available after 3 rounds)")
async def start_test(user=Depends(get_current_user)):
    return await _start(user, "test")


async def _set_lesson(user: dict, lesson_id: str, status: str) -> dict:
    import learning
    await learning.set_lesson(user["user_id"], lesson_id, "keep" if status == "kept" else "undo")
    doc = await db.practice.find_one({"owner_id": user["user_id"]}, {"_id": 0, "lessons": 1})
    return {"lessons": [lsn for lsn in doc["lessons"] if lsn["status"] != "dropped"]}


@router.post("/practice/lessons/{lesson_id}/keep", summary="Keep a lesson (used from the next round)")
async def keep_lesson(lesson_id: str, user=Depends(get_current_user)):
    return await _set_lesson(user, lesson_id, "kept")


@router.post("/practice/lessons/{lesson_id}/drop", summary="Drop a lesson (undo), including a kept one")
async def drop_lesson(lesson_id: str, user=Depends(get_current_user)):
    return await _set_lesson(user, lesson_id, "dropped")


@router.post("/practice/go-live", summary="Go Live (locked server-side until the driving test is passed on the current card)")
async def go_live(user=Depends(get_current_user)):
    business, card, doc = await _context(user)
    state = golive_state(doc, card)
    if not state["enabled"]:
        raise HTTPException(status_code=403, detail=state["message"])
    return {"message": "Go Live is coming next"}


class HooksIn(BaseModel):
    plant_wrong_fact: bool = False
    plant_bad_time: bool = False
    plant_fact_lesson: bool = False
    fail_generation: bool = False
    force_test_fail: bool = False


@router.post("/test/practice/hooks", summary="TEST HOOK (ENABLE_TEST_HOOKS + preview host): plants/failures for the NEXT run only")
async def set_hooks(body: HooksIn, request: Request, user=Depends(get_current_user)):
    if not test_hooks_allowed(request):
        raise HTTPException(status_code=404, detail="Not found")
    business = await get_business(user)
    await _doc(user["user_id"], business["business_id"])
    await db.practice.update_one({"owner_id": user["user_id"]}, {"$set": {"hooks": body.model_dump()}})
    return {"hooks": body.model_dump()}
