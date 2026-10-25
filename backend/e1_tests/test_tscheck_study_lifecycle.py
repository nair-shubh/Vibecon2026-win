"""JRN-29..36: run lifecycle, grounding, conflicts, photo + scanned PDF, corrupt file."""
import os
from conftest import make_owner
from study_helpers import pick_site, setup_business, jpg_bytes, scanned_pdf, norm

SECTIONS = {"services", "prices", "service_area", "hours", "fees", "warranty", "faqs", "tone", "other"}


def test_full_study_grounded_conflicts_photo_scan():
    c, uid, _ = make_owner("life")
    files = [("tscheck_prices.txt", b"Price list 2026\nService and diagnostic fee: $99\n"),
             ("tscheck_photo.jpg", jpg_bytes(["PRICE SHEET", "Seasonal tune-up ..... $149"])),
             ("tscheck_scan.pdf", scanned_pdf(["SCANNED PRICE LIST", "Annual inspection .... $210"])),
             ("tscheck_broken.pdf", os.urandom(3000))]
    files.append(("tscheck_fee_old.txt", b"Old flyer\nService and diagnostic fee: $125\n"))
    setup_business(c, pick_site(), files)
    r = c.post("/onboarding/complete"); assert r.status_code == 200, r.text
    run1 = c.get("/study/current").json()["run"]
    # duplicate start must not create a second run
    c.post("/study/start")
    assert c.get("/study/current").json()["run"]["run_id"] == run1["run_id"]
    from study_helpers import wait_run
    run, secs = wait_run(c, 240)
    assert run["run_id"] == run1["run_id"]
    assert run["status"] == "done", run
    assert secs < 180, secs
    texts = " | ".join(p["text"] for p in run["progress"])
    assert "website" in texts.lower() and "pages" in texts and "tscheck_prices.txt" in texts, texts
    assert "We couldn't read tscheck_broken.pdf" in texts, texts
    body = c.get("/card").json()
    assert {s["id"] for s in body["sections"]} == SECTIONS
    card = body["card"]
    srcs = {s["source_ref"]: s["text"] for s in c.get(f"/study/runs/{run['run_id']}/sources").json()}
    bad = [f for f in card["facts"] if f["source_type"] != "owner" and
           (f["source_type"] not in ("website", "file") or not f["source_ref"] or
            norm(f["evidence_quote"]) not in norm(srcs.get(f["source_ref"], "")))]
    assert card["facts"] and not bad, bad[:3]
    refs = {f["source_ref"] for f in card["facts"]} | {o["source_ref"] for cf in card["conflicts"] for o in cf["options"]}
    assert "tscheck_photo.jpg" in refs and "tscheck_scan.pdf" in refs, refs
    conf = [cf for cf in card["conflicts"] if {"$99", "$125"} <= {o["value"].strip() for o in cf["options"]}
            or any("99" in o["value"] and o["source_ref"] == "tscheck_prices.txt" for o in cf["options"])]
    assert conf, card["conflicts"]
