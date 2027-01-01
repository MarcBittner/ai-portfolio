import type { Canonical } from '../match/types.js';
import { Unreadable } from '../match/types.js';
import { need, realDay } from './day.js';

export const source = { id: 'northside', name: 'Northside Clinic', format: 'FHIR R4 JSON', idOf: (raw: any) => raw?.id };

const day = (v: unknown, what: string) => {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(need(v, what));
  if (!m) throw new Unreadable(`${what} is not a date`);
  return realDay(m[1], m[2], m[3], what);
};

export function read(raw: any): Canonical {
  const messageId = need(raw?.id, 'Message id');
  const r = raw?.entry?.[0]?.resource;
  if (r?.resourceType === 'Patient') {
    return {
      kind: 'patient', messageId,
      patient: {
        source: source.id, localId: need(r.id, 'Patient id'),
        given: need(r.name?.[0]?.given?.[0], 'First name'), middle: r.name[0].given[1],
        family: need(r.name[0].family, 'Last name'), born: day(r.birthDate, 'Birth date'),
        phone: r.telecom?.find((t: any) => t.system === 'phone')?.value,
        street: r.address?.[0]?.line?.[0],
        member: r.identifier?.find((i: any) => i.system === 'urn:example:member')?.value,
      },
    };
  }
  if (r?.resourceType === 'Encounter') {
    return {
      kind: 'visit', messageId,
      visit: {
        source: source.id, visitId: need(r.id, 'Visit id'),
        patientLocalId: need(r.subject?.reference, 'Patient reference').replace(/^Patient\//, ''),
        day: day(r.period?.start, 'Visit date'), reason: r.reasonCode?.[0]?.text ?? 'Visit',
      },
    };
  }
  throw new Unreadable('Not a patient or a visit');
}
