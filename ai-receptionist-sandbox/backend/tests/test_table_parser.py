from pathlib import Path

from bs4 import BeautifulSoup

from app.table_parser import _split_duration, detect_currency, normalize_price, parse_price_tables, pretty

HTML = (Path(__file__).parent / "ngents_services_fixture.html").read_text()


def parsed(currency="Rs."):
    soup = BeautifulSoup(HTML, "html.parser")
    res = parse_price_tables(soup, currency)
    return res, soup, {(s.category, s.name): s for s in res.services}


def opts(svc):
    return {o.label: o.price for o in svc.options}


def test_column_labels_survive_blank_cells():
    _, _, by = parsed()
    minors = by[("Basics", "Minors Cut")]
    # blanks must NOT shift the numbers into the Standard columns
    assert opts(minors) == {
        "Private Room / Level 1 (Senior)": "Rs. 4,000",
        "Private Room / Level 2 (Master)": "Rs. 5,000",
    }
    assert by[("Basics", "Infants Cut")].price == "Rs. 9,500"


def test_four_tier_prices():
    _, _, by = parsed()
    cut = by[("Basics", "Cut")]
    assert opts(cut)["Standard / Level 1 (Senior)"] == "Rs. 3,500"
    assert opts(cut)["Private Room / Level 2 (Master)"] == "Rs. 6,000"
    assert cut.price == "Rs. 3,500 - 6,000"


def test_header_with_empty_cells_instead_of_colspan():
    _, _, by = parsed()
    assert opts(by[("Necessities", "Wet Shave")])["Private Room / Level 1 (Senior)"] == "Rs. 2,000"


def test_unformatted_numbers_normalised():
    _, _, by = parsed()
    assert opts(by[("Necessities", "Beard Trim")])["Standard / Level 2 (Master)"] == "Rs. 1,500"


def test_mid_table_header_and_sections():
    _, _, by = parsed()
    hl = by[("Treatments / Hair Care", "Hair Loss")]
    assert opts(hl) == {"Standard": "Rs. 7,500", "Private Room": "Rs. 8,500"}
    reb = by[("Treatments / Hair Chemical", "Rebonding / Extenso / Keratin Roots")]
    assert opts(reb) == {"Premium / Level 1 (Senior)": "Rs. 13,500", "Premium / Level 2 (Master)": "Rs. 16,000"}


def test_same_name_in_two_categories_kept_separate():
    _, _, by = parsed()
    assert by[("Hydra Facials", "Eye Rescue")].price == "Rs. 12,500"
    assert by[("Facials", "Eye Rescue")].price == "Rs. 4,000 - 7,000"


def test_duration_pulled_out_of_name():
    _, _, by = parsed()
    s = by[("Massages", "Head and/or Shoulder")]
    assert s.duration == "15 minutes"
    assert by[("Massages / Body", "Half Body Trim")].price == "Rs. 4,000"
    assert by[("Massages", "Sports Massage")].duration == "60 minutes"


def test_package_is_one_service_with_promo_and_includes():
    _, _, by = parsed()
    pkg = by[("Packages", "Weekday Package 1")]
    assert pkg.includes == ["Cut", "Shave", "Basic Facial"]
    o = {x.label: (x.price, x.original_price) for x in pkg.options}
    assert o == {"Standard": ("Rs. 12,500", "Rs. 15,000"), "Private Room": ("Rs. 16,000", "Rs. 19,000")}
    assert "Applicable monday through thursday" in pkg.notes
    # line items must not leak out as separate services
    assert not any(s.category == "Packages" and s.name == "Cut" for s in parsed()[0].services)


def test_parsed_tables_removed_from_soup_prose_kept():
    _, soup, _ = parsed()
    assert soup.find("table") is None
    assert "TOTAL PRICE 30,000" in soup.get_text()  # prose package left for the LLM


def test_helpers():
    assert detect_currency("Rs. 3,490 and Rs. 1,990 and $5") == "Rs."
    assert detect_currency("no prices here") == ""
    assert normalize_price("3500-5500", "PKR") == "PKR 3,500 - 5,500"
    assert pretty("GENTLEMAN'S KIT") == "Gentleman's Kit"
    assert _split_duration("DEEP TISSUE (90 min)") == ("DEEP TISSUE", "90 minutes")


def test_no_currency_gives_plain_numbers():
    _, _, by = parsed(currency="")
    assert by[("Basics", "Headshave")].price == "2,500 - 5,000"
