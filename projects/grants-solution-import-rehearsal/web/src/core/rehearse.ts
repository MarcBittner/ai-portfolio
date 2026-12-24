import { type Component, type Facts, type Package, kindLabel } from "./package";

export type Action = "upgrade" | "stage" | "update";
/** carry: take production's change into the next build. release: production's change is given up.
 *  nolayer: the component is in the snapshot by mistake. accept: another solution on top is meant to win. */
export type Decision = "carry" | "release" | "nolayer" | "accept";
export type Settings = {
  EnvironmentVariables: { SchemaName: string; Value: string }[];
  ConnectionReferences: { LogicalName: string; ConnectionId: string; ConnectorId: string }[];
};
export type Input = {
  release: Package; installed: Package | null; snapshot: Package | null; others: Package[];
  settings: Settings | null; counts: Record<string, number>;
  action: Action; overwrite: boolean; decisions: Record<string, Decision>;
  /** Required solutions that the user says production has, because their files cannot be exported. */
  present?: string[];
};
export type Change = { fact: string; before?: string; after?: string };
export type FindingKind = "hidden" | "kept" | "privileges" | "clash" | "options" | "delete" | "leftover" | "above" | "setting";
export type Finding = {
  key: string; component: Component; kind: FindingKind;
  /** open: needs a decision. rebuild: goes into the next build. planned: the release plan deals with it. note: nothing to do. */
  status: "open" | "rebuild" | "planned" | "note";
  /** Changes in the release that production will not show. */
  hidden: Change[];
  /** What production has today and loses with this import. */
  lost: Change[];
  /** What production would lose if its layer were removed. */
  ifReleaseWins: Change[];
  options: Decision[];
  /** Production is byte for byte the installed version, so only the snapshot says that there is a layer. */
  silent?: boolean;
  /** All rows together, undefined while one of the counts is missing. */
  rows?: number; countKeys?: string[]; above?: string;
  /** What the deployment settings say for a variable or a connection. */
  value?: string;
};
/** `solution` is set when only the user can say whether production has it. */
export type Blocker = { id: string; text: string; fix: string; solution?: string };
export type Outcome = "fails" | "unsafe" | "rebuild" | "ready";
export type Result = { outcome: Outcome; blockers: Blocker[]; findings: Finding[]; after: Map<string, Facts> };

/** What `to` changed since `from`, as far as `other` does not say the same. */
function changes(from: Facts, to: Facts, other: Facts): Change[] {
  return [...new Set([...Object.keys(to), ...Object.keys(from)])]
    .filter((k) => to[k] !== from[k] && to[k] !== other[k])
    .map((fact) => ({ fact, before: from[fact], after: to[fact] }));
}
const sectionOf = (fact: string) => fact.split("|")[0];
const same = (a: Facts, b: Facts) => changes(a, b, {}).length === 0 && Object.keys(a).every((k) => a[k] === b[k]);

/** Forms merge section by section: a section production changed stays production's, the others come from the release. */
function mergeForm(base: Facts, release: Facts, prod: Facts): { facts: Facts; kept: Set<string> } {
  const kept = new Set([...Object.keys(prod), ...Object.keys(base)].filter((k) => prod[k] !== base[k]).map(sectionOf));
  const facts: Facts = {};
  for (const [k, v] of Object.entries(release)) if (!kept.has(sectionOf(k))) facts[k] = v;
  for (const [k, v] of Object.entries(prod)) if (kept.has(sectionOf(k))) facts[k] = v;
  const order = [...new Set([...Object.keys(release), ...Object.keys(prod)].map(sectionOf))];
  return { kept, facts: Object.fromEntries(order.flatMap((s) => Object.entries(facts).filter(([k]) => sectionOf(k) === s))) };
}

export const compareVersions = (a: string, b: string) => {
  const x = a.split(".").map(Number), y = b.split(".").map(Number);
  for (let i = 0; i < 4; i++) if ((x[i] ?? 0) !== (y[i] ?? 0)) return (x[i] ?? 0) - (y[i] ?? 0);
  return 0;
};

const escape = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const mentions = (text: string, name: string) => new RegExp(`(?<![a-z0-9_])_?${escape(name)}(?:_value)?(?![a-z0-9_])`, "i").test(text);
/** Column names repeat between tables, so a use counts only on the same table or next to that table's name. */
const uses = (c: Component, table: string, column: string) =>
  c.kind !== "column" && c.kind !== "choice" && c.kind !== "role" && mentions(c.text, column) && (c.table === table || mentions(c.text, table));

