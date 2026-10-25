import copy
import uuid
from fastapi import HTTPException
from pymongo.errors import DuplicateKeyError
from core import db, now_iso, logger
from ai_card import SECTIONS, norm

EMPTY_TEXT = {"faqs": "No FAQs listed", "tone": "No tone or style described", "other": "No other facts listed"}


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def fkey(section: str, label: str) -> str:
    return f"{section}|{norm(label)}"


def protected(f: dict) -> bool:
    return f["source_type"] in ("owner", "call") or bool(f.get("pinned"))


def new_fact(section, label, value, source_type="owner", source_ref=None, evidence_quote=None, run_id=None,
             pinned=False, from_missing=None) -> dict:
    ts = now_iso()
    return {"fact_id": new_id("fact"), "section": section, "label": label, "value": value, "source_type": source_type,
            "source_ref": source_ref, "evidence_quote": evidence_quote, "run_id": run_id, "pinned": pinned,
            "edited": False, "original": None, "from_missing": from_missing, "created_at": ts, "updated_at": ts}


def _option(o: dict, fact_id=None) -> dict:
    return {"option_id": new_id("opt"), "value": o["value"], "source_type": o["source_type"],
            "source_ref": o.get("source_ref"), "evidence_quote": o.get("evidence_quote"), "fact_id": fact_id}


async def get_card(owner_id: str, business_id: str) -> dict:
    card = await db.business_cards.find_one({"owner_id": owner_id}, {"_id": 0})
    if card:
        card.setdefault("please_confirm", [])
        card.setdefault("confirmed_at", None)
        return card
    doc = {"card_id": new_id("card"), "owner_id": owner_id, "business_id": business_id, "facts": [], "conflicts": [],
           "missing": [], "dismissed": [], "please_confirm": [], "confirmed_at": None, "last_run_id": None,
           "studied_at": None, "version": 0,
           "created_at": now_iso(), "updated_at": now_iso()}
    try:
        await db.business_cards.insert_one(dict(doc))
    except DuplicateKeyError:
        return await db.business_cards.find_one({"owner_id": owner_id}, {"_id": 0})
    return doc


ON_CHANGE: list = []  # async callbacks (owner_id, card) run after every saved card change (new card_version)


async def mutate_card(owner_id: str, business_id: str, fn, unconfirm: bool = True):
    """Optimistic-lock update: fn mutates the card in place and may raise HTTPException. Any change un-confirms the card."""
    for _ in range(5):
        card = await get_card(owner_id, business_id)
        version = card["version"]
        before = copy.deepcopy(card)
        result = fn(card)
        if card == before:
            return card, result  # nothing changed: keep the version, confirmation and any running practice round
        if unconfirm:
            card["confirmed_at"] = None
        card.update(version=version + 1, updated_at=now_iso())
        r = await db.business_cards.replace_one({"owner_id": owner_id, "version": version}, card)
        if r.matched_count:
            for cb in ON_CHANGE:
                try:
                    await cb(owner_id, card)
                except Exception as e:
                    logger.warning(f"Card change hook failed for {owner_id}: {type(e).__name__}: {e}")
            return card, result
    raise HTTPException(status_code=409, detail="Couldn't save. Try again.")


def dismiss(card: dict, section: str, label: str, value: str):
    card["dismissed"].append({"key": fkey(section, label), "value": norm(value)})


def merge(card: dict, ai: dict, run_id: str):
    """Owner facts (source You) and owner-picked facts are never changed; disagreeing AI values become conflicts."""
    dismissed = {(d["key"], d["value"]) for d in card["dismissed"]}
    keep = [f for f in card["facts"] if protected(f)]
    prot = {}
    for f in keep:
        prot.setdefault(fkey(f["section"], f["label"]), []).append(f)
    groups = {}
    for f in ai["facts"]:
        groups.setdefault(fkey(f["section"], f["label"]), {"section": f["section"], "label": f["label"], "options": [], "ai_conflict": False})["options"].append(f)
    for c in ai["conflicts"]:
        g = groups.setdefault(fkey(c["section"], c["label"]), {"section": c["section"], "label": c["label"], "options": [], "ai_conflict": True})
        g["options"] += c["options"]
        g["ai_conflict"] = True

    facts, conflicts = list(keep), []
    for k, g in groups.items():
        opts, seen = [], set()
        for o in g["options"]:
            v = norm(o["value"])
            if v not in seen and (k, v) not in dismissed:
                seen.add(v)
                opts.append(o)
        owner = prot.get(k, [])
        owner_vals = {norm(f["value"]) for f in owner}
        fresh = [o for o in opts if norm(o["value"]) not in owner_vals]
        if owner:
            if fresh:
                conflicts.append({"conflict_id": new_id("conf"), "section": g["section"], "label": owner[0]["label"],
                                  "options": [_option(f, f["fact_id"]) for f in owner] + [_option(o) for o in fresh]})
            continue
        multi_source = len({o["source_ref"] for o in opts}) > 1
        if len(opts) > 1 and (g["ai_conflict"] or multi_source):
            conflicts.append({"conflict_id": new_id("conf"), "section": g["section"], "label": g["label"],
                              "options": [_option(o) for o in opts]})
        else:
            facts += [new_fact(g["section"], g["label"], o["value"], o["source_type"], o["source_ref"],
                               o["evidence_quote"], run_id) for o in opts]

    filled = {norm(f["from_missing"]) for f in facts if f.get("from_missing")}
    have = {f["section"] for f in facts} | {c["section"] for c in conflicts}
    missing = []
    for m in ai["missing"]:
        if norm(m["text"]) not in filled and fkey(m["section"], m["label"]) not in prot:
            missing.append({"missing_id": new_id("miss"), **m, "label": m["label"] or dict(SECTIONS)[m["section"]]})
    for sec, label in SECTIONS:
        if sec not in have and not any(m["section"] == sec for m in missing):
            missing.append({"missing_id": new_id("miss"), "section": sec, "label": label,
                            "text": EMPTY_TEXT.get(sec, f"No {label.lower()} listed")})
    card.update(facts=facts, conflicts=conflicts, missing=missing, last_run_id=run_id, studied_at=now_iso())
    return {"facts": len(facts), "conflicts": len(conflicts), "missing": len(missing)}
