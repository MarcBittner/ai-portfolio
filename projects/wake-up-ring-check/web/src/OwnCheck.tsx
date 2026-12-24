import { useState } from "react";
import { call } from "./api";
import type { CheckResult } from "./types";

const SAMPLE = `{
  "version": 12,
  "state": {
    "desired": {
      "zone": "America/New_York",
      "alarms": [{ "id": "daily", "time": "06:30", "days": ["SATURDAY", "SUNDAY"] }]
    },
    "reported": {
      "version": 12,
      "firmware": "4.2.0",
      "driftSeconds": 0,
      "alarms": [{ "id": "daily", "time": "06:30", "days": ["SATURDAY", "SUNDAY"] }],
      "clock": { "tz": "EST5EDT,M4.1.0,M10.5.0" }
    }
  }
}`;

export default function OwnCheck() {
  const [text, setText] = useState(SAMPLE);
  const [evening, setEvening] = useState("2027-03-13");
  const [online, setOnline] = useState(true);
  const [phonePush, setPhonePush] = useState(true);
  const [result, setResult] = useState<CheckResult>();
  const [error, setError] = useState<string>();

  /** An answer must not stand next to an input it was not given for. */
  const edit = <T,>(set: (value: T) => void) => (value: T) => {
    set(value);
    setResult(undefined);
    setError(undefined);
  };

  const check = async () => {
    setResult(undefined);
    setError(undefined);
    try {
      if (text.trim() === "") throw new Error("Paste a shadow document first.");
      if (text.length > 60000) throw new Error("This document is too long. Paste the shadow of one device, at most 60,000 characters.");
      let shadow: unknown;
      try {
        shadow = JSON.parse(text);
      } catch (e) {
        throw new Error(`This is not valid JSON: ${(e as Error).message}`);
      }
      setResult(await call<CheckResult>("POST", "/api/check", { evening, shadow, online, phonePush }));
    } catch (e) {
      setError((e as Error).message);
    }
  };

  return (
    <section className="own">
      <h2>Check a device of your own</h2>
      <p>Paste the shadow document of one device: what the cloud wants and what the device reports. The sample device still follows the clock change dates that were used until 2006. In place of <code>tz</code> the clock may have <code>offsetMinutes</code>, such as -300. Nothing you paste is stored.</p>
      <div className="pair">
        <div>
          <label htmlFor="shadow">Shadow document</label>
          <textarea id="shadow" spellCheck={false} rows={19} value={text} onChange={(e) => edit(setText)(e.target.value)} />
          <div className="buttons">
            <label>Evening <input type="date" value={evening} onChange={(e) => edit(setEvening)(e.target.value)} /></label>
            <label><input type="checkbox" checked={online} onChange={() => edit(setOnline)(!online)} />Device is online</label>
            <label><input type="checkbox" checked={phonePush} onChange={() => edit(setPhonePush)(!phonePush)} />Phone notifications on</label>
            <button className="primary" onClick={() => void check()}>Check this device</button>
          </div>
        </div>
        <div aria-live="polite">
          {error && <p className="notice" role="alert">{error}</p>}
          {result && (
            <>
              {result.rings.length === 0 && <p className="say">No wake-up is due and none will ring.</p>}
              {result.rings.map((r) => <p key={r.words} className={`say ${r.wrong ? "LATE" : "ON_TIME"}`}>{r.words}</p>)}
              {result.causes.map((c) => <p key={c}>{c}</p>)}
              {result.options.length > 0 && <ol className="options">{result.options.map((o) => <li key={o.repair} className={o.works ? "works" : ""}><b>{o.label}: {o.works ? "works" : "no"}.</b> {o.why}</li>)}</ol>}
              {result.send !== null && result.send !== undefined && <><h3>Document to send</h3><pre>{JSON.stringify(result.send, null, 2)}</pre></>}
            </>
          )}
          {!error && !result && <p>The answer appears here: when the device will ring, why, and what to send.</p>}
        </div>
      </div>
    </section>
  );
}
