import { randomBytes, randomUUID } from "node:crypto";
import type pg from "pg";
import { ready, tx } from "./db";
import { nextMessage, situation, type Attempt, type Check, type Receiver, type State } from "./delivery";
import { letLateOnesIn, sign, type Line, type Message } from "./receiver";
import { MAX_MESSAGE, MAX_WISHES, readRequest } from "./request";
import { CATEGORIES, FIELDS, ROADS, USES, judge, recommend, safePlan, snapshot, type Ask, type Category, type Data, type Patient } from "./rules";
import { APPS, SAMPLES, sampleAsks, samplePatients, type App } from "./sample";

/** Refused by a rule. status is what the caller answers with. */
export class Refused extends Error {
  constructor(message: string, readonly status = 409) {
    super(message);
  }
}

export type LogRow = { number: number; result: string; at: string };
export type PatientView = Patient & {
  wouldHold: Data;
  leaks: boolean;
  state: State;
  wrong: string[];
  attempts: (Attempt & { at: string; ms: number | null })[];
  checkedAt: string | null;
  client: { data: Data; number: number; log: LogRow[]; waiting: number };
};
export type Desk = {
  app: App;
  born: string;
  now: string;
  message: string;
  readBy: "model" | "rules" | "sample" | "restored";
  readNote: string;
  receiver: Receiver;
  nextRequest: Line;
  asks: Ask[];
  patients: PatientView[];
};
export type Carry = (url: string, init: RequestInit) => Promise<Response>;

export { isWorkspaceId } from "./id";
export const isApp = (x: unknown): x is App => typeof x === "string" && Object.hasOwn(APPS, x);

const KEEP = 200;
const SEND_LIMIT_MS = 1500;

async function seed(c: pg.PoolClient, ws: string) {
  for (const app of Object.keys(APPS) as App[]) {
    await c.query("insert into client_app (ws, app, message, read_by, asks, next_request) values ($1, $2, $3, 'sample', $4, 'late')", [ws, app, SAMPLES[app].message, JSON.stringify(sampleAsks(app))]);
    let pos = 0;
    for (const p of samplePatients(app, new Date())) await c.query("insert into patient (ws, app, id, pos, record) values ($1, $2, $3, $4, $5)", [ws, app, p.id, pos++, JSON.stringify(p)]);
  }
}

export async function open(ws: string) {
  const db = await ready();
  const seen = await db.query("update workspace set touched = now() where id = $1", [ws]);
  if (seen.rowCount) return;
  await tx(async (c) => {
    const made = await c.query("insert into workspace (id, secret) values ($1, $2) on conflict do nothing", [ws, randomBytes(32).toString("hex")]);
    if (made.rowCount) await seed(c, ws);
  });
  await db.query("delete from workspace where id <> $1 and (touched < now() - interval '6 hours' or id in (select id from workspace order by touched desc offset $2))", [ws, KEEP]);
}

export async function reset(ws: string) {
  await tx((c) => c.query("delete from workspace where id = $1", [ws]));
  await open(ws);
}

type Db = pg.Pool | pg.PoolClient;
async function attemptsOf(db: Db, ws: string, app: App, patient?: string) {
  const { rows } = await db.query("select seq::int, patient, number, message_id, data, outcome, started_at, ms from attempt where ws = $1 and app = $2 and ($3::text is null or patient = $3) order by seq", [ws, app, patient ?? null]);
  return rows.map((r) => ({ seq: r.seq as number, patient: r.patient as string, number: r.number as number, messageId: r.message_id as string, data: r.data as Data, outcome: r.outcome as Attempt["outcome"], at: (r.started_at as Date).toISOString(), ms: r.ms as number | null }));
}

