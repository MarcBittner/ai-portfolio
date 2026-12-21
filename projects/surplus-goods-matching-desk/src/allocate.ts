import type { Db } from "./sql.ts";
import { type Charity, type Check, checks, deliveryDate, failed, type Lot, palletsFor } from "./compliance.ts";
import { miles } from "./db.ts";

type Q = Pick<Db, "query">;

export type Line = { charity_id: string; charity: string; units: number; pallets: number; delivery: string; miles: number; score: number; checks: Check[] };
export type Excluded = { charity_id: string; charity: string; why: string[] };
export type Plan = { lot: Lot; lines: Line[]; excluded: Excluded[]; unplaced: number };

export const getLots = async (q: Q): Promise<Lot[]> =>
  (await q.query<any>("select * from lots order by id")).rows.map((l) => ({ ...l, needs_cold: !!l.needs_cold, hazmat: !!l.hazmat }));
export const getLot = async (q: Q, id: string) => (await getLots(q)).find((l) => l.id === id);
export const getCharities = async (q: Q): Promise<Charity[]> =>
  (await q.query<any>("select * from charities order by id")).rows.map((c) => ({ ...c, categories: String(c.categories).split(","), cold_storage: !!c.cold_storage, hazmat_ok: !!c.hazmat_ok }));

async function booked(q: Q, charity: string) {
  const r = await q.query<{ p: number }>("select coalesce(sum(pallets),0) p from allocations where charity_id=$1", [charity]);
  return r.rows[0].p;
}
async function unmet(q: Q, charity: string, category: string) {
  const r = await q.query<{ n: number }>(
    `select max(coalesce((select units_wanted from needs where charity_id=$1 and category=$2),0)
       - coalesce((select sum(a.units) from allocations a join lots l on l.id=a.lot_id where a.charity_id=$1 and l.category=$2),0),0) n`,
    [charity, category],
  );
  return r.rows[0].n;
}

/** Split one lot across the charities that pass every check, nearest and neediest first. */
export async function plan(q: Q, lot: Lot): Promise<Plan> {
  const lines: Line[] = [];
  const excluded: Excluded[] = [];
  const cands: { c: Charity; need: number; used: number; score: number }[] = [];
  for (const c of await getCharities(q)) {
    const used = await booked(q, c.id);
    const need = await unmet(q, c.id, lot.category);
    const bad = failed(checks(lot, c, 1, used)).filter((k) => k.id !== "quantity");
    if (bad.length) excluded.push({ charity_id: c.id, charity: c.name, why: bad.map((k) => k.detail) });
    else if (need === 0) excluded.push({ charity_id: c.id, charity: c.name, why: ["no unmet need for this category"] });
    else cands.push({ c, need, used, score: Math.round((need / lot.units) * 100 - miles(lot.region, c.region) / 10) });
  }
  let left = lot.remaining;
  for (const { c, need, used, score } of cands.sort((a, b) => b.score - a.score)) {
    if (left === 0) break;
    const room = (c.max_pallets_per_week - used) * lot.units_per_pallet;
    const units = Math.min(left, need, room);
    if (units <= 0) {
      excluded.push({ charity_id: c.id, charity: c.name, why: [`all ${c.max_pallets_per_week} pallets this week are already booked`] });
      continue;
    }
    lines.push({ charity_id: c.id, charity: c.name, units, pallets: palletsFor(lot, units), delivery: deliveryDate(lot, c), miles: miles(lot.region, c.region), score, checks: checks(lot, c, units, used) });
    left -= units;
  }
  return { lot, lines, excluded, unplaced: left };
}

export type Applied = { ok: boolean; why: string; allocation_id?: number };

