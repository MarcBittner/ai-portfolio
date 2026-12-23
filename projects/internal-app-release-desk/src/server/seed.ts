import type { Advisory } from "./audit.js";
import type { Files } from "./audit.js";
import { hashFiles, type App } from "./workflow.js";

export const SEED_ADVISORIES: Advisory[] = [
  { pkg: "lodash", below: "4.17.21", severity: "high", summary: "Older versions let crafted input change how the whole program behaves." },
];

export const NEW_ADVISORY: Advisory = {
  pkg: "csv-parse", below: "5.6.0", severity: "critical",
  summary: "Invented advisory for this demo: a crafted spreadsheet upload can crash the app.",
};

const pkg = (deps: Record<string, string>) => JSON.stringify({ dependencies: deps }, null, 2) + "\n";
const readme = (name: string) => `# ${name}\n`;
const test = 'import { test } from "vitest";\ntest("signed-out callers are refused", () => {});\n';

const payoutsBad = `import { db } from "../lib/db";

export default async function handler(req, res) {
  const creator = req.query.creator;
  const rows = await db.query(\`select id, amount, status from payouts where creator = '\${creator}'\`);
  res.json(rows);
}
`;
const payoutsGood = `import { requireUser } from "../lib/auth";
import { db } from "../lib/db";

export default async function handler(req, res) {
  const user = await requireUser(req);
  const rows = await db.query("select id, amount, status from payouts where owner_id = $1", [user.id]);
  res.json(rows);
}
`;
const sqlBad = `create table payouts (
  id bigint primary key,
  owner_id uuid not null,
  creator text,
  amount numeric,
  bank_account text,
  status text
);
`;
const sqlGood = sqlBad + `alter table payouts enable row level security;
create policy own_rows on payouts using (owner_id = auth.uid());
`;
const adminBad = `import { createClient } from "@supabase/supabase-js";

export const admin = createClient(
  process.env.NEXT_PUBLIC_DB_URL,
  process.env.NEXT_PUBLIC_SERVICE_ROLE_KEY,
);
`;
const adminGood = `export async function loadPayouts() {
  const res = await fetch("/api/payouts");
  return res.json();
}
`;
const sendBad = `import { requireUser } from "../lib/auth";

export default async function handler(req, res) {
  await requireUser(req);
  await fetch("https://bank.example/transfer", {
    method: "POST",
    headers: { authorization: \`Bearer \${process.env.BANK_API_KEY}\` },
    body: JSON.stringify({ ref: req.body.ref, key: process.env.DB_SERVICE_KEY }),
  });
  res.json({ ok: true });
}
`;

const briefBad = `import Anthropic from "@anthropic-ai/sdk";
import { requireUser } from "../lib/auth";
import { db } from "../lib/db";

const model = new Anthropic({ apiKey: "sk-demo-000000-not-a-real-key" });

export default async function handler(req, res) {
  const user = await requireUser(req);
  const briefs = await db.from("briefs").select("*").eq("owner_id", user.id);
  res.json(briefs);
}
`;
const briefGood = `import Anthropic from "@anthropic-ai/sdk";
import { requireUser } from "../lib/auth";
import { db } from "../lib/db";

const model = new Anthropic({ apiKey: process.env.MODEL_API_KEY });

export default async function handler(req, res) {
  const user = await requireUser(req);
  const briefs = await db.from("briefs").select("id, title, due").eq("owner_id", user.id);
  res.json(briefs);
}
`;

const footageBad = `import { requireUser } from "../lib/auth";
import { db } from "../lib/db";

export default async function handler(req, res) {
  const user = await requireUser(req);
  const request = await db.from("footage_requests").select("id, shoot, notes").eq("id", req.query.id);
  res.json(request);
}
`;
const footageGood = footageBad.replace('.eq("id", req.query.id)', '.eq("id", req.query.id).eq("owner_id", user.id)');

const simple = (table: string, secret: string) => `import { requireUser } from "../lib/auth";
import { connect } from "../lib/db";

export default async function handler(req, res) {
  const user = await requireUser(req);
  const db = connect(process.env.${secret});
  res.json(await db.from("${table}").select("id, title").eq("owner_id", user.id));
}
`;

