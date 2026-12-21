import type { Db } from "./db.ts";
import { allocatePlan, candidates } from "./match.ts";
import { STATUSES, type Status } from "./types.ts";

export class Conflict extends Error {}
export class NotFound extends Error {}

export class Service {
  db: Db;
  asOf: string;
  constructor(db: Db, asOf = new Date().toISOString().slice(0, 10)) {
    this.db = db;
    this.asOf = asOf;
  }

  async donations() {
    const { rows } = await this.db.query(
      `SELECT id, brand, product, category, lbs, cold_chain, origin_city, expires_on, lbs_unallocated
         FROM donation_inventory ORDER BY id`,
    );
    return rows;
  }

  private async donation(id: number) {
    const { rows } = await this.db.query<{ id: number; lbs: number; lbs_unallocated: number }>(
      `SELECT id, lbs, lbs_unallocated FROM donation_inventory WHERE id = $1`, [id],
    );
    if (!rows[0]) throw new NotFound("donation not found");
    return rows[0];
  }

  async matches(donationId: number) {
    await this.donation(donationId);
    return candidates(this.db, donationId, this.asOf);
  }

  async allocate(donationId: number) {
    const d = await this.donation(donationId);
    if (d.lbs_unallocated <= 0) throw new Conflict("nothing left to allocate");
    const plan = allocatePlan(await candidates(this.db, donationId, this.asOf, 60), d.lbs_unallocated);
    for (const p of plan) {
      const { rows } = await this.db.query<{ id: number }>(
        `INSERT INTO allocations (donation_id, charity_id, lbs) VALUES ($1, $2, $3)
         ON CONFLICT (donation_id, charity_id) DO UPDATE SET lbs = allocations.lbs + excluded.lbs RETURNING id`,
        [donationId, p.charityId, p.lbs],
      );
      await this.db.run(`INSERT INTO events (allocation_id, from_status, to_status) VALUES ($1, NULL, 'planned')`, [rows[0].id]);
    }
    return { placed: plan.reduce((s, p) => s + p.lbs, 0), left: d.lbs_unallocated - plan.reduce((s, p) => s + p.lbs, 0) };
  }

  async allocations(donationId: number) {
    const { rows } = await this.db.query(
      `SELECT a.id, a.charity_id, c.name, c.city, c.state, a.lbs, a.status
         FROM allocations a JOIN charities c ON c.id = a.charity_id WHERE a.donation_id = $1 ORDER BY a.id`,
      [donationId],
    );
    return rows;
  }

  async advance(allocationId: number) {
    const { rows } = await this.db.query<{ status: Status }>(`SELECT status FROM allocations WHERE id = $1`, [allocationId]);
    if (!rows[0]) throw new NotFound("allocation not found");
    const next = STATUSES[STATUSES.indexOf(rows[0].status) + 1];
    if (!next) throw new Conflict("already delivered");
    await this.db.run(`UPDATE allocations SET status = $2 WHERE id = $1`, [allocationId, next]);
    await this.db.run(`INSERT INTO events (allocation_id, from_status, to_status) VALUES ($1, $2, $3)`, [allocationId, rows[0].status, next]);
    return { id: allocationId, status: next };
  }

  async history(allocationId: number) {
    const { rows } = await this.db.query(`SELECT from_status, to_status, at FROM events WHERE allocation_id = $1 ORDER BY id`, [allocationId]);
    return rows;
  }

  async impact() {
    const { rows } = await this.db.query<Record<string, string>>(
      `SELECT COALESCE(sum(a.lbs) FILTER (WHERE a.status = 'delivered'), 0) AS delivered_lbs,
              COALESCE(sum(a.lbs * d.value_per_lb) FILTER (WHERE a.status = 'delivered'), 0) AS delivered_value,
              count(DISTINCT a.charity_id) FILTER (WHERE a.status = 'delivered') AS charities_reached,
              COALESCE(sum(c.people_served) FILTER (WHERE a.status = 'delivered'), 0) AS people_served_by_recipients,
              COALESCE(sum(a.lbs) FILTER (WHERE a.status <> 'delivered'), 0) AS in_flight_lbs,
              (SELECT COALESCE(sum(lbs_unallocated), 0) FROM donation_inventory) AS unallocated_lbs
         FROM allocations a JOIN donations d ON d.id = a.donation_id JOIN charities c ON c.id = a.charity_id`,
    );
    const byCat = await this.db.query(
      `SELECT d.category, sum(a.lbs) AS lbs FROM allocations a JOIN donations d ON d.id = a.donation_id
        WHERE a.status = 'delivered' GROUP BY d.category ORDER BY lbs DESC`,
    );
    const nums = Object.fromEntries(Object.entries(rows[0]).map(([k, v]) => [k, Number(v)])) as Record<string, number>;
    return { ...nums, byCategory: byCat.rows } as Record<string, number> & { byCategory: unknown[] };
  }
}
