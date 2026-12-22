import { TYPES, periodStart } from './pay.js';
import { USERS } from './auth.js';

const MEMBERS = [
  ['M-2041', 'Jordan Avery', '3rd Signal Company', 342000, 165000, 0],
  ['M-2057', 'Priya Natarajan', '3rd Signal Company', 418000, 189000, 0],
  ['M-2063', 'Luis Carranza', 'Medical Detachment', 305000, 142000, 0],
  ['M-2078', 'Hannah Boateng', 'Medical Detachment', 489000, 201000, 22500],
  ['M-2084', 'Wei Zhang', 'Logistics Battalion', 376000, 174000, 0],
  ['M-2090', 'Marisol Reyes', 'Logistics Battalion', 291000, 138000, 0],
  ['M-2102', 'Tobias Lindqvist', 'Engineer Company', 332000, 156000, 0],
];

const ACTIONS = [
  ['PA-1001', 'M-2057', 'promotion', 'submitted', 452000, -2, 16, true, USERS.clerk.name],
  ['PA-1002', 'M-2063', 'housing', 'submitted', 171000, -1, 1, true, USERS.clerk.name],
  ['PA-1003', 'M-2041', 'promotion', 'draft', 381000, -1, 11, false, null],
  ['PA-1004', 'M-2084', 'special', 'submitted', 30000, 0, 6, true, USERS.approver.name],
  ['PA-1005', 'M-2090', 'housing', 'returned', 159000, 0, 1, false, null],
  ['PA-1006', 'M-2078', 'special', 'approved', 37500, -1, 21, true, USERS.clerk.name],
];

export function monthDay(period, monthOffset, day) {
  const [y, m] = period.split('-').map(Number);
  return new Date(Date.UTC(y, m - 1 + monthOffset, day)).toISOString().slice(0, 10);
}

export async function seed(db, today) {
  const period = periodStart(today);
  await db.tx(async (q) => {
    await q('DELETE FROM history');
    await q('DELETE FROM pay_runs');
    await q('DELETE FROM actions');
    await q('DELETE FROM members');
    for (const member of MEMBERS) {
      await q('INSERT INTO members VALUES ($1,$2,$3,$4,$5,$6)', member);
    }
    for (const [id, memberId, type, status, newCents, month, day, hasDocument, submittedBy] of ACTIONS) {
      const column = TYPES[type].column;
      await q(
        `INSERT INTO actions (id, member_id, type, status, old_cents, new_cents, effective, document, submitted_by)
         SELECT $1, id, $3, $4, ${column}, $5, $6, $7, $8 FROM members WHERE id = $2`,
        [id, memberId, type, status, newCents, monthDay(period, month, day), hasDocument ? TYPES[type].document : null, submittedBy],
      );
      const events = [[USERS.clerk.name, 'Created']];
      if (submittedBy) events.push([submittedBy, 'Submitted for approval']);
      if (status === 'returned') events.push([USERS.approver.name, 'Returned: the lease is not attached']);
      if (status === 'approved') events.push([USERS.approver.name, 'Approved']);
      for (const [actor, event] of events) {
        await q('INSERT INTO history (action_id, actor, event) VALUES ($1,$2,$3)', [id, actor, event]);
      }
    }
  });
}
