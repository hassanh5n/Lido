# 02 — Backend Specification (Python + FastAPI)

## 1. Dependencies (`backend/requirements.txt`)
```txt
fastapi==0.115.6
uvicorn[standard]==0.32.1
pydantic==2.10.3
pydantic-settings==2.6.1
httpx==0.28.1
beautifulsoup4==4.12.3
trafilatura==2.0.0
redis==5.2.1
openai==1.57.0
slowapi==0.1.9
```

---

## 2. API Endpoints & Contracts

### `GET /api/health`
- Returns `200 OK`: `{"status": "ok", "redis": true}`

### `POST /api/ingest`
- **Rate Limit:** `3/hour` per client IP (`slowapi`).
- **Request:**
  ```json
  { "url": "https://example-dental.co.uk" }
  ```
- **Execution Flow:**
  1. Validate URL via `assert_public_url(url)` (SSRF check).
  2. Scrape homepage + up to 4 internal high-signal links concurrently.
  3. Clean HTML to text; cap total combined context at `25,000` characters.
  4. Call LLM with structured output to extract `BusinessProfile`.
  5. Generate `session_id` (UUID4) and store `{url, profile, context, messages: [], events: [], turns: 0}` in Redis with `ex=7200`.
- **Response (`200 OK`):**
  ```json
  {
    "session_id": "550e8400-e29b-41d4-a716-446655440000",
    "url": "https://example-dental.co.uk",
    "pages_scraped": 4,
    "scrape_ms": 2840,
    "profile": {
      "business_name": "Smile Dental Studio",
      "business_type": "Dental Clinic",
      "location": "London, UK",
      "opening_hours": "Mon-Fri 9:00-18:00, Sat 9:00-14:00",
      "contact_info": "020 7946 0123 | hello@smiledental.co.uk",
      "services": [
        { "name": "New Patient Consultation", "duration": "30 mins", "price": "£65" },
        { "name": "Teeth Whitening", "duration": "60 mins", "price": "£295" }
      ]
    }
  }
  ```

### `POST /api/chat`
- **Request:**
  ```json
  {
    "session_id": "550e8400-e29b-41d4-a716-446655440000",
    "message": "Can I book teeth whitening this Friday at 2pm?"
  }
  ```
- **Validation:**
  - If `session_id` not found in Redis → `404 Not Found` (`"Session expired. Please re-enter the URL."`).
  - If `session.turns >= 15` → `429 Too Many Requests` (`"Demo turn limit (15) reached for this session."`).
- **Response (`200 OK`):**
  ```json
  {
    "reply": "I've booked your Teeth Whitening for Friday at 2:00 PM! Your confirmation ID is BK-4821.",
    "turns_remaining": 13,
    "events": [
      {
        "id": "evt_1",
        "timestamp": "2026-12-10T14:22:01Z",
        "type": "tool_call",
        "tool": "create_booking",
        "request": { "customer_name": "Alex", "service_name": "Teeth Whitening", "date": "2026-12-11", "time": "14:00" },
        "response": { "status": "confirmed", "booking_id": "BK-4821", "workflow_ms": 412 },
        "status": "success"
      }
    ]
  }
  ```

---

## 3. SSRF Protection (`app/security.py`)
Must run before *every* outbound HTTP request:
1. Normalize scheme (`https://` if omitted). Reject any scheme not in `("http", "https")`.
2. Reject URLs with embedded credentials (`user:pass@host`) or missing hostname.
3. Resolve all IPs via `socket.getaddrinfo(hostname, None)`.
4. For every resolved IP, parse with `ipaddress.ip_address(ip)` and reject if `not ip.is_global` (this blocks `127.0.0.0/8`, `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `169.254.169.254`, `::1`, `fc00::/7`).
5. Set `follow_redirects=True` with `max_redirects=3`, and re-validate redirect targets if possible, or disable redirects to non-public IPs.

---

## 4. Async Site Scraper (`app/scraper.py`)
- **Timeout:** `5.0s` per page via `httpx.AsyncClient` with a realistic `User-Agent`.
- **Link Filtering:** Parse homepage `<a href>` with `BeautifulSoup`. Keep only same-domain internal links whose path or anchor text contains any keyword from:
  `["service", "treatment", "price", "pricing", "menu", "hour", "about", "faq", "contact", "book"]`.
- **Concurrency:** Deduplicate and take at most **4 subpages**. Fetch all 4 concurrently with `asyncio.gather(..., return_exceptions=True)`.
- **Text Extraction:** Run `trafilatura.extract(html, include_tables=True, include_comments=False)` on each page.
- **JS-Rendered Fallback (Wix / Squarespace / SPA):** If the combined extracted text is `< 300` characters, make one fallback GET request to `https://r.jina.ai/{safe_url}` (6-second timeout, optional `Authorization: Bearer {JINA_API_KEY}`).
- **Hard Cap:** Concatenate pages with `--- PAGE: {url} ---` headers and slice to `[:25000]`.
- **Failure Mode:** If total text is still `< 100` characters, raise `HTTPException(422, "Could not extract readable text from this website.")`.

---

## 5. LLM Service & Tool Calling (`app/llm_service.py`)

### A. Structured Profile Extraction
Use `response_format={"type": "json_object"}` with a strict prompt instructing the model to return only JSON matching `BusinessProfile`. Never invent prices or hours—use `"Not listed"` if absent.

### B. Receptionist System Prompt
```text
You are the AI receptionist for {business_name} ({business_type}).
RULES:
1. Answer questions ONLY using the website context provided below.
2. Never invent prices, treatments, policies, or opening hours. If information is missing, politely state that a team member will confirm it.
3. Be concise, warm, and helpful (2-3 sentences max per reply).
4. Before calling `create_booking`, you MUST collect: customer_name, service_name, date, and time (customer_email is optional—ask if they want a sample confirmation email).
5. Always call `check_availability` before confirming a slot if the user asks what times are open.

WEBSITE CONTEXT:
{raw_context}
```

### C. Registered Function Tools
1. **`check_availability(date: str, service_name: str)`**
   - Returns deterministic open slots for that date (e.g., `["10:00", "11:30", "14:00", "16:15"]`) and logs an event (`type: "tool_call"`, `tool: "check_availability"`) to `session["events"]`.
2. **`create_booking(customer_name: str, service_name: str, date: str, time: str, customer_email: str = "")`**
   - Calls `n8n_client.trigger_booking(session_id, business_name, args)`.
   - Measures round-trip latency in `ms`.
   - Appends the full request + n8n response payload to `session["events"]`.
   - Passes the JSON result back to the LLM to generate the final natural-language confirmation.
   - **Resilience:** If n8n is temporarily unreachable, catch the timeout, log `status: "fallback"`, and return a simulated confirmation with `"mode": "fallback"` so the demo never crashes with a 500 error.