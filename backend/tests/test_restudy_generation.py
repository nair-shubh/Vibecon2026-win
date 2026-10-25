"""Wrong website -> study starts -> owner changes it mid-study. Only the new generation may write. No calls, no network:
crawl/extract are faked with slow, site-aware stand-ins."""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
from core import db, now_iso  # noqa: E402
import study  # noqa: E402
import business_kind  # noqa: E402
import practice_routes as pr  # noqa: E402
from card_store import new_fact, get_card  # noqa: E402
from call_questions import build_questions  # noqa: E402
from models import DetailsIn  # noqa: E402
from onboarding_routes import save_details  # noqa: E402

A, B = "https://site-a.test", "https://site-b.test"
LOOP = asyncio.new_event_loop()  # motor binds to one loop: every test runs on it
COLS = ("businesses", "business_cards", "business_files", "study_runs", "study_sources", "practice", "practice_previews")


async def fake_crawl(url, cb):
    await asyncio.sleep(0.6 if "site-a" in url else 0.05)
    return {"status": "ok", "pages": [{"url": f"{url}/prices", "title": "Prices", "text": f"Drain cleaning at {url}"}]}


async def fake_extract(sources, name):
    web = [s for s in sources if s["source_type"] == "website"]
    old = any("site-a" in s["source_ref"] for s in web)
    await asyncio.sleep(1.2 if old else 0.05)
    tag = "A" if old else "B"
    facts = [{"section": "prices", "label": f"Drain cleaning {tag}", "value": f"${'111' if old else '222'}", "source_type": "website",
              "source_ref": s["source_ref"], "evidence_quote": s["text"][:40]} for s in web]
    return {"facts": facts, "conflicts": [], "missing": [{"section": "hours", "label": "Hours", "text": f"No hours on site {tag}"}],
            "model": "fake", "dropped": 0}


async def fake_customers(card, business, n, req, *a, **k):
    vals = [f["value"] for f in card["facts"] if f["section"] == "prices"]
    return "plumber", [{"name": "Dana", "type": "price_shopper", "type_label": "Price shopper", "wants": f"Asks about {', '.join(vals)}"}], []


async def _noop(*a, **k):
    return None


def _patch(monkeypatch):
    monkeypatch.setattr(study, "crawl", fake_crawl)
    monkeypatch.setattr(study, "extract_card", fake_extract)
    monkeypatch.setattr(business_kind, "ensure", _noop)
    monkeypatch.setattr(pr.pa, "generate_customers", fake_customers)


async def _owner(tag: str) -> dict:
    uid = f"test-restudy-unit-{tag}"
    for c in COLS:
        await db[c].delete_many({"owner_id": uid})
    user = {"user_id": uid, "email": f"{uid}@example.com"}
    biz = {"business_id": f"biz_{tag}", "owner_id": uid, "owner_email": user["email"], "owner_name": "Dana", "business_name": "Test Biz",
           "cell_phone": "(408) 555-0186", "cell_phone_e164": "+14085550186", "website": A, "details_confirmed": True,
           "assistant_name": "Ava", "onboarding_completed_at": now_iso(), "plan": {"status": "paid"}, "created_at": now_iso()}
    await db.businesses.insert_one(dict(biz))
    await db.business_files.insert_one({"file_id": f"file_keep_{tag}", "owner_id": uid, "original_filename": "prices.txt", "is_deleted": False,
                                        "storage_path": "x", "created_at": now_iso()})
    card = await get_card(uid, biz["business_id"])
    keep = [new_fact("hours", "Weekdays", "8am-6pm", "owner"), new_fact("services", "Water heaters", "We install them", "call", "call_1"),
            new_fact("fees", "Trip fee", "$50", "file", "prices.txt"), new_fact("fees", "Old fee", "$9", "file", "removed.pdf"),
            new_fact("prices", "Old A price", "$111", "website", f"{A}/prices", pinned=True)]
    await db.business_cards.update_one({"owner_id": uid}, {"$set": {"facts": keep, "confirmed_at": now_iso(), "version": card["version"] + 1}})
    return user


async def _idle(uid: str, limit: float = 15):
    for _ in range(int(limit / 0.1)):
        if not await db.study_runs.find_one({"owner_id": uid, "active": True}) and not study._pending.get(uid):
            return
        await asyncio.sleep(0.1)
    raise AssertionError("study never finished")


async def _change_mid_study(user: dict, final: bool):
    uid = user["user_id"]
    first = await study.start_run(user, await db.businesses.find_one({"owner_id": uid}, {"_id": 0}))
    study._tasks.pop(first["run_id"], None)  # simulate a run that can't be cancelled (mid-LLM): only the CAS may stop it
    await asyncio.sleep(0.3)
    body = DetailsIn(owner_name="Dana", business_name="Test Biz", cell_phone="(408) 555-0186", website=B, final=True) if final \
        else DetailsIn(website=B, final=False)
    await save_details(body, user)
    assert (await study.restarting(uid))["website"].startswith(B)
    mid = {f["label"]: f["source_type"] for f in (await db.business_cards.find_one({"owner_id": uid}))["facts"]}
    assert mid == {"Weekdays": "owner", "Water heaters": "call", "Trip fee": "file"}, mid  # old-site + detached-file facts purged now
    await asyncio.sleep(2.0)  # the old run finishes its slow "LLM call" and tries to write
    await _idle(uid)
    return first


