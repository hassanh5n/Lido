"""Deterministic price-table parser.

Price lists are usually HTML tables with multi-row headers (STANDARD / PRIVATE ROOM on top,
LEVEL 1 / LEVEL 2 underneath). Flattening them to text loses which column a number belongs
to, and an LLM then guesses. This module reads the grid directly, keeps the column labels
and emits structured services. Prose and list-style menus are left to the LLM.
"""

import re
from collections import Counter
from dataclasses import dataclass, field

from bs4 import BeautifulSoup, Tag

from app.schemas import PriceOption, ServiceItem

_CUR = r"(?:PKR|Rs\.?|₨|USD|AED|GBP|EUR|INR|\$|£|€)"
_NUM = r"\d[\d,]*(?:\.\d+)?"
CURRENCY_RE = re.compile(rf"(?<![A-Za-z])({_CUR})\s*(?=\d)", re.I)
PRICE_CELL_RE = re.compile(
    rf"^(?:(?:from|starting\s+(?:at|from))\s+)?(?:{_CUR}\s*)?{_NUM}"
    rf"(?:\s*(?:-|–|to)\s*(?:{_CUR}\s*)?{_NUM})?(?:\s*(?:{_CUR}|/-|\+))?$",
    re.I,
)
TOTAL_RE = re.compile(r"^(total|regular|original|actual)(\s+price)?$", re.I)
PROMO_RE = re.compile(r"^(promo(tional)?|special|offer|sale|discount(ed)?|package)(\s+price)?$", re.I)
DURATION_RE = re.compile(r"\s*[-–(]?\s*(\d{1,3})\s*(minutes?|mins?|hours?|hrs?)\)?\s*$", re.I)
SKIP_ROW_RE = re.compile(r"^(contact|book|call|enquire|inquire|view|learn)\b", re.I)
SMALL_WORDS = {"and", "or", "of", "the", "a", "to", "for"}


@dataclass
class TableResult:
    services: list[ServiceItem] = field(default_factory=list)
    tables_used: int = 0


# ---------------------------------------------------------------- helpers

def detect_currency(text: str) -> str:
    """Most common currency marker written on the page ('Rs.', 'PKR', '$' ...), '' if none."""
    found = [m.group(1) for m in CURRENCY_RE.finditer(text)]
    if not found:
        return ""
    token = Counter(t.lower().rstrip(".") for t in found).most_common(1)[0][0]
    return {"rs": "Rs.", "pkr": "PKR", "usd": "USD", "aed": "AED", "gbp": "GBP", "eur": "EUR", "inr": "INR"}.get(
        token, token.upper() if token.isalpha() else token
    )


def pretty(text: str) -> str:
    """ALL CAPS -> Title Case. Mixed-case text is left alone."""
    text = " ".join(text.split())
    if not text or text != text.upper():
        return text

    def fix(m: re.Match[str]) -> str:
        word = m.group(0)
        return word.lower() if word.lower() in SMALL_WORDS and m.start() > 0 else word.capitalize()

    return re.sub(r"[A-Za-z]+(?:'[A-Za-z]+)?", fix, text)


def _bounds(raw: str) -> tuple[float, float]:
    nums = [float(n.replace(",", "")) for n in re.findall(_NUM, raw)]
    return (min(nums), max(nums)) if nums else (0.0, 0.0)


def _fmt(n: float) -> str:
    return f"{n:,.0f}" if n == int(n) else f"{n:,.2f}"


def normalize_price(raw: str, currency: str = "") -> str:
    """'1500' / 'Rs. 1,500' / '3500-5500' -> 'Rs. 1,500' / 'Rs. 3,500 - 5,500'."""
    lo, hi = _bounds(raw)
    if not hi:
        return raw.strip()
    prefix = "From " if re.match(r"\s*(from|starting)", raw, re.I) else ""
    suffix = "+" if raw.strip().endswith("+") else ""
    body = _fmt(lo) if lo == hi else f"{_fmt(lo)} - {_fmt(hi)}"
    return f"{prefix}{currency + ' ' if currency else ''}{body}{suffix}"


def _display_range(options: list[PriceOption], currency: str) -> str:
    if not options:
        return "Not listed"
    los, his = zip(*(_bounds(o.price) for o in options))
    lo, hi = min(los), max(his)
    cur = f"{currency} " if currency else ""
    return f"{cur}{_fmt(lo)}" if lo == hi else f"{cur}{_fmt(lo)} - {_fmt(hi)}"


def _cell_text(cell: Tag) -> str:
    for br in cell.find_all("br"):
        br.replace_with(" ")
    return " ".join(cell.get_text(" ", strip=True).split())


def _is_price(cell: str) -> bool:
    return bool(cell) and bool(PRICE_CELL_RE.match(cell.strip()))


def _grid(table: Tag) -> list[list[str]]:
    """Expand colspan/rowspan into a rectangular grid of cell texts."""
    grid: list[list[str]] = []
    carried: dict[tuple[int, int], str] = {}
    for r, tr in enumerate(table.find_all("tr")):
        row: list[str] = []
        c = 0
        for cell in tr.find_all(["td", "th"]):
            if cell.find_parent("tr") is not tr:  # belongs to a nested table
                continue
            while (r, c) in carried:
                row.append(carried.pop((r, c)))
                c += 1
            text = _cell_text(cell)
            try:
                colspan = max(1, int(cell.get("colspan", 1)))
                rowspan = max(1, int(cell.get("rowspan", 1)))
            except (TypeError, ValueError):
                colspan = rowspan = 1
            for k in range(colspan):
                row.append(text)
                for dr in range(1, rowspan):
                    carried[(r + dr, c + k)] = text
            c += colspan
        while (r, c) in carried:
            row.append(carried.pop((r, c)))
            c += 1
        grid.append(row)
    width = max((len(r) for r in grid), default=0)
    return [r + [""] * (width - len(r)) for r in grid]


