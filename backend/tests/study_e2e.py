"""End-to-end study run against a real website + generated files. Usage: python tests/study_e2e.py <website> [conflict_fee]"""
import io
import os
import sys
import time
import requests
from PIL import Image, ImageDraw, ImageFont

BASE = os.environ.get("API", "http://localhost:8001/api")
H = {"Authorization": f"Bearer {os.environ.get('TOKEN', 'test_session_owner_b_phase1')}"}
SITE = sys.argv[1] if len(sys.argv) > 1 else "garsanplumbingservices.com"
FEE = sys.argv[2] if len(sys.argv) > 2 else "$99"


def font(size):
    try:
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", size)
    except OSError:
        return ImageFont.load_default(size=size)


def sheet(lines) -> Image.Image:
    img = Image.new("RGB", (1200, 160 + 90 * len(lines)), (250, 248, 240))
    d = ImageDraw.Draw(img)
    d.rectangle([20, 20, 1180, img.height - 20], outline=(60, 60, 60), width=4)
    for i, ln in enumerate(lines):
        d.text((70, 70 + 90 * i), ln, fill=(20, 20, 20), font=font(52 if i == 0 else 44))
    return img


def files():
    png = io.BytesIO()
    sheet(["PRICE SHEET", "Seasonal tune-up ..... $149", "Same-day visit ...... $59"]).save(png, "PNG")
    pdf = io.BytesIO()
    sheet(["SCANNED PRICE LIST", "Annual inspection .... $210", "Weekend rate ...... +$75"]).save(pdf, "PDF")
    txt = f"Price list 2026\nService and diagnostic fee: {FEE}\nWarranty: 1 year on all labor\n".encode()
    return [("price_list.txt", txt), ("price_sheet.png", png.getvalue()), ("scanned_prices.pdf", pdf.getvalue()),
            ("broken.pdf", os.urandom(3000))]


def main():
    for f in requests.get(f"{BASE}/files", headers=H).json():
        requests.delete(f"{BASE}/files/{f['file_id']}", headers=H)
    requests.put(f"{BASE}/business/details", headers=H, json={"owner_name": "Test Owner", "business_name": "Test Business",
                 "cell_phone": "(408) 555-0199", "website": SITE, "final": True}).raise_for_status()
    for name, data in files():
        requests.post(f"{BASE}/files", headers=H, files={"file": (name, data)}).raise_for_status()
    requests.post(f"{BASE}/payments/checkout", headers=H, json={"plan_id": "per_job_10", "origin_url": "https://x.com"}).raise_for_status()
    t0 = time.time()
    r = requests.post(f"{BASE}/onboarding/complete", headers=H)
    r.raise_for_status()
    while True:
        run = requests.get(f"{BASE}/study/current", headers=H).json()["run"]
        if not run["active"]:
            break
        time.sleep(2)
    print(f"status={run['status']} model={run['model']} duration={run['duration_s']}s wall={round(time.time() - t0, 1)}s")
    for p in run["progress"]:
        print("  ", p["state"], p["text"])
    print("summary:", {k: v for k, v in run["summary"].items() if k != "website"}, run["summary"].get("website", {}).get("pages"))
    card = requests.get(f"{BASE}/card", headers=H).json()["card"]
    srcs = {s["source_ref"]: s["text"] for s in requests.get(f"{BASE}/study/runs/{run['run_id']}/sources", headers=H).json()}
    norm = lambda s: " ".join(s.lower().split())
    bad = [f for f in card["facts"] if f["source_type"] != "owner" and norm(f["evidence_quote"]) not in norm(srcs.get(f["source_ref"], ""))]
    print(f"facts={len(card['facts'])} ungrounded={len(bad)}")
    for f in card["facts"]:
        print(f"  [{f['section']}] {f['label']}: {f['value']}  <{f['source_type']}:{f['source_ref']}>")
    for c in card["conflicts"]:
        print("  CONFLICT", c["label"], [(o["value"], o["source_ref"]) for o in c["options"]])
    for m in card["missing"]:
        print("  MISSING", m["section"], m["text"])


if __name__ == "__main__":
    main()
