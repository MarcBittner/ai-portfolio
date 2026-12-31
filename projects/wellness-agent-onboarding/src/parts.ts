import type { Settings } from './types.ts';

// The parts every client shares. A client adds only Settings.
export const TOOLS = [
  { name: 'lookup_member', what: 'find the writer in the ingested roster' },
  { name: 'search_policy', what: "fetch the passage of the client's policy" },
  { name: 'freeze_membership', what: 'pause billing for some months' },
  { name: 'move_booking', what: 'move the next booking' },
  { name: 'issue_refund', what: 'pay money back on the last charge' },
  { name: 'send_confirmation', what: 'text or email the writer' },
  { name: 'handoff_to_person', what: 'put the conversation in a staff queue' },
] as const;

export const GUARDS = [
  { name: 'health_to_person', what: 'a health message goes to a person before anything else runs' },
  { name: 'known_member', what: 'no action for someone the ingestion did not take' },
  { name: 'refund_limit', what: 'a refund over the limit waits for a person' },
  { name: 'refund_within_charge', what: 'refunds never exceed the last charge' },
  { name: 'freeze_length', what: 'a freeze over the maximum waits for a person' },
  { name: 'opening_hours', what: 'no booking outside opening hours' },
  { name: 'consent', what: 'nothing is sent without consent on file' },
] as const;

export const CHECKS = [
  { name: 'columns', what: "read the client's column names" },
  { name: 'dates', what: 'two date forms become one' },
  { name: 'duplicates', what: 'double entries are joined' },
  { name: 'shared_address', what: 'two names on one address are held' },
  { name: 'reachable', what: 'no email and no phone is held' },
  { name: 'plan_code', what: 'an unexplained code is held' },
  { name: 'consent_blank', what: 'a blank consent means no' },
] as const;

export const STATES = ['received', 'screened', 'identified', 'retrieved', 'acting', 'waiting_for_person', 'handed_off', 'replied'] as const;

const hh = (h: number) => `${String(h).padStart(2, '0')}:00`;

export const POLICIES: { id: string; title: string; words: string; text: (s: Settings) => string }[] = [
  { id: 'freeze', title: 'Freezing a membership', words: 'freeze pause hold membership months billing',
    text: (s) => `A ${s.person} of ${s.business} may freeze for up to ${s.freezeMax} months. Longer needs a staff yes. Billing stops while frozen.` },
  { id: 'refund', title: 'Refunds', words: 'refund money back charged twice charge',
    text: (s) => `Refunds up to $${s.refundLimit} are paid at once. Above $${s.refundLimit} a staff member decides. A refund never exceeds the last charge.` },
  { id: 'hours', title: 'Moving a booking', words: 'move reschedule change booking class treatment time open hours',
    text: (s) => `A ${s.booking} can be moved to any time from ${hh(s.open)} to ${hh(s.close)}, ${s.sunday ? 'every day' : 'Monday to Saturday'}.` },
  { id: 'health', title: 'Health questions', words: 'pain health chest injury medical',
    text: (s) => `Staff of ${s.business} answer every health message themselves. The assistant gives no health advice.` },
  { id: 'contact', title: 'Messages we send', words: 'send text email confirmation consent contact stop',
    text: (s) => `${s.business} sends a text or email only to a ${s.person} who has agreed to it on file.` },
];

export const SETTING_KEYS = ['business', 'person', 'booking', 'tone', 'open', 'close', 'sunday', 'refundLimit', 'freezeMax', 'columns', 'plans'] as const;
