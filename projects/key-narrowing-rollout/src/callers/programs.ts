import { partSchema } from "./company.ts";

export interface Operation { query: string; variables?: Record<string, unknown> }
export interface Answer { ok: boolean; data: any }
export interface Turn {
  send(op: Operation): Promise<Answer>;
  /** Kept between the runs of one program. */
  memory: { n?: number; open?: string; last?: string; runs?: number };
  jobChanged: boolean;
}
export interface Program {
  key: string; agent: string;
  /** Minutes after midnight (UTC) at which it runs on this day of the 90 days. */
  timetable(day: Date): number[];
  /** Seconds between two runs while somebody watches. null: it does not run in those minutes. */
  live: number | null;
  run(t: Turn): Promise<void>;
}

const weekday = (d: Date) => d.getUTCDay() >= 1 && d.getUTCDay() <= 5;
const at = (h: number, m = 0) => h * 60 + m;
const runs = (t: Turn) => (t.memory.runs = (t.memory.runs ?? 1) + 1);

export const SYNC_JOB = `mutation NightlySync($catalog: String!, $search: String!) {
  catalog: publishPart(graph: "shop", environment: "staging", part: "catalog", schema: $catalog) { version }
  search: publishPart(graph: "shop", environment: "staging", part: "search", schema: $search) { version }
}`;
export const SYNC_JOB_CHANGED = `mutation NightlySync($catalog: String!, $search: String!) {
  catalog: publishPart(graph: "shop", environment: "staging", part: "catalog", schema: $catalog) { version }
  search: publishPart(graph: "shop", environment: "staging", part: "search", schema: $search) { version }
  live: publishPart(graph: "shop", environment: "prod", part: "search", schema: $search) { version }
}`;
const DOCS_PARTS = ["prod", "staging"].flatMap((e) => ["accounts", "catalog", "orders", "payments", "reviews", "search"].map((p) => [e, p] as const));

