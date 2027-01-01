import type { Canonical } from '../match/types.js';
import { Unreadable } from '../match/types.js';
import { need, realDay } from './day.js';

export const source = { id: 'riverbend', name: 'Riverbend Clinic', format: 'its own flat JSON', idOf: (raw: any) => raw?.msg };

const day = (v: unknown, what: string) => {
  const m = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(need(v, what));
  if (!m) throw new Unreadable(`${what} is not written as month/day/year`);
  return realDay(m[3], m[1], m[2], what);
};

export function read(raw: any): Canonical {
  const messageId = need(raw?.msg, 'Message id');
  if (raw.type === 'patient') {
    return {
      kind: 'patient', messageId,
      patient: {
        source: source.id, localId: need(raw.chart_no, 'Chart number'), given: need(raw.first, 'First name'), middle: raw.mi,
        family: need(raw.last, 'Last name'), born: day(raw.dob, 'Birth date'), phone: raw.cell, street: raw.addr1, member: raw.plan_member,
      },
    };
  }
  if (raw.type === 'visit') {
    return {
      kind: 'visit', messageId,
      visit: {
        source: source.id, visitId: need(raw.visit_no, 'Visit number'), patientLocalId: need(raw.chart_no, 'Chart number'),
        day: day(raw.seen_on, 'Visit date'), reason: raw.why ?? 'Visit',
      },
    };
  }
  throw new Unreadable('Not a patient or a visit');
}
