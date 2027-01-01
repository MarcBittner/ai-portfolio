import { allowed, trusts, type Principal } from "./iam";
import { admits, FIXED, openToAll } from "./net";
import type { FileName, Ticket, World } from "./parse";

/** One move of an outsider: who holds everything in `from` also gets `to`, while every list in `needs` has something left. */
export interface Step {
  from: string[];
  to: string;
  needs: string[][];
  text: string;
  file: FileName;
  proof: string;
  assumed: string[];
}
export interface Route { door: string; store: string }
export interface Outcome { stores: string[]; routes: Route[] }
export interface Model {
  world: World;
  steps: Step[];
  /** Steps that lead on to customer data. */
  useful: Step[];
  doors: { fact: string; name: string }[];
  tickets: Ticket[];
  covers: Map<string, Set<string>>;
  relevant: Set<string>;
}

const hostFact = (id: string) => `host ${id}`;
const nameFact = (p: Principal) => `who ${p.key}`;
const secretFact = (arn: string) => `secret ${arn}`;
const storeFact = (name: string) => `store ${name}`;
// A way in that the whole internet has is not also a way from each machine: that would count one hole many times.
const beyond = (direct: string[]) => (item: string) => !direct.includes(item);
const any = (item: string) => item !== FIXED;

function moves(w: World, held: Set<string>): Step[] {
  const out: Step[] = [];
  const hostBy = new Map(w.hosts.map((h) => [h.id, h]));
  const mine = w.hosts.filter((h) => held.has(hostFact(h.id)));
  const add = (s: Omit<Step, "assumed"> & { assumed?: string[] }) => out.push({ assumed: [], ...s });
  const say = (items: string[]) => items.filter(any).map((x) => x.replace(/^port:/, "")).join(", ");

  for (const f of w.findings) {
    if (!f.control || f.port === null) continue;
    const h = hostBy.get(f.host)!;
    const gain = `${f.title}. The outsider now controls ${h.name}.`;
    const direct = openToAll(w, h.groups, f.port, h.publicV4, h.v6);
    if (direct.length) add({
      from: [], to: hostFact(h.id), needs: [[`finding:${f.id}`], direct], file: "scan.csv",
      text: `From the internet straight to ${h.name}, port ${f.port}. ${gain}`, proof: `${f.id}, rule ${say(direct)}`,
    });
    for (const b of w.balancers.filter((x) => x.internet)) {
      const front = b.groups.length ? openToAll(w, b.groups, null, true, b.v6) : [FIXED];
      const back = admits(w, h.groups, f.port, { groups: b.groups });
      if (front.length && back.length) add({
        from: [], to: hostFact(h.id), needs: [[`finding:${f.id}`], front, back], file: "scan.csv",
        text: `From the internet through the load balancer ${b.name} to ${h.name}, port ${f.port}. ${gain}`, proof: `${f.id}, rule ${say(front) || h.groups.join(", ")}`,
      });
    }
    for (const a of mine) {
      if (a.id === h.id) continue;
      const way = admits(w, h.groups, f.port, a);
      if (way.some(beyond(direct))) add({
        from: [hostFact(a.id)], to: hostFact(h.id), needs: [[`finding:${f.id}`], way], file: "scan.csv",
        text: `From ${a.name} to ${h.name}, port ${f.port}. ${gain}`, proof: `${f.id}, rules of ${h.groups.join(", ")}`,
      });
    }
  }
  for (const u of w.users) if (u.noMfa) add({
    from: [], to: nameFact(u), needs: [[`mfa:${u.name}`]], file: "credential-report.csv",
    text: `${u.name} signs in with a password and no MFA. One phished password is enough.`, proof: `row ${u.name}: mfa_active is not true`,
  });
  for (const h of mine) for (const r of w.roles) if (h.profile && r.profiles.includes(h.profile)) add({
    from: [hostFact(h.id)], to: nameFact(r), needs: [], file: "instances.json",
    text: `${h.name} hands out the keys of its role ${r.name}.`, proof: `IamInstanceProfile of ${h.id}`,
  });

  const secrets = [...new Set(w.databases.flatMap((d) => (d.secret ? [d.secret] : [])))];
  for (const p of [...w.users, ...w.roles].filter((x) => held.has(nameFact(x)))) {
    const own = [nameFact(p)];
    const kind = p.kind === "role" ? "Role" : "User";
    const grow = [`iam:Put${kind}Policy`, `iam:Attach${kind}Policy`].map((a) => allowed(p, a, p.arn)).filter((g) => g !== null);
    // An identity that may rewrite its own rights has all rights, unless a boundary holds it back.
    const all = !p.boundary && grow.length
      ? { needs: [[...new Set(grow.flatMap((g) => g.needs[0]))]], assumed: [...grow[0].assumed, "it first gives itself the missing right"] } : null;
    const may = (action: string, resource: string) => {
      const plain = allowed(p, action, resource);
      return plain && all ? { needs: [[...new Set([...plain.needs[0], ...all.needs[0]])]], assumed: plain.assumed } : plain ?? all;
    };
    const proof = (g: { needs: string[][] }) => `policy ${g.needs.flat().filter(any).join(", ") || "of the trusting role"}`;
    for (const r of w.roles) {
      if (r.arn === p.arn) continue;
      const t = trusts(r.trust, p, w.account);
      if (!t) continue;
      const g = may("sts:AssumeRole", r.arn);
      if (!t.direct && !g) continue;
      add({
        from: own, to: nameFact(r), needs: t.direct ? [] : g!.needs, file: "iam.json", assumed: [...t.assumed, ...(t.direct ? [] : g!.assumed)],
        text: `${kind} ${p.name} may take on the role ${r.name}.`, proof: t.direct ? `trust policy of role/${r.name}` : proof(g!),
      });
    }
    for (const h of w.hosts) {
      const g = may("ssm:SendCommand", `arn:${w.partition}:ec2:${h.region}:${w.account}:instance/${h.id}`);
      if (g) add({ from: own, to: hostFact(h.id), needs: g.needs, assumed: g.assumed, file: "iam.json", text: `${kind} ${p.name} may run commands on ${h.name}.`, proof: proof(g) });
    }
    for (const s of secrets) {
      const g = may("secretsmanager:GetSecretValue", s);
      if (g) add({ from: own, to: secretFact(s), needs: g.needs, assumed: g.assumed, file: "iam.json", text: `${kind} ${p.name} may read the database login ${s.split(":secret:")[1] ?? s}.`, proof: proof(g) });
    }
    for (const s of w.stores.filter((x) => /^arn:[\w-]+:s3:::/.test(x.arn))) {
      const g = may("s3:GetObject", `${s.arn}/*`);
      if (g) add({ from: own, to: storeFact(s.name), needs: g.needs, assumed: g.assumed, file: "iam.json", text: `${kind} ${p.name} may read files in ${s.name}.`, proof: proof(g) });
    }
  }
  for (const s of w.stores) {
    const d = w.databases.find((x) => x.arn === s.arn);
    if (!d || (d.secret && !held.has(secretFact(d.secret)))) continue;
    const login = d.secret ? [secretFact(d.secret)] : [];
    const assumed = d.secret ? [] : ["the files do not say where its login is kept, so reaching the database counts as reading it"];
    const world = d.open ? openToAll(w, d.groups, d.port, true, false) : [];
    if (world.length) add({ from: login, to: storeFact(s.name), needs: [world], assumed, file: "security-groups.json", text: `${s.name} answers anyone on the internet on port ${d.port}${d.secret ? ", and the login is known" : ""}.`, proof: `rule ${say(world)}` });
    for (const h of mine) {
      const way = admits(w, d.groups, d.port, h);
      if (way.some(beyond(world))) add({ from: [hostFact(h.id), ...login], to: storeFact(s.name), needs: [way], assumed, file: "security-groups.json", text: `${h.name} reaches ${s.name} on port ${d.port}${d.secret ? ", and the login is known" : ""}.`, proof: `rules of ${d.groups.join(", ")}` });
    }
  }
  return out;
}

