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
