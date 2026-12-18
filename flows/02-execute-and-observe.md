# Flow 02 — Bounded Execution & Observation

1. Keep every `cua-driver` call pinned to `"session": slot_id` so element tokens stay valid across steps.
2. Batch deterministic sequences with `run_steps` where supported instead of burning one model turn per click.
3. Update the slot's broadcast tally (`running`, `needs_input`, `error`, `done`) via `desktop_state` on major phase transitions.
4. Abort and escalate to the Teacher if the same action fails twice without observable state change — never spin in blind click loops.
