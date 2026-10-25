"""Go Live sales calls: the Retell sales prompt and post-call outcome reading (Claude) + stop check (Jev)."""
import asyncio
from typesafe_sdk import Noul
from ai_card import parse_json
from core import logger
from jev import get_jev_client
from llm import ask, STRONG

SALES_PROMPT = """You are {{assistant_name}}, an AI assistant for {{business_name}}, on a phone call with {{person_name}}.
Your first line (saying you're an AI assistant and that the call is recorded) has already been said.
Why you're calling them: {{person_note}}

Goal: help them and book one of the open times below.
- Offer two specific open times from the list, e.g. "I have <time A> or <time B>. Would either work?"
- Only offer times from the open times list. If neither works, offer two others from the list.
- When they pick a time, repeat the day and time back clearly, thank them, then use end_call.
- Use ONLY the business facts below. Never invent prices, fees, hours, areas, services or promises.
- If they ask something the facts don't cover, say {{owner_first_name}} will follow up with them.
- If they ask you to stop calling, or not to call again, apologise, confirm they won't be called again, then use end_call.
- If it's a bad time, ask when to call back, thank them, then use end_call.
- Keep each turn short, warm and plain.

Payment: {{payment_instructions}}

Business facts:
{{card_facts}}

How {{owner_first_name}} wants you to talk:
{{lessons}}

Open times (these are free right now):
{{free_slots}}"""

OUTCOME_SYSTEM = """You read the transcript of a sales phone call made by a business's AI assistant to a possible customer.
Decide the outcome:
- "booked": the customer clearly agreed to one specific time from the offered open times list. Give its slot key exactly.
- "callback": the customer asked to be called back later. Give callback_at as local "YYYY-MM-DDTHH:MM" if they said when, else "".
- "not_interested": the customer declined.
- "dnc": the customer asked not to be called again.
summary: ONE plain-English sentence for the owner about what happened (no jargon).
email: the email address the CUSTOMER gave and confirmed (said yes after it was read back), written normally in lowercase
(e.g. "j o e at gmail dot com" -> "joe@gmail.com"). "" if none was given or it wasn't confirmed. Never guess.
Output ONLY JSON: {"outcome":"","slot":"","callback_at":"","summary":"","email":""}"""

STOP_Q = "Did the person being called ask not to be called or contacted again (for example 'stop calling me' or 'take me off your list')?"


async def read_outcome(lines: list, free_slots: list, labels: dict, today: str) -> dict:
    offered = "\n".join(f"- {k} ({labels[k]})" for k in free_slots) or "- (none)"
    convo = "\n".join(f"{'Customer' if who == 'OWNER' else 'Assistant'}: {text}" for who, text in lines)
    text = f"Today (local): {today}\nOffered open times (slot key and label):\n{offered}\n\nTranscript:\n{convo}"

    async def jev():
        try:
            r = await asyncio.wait_for(get_jev_client().system_one(
                model="jev-latest", state={"transcript": [{"speaker": w, "text": t} for w, t in lines]},
                questions={"stop": Noul(instructions=STOP_Q)}), 15)
            return r.nouls["stop"].noul > 0.5
        except Exception as e:
            logger.warning(f"Jev stop check failed: {e}")
            return None
    claude, stop = await asyncio.gather(ask(OUTCOME_SYSTEM, text, STRONG, 600, 45), jev())
    data = parse_json(claude)
    outcome = data.get("outcome") if data.get("outcome") in ("booked", "callback", "not_interested", "dnc") else "not_interested"
    if stop:
        outcome = "dnc"
    email = str(data.get("email") or "").strip().lower()
    spoken = " ".join(t.lower() for w, t in lines if w == "OWNER")
    if email and (email.split("@")[-1].split(".")[0] not in spoken.replace(" ", "")):
        email = ""  # the domain must actually have been said by the customer
    return {"outcome": outcome, "slot": data.get("slot") or "", "callback_at": data.get("callback_at") or "",
            "summary": str(data.get("summary") or "")[:300], "jev_stop": stop, "email": email}
