import pg from "pg";

export type Db = pg.Pool;

const SCHEMA = `
DROP TABLE IF EXISTS renewal_events, integration_calls, finance_charges, renewals, board_licenses;
CREATE TABLE board_licenses (license_no text PRIMARY KEY, holder text NOT NULL, standing text NOT NULL);
CREATE TABLE renewals (
  id serial PRIMARY KEY,
  license_no text NOT NULL,
  holder text NOT NULL,
  license_type text NOT NULL,
  email text NOT NULL,
  ce_hours int NOT NULL,
  fee_cents int NOT NULL,
  status text NOT NULL CHECK (status IN ('received','needs_fix','verified','approving','approved')),
  reason text NOT NULL DEFAULT ''
);
CREATE UNIQUE INDEX one_open_renewal_per_license ON renewals (license_no) WHERE status <> 'approved';
CREATE TABLE renewal_events (id serial PRIMARY KEY, renewal_id int NOT NULL REFERENCES renewals(id), note text NOT NULL);
CREATE INDEX renewal_events_latest ON renewal_events (renewal_id, id DESC);
CREATE TABLE finance_charges (id serial PRIMARY KEY, renewal_id int NOT NULL, amount_cents int NOT NULL, idempotency_key text UNIQUE);
CREATE TABLE integration_calls (id serial PRIMARY KEY, renewal_id int NOT NULL, system text NOT NULL, attempt int NOT NULL, outcome text NOT NULL);
`;

export const LICENSE_TYPES = {
  "Registered Nurse": { feeCents: 15000, ceHours: 24 },
  "Licensed Practical Nurse": { feeCents: 11000, ceHours: 24 },
  "Emergency Medical Technician": { feeCents: 6000, ceHours: 40 },
  "Food Establishment Inspector": { feeCents: 8500, ceHours: 12 },
} as const;
export type LicenseType = keyof typeof LICENSE_TYPES;

const OPEN: [string, string, LicenseType, number, string][] = [
  ["RN-104233", "Dana Whitfield", "Registered Nurse", 30, "active"],
  ["RN-118907", "Marcus Ibarra", "Registered Nurse", 18, "active"],
  ["LPN-55120", "Priya Raman", "Licensed Practical Nurse", 26, "active"],
  ["EMT-20981", "Theo Lindqvist", "Emergency Medical Technician", 44, "suspended"],
  ["FEI-00412", "Ana Sorensen", "Food Establishment Inspector", 14, "active"],
];

const HISTORY = 240;

export async function seed(pool: Db): Promise<void> {
  const db = await pool.connect();
  try {
    await db.query("BEGIN");
    await db.query("SELECT pg_advisory_xact_lock(1)");
    await load(db);
    await db.query("COMMIT");
  } catch (err) {
    await db.query("ROLLBACK");
    throw err;
  } finally {
    db.release();
  }
}

async function load(db: pg.PoolClient): Promise<void> {
  await db.query(SCHEMA);
  for (const [licenseNo, holder, type, ceHours, standing] of OPEN) {
    await db.query("INSERT INTO board_licenses VALUES ($1,$2,$3)", [licenseNo, holder, standing]);
    const email = `${holder.toLowerCase().replace(/ /g, ".")}@example.org`;
    const { rows } = await db.query<{ id: number }>(
      "INSERT INTO renewals (license_no, holder, license_type, email, ce_hours, fee_cents, status) VALUES ($1,$2,$3,$4,$5,$6,'received') RETURNING id",
      [licenseNo, holder, type, email, ceHours, LICENSE_TYPES[type].feeCents],
    );
    await db.query("INSERT INTO renewal_events (renewal_id, note) VALUES ($1, 'Keyed in from a mailed form')", [rows[0]!.id]);
  }
  await db.query(`
    INSERT INTO board_licenses VALUES ('RN-130555', 'Jordan Okafor', 'active');
    INSERT INTO renewals (license_no, holder, license_type, email, ce_hours, fee_cents, status)
      SELECT 'RN-' || (200000 + n), 'Past licensee ' || n, 'Registered Nurse', 'past' || n || '@example.org', 24, 15000, 'approved'
      FROM generate_series(1, ${HISTORY}) n;
    INSERT INTO renewal_events (renewal_id, note)
      SELECT r.id, step FROM renewals r, unnest(ARRAY['Received','License checked','Fee charged','Approved']) step WHERE r.status = 'approved';
    INSERT INTO finance_charges (renewal_id, amount_cents, idempotency_key)
      SELECT id, fee_cents, 'renewal-' || id FROM renewals WHERE status = 'approved';
  `);
}

export async function openDb(connectionString = process.env.DATABASE_URL): Promise<Db> {
  const db = new pg.Pool({ connectionString, max: 5 });
  await seed(db);
  return db;
}
