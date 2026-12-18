# Alex Hands — Separated Use Cases & Roadmap Order

Why we beat desktop-use benchmarks **first**:
Getting fast, accurate, low-cost desktop execution on `OSWorld-MCP` without scaling to larger models is the **foundation**, not the end goal. Once the execution substrate (`plugins/hands` + hybrid CLI/MCP/CDP/AX/GUI routing + app recipes) is battle-tested, Alex Hands runs **dynamic, always-on workflows** cleanly separated by use case.

## Use-Case Separation

| Workflow | Mode | Role | Explicit Boundary |
| --- | --- | --- | --- |
| **`osworld_mcp_batch`** | Batch / Gym | Benchmark calibration & Teacher evolution loop (`dev_smoke_30` → full `OSWorld-MCP`). | Strictly isolated tracks (`gui_only`, `gui_ax`, `hybrid`), independent external oracles, heldout firewall. Zero Sentinela/ops logic mixed in. |
| **`desktop_task`** | On-demand / Ephemeral | One-shot isolated X11/Chrome/app task summoned by operator or another agent (`wake_and_execute`). | Guaranteed `desktop_kill` teardown; zero cursor hijack; EN + PT-BR destructive gate. |
| **`sentinela`** | Always-on Workflow | **One** standing workflow inside Alex Hands that absorbs the old **Decision Desk**: human approval triage (Arca passkeys, destructive gates), stale/blocked agent rescue, and low-noise escalation. | Not the whole specialist — just one consumer of Alex Hands' primitives. Defaults to `commit_silent` on healthy ticks. |
| **`dynamic_workflows`** | Standing / Event-driven | Composable user/Teacher-defined tasks that stay on continuously or fire on events (monitoring, cross-app routines, ops checks). | Each task carries its own trigger, tool allowlist, and Output Surface Routing policy. |
