// QuickJS workflow: Sentinela — ONE always-on workflow inside Alex Hands.
// Absorbs the old Decision Desk concepts: human approval routing, decision triage,
// and stale/blocked agent rescue without conflating Sentinela with all of Alex Hands.

export const manifest = {
  id: "sentinela",
  version: "0.1.0",
  kind: "always_on",
  description:
    "Always-on overseer & Decision Desk workflow inside Alex Hands: triages human approvals, rescues stalled agents, and routes only real decisions to the operator.",
};

export function triageTick(input) {
  const pendingApprovals = Array.isArray(input.pending_approvals) ? input.pending_approvals : [];
  const stalledAgents = Array.isArray(input.stalled_agents) ? input.stalled_agents : [];
  const blockedTiles = Array.isArray(input.blocked_tiles) ? input.blocked_tiles : [];

  const decisions = [];

  for (const card of pendingApprovals) {
    decisions.push({
      category: "human_approval",
      urgency: card.destructive ? "high" : "normal",
      surface: "cockpit_receipt",
      subject: card.id || card.action || "approval_card",
      requires_human: true,
    });
  }

  for (const agent of stalledAgents) {
    decisions.push({
      category: "agent_rescue",
      urgency: "normal",
      surface: agent.can_auto_nudge ? "commit_silent" : "cockpit_receipt",
      subject: agent.address || agent.name || "unknown_agent",
      requires_human: !agent.can_auto_nudge,
    });
  }

  for (const tile of blockedTiles) {
    decisions.push({
      category: "desktop_blocker",
      urgency: "high",
      surface: "tile_tally",
      subject: tile.slot_id || "unknown_slot",
      requires_human: true,
    });
  }

  return {
    workflow: "sentinela",
    surface: decisions.some((d) => d.requires_human) ? "cockpit_receipt" : "commit_silent",
    decision_count: decisions.length,
    decisions,
  };
}
