export type PlanId = 'monthly' | 'annual';

export const PLANS: Record<PlanId, { name: string; cents: number; months: number }> = {
  monthly: { name: 'Monthly', cents: 1999, months: 1 },
  annual: { name: 'Annual', cents: 19999, months: 12 },
};

export type Member = { email: string; password: string; name: string; plan: PlanId; daysLeft: number; cancelled: boolean };

export const DEMO_EMAIL = 'rider@example.com';
export const DEMO_PASSWORD = 'demo-ride';

export const seedMembers = (): Record<string, Member> => ({
  [DEMO_EMAIL]: { email: DEMO_EMAIL, password: DEMO_PASSWORD, name: 'Sam Rider', plan: 'monthly', daysLeft: 18, cancelled: false },
});

export const normalizeEmail = (email: string) => email.trim().toLowerCase();

export const dollars = (cents: number) => `$${(cents / 100).toFixed(2)}`;

export function chargeToday(member: Pick<Member, 'plan' | 'daysLeft'>, to: PlanId): number {
  if (to === member.plan) return 0;
  const from = PLANS[member.plan];
  const credit = Math.round((from.cents * member.daysLeft) / (from.months * 30));
  return Math.max(0, PLANS[to].cents - credit);
}
