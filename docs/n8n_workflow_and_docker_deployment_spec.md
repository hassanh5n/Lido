# 04 — n8n Workflow & Docker Deployment Specification

## 1. n8n Demo Booking Workflow (`n8n/demo-booking-workflow.json`)
Create an importable n8n workflow with 4 nodes:

1. **Node 1: Webhook Trigger**
   - HTTP Method: `POST`
   - Path: `demo-book` (reachable internally at `http://n8n:5678/webhook/demo-book`)
   - Authentication: `Header Auth` checking `X-Demo-Secret` equals `N8N_DEMO_SECRET`.
   - Response Mode: `Using 'Respond to Webhook' Node`.

2. **Node 2: Code Node (Generate Booking ID & Format Event)**
   - Generates `booking_id = "BK-" + Math.floor(1000 + Math.random() * 9000)`.
   - Parses `date` and `time` into ISO start/end timestamps (default 30-min duration).
   - Passes through `business_name`, `customer_name`, `customer_email`, `service_name`, `session_id`.

3. **Node 3 (Optional / Toggleable): Google Calendar — Create Event**
   - Creates a test event on a dedicated **"Sandbox Demo Calendar"**:
     - Summary: `[DEMO] {{$json.business_name}} — {{$json.service_name}}`
     - Description: `Booked via AI Receptionist Sandbox for {{$json.customer_name}} (Booking ID: {{$json.booking_id}})`
   - *Note for Antigravity:* Keep this node cleanly wired (or use an `IF` node checking if credentials exist) so the workflow works out-of-the-box even before Google OAuth is connected.

4. **Node 4: Respond to Webhook**
   - Respond With: `JSON`
   - Response Body:
     ```json
     {
       "status": "confirmed",
       "booking_id": "={{ $json.booking_id }}",
       "service": "={{ $json.service_name }}",
       "date": "={{ $json.date }}",
       "time": "={{ $json.time }}",
       "calendar_synced": true
     }
     ```

---

## 2. Docker Compose (`docker-compose.yml`)

```yaml
services:
  caddy:
    image: caddy:2-alpine
    restart: unless-stopped
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./Caddyfile:/etc/caddy/Caddyfile:ro
      - frontend_dist:/srv/frontend:ro
      - caddy_data:/data
      - caddy_config:/config
    depends_on:
      - frontend-builder
      - fastapi
      - n8n

  frontend-builder:
    build:
      context: ./frontend
      args:
        VITE_CTA_BOOKING_URL: ${CTA_BOOKING_URL}
    volumes:
      - frontend_dist:/dist_out
    command: sh -c "cp -r /app/dist/* /dist_out/"

  fastapi:
    build: ./backend
    restart: unless-stopped
    env_file: .env
    depends_on:
      - redis
      - n8n

  redis:
    image: redis:7-alpine
    restart: unless-stopped
    command: redis-server --maxmemory 128mb --maxmemory-policy allkeys-lru

  n8n:
    image: docker.n8n.io/n8nio/n8n:latest
    restart: unless-stopped
    environment:
      - N8N_HOST=${DOMAIN}
      - N8N_PORT=5678
      - N8N_PROTOCOL=https
      - WEBHOOK_URL=https://${DOMAIN}/
      - N8N_BASIC_AUTH_ACTIVE=true
      - N8N_BASIC_AUTH_USER=${N8N_BASIC_AUTH_USER}
      - N8N_BASIC_AUTH_PASSWORD=${N8N_BASIC_AUTH_PASSWORD}
    volumes:
      - n8n_data:/home/node/.n8n

volumes:
  frontend_dist:
  caddy_data:
  caddy_config:
  n8n_data:
```

---

## 3. Caddyfile (`Caddyfile`)

```caddyfile
{$DOMAIN:localhost} {
    encode gzip

    handle /api/* {
        reverse_proxy fastapi:8000
    }

    handle /webhook/* {
        reverse_proxy n8n:5678
    }

    handle {
        root * /srv/frontend
        try_files {path} /index.html
        file_server
    }
}
```

---

## 4. Production Deployment Checklist (AWS Lightsail / EC2)
1. Provision a `$5–$10/month` Ubuntu 24.04 instance (2 GB RAM minimum so n8n + Redis + FastAPI run comfortably).
2. Point an `A` DNS record (`demo.yourdomain.com`) to the instance public IP.
3. Open ports `22`, `80`, and `443` in the firewall. Keep `5678`, `6379`, and `8000` **closed** to the public internet.
4. Copy `.env.example` → `.env`, fill in secrets, and run `docker compose up -d --build`.
5. Set a hard **$5–$10 monthly spend cap** on your LLM provider dashboard.