import { useEffect, useRef, useState } from "react";
import { ApiError, getSample, type Tables } from "./api";

const TABS: Record<string, [string, string]> = {
  tickets: ["Tickets", "One line per ticket. opened is in the time of the site. kind: device, access, app or new app. impact: blocked, slowed or waits. people is how many it stops, minutes is the work it takes. rating is 1 to 5 or empty."],
  team: ["Team", "Who answers tickets. The first person's zone sets the time of the daily app approval. skills are parted by a slash. Give roles, not names."],
  sites: ["Sites", "Where your colleagues work, with their time zone, such as Europe/London, and their working day."],
  costs: ["Prices", "What each option costs a year, in your own currency."],
};

export function OwnData({ tables, apply }: { tables: Tables | null; apply: (t: Tables) => Promise<ApiError | null> }) {
  const [draft, setDraft] = useState<Tables | null>(tables);
  const [tab, setTab] = useState("tickets");
  const [fault, setFault] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const area = useRef<HTMLTextAreaElement>(null), file = useRef<HTMLInputElement>(null);
  const load = () => getSample().then((s) => { setDraft(s); setFault(null); }, setFault);
  useEffect(() => { if (!tables) void load(); }, []); // eslint-disable-line

  const use = async () => {
    if (!draft || busy) return;
    setBusy(true);
    const e = await apply(draft);
    setBusy(false); setFault(e);
    if (e?.table && TABS[e.table]) {
      setTab(e.table);
      const lines = draft[e.table].split("\n"), n = (e.line ?? 1) - 1, from = lines.slice(0, n).reduce((s, l) => s + l.length + 1, 0);
      requestAnimationFrame(() => { area.current?.focus(); area.current?.setSelectionRange(from, from + (lines[n]?.length ?? 0)); });
    }
  };
  const read = async (f?: File) => {
    if (!f || !draft) return;
    if (f.size > 300_000) return setFault(new ApiError("This file is larger than 300 KB."));
    setDraft({ ...draft, [tab]: await f.text() }); setFault(null);
  };
  return (
    <section id="own">
      <h2>Your own tickets</h2>
      <p className="hint">Four tables in CSV. They start with the sample: change a line, or replace a table with an export of your own. Leave out names of people.</p>
      <div className="row">{Object.entries(TABS).map(([id, [name]]) => <button key={id} aria-pressed={id === tab} onClick={() => setTab(id)}>{name}</button>)}</div>
      <p>{TABS[tab][1]}</p>
      <textarea ref={area} rows={14} spellCheck={false} aria-label={TABS[tab][0]} value={draft?.[tab] ?? ""} disabled={!draft} onChange={(e) => setDraft({ ...draft, [tab]: e.target.value })} />
      {fault && <p className="error" role="alert">{fault.table && `${TABS[fault.table]?.[0] ?? fault.table}, line ${fault.line}: `}{fault.message}</p>}
      <div className="row"><button className="main" disabled={!draft || busy} onClick={() => void use()}>{busy ? "Replaying…" : "Replay these tickets"}</button>
        <button disabled={!draft} onClick={() => file.current?.click()}>Read this table from a file</button>
        <button onClick={() => void load()}>Put the sample back in the tables</button>
        <input ref={file} hidden type="file" accept=".csv,text/csv,text/plain" onChange={(e) => { void read(e.target.files?.[0]); e.target.value = ""; }} /></div>
    </section>
  );
}