function ready(name: string, deps: Record<string, string>, files: Files): Files {
  return { ...files, "package.json": pkg(deps), "README.md": readme(name), "api/handler.test.ts": test };
}

export function seedApps(now: Date): App[] {
  const ago = (days: number) => new Date(now.getTime() - days * 86_400_000).toISOString();
  const app = (a: Partial<App> & Pick<App, "id" | "name" | "builder" | "team" | "purpose" | "files">): App =>
    ({ fixes: {}, secretsGranted: [], signoff: null, live: null, ...a });
  const liveOf = (files: Files, secrets: string[], days: number) => ({ files, hash: hashFiles(files), at: ago(days), secrets });

  const payoutFiles: Files = {
    "api/payouts.ts": payoutsBad, "api/send.ts": sendBad, "db/schema.sql": sqlBad, "components/Admin.tsx": adminBad,
    "package.json": pkg({ react: "18.3.1", "react-payout-magic": "1.0.0" }),
  };
  const clip = ready("Clip Naming Tool", { "csv-parse": "5.5.0" }, { "api/names.ts": simple("clips", "DB_KEY") });
  const callSheetPkg = { lodash: "4.17.15" };
  const callSheet = ready("Call Sheet Mailer", callSheetPkg, { "api/sheets.ts": simple("call_sheets", "MAIL_API_KEY") });

  return [
    app({ id: "payouts", name: "Creator Payout Tracker", builder: "Jess (producer)", team: "Production",
      purpose: "Shows what each creator is owed and sends the bank transfer.", files: payoutFiles,
      secretsGranted: ["DB_SERVICE_KEY", "BANK_API_KEY", "CHAT_ADMIN_TOKEN"],
      fixes: { "api/payouts.ts": payoutsGood, "db/schema.sql": sqlGood, "components/Admin.tsx": adminGood,
        "package.json": pkg({ react: "18.3.1" }) } }),
    app({ id: "briefs", name: "Ad Brief Builder", builder: "Marcus (creative strategist)", team: "Creative",
      purpose: "Drafts a shoot brief from a product page.",
      files: ready("Ad Brief Builder", { "@anthropic-ai/sdk": "0.40.0" }, { "api/briefs.ts": briefBad }),
      secretsGranted: ["MODEL_API_KEY"], fixes: { "api/briefs.ts": briefGood } }),
    app({ id: "footage", name: "Footage Request Board", builder: "Lena (editor)", team: "Post-production",
      purpose: "Editors ask the studio for extra clips.",
      files: ready("Footage Request Board", { react: "18.3.1" }, { "api/request.ts": footageBad }),
      fixes: { "api/request.ts": footageGood } }),
    app({ id: "schedule", name: "Shoot Schedule Helper", builder: "Dev (studio coordinator)", team: "Studio",
      purpose: "Books stages and crew for the week.",
      files: ready("Shoot Schedule Helper", { "date-fns": "4.1.0" }, { "api/shoots.ts": simple("shoots", "CALENDAR_TOKEN") }),
      secretsGranted: ["CALENDAR_TOKEN", "PAYROLL_API_KEY"] }),
    app({ id: "clips", name: "Clip Naming Tool", builder: "Lena (editor)", team: "Post-production",
      purpose: "Renames exported ads to the house naming rule.", files: clip, secretsGranted: ["DB_KEY"],
      live: liveOf(clip, ["DB_KEY"], 60),
      fixes: { "package.json": pkg({ "csv-parse": "5.6.0" }) } }),
    app({ id: "callsheets", name: "Call Sheet Mailer", builder: "Dev (studio coordinator)", team: "Studio",
      purpose: "Emails the next day's call sheet to crew.", files: callSheet, secretsGranted: ["MAIL_API_KEY"],
      live: liveOf(callSheet, ["MAIL_API_KEY"], 45), fixes: { "package.json": pkg({ lodash: "4.17.21" }) } }),
  ];
}
