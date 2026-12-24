import { useEffect, useState } from "react";
import { getSampleTickets, importFiles } from "./api";
import type { Imported, Scenario } from "./types";
import { officesCsv, teamCsv } from "./view";

type Box = "offices" | "team" | "tickets";
const BOXES: { key: Box; title: string; help: string }[] = [
  { key: "offices", title: "Offices", help: "office, people. Add lat and lon for a city the demo does not know." },
  { key: "team", title: "Technician seats", help: "seat, home, hours. Hours are those left for tickets and driving each week." },
  { key: "tickets", title: "Ticket export", help: "ticket_id, office, category, opened, priority, worked (on site or remote), minutes. High, Urgent and Critical count as work stopped. A date like 9/14/2026 is read month first." },
];

export function OwnData({ scenario, use }: { scenario: Scenario; use: (got: Imported, tickets: string) => void }) {
  const [text, setText] = useState({ offices: officesCsv(scenario.offices), team: teamCsv(scenario.team), tickets: scenario.tickets_csv ?? "" });
  const [error, setError] = useState("");
  const [got, setGot] = useState<Imported | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (key: Box, value: string) => setText((t) => ({ ...t, [key]: value }));

  useEffect(() => {
    if (scenario.tickets_csv !== null) return;
    let live = true;
    getSampleTickets().then((t) => live && setText((x) => ({ ...x, tickets: x.tickets || t })), (e) => live && setError(e.message));
    return () => { live = false; };
  }, [scenario.tickets_csv]);

  async function submit() {
    setBusy(true); setError(""); setGot(null);
    try {
      const result = await importFiles(text.offices, text.team, text.tickets);
      setGot(result);
      use(result, text.tickets);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section>
      <h2>Your data</h2>
      <p className="soft">Three CSV files, pasted or opened. Leave names out: a seat needs only a label. The text is saved in this browser. It goes to the server to work out the plan and is not stored there.</p>
      <div className="boxes">
        {BOXES.map((b) => (
          <div key={b.key}>
            <label htmlFor={b.key}>{b.title}</label>
            <small>{b.help}</small>
            <textarea id={b.key} rows={12} spellCheck={false} value={text[b.key]} onChange={(e) => set(b.key, e.target.value)} />
            <input type="file" accept=".csv,text/csv,text/plain" aria-label={`Open a file for ${b.title}`}
              onChange={async (e) => { const f = e.target.files?.[0]; if (f) set(b.key, await f.text()); }} />
          </div>
        ))}
      </div>
      <button onClick={submit} disabled={busy}>{busy ? "Reading…" : "Use this data"}</button>
      {error && <p className="bad" role="alert">{error}</p>}
      {got && (
        <div role="status">
          <p>
            <b>In use:</b> {got.tickets.toLocaleString("en-US")} on-site {got.tickets === 1 ? "ticket" : "tickets"} over {got.weeks} {got.weeks === 1 ? "week" : "weeks"}. {got.remote.toLocaleString("en-US")} remote
            tickets set aside. {got.filled} without a time got the middle value of their category.
            {got.unknown.length > 0 && ` New categories, counted as hands-on until you choose: ${got.unknown.join(", ")}.`}
          </p>
          {got.rejected_count > 0 && (
            <>
              <p className="bad">{got.rejected_count} {got.rejected_count === 1 ? "row was" : "rows were"} not used{got.rejected_count > got.rejected.length ? `; the first ${got.rejected.length}` : ""}:</p>
              <ul>{got.rejected.map((r) => <li key={r.line}>Line {r.line}: {r.reason}</li>)}</ul>
            </>
          )}
        </div>
      )}
    </section>
  );
}
