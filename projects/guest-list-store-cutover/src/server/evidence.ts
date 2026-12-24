import type { PoolClient } from "pg";
import { ALL_MASKS } from "../shared/fixes.ts";
import type { ChangeEvent, Dataset, Outcome, Party, WeddingEvidence } from "../shared/types.ts";

/** A deletion that was never queued has no time; it must be newer than everything known. */
const TIME_UNKNOWN = "9999-12-31T00:00:00.000000Z";

/** Changes that reached Firebase but not the queue, found by comparing each document with its newest event. */
export function directWrites(data: Dataset): ChangeEvent[] {
  const key = (wedding: string, party: string) => JSON.stringify([wedding, party]);
  const newest = new Map<string, ChangeEvent>();
  for (const event of data.events) {
    const k = key(event.wedding, event.party);
    const known = newest.get(k);
    if (!known || event.updateTime > known.updateTime) newest.set(k, event);
  }
  const found: ChangeEvent[] = [];
  const present = new Set<string>();
  for (const wedding of data.weddings) {
    for (const doc of wedding.parties) {
      const k = key(wedding.id, doc.id);
      present.add(k);
      const last = newest.get(k);
      if (last && last.updateTime >= doc.updateTime) continue;
      found.push({
        id: `direct:${k}`, wedding: wedding.id, party: doc.id, op: "set", updateTime: doc.updateTime,
        before: last?.after ?? null, after: doc.party, direct: true,
      });
    }
  }
  for (const [k, last] of newest) {
    if (present.has(k) || last.op === "delete") continue;
    found.push({
      id: `direct:${k}`, wedding: last.wedding, party: last.party, op: "delete", updateTime: TIME_UNKNOWN,
      before: last.after, after: null, direct: true,
    });
  }
  return found;
}

export const attending = (parties: Iterable<Party>): number =>
  [...parties].reduce((sum, p) => sum + (p.rsvp === "yes" ? p.seats : 0), 0);

/** Replays the queue through the worker's SQL once per fix combination. Must run inside a transaction. */
export async function gatherEvidence(client: PoolClient, data: Dataset): Promise<WeddingEvidence[]> {
  const events = [...data.events, ...directWrites(data)];
  await client.query(
    `INSERT INTO replay_event
     SELECT ord, e->>'id', e->>'wedding', e->>'party', e->>'op', e->>'updateTime',
            nullif(e->'before', 'null'), nullif(e->'after', 'null'), (e->>'direct')::boolean
       FROM jsonb_array_elements($1::jsonb) WITH ORDINALITY AS t(e, ord)`,
    [JSON.stringify(events)],
  );
  await client.query(
    `INSERT INTO replay_truth SELECT e->>'wedding', e->>'party', e->'doc' FROM jsonb_array_elements($1::jsonb) AS t(e)`,
    [JSON.stringify(data.weddings.flatMap((w) =>
      w.parties.map((p) => ({ wedding: w.id, party: p.id, doc: p.party }))))],
  );

  const outcomes = new Map<string, { list: Outcome[]; index: Map<string, number>; byMask: number[] }>();
  for (const w of data.weddings) outcomes.set(w.id, { list: [], index: new Map(), byMask: [] });
  for (let mask = 0; mask < ALL_MASKS; mask++) {
    const { rows } = await client.query<Outcome & { wedding: string }>("SELECT * FROM pg_temp.replay($1)", [mask]);
    const byWedding = new Map(rows.map((r) => [r.wedding, r]));
    for (const w of data.weddings) {
      const row = byWedding.get(w.id);
      const outcome: Outcome = { headcount: row?.headcount ?? 0, differences: row?.differences ?? [] };
      const slot = outcomes.get(w.id)!;
      const text = JSON.stringify(outcome);
      if (!slot.index.has(text)) {
        slot.index.set(text, slot.list.length);
        slot.list.push(outcome);
      }
      slot.byMask.push(slot.index.get(text)!);
    }
  }

  const tapes = new Map<string, ChangeEvent[]>();
  for (const event of events) {
    if (!tapes.has(event.wedding)) tapes.set(event.wedding, []);
    tapes.get(event.wedding)!.push(event);
  }
  return data.weddings.map((w) => {
    const { list, byMask } = outcomes.get(w.id)!;
    const tape = (tapes.get(w.id) ?? []).map((e, i) => ({ ...e, arrival: i + 1 }));
    const notable = new Set(list.flatMap((o) => o.differences.map((d) => d.party)));
    const last = new Map<string, string>();
    for (const e of tape) {
      if (e.direct || (last.get(e.party) ?? "") >= e.updateTime) notable.add(e.party);
      if (e.updateTime > (last.get(e.party) ?? "")) last.set(e.party, e.updateTime);
    }
    return {
      id: w.id, couple: w.couple, date: w.date, partyCount: w.parties.length, headcount: attending(w.parties.map((p) => p.party)),
      phones: w.phones, store: "firebase" as const, byMask, outcomes: list,
      tape: tape.filter((e) => notable.has(e.party)), split: [],
    };
  });
}
