import { type GraphQLSchema, assertValidSchema, buildSchema, isEnumType, isInputObjectType, isInterfaceType, isObjectType, isUnionType } from "graphql";
import { type Built, buildBridge } from "./bridge";
import { type Break, type Operation, judge, readOperations, readable } from "./judge";
import { type App, type Feature, type Screen, fridaysUntilBelow, readApps, readFeatures, readScreens } from "./tables";

export type Action = "ship" | "bridge" | "hold";
export type Input = {
  current: string; proposed: string; operations: string; apps: string; screens: string; features: string;
  hours: number; audience: number; limit: number; forced: string[]; choices: Record<string, Action>;
};
export type Failure = {
  app: string; operation: string; screen: string; certain: boolean; people: number; cost: number; breaks: Break[];
};
export type Outcome = { failing: Failure[]; people: number; mayPeople: number; cost: number; heldPerWeek: number };
export type FeatureResult = Feature & {
  action: Action; yours: boolean; breaks: string[]; apps: string[]; people: number; reason: string;
};
export type Retire = { at: string; feature: string; users: string[]; fridays: number | null };
export type NewApp = { app: string; operation: string; at: string; ask: string | null };

const LOOSE = "Not in the feature list";

export function schema(text: string, what: string): GraphQLSchema {
  if (text.length > 400_000) throw new Error(`${what}: more than 400,000 characters`);
  try {
    const s = buildSchema(text);
    assertValidSchema(s);
    return s;
  } catch (e) {
    throw new Error(`${what}, ${readable(e)}`);
  }
}

