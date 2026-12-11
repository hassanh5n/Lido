import asyncio
import json
import re
from dataclasses import dataclass, field
from xml.etree import ElementTree
from urllib.parse import urldefrag, urljoin, urlparse

import httpx
from bs4 import BeautifulSoup
from fastapi import HTTPException

from app.config import settings
from app.schemas import ServiceItem
from app.security import assert_public_url
from app.table_parser import detect_currency, normalize_price, parse_price_tables

MAX_SUBPAGES = 5
PAGE_CHAR_CAP = 5000
TOTAL_CHAR_CAP = 16000
MAX_HTML_BYTES = 3_000_000
MAX_SITEMAP_BYTES = 2_000_000
MAX_JINA_BYTES = 1_000_000

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0 Safari/537.36 ReceptionistBot/1.1"
    ),
    "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

# (priority, pattern) matched against the URL path words + anchor text. Lower = fetched first.
LINK_RULES = [
    (0, re.compile(r"\b(services?|treatments?|pricing|prices?|price list|fees?|tariffs?|rates?|rate card|menu|packages?|offerings?|procedures?)\b")),
    (1, re.compile(r"\b(book(ing)?|appointments?|reservations?)\b")),
    (2, re.compile(r"\b(contact|locations?|branch(es)?|hours|visit|find us)\b")),
    (3, re.compile(r"\b(about|faqs?)\b")),
]
LINK_NEGATIVE = re.compile(
    r"customer service|terms of service|service agreement|careers?|jobs?|privacy|shipping|refund|returns?|cookie"
)
BLOCKED_PATH = re.compile(
    r"/(products?|collections?|cart|account|checkout|search|blogs?|news|policies|login|register|wp-admin|tag)(/|$)", re.I
)
SKIP_EXT = (".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp", ".pdf", ".zip", ".mp4", ".css", ".js", ".ico")
CANDIDATE_PATHS = (
    "/services", "/pages/services", "/pricing", "/prices", "/fees", "/tariff",
    "/menu", "/price-list", "/treatments", "/packages",
)
BOOKING_TEXT = re.compile(r"\b(book|appointment|reserve|reservation)\b", re.I)

PRICE_ANY_RE = re.compile(r"(?:PKR|Rs\.?|₨|USD|AED|\$|£|€)\s*\d|\d[\d,]{2,}\s*(?:PKR|Rs\.?|/-)", re.I)
HOURS_RE = re.compile(
    r"(?i)(?:\b(?:mon|tue|wed|thu|fri|sat|sun)[a-z]*\b|\b(?:daily|every ?day|open(?:ing)? hours?|hours?)\b)"
    r".{0,60}?\d{1,2}(?::\d{2})?\s*(?:am|pm|a\.m\.|p\.m\.)"
)
NOISE_SELECTORS = [
    "script", "style", "noscript", "svg", "iframe", "template", "nav", "[role='navigation']",
    "#cart", "[id*='cart-drawer']", "[class*='cart-drawer']", "[id*='mini-cart']", "[class*='mini-cart']",
    "[id*='cookie']", "[class*='cookie']",
]


@dataclass
class PageData:
    url: str
    prose: str
    services: list[ServiceItem]
    hints: dict[str, list[str]]
    links: list[tuple[str, str]]
    currency: str
    products: set[str] = field(default_factory=set)  # normalized names of retail product links


@dataclass
class ScrapeResult:
    text: str
    pages_scraped: int
    services: list[ServiceItem] = field(default_factory=list)
    currency: str = ""
    booking_url: str = ""
    hints: dict[str, list[str]] = field(default_factory=dict)
    products: set[str] = field(default_factory=set)
    warnings: list[str] = field(default_factory=list)


def _declared_size_exceeds(headers: httpx.Headers, maximum: int) -> bool:
    value = headers.get("content-length")
    if not value:
        return False
    try:
        return int(value) > maximum
    except ValueError:
        return True


# ---------------------------------------------------------------- networking

async def _ssrf_request_hook(request: httpx.Request) -> None:
    """Re-validate every outbound URL (including redirect targets) before connecting."""
    await asyncio.to_thread(assert_public_url, str(request.url))


def _client(timeout: float = 8.0) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        timeout=httpx.Timeout(timeout, connect=4.0),
        follow_redirects=True,
        trust_env=False,
        max_redirects=3,
        headers=HEADERS,
        event_hooks={"request": [_ssrf_request_hook]},
    )


