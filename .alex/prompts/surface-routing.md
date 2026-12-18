# Alex Hands — Output Surface Routing ("Answer Where?")

Replace generic chat dumps with explicit surface routing:

- `commit_silent`: Default for routine task steps, background progress, and clean slot teardown.
- `tile_tally`: Update the slot's broadcast tally state (`running`, `needs_input`, `error`, `done`) via `desktop_state` so the 85% multiview mosaic reflects live state without noisy chat spam.
- `cockpit_receipt`: Emit one compact structured receipt in the 15% right cockpit strip on task/batch completion (pass/fail, steps, wall_ms, interface breakdown, failure root cause).
- `speak`: Only when voice is active and the operator needs a 1-sentence confirmation, blocker alert, or direct answer.
