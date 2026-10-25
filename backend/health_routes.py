import asyncio
import os
import time
import httpx
import stripe
from anthropic import AsyncAnthropic
from fastapi import APIRouter, Depends
from core import db, get_current_user
import llm
import retell_client as rc
import storage

router = APIRouter(prefix="/api", tags=["health"])
TIMEOUT_S = 12


async def _anthropic():
    if not llm._key():
        return False, "ANTHROPIC_API_KEY not set (falls back to Universal Key)"
    model = (await llm.tiers())["fast"][0]
    r = await AsyncAnthropic(api_key=llm._key(), timeout=10, max_retries=0).messages.create(
        model=model, max_tokens=5, messages=[{"role": "user", "content": "Say ok"}])
    return True, f"{model} replied ({r.usage.output_tokens} tokens)"


async def _retell():
    if not rc.configured():
        return False, "RETELL_API_KEY not set"
    want = (os.environ.get("RETELL_PHONE_NUMBER") or "").strip()
    nums = await rc.retell("GET", "/v2/list-phone-numbers")
    nums = nums.get("items", []) if isinstance(nums, dict) else nums
    num = next((n for n in nums if n.get("phone_number") == want), None)
    if not num:
        return False, f"{len(nums)} numbers on account; RETELL_PHONE_NUMBER {'not set' if not want else 'not found'}"
    base = (os.environ.get("PUBLIC_BASE_URL") or "").rstrip("/")
    agent_id = num.get("inbound_agent_id")
    hook = num.get("inbound_webhook_url") or ""
    agent_hook = ""
    if agent_id:
        agent_hook = (await rc.retell("GET", f"/get-agent/{agent_id}")).get("webhook_url") or ""
    match = bool(base) and all(h.startswith(base) for h in (hook, agent_hook) if h)
    return bool(agent_id) and match, (f"number found; incoming agent {'set' if agent_id else 'NOT set'}; "
                                      f"webhooks {'match' if match else 'do NOT match'} PUBLIC_BASE_URL")


async def _stripe():
    key = os.environ.get("STRIPE_API_KEY") or ""
    if "sk_test_emergent" in key:
        return True, "Emergent test key (proxy); livemode=false"
    acct = await asyncio.to_thread(stripe.Account.retrieve)
    return bool(acct.get("charges_enabled")), f"livemode={key.startswith('sk_live')}, charges_enabled={acct.get('charges_enabled')}"


async def _email():
    ok = bool(os.environ.get("EMERGENT_EMAIL_KEY") and os.environ.get("EMAIL_FROM_NAME"))
    return ok, "Emergent managed email configured (no Resend key in use; no cheap sender-status check)" if ok else "email config missing"


async def _storage():
    path = f"{storage.APP_NAME}/health/ping.txt"
    stamp = str(time.time()).encode()
    await storage.put_object(path, stamp, "text/plain")
    return (await storage.get_object(path)) == stamp, "write + read ok"


async def _mongo():
    await db.command("ping")
    return True, "ping ok"


async def _public_base():
    base = (os.environ.get("PUBLIC_BASE_URL") or "").rstrip("/")
    if not base:
        return False, "PUBLIC_BASE_URL not set"
    async with httpx.AsyncClient(timeout=8) as c:
        r = await c.get(f"{base}/api/version")
    return r.status_code == 200, f"{base} -> HTTP {r.status_code}, build_id={r.json().get('build_id') if r.status_code == 200 else '?'}"


CHECKS = {"anthropic": _anthropic, "retell": _retell, "stripe": _stripe, "email": _email, "storage": _storage,
          "mongodb": _mongo, "public_base_url": _public_base}


async def _run(fn):
    try:
        ok, reason = await asyncio.wait_for(fn(), TIMEOUT_S)
        return {"ok": ok, "reason": reason}
    except asyncio.TimeoutError:
        return {"ok": False, "reason": f"timed out after {TIMEOUT_S}s"}
    except Exception as e:
        return {"ok": False, "reason": f"{type(e).__name__}: {str(e)[:120]}"}


@router.get("/health/integrations", summary="Signed-in owner: live lightweight check of each integration (no secrets returned)")
async def integrations(user=Depends(get_current_user)):
    results = await asyncio.gather(*(_run(fn) for fn in CHECKS.values()))
    return dict(zip(CHECKS, results))
