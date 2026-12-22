import { useState } from "react";
import { BUILDS, resolveHandoff, type Device, type Position } from "./core/handoff";

export function Handoff({ web, pages }: { web: Position; pages: number }) {
  const [phoneApp, setPhoneApp] = useState("iOS 4.4");
  const [saved, setSaved] = useState(0);
  const [newer, setNewer] = useState(false);
  const device: Device = phoneApp === "none" ? null : { platform: phoneApp.split(" ")[0] as "iOS", version: phoneApp.split(" ")[1] };
  const landing = resolveHandoff(web, device, saved ? { page: saved, readAfterWeb: newer } : null);

  return (
    <section className="card" aria-labelledby="handoff-h">
      <h2 id="handoff-h">2. Continue on phone</h2>
      <div className="controls">
        <label>
          Phone app
          <select value={phoneApp} onChange={(e) => setPhoneApp(e.target.value)}>
            {BUILDS.map((b) => (
              <option key={b.platform + b.version} value={`${b.platform} ${b.version}`}>{b.platform} {b.version}</option>
            ))}
            <option value="none">No app installed</option>
          </select>
        </label>
        <label>
          Saved on phone
          <select value={saved} onChange={(e) => setSaved(Number(e.target.value))}>
            <option value={0}>Nothing</option>
            {Array.from({ length: pages }, (_, i) => (
              <option key={i} value={i + 1}>Page {i + 1}</option>
            ))}
          </select>
        </label>
        <label className="check">
          <input type="checkbox" checked={newer} disabled={!saved} onChange={(e) => setNewer(e.target.checked)} />
          Phone was read more recently
        </label>
      </div>
      <div className="result" aria-live="polite" data-testid="landing">
        <p className="big">
          Opens in the <strong>{landing.where === "app" ? "app" : "web reader"}</strong> at <strong>page {landing.page}</strong>,{" "}
          {landing.lang === "es" ? "Spanish" : "English"}
        </p>
        <ul>
          {landing.notes.map((n) => <li key={n}>{n}</li>)}
        </ul>
        <p>Link sent: <code>{landing.link}</code></p>
      </div>
    </section>
  );
}
