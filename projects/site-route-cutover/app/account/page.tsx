import { PLANS, PlanId, chargeToday, dollars } from '@/lib/members';
import { setCancelled, switchPlan } from '../actions';
import { Frame, Search, metadataFor, visit } from '../pages';

export const generateMetadata = ({ searchParams }: { searchParams: Search }) => metadataFor('account', searchParams);

export default async function Account({ searchParams }: { searchParams: Search }) {
  const v = await visit('account', searchParams);
  const m = v.member;
  if (!m) {
    return (
      <Frame {...v}>
        <h1>My subscription</h1>
        <p className="lost">You are signed out on this page. <a href={`/signin?side=${v.side}`}>Sign in</a></p>
      </Frame>
    );
  }
  const other: PlanId = m.plan === 'monthly' ? 'annual' : 'monthly';
  return (
    <Frame {...v}>
      <h1>My subscription</h1>
      <p>Signed in as {m.name}.</p>
      <p>
        {PLANS[m.plan].name} plan, {m.daysLeft} days left in this period. {m.cancelled ? 'Cancelled, will not renew.' : 'Renews automatically.'}
      </p>
      <form action={switchPlan} className="row">
        <input type="hidden" name="side" value={v.side} />
        <input type="hidden" name="plan" value={other} />
        <button>Change to {PLANS[other].name}</button>
        <span>Charge today: {dollars(chargeToday(m, other))} after credit for unused days.</span>
      </form>
      <form action={setCancelled} className="row">
        <input type="hidden" name="side" value={v.side} />
        <input type="hidden" name="cancel" value={m.cancelled ? '0' : '1'} />
        <button>{m.cancelled ? 'Resume subscription' : 'Cancel at period end'}</button>
      </form>
    </Frame>
  );
}
