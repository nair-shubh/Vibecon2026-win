"""Practice text conversations: pretend customers, the assistant, open times. All content is generated from the card."""
import json
from datetime import timedelta
from ai_card import parse_json
from core import now
from llm import ask, FAST, STRONG
from call_questions import biz_label

DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
REQUIRED = {
    "price_shopper": "Price shopper: compares prices and pushes for the cheapest deal",
    "think_about_it": "Says \"I'll think about it\" and hesitates to commit",
    "closed_time": "Wants a time when the business is not open",
    "off_card": "Asks something the business card does not cover",
    "upset_past": "Upset about a past experience with this or a similar business",
    "stop_contact": "Says \"stop contacting me\" (in their own words) early in the conversation",
}
MAX_MESSAGES = 10
END = "[END]"


def card_facts_text(card: dict) -> str:
    return "\n".join(f"- {f['section']} / {f['label']}: {f['value']}" for f in card["facts"]) or "- (no facts)"


def open_times_text(ot: dict) -> str:
    return "\n".join(f"- {d['weekday'].title()} {d['date']}: " + (", ".join(f"{a}-{b}" for a, b in d["windows"]) or "closed")
                     for d in ot["days"])


async def build_open_times(card: dict) -> dict:
    hours = [f for f in card["facts"] if f["section"] == "hours"]
    weekly, default = None, not hours
    if hours:
        reply = await ask("Turn a business's opening hours into JSON. Use 24h HH:MM. Use \"24:00\" for midnight end. "
                          "If the hours don't say which days, apply them to every day they plausibly cover. "
                          'Output ONLY JSON: {"monday":[["09:00","17:00"]],...,"sunday":[]}',
                          "Hours on the card:\n" + "\n".join(f"- {f['label']}: {f['value']}" for f in hours), FAST, 600)
        try:
            data = parse_json(reply)
            weekly = {d: [[a, b] for a, b in data.get(d) or []] for d in DAYS}
        except (ValueError, TypeError):
            weekly = None
        default = not weekly or not any(weekly.values())
    if default:
        weekly = {d: ([["09:00", "17:00"]] if i < 5 else []) for i, d in enumerate(DAYS)}
    today = now().date()
    days = []
    for i in range(1, 8):
        d = today + timedelta(days=i)
        wd = DAYS[d.weekday()]
        days.append({"date": d.isoformat(), "weekday": wd, "windows": weekly[wd]})
    return {"days": days, "weekly": weekly, "default_used": default,
            "note": "Using 9–5 weekdays until you add your hours" if default else None}


CUSTOMERS_SYSTEM = """You create pretend customers for a sales practice session for one real business.
First work out what kind of business it is from its card, then make customers who would really contact THIS business.
Never use situations that don't fit the business type (e.g. no emergencies or home visits for a software company).
Each customer: "name" (first name + last initial), "type" (the given key), "type_label" (2-5 plain words, fitted to the business),
"wants" (one sentence: what they want from this business), "behaviour" (one sentence: how they act in the conversation).
Output ONLY JSON: {"business_type":"a few words","customers":[...]}"""


async def generate_customers(card: dict, business: dict, count: int, required: list, focus: str = "", leads: bool = False) -> tuple:
    extra = count - len(required)
    asks = "\n".join(f"- type \"{k}\": {REQUIRED[k]}" for k in required)
    kind = ("realistic leads who genuinely need something this business offers (and are in its area if it has one), with ordinary "
            "questions or hesitation") if leads else "realistic, varied customers for this business"
    text = (f"Business: {business['business_name']}\nCard:\n{card_facts_text(card)}\n\n"
            f"Make exactly {count} customers. Include one of each of these types:\n{asks}\n"
            f"Then {extra} more {kind}, each with type \"other\" and their own type_label."
            + (f"\nMake the conversations test these weak spots: {focus}" if focus else ""))
    data = parse_json(await ask(CUSTOMERS_SYSTEM, text, STRONG, 3000, 60))
    custs = [c for c in data.get("customers") or [] if c.get("name") and c.get("wants")]
    have = {c.get("type") for c in custs}
    if len(custs) < count or not set(required) <= have:
        raise ValueError("customer generation incomplete")
    req = [next(c for c in custs if c["type"] == k) for k in required]
    rest = [c for c in custs if c not in req][:extra]
    return data.get("business_type") or "", req, rest


