# MCP and Gemini

The official Python MCP SDK exposes Streamable HTTP at `/mcp`. Root FastAPI lifespan starts the MCP session manager. Transport security uses an explicit configurable host allow-list. Bearer middleware checks session expiry and revocation, loads the caller profile, and binds it to a request-scoped ContextVar.

The nine tools are `search_restaurants`, `get_menu`, `add_to_cart`, `remove_from_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, and `cancel_order`. Their schemas come from typed signatures. All commerce operations use the same backend functions as REST. `place_order` accepts only a confirmation ID; the database operation rejects missing, expired, used, foreign, or stale confirmations and independently revalidates the cart.

Chat authenticates the user, discovers tool schemas from MCP each turn, and invokes tools through Streamable HTTP using that user's bearer token. Gemini never receives direct database access. The model cannot call `place_order` to bypass chat approval. Server-owned conversation state intercepts explicit affirmative turns, records `confirmed_at` on the first, and for totals above Rs 2,000 requires a distinct second affirmative before recording `second_confirmed_at` and calling MCP. REST clients must likewise call `/api/orders/confirm` before placement.

Configure `GEMINI_API_KEY` to use chat and the live intent runner. Run the API with `python -m uvicorn backend.mcp_server.server:app --host 127.0.0.1 --port 8000`.
