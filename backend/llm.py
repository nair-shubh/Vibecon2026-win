"""The one place every in-app AI call goes through.
ANTHROPIC_API_KEY set -> Anthropic API directly (official SDK). Missing/empty -> Emergent universal key (fallback only)."""
import os
import uuid
import asyncio
from anthropic import AsyncAnthropic
from emergentintegrations.llm.chat import LlmChat, UserMessage, ImageContent
from core import logger

# Emergent-path model names; also used by callers as tier tokens.
FAST = "claude-haiku-4-5-20251001"
STRONG = "claude-sonnet-5-5"
EMERGENT_STUDY = [("anthropic", "claude-opus-5-5"), ("anthropic", "claude-sonnet-5-5")]
CALL_TIMEOUT_S = 150
_tiers: dict | None = None


def _key() -> str:
    return (os.environ.get("ANTHROPIC_API_KEY") or "").strip()


def _env_list(name: str) -> list:
    return [m.strip() for m in (os.environ.get(name) or "").split(",") if m.strip()]


async def tiers() -> dict:
    """{"strong": [...], "fast": [...]} from env (CLAUDE_STRONG_MODELS / CLAUDE_FAST_MODELS) or the newest models the key can use."""
    global _tiers
    if _tiers:
        return _tiers
    strong, fast = _env_list("CLAUDE_STRONG_MODELS"), _env_list("CLAUDE_FAST_MODELS")
    if not (strong and fast):
        ids = []
        try:
            page = await AsyncAnthropic(api_key=_key(), timeout=20, max_retries=1).models.list(limit=100)
            ids = [m.id for m in page.data]  # newest first
        except Exception as e:
            logger.warning(f"Anthropic model list failed: {type(e).__name__}")
        pick = lambda word: [i for i in ids if word in i]  # noqa: E731
        strong = strong or (pick("sonnet")[:1] + pick("opus")[:1]) or ["claude-sonnet-4-5", "claude-opus-4-1"]
        fast = fast or (pick("haiku")[:1] + pick("sonnet")[:1]) or ["claude-haiku-4-5", "claude-sonnet-4-5"]
    _tiers = {"strong": strong, "fast": fast}
    logger.info(f"Anthropic model tiers: {_tiers}")
    return _tiers


def _media_type(b64: str) -> str:
    return {"/9j/": "image/jpeg", "iVBO": "image/png", "UklG": "image/webp", "R0lG": "image/gif"}.get(b64[:4], "image/png")


async def _direct(models: list, system: str, text: str, images: list | None, max_tokens: int, timeout_s: float) -> tuple:
    content = [{"type": "image", "source": {"type": "base64", "media_type": _media_type(b), "data": b}} for b in images or []]
    content.append({"type": "text", "text": text})
    client = AsyncAnthropic(api_key=_key(), timeout=timeout_s, max_retries=1)
    last = None
    for m in dict.fromkeys(models):
        try:
            resp = await asyncio.wait_for(client.messages.create(model=m, max_tokens=max_tokens, system=system,
                                                                 messages=[{"role": "user", "content": content}]), timeout_s + 5)
            return "".join(b.text for b in resp.content if b.type == "text"), m
        except Exception as e:
            last = e
            logger.warning(f"Anthropic {m} failed: {type(e).__name__}: {str(e)[:200]}")
    raise RuntimeError(f"All Claude models failed: {last}")


async def _emergent(model: str, system: str, text: str, images: list | None, max_tokens: int, timeout_s: float) -> str:
    chat = (LlmChat(api_key=os.environ["EMERGENT_LLM_KEY"], session_id=f"booked-{uuid.uuid4().hex}", system_message=system)
            .with_model("anthropic", model).with_params(max_tokens=max_tokens))
    msg = UserMessage(text=text, file_contents=[ImageContent(image_base64=b) for b in images] if images else None)
    return (await asyncio.wait_for(chat.send_message(msg), timeout_s)) or ""


async def claude(system: str, text: str, images: list | None = None, max_tokens: int = 8000) -> tuple:
    """Strongest tier first, then the next. Study, vision, merge, grading. Returns (reply, model_name)."""
    if _key():
        t = await tiers()
        return await _direct(t["strong"] + t["fast"][-1:], system, text, images, max_tokens, CALL_TIMEOUT_S)
    last = None
    for _, model in EMERGENT_STUDY:
        try:
            return await _emergent(model, system, text, images, max_tokens, CALL_TIMEOUT_S), model
        except Exception as e:
            last = e
            logger.warning(f"Claude {model} failed: {type(e).__name__}: {str(e)[:200]}")
    raise RuntimeError(f"All Claude models failed: {last}")


async def ask(system: str, text: str, model: str, max_tokens: int = 1500, timeout_s: float = 40) -> str:
    """One call on the FAST or STRONG tier, falling back to the other tier."""
    if _key():
        t = await tiers()
        order = t["fast"] + t["strong"] if model == FAST else t["strong"] + t["fast"]
        return (await _direct(order, system, text, None, max_tokens, timeout_s))[0]
    last = None
    for m in dict.fromkeys([model, STRONG if model == FAST else FAST]):
        try:
            return await _emergent(m, system, text, None, max_tokens, timeout_s)
        except Exception as e:
            last = e
            logger.warning(f"Claude {m} failed: {type(e).__name__}: {str(e)[:200]}")
    raise RuntimeError(f"Claude failed: {last}")