export function rehearse(input: Input): Result {
  const { release, installed, snapshot, others, counts, action, decisions } = input;
  const findings: Finding[] = [], blockers: Blocker[] = [], after = new Map<string, Facts>();
  const push = (f: Partial<Finding> & Pick<Finding, "key" | "component" | "kind" | "status">) =>
    findings.push({ hidden: [], lost: [], ifReleaseWins: [], options: [], ...f });

  if (!release.managed) blockers.push({ id: "unmanaged", text: `${release.label} ${release.version} is an unmanaged export.`, fix: "Export it again as managed. An unmanaged import would write everything into production's unmanaged layer." });
  if (installed && installed.uniqueName !== release.uniqueName)
    blockers.push({ id: "name", text: `The release is ${release.uniqueName}, the installed file is ${installed.uniqueName}.`, fix: "Open the version of the same solution that production has today." });
  else if (installed && compareVersions(release.version, installed.version) <= 0)
    blockers.push({ id: "version", text: `Version ${release.version} is not higher than ${installed.version}, which production already has.`, fix: "Raise the version in Dev and export again." });
  for (const r of release.requires) {
    const [, name = r.solution, version] = r.solution.match(/^(.*?)\s*\(([\d.]+)\)$/) ?? [];
    const there = [...others, ...(installed ? [installed] : [])].find((p) => p.uniqueName === name);
    if (there ? !version || compareVersions(there.version, version) >= 0 : input.present?.includes(r.solution)) continue;
    blockers.push(name === "Active"
      ? { id: "requires", text: `${r.neededBy} needs ${r.component}, which exists only as an unmanaged component in Dev.`, fix: "Add that component to the solution and export again." }
      : { id: "requires", text: `${r.neededBy} needs ${r.component} from ${r.solution || "another solution"}.`, fix: there ? `Production has ${there.version}. Update that solution first.` : "Install that solution first. If production has it already, say so here or add its file under Other managed solutions.",
        ...(!there && r.solution ? { solution: r.solution } : {}) });
  }

  for (const rc of release.components.values()) {
    if (rc.kind === "variable" || rc.kind === "connection") { after.set(rc.key, rc.facts); continue; }
    const base = installed?.components.get(rc.key)?.facts ?? {};
    const decision = decisions[rc.key];
    const prod = decision === "nolayer" ? undefined : snapshot?.components.get(rc.key);
    const top = [...others].reverse().find((p) => p.components.has(rc.key));

    if (rc.kind === "column") {
      const now = prod?.facts["property|Type"] ?? base["property|Type"], next = rc.facts["property|Type"];
      if (now && next && now !== next)
        blockers.push({ id: "type", text: `Production already has ${rc.table}.${rc.text} as ${now}. The release brings it as ${next}.`, fix: "A column cannot change its type. Give the new column another name in Dev." });
    }
    if (rc.kind === "role") {
      after.set(rc.key, rc.facts);
      const lost = prod ? changes(base, prod.facts, rc.facts) : [];
      if (lost.length) push({ key: rc.key, component: rc, kind: "privileges", lost, ifReleaseWins: lost, options: ["carry", "release"],
        status: decision === "carry" ? "rebuild" : decision === "release" ? "planned" : "open" });
      continue;
    }
    if (rc.kind === "choice") { choice(rc, base, prod); continue; }

    if (!prod) {
      const winner = rc.kind === "form" ? undefined : top;
      const winning = winner?.components.get(rc.key)?.facts;
      after.set(rc.key, winning ?? rc.facts);
      const hidden = winning ? changes(base, rc.facts, winning) : [];
      if (winner && hidden.length) push({ key: rc.key, component: rc, kind: "above", hidden, above: winner.label, options: ["accept"], status: decision === "accept" ? "planned" : "open" });
      continue;
    }

    const prodOnly = changes(base, prod.facts, rc.facts);
    const cleared = decision === "release" || (input.overwrite && rc.kind !== "form");
    const merged = rc.kind === "form" ? mergeForm(base, rc.facts, prod.facts) : { facts: prod.facts, kept: null };
    const hidden = changes(base, rc.facts, prod.facts).filter((c) => !merged.kept || merged.kept.has(sectionOf(c.fact)));
    const silent = !!installed && same(base, prod.facts);
    const shared = { key: rc.key, component: rc, ifReleaseWins: prodOnly, silent };
    const options: Decision[] = [...(prodOnly.length ? ["carry" as const] : []), "release", ...(silent ? ["nolayer" as const] : [])];
    if (cleared) {
      const above = rc.kind === "form" ? undefined : top?.components.get(rc.key)?.facts;
      after.set(rc.key, above ?? rc.facts);
      const under = above ? changes(base, rc.facts, above) : [];
      if (under.length) { push({ key: rc.key, component: rc, kind: "above", hidden: under, lost: prodOnly, above: top!.label, options: ["accept"], status: "open" }); continue; }
      if (prodOnly.length || decision === "release") push({ ...shared, kind: "hidden", lost: prodOnly, options, status: decision === "release" || !prodOnly.length ? "planned" : decision === "carry" ? "rebuild" : "open" });
      continue;
    }
    after.set(rc.key, merged.facts);
    if (hidden.length) push({ ...shared, kind: "hidden", hidden, options, status: decision === "carry" ? "rebuild" : "open" });
    else if (prodOnly.length) push({ ...shared, kind: "kept", options: [], status: "note" });
  }

  function choice(rc: Component, base: Facts, prod: Component | undefined): void {
    const decision = decisions[rc.key], removesLayer = input.overwrite || decision === "release";
    const current = prod?.facts ?? base;
    const result: Facts = { ...rc.facts };
    if (action === "update") for (const [k, v] of Object.entries(base)) result[k] ??= v;
    if (prod && !removesLayer) for (const [k, v] of Object.entries(prod.facts)) if (v !== base[k]) result[k] = v;
    after.set(rc.key, result);
    const at = (k: string) => `${rc.table}.${rc.text}=${k.split("|")[1]}`;
    const gone = Object.keys(current).filter((k) => result[k] === undefined);
    // A label the release itself renames is a wanted change; a value production gave its own meaning is not.
    const clash = Object.keys(rc.facts).filter((k) => prod && prod.facts[k] !== undefined && prod.facts[k] !== base[k] && prod.facts[k] !== rc.facts[k]);
    if (!gone.length && !clash.length) return;
    const facts = [...clash, ...gone], known = facts.map((k) => counts[at(k)]);
    const rows = known.some((n) => n === undefined) ? undefined : known.reduce((a, b) => a + b, 0);
    const change = (k: string): Change => ({ fact: k, before: current[k], after: rc.facts[k] });
    push({ key: rc.key, component: rc, kind: clash.length ? "clash" : "options", rows, countKeys: facts.map(at),
      hidden: removesLayer ? [] : clash.map((k) => ({ fact: k, before: base[k], after: rc.facts[k] })), lost: facts.filter((k) => result[k] !== current[k]).map(change),
      ifReleaseWins: facts.map(change), options: ["carry", "release"],
      status: decision === "carry" ? "rebuild" : rows === 0 && (decision === "release" || !clash.length) ? "planned" : "open" });
  }

  const goneTables = new Set([...(installed?.components.values() ?? [])].filter((c) => c.kind === "table" && !release.components.has(c.key)).map((c) => c.table));
  for (const c of installed?.uniqueName === release.uniqueName ? installed.components.values() : []) {
    if (release.components.has(c.key) || c.kind === "variable" || c.kind === "connection") continue;
    const inTable = c.kind !== "table" && goneTables.has(c.table);
    if (action === "update") {
      after.set(c.key, snapshot?.components.get(c.key)?.facts ?? c.facts);
      if (c.kind !== "choice" && !inTable) push({ key: c.key, component: c, kind: "leftover", status: "note" });
      continue;
    }
    if (c.kind === "choice" || inTable) continue;
    if (c.kind === "column" || c.kind === "table") {
      const countKey = c.kind === "table" ? c.table : `${c.table}.${c.text}`, rows = counts[countKey];
      push({ key: c.key, component: c, kind: "delete", rows, countKeys: [countKey], status: rows === 0 ? "note" : action === "stage" ? "planned" : "open" });
      const holder = holds(c);
      if (holder) blockers.push({ id: "depends", text: `${action === "stage" ? "Apply solution upgrade" : "The upgrade"} wants to delete ${c.kind === "table" ? c.table : `${c.table}.${c.text}`}, but ${holder.text} still uses it.`, fix: holder.fix });
    } else push({ key: c.key, component: c, kind: "delete", status: "note" });
  }

  function holds(c: Component): { text: string; fix: string } | undefined {
    const used = (x: Component) => (c.kind === "table" ? mentions(x.text, c.table) || x.table === c.table : uses(x, c.table, c.text));
    for (const p of others) {
      const by = [...p.components.values()].find((x) => x.kind !== "column" && x.kind !== "choice" && used(x));
      if (by) return { text: `the ${kindLabel(by.kind).toLowerCase()} "${by.name}" in ${p.label} ${p.version}`, fix: `Take the column out of that component and update ${p.label} first, or import with Update, which deletes nothing.` };
    }
    for (const x of snapshot?.components.values() ?? []) {
      if (x.kind === "column" || x.kind === "choice" || decisions[x.key] === "nolayer") continue;
      const inRelease = release.components.get(x.key);
      if (!inRelease && installed?.components.has(x.key)) continue; // it is deleted by the same upgrade
      const stays = !inRelease ? used(x) : x.kind === "form"
        ? Object.keys(after.get(x.key) ?? {}).some((f) => f.endsWith(`|field|${c.text}`))
        : JSON.stringify(after.get(x.key)) !== JSON.stringify(inRelease.facts) && used(x);
      if (stays) return { text: `production's own version of the ${kindLabel(x.kind).toLowerCase()} "${x.name}"`, fix: "Remove its unmanaged layer, or take the column out of it in production, before the column is deleted." };
    }
    return undefined;
  }

  for (const c of release.components.values()) {
    if (installed?.components.has(c.key) || after.get(c.key) === undefined) continue;
    if (c.kind !== "variable" && c.kind !== "connection") continue;
    const value = (c.kind === "variable" ? input.settings?.EnvironmentVariables.find((v) => v.SchemaName === c.text)?.Value
      : input.settings?.ConnectionReferences.find((r) => r.LogicalName === c.text)?.ConnectionId)?.trim() ?? "";
    if (!value && c.facts["default|"]) continue;
    push({ key: c.key, component: c, kind: "setting", value, status: value && fits(c, value) ? "planned" : "open" });
  }

  const outcome: Outcome = blockers.length ? "fails" : findings.some((f) => f.status === "open") ? "unsafe"
    : findings.some((f) => f.status === "rebuild") ? "rebuild" : "ready";
  return { outcome, blockers, findings, after };
}

