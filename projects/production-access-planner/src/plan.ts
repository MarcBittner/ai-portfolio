import type { Event, SystemId, World } from "./model.js";

export const REPLAY_FROM = 61;
export const LAST_DAY = 90;
export const WINDOWS = [14, 30, 60] as const;

export interface Options {
  window: number;
  budget: number;
  onRequest: string[];
}

export interface Change {
  id: string;
  title: string;
  why: string;
  days: number;
  points: number;
  perDay: number;
  chosen: boolean;
  removes: string[];
}

export interface Blocked extends Event {
  reasons: string[];
}

export function unusual(world: World, e: Event): string[] {
  const who = world.people.find((p) => p.id === e.person);
  const perm = world.permissions.find((p) => p.id === e.perm)!;
  const reasons: string[] = [];
  if (who?.left !== undefined && e.day > who.left) reasons.push("used after the person left");
  if (who?.shared && perm.impact >= 4) reasons.push("shared login, no person to ask");
  if ((e.rows ?? 0) > 1000 && !e.ticket) reasons.push("bulk export with no ticket");
  if ((e.hour < 6 || e.hour >= 22) && perm.impact >= 4 && !e.ticket) reasons.push("night-time, no ticket");
  return reasons;
}

const key = (person: string, perm: string) => `${person}:${perm}`;

// Learning uses only days before the replay period, so the replay can really fail.
function usedIn(world: World, window: number): Set<string> {
  const from = REPLAY_FROM - window;
  return new Set(
    world.events
      .filter((e) => e.day >= from && e.day < REPLAY_FROM && unusual(world, e).length === 0)
      .map((e) => key(e.person, e.perm)),
  );
}

function candidates(world: World, window: number): Omit<Change, "chosen" | "perDay" | "points">[] {
  const used = usedIn(world, window);
  const all = Object.entries(world.grants).flatMap(([person, perms]) => perms.map((perm) => key(person, perm)));
  const gone = new Set(world.people.filter((p) => p.left !== undefined && p.left < REPLAY_FROM).map((p) => p.id));
  const shared = new Set(world.people.filter((p) => p.shared).map((p) => p.id));
  const owner = (k: string) => k.split(":")[0];
  const unused = (system: SystemId) =>
    all.filter((k) => {
      const [person, perm] = k.split(":");
      return !gone.has(person) && !shared.has(person) && !used.has(k) && world.permissions.find((p) => p.id === perm)!.system === system;
    });
  const trim = (id: SystemId, title: string, days: number) => ({
    id: `trim-${id}`,
    title,
    days,
    why: `${unused(id).length} standing permissions here were not used in the last ${window} days of logs.`,
    removes: unused(id),
  });
  return [
    {
      id: "offboard",
      title: "Close the departed contractor's accounts",
      days: 0.5,
      why: "Access stayed on after the contract ended.",
      removes: all.filter((k) => gone.has(owner(k))),
    },
    {
      id: "shared",
      title: "Retire the shared database password",
      days: 2,
      why: "Its actions cannot be tied to a person.",
      removes: all.filter((k) => shared.has(owner(k))),
    },
    trim("admin", "Trim the support admin tool to what each person uses", 2),
    trim("payments", "Trim the payments dashboard", 1),
    trim("database", "Replace broad database roles with per-job roles", 4),
    trim("cloud", "Split the cloud admin role into narrower roles", 5),
  ];
}

export function plan(world: World, opts: Options) {
  const impact = (k: string) => world.permissions.find((p) => p.id === k.split(":")[1])!.impact;
  const ranked = candidates(world, opts.window)
    .map((c) => {
      const points = c.removes.reduce((n, k) => n + impact(k), 0);
      return { ...c, points, perDay: Math.round((points / c.days) * 10) / 10, chosen: false };
    })
    .sort((a, b) => b.perDay - a.perDay);

  let spent = 0;
  for (const c of ranked) {
    if (c.points > 0 && spent + c.days <= opts.budget) {
      c.chosen = true;
      spent += c.days;
    }
  }

  const removed = new Set(ranked.filter((c) => c.chosen).flatMap((c) => c.removes));
  const onRequest = new Set(opts.onRequest.filter((k) => removed.has(k)));
  const replay = world.events.filter((e) => e.day >= REPLAY_FROM && e.day <= LAST_DAY);
  const broken: Blocked[] = [];
  const stopped: Blocked[] = [];
  const getsThrough: Blocked[] = [];
  let approvals = 0;
  for (const e of replay) {
    const k = key(e.person, e.perm);
    const reasons = unusual(world, e);
    if (!removed.has(k)) {
      if (reasons.length) getsThrough.push({ ...e, reasons });
    } else if (onRequest.has(k)) {
      // An approver sees the reason list, so an unusual request is refused.
      if (reasons.length) stopped.push({ ...e, reasons });
      else approvals += 1;
    } else if (reasons.length) {
      stopped.push({ ...e, reasons });
    } else {
      broken.push({ ...e, reasons });
    }
  }

  const used = usedIn(world, opts.window);
  const matrix = world.people.map((person) => ({
    person,
    systems: world.systems.map((s) => {
      const held = (world.grants[person.id] ?? []).filter((p) => world.permissions.find((q) => q.id === p)!.system === s.id);
      return {
        system: s.id,
        held: held.length,
        used: held.filter((p) => used.has(key(person.id, p))).length,
        after: held.filter((p) => !removed.has(key(person.id, p))).length,
      };
    }),
  }));

  const all = Object.entries(world.grants).flatMap(([person, perms]) => perms.map((perm) => key(person, perm)));
  const total = all.reduce((n, k) => n + impact(k), 0);
  const cut = [...removed].reduce((n, k) => n + impact(k), 0);

  return {
    options: opts,
    changes: ranked,
    daysSpent: spent,
    summary: {
      events: world.events.length,
      grants: all.length,
      grantsUsed: all.filter((k) => used.has(k)).length,
      grantsAfter: all.length - removed.size,
      riskCutPercent: Math.round((cut / total) * 100),
      replayed: replay.length,
      approvals,
    },
    matrix,
    broken,
    stopped,
    getsThrough,
    sql: sqlFor(world, removed, onRequest),
  };
}

const SQL_PRIVILEGE: Record<string, string> = {
  "db.read": "SELECT ON customers, invoices, transactions",
  "db.bank": "SELECT ON bank_accounts",
  "db.write": "INSERT, UPDATE, DELETE ON ledger_entries",
  "db.export": "pg_read_all_data",
};

export function sqlFor(world: World, removed: Set<string>, onRequest: Set<string>): string {
  const lines: string[] = [];
  for (const person of world.people) {
    for (const perm of world.grants[person.id] ?? []) {
      const k = `${person.id}:${perm}`;
      const sql = SQL_PRIVILEGE[perm];
      if (!sql || !removed.has(k)) continue;
      const note = onRequest.has(k) ? "  -- granted again for 1 hour on an approved request" : "";
      lines.push(`REVOKE ${sql} FROM ${person.id};${note}`);
    }
  }
  return lines.join("\n");
}
