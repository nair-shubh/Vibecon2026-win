"""Seeds the judge demo owner by running the REAL flow on the app-hosted sample site (demo_site.py): study → card →
confirm → practice rounds → driving test, practicing more until a real pass. Idempotent, resumes after restarts,
every step has a timeout and is retried once if it stalls. Never fakes a pass."""
import os
import asyncio
from core import db, now_iso, logger
from business import get_business, update_business
from card_store import get_card, mutate_card, new_fact
from validation import normalize_phone, format_phone
import demo_auth
import demo_site
import study
import practice_routes as pr
import learning

BUSINESS_NAME = "Mike's Plumbing"
MAX_TESTS = 6
STUDY_TIMEOUT_S, RUN_TIMEOUT_S = 8 * 60, 6 * 60
_task = None


def site_url() -> str | None:
    base = (os.environ.get("PUBLIC_BASE_URL") or "").strip().rstrip("/")
    return f"{base}/api/demo-site/{demo_site.SLUG}/" if base.startswith("https://") else None


async def _status(step: str, **kw):
    await db.demo_seed.update_one({"key": "demo"}, {"$set": {"key": "demo", "step": step, "updated_at": now_iso(), **kw}}, upsert=True)
    logger.info(f"Demo seed: {step}")


async def _wait_study(owner_id: str, started_after: str) -> dict | None:
    for _ in range(STUDY_TIMEOUT_S // 5):
        r = await db.study_runs.find_one({"owner_id": owner_id, "started_at": {"$gte": started_after}}, {"_id": 0}, sort=[("started_at", -1)])
        if r and not r.get("active"):
            return r
        await asyncio.sleep(5)
    return None


async def _study(user: dict, business: dict) -> bool:
    for attempt in (1, 2):
        await _status(f"Studying the sample website (attempt {attempt})")
        t0 = now_iso()
        await study.start_run(user, business)
        run = await _wait_study(user["user_id"], t0)
        if run and run["status"] == "done":
            return True
        await db.study_runs.update_many({"owner_id": user["user_id"], "active": True}, {"$set": {"active": False, "status": "failed",
                                                                                                  "error": "Timed out"}})
    return False


async def _round(user: dict, kind: str) -> dict | None:
    """One practice/test run with a timeout; a stalled run is cancelled and retried once."""
    for _ in (1, 2):
        started = await pr._start(user, kind)
        rid = started["run_id"]
        for _ in range(RUN_TIMEOUT_S // 5):
            doc = await db.practice.find_one({"owner_id": user["user_id"]}, {"_id": 0, "runs": 1})
            r = next((x for x in doc["runs"] if x["run_id"] == rid), None)
            if r and r["status"] != "running":
                break
            await asyncio.sleep(5)
        if r and r["status"] == "done":
            for lsn in (await db.practice.find_one({"owner_id": user["user_id"]}, {"_id": 0, "lessons": 1})).get("lessons") or []:
                if lsn["status"] == "proposed":  # the owner taps keep (lessons already passed the safety filter)
                    await learning.set_lesson(user["user_id"], lsn["lesson_id"], "keep")
            return r
        t = pr._tasks.pop(rid, None)
        if t:
            t.cancel()
        await db.practice.update_one({"owner_id": user["user_id"], "runs.run_id": rid}, {"$set": {"runs.$.status": "failed", "runs.$.error": "Timed out"}})
        await _status(f"{kind} run stalled; retrying once")
    return None


async def seed():
    user = await demo_auth.ensure_demo_user()
    url = site_url()
    if not user:
        return
    if not url:
        return await _status("Waiting: PUBLIC_BASE_URL isn't set")
    uid = user["user_id"]
    business = await get_business(user)
    if not business.get("onboarding_completed_at"):
        phone = normalize_phone(os.environ["RETELL_PHONE_NUMBER"])
        business = await update_business(uid, {
            "owner_name": "Demo owner", "business_name": BUSINESS_NAME, "is_demo": True, "website": url, "cell_phone": format_phone(phone),
            "cell_phone_e164": phone, "details_confirmed": True, "customers_skipped": True, "onboarding_step": 5, "furthest_step": 5,
            "plan": {"plan_id": "demo", "label": "Demo account (no charge)", "status": "active", "stripe_session_id": None,
                     "paid_at": None, "activated_at": now_iso()},
            "welcome_email": {"status": "skipped", "email_id": None, "error": None, "at": None}, "onboarding_completed_at": now_iso()})
    card = await get_card(uid, business["business_id"])
    if not card.get("facts"):
        if not await _study(user, business):
            return await _status("Study failed twice; will retry on next start")
        card = await get_card(uid, business["business_id"])
    if not card.get("confirmed_at"):
        def fn(c):  # the owner keeps the website's answer for any conflict, then taps "Looks right"
            for cf in list(c["conflicts"]):
                c["facts"].append(new_fact(cf["section"], cf["label"], cf["options"][0]["value"]))
                c["conflicts"].remove(cf)
            c["please_confirm"] = []
            c["confirmed_at"] = now_iso()
        await mutate_card(uid, business["business_id"], fn, unconfirm=False)
    doc = await pr._doc(uid, business["business_id"])
    if pr.golive_state(doc, await get_card(uid, business["business_id"]))["enabled"]:
        return await _status("Ready: driving test passed")
    done = len([r for r in doc["runs"] if r["kind"] not in ("test", "overnight") and r["status"] == "done"])
    while done < pr.PRACTICE_ROUNDS:
        await _status(f"Practice round {done + 1}")
        if not await _round(user, "practice"):
            return await _status("Practice round stalled twice; will retry on next start")
        done += 1
    for i in range(MAX_TESTS):
        doc = await db.practice.find_one({"owner_id": uid}, {"_id": 0})
        last = next((t for t in reversed(doc["runs"]) if t["kind"] == "test" and t["status"] == "done"), None)
        if last and not last["report"]["passed"]:
            await _status("Practicing more after a failed driving test")
            await _round(user, "focus")
        await _status(f"Driving test attempt {i + 1}")
        t = await _round(user, "test")
        if t and t["report"].get("passed"):
            return await _status("Ready: driving test passed", attempts=i + 1, report={k: t["report"].get(k) for k in ("booked", "total")})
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
