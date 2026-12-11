"""Turns a ScrapeResult into a BusinessProfile.

Tables were parsed in code (table_parser). The LLM only reads the prose, and everything it
returns is sanitised, verified against the source text and merged with the parsed services.
"""

import json
import re

from openai import AsyncOpenAI, BadRequestError

from app.config import settings
from app.schemas import BusinessProfile, ServiceItem
from app.scraper import ScrapeResult
from app.table_parser import PRICE_CELL_RE, normalize_price, pretty

EXTRACTION_SYSTEM_PROMPT = """Extract business info from the website text as one JSON object:
{"business_name":"","business_type":"","location":"","opening_hours":"","contact_info":"","services":[{"name":"","category":"","duration":"","price":"","includes":[],"notes":""}]}
Rules:
- business_type: short phrase, e.g. "Men's grooming salon".
- location: every branch/address mentioned, separated by "; ". contact_info: phones (with branch names), email, booking link.
- Use "Not listed" for missing business fields. Never invent data.
- services: extract every explicitly named bookable service, treatment or package, even when no price or duration is shown. Use "Not listed" for missing prices and durations. Price TABLES were already parsed by code, so list only what is NOT in a table (packages written as paragraphs or lists, services described in prose).
- A package is ONE service: put what it contains in "includes". If both a total and a promotional price exist, use the promotional price as "price" and mention the regular price in "notes".
- Retail products (shampoo, wax, perfume, kits, gift boxes, anything added to a cart) are NOT services.
- Copy numbers exactly as written. Never convert, add up or estimate prices. Use "Not listed" for missing duration.
- If the text has no such services, return "services": []."""


def _client() -> AsyncOpenAI:
    return AsyncOpenAI(api_key=settings.llm_api_key or "not-configured", base_url=settings.llm_base_url, max_retries=0)


def _extra_kwargs() -> dict:
    return {"extra_body": {"reasoning_effort": "low"}} if "gpt-oss" in settings.llm_model else {}


# ---------------------------------------------------------------- sanitising LLM output

def _s(value) -> str:
    """Coerce any scalar the model returns (3500, None, ['a']) into a clean string."""
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        return ", ".join(_s(v) for v in value if _s(v))
    return str(value).strip()


def _coerce_profile(data: dict) -> BusinessProfile:
    services = []
    for raw in data.get("services") or []:
        if not isinstance(raw, dict) or not _s(raw.get("name")):
            continue
        includes = raw.get("includes") or []
        services.append(
            ServiceItem(
                name=_s(raw.get("name")),
                category=_s(raw.get("category")),
                duration=_s(raw.get("duration")) or "Not listed",
                price=_s(raw.get("price")) or "Not listed",
                includes=[_s(i) for i in includes if _s(i)] if isinstance(includes, list) else [],
                notes=_s(raw.get("notes")),
            )
        )
    get = lambda k: _s(data.get(k)) or "Not listed"  # noqa: E731
    return BusinessProfile(
        business_name=_s(data.get("business_name")) or "Business",
        business_type=_s(data.get("business_type")) or "Service Business",
        location=get("location"),
        opening_hours=get("opening_hours"),
        contact_info=get("contact_info"),
        services=services,
    )


