import re
from ai_card import parse_json, norm, SECTION_IDS
from card_store import mutate_card, new_fact, new_id, fkey, dismiss, _option, get_card
from llm import claude

SYSTEM = """You read a teaching conversation between an AI assistant and a business owner (or the owner's typed answers)
and turn the OWNER's answers into business card facts.
Rules:
- Use ONLY what the OWNER said (lines starting with OWNER). Ignore anything said only by the ASSISTANT, even if the owner
  did not object to it.
- Never guess, infer or add facts. Every fact needs "evidence_quote": an exact, verbatim, contiguous copy (4-200 characters)
  of ONE owner line that states the fact. Copy it character for character.
- For each question give "status": "answered" (a clear answer), "unclear" (the owner answered but it's ambiguous, unsure or
  contradictory), or "unanswered" (never asked, skipped, or the call ended first).
- For answered questions return the facts the answer states, using the question's section and label for the main fact.
  If a quick-check answer only confirms ("yes, that's right"), return no facts for it. If it corrects something, return the
  corrected facts using the same labels as listed in the question.
- For unclear questions put a very short paraphrase of the owner's words in "heard" (like "Not sure, it depends on the job"),
  put the owner's exact words in "quote", and return no facts.
- A concrete answer is "answered" even if it's unusual, short or not what you expected. For hours, any statement of when or
  how long they're open ("only open twenty hours", "24/7", "weekdays 8 to 5", "by appointment only") is answered: the
  value is the owner's meaning in plain words with digits (e.g. "Open 20 hours"). Use "unclear" only if the owner says
  they're unsure or contradicts themselves.
- If an answer changes a fact already on the card, use exactly that fact's section and label so it replaces it.
- Section ids: services, prices, service_area, hours, fees, warranty, contact, faqs, tone, other.
- contact = how customers reach the business: phone, email, contact page, address. If the owner says where contact info is
  ("email us at...", "use the contact page on our site"), that is answered: save it as a contact fact in their words.
Output ONLY JSON: {"answers":[{"qid":"q1","status":"answered","heard":"","quote":"","facts":[{"section":"","label":"","value":"","evidence_quote":""}]}]}"""

_HOURS_SIGNAL = re.compile(r"\d|\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|weekdays?|weekends?|daily|"
                           r"every day|noon|midnight|appointment|around the clock|open|closed)\b|24/7|\b[ap]\.?m\b")


def conversation(transcript_object: list) -> list:
    return [("OWNER" if t.get("role") == "user" else "ASSISTANT", (t.get("content") or "").strip())
            for t in transcript_object or [] if (t.get("content") or "").strip()]


_UNITS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
_TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
NUM_WORDS = {**{w: i for i, w in enumerate(_UNITS)}, **{w: 20 + 10 * i for i, w in enumerate(_TENS)}, "hundred": 100, "thousand": 1000}
_W = "|".join(NUM_WORDS)
_NUM_RE = re.compile(rf"\b(?:{_W})(?:[\s-]+(?:and[\s-]+)?(?:{_W}))*\b")


def _to_number(m: re.Match) -> str:
    total, cur = 0, 0
    for w in re.findall(r"[a-z]+", m.group(0)):
        v = NUM_WORDS.get(w)
        if v is None:
            continue
        if v == 100:
            cur = (cur or 1) * 100
        elif v == 1000:
            total, cur = total + (cur or 1) * 1000, 0
        else:
            cur += v
    return str(total + cur)


def spoken_digits(text: str) -> str:
    """Speech transcripts spell numbers out ("twenty four"); turn them into digits so "24" in a value can be checked."""
    return _NUM_RE.sub(_to_number, text)


def _grounded(f: dict, owner_lines: list) -> bool:
    q, value = norm(f.get("evidence_quote") or ""), norm(f.get("value") or "")
    if len(q) < 4 or not value or not any(q in ln for ln in owner_lines):
        return False
    q_digits = spoken_digits(q.replace("noon", "12").replace("midnight", "12")).replace(",", "")
    raw_value = value
    value = re.sub(r":00\b|(?<![\d,.])0(?=\d)", "", value)  # "08:00 am" is grounded by "eight"
    if all(n.replace(",", "") in q_digits for n in re.findall(r"\d+(?:[.,]\d+)?", value)):
        return True
    vd = re.sub(r"\D", "", raw_value)  # phone numbers said digit by digit ("five five five, one two ...")
    return len(vd) >= 7 and vd in _digit_seq(q)