async def _assert_only_new_site(user: dict, first: dict):
    uid = user["user_id"]
    card = await db.business_cards.find_one({"owner_id": uid}, {"_id": 0})
    runs = await db.study_runs.find({"owner_id": uid}, {"_id": 0}).sort("started_at", 1).to_list(10)
    old = next(r for r in runs if r["run_id"] == first["run_id"])
    assert old["status"] == "cancelled" and not old["active"]
    assert not any(p["key"] == "card" for p in old["progress"]), "stale run wrote progress after cancel"
    assert [r["status"] for r in runs] == ["cancelled", "done"] and runs[1]["generation"] == card["study_gen"] == 1
    values = {f["label"]: (f["source_type"], f["value"]) for f in card["facts"]}
    assert values.get("Drain cleaning B") == ("website", "$222")
    assert not any("site-a" in (f.get("source_ref") or "") or f["value"] == "$111" for f in card["facts"])
    assert values["Weekdays"] == ("owner", "8am-6pm") and values["Water heaters"] == ("call", "We install them")
    assert "Old fee" not in values
    assert card["last_run_id"] == runs[1]["run_id"] and card["confirmed_at"] is None
    assert [m["text"] for m in card["missing"]] and all("site A" not in m["text"] for m in card["missing"])
    srcs = await db.study_sources.find({"owner_id": uid}, {"_id": 0, "source_ref": 1, "run_id": 1}).to_list(50)
    assert srcs and all(s["run_id"] == runs[1]["run_id"] and "site-b" in s["source_ref"] for s in srcs)
    assert all("$111" not in q["text"] for q in build_questions(card))
    prev = await pr.practice_preview(user)
    assert "$222" in prev["customers"][0]["wants"] and "$111" not in prev["customers"][0]["wants"]


def test_settings_continue_path(monkeypatch):
    _patch(monkeypatch)

    async def go():
        user = await _owner("final")
        await db.practice_previews.insert_one({"owner_id": user["user_id"], "card_version": 1, "customers": [{"wants": "$111"}]})
        first = await _change_mid_study(user, final=True)
        await _assert_only_new_site(user, first)
    LOOP.run_until_complete(go())


def test_back_step_autosave_path(monkeypatch):
    _patch(monkeypatch)

    async def go():
        user = await _owner("autosave")
        first = await _change_mid_study(user, final=False)
        await _assert_only_new_site(user, first)
        b = await db.businesses.find_one({"owner_id": user["user_id"]})
        assert b["owner_name"] == "Dana" and b["business_name"] == "Test Biz", "partial autosave must not blank other fields"
    LOOP.run_until_complete(go())


def test_mid_round_practice_is_stopped_and_not_counted(monkeypatch):
    _patch(monkeypatch)

    async def go():
        user = await _owner("round")
        uid = user["user_id"]
        card = await db.business_cards.find_one({"owner_id": uid})
        done = {"run_id": "run_done", "kind": "practice", "n": 1, "status": "done", "booked": 1, "completed": 2, "conversations": []}
        running = {"run_id": "run_live", "kind": "practice", "n": 2, "status": "running", "card_version": card["version"],
                   "started_at": now_iso(), "booked": 0, "completed": 0, "conversations": []}
        await db.practice.insert_one({"owner_id": uid, "business_id": "biz_round", "runs": [done, running], "lessons": [], "customers": [{"name": "x"}],
                                      "customers_card_version": card["version"], "reminders": [], "hooks": {}})
        sleeper = asyncio.create_task(asyncio.sleep(30))
        pr._tasks["run_live"] = sleeper
        await save_details(DetailsIn(website=B, final=False), user)
        await asyncio.sleep(0)
        assert sleeper.cancelled() or sleeper.cancelling()
        doc = await db.practice.find_one({"owner_id": uid}, {"_id": 0})
        live = next(r for r in doc["runs"] if r["run_id"] == "run_live")
        assert live["status"] == "stopped" and live["error"] == "Stopped: your card changed"
        card = await get_card(uid, "biz_round")
        out = pr._public(doc, {"assistant_name": "Ava", "business_name": "Test Biz"}, card, {})
        assert [c["round"] for c in out["chart"]] == [1] and out["next_round"] == 2 and not out["running"]
        assert doc.get("customers_card_version") != card["version"], "practice customers must be rebuilt for the new card"
        pr._tasks.pop("run_live", None)
        await _idle(uid)
    LOOP.run_until_complete(go())


def test_rapid_edits_are_debounced_into_one_run(monkeypatch):
    _patch(monkeypatch)

    async def go():
        user = await _owner("debounce")
        uid = user["user_id"]
        for i in range(6):
            await save_details(DetailsIn(business_name=f"Test Biz {i}", final=False), user)
            await asyncio.sleep(0.15)
        assert await db.study_runs.count_documents({"owner_id": uid}) == 0
        await asyncio.sleep(study.DEBOUNCE_S + 0.3)
        await _idle(uid)
        runs = await db.study_runs.find({"owner_id": uid}, {"_id": 0}).to_list(10)
        card = await db.business_cards.find_one({"owner_id": uid})
        assert len(runs) == 1 and runs[0]["generation"] == card["study_gen"] == 6 and runs[0]["status"] == "done"
    LOOP.run_until_complete(go())
