export type Severity = "blocker" | "high" | "medium" | "note";
export type Area = "Database" | "Keys" | "Hosting";
export interface Finding {
  id: string;
  severity: Severity;
  area: Area;
  title: string;
  plain: string;
  where: string;
  fix: string;
}
export interface Inputs {
  sql: string;
  env: string;
  vercel: string;
}

const PERSONAL = /\b(e_?mail|full_name|first_name|last_name|student\w*|birth\w*|dob|phone|address|grade|notes)\b/i;

/** Splits SQL on top-level semicolons; comments are dropped, strings and dollar-quoted bodies kept whole. */
export function statements(sql: string): string[] {
  const out: string[] = [];
  let cur = "";
  const token = /(--[^\n]*)|(\/\*[\s\S]*?(?:\*\/|$))|('(?:[^']|'')*'?)|("[^"]*"?)|(\$(\w*)\$[\s\S]*?(?:\$\6\$|$))|(;)|([\s\S])/g;
  for (const m of sql.matchAll(token)) {
    if (m[1] || m[2]) cur += " ";
    else if (m[7]) {
      out.push(cur);
      cur = "";
    } else cur += m[0];
  }
  out.push(cur);
  return out.map((s) => s.replace(/\s+/g, " ").trim()).filter(Boolean);
}

