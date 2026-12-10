// All data is synthetic: a fictional platform that deploys and observes AI agents.
export type Metric = { name: string; unit: string; baseline: number; now: number };
export type Deploy = { id: string; service: string; minutesAgo: number; change: string };
export type Report = {
  id: string;
  from: string;
  channel: string;
  title: string;
  text: string;
  service: string;
  tenantsAffected: number;
  tenantsTotal: number;
  startedMinutesAgo: number;
  blocking: boolean;
  metrics: Metric[];
  logs: string[];
  deploys: Deploy[];
  schemaChanged: boolean;
  configOnly: boolean;
  fix: string;
  /** error rate (%) the simulated canary observes after the fix */
  canaryErrorRate: number;
};

export const REPORTS: Report[] = [
  {
    id: "stuck-deploys",
    from: "dana@northwind (customer channel)",
    channel: "chat",
    title: "Deploys stuck on “building” since this morning",
    text: "None of our agent deploys finish. They sit on building and never go live. We have a launch today.",
    service: "deployer",
    tenantsAffected: 38,
    tenantsTotal: 120,
    startedMinutesAgo: 41,
    blocking: true,
    metrics: [
      { name: "build jobs failing", unit: "%", baseline: 0.4, now: 31.5 },
      { name: "Redis queue memory", unit: "%", baseline: 38, now: 99 },
      { name: "deploy p95", unit: "s", baseline: 74, now: 900 },
    ],
    logs: [
      "deployer  WARN  OOM command not allowed when used memory > 'maxmemory' (queue:builds)",
      "deployer  ERROR job 8812 lost: payload not found after enqueue",
      "deployer  INFO  release r214 stores full build log inside the job payload",
    ],
    deploys: [{ id: "r214", service: "deployer", minutesAgo: 44, change: "Attach full build log to the queued job payload" }],
    schemaChanged: false,
    configOnly: false,
    fix: "Roll deployer back to r213, then store the build log in object storage and queue only its key.",
    canaryErrorRate: 0.3,
  },
  {
    id: "missing-traces",
    from: "issue #4471 (open-source tracker)",
    channel: "github",
    title: "Traces missing from the observability tab for the last hour",
    text: "Agent runs succeed but no new traces show up. Older traces are fine.",
    service: "trace-ingest",
    tenantsAffected: 120,
    tenantsTotal: 120,
    startedMinutesAgo: 63,
    blocking: false,
    metrics: [
      { name: "ClickHouse inserts rejected", unit: "%", baseline: 0, now: 100 },
      { name: "ingest backlog", unit: "k rows", baseline: 2, now: 1840 },
    ],
    logs: [
      "trace-ingest  ERROR Code: 16. DB::Exception: No such column tool_call_id in table spans",
      "trace-ingest  INFO  release r88 writes new column tool_call_id",
      "migrator      WARN  migration 0031_add_tool_call_id: skipped (lock timeout)",
    ],
    deploys: [{ id: "r88", service: "trace-ingest", minutesAgo: 66, change: "Record the tool call id on every span" }],
    schemaChanged: true,
    configOnly: false,
    fix: "Re-run migration 0031, then replay the ingest backlog. Do not roll back: the buffered rows carry the new column.",
    canaryErrorRate: 0.1,
  },
  {
    id: "run-timeouts",
    from: "sam@lakeside (customer channel)",
    channel: "chat",
    title: "Agent runs time out every afternoon",
    text: "Roughly one run in ten times out between 1 and 3 pm. Retrying usually works.",
    service: "agent-runtime",
    tenantsAffected: 1,
    tenantsTotal: 120,
    startedMinutesAgo: 2880,
    blocking: false,
    metrics: [
      { name: "run timeouts (this tenant)", unit: "%", baseline: 0.5, now: 9.8 },
      { name: "Postgres pool in use", unit: "of 20", baseline: 7, now: 20 },
    ],
    logs: [
      "agent-runtime  WARN  timeout acquiring Postgres connection after 10000ms (tenant=lakeside)",
      "agent-runtime  INFO  tenant=lakeside runs 34 concurrent workflows at peak",
    ],
    deploys: [],
    schemaChanged: false,
    configOnly: true,
    fix: "Raise this tenant's connection pool from 20 to 40 behind a transaction-mode pooler.",
    canaryErrorRate: 0.6,
  },
  {
    id: "vague-slow",
    from: "kim@harbor (customer channel)",
    channel: "chat",
    title: "“The dashboard feels slow”",
    text: "Not sure when it started. It just feels slow lately.",
    service: "dashboard",
    tenantsAffected: 1,
    tenantsTotal: 120,
    startedMinutesAgo: 10080,
    blocking: false,
    metrics: [{ name: "dashboard p95", unit: "ms", baseline: 640, now: 690 }],
    logs: ["dashboard  INFO  no errors for tenant=harbor in 7 days"],
    deploys: [],
    schemaChanged: false,
    configOnly: false,
    fix: "Ask which page, what time and how long it takes; add page-level timing for this tenant.",
    canaryErrorRate: 0,
  },
];

export const report = (id: string): Report | undefined => REPORTS.find((r) => r.id === id);
