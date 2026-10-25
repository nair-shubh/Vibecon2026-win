import asyncio
import time
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException
from pymongo.errors import DuplicateKeyError
from core import db, get_current_user, now, now_iso, logger
from business import get_business
from storage import get_object
from crawler import crawl
from extractors import extract_file, Unreadable
from ai_card import extract_card, SECTIONS
from card_store import get_card, mutate_card, merge, new_id

router = APIRouter(prefix="/api", tags=["study"])
WEB_LITTLE = "We couldn't read much from your website. You can add facts yourself."
STALE_AFTER = timedelta(minutes=10)
FILE_TIMEOUT_S = 120
DEBOUNCE_S = 1.5
_tasks: dict = {}
_pending: dict = {}


class Stale(Exception):
    """The run's generation is no longer current: it must not write anything."""


def _stale(run: dict) -> bool:
    return datetime.fromisoformat(run["started_at"]) < now() - STALE_AFTER


async def latest_run(owner_id: str):
    return await db.study_runs.find_one({"owner_id": owner_id}, {"_id": 0}, sort=[("started_at", -1)])


async def restarting(owner_id: str):
    b = await db.businesses.find_one({"owner_id": owner_id}, {"_id": 0, "study_restarting": 1})
    return (b or {}).get("study_restarting")


async def _cancel_active(owner_id: str, reason: str):
    async for r in db.study_runs.find({"owner_id": owner_id, "active": True}, {"_id": 0, "run_id": 1}):
        await db.study_runs.update_one({"run_id": r["run_id"], "active": True}, {"$set": {
            "active": False, "status": "cancelled", "error": reason, "finished_at": now_iso()}})
        task = _tasks.get(r["run_id"])
        if task:
            task.cancel()
        await db.study_sources.delete_many({"run_id": r["run_id"]})
        logger.info(f"STUDY_CANCELLED run={r['run_id']} owner={owner_id} reason={reason}")


async def start_run(user: dict, business: dict) -> dict:
    """One active run per owner, for the current study generation. An active run of an older generation is cancelled."""
    owner_id = user["user_id"]
    gen = (await get_card(owner_id, business["business_id"])).get("study_gen", 0)
    active = await db.study_runs.find_one({"owner_id": owner_id, "active": True}, {"_id": 0})
    if active and not _stale(active) and active.get("generation", 0) == gen:
        return active
    if active:
        await _cancel_active(owner_id, "stale" if _stale(active) else "inputs changed")
    run = {"run_id": new_id("run"), "owner_id": owner_id, "business_id": business["business_id"], "active": True,
           "status": "running", "generation": gen, "website": business.get("website"), "progress": [], "summary": {},
           "model": None, "started_at": now_iso(), "finished_at": None, "duration_s": None, "error": None}
    try:
        await db.study_runs.insert_one(dict(run))
    except DuplicateKeyError:
        return await db.study_runs.find_one({"owner_id": owner_id, "active": True}, {"_id": 0})
    await db.businesses.update_one({"owner_id": owner_id}, {"$set": {"study_restarting": None}})
    task = asyncio.create_task(run_study(run["run_id"], gen, user, business))
    _tasks[run["run_id"]] = task
    task.add_done_callback(lambda _t, rid=run["run_id"]: _tasks.pop(rid, None))
    return run


def _purge(card: dict, website_changed: bool, attached: set):
    """Old-site website facts/conflicts go when the website changes; FILE facts only stay for attached files. CALL/YOU untouched."""
    def gone(f):
        st = f.get("source_type")
        return (website_changed and st == "website") or (st == "file" and f.get("source_ref") not in attached)
    card["facts"] = [f for f in card["facts"] if not gone(f)]
    card["conflicts"] = [c for c in card["conflicts"] if not any(gone(o) for o in c["options"])]
    if website_changed:
        card["missing"] = []


