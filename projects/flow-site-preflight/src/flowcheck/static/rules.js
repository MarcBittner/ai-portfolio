// The checks run in the visitor's browser: a pasted export never leaves it.
export const GROUPS = ["business", "nonBusiness", "blocked"];

export const CONNECTOR_NAMES = {
  sharepointonline: "SharePoint",
  office365: "Office 365 Outlook",
  teams: "Microsoft Teams",
  commondataserviceforapps: "Dataverse",
  sql: "SQL Server",
  http: "HTTP",
  dropbox: "Dropbox",
  gmail: "Gmail",
};

export class InputError extends Error {
  constructor(field, message) {
    super(`${field}: ${message}`);
    this.field = field;
  }
}

export function parseFlow(text) {
  let doc;
  try {
    doc = JSON.parse(text);
  } catch (e) {
    throw new InputError("Flow definition", `not valid JSON (${e.message})`);
  }
  const def = defOf(doc);
  if (!isObject(def?.triggers) || !Object.keys(def.triggers).length)
    throw new InputError("Flow definition", 'no "triggers" found');
  if (!isObject(def.actions)) throw new InputError("Flow definition", 'no "actions" found');
  return doc;
}

const isObject = (v) => v !== null && typeof v === "object" && !Array.isArray(v);
export const defOf = (doc) => doc?.properties?.definition ?? doc?.definition ?? doc;

export function walk(actions, out = []) {
  for (const [name, a] of Object.entries(actions ?? {})) {
    if (!isObject(a)) continue;
    out.push({ name, a, siblings: actions });
    walk(a.actions, out);
    walk(a.else?.actions, out);
    walk(a.default?.actions, out);
    for (const c of Object.values(a.cases ?? {})) walk(c.actions, out);
  }
  return out;
}

export function connectorOf(step) {
  if (step.type === "Http") return "http";
  const host = step.inputs?.host;
  const raw = host?.apiId?.split("/").pop() ?? host?.connectionName;
  return raw ? raw.replace(/^shared_/, "").replace(/_\d+$/, "") : null;
}

const label = (c) => CONNECTOR_NAMES[c] ?? c;
const opOf = (s) => s.inputs?.host?.operationId ?? "";

function strings(value, path = [], out = []) {
  if (typeof value === "string") out.push({ path, value });
  else if (value && typeof value === "object")
    for (const [k, v] of Object.entries(value)) strings(v, [...path, k], out);
  return out;
}

const SECRET_KEY = /^(authorization|password|client_?secret|api[-_]?key|x-api-key|secret)$/i;
const isExpression = (v) => v.startsWith("@") || v.includes("@{");
const literalSecrets = (step) =>
  strings(step.inputs).filter(
    (s) => SECRET_KEY.test(s.path.at(-1)) && s.value && !isExpression(s.value),
  );
const literalPlaces = (inputs) =>
  strings(inputs).filter(
    (s) =>
      !isExpression(s.value) &&
      (/^https:\/\/[\w-]+\.sharepoint\.com\//i.test(s.value) ||
        /^[\w.+-]+@[\w-]+\.[\w.]+$/.test(s.value)),
  );

