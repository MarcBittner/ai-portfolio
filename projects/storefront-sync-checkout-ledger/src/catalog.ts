import { pool, tx } from "./db";

/** Edits the pretend brand stores. Nothing in the shop changes until the next sync. */
export async function editBrandStores(): Promise<string> {
  return tx(async (c) => {
    await c.query("SELECT pg_advisory_xact_lock(2)");
    if ((await c.query("SELECT 1 FROM brand_updates WHERE status = 'new' LIMIT 1")).rowCount) {
      return "The brands already have changes waiting. Press Sync catalog.";
    }
    const current = new Map((await c.query("SELECT * FROM variants")).rows.map((v) => [v.sku as string, v]));
    const send = async (sku: string, change: Record<string, unknown>, step = 1) => {
      const v = { ...(current.get(sku) ?? {}), sku, ...change } as Record<string, unknown>;
      await c.query(
        "INSERT INTO brand_updates (brand_id,sku,product,option_label,price_cents,stock,photo,revision) VALUES ($1,$2,$3,$4,$5,$6,$7,$8)",
        [v.brand_id, sku, v.product, v.option_label, v.price_cents, v.stock, v.photo, Number(current.get(sku)?.revision ?? 0) + step],
      );
    };
    await send("TOTE-SAND", { price_cents: current.get("TOTE-SAND")!.price_cents + 400 });
    await send("CNDL-CEDAR", { stock: 0 });
    await send("MUG-SPECK", { photo: current.get("MUG-SPECK")!.photo === "mug-blue" ? "mug-speckle" : "mug-blue" });
    await send("BEANIE-MOSS", { brand_id: "loop", product: "Wool beanie", option_label: "Moss", price_cents: 2800, stock: 8, photo: "beanie-moss" });
    await send("TOTE-SAND", { price_cents: 2900 }, 0);
    await send("CNDL-FIG", { price_cents: 0 });
    return "The brand stores changed. Press Sync catalog.";
  });
}

export async function syncCatalog(): Promise<string> {
  return tx(async (c) => {
    const waiting = await c.query("SELECT * FROM brand_updates WHERE status = 'new' ORDER BY id FOR UPDATE SKIP LOCKED");
    if (!waiting.rowCount) return "The catalog is already up to date.";
    const counts: Record<string, number> = { applied: 0, added: 0, stale: 0, rejected: 0 };
    for (const u of waiting.rows) {
      let status = "applied";
      let note = "";
      await c.query("SAVEPOINT row");
      try {
        const v = (await c.query("SELECT * FROM variants WHERE sku = $1 FOR UPDATE", [u.sku])).rows[0];
        // Units in unfinished orders are not yet in the brand's count.
        const held = (
          await c.query("SELECT coalesce(sum(l.qty),0)::int AS n FROM order_lines l JOIN orders o ON o.id = l.order_id WHERE l.sku = $1 AND o.status IN ('pending','unknown')", [u.sku])
        ).rows[0].n;
        const stock = u.stock < 0 ? u.stock : Math.max(0, u.stock - held);
        if (!v) {
          status = "added";
          note = "new option";
          await c.query("INSERT INTO variants VALUES ($1,$2,$3,$4,$5,$6,$7,$8)", [u.sku, u.brand_id, u.product, u.option_label, u.price_cents, stock, u.photo, u.revision]);
        } else if (u.revision <= v.revision) {
          status = "stale";
          note = `arrived late (version ${u.revision}, we have ${v.revision}), ignored`;
        } else {
          const changed: string[] = [];
          if (u.price_cents !== v.price_cents) changed.push(`price ${(v.price_cents / 100).toFixed(2)} to ${(u.price_cents / 100).toFixed(2)}`);
          if (stock !== v.stock) changed.push(`stock ${v.stock} to ${stock}`);
          if (u.photo !== v.photo) changed.push("new photo");
          note = changed.join(", ") || "no change";
          await c.query("UPDATE variants SET product=$2, option_label=$3, price_cents=$4, stock=$5, photo=$6, revision=$7 WHERE sku=$1", [
            u.sku, u.product, u.option_label, u.price_cents, stock, u.photo, u.revision,
          ]);
        }
      } catch (e) {
        const err = e as { code?: string; constraint?: string };
        if (err.code !== "23514" && err.code !== "23505") throw e;
        await c.query("ROLLBACK TO SAVEPOINT row");
        status = "rejected";
        note = `refused by database rule ${err.constraint}; the old values stay`;
      }
      await c.query("RELEASE SAVEPOINT row");
      counts[status]++;
      await c.query("UPDATE brand_updates SET status = $2, note = $3 WHERE id = $1", [u.id, status, note]);
    }
    return `Synced: ${counts.applied} updated, ${counts.added} added, ${counts.stale} late one ignored, ${counts.rejected} bad one refused.`;
  });
}

export async function catalog() {
  return (await pool.query("SELECT v.*, b.name AS brand FROM variants v JOIN brands b ON b.id = v.brand_id ORDER BY b.name, v.product, v.option_label")).rows;
}