async def inputs_changed(user: dict, website_changed: bool = False, reason: str = "inputs changed") -> int:
    """Website / business name / files changed: bump the study generation (CAS point for every study write), cancel the
    in-flight run, drop stale sourced facts, then (debounced) start a fresh run for the new inputs."""
    owner_id = user["user_id"]
    business = await get_business(user)
    files = await db.business_files.find({"owner_id": owner_id, "is_deleted": False}, {"_id": 0, "file_id": 1, "original_filename": 1}).to_list(50)

    def fn(card):
        card["study_gen"] = card.get("study_gen", 0) + 1
        _purge(card, website_changed, {f["original_filename"] for f in files})
    card, _ = await mutate_card(owner_id, business["business_id"], fn, unconfirm=website_changed)
    gen = card["study_gen"]
    await _cancel_active(owner_id, reason)
    stale_src = {"owner_id": owner_id, "$or": [{"source_type": "file", "file_id": {"$nin": [f["file_id"] for f in files]}}]}
    if website_changed:
        stale_src["$or"].append({"source_type": "website"})
    await db.study_sources.delete_many(stale_src)
    logger.info(f"STUDY_GEN owner={owner_id} gen={gen} reason={reason} website_changed={website_changed} card_version={card['version']}")
    if business.get("onboarding_completed_at"):
        await db.businesses.update_one({"owner_id": owner_id}, {"$set": {"study_gen": gen, "study_restarting": {
            "website": business.get("website"), "generation": gen, "at": now_iso()}}})
        old = _pending.pop(owner_id, None)
        if old:
            old.cancel()
        _pending[owner_id] = asyncio.create_task(_debounced_start(user, gen))
    else:
        await db.businesses.update_one({"owner_id": owner_id}, {"$set": {"study_gen": gen}})
    return gen


async def _debounced_start(user: dict, gen: int):
    await asyncio.sleep(DEBOUNCE_S)
    owner_id = user["user_id"]
    _pending.pop(owner_id, None)
    business = await get_business(user)
    if (await get_card(owner_id, business["business_id"])).get("study_gen", 0) == gen:
        await start_run(user, business)


async def _check(run_id: str, owner_id: str, business_id: str, gen: int):
    run = await db.study_runs.find_one({"run_id": run_id}, {"_id": 0, "status": 1})
    card = await get_card(owner_id, business_id)
    if not run or run["status"] != "running" or card.get("study_gen", 0) != gen:
        raise Stale(run_id)


async def _read_sources(run_id: str, gen: int, owner_id: str, business: dict, line) -> tuple:
    summary = {"website": None, "files": [], "contacts": 0}
    pages, file_texts = [], {}

    async def website():
        url = business.get("website")
        if not url:
            summary["website"] = {"status": "none", "pages": []}
            await line("website", WEB_LITTLE, "warn")
            return
        await line("website", "Reading your website…", "running")
        res = await crawl(url, lambda n: line("website", f"Reading your website ({n} pages)…", "running"))
        pages.extend(res["pages"])
        summary["website"] = {"status": res["status"], "pages": [p["url"] for p in res["pages"]]}
        if res["status"] == "ok":
            await line("website", f"Read your website ({len(pages)} pages)", "done")
        else:
            await line("website", WEB_LITTLE, "warn")

    async def one_file(f: dict):
        name = f["original_filename"]
        await line(f["file_id"], f"Reading {name}…", "running")
        try:
            data = await get_object(f["storage_path"])
            text, method = await asyncio.wait_for(extract_file(f, data), FILE_TIMEOUT_S)
            file_texts[f["file_id"]] = (text, method)
            summary["files"].append({"file_id": f["file_id"], "name": name, "status": "ok", "method": method})
            await line(f["file_id"], f"Read {name}", "done")
        except Exception as e:
            reason = str(e) if isinstance(e, Unreadable) else type(e).__name__
            summary["files"].append({"file_id": f["file_id"], "name": name, "status": "failed", "reason": reason})
            await line(f["file_id"], f"We couldn't read {name}", "error")

    async def contacts():
        n = await db.contacts.count_documents({"owner_id": owner_id})
        summary["contacts"] = n
        if n:
            await line("contacts", f"Reading {n} past customers…", "running")
            await line("contacts", f"Read {n} past customers", "done")

    files = await db.business_files.find({"owner_id": owner_id, "is_deleted": False}, {"_id": 0}).sort("created_at", 1).to_list(20)
    await asyncio.gather(website(), *[one_file(f) for f in files], contacts())
    sources = [{"source_type": "website", "source_ref": p["url"], "title": p["title"], "text": p["text"], "method": "html"}
               for p in pages if p["text"].strip()]
    sources += [{"source_type": "file", "source_ref": f["original_filename"], "file_id": f["file_id"],
                 "text": file_texts[f["file_id"]][0], "method": file_texts[f["file_id"]][1]}
                for f in files if f["file_id"] in file_texts]
    for i, s in enumerate(sources):
        s["sid"] = f"S{i + 1}"
    bid = business["business_id"]
    await _check(run_id, owner_id, bid, gen)
    if sources:
        await db.study_sources.insert_many([{**s, "source_id": new_id("src"), "run_id": run_id, "owner_id": owner_id,
                                             "created_at": now_iso()} for s in sources])
        try:
            await _check(run_id, owner_id, bid, gen)
        except Stale:
            await db.study_sources.delete_many({"run_id": run_id})
            raise
    return sources, summary