export async function view(ws: string, app: App): Promise<Desk> {
  await open(ws);
  const db = await ready();
  const args = [ws, app];
  const [head, people, attempts, held, log, waiting] = await Promise.all([
    db.query("select a.*, w.born from client_app a join workspace w on w.id = a.ws where a.ws = $1 and a.app = $2", args),
    db.query("select record, checked, checked_at from patient where ws = $1 and app = $2 order by pos", args),
    attemptsOf(db, ws, app),
    db.query("select app_user, number, data from client_held where ws = $1 and app = $2", args),
    db.query("select app_user, number, result, at from client_log where ws = $1 and app = $2 order by seq", args),
    db.query("select app_user, count(*)::int as n from client_waiting where ws = $1 and app = $2 group by app_user", args),
  ]);
  const h = head.rows[0];
  if (!h) throw new Refused("The sample was just reset. Reload the page.");
  const now = new Date();
  const asks = h.asks as Ask[];
  return {
    app,
    born: (h.born as Date).toISOString(),
    now: now.toISOString(),
    message: h.message,
    readBy: h.read_by,
    readNote: h.read_note,
    receiver: h.receiver,
    nextRequest: h.next_request,
    asks,
    patients: people.rows.map((r) => {
      const p = r.record as Patient;
      const mine = attempts.filter((a) => a.patient === p.id);
      const desired = snapshot(asks, p, now);
      const theirs = held.rows.find((x) => x.app_user === p.id);
      return {
        ...p,
        wouldHold: desired,
        leaks: asks.some((a) => judge(a, p, now).verdict === "leak"),
        ...situation({ desired, attempts: mine, receiver: h.receiver, check: r.checked as Check | null }),
        attempts: mine.map(({ patient: _, ...a }) => a),
        checkedAt: r.checked_at ? (r.checked_at as Date).toISOString() : null,
        client: {
          data: (theirs?.data as Data) ?? {},
          number: (theirs?.number as number) ?? 0,
          log: log.rows.filter((x) => x.app_user === p.id).map((x) => ({ number: x.number, result: x.result, at: (x.at as Date).toISOString() })),
          waiting: (waiting.rows.find((x) => x.app_user === p.id)?.n as number) ?? 0,
        },
      };
    }),
  };
}

async function lockedPatient(c: pg.PoolClient, ws: string, app: App, id: unknown) {
  const { rows } = await c.query("select record, checked from patient where ws = $1 and app = $2 and id = $3 for update", [ws, app, String(id ?? "")]);
  if (!rows[0]) throw new Refused("This patient is not on the list.", 422);
  return rows[0] as { record: Patient; checked: Check | null };
}
async function changePatient(ws: string, app: App, id: unknown, change: (p: Patient) => void) {
  await tx(async (c) => {
    const { record } = await lockedPatient(c, ws, app, id);
    change(record);
    await c.query("update patient set record = $4 where ws = $1 and app = $2 and id = $3", [ws, app, record.id, JSON.stringify(record)]);
  });
}
async function changeAsks(ws: string, app: App, change: (asks: Ask[]) => Ask[]) {
  await tx(async (c) => {
    const { rows } = await c.query("select asks from client_app where ws = $1 and app = $2 for update", [ws, app]);
    if (!rows[0]) throw new Refused("The sample was just reset. Reload the page.");
    await c.query("update client_app set asks = $3 where ws = $1 and app = $2", [ws, app, JSON.stringify(change(rows[0].asks as Ask[]))]);
  });
}

/** Logs carry a random message id and counts. Never a patient, a field name or a value. */
const trace = (row: Record<string, string | number>) => console.log(JSON.stringify(row));

const address = (ws: string, app: App, what: string) => `http://127.0.0.1:${process.env.PORT ?? 3000}/api/client-app/${ws}/${app}/${what}`;
function signed(secret: string, body: string, line?: Line): RequestInit {
  const stamp = String(Date.now());
  return { method: "POST", body, headers: { "content-type": "application/json", "x-timestamp": stamp, "x-signature": sign(secret, stamp, body), ...(line && line !== "ok" ? { "x-rehearse": line } : {}) }, signal: AbortSignal.timeout(SEND_LIMIT_MS) };
}

