import Fastify, { type FastifyRequest } from "fastify";
import fstatic from "@fastify/static";
import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import type pg from "pg";
import { z } from "zod";
import { assist, Draft, gateway, type Chat, type Past } from "./assist.js";
import { redact } from "./redact.js";
import { ACTIONS, allowedActions, CLIENT_VISIBLE, move, severity, type Role, type Status } from "./rules.js";
import { seed } from "./seed.js";

type User = { id: number; label: string; role: Role; org_id: number | null };
class Refused extends Error {
  constructor(public statusCode: number, message: string) { super(message); }
}
const Id = z.coerce.number().int().positive().max(2_000_000_000);
const COLUMNS = "f.id, f.engagement_id, f.title, f.contract, f.function_name, f.impact, f.likelihood, f.severity, f.status, f.description, f.recommendation, f.fix_commit";

export function build(pool: pg.Pool, chat: Chat | null = process.env.LLM_GATEWAY_URL ? gateway : null) {
  const app = Fastify({ bodyLimit: 32 * 1024 });

  app.addHook("onSend", async (_req, reply) => {
    reply.header("content-security-policy", "default-src 'self'; frame-ancestors 'none'");
    reply.header("x-content-type-options", "nosniff");
  });
  app.setErrorHandler((err: Error & { statusCode?: number }, _req, reply) => {
    if (err instanceof z.ZodError) return reply.code(400).send({ error: `Invalid ${err.issues[0]?.path.join(".") || "request"}` });
    const code = err.statusCode ?? 500;
    if (code >= 500) console.error(err);
    return reply.code(code).send({ error: code >= 500 ? "Something went wrong" : err.message });
  });

  // Stands in for sign-in: the demo lets a visitor pick who they are. Every check below still runs server-side.
  async function who(req: FastifyRequest): Promise<User> {
    const id = Id.safeParse(req.headers["x-user-id"]);
    const user = id.success ? (await pool.query<User>("SELECT * FROM users WHERE id=$1", [id.data])).rows[0] : undefined;
    if (!user) throw new Refused(401, "Choose who you are signed in as");
    return user;
  }
  const staff = (u: User) => {
    if (u.role === "client") throw new Refused(403, "Researchers only");
  };

  async function finding(u: User, id: number) {
    const row = (await pool.query(
      `SELECT ${COLUMNS}, f.internal_notes, f.author_id, e.org_id FROM findings f JOIN engagements e ON e.id=f.engagement_id
       WHERE f.id=$1 AND ($2::int IS NULL OR (e.org_id=$2 AND f.status = ANY($3)))`,
      [id, u.org_id, CLIENT_VISIBLE])).rows[0];
    if (!row) throw new Refused(404, "No such finding");
    const history = (await pool.query(
      "SELECT ev.action, us.label AS actor, ev.at FROM events ev JOIN users us ON us.id=ev.actor_id WHERE ev.finding_id=$1 ORDER BY ev.id", [id])).rows;
    const { internal_notes, author_id, org_id, ...shared } = row;
    const actions = allowedActions(row.status as Status, u, author_id);
    return u.role === "client" ? { ...shared, history, actions } : { ...shared, internal_notes, history, actions };
  }

  app.get("/health", async () => {
    await pool.query("SELECT 1");
    return { ok: true };
  });
  app.get("/api/users", async () => (await pool.query("SELECT id, label, role FROM users ORDER BY id")).rows);
  app.post("/api/reset", async (req) => {
    await who(req);
    await seed(pool);
    return { ok: true };
  });

  app.get("/api/engagements", async (req) => {
    const u = await who(req);
    return (await pool.query(
      `SELECT e.id, e.name, e.scope, o.name AS client FROM engagements e JOIN orgs o ON o.id=e.org_id
       WHERE $1::int IS NULL OR e.org_id=$1 ORDER BY e.id`, [u.org_id])).rows;
  });

  app.get("/api/engagements/:id/findings", async (req) => {
    const u = await who(req);
    const id = Id.parse((req.params as { id: string }).id);
    const eng = await pool.query("SELECT 1 FROM engagements WHERE id=$1 AND ($2::int IS NULL OR org_id=$2)", [id, u.org_id]);
    if (!eng.rowCount) throw new Refused(404, "No such engagement");
    return (await pool.query(
      `SELECT ${COLUMNS} FROM findings f WHERE f.engagement_id=$1 AND ($2::boolean OR f.status = ANY($3))
       ORDER BY array_position(ARRAY['critical','high','medium','low'], f.severity), f.id`,
      [id, u.role !== "client", CLIENT_VISIBLE])).rows;
  });

  app.get("/api/findings/:id", async (req) => finding(await who(req), Id.parse((req.params as { id: string }).id)));

  app.post("/api/engagements/:id/assist", async (req) => {
    const u = await who(req);
    staff(u);
    const id = Id.parse((req.params as { id: string }).id);
    const { notes } = z.object({ notes: z.string().trim().min(20).max(4000) }).parse(req.body);
    const eng = (await pool.query("SELECT org_id FROM engagements WHERE id=$1", [id])).rows[0];
    if (!eng) throw new Refused(404, "No such engagement");
    const clean = redact(notes);
    const words = [...new Set(clean.text.toLowerCase().match(/[a-z]{4,}/g) ?? [])].slice(0, 60);
    const past = words.length
      ? (await pool.query<Past>(
          `SELECT f.id, f.title, f.recommendation, o.name AS client, o.id=$2 AS same_client
           FROM findings f JOIN engagements e ON e.id=f.engagement_id JOIN orgs o ON o.id=e.org_id,
                to_tsquery('english', $1) q
           WHERE f.search @@ q AND f.status <> 'draft' ORDER BY ts_rank(f.search, q) DESC LIMIT 3`,
          [words.join(" | "), eng.org_id])).rows
      : [];
    return assist(notes, clean, past, chat, String(req.headers["x-forwarded-for"] ?? req.ip).split(",")[0]);
  });

  app.post("/api/engagements/:id/findings", async (req, reply) => {
    const u = await who(req);
    if (u.role !== "researcher") throw new Refused(403, "Only a researcher can write findings");
    const id = Id.parse((req.params as { id: string }).id);
    const d = Draft.extend({ internal_notes: z.string().max(4000).default("") }).parse(req.body);
    const clean = (s: string) => redact(s).text;
    const made = await pool.query(
      `INSERT INTO findings (engagement_id, author_id, title, contract, function_name, impact, likelihood, severity, description, recommendation, internal_notes)
       SELECT id, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11 FROM engagements WHERE id=$1 RETURNING id`,
      [id, u.id, clean(d.title), clean(d.contract), clean(d.function_name), d.impact, d.likelihood,
        severity(d.impact, d.likelihood), clean(d.description), clean(d.recommendation), clean(d.internal_notes)]);
    if (!made.rowCount) throw new Refused(404, "No such engagement");
    const fid = made.rows[0].id as number;
    await pool.query("INSERT INTO events (finding_id, actor_id, action) VALUES ($1,$2,'created')", [fid, u.id]);
    return reply.code(201).send(await finding(u, fid));
  });

  app.post("/api/findings/:id/actions", async (req) => {
    const u = await who(req);
    const id = Id.parse((req.params as { id: string }).id);
    const { action, fix_commit } = z.object({
      action: z.enum(ACTIONS),
      fix_commit: z.string().regex(/^[0-9a-f]{7,40}$/i).optional(),
    }).parse(req.body);
    await finding(u, id);
    const row = (await pool.query("SELECT status, author_id FROM findings WHERE id=$1", [id])).rows[0];
    const next = move(action, row.status, u, row.author_id);
    if ("error" in next) throw new Refused(next.code, next.error);
    if (action === "submit_fix" && !fix_commit) throw new Refused(400, "Enter the fix commit (7 to 40 hex characters)");
    const done = await pool.query(
      `WITH moved AS (UPDATE findings SET status=$3, fix_commit=COALESCE($4, fix_commit) WHERE id=$1 AND status=$2 RETURNING id)
       INSERT INTO events (finding_id, actor_id, action) SELECT id, $5, $6 FROM moved`,
      [id, row.status, next.to, action === "submit_fix" ? fix_commit : null, u.id, action]);
    if (!done.rowCount) throw new Refused(409, "Someone else changed this finding. Reload it.");
    return finding(u, id);
  });

  const web = fileURLToPath(new URL("../web/", import.meta.url));
  if (existsSync(web)) app.register(fstatic, { root: web });
  return app;
}
