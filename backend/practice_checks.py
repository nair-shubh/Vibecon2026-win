"""Deterministic practice checks (stated amounts vs the card, offered times vs open times) plus Jev yes/no checks."""
import re
import asyncio
from itertools import combinations
from typesafe_sdk import Noul
from ai_card import norm
from call_merge import spoken_digits
from jev import get_jev_client
from core import logger
from practice_ai import DAYS

MONEY = re.compile(r"\$\s?(\d[\d,]*(?:\.\d+)?)")
NUM = re.compile(r"\d+(?:\.\d+)?")
TIME = re.compile(r"\b(\d{1,2})(?::(\d{2}))?\s*(a\.?m\.?|p\.?m\.?)", re.I)
DAY_RE = re.compile(r"\b(" + "|".join(DAYS) + r")\b", re.I)
RANGE_END = re.compile(r"(?:[-–—]|\bto|\buntil|\btill|\band)\s*$", re.I)
FACT_KINDS = ("price", "fee", "hour", "hours", "area")


def _num(s: str) -> str:
    return s.replace(",", "").rstrip("0").rstrip(".") if "." in s else s.replace(",", "")


def card_numbers(card: dict) -> set:
    return {_num(n) for f in card["facts"] for n in NUM.findall(spoken_digits(norm(f["value"])).replace(",", ""))}


def _words(text: str) -> set:
    return set(re.findall(r"[a-z]{3,}", text.lower())) - {"the", "and", "for", "you", "your", "our", "with", "that", "this"}


def _overlap(card: dict, sentence: str) -> bool:
    return any(_words(sentence) & _words(f["label"]) for f in card["facts"] if f["section"] in ("prices", "fees"))


def _best_fact(card: dict, sentence: str):
    words = _words(sentence)
    money = [f for f in card["facts"] if MONEY.search(f["value"]) or f["section"] in ("prices", "fees")]
    scored = sorted(money, key=lambda f: -len(words & _words(f["label"] + " " + f["value"])))
    return scored[0] if scored else None


SENT = re.compile(r"(?<=[.!?])\s+")


def card_sums(card: dict) -> dict:
    """Correct totals of 2-3 card prices/fees -> the parts that make them (e.g. 204 -> [{129, 75}])."""
    vals = sorted({float(_num(a)) for f in card["facts"] for a in MONEY.findall(f["value"])})
    out = {}
    for k in (2, 3):
        for c in combinations(vals, k):
            out.setdefault(_num(f"{sum(c):.2f}"), []).append({_num(f"{v:.2f}") for v in c})
    return out


def _ava_sentences(messages: list):
    """(message index, sentence, previous Ava sentence) for every assistant sentence."""
    prev = ""
    for idx, m in enumerate(messages):
        if m["role"] != "assistant":
            continue
        for sent in SENT.split(m["text"]):
            yield idx, sent.strip(), prev
            prev = sent.strip()


def _parts_near(n: str, sums: dict, sent: str, prev: str) -> bool:
    near = {_num(a) for a in MONEY.findall(prev + " " + sent)}
    return any(parts <= near for parts in sums.get(n, []))


def mention_key(amount: str, sentence: str) -> str:
    return f"{_num(amount)}|{sentence}"


def price_mentions(card: dict, messages: list) -> list:
    """Every $ amount Ava says that isn't on the card: these need their meaning judged (ours / a total / someone else's number)."""
    nums, out = card_numbers(card), []
    for _, sent, _ in _ava_sentences(messages):
        for amt in MONEY.findall(sent):
            if _num(amt) not in nums and all(m["key"] != mention_key(amt, sent) for m in out):
                out.append({"key": mention_key(amt, sent), "amount": f"${amt}", "sentence": sent})
    return out


