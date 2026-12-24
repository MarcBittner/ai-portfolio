import { z } from 'zod';

/** The six safeguards. Each one is a branch in the flow, and each answers one fact about the other side. */
export const GUARDS = [
  { id: 'writeFirst', label: 'Write it down before calling', because: 'A worker can die after the company has done the work. The next worker must know that a request left, and bad news that comes later must find its request.' },
  { id: 'sameKey', label: 'Send the same key when repeating', because: 'The payment company finds a new charge in its search only after a minute. Until then only the key stops a second charge. The form sends its own key too, for the second click.' },
  { id: 'askFirst', label: 'Ask before repeating', because: 'The brokerage ignores keys, and the payment company forgets a key after 24 hours. Both can be asked for our reference.' },
  { id: 'messageOnce', label: 'Take each message once', because: 'Companies send a message again when they are not sure it arrived.' },
  { id: 'forwardOnly', label: 'Only move forward', because: 'An old status can arrive after a new one, and a slow worker can wake up after its turn is over.' },
  { id: 'askWhenSilent', label: 'Ask when no message comes', because: 'A message can be lost, and a payout can come back until two banking days have passed.' },
] as const;

export type GuardId = (typeof GUARDS)[number]['id'];
export type Guards = Record<GuardId, boolean>;

const all = (on: boolean) => Object.fromEntries(GUARDS.map((g) => [g.id, on])) as Guards;
export const FIRST_VERSION: Guards = all(false);
export const SAFE_VERSION: Guards = all(true);
export const without = (...off: GuardId[]): Guards => ({ ...SAFE_VERSION, ...Object.fromEntries(off.map((g) => [g, false])) });

export const GuardsShape: z.ZodType<Guards> = z.strictObject({
  writeFirst: z.boolean(),
  sameKey: z.boolean(),
  askFirst: z.boolean(),
  messageOnce: z.boolean(),
  forwardOnly: z.boolean(),
  askWhenSilent: z.boolean(),
});
