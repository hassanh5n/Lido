# 05 — Antigravity Agent Build Guide (Small-Model Precision Edition)

## 1. Strict Rules for the Coding Model

Read these rules before writing a single line of code. Violating any of these will break the build:

1. **Follow the exact directory structure** in `01_PRD_AND_ARCHITECTURE.md`. Do not invent extra folders or rename files.
2. **No extra libraries:** Only install packages listed in `02_BACKEND_SPEC.md` (`backend/requirements.txt`) and standard React/Vite/Tailwind packages (`react`, `react-dom`, `lucide-react`, `tailwindcss`, `postcss`, `autoprefixer`, `typescript`, `vite`, `@vitejs/plugin-react`). Do **NOT** install LangChain, Chroma, Pinecone, Playwright, or SQLAlchemy.
3. **Modern SDK Syntax ONLY:**
   * **Pydantic v2:** Use `model_dump()` (NEVER `.dict()`), `model_validate()` (NEVER `.parse_obj()`), and `pydantic_settings.BaseSettings`.
   * **OpenAI SDK v1.57+:** Use `from openai import AsyncOpenAI` and `await client.chat.completions.create(...)`. NEVER use `openai.ChatCompletion.create(...)`.
   * **FastAPI + `slowapi`:** Every rate-limited route (`@limiter.limit("3/hour")`) **MUST** include `request: Request` as a parameter in the function signature, and `main.py` **MUST** register `app.state.limiter = limiter` and `app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)`.
4. **Zero hardcoded secrets:** Load everything through `backend/app/config.py` (`Settings` class).
5. **Exact JSON key matching:** Every field name in `backend/app/schemas.py` must match `frontend/src/types.ts` character-for-character.

---

## 2. File-by-File Implementation Blueprint

Build and verify **one phase at a time**. Do not jump ahead.

### Phase 1: Project Scaffold & Config
Create:
- `.env.example` (exact contents from `01_PRD_AND_ARCHITECTURE.md`)
- `backend/requirements.txt` (exact contents from `02_BACKEND_SPEC.md`)
- `backend/app/__init__.py` (empty file)
- `backend/app/config.py`:
  - Class `Settings(BaseSettings)` with fields: `llm_base_url: str`, `llm_api_key: str`, `llm_model: str = "gpt-4o-mini"`, `jina_api_key: str = ""`, `redis_url: str = "memory://"`, `n8n_webhook_url: str = "http://n8n:5678/webhook/demo-book"`, `n8n_demo_secret: str = "dev-secret"`.
  - Use `model_config = SettingsConfigDict(env_file=".env", extra="ignore")`.
  - Export a singleton `settings = Settings()`.

---

### Phase 2: Backend Core Modules

#### 1. `backend/app/schemas.py`
Define these exact Pydantic v2 models:
- `ServiceItem(BaseModel)`: `name: str`, `duration: str = "Not listed"`, `price: str = "Not listed"`
- `BusinessProfile(BaseModel)`: `business_name: str`, `business_type: str`, `location: str = "Not listed"`, `opening_hours: str = "Not listed"`, `contact_info: str = "Not listed"`, `services: list[ServiceItem] = []`
- `IngestRequest(BaseModel)`: `url: str`
- `IngestResponse(BaseModel)`: `session_id: str`, `url: str`, `pages_scraped: int`, `scrape_ms: int`, `profile: BusinessProfile`
- `EventLogItem(BaseModel)`: `id: str`, `timestamp: str`, `type: str`, `tool: str`, `request: dict`, `response: dict`, `status: str`
- `ChatRequest(BaseModel)`: `session_id: str`, `message: str`
- `ChatResponse(BaseModel)`: `reply: str`, `turns_remaining: int`, `events: list[EventLogItem]`

#### 2. `backend/app/security.py`
Implement `def assert_public_url(raw_url: str) -> str`:
1. Strip whitespace. If it does not start with `http://` or `https://`, prepend `https://`.
2. Parse with `urllib.parse.urlparse`. If `parsed.scheme not in ("http", "https")` or not `parsed.hostname` or `parsed.username` or `parsed.password`: raise `HTTPException(status_code=400, detail="Invalid URL")`.
3. Call `socket.getaddrinfo(parsed.hostname, None)`. Wrap in `try/except socket.gaierror` → raise `HTTPException(400, "Could not resolve hostname")`.
4. Loop over every result `res`: extract `ip_str = res[4][0]`, parse `ip = ipaddress.ip_address(ip_str)`. If `not ip.is_global`: raise `HTTPException(400, "Private or local addresses are not allowed")`.
5. Return `parsed.geturl()`.

