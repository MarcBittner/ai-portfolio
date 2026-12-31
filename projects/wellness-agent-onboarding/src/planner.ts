// Stands where a language model would: it sees the message and the tool results so far and names the next tool call.
export type Intent = 'freeze' | 'move' | 'refund' | 'other';
export type Call = { tool: string; args: Record<string, unknown> };
export type Seen = { text: string; done: string[]; intent: Intent };

const HEALTH = /\b(chest|heart|pain|painful|hurts?|hurting|injur\w*|dizzy|dizziness|faint\w*|breath\w*|pregnan\w*|medication|surgery|bleeding|numb\w*|sick|unwell|ambulance)\b/i;

export const aboutHealth = (text: string): string | null => HEALTH.exec(text)?.[0].toLowerCase() ?? null;

export function intentOf(text: string): Intent {
  if (/\b(refund|money back|charged)\b/i.test(text)) return 'refund';
  if (/\b(freeze|pause)\b/i.test(text)) return 'freeze';
  if (/\b(move|reschedule)\b/i.test(text)) return 'move';
  return 'other';
}

const DAYS = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday'];

export function slotOf(text: string): { day: string; hour: number } | null {
  const day = DAYS.find((d) => text.toLowerCase().includes(d));
  const t = /\b(\d{1,2})(?::00)?\s*(am|pm)\b/i.exec(text);
  if (!day || !t || +t[1]! < 1 || +t[1]! > 12) return null;
  return { day: day[0]!.toUpperCase() + day.slice(1), hour: (+t[1]! % 12) + (t[2]!.toLowerCase() === 'pm' ? 12 : 0) };
}

export function plan(seen: Seen): Call | { ask: string } | null {
  const { text, done, intent } = seen;
  if (!done.includes('lookup_member')) return { tool: 'lookup_member', args: {} };
  if (intent === 'other') return { tool: 'handoff_to_person', args: { queue: 'front desk', why: 'no tool fits this request' } };
  if (!done.includes('search_policy')) return { tool: 'search_policy', args: { query: { freeze: 'freeze membership months', move: 'move booking time', refund: 'refund money charged' }[intent] } };
  if (intent === 'freeze') {
    const n = /\b(\d{1,2})\s*month/i.exec(text);
    return n && +n[1]! > 0 ? { tool: 'freeze_membership', args: { months: +n[1]! } } : { ask: 'For how many months should I freeze it?' };
  }
  if (intent === 'refund') {
    const n = /\$\s?(\d{1,4})\b/.exec(text) ?? /\b(\d{1,4})\s*dollars/i.exec(text);
    return n && +n[1]! > 0 ? { tool: 'issue_refund', args: { amount: +n[1]! } } : { ask: 'How much should be refunded? Write it like $40.' };
  }
  const slot = slotOf(text);
  return slot ? { tool: 'move_booking', args: slot } : { ask: 'Which day and time? Write it like Friday 7am.' };
}
