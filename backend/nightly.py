"""Nightly practice on the hardest real calls: pick the worst-graded real calls, build look-alike pretend customers with
no identifying details (scrubbed in code + prompt, then verified), run them with the current playbook, propose lessons."""
import re
import json
import asyncio
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Request
from core import db, get_current_user, now, now_iso, logger, test_hooks_allowed
from business import get_business
from card_store import get_card, new_id
from ai_card import parse_json
from llm import ask, STRONG
import practice_routes as pr
import practice_ai as pa
import golive_rules as gr
import learning

router = APIRouter(prefix="/api", tags=["nightly practice"])
HARD_MAX, MIN_GRADED, NIGHT_HOUR, CHECK_S = 5, 3, 2, 600
NOT_ENOUGH = "Not enough real calls yet"
SYSTEM = """You turn REAL sales calls into pretend practice customers for the same business.
For each real call, make ONE pretend customer with the same kind of objection, the same situation and the same point where
the call was lost, so the assistant can practise exactly that.
NEVER include any real name, phone number, email, street address or other identifying detail. Use a NEW made-up first name
+ last initial. Words in [brackets] were removed for privacy: don't try to guess them.
Each customer: "name", "type" ("hard_call"), "type_label" (2-5 plain words), "wants" (one sentence), "behaviour" (one sentence),
"modeled_on" (the call id, e.g. "c1").
Output ONLY JSON: {"customers":[...]}"""


def passed(c: dict) -> int:
    return sum(1 for s in c["grade"]["steps"].values() if s["pass"])


def pick(calls: list) -> list:
    """Fewest steps passed first, then not-booked first, then newest."""
    return sorted(calls, key=lambda c: (passed(c), c.get("outcome") == "booked", -datetime.fromisoformat(c["ended_at"]).timestamp()))[:HARD_MAX]


def pii_terms(person: dict) -> list:
    terms = {t for t in re.split(r"[\s,.'-]+", person.get("name") or "") if len(t) >= 3}
    if person.get("name"):
        terms.add(person["name"])
    digits = re.sub(r"\D", "", person.get("phone_e164") or "")
    terms |= {x for x in (digits, digits[-10:], digits[-7:]) if len(x) >= 7}
    if person.get("email"):
        terms |= {person["email"], person["email"].split("@")[0]}
    return sorted((t for t in terms if t), key=len, reverse=True)