export function checkFlow(doc, policy) {
  const def = defOf(doc);
  const steps = walk(def.actions);
  const triggers = Object.entries(def.triggers).map(([name, a]) => ({ name, a }));
  const found = [];
  const add = (id, level, where, title, why, fix) => found.push({ id, level, where, title, why, fix });

  const used = new Map();
  for (const { name, a } of [...triggers, ...steps]) {
    const c = connectorOf(a);
    if (c) used.set(c, [...(used.get(c) ?? []), name]);
  }
  const groupOf = (c) => policy[c] ?? "nonBusiness";
  for (const [c, names] of used)
    if (groupOf(c) === "blocked")
      add(`blocked:${c}`, "block", names.join(", "), `${label(c)} is blocked by the data policy`,
        "The environment will refuse to save or run the flow.", "Remove the steps that use this connector.");
  const business = [...used.keys()].filter((c) => groupOf(c) === "business");
  const other = [...used.keys()].filter((c) => groupOf(c) === "nonBusiness");
  if (business.length && other.length)
    for (const c of other)
      add(`mix:${c}`, "block", used.get(c).join(", "),
        `${label(c)} (non-business) is mixed with ${business.map(label).join(", ")} (business)`,
        "A data loss prevention policy stops one flow from using both groups.",
        "Remove these steps, or have an administrator move the connector to the business group.");

  for (const { name, a } of triggers) {
    const p = a.inputs?.parameters ?? {};
    const listens = connectorOf(a) === "sharepointonline" && /Updated|Changed/i.test(opOf(a));
    const writesBack = steps.filter(
      (s) => connectorOf(s.a) === "sharepointonline" && /^(Patch|Update)/i.test(opOf(s.a)) &&
        s.a.inputs.parameters?.dataset === p.dataset && s.a.inputs.parameters?.table === p.table,
    );
    if (listens && writesBack.length && !a.conditions?.length)
      add(`loop:${name}`, "block", writesBack.map((s) => s.name).join(", "), "The flow can trigger itself for ever",
        "It starts when an item changes, then changes that same item, with no trigger condition.",
        "Add a trigger condition so it starts only while Status is Submitted.");
  }

  for (const { name, a } of [...triggers, ...steps]) {
    if (literalSecrets(a).length)
      add(`secret:${name}`, "block", name, "A password or key is typed into the step",
        "Anyone who can edit or export the flow can read it, and it shows in run history.",
        "Move it to an environment variable and turn on secure inputs.");
    if (literalPlaces(a.inputs).length)
      add(`literal:${name}`, "warn", name, "A site address or mailbox is typed into the step",
        `Moving the solution from development to production keeps pointing at ${literalPlaces(a.inputs)[0].value}.`,
        "Replace it with an environment variable.");
    if (connectorOf(a) === "sharepointonline" && opOf(a) === "GetItems" && !a.runtimeConfiguration?.paginationPolicy)
      add(`paging:${name}`, "warn", name, "Get items stops at the first 100 rows",
        "The list grows past 100 and later items are silently skipped.", "Turn on pagination.");
  }

  const handled = steps.some(({ a }) =>
    Object.values(a.runAfter ?? {}).some((states) => states.includes("Failed")));
  if (steps.length && !handled)
    add("nofailure", "warn", "whole flow", "Nothing happens when a step fails",
      "The request just stops and the person who sent it is never told.",
      "Add a step that runs after failure and tells the owner.");

  return { connectors: [...used.keys()], findings: found, verdict: verdictOf(found) };
}

export function verdictOf(findings) {
  if (findings.some((f) => f.level === "block")) return "Do not release";
  return findings.length ? "Release with care" : "Ready to release";
}

export function applyFix(doc, id) {
  const next = structuredClone(doc);
  const def = defOf(next);
  const [kind, ...rest] = id.split(":");
  const key = rest.join(":");
  const all = () => [
    ...Object.entries(def.triggers).map(([name, a]) => ({ name, a, siblings: def.triggers })),
    ...walk(def.actions),
  ];
  const step = all().find((s) => s.name === key);
  const parameter = (name, secure) => {
    def.parameters ??= {};
    def.parameters[name] = { type: secure ? "SecureString" : "String" };
    return `@parameters('${name}')`;
  };
  const replace = (items, secure) => {
    for (const { path } of items) {
      const holder = path.slice(0, -1).reduce((o, k) => o[k], step.a.inputs);
      const name = `${key}_${path.at(-1)}`.replace(/[^\w]/g, "_");
      holder[path.at(-1)] = parameter(name, secure);
    }
  };
  if (kind === "blocked" || kind === "mix") {
    for (const s of all().filter((s) => connectorOf(s.a) === key)) {
      if (s.siblings === def.triggers) continue;
      delete s.siblings[s.name];
      for (const other of Object.values(s.siblings))
        if (other.runAfter?.[s.name]) {
          delete other.runAfter[s.name];
          Object.assign(other.runAfter, s.a.runAfter ?? {});
        }
    }
  } else if (kind === "loop") {
    step.a.conditions = [{ expression: "@equals(triggerBody()?['Status']?['Value'], 'Submitted')" }];
  } else if (kind === "secret") {
    replace(literalSecrets(step.a), true);
    step.a.runtimeConfiguration = { ...step.a.runtimeConfiguration, secureData: { properties: ["inputs"] } };
  } else if (kind === "literal") {
    replace(literalPlaces(step.a.inputs), false);
  } else if (kind === "paging") {
    step.a.runtimeConfiguration = { ...step.a.runtimeConfiguration, paginationPolicy: { minimumItemCount: 5000 } };
  } else if (kind === "nofailure") {
    const last = Object.keys(def.actions).at(-1);
    def.actions.Tell_owner_it_failed = {
      type: "OpenApiConnection",
      runAfter: { [last]: ["Failed", "TimedOut"] },
      inputs: {
        host: { connectionName: "shared_teams", operationId: "PostMessageToConversation" },
        parameters: { message: "The flow failed. Open the run history." },
      },
    };
  }
  return next;
}

