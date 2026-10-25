import asyncio
import ipaddress
import socket
from urllib.parse import urlsplit, urljoin
import httpx

MAX_BYTES = 2_000_000
TIMEOUT = httpx.Timeout(8.0, connect=5.0)
UA = "Mozilla/5.0 (compatible; BookedStudyBot/1.0; +reads the owner's own site)"
BLOCKED_SUFFIXES = (".localhost", ".local", ".internal", ".lan", ".home", ".corp", ".intranet")


class BlockedAddress(Exception):
    pass


class FetchError(Exception):
    pass


def _public_ip(ip: str) -> bool:
    a = ipaddress.ip_address(ip)
    if a.version == 6 and a.ipv4_mapped:
        a = a.ipv4_mapped
    return a.is_global and not (a.is_private or a.is_loopback or a.is_link_local or a.is_multicast
                                or a.is_reserved or a.is_unspecified)


async def resolve_public(host: str) -> str:
    """Resolves host and returns one IP, only if every resolved address is public."""
    h = host.lower().rstrip(".")
    if h == "localhost" or h.endswith(BLOCKED_SUFFIXES) or "." not in h and ":" not in h:
        raise BlockedAddress(host)
    loop = asyncio.get_running_loop()
    try:
        infos = await asyncio.wait_for(loop.getaddrinfo(h, None, type=socket.SOCK_STREAM), 5)
    except (OSError, asyncio.TimeoutError) as e:
        raise FetchError(f"DNS failed: {e}")
    ips = sorted({i[4][0] for i in infos}, key=lambda ip: ":" in ip)
    if not ips or not all(_public_ip(ip) for ip in ips):
        raise BlockedAddress(host)
    return ips[0]


async def safe_get(client: httpx.AsyncClient, url: str, max_redirects: int = 5):
    """GET with the connection pinned to a vetted public IP; every redirect hop is re-checked."""
    for _ in range(max_redirects + 1):
        p = urlsplit(url)
        if p.scheme not in ("http", "https") or not p.hostname or p.username or p.password:
            raise BlockedAddress(url)
        try:
            port = p.port or (443 if p.scheme == "https" else 80)
        except ValueError:
            raise BlockedAddress(url)
        if port not in (80, 443):
            raise BlockedAddress(url)
        ip = await resolve_public(p.hostname)
        netloc = f"[{ip}]" if ":" in ip else ip
        pinned = f"{p.scheme}://{netloc}:{port}{p.path or '/'}" + (f"?{p.query}" if p.query else "")
        headers = {"Host": p.hostname, "User-Agent": UA, "Accept": "text/html,application/xhtml+xml"}
        ext = {"sni_hostname": p.hostname} if p.scheme == "https" else {}
        async with client.stream("GET", pinned, headers=headers, extensions=ext) as r:
            if r.status_code in (301, 302, 303, 307, 308):
                loc = r.headers.get("location")
                if not loc:
                    raise FetchError("redirect without location")
                url = urljoin(url, loc)
                continue
            if r.status_code >= 400:
                raise FetchError(f"HTTP {r.status_code}")
            body = bytearray()
            async for chunk in r.aiter_bytes():
                body += chunk
                if len(body) > MAX_BYTES:
                    break
            return url, r.headers.get("content-type", ""), bytes(body)
    raise FetchError("too many redirects")


def new_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=False, trust_env=False)
