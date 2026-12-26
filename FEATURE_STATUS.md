# Feature status

| Area | Status | Evidence / limit |
|---|---|---|
| REST auth, profile, restaurant search, menu, cart, checkout | Implemented | Automated suite passes; order checks are enforced in PostgreSQL transaction code. |
| Explicit order confirmation | Implemented | First approval is required for all orders; totals over Rs 2,000 require a distinct second approval. Missing, expired, and changed-cart cases are tested. A real Neon flow was run inside a transaction and rolled back. |
| Database migration 002 | Applied | `order_confirmations.confirmed_at` and `second_confirmed_at` verified; 120 restaurants, 3,000 dishes, and zero orphan dishes remain. |
| MCP server | Implemented | Real MCP SDK client test discovers and invokes all eight tools, including caller identity propagation. |
| Gemini chat | Implemented, live call unverified | A key is configured, but live model behavior was not exercised during frontend verification. The key was removed from `.env.example` after it appeared there; rotate it before use. |
| 25-intent evaluation | Skipped | Earlier run: 0 evaluated and 25 skipped before a key was configured. Not rerun after the key appeared in the example template; rotate it before using Gemini. |
| Deployment and multi-worker chat state | Not configured | Chat pending state is process-local; shared storage is needed for multiple workers. |
| ETA | Approximation | Haversine estimate at 20 km/h; null without delivery coordinates. |
| React frontend | Implemented | Auth, Genie chat, live catalog/menu, cart, explicit checkout, tracking/cancellation, and profile screens use existing REST endpoints. Production build, Vite route smoke, CORS preflight, and a rolled-back live API journey pass. A browser/viewport interaction pass remains unverified. |
