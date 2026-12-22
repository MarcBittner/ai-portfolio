import { asOperator, asUser } from "./db";

export type Seat = { id: string; name: string; kind: "brand" | "counsel" | "candidate"; state: string | null; brand: string | null };
export type Doc = { id: string; brand_id: string; brand: string; title: string; status: "draft" | "published"; published_at: Date | null };
export type Note = { id: string; item_id: string; audience: string; body: string; author: string | null };
export type Item = { id: string; number: number; title: string; body: string; status: string };
export type Delivery = { id: string; candidate_id: string; candidate: string; delivered_at: Date; received_at: Date | null };

export const COUNSEL = "20000000-0000-0000-0000-000000000002";
export const OWNER = "20000000-0000-0000-0000-000000000001";
export const WAIT_DAYS = 14;

export function seats() {
  return asOperator<Seat>(`
    select u.id, u.name, u.kind, u.state,
      case when u.kind = 'brand' then (select b.name from app.memberships m join app.brands b on b.id = m.brand_id where m.user_id = u.id limit 1) end as brand
    from app.users u
    order by u.id::text like '20000000%' desc, array_position(array['counsel','brand','candidate'], u.kind),
      case when u.id::text like '20000000%' then u.id::text end,
      (select max(b.created_at) from app.memberships m join app.brands b on b.id = m.brand_id where m.user_id = u.id) desc, u.name
    limit 12`);
}

export function seatLabel(s: Seat) {
  if (s.kind === "counsel") return `${s.name}, franchise counsel`;
  if (s.kind === "candidate") return `${s.name}, candidate in ${s.state}`;
  return `${s.name}, owner of ${s.brand}`;
}

export function view(userId: string, wanted?: string) {
  return asUser(userId, async (db) => {
    const docs = (await db.query<Doc>(
      `select d.*, b.name as brand from app.documents d join app.brands b on b.id = d.brand_id
       order by b.created_at, b.name, d.title desc`)).rows;
    const doc = docs.find((d) => d.id === wanted) ?? docs[0];
    if (!doc) return { docs, doc: null, items: [], notes: [], addenda: [], deliveries: [] };
    const items = (await db.query<Item>("select * from app.items where document_id = $1 order by number", [doc.id])).rows;
    const notes = (await db.query<Note>(
      `select n.*, u.name as author from app.notes n left join app.users u on u.id = n.author_id
       where n.item_id = any($1) order by n.created_at, n.audience`, [items.map((i) => i.id)])).rows;
    const addenda = (await db.query<{ id: string; state: string; body: string }>(
      "select * from app.addenda where document_id = $1 order by state", [doc.id])).rows;
    const deliveries = (await db.query<Delivery>(
      `select d.*, u.name as candidate from app.deliveries d left join app.users u on u.id = d.candidate_id
       where d.document_id = $1 order by u.name`, [doc.id])).rows;
    return { docs, doc, items, notes, addenda, deliveries };
  });
}

export type Matrix = { columns: string[]; rows: { label: string; cells: boolean[] }[] };

/** Who can read which row of one document, found by querying as each person rather than by restating the rules. */
export async function matrix(docId: string, people: Seat[]): Promise<Matrix | null> {
  const rows = await asOperator<{ id: string; label: string }>(
    `select id, label from (
       select i.id, 1 as k, i.number as n, 'Item ' || i.number || ': ' || i.title as label from app.items i where i.document_id = $1
       union all select a.id, 2, 0, a.state || ' addendum' from app.addenda a where a.document_id = $1
       union all select n.id, 3, i.number, case n.audience when 'counsel_only' then 'Counsel-only note on Item ' else 'Note on Item ' end || i.number
         from app.notes n join app.items i on i.id = n.item_id where i.document_id = $1
     ) x order by k, n, label`, [docId]);
  if (!rows.length) return null;
  const seen = await Promise.all(people.map((p) => asUser(p.id, async (db) => {
    const got = await db.query<{ id: string }>(
      `select id from app.items where document_id = $1
       union all select id from app.addenda where document_id = $1
       union all select n.id from app.notes n join app.items i on i.id = n.item_id where i.document_id = $1`, [docId]);
    return new Set(got.rows.map((r) => r.id));
  })));
  const column = (p: Seat) => (p.kind === "counsel" ? "Counsel" : p.kind === "brand" ? `${p.brand}` : `Candidate, ${p.state}`);
  return { columns: people.map(column), rows: rows.map((r) => ({ label: r.label, cells: seen.map((s) => s.has(r.id)) })) };
}

async function track(db: Parameters<Parameters<typeof asUser>[1]>[0], userId: string, itemId: string, name: string) {
  await db.query(
    `insert into app.events (brand_id, actor_id, name, detail)
     select d.brand_id, $1, $3, 'Item ' || i.number from app.items i join app.documents d on d.id = i.document_id where i.id = $2`,
    [userId, itemId, name]);
}

