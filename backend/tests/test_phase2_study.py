"""Phase 2: study + card edge cases (SSRF, no-sources, isolation, grounding, re-study hooks, generality)."""
import os
import time
import pytest
import requests
from pymongo import MongoClient

BASE = os.environ.get("REACT_APP_BACKEND_URL", "https://docs-build.preview.emergentagent.com").rstrip("/") + "/api"
HA = {"Authorization": "Bearer test_session_owner_a_phase1"}
HB = {"Authorization": "Bearer test_session_owner_b_phase1"}

MONGO = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
DB_NAME = os.environ.get("DB_NAME", "test_database")


def _mongo():
    return MongoClient(MONGO)[DB_NAME]


def _reset(owner_id):
    db = _mongo()
    for c in ("businesses", "business_files", "contacts", "contact_imports", "payment_transactions",
              "flagged_rows", "business_cards", "study_runs", "study_sources"):
        db[c].delete_many({"owner_id": owner_id})


def _finish_onboarding(headers, website="example.com", with_file=False, file_bytes=b"nothing"):
    r = requests.put(f"{BASE}/business/details", headers=headers, json={
        "owner_name": "T", "business_name": "Test Biz", "cell_phone": "(408) 555-0100",
        "website": website, "final": True
    })
    assert r.status_code in (200, 201), r.text
    if with_file:
        r = requests.post(f"{BASE}/files", headers=headers, files={"file": ("notes.txt", file_bytes)})
        assert r.status_code in (200, 201), r.text
    r = requests.post(f"{BASE}/payments/checkout", headers=headers, json={"plan_id": "per_job_10", "origin_url": "https://x.com"})
    assert r.status_code == 200, r.text
    r = requests.post(f"{BASE}/onboarding/complete", headers=headers)
    assert r.status_code == 200, r.text


def _wait_run(headers, max_s=200):
    t0 = time.time()
    while time.time() - t0 < max_s:
        run = requests.get(f"{BASE}/study/current", headers=headers).json()["run"]
        if run and not run["active"]:
            return run
        time.sleep(2)
    pytest.fail(f"Run did not finish in {max_s}s")


class TestOwnerAIsolationAndRegression:
    """Owner A -> no files, no website, confirm regression + empty card."""

    @classmethod
    def setup_class(cls):
        _reset("user_testownera")

    def test_01_card_before_onboarding_redirect_trigger(self):
        # Business doesn't exist yet. GET /card should still return 200 but with onboarding_completed_at None
        # or require business creation. Just ensure endpoint doesn't 500.
        r = requests.get(f"{BASE}/card", headers=HA)
        assert r.status_code in (200, 400, 404), r.text

    def test_02_jrn39_no_website_no_files(self):
        # Complete onboarding with a placeholder website, then null it in mongo so no sources exist.
        _finish_onboarding(HA, website="example.com", with_file=False)
        _wait_run(HA)  # first run completes; may read example.com page
        # Clear website + delete any files + rerun with no sources
        db = _mongo()
        db.businesses.update_one({"owner_id": "user_testownera"}, {"$unset": {"website": ""}})
        db.business_files.delete_many({"owner_id": "user_testownera"})
        r = requests.post(f"{BASE}/study/start", headers=HA)
        assert r.status_code == 200, r.text
        run = _wait_run(HA)
        assert run["status"] == "done", run
        card = requests.get(f"{BASE}/card", headers=HA).json()["card"]
        assert len(card["facts"]) == 0, f"Expected empty card, got {len(card['facts'])} facts"
        sections = {m["section"] for m in card["missing"]}
        expected = {"services", "prices", "service_area", "hours", "fees", "warranty", "faqs", "tone", "other"}
        assert expected.issubset(sections), f"Missing sections not covered: {expected - sections}"

    def test_03_jrn40_ssrf_localhost(self):
        """Set website directly in mongo to internal addresses; re-study must never fetch them."""
        db = _mongo()
        for bad in ["http://localhost", "http://127.0.0.1:8001", "http://169.254.169.254", "http://10.0.0.1"]:
            db.businesses.update_one({"owner_id": "user_testownera"}, {"$set": {"website": bad}})
            r = requests.post(f"{BASE}/study/start", headers=HA)
            assert r.status_code == 200, r.text
            run = _wait_run(HA)
            assert run["status"] == "done", run
            assert run["summary"]["website"]["status"] != "ok", f"SSRF leak for {bad}: {run['summary']['website']}"
            assert run["summary"]["website"]["pages"] == [], f"SSRF: pages found for {bad}"

    def test_04_jrn47_owner_b_cannot_touch_a(self):
        """Owner A has a card now (empty). Owner B must not be able to read A's run sources."""
        a_runs = list(_mongo().study_runs.find({"owner_id": "user_testownera"}, {"run_id": 1, "_id": 0}))
        assert a_runs
        a_run_id = a_runs[-1]["run_id"]
        r = requests.get(f"{BASE}/study/runs/{a_run_id}/sources", headers=HB)
        assert r.status_code == 404, r.text
        # And unknown fact id should be 404
        r = requests.patch(f"{BASE}/card/facts/fact_nonexistent", headers=HB, json={"value": "x"})
        assert r.status_code == 404, r.text


