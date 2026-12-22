import { db } from "./db";
import { readPass } from "./pass";

export type Scan = { token: string; door: string; scannedAt: string; offline: boolean };
export type Verdict = { passId: string; door: string; result: "admitted" | "already_here" | "two_doors" | "fake"; other?: string };

// A scan made offline has already let the guest in, so a clash is reported rather than refused.
export async function record(night: string, scans: Scan[]): Promise<Verdict[]> {
  const { pool, keys } = await db();
  const out: Verdict[] = [];
  for (const scan of scans) {
    const pass = await readPass(scan.token, keys.publicKey);
    if (!pass || pass.night !== night) {
      out.push({ passId: "?", door: scan.door, result: "fake" });
      continue;
    }
    const added = await pool.query(
      "INSERT INTO entry (night, pass_id, door, scanned_at, offline) VALUES ($1, $2, $3, $4, $5) ON CONFLICT DO NOTHING",
      [night, pass.id, scan.door, scan.scannedAt, scan.offline],
    );
    const others = await pool.query("SELECT door FROM entry WHERE pass_id = $1 AND door <> $2", [pass.id, scan.door]);
    const other = others.rows[0]?.door as string | undefined;
    const result = other ? "two_doors" : added.rowCount ? "admitted" : "already_here";
    out.push({ passId: pass.id, door: scan.door, result, other });
  }
  return out;
}
