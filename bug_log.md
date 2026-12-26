# Bug and limitation log

| Status | Finding | Fix / follow-up |
|---|---|---|
| Fixed | `db()` closed successful connections without committing and did not roll back failures. | It commits successful units of work, rolls back exceptions, and always closes; covered by tests. |
| Fixed | Catalog schema rejected valid zero-spice source dishes. | Migration 001 permits spice values 0 through 5; import parity and 120 restaurant / 3,000 dish counts were checked. |
| Fixed | Checkout could place an order without recording a first explicit approval. | Migration 002 adds `confirmed_at`; REST, chat, MCP placement, and DB transaction checks now require it. Totals above Rs 2,000 require a distinct second approval. |
| Fixed | Checkout approvals needed owner, expiry, and cart-freshness checks at both approval and placement. | Both paths lock and revalidate the confirmation, active cart, timestamp, total, current menu price, restrictions, and budget. Four tests cover missing, expired, changed cart, and successful order flow. |
| Fixed | MCP mounted sub-app did not start the SDK session manager; local host validation was too strict. | Root app starts the manager and configures a local host allow-list. A real MCP SDK protocol test invokes all eight tools. |
| Fixed | `/api/profile` PATCH required every profile field. | Added partial updates, field whitelist, and coordinate-pair validation. |
| Fixed | Restaurant search, cart, and order paths did not consistently apply profile restrictions and budgets. | Search and checkout recheck diet, allergens, profile budget, current prices, and restaurant availability. |
| Fixed | Restaurant discovery failed when optional filters were omitted because PostgreSQL could not infer NULL parameter types. | Added explicit casts and verified the live restaurant search path. |
| Fixed | Local Vite requests needed authenticated CORS preflight support. | Added an explicit `FRONTEND_ORIGINS` allow-list and verified an Authorization preflight from the local Vite origin. |
| Open | A Gemini credential appeared in the `.env.example` output during frontend work. | Removed it from the example template; do not use it, rotate it, and keep the replacement only in the ignored `.env`. Live model calls remain unverified. |
| Open | Pending chat confirmation state is process memory. | Use one worker for this challenge or move conversation state to shared durable storage before horizontal scaling. |
| Open | ETA uses a straight-line 20 km/h assumption. | Add geocoding and a delivery provider for production; missing coordinates currently return null. |
| Open | Remote deployment is not configured. | Deploy behind HTTPS and add the deployment host to `MCP_ALLOWED_HOSTS`. |
| Open | Chat API is not streaming and does not report individual tool names. | Frontend shows the actual pending state and backend-reported tool-call count; no tool names or partial response are fabricated. |
| Open | Order history/list and restaurant/dish image URLs are absent from current API responses. | Frontend tracks newly placed orders by returned ID and uses typographic artwork instead of placeholder food images. |