class TestGroundingAndSaveFailure:
    """Reuse owner B's existing card (built by study_e2e.py earlier)."""

    def test_01_grounding_quotes_in_sources(self):
        card = requests.get(f"{BASE}/card", headers=HB).json()["card"]
        if not card["facts"]:
            pytest.skip("Owner B card is empty; study_e2e.py did not run before this test")
        run_id = card["last_run_id"]
        srcs = requests.get(f"{BASE}/study/runs/{run_id}/sources", headers=HB).json()
        text_by_ref = {s["source_ref"]: s["text"] for s in srcs}

        def norm(s):
            return " ".join((s or "").lower().split())

        bad = []
        for f in card["facts"]:
            if f["source_type"] == "owner":
                continue
            if norm(f.get("evidence_quote", "")) not in norm(text_by_ref.get(f.get("source_ref", ""), "")):
                bad.append((f["label"], f["source_ref"]))
        assert not bad, f"Ungrounded facts leaked past server-side check: {bad[:5]}"

    def test_02_save_failure_hook(self):
        """JRN-46: X-Simulate-Save-Failure: 1 returns 503 with 'Couldn't save. Try again.'"""
        r = requests.post(f"{BASE}/card/facts",
                          headers={**HB, "X-Simulate-Save-Failure": "1"},
                          json={"section": "hours", "label": "x", "value": "y"})
        assert r.status_code == 503
        assert "Couldn't save" in r.json()["detail"]

    def test_03_generality_no_plumbing_hardcoding(self):
        """JRN-48 / Q-14: scan critical server files for plumbing/Mike wording."""
        import pathlib
        forbidden = ("mike's plumbing", "mikesplumbing", "plumbing", "mike")
        allowed_dirs = ("/app/memory", "/app/backend/tests", "/app/backend/e1_tests", "/app/test_reports")
        hits = []
        for p in pathlib.Path("/app").rglob("*.py"):
            s = str(p)
            if any(s.startswith(a) for a in allowed_dirs) or "__pycache__" in s or "/node_modules/" in s:
                continue
            try:
                txt = p.read_text(errors="ignore").lower()
            except Exception:
                continue
            for w in forbidden:
                if w in txt:
                    hits.append((s, w))
        for p in pathlib.Path("/app/frontend/src").rglob("*.jsx"):
            txt = p.read_text(errors="ignore").lower()
            for w in forbidden:
                if w in txt:
                    hits.append((str(p), w))
        assert not hits, f"Plumbing/Mike wording found in app code: {hits}"