def parse_profile_json(raw: str) -> BusinessProfile:
    """Parse complete or truncated JSON; salvage every service that was fully written."""
    text = raw.strip()
    start = text.find("{")
    if start == -1:
        raise ValueError("no JSON object in model output")
    end = text.rfind("}")
    for candidate in (text[start : end + 1] if end > start else "", ):
        try:
            data = json.loads(candidate)
            if isinstance(data, dict):
                return _coerce_profile(data)
        except (json.JSONDecodeError, ValueError):
            pass

    # Truncated: cut back to the last complete service object (depth-aware) and close the JSON.
    snippet = text[start:]
    pos = snippet.find('"services"')
    if pos == -1:
        raise ValueError("truncated before services")
    depth, last_ok, in_str, esc = 0, -1, False, False
    for i in range(snippet.find("[", pos) + 1, len(snippet)):
        ch = snippet[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch in "{[":
            depth += 1
        elif ch in "}]":
            depth -= 1
            if depth == 0 and ch == "}":
                last_ok = i
    if snippet.find("[", pos) == -1:
        raise ValueError("truncated before the services array")
    head = snippet[: snippet.find("[", pos) + 1]
    body = snippet[len(head) : last_ok + 1] if last_ok != -1 else ""
    return _coerce_profile(json.loads(head + body + "]}"))


async def _run_llm(context: str) -> BusinessProfile:
    client = _client()
    last_err: Exception | None = None
    for json_mode, snippet in ((True, context[:12000]), (False, context[:8000])):
        kwargs: dict = {
            "model": settings.llm_model,
            "temperature": 0.0,
            "max_tokens": 3000,
            "messages": [
                {"role": "system", "content": EXTRACTION_SYSTEM_PROMPT},
                {"role": "user", "content": re.sub(r"[ \t]+", " ", snippet)},
            ],
            **_extra_kwargs(),
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        try:
            resp = await client.chat.completions.create(**kwargs)
            return parse_profile_json(resp.choices[0].message.content or "")
        except (BadRequestError, ValueError, json.JSONDecodeError) as exc:
            last_err = exc  # retry once without JSON mode / with a shorter context
        except Exception as exc:  # rate limit, timeout, provider outage
            last_err = exc
            break
    raise RuntimeError(str(last_err))


# ---------------------------------------------------------------- verification + merge

def _alnum(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _tokens(text: str) -> set[str]:
    tokens = set(_alnum(text).split())
    normalized = set()
    for token in tokens:
        if len(token) > 4 and token.endswith("ies"):
            token = token[:-3] + "y"
        elif len(token) > 4 and token.endswith("s") and not token.endswith("ss"):
            token = token[:-1]
        normalized.add(token)
    return normalized


def _numbers(text: str) -> set[str]:
    return {n.replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


NOT_A_SERVICE = re.compile(r"^(book|contact|shop|home|about|gallery|log ?in|register|cart|menu|search)\b", re.I)


def _is_product(key: str, products: set[str]) -> bool:
    # Shopify-style cards repeat the title (image alt + heading), so also accept "name name".
    return key in products or f"{key} {key}" in products


def merge_services(
    parsed: list[ServiceItem],
    from_llm: list[ServiceItem],
    source_text: str,
    currency: str,
    products: set[str] | None = None,
) -> tuple[list[ServiceItem], list[str]]:
    warnings: list[str] = []
    src_tokens, src_numbers = _tokens(source_text), _numbers(source_text)
    known = {_alnum(s.name) for s in parsed}
    merged = list(parsed)
    dropped = 0

    for svc in from_llm:
        key = _alnum(svc.name)
        if not key or key in known or NOT_A_SERVICE.match(svc.name) or _is_product(key, products or set()):
            continue
        name_tokens = _tokens(key)
        generic = {"service", "treatment", "procedure", "therapy", "care"}
        if name_tokens and not (name_tokens - generic) <= src_tokens:  # name not found in the page: likely invented
            dropped += 1
            continue
        if svc.price != "Not listed":
            if PRICE_CELL_RE.match(re.sub(r"\s+", " ", svc.price).strip()):
                svc.price = normalize_price(svc.price, currency)
            if not _numbers(svc.price) <= src_numbers:  # price not on the page
                svc.price = "Not listed"
        known.add(key)
        merged.append(svc)
    if dropped:
        warnings.append(f"Ignored {dropped} model-suggested service(s) that were not found in the page text.")

    # The UI selects services by name, so names must be unique.
    counts: dict[str, int] = {}
    for svc in merged:
        counts[svc.name.lower()] = counts.get(svc.name.lower(), 0) + 1
    seen: dict[str, int] = {}
    for svc in merged:
        low = svc.name.lower()
        if counts[low] > 1:
            leaf = svc.category.split(" / ")[0] if svc.category else ""
            svc.name = f"{svc.name} ({leaf})" if leaf else svc.name
        seen[svc.name.lower()] = seen.get(svc.name.lower(), 0) + 1
        if seen[svc.name.lower()] > 1:
            svc.name = f"{svc.name} ({seen[svc.name.lower()]})"
    return merged, warnings


def _fallback_name(scrape: ScrapeResult) -> str:
    for line in scrape.hints.get("site", []):
        m = re.match(r"(?:og:site_name|schema name): (.+)", line)
        if m:
            return pretty(m.group(1))
    for line in scrape.hints.get("site", []):
        if line.startswith("title: "):
            return re.split(r"\s[|\-–—]\s", line[7:])[0].strip() or "Business"
    return "Business"


def _fill_from_hints(profile: BusinessProfile, scrape: ScrapeResult) -> None:
    h = scrape.hints
    missing = lambda v: not v or v == "Not listed"  # noqa: E731
    if missing(profile.contact_info) and (h.get("phones") or h.get("emails")):
        profile.contact_info = " | ".join((h.get("phones", [])[:8] + h.get("emails", [])[:2]))
    if missing(profile.opening_hours) and h.get("hours"):
        profile.opening_hours = " | ".join(h["hours"][:4])
    if missing(profile.location) and h.get("address"):
        profile.location = "; ".join(h["address"][:4])
    if scrape.booking_url and scrape.booking_url not in profile.contact_info:
        profile.contact_info = (
            f"{profile.contact_info} | Booking: {scrape.booking_url}"
            if not missing(profile.contact_info)
            else f"Booking: {scrape.booking_url}"
        )


async def build_profile(scrape: ScrapeResult) -> tuple[BusinessProfile, list[str]]:
    """Returns the profile and human-readable warnings for anything that looks incomplete."""
    warnings = list(scrape.warnings)
    try:
        profile = await _run_llm(scrape.text)
    except Exception as exc:  # never lose the table data because the LLM hiccuped
        warnings.append(f"The AI model could not read the page prose ({str(exc)[:120]}); using structured data only.")
        profile = BusinessProfile(business_name=_fallback_name(scrape), business_type="Service Business")

    if profile.business_name in ("Business", "Not listed"):
        profile.business_name = _fallback_name(scrape)

    source_text = scrape.text + " " + " ".join(s.name for s in scrape.services)
    profile.services, merge_warnings = merge_services(
        scrape.services, profile.services, source_text, scrape.currency, scrape.products
    )
    warnings += merge_warnings
    _fill_from_hints(profile, scrape)

    if not profile.services:
        if scrape.products:
            warnings.append("This site appears to list retail products. Retail products are excluded from the appointment service list.")
        else:
            warnings.append("No services were extracted. The site may load its service list with JavaScript or host it on another domain.")
    return profile, warnings
