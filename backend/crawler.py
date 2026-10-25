import asyncio
import re
from urllib.parse import urlsplit, urljoin, urlunsplit
import httpx
from bs4 import BeautifulSoup
from safe_fetch import safe_get, new_client, BlockedAddress, FetchError
from core import logger

MAX_PAGES = 10
MAX_PER_PREFIX = 2
PAGE_TEXT_CAP = 20_000
CRAWL_BUDGET_S = 40
LITTLE_TEXT = 200
KEYWORDS = {"service": 5, "pricing": 6, "price": 6, "rate": 4, "cost": 4, "fee": 4, "menu": 4, "about": 3,
            "contact": 4, "faq": 5, "question": 3, "area": 4, "location": 3, "hour": 4, "warrant": 4,
            "guarantee": 4, "emergency": 3, "book": 2, "schedule": 2, "policy": 2, "special": 2, "coupon": 2}
SKIP_EXT = re.compile(r"\.(pdf|jpe?g|png|gif|webp|svg|zip|docx?|xlsx?|mp4|mp3|css|js|xml|ico)$", re.I)
SKIP_PATH = re.compile(r"(login|signin|cart|checkout|account|wp-admin|wp-json|feed|/tag/|/author/|/page/\d)", re.I)


def _host(h: str) -> str:
    return (h or "").lower().removeprefix("www.")


def _clean_url(u: str) -> str:
    p = urlsplit(u)
    return urlunsplit((p.scheme, p.netloc.lower(), p.path.rstrip("/") or "/", p.query, ""))


def parse_page(html: str, base: str):
    soup = BeautifulSoup(html, "lxml")
    links = []
    for a in soup.find_all("a", href=True):
        links.append((urljoin(base, a["href"]), a.get_text(" ", strip=True)[:80]))
    for t in soup(["script", "style", "noscript", "svg", "iframe", "template", "form"]):
        t.decompose()
    title = (soup.title.get_text(strip=True) if soup.title else "")[:200]
    meta = soup.find("meta", attrs={"name": "description"})
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in soup.get_text("\n").splitlines()]
    text = "\n".join(ln for ln in lines if ln)
    if meta and meta.get("content"):
        text = f"{meta['content'].strip()}\n{text}"
    return title, text[:PAGE_TEXT_CAP], links


def _score(url: str, anchor: str) -> int:
    s = (urlsplit(url).path + " " + anchor).lower()
    score = sum(w for k, w in KEYWORDS.items() if k in s)
    if re.search(r"(blog|news|post|/20\d\d/)", s):
        score -= 4
    return score - urlsplit(url).path.count("/")


def _candidates(links, site: str, seen: set) -> list:
    out = {}
    for url, anchor in links:
        p = urlsplit(url)
        if p.scheme not in ("http", "https") or _host(p.hostname) != site or p.query:
            continue
        if SKIP_EXT.search(p.path) or SKIP_PATH.search(p.path):
            continue
        u = _clean_url(url)
        if u not in seen:
            out[u] = max(out.get(u, -99), _score(u, anchor))
    return sorted(out, key=lambda u: -out[u])


async def _fetch_page(client, url: str):
    final, ctype, body = await safe_get(client, url)
    if "html" not in ctype.lower():
        raise FetchError("not html")
    title, text, links = parse_page(body.decode("utf-8", errors="replace"), final)
    return {"url": _clean_url(final), "title": title, "text": text}, links


async def crawl(start_url: str, on_pages=None) -> dict:
    """Returns {"status": ok|little|blocked|unreachable, "pages": [...]}."""
    async with new_client() as client:
        try:
            home, links = await _fetch_page(client, start_url)
        except BlockedAddress:
            logger.warning(f"Blocked website fetch: {start_url}")
            return {"status": "blocked", "pages": []}
        except (FetchError, httpx.HTTPError, UnicodeError) as e:
            logger.info(f"Website unreachable {start_url}: {e}")
            return {"status": "unreachable", "pages": []}
        site = _host(urlsplit(home["url"]).hostname)
        pages, seen = [home], {home["url"], _clean_url(start_url)}
        queue = _candidates(links, site, seen)
        sem = asyncio.Semaphore(4)

        async def one(u):
            async with sem:
                try:
                    return await _fetch_page(client, u)
                except (BlockedAddress, FetchError, httpx.HTTPError, UnicodeError):
                    return None

        loop = asyncio.get_running_loop()
        deadline = loop.time() + CRAWL_BUDGET_S
        per_prefix = {}
        while queue and len(pages) < MAX_PAGES and loop.time() < deadline:
            batch = []
            for u in queue:
                if len(batch) >= MAX_PAGES - len(pages):
                    break
                prefix = (urlsplit(u).path.strip("/").split("/") or [""])[0]
                if per_prefix.get(prefix, 0) < MAX_PER_PREFIX:
                    per_prefix[prefix] = per_prefix.get(prefix, 0) + 1
                    batch.append(u)
            if not batch:
                break
            queue = [u for u in queue if u not in batch]
            seen.update(batch)
            try:
                results = await asyncio.wait_for(asyncio.gather(*[one(u) for u in batch]), deadline - loop.time())
            except asyncio.TimeoutError:
                break
            more = []
            for r in results:
                if r and r[0]["url"] not in {p["url"] for p in pages} and len(pages) < MAX_PAGES:
                    pages.append(r[0])
                    more += r[1]
            if on_pages:
                await on_pages(len(pages))
            queue = [u for u in queue + _candidates(more, site, seen) if u not in seen]
    total = sum(len(p["text"]) for p in pages)
    return {"status": "ok" if total >= LITTLE_TEXT else "little", "pages": pages}
