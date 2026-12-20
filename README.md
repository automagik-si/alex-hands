# Alex Hands (`automagik-si/alex-hands`)

**Alex Specialist #2** (following the `khal-os/eugenia` Corpo Leve organism pattern + RFC 0007 `alex.identity.v1`): a permanent, verifiable desktop- and world-control specialist that orchestrates Void native game control, parallel Linux X11 desktop slots, hybrid CLI/MCP/CDP/AX/GUI execution, failure-inclusive JEPA trajectory capture, and `OSWorld-MCP` benchmark runs inside an Arca Firecracker microVM.

## 4-Tier Hands Architecture

Always route to the lowest-latency, highest-precision tier that satisfies the task:

| Tier | Control Surface | MCP Tools | Typical Latency | Notes |
| --- | --- | --- | --- | --- |
| **Tier 1** | **Void Native Game Controller** (`AVS-01` Screen-Action Bus + Matrix spatial API) | `void_ui`, `void_clients`, `void_walk`, `void_say`, `void_world` | **~12 ms** | Typed screen actions (`read_ui_state`, `toggle_metal`, `toggle_fork`, `toggle_25d`, `frame_office`, `open_dm`, `close_dm`, `set_draft`, `read_draft`) over `VOID_URL` (default `http://127.0.0.1:7777`). Returns `{timing: {total_ms, apply_ms, paint_ms, transport_ms}}` and honest errors (`503 no_ui_client`, `504 ui_ack_timeout`, `400 unsupported_ui_op`). Intentional presence only — never scrapes terminal transcripts. |
| **Tier 2** | **Web / App CDP** (Chrome DevTools Protocol) | `desktop_cdp` | **~170 ms** | Direct loopback WebSocket CDP (`list_tabs`, `new_tab`, `navigate`, `get_text`, `eval_js`, `click_selector`, `type_selector`, `query_deep`, `click_text`, `set_input`) with open Shadow DOM piercing and fail-closed destructive gating. |
| **Tier 3** | **OS GUI (`cua-driver`)** | `desktop_call`, `desktop_spawn`, `desktop_list`, `desktop_state`, `desktop_navigate`, `desktop_kill`, `osworld_list_tasks`, `osworld_prepare_slot`, `osworld_grade_slot` | **~250–900 ms** | Isolated ephemeral Xvnc + openbox + dedicated `cua-driver` sockets + accessibility tree + broadcast i3 multiview tallies + PT-BR/EN fail-closed destructive gate. |
| **Tier 4** | **Terminals (`hc_*` / Void PTY)** | `hc_list`, `hc_read`, `hc_send`, `desktop_exec` | **~20–150 ms** | Live `herdr-core` (`hc`) agent terminals across connected machines, Void PTY sessions, and isolated slot bash execution. |

## Organism & Versioned Host Runtime

- **Identity & Organ Repo (`automagik-si/alex-hands`)**: `identity.json` (`alex.identity.v1`), `SOUL.md`, `alex-organ.toml` (`alex.organ.manifest.v1`), `voice/voice.json`, `.alex/*`, `flows/*`, `rules/*`, and `memory/`.
- **Versioned Host Actuator (`runtime/`)**:
  - [`runtime/alex-hands`](runtime/alex-hands): Ephemeral X11 desktop pool supervisor + Sentinela broadcast multiview CLI.
  - [`runtime/alex-desktop-mcp`](runtime/alex-desktop-mcp): 19-tool stdio & Streamable HTTP MCP server covering all 4 tiers (14 backwards-compatible `desktop_*` / `osworld_*` / `hc_*` tools + 5 Tier 1 `void_*` game controller tools).
  - [`runtime/jepa_trajectory.py`](runtime/jepa_trajectory.py): Failure-inclusive JEPA `DecisionRecord` (`void.decision_record.v1`) trajectory recorder hooked into every MCP tool call.
  - [`runtime/install-symlinks.sh`](runtime/install-symlinks.sh): Non-destructive symlink installer (`~/.local/bin/{alex-hands,alex-desktop-mcp}` -> `runtime/`, backs up existing files, supports `--dry-run` and `--bin-dir`).
- **Native Rust Plugin (`automagik-si/alex`, `plugins/hands`)**: `0 B` Core bloat (`crates/alex-harness` untouched).
- **Runtime & Pitstop (`automagik-si/arca`, Firecracker)**: persistent `/alex` volume with `/alex/repo` (portable Git identity) separated from `/alex/runtime` (non-Git private state, traces, jobs, auth).
- **Cockpit (`85%` left multiview mosaic / `15%` right permanent Alex strip)**: watch parallel `OSWorld-MCP` tasks execute live on the left while evolving workflows, rules, and `plugins/hands` with the Teacher on the right.

## Failure-Inclusive JEPA Trajectories (`void.decision_record.v1`)

Every tool call dispatched by `runtime/alex-desktop-mcp` is recorded fail-open into daily `0600` JSONL files at `${ALEX_TRAJECTORY_DIR:-~/.alex/runtime/trajectories}/YYYY-MM-DD.jsonl`, directly consumable by `void/world-model/predictor.mjs` (`EmpiricalDirectPredictor.fit()`, `brierScore()`, `selectSafeAction()`):

- **Failure-inclusive**: Always records successes, failures, timeouts, blocked actions, and recoveries — never filtered to successes only.
- **No future leakage**: Enforces `observed_at_ms <= decision_time_ms` and populates `context` (`stale_signal`, `tight_deadline`, `surface`, `client_id`, `slot_id`) strictly from pre-action observations.
- **Rule supremacy**: Safety-gate rejections record `blocked_actions` separately from `permitted_actions` so predictors can never override capability or destructive-action rules.
- **Zero-leak hygiene**: Redacts bearer tokens, API keys, JWTs, PEM keys, and passwords; never stores raw base64 screenshots (only `visual_frame_ref` SHA-256 hash or sanitized path).

## Validation

```bash
python3 tests/validate_specialist.py
python3 -m unittest tests/test_void_hands_jepa.py -v
```
