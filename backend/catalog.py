VOICES = [
    {"id": "friendly_calm", "label": "Friendly and calm", "description": "Warm and reassuring. Great for worried callers.", "retell_voice_id": None},
    {"id": "upbeat_energetic", "label": "Upbeat and energetic", "description": "Bright and quick. Keeps calls moving.", "retell_voice_id": None},
    {"id": "professional_direct", "label": "Professional and direct", "description": "Clear and to the point. Gets to the booking fast.", "retell_voice_id": None},
    {"id": "warm_southern", "label": "Warm and southern", "description": "Relaxed and neighborly, like a local shop.", "retell_voice_id": None},
]
VOICE_IDS = {v["id"] for v in VOICES}
DEFAULT_VOICE = "friendly_calm"
DEFAULT_ASSISTANT_NAME = "Ava"

PLANS = {
    "monthly_30": {"id": "monthly_30", "label": "$30/month", "amount": 30.00, "currency": "usd",
                   "mode": "subscription", "interval": "month",
                   "description": "Everything included. Cancel any time."},
    "founding_19": {"id": "founding_19", "label": "$19 founding member", "amount": 19.00, "currency": "usd",
                    "mode": "payment", "interval": None,
                    "description": "One-time payment for early supporters."},
}
PLAN_ORDER = ["monthly_30", "founding_19"]
