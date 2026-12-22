import type { Health } from '../shared/types';

export function OnCall({ health, onRelease }: { health: Health; onRelease: (r: Health['release']) => void }) {
  return (
    <>
      <p className={health.alert ? 'banner bad' : 'banner'} role="status">
        {health.alert
          ? `Page: young people cannot send requests. Roll back ${health.release}.`
          : 'Healthy: errors are within the 5% target.'}
      </p>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Release</th>
              <th>Sends checked</th>
              <th>Failed</th>
              <th>Error rate</th>
              <th>p95 time</th>
              <th>Duplicates stopped</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>{health.release}</td>
              <td>{health.window}</td>
              <td>{health.errors}</td>
              <td>{Math.round(health.errorRate * 100)}%</td>
              <td>{health.p95Ms} ms</td>
              <td>{health.duplicatesStopped}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p className="buttons">
        <button onClick={() => onRelease('2.4.0')} disabled={health.release === '2.4.0'}>Turn on release 2.4.0</button>
        <button onClick={() => onRelease('2.3.0')} disabled={health.release === '2.3.0'}>Roll back to 2.3.0</button>
      </p>
      <h3>Event log (no message text)</h3>
      <ul>
        {health.log.map((l, i) => (
          <li key={i} className="log">
            {new Date(l.at).toLocaleTimeString()} {l.text}
          </li>
        ))}
      </ul>
    </>
  );
}
