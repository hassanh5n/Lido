# Lido AI

Paste a business website and, in about eight seconds, chat with an AI receptionist trained on it. When you ask to book, the agent calls a live n8n workflow that creates a calendar event, and the request and response appear in a log beside the chat.

Built as a sales demo for clinics, salons and studios.

## How it works

1. **Ingest.** The backend fetches the homepage, relevant linked pages and sitemap pages, preserves visible page text and structured price/service data, then asks the LLM for a grounded profile: name, type, location, hours, contact and services with price and duration. Jina Reader's browser engine is used as a fallback for pages that do not expose readable content in their HTML.
2. **Chat.** The receptionist answers from that profile. It has two tools, `check_availability` and `create_booking`.
3. **Book.** `create_booking` posts to an n8n webhook, which generates a booking ID and creates a Google Calendar event. The result returns to the chat as a booking slip, and the raw call shows in the webhook log.

Sessions are capped at 15 chat turns, and `/api/ingest` is rate limited to 3 requests per hour per IP. Private and local addresses are rejected.

## Stack

| Layer | Tech |
| --- | --- |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS 3, lucide-react |
| Backend | FastAPI, httpx, BeautifulSoup, slowapi |
| LLM | Any OpenAI-compatible API (Groq `openai/gpt-oss-20b` by default) |
| State | Redis (in-memory fallback for local dev) |
| Automation | n8n (webhook, then Google Calendar) |
| Hosting | Docker Compose with Caddy, or Render (API) plus Vercel (frontend) |

## Project layout

```
ai-receptionist-sandbox/
├── frontend/              React app (Vite)
│   └── src/
│       ├── App.tsx        Session state and screen switching
│       ├── api.ts         ingest and chat calls
│       ├── config.ts      Sample presets, CTA link, MAX_TURNS
│       └── components/    UrlEntry, ChatPanel, ProfileCard, EventLog,
│                          BookingSlip, FrontDeskPreview, CtaBanner, Brand
├── backend/app/           FastAPI service
│   ├── main.py            /api/health, /api/ingest, /api/chat
│   ├── scraper.py         Page fetching and text extraction
│   ├── llm_service.py     Profile extraction and tool-calling chat loop
│   ├── n8n_client.py      Webhook client
│   ├── security.py        URL validation
│   └── session_store.py   Redis session storage
├── n8n/demo-booking-workflow.json   Importable workflow
├── docker-compose.yml     Full self-hosted stack
├── Caddyfile              TLS, static frontend, API and webhook routing
└── render.yaml            Render blueprint for the API
```

## Run locally

You need Node 20+ and Python 3.12+. A Redis server is optional, because `REDIS_URL=memory://` works for development.

**Backend**

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# in backend/.env (or exported)
# LLM_API_KEY=your-key
# N8N_WEBHOOK_URL=http://localhost:5678/webhook/demo-book
# N8N_DEMO_SECRET=dev-secret
# REDIS_URL=memory://

uvicorn app.main:app --reload --port 8000
```

**Frontend**

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Vite proxies `/api` to port 8000. You can also deep-link a demo with `?url=https://example.com`.

**n8n (for real bookings)**

1. Run n8n (`npx n8n` or Docker) and import `n8n/demo-booking-workflow.json`.
2. Connect a Google Calendar credential to the calendar node.
3. Add a Header Auth credential whose value matches `N8N_DEMO_SECRET`.
4. Activate the workflow.

Without n8n reachable, chat still works: the backend returns a fallback confirmation and the log shows the call as "Fallback".

## Configuration

Backend variables (see `.env.example`):

| Variable | Purpose | Default |
| --- | --- | --- |
| `LLM_BASE_URL` | OpenAI-compatible endpoint | `https://api.groq.com/openai/v1` |
| `LLM_API_KEY` | LLM provider key | none |
| `LLM_MODEL` | Model name | `openai/gpt-oss-20b` |
| `JINA_API_KEY` | Raises Jina Reader rate limit (optional) | empty |
| `REDIS_URL` | Session and rate-limit store | `memory://` |
| `N8N_WEBHOOK_URL` | Booking webhook | `http://n8n:5678/webhook/demo-book` |
| `N8N_DEMO_SECRET` | Shared secret sent to n8n | `dev-secret` |

Frontend variables:

| Variable | Purpose |
| --- | --- |
| `VITE_API_BASE_URL` | Backend origin when it is not served from the same host. Leave empty behind Caddy or the dev proxy. |
| `VITE_CTA_BOOKING_URL` | Target of the "Book a 10-minute setup call" button |

## Deploy

**Self-hosted (Docker Compose)**

```bash
cp .env.example .env     # set DOMAIN, secrets, LLM key, CTA_BOOKING_URL
docker compose up -d --build
```

Caddy gets a TLS certificate for `DOMAIN`, serves the built frontend, and routes `/api/*` to FastAPI and `/webhook/*` to n8n. Only `/webhook/*` is routed to n8n. The n8n editor is not exposed through Caddy, so import and activate the workflow through an SSH tunnel to port 5678 or by temporarily publishing it.

**Render and Vercel**

- API: connect the repo to Render and use `render.yaml`. Set `LLM_API_KEY` in the dashboard and point `N8N_WEBHOOK_URL` at a reachable n8n instance.
- Frontend: deploy `frontend/` to Vercel (`vercel.json` already rewrites to `index.html`). Set `VITE_API_BASE_URL` to the Render URL and `VITE_CTA_BOOKING_URL`.

CORS is currently open (`allow_origins=["*"]`). Restrict it to your frontend origin before going public.

## Design

The interface uses a front-desk theme: cream paper, forest-green ink, sand highlights and sage status dots, with Fraunces for headings, Hanken Grotesk for text and Geist Mono for data. Colors are CSS variables in `frontend/src/index.css` (light and dark follow the system setting), so retheming means editing one block. Fonts are self-hosted through `@fontsource-variable` packages.

The booking slip reads these fields from the `create_booking` event: `service_name`, `date`, `time`, `customer_name` in the request and `booking_id`, `calendar_synced` in the response.

## Scripts

| Command (in `frontend/`) | Does |
| --- | --- |
| `npm run dev` | Dev server with API proxy |
| `npm run build` | Type-check and production build |
| `npm run preview` | Serve the production build |

## Limitations

- Demo bookings go to a sandbox calendar and are prefixed `[DEMO]`.
- Extraction quality depends on how scrapeable the target site is. Heavily script-rendered sites may return thin profiles.
- Sessions expire after two hours.
