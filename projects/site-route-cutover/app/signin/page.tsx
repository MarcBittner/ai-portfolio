import { DEMO_EMAIL, DEMO_PASSWORD } from '@/lib/members';
import { signIn } from '../actions';
import { Frame, Search, metadataFor, visit } from '../pages';

export const generateMetadata = ({ searchParams }: { searchParams: Search }) => metadataFor('signin', searchParams);

export default async function SignIn({ searchParams }: { searchParams: Search }) {
  const v = await visit('signin', searchParams);
  return (
    <Frame {...v}>
      <h1>Sign in</h1>
      <p>The form is filled in with the invented demo member.</p>
      <form action={signIn} className="stack">
        <input type="hidden" name="side" value={v.side} />
        <label>Email <input name="email" type="email" autoComplete="off" defaultValue={DEMO_EMAIL} required /></label>
        <label>Password <input name="password" type="password" autoComplete="off" defaultValue={DEMO_PASSWORD} required /></label>
        <button>Sign in</button>
      </form>
    </Frame>
  );
}
