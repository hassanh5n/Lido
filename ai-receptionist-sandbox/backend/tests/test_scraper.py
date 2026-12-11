import asyncio
import sys
from pathlib import Path

import httpx
import pytest

from app import scraper

T = Path(__file__).parent
HOME = (T / "ngents_home_fixture.html").read_text()
SERVICES = (T / "ngents_services_fixture.html").read_text()
CONTACT = (T / "ngents_contact_fixture.html").read_text()
PAGES = {"/": HOME, "/pages/services": SERVICES, "/pages/contact": CONTACT, "/pages/about-us": "<html><body><p>About NGents, a men's salon.</p></body></html>"}


def make_client(requests_seen):
    def handler(request: httpx.Request) -> httpx.Response:
        requests_seen.append(str(request.url))
        body = PAGES.get(request.url.path)
        if request.url.host == "r.jina.ai" or body is None:
            return httpx.Response(404, text="")
        return httpx.Response(200, text=body, headers={"content-type": "text/html; charset=utf-8"})

    return lambda timeout=8.0: httpx.AsyncClient(
        transport=httpx.MockTransport(handler), follow_redirects=True, headers=scraper.HEADERS
    )


@pytest.fixture
def seen(monkeypatch):
    seen: list[str] = []
    monkeypatch.setattr(scraper, "_client", make_client(seen))
    monkeypatch.setattr(scraper, "assert_public_url", lambda u: u if "://" in u else f"https://{u}")
    return seen


def test_link_ranking_prefers_services_and_skips_noise():
    page = scraper.process_page(HOME, "https://ngents.com/")
    ranked = scraper._rank_links("https://ngents.com/", page.links)
    assert ranked[0] == "https://ngents.com/pages/services"
    assert "https://ngents.com/pages/contact" in ranked
    joined = " ".join(ranked)
    for bad in ("collections", "shipping", "terms-of-service", "zenoti", "shop.ngents"):
        assert bad not in joined


def test_booking_link_found_on_other_domain():
    page = scraper.process_page(HOME, "https://ngents.com/")
    assert scraper._find_booking_url("https://ngents.com/", page.links) == "https://ngents.zenoti.com/webstoreNew/services/"


def test_hints_branch_phones_and_noise_removed():
    page = scraper.process_page(HOME, "https://ngents.com/")
    assert "Clifton: +92-21-111-643687" in page.hints["phones"]
    assert "DHA: +92-300-060-6888" in page.hints["phones"]
    assert "Bundle Up With" not in page.prose  # cart drawer stripped


def test_end_to_end(seen):
    res = asyncio.run(scraper.scrape_website("https://ngents.com/"))
    assert len(res.services) == 21
    assert res.currency == "Rs."
    assert res.pages_scraped >= 3
    assert res.booking_url.startswith("https://ngents.zenoti.com")
    # services page prose comes first and keeps the prose-only package; tables are not duplicated in the text
    assert "TOTAL PRICE 30,000" in res.text
    assert "3,500" not in res.text.split("PAGE:")[1]
    assert "Monday - Sunday 10:00 am - 10:00 pm" in res.text
    assert not any("r.jina.ai" in u for u in seen)  # fallback not needed
    assert not res.warnings


def test_services_page_found_by_probing_when_not_linked(seen, monkeypatch):
    monkeypatch.setattr(sys.modules[__name__], "PAGES", {"/": "<html><body><p>Welcome to our salon, come on in.</p></body></html>", "/pages/services": SERVICES})
    res = asyncio.run(scraper.scrape_website("https://example.com/"))
    assert len(res.services) == 21


def test_jina_fallback_triggers_on_js_shell(monkeypatch):
    monkeypatch.setattr(sys.modules[__name__], "PAGES", {"/": "<html><body><div id='root'></div><script>app()</script></body></html>"})
    calls = []

    async def fake_jina(url):
        calls.append(url)
        return "Welcome to Lido Spa. Haircut Rs. 3,000. Facial Rs. 5,000. Open Mon-Sat 10am to 8pm. " * 5

    monkeypatch.setattr(scraper, "_fetch_jina", fake_jina)
    monkeypatch.setattr(scraper, "_client", make_client([]))
    monkeypatch.setattr(scraper, "assert_public_url", lambda u: u)
    res = asyncio.run(scraper.scrape_website("https://example.com/"))
    assert calls and "Haircut" in res.text
    assert any("fallback" in w for w in res.warnings)
