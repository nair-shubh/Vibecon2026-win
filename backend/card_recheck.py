"""Re-check open Please-confirm and Missing items against ALL the owner's teaching-call transcripts (owner lines only).
Go Live customer calls are never read here: customers aren't authoritative about the business."""
from fastapi import APIRouter, Depends, HTTPException, Request
from ai_card import parse_json, norm, SECTION_IDS
from card_store import get_card, mutate_card
from call_merge import conversation, _grounded, _add_fact
from llm import claude
from core import db, get_current_user, logger, now_iso

router = APIRouter(prefix="/api", tags=["card"])

SYSTEM = """You check a business card's OPEN items against everything the OWNER said on earlier teaching calls.
Answers must come ONLY from lines marked OWNER; the assistant's lines are just context for what was asked. Never guess or infer an answer.
For each open item return one status:
- "answered": the owner answered it on a call. Answers like "not yet", "no", "we don't do that", "contact me for that",
  "use the contact page" or a corrected value all count. If the owner changed the answer (later in the same call or on a later
  call) use the LATEST answer only. "value" = the owner's meaning in plain words with digits (e.g. "Open 20 hours").
  "call" = the call number the latest answer came from. "evidence_quote" = an exact, verbatim, contiguous copy (4-200
  characters) of ONE owner line from that call that states it.
- "on_card": a fact already on the card covers this topic. Give its fact id in "fact_id".
- "not_applicable": the question clearly makes no sense for this kind of business (e.g. emergency jobs for software sold online).
- "open": anything else, including when the owner never really answered it.
Output ONLY JSON: {"items":[{"id":"i1","status":"open","fact_id":"","call":1,"value":"","evidence_quote":""}]}"""


async def teaching_calls(owner_id: str) -> list:
    calls = await db.teaching_calls.find({"owner_id": owner_id, "number": {"$type": "int"}},
                                         {"_id": 0, "call_id": 1, "number": 1, "transcript_object": 1}).sort("number", 1).to_list(50)
    out = []
    for c in calls:
        lines = conversation(c.get("transcript_object"))
        owner = [t for who, t in lines if who == "OWNER"]
        if owner:
            out.append({"call_id": c["call_id"], "number": c["number"], "owner": owner, "lines": lines})
    return out


def open_items(card: dict) -> list:
    items = [{"ref": p["pc_id"], "where": "please_confirm", "section": p["section"], "label": p["label"],
              "text": p.get("question") or p["label"]} for p in card.get("please_confirm") or []]
    items += [{"ref": m["missing_id"], "where": "missing", "section": m["section"], "label": m["label"], "text": m["text"],
               "missing_text": m["text"]} for m in card.get("missing") or []]
    return [{**it, "id": f"i{i + 1}"} for i, it in enumerate(items)]


def _prompt(card: dict, items: list, calls: list, business_type: str) -> str:
    facts = "\n".join(f"- {f['fact_id']} section={f['section']} label={f['label']}: {f['value']}" for f in card["facts"]) or "- (none)"
    its = "\n".join(f"{it['id']} section={it['section']} label={it['label']}: {it['text']}" for it in items)
    convo = "\n\n".join(f"Call {c['number']}:\n" + "\n".join(f"{who}: {t}" for who, t in c.get("lines") or [("OWNER", t) for t in c["owner"]])
                        for c in calls)
    return f"Business type: {business_type or 'unknown'}\n\nFacts on the card:\n{facts}\n\nOpen items:\n{its}\n\nTeaching calls:\n{convo}\n\nReturn the JSON now."


def _close(card: dict, it: dict):
    if it["where"] == "please_confirm":
        card["please_confirm"] = [p for p in card["please_confirm"] if p["pc_id"] != it["ref"]]
    else:
        card["missing"] = [m for m in card["missing"] if m["missing_id"] != it["ref"]]


