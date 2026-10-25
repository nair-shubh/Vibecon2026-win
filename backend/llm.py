import os
import uuid
import asyncio
from emergentintegrations.llm.chat import LlmChat, UserMessage, ImageContent
from core import logger

MODELS = [("anthropic", "claude-opus-5-5"), ("anthropic", "claude-sonnet-5-5")]
CALL_TIMEOUT_S = 150


async def claude(system: str, text: str, images: list | None = None, max_tokens: int = 8000) -> tuple:
    """Strongest available Claude first, then fallback. Returns (reply, model_name)."""
    last = None
    for provider, model in MODELS:
        chat = (LlmChat(api_key=os.environ["EMERGENT_LLM_KEY"], session_id=f"study-{uuid.uuid4().hex}",
                        system_message=system).with_model(provider, model).with_params(max_tokens=max_tokens))
        msg = UserMessage(text=text, file_contents=[ImageContent(image_base64=b) for b in images] if images else None)
        try:
            reply = await asyncio.wait_for(chat.send_message(msg), CALL_TIMEOUT_S)
            return reply or "", model
        except Exception as e:
            last = e
            logger.warning(f"Claude {model} failed: {type(e).__name__}: {str(e)[:200]}")
    raise RuntimeError(f"All Claude models failed: {last}")


FAST = "claude-haiku-4-5-20251001"
STRONG = "claude-sonnet-5-5"


async def ask(system: str, text: str, model: str, max_tokens: int = 1500, timeout_s: float = 40) -> str:
    """One Claude call on the given model, falling back to the other practice model once."""
    last = None
    for m in dict.fromkeys([model, STRONG if model == FAST else FAST]):
        chat = (LlmChat(api_key=os.environ["EMERGENT_LLM_KEY"], session_id=f"practice-{uuid.uuid4().hex}",
                        system_message=system).with_model("anthropic", m).with_params(max_tokens=max_tokens))
        try:
            return (await asyncio.wait_for(chat.send_message(UserMessage(text=text)), timeout_s)) or ""
        except Exception as e:
            last = e
            logger.warning(f"Claude {m} failed: {type(e).__name__}: {str(e)[:200]}")
    raise RuntimeError(f"Claude failed: {last}")