/** The gate: re-checks inside one transaction, so a stale proposal or a double click cannot overbook the lot or a charity. */
export async function approve(db: Db, lotId: string, charityId: string, units: number, actor = "operator"): Promise<Applied> {
  return db.transaction(async (tx) => {
    const lot = await getLot(tx, lotId);
    const c = (await getCharities(tx)).find((x) => x.id === charityId);
    if (!lot || !c || !Number.isInteger(units)) return { ok: false, why: "unknown lot, charity or quantity" };
    const bad = failed(checks(lot, c, units, await booked(tx, c.id)));
    if (bad.length) {
      await tx.query("insert into audit(actor,event,detail) values ($1,'refused',$2)", [actor, `${lotId} to ${c.name}: ${bad.map((b) => b.id).join(", ")}`]);
      return { ok: false, why: bad.map((b) => b.detail).join("; ") };
    }
    const upd = await tx.query("update lots set remaining = remaining - $2 where id=$1 and remaining >= $2", [lotId, units]);
    if (!upd.affectedRows) return { ok: false, why: "the lot no longer has that many units" };
    const r = await tx.query<{ id: number }>("insert into allocations(lot_id,charity_id,units,pallets,delivery) values ($1,$2,$3,$4,$5) returning id", [lotId, charityId, units, palletsFor(lot, units), deliveryDate(lot, c)]);
    await tx.query("insert into audit(actor,event,detail) values ($1,'approved',$2)", [actor, `${units} units of ${lotId} to ${c.name}`]);
    return { ok: true, why: `${units} units to ${c.name}, delivery ${deliveryDate(lot, c)}`, allocation_id: r.rows[0].id };
  });
}

export const STATUS_NEXT: Record<string, string> = { approved: "in_transit", in_transit: "delivered" };

export async function advance(db: Db, id: number): Promise<Applied> {
  const r = await db.query<{ status: string }>("select status from allocations where id=$1", [id]);
  const next = r.rows[0] && STATUS_NEXT[r.rows[0].status];
  if (!next) return { ok: false, why: r.rows[0] ? "already delivered" : "unknown shipment" };
  await db.query("update allocations set status=$2 where id=$1", [id, next]);
  await db.query("insert into audit(actor,event,detail) values ('carrier','status',$1)", [`shipment ${id} is ${next}`]);
  return { ok: true, why: `shipment ${id} is ${next}` };
}

export async function shipments(q: Q) {
  const r = await q.query<{ id: number; lot_id: string; item: string; charity: string; units: number; pallets: number; delivery: string; status: string }>(
    `select a.id, a.lot_id, l.item, c.name charity, a.units, a.pallets, a.delivery, a.status
       from allocations a join lots l on l.id=a.lot_id join charities c on c.id=a.charity_id order by a.id`,
  );
  return r.rows;
}

export async function impact(q: Q) {
  const r = await q.query<{ charity: string; units: number; pallets: number; meals: number; value_cents: number; delivered: number }>(
    `select c.name charity, sum(a.units) units, sum(a.pallets) pallets,
            cast(round(sum(a.units * l.meals_per_unit)) as integer) meals, sum(a.units * l.unit_value_cents) value_cents,
            sum(case when a.status='delivered' then a.units else 0 end) delivered
       from allocations a join lots l on l.id=a.lot_id join charities c on c.id=a.charity_id group by c.name order by units desc`,
  );
  const rows = r.rows;
  const sum = (k: "units" | "pallets" | "meals" | "value_cents" | "delivered") => rows.reduce((s, x) => s + x[k], 0);
  return { by_charity: rows, total: { units: sum("units"), pallets: sum("pallets"), meals: sum("meals"), value_cents: sum("value_cents"), delivered: sum("delivered"), charities: rows.length } };
}

export async function inventory(q: Q) {
  const r = await q.query<{ units: number; remaining: number; allocated: number }>("select sum(units) units, sum(remaining) remaining, (select coalesce(sum(units),0) from allocations) allocated from lots");
  return r.rows[0];
}

export const audit = async (q: Q) => (await q.query<{ seq: number; actor: string; event: string; detail: string }>("select * from audit order by seq desc limit 12")).rows;