export async function send(ws: string, app: App, patientId: unknown, carry: Carry = fetch): Promise<{ status: number; notice: string }> {
  // The permission is read and the attempt written down under one lock, before anything leaves. A withdrawal
  // that comes in meanwhile waits for the lock and then finds this attempt on the list of what may be out.
  const out = await tx(async (c) => {
    const { rows } = await c.query("select a.asks, a.receiver, a.next_request, w.secret from client_app a join workspace w on w.id = a.ws where a.ws = $1 and a.app = $2 for update of a", [ws, app]);
    const head = rows[0] as { asks: Ask[]; receiver: Receiver; next_request: Line; secret: string } | undefined;
    if (!head) throw new Refused("The sample was just reset. Reload the page.");
    const { record: p, checked } = await lockedPatient(c, ws, app, patientId);
    // A function that was killed in the middle leaves its attempt open. Its request may have arrived.
    await c.query("update attempt set outcome = 'unknown' where ws = $1 and app = $2 and patient = $3 and outcome = 'started' and started_at < now() - interval '10 seconds'", [ws, app, p.id]);
    const attempts = await attemptsOf(c, ws, app, p.id);
    if (attempts.some((a) => a.outcome === "started")) throw new Refused("A send for this patient is still running.");
    const now = new Date();
    const leak = head.asks.find((a) => judge(a, p, now).verdict === "leak");
    if (leak) throw new Refused(`Not sent. "${FIELDS[leak.field].label}" would go out unchecked. ${judge(leak, p, now).why} Press "Use the safe plan", or change how it travels.`);
    const desired = snapshot(head.asks, p, now);
    const { state } = situation({ desired, attempts, receiver: head.receiver, check: checked });
    if (state === "nothing") throw new Refused('Nothing may be sent for this patient now. The reasons are listed under "Why, wish by wish".');
    if (state === "in_step") throw new Refused("Nothing new to send. The client holds exactly what this patient allows.");
    if (state === "open_risk") throw new Refused("Another send cannot close this. Check what the client holds, or let the client compare message numbers.");
    const next = nextMessage(desired, attempts);
    const messageId = next.repeat ? next.messageId : randomUUID();
    const made = await c.query("insert into attempt (ws, app, patient, message_id, number, data) values ($1, $2, $3, $4, $5, $6) returning seq", [ws, app, p.id, messageId, next.number, JSON.stringify(desired)]);
    await c.query("update client_app set next_request = 'ok' where ws = $1 and app = $2", [ws, app]);
    const body: Message = { message_id: messageId, number: next.number, app_user: p.id, data: desired };
    return { seq: made.rows[0].seq as string, body, secret: head.secret, line: head.next_request, repeat: next.repeat, correction: state === "correction" };
  });

  const began = Date.now();
  let outcome: Attempt["outcome"] = "unknown";
  try {
    const res = await carry(address(ws, app, "inbox"), signed(out.secret, JSON.stringify(out.body), out.line));
    outcome = res.ok ? "delivered" : "refused";
  } catch (e) {
    const code = (e as { cause?: { code?: string } }).cause?.code;
    if (code === "ECONNREFUSED") outcome = "refused";
  }
  const ms = Date.now() - began;
  await (await ready()).query("update attempt set outcome = $2, ms = $3 where seq = $1", [out.seq, outcome, ms]);
  trace({ event: "delivery.attempt", message: out.body.message_id, number: out.body.number, values: Object.keys(out.body.data).length, outcome, ms });

  if (outcome === "delivered") return { status: 200, notice: out.correction ? "The client confirmed the correction." : `The client confirmed message ${out.body.number}${out.repeat ? ", sent again under the same number" : ""}.` };
  if (outcome === "refused") return { status: 409, notice: `The client's server refused message ${out.body.number} and stored nothing. Send again when it is back.` };
  return { status: 424, notice: `No answer to message ${out.body.number} after ${(SEND_LIMIT_MS / 1000).toFixed(1)} seconds. It may still have arrived, so its contents count as out.` };
}