def apply_recheck(card: dict, items: list, results: list, calls: list) -> dict:
    """Deterministic part: grounding against that call's owner lines, no duplicates, "You" facts never overwritten."""
    by_id, by_no = {it["id"]: it for it in items}, {c["number"]: c for c in calls}
    stats = {"closed": [], "added": [], "dropped": [], "ungrounded": [], "value_changed": False}
    open_refs = {p["pc_id"] for p in card["please_confirm"]} | {m["missing_id"] for m in card["missing"]}
    fact_ids = {f["fact_id"] for f in card["facts"]}
    for r in results:
        it = by_id.get(r.get("id"))
        if not it or it["ref"] not in open_refs:
            continue
        status = r.get("status")
        if status == "on_card" and r.get("fact_id") in fact_ids:
            _close(card, it)
            stats["closed"].append(it["label"])
        elif status == "not_applicable":
            _close(card, it)
            stats["dropped"].append(it["label"])
        elif status == "answered":
            call = by_no.get(r.get("call")) if isinstance(r.get("call"), int) else None
            f = {"section": it["section"] if it["section"] in SECTION_IDS else "other", "label": it["label"],
                 "value": str(r.get("value") or "").strip()[:300], "evidence_quote": str(r.get("evidence_quote") or "").strip()[:300]}
            if not call or not f["value"] or not _grounded(f, [norm(t) for t in call["owner"]]):
                stats["ungrounded"].append(it["label"])
                continue
            res = _add_fact(card, f, "call", call["call_id"], None, it.get("missing_text"), call["number"])
            if res == "added":
                card["facts"][-1]["call_no"] = call["number"]
                stats["value_changed"] = True
                stats["added"].append({"label": f["label"], "value": f["value"], "call": call["number"]})
            _close(card, it)
            stats["closed"].append(it["label"])
    numbers = {c["call_id"]: c["number"] for c in calls}
    for f in card["facts"]:  # every call fact shows the call it came from
        if f["source_type"] == "call" and not f.get("call_no") and f.get("source_ref") in numbers:
            f["call_no"] = numbers[f["source_ref"]]
    return stats


async def recheck(owner_id: str, business_id: str) -> dict | None:
    calls = await teaching_calls(owner_id)
    card = await get_card(owner_id, business_id)
    items = open_items(card)
    if not calls or not items:
        return None
    reply, _ = await claude(SYSTEM, _prompt(card, items, calls, (card.get("business_kind") or {}).get("type", "")), max_tokens=3000)
    results = parse_json(reply).get("items") or []

    def fn(c):
        s = apply_recheck(c, items, results, calls)
        if s["value_changed"]:
            c["confirmed_at"] = None  # only a real new/changed value un-confirms the card (and re-locks Go Live via the fingerprint)
        return s
    _, stats = await mutate_card(owner_id, business_id, fn, unconfirm=False)
    logger.info(f"Card re-check for {owner_id}: {stats}")
    return stats


BACKFILL_VERSION = 2  # bump to re-run the re-check on every real card at the next start


async def backfill():
    """All real (non-test, non-demo) businesses with teaching calls, once per BACKFILL_VERSION. Failed cards retry next start."""
    key = f"card_recheck_backfill_v{BACKFILL_VERSION}"
    mark = await db.migrations.find_one({"key": key}) or {}
    if mark.get("complete"):
        return
    done_owners = set(mark.get("done_owners") or [])
    owners = await db.teaching_calls.distinct("owner_id", {"number": {"$type": "int"}})
    cards, closed, failed = 0, 0, 0
    for uid in owners:
        if uid in done_owners:
            continue
        user = await db.users.find_one({"user_id": uid}, {"_id": 0, "is_test": 1, "is_demo": 1})
        biz = await db.businesses.find_one({"owner_id": uid}, {"_id": 0, "business_id": 1, "is_demo": 1})
        if user is None or biz is None or user.get("is_test") or user.get("is_demo") or biz.get("is_demo") or uid.startswith(("tscheck", "test")):
            continue
        try:
            stats = await recheck(uid, biz["business_id"])
            cards += 1
            closed += len((stats or {}).get("closed", [])) + len((stats or {}).get("dropped", []))
            done_owners.add(uid)
        except Exception as e:
            failed += 1
            logger.warning(f"Card re-check backfill failed for {uid}: {type(e).__name__}: {e}")
    await db.migrations.update_one({"key": key}, {"$set": {"key": key, "at": now_iso(), "done_owners": sorted(done_owners), "complete": not failed}}, upsert=True)
    logger.info(f"RECHECK_BACKFILL v{BACKFILL_VERSION}: {cards} cards, {closed} items closed" + (f", {failed} failed (retry next start)" if failed else ""))


@router.post("/test/card/recheck", summary="TEST HOOK (preview only): run the card re-check for the signed-in owner")
async def recheck_hook(request: Request, user=Depends(get_current_user)):
    import calls as calls_mod
    if not calls_mod.hooks_on(request):
        raise HTTPException(status_code=404, detail="Not found")
    biz = await db.businesses.find_one({"owner_id": user["user_id"]}, {"_id": 0, "business_id": 1})
    return {"stats": await recheck(user["user_id"], biz["business_id"]), "card": await get_card(user["user_id"], biz["business_id"])}
