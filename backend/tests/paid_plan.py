"""Test-only: mark an owner's plan paid in the DB (the free $10/job plan is gone; real payment needs a Stripe card)."""
import os
from datetime import datetime, timezone
import requests
from pymongo import MongoClient

DB = MongoClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017"))[os.environ.get("DB_NAME", "test_database")]


def mark_paid(base: str, headers: dict) -> str:
    uid = requests.get(f"{base}/auth/me", headers=headers, timeout=10).json()["user_id"]
    DB.businesses.update_one({"owner_id": uid}, {"$set": {"plan": {
        "plan_id": "founding_19", "label": "$19 founding member", "status": "paid", "stripe_session_id": None,
        "paid_at": datetime.now(timezone.utc).isoformat(), "activated_at": None}}})
    return uid
