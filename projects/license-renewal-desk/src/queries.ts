import type { Db } from "./db.js";

export type QueueRow = {
  id: number; license_no: string; holder: string; license_type: string;
  ce_hours: number; fee_cents: number; status: string; reason: string; last_note: string;
};

const COLUMNS = "r.id, r.license_no, r.holder, r.license_type, r.ce_hours, r.fee_cents, r.status, r.reason";

export async function queueOneQuery(db: Db, includeApproved: boolean): Promise<{ rows: QueueRow[]; statements: number }> {
  const { rows } = await db.query<QueueRow>(
    `SELECT ${COLUMNS}, COALESCE(e.note, '') AS last_note
       FROM renewals r
       LEFT JOIN LATERAL (SELECT note FROM renewal_events WHERE renewal_id = r.id ORDER BY id DESC LIMIT 1) e ON true
      WHERE $1 OR r.status <> 'approved'
      ORDER BY r.id`,
    [includeApproved],
  );
  return { rows, statements: 1 };
}

// The slow version the screen's speed check compares against.
export async function queueRowByRow(db: Db, includeApproved: boolean): Promise<{ rows: QueueRow[]; statements: number }> {
  const { rows } = await db.query<QueueRow>(
    `SELECT ${COLUMNS} FROM renewals r WHERE $1 OR r.status <> 'approved' ORDER BY r.id`,
    [includeApproved],
  );
  for (const row of rows) {
    const event = await db.query<{ note: string }>(
      "SELECT note FROM renewal_events WHERE renewal_id = $1 ORDER BY id DESC LIMIT 1",
      [row.id],
    );
    row.last_note = event.rows[0]?.note ?? "";
  }
  return { rows, statements: rows.length + 1 };
}
