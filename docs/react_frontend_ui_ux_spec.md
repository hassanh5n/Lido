# 03 — Frontend Specification (React + Vite + Tailwind CSS)

## 1. Design Direction
- **Aesthetic:** Clean, modern SaaS developer tool (dark slate header + crisp light workspace, high-contrast typography, monospace JSON blocks for the event log).
- **Primary Goal:** Make both non-technical clinic owners and technical agency founders immediately understand that this is a **real automated pipeline**, not a basic ChatGPT wrapper.

---

## 2. View 1: URL Entry Screen (`UrlEntry.tsx`)
Displayed when `session === null`.

- **Hero Header:**
  - Title: `Test an AI Receptionist Trained on Your Website`
  - Subtitle: `Paste your clinic, salon, or studio URL. In ~8 seconds, chat with an AI booking agent wired live to an n8n calendar workflow.`
- **URL Input Form:**
  - Single input field (`placeholder="https://yourclinic.co.uk"`) + primary button `Build Live Demo`.
- **One-Click Sample Presets (3 buttons below input):**
  - Allows busy agency founders to test without typing a URL. Use 3 real, stable public clinic/salon websites (or configurable constants in `src/config.ts`).
- **Query Parameter Auto-Ingest (CRITICAL):**
  - On mount in `App.tsx`, read `new URLSearchParams(window.location.search).get("url")`.
  - If present, pre-fill the input and **automatically trigger `POST /api/ingest`** so personalized outreach links (`?url=https://prospect.com`) drop the user straight into the live sandbox.
- **Multi-Stage Loading Indicator:**
  - While `/api/ingest` is running, cycle through 3 realistic status messages every 2 seconds:
    1. `Fetching homepage & service pages...`
    2. `Extracting treatments, pricing & hours...`
    3. `Wiring n8n booking webhook...`

---

## 3. View 2: Split-Screen Live Sandbox (`App.tsx`)
Displayed once `session !== null`. Responsive: 2-column grid (`grid-cols-1 lg:grid-cols-12`) on desktop, stacked on mobile.

### Top Bar
- Displays `business_name`, scraped URL badge, `pages_scraped` + `scrape_ms` pill, and a `Try Another URL` reset button.

### Left Column (`lg:col-span-5`) — Two Stacked Cards + CTA
1. **`ProfileCard.tsx` (Extracted Site Data):**
   - Business Name, Type, Location, Opening Hours.
   - Scrollable list of extracted Services with Duration & Price tags.
   - Proves the bot read their actual website before they type a word.
2. **`EventLog.tsx` (Live n8n Automation Event Log):**
   - Dark terminal-style card (`bg-slate-950 text-slate-100`).
   - Header: `Live n8n Webhook & Tool Log` with a pulsing green dot (`Connected`).
   - Empty state: `Waiting for booking action... Try asking the receptionist to book an appointment.`
   - When events arrive: render each event as an expandable card showing:
     - Timestamp, Tool Name (`check_availability` / `create_booking`), Status badge (`200 OK` green or `Fallback` amber), and `workflow_ms` latency.
     - Formatted JSON block of the exact payload sent to n8n and the JSON confirmation returned.
3. **`CtaBanner.tsx`:**
   - Quiet, high-trust card below the log:
   - Text: `Want this deployed on your WhatsApp + Google Calendar?`
   - Subtext: `Self-hosted Docker/n8n build • Fixed setup + optional monthly monitoring.`
   - Button: `Book a 10-Min Setup Call` (links to `VITE_CTA_BOOKING_URL`).

### Right Column (`lg:col-span-7`) — Customer Chat (`ChatPanel.tsx`)
- Header: `{business_name} — AI Receptionist` + remaining turns badge (`15/15 turns left`).
- **Initial Assistant Greeting:** `"Hi! Welcome to {business_name}. I can answer questions about our services, pricing, and hours, or help you book an appointment. How can I help today?"`
- **Starter Chips (3 clickable pills above input, hidden after first message):**
  1. `What services and prices do you offer?`
  2. `What are your opening hours?`
  3. `I'd like to book an appointment`
- **Message List:** Distinct bubbles for user vs. assistant, auto-scroll to bottom on new message, animated typing indicator while awaiting `/api/chat`.
- **Error Handling:** Clean inline toast/banner for `429` (rate limit / turn limit) or `404` (session expired) with a one-click reset button.