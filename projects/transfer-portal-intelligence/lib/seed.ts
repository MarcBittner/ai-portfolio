import { admin } from "./db";
import { CONFERENCES, SCHOOLS, schoolAliases } from "./domain";
import { WORLD_VERSION, generate } from "./gen";

const ORDER: [string, string][] = [
  ["seed_info", "version"], ["visitors", "id"], ["provider_records", "first"], ["truth_key", "record_id"], ["review_items", "record_id"], ["links", "record_id"], ["stats", "athlete_id"], ["source_records", "id"],
  ["events", "id"], ["athletes", "id"], ["schools", "id"], ["conferences", "id"],
];

async function insert(table: string, rows: object[], chunk = 800) {
  const a = admin();
  for (let i = 0; i < rows.length; i += chunk) {
    const { error } = await a.from(table).insert(rows.slice(i, i + chunk));
    if (error) throw new Error(`seed ${table}: ${error.message}`);
  }
}

export async function seeded(): Promise<boolean> {
  const r = await admin().from("seed_info").select("version");
  if (r.error) throw new Error(`seed_info: ${r.error.message}`);
  return r.data.length === 1 && r.data[0].version === WORLD_VERSION;
}

export async function ensureSeeded(): Promise<{ seeded: boolean; ms: number }> {
  const t = Date.now();
  if (await seeded()) return { seeded: false, ms: 0 };
  for (const [table, key] of ORDER) {
    const { error } = await admin().from(table).delete().not(key, "is", null);
    if (error) throw new Error(`wipe ${table}: ${error.message}`);
  }
  const w = generate();
  await insert("conferences", CONFERENCES.map((c) => ({ id: c.id, name: c.name })));
  await insert("schools", SCHOOLS.map((s) => ({ id: s.id, name: s.name, conf_id: s.conf, aliases: schoolAliases(s.name) })));
  await insert("athletes", w.athletes);
  await insert("events", w.events);
  await insert("source_records", w.records);
  await insert("links", w.links);
  await insert("review_items", w.reviews);
  await insert("truth_key", w.truth);
  await insert("stats", w.stats);
  await insert("provider_records", w.provider);
  await insert("seed_info", [{ version: WORLD_VERSION }]);
  return { seeded: true, ms: Date.now() - t };
}
