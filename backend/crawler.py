import asyncio
import re
from urllib.parse import urlsplit, urljoin, urlunsplit
import httpx
from bs4 import BeautifulSoup
from safe_fetch import safe_get, new_client, BlockedAddress, FetchError
from core import logger

MAX_PAGES = 15
MAX_PER_PREFIX = 2
PAGE_TEXT_CAP = 20_000
PAGE_TIMEOUT_S = 10
CRAWL_BUDGET_S = 60
PARALLEL = 5
LITTLE_TEXT = 200
MAX_SITEMAPS = 5
KEYWORDS = {"pricing": 7, "price": 6, "plan": 5, "service": 5, "product": 4, "rate": 4, "cost": 4, "fee": 4, "menu": 4,
            "about": 4, "contact": 4, "faq": 5, "question": 3, "area": 4, "location": 3, "hour": 4, "warrant": 4,
            "guarantee": 4, "refund": 4, "return": 3, "shipping": 3, "terms": 3, "policy": 3, "polic": 3, "support": 3,
            "how-it-works": 3, "emergency": 3, "book": 2, "schedule": 2, "special": 2, "coupon": 2}
SKIP_EXT = re.compile(r"\.(pdf|jpe?g|png|gif|webp|svg|zip|docx?|xlsx?|mp4|mp3|css|js|json|xml|txt|ico|woff2?)$", re.I)
SKIP_PATH = re.compile(r"(login|log-in|signin|sign-in|signup|sign-up|register|cart|checkout|account|dashboard|/app(/|$)|wp-admin|wp-json|"
                       r"feed|/tag/|/tags/|/category/|/categories/|/author/|/page/\d|privacy|cookie|/blog|/news|/press|/20\d\d/)", re.I)


def _host(h: str) -> str:
    return (h or "").lower().removeprefix("www.")


def _clean_url(u: str) -> str:
    p = urlsplit(u)
    return urlunsplit((p.scheme, p.netloc.lower(), p.path.rstrip("/") or "/", p.query, ""))


def _key(u: str) -> str:
    p = urlsplit(u)
    return _host(p.hostname) + (p.path.rstrip("/") or "/")


def parse_page(html: str, base: str):
    soup = BeautifulSoup(html, "lxml")
    links = [(urljoin(base, a["href"]), a.get_text(" ", strip=True)[:80]) for a in soup.find_all("a", href=True)]
    canon = soup.find("link", rel="canonical", href=True)
    for t in soup(["script", "style", "noscript", "svg", "iframe", "template", "form"]):
        t.decompose()
    title = (soup.title.get_text(strip=True) if soup.title else "")[:200]
    meta = soup.find("meta", attrs={"name": "description"})
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in soup.get_text("\n").splitlines()]
    text = "\n".join(ln for ln in lines if ln)
    if meta and meta.get("content"):
        text = f"{meta['content'].strip()}\n{text}"
    return title, text[:PAGE_TEXT_CAP], links, (urljoin(base, canon["href"]) if canon else None)


def _score(url: str, anchor: str) -> int:
    s = (urlsplit(url).path + " " + anchor).lower()
    return sum(w for k, w in KEYWORDS.items() if k in s) - urlsplit(url).path.count("/")


def _candidates(links, site: str, seen: set) -> list:
    out = {}
    for url, anchor in links:
        p = urlsplit(url)
        if p.scheme not in ("http", "https") or _host(p.hostname) != site or p.query:
            continue
        if SKIP_EXT.search(p.path) or SKIP_PATH.search(p.path):
            continue
        u = _clean_url(url)
        if _key(u) not in seen:
            out[u] = max(out.get(u, -99), _score(u, anchor))
    return sorted(out, key=lambda u: -out[u])


async def _fetch_page(client, url: str):
    final, ctype, body = await asyncio.wait_for(safe_get(client, url), PAGE_TIMEOUT_S)
    if "html" not in ctype.lower():
        raise FetchError("not html")
    title, text, links, canon = parse_page(body.decode("utf-8", errors="replace"), final)
    same = canon and _host(urlsplit(canon).hostname) == _host(urlsplit(final).hostname)
    to_home = canon and (urlsplit(canon).path.rstrip("/") == "") and urlsplit(final).path.rstrip("/") != ""
    url = _clean_url(canon if same and not to_home else final)
    return {"url": url, "title": title, "text": text}, links


async def _get_text(client, url: str) -> str:
    try:
        _, _, body = await asyncio.wait_for(safe_get(client, url), PAGE_TIMEOUT_S)
        return body.decode("utf-8", errors="replace")
    except (BlockedAddress, FetchError, httpx.HTTPError, UnicodeError, asyncio.TimeoutError):
        return ""


async def sitemap_links(client, origin: str) -> list:
    """URLs from robots.txt Sitemap: lines, /sitemap.xml and /sitemap_index.xml (one level of sitemap index)."""
    robots = await _get_text(client, f"{origin}/robots.txt")
    maps = [ln.split(":", 1)[1].strip() for ln in robots.splitlines() if ln.lower().startswith("sitemap:")]
    maps += [f"{origin}/sitemap.xml", f"{origin}/sitemap_index.xml"]
    urls, done = [], set()
    while maps and len(done) < MAX_SITEMAPS:
        m = maps.pop(0)
        if m in done:
            continue
        done.add(m)
        xml = await _get_text(client, m)
        locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", xml)
        if "<sitemapindex" in xml:
            maps += locs
        else:
            urls += locs
    return [(u, "") for u in urls]


async def crawl(start_url: str, on_pages=None) -> dict:
    """Home page links + sitemap, same site (www/non-www/post-redirect host), best ~15 pages. {"status", "pages"}."""
    async with new_client() as client:
        try:
            home, links = await _fetch_page(client, start_url)
        except BlockedAddress:
            logger.warning(f"Blocked website fetch: {start_url}")
            return {"status": "blocked", "pages": []}
        except (FetchError, httpx.HTTPError, UnicodeError, asyncio.TimeoutError) as e:
            logger.info(f"Website unreachable {start_url}: {e}")
            return {"status": "unreachable", "pages": []}
        hp = urlsplit(home["url"])
        site = _host(hp.hostname)
        links += await sitemap_links(client, f"{hp.scheme}://{hp.netloc}")
        pages, seen = [home], {_key(home["url"]), _key(_clean_url(start_url))}
        queue = _candidates(links, site, seen)
        sem = asyncio.Semaphore(PARALLEL)

        async def one(u):
            async with sem:
                try:
                    return await _fetch_page(client, u)
                except (BlockedAddress, FetchError, httpx.HTTPError, UnicodeError, asyncio.TimeoutError):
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
            seen.update(_key(u) for u in batch)
            try:
                results = await asyncio.wait_for(asyncio.gather(*[one(u) for u in batch]), deadline - loop.time())
            except asyncio.TimeoutError:
                break
            more = []
            have = {_key(p["url"]) for p in pages}
            for r in results:
                if r and _key(r[0]["url"]) not in have and len(r[0]["text"]) >= LITTLE_TEXT and len(pages) < MAX_PAGES:
                    pages.append(r[0])
                    have.add(_key(r[0]["url"]))
                    more += r[1]
            if on_pages:
                await on_pages(len(pages))
            queue = [u for u in queue + _candidates(more, site, seen) if _key(u) not in seen]
    total = sum(len(p["text"]) for p in pages)
    return {"status": "ok" if total >= LITTLE_TEXT else "little", "pages": pages}
