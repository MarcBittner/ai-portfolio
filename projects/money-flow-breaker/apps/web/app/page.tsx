import { connection } from 'next/server';
import { Breaker } from '../components/Breaker';
import type { State } from '../lib/api';

/** The counts are in the first HTML, not fetched after it. */
export default async function Page() {
  await connection();
  let state: State | null = null;
  try {
    const response = await fetch('http://127.0.0.1:4000/api/state', { cache: 'no-store', signal: AbortSignal.timeout(3000) });
    if (response.ok) state = (await response.json()) as State;
  } catch {
    // The API may still be starting. The page asks again by itself.
  }
  return <Breaker initial={state} />;
}
