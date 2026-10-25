import re
import json
import unicodedata
from llm import claude

SECTIONS = [("services", "Services"), ("prices", "Prices"), ("service_area", "Service area"), ("hours", "Hours"),
            ("fees", "Fees"), ("warranty", "Warranty"), ("contact", "Contact"), ("faqs", "FAQs"), ("tone", "Tone"), ("other", "Other facts")]
SECTION_IDS = [s for s, _ in SECTIONS]
SOURCE_CAP = 12_000
TOTAL_CAP = 90_000

SYSTEM = f"""You read a small service business's own website pages and documents and extract facts for a business card
that an AI phone assistant will use when talking to that business's customers.

Hard rules:
- Use ONLY facts explicitly stated in the sources. Never guess, infer, generalize, convert, total up, or add any fact,
  price, area, hour, guarantee or promise that is not written in a source.
- Every fact needs "evidence_quote": an exact, verbatim, contiguous copy (8-200 characters) of the source text that states
  the fact, and "source_id": the id of the one source that quote comes from. Copy the quote character for character.
- "value" must say only what the quote says (prices exactly as written).
- If different sources (or pages) give different values for the same thing (for example two different prices for the same
  service or fee), do NOT put them in facts. Put them in "conflicts" with one option per value, each with its own quote.
- Section ids: {", ".join(SECTION_IDS)}.
  services = what the business does; prices = prices of specific services or products; service_area = places served;
  hours = opening/working hours and availability; fees = visit / call-out / diagnostic fees, after-hours or emergency fees,
  cancellation or other fees; warranty = guarantees and warranties; faqs = questions and answers (label = question,
  value = answer); tone = how the business describes its own style or values; contact = phone, email, contact page, address;
  other = other useful facts (licensing, payment methods, booking rules, years in business).
- "label" is a short name (2-6 words), "value" is short (under 200 characters). Facts with the same section and label
  are treated as the same item, so give each distinct item its own specific label (e.g. the service or fee name), and use
  the same label for the same item across sources.
- "missing": important things a customer would ask about that no source states, e.g. no service area, no hours, no visit
  fee, no after-hours or emergency fee, no prices, no warranty. Each: section, label, text (like "No service area listed").
- Output ONLY one JSON object, no prose, no markdown:
{{"facts":[{{"section":"","label":"","value":"","source_id":"","evidence_quote":""}}],
 "conflicts":[{{"section":"","label":"","options":[{{"value":"","source_id":"","evidence_quote":""}}]}}],
 "missing":[{{"section":"","label":"","text":""}}]}}"""


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s or "").lower()
    s = s.translate(str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-",
                                   "\u2014": "-", "\u00a0": " "}))
    return re.sub(r"\s+", " ", s).strip()


def build_prompt(sources: list, business_name: str) -> str:
    budget, parts = TOTAL_CAP, []
    for s in sources:
        text = s["text"][:min(SOURCE_CAP, max(budget, 0))]
        budget -= len(text)
        if text:
            parts.append(f'<source id="{s["sid"]}" type="{s["source_type"]}" ref="{s["source_ref"]}">\n{text}\n</source>')
    return f"Business name: {business_name or 'unknown'}\n\n" + "\n\n".join(parts) + "\n\nReturn the JSON object now."


def parse_json(reply: str) -> dict:
    m = re.search(r"\{.*\}", reply or "", re.S)
    if not m:
        raise ValueError("no JSON in reply")
    return json.loads(m.group(0))


def grounded(item: dict, by_sid: dict) -> dict | None:
    """Keeps an AI item only if its quote is really in the named source and its numbers are in the quote."""
    src = by_sid.get(str(item.get("source_id", "")))
    quote, value = str(item.get("evidence_quote") or "").strip(), str(item.get("value") or "").strip()[:300]
    if not src or len(norm(quote)) < 4 or not value or norm(quote) not in src["norm"]:
        return None
    if any(n not in norm(quote) for n in re.findall(r"\d+(?:[.,]\d+)?", norm(value))):
        return None
    return {"value": value, "source_type": src["source_type"], "source_ref": src["source_ref"], "evidence_quote": quote[:300]}


def _section(s) -> str | None:
    return s if s in SECTION_IDS else None


async def extract_card(sources: list, business_name: str) -> dict:
    """Returns {"facts", "conflicts", "missing", "dropped", "model"}; all items grounded server-side."""
    if not sources:
        return {"facts": [], "conflicts": [], "missing": [], "dropped": 0, "model": None}
    by_sid = {s["sid"]: {**s, "norm": norm(s["text"])} for s in sources}
    reply, model = await claude(SYSTEM, build_prompt(sources, business_name), max_tokens=12000)
    data = parse_json(reply)
    facts, conflicts, dropped = [], [], 0
    for f in data.get("facts") or []:
        g, sec = grounded(f, by_sid), _section(f.get("section"))
        if g and sec and str(f.get("label") or "").strip():
            facts.append({"section": sec, "label": str(f["label"]).strip()[:80], **g})
        else:
            dropped += 1
    for c in data.get("conflicts") or []:
        sec = _section(c.get("section"))
        opts = [g for g in (grounded(o, by_sid) for o in c.get("options") or []) if g]
        dropped += len(c.get("options") or []) - len(opts)
        if sec and opts and str(c.get("label") or "").strip():
            conflicts.append({"section": sec, "label": str(c["label"]).strip()[:80], "options": opts})
    missing = [{"section": m["section"], "label": str(m.get("label") or "").strip()[:80], "text": str(m.get("text") or "").strip()[:160]}
               for m in data.get("missing") or [] if _section(m.get("section")) and str(m.get("text") or "").strip()]
    return {"facts": facts, "conflicts": conflicts, "missing": missing, "dropped": dropped, "model": model}
