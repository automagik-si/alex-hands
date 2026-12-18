# Alex Hands Workflows

RFC 0007 portable workflow index. Canonical QuickJS workflow implementations live in [`.alex/workflows/`](../.alex/workflows/):

- `desktop_task.js` — spawn isolated X11 slot, execute lowest-cost hybrid route, verify external oracle, tear down cleanly.
- `osworld_mcp_batch.js` — parallel mosaic batch over `OSWorld-MCP` dev splits with strict track separation and heldout firewall.
- `sentinela.js` — always-on overseer & Decision Desk workflow (human approval triage, stale/blocked agent rescue, low-noise escalation) — one workflow of Alex Hands, strictly separated from benchmark runs.
