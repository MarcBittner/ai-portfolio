import { useState } from 'react';
import type { Judgement } from '../bench/judge';

export function Checks({ judged }: { judged: Judgement }) {
  const [all, setAll] = useState(false);
  const rows = judged.checks.filter((c) => all || !c.ok);
  return (
    <section>
      <h2>Every check</h2>
      <label><input type="checkbox" checked={all} onChange={(e) => setAll(e.target.checked)} /> Show the {judged.passed} that pass as well</label>
      <div className="scroll">
        <table>
          <thead><tr><th>Check</th><th>What happens</th><th>Agreed</th><th>On the page</th><th>Result</th></tr></thead>
          <tbody>
            {rows.map((c) => (
              <tr key={c.id}><td>{c.id}</td><td>{c.title}</td><td>{c.agreed}</td><td>{c.shown}</td><td className={c.ok ? 'good' : 'bad'}>{c.ok ? 'Pass' : 'Fail'}</td></tr>
            ))}
            {!rows.length && <tr><td colSpan={5}>No check fails.</td></tr>}
          </tbody>
        </table>
      </div>
      <h3>The tests that came with the change</h3>
      <ul className="own">
        {judged.agentTests.results.map((t, i) => <li key={t.name + i} className={t.ok ? 'good' : 'bad'}><b>{t.ok ? 'Pass' : 'Fail'}</b> {t.name}{t.message && `: ${t.message}`}</li>)}
      </ul>
    </section>
  );
}
