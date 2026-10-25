"""What kind of business this is (Claude), and which standard topics apply, so teaching calls only ask questions that fit."""
import re
import hashlib
from ai_card import parse_json
from card_store import get_card, mutate_card
from llm import ask, FAST
from core import logger

TOPICS = {"service_area": "a service area (places they travel to or serve in person)",
          "emergency": "emergency or after-hours jobs",
          "fees": "visit, call-out or diagnostic fees",
          "hours": "opening or working hours",
          "prices": "prices for specific services or products",
          "warranty": "guarantees, warranties or satisfaction promises on work"}
SYSTEM = """Classify a business from its business card. Decide which customer topics make sense to ask the owner about.
Topics:
""" + "\n".join(f"- {k}: {v}" for k, v in TOPICS.items()) + """
Mark a topic false ONLY when it clearly makes no sense for this kind of business (e.g. a service area or emergency jobs for
software sold online; emergency jobs for a hair salon). Guarantees, hours and prices almost always apply. When unsure, true.
Output ONLY JSON: {"type":"short plain business type","applies":{"service_area":true,"emergency":true,"fees":true,"hours":true,"prices":true,"warranty":true}}"""
_CONTACT = re.compile(r"\b(contact|phone|e-?mail|reach)\b", re.I)
_EMERGENCY = re.compile(r"emergenc|after[- ]hours", re.I)


def topic_of(section: str, label: str, text: str = "") -> str | None:
    if section == "fees":
        return "emergency" if _EMERGENCY.search(f"{label} {text}") else "fees"
    return section if section in TOPICS else None


def applies(card: dict, topic: str | None) -> bool:
    return topic is None or (card.get("business_kind") or {}).get("applies", {}).get(topic, True)


def _fp(card: dict, name: str) -> str:
    rows = sorted(f"{f['section']}|{f['label']}|{f['value']}" for f in card["facts"] if f["section"] in ("services", "other", "faqs", "tone"))
    return hashlib.sha256((name + "\n" + "\n".join(rows)).encode()).hexdigest()[:16]


async def ensure(owner_id: str, business: dict) -> dict:
    """Card with business_kind set for its current services; non-applicable Missing items dropped; contact Missing items re-sectioned."""
    card = await get_card(owner_id, business["business_id"])
    fp = _fp(card, business.get("business_name") or "")
    kind = card.get("business_kind")
    if not kind or kind.get("fp") != fp:
        facts = "\n".join(f"- {f['section']} / {f['label']}: {f['value']}" for f in card["facts"]) or "- (none)"
        try:
            data = parse_json(await ask(SYSTEM, f"Business name: {business.get('business_name')}\nCard:\n{facts}\n\nReturn the JSON now.", FAST, 300, 30))
            kind = {"type": str(data.get("type") or "")[:80], "fp": fp,
                    "applies": {k: bool((data.get("applies") or {}).get(k, True)) for k in TOPICS}}
        except Exception as e:
            logger.warning(f"Business type check failed for {owner_id}: {type(e).__name__}: {e}")
            return card
    def fn(c):
        c["business_kind"] = kind
        for m in c["missing"]:
            if m["section"] == "other" and _CONTACT.search(f"{m['label']} {m['text']}"):
                m["section"] = "contact"
        c["missing"] = [m for m in c["missing"] if applies(c, topic_of(m["section"], m["label"], m["text"]))]
    card, _ = await mutate_card(owner_id, business["business_id"], fn, unconfirm=False)
    return card
