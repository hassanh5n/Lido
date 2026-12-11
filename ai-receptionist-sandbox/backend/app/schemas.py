from pydantic import BaseModel, Field


class ServiceItem(BaseModel):
    name: str
    duration: str = "Not listed"
    price: str = "Not listed"


class BusinessProfile(BaseModel):
    business_name: str
    business_type: str
    location: str = "Not listed"
    opening_hours: str = "Not listed"
    contact_info: str = "Not listed"
    services: list[ServiceItem] = Field(default_factory=list)


class IngestRequest(BaseModel):
    url: str


class IngestResponse(BaseModel):
    session_id: str
    url: str
    pages_scraped: int
    scrape_ms: int
    profile: BusinessProfile


class EventLogItem(BaseModel):
    id: str
    timestamp: str
    type: str
    tool: str
    request: dict
    response: dict
    status: str


class ChatRequest(BaseModel):
    session_id: str
    message: str
    action: dict | None = None


class ChatResponse(BaseModel):
    reply: str
    turns_remaining: int
    events: list[EventLogItem]
    ui_type: str | None = None
    ui_data: dict = Field(default_factory=dict)
    quick_replies: list[str] = Field(default_factory=list)