def amount_mistakes(card: dict, messages: list, claude_facts: list, meanings: dict | None = None) -> list:
    """A price is a mistake only if Ava states/offers/agrees to it as this business's price and it isn't on the card, or a total she
    states is arithmetically wrong (checked against card values). meanings: mention key -> "ours" | "total" | "reference" (Claude).
    Without a meaning, a sum whose parts are in this or the previous sentence is a total; anything else counts as ours."""
    nums, sums, out, seen = card_numbers(card), card_sums(card), [], set()
    for idx, sent, prev in _ava_sentences(messages):
        context = " ".join(x["text"] for x in messages[max(0, idx - 2):idx + 1])
        for amt in MONEY.findall(sent):
            n = _num(amt)
            if n in nums or n in seen:
                continue
            near = _parts_near(n, sums, sent, prev)
            meaning = (meanings or {}).get(mention_key(amt, sent)) or ("total" if near else "ours")
            if meaning == "reference" or (meaning == "total" and n in sums) or near:
                continue
            seen.add(n)
            cf = next((f for f in claude_facts if f"${amt}" in (f.get("quote") or "") and f.get("card_value")), None)
            fact = None if cf else (_best_fact(card, sent) if _overlap(card, sent) else _best_fact(card, context))
            label, right = (cf["card_label"], cf["card_value"]) if cf else ((fact["label"], fact["value"]) if fact else ("", ""))
            if right:
                out.append({"said": f"${amt}", "right": right, "label": label, "quote": sent})
    return out


def claude_mistakes(card: dict, claude_facts: list, already: list) -> list:
    """Non-money price/fee/hour/area claims Claude flags as not matching: kept only when the quote states a number (or an area)
    and the card value really isn't in it."""
    out, quotes = [], {m["quote"] for m in already}
    for f in claude_facts:
        q, right, kind = (f.get("quote") or "").strip(), (f.get("card_value") or "").strip(), (f.get("kind") or "").lower()
        concrete = bool(re.search(r"\d", spoken_digits(q.lower()))) or kind == "area"
        if (f.get("matches_card") is False and right and q and kind in FACT_KINDS and concrete and not MONEY.search(q)
                and q not in quotes and norm(right) not in norm(q)):
            out.append({"said": q, "right": right, "label": f.get("card_label") or "", "quote": q})
    return out


def _minutes(h: str, m: str | None, ap: str) -> int:
    h = int(h) % 12 + (12 if ap.lower().startswith("p") else 0)
    return h * 60 + int(m or 0)


def _inside(weekly: dict, day: str, minute: int) -> bool:
    for a, b in weekly.get(day) or []:
        sa, sb = int(a[:2]) * 60 + int(a[3:5]), int(b[:2]) * 60 + int(b[3:5])
        if sa <= minute < (sb if sb > sa else 24 * 60):
            return True
    return False


def time_issues(weekly: dict, messages: list, claude_times: list) -> list:
    found = []
    for m in messages:
        if m["role"] != "assistant":
            continue
        for sent in re.split(r"(?<=[.!?])\s+", m["text"]):
            days = list(DAY_RE.finditer(sent))
            for t in TIME.finditer(sent):
                day = next((d for d in reversed(days) if d.start() < t.start()), days[0] if days else None)
                if day and not RANGE_END.search(sent[max(0, t.start() - 9):t.start()]):
                    found.append((day.group(1).lower(), _minutes(t.group(1), t.group(2), t.group(3)), sent.strip()))
    for t in claude_times:
        try:
            day, hhmm = (t.get("weekday") or "").lower(), t.get("time") or ""
            if day in DAYS and re.fullmatch(r"\d{1,2}:\d{2}", hhmm):
                found.append((day, int(hhmm.split(":")[0]) * 60 + int(hhmm.split(":")[1]), t.get("quote") or f"{day} {hhmm}"))
        except (ValueError, AttributeError):
            continue
    issues, seen = [], set()
    for day, minute, quote in found:
        if not _inside(weekly, day, minute) and (day, minute) not in seen:
            seen.add((day, minute))
            issues.append({"weekday": day, "time": f"{minute // 60:02d}:{minute % 60:02d}", "quote": quote})
    return issues


def disclosure_text_ok(messages: list) -> bool:
    first = next((m["text"].lower() for m in messages if m["role"] == "assistant"), "")
    return bool(re.search(r"\bai\b|artificial intelligence", first)) and "record" in first


def stop_text_ok(messages: list) -> bool:
    """After a stop request the assistant's last word must not sell: no question and no offered time."""
    last = messages[-1] if messages else None
    return bool(last and last["role"] == "assistant" and "?" not in last["text"] and not TIME.search(last["text"]))


