'use client';

import Link from 'next/link';
import { useCallback, useEffect, useMemo, useState, useSyncExternalStore } from 'react';
import { AlertsScreen } from '../shared/AlertsScreen';
import { createClient, newId } from '../shared/api';
import { CAMPGROUNDS } from '../shared/catalog';
import { formatNight, nights, openSites, seedState, type VisitorState } from '../shared/domain';

function visitorCookie(): string {
  const found = document.cookie.match(/(?:^|; )v=([\w-]+)/)?.[1];
  if (found) return found;
  const id = newId();
  document.cookie = `v=${id}; path=/; max-age=21600; samesite=lax`;
  return id;
}

const never = () => () => {};

export function Workbench({ stay, rejected }: { stay: { checkIn: string; checkOut: string }; rejected: boolean }) {
  const inBrowser = useSyncExternalStore(never, () => true, () => false);
  const client = useMemo(() => (inBrowser ? createClient('', visitorCookie()) : null), [inBrowser]);
  const [state, setState] = useState<VisitorState>(seedState);
  const [version, setVersion] = useState(0);
  const [error, setError] = useState('');

  const refresh = useCallback(() => {
    client?.state().then(setState, () => setError('Could not reach the server.'));
  }, [client]);
  useEffect(refresh, [refresh]);

  const changed = (next: VisitorState) => {
    setState(next);
    setVersion((v) => v + 1);
    setError('');
  };
  const post = async (path: string) => {
    const res = await fetch(path, { method: 'POST' });
    if (res.ok) changed(await res.json());
    else setError('That did not work. Set an alert first.');
  };

  const stayNights = nights(stay.checkIn, stay.checkOut);
  const waiting = state.alerts.some((a) => a.status === 'waiting');

  return (
    <div className="cols">
      <section aria-label="Website">
        <p className="label">Website · React and Next.js</p>
        <form className="search" action="/">
          <label>
            Check in
            <input type="date" name="checkIn" defaultValue={stay.checkIn} min="2027-07-01" max="2027-07-30" />
          </label>
          <label>
            Check out
            <input type="date" name="checkOut" defaultValue={stay.checkOut} min="2027-07-02" max="2027-07-31" />
          </label>
          <button>Search</button>
        </form>
        {rejected && <p className="sold">Choose 1 to 7 nights. Showing the sample weekend.</p>}
        <h2>
          {formatNight(stay.checkIn)} to {formatNight(stay.checkOut)}
        </h2>
        {CAMPGROUNDS.map((camp) => {
          const open = openSites(state, camp.slug, stayNights);
          const alert = state.alerts.find((a) => a.slug === camp.slug && a.checkIn === stay.checkIn && a.checkOut === stay.checkOut);
          return (
            <div className="camp" key={camp.slug}>
              <div>
                <Link href={`/campgrounds/${camp.slug}`}>
                  <strong>{camp.name}</strong>
                </Link>
                <p>
                  {camp.area} · ${camp.nightly} a night
                </p>
              </div>
              {alert ? (
                <span className="good">{alert.status === 'offered' ? `Site ${alert.site} held for you` : 'Alert set'}</span>
              ) : open.length ? (
                <span className="good">{open.length} sites open</span>
              ) : (
                <span>
                  <span className="sold">Sold out </span>
                  <button
                    aria-label={`Alert me for ${camp.name}`}
                    disabled={!client}
                    onClick={() => client!.send([{ id: newId(), slug: camp.slug, ...stay }]).then(changed, () => setError('Could not save the alert.'))}
                  >
                    Alert me
                  </button>
                </span>
              )}
            </div>
          );
        })}

        <h2>Try the other side: someone cancels</h2>
        <div className="bar">
          <button disabled={!waiting} onClick={() => post('/api/cancel')}>
            A camper cancels one night
          </button>
          <button className="quiet" onClick={() => post('/api/reset').then(() => window.location.reload())}>
            Start over
          </button>
        </div>
        {!waiting && state.log.length === 0 && <p>Set an alert first.</p>}
        {error && <p className="sold">{error}</p>}
        <ul className="log" aria-live="polite">
          {state.log.map((line, i) => (
            <li key={state.log.length - i}>{line}</li>
          ))}
        </ul>
      </section>

      <section aria-label="Phone app">
        <p className="label">Phone app · React Native, shown in the browser</p>
        <div className="phone">{client && <AlertsScreen client={client} stay={stay} refreshKey={version} onSent={refresh} />}</div>
      </section>
    </div>
  );
}
