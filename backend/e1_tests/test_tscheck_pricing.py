import httpx
from conftest import BASE

def test_catalog_has_only_two_plans(owner):
    plans = httpx.get(f"{BASE}/catalog").json()["plans"]
    assert [p["label"] for p in plans] == ["$30/month", "$19 founding member"]

def test_old_plan_ids_rejected(owner):
    owner.get("/onboarding")
    for pid in ("per_job_10", "free", "starter", "pro"):
        r = owner.post("/payments/checkout", json={"plan_id": pid, "origin_url": "https://docs-build.preview.emergentagent.com"})
        assert r.status_code == 422, (pid, r.status_code, r.text)
