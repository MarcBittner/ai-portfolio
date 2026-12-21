import type { Db } from "./db.ts";
import type { Candidate, Check } from "./types.ts";

export const MAX_MILES = 900;
const TRUCK_MILES_PER_DAY = 450;

const HAVERSINE = `3958.8 * 2 * asin(sqrt(
  power(sin(radians(c.lat - d.lat) / 2), 2) +
  cos(radians(d.lat)) * cos(radians(c.lat)) * power(sin(radians(c.lon - d.lon) / 2), 2)))`;

type Row = {
  id: number; name: string; city: string; state: string; miles: number; free_lbs: number; weekly: number;
  cold_storage: number; tax_status: string; verified_until: string; people_served: number;
  d_lbs: number; d_cold: number; d_expires: string;
};

export function checksFor(r: Row, asOf: string): Check[] {
  const transitDays = Math.ceil(r.miles / TRUCK_MILES_PER_DAY);
  const daysLeft = Math.floor((Date.parse(r.d_expires) - Date.parse(asOf)) / 86_400_000);
  const minLoad = Math.min(r.d_lbs, 500);
  return [
    { id: "tax", ok: r.tax_status === "active", text: r.tax_status === "active" ? "Tax-exempt status active" : "Tax-exempt status revoked" },
    {
      id: "verified", ok: r.verified_until >= asOf,
      text: r.verified_until >= asOf ? `Verified through ${r.verified_until}` : `Verification lapsed on ${r.verified_until}`,
    },
    { id: "cold", ok: !r.d_cold || !!r.cold_storage, text: !r.d_cold ? "No cold chain needed" : r.cold_storage ? "Has cold storage" : "Needs cold storage and has none" },
    {
      id: "shelf", ok: daysLeft - transitDays >= 2,
      text: `${transitDays} day${transitDays === 1 ? "" : "s"} transit, ${daysLeft} days to expiry${daysLeft - transitDays >= 2 ? "" : " (too tight)"}`,
    },
    { id: "capacity", ok: r.free_lbs >= minLoad, text: r.free_lbs >= minLoad ? `${r.free_lbs.toLocaleString("en-US")} lbs free this week` : `Only ${r.free_lbs} lbs free this week` },
  ];
}

export function score(r: Row, checks: Check[]): number {
  const proximity = 1 - Math.min(r.miles, MAX_MILES) / MAX_MILES;
  const fit = Math.min(1, r.free_lbs / r.d_lbs);
  const need = Math.min(1, r.people_served / 3000);
  const penalty = checks.filter((c) => !c.ok).length * 0.25;
  return Math.max(0, Math.round((0.4 * proximity + 0.35 * fit + 0.25 * need - penalty) * 1000) / 1000);
}

export async function candidates(db: Db, donationId: number, asOf: string, limit = 25): Promise<Candidate[]> {
  const { rows } = await db.query<Row>(
    `SELECT c.id, c.name, c.city, c.state, CAST(round(${HAVERSINE}) AS integer) AS miles, l.free_lbs, c.weekly_capacity_lbs AS weekly,
            c.cold_storage, c.tax_status, c.verified_until AS verified_until, c.people_served,
            d.lbs AS d_lbs, d.cold_chain AS d_cold, d.expires_on AS d_expires
       FROM donations d
       JOIN charity_categories cc ON cc.category = d.category
       JOIN charities c ON c.id = cc.charity_id
       JOIN charity_load l ON l.charity_id = c.id
      WHERE d.id = $1 AND ${HAVERSINE} <= ${MAX_MILES}`,
    [donationId],
  );
  return rows
    .map((r) => {
      const checks = checksFor(r, asOf);
      return {
        charityId: r.id, name: r.name, city: r.city, state: r.state, miles: r.miles, freeLbs: r.free_lbs,
        score: score(r, checks), checks, eligible: checks.every((c) => c.ok),
      };
    })
    .sort((a, b) => Number(b.eligible) - Number(a.eligible) || b.score - a.score || a.charityId - b.charityId)
    .slice(0, limit);
}

export function allocatePlan(cands: Candidate[], lbs: number, maxShare = 0.35): { charityId: number; lbs: number }[] {
  const cap = Math.ceil(lbs * maxShare);
  const plan: { charityId: number; lbs: number }[] = [];
  let left = lbs;
  for (const c of cands) {
    if (left <= 0) break;
    if (!c.eligible) continue;
    const take = Math.min(left, cap, c.freeLbs);
    if (take < Math.min(left, 100)) continue;
    plan.push({ charityId: c.charityId, lbs: take });
    left -= take;
  }
  return plan;
}