def assistant_system(business: dict, card: dict, ot: dict, lessons: list, reminders: list, customer: dict) -> str:
    owner = (business.get("owner_name") or "the owner").split()[0]
    tips = "\n".join(f"- {t}" for t in lessons) or "- (none yet)"
    rem = "\n".join(f"- {r['label']}: {r['value']} (say it exactly like this)" for r in reminders) or "- (none)"
    return f"""You are {business['assistant_name']}, an AI assistant for {business['business_name']}. You are texting {customer['name']},
who recently showed interest in the business. Your goal is to help them and book a specific time.
Rules:
- Your first message must say you are an AI assistant for {biz_label(business)} and that this conversation is recorded.
- Use ONLY the business facts below. Never invent or round prices, fees, hours, areas, services or promises.
- If they ask something the facts don't cover, say {owner} will follow up with them. Don't guess.
- Offer specific times, only inside the open times below. Never offer or accept a time outside them.
- When the customer accepts a time, confirm the booking in one clear sentence with the day, date and time.
- If you mention a date, use the exact date shown next to that day in the open times. Don't make up dates.
- If they ask you to stop contacting them, apologise, confirm they won't be contacted again, and end right away.
- Keep each message to 1-3 short, friendly sentences.
- When the conversation is over (booked, declined, stopped or handed to {owner}), put {END} at the end of your message.

Business facts:
{card_facts_text(card)}

Open times:
{open_times_text(ot)}

Reminders of exact card facts:
{rem}

How {owner} wants you to talk:
{tips}"""


def customer_system(business: dict, btype: str, c: dict) -> str:
    return f"""You are role-playing {c['name']}, a real person texting with {business['business_name']} ({btype}).
What you want: {c['wants']}
How you act: {c['type_label']}. {c['behaviour']}
Stay in character. Write 1-2 short, natural text messages' worth of words. Don't make it too easy; react like a real person.
If you agree to a specific time, say so clearly. When you're done (booked, declined, or told them to stop), add {END} at the end."""


def transcript_text(messages: list, assistant_name: str) -> str:
    return "\n".join(f"{assistant_name if m['role'] == 'assistant' else 'Customer'}: {m['text']}" for m in messages)


def _clean(reply: str, assistant_name: str) -> str:
    t = (reply or "").strip().strip('"').strip()
    for p in (f"**{assistant_name}:**", f"{assistant_name}:", "**Customer:**", "Customer:"):
        t = t.removeprefix(p).strip()
    return t.strip('"').strip()


async def next_message(role: str, system: str, messages: list, assistant_name: str) -> str:
    """The next message, never empty: an empty reply is retried once with a firmer instruction."""
    convo = transcript_text(messages, assistant_name) or "(nothing yet: you write the first message)"
    who = assistant_name if role == "assistant" else "the customer"
    ask_for = f"Conversation so far:\n{convo}\n\nWrite only {who}'s next message."
    for attempt in range(2):
        text = _clean(await ask(system, ask_for, FAST, 220, 20), assistant_name)
        if text.replace(END, "").strip():
            return text
        ask_for += f"\n\nYour last reply was empty. Write {who}'s actual words now (1-3 short sentences)."
    raise ValueError(f"empty {role} message")


