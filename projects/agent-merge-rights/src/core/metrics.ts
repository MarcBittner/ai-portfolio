import type { Decision } from "./gate.ts";

const label = (text: string) => text.replaceAll("\\", "\\\\").replaceAll('"', '\\"').replaceAll("\n", "\\n");

export function metricsText(decisions: Decision[]): string {
  const counts = new Map<string, number>();
  for (const { parts, outcome } of decisions) {
    for (const part of parts.length ? parts : ["none"]) {
      const key = `part="${label(part)}",decision="${outcome.replaceAll(" ", "_")}"`;
      counts.set(key, (counts.get(key) ?? 0) + 1);
    }
  }
  const sum = (pick: (decision: Decision) => number) => decisions.reduce((total, decision) => total + pick(decision), 0);
  return [
    "# HELP agent_gate_decisions_total Decisions of the merge gate, one for every touched part.",
    "# TYPE agent_gate_decisions_total counter",
    ...[...counts].map(([key, count]) => `agent_gate_decisions_total{${key}} ${count}`),
    "# HELP agent_gate_test_runs_total Single tests run by the gate.",
    "# TYPE agent_gate_test_runs_total counter",
    `agent_gate_test_runs_total ${sum((decision) => decision.testRuns)}`,
    "# HELP agent_gate_seconds_total Time the gate needed.",
    "# TYPE agent_gate_seconds_total counter",
    `agent_gate_seconds_total ${sum((decision) => decision.seconds).toFixed(3)}`,
    "# HELP agent_gate_weakened_changes_total Wrong changes that edited tests no longer catch.",
    "# TYPE agent_gate_weakened_changes_total counter",
    `agent_gate_weakened_changes_total ${sum((decision) => decision.lost.length)}`,
    "",
  ].join("\n");
}
