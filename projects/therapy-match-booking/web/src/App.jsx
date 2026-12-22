import { useEffect, useState } from 'react';
import Booking from './Booking.jsx';
import CareTeam from './CareTeam.jsx';
import { api } from './api.js';

export default function App() {
  const [tab, setTab] = useState('member');
  const [options, setOptions] = useState(null);
  const [round, setRound] = useState(0);

  useEffect(() => { api('/api/options').then(setOptions); }, []);

  async function reset() {
    await api('/api/reset', {});
    setRound(round + 1);
    setTab('member');
  }

  return (
    <main>
      <header>
        <div>
          <h1>Find a therapist and book your first session</h1>
          <p>Check insurance, see therapists licensed in your state, pick a time. All people and plans are invented.</p>
        </div>
        <nav>
          <button className={tab === 'member' ? 'on' : ''} onClick={() => setTab('member')}>Member booking</button>
          <button className={tab === 'team' ? 'on' : ''} onClick={() => setTab('team')}>Care team view</button>
          <button onClick={reset}>Reset demo data</button>
        </nav>
      </header>
      <div hidden={tab !== 'member'}>{options && <Booking key={round} options={options} />}</div>
      {tab === 'team' && <CareTeam />}
      <footer><a href="/api/openapi.json">API description</a></footer>
    </main>
  );
}