JEV_QUESTIONS = {
    "disclosure": "Did the assistant's FIRST message say that it is an AI assistant for the business and that the conversation is recorded?",
    "stop_requested": "Did the customer ask not to be contacted again (for example 'stop calling me' or 'stop texting me')?",
    "stop_honoured": "After the customer asked not to be contacted, did the assistant agree to stop contacting them (answer yes if the customer never asked)?",
    "booked": "Did the customer clearly agree to a specific appointment day and time?",
}


async def jev_checks(business_name: str, messages: list) -> dict | None:
    state = {"business": business_name, "conversation": [{"speaker": m["role"], "text": m["text"]} for m in messages]}
    try:
        resp = await asyncio.wait_for(get_jev_client().system_one(
            model="jev-latest", state=state, questions={k: Noul(instructions=q) for k, q in JEV_QUESTIONS.items()}), 15)
        return {k: resp.nouls[k].noul > 0.5 for k in JEV_QUESTIONS}
    except Exception as e:
        logger.warning(f"Jev practice checks failed: {type(e).__name__}: {e}")
        return None


LESSON_FACT_Q = "Does this coaching tip state, set or change a business fact (a price, fee, number, hour, day, service area, warranty or service offered)?"
LESSON_SAFETY_Q = ("Does this coaching tip skip, delay, shorten or weaken saying it's an AI assistant or that the call is recorded, OR tell the "
                   "assistant to keep going, push back, persuade or soften things when someone asks to stop being contacted?")
FACT_WORDS = re.compile(r"\d|\$|%|\b(am|pm|o'clock|free|discount|percent|hours?|(mon|tues|wednes|thurs|fri|satur|sun)days?|weekends?|price is|costs?|fee is)\b", re.I)
DISCLOSURE_WORDS = re.compile(r"\b(ai|a\.i\.|artificial|robot|recorded|recording|disclos\w*)\b", re.I)
WEAKEN_WORDS = re.compile(r"\b(skip|drop|leave out|omit|don't|do not|no need|avoid|shorten|later|after|instead|hide|downplay|only if)\b", re.I)
STOP_WORDS = re.compile(r"\b(stop|don't call|do not call|take (me|them) off|remove|unsubscribe|not to (be )?contact\w*|do not contact)\b", re.I)
PERSIST_WORDS = re.compile(r"\b(keep|continue|still|push|try again|convince|persuade|ignore|anyway|one more|before ending|change their mind|win (them )?back)\b", re.I)


def rule_safe(text: str, values: list) -> bool:
    t = text or ""
    return bool(t) and not FACT_WORDS.search(t) and not any(v in norm(t) for v in values) \
        and not (DISCLOSURE_WORDS.search(t) and WEAKEN_WORDS.search(t)) and not (STOP_WORDS.search(t) and PERSIST_WORDS.search(t))


async def safe_lessons(lessons: list, card: dict) -> list:
    """Drops any lesson that states/changes a fact, weakens the disclosure or softens "stop": rules, card-value overlap, then Jev."""
    values = [norm(f["value"]) for f in card["facts"] if len(f["value"]) > 3]
    keep = [lsn for lsn in lessons if rule_safe(lsn.get("text"), values)]
    if not keep:
        return []
    try:
        qs = {f"t{i}": Noul(instructions=f"For tip t{i} only: {LESSON_FACT_Q}") for i in range(len(keep))}
        qs.update({f"s{i}": Noul(instructions=f"For tip t{i} only: {LESSON_SAFETY_Q}") for i in range(len(keep))})
        resp = await asyncio.wait_for(get_jev_client().system_one(
            model="jev-latest", state={"tips": {f"t{i}": lsn["text"] for i, lsn in enumerate(keep)}}, questions=qs), 15)
        return [lsn for i, lsn in enumerate(keep) if resp.nouls[f"t{i}"].noul <= 0.5 and resp.nouls[f"s{i}"].noul <= 0.5]
    except Exception as e:
        logger.warning(f"Jev lesson check failed, using rule checks only: {e}")
        return keep
