import os
import asyncio
from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware
from core import db, client, logger
import storage
from jev import get_jev_client
import auth_routes
import onboarding_routes
import files_routes
import contacts_routes
import payments_routes
import study
import card_routes
import card_confirm_routes
import calls
import practice_routes
import golive
import learning
import demo_auth
import inbound
import nightly
import demo_site
import demo_seed
import demo_reset
import card_recheck
import build_id
import access_code
import health_routes
import account_routes
app = FastAPI(
    title="Booked API (AI salesperson for service businesses)",
    version="phase-4",
    description="Onboarding, plans, business card study, teaching calls, and text practice with a driving test.",
    openapi_url="/api/openapi.json",
    docs_url="/api/docs",
    redoc_url=None,
)

for module in (auth_routes, onboarding_routes, files_routes, contacts_routes, payments_routes, study, card_routes, card_confirm_routes, calls, practice_routes, golive, learning, demo_auth, inbound, nightly, demo_site, demo_reset, card_recheck, build_id, access_code, health_routes, account_routes):
    app.include_router(module.router)


@app.get("/api/health", tags=["meta"])
async def health():
    return {"ok": True}


app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ["CORS_ORIGINS"].split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


_bg = set()


@app.on_event("startup")
async def startup():
    await db.users.create_index("email", unique=True)
    await db.users.create_index("user_id", unique=True)
    await db.user_sessions.create_index("session_token", unique=True)
    await db.user_sessions.create_index("user_id")
    await db.user_sessions.create_index("expires_at", expireAfterSeconds=0)
    await db.businesses.create_index("owner_id", unique=True)
    await db.businesses.create_index("business_id", unique=True)
    await db.business_files.create_index([("owner_id", 1), ("is_deleted", 1)])
    await db.business_files.create_index("file_id", unique=True)
    await db.contacts.create_index([("owner_id", 1), ("row_index", 1)])
    await db.contacts.create_index("contact_id", unique=True)
    await db.contact_imports.create_index([("owner_id", 1), ("created_at", -1)])
    await db.flagged_rows.create_index([("owner_id", 1), ("kept", 1), ("row_index", 1)])
    await db.flagged_rows.create_index("flag_id", unique=True)
    await db.business_cards.create_index("owner_id", unique=True)
    await db.study_runs.create_index("owner_id", unique=True, partialFilterExpression={"active": True}, name="one_active_run")
    await db.study_runs.create_index([("owner_id", 1), ("started_at", -1)])
    await db.study_sources.create_index([("run_id", 1), ("owner_id", 1)])
    await study.fail_interrupted_runs()
    await db.teaching_calls.create_index("call_id", unique=True)
    await db.teaching_calls.create_index("owner_id", unique=True, partialFilterExpression={"active": True}, name="one_active_call")
    await db.teaching_calls.create_index([("owner_id", 1), ("created_at", -1)])
    await db.teaching_calls.create_index([("retry_pending", 1), ("retry_at", 1)])
    await db.retell_config.create_index("key", unique=True)
    await db.suppressed_numbers.create_index("hash", unique=True)
    _bg.add(asyncio.create_task(calls.call_worker()))
    _bg.add(asyncio.create_task(golive.golive_worker()))
    _bg.add(asyncio.create_task(golive.gp.pay_worker()))
    _bg.add(asyncio.create_task(nightly.nightly_worker()))
    await demo_auth.ensure_demo_user()
    demo_seed.start_background()  # only ever seeds the app-hosted sample site (demo_site.py)
    _bg.add(asyncio.create_task(card_recheck.backfill()))
    await db.payment_transactions.create_index("session_id", unique=True)
    await db.payment_transactions.create_index("owner_id")
    try:
        await asyncio.to_thread(storage.init_storage)
        logger.info("Object storage initialised")
    except Exception as e:
        logger.error(f"Object storage init failed: {e}")


@app.on_event("shutdown")
async def shutdown():
    await get_jev_client().aclose()
    client.close()
