import type { Knex } from "knex";
import { SAMPLE_ORDERS } from "./catalog";
import { loadOffers, loadParts } from "./db";
import { evaluate } from "./eval";
import { matchLine, parseOrders } from "./match";
import { Chat, suggest } from "./model";
import { buildPlan, substitutionProblems } from "./plan";

export interface CheckInput { orders: string; vehicles: number; needByDays: number; confirmed?: { line: number; partId: string }[] }

const SESSION = /^[a-zA-Z0-9-]{8,64}$/;

export class PartsService {
  constructor(private db: Knex, private chat: Chat) {}

  sample() { return SAMPLE_ORDERS; }
  async ping() { await this.db.raw("select 1"); }
  evalRows() { return evaluate(); }

  async check(session: string, input: CheckInput) {
    this.assertSession(session);
    const { vehicles, needByDays } = input;
    if (!Number.isInteger(vehicles) || vehicles < 1 || vehicles > 100000) throw new Error("Vehicles must be between 1 and 100000");
    if (!Number.isInteger(needByDays) || needByDays < 0 || needByDays > 730) throw new Error("Need date must be between 0 and 730 days");
    const lines = parseOrders(input.orders.slice(0, 6000));
    const [parts, offers] = await Promise.all([loadParts(this.db), loadOffers(this.db)]);
    const byId = new Map(parts.map((p) => [p.id, p]));
    const matches = lines.map((l, i) => {
      const m = matchLine(l.text, parts, offers);
      const picked = input.confirmed?.find((c) => c.line === i && m.candidates.includes(c.partId));
      return picked ? { ...m, partId: picked.partId, note: "Confirmed by a parts lead" } : m;
    });
    const subs = await this.db("substitutions").where({ session }).select("part_id", "substitute_id");
    const plan = buildPlan(lines, matches, vehicles, needByDays, parts, offers,
      new Map(subs.map((s) => [s.part_id, s.substitute_id])));
    return {
      ...plan,
      lines: lines.map((l, i) => ({
        ...l, index: i, ...matches[i],
        mpn: matches[i].partId ? byId.get(matches[i].partId!)!.mpn : null,
        candidates: matches[i].candidates.map((id) => ({ partId: id, mpn: byId.get(id)!.mpn, description: byId.get(id)!.description })),
      })),
    };
  }

  async suggest(session: string, text: string) {
    this.assertSession(session);
    const [parts, offers] = await Promise.all([loadParts(this.db), loadOffers(this.db)]);
    const line = text.slice(0, 120);
    const candidates = matchLine(line, parts, offers).candidates.map((id) => parts.find((p) => p.id === id)!);
    const s = await suggest(line, candidates.slice(0, 5), this.chat, session);
    return { ...s, mpn: parts.find((p) => p.id === s.partId)?.mpn ?? null };
  }

  /** The decision and the event that announces it commit together or not at all. */
  async approve(session: string, partId: string, substituteId: string, approvedBy: string) {
    this.assertSession(session);
    const parts = await loadParts(this.db);
    const original = parts.find((p) => p.id === partId);
    const alt = parts.find((p) => p.id === substituteId);
    if (!original || !alt || original.id === alt.id) throw new Error("Unknown part");
    const problems = substitutionProblems(original, alt);
    if (problems.length) throw new Error(`Refused: ${alt.mpn} ${problems.join("; ")}`);
    const who = approvedBy.trim().slice(0, 40);
    if (!who) throw new Error("An approver name is required");
    await this.db.transaction(async (trx) => {
      await trx("substitutions")
        .insert({ session, part_id: partId, substitute_id: substituteId, approved_by: who })
        .onConflict(["session", "part_id"]).merge();
      await trx("outbox").insert({
        session, topic: "parts.substitution.approved",
        payload: JSON.stringify({ part: original.mpn, substitute: alt.mpn, approvedBy: who }),
      });
      // Public demo on a 64 MB disk.
      await trx("outbox").whereRaw("created_at < now() - interval '1 day'").delete();
      await trx("substitutions").whereRaw("approved_at < now() - interval '1 day'").delete();
    });
    return true;
  }

  async events(session: string) {
    this.assertSession(session);
    const rows = await this.db("outbox").where({ session }).orderBy("id", "desc").limit(20);
    return rows.map((r) => ({ id: r.id, topic: r.topic, payload: JSON.stringify(r.payload), createdAt: new Date(r.created_at).toISOString() }));
  }

  async reset(session: string) {
    this.assertSession(session);
    await this.db("substitutions").where({ session }).delete();
    await this.db("outbox").where({ session }).delete();
    return true;
  }

  private assertSession(session: string) {
    if (!SESSION.test(session)) throw new Error("Missing session id");
  }
}
