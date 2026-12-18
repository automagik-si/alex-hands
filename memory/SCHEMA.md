# Alex Hands Memory Card Schema

Portable Markdown cards stored under `memory/store/` capture reusable **app recipes** and **verified failure fixes** learned during `dev_smoke_30` runs.

Each card must contain:
- `id`: stable slug (e.g., `app-libreoffice-calc-csv-export`)
- `surface`: `cli | mcp | cdp | ax | gui`
- `preconditions`: app/tool/window conditions
- `fastest_route`: deterministic step sequence verified on `dev_smoke_30`
- `anti_patterns`: brittle click paths to avoid
- `privacy`: zero secrets, zero raw PII, zero held-out task text
