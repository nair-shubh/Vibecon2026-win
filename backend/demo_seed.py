"""Seeds the demo owner by running the REAL flow on a sample public business website: study → card → confirm →
practice rounds → driving test (more practice until it passes). Idempotent; resumes after restarts. Never fakes a pass."""
import os
import asyncio
from core import db, now_iso, logger
from business import get_business, update_business
from card_store import get_card, mutate_card
from validation import normalize_phone, format_phone
import demo_auth
import study
import practice_routes as pr
import learning

SAMPLE_WEBSITE = "https://doggroomingbylou.com"
SAMPLE_NAME = "Grooming By Lou"
MAX_TESTS = 8
_task = None


async def _status(step: str, **kw):
    await db.demo_seed.update_one({"key": "demo"}, {"$set": {"key": "demo", "step": step, "updated_at": now_iso(), **kw}}, upsert=True)
    logger.info(f"Demo seed: {step}")


async def _wait_study(owner_id: str) -> dict | None:
    for _ in range(240):
        r = await db.study_runs.find_one({"owner_id": owner_id}, {"_id": 0}, sort=[("started_at", -1)])
        if r and not r.get("active"):
            return r
        await asyncio.sleep(5)
    return None


async def _wait_run(owner_id: str, run_id: str) -> dict:
    for _ in range(240):
        doc = await db.practice.find_one({"owner_id": owner_id}, {"_id": 0, "runs": 1})
        r = next(x for x in doc["runs"] if x["run_id"] == run_id)
        if r["status"] != "running":
            return r
        await asyncio.sleep(5)
    return r


async def _keep_lessons(owner_id: str):
    doc = await db.practice.find_one({"owner_id": owner_id}, {"_id": 0, "lessons": 1})
    for lsn in doc.get("lessons") or []:
        if lsn["status"] == "proposed":
            await learning.set_lesson(owner_id, lsn["lesson_id"], "keep")


async def _round(user: dict, kind: str) -> dict:
    started = await pr._start(user, kind)
    r = await _wait_run(user["user_id"], started["run_id"])
    await _keep_lessons(user["user_id"])
    return r


async def seed():
    user = await demo_auth.ensure_demo_user()
    if not user:
        return
    uid = user["user_id"]
    business = await get_business(user)
    if not business.get("onboarding_completed_at"):
        phone = normalize_phone(os.environ["RETELL_PHONE_NUMBER"])
        business = await update_business(uid, {
            "owner_name": "Demo owner", "business_name": SAMPLE_NAME, "website": SAMPLE_WEBSITE, "cell_phone": format_phone(phone),
            "cell_phone_e164": phone, "details_confirmed": True, "customers_skipped": True, "onboarding_step": 5, "furthest_step": 5,
            "plan": {"plan_id": "demo", "label": "Demo account (no charge)", "status": "active", "stripe_session_id": None,
                     "paid_at": None, "activated_at": now_iso()},
            "welcome_email": {"status": "skipped", "email_id": None, "error": None, "at": None}, "onboarding_completed_at": now_iso()})
    card = await get_card(uid, business["business_id"])
    if not card.get("facts"):
        await _status("Studying the sample website")
        await study.start_run(user, business)
        run = await _wait_study(uid)
        if not run or run["status"] != "done":
            return await _status("Study failed", error=(run or {}).get("error"))
        card = await get_card(uid, business["business_id"])
    if not card.get("confirmed_at"):
        def fn(c):  # the owner picks the website's answer for any conflict, then "Looks right"
            for cf in list(c["conflicts"]):
                opt = cf["options"][0]
                from card_store import new_fact
                c["facts"].append(new_fact(cf["section"], cf["label"], opt["value"]))
                c["conflicts"].remove(cf)
            c["please_confirm"] = []
            c["confirmed_at"] = now_iso()
        await mutate_card(uid, business["business_id"], fn, unconfirm=False)
    doc = await pr._doc(uid, business["business_id"])
    if pr.golive_state(doc, await get_card(uid, business["business_id"]))["enabled"]:
        return await _status("Ready: driving test passed")
    done = [r for r in doc["runs"] if r["kind"] != "test" and r["status"] == "done"]
    for _ in range(pr.PRACTICE_ROUNDS - len(done)):
        await _status(f"Practice round {len(done) + 1}")
        await _round(user, "practice")
        done.append(1)
    for i in range(MAX_TESTS):
        doc = await db.practice.find_one({"owner_id": uid}, {"_id": 0})
        last = next((t for t in reversed(doc["runs"]) if t["kind"] == "test" and t["status"] == "done"), None)
        if last and not last["report"]["passed"]:
            await _status("Practice more (after a failed driving test)")
            await _round(user, "focus")
        await _status(f"Driving test attempt {i + 1}")
        t = await _round(user, "test")
        if (t.get("report") or {}).get("passed"):
            return await _status("Ready: driving test passed", report={k: t["report"].get(k) for k in ("booked", "total", "passed")})
    await _status("Driving test not passed yet; will keep practicing on next start")


def start_background():
    global _task

    async def run():
        try:
            await seed()
        except Exception as e:
            logger.exception("Demo seed failed")
            await _status("Seed error", error=f"{type(e).__name__}: {str(e)[:200]}")
    if demo_auth.demo_email() and os.environ.get("DEMO_OWNER_PASSWORD"):
        _task = asyncio.create_task(run())