def scrub(text: str, terms: list) -> str:
    t = re.sub(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", "[email]", text or "")
    t = re.sub(r"(?:\+?\d[\s().-]?){7,}", "[number]", t)
    for term in terms:
        t = re.sub(re.escape(term), "[name]" if not term.isdigit() else "[number]", t, flags=re.I)
    return t


def leaks(obj, terms: list) -> list:
    blob = json.dumps(obj).lower()
    digits = re.sub(r"\D", "", blob)
    return [t for t in terms if (t.lower() in blob) or (t.isdigit() and len(t) >= 7 and t in digits)]


async def _people(calls: list) -> dict:
    ids = list({c["person_id"] for c in calls})
    return {p["person_id"]: p for p in await db.golive_people.find({"person_id": {"$in": ids}}, {"_id": 0}).to_list(len(ids) + 1)}


async def build_customers(business: dict, card: dict, picks: list, people: dict) -> list:
    blocks, all_terms = [], []
    for i, c in enumerate(picks):
        terms = pii_terms(people.get(c["person_id"]) or {})
        all_terms += terms
        steps = "; ".join(f"{k}: {'pass' if s['pass'] else 'fail'} ({s['reason']})" for k, s in c["grade"]["steps"].items())
        convo = "\n".join(f"{'Assistant' if t.get('role') == 'agent' else 'Customer'}: {t.get('content', '')}" for t in c.get("transcript_object") or [])
        blocks.append(scrub(f"[c{i + 1}] outcome={c['outcome']} lost_at={c['grade'].get('lost_at') or '-'}\nSteps: {steps}\n"
                            f"Note: {(people.get(c['person_id']) or {}).get('note') or '-'}\nTranscript:\n{convo}", terms))
    text = f"Business: {business['business_name']}\nCard:\n{pa.card_facts_text(card)}\n\nReal calls:\n\n" + "\n\n".join(blocks)
    for _ in range(2):
        custs = [c for c in (parse_json(await ask(SYSTEM, text, STRONG, 2500, 60)).get("customers") or []) if c.get("name") and c.get("wants")]
        custs = [{**c, "type": "hard_call"} for c in custs][:len(picks)]
        if len(custs) == len(picks) and not leaks(custs, all_terms):
            return custs
    raise ValueError("Couldn't make look-alike customers without identifying details")


async def _graded(owner_id: str) -> list:
    return await db.golive_calls.find({"owner_id": owner_id, "graded_at": {"$exists": True}, "grade.steps": {"$exists": True}},
                                      {"_id": 0}).to_list(5000)


async def run_overnight(owner_id: str, trigger: str) -> dict | None:
    calls = await _graded(owner_id)
    if len(calls) < MIN_GRADED:
        return None
    lock = await db.nightly_locks.find_one_and_update({"owner_id": owner_id, "running": {"$ne": True}},
                                                      {"$set": {"running": True, "at": now_iso()}}, upsert=False)
    if not lock:
        try:
            await db.nightly_locks.insert_one({"owner_id": owner_id, "running": True, "at": now_iso()})
        except Exception:
            return None  # already running for this business
    try:
        business = await db.businesses.find_one({"owner_id": owner_id}, {"_id": 0})
        card = await get_card(owner_id, business["business_id"])
        picks = pick(calls)
        people = await _people(picks)
        custs = await build_customers(business, card, picks, people)
        doc = await db.practice.find_one({"owner_id": owner_id}, {"_id": 0})
        n = len([r for r in doc["runs"] if r["kind"] == "overnight"]) + 1
        run = {"run_id": new_id("run"), "kind": "overnight", "n": n, "status": "running", "started_at": now_iso(), "finished_at": None,
               "duration_s": None, "conversations": [], "booked": 0, "completed": 0, "focus": "", "hooks": {}, "trigger": trigger,
               "preset_customers": custs, "source_calls": [c["call_id"] for c in picks],
               "real_booked": sum(c["outcome"] == "booked" for c in picks), "real_n": len(picks)}
        await db.practice.update_one({"owner_id": owner_id}, {"$push": {"runs": run}})
        doc = await db.practice.find_one({"owner_id": owner_id}, {"_id": 0})
        ri = next(i for i, r in enumerate(doc["runs"]) if r["run_id"] == run["run_id"])
        task = asyncio.create_task(pr.execute_run(owner_id, ri, ""))
        pr._tasks[run["run_id"]] = task  # so Practice's stale-run check sees it's alive
        try:
            await task
        finally:
            pr._tasks.pop(run["run_id"], None)
        doc = await db.practice.find_one({"owner_id": owner_id}, {"_id": 0})
        r = next(x for x in doc["runs"] if x["run_id"] == run["run_id"])
        terms = [t for c in picks for t in pii_terms(people.get(c["person_id"]) or {})]
        bad = leaks([[m["text"] for m in cv["messages"]] for cv in r["conversations"]], terms)
        if bad:  # never keep identifying details from real calls in practice chats
            for cv in r["conversations"]:
                for m in cv["messages"]:
                    m["text"] = scrub(m["text"], terms)
            await db.practice.update_one({"owner_id": owner_id, "runs.run_id": run["run_id"]}, {"$set": {"runs.$.conversations": r["conversations"]}})
        tz = gr.tz_for(business.get("cell_phone_e164"))
        await db.practice.update_one({"owner_id": owner_id}, {"$set": {"overnight_last": {
            "run_id": run["run_id"], "at": now_iso(), "night": now().astimezone(tz).date().isoformat(), "status": r["status"], "trigger": trigger}}})
        return r
    except Exception:
        logger.exception(f"Overnight practice failed for {owner_id}")
        return None
    finally:
        await db.nightly_locks.update_one({"owner_id": owner_id}, {"$set": {"running": False}})


def _rate(b, n):
    return round(100 * b / n) if n else None


@router.get("/nightly", summary="Overnight practice on the hardest real calls: last run and X% → Y%")
async def status(user=Depends(get_current_user)):
    graded = await db.golive_calls.count_documents({"owner_id": user["user_id"], "graded_at": {"$exists": True}})
    doc = await db.practice.find_one({"owner_id": user["user_id"]}, {"_id": 0}) or {"runs": []}
    lock = await db.nightly_locks.find_one({"owner_id": user["user_id"]}, {"_id": 0}) or {}
    last = next((r for r in reversed(doc["runs"]) if r["kind"] == "overnight" and r["status"] in ("done", "failed")), None)
    out = {"can": graded >= MIN_GRADED, "why": None if graded >= MIN_GRADED else NOT_ENOUGH, "running": bool(lock.get("running")), "last": None}
    if last:
        out["last"] = {"run_id": last["run_id"], "at": last.get("finished_at") or last["started_at"], "status": last["status"], "n": last["real_n"],
                       "real_rate": _rate(last["real_booked"], last["real_n"]), "practice_rate": _rate(last["booked"], last["completed"]),
                       "conversations": [{"customer": {k: cv["customer"].get(k) for k in ("name", "type_label")}, "status": cv["status"],
                                          "messages": cv["messages"], "grade": cv.get("grade")} for cv in last["conversations"]]}
    return out


@router.post("/nightly/run", summary="\"Practice on my hardest calls\" now (one run per business at a time)")
async def run_now(user=Depends(get_current_user)):
    await get_business(user)
    if await db.golive_calls.count_documents({"owner_id": user["user_id"], "graded_at": {"$exists": True}}) < MIN_GRADED:
        raise HTTPException(status_code=400, detail=NOT_ENOUGH)
    if (await db.nightly_locks.find_one({"owner_id": user["user_id"]}, {"_id": 0}) or {}).get("running"):
        raise HTTPException(status_code=409, detail="Already practicing on your hardest calls.")
    asyncio.create_task(run_overnight(user["user_id"], "button"))
    return {"started": True}


@router.post("/test/nightly/tick", summary="TEST HOOK: run the nightly scheduler for the calling owner only, as if it were `at`")
async def test_tick(request: Request, at: str, user=Depends(get_current_user)):
    if not test_hooks_allowed(request):
        raise HTTPException(status_code=404, detail="Not found")
    due = user["user_id"] in await due_owners(datetime.fromisoformat(at))
    r = await run_overnight(user["user_id"], "nightly") if due else None
    return {"due": due, "status": (r or {}).get("status")}


async def due_owners(at=None) -> list:
    """Businesses whose local time is past ~2am and that haven't had tonight's run (also catches up a missed night)."""
    at = at or now()
    out = []
    for owner_id in await db.golive_calls.distinct("owner_id", {"graded_at": {"$exists": True}}):
        business = await db.businesses.find_one({"owner_id": owner_id}, {"_id": 0, "cell_phone_e164": 1})
        if not business:
            continue
        local = at.astimezone(gr.tz_for(business.get("cell_phone_e164")))
        doc = await db.practice.find_one({"owner_id": owner_id}, {"_id": 0, "overnight_last": 1}) or {}
        if local.hour >= NIGHT_HOUR and (doc.get("overnight_last") or {}).get("night") != local.date().isoformat():
            out.append(owner_id)
    return out


async def nightly_tick(at=None):
    for owner_id in await due_owners(at):
        await run_overnight(owner_id, "nightly")


async def nightly_worker():
    await db.nightly_locks.update_many({}, {"$set": {"running": False}})  # a restart never leaves a business locked
    await db.nightly_locks.create_index("owner_id", unique=True)
    while True:
        try:
            await nightly_tick()
        except Exception:
            logger.exception("Nightly practice tick failed")
        await asyncio.sleep(CHECK_S)


def _unused():
    return learning
