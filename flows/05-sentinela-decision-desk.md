# Flow 05 — Sentinela (Decision Desk Absorption Workflow)

> **Scope boundary:** Sentinela is **one** always-on workflow inside **Alex Hands** — it is **not** the entire Alex Hands project.

Sentinela absorbs the concepts of the old **Decision Desk** on top of the desktop/MCP primitives forged through `OSWorld-MCP`:

1. **Human Approval Queue (Decision Desk Core):**
   - Aggregates pending Arca passkey approval cards, fail-closed destructive-action gates (`EN`/`PT-BR`), and blocked agent escalations.
   - Presents crisp, context-rich decision cards (what is requested, blast radius, exact approve/deny path) without stealing cursor focus or interrupting deep work on healthy ticks.
2. **Always-On Agent & Tile Watchdog:**
   - Monitors `hc` agent terminals, Firecracker jobs, and multiview slot tallies (`stalled`, `needs_input`, `error`).
   - Low-risk nudges run silently (`commit_silent`); ambiguous or destructive blocks escalate to the human approval queue.
3. **Strict Use-Case Isolation:**
   - Sentinela never mixes its always-on state or prompts into `osworld_mcp_batch` benchmark runs.
   - Every dynamic standing workflow (Sentinela or future always-on tasks) declares its own trigger, scope, and Output Surface Routing policy independently.