export async function check(ws: string, app: App, patientId: unknown, carry: Carry = fetch): Promise<{ status: number; notice: string }> {
  const db = await ready();
  const { rows } = await db.query("select w.secret, p.id, (select coalesce(max(seq), 0)::int from attempt t where t.ws = p.ws and t.app = p.app and t.patient = p.id) as seq from patient p join workspace w on w.id = p.ws where p.ws = $1 and p.app = $2 and p.id = $3", [ws, app, String(patientId ?? "")]);
  if (!rows[0]) throw new Refused("This patient is not on the list.", 422);
  let held: { number: number; message_id: string | null; data: Data };
  try {
    const res = await carry(address(ws, app, "held"), signed(rows[0].secret, JSON.stringify({ app_user: rows[0].id })));
    if (!res.ok) throw new Error();
    held = await res.json();
  } catch {
    return { status: 424, notice: "The client's server did not answer the check. Nothing changed." };
  }
  await tx(async (c) => {
    await lockedPatient(c, ws, app, patientId);
    if (held.message_id) await c.query("update attempt set outcome = 'delivered' where ws = $1 and app = $2 and patient = $3 and message_id = $4 and outcome = 'unknown'", [ws, app, rows[0].id, held.message_id]);
    await c.query("update patient set checked = $4, checked_at = now() where ws = $1 and app = $2 and id = $3", [ws, app, rows[0].id, JSON.stringify({ seq: rows[0].seq, number: held.number, data: held.data } satisfies Check)]);
  });
  const n = Object.keys(held.data).length;
  return { status: 200, notice: n ? `The client says it holds ${n} ${n === 1 ? "value" : "values"}, from message ${held.number}.` : "The client says it holds nothing for this patient." };
}

const LINES: Line[] = ["ok", "lost", "late", "down"];
const oneOf = <T extends string>(x: unknown, set: readonly T[] | Record<T, unknown>, what: string): T => {
  const ok = typeof x === "string" && (Array.isArray(set) ? (set as readonly string[]).includes(x) : Object.hasOwn(set, x));
  if (!ok) throw new Refused(`Unknown ${what}.`, 422);
  return x as T;
};
/** Postgres stores neither a zero character nor half of a surrogate pair. */
const storable = (s: string) => Buffer.from(s.replaceAll("\0", "")).toString();
function cleanMessage(x: unknown): string {
  if (typeof x !== "string" || !x.trim()) throw new Refused("Paste the client's request first.", 422);
  if (x.length > MAX_MESSAGE) throw new Refused(`The text is too long. The limit is ${MAX_MESSAGE} characters.`, 422);
  return storable(x);
}
function cleanAsk(x: unknown): Ask {
  const a = (x ?? {}) as Partial<Ask>;
  return { field: oneOf(a.field, FIELDS, "field"), use: oneOf(a.use, USES, "purpose"), road: oneOf(a.road, ROADS, "way to travel"), quote: typeof a.quote === "string" ? storable(a.quote.slice(0, MAX_MESSAGE)) : "" };
}

