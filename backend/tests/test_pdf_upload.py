"""One PDF upload end to end in preview: upload -> listed -> stored object downloads -> study's extractor reads its text. No LLM."""
import asyncio
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
import fitz
import requests

sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv  # noqa: E402
load_dotenv("/app/backend/.env")
from test_golive import DB  # noqa: E402
import extractors  # noqa: E402

BASE = os.environ["PUBLIC_BASE_URL"].rstrip("/") + "/api"
TEXT = "Sunrise Bakery price list. Sourdough loaf $8. Croissant $4. Open Tuesday to Sunday 7am to 2pm."


def _pdf() -> bytes:
    doc = fitz.open()
    doc.new_page().insert_text((72, 72), TEXT, fontsize=11)
    return doc.tobytes()


def test_pdf_upload_listed_and_readable_by_study():
    uid, tok, now = f"tscheck-pdf-{uuid.uuid4().hex[:6]}", f"tok-{uuid.uuid4().hex}", datetime.now(timezone.utc)
    DB.users.insert_one({"user_id": uid, "email": f"{uid}@example.com", "name": "PDF", "is_test": True, "created_at": now, "updated_at": now})
    DB.user_sessions.insert_one({"session_token": tok, "user_id": uid, "expires_at": now + timedelta(hours=1), "created_at": now})
    h = {"Authorization": f"Bearer {tok}"}
    try:
        requests.get(f"{BASE}/onboarding", headers=h, timeout=15).raise_for_status()
        up = requests.post(f"{BASE}/files", headers=h, files={"file": ("prices.pdf", _pdf(), "application/pdf")}, timeout=60)
        assert up.status_code == 201, up.text
        listed = requests.get(f"{BASE}/files", headers=h, timeout=15).json()
        files = listed if isinstance(listed, list) else listed.get("files", [])
        f = next(x for x in files if x["original_filename"] == "prices.pdf")
        data = requests.get(f"{BASE}/files/{f['file_id']}/download", headers=h, timeout=30)
        assert data.status_code == 200 and data.content[:4] == b"%PDF"
        doc = DB.business_files.find_one({"file_id": f["file_id"]}, {"_id": 0})
        text, method = asyncio.run(extractors.extract_file(doc, data.content))
        assert method == "pdf_text" and "Sourdough loaf $8" in text
    finally:
        for col in ("users", "user_sessions"):
            DB[col].delete_many({"user_id": uid})
        for col in ("businesses", "business_files"):
            DB[col].delete_many({"owner_id": uid})
