import { Db } from "./sql.ts";

export const TODAY = process.env.DEMO_TODAY ?? "2026-12-21";
export const REGIONS = ["NYC", "NJ", "PHL", "BOS", "DC"] as const;
export const CATEGORIES = ["pantry", "produce", "dairy", "hygiene", "cleaning"] as const;
export type Region = (typeof REGIONS)[number];
export type Category = (typeof CATEGORIES)[number];

const MILES: Record<string, number> = { "NYC-NJ": 15, "NYC-PHL": 95, "NYC-BOS": 215, "NYC-DC": 225, "NJ-PHL": 80, "NJ-BOS": 230, "NJ-DC": 210, "PHL-BOS": 310, "PHL-DC": 140, "BOS-DC": 440 };
export const miles = (a: string, b: string) => (a === b ? 5 : (MILES[`${a}-${b}`] ?? MILES[`${b}-${a}`] ?? 500));
export const transitDays = (a: string, b: string) => Math.max(1, Math.ceil(miles(a, b) / 250));
export const addDays = (iso: string, n: number) => new Date(Date.parse(iso) + n * 86_400_000).toISOString().slice(0, 10);
export const daysBetween = (a: string, b: string) => Math.round((Date.parse(b) - Date.parse(a)) / 86_400_000);

const SCHEMA = `
create table charities (
  id text primary key,
  name text not null,
  region text not null,
  categories text not null,
  cold_storage integer not null,
  hazmat_ok integer not null default 0,
  tax_exempt_until text not null,
  max_pallets_per_week int not null check (max_pallets_per_week > 0),
  min_shelf_days int not null
);
create table needs (
  charity_id text not null references charities(id),
  category text not null,
  units_wanted int not null check (units_wanted >= 0),
  primary key (charity_id, category)
);
create table lots (
  id text primary key,
  donor text not null,
  item text not null,
  category text not null,
  units int not null check (units > 0),
  units_per_pallet int not null check (units_per_pallet > 0),
  remaining int not null check (remaining >= 0),
  unit_value_cents int not null,
  meals_per_unit real not null default 0,
  expires text not null,
  needs_cold integer not null,
  hazmat integer not null default 0,
  region text not null,
  check (remaining <= units)
);
create table allocations (
  id integer primary key autoincrement,
  lot_id text not null references lots(id),
  charity_id text not null references charities(id),
  units int not null check (units > 0),
  pallets int not null check (pallets > 0),
  delivery text not null,
  status text not null default 'approved' check (status in ('approved','in_transit','delivered')),
  note text not null default ''
);
create table audit (seq integer primary key autoincrement, actor text not null, event text not null, detail text not null);`;

const CHARITIES: [string, string, Region, string[], boolean, boolean, string, number, number][] = [
  ["c1", "Harbor Food Pantry", "NYC", ["pantry", "produce", "dairy"], true, false, "2027-06-30", 8, 3],
  ["c2", "Eastside Family Kitchen", "NYC", ["pantry", "produce"], false, false, "2027-03-31", 4, 5],
  ["c3", "Garden State Relief", "NJ", ["pantry", "dairy", "hygiene"], true, false, "2026-12-23", 10, 2],
  ["c4", "Liberty Shelter Network", "PHL", ["pantry", "hygiene", "cleaning"], false, true, "2027-09-30", 6, 30],
  ["c5", "Bay Community Fridge", "BOS", ["produce", "dairy", "pantry"], true, false, "2027-01-31", 3, 2],
  ["c6", "Capital Neighbors Aid", "DC", ["hygiene", "pantry"], false, false, "2026-11-30", 5, 30],
];
const NEEDS: [string, string, number][] = [
  ["c1", "dairy", 3000], ["c1", "produce", 1500], ["c1", "pantry", 6000],
  ["c2", "pantry", 4000], ["c2", "produce", 800],
  ["c3", "dairy", 2000], ["c3", "hygiene", 1500], ["c3", "pantry", 3000],
  ["c4", "pantry", 5000], ["c4", "hygiene", 1200], ["c4", "cleaning", 400],
  ["c5", "dairy", 1500], ["c5", "produce", 600], ["c5", "pantry", 1000],
  ["c6", "hygiene", 1000], ["c6", "pantry", 2000],
];
const LOTS: [string, string, string, string, number, number, number, number, string, boolean, boolean, Region][] = [
  ["L1", "Northline Foods", "Oat-milk cartons", "dairy", 4800, 480, 220, 2, "2026-12-30", true, false, "NJ"],
  ["L2", "Pioneer Grocers", "Canned beans", "pantry", 12000, 1000, 120, 2.5, "2027-08-01", false, false, "NYC"],
  ["L3", "Brightway Home", "Hand soap", "hygiene", 3000, 500, 300, 0, "2028-01-01", false, false, "NJ"],
  ["L4", "Fresh Crate Co", "Salad kits", "produce", 1800, 300, 350, 1.5, "2026-12-26", true, false, "NYC"],
  ["L5", "Brightway Home", "Floor cleaner concentrate", "cleaning", 600, 100, 400, 0, "2028-06-01", false, true, "NJ"],
  ["L6", "Northline Foods", "Yogurt cups", "dairy", 2400, 400, 90, 1, "2027-01-04", true, false, "NJ"],
  ["L7", "Pioneer Grocers", "Pasta", "pantry", 2000, 500, 150, 3, "2027-01-05", false, false, "NYC"],
];

export async function openDb(): Promise<Db> {
  const db = new Db();
  db.exec(SCHEMA);
  await seed(db);
  return db;
}

export async function seed(db: Db): Promise<void> {
  for (const c of CHARITIES) await db.query("insert into charities values ($1,$2,$3,$4,$5,$6,$7,$8,$9)", [c[0], c[1], c[2], c[3].join(","), c[4], c[5], c[6], c[7], c[8]]);
  for (const n of NEEDS) await db.query("insert into needs values ($1,$2,$3)", n);
  for (const l of LOTS) {
    const [id, donor, item, category, units, upp, value, meals, expires, cold, haz, region] = l;
    await db.query("insert into lots values ($1,$2,$3,$4,$5,$6,$5,$7,$8,$9,$10,$11,$12)", [id, donor, item, category, units, upp, value, meals, expires, cold, haz, region]);
  }
}

export async function reset(db: Db): Promise<void> {
  db.exec("delete from allocations; delete from audit; delete from needs; delete from lots; delete from charities; delete from sqlite_sequence");
  await seed(db);
}