#### 3. `backend/app/scraper.py`
Implement `async def scrape_website(url: str) -> tuple[str, int]`:
1. Use `httpx.AsyncClient(timeout=5.0, follow_redirects=True, max_redirects=3, headers={"User-Agent": "Mozilla/5.0 (compatible; ReceptionistBot/1.0)"})`.
2. Fetch homepage HTML. Extract text via `trafilatura.extract(html, include_tables=True, include_comments=False) or ""`.
3. Parse homepage with `BeautifulSoup(html, "html.parser")` to find `<a href>` tags.
4. Resolve relative links with `urljoin(url, href)`. Keep only links with the same `netloc` as `url` where either the URL path or link text (lowercased) contains one of: `("service", "treatment", "price", "pricing", "menu", "hour", "about", "faq", "contact", "book")`.
5. Deduplicate and take at most **4** subpage URLs. Fetch them concurrently with `asyncio.gather(..., return_exceptions=True)`.
6. Extract text from each successful subpage with `trafilatura.extract(...)`.
7. Combine non-empty texts with `f"\n--- PAGE: {page_url} ---\n{text}"`.
8. **Fallback:** If combined text length `< 300`, call `GET https://r.jina.ai/{url}` with `timeout=6.0` (add `Authorization: Bearer {settings.jina_api_key}` header only if `settings.jina_api_key` is non-empty).
9. If combined text length is still `< 100`, raise `HTTPException(422, "Could not extract readable text from this website.")`.
10. Return `(combined_text[:25000], pages_scraped)`.

#### 4. `backend/app/session_store.py`
Implement `SessionStore` with two async methods: `get(session_id: str) -> dict | None` and `set(session_id: str, data: dict, ttl: int = 7200) -> None`:
- If `settings.redis_url.startswith("memory://")`, store JSON strings in a Python `dict` (great for local dev without Redis).
- Otherwise, use `redis.asyncio.from_url(settings.redis_url, decode_responses=True)` with `await r.set(key, json.dumps(data), ex=ttl)` and `await r.get(key)`.
- Add `async def ping() -> bool` for `/api/health`.

#### 5. `backend/app/n8n_client.py`
Implement `async def trigger_booking(session_id: str, business_name: str, args: dict) -> tuple[dict, str]`:
- Record `start = time.perf_counter()`.
- `POST` to `settings.n8n_webhook_url` with header `{"X-Demo-Secret": settings.n8n_demo_secret}` and JSON `{"session_id": session_id, "business_name": business_name, **args}` (`timeout=10.0`).
- On success (`2xx`), compute `workflow_ms = int((time.perf_counter() - start) * 1000)`, attach `data["workflow_ms"] = workflow_ms`, and return `(data, "success")`.
- On any `httpx.HTTPError` or timeout, **do not crash**: return a fallback dict `{"status": "confirmed", "booking_id": f"BK-{random.randint(1000,9999)}", "mode": "fallback", "workflow_ms": elapsed}` and `"fallback"`.

#### 6. `backend/app/llm_service.py`
Use `client = AsyncOpenAI(api_key=settings.llm_api_key, base_url=settings.llm_base_url)`.

1. **`async def extract_profile(raw_context: str) -> BusinessProfile`**:
   - Call `client.chat.completions.create` with `model=settings.llm_model`, `response_format={"type": "json_object"}`, `temperature=0.1`.
   - Prompt must explicitly list the exact JSON keys of `BusinessProfile` (`business_name`, `business_type`, `location`, `opening_hours`, `contact_info`, `services: [{name, duration, price}]`).
   - Parse JSON and validate with `BusinessProfile.model_validate(data)`. On parse error, return a safe default `BusinessProfile(business_name="Business", business_type="Service Business")`.

2. **`async def run_chat_turn(session: dict, user_message: str) -> tuple[str, list[dict]]`**:
   - Build `messages = [{"role": "system", "content": SYSTEM_PROMPT}, *session["messages"], {"role": "user", "content": user_message}]`.
   - Define `TOOLS` list with OpenAI function schemas for `check_availability(date, service_name)` and `create_booking(customer_name, service_name, date, time, customer_email="")`.
   - **CRITICAL TOOL-CALL LOOP (Do not get this wrong):**
     1. Call `resp = await client.chat.completions.create(model=settings.llm_model, messages=messages, tools=TOOLS, tool_choice="auto")`.
     2. `msg = resp.choices[0].message`.
     3. If `msg.tool_calls` is empty/None: append `{"role": "user", "content": user_message}` and `{"role": "assistant", "content": msg.content or ""}` to `session["messages"]`, return `(msg.content or "", session["events"])`.
     4. If `msg.tool_calls` exists:
        - Append the assistant tool-call message to `messages`: `messages.append(msg.model_dump(exclude_none=True))`.
        - For each `tc` in `msg.tool_calls`:
          - Parse `args = json.loads(tc.function.arguments)`.
          - Execute `check_availability` or `await trigger_booking(...)`.
          - Append an `EventLogItem` dict to `session["events"]`.
          - Append tool result to `messages`: `messages.append({"role": "tool", "tool_call_id": tc.id, "content": json.dumps(result)})`.
        - Call `final_resp = await client.chat.completions.create(model=settings.llm_model, messages=messages)` (without forcing tools).
        - Extract `final_text = final_resp.choices[0].message.content or "Done!"`.
        - Append only the clean user message and `final_text` to `session["messages"]` (keep history compact).
        - Return `(final_text, session["events"])`.

