import { createHmac, timingSafeEqual } from "node:crypto";
import { ready, tx } from "./db";
import type { Receiver } from "./delivery";
import type { Data } from "./rules";

/** The client's side of the wire: what an engineer at the client would write to take these messages. */
export type Message = { message_id: string; number: number; app_user: string; data: Data };
export type Line = "ok" | "lost" | "late" | "down";

export const sign = (secret: string, stamp: string, body: string) => createHmac("sha256", secret).update(`${stamp}.${body}`).digest("hex");

export function signatureHolds(secret: string, stamp: string, body: string, given: string, now = Date.now()): boolean {
  if (!/^\d+$/.test(stamp) || Math.abs(now - Number(stamp)) > 5 * 60_000 || !/^[0-9a-f]{64}$/.test(given)) return false;
  return timingSafeEqual(Buffer.from(given, "hex"), Buffer.from(sign(secret, stamp, body), "hex"));
}

export async function store(ws: string, app: string, m: Message, receiver: Receiver): Promise<string> {
  return tx(async (c) => {
    await c.query("select pg_advisory_xact_lock(hashtextextended($1, 0))", [`${ws}/${app}/${m.app_user}`]);
    const { rows } = await c.query("select number, seen from client_held where ws = $1 and app = $2 and app_user = $3", [ws, app, m.app_user]);
    const held = rows[0] as { number: number; seen: string[] } | undefined;
    let result = "stored";
    if (held?.seen.includes(m.message_id)) result = "repeat";
    else if (held && receiver === "number" && m.number < held.number) result = "older";
    if (result === "stored") {
      await c.query(
        `insert into client_held (ws, app, app_user, number, message_id, seen, data) values ($1, $2, $3, $4, $5, array[$5::uuid], $6)
         on conflict (ws, app, app_user) do update set number = excluded.number, message_id = excluded.message_id, seen = client_held.seen || excluded.seen, data = excluded.data`,
        [ws, app, m.app_user, m.number, m.message_id, JSON.stringify(m.data)],
      );
    }
    await c.query("insert into client_log (ws, app, app_user, number, result) values ($1, $2, $3, $4, $5)", [ws, app, m.app_user, m.number, result]);
    return result;
  });
}

const gone = (signal: AbortSignal) =>
  new Promise<void>((done) => {
    const t = setTimeout(done, 5000);
    if (signal.aborted) done();
    signal.addEventListener("abort", () => (clearTimeout(t), done()), { once: true });
  });

async function clientOf(ws: string, app: string) {
  if (!/^[0-9a-f-]{36}$/.test(ws)) return undefined;
  const { rows } = await (await ready()).query("select w.secret, a.receiver from workspace w join client_app a on a.ws = w.id where w.id = $1 and a.app = $2", [ws, app]);
  return rows[0] as { secret: string; receiver: Receiver } | undefined;
}

async function signedBody(req: Request, secret: string): Promise<string | null> {
  const body = await req.text();
  if (body.length > 20_000) return null;
  return signatureHolds(secret, req.headers.get("x-timestamp") ?? "", body, req.headers.get("x-signature") ?? "") ? body : null;
}

export async function takeMessage(req: Request, ws: string, app: string): Promise<Response> {
  const client = await clientOf(ws, app);
  const body = client && (await signedBody(req, client.secret));
  if (!client || !body) return Response.json({ error: "Signature refused." }, { status: 401 });
  const m = JSON.parse(body) as Message;
  // The rehearsal header is how the desk asks this stand-in client to misbehave.
  const line = req.headers.get("x-rehearse") as Line | null;
  if (line === "down") return Response.json({ error: "Closed for maintenance." }, { status: 503 });
  if (line === "late") {
    await (await ready()).query("insert into client_waiting (ws, app, app_user, body) values ($1, $2, $3, $4)", [ws, app, m.app_user, body]);
    await gone(req.signal);
    return Response.json({ result: "queued" }, { status: 202 });
  }
  const result = await store(ws, app, m, client.receiver);
  if (line === "lost") await gone(req.signal);
  return Response.json({ result });
}

export async function tellHeld(req: Request, ws: string, app: string): Promise<Response> {
  const client = await clientOf(ws, app);
  const body = client && (await signedBody(req, client.secret));
  if (!client || !body) return Response.json({ error: "Signature refused." }, { status: 401 });
  const { app_user } = JSON.parse(body) as { app_user: string };
  const { rows } = await (await ready()).query("select number, message_id, data from client_held where ws = $1 and app = $2 and app_user = $3", [ws, app, app_user]);
  return Response.json(rows[0] ?? { number: 0, message_id: null, data: {} });
}

/** The requests that hung somewhere on the way now reach the client's code. */
export async function letLateOnesIn(ws: string, app: string, appUser: string): Promise<string[]> {
  const client = await clientOf(ws, app);
  if (!client) return [];
  const { rows } = await (await ready()).query("delete from client_waiting where ws = $1 and app = $2 and app_user = $3 returning seq, body", [ws, app, appUser]);
  const out: string[] = [];
  for (const r of (rows as { seq: string; body: Message }[]).sort((a, b) => Number(a.seq) - Number(b.seq))) out.push(await store(ws, app, r.body, client.receiver));
  return out;
}
