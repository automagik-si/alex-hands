# Flow 03 — Verification & Guaranteed Teardown

1. Evaluate task success strictly via an independent external oracle (filesystem state, app state, or OSWorld-MCP evaluator) — never self-attest from an agent's own claim.
2. Emit one compact receipt to the cockpit strip (`task_id`, `track`, `passed`, `steps`, `wall_ms`, `image_tokens`, `failure_class`).
3. Always execute `desktop_kill(slot_id)` in a `finally` path so zero orphan `Xvnc`, `openbox`, `cua-driver`, or Chrome processes remain.
