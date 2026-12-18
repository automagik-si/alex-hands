# Rule 03 — Benchmark Hygiene & Heldout Firewall

- Headline score is official task success rate verified by independent external oracles.
- Never blend `gui_only`, `gui_ax`, and `hybrid` (CDP/CLI/MCP) scores into a single number.
- Never inspect, tune on, or prompt-engineer against `heldout_smoke_30` or any held-out split; iterate strictly on `dev_smoke_30`.
- Record wall-clock latency, step count, image tokens, and EconomicsLedger cost alongside pass/fail.
