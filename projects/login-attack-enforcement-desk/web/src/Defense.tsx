import { useState } from "react";
import { call } from "./api";
import { Chart } from "./Chart";
import type { Note, State } from "./types";
import { MODES, percent } from "./view";

export function Defense({ state, send }: { state: State; send: (path: string, body?: unknown) => void }) {
  const [note, setNote] = useState<Note | null>(null);
  const [busy, setBusy] = useState(false);
  const t = state.totals;
  const draft = async () => {
    setBusy(true);
    try {
      setNote(await call<Note>("/api/note", undefined, "POST"));
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <div className="tiles">
        <div className={t.taken_over ? "bad" : "good"}><b>{t.taken_over}</b>accounts taken over</div>
        <div><b>{percent(t.attacks_stopped, t.attacks)}</b>of {t.attacks} attack sign-ins stopped</div>
        <div><b>{t.players_challenged}</b>real players asked for an extra step</div>
        <div className={t.players_blocked ? "bad" : ""}><b>{t.players_blocked}</b>real players blocked</div>
      </div>
      <Chart minutes={t.minutes} />

      <h2>Edge rules: move them from watching to enforcing</h2>
      <p className="hint">
        Each rule starts in monitor. Challenge means an extra step a script cannot pass. Block is refused when it would
        lock out more than {percent(state.limit, 1)} of real sign-ins.
      </p>
      <table>
        <thead><tr><th>Rule</th><th>Attack sign-ins it sees</th><th>Real players it hits</th><th>Mode</th></tr></thead>
        <tbody>
          {state.rules.map((r) => (
            <tr key={r.id}>
              <td><strong>{r.name}</strong><small>{r.detail}</small></td>
              <td>{r.attacks}</td>
              <td className={r.player_rate > state.limit ? "warn" : ""}>{r.players} ({percent(r.player_rate, 1)})</td>
              <td className="modes">
                {MODES.map((m) => (
                  <button key={m} className={r.mode === m ? `on ${m}` : ""} aria-pressed={r.mode === m}
                    aria-label={`${r.name}: ${m}`}
                    onClick={() => r.mode !== m && send(`/api/rules/${r.id}`, { mode: m })}>{m}</button>
                ))}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {state.audit.length > 0 && <ul className="audit">{state.audit.slice(0, 4).map((a, i) => <li key={i}>{a}</li>)}</ul>}

      <h2>Trace it to the root cause</h2>
      <table>
        <thead><tr><th>Endpoint</th><th>Attack sign-ins</th><th>Passwords that worked</th><th>Client strings used</th><th>No app attestation</th></tr></thead>
        <tbody>
          {state.endpoints.map((e) => (
            <tr key={e.endpoint}>
              <td><code>{e.endpoint}</code></td><td>{e.attacks}</td><td>{e.passwords_hit}</td>
              <td>{e.clients === 1 ? e.top_client : `${e.clients}, copied from the real app`}</td>
              <td>{e.without_attestation || "n/a"}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="finding">
        The web tool is one scripted browser. The mobile tool copies the real app, so client rules cannot see it. It gets in
        because <code>/api/mobile/login</code> never asks the request to prove it came from the app.
      </p>
      <details>
        <summary>Log lines: attack sign-ins where the password was right</summary>
        <table className="log">
          <thead><tr><th>Time</th><th>IP</th><th>Account</th><th>Endpoint</th><th>Client</th><th>Attestation</th><th>Rules say</th></tr></thead>
          <tbody>
            {state.log.map((l) => (
              <tr key={l.account}>
                <td>{l.time}</td><td>{l.ip}</td><td>{l.account}</td><td>{l.endpoint}</td><td>{l.client}</td>
                <td>{l.attestation}</td><td className={l.result === "allow" ? "warn" : ""}>{l.result}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>

      <h2>Tell Legal and Finance</h2>
      <button className="primary" onClick={draft} disabled={busy}>{busy ? "Drafting…" : "Draft incident note"}</button>
      {note && (
        <blockquote>
          {note.text}
          <small>{note.source}. {note.checked}.</small>
        </blockquote>
      )}
    </>
  );
}