export function ticketItems(t: Ticket): string[] {
  const prefix = { patch: "finding:", "close-port": "port:", "detach-policy": "", "require-mfa": "mfa:" }[t.kind];
  return t.targets.map((x) => prefix + x);
}

export function buildModel(world: World): Model {
  const held = new Set<string>();
  let steps = moves(world, held);
  for (let size = -1; size !== held.size;) {
    size = held.size;
    for (const s of steps) held.add(s.to);
    steps = moves(world, held);
  }
  const wanted = new Set(world.stores.map((s) => storeFact(s.name)));
  for (let size = -1; size !== wanted.size;) {
    size = wanted.size;
    for (const s of steps) if (wanted.has(s.to)) s.from.forEach((f) => wanted.add(f));
  }
  const useful = steps.filter((s) => wanted.has(s.to));
  const names = new Map([...world.hosts.map((h) => [hostFact(h.id), h.name] as const), ...world.users.map((u) => [nameFact(u), u.name] as const), ...world.stores.map((s) => [storeFact(s.name), s.name] as const)]);
  const doors = [...new Set(useful.filter((s) => !s.from.length).map((s) => s.to))].map((fact) => ({ fact, name: names.get(fact)! }));
  const tickets = world.tickets.filter((t) => t.status === "open");
  const covers = new Map<string, Set<string>>();
  for (const t of tickets) for (const i of ticketItems(t)) covers.set(i, (covers.get(i) ?? new Set()).add(t.id));
  const used = new Set(useful.flatMap((s) => s.needs.flat()));
  const relevant = new Set(tickets.filter((t) => ticketItems(t).some((i) => used.has(i))).map((t) => t.id));
  return { world, steps, useful, doors, tickets, covers, relevant };
}