/** A number variable takes digits with a point, no thousands separator. */
export const fits = (c: Component, value: string) => !c.isNumber || /^-?\d+(\.\d+)?$/.test(value.trim());

/** Parts of the release this rehearsal says nothing about. */
export function notCompared({ release, installed, snapshot, others }: Input): string[] {
  const forms = [...release.components.values()].filter((c) => c.kind === "form").flatMap((c) =>
    others.filter((o) => o.components.has(c.key)).map((o) => `Form "${c.name}", also changed by ${o.label} ${o.version}`));
  return [...(installed && !snapshot ? ["changes made in production, because no snapshot is open"] : []), ...release.unread.map((u) => `${u.name} (${u.count})`), ...forms];
}

/** The choice that loses nothing on either side: production's own changes go into the next build, empty layers go, data is copied before it is deleted. */
export function suggest(input: Input): Pick<Input, "action" | "overwrite" | "decisions"> {
  const start = rehearse({ ...input, action: "upgrade", overwrite: false, decisions: {} });
  const decisions: Record<string, Decision> = {};
  for (const f of start.findings) if (f.options.length && f.status === "open") decisions[f.key] = f.kind === "above" ? "accept" : f.ifReleaseWins.length ? "carry" : "release";
  if (input.decisions) for (const [k, d] of Object.entries(input.decisions)) if (d === "nolayer") decisions[k] = d;
  const deletes = start.findings.some((f) => f.kind === "delete" && f.status === "open");
  return { action: deletes ? "stage" : "upgrade", overwrite: false, decisions };
}

/** After a rebuilt package is opened: what was carried and is now in the release needs only its layer removed. */
export function settleCarried(input: Input): Record<string, Decision> {
  const fresh = rehearse({ ...input, decisions: {} });
  const next: Record<string, Decision> = {};
  for (const [key, d] of Object.entries(input.decisions)) {
    const f = fresh.findings.find((x) => x.key === key && x.options.length);
    if (f) next[key] = d === "carry" && !f.ifReleaseWins.length ? "release" : d;
  }
  return next;
}
