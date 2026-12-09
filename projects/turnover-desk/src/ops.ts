// One source for metric names and thresholds: the Datadog JSON, the CDK alarms and the live page all read this.
export const SERVICE = "turnover-desk";
export const MAX_RECEIVES = 3;

export type Metrics = { received: number; triaged: number; failures: number; dlqDepth: number; emergencies: number; rulesFallbacks: number };

export const MONITORS = [
  { key: "dlqDepth", name: "Guest messages stuck in the dead-letter queue", metric: "aws.sqs.approximate_number_of_messages_visible", scope: "queuename:turnover-desk-dlq", over: 0, window: "last_5m", agg: "max", runbook: "dead-letter-queue" },
  { key: "failures", name: "Triage function is failing", metric: "turnover_desk.triage_failed", scope: `service:${SERVICE}`, over: 2, window: "last_5m", agg: "sum", runbook: "triage-errors" },
  { key: "rulesFallbacks", name: "Model unavailable, running on keyword rules", metric: "turnover_desk.rules_fallback", scope: `service:${SERVICE}`, over: 5, window: "last_15m", agg: "sum", runbook: "model-fallback" },
] as const;

export const firing = (m: Metrics) => MONITORS.map((x) => ({ name: x.name, over: x.over, value: m[x.key], firing: m[x.key] > x.over, runbook: x.runbook }));

export const datadogMonitors = () =>
  MONITORS.map((m) => ({
    name: `[${SERVICE}] ${m.name}`,
    type: "query alert",
    query: `${m.agg}(${m.window}):${m.agg}:${m.metric}{${m.scope}} > ${m.over}`,
    message: `Runbook: docs/runbook.md#${m.runbook} @pagerduty-${SERVICE}`,
    options: { thresholds: { critical: m.over } },
    tags: [`service:${SERVICE}`],
  }));

export const datadogDashboard = () => ({
  title: "Turnover desk",
  layout_type: "ordered",
  widgets: [
    ...MONITORS.map((m) => [m.name, `${m.agg}:${m.metric}{${m.scope}}`]),
    ["Messages received", "sum:aws.sqs.number_of_messages_sent{queuename:turnover-desk-messages}.as_count()"],
    ["Emergencies", `sum:turnover_desk.emergency{service:${SERVICE}}.as_count()`],
    ["Triage duration p95", "p95:aws.lambda.duration{functionname:turnover-desk-triage}"],
  ].map(([title, q]) => ({ definition: { type: "timeseries", title, requests: [{ q }] } })),
});
