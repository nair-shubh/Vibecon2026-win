"""App-hosted sample business site + demo-business disclosure. Reads the demo account read-only; never logs in as it."""
import os
import re
import html
import sys
import requests

sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv  # noqa: E402
load_dotenv("/app/backend/.env")
from call_questions import disclosure, biz_label, opener  # noqa: E402
from test_golive import DB  # noqa: E402

PUBLIC = os.environ["PUBLIC_BASE_URL"].rstrip("/")
BANNER = "Sample business for a hackathon demo - not a real company."


def test_demo_site_pages_public_with_banner_and_no_phone():
    pages = {"": "San Jose", "services": "$1,650", "hours": "8am to 6pm", "faq": "1-year labor warranty", "contact": "hello@mikesplumbing-demo.test"}
    for path, must in pages.items():
        r = requests.get(f"{PUBLIC}/api/demo-site/mikes-plumbing/{path}", timeout=20)
        assert r.status_code == 200 and "text/html" in r.headers["content-type"]
        text = html.unescape(r.text)
        assert BANNER in text and must in text and "Mike's Plumbing (demo)" in text
        assert not re.search(r"\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}", r.text)  # no phone number anywhere
    assert requests.get(f"{PUBLIC}/api/demo-site/mikes-plumbing/nope", timeout=20).status_code == 404


def test_demo_business_disclosure_generic():
    demo, real = {"business_name": "Mike's Plumbing", "is_demo": True}, {"business_name": "Valiq Software"}
    assert disclosure("Ava", biz_label(demo)) == "Hi, this is Ava, an AI assistant for Mike's Plumbing, a demo business. This call is recorded."
    assert disclosure("Ava", biz_label(real)) == "Hi, this is Ava, an AI assistant for Valiq Software. This call is recorded."
    assert opener("Ava", biz_label(demo)).startswith("Hi, this is Ava, an AI assistant for Mike's Plumbing, a demo business. This call is recorded.")


def test_demo_account_seeded_by_real_flow():
    u = DB.users.find_one({"is_demo": True})
    if not u:
        return
    b = DB.businesses.find_one({"owner_id": u["user_id"]})
    assert b["business_name"] == "Mike's Plumbing" and b["is_demo"] is True and b["website"].endswith("/api/demo-site/mikes-plumbing/")
    assert not u.get("is_test")
    p = DB.practice.find_one({"owner_id": u["user_id"]}) or {"runs": []}
    for r in p["runs"]:
        for cv in r.get("conversations") or []:
            first = next((m["text"] for m in cv["messages"] if m["role"] == "assistant"), "")
            if first:
                assert "demo business" in first.lower(), first
    card = DB.business_cards.find_one({"owner_id": u["user_id"]})
    assert any("$1,650" in f["value"] for f in card["facts"]) and card["confirmed_at"]
