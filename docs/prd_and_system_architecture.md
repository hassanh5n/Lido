# 01 — Product Requirements & System Architecture

## 1. Project Goal
Build a self-serve **"Trained-on-Their-Site" AI Receptionist Sandbox** that proves the value of an n8n-powered booking automation in under 15 seconds.

A prospect (clinic owner, salon manager, or white-label agency founder) pastes a business URL (or opens a pre-loaded link like `https://demo.yourdomain.com/?url=https://clinic.co.uk`). The system scrapes the business's key pages, extracts its real services, prices, and hours, and launches a split-screen live demo:
- **Right Panel:** A customer-facing AI receptionist chat widget trained strictly on that website.
- **Left Panel:** The extracted business profile + a real-time **Automation Event Log** showing the exact JSON tool calls and live n8n webhook responses when a booking is triggered.

---

## 2. Core Architectural Decisions (Non-Negotiable)
1. **No Vector Database (Skip RAG):** A clinic/salon's 4–5 key pages compress to ~3,000–8,000 tokens. Injecting cleaned Markdown directly into the LLM context window is faster, cheaper (~$0.003/session), and prevents chunking errors that separate service names from prices.
2. **Provider-Agnostic LLM Layer:** Use the official `openai` Python SDK with configurable `LLM_BASE_URL`, `LLM_API_KEY`, and `LLM_MODEL` so the system works seamlessly with either OpenAI (`gpt-4o-mini`) or Gemini's OpenAI-compatible endpoint (`gemini-2.5-flash`).
3. **Ephemeral Redis Sessions:** Store scraped context, extracted profile, chat history, and webhook event logs in Redis with a strict **2-hour TTL (7200s)**. No permanent SQL database is needed.
4. **Strict Security & Abuse Guardrails:**
   - **SSRF Protection:** Resolve hostnames before fetching; block loopback, private, link-local, and AWS metadata IPs (`169.254.169.254`).
   - **Rate Limiting:** Max 3 URL scrapes/IP/hour; max 15 chat turns per `session_id`.
   - **Token Ceiling:** Truncate combined scraped text to `25,000` characters (~6,000 tokens) before LLM calls.
   - **Webhook Auth:** All FastAPI → n8n webhook calls must include `X-Demo-Secret`.

---

## 3. System Architecture Diagram

```text
[Prospect Browser]
       │
       ▼ (HTTPS :443)
[Caddy Reverse Proxy]
  ├── /              ──► Static React/Vite Build (Tailwind CSS)
  ├── /api/*         ──► [FastAPI Backend :8000]
  │                         ├── SSRF-Safe Async Scraper (httpx + trafilatura + Jina fallback)
  │                         ├── Redis Cache :6379 (2h TTL sessions + slowapi rate limits)
  │                         ├── LLM Client (Structured Extraction + Tool Calling)
  │                         └── POST /webhook/demo-book (X-Demo-Secret) ──► [n8n :5678]
  └── /n8n/* (opt)   ──► [n8n Editor UI :5678] (Basic Auth protected)
                                  │
                                  ├── Google Calendar Node (Sandbox Demo Calendar)
                                  ├── Optional Confirmation Email (SMTP / Gmail)
                                  └── Respond to Webhook (JSON confirmation + latency)
```

---

## 4. Target Directory Structure

```text
ai-receptionist-sandbox/
├── docker-compose.yml
├── Caddyfile
├── .env.example
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app/
│       ├── main.py              # FastAPI app, CORS, rate limiter, routers
│       ├── config.py            # Pydantic BaseSettings (.env loader)
│       ├── schemas.py           # Request/Response & LLM structured models
│       ├── security.py          # SSRF URL validator & IP checks
│       ├── scraper.py           # Async homepage + 4 subpage scraper + Jina fallback
│       ├── session_store.py     # Redis async wrapper (2h TTL)
│       ├── llm_service.py       # Profile extraction + tool-calling chat loop
│       └── n8n_client.py        # Async webhook caller with timing & fallback
├── frontend/
│   ├── Dockerfile
│   ├── package.json
│   ├── vite.config.ts
│   ├── tailwind.config.js
│   ├── index.html
│   └── src/
│       ├── main.tsx
│       ├── App.tsx              # State router: Entry View vs Split-Screen Sandbox
│       ├── api.ts               # Typed fetch wrappers for /api/ingest & /api/chat
│       ├── types.ts             # Shared TypeScript interfaces
│       └── components/
│           ├── UrlEntry.tsx     # URL input, sample clinic presets, loading stages
│           ├── ProfileCard.tsx  # Extracted business name, services, prices, hours
│           ├── EventLog.tsx     # Live JSON automation/webhook log panel
│           ├── ChatPanel.tsx    # Receptionist chat UI + starter chips + turn counter
│           └── CtaBanner.tsx    # "Deploy on Your WhatsApp + Calendar" CTA
└── n8n/
    └── demo-booking-workflow.json  # Importable n8n workflow template
```

---

## 5. Environment Variables (`.env.example`)

```env
# Domain & Proxy
DOMAIN=demo.yourdomain.com
CADDY_EMAIL=you@yourdomain.com

# LLM Configuration (OpenAI-compatible)
LLM_BASE_URL=https://api.openai.com/v1
LLM_API_KEY=sk-replace-me
LLM_MODEL=gpt-4o-mini

# Optional Jina Reader API Key (free tier works without key, key raises rate limit)
JINA_API_KEY=

# Redis
REDIS_URL=redis://redis:6379/0

# n8n Integration
N8N_WEBHOOK_URL=http://n8n:5678/webhook/demo-book
N8N_DEMO_SECRET=change-this-to-a-long-random-hex-string
N8N_BASIC_AUTH_USER=admin
N8N_BASIC_AUTH_PASSWORD=change-this-strong-password

# Frontend CTA
CTA_BOOKING_URL=https://cal.com/yourhandle/automation-demo
CTA_CONTACT_EMAIL=you@yourdomain.com
```