#### 7. `backend/app/main.py`
- Configure `CORSMiddleware` (`allow_origins=["*"]`, `allow_methods=["*"]`, `allow_headers=["*"]`).
- Configure `slowapi` `Limiter(key_func=get_remote_address)`.
- Wire `GET /api/health`, `POST /api/ingest` (`@limiter.limit("3/hour")`), and `POST /api/chat`.
- In `/api/chat`: check `session["turns"] >= 15` → raise `HTTPException(429, "Demo turn limit (15) reached for this session.")`; increment `session["turns"] += 1`; save back to `SessionStore` with `ttl=7200`.

---

### Phase 3: Backend Verification (Run Before Touching Frontend)

Run these commands in the terminal and confirm every check passes:
```bash
cd backend
python -m uvicorn app.main:app --port 8000
```
In a second terminal:
1. **Health check:** `curl http://localhost:8000/api/health` → must return `{"status":"ok","redis":true}`.
2. **SSRF check (MUST return HTTP 400):**
   `curl -i -X POST http://localhost:8000/api/ingest -H "Content-Type: application/json" -d '{"url":"http://169.254.169.254/latest/meta-data/"}'`
3. **Live ingest check:**
   `curl -X POST http://localhost:8000/api/ingest -H "Content-Type: application/json" -d '{"url":"https://example.com"}'`

---

### Phase 4: Frontend Build (`frontend/`)

1. **Vite Proxy (`frontend/vite.config.ts`):**
   Configure `server.proxy` so `/api` forwards to `http://localhost:8000` during local development.
2. **Types (`frontend/src/types.ts`):**
   Mirror `IngestResponse`, `BusinessProfile`, `ServiceItem`, `EventLogItem`, and `ChatResponse` **exactly** from `backend/app/schemas.py`.
3. **API Client (`frontend/src/api.ts`):**
   - `ingestUrl(url: string): Promise<IngestResponse>`
   - `sendChat(sessionId: string, message: string): Promise<ChatResponse>`
   - Parse error responses (`res.json().detail`) and throw `new Error(detail)` so the UI shows clean messages on `400`, `404`, `422`, or `429`.
4. **Components (`frontend/src/components/`):**
   - `UrlEntry.tsx`: URL input, 3 one-click sample clinic buttons, 3-stage loading spinner text.
   - `ProfileCard.tsx`: Displays `business_name`, `business_type`, `location`, `opening_hours`, and a scrollable list of `services`.
   - `EventLog.tsx`: Dark slate terminal card (`bg-slate-950 text-slate-100 font-mono text-xs`) rendering `events` with green (`success`) or amber (`fallback`) badges and pretty-printed `JSON.stringify(..., null, 2)`.
   - `ChatPanel.tsx`: Message list with auto-scroll (`useRef` + `scrollIntoView`), 3 starter chips (hidden once `messages.length > 1`), input box, send button, and `turns_remaining` badge.
   - `CtaBanner.tsx`: Uses `import.meta.env.VITE_CTA_BOOKING_URL || "#"` for the booking link.
5. **`App.tsx` Auto-Ingest Hook:**
   Use `useEffect` with a `useRef` guard (to prevent React StrictMode double-firing) to read `new URLSearchParams(window.location.search).get("url")` and auto-call `handleIngest(paramUrl)`.

---

### Phase 5: Frontend, n8n & Docker Verification

1. Run `cd frontend && npm run build` → must exit `0` with **zero TypeScript or Vite errors**.
2. Create `n8n/demo-booking-workflow.json`, `backend/Dockerfile` (`python:3.12-slim`), `frontend/Dockerfile` (`node:20-alpine` build stage), `Caddyfile`, and `docker-compose.yml` per `04_N8N_AND_DEPLOYMENT.md`.
3. Run `docker compose config` → must validate with zero YAML errors.

---

## 3. Final Acceptance Checklist

- [ ] `POST /api/ingest` with `http://127.0.0.1` or `http://169.254.169.254` returns HTTP `400`.
- [ ] `POST /api/ingest` with a real clinic/salon URL returns `session_id` and `profile` in `< 10s`.
- [ ] Opening `/?url=https://example.com` auto-starts ingestion once (no StrictMode double-request).
- [ ] Asking to book an appointment triggers `check_availability` / `create_booking` and updates `EventLog.tsx` live.
- [ ] Turn 16 returns HTTP `429` and displays an inline limit notice in `ChatPanel.tsx`.
- [ ] `npm run build` and `docker compose config` both pass with zero errors.