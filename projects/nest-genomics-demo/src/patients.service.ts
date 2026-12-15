import { Injectable } from '@nestjs/common';
import { DbService } from './db';
import { DomainError } from './errors';

const map = (p: any) => ({
  id: p.id,
  name: p.name,
  age: p.age,
  sex: p.sex,
  reasons: p.reasons,
  consentedAt: p.consented_at ? p.consented_at.toISOString() : null,
  consentedBy: p.consented_by,
  orderId: p.order_id ?? null,
});

@Injectable()
export class PatientsService {
  constructor(private readonly db: DbService) {}

  async list(sid: string, consentedOnly = false) {
    const rows = await this.db.q(
      `SELECT p.*, (SELECT o.id FROM orders o WHERE o.sid=p.sid AND o.patient_id=p.id ORDER BY o.created_at DESC LIMIT 1) AS order_id
       FROM patients p WHERE p.sid=$1 AND ($2::boolean IS FALSE OR p.consented_at IS NOT NULL) ORDER BY p.id`,
      [sid, consentedOnly],
    );
    return rows.map(map);
  }

  async get(sid: string, id: string) {
    const rows = await this.db.q(
      `SELECT p.*, (SELECT o.id FROM orders o WHERE o.sid=p.sid AND o.patient_id=p.id ORDER BY o.created_at DESC LIMIT 1) AS order_id
       FROM patients p WHERE p.sid=$1 AND p.id=$2`,
      [sid, id],
    );
    if (!rows.length) throw new DomainError('NOT_FOUND', `patient ${id} not found`);
    return map(rows[0]);
  }
}
