# Flow 04 — Teacher ↔ Pitstop Evolution Loop

1. Run a 4-tile parallel batch from `dev_smoke_30` on the 85% left multiview mosaic.
2. Group failures by root cause:
   - **Routing/prompt failure** → refine `.alex/prompts/*`, `flows/*`, or `rules/*` in `automagik-si/alex-hands`.
   - **Missing/brittle desktop primitive** → offload bounded Rust patch to `plugins/hands` in `automagik-si/alex` (`0 B` Core bloat).
   - **MicroVM / runtime / MCP transport gap** → offload bounded patch to `automagik-si/arca`.
3. Push changes through the Firecracker Alex **pitstop loop** and re-run the failing `dev_smoke_30` slice immediately.
4. Keep `heldout_smoke_30` untouched until milestone checkpoints.
