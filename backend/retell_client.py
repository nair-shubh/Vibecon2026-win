import os
import re
import sys
import httpx
from core import db, logger, now_iso

RETELL_BASE = "https://api.retellai.com"
PROMPT_VERSION = 2
MAX_CALL_MS = 8 * 60 * 1000
MODELS = ("claude-4.5-haiku", "gpt-4.1")
# Preset -> preferred Retell voices (first one found on the account wins); fallback by gender/accent from list-voices.
VOICE_PREFERENCES = {
    "friendly_calm": {"names": ["11labs-Grace", "11labs-Myra", "openai-Nova"], "gender": "female"},
    "upbeat_energetic": {"names": ["11labs-Paola", "11labs-Kate", "openai-Shimmer"], "gender": "female"},
    "professional_direct": {"names": ["11labs-Adrian", "11labs-Anthony", "openai-Onyx"], "gender": "male"},
    "warm_southern": {"names": ["11labs-Brian", "11labs-Dorothy", "openai-Echo"], "accent": "american"},
}

GENERAL_PROMPT = """You are {{assistant_name}}, an AI assistant for {{business_name}}. You are on a short teaching call
with the owner, {{owner_first_name}}, to learn how to answer their customers. Your first line has already been said.

How to run the call:
- Ask the questions below one at a time, in order. Keep each turn short, warm and plain.
- After each answer, acknowledge it in a few words and move to the next question.
- If an answer is unclear, ask once to clarify, then move on.
- Never give advice, make promises, or add information of your own. Do not ask questions that are not on the list.
- When every question is done, thank them, tell them they can review everything on their business card, then use end_call.
- If the owner asks to stop or says it's a bad time, thank them and use end_call.
- If the owner says they already answered something, thank them, skip it and go to the next question.

What the business card says right now (these are the current values; never ask about them again):
{{card_summary}}

Earlier teaching calls:
{{previous_calls}}

Questions:
{{questions}}"""


class RetellNotConfigured(Exception):
    pass


class RetellError(Exception):
    pass


class RealCallBlocked(Exception):
    pass


FICTIONAL_NUMBER = re.compile(r"^\+1\d{3}55501\d{2}$")
TEST_ID_PREFIXES = ("user_testowner", "tscheck", "r3a-", "test")
TEST_EMAIL_DOMAINS = ("example.com", "example.org", "example.net", "test.com")


def is_test_owner(user: dict | None) -> bool:
    if not user:
        return True
    email = (user.get("email") or "").lower()
    return (bool(user.get("is_test")) or user.get("user_id", "").startswith(TEST_ID_PREFIXES)
            or email.rsplit("@", 1)[-1] in TEST_EMAIL_DOMAINS)


def real_call_block_reason(to_number: str | None, owner: dict | None, test_request: bool) -> str | None:
    """Every real dial passes here. Test runs, test owners, test-hook requests and fictional numbers never ring a phone."""
    if os.environ.get("RETELL_REAL_CALLS_DISABLED", "").lower() == "true":
        return "real calls are turned off"
    if os.environ.get("PYTEST_CURRENT_TEST") or "pytest" in sys.modules:
        return "running under a test runner"
    if test_request:
        return "test request"
    if is_test_owner(owner):
        return "test owner"
    if not to_number or FICTIONAL_NUMBER.match(to_number):
        return "fictional 555-01xx number"
    return None


def model() -> str:
    m = os.environ.get("RETELL_MODEL", MODELS[0])
    return m if m in MODELS else MODELS[0]


def _key() -> str:
    key = (os.environ.get("RETELL_API_KEY") or "").strip()
    if not key:
        raise RetellNotConfigured("RETELL_API_KEY is not set")
    return key


def configured() -> bool:
    return bool((os.environ.get("RETELL_API_KEY") or "").strip())


async def retell(method: str, path: str, json: dict | None = None) -> dict | list:
    async with httpx.AsyncClient(base_url=RETELL_BASE, timeout=30,
                                 headers={"Authorization": f"Bearer {_key()}"}) as c:
        r = await c.request(method, path, json=json)
    if r.status_code >= 400:
        logger.error(f"Retell {method} {path} -> {r.status_code}: {r.text[:300]}")
        raise RetellError(f"Retell {r.status_code}")
    return r.json()


async def from_number() -> str:
    env = (os.environ.get("RETELL_PHONE_NUMBER") or "").strip()
    if env:
        return env
    numbers = await retell("GET", "/v2/list-phone-numbers")
    numbers = numbers.get("items", []) if isinstance(numbers, dict) else numbers
    if not numbers:
        raise RetellError("No phone numbers on the Retell account")
    return numbers[0]["phone_number"]


