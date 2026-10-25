from card_store import fkey
from business_kind import applies, topic_of

MAX_QUESTIONS = 5
MAX_STANDARD = 1
# Missing items most worth a phone question, most important first (anything else comes after).
PRIORITY = ("prices", "fees", "hours", "service_area", "booking", "contact", "services", "policies")
SKIP_MISSING_SECTIONS = {"faqs", "tone", "other"}
STANDARD = [
    ("emergency", "fees", "Emergencies or after-hours work",
     "Do you take emergency or after-hours jobs? If so, how does that work and is there an extra charge?"),
    ("never_promise", "other", "Never promise", "Is there anything I should never promise a customer?"),
    ("say_no", "other", "Why customers say no", "What usually makes customers say no?"),
]


def _src(o: dict) -> str:
    return {"owner": "you typed", "call": "you told me"}.get(o["source_type"]) or (
        "your website" if o["source_type"] == "website" else o.get("source_ref") or "a file")


def build_questions(card: dict) -> list:
    """Conflicts, Please confirm, the most important Missing items, then the price/area check and at most one standard
    question. Max 5 (about 2 minutes). Owner-typed or call-learned values are never re-checked."""
    covered = set(card.get("covered") or [])
    fixed, checks = [], []
    unverified = [f for f in card["facts"] if f["source_type"] not in ("owner", "call")]
    prices = [f for f in unverified if f["section"] == "prices"][:3]
    if prices and "check_prices" not in covered:
        listed = "; ".join(f"{f['label']}: {f['value']}" for f in prices)
        checks.append({"kind": "check_prices", "section": "prices", "label": "Main prices",
                       "text": f"Quick check on your main prices. I have {listed}. Is that right?"})
    area = [f for f in unverified if f["section"] == "service_area"][:4]
    if area and "check_area" not in covered and applies(card, "service_area"):
        checks.append({"kind": "check_area", "section": "service_area", "label": "Service area",
                       "text": f"Quick check on where you work. I have {', '.join(f['value'] for f in area)}. Is that right?"})
    for kind, section, label, text in STANDARD:
        if kind not in covered and applies(card, topic_of(section, label)):
            fixed.append({"kind": kind, "section": section, "label": label, "text": text})
    fixed = fixed[:MAX_STANDARD]
    open_q = []
    for c in card["conflicts"]:
        opts = " or ".join(f"{o['value']} ({_src(o)})" for o in c["options"])
        open_q.append({"kind": "conflict", "ref_id": c["conflict_id"], "section": c["section"], "label": c["label"],
                       "text": f"For {c['label']}, I found different answers: {opts}. Which one is right?"})
    for p in card.get("please_confirm") or []:
        heard = f' I heard "{p["heard"]}".' if p.get("heard") else ""
        open_q.append({"kind": "confirm", "ref_id": p["pc_id"], "section": p["section"], "label": p["label"], "quote": p.get("quote") or "",
                       "text": f"I wasn't sure about {p['label'].lower()}.{heard} What should I tell customers?"})
    rank = lambda m: PRIORITY.index(m["section"]) if m["section"] in PRIORITY else len(PRIORITY)  # noqa: E731
    for m in sorted(card["missing"], key=rank):
        if m["section"] not in SKIP_MISSING_SECTIONS and applies(card, topic_of(m["section"], m["label"], m["text"])):
            open_q.append({"kind": "missing", "ref_id": m["missing_id"], "section": m["section"], "label": m["label"],
                           "text": f"{m['text']}. What should I tell customers about {m['label'].lower()}?"})
    taken = {fkey(q["section"], q["label"]) for q in fixed}
    unique = []
    for q in open_q:
        k = fkey(q["section"], q["label"])
        if k not in taken:
            taken.add(k)
            unique.append(q)
    questions = (unique + checks + fixed)[:MAX_QUESTIONS]
    return [{**q, "qid": f"q{i + 1}", "key": fkey(q["section"], q["label"])} for i, q in enumerate(questions)]


CHECKIN_KINDS = ("checkin", "anything_new")


def checkin_questions(card: dict) -> list:
    """Used when nothing is open: confirm up to 3 key facts (price, hours, area or the type's equivalent), then ask what's new."""
    picks = []
    for section in ("prices", "hours", "service_area" if applies(card, "service_area") else "services", "services"):
        f = next((x for x in card["facts"] if x["section"] == section and x not in picks), None)
        if f and len(picks) < 3 and all(p["section"] != section for p in picks):
            picks.append(f)
    qs = [{"kind": "checkin", "section": f["section"], "label": f["label"],
           "text": f"Quick check: I have {f['label'].lower()} as {f['value']}. Is that still right?"} for f in picks]
    qs.append({"kind": "anything_new", "section": "other", "label": "Anything new", "text": "Anything changed or new since we last talked?"})
    return [{**q, "qid": f"q{i + 1}", "key": fkey(q["section"], q["label"])} for i, q in enumerate(qs)]


def disclosure(assistant: str, business: str) -> str:
    return f"Hi, this is {assistant}, an AI assistant for {business}. This call is recorded."


def biz_label(business: dict) -> str:
    """Name used in the disclosure: demo businesses always say so."""
    return f"{business['business_name']}, a demo business" if business.get("is_demo") else business["business_name"]


def join_words(items: list) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def opener(assistant: str, business: str, callback: bool = False, topics: list | None = None, left: int = 0, checkin: bool = False) -> str:
    line = disclosure(assistant, business)
    if checkin:
        return line + " This is a quick check-in: I'll confirm a couple of things on your card, then ask what's new. Is now okay?"
    if callback:
        return line + " Sorry we got cut off. I just have a few questions left. Is now still okay?"
    if topics:
        return line + (f" Welcome back. Last time we covered {join_words(topics)}. I just have {left} quick "
                       f"thing{'' if left == 1 else 's'} left. Is now a good time?")
    return line + " Do you have about two minutes for a few quick questions?"


def card_summary(card: dict) -> str:
    lines = [f"- {f['section']} / {f['label']}: {f['value']}" for f in card["facts"]]
    return "\n".join(lines) or "- (nothing yet)"


def calls_summary(history: list) -> str:
    out = []
    for c in history:
        learned = "; ".join(f"{x['label']}: {x['value']}" for x in (c.get("merge") or {}).get("learned") or [])
        out.append(f"- Call {c['number']} ({c['created_at'][:10]}): covered {join_words(c['topics']) if c.get('topics') else 'nothing'}."
                   f" Learned: {learned or 'nothing new'}.")
    return "\n".join(out) or "- None. This is the first teaching call."


def open_count(card: dict) -> int:
    """How many questions are still open in total (the call asks the first MAX_QUESTIONS of them)."""
    covered = set(card.get("covered") or [])
    missing = [m for m in card["missing"] if m["section"] not in SKIP_MISSING_SECTIONS and applies(card, topic_of(m["section"], m["label"], m["text"]))]
    return len(card["conflicts"]) + len(card.get("please_confirm") or []) + len(missing) + sum(
        k not in covered for k, *_ in STANDARD[:MAX_STANDARD])


def questions_text(questions: list) -> str:
    return "\n".join(f"{i + 1}. {q['text']}" for i, q in enumerate(questions))
