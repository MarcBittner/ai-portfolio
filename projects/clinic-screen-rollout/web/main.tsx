import { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';

type Release = { version: string; title: string; sizeMb: number; minAndroid: number; ready: number; tooOld: number; lowStorage: number };
type Gate = { updated: number; rolledBack: number; skipped: number; waiting: number; failurePercent: number };
type Rollout = {
  version: string; status: 'RUNNING' | 'AWAITING_APPROVAL' | 'HALTED' | 'COMPLETE'; minute: number; ringIndex: number;
  haltReason: string | null; failureLimit: number; rings: { name: string; size: number; gate: Gate }[];
};
type Device = {
  id: string; clinic: string; kind: string; android: number; version: string; freeMb: number;
  phase: string | null; events: { minute: number; text: string }[];
};
type State = { installed: string; releases: Release[]; rollout: Rollout | null; devices: Device[] };
type Note = { text: string; source: string; checked: string };

const PHASES: Record<string, string> = {
  QUEUED: 'Queued', OFFLINE: 'Offline', DOWNLOADING: 'Downloading', WAITING_FOR_ROOM: 'Waiting: patient in room',
  INSTALLING: 'Installing', CHECKING: 'Health check', UPDATED: 'Updated', ROLLED_BACK: 'Rolled back', SKIPPED: 'Skipped',
};

async function call(path: string, body?: object): Promise<any> {
  const response = await fetch(path, body === undefined ? undefined : {
    method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error ?? response.statusText);
  return data;
}

function App() {
  const [state, setState] = useState<State | null>(null);
  const [version, setVersion] = useState('4.3.0');
  const [fullLab, setFullLab] = useState(true);
  const [clinic, setClinic] = useState('All clinics');
  const [selected, setSelected] = useState<string | null>(null);
  const [note, setNote] = useState<Note | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => { call('/api/state').then(setState, e => setError(e.message)); }, []);

  async function act(path: string, body: object = {}) {
    setBusy(true);
    setError('');
    try {
      const data = await call(path, body);
      if (path === '/api/note') setNote(data);
      else { setState(data); setNote(null); }
    } catch (e) {
      setError((e as Error).message);
    }
    setBusy(false);
  }

  if (!state) return <main><p>{error || 'Loading the fleet...'}</p></main>;
  const rollout = state.rollout;
  const release = state.releases.find(r => r.version === version)!;
  const running = rollout?.status === 'RUNNING';
  const clinics = ['All clinics', ...new Set(state.devices.map(d => d.clinic))];
  const shown = state.devices.filter(d => clinic === 'All clinics' || d.clinic === clinic);
  const device = state.devices.find(d => d.id === selected);

  return (
    <main>
      <header>
        <h1>Update 240 clinic screens without interrupting a patient</h1>
        <p>Android exam room tablets, waiting room screens and check-in kiosks. A release goes out in rings, stops itself when
          devices fail their health check, and restores the old version. All clinics and devices are invented.</p>
      </header>

      <section className="card">
        <h2>1. Choose a release</h2>
        <div className="row">
          <label>Release
            <select value={version} onChange={e => setVersion(e.target.value)}>
              {state.releases.map(r => <option key={r.version} value={r.version}>{r.version} - {r.title}</option>)}
            </select>
          </label>
          <label className="check"><input type="checkbox" checked={fullLab} onChange={e => setFullLab(e.target.checked)} />
            Lab bench includes an Android 9 device</label>
        </div>
        <p>Before you ship: <b>{release.ready}</b> devices ready, <b>{release.lowStorage}</b> short of storage,{' '}
          <b>{release.tooOld}</b> on an Android version older than {release.minAndroid}.</p>
        <div className="row">
          <button className="primary" disabled={busy} onClick={() => act('/api/start', { version, labHasEveryAndroid: fullLab })}>Start rollout</button>
          <button disabled={busy} onClick={() => act('/api/reset')}>Reset fleet</button>
        </div>
      </section>

      {error && <p className="error">{error}</p>}

      {rollout && (
        <section className="card">
          <h2>2. Release {rollout.version}, minute {rollout.minute}</h2>
          <p className={`banner ${rollout.status}`}>
            {rollout.status === 'RUNNING' && `Updating ${rollout.rings[rollout.ringIndex].name}`}
            {rollout.status === 'AWAITING_APPROVAL' && `${rollout.rings[rollout.ringIndex].name} passed. Approve the next ring.`}
            {rollout.status === 'HALTED' && `Halted and rolled back. ${rollout.haltReason}`}
            {rollout.status === 'COMPLETE' && 'Rollout complete'}
          </p>
          <div className="row">
            <button disabled={busy || !running} onClick={() => act('/api/step')}>Advance 5 minutes</button>
            <button className="primary" disabled={busy || !running} onClick={() => act('/api/run')}>Run until a decision</button>
            <button className="primary" disabled={busy || rollout.status !== 'AWAITING_APPROVAL'} onClick={() => act('/api/approve')}>Approve next ring</button>
            <button disabled={busy || rollout.status !== 'HALTED'} onClick={() => act('/api/note')}>Draft support note with AI</button>
          </div>
          {note && <blockquote><p>{note.text}</p><small>{note.source}. {note.checked}. Nothing is sent.</small></blockquote>}
          <div className="scroll">
            <table>
              <thead><tr><th>Ring</th><th>Devices</th><th>Updated</th><th>Rolled back</th><th>Skipped</th><th>In progress</th></tr></thead>
              <tbody>
                {rollout.rings.map((ring, i) => (
                  <tr key={ring.name} className={i === rollout.ringIndex ? 'current' : ''}>
                    <td>{ring.name}</td><td>{ring.size}</td><td>{ring.gate.updated}</td><td>{ring.gate.rolledBack}</td>
                    <td>{ring.gate.skipped}</td><td>{ring.gate.waiting}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="muted">A ring halts when more than {rollout.failureLimit}% of its devices fail. Installs are held while a room is in use.</p>
        </section>
      )}

      <section className="card">
        <h2>{rollout ? '3. ' : '2. '}Fleet</h2>
        <label>Clinic
          <select value={clinic} onChange={e => setClinic(e.target.value)}>
            {clinics.map(c => <option key={c}>{c}</option>)}
          </select>
        </label>
        <div className="grid">
          {shown.map(d => (
            <button key={d.id} className={`dot ${d.phase ?? 'IDLE'}${d.id === selected ? ' on' : ''}`}
              title={`${d.id} ${d.kind}: ${d.phase ? PHASES[d.phase] : 'on ' + d.version}`} aria-label={d.id}
              onClick={() => setSelected(d.id)} />
          ))}
        </div>
        <div className="legend">
          {[['IDLE', 'Not in this ring'], ['DOWNLOADING', 'Working'], ['WAITING_FOR_ROOM', 'Held: patient in room'],
            ['OFFLINE', 'Offline'], ['UPDATED', 'Updated'], ['ROLLED_BACK', 'Rolled back'], ['SKIPPED', 'Skipped']].map(([k, label]) =>
            <span key={k}><i className={`dot ${k}`} />{label}</span>)}
        </div>
        {device ? (
          <div className="detail">
            <h3>{device.id} - {device.kind}</h3>
            <p>{device.clinic}. Android {device.android}, app {device.version}, {device.freeMb} MB free.</p>
            {device.events.length ? <ol>{device.events.map((e, i) => <li key={i}>Minute {e.minute}: {e.text}</li>)}</ol>
              : <p className="muted">No update activity yet.</p>}
          </div>
        ) : <p className="muted">Pick a square to read that device's update log.</p>}
      </section>
    </main>
  );
}

createRoot(document.getElementById('root')!).render(<App />);
