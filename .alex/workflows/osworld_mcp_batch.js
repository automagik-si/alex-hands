// QuickJS workflow: parallel mosaic batch over OSWorld-MCP dev splits.
// Enforces strict track separation (gui_only / gui_ax / hybrid) and heldout firewall.

export const manifest = {
  id: "osworld_mcp_batch",
  version: "0.1.0",
  description: "Run parallel OSWorld-MCP tasks on the 85% left multiview mosaic and emit structured Teacher receipts.",
};

export function planBatch(input) {
  const split = input.split || "dev_smoke_30";
  if (split.includes("heldout") && !input.allow_heldout_eval) {
    throw new Error("GATE_HELDOUT_FIREWALL: heldout splits cannot be used during dev iteration");
  }
  const concurrency = Math.min(Math.max(Number(input.concurrency || 4), 1), 8);
  const track = input.track || "hybrid";
  return {
    split,
    track,
    concurrency,
    report_fields: ["task_id", "track", "passed", "steps", "wall_ms", "image_tokens", "failure_class"],
  };
}
