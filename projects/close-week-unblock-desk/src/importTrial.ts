import { randomUUID } from "node:crypto";
import type { DataSource } from "typeorm";
import { BankLine, KeyedBankLine } from "./db";
import type { Strategy, Trial } from "./types";

export const BATCH = Array.from({ length: 12 }, (_, i) => ({
  bankTxnId: `txn-${1001 + i}`,
  cents: [125000, 4899, 61250, 18000, 990, 240000, 7525, 33100, 1500, 89900, 4200, 15675][i],
}));

/** Delivers one batch twice at the same moment, as a provider retry does, and counts what was saved. */
export async function runTrial(db: DataSource, strategy: Strategy): Promise<Trial> {
  const run = randomUUID();
  const entity = strategy === "unique-key" ? KeyedBankLine : BankLine;

  const deliver = () =>
    db.transaction(async (tx) => {
      const repo = tx.getRepository(entity);
      if (strategy === "unique-key") {
        await repo.createQueryBuilder().insert().values(BATCH.map((t) => ({ run, ...t }))).orIgnore().execute();
        return;
      }
      const fresh = [];
      for (const t of BATCH) {
        if (strategy === "cleanup" || !(await repo.existsBy({ run, bankTxnId: t.bankTxnId }))) fresh.push({ run, ...t });
      }
      // Holds both deliveries between the lookup and the write, where a slow provider leaves them.
      await tx.query("select pg_sleep(0.15)");
      if (fresh.length) await repo.insert(fresh);
    });

  try {
    await Promise.all([deliver(), deliver()]);
    const rows = await db.getRepository(entity).findBy({ run });
    const seen = new Set<string>();
    let overstatedCents = 0;
    for (const r of rows) {
      if (seen.has(r.bankTxnId)) overstatedCents += r.cents;
      seen.add(r.bankTxnId);
    }
    return { strategy, delivered: BATCH.length * 2, stored: rows.length, duplicates: rows.length - seen.size, overstatedCents };
  } finally {
    await db.getRepository(entity).delete({ run });
  }
}