/** The twelve keys have thirteen programs: one key is shared by two. The key nobody uses has a program that never runs. */
export const programs: Program[] = [
  {
    key: "ci-publish-2022", agent: "ci-pipeline/4.2", live: 4, timetable: (d) => (weekday(d) ? [at(9, 20), at(14, 40)] : []),
    async run(t) {
      const n = runs(t), parts = ["orders", "payments"].map((part) => ({ part, schema: partSchema(part, n) }));
      for (const environment of ["staging", "prod"]) {
        const checked = await t.send({
          query: `mutation CheckRelease($environment: String!, $orders: String!, $payments: String!) {\n  orders: checkPart(graph: "shop", environment: $environment, part: "orders", schema: $orders) { ok problem }\n  payments: checkPart(graph: "shop", environment: $environment, part: "payments", schema: $payments) { ok problem }\n}`,
          variables: { environment, orders: parts[0]!.schema, payments: parts[1]!.schema },
        });
        if (checked.ok) await t.send({
          query: `mutation Release($environments: [String!]!, $parts: [PartInput!]!) {\n  publishParts(graph: "shop", environments: $environments, parts: $parts) { version }\n}`,
          variables: { environments: [environment], parts },
        });
      }
    },
  },
  {
    key: "nightly-sync", agent: "nightly-sync/1.8", live: 3, timetable: () => [at(2)],
    async run(t) {
      const n = runs(t);
      await t.send({ query: t.jobChanged ? SYNC_JOB_CHANGED : SYNC_JOB, variables: { catalog: partSchema("catalog", n), search: partSchema("search", n) } });
    },
  },
  {
    key: "preview-bot", agent: "preview-bot/2.0", live: 4, timetable: (d) => (weekday(d) ? [at(10), at(17)] : []),
    async run(t) {
      const { open } = t.memory;
      if (open) {
        t.memory.open = undefined;
        await t.send({ query: `mutation ClosePreview($name: String!) {\n  deleteEnvironment(graph: "shop", name: $name) { deleted }\n}`, variables: { name: open } });
        return;
      }
      t.memory.n = (t.memory.n ?? 400) + 1;
      const name = `pr-${t.memory.n}`;
      const r = await t.send({ query: `mutation OpenPreview($name: String!) {\n  createEnvironment(graph: "shop", name: $name) { environment { name } }\n}`, variables: { name } });
      if (r.ok) t.memory.open = name;
    },
  },
  {
    key: "year-end-report", agent: "finance-report/0.3", live: null, timetable: (d) => (d.getUTCMonth() === 10 && d.getUTCDate() === 20 ? [at(8)] : []),
    async run(t) {
      await t.send({ query: `query YearEnd {\n  graph(id: "backoffice") { environment(name: "prod") { usage { requests } } }\n}` });
    },
  },
  {
    key: "monthly-invoice", agent: "invoice-run/3.1", live: 10, timetable: (d) => (d.getUTCDate() === 1 ? [at(6)] : []),
    async run(t) {
      await t.send({ query: `query MonthlyInvoice($env: String! = "prod") {\n  shop: graph(id: "shop") { ...Billed }\n  logistics: graph(id: "logistics") { ...Billed }\n  backoffice: graph(id: "backoffice") { ...Billed }\n}\nfragment Billed on Graph { environment(name: $env) { usage { requests } } }` });
    },
  },
  { key: "legacy-deploy-hook", agent: "deploy-hook/1.0", live: null, timetable: () => [], async run() {} },
  {
    key: "shared-release-key", agent: "release-bot/3.1", live: 6, timetable: (d) => (d.getUTCDay() === 2 || d.getUTCDay() === 4 ? [at(11)] : []),
    async run(t) {
      const n = runs(t);
      await t.send({
        query: `mutation LogisticsRelease($parts: [PartInput!]!) {\n  publishParts(graph: "logistics", environments: ["prod"], parts: $parts) { version }\n}`,
        variables: { parts: ["shipments", "tracking"].map((part) => ({ part, schema: partSchema(part, n) })) },
      });
    },
  },
  {
    key: "shared-release-key", agent: "member-sync/0.9", live: 9, timetable: (d) => (d.getUTCDay() === 1 ? [at(7, 30)] : []),
    async run(t) {
      await t.send({ query: `mutation InviteNewStaff($email: String!) {\n  inviteMember(email: $email) { email }\n}`, variables: { email: `staff-${runs(t)}@parcels.example` } });
    },
  },
  {
    key: "schema-docs", agent: "schema-docs/5.0", live: 5, timetable: () => [at(4)],
    async run(t) {
      const lines = DOCS_PARTS.map(([e, p]) => `  ${e}_${p}: node(ref: "part:shop/${e}/${p}") { ...Page }`);
      await t.send({ query: `query BuildDocs {\n${lines.join("\n")}\n  traffic: node(ref: "usage:shop/prod") { ...Page }\n}\nfragment Page on Readable { ref document }` });
    },
  },
  {
    key: "usage-reporter", agent: "usage-reporter/2.4", live: 1, timetable: () => Array.from({ length: 2880 }, (_, i) => i / 2),
    async run(t) {
      const n = runs(t);
      await t.send({
        query: `mutation ReportUsage($shop: Int!, $logistics: Int!) {\n  shop: reportUsage(graph: "shop", environment: "prod", requests: $shop) { accepted }\n  logistics: reportUsage(graph: "logistics", environment: "prod", requests: $logistics) { accepted }\n}`,
        variables: { shop: 40 + (n * 7) % 23, logistics: 12 + (n * 5) % 11 },
      });
    },
  },
  {
    key: "router-config", agent: "router-config/1.1", live: 8, timetable: (d) => (d.getUTCDay() === 3 ? [at(13)] : []),
    async run(t) {
      const n = runs(t);
      await t.send({
        query: `mutation MoveTraffic($staging: String!, $prod: String!) {\n  staging: changeRouting(graph: "logistics", environment: "staging", url: $staging) { environment { name } }\n  prod: changeRouting(graph: "logistics", environment: "prod", url: $prod) { environment { name } }\n}`,
        variables: { staging: `https://router-${n % 2}.staging.example`, prod: `https://router-${n % 2}.prod.example` },
      });
    },
  },
  {
    key: "inventory-scan", agent: "inventory-scan/0.7", live: 6, timetable: () => [at(12, 30)],
    async run(t) {
      await t.send({ query: `query Inventory {\n  graphs { id environments { name usage { requests } } }\n}` });
    },
  },
  {
    key: "security-ops", agent: "key-rotation/1.4", live: 8, timetable: (d) => (d.getUTCDay() === 1 ? [at(5), at(5, 10)] : [at(5)]),
    async run(t) {
      const n = runs(t);
      // In the 90 days the second run of a Monday rotates; live every third run does.
      if (t.memory.open === "rotate" || (t.memory.n && n % 3 === 0)) {
        t.memory.open = undefined;
        const made = await t.send({ query: `mutation MakeKey($name: String!) {\n  createKey(name: $name) { id }\n}`, variables: { name: `rotation-${n}` } });
        if (t.memory.last) await t.send({ query: `mutation RetireKey($id: ID!) {\n  revokeKey(id: $id) { id }\n}`, variables: { id: t.memory.last } });
        t.memory.last = made.data?.createKey?.id;
        return;
      }
      await t.send({ query: `query ExportAudit {\n  auditLog(first: 50) { at action resource actor }\n}` });
    },
  },
];
export const KEYS = [...new Set(programs.map((p) => p.key))];
/** The number of the last pull request in the 90 days; live runs go on from here. */
export const LAST_PR = 464;