const stands = (m: Model, s: Step, done: Set<string>) =>
  s.needs.every((group) => group.some((item) => ![...(m.covers.get(item) ?? [])].some((t) => done.has(t))));

/** What an outsider gets once the tickets in `done` are finished, and the step that first gave each thing. */
export function reach(m: Model, done: Set<string>, door?: string): Map<string, Step> {
  const alive = m.useful.filter((s) => stands(m, s, done) && (s.from.length > 0 || door === undefined || s.to === door));
  const got = new Map<string, Step>();
  for (let size = -1; size !== got.size;) {
    size = got.size;
    const round = alive.filter((s) => !got.has(s.to) && s.from.every((f) => got.has(f)));
    for (const s of round) if (!got.has(s.to)) got.set(s.to, s);
  }
  return got;
}

export function outcome(m: Model, done: Set<string>): Outcome {
  const has = (got: Map<string, Step>) => m.world.stores.filter((s) => got.has(storeFact(s.name))).map((s) => s.name);
  const stores = has(reach(m, done));
  const routes: Route[] = stores.length ? m.doors.flatMap((d) => has(reach(m, done, d.fact)).map((store) => ({ door: d.name, store }))) : [];
  // Two doors can be needed together, one for the login and one for the network.
  for (const store of stores) if (!routes.some((r) => r.store === store)) routes.push({ door: TOGETHER, store });
  return { stores, routes };
}
export const TOGETHER = "several doors together";

export function customersOf(m: Model, stores: string[]): number {
  const groups = Object.assign({}, ...m.world.stores.filter((s) => stores.includes(s.name)).map((s) => s.customers)) as Record<string, number>;
  return Object.values(groups).reduce((a, b) => a + b, 0);
}

/** The steps of one route in order, as it stands with `done` finished. */
export function chain(m: Model, route: Route, done: Set<string> = new Set()): Step[] {
  const got = reach(m, done, m.doors.find((d) => d.name === route.door)?.fact);
  const out: Step[] = [];
  const walk = (fact: string) => {
    const s = got.get(fact);
    if (!s || out.includes(s)) return;
    s.from.forEach(walk);
    out.push(s);
  };
  walk(storeFact(route.store));
  return out;
}

export const cutters = (m: Model, s: Step): string[] =>
  m.tickets.filter((t) => s.needs.some((group) => group.some((i) => m.covers.get(i)?.has(t.id)))).map((t) => t.id);
