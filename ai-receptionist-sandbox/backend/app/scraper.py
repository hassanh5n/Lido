import asyncio
from urllib.parse import urldefrag, urljoin, urlparse

import httpx
import trafilatura
from bs4 import BeautifulSoup
from fastapi import HTTPException

from app.config import settings
from app.security import assert_public_url

SIGNAL_KEYWORDS = (
    "service",
    "treatment",
    "price",
    "pricing",
    "menu",
    "book",
    "hour",
    "contact",
    "about",
    "faq",
)

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; ReceptionistBot/1.0)"}


async def _ssrf_request_hook(request: httpx.Request) -> None:
    """Re-validate every outbound URL (including redirect targets) before connecting."""
    await asyncio.to_thread(assert_public_url, str(request.url))


def _extract_text(html: str) -> str:
    return (trafilatura.extract(html, include_tables=True, include_comments=False) or "").strip()


def _collect_subpage_urls(homepage_url: str, html: str) -> list[str]:
    base_parsed = urlparse(homepage_url)
    base_clean, _ = urldefrag(homepage_url)
    soup = BeautifulSoup(html, "html.parser")
    scored: list[tuple[int, int, str]] = []
    seen = {base_clean.rstrip("/")}

    for idx, tag in enumerate(soup.find_all("a", href=True)):
        href = tag["href"].strip()
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue

        resolved, _ = urldefrag(urljoin(homepage_url, href))
        parsed = urlparse(resolved)
        if parsed.scheme not in ("http", "https") or parsed.netloc != base_parsed.netloc:
            continue

        normalized = resolved.rstrip("/")
        if normalized in seen:
            continue

        haystack = f"{parsed.path} {tag.get_text(' ', strip=True)}".lower()
        match_ranks = [
            rank for rank, kw in enumerate(SIGNAL_KEYWORDS) if kw in haystack
        ]
        if match_ranks:
            seen.add(normalized)
            scored.append((min(match_ranks), idx, resolved))

    scored.sort(key=lambda item: (item[0], item[1]))
    return [url for _, _, url in scored[:4]]


async def _fetch_jina_fallback(url: str) -> str:
    headers = dict(HEADERS)
    if settings.jina_api_key:
        headers["Authorization"] = f"Bearer {settings.jina_api_key}"

    async with httpx.AsyncClient(
        timeout=6.0,
        follow_redirects=True,
        max_redirects=3,
        headers=headers,
        event_hooks={"request": [_ssrf_request_hook]},
    ) as client:
        try:
            resp = await client.get(f"https://r.jina.ai/{url}")
            if resp.is_success:
                return resp.text.strip()
        except httpx.HTTPError:
            return ""
    return ""


async def scrape_website(url: str) -> tuple[str, int]:
    """Scrape homepage and up to 4 relevant internal subpages, returning (text, pages_scraped)."""
    safe_url = await asyncio.to_thread(assert_public_url, url)
    sections: list[str] = []
    pages_scraped = 0

    async with httpx.AsyncClient(
        timeout=5.0,
        follow_redirects=True,
        max_redirects=3,
        headers=HEADERS,
        event_hooks={"request": [_ssrf_request_hook]},
    ) as client:
        homepage_html = ""
        homepage_final_url = safe_url
        try:
            home_resp = await client.get(safe_url)
            if home_resp.is_success:
                homepage_html = home_resp.text
                homepage_final_url = str(home_resp.url)
                pages_scraped += 1
                home_text = _extract_text(homepage_html)
                if home_text:
                    sections.append(f"\n--- PAGE: {homepage_final_url} ---\n{home_text}")
        except httpx.HTTPError:
            homepage_html = ""

        if homepage_html:
            subpage_urls = _collect_subpage_urls(homepage_final_url, homepage_html)
            if subpage_urls:
                responses = await asyncio.gather(
                    *(client.get(sub_url) for sub_url in subpage_urls),
                    return_exceptions=True,
                )
                for sub_url, resp in zip(subpage_urls, responses):
                    if isinstance(resp, Exception) or not resp.is_success:
                        continue
                    pages_scraped += 1
                    sub_text = _extract_text(resp.text)
                    if sub_text:
                        sections.append(f"\n--- PAGE: {resp.url} ---\n{sub_text}")

    combined_text = "\n".join(sections).strip()

    if len(combined_text) < 300:
        jina_text = await _fetch_jina_fallback(safe_url)
        if jina_text and len(jina_text) > len(combined_text):
            combined_text = f"\n--- PAGE: {safe_url} ---\n{jina_text}".strip()
            pages_scraped = max(pages_scraped, 1)

    if len(combined_text) < 100:
        raise HTTPException(
            status_code=422,
            detail="Could not extract readable text from this website.",
        )

    return combined_text[:25000], pages_scraped
