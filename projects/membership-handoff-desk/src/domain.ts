export const TODAY = '2027-03-01';

export type Destination = 'membership' | 'crm' | 'email' | 'data';
export const DESTINATIONS: Destination[] = ['membership', 'crm', 'email', 'data'];
export const DESTINATION_NAMES: Record<Destination, string> = {
  membership: 'Member system', crm: 'CRM', email: 'Marketing email', data: 'Data platform',
};

export type EventType = 'lead.captured' | 'order.paid' | 'exam.passed' | 'renewal.paid';
export const SOURCES: Record<EventType, string> = {
  'lead.captured': 'Website', 'order.paid': 'Online store', 'exam.passed': 'Exam platform', 'renewal.paid': 'Online store',
};
export const ROUTES: Record<EventType, Destination[]> = {
  'lead.captured': ['crm', 'email', 'data'],
  'order.paid': ['membership', 'crm', 'email', 'data'],
  'exam.passed': ['membership', 'crm', 'data'],
  'renewal.paid': ['membership', 'crm', 'email', 'data'],
};

export interface SourceEvent { id: string; type: EventType; member: string; at: string }

export interface Member {
  id: string;
  track: string;
  lead: boolean;
  expires: string | null;
  credential: boolean;
  refundDue: boolean;
}

export interface Rules {
  reminderDays: number[];
  graceDays: number;
  credentialDiscountPct: number;
  lapsedExam: 'ask' | 'certify' | 'require_renewal';
  doubleRenewal: 'ask' | 'extend' | 'refund';
}

export const DEFAULT_RULES: Rules = {
  reminderDays: [60, 30, 7], graceDays: 30, credentialDiscountPct: 0, lapsedExam: 'ask', doubleRenewal: 'ask',
};

export const DUES = 210;

export function addDays(date: string, days: number): string {
  return new Date(Date.parse(date) + days * 86_400_000).toISOString().slice(0, 10);
}
export function daysUntil(date: string, from = TODAY): number {
  return Math.round((Date.parse(date) - Date.parse(from)) / 86_400_000);
}

export function seedMembers(): Member[] {
  const m = (id: string, track: string, days: number, credential: boolean): Member =>
    ({ id, track, lead: false, expires: addDays(TODAY, days), credential, refundDue: false });
  return [
    m('M-1001', 'Outpatient coding', 75, true),
    m('M-1002', 'Medical billing', 12, false),
    m('M-1003', 'Auditing', 41, true),
    m('M-1004', 'Practice management', 360, true),
    m('M-1005', 'Outpatient coding', 6, false),
    m('M-1006', 'Medical billing', -18, true),
    m('M-1007', 'Inpatient coding', -52, false),
    m('M-1008', 'Auditing', 88, false),
  ];
}
