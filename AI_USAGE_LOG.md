# AI usage log

| Date | Work | Use |
|---|---|---|
| 2026-12-26 | Backend, MCP, Gemini orchestration, evaluation, confirmation hardening | AI assistance helped inspect and implement backend code, migrations, tests, and documentation. The configured Neon database was inspected and migration 002 was applied; database row counts and columns were verified. The full test suite and an order flow inside a rolled-back Neon transaction were run. The Gemini API key was not configured in `.env` or the environment, so no live Gemini output or intent evaluation was run; the 25-intent runner reported all 25 skipped. Dataset source content was not generated or edited. |
| 2026-12-26 | React frontend and backend integration | AI assistance helped build the React/Vite screens, API client, responsive styles, CORS support, integration documentation, and test updates. Dependency install and production build succeeded; a full API journey ran against Neon in a rolled-back transaction. The configured Gemini credential appeared in `.env.example` output; its value was removed from the example and the key was not used for any model call. Rotate it before use. |
