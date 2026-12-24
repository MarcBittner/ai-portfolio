import mysql, { type Pool, type ResultSetHeader, type RowDataPacket } from "mysql2/promise";
import type { AuditRow, Checkin, Patient, Store } from "./store.js";

export const SCHEMA = [
  `CREATE TABLE IF NOT EXISTS patients (
     id VARCHAR(8) PRIMARY KEY,
     name VARCHAR(80) NOT NULL,
     region ENUM('US','UK') NOT NULL,
     clinic VARCHAR(80) NOT NULL,
     treatment VARCHAR(80) NOT NULL,
     caregiver VARCHAR(80) NOT NULL,
     share_symptoms BOOLEAN NOT NULL,
     share_appointments BOOLEAN NOT NULL,
     next_appointment DATETIME NOT NULL
   )`,
  `CREATE TABLE IF NOT EXISTS checkins (
     id INT AUTO_INCREMENT PRIMARY KEY,
     patient_id VARCHAR(8) NOT NULL,
     created_at DATETIME(3) NOT NULL,
     temperature DECIMAL(3,1) NOT NULL,
     grades JSON NOT NULL,
     level ENUM('red','amber','green') NOT NULL,
     reasons JSON NOT NULL,
     reviewed_at DATETIME(3) NULL,
     reviewed_by VARCHAR(80) NULL,
     review_note VARCHAR(300) NULL,
     KEY by_patient (patient_id, created_at),
     FOREIGN KEY (patient_id) REFERENCES patients (id)
   )`,
  `CREATE TABLE IF NOT EXISTS audit (
     id INT AUTO_INCREMENT PRIMARY KEY,
     at DATETIME(3) NOT NULL,
     actor VARCHAR(80) NOT NULL,
     location ENUM('US','UK') NOT NULL,
     patient_id VARCHAR(8) NOT NULL,
     action VARCHAR(40) NOT NULL,
     allowed BOOLEAN NOT NULL
   )`,
];

const toDb = (iso: string) => iso.replace("T", " ").replace("Z", "");
const fromDb = (v: unknown) => (v ? `${String(v).replace(" ", "T")}Z` : null);
const json = (v: unknown) => (typeof v === "string" ? JSON.parse(v) : v);
const MAX_ROWS = 300;

const patient = (r: RowDataPacket): Patient => ({
  id: r.id,
  name: r.name,
  region: r.region,
  clinic: r.clinic,
  treatment: r.treatment,
  caregiver: r.caregiver,
  shareSymptoms: Boolean(r.share_symptoms),
  shareAppointments: Boolean(r.share_appointments),
  nextAppointment: fromDb(r.next_appointment)!,
});

const checkin = (r: RowDataPacket): Checkin => ({
  id: r.id,
  patientId: r.patient_id,
  createdAt: fromDb(r.created_at)!,
  temperature: Number(r.temperature),
  grades: json(r.grades),
  level: r.level,
  reasons: json(r.reasons),
  reviewedAt: fromDb(r.reviewed_at),
  reviewedBy: r.reviewed_by,
  reviewNote: r.review_note,
});

export class MySqlStore implements Store {
  private pool: Pool;

  constructor(url: string) {
    this.pool = mysql.createPool({ uri: url, connectionLimit: 5, dateStrings: true, timezone: "Z" });
  }

  async migrate() {
    for (const sql of SCHEMA) await this.pool.query(sql);
  }
  async close() {
    await this.pool.end();
  }
  private async rows(sql: string, args: unknown[] = []) {
    const [rows] = await this.pool.query<RowDataPacket[]>(sql, args);
    return rows;
  }
  async patients() {
    return (await this.rows("SELECT * FROM patients ORDER BY id")).map(patient);
  }
  async patient(id: string) {
    return (await this.rows("SELECT * FROM patients WHERE id = ?", [id])).map(patient)[0];
  }
  async checkins(patientId?: string) {
    const rows = patientId
      ? await this.rows("SELECT * FROM checkins WHERE patient_id = ? ORDER BY created_at, id", [patientId])
      : await this.rows("SELECT * FROM checkins ORDER BY created_at, id");
    return rows.map(checkin);
  }
  async checkin(id: number) {
    return (await this.rows("SELECT * FROM checkins WHERE id = ?", [id])).map(checkin)[0];
  }
  async addCheckin(c: Omit<Checkin, "id">) {
    const [res] = await this.pool.query<ResultSetHeader>(
      `INSERT INTO checkins (patient_id, created_at, temperature, grades, level, reasons, reviewed_at, reviewed_by, review_note)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`,
      [c.patientId, toDb(c.createdAt), c.temperature, JSON.stringify(c.grades), c.level, JSON.stringify(c.reasons),
        c.reviewedAt ? toDb(c.reviewedAt) : null, c.reviewedBy, c.reviewNote],
    );
    await this.pool.query("DELETE FROM checkins WHERE id <= ?", [res.insertId - MAX_ROWS]);
    return { ...c, id: res.insertId };
  }
  async markReviewed(id: number, by: string, note: string, at: string) {
    const [res] = await this.pool.query<ResultSetHeader>(
      "UPDATE checkins SET reviewed_at = ?, reviewed_by = ?, review_note = ? WHERE id = ? AND reviewed_at IS NULL",
      [toDb(at), by, note, id],
    );
    return res.affectedRows === 1;
  }
  async setSharing(id: string, symptoms: boolean, appointments: boolean) {
    await this.pool.query("UPDATE patients SET share_symptoms = ?, share_appointments = ? WHERE id = ?", [symptoms, appointments, id]);
  }
  async audit(limit: number) {
    return (await this.rows("SELECT * FROM audit ORDER BY id DESC LIMIT ?", [limit])).map(
      (r): AuditRow => ({ id: r.id, at: fromDb(r.at)!, actor: r.actor, location: r.location, patientId: r.patient_id, action: r.action, allowed: Boolean(r.allowed) }),
    );
  }
  async addAudit(a: Omit<AuditRow, "id">) {
    const [res] = await this.pool.query<ResultSetHeader>(
      "INSERT INTO audit (at, actor, location, patient_id, action, allowed) VALUES (?, ?, ?, ?, ?, ?)",
      [toDb(a.at), a.actor, a.location, a.patientId, a.action, a.allowed],
    );
    await this.pool.query("DELETE FROM audit WHERE id <= ?", [res.insertId - MAX_ROWS]);
  }
  async reset(patients: Patient[], checkins: Omit<Checkin, "id">[]) {
    for (const t of ["checkins", "audit", "patients"]) await this.pool.query(`DELETE FROM ${t}`);
    for (const p of patients) {
      await this.pool.query("INSERT INTO patients VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", [
        p.id, p.name, p.region, p.clinic, p.treatment, p.caregiver, p.shareSymptoms, p.shareAppointments, toDb(p.nextAppointment),
      ]);
    }
    for (const c of checkins) await this.addCheckin(c);
  }
}
