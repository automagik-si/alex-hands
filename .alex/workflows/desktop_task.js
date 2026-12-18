// QuickJS workflow: single isolated desktop task with guaranteed teardown.
// Executed by Alex workflow runtime when routed to `desktop_task`.

export const manifest = {
  id: "desktop_task",
  version: "0.1.0",
  description: "Spawn isolated X11 slot, run lowest-cost hybrid interface loop, verify external oracle, and tear down.",
};

export function plan(input) {
  const slot = input.slot || `task-${Date.now()}`;
  const mode = input.mode || "hybrid";
  return {
    slot,
    mode,
    steps: [
      { stage: "spawn", tool: "desktop_spawn", args: { id: slot, app: input.app || "none" } },
      { stage: "mark_running", tool: "desktop_state", args: { id: slot, status: "running", note: input.goal || "" } },
      { stage: "execute", strategy: mode === "gui_ax" ? "ax_only" : "cli_mcp_cdp_ax_gui" },
      { stage: "verify", oracle: input.oracle || "external" },
      { stage: "teardown", tool: "desktop_kill", args: { id: slot }, always: true },
    ],
  };
}
