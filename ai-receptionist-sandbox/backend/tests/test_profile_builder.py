import asyncio

from app import profile_builder as pb
from app import scraper
from app.schemas import BusinessProfile, ServiceItem
from tests.test_scraper import seen  # noqa: F401  (fixture reuse)


def test_llm_numbers_and_nulls_no_longer_destroy_the_profile():
    raw = '{"business_name": "Lido", "business_type": null, "services": [{"name": "Cut", "price": 3500, "duration": 45, "includes": null}, "junk", {"price": "1"}]}'
    p = pb.parse_profile_json(raw)
    assert p.business_name == "Lido" and p.business_type == "Service Business"
    assert [(s.name, s.price, s.duration) for s in p.services] == [("Cut", "3500", "45")]


def test_truncated_json_keeps_complete_services_only():
    raw = '```json\n{"business_name":"A","business_type":"Spa","services":[{"name":"One","price":"5","notes":"say \\"hi\\" } now"},{"name":"Two","includes":["x","y"]},{"name":"Thr'
    p = pb.parse_profile_json(raw)
    assert [s.name for s in p.services] == ["One", "Two"]
    assert p.services[0].notes == 'say "hi" } now'


def test_merge_drops_invented_services_and_prices_and_uniquifies():
    parsed = [
        ServiceItem(name="Eye Rescue", category="Hydra Facials", price="Rs. 12,500"),
        ServiceItem(name="Eye Rescue", category="Facials", price="Rs. 4,000 - 7,000"),
        ServiceItem(name="Cut", category="Basics", price="Rs. 3,500"),
    ]
    llm = [
        ServiceItem(name="Cut", price="Rs. 9"),                          # duplicate of a parsed service
        ServiceItem(name="Gold Package", price="PKR 30,000"),            # real, price on page
        ServiceItem(name="Teeth Whitening", price="Rs. 5,000"),          # invented
        ServiceItem(name="Silver Package", price="Rs. 99,999"),          # real name, price not on page
        ServiceItem(name="Book An Appointment"),
    ]
    text = "Gold Package TOTAL PRICE 30,000. Silver Package. Rs. 3,500"
    merged, warns = pb.merge_services(parsed, llm, text, "Rs.")
    names = [s.name for s in merged]
    assert names == ["Eye Rescue (Hydra Facials)", "Eye Rescue (Facials)", "Cut", "Gold Package", "Silver Package"]
    assert merged[3].price == "Rs. 30,000"
    assert merged[4].price == "Not listed"
    assert any("not found" in w for w in warns)


def run_build(monkeypatch, llm):
    res = asyncio.run(scraper.scrape_website("https://ngents.com/"))

    async def fake(_ctx):
        if isinstance(llm, Exception):
            raise llm
        return llm

    monkeypatch.setattr(pb, "_run_llm", fake)
    return res, asyncio.run(pb.build_profile(res))


def test_full_pipeline_ngents(seen, monkeypatch):  # noqa: F811
    llm = BusinessProfile(
        business_name="NGents", business_type="Men's salon",
        services=[ServiceItem(name="Premium Services - Package 2", price="Rs. 30,000", includes=["Shave", "Styling"]),
                  ServiceItem(name="NABILA Control Paste", price="Rs. 3,490")],  # retail product from the homepage
    )
    res, (profile, warns) = run_build(monkeypatch, llm)
    names = [s.name for s in profile.services]
    assert len(names) == 22 and "Premium Services - Package 2" in names
    assert "Eye Rescue (Facials)" in names and "Eye Rescue (Hydra Facials)" in names
    assert len(set(n.lower() for n in names)) == len(names)
    assert "Clifton: +92-21-111-643687" in profile.contact_info
    assert "Booking: https://ngents.zenoti.com" in profile.contact_info
    assert "Monday - Sunday 10:00 am - 10:00 pm" in profile.opening_hours
    assert not warns


def test_llm_outage_keeps_table_data(seen, monkeypatch):  # noqa: F811
    res, (profile, warns) = run_build(monkeypatch, RuntimeError("rate limit"))
    assert profile.business_name == "NGents"
    assert len(profile.services) == 21
    assert any("could not read the page prose" in w for w in warns)
