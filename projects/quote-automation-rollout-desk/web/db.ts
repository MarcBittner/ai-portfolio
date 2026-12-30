import type { PGlite } from "@electric-sql/pglite";
import type { Dataset } from "./data.ts";
import type { Decision } from "./rules.ts";

export const SCHEMA = `
create table customer (id text primary key, name text, tier text, export_licence boolean);
create table part (part text primary key, name text, unit_cost numeric, stock int, export_controlled boolean, needs_cert boolean, cert_on_file boolean);
create table rfq_line (id int primary key, customer text references customer, part text references part, qty int, last_price numeric, price_age_days int,
  buyer_action text, buyer_price numeric, buyer_note text, h_read numeric, h_price numeric, h_stock numeric, h_cert numeric, h_approve numeric);
create table decision (line int primary key references rfq_line, route text, price numeric, reason text, wrong text);
`;

async function insert(db: PGlite, table: string, rows: unknown[][]) {
  const n = rows[0].length;
  const values = rows.map((_, i) => `(${Array.from({ length: n }, (_, j) => `$${i * n + j + 1}`).join(",")})`);
  await db.query(`insert into ${table} values ${values.join(",")}`, rows.flat());
}

export async function load(db: PGlite, d: Dataset) {
  await db.exec(SCHEMA);
  await insert(db, "customer", d.customers.map((c) => [c.id, c.name, c.tier, c.exportLicence]));
  await insert(db, "part", d.parts.map((p) => [p.part, p.name, p.unitCost, p.stock, p.exportControlled, p.needsCert, p.certOnFile]));
  await insert(db, "rfq_line", d.lines.map((l) => [l.id, l.customer, l.part, l.qty, l.lastPrice, l.priceAgeDays, l.buyerAction, l.buyerPrice, l.buyerNote, l.hRead, l.hPrice, l.hStock, l.hCert, l.hApprove]));
}

export async function saveDecisions(db: PGlite, ds: Decision[]) {
  await db.exec("delete from decision");
  await insert(db, "decision", ds.map((d) => [d.line, d.route, d.price, d.reason, d.wrong]));
}

export const BREAKPOINTS = `select stage, round(avg(hours), 1)::float as avg_hours, count(*) filter (where hours > 8)::int as lines_over_a_shift
from rfq_line, lateral (values ('1 Read the request', h_read), ('2 Find a price', h_price), ('3 Check stock', h_stock),
  ('4 Find the certificate', h_cert), ('5 Wait for approval', h_approve)) as s(stage, hours)
group by stage order by stage`;

export const QUERIES: [string, string][] = [
  ["Where the hours go", BREAKPOINTS],
  ["Wrong auto quotes", `select l.id, c.name as customer, l.part, d.price as auto_price, l.buyer_price, d.wrong, l.buyer_note
from decision d join rfq_line l on l.id = d.line join customer c on c.id = l.customer
where d.wrong <> '' order by l.id limit 25`],
  ["Why lines reach a buyer", `select reason, count(*)::int as lines, round(avg(l.h_price), 1) as avg_hours_to_price
from decision d join rfq_line l on l.id = d.line where route = 'buyer' group by reason order by lines desc`],
  ["Certificates to chase first", `select p.part, p.name, count(*)::int as lines_waiting
from rfq_line l join part p using (part) where p.needs_cert and not p.cert_on_file group by p.part, p.name order by lines_waiting desc`],
];
