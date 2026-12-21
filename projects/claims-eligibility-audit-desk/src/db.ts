import { DatabaseSync } from "node:sqlite";

export const AUTH_CPTS = ["70553", "27447", "99223"];
const PLAN_TEXT = ["HMO Gold", "hmo gold ", "HMO-GOLD", "PPO Silver", "ppo  silver", "Medi-Cal Managed", "Medicare Advantage", "Medicare advantage"];
const TYPO_PLAN = "HMO Gld";
const CPTS = ["99213", "99214", "70553", "27447", "99223", "97110", "80053"];
const FIRST = ["Maria", "James", "Linh", "Carlos", "Aisha", "Robert", "Mei", "Daniel", "Priya", "Thomas", "Elena", "Samuel"];
const LAST = ["Alvarez", "Nguyen", "Okafor", "Hartman", "Reyes", "Chen", "Patel", "Brooks", "Kim", "Sandoval", "Moreau", "Tran"];

export function rng(seed: number): () => number {
  let s = seed >>> 0;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const SCHEMA = `
CREATE TABLE members (id INTEGER PRIMARY KEY, name TEXT NOT NULL, dob TEXT NOT NULL, plan_text TEXT NOT NULL);
CREATE TABLE eligibility (id INTEGER PRIMARY KEY, member_id INTEGER NOT NULL, start_date TEXT NOT NULL, end_date TEXT NOT NULL);
CREATE TABLE authorizations (id INTEGER PRIMARY KEY, member_id INTEGER NOT NULL, cpt TEXT NOT NULL, start_date TEXT NOT NULL, end_date TEXT NOT NULL);
CREATE TABLE claims (id INTEGER PRIMARY KEY, claim_ref TEXT NOT NULL, member_id INTEGER NOT NULL, dos TEXT NOT NULL, cpt TEXT NOT NULL,
  billed_cents INTEGER NOT NULL, allowed_cents INTEGER NOT NULL, paid_cents INTEGER NOT NULL);
CREATE TABLE audit (seq INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, actor TEXT NOT NULL, role TEXT NOT NULL, action TEXT NOT NULL,
  target TEXT NOT NULL, detail TEXT NOT NULL, prev_hash TEXT NOT NULL, hash TEXT NOT NULL);
CREATE TRIGGER audit_no_update BEFORE UPDATE ON audit BEGIN SELECT RAISE(ABORT, 'audit rows are append-only'); END;
CREATE TRIGGER audit_no_delete BEFORE DELETE ON audit BEGIN SELECT RAISE(ABORT, 'audit rows are append-only'); END;
CREATE INDEX claims_member ON claims(member_id, dos);
`;

export function seed(db: DatabaseSync, seedNo = 7): void {
  const r = rng(seedNo);
  const pick = <T>(a: T[]): T => a[Math.floor(r() * a.length)];
  const day = (n: number) => new Date(Date.UTC(2025, 0, 1) + n * 86400000).toISOString().slice(0, 10);
  const insM = db.prepare("INSERT INTO members (id,name,dob,plan_text) VALUES (?,?,?,?)");
  const insE = db.prepare("INSERT INTO eligibility (member_id,start_date,end_date) VALUES (?,?,?)");
  const insA = db.prepare("INSERT INTO authorizations (member_id,cpt,start_date,end_date) VALUES (?,?,?,?)");
  const insC = db.prepare("INSERT INTO claims (claim_ref,member_id,dos,cpt,billed_cents,allowed_cents,paid_cents) VALUES (?,?,?,?,?,?,?)");
  db.exec("BEGIN");
  for (let m = 1; m <= 120; m++) {
    const plan = m % 30 === 0 ? TYPO_PLAN : pick(PLAN_TEXT);
    insM.run(m, `${pick(FIRST)} ${pick(LAST)}`, `${1950 + Math.floor(r() * 55)}-0${1 + Math.floor(r() * 9)}-1${Math.floor(r() * 9)}`, plan);
    const start = Math.floor(r() * 120);
    const end = start + 200 + Math.floor(r() * 120);
    insE.run(m, day(start), day(end));
    if (r() < 0.6) insA.run(m, pick(AUTH_CPTS), day(start + 20), day(start + 150));
    const n = 2 + Math.floor(r() * 4);
    for (let i = 0; i < n; i++) {
      const dos = start + 5 + Math.floor(r() * 300);
      const cpt = pick(CPTS);
      const billed = 4000 + Math.floor(r() * 90000);
      const allowed = Math.floor(billed * (0.45 + r() * 0.3));
      const ref = `C${String(m).padStart(3, "0")}${i}`;
      insC.run(ref, m, day(dos), cpt, billed, allowed, r() < 0.04 ? allowed + 2500 : allowed);
      if (r() < 0.03) insC.run(`${ref}D`, m, day(dos), cpt, billed, allowed, allowed);
      if (r() < 0.02) insC.run(`${ref}X`, m, day(dos), cpt, billed, billed + 900, billed);
    }
  }
  db.exec("COMMIT");
}

export function openDb(): DatabaseSync {
  const db = new DatabaseSync(":memory:");
  db.exec(SCHEMA);
  seed(db);
  createViews(db);
  return db;
}

export function createViews(db: DatabaseSync, planFromId = false): void {
  db.exec("DROP VIEW IF EXISTS v_claims; DROP VIEW IF EXISTS v_eligibility_min; DROP VIEW IF EXISTS v_auth_min;");
  const plan = planFromId ? "(SELECT p.name FROM plans p WHERE p.id = m.plan_id)" : "m.plan_text";
  db.exec(`
CREATE VIEW v_claims AS
  SELECT c.claim_ref, 'M' || printf('%04d', c.member_id * 37 % 9973) AS member_ref, c.dos, c.cpt,
         c.billed_cents, c.allowed_cents, c.paid_cents, ${plan} AS plan
  FROM claims c JOIN members m ON m.id = c.member_id;
CREATE VIEW v_eligibility_min AS
  SELECT 'M' || printf('%04d', member_id * 37 % 9973) AS member_ref, start_date, end_date FROM eligibility;
CREATE VIEW v_auth_min AS
  SELECT 'M' || printf('%04d', member_id * 37 % 9973) AS member_ref, cpt, start_date, end_date FROM authorizations;
`);
}
