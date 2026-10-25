"""A small made-up sample business website hosted by the app (plain server-rendered HTML), used for the judge demo
account and studyable from Teach like any other website. Sample content only: never used in prompts or generic UI."""
from html import escape
from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse

router = APIRouter(prefix="/api/demo-site", tags=["demo site"])
SLUG = "mikes-plumbing"
BANNER = "Sample business for a hackathon demo - not a real company."
NAME = "Mike's Plumbing (demo)"
PAGES = {
    "": ("Home", """<h1>Mike's Plumbing (demo)</h1>
<p>We are a small residential plumbing company in San Jose, CA. We fix leaks, clear drains and repair and install water heaters for homeowners.</p>
<h2>Service area</h2><p>San Jose and nearby cities.</p>"""),
    "services": ("Services and Prices", """<h1>Services and Prices</h1>
<table><tr><th>Service</th><th>Price</th></tr>
<tr><td>Diagnostic visit fee</td><td>$89</td></tr>
<tr><td>Drain cleaning</td><td>from $149</td></tr>
<tr><td>Water heater repair</td><td>from $199</td></tr>
<tr><td>Water heater install</td><td>from $1,650</td></tr>
<tr><td>Leak repair</td><td>from $129</td></tr>
<tr><td>24/7 emergency calls</td><td>+$75 after hours</td></tr></table>"""),
    "hours": ("Hours", """<h1>Hours</h1>
<p>Monday to Saturday: 8am to 6pm</p><p>Sunday: closed</p><p>Emergencies: by phone.</p>"""),
    "faq": ("FAQ", """<h1>Frequently asked questions</h1>
<h3>Are you licensed and insured?</h3><p>Yes, we are licensed and insured.</p>
<h3>Do you guarantee your work?</h3><p>Yes, we give a 1-year labor warranty.</p>
<h3>Will I know when you're coming?</h3><p>Yes, we text when we're on the way.</p>"""),
    "contact": ("Contact", """<h1>Contact</h1><p>Email: <a href="mailto:hello@mikesplumbing-demo.test">hello@mikesplumbing-demo.test</a></p>"""),
}


def _page(path: str) -> str:
    title, body = PAGES[path]
    nav = " | ".join(f'<a href="/api/demo-site/{SLUG}/{p}">{escape(t)}</a>' for p, (t, _) in PAGES.items())
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} - {escape(NAME)}</title>
<style>body{{font-family:Georgia,serif;max-width:720px;margin:0 auto;padding:0 16px 48px;color:#1f2937}}
.banner{{background:#fef3c7;border:2px solid #f59e0b;padding:10px 14px;font-weight:bold;margin:16px 0}}
nav{{margin:12px 0 24px}} td,th{{padding:6px 12px;border-bottom:1px solid #e5e7eb;text-align:left}}</style></head>
<body><div class="banner" role="note">{BANNER}</div><nav>{nav}</nav><main>{body}</main>
<footer><p class="banner">{BANNER}</p></footer></body></html>"""


@router.get(f"/{SLUG}/", response_class=HTMLResponse, summary="Sample business website (home)")
async def home():
    return _page("")


@router.get(f"/{SLUG}/{{page}}", response_class=HTMLResponse, summary="Sample business website (sub-page)")
async def sub(page: str):
    if page not in PAGES or not page:
        raise HTTPException(status_code=404, detail="Not found")
    return _page(page)
