import { Router } from "express";
import type { Db } from "./db.js";

export const REPLY_DELAY_MS = 900;

// Stand-ins for the two outside systems, reached over real HTTP.
export function simulators(db: Db): Router {
  const router = Router();

  router.get("/board/licenses/:licenseNo", async (req, res) => {
    const { rows } = await db.query<{ holder: string; standing: string }>(
      "SELECT holder, standing FROM board_licenses WHERE license_no = $1",
      [req.params.licenseNo],
    );
    if (!rows[0]) return void res.status(404).json({ error: "No such license" });
    res.json(rows[0]);
  });

  router.post("/finance/charges", async (req, res) => {
    const mode = req.header("x-sim-mode");
    if (mode === "down") return void res.status(503).json({ error: "Finance system unavailable" });
    const key = req.header("idempotency-key") ?? null;
    const { renewalId, amountCents } = req.body as { renewalId: number; amountCents: number };
    const inserted = await db.query(
      "INSERT INTO finance_charges (renewal_id, amount_cents, idempotency_key) VALUES ($1,$2,$3) ON CONFLICT (idempotency_key) DO NOTHING RETURNING id",
      [renewalId, amountCents, key],
    );
    if (mode === "reply_lost" && req.header("x-attempt") === "1") {
      await new Promise((resolve) => setTimeout(resolve, REPLY_DELAY_MS));
    }
    res.status(inserted.rows.length ? 201 : 200).json({ duplicate: inserted.rows.length === 0 });
  });

  return router;
}
