import os
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from core import get_current_user, now_iso
from business import get_business
from ai_card import SECTION_IDS
from card_store import mutate_card, new_fact, dismiss

router = APIRouter(prefix="/api/card", tags=["card"])
SAVE_ERROR = "Couldn't save. Try again."


class FactIn(BaseModel):
    section: str = Field(max_length=30)
    label: str = Field(min_length=1, max_length=80)
    value: str = Field(min_length=1, max_length=500)


class FactPatch(BaseModel):
    label: Optional[str] = Field(None, min_length=1, max_length=80)
    value: str = Field(min_length=1, max_length=500)


class ResolveIn(BaseModel):
    option_id: Optional[str] = None
    value: Optional[str] = Field(None, min_length=1, max_length=500)


class FillIn(BaseModel):
    value: str = Field(min_length=1, max_length=500)


async def editor(request: Request, user=Depends(get_current_user)) -> tuple:
    """Auth + test hook: header X-Simulate-Save-Failure: 1 fails the save when ENABLE_TEST_HOOKS=true."""
    if os.environ.get("ENABLE_TEST_HOOKS", "").lower() == "true" and request.headers.get("X-Simulate-Save-Failure") == "1":
        raise HTTPException(status_code=503, detail=SAVE_ERROR)
    business = await get_business(user)
    return user["user_id"], business["business_id"]


def _find(items: list, id_field: str, item_id: str, what: str) -> dict:
    item = next((x for x in items if x[id_field] == item_id), None)
    if not item:
        raise HTTPException(status_code=404, detail=f"{what} not found")
    return item


def _clean(s: str) -> str:
    s = s.strip()
    if not s:
        raise HTTPException(status_code=422, detail="Please type something")
    return s


@router.post("/facts", status_code=201, summary="Add a fact (source: You)")
async def add_fact(body: FactIn, ids=Depends(editor)):
    if body.section not in SECTION_IDS:
        raise HTTPException(status_code=422, detail="Unknown section")

    def fn(card):
        f = new_fact(body.section, _clean(body.label), _clean(body.value))
        card["facts"].append(f)
        return f
    card, fact = await mutate_card(*ids, fn)
    return {"fact": fact, "card": card}


@router.patch("/facts/{fact_id}", summary="Edit a fact (source becomes You)")
async def edit_fact(fact_id: str, body: FactPatch, ids=Depends(editor)):
    def fn(card):
        f = _find(card["facts"], "fact_id", fact_id, "Fact")
        if f["source_type"] != "owner" and not f.get("original"):
            f["original"] = {k: f[k] for k in ("label", "value", "source_type", "source_ref", "evidence_quote")}
        f.update(value=_clean(body.value), label=_clean(body.label) if body.label else f["label"], source_type="owner",
                 source_ref=None, evidence_quote=None, edited=True, pinned=False, updated_at=now_iso())
        return f
    card, fact = await mutate_card(*ids, fn)
    return {"fact": fact, "card": card}


@router.delete("/facts/{fact_id}", summary="Delete a fact (AI facts stay deleted after re-study)")
async def delete_fact(fact_id: str, ids=Depends(editor)):
    def fn(card):
        f = _find(card["facts"], "fact_id", fact_id, "Fact")
        card["facts"].remove(f)
        if f["source_type"] != "owner":
            dismiss(card, f["section"], f["label"], f["value"])
    card, _ = await mutate_card(*ids, fn)
    return {"ok": True, "card": card}


@router.post("/conflicts/{conflict_id}/resolve", summary="Resolve a conflict: pick an option or type a value")
async def resolve_conflict(conflict_id: str, body: ResolveIn, ids=Depends(editor)):
    if bool(body.option_id) == bool(body.value):
        raise HTTPException(status_code=422, detail="Pick one value or type a new one")

    def fn(card):
        c = _find(card["conflicts"], "conflict_id", conflict_id, "Conflict")
        chosen = _find(c["options"], "option_id", body.option_id, "Option") if body.option_id else None
        for o in c["options"]:
            if o is not chosen:
                dismiss(card, c["section"], c["label"], o["value"])
        option_fact_ids = {o["fact_id"] for o in c["options"] if o.get("fact_id")}
        if chosen and chosen.get("fact_id"):
            option_fact_ids.discard(chosen["fact_id"])
            kept = None
        elif chosen:
            kept = new_fact(c["section"], c["label"], chosen["value"], chosen["source_type"], chosen["source_ref"],
                            chosen["evidence_quote"], pinned=True)
        else:
            kept = new_fact(c["section"], c["label"], _clean(body.value))
        card["facts"] = [f for f in card["facts"] if f["fact_id"] not in option_fact_ids]
        if kept:
            card["facts"].append(kept)
        card["conflicts"].remove(c)
        return kept
    card, fact = await mutate_card(*ids, fn)
    return {"fact": fact, "card": card}


@router.post("/missing/{missing_id}/fill", summary="Fill in a Missing item (source: You)")
async def fill_missing(missing_id: str, body: FillIn, ids=Depends(editor)):
    def fn(card):
        m = _find(card["missing"], "missing_id", missing_id, "Missing item")
        f = new_fact(m["section"], m["label"], _clean(body.value), from_missing=m["text"])
        card["facts"].append(f)
        card["missing"].remove(m)
        return f
    card, fact = await mutate_card(*ids, fn)
    return {"fact": fact, "card": card}