def _fill_right(row: list[str]) -> list[str]:
    """['', 'STANDARD', '', 'PRIVATE ROOM', ''] -> a label also covers the blank cell after it."""
    out = list(row)
    for i in range(2, len(out)):
        if not out[i] and out[i - 1] and not _is_price(out[i - 1]):
            out[i] = out[i - 1]
    return out


def _combine_labels(block: list[list[str]], width: int) -> list[str]:
    labels = []
    for col in range(width):
        parts: list[str] = []
        for row in block:
            cell = pretty(row[col]) if col < len(row) and row[col] else ""
            if cell and cell not in parts:
                parts.append(cell)
        labels.append(" / ".join(parts))
    return labels


def _heading_for(table: Tag) -> str:
    caption = table.find("caption")
    if caption and _cell_text(caption):
        return pretty(_cell_text(caption))
    prev = table.find_previous(["h1", "h2", "h3", "h4", "h5", "h6"])
    return pretty(_cell_text(prev)) if prev else ""


def _split_duration(name: str) -> tuple[str, str]:
    m = DURATION_RE.search(name)
    if not m:
        return name, ""
    unit = "minutes" if m.group(2).lower().startswith("min") else "hours"
    return name[: m.start()].strip(" -–"), f"{m.group(1)} {unit}"


# ---------------------------------------------------------------- table -> services

def parse_table(table: Tag, currency: str = "") -> list[ServiceItem]:
    grid = _grid(table)
    if len(grid) < 2 or len(grid[0]) < 2:
        return []

    heading = _heading_for(table)
    width = len(grid[0])
    labels = [""] * width
    block: list[list[str]] = []
    data_since_header = True  # so the first header row opens a new block
    section = ""
    notes: list[str] = []
    rows: list[tuple[str, str, list[str], list[str]]] = []  # (section, name, row, labels at that point)
    totals: dict[str, list[str]] = {}

    for idx, row in enumerate(grid):
        first, rest = row[0].strip(), row[1:]
        has_price = any(_is_price(c) for c in rest)
        has_text = any(c and not _is_price(c) for c in rest)

        if not first and not has_price and not has_text:
            continue  # spacer row

        if has_price:
            data_since_header = True
            if not first:
                continue
            if TOTAL_RE.match(first):
                totals["total"] = row
            elif PROMO_RE.match(first):
                totals["promo"] = row
            else:
                rows.append((section, first, row, list(labels)))
            continue

        if has_text:  # header row; a header after data rows starts a fresh block
            if idx > 0 and first:
                section = pretty(first)  # e.g. "HAIR CHEMICAL" over a new PREMIUM / LEVEL block
            filled = _fill_right(row)
            block = [filled] if data_since_header else block + [filled]
            data_since_header = False
            labels = _combine_labels(block, width)
            continue

        # only the first cell has text: footnote or section label
        if first.startswith("*"):
            notes.append(first.lstrip("* ").strip().capitalize())
        elif not SKIP_ROW_RE.match(first):
            section = pretty(first)

    if not rows and not totals:
        return []
    note_text = "; ".join(notes)

    # ---- package table: line items plus TOTAL / PROMOTIONAL rows -> ONE service
    if totals:
        options: list[PriceOption] = []
        for col in range(1, width):
            promo = totals.get("promo", [""] * width)[col]
            total = totals.get("total", [""] * width)[col]
            best, original = (promo, total) if _is_price(promo) else (total, "")
            if not _is_price(best):
                continue
            options.append(
                PriceOption(
                    label=labels[col],
                    price=normalize_price(best, currency),
                    original_price=normalize_price(original, currency) if _is_price(original) else "",
                )
            )
        if not options:
            return []
        return [
            ServiceItem(
                name=heading or "Package",
                category="Packages",
                price=_display_range(options, currency),
                options=options,
                includes=[pretty(name) for _, name, _, _ in rows],
                notes=note_text,
            )
        ]

    # ---- normal price table: one service per row, one option per price column
    services: list[ServiceItem] = []
    for sec, raw_name, row, row_labels in rows:
        name, duration = _split_duration(raw_name)
        options = []
        for col in range(1, width):
            if _is_price(row[col]):
                options.append(PriceOption(label=row_labels[col], price=normalize_price(row[col], currency)))
        if not name or not options:
            continue
        if len(options) > 1:
            for n, opt in enumerate(options, 1):
                opt.label = opt.label or f"Option {n}"
        category = " / ".join(p for p in (heading, sec) if p)
        services.append(
            ServiceItem(
                name=pretty(name),
                duration=duration or "Not listed",
                price=_display_range(options, currency),
                category=category,
                options=options,
                notes=note_text,
            )
        )
    return services


def parse_price_tables(soup: BeautifulSoup, currency: str = "") -> TableResult:
    """Parse every top-level price table in the page. Tables that yielded services are removed
    from the soup so the prose extractor does not see the same numbers twice."""
    result = TableResult()
    for table in soup.find_all("table"):
        if table.find_parent("table"):
            continue
        services = parse_table(table, currency)
        if services:
            result.services.extend(services)
            result.tables_used += 1
            table.decompose()
    return result
