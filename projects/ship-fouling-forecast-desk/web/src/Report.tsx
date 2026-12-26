import { useState } from "react";
import { readReport } from "./api";
import { daysAtRest } from "./story";
import { nextId } from "./table";
import type { Fleet, Found, Reading } from "./types";
import { MONTHS } from "./types";

interface Props { fleet: Fleet; text: string; about?: Reading; model: boolean; busy: boolean; use: (r: Reading) => void }

export function Report({ fleet, text: first, about, model, busy, use }: Props) {
  const ships = [...new Set([...fleet.readings.map((r) => r.ship), ...fleet.ships.map((s) => s.name)])].sort();
  const [text, setText] = useState(first);
  const [ship, setShip] = useState(about?.ship ?? ships[0]);
  const [month, setMonth] = useState(about?.month ?? fleet.ships[0].month);
  const [found, setFound] = useState<Found | null>(null);
  const [error, setError] = useState("");
  const [wait, setWait] = useState(false);

  async function read() {
    setWait(true); setFound(null); setError("");
    try { setFound(await readReport(text, fleet.ports.map((p) => p.name))); } catch (e) { setError((e as Error).message); }
    setWait(false);
  }
  return (
    <section className="report" id="report" aria-labelledby="report-h">
      <h2 id="report-h">Ask a diver</h2>
      <p className="hint">Paste what the diver wrote. {model ? "A language model reads it, and each value must stand in the text. If it fails, fixed rules read it." : "No language model is connected, so fixed rules read it."}</p>
      <label>Diver's report<textarea rows={4} maxLength={4000} value={text} onChange={(e) => { setText(e.target.value); setFound(null); setError(""); }} /></label>
      <div className="line">
        <label>Ship<select value={ship} onChange={(e) => setShip(e.target.value)}>{ships.map((s) => <option key={s}>{s}</option>)}</select></label>
        <label>Month<select value={month} onChange={(e) => setMonth(+e.target.value)}>{MONTHS.map((m, i) => <option key={m} value={i + 1}>{m}</option>)}</select></label>
        <button disabled={wait || busy} onClick={read}>{wait ? "Reading…" : "Read the diver's report"}</button>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {found && (
        <div className="found" role="status">
          <p><b>{ship} at {found.port} in {MONTHS[month - 1]}: {daysAtRest(found.days)}, {found.slime}% slime.</b> Read by {found.source === "model" ? "the language model" : "fixed rules"}. {found.why}</p>
          <button className="go" disabled={busy} onClick={() => { use({ id: nextId(fleet.readings), ship, port: found.port, month, days: found.days, slime: found.slime, source: "diver" }); setFound(null); }}>Use the diver's number</button>
        </div>
      )}
    </section>
  );
}
