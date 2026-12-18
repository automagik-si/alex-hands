# Flow 01 — Triage & Interface Routing

1. Read the task goal, track constraint (`gui_only`, `gui_ax`, or `hybrid`), and available MCP tools.
2. In `hybrid` mode, check whether an OSWorld-MCP tool or CLI command satisfies the task directly before launching any GUI interaction.
3. If browser interaction is required, request a Chrome-backed slot (`desktop_spawn`) and prefer `desktop_cdp` over screenshots.
4. If native Linux desktop UI is required, use `desktop_call` (`snapshot` with `include_screenshot: false` and `session: slot_id`).
5. Record the chosen route in the trace so the Teacher can audit unnecessary pixel fallbacks.
