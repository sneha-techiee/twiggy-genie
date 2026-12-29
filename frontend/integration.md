# Frontend to backend integration

This document records the API behavior the React application uses. Protected calls send `Authorization: Bearer <session token>`. The frontend stores the bearer token in tab-scoped `sessionStorage`; it never stores the password. Errors are normalized by the API client and unexpected 5xx response details are not shown.

| Screen / action | Backend endpoint | Request and behavior |
|---|---|---|
| Sign up | `POST /api/auth/signup` | Sends `{name,email,password,city,diet,budget,allergens}`. Password must be 10–256 characters. Signup returns user ID/email, then the app calls login to establish a session. |
| Sign in / out | `POST /api/auth/login`, `POST /api/auth/logout` | Login sends `{email,password}` and returns `{token,expires_at}`. Logout revokes the bearer session. |
| Preferences | `GET /api/profile`, `PATCH /api/profile` | Uses actual profile fields: name, email, address, city, diet (`veg`, `jain`, `eggetarian`, `nonveg`), `default_budget`, delivery coordinates, and allergens. The settings screen edits fields supported by this UI; coordinates can be omitted. |
| Restaurant discovery | `GET /api/restaurants?open_now=true&cuisine=...` | City comes from the authenticated profile. Returned restaurant fields include ID, name, city, cuisine, rating, price band, open state, and nullable ETA. |
| Menu | `GET /api/restaurants/{restaurant_id}/menu` | Returns `{restaurant,dishes}`. Dish data includes price, veg type, Jain flag, spice level, allergens, prep time, rating, and `available_for_user`. |
| Live cart | `GET /api/cart`, `POST /api/cart/items`, `PATCH /api/cart/items/{dish_id}`, `DELETE /api/cart/items/{dish_id}` | Uses backend item quantities, unit prices, line totals, subtotal, and restaurant ID. No delivery fee or discount is invented. |
| AI chat | `POST /api/chat` | Sends `{message,conversation_id}` and receives `{reply,conversation_id,tool_calls,latency_ms,input_tokens,output_tokens,...}`. This endpoint returns one JSON response; it does not stream. The API reports a tool-call count, not individual tool names or structured restaurant results. |
| Voice and language | Browser Web Speech APIs and `POST /api/chat` | Speech recognition runs in the browser with `hi-IN` or `en-IN`, places the transcript in the ordinary chat request, and does not upload raw audio. Speech output reads an assistant reply on explicit user action. Chat defaults to `language: "auto"`, so Gemini follows the language and script in the user's message; optional English and Roman-script Hinglish modes remain available. Browser speech support and microphone permission vary. |
| Time/weather suggestion | Browser local clock and Open-Meteo | “Suggest for now” uses local time and, after a user gesture, browser geolocation plus Open-Meteo current conditions. When location or weather is unavailable, it falls back to a time-based suggestion. Coordinates are not sent to Twiggy’s backend. |
| Shared group order | `POST /api/group-orders`, `GET /api/group-orders/{invite_token}`, `POST /api/group-orders/join`, `GET /api/group-orders/{invite_token}/restaurants`, `GET /api/group-orders/{invite_token}/restaurants/{id}/menu`, `POST /api/group-orders/{invite_token}/items`, `POST /api/group-orders/{invite_token}/close` | Migration 003 creates group, member, and contribution tables. Friends join by name without an account and get a per-member capability token kept in tab session storage. The host’s profile diet, allergens, and total budget apply. The host closes the group before using normal preview, explicit confirmation, and checkout. The invite link expires after 24 hours. |
| Order preview | `POST /api/orders/preview` | Sends `{}`. Returns exact preview items, total, expiry, restaurant ID, nullable ETA, confirmation ID, and second-approval requirement. |
| Approval and placement | `POST /api/orders/confirm`, `POST /api/orders` | First sends `{confirmation_id}`. Above Rs 2,000, a separate user action sends `{confirmation_id,second_confirmation:true}`. Placement sends `{confirmation_id}` only after approval succeeds. Backend revalidates owner, expiry, active cart timestamp, total, prices, restrictions, budget, restaurant and address. |
| Tracking / cancellation | `GET /api/orders/{order_id}`, `POST /api/orders/{order_id}/cancel` | The order ID is returned after successful placement. Tracking returns status, total, ETA, timestamps, and item snapshots. There is no order-list endpoint; this UI tracks an order by its returned ID. Customer cancellation is supported only while backend status is `PLACED` or `ACCEPTED`. |

## Backend capabilities not represented as available UI features

- Chat streaming is not implemented. The interface displays a pending state until the JSON response arrives.
- Individual MCP tool names are not returned from chat. The interface shows the actual `tool_calls` count only.
- The API does not return delivery fees or discounts, so the UI displays only backend totals.
- There is no order history/list endpoint. A tracking page is available for an order ID returned by placement.
- Restaurant and dish image URLs are absent from the API. The UI uses restrained typographic artwork instead of external or fabricated food photography.
- CORS defaults to the local Vite origins. Set backend `FRONTEND_ORIGINS` to the exact deployed Vercel origin(s), comma-separated; do not use `*` with authenticated requests.
- Browser speech recognition is not available in every browser. Group members can currently add items, while host checkout uses the existing cart confirmation flow; editing/removing another member’s contribution is not exposed.
