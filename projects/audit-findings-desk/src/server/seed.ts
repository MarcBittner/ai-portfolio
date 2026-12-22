import pg from "pg";
import { severity, type Level, type Likelihood, type Status } from "./rules.js";

type Row = [number, string, string, string, Level, Likelihood, Status, string, string, string];

const FINDINGS: Row[] = [
  [1, "Stale price accepted by liquidation", "Liquidator.sol", "liquidate", "high", "medium", "published",
    "liquidate() reads the price feed without checking its age, so positions can be liquidated against an old price.",
    "Reject prices older than the feed heartbeat.", "Reproduced on a local fork. Ask the client about their keeper bot."],
  [1, "Unbounded loop in reward distribution", "Rewards.sol", "distribute", "medium", "medium", "resolved",
    "distribute() loops over every depositor and can exceed the block gas limit.", "Let each depositor claim their own reward.", ""],
  [1, "Fee setter has no upper bound", "Vault.sol", "setFee", "high", "low", "in_review",
    "setFee() lets the owner set a fee of 100 percent and take every withdrawal.", "Cap the fee in the contract.", "Waiting for the lead to confirm likelihood."],
  [2, "Reentrancy in bridge refund", "Bridge.sol", "refund", "critical", "high", "published",
    "refund() makes an external call before updating the balance, so a receiver contract can withdraw again.",
    "Update the balance before the external call and add a reentrancy guard.", "Same pattern as a public incident. Do not quote other clients."],
  [2, "Withdrawal message can be replayed", "Bridge.sol", "release", "high", "medium", "resolved",
    "release() accepts the same signature twice because no nonce is recorded.", "Record a nonce per message.", ""],
];

export async function seed(pool: pg.Pool): Promise<void> {
  const c = await pool.connect();
  try {
    await c.query("BEGIN");
    await c.query("TRUNCATE events, findings, engagements, users, orgs RESTART IDENTITY CASCADE");
    await c.query("INSERT INTO orgs (name) VALUES ('Tidewater Vaults'), ('Lanternpay Bridge')");
    await c.query(`INSERT INTO users (label, role, org_id) VALUES ('Researcher','researcher',NULL),
      ('Lead reviewer','reviewer',NULL), ('Client: Tidewater Vaults','client',1), ('Client: Lanternpay Bridge','client',2)`);
    await c.query(`INSERT INTO engagements (org_id, name, scope) VALUES
      (1,'Vault v2 contract audit','Vault.sol, Rewards.sol, Liquidator.sol'), (2,'Bridge contract audit','Bridge.sol')`);
    for (const [eng, title, contract, fn, impact, likelihood, status, description, recommendation, internal] of FINDINGS)
      await c.query(
        `INSERT INTO findings (engagement_id, author_id, title, contract, function_name, impact, likelihood, severity, status, description, recommendation, internal_notes)
         VALUES ($1,1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11)`,
        [eng, title, contract, fn, impact, likelihood, severity(impact, likelihood), status, description, recommendation, internal]);
    await c.query("COMMIT");
  } catch (e) {
    await c.query("ROLLBACK");
    throw e;
  } finally {
    c.release();
  }
}
