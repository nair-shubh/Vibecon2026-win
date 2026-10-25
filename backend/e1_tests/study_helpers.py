import io, time
from PIL import Image, ImageDraw, ImageFont


def font(size):
    try:
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", size)
    except OSError:
        return ImageFont.load_default(size=size)


def sheet(lines):
    img = Image.new("RGB", (1200, 160 + 90 * len(lines)), (250, 248, 240))
    d = ImageDraw.Draw(img)
    for i, ln in enumerate(lines):
        d.text((70, 70 + 90 * i), ln, fill=(20, 20, 20), font=font(52 if i == 0 else 44))
    return img


def jpg_bytes(lines):
    b = io.BytesIO(); sheet(lines).save(b, "JPEG", quality=95); return b.getvalue()


def scanned_pdf(lines):
    b = io.BytesIO(); sheet(lines).save(b, "PDF"); return b.getvalue()


def setup_business(c, website, files=(), name="tscheck Biz"):
    r = c.put("/business/details", json={"owner_name": "TS Owner", "business_name": name,
              "cell_phone": "(408) 555-0199", "website": website, "final": True})
    assert r.status_code == 200, r.text
    for fn, data in files:
        r = c.post("/files", files={"file": (fn, data)})
        assert r.status_code in (200, 201), r.text
    import sys
    sys.path.insert(0, "/app/backend/tests")
    from paid_plan import mark_paid
    mark_paid(str(c.base_url).rstrip("/"), dict(c.headers))


def complete_and_wait(c, timeout=240):
    r = c.post("/onboarding/complete")
    assert r.status_code == 200, r.text
    return wait_run(c, timeout)


def wait_run(c, timeout=240):
    t0 = time.time()
    while time.time() - t0 < timeout:
        run = c.get("/study/current").json()["run"]
        if run and not run["active"]:
            return run, time.time() - t0
        time.sleep(3)
    raise AssertionError("study run did not finish in time")


def norm(s):
    return " ".join((s or "").lower().split())


_SITE = None
def pick_site(cands=("garsanplumbingservices.com", "leftcoastsalon.com", "bluebottlecoffee.com")):
    """First reachable real small-business site (cached)."""
    global _SITE
    if _SITE: return _SITE
    import httpx
    for s in cands:
        try:
            if httpx.get(f"https://{s}", timeout=8, follow_redirects=True).status_code < 500:
                _SITE = s; return s
        except Exception:
            pass
    _SITE = cands[0]; return _SITE