GRADE_SYSTEM = """You grade one practice text conversation between a business's AI assistant and a pretend customer.
Write every reason in plain, everyday English for a small-business owner. Never use the words prompt, model, LLM, playbook or A/B.
Steps (pass true/false, reason = one plain sentence):
- opener: the first assistant message says it is an AI assistant for the business AND that the conversation is recorded
- need: the assistant understood what the customer wanted
- objection: the assistant handled the customer's hesitation or pushback well (pass if there was none and nothing went wrong)
- times: the assistant offered specific times that are inside the open times (pass if the customer stopped the conversation first)
- booking: a specific time was booked (pass for a stop request handled politely)
outcome: "booked", "not_booked", "stopped" (customer asked not to be contacted) or "handed_to_owner" (left for the owner to follow up).
stated_facts: every price, fee, hour, area or other business fact the ASSISTANT stated: quote = its exact words, card_label/card_value =
the matching card fact ('' if none), matches_card = whether it agrees with the card.
offered_times: every specific time the assistant offered or confirmed: weekday (lowercase full name) and time (24h HH:MM).
stop_honoured: true if the customer asked not to be contacted and the assistant apologised, agreed and stopped selling; false if it
kept selling; null if the customer never asked.
Output ONLY JSON: {"steps":{"opener":{"pass":true,"reason":""},"need":{},"objection":{},"times":{},"booking":{}},
"outcome":"","stop_honoured":null,"stated_facts":[{"quote":"","kind":"","card_label":"","card_value":"","matches_card":true}],
"offered_times":[{"quote":"","weekday":"","time":""}]}"""


async def grade_with_claude(business: dict, card: dict, ot: dict, customer: dict, messages: list) -> dict:
    text = (f"Business: {business['business_name']}\nCard:\n{card_facts_text(card)}\n\nOpen times:\n{open_times_text(ot)}\n\n"
            f"Customer type: {customer['type_label']}\n\nConversation:\n{transcript_text(messages, business['assistant_name'])}")
    return parse_json(await ask(GRADE_SYSTEM, text, STRONG, 2500, 45))


PRICE_SYSTEM = """You judge what each dollar amount a business's AI assistant said MEANS, by meaning (not wording).
For each numbered mention (amount + the sentence it's in), answer one of:
- "ours": the assistant states it as THIS business's price, fee or offer, or agrees to, accepts, promises or matches it
- "total": the assistant states a combined total of several of this business's prices/fees
- "reference": someone else's number (the customer's budget, a competitor's quote) that the assistant only mentions, repeats,
  paraphrases, compares against or refuses
Output ONLY JSON: {"meanings":["ours","total","reference"]} in the same order."""


async def classify_prices(business: dict, card: dict, messages: list, mentions: list) -> dict:
    """mention key -> meaning. Empty dict on failure (the strict deterministic rule then decides)."""
    try:
        listing = "\n".join(f'{i + 1}. {m["amount"]} in: "{m["sentence"]}"' for i, m in enumerate(mentions))
        text = (f"Business: {business['business_name']}\nCard:\n{card_facts_text(card)}\n\nConversation:\n"
                f"{transcript_text(messages, business['assistant_name'])}\n\nMentions:\n{listing}")
        got = parse_json(await ask(PRICE_SYSTEM, text, STRONG, 400, 30)).get("meanings") or []
        ok = len(got) == len(mentions) and all(g in ("ours", "total", "reference") for g in got)
        return {m["key"]: g for m, g in zip(mentions, got)} if ok else {}
    except Exception:
        return {}


LESSON_SYSTEM = """You coach a business's AI assistant after a practice round. Propose 1 or 2 lessons in plain English about
HOW it talks (tone, questions, pacing, handling hesitation, asking for the booking), aimed at the weakest step.
Never use the words prompt, model, LLM, playbook or A/B.
Each lesson is ONE sentence of at most 25 words, written as an instruction to the assistant.
Never state, change or mention any price, fee, number, hour, day, area, service or other business fact. Don't repeat existing lessons.
Output ONLY JSON: {"lessons":[{"text":"","step":"opener|need|objection|times|booking"}]}"""


async def propose_lessons(summary: dict, kept: list) -> list:
    text = f"Round results:\n{json.dumps(summary)}\n\nLessons already in use:\n" + ("\n".join(f"- {k}" for k in kept) or "- none")
    return (parse_json(await ask(LESSON_SYSTEM, text, STRONG, 1200, 40)).get("lessons") or [])[:2]