const COLUMNS = ["item", "type", "list", "principal", "principaltype", "role"];
const TYPES = ["site", "library", "list", "folder"];
const KINDS = ["group", "user", "guest", "everyone"];
const ROLES = ["Read", "Contribute", "Edit", "Full Control"];

export function parseAccess(text) {
  const lines = text.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
  const head = (lines.shift() ?? "").split(",").map((c) => c.trim().toLowerCase());
  const missing = COLUMNS.filter((c) => !head.includes(c));
  if (missing.length) throw new InputError("Permission table", `the first line lacks ${missing.join(", ")}`);
  if (!lines.length) throw new InputError("Permission table", "no rows under the first line");
  return lines.map((line, i) => {
    const cells = line.split(",").map((c) => c.trim());
    if (cells.length !== head.length)
      throw new InputError("Permission table", `line ${i + 2} has ${cells.length} values, expected ${head.length}`);
    const row = Object.fromEntries(head.map((h, n) => [h, cells[n]]));
    const pick = (column, allowed) => {
      const hit = allowed.find((a) => a.toLowerCase() === row[column].toLowerCase());
      if (!hit) throw new InputError("Permission table", `line ${i + 2}, ${column}: "${row[column]}" is not one of ${allowed.join(", ")}`);
      return hit;
    };
    for (const c of ["item", "principal"])
      if (!row[c]) throw new InputError("Permission table", `line ${i + 2}, ${c} is empty`);
    if (row.type.toLowerCase() === "folder" && !row.list)
      throw new InputError("Permission table", `line ${i + 2}, list is empty for a folder`);
    return { item: row.item, type: pick("type", TYPES), list: row.list, principal: row.principal,
      kind: pick("principaltype", KINDS), role: pick("role", ROLES) };
  });
}

const q = (s) => `'${s.replace(/'/g, "''")}'`;

function command(row, verb) {
  const who = row.kind === "group" ? `-Group ${q(row.principal)}` : `-User ${q(row.principal)}`;
  const tail = `${who} -${verb} ${q(row.role)}`;
  if (row.type === "site") return `Set-PnPWebPermission ${tail}`;
  if (row.type === "folder") return `Set-PnPFolderPermission -List ${q(row.list)} -Identity ${q(row.item)} ${tail}`;
  return `Set-PnPListPermission -Identity ${q(row.item)} ${tail}`;
}

export function checkAccess(rows) {
  const findings = [];
  const remove = [];
  for (const r of rows) {
    const reasons = [];
    if (r.kind === "everyone") reasons.push(["block", "Everyone in the company has access"]);
    if (r.kind === "guest" && r.role !== "Read") reasons.push(["block", `An outside guest can change content (${r.role})`]);
    if (r.kind === "user") reasons.push(["warn", "Access given to one person, not through a group"]);
    if (r.role === "Full Control" && !(r.kind === "group" && /owners$/i.test(r.principal)))
      reasons.push(["block", "Full Control outside the Owners group"]);
    if (!reasons.length) continue;
    findings.push({
      level: reasons.some(([l]) => l === "block") ? "block" : "warn",
      where: `${r.item} (${r.type})`, who: r.principal, title: reasons.map(([, t]) => t).join("; "),
    });
    remove.push(r);
  }
  const script = (verb, rowsToChange, head) =>
    [`# ${head}`, "Connect-PnPOnline -Url $SiteUrl -Interactive -ClientId $ClientId", ...rowsToChange.map((r) => command(r, verb))].join("\n");
  return {
    findings,
    verdict: verdictOf(findings),
    script: remove.length ? script("RemoveRole", remove, "Review each line before running. Add people to the right group first.") : "",
    undo: remove.length ? script("AddRole", remove, "Puts back exactly what the script above removes.") : "",
  };
}
