import { existsSync } from "node:fs";
import path from "node:path";
import express, { type ErrorRequestHandler, type Request } from "express";
import { z } from "zod";
import { LICENSE_TYPES, seed, type Db, type LicenseType } from "./db.js";
import { chargeFee, lookupLicense } from "./integrations.js";
import { queueOneQuery, queueRowByRow } from "./queries.js";
import { simulators } from "./simulators.js";

const types = Object.keys(LICENSE_TYPES) as [LicenseType, ...LicenseType[]];

const NewRenewal = z.object({
  licenseNo: z.string().trim().toUpperCase().regex(/^[A-Z]{2,3}-\d{5,6}$/, "Use the form RN-123456"),
  holder: z.string().trim().min(3, "Enter the licensee's full name").max(80),
  licenseType: z.enum(types, { errorMap: () => ({ message: "Choose a license type" }) }),
  email: z.string().trim().email("Enter an email address like name@example.org"),
  ceHours: z.coerce.number({ invalid_type_error: "Enter a number of hours" }).int().min(0).max(500),
});
const Approval = z.object({
  financeMode: z.enum(["healthy", "reply_lost", "down"]).default("healthy"),
  handler: z.enum(["before", "after"]).default("after"),
});

type Renewal = {
  id: number; license_no: string; holder: string; license_type: LicenseType; ce_hours: number; fee_cents: number; status: string;
};

