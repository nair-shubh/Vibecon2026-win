"""llm.py routing: ANTHROPIC_API_KEY -> Anthropic SDK with tier fallback; missing/empty -> Emergent key. No network calls."""
import asyncio
import sys

sys.path.insert(0, "/app/backend")
import llm  # noqa: E402


def _patch(monkeypatch, key):
    calls = []
    monkeypatch.setenv("ANTHROPIC_API_KEY", key)
    monkeypatch.setattr(llm, "_tiers", {"strong": ["opus-x", "sonnet-x"], "fast": ["haiku-x", "sonnet-x"]})

    async def direct(models, *a):
        calls.append(("direct", list(dict.fromkeys(models))))
        return "ok", models[0]

    async def emergent(model, *a):
        calls.append(("emergent", model))
        return "ok"
    monkeypatch.setattr(llm, "_direct", direct)
    monkeypatch.setattr(llm, "_emergent", emergent)
    return calls


def test_key_set_uses_anthropic_tiers(monkeypatch):
    calls = _patch(monkeypatch, "sk-test")
    asyncio.run(llm.claude("s", "t"))
    asyncio.run(llm.ask("s", "t", llm.FAST))
    asyncio.run(llm.ask("s", "t", llm.STRONG))
    assert calls == [("direct", ["opus-x", "sonnet-x"]), ("direct", ["haiku-x", "sonnet-x", "opus-x"]), ("direct", ["opus-x", "sonnet-x", "haiku-x"])]


def test_empty_key_falls_back_to_emergent(monkeypatch):
    calls = _patch(monkeypatch, "  ")
    asyncio.run(llm.claude("s", "t"))
    asyncio.run(llm.ask("s", "t", llm.FAST))
    assert calls == [("emergent", "claude-opus-5-5"), ("emergent", llm.FAST)]


def test_image_media_types():
    assert llm._media_type("/9j/abc") == "image/jpeg" and llm._media_type("iVBORw0") == "image/png" and llm._media_type("UklGRx") == "image/webp"
