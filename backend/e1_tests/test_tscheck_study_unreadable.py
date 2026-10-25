"""JRN-37..40: nonexistent site, no sources, SSRF guard."""
import pytest
from conftest import make_owner
from study_helpers import setup_business, complete_and_wait

MSG = "We couldn't read much from your website. You can add facts yourself."


def test_no_sources_empty_card():
    c, _, _ = make_owner("nosrc")
    setup_business(c, "tscheck-nonexistent-zzq82.com")
    run, _ = complete_and_wait(c)
    card = c.get("/card").json()["card"]
    assert card["facts"] == []
    assert {m["section"] for m in card["missing"]} >= {"services", "prices", "service_area", "hours", "fees", "warranty", "faqs", "tone", "other"}, card["missing"]


@pytest.mark.parametrize("site", ["tscheck-nonexistent-zzq81.com", "http://localhost", "127.0.0.1:8001",
                                  "169.254.169.254", "10.0.0.5"])
def test_unreadable_or_internal_site(site):
    c, _, _ = make_owner("ssrf")
    r = c.put("/business/details", json={"owner_name": "TS", "business_name": "tscheck", "cell_phone": "(408) 555-0199",
                                         "website": site, "final": True})
    if r.status_code in (400, 422):
        return  # rejected at validation: never fetched
    setup_business(c, site)
    run, _ = complete_and_wait(c)
    texts = " | ".join(p["text"] for p in run["progress"])
    assert MSG in texts, texts
    assert not run["summary"]["website"].get("pages"), run["summary"]["website"]
    assert c.get("/card").json()["card"]["facts"] == []
