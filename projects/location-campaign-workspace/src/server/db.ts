import Database from "better-sqlite3";

export type Db = Database.Database;

export const DAYS = 30;
export const DEVICES = 20000;

const PLACES: [string, string, "yours" | "competitor", string, number][] = [
  ["y1", "Harbor Burger, Riverside", "yours", "Riverside", 1.0],
  ["y2", "Harbor Burger, Old Town", "yours", "Old Town", 0.8],
  ["y3", "Harbor Burger, Airport Road", "yours", "Airport Road", 0.55],
  ["c1", "Patty Yard, Riverside", "competitor", "Riverside", 1.2],
  ["c2", "Patty Yard, Old Town", "competitor", "Old Town", 0.9],
  ["c3", "Stack House, Airport Road", "competitor", "Airport Road", 0.7],
];

export function random(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function openDb(path = ":memory:"): Db {
  const db = new Database(path);
  db.exec(`
    CREATE TABLE places (id TEXT PRIMARY KEY, name TEXT NOT NULL, brand TEXT NOT NULL, area TEXT NOT NULL);
    CREATE TABLE stays (device INTEGER NOT NULL, place_id TEXT NOT NULL REFERENCES places(id), day INTEGER NOT NULL, dwell INTEGER NOT NULL);
    CREATE TABLE audiences (id TEXT PRIMARY KEY, name TEXT NOT NULL, spec TEXT NOT NULL);
    CREATE TABLE members (audience_id TEXT NOT NULL, device INTEGER NOT NULL, PRIMARY KEY (audience_id, device));
    CREATE TABLE campaigns (id TEXT PRIMARY KEY, audience_id TEXT NOT NULL, name TEXT NOT NULL, budget REAL NOT NULL, holdout_percent INTEGER NOT NULL);
  `);
  seed(db);
  db.exec("CREATE INDEX stays_place ON stays (place_id, device, day)");
  return db;
}

function seed(db: Db): void {
  const rnd = random(20261221);
  const place = db.prepare("INSERT INTO places VALUES (?,?,?,?)");
  const stay = db.prepare("INSERT INTO stays VALUES (?,?,?,?)");
  db.transaction(() => {
    for (const [id, name, brand, area] of PLACES) place.run(id, name, brand, area);
    for (let device = 1; device <= DEVICES; device++) {
      const home = Math.floor(rnd() * 3);
      for (let i = 0; i < PLACES.length; i++) {
        const [id, , , , pull] = PLACES[i];
        const near = i % 3 === home;
        if (rnd() > (near ? 0.3 : 0.05) * pull) continue;
        const times = 1 + Math.floor(rnd() * rnd() * 7);
        for (let n = 0; n < times; n++) {
          const day = 1 + Math.floor(rnd() * DAYS);
          const passing = rnd() < 0.3;
          const dwell = passing ? Math.floor(rnd() * 5) : 5 + Math.floor(rnd() * 35);
          stay.run(device, id, day, dwell);
          if (rnd() < 0.15) stay.run(device, id, day, 5 + Math.floor(rnd() * 10));
        }
      }
    }
  })();
}