/** Is this type or member, as a features table names it, in the schema? */
function has(s: GraphQLSchema, at: string): boolean {
  const [type = "", name] = at.replace(/\(.*$/, "").split("."), t = s.getType(type);
  if (!t || !name) return !!t;
  if (isEnumType(t)) return !!t.getValue(name);
  if (isUnionType(t)) return t.getTypes().some((x) => x.name === name);
  return (isObjectType(t) || isInterfaceType(t) || isInputObjectType(t)) && name in t.getFields();
}

const sends = (op: Operation, a: App) => op.apps.some((x) => x.app === "*" || (x.app === a.app && (x.version === "*" || x.version === a.version)));
const released = (a: App) => (a.fridays.at(-1) ?? 0) > 0;
const sum = (rows: Failure[], f: (x: Failure) => number) => rows.reduce((n, x) => n + f(x), 0);

type Read = { old: GraphQLSchema; ops: Operation[]; apps: App[]; screens: Map<string, Screen>; audience: number };

/** Which installed apps fail this Friday if the server runs `next`. */
function friday(r: Read, next: GraphQLSchema, forced: Set<string>): Omit<Outcome, "heldPerWeek"> {
  const failing: Failure[] = [];
  for (const op of r.ops) {
    const { breaks } = judge(r.old, next, op);
    if (!breaks.length) continue;
    const s = r.screens.get(op.name), certain = breaks.some((b) => b.kind !== "may");
    for (const a of r.apps) {
      if (!released(a) || forced.has(a.id) || !sends(op, a)) continue;
      const people = Math.round(a.fridays.at(-1)! * r.audience * (s?.share ?? 1));
      failing.push({ app: a.id, operation: op.name, screen: s?.screen ?? op.name, certain, people, cost: certain ? people * (s?.cost ?? 0) : 0, breaks });
    }
  }
  failing.sort((a, b) => Number(b.certain) - Number(a.certain) || b.cost - a.cost || b.people - a.people);
  return { failing, people: sum(failing, (f) => (f.certain ? f.people : 0)), mayPeople: sum(failing, (f) => (f.certain ? 0 : f.people)), cost: sum(failing, (f) => f.cost) };
}

function ownerOf(at: string, features: Feature[]): string {
  const field = at.replace(/\(.*$/, ""), type = at.split(".")[0]!;
  for (const key of [at, field, type]) {
    const hit = features.find((f) => f.changes.includes(key));
    if (hit) return hit.name;
  }
  return LOOSE;
}

/** The choice of bridges that fits the hours and keeps the most worth. Tries every combination. */
function spend(open: Feature[], hours: number): Set<string> {
  let best = { worth: 0, hours: 0, names: [] as string[] };
  for (let mask = 0; mask < 2 ** open.length; mask++) {
    const pick = open.filter((_, i) => mask & (1 << i));
    const h = pick.reduce((n, f) => n + f.hours, 0), worth = pick.reduce((n, f) => n + f.worth, 0);
    if (h <= hours && (worth > best.worth || (worth === best.worth && h < best.hours))) best = { worth, hours: h, names: pick.map((f) => f.name) };
  }
  return new Set(best.names);
}

function read(i: Input) {
  const old = schema(i.current, "Schema today"), next = schema(i.proposed, "Proposed schema");
  const r: Read = { old, ops: readOperations(i.operations), apps: readApps(i.apps), screens: new Map(readScreens(i.screens).map((s) => [s.operation, s])), audience: i.audience };
  const forced = new Set(r.apps.filter((a) => a.canForce && i.forced.includes(a.id)).map((a) => a.id));
  return { r, next, forced };
}

export function decide(i: Input) {
  const { r, next, forced } = read(i);
  const listed = readFeatures(i.features), warnings: string[] = [];
  const live = r.apps.filter((a) => released(a) && !forced.has(a.id));
  const found = r.ops.map((op) => ({ op, ...judge(r.old, next, op) }));
  for (const f of found) {
    const users = r.apps.filter((a) => sends(f.op, a));
    if (!users.length) warnings.push(`${f.op.name}: no app of the list sends it. It is not judged.`);
    if (f.invalidToday && users.some(released)) warnings.push(`${f.op.name} does not work on the schema of today (${f.invalidToday}). It is not judged.`);
    if (users.some(released) && !r.screens.has(f.op.name)) warnings.push(`${f.op.name} is not in the screens table. It counts for each session and without a cost.`);
  }
  // Installed versions the page can say nothing about, or not everything. No green card while there are any.
  const blind = live.filter((a) => { const mine = found.filter((f) => sends(f.op, a)); return !mine.length || mine.some((f) => f.invalidToday); }).map((a) => a.id);
  for (const a of live) if (!r.ops.some((op) => sends(op, a))) warnings.push(`${a.id} is in use, but no operation names it. It is not judged.`);
  for (const f of listed) for (const at of f.changes) if (!has(r.old, at) && !has(next, at)) warnings.push(`${f.name}: ${at} is in neither schema. Is it spelled right?`);
  const all = friday(r, next, forced);
  const everywhere = new Set(found.filter((f) => r.apps.some((a) => released(a) && sends(f.op, a))).flatMap((f) => f.breaks.map((b) => b.at)));
  const features = [...listed];
  if ([...everywhere].some((at) => ownerOf(at, listed) === LOOSE)) {
    features.push({ name: LOOSE, worth: 0, hours: 4, changes: [] });
    warnings.push("Some breaking changes belong to no feature in your table. The page assumes 4 hours for a bridge and no worth.");
  }
  const coords = (name: string) => [...everywhere].filter((at) => ownerOf(at, listed) === name);

  const rows: FeatureResult[] = features.map((f) => {
    const mine = new Set(coords(f.name)), hit = all.failing.filter((x) => x.breaks.some((b) => mine.has(b.at)));
    const apps = [...new Set(hit.map((x) => x.app))];
    const people = apps.reduce((n, a) => n + Math.max(...hit.filter((x) => x.app === a).map((x) => x.people)), 0);
    const yours = i.choices[f.name];
    return { ...f, breaks: [...mine].filter((at) => hit.some((x) => x.breaks.some((b) => b.at === at))), apps, people, yours: !!yours, action: yours ?? (hit.length ? "hold" : "ship"), reason: "" };
  });
  const own = rows.filter((f) => f.yours && f.action === "bridge").reduce((n, f) => n + f.hours, 0);
  const open = rows.filter((f) => !f.yours && f.action === "hold"), chosen = spend(open, i.hours - own);
  for (const f of open) if (chosen.has(f.name)) f.action = "bridge";
  const hoursUsed = rows.filter((f) => f.action === "bridge").reduce((n, f) => n + f.hours, 0);
  for (const f of rows) {
    if (f.yours) f.reason = f.action === "ship" && f.breaks.length ? "Your choice. Installed apps break." : "Your choice.";
    else if (f.action === "ship") f.reason = coords(f.name).length ? "Only apps that must update first are touched." : "No installed app notices.";
    else if (f.action === "bridge") f.reason = "Old and new form side by side until the old apps are gone.";
    else if (!f.worth) f.reason = "Brings nothing this week. Wait until the old apps are gone.";
    else if (f.hours > i.hours) f.reason = `A bridge takes ${f.hours} h. You have ${i.hours} h.`;
    else f.reason = `A bridge takes ${f.hours} h. The ${i.hours} h are worth more elsewhere.`;
  }
  const pick = (a: Action) => rows.filter((f) => f.action === a);
  // A held feature goes back completely: what breaks and what it only adds.
  const hold = pick("hold").flatMap((f) => [...new Set([...coords(f.name), ...f.changes.filter((c) => !coords(f.name).some((x) => x.startsWith(`${c}(`)))])]);
  let built: Built = buildBridge(i.current, i.proposed, pick("bridge").flatMap((f) => coords(f.name)), hold), mixedSchema: GraphQLSchema;
  try {
    mixedSchema = schema(built.sdl, "Bridge");
  } catch (e) {
    throw new Error(`These choices do not make a valid schema together. ${readable(e)}`);
  }
  const held = (names: FeatureResult[]) => names.reduce((n, f) => n + f.worth, 0);
  const mixed: Outcome = { ...friday(r, mixedSchema, forced), heldPerWeek: held(pick("hold")) };
  const retire: Retire[] = [...pick("bridge"), ...pick("hold")].flatMap((f) => coords(f.name).map((at) => {
    const series: number[][] = [], users: string[] = [];
    for (const a of live) {
      const share = found.filter((x) => sends(x.op, a) && x.breaks.some((b) => b.at === at)).map((x) => r.screens.get(x.op.name)?.share ?? 1);
      if (share.length) { users.push(a.id); series.push(a.fridays.map((n) => n * Math.max(...share))); }
    }
    return { at, feature: f.name, users, fridays: users.length ? fridaysUntilBelow(series, i.limit) : 0 };
  }));
  return {
    all: { ...all, heldPerWeek: 0 } as Outcome,
    none: { failing: [], people: 0, mayPeople: 0, cost: 0, heldPerWeek: held(rows) } as Outcome,
    mixed, features: rows, hoursUsed, over: hoursUsed > i.hours, bridge: built.sdl, renamed: built.renamed, notes: built.notes,
    slipped: [...new Set(found.filter((f) => f.passesValidation).flatMap((f) => f.breaks.map((b) => b.at)))].filter((at) => everywhere.has(at)),
    breaks: found, apps: r.apps, live, forced: [...forced], retire, warnings, blind,
    mustUpdate: r.apps.filter((a) => forced.has(a.id)).reduce((n, a) => n + Math.round(a.fridays.at(-1)! * i.audience), 0),
    newApps: unreleased(r, next, mixedSchema, built.renamed),
  };
}
export type Decision = ReturnType<typeof decide>;

/** Apps that are built but not in the stores were written for the proposed schema. Does the one that ships serve them? */
function unreleased(r: Read, next: GraphQLSchema, ships: GraphQLSchema, renamed: Record<string, string>): NewApp[] {
  return r.apps.filter((a) => !released(a)).flatMap((a) => r.ops.filter((op) => sends(op, a)).flatMap((op): NewApp[] => {
    const j = judge(next, ships, op);
    if (j.invalidToday) return [{ app: a.id, operation: op.name, at: j.invalidToday, ask: null }];
    return j.breaks.map((b) => ({ app: a.id, operation: op.name, at: b.at, ask: renamed[b.at] ?? null }));
  }));
}

/** What the task asked for and the returned schema does not have, or has in another form. */
function missing(asked: GraphQLSchema, theirs: GraphQLSchema): string[] {
  const parts = (s: GraphQLSchema) => new Map(Object.values(s.getTypeMap()).filter((t) => !t.name.startsWith("__")).flatMap((t): [string, string][] => {
    if (isEnumType(t)) return t.getValues().map((v) => [`${t.name}.${v.name}`, ""]);
    if (isInputObjectType(t)) return Object.values(t.getFields()).map((f) => [`${t.name}.${f.name}`, String(f.type)]);
    if (isObjectType(t) || isInterfaceType(t)) return Object.values(t.getFields()).flatMap((f): [string, string][] => [[`${t.name}.${f.name}`, String(f.type)], ...f.args.map((a): [string, string] => [`${t.name}.${f.name}(${a.name})`, String(a.type)])]);
    return [];
  }));
  const have = parts(theirs);
  return [...parts(asked)].filter(([at, type]) => have.get(at) !== type).map(([at, type]) => (have.has(at) ? `${at} is ${have.get(at)}, asked for ${type}` : `${at} is not there`));
}

/** Judges a schema that somebody, or a coding agent, hands back. */
export function check(i: Input, text: string) {
  const { r, forced } = read(i);
  const theirs = schema(text, "Returned schema");
  const d = decide(i);
  return { ...friday(r, theirs, forced), missing: missing(schema(d.bridge, "Bridge"), theirs), blind: d.blind };
}

/** An example of work that looks finished: one old field gone, one no longer guaranteed. Null when the sample is not in use. */
export function faulty(bridge: string): string | null {
  const gone = /^ *venueName: String!.*\n/m.test(bridge) ? /^ *venueName: String!.*\n/m : /^ *remaining: Int!.*\n/m;
  const loose = /(type Stream \{[^}]*?playbackUrl: String)!/;
  return gone.test(bridge) && loose.test(bridge) ? bridge.replace(gone, "").replace(loose, "$1") : null;
}

export function brief(i: Input, d: Decision): string {
  const L = ["# Task: make the API release safe for installed apps", "", "Change the GraphQL server so that it serves the schema below. Do not change any app.", "", "## Rules"];
  const list = (a: Action) => d.features.filter((f) => f.action === a);
  for (const f of list("bridge")) {
    L.push("", `### ${f.name}: serve both forms`);
    for (const [at, note] of Object.entries(d.notes)) if (ownerOf(at, readFeatures(i.features)) === f.name || (f.name === LOOSE && ownerOf(at, readFeatures(i.features)) === LOOSE)) L.push(`- \`${at}\`: ${note}${d.renamed[at] && !note.includes(d.renamed[at]!) ? ` (\`${d.renamed[at]}\`)` : ""}.`);
  }
  if (list("hold").length) L.push("", "### Not in this release", ...list("hold").map((f) => `- ${f.name}: leave as it is today.`));
  L.push("", "## Done when", "- Each of these operations, sent unchanged by an installed app, gets an answer of the same shape as today:");
  for (const { op } of d.breaks) {
    const who = d.live.filter((a) => op.apps.some((x) => x.app === "*" || (x.app === a.app && (x.version === "*" || x.version === a.version))));
    if (who.length) L.push(`  - \`${op.name}\` from ${who.map((a) => a.id).join(", ")}`);
  }
  L.push("- No field marked as deprecated is removed.", "- Hand back the full schema. It is judged again before a person approves it.", "", "## Schema to serve", "", "```graphql", d.bridge.trim(), "```", "");
  return L.join("\n");
}