_DIGIT_WORDS = {"zero": "0", "oh": "0", "o": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6",
                "seven": "7", "eight": "8", "nine": "9"}


def _digit_seq(text: str) -> str:
    words = re.findall(r"[a-z]+|\d", text.lower())
    if any(w in ("double", "triple") for w in words):
        out, i = [], 0
        while i < len(words):
            n = {"double": 2, "triple": 3}.get(words[i])
            if n and i + 1 < len(words) and (words[i + 1] in _DIGIT_WORDS or words[i + 1].isdigit()):
                out += [words[i + 1]] * n
                i += 2
                continue
            out.append(words[i])
            i += 1
        words = out
    return "".join(_DIGIT_WORDS.get(w, w if w.isdigit() else "") for w in words)


def _hours_from_quote(q: dict, a: dict, owner_lines: list) -> dict | None:
    """An hours answer parked as unclear is saved from the owner's own words when they clearly state a time or duration."""
    quote = str(a.get("quote") or "").strip()
    nq = norm(quote)
    if q["section"] != "hours" or len(nq) < 4 or not any(nq in ln for ln in owner_lines):
        return None
    words = spoken_digits(nq)
    if not _HOURS_SIGNAL.search(words) or re.search(r"\b(?:not sure|don't know|no idea|depends)\b", nq):
        return None
    return {"section": "hours", "label": q["label"], "value": quote[:1].upper() + quote[1:].rstrip(".")[:299], "evidence_quote": quote}


async def read_answers(questions: list, lines: list, card: dict | None = None) -> dict:
    qtext = "\n".join(f"{q['qid']} [{q['kind']}] section={q['section']} label={q['label']}: {q['text']}" for q in questions)
    convo = "\n".join(f"{who}: {text}" for who, text in lines)
    facts = "\n".join(f"- section={f['section']} label={f['label']}: {f['value']}" for f in (card or {}).get("facts") or []) or "- (none)"
    reply, model = await claude(SYSTEM, f"Facts already on the card:\n{facts}\n\nQuestions:\n{qtext}\n\nConversation:\n{convo}\n\n"
                                        "Return the JSON now.", max_tokens=6000)
    by_qid = {a.get("qid"): a for a in parse_json(reply).get("answers") or []}
    return {"answers": by_qid, "model": model}


def _add_fact(card: dict, f: dict, source_type: str, source_ref, kind: str | None, from_missing: str | None,
              call_no: int | None = None) -> str:
    """Adds or updates an owner-stated fact. Call answers never overwrite a "You" fact: a difference becomes a conflict.
    A later call changing an earlier call's fact keeps the newer value, marked "Updated on call N"."""
    key = fkey(f["section"], f["label"])
    same = [x for x in card["facts"] if fkey(x["section"], x["label"]) == key]
    typed = [x for x in same if x["source_type"] == "owner"]
    earlier_call = [x for x in same if x["source_type"] == "call" and x.get("source_ref") != source_ref]
    if source_type == "call" and any(norm(x["value"]) == norm(f["value"]) for x in earlier_call):
        return "same"
    if source_type == "call" and typed:
        if any(norm(x["value"]) == norm(f["value"]) for x in typed):
            return "same"
        card["conflicts"].append({"conflict_id": new_id("conf"), "section": f["section"], "label": typed[0]["label"],
                                  "options": [_option(x, x["fact_id"]) for x in typed] +
                                             [_option({**f, "source_type": "call", "source_ref": source_ref})]})
        return "conflict"
    for x in same:
        if x["source_type"] not in ("owner", "call"):
            dismiss(card, x["section"], x["label"], x["value"])
    card["facts"] = [x for x in card["facts"] if x not in same]
    fact = new_fact(f["section"], f["label"], f["value"], source_type, source_ref,
                    f["evidence_quote"] if source_type == "call" else None, from_missing=from_missing)
    fact["kind"] = kind or next((x.get("kind") for x in same if x.get("kind")), None)
    if source_type == "call" and earlier_call:
        fact.update(updated_on_call=call_no, previous_value=earlier_call[0]["value"], note=f"Updated on call {call_no}")
    card["facts"].append(fact)
    return "added"


COVERABLE = ("check_prices", "check_area", "emergency", "never_promise", "say_no")