function one(count: number | null) {
  if (!count) throw new Error("Row-level security: your seat cannot change that row. 0 rows changed.");
}

export function sendToCounsel(userId: string, itemId: string) {
  return asUser(userId, async (db) => {
    one((await db.query("update app.items set status = 'in_review' where id = $1", [itemId])).rowCount);
    await track(db, userId, itemId, "sent_to_counsel");
  });
}

export function saveText(userId: string, itemId: string, body: string) {
  return asUser(userId, async (db) => {
    one((await db.query("update app.items set body = $2 where id = $1", [itemId, body.trim().slice(0, 4000)])).rowCount);
  });
}

export function decide(userId: string, itemId: string, approve: boolean, note: string) {
  return asUser(userId, async (db) => {
    if (!approve && !note.trim()) throw new Error("Write a note to the brand before asking for changes.");
    one((await db.query("update app.items set status = $2 where id = $1", [itemId, approve ? "approved" : "changes_requested"])).rowCount);
    if (note.trim()) await addNote(db, userId, itemId, "brand_and_counsel", note);
    await track(db, userId, itemId, approve ? "first_item_approved" : "changes_requested");
  });
}

async function addNote(db: Parameters<Parameters<typeof asUser>[1]>[0], userId: string, itemId: string, audience: string, body: string) {
  await db.query("insert into app.notes (item_id, author_id, audience, body) values ($1, $2, $3, $4)", [itemId, userId, audience, body.trim().slice(0, 2000)]);
}

export function publish(userId: string, docId: string) {
  return asUser(userId, async (db) => {
    const done = await db.query("update app.documents set status = 'published' where id = $1 returning brand_id", [docId]);
    one(done.rowCount);
    await db.query("insert into app.events (brand_id, actor_id, name) values ($1, $2, 'published')", [done.rows[0].brand_id, userId]);
  });
}

export function deliver(userId: string, docId: string, candidateId: string) {
  return asUser(userId, async (db) => {
    await db.query("insert into app.deliveries (document_id, candidate_id) values ($1, $2) on conflict do nothing", [docId, candidateId]);
  });
}

export function acknowledge(userId: string, deliveryId: string) {
  return asUser(userId, async (db) => {
    one((await db.query("update app.deliveries set received_at = now() where id = $1", [deliveryId])).rowCount);
  });
}

export function earliestSigning(received: Date) {
  // 16 CFR 436.2(a): 14 calendar days must pass in full before signing or payment.
  return new Date(received.getTime() + (WAIT_DAYS + 1) * 86_400_000);
}

/** Attempts a read and a write that this seat may not be entitled to, and reports what the database did. */
export async function probe(userId: string) {
  const target = "40000000-0000-0000-0000-000000000019";
  const results: string[] = [];
  const read = await asUser(userId, async (db) => (await db.query("select 1 from app.notes where item_id = $1 and audience = 'counsel_only'", [target])).rowCount);
  results.push(`Read the counsel-only note on Item 19: ${read} row${read === 1 ? "" : "s"} returned.`);
  try {
    await asUser(userId, async (db) => {
      one((await db.query("update app.items set status = 'approved' where id = $1", [target])).rowCount);
      throw new Error("Allowed. Rolled back, this was only a test.");
    });
  } catch (error) {
    results.push(`Approve Item 19: ${(error as Error).message}`);
  }
  return results;
}

export type Funnel = { brand: string; signed_up: Date; draft: number | null; counsel: number | null; approved: number | null; published: number | null };

export function funnel() {
  const hours = (name: string) => `round(extract(epoch from min(e.at) filter (where e.name = '${name}') - min(e.at) filter (where e.name = 'signed_up')) / 3600.0, 1)::float8`;
  return asOperator<Funnel>(
    `select b.name as brand, b.created_at as signed_up, ${hours("first_draft_ready")} as draft, ${hours("sent_to_counsel")} as counsel,
       ${hours("first_item_approved")} as approved, ${hours("published")} as published
     from app.brands b join app.events e on e.brand_id = b.id group by b.id order by b.created_at desc limit 30`);
}

export function signUp(brand: string, owner: string, fee: number, royalty: number, low: number, high: number) {
  return asUser(null, async (db) => {
    if (brand.trim().length < 2) throw new Error("Enter a brand name.");
    try {
      const made = await db.query("select app.sign_up_brand($1, $2, $3, $4, $5, $6) as id", [brand, owner, fee, royalty, low, high]);
      return made.rows[0].id as string;
    } catch (error) {
      if ((error as { code?: string }).code === "23505") throw new Error("That brand name is taken.");
      throw error;
    }
  });
}
