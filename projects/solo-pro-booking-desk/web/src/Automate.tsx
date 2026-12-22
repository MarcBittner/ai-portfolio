import { useEffect, useState } from "react";
import { call } from "./api";
import type { Act } from "./App";
import type { Automation, Home } from "./types";

export function Automate({ act, busy, tick }: { home: Home; act: Act; busy: boolean; tick: number }) {
  const [rows, setRows] = useState<Automation[]>([]);
  useEffect(() => {
    call<Automation[]>("/api/automations").then(setRows).catch(() => setRows([]));
  }, [tick]);

  return (
    <>
      <p>One sentence each. You see who gets a text before it goes, and nobody gets the same one twice.</p>
      {rows.map((a) => (
        <section className="card" key={a.key}>
          <label className="toggle">
            <input type="checkbox" checked={a.enabled} disabled={busy} onChange={(e) => act(async () => {
              await call(`/api/automations/${a.key}`, { enabled: e.target.checked });
            })} />
            <strong>{a.sentence}</strong>
          </label>
          {a.manual && a.enabled && (
            <>
              <ul className="preview">
                {a.preview.map((p) => <li key={p.key}><b>{p.client}</b>: {p.body}</li>)}
                {!a.preview.length && <li>Nobody is due a text.</li>}
              </ul>
              <button disabled={busy || !a.preview.length} onClick={() => act(async () => {
                const r = await call<{ sent: number }>(`/api/automations/${a.key}/run`, {});
                return `${r.sent} text${r.sent === 1 ? "" : "s"} added to Messages.`;
              })}>Send {a.preview.length || ""}</button>
            </>
          )}
          {!a.manual && <small>Runs by itself when a booking is cancelled.</small>}
        </section>
      ))}
    </>
  );
}
