# Twiggy Genie

Twiggy Genie is a food-ordering backend with FastAPI, PostgreSQL, an authenticated Streamable HTTP MCP server, and a Gemini tool-calling agent. This repository work covers the backend only. Restaurant and dish text are treated as untrusted data.

## Setup

Python 3.11 is supported. Install dependencies and configure `.env` from `.env.example`. Set `DATABASE_URL` and `GEMINI_API_KEY`; do not commit `.env`. Optional settings include `GEMINI_MODEL`, `MCP_URL`, `MCP_ALLOWED_HOSTS`, and `ORDER_OPERATOR_KEY`.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
# Edit .env and set DATABASE_URL and GEMINI_API_KEY
.\.venv\Scripts\python.exe -m backend.apply_migration
.\.venv\Scripts\python.exe -m backend.seed_database
```

Migrations are forward-only and idempotent. Migration 001 permits the source catalog's valid zero spice values and adds the high-value confirmation timestamp. Migration 002 adds `confirmed_at` for explicit first approval. The seed script is safe to rerun and verifies imported IDs, counts, references, and source parity.

## Run the API, chat, and MCP

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.mcp_server.server:app --host 127.0.0.1 --port 8000
```

REST documentation is at `http://127.0.0.1:8000/docs`; MCP uses `http://127.0.0.1:8000/mcp`. All protected routes require `Authorization: Bearer <token>`. The MCP server exposes nine tools: `search_restaurants`, `get_menu`, `add_to_cart`, `remove_from_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, and `cancel_order`.

## Order confirmation

`POST /api/orders/preview` returns the exact cart snapshot and a short-lived confirmation ID. The user must call `POST /api/orders/confirm` with `{ "confirmation_id": "..." }`. For totals above Rs 2,000, a separate second request with `{ "confirmation_id": "...", "second_confirmation": true }` is required. `POST /api/orders` and MCP `place_order` independently check authenticated ownership, expiry, recorded approvals, cart timestamp, current total, menu price, diet/allergens, budget, restaurant status, and delivery address inside the order transaction. The chat agent records approvals only on distinct affirmative turns.

Other routes include signup/login/logout, profile get/patch, restaurant/menu search, cart management, order tracking/cancellation, and operator-only lifecycle advancement at `/api/internal/orders/{order_id}/advance`.

## Tests and evaluation

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m evaluation.run_evaluation --limit 25
```

Evaluation requires a running API and `GEMINI_API_KEY`. It writes JSON and Markdown reports under `evaluation/results/`. Each intent gets an isolated evaluation profile. API cost remains unavailable because no pricing schedule is configured.

## Feature status and limits

See [FEATURE_STATUS.md](FEATURE_STATUS.md) for the implemented and verified areas. Chat conversation state remains process-local, so multi-worker deployments need shared storage. ETA uses a straight-line Haversine estimate at 20 km/h when coordinates exist; otherwise it is null. No remote deployment is configured.

## Frontend

The React/Vite frontend in `frontend/` integrates with the existing API; see its [setup guide](frontend/README.md) and [API integration map](frontend/integration.md). It includes login/signup, the Genie conversation, live restaurant/menu browsing, cart editing, explicit checkout approval, order tracking/cancellation, and profile preferences. Chat is a non-streaming JSON response. Browser speech input/output uses Web Speech APIs when supported; Hinglish mode requests Roman-script Hinglish replies. Group orders use expiring share links, individual friend contribution tokens, and the host’s existing checkout. Time-of-day suggestions use the visitor’s local clock; weather is fetched from Open-Meteo only after the visitor chooses “Suggest for now” and grants location access.

Shared group ordering requires migration 003. Apply and check it with:

```powershell
.\\.venv\\Scripts\\python.exe -m backend.apply_migration
.\\.venv\\Scripts\\python.exe -m backend.verify_group_migration
```

For local development, start the backend as above, then in a second terminal:

```powershell
cd frontend
npm install
if (-not (Test-Path .env.local)) { Copy-Item .env.example .env.local }
# Set VITE_API_BASE_URL in .env.local if the backend is not at 127.0.0.1:8000
npm run dev
```

For Vercel, deploy `frontend/` as the project root and set `VITE_API_BASE_URL` to the public HTTPS backend origin. Set backend `FRONTEND_ORIGINS` to the exact Vercel origin(s), comma-separated. Never place backend or Gemini secrets in frontend variables.
