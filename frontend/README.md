# Twiggy Genie frontend

React and Vite frontend for the existing FastAPI service. It uses the real API for auth, profile preferences, restaurant/menu discovery, cart, explicit order confirmation, placement, tracking, and cancellation.

## Local setup

```powershell
cd frontend
npm install
if (-not (Test-Path .env.local)) { Copy-Item .env.example .env.local }
# Edit .env.local: VITE_API_BASE_URL=http://127.0.0.1:8000
npm run dev
```

Run the backend separately. Configure its `FRONTEND_ORIGINS` with `http://127.0.0.1:5173` or `http://localhost:5173` to match the Vite URL you use. The frontend uses only a public API base URL; do not put database credentials, Gemini credentials, MCP credentials, or operator credentials in any `VITE_*` variable.

## Build and preview

```powershell
npm run build
npm run preview
```

The production output is `dist/`. `vercel.json` rewrites browser routes to `index.html` for React Router. In Vercel project settings, set `VITE_API_BASE_URL` to the public HTTPS backend origin, for example `https://api.example.com` (no trailing slash). Set the backend's `FRONTEND_ORIGINS` to the exact Vercel production domain and any intentional preview domains. Redeploy both sides after changing environment values.

## Current integration limits

See [integration.md](integration.md) for the screen-to-endpoint map and capabilities the current API does not provide. In particular, chat is non-streaming, its response exposes a tool-call count rather than tool names, and order tracking needs the order ID returned by placement.