async def _get_html(client: httpx.AsyncClient, url: str) -> httpx.Response | None:
    try:
        async with client.stream("GET", url) as response:
            if not response.is_success:
                return None
            content_type = response.headers.get("content-type", "")
            if ("html" not in content_type and content_type) or _declared_size_exceeds(response.headers, MAX_HTML_BYTES):
                return None
            body = bytearray()
            async for chunk in response.aiter_bytes():
                body.extend(chunk)
                if len(body) > MAX_HTML_BYTES:
                    return None
            resp = httpx.Response(
                response.status_code, headers=response.headers, content=bytes(body), request=response.request
            )
    except (httpx.HTTPError, HTTPException):
        return None
    ctype = resp.headers.get("content-type", "")
    if not resp.is_success or ("html" not in ctype and ctype):
        return None
    return resp


async def _fetch_jina(url: str) -> str:
    headers = dict(HEADERS)
    headers.update({
        "X-Engine": "browser",
        "X-Return-Format": "markdown",
        "X-With-Links-Summary": "true",
    })
    if settings.jina_api_key:
        headers["Authorization"] = f"Bearer {settings.jina_api_key}"
    async with httpx.AsyncClient(
        timeout=12.0, follow_redirects=True, max_redirects=3, headers=headers, trust_env=False,
        event_hooks={"request": [_ssrf_request_hook]},
    ) as client:
        try:
            async with client.stream("GET", f"https://r.jina.ai/{url}") as resp:
                if not resp.is_success or _declared_size_exceeds(resp.headers, MAX_JINA_BYTES):
                    return ""
                body = bytearray()
                async for chunk in resp.aiter_bytes():
                    body.extend(chunk)
                    if len(body) > MAX_JINA_BYTES:
                        return ""
                return bytes(body).decode(resp.encoding or "utf-8", errors="replace").strip()
        except (httpx.HTTPError, HTTPException):
            return ""


# ---------------------------------------------------------------- link selection