export function createApp(db: Db, webDir?: string) {
  const app = express();
  app.use(express.json({ limit: "10kb" }));
  app.use("/sim", simulators(db));

  // Calls to the outside systems loop back to this process.
  const selfBase = (req: Request) => `http://127.0.0.1:${req.socket.localPort}`;
  const note = (id: number, text: string) =>
    db.query("INSERT INTO renewal_events (renewal_id, note) VALUES ($1,$2)", [id, text]);
  const find = async (id: string) => {
    if (!/^\d{1,9}$/.test(id)) return undefined;
    return (await db.query<Renewal>("SELECT * FROM renewals WHERE id = $1", [Number(id)])).rows[0];
  };

  app.get("/health", async (_req, res) => {
    await db.query("SELECT 1");
    res.json({ status: "ok" });
  });

  app.get("/api/renewals", async (req, res) => {
    res.json((await queueOneQuery(db, req.query.all === "true")).rows);
  });

  app.post("/api/renewals", async (req, res) => {
    const parsed = NewRenewal.safeParse(req.body);
    if (!parsed.success) {
      const errors = Object.fromEntries(parsed.error.issues.map((i) => [String(i.path[0]), i.message]));
      return void res.status(422).json({ error: "Fix the marked fields", fields: errors });
    }
    const v = parsed.data;
    const { rows } = await db.query<{ id: number }>(
      `INSERT INTO renewals (license_no, holder, license_type, email, ce_hours, fee_cents, status)
       VALUES ($1,$2,$3,$4,$5,$6,'received')
       ON CONFLICT (license_no) WHERE status <> 'approved' DO NOTHING RETURNING id`,
      [v.licenseNo, v.holder, v.licenseType, v.email, v.ceHours, LICENSE_TYPES[v.licenseType].feeCents],
    );
    if (!rows[0]) return void res.status(409).json({ error: `${v.licenseNo} already has an open renewal` });
    await note(rows[0].id, "Submitted online");
    res.status(201).json({ id: rows[0].id });
  });

  app.post("/api/renewals/:id/check", async (req, res) => {
    const renewal = await find(req.params.id);
    if (!renewal) return void res.status(404).json({ error: "No such renewal" });
    if (renewal.status !== "received" && renewal.status !== "needs_fix") {
      return void res.status(409).json({ error: "This renewal has already been checked" });
    }
    const license = await lookupLicense(db, selfBase(req), renewal.id, renewal.license_no);
    const required = LICENSE_TYPES[renewal.license_type].ceHours;
    const problems: string[] = [];
    if (!license) problems.push("The licensing board has no such license number");
    else {
      if (license.standing !== "active") problems.push(`The licensing board shows this license as ${license.standing}`);
      if (license.holder.toLowerCase() !== renewal.holder.toLowerCase()) problems.push(`The board has a different name: ${license.holder}`);
    }
    if (renewal.ce_hours < required) problems.push(`${renewal.ce_hours} continuing education hours, ${required} required`);
    const status = problems.length ? "needs_fix" : "verified";
    await db.query("UPDATE renewals SET status = $1, reason = $2 WHERE id = $3", [status, problems.join(". "), renewal.id]);
    await note(renewal.id, problems.length ? "Sent back to the licensee" : "License checked with the board");
    res.json({ status, problems });
  });

  app.post("/api/renewals/:id/approve", async (req, res) => {
    const options = Approval.safeParse(req.body ?? {});
    if (!options.success) return void res.status(422).json({ error: "Unknown finance mode or handler" });
    const renewal = await find(req.params.id);
    if (!renewal) return void res.status(404).json({ error: "No such renewal" });
    // Claiming the row first stops a double click from starting two charges.
    const claim = await db.query("UPDATE renewals SET status = 'approving' WHERE id = $1 AND status = 'verified' RETURNING id", [renewal.id]);
    if (!claim.rows.length) return void res.status(409).json({ error: "Only a checked renewal that is not already approved can be charged" });
    let charged = false;
    try {
      charged = await chargeFee(db, selfBase(req), renewal, options.data.financeMode, options.data.handler);
    } finally {
      await db.query("UPDATE renewals SET status = $1 WHERE id = $2", [charged ? "approved" : "verified", renewal.id]);
    }
    if (!charged) {
      await note(renewal.id, "Finance did not answer, nothing approved");
      return void res.status(424).json({ error: "The finance system did not answer. Nothing was approved. Try again later." });
    }
    await note(renewal.id, "Fee charged and renewal approved");
    res.json({ status: "approved" });
  });

  app.get("/api/reconciliation", async (_req, res) => {
    const charges = await db.query(
      `SELECT r.license_no, r.holder, count(*)::int AS charges, sum(c.amount_cents)::int AS charged_cents, r.fee_cents
         FROM finance_charges c JOIN renewals r ON r.id = c.renewal_id
        WHERE r.license_no NOT LIKE 'RN-2%'
        GROUP BY r.id ORDER BY r.id`,
    );
    const calls = await db.query(
      `SELECT c.id, r.holder, c.system, c.attempt, c.outcome FROM integration_calls c
         JOIN renewals r ON r.id = c.renewal_id ORDER BY c.id DESC LIMIT 12`,
    );
    const twice = await db.query<{ n: number }>(
      "SELECT count(*)::int AS n FROM (SELECT renewal_id FROM finance_charges GROUP BY renewal_id HAVING count(*) > 1) d",
    );
    res.json({ charges: charges.rows, calls: calls.rows, chargedTwice: twice.rows[0]!.n });
  });

  app.post("/api/speed", async (req, res) => {
    const version = req.body?.version === "before" ? "before" : "after";
    const started = performance.now();
    const result = await (version === "before" ? queueRowByRow : queueOneQuery)(db, true);
    res.json({ version, rows: result.rows.length, statements: result.statements, ms: Math.round(performance.now() - started) });
  });

  app.post("/api/reset", async (_req, res) => {
    await seed(db);
    res.json({ status: "ok" });
  });

  app.use("/api", (_req, res) => void res.status(404).json({ error: "Unknown API path" }));
  if (webDir && existsSync(webDir)) app.use(express.static(path.resolve(webDir)));

  const onError: ErrorRequestHandler = (err, _req, res, _next) => {
    const status = typeof err.status === "number" && err.status < 500 ? err.status : 500;
    if (status === 500) console.error(err);
    res.status(status).json({ error: status === 500 ? "Something went wrong" : "Could not read the request" });
  };
  app.use(onError);
  return app;
}