export type Body = Record<string, unknown> & { do?: unknown };
export async function act(ws: string, app: App, b: Body, carry?: Carry): Promise<{ status: number; notice: string }> {
  await open(ws);
  const done = (notice: string) => ({ status: 200, notice });
  switch (b.do) {
    case "read": {
      const message = cleanMessage(b.message);
      const r = await readRequest(message, ws);
      if (!r.asks.length) throw new Refused(`No wish for visit data found in this text. ${r.note} Name what the client wants, for example "show the next appointment", or add a wish by hand.`, 422);
      await (await ready()).query("update client_app set message = $3, asks = $4, read_by = $5, read_note = $6 where ws = $1 and app = $2", [ws, app, message, JSON.stringify(r.asks.map((a) => ({ ...a, road: "post" }))), r.by, r.note]);
      return done(r.asks.length === 1 ? "1 wish found, as the client asked it." : `${r.asks.length} wishes found, as the client asked them.`);
    }
    case "restore": {
      if (!Array.isArray(b.asks) || b.asks.length > MAX_WISHES) throw new Refused("There is nothing to put back.", 422);
      const asks = b.asks.map(cleanAsk);
      await (await ready()).query("update client_app set message = $3, asks = $4, read_by = 'restored', read_note = '' where ws = $1 and app = $2", [ws, app, cleanMessage(b.message), JSON.stringify(asks)]);
      return done("Your request is back.");
    }
    case "safe":
      await changeAsks(ws, app, safePlan);
      return done("Each wish now travels the safest way that still does its job.");
    case "asked":
      await changeAsks(ws, app, (asks) => asks.map((a) => ({ ...a, road: "post" })));
      return done("Back to what the client asked for.");
    case "ask": {
      const pos = b.pos;
      await changeAsks(ws, app, (asks) => {
        const old = typeof pos === "number" ? asks[pos] : undefined;
        if (!old) throw new Refused("This wish is no longer on the list.", 422);
        const next = cleanAsk({ ...old, field: b.field ?? old.field, use: b.use ?? old.use, road: b.road ?? old.road });
        // A new field or purpose makes the old choice of road meaningless.
        if (b.road === undefined && old.road !== "post") next.road = recommend(next.field, next.use);
        return asks.map((a, i) => (i === pos ? next : a));
      });
      return done("");
    }
    case "add":
      await changeAsks(ws, app, (asks) => {
        if (asks.length >= MAX_WISHES) throw new Refused(`${MAX_WISHES} wishes is the limit.`);
        return [...asks, { field: "next_visit", use: "show", road: "card", quote: "" }];
      });
      return done("A wish was added at the end. Choose its field and purpose.");
    case "remove":
      await changeAsks(ws, app, (asks) => {
        if (typeof b.pos !== "number" || !asks[b.pos]) throw new Refused("This wish is no longer on the list.", 422);
        return asks.filter((_, i) => i !== b.pos);
      });
      return done("The wish was removed.");
    case "categories": {
      if (!Array.isArray(b.categories)) throw new Refused("Unknown permission.", 422);
      const chosen = b.categories.map((x) => oneOf(x, CATEGORIES, "permission"));
      await changePatient(ws, app, b.patient, (p) => {
        p.categories = (Object.keys(CATEGORIES) as Category[]).filter((k) => chosen.includes(k));
      });
      return done("");
    }
    case "withdraw":
      await changePatient(ws, app, b.patient, (p) => {
        if (!p.signedAt || p.withdrawnAt) throw new Refused("There is no permission to withdraw.");
        p.withdrawnAt = new Date().toISOString();
      });
      return done("The permission is withdrawn.");
    case "sign":
      await changePatient(ws, app, b.patient, (p) => {
        p.signedAt = new Date().toISOString();
        p.expiresAt = new Date(Date.now() + 365 * 86_400_000).toISOString();
        p.withdrawnAt = null;
        if (!p.categories.length) p.categories = ["visits", "plan"];
      });
      return done("The patient signed a permission for one year.");
    case "doctor":
      await changePatient(ws, app, b.patient, (p) => {
        p.doctorSigned = true;
      });
      return done("The doctor signed the visit.");
    case "line":
      await (await ready()).query("update client_app set next_request = $3 where ws = $1 and app = $2", [ws, app, oneOf(b.line, LINES, "setting")]);
      return done("");
    case "receiver":
      await (await ready()).query("update client_app set receiver = $3 where ws = $1 and app = $2", [ws, app, oneOf(b.receiver, ["number", "repeat"], "setting")]);
      return done("");
    case "send":
      return send(ws, app, b.patient, carry);
    case "check":
      return check(ws, app, b.patient, carry);
    case "arrive": {
      const got = await letLateOnesIn(ws, app, String(b.patient ?? ""));
      if (!got.length) throw new Refused('No late request is waiting. Set "The next request" to "hangs, and arrives late" before you send.');
      if (got.includes("stored")) return done("The late request arrived, and the client's server stored it.");
      return done(got.includes("older") ? "The late request arrived. The client's server refused it, because it holds a newer message." : "The late request arrived. The client's server had it already.");
    }
    case "reset":
      await reset(ws);
      return done("The sample data is back.");
    default:
      throw new Refused("Unknown action.", 422);
  }
}