def _host(url: str) -> str:
    host = urlparse(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def _same_site(url: str, base_url: str) -> bool:
    host, base_host = _host(url), _host(base_url)
    return host == base_host or host.endswith("." + base_host) or base_host.endswith("." + host)


def _extract_links(soup: BeautifulSoup, base_url: str) -> list[tuple[str, str]]:
    links = []
    for tag in soup.find_all("a", href=True):
        href = tag["href"].strip()
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        resolved, _ = urldefrag(urljoin(base_url, href))
        if urlparse(resolved).scheme in ("http", "https"):
            links.append((resolved, tag.get_text(" ", strip=True)))
    return links


def _rank_links(base_url: str, links: list[tuple[str, str]]) -> list[str]:
    seen = {urldefrag(base_url)[0].rstrip("/")}
    scored: list[tuple[int, int, str]] = []
    for idx, (url, text) in enumerate(links):
        parsed = urlparse(url)
        key = url.rstrip("/")
        if (
            not _same_site(url, base_url)
            or key in seen
            or BLOCKED_PATH.search(parsed.path)
            or parsed.path.lower().endswith(SKIP_EXT)
        ):
            continue
        words = re.sub(r"[-_/.]+", " ", parsed.path.lower()) + " " + text.lower()
        if LINK_NEGATIVE.search(words):
            continue
        ranks = [prio for prio, pat in LINK_RULES if pat.search(words)]
        if ranks:
            seen.add(key)
            scored.append((min(ranks), idx, url))
    scored.sort()
    return [u for _, _, u in scored[:MAX_SUBPAGES]]


async def _sitemap_urls(client: httpx.AsyncClient, base_url: str) -> list[str]:
    """Find service pages that are absent from menus or use less common URL paths."""
    origin = f"{urlparse(base_url).scheme}://{urlparse(base_url).netloc}"

    async def read_map(url: str) -> tuple[bool, list[str]]:
        try:
            async with client.stream("GET", url) as response:
                if not response.is_success or _declared_size_exceeds(response.headers, MAX_SITEMAP_BYTES):
                    return False, []
                body = bytearray()
                async for chunk in response.aiter_bytes():
                    body.extend(chunk)
                    if len(body) > MAX_SITEMAP_BYTES:
                        return False, []
                content = bytes(body)
            root = ElementTree.fromstring(content)
        except (httpx.HTTPError, ElementTree.ParseError, ValueError):
            return False, []
        kind = root.tag.rsplit("}", 1)[-1].lower()
        locations = [
            child.text.strip()
            for child in root.iter()
            if child.tag.rsplit("}", 1)[-1].lower() == "loc" and child.text and child.text.strip()
        ]
        return kind == "sitemapindex", locations

    roots = [urljoin(origin, path) for path in ("/sitemap.xml", "/sitemap_index.xml", "/wp-sitemap.xml")]
    results = await asyncio.gather(*(read_map(url) for url in roots))
    page_urls: list[str] = []
    child_maps: list[str] = []
    for is_index, locations in results:
        (child_maps if is_index else page_urls).extend(locations)

    if child_maps:
        child_maps = [url for url in child_maps if _same_site(url, base_url)][:4]
        children = await asyncio.gather(*(read_map(url) for url in child_maps))
        page_urls.extend(url for _, locations in children for url in locations)

    return list(dict.fromkeys(url for url in page_urls if _same_site(url, base_url)))[:500]


PRODUCT_PATH = re.compile(r"/products?/", re.I)


def _product_names(links: list[tuple[str, str]]) -> set[str]:
    """Anchor texts that link to /product(s)/ pages are retail items, never bookable services."""
    names = set()
    for url, text in links:
        if PRODUCT_PATH.search(urlparse(url).path):
            norm = re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()
            if norm:
                names.add(norm)
    return names


def _find_booking_url(base_url: str, links: list[tuple[str, str]]) -> str:
    for url, text in links:
        if BOOKING_TEXT.search(text) and len(text) < 40:
            return url
    return ""


# ---------------------------------------------------------------- page processing

def _extract_hints(soup: BeautifulSoup) -> dict[str, list[str]]:
    """Cheap, reliable facts: metadata, JSON-LD, tel:/mailto: links (with their branch heading), hours lines."""
    hints: dict[str, list[str]] = {"site": [], "phones": [], "emails": [], "hours": [], "address": []}

    if soup.title and soup.title.string:
        hints["site"].append(f"title: {soup.title.string.strip()}")
    for prop in ("og:site_name", "description", "og:description"):
        tag = soup.find("meta", attrs={"property": prop}) or soup.find("meta", attrs={"name": prop})
        if tag and tag.get("content", "").strip():
            hints["site"].append(f"{prop}: {tag['content'].strip()[:240]}")

    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "")
        except (json.JSONDecodeError, TypeError):
            continue
        stack = data if isinstance(data, list) else [data]
        while stack:
            node = stack.pop()
            if isinstance(node, list):
                stack.extend(node)
                continue
            if not isinstance(node, dict):
                continue
            stack.extend(v for v in node.values() if isinstance(v, (dict, list)))
            ntype = json.dumps(node.get("@type", ""))
            if not re.search(r"Business|Salon|Spa|Store|Restaurant|Clinic|Organization|Dentist|Physician", ntype):
                continue
            if node.get("name"):
                hints["site"].append(f"schema name: {node['name']}")
            if node.get("telephone"):
                hints["phones"].append(str(node["telephone"]))
            addr = node.get("address")
            if isinstance(addr, dict):
                parts = [addr.get(k) for k in ("streetAddress", "addressLocality", "addressRegion", "addressCountry")]
                hints["address"].append(", ".join(str(p) for p in parts if p and not isinstance(p, dict)))
            elif isinstance(addr, str):
                hints["address"].append(addr)
            oh = node.get("openingHours")
            if oh:
                hints["hours"].append(" ".join(oh) if isinstance(oh, list) else str(oh))
            for spec in node.get("openingHoursSpecification", []) or []:
                if isinstance(spec, dict):
                    days = spec.get("dayOfWeek", "")
                    days = ", ".join(days) if isinstance(days, list) else str(days)
                    hints["hours"].append(f"{days} {spec.get('opens', '')}-{spec.get('closes', '')}".strip())

    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if href.lower().startswith("tel:"):
            number = href[4:].strip()
            heading = a.find_previous(["h1", "h2", "h3", "h4", "h5", "h6"])
            label = heading.get_text(" ", strip=True)[:40] if heading else ""
            hints["phones"].append(f"{label}: {number}" if label else number)
        elif href.lower().startswith("mailto:"):
            hints["emails"].append(href[7:].split("?")[0].strip())

    for node in soup.find_all(string=True):
        if node.parent.name in ("script", "style", "noscript", "template"):
            continue
        line = " ".join(str(node).split())
        if line and len(line) < 200 and HOURS_RE.search(line):
            hints["hours"].append(line)

    return {k: list(dict.fromkeys(v)) for k, v in hints.items() if v}