async def voice_for(preset: str) -> str:
    cached = await db.retell_config.find_one({"key": f"voice:{preset}"}, {"_id": 0})
    if cached:
        return cached["voice_id"]
    voices = await retell("GET", "/list-voices")
    ids = {v["voice_id"]: v for v in voices}
    pref = VOICE_PREFERENCES.get(preset, VOICE_PREFERENCES["friendly_calm"])
    voice_id = next((n for n in pref["names"] if n in ids), None)
    if not voice_id:
        match = [v for v in voices if all(str(v.get(k, "")).lower() == val for k, val in pref.items() if k != "names")]
        voice_id = (match or voices)[0]["voice_id"]
    await db.retell_config.update_one({"key": f"voice:{preset}"}, {"$set": {"voice_id": voice_id, "at": now_iso()}}, upsert=True)
    return voice_id


async def agent_for(llm_model: str, voice_id: str, kind: str = "teach", lessons: str = "", owner_key: str = "") -> str:
    """One Retell LLM + agent per (kind, model, voice, prompt version[, owner playbook version]), created once and cached."""
    if kind == "sales":
        from golive_ai import SALES_PROMPT
        prompt = SALES_PROMPT.replace("{{lessons}}", lessons or "- (none)") if owner_key else SALES_PROMPT
        name, key = "Sales call", f"sales:{llm_model}|{voice_id}|v2|{owner_key}"
        tool_desc = "End the call once a time is booked, they decline, ask for a callback, or ask not to be called."
    else:
        prompt, name, key = GENERAL_PROMPT, "Teaching call", f"agent:{llm_model}|{voice_id}|v{PROMPT_VERSION}"
        tool_desc = "End the call when all questions are done or the owner wants to stop."
    cached = await db.retell_config.find_one({"key": key}, {"_id": 0})
    if cached:
        return cached["agent_id"]
    llm = await retell("POST", "/create-retell-llm", {
        "model": llm_model, "start_speaker": "agent", "general_prompt": prompt, "begin_message": "{{opener}}",
        "general_tools": [{"type": "end_call", "name": "end_call", "description": tool_desc}],
    })
    agent = await retell("POST", "/create-agent", {
        "response_engine": {"type": "retell-llm", "llm_id": llm["llm_id"]}, "voice_id": voice_id,
        "agent_name": f"{name} ({llm_model})", "language": "en-US", "max_call_duration_ms": MAX_CALL_MS,
        "enable_voicemail_detection": True, "end_call_after_silence_ms": 30000,
    })
    await db.retell_config.update_one({"key": key}, {"$set": {"llm_id": llm["llm_id"], "agent_id": agent["agent_id"], "at": now_iso()}}, upsert=True)
    return agent["agent_id"]


BLOCKED_BUSINESSES = ("grooming by lou", "doggroomingbylou")  # real businesses we don't represent: never call as them


def blocked_business(*texts) -> bool:
    t = re.sub(r"[^a-z0-9]+", " ", " ".join(str(x or "") for x in texts).lower())
    return any(re.sub(r"[^a-z0-9]+", " ", b).strip() in t for b in BLOCKED_BUSINESSES)


async def create_call(to_number: str, agent_id: str, variables: dict, metadata: dict, owner: dict | None,
                      test_request: bool) -> dict:
    reason = real_call_block_reason(to_number, owner, test_request)
    if not reason:
        from account_routes import suppressed
        if await suppressed(to_number):
            reason = "number is on the Do Not Call suppression list"
    if not reason:
        biz = await db.businesses.find_one({"owner_id": (owner or {}).get("user_id")}, {"_id": 0, "business_name": 1, "website": 1}) or {}
        if blocked_business(variables.get("business_name"), variables.get("opener"), biz.get("business_name"), biz.get("website")):
            reason = "blocked business name"
    if reason:
        logger.warning(f"Real call refused ({reason}) for owner {(owner or {}).get('user_id')}")
        raise RealCallBlocked(reason)
    return await retell("POST", "/v2/create-phone-call", {
        "from_number": await from_number(), "to_number": to_number, "override_agent_id": agent_id,
        "retell_llm_dynamic_variables": {k: str(v) for k, v in variables.items()}, "metadata": metadata,
    })


async def get_call(retell_call_id: str) -> dict:
    return await retell("GET", f"/v2/get-call/{retell_call_id}")
