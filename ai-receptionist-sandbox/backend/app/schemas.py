from pydantic import BaseModel, Field


class PriceOption(BaseModel):
    """One price tier of a service, e.g. 'Standard / Level 1 (Senior)' -> 'Rs. 3,500'."""

    label: str = ""
    price: str
    original_price: str = ""  # set when the site shows a regular price and a promo price


class ServiceItem(BaseModel):
    name: str
    duration: str = "Not listed"
    # Display string kept for UI compatibility: a single price or a range ("Rs. 3,500 - 6,000").
    price: str = "Not listed"
    category: str = ""
    options: list[PriceOption] = Field(default_factory=list)
    includes: list[str] = Field(default_factory=list)  # for packages
    notes: str = ""


class BusinessProfile(BaseModel):
    business_name: str
    business_type: str
    location: str = "Not listed"
    opening_hours: str = "Not listed"
    contact_info: str = "Not listed"
    services: list[ServiceItem] = Field(default_factory=list)


class IngestRequest(BaseModel):
    url: str = Field(min_length=1, max_length=2048)


class IngestResponse(BaseModel):
    session_id: str
    url: str
    pages_scraped: int
    scrape_ms: int
    profile: BusinessProfile
    warnings: list[str] = Field(default_factory=list)


class EventLogItem(BaseModel):
    id: str
    timestamp: str
    type: str
    tool: str
    request: dict
    response: dict
    status: str


class ChatRequest(BaseModel):
    session_id: str = Field(min_length=36, max_length=36, pattern=r"^[0-9a-fA-F-]{36}$")
    message: str = Field(min_length=1, max_length=4000)
    action: dict | None = None


class ChatResponse(BaseModel):
    reply: str
    turns_remaining: int
    events: list[EventLogItem]
    ui_type: str | None = None
    ui_data: dict = Field(default_factory=dict)
    quick_replies: list[str] = Field(default_factory=list)
