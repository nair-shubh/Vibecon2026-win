"""Learning is real: kept lessons reach every next chat's instructions (LESSON_APPLIED), records are stamped; cell validation."""
import logging
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
import learning  # noqa: E402
import practice_routes as pr  # noqa: E402
from calls import valid_cell  # noqa: E402

DOC = {"lessons": [{"lesson_id": "lsn_a", "text": "Offer two specific times before asking an open question.", "status": "kept"},
                   {"lesson_id": "lsn_b", "text": "Never mention discounts.", "status": "proposed"}],
       "playbook_versions": [{"v": 1}, {"v": 2}], "reminders": [], "runs": []}
CARD = {"version": 7, "facts": [{"section": "prices", "label": "Groom", "value": "$65", "source_type": "owner"}], "conflicts": [], "missing": []}
BIZ = {"business_name": "Glow Dog", "assistant_name": "Ava"}
OT = {"days": [{"date": "2099-01-01", "weekday": "thursday", "windows": [["09:00", "17:00"]]}], "weekly": {}}
CUSTS = [{"name": "Dana R.", "type": "price_shopper", "type_label": "Price shopper", "wants": "cheap groom", "behaviour": "pushy"},
         {"name": "Raj P.", "type": "other", "type_label": "Weekend asker", "wants": "a Saturday", "behaviour": "polite"}]


def test_stamp_and_using():
    st = learning.stamp(DOC, CARD)
    assert st == {"card_version": 7, "playbook_version": 2, "lesson_ids": ["lsn_a"]}
    assert learning.using(DOC, CARD) == {"card_version": 7, "playbook_version": 2, "kept": 1}


def test_kept_lesson_is_in_every_next_chat(caplog):
    ctx = {"business": BIZ, "card": CARD, "ot": OT, "lessons": pr.doc_lessons(DOC), "reminders": []}
    with caplog.at_level(logging.INFO, logger="booked"):
        out = pr.log_applied(DOC, ctx, CUSTS)
    assert out == {"lsn_a": 2}
    assert "LESSON_APPLIED lesson=lsn_a chats=2" in caplog.text
    system = pr.pa.assistant_system(BIZ, CARD, OT, ctx["lessons"], [], CUSTS[0])
    assert DOC["lessons"][0]["text"] in system and DOC["lessons"][1]["text"] not in system


def test_valid_cell():
    assert valid_cell("(415) 555-2671") == "+14155552671"
    assert valid_cell("+44 20 7946 0958") == "+442079460958"
    assert valid_cell("12345") is None and valid_cell("abc") is None