const name = (raw: string) => raw.replace(/"/g, "").replace(/^public\./i, "").toLowerCase();
const exposed = (table: string) => !table.includes(".");

export function checkSql(sql: string): Finding[] {
  const list = statements(sql);
  const found: Finding[] = [];
  const tables = new Map<string, string>();
  const rls = new Set<string>();
  const policies = new Map<string, number>();
  for (const s of list) {
    let m = s.match(/^create table (?:if not exists )?([\w."]+)\s*\(([\s\S]*)\)/i);
    if (m) tables.set(name(m[1]), m[2]);
    m = s.match(/^alter table (?:if exists )?(?:only )?([\w."]+) enable row level security/i);
    if (m) rls.add(name(m[1]));
    m = s.match(/^alter table (?:if exists )?(?:only )?([\w."]+) disable row level security/i);
    if (m) rls.delete(name(m[1]));
  }
  const add = (f: Omit<Finding, "area">) => found.push({ area: "Database", ...f });

  for (const s of list) {
    let m = s.match(/^create policy ("[^"]*"|\w+) on ([\w."]+)([\s\S]*)$/i);
    if (m) {
      const [, label, rawTable, rest] = m;
      const table = name(rawTable);
      policies.set(table, (policies.get(table) ?? 0) + 1);
      const command = rest.match(/\bfor (select|insert|update|delete|all)\b/i)?.[1].toLowerCase() ?? "all";
      if (/user_metadata/i.test(rest))
        add({
          id: `metadata:${table}:${label}`,
          severity: "blocker",
          title: `A rule on "${table}" trusts data the user can edit`,
          plain: "A signed-in person can change their own user_metadata, so they can give themselves any role or school this rule looks for.",
          where: `policy ${label} on ${table}`,
          fix: `Keep the role in app_metadata or in a table only the server writes:\ndrop policy ${label} on ${table};\n-- then recreate it using auth.jwt() -> 'app_metadata'`,
        });
      const open = /\b(using|with check)\s*\(\s*true\s*\)/i.test(rest);
      const limited = /\bto (authenticated|service_role)\b/i.test(rest);
      if (open && !/\bto service_role\b/i.test(rest)) {
        const personal = PERSONAL.test(tables.get(table) ?? "");
        if (command !== "select" || personal)
          add({
            id: `open:${table}:${label}`,
            severity: "blocker",
            title:
              command === "select"
                ? `${limited ? "Any signed-in user" : "Anyone"} can read every row of "${table}"`
                : `${limited ? "Any signed-in user" : "Anyone"} can change rows in "${table}"`,
            plain:
              command === "select"
                ? "This table holds personal details and the rule lets every row through, so one teacher can read another teacher's records."
                : "The rule says yes to every row, so records can be overwritten, added or removed by people who do not own them.",
            where: `policy ${label} on ${table}`,
            fix: `drop policy ${label} on ${table};\ncreate policy ${label} on ${table} for ${command}\n  to authenticated\n  ${command === "insert" ? "with check" : "using"} (owner_id = (select auth.uid()));`,
          });
      }
      continue;
    }
    m = s.match(/^create (?:or replace )?function ([\w."]+)/i);
    if (m && /\bsecurity definer\b/i.test(s.replace(/\$(\w*)\$[\s\S]*\$\1\$/, "")) && !/\bset search_path\b/i.test(s))
      add({
        id: `definer:${name(m[1])}`,
        severity: "high",
        title: `Function "${name(m[1])}" runs with full rights and an open search path`,
        plain: "It skips the access rules, and someone who can create objects could trick it into running their code instead.",
        where: `function ${name(m[1])}`,
        fix: `alter function ${name(m[1])} set search_path = '';`,
      });
    m = s.match(/^create (?:or replace )?view ([\w."]+)/i);
    if (m && !/security_invoker\s*=\s*(true|on)/i.test(s))
      add({
        id: `view:${name(m[1])}`,
        severity: "high",
        title: `View "${name(m[1])}" skips the access rules`,
        plain: "A view reads the tables as its owner unless told otherwise, so it can show rows the person is not allowed to see.",
        where: `view ${name(m[1])}`,
        fix: `alter view ${name(m[1])} set (security_invoker = true);`,
      });
    m = s.match(/^grant ([\s\S]+?) on (?:table )?([\w."]+|all tables in schema \w+) to ([\w", ]+)$/i);
    if (m && /\b(insert|update|delete|all|truncate)\b/i.test(m[1]) && /\banon\b/i.test(m[3]))
      add({
        id: `grant:${name(m[2])}`,
        severity: "high",
        title: `Visitors who are not signed in may write to "${name(m[2])}"`,
        plain: "Only the access rules now stand between a stranger and your data. Take the permission away so one bad rule is not enough.",
        where: `grant on ${name(m[2])}`,
        fix: `revoke insert, update, delete, truncate on ${name(m[2])} from anon;`,
      });
    m = s.match(/^insert into storage\.buckets \(([^)]*)\) values \(([\s\S]*)\)/i);
    if (m) {
      const columns = m[1].split(",").map((c) => c.trim().toLowerCase());
      const values = m[2].split(",").map((v) => v.trim().replace(/'/g, ""));
      const bucket = values[columns.indexOf("id")] ?? "bucket";
      if (values[columns.indexOf("public")]?.toLowerCase() === "true")
        add({
          id: `bucket:${bucket}`,
          severity: "high",
          title: `File bucket "${bucket}" is public`,
          plain: "Anyone with the link can download every file in it, and links get forwarded.",
          where: `storage bucket ${bucket}`,
          fix: `update storage.buckets set public = false where id = '${bucket}';`,
        });
    }
  }

  for (const table of tables.keys()) {
    if (!exposed(table)) continue;
    if (!rls.has(table))
      add({
        id: `rls:${table}`,
        severity: "blocker",
        title: `Table "${table}" has no row level security`,
        plain: "The public key shipped inside the web page is enough to read, change or delete everything in this table.",
        where: `table ${table}`,
        fix: `alter table ${table} enable row level security;`,
      });
    else if (!policies.get(table))
      add({
        id: `locked:${table}`,
        severity: "note",
        title: `Table "${table}" is locked to the app`,
        plain: "Security is on and there is no rule, so only the server can use it. Correct for internal tables; a bug if a screen should show it.",
        where: `table ${table}`,
        fix: "Nothing to do if only the server uses it.",
      });
  }
  if (tables.size && ![...tables.keys()].some((t) => /audit/.test(t)))
    add({
      id: "audit",
      severity: "medium",
      title: "No audit log table",
      plain: "After an incident nobody could say who changed or removed a record, or when.",
      where: "whole schema",
      fix: "create table audit_log (\n  id bigint generated always as identity primary key,\n  at timestamptz not null default now(),\n  actor uuid, action text not null, record text not null\n);\nalter table audit_log enable row level security;",
    });
  return found;
}

function jwtRole(value: string): string | undefined {
  const part = value.split(".")[1];
  if (!value.startsWith("eyJ") || !part) return undefined;
  try {
    return JSON.parse(atob(part.replace(/-/g, "+").replace(/_/g, "/"))).role;
  } catch {
    return undefined;
  }
}

/** Values are only inspected, never copied into a finding. */
export function checkEnv(env: string): Finding[] {
  const found: Finding[] = [];
  env.split("\n").forEach((line, i) => {
    const m = line.match(/^\s*(?:export\s+)?([A-Za-z_]\w*)\s*(?:=\s*(.*?))?\s*$/);
    if (!m) return;
    const key = m[1];
    const value = (m[2] ?? "").replace(/^["']|["']$/g, "");
    const browser = /^(NEXT_PUBLIC_|VITE_|PUBLIC_|REACT_APP_)/.test(key);
    const secretName = /SERVICE_ROLE|SECRET|PRIVATE|PASSWORD|DATABASE_URL/i.test(key);
    const secretValue = /^(sk-|sk_live_|sb_secret_|ghp_|github_pat_|re_)/.test(value) || jwtRole(value) === "service_role";
    if (browser && (secretName || secretValue))
      found.push({
        id: `browser:${key}`,
        severity: "blocker",
        area: "Keys",
        title: `${key} sends a secret to every visitor`,
        plain: "Names with this prefix are built into the web page. Anyone can open the page source and copy the key, which may bypass every access rule.",
        where: `env line ${i + 1}`,
        fix: `1. Rotate the key now: treat it as already seen.\n2. Rename it to ${key.replace(/^(NEXT_PUBLIC_|VITE_|PUBLIC_|REACT_APP_)/, "")}\n3. Use it only in server code.`,
      });
    else if (secretValue && !/(replace|example|xxxx)/i.test(value))
      found.push({
        id: `pasted:${key}`,
        severity: "medium",
        area: "Keys",
        title: `${key} holds what looks like a real secret`,
        plain: "Fine in the host's secret settings, not in a file that gets committed, mailed or pasted into a chat.",
        where: `env line ${i + 1}`,
        fix: "Keep the value in the host's environment settings. If this file was shared, rotate the key.",
      });
  });
  return found;
}

export class InputError extends Error {
  constructor(public field: keyof Inputs, message: string) {
    super(message);
  }
}

const WANTED: [string, string, string][] = [
  ["content-security-policy", "Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'"],
  ["x-content-type-options", "X-Content-Type-Options", "nosniff"],
  ["referrer-policy", "Referrer-Policy", "strict-origin-when-cross-origin"],
];

export function checkVercel(text: string): Finding[] {
  if (!text.trim()) return [];
  let config: unknown;
  try {
    config = JSON.parse(text);
  } catch (e) {
    throw new InputError("vercel", `vercel.json is not valid JSON: ${(e as Error).message}`);
  }
  if (!config || typeof config !== "object" || Array.isArray(config))
    throw new InputError("vercel", "vercel.json must be a JSON object, such as { \"headers\": [] }");
  const rules = (config as { headers?: unknown }).headers ?? [];
  if (!Array.isArray(rules)) throw new InputError("vercel", "vercel.json: \"headers\" must be a list");
  const set = rules.flatMap((r: any) =>
    (Array.isArray(r?.headers) ? r.headers : []).map((h: any) => ({
      source: String(r?.source ?? ""),
      key: String(h?.key ?? "").toLowerCase(),
      value: String(h?.value ?? ""),
    })),
  );
  const found: Finding[] = [];
  const everywhere = set.filter((h) => h.source === "/(.*)" || h.source === "/:path*");
  const missing = WANTED.filter(([key]) => !everywhere.some((h) => h.key === key));
  if (missing.length)
    found.push({
      id: "headers",
      severity: "medium",
      area: "Hosting",
      title: `${missing.length} browser protection header${missing.length > 1 ? "s are" : " is"} missing`,
      plain: "These tell the browser to refuse framing, guessed file types and leaked addresses. They cost a few lines.",
      where: missing.map(([, label]) => label).join(", "),
      fix: JSON.stringify({ headers: [{ source: "/(.*)", headers: WANTED.map(([, key, value]) => ({ key, value })) }] }, null, 2),
    });
  const wide = set.find((h) => h.key === "access-control-allow-origin" && h.value === "*");
  if (wide)
    found.push({
      id: "cors",
      severity: "high",
      area: "Hosting",
      title: "Any website may call your API from a visitor's browser",
      plain: "A page on another site can send requests to these addresses and read the answers.",
      where: `headers for ${wide.source}`,
      fix: "Replace * with your own address, for example https://app.example.org",
    });
  return found;
}

const ORDER: Severity[] = ["blocker", "high", "medium", "note"];

export function review(inputs: Inputs): Finding[] {
  if (!inputs.sql.trim() && !inputs.env.trim() && !inputs.vercel.trim())
    throw new InputError("sql", "Nothing to check: paste the database SQL, the variable list or vercel.json.");
  if (inputs.sql.trim() && !/\b(create|alter|grant|insert)\b/i.test(inputs.sql))
    throw new InputError("sql", "Database SQL has no create, alter, grant or insert statement: paste the migration files.");
  return [...checkSql(inputs.sql), ...checkEnv(inputs.env), ...checkVercel(inputs.vercel)].sort(
    (a, b) => ORDER.indexOf(a.severity) - ORDER.indexOf(b.severity),
  );
}

export const DUTIES = [
  ["owner", "A named person answers when it breaks"],
  ["alerts", "Errors and downtime send an alert to that person"],
  ["restore", "A backup was restored once, not only switched on"],
  ["retire", "There is a date to keep it or switch it off"],
  ["access", "It was used with a keyboard only and at phone width"],
  ["errors", "A failed save shows a message a teacher understands"],
] as const;

export type Verdict = "Do not ship" | "Not ready" | "Ready to ship";

export function verdict(findings: Finding[], done: ReadonlySet<string>): Verdict {
  if (findings.some((f) => f.severity === "blocker")) return "Do not ship";
  if (findings.some((f) => f.severity === "high" || f.severity === "medium") || DUTIES.some(([id]) => !done.has(id)))
    return "Not ready";
  return "Ready to ship";
}

export function teamNote(findings: Finding[], done: ReadonlySet<string>): string {
  const must = findings.filter((f) => f.severity !== "note");
  const open = DUTIES.filter(([id]) => !done.has(id));
  return [
    `Release decision: ${verdict(findings, done)}`,
    must.length ? `\nTo repair (${must.length}):` : "\nThe text checks found nothing to repair.",
    ...must.map((f) => `- ${f.title}. ${f.plain}`),
    open.length ? `\nStill to confirm (${open.length}):` : "\nAll launch duties are confirmed.",
    ...open.map(([, label]) => `- ${label}`),
    "\nThis was a reading of pasted files, not a test of the running product.",
  ].join("\n");
}