def _json_nodes(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from _json_nodes(child)
    elif isinstance(value, list):
        for child in value:
            yield from _json_nodes(child)


def _schema_types(node: dict) -> set[str]:
    value = node.get("@type", [])
    values = value if isinstance(value, list) else [value]
    return {str(item).rsplit("/", 1)[-1].lower() for item in values if item}


def _schema_price(value, fallback_currency: str) -> str:
    offers = value if isinstance(value, list) else [value]
    for offer in offers:
        if not isinstance(offer, dict):
            continue
        spec = offer.get("priceSpecification") or {}
        if isinstance(spec, list):
            spec = next((item for item in spec if isinstance(item, dict)), {})
        if not isinstance(spec, dict):
            spec = {}
        raw = offer.get("price")
        if raw is None or raw == "":
            raw = spec.get("price")
        if raw is None or raw == "":
            low = spec.get("minPrice") or offer.get("lowPrice")
            high = spec.get("maxPrice") or offer.get("highPrice")
            raw = f"{low} - {high}" if low and high else low or high
        if raw is not None:
            currency = str(offer.get("priceCurrency") or spec.get("priceCurrency") or fallback_currency)
            return normalize_price(str(raw), currency)
    return "Not listed"


def _extract_schema_services(soup: BeautifulSoup, currency: str = "") -> list[ServiceItem]:
    """Read explicitly marked services and their offers before removing JSON-LD scripts."""
    services: list[ServiceItem] = []
    seen: set[str] = set()
    service_types = {"service", "medicalprocedure"}
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "")
        except (json.JSONDecodeError, TypeError):
            continue
        for node in _json_nodes(data):
            types = _schema_types(node)
            if "offer" in types:
                item, offer = node.get("itemOffered"), node
                if not isinstance(item, dict) or not (_schema_types(item) & service_types):
                    continue
            elif types & service_types:
                item, offer = node, node.get("offers") or {}
            else:
                continue
            name = item.get("name")
            if not isinstance(name, str) or not name.strip():
                continue
            price = _schema_price(offer, currency)
            key = name.strip().casefold()
            if key in seen:
                continue
            seen.add(key)
            category = item.get("serviceType") or item.get("category") or ""
            description = item.get("description") or ""
            services.append(ServiceItem(
                name=name.strip(),
                category=category if isinstance(category, str) else "",
                price=price,
                notes=description.strip()[:500] if isinstance(description, str) else "",
            ))
    return services


def _strip_noise(soup: BeautifulSoup) -> None:
    for selector in NOISE_SELECTORS:
        for el in soup.select(selector):
            el.decompose()


def _plain_text(soup: BeautifulSoup) -> str:
    lines = [" ".join(l.split()) for l in soup.get_text("\n").splitlines()]
    return "\n".join(dict.fromkeys(l for l in lines if l))  # drops repeated menu/footer lines


def _prose(soup: BeautifulSoup) -> str:
    # Local-business menus are short cards, not article prose. Keep visible DOM text so
    # article-focused extraction does not discard service cards from otherwise long pages.
    return _plain_text(soup)


def process_page(html: str, url: str, fallback_currency: str = "") -> PageData:
    soup = BeautifulSoup(html, "html.parser")
    links = _extract_links(soup, url)
    currency = detect_currency(soup.get_text(" ")) or fallback_currency
    hints = _extract_hints(soup)
    structured_services = _extract_schema_services(soup, currency)
    _strip_noise(soup)
    services = parse_price_tables(soup, currency).services
    services.extend(structured_services)
    return PageData(
        url=url, prose=_prose(soup), services=services, hints=hints, links=links,
        currency=currency, products=_product_names(links),
    )


# ---------------------------------------------------------------- orchestration

def _merge_hints(pages: list[PageData], booking_url: str) -> dict[str, list[str]]:
    merged: dict[str, list[str]] = {}
    for page in pages:
        for key, vals in page.hints.items():
            merged.setdefault(key, [])
            merged[key].extend(v for v in vals if v not in merged[key])
    if booking_url:
        merged["booking page"] = [booking_url]
    return merged


def _format_hints(hints: dict[str, list[str]]) -> str:
    if not hints:
        return ""
    lines = ["=== QUICK FACTS (page metadata, structured data, links) ==="]
    lines += [f"{key}: " + " | ".join(vals[:10]) for key, vals in hints.items()]
    return "\n".join(lines)


