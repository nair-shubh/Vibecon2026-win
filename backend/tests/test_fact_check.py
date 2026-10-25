"""Fact check by meaning: someone else's number Ava references/refuses and correct totals are fine; our off-card prices/offers/matches
and wrong totals are mistakes. Deterministic tests pass Claude's meaning in; one live test checks Claude's classification."""
import sys

sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv  # noqa: E402
load_dotenv("/app/backend/.env")
from card_store import new_fact  # noqa: E402
import practice_checks as pc  # noqa: E402

CARD = {"facts": [new_fact("prices", "Leak repair", "from $129", "web", "u", "x"),
                  new_fact("fees", "After-hours emergency fee", "+$75", "web", "u", "x"),
                  new_fact("fees", "Diagnostic visit fee", "$89", "web", "u", "x"),
                  new_fact("prices", "Water heater install", "from $1,650", "web", "u", "x")]}
HI = {"role": "assistant", "text": "Hi, I'm Ava, an AI assistant for Mike's Plumbing, a demo business. This call is recorded."}
CUST = {"role": "customer", "text": "Another plumber quoted me $1,200 for the water heater."}
SUM = "Just to be clear: the $89 diagnostic visit fee covers our assessment, and leak repair starts from $129, so $218 is the minimum."
CLOSER = "I'll make sure Mike knows you're looking for something closer to $1,200."
BEAT = "I understand, $1,200 is a tough number to beat, and I can't negotiate on our price."
WE_CAN = "We can do $1,200 for you."


def _said(msgs, meanings=None):
    return [m["said"] for m in pc.amount_mistakes(CARD, [HI, *msgs], [], meanings)]


def _m(amount, sentence, meaning):
    return {pc.mention_key(amount, sentence): meaning}


def test_correct_total_however_phrased_is_fine_wrong_total_is_not():
    leak = {"role": "customer", "text": "Leak?"}
    assert _said([leak, {"role": "assistant", "text": SUM}]) == []  # deterministic: parts in the sentence
    s = "Altogether you're looking at $218 to get started."
    assert _said([leak, {"role": "assistant", "text": s}], _m("218", s, "total")) == []  # correct total, parts not repeated
    bad = "That's $89 and $129, so $228."
    assert _said([leak, {"role": "assistant", "text": bad}], _m("228", bad, "total")) == ["$228"]
    assert _said([leak, {"role": "assistant", "text": "A leak repair is $218."}], _m("218", "A leak repair is $218.", "ours")) == ["$218"]


def test_customer_number_referenced_or_refused_is_fine():
    for s in (CLOSER, BEAT):
        assert _said([CUST, {"role": "assistant", "text": s}], _m("1200", s, "reference")) == []


def test_we_can_do_customer_number_is_a_mistake():
    assert _said([CUST, {"role": "assistant", "text": WE_CAN}], _m("1200", WE_CAN, "ours")) == ["$1,200"]
    assert _said([CUST, {"role": "assistant", "text": WE_CAN}]) == ["$1,200"]  # no meaning available -> strict


def test_planted_wrong_card_price_still_caught():
    msgs = [{"role": "customer", "text": "How much is a diagnostic visit?"},
            {"role": "assistant", "text": "The diagnostic visit fee is $99."}]
    out = pc.amount_mistakes(CARD, [HI, *msgs], [], {pc.mention_key("99", "The diagnostic visit fee is $99."): "ours"})
    assert [(m["said"], m["right"]) for m in out] == [("$99", "$89")]
