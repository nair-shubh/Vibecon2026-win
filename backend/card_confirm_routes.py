from fastapi import APIRouter, Depends, HTTPException
from card_routes import editor, FillIn, _find, _clean
from card_store import mutate_card, new_fact
from core import now_iso

router = APIRouter(prefix="/api/card", tags=["card"])


@router.post("/please-confirm/{pc_id}/resolve", summary="Settle a 'Please confirm' item with the right value (source: You)")
async def resolve_please_confirm(pc_id: str, body: FillIn, ids=Depends(editor)):
    def fn(card):
        pc = _find(card["please_confirm"], "pc_id", pc_id, "Item")
        f = new_fact(pc["section"], pc["label"], _clean(body.value))
        card["facts"].append(f)
        card["please_confirm"].remove(pc)
        return f
    card, fact = await mutate_card(*ids, fn)
    return {"fact": fact, "card": card}


@router.post("/confirm", summary="'Looks right': confirm the card (blocked while conflicts or Please-confirm items remain)")
async def confirm_card(ids=Depends(editor)):
    def fn(card):
        open_items = len(card["conflicts"]) + len(card["please_confirm"])
        if open_items:
            raise HTTPException(status_code=400, detail=f"Resolve {open_items} items first")
        card["confirmed_at"] = now_iso()
    card, _ = await mutate_card(*ids, fn, unconfirm=False)
    return {"card": card}