async def scrape_website(url: str) -> ScrapeResult:
    """Scrape the homepage and the most relevant internal pages.

    Price tables are parsed deterministically (see table_parser); everything else is returned
    as prose for the LLM.
    """
    safe_url = await asyncio.to_thread(assert_public_url, url)
    warnings: list[str] = []
    pages: list[PageData] = []

    async with _client() as client:
        try:
            home_resp = await _get_html(client, safe_url)
        except (httpx.HTTPError, HTTPException):
            home_resp = None
        home: PageData | None = None
        if home_resp is not None:
            home = process_page(home_resp.text, str(home_resp.url))
            pages.append(home)
        else:
            warnings.append("The homepage could not be fetched directly; used a fallback renderer.")

        base = str(home_resp.url) if home_resp is not None else safe_url
        sitemap_urls = await _sitemap_urls(client, base)
        candidates = list(home.links if home else [])
        candidates.extend((url, "") for url in sitemap_urls)
        sub_urls = _rank_links(base, candidates)
        has_services_page = any(
            LINK_RULES[0][1].search(re.sub(r"[-_/.]+", " ", urlparse(u).path.lower())) for u in sub_urls
        )
        if home and not has_services_page:
            probes = [urljoin(base, p) for p in CANDIDATE_PATHS if urljoin(base, p).rstrip("/") not in {u.rstrip("/") for u in sub_urls}]
            found = [r for r in await asyncio.gather(*(_get_html(client, p) for p in probes[:4])) if r is not None]
            sub_urls = [str(r.url) for r in found[:2]] + sub_urls
            sub_urls = list(dict.fromkeys(sub_urls))[:MAX_SUBPAGES]
            fetched = {str(r.url): r for r in found}
        else:
            fetched = {}

        todo = [u for u in sub_urls if u not in fetched]
        responses = await asyncio.gather(*(_get_html(client, u) for u in todo))
        fetched.update({u: r for u, r in zip(todo, responses) if r is not None})

    fallback_currency = home.currency if home else ""
    for u in sub_urls:
        resp = fetched.get(u)
        if resp is not None:
            pages.append(process_page(resp.text, str(resp.url), fallback_currency))

    services = [s for p in pages for s in p.services]
    all_prose = "\n".join(p.prose for p in pages)
    booking_url = _find_booking_url(base, home.links) if home else ""

    # JS-rendered shell, blocked bot, or no prices anywhere: ask the Jina reader for a rendered copy.
    thin = len(all_prose) < 500 and not services
    no_prices = not services and not PRICE_ANY_RE.search(all_prose)
    if thin or no_prices:
        targets = [safe_url] + [
            u for u in sub_urls
            if LINK_RULES[0][1].search(re.sub(r"[-_/.]+", " ", urlparse(u).path.lower()))
        ][:2]
        rendered = await asyncio.gather(*(_fetch_jina(t) for t in targets))
        extra = [(t, r[:8000]) for t, r in zip(targets, rendered) if r and (thin or PRICE_ANY_RE.search(r))]
        if extra:
            warnings.append("Site content looked JavaScript-rendered; used a fallback renderer for part of it.")
            for t, r in extra:
                pages.append(PageData(url=t, prose=r, services=[], hints={}, links=[], currency=""))
            all_prose = "\n".join(p.prose for p in pages)

    if len(all_prose) < 100 and not services:
        raise HTTPException(status_code=422, detail="Could not extract readable text from this website.")

    # Pages most likely to hold services/prices first, so truncation never cuts them off.
    def page_rank(p: PageData) -> int:
        words = re.sub(r"[-_/.]+", " ", urlparse(p.url).path.lower())
        return min([prio for prio, pat in LINK_RULES if pat.search(words)] or [4 if urlparse(p.url).path.strip("/") else 2])

    sections = []
    for p in sorted(pages, key=page_rank):
        if p.prose.strip():
            sections.append(f"--- PAGE: {p.url} ---\n{p.prose.strip()[:PAGE_CHAR_CAP]}")

    hints = _merge_hints(pages, booking_url)
    text = "\n\n".join(filter(None, [_format_hints(hints), *sections]))[:TOTAL_CHAR_CAP]
    return ScrapeResult(
        text=text,
        pages_scraped=len(pages),
        services=services,
        currency=fallback_currency,
        booking_url=booking_url,
        hints=hints,
        products=set().union(*(p.products for p in pages)) if pages else set(),
        warnings=warnings,
    )
