# Architecture

```text
REST / MCP tools -> shared commerce operations -> Psycopg -> PostgreSQL
                         ^
Gemini tool loop -> authenticated MCP client
```

`backend/app/main.py` owns request models, identity resolution, profile and commerce operations. Its database context commits successful work and rolls back exceptions. Cart updates serialize on the owning user row. Checkout locks the confirmation, active cart, and cart items; the unique order-per-cart constraint prevents duplicate placement.

Passwords use salted scrypt. Bearer tokens are returned once and stored as SHA-256 digests. Evaluation users and their sessions are created together. Restaurant search applies profile diet, allergens, and budget even if model filters omit them. Cart and checkout recheck restrictions, budget, current prices, and restaurant availability. Order items are snapshots.

Preview stores an expiring confirmation tied to the authenticated user, active cart timestamp, and total. `POST /api/orders/confirm` records the first approval. Totals over Rs 2,000 require a separate second approval. Both confirmation and placement re-lock and revalidate ownership, expiry, cart freshness, total, prices, restrictions, and budget. Placement performs these checks again in the same transaction that creates the order and consumes the confirmation. Migration 001 adds `second_confirmed_at`; migration 002 adds `confirmed_at`. Both are additive or constraint-only, idempotent migrations.

The Gemini agent accesses commerce through MCP only. The MCP service authenticates each bearer token and passes the associated user to the same commerce functions as REST. The chat agent records first and second approvals from separate affirmative turns before invoking MCP `place_order`. Pending chat state is in memory and requires shared storage for multi-worker deployments. Restaurant and dish strings remain untrusted.

ETA is the slowest compatible dish prep time plus Haversine travel at 20 km/h, or null without delivery coordinates. Only the operator endpoint can advance order status.