def apply_answers(card: dict, questions: list, answers: dict, owner_lines: list, source_type: str, source_ref,
                  call_no: int | None = None) -> dict:
    stats = {"added": 0, "conflicts": 0, "unclear": 0, "dropped_ungrounded": 0, "remaining": [], "learned": [], "topics": []}
    card.setdefault("covered", [])
    for q in questions:
        a = answers.get(q["qid"]) or {"status": "unanswered"}
        status = a.get("status")
        if status not in ("answered", "unclear"):
            stats["remaining"].append(q["qid"])
            continue
        stats["topics"].append(q["label"].lower())
        if q["kind"] in COVERABLE and q["kind"] not in card["covered"]:
            card["covered"].append(q["kind"])
        qkey = fkey(q["section"], q["label"])
        card["please_confirm"] = [p for p in card["please_confirm"]
                                  if p["pc_id"] != q.get("ref_id") and fkey(p["section"], p["label"]) != qkey]
        facts = []
        for f in a.get("facts") or []:
            f = {**f, "section": f.get("section") if f.get("section") in SECTION_IDS else q["section"],
                 "label": str(f.get("label") or q["label"]).strip()[:80], "value": str(f.get("value") or "").strip()[:300]}
            if source_type == "owner" or _grounded(f, owner_lines):
                facts.append(f)
            else:
                stats["dropped_ungrounded"] += 1
        is_check = q["kind"] in ("check_prices", "check_area", "checkin", "anything_new")
        if not facts and source_type == "call":
            hf = _hours_from_quote(q, a, owner_lines)
            if hf:
                facts, status = [hf], "answered"
            elif q["kind"] == "confirm" and q.get("quote") and re.search(r"\b(?:yes|yeah|yep|right|correct|that's it)\b", " ".join(owner_lines)):
                facts, status = [{"section": q["section"], "label": q["label"], "value": q["quote"], "evidence_quote": q["quote"]}], "answered"
        if status == "unclear" or (not facts and not is_check):
            card["please_confirm"].append({"pc_id": new_id("pc"), "qid": q["qid"], "kind": q["kind"], "section": q["section"],
                                           "label": q["label"], "question": q["text"], "heard": str(a.get("heard") or "")[:300],
                                           "quote": str(a.get("quote") or "")[:300], "source_type": source_type})
            stats["unclear"] += 1
        else:
            missing = next((m for m in card["missing"] if m["missing_id"] == q.get("ref_id")), None)
            for f in facts:
                r = _add_fact(card, f, source_type, source_ref, q["kind"] if q["kind"] in ("never_promise", "say_no") else None,
                              missing["text"] if missing else None, call_no)
                stats["added" if r == "added" else "conflicts"] += r != "same"
                if r != "same":
                    stats["learned"].append({"section": f["section"], "label": f["label"], "value": f["value"], "result": r})
        if status == "unclear" or facts:
            conflict = next((c for c in card["conflicts"] if c["conflict_id"] == q.get("ref_id")), None)
            if conflict:
                chosen = {norm(f["value"]) for f in facts}
                for o in conflict["options"]:
                    if norm(o["value"]) not in chosen and o["source_type"] not in ("owner", "call"):
                        dismiss(card, conflict["section"], conflict["label"], o["value"])
                card["conflicts"].remove(conflict)
            card["missing"] = [m for m in card["missing"] if m["missing_id"] != q.get("ref_id") and fkey(m["section"], m["label"]) != qkey]
    return stats


async def merge_answers(owner_id: str, business_id: str, questions: list, lines: list, source_type: str, source_ref,
                        call_no: int | None = None) -> dict:
    """Grounding uses only `lines`, i.e. the transcript of the call (or typed answers) these facts come from."""
    owner_lines = [norm(text) for who, text in lines if who == "OWNER"]
    if not owner_lines:
        return {"added": 0, "conflicts": 0, "unclear": 0, "dropped_ungrounded": 0, "remaining": [q["qid"] for q in questions],
                "learned": [], "topics": [], "model": None}
    result = await read_answers(questions, lines, await get_card(owner_id, business_id))
    _, stats = await mutate_card(owner_id, business_id,
                                 lambda card: apply_answers(card, questions, result["answers"], owner_lines, source_type, source_ref, call_no))
    return {**stats, "model": result["model"]}