def _merge_if_current(gen: int, ai: dict, run_id: str):
    def fn(card):
        if card.get("study_gen", 0) != gen:
            raise Stale(run_id)
        return merge(card, ai, run_id)
    return fn


async def run_study(run_id: str, gen: int, user: dict, business: dict):
    owner_id, t0, progress = user["user_id"], time.monotonic(), []
    live = {"run_id": run_id, "status": "running", "generation": gen}

    async def line(key: str, text: str, state: str):
        item = next((p for p in progress if p["key"] == key), None)
        if item:
            item.update(text=text, state=state)
        else:
            progress.append({"key": key, "text": text, "state": state})
        await db.study_runs.update_one(live, {"$set": {"progress": progress}})

    fields = {}
    try:
        sources, summary = await _read_sources(run_id, gen, owner_id, business, line)
        await line("card", "Building your business card…", "running")
        ai = await extract_card(sources, business.get("business_name", ""))
        _, counts = await mutate_card(owner_id, business["business_id"], _merge_if_current(gen, ai, run_id))
        import business_kind
        await _check(run_id, owner_id, business["business_id"], gen)
        await business_kind.ensure(owner_id, business)
        await line("card", "Your business card is ready", "done")
        fields = {"status": "done", "model": ai["model"], "summary": {**summary, **counts, "dropped_ungrounded": ai["dropped"],
                                                                        "sources": len(sources)}}
    except Stale:
        logger.info(f"STUDY_STALE run={run_id} gen={gen}: no writes")
        fields = {"status": "cancelled", "error": "inputs changed"}
    except Exception as e:
        logger.exception(f"Study run {run_id} failed")
        await line("card", "Something went wrong while studying. Please try again.", "error")
        fields = {"status": "failed", "error": f"{type(e).__name__}: {str(e)[:300]}"}
    finally:
        fields.update(active=False, finished_at=now_iso(), duration_s=round(time.monotonic() - t0, 1))
        await db.study_runs.update_one(live, {"$set": fields})
        logger.info(f"Study run {run_id} {fields.get('status')} in {fields['duration_s']}s")


async def fail_interrupted_runs():
    await db.study_runs.update_many({"active": True}, {"$set": {"active": False, "status": "failed", "error": "interrupted",
                                                                 "finished_at": now_iso()}})


@router.post("/study/start", summary="Start studying the website + files (returns the active run if one is running)")
async def study_start(user=Depends(get_current_user)):
    business = await get_business(user)
    if not business.get("onboarding_completed_at"):
        raise HTTPException(status_code=400, detail="Please finish setup first")
    return await start_run(user, business)


@router.get("/study/current", summary="The owner's latest study run with live progress")
async def study_current(user=Depends(get_current_user)):
    return {"run": await latest_run(user["user_id"]), "restarting": await restarting(user["user_id"])}


@router.get("/study/runs/{run_id}/sources", summary="Extracted source text stored for a run (owner only)")
async def study_sources(run_id: str, user=Depends(get_current_user)):
    run = await db.study_runs.find_one({"run_id": run_id, "owner_id": user["user_id"]}, {"_id": 0})
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    return await db.study_sources.find({"run_id": run_id, "owner_id": user["user_id"]}, {"_id": 0, "owner_id": 0}).to_list(50)


@router.get("/card", summary="The owner's draft business card")
async def card(user=Depends(get_current_user)):
    business = await get_business(user)
    return {"card": await get_card(user["user_id"], business["business_id"]),
            "sections": [{"id": s, "label": label} for s, label in SECTIONS],
            "run": await latest_run(user["user_id"]), "restarting": await restarting(user["user_id"]),
            "business": {k: business.get(k) for k in ("business_name", "assistant_name", "website", "onboarding_completed_at")}}
