import { STEPS, checks, simulate, state } from '@/lib/migration';
import { moveTraffic, removeOld, resetDemo, sendVisitors, writeOldCookie } from './actions';

export const dynamic = 'force-dynamic';

export default async function Board({ searchParams }: { searchParams: Promise<{ msg?: string; sent?: string }> }) {
  const { msg, sent } = await searchParams;
  const s = state();
  const t = sent ? simulate(s) : null;
  return (
    <main>
      <h1>Move the membership site to Next.js, one page at a time</h1>
      <p>
        Plans, sign-in and subscription pages move from the old site to new ones. Each page gets its own share of visitors, can go
        back in one press, and cannot move forward while a check fails.
      </p>
      {msg && <p className="msg" role="status">{msg}</p>}
      <div className="scroll">
        <table>
          <thead>
            <tr><th>Page</th><th>Visitors on new page</th><th>Checks before moving</th><th>Old page</th></tr>
          </thead>
          <tbody>
            {s.routes.map((r) => (
              <tr key={r.id} data-route={r.id}>
                <th scope="row">
                  {r.name}
                  <div className="links"><a href={`${r.path}?side=old`}>Open old page</a> <a href={`${r.path}?side=new`}>Open new page</a></div>
                </th>
                <td>
                  <strong>{r.retired ? 100 : r.traffic}%</strong>
                  <form action={moveTraffic} className="row">
                    <input type="hidden" name="route" value={r.id} />
                    {STEPS.map((p) => (
                      <button key={p} name="pct" value={p} disabled={r.retired} aria-pressed={r.traffic === p}>{p}%</button>
                    ))}
                  </form>
                </td>
                <td>
                  <ul className="checks">
                    {checks(s, r.id).map((c) => (
                      <li key={c.name} className={c.ok ? 'pass' : 'fail'}>
                        <b>{c.ok ? 'Pass' : 'Fail'}</b> {c.name}
                        {!c.ok && <div>{c.detail}</div>}
                      </li>
                    ))}
                  </ul>
                  {r.id === 'signin' && (
                    <form action={writeOldCookie}>
                      <input type="hidden" name="on" value={s.alsoWriteOld ? '0' : '1'} />
                      <button>{s.alsoWriteOld ? 'Stop writing the old sign-in cookie' : 'Also write the old sign-in cookie'}</button>
                    </form>
                  )}
                </td>
                <td>
                  {r.retired ? 'Removed' : (
                    <form action={removeOld}>
                      <input type="hidden" name="route" value={r.id} />
                      <button>Remove old page</button>
                    </form>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="row">
        <form action={sendVisitors}><button>Send 500 visitors</button></form>
        <form action={resetDemo}><button>Reset demo</button></form>
      </div>
      {t && (
        <section id="visitors">
          <h2>500 test visitors at the current split</h2>
          <div className="scroll">
            <table>
              <thead><tr><th>New plans page</th><th>New sign-in</th><th>Signed in</th><th>New account page</th><th>Signed out on the next page</th></tr></thead>
              <tbody><tr><td>{t.newPlans}</td><td>{t.newSignin}</td><td>{t.signedIn}</td><td>{t.newAccount}</td><td className={t.lost ? 'fail' : 'pass'}>{t.lost}</td></tr></tbody>
            </table>
          </div>
        </section>
      )}
      <p className="note">The members, prices and both sites are invented. Everyone who opens this demo shares one board.</p>
    </main>
  );
}
