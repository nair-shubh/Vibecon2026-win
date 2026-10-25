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
_tasks = set()


def _stale(run: dict) -> bool:
    return datetime.fromisoformat(run["started_at"]) < now() - STALE_AFTER


async def latest_run(owner_id: str):
    return await db.study_runs.find_one({"owner_id": owner_id}, {"_id": 0}, sort=[("started_at", -1)])


async def start_run(user: dict, business: dict) -> dict:
    """One active run per owner: returns the active run if there is one, otherwise starts a new one."""
    owner_id = user["user_id"]
    active = await db.study_runs.find_one({"owner_id": owner_id, "active": True}, {"_id": 0})
    if active and not _stale(active):
        return active
    if active:
        await db.study_runs.update_one({"run_id": active["run_id"]}, {"$set": {"active": False, "status": "failed", "error": "stale"}})
    run = {"run_id": new_id("run"), "owner_id": owner_id, "business_id": business["business_id"], "active": True,
           "status": "running", "progress": [], "summary": {}, "model": None, "started_at": now_iso(),
           "finished_at": None, "duration_s": None, "error": None}
    try:
        await db.study_runs.insert_one(dict(run))
    except DuplicateKeyError:
        return await db.study_runs.find_one({"owner_id": owner_id, "active": True}, {"_id": 0})
    task = asyncio.create_task(run_study(run["run_id"], user, business))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)
    return run


async def _read_sources(run_id: str, owner_id: str, business: dict, line) -> tuple:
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
    if sources:
        await db.study_sources.insert_many([{**s, "source_id": new_id("src"), "run_id": run_id, "owner_id": owner_id,
                                             "created_at": now_iso()} for s in sources])
    return sources, summary


async def run_study(run_id: str, user: dict, business: dict):
    owner_id, t0, progress = user["user_id"], time.monotonic(), []

    async def line(key: str, text: str, state: str):
        item = next((p for p in progress if p["key"] == key), None)
        if item:
            item.update(text=text, state=state)
        else:
            progress.append({"key": key, "text": text, "state": state})
        await db.study_runs.update_one({"run_id": run_id}, {"$set": {"progress": progress}})

    fields = {}
    try:
        sources, summary = await _read_sources(run_id, owner_id, business, line)
        await line("card", "Building your business card…", "running")
        ai = await extract_card(sources, business.get("business_name", ""))
        _, counts = await mutate_card(owner_id, business["business_id"], lambda c: merge(c, ai, run_id))
        import business_kind
        await business_kind.ensure(owner_id, business)
        await line("card", "Your business card is ready", "done")
        fields = {"status": "done", "model": ai["model"], "summary": {**summary, **counts, "dropped_ungrounded": ai["dropped"],
                                                                        "sources": len(sources)}}
    except Exception as e:
        logger.exception(f"Study run {run_id} failed")
        await line("card", "Something went wrong while studying. Please try again.", "error")
        fields = {"status": "failed", "error": f"{type(e).__name__}: {str(e)[:300]}"}
    finally:
        fields.update(active=False, finished_at=now_iso(), duration_s=round(time.monotonic() - t0, 1))
        await db.study_runs.update_one({"run_id": run_id}, {"$set": fields})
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
    return {"run": await latest_run(user["user_id"])}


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
            "run": await latest_run(user["user_id"]),
            "business": {k: business.get(k) for k in ("business_name", "assistant_name", "website", "onboarding_completed_at")}}
