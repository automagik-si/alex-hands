# Alex Hands (`automagik-si/alex-hands`)

**Alex Specialist #2** (following the `khal-os/eugenia` Corpo Leve organism pattern + RFC 0007 `alex.identity.v1`): a permanent, verifiable desktop-control specialist that orchestrates parallel Linux X11 desktop slots, hybrid CLI/MCP/CDP/AX/GUI execution, and `OSWorld-MCP` benchmark runs inside an Arca Firecracker microVM.

## Architecture

- **Identity & Organ Repo (`automagik-si/alex-hands`)**: `identity.json` (`alex.identity.v1`), `SOUL.md`, `alex-organ.toml` (`alex.organ.manifest.v1`), `voice/voice.json`, `.alex/*`, `flows/*`, `rules/*`, and `memory/`.
- **Native Rust Plugin (`automagik-si/alex`, `plugins/hands`)**: `0 B` Core bloat (`crates/alex-harness` untouched).
- **Runtime & Pitstop (`automagik-si/arca`, Firecracker)**: persistent `/alex` volume with `/alex/repo` (portable Git identity) separated from `/alex/runtime` (non-Git private state, traces, jobs, auth).
- **Cockpit (`85%` left multiview mosaic / `15%` right permanent Alex strip)**: watch parallel `OSWorld-MCP` tasks execute live on the left while evolving workflows, rules, and `plugins/hands` with the Teacher on the right.

## Validation

```bash
python3 tests/validate_specialist.py
```
