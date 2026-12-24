import { useEffect, useMemo, useState } from "react";
import { now, parseWhen, showDay, stamp } from "./lib/dates";
import { analyse, emptyDesk, NOBODY, type Desk, type LeaverView } from "./lib/desk";
import { sampleDesk } from "./lib/sample";
import { Exports } from "./Exports";
import { Leaver } from "./Leaver";

const KEPT = "leaver-access-closeout-1";

function restore(): Desk {
  try {
    const kept = JSON.parse(sessionStorage.getItem(KEPT) ?? "null") as Desk | null;
    if (kept) { analyse(kept); return kept; }
  } catch { /* A tab state that no longer reads is worth less than a working page. */ }
  return sampleDesk();
}

export const VERDICT: Record<LeaverView["verdict"], string> = { open: "Still open", unfinished: "Not proven", leaving: "Leaving", closed: "Proven closed" };

export function App() {
  const [desk, setDesk] = useState(restore);
  const [view, setView] = useState<"leavers" | "exports">("leavers");
  const [chosen, setChosen] = useState<string>();
  const [tapped, setTapped] = useState(false);
  const [note, setNote] = useState("");
  const report = useMemo(() => analyse(desk), [desk]);
  useEffect(() => { try { sessionStorage.setItem(KEPT, JSON.stringify(desk)); } catch { /* Full or blocked storage only costs the reload. */ } }, [desk]);

  useEffect(() => {
    const t = setInterval(() => setDesk((d) => (d.mode === "own" ? { ...d, asOf: now() } : d)), 60_000);
    return () => clearInterval(t);
  }, []);

  const change = (next: Desk, message = "") => { setDesk(next.mode === "own" ? { ...next, asOf: now() } : next); setNote(message); };
  const start = (next: Desk, message: string, to: typeof view) => { change(next, message); setChosen(undefined); setView(to); };
  const { headline: h, leavers } = report;
  const current = leavers.find((l) => l.person.id === chosen) ?? leavers[0];
  // Keeps the same person on screen when their verdict changes and the list is sorted again.
  useEffect(() => { if (current && current.person.id !== chosen) setChosen(current.person.id); }, [current, chosen]);
  const files = Object.keys(desk.files).length;

  return (
    <>
      <header>
        <div className="brand"><h1>Leaver access closeout</h1><p>Checks closed offboarding tickets against what the admin exports still show.</p></div>
        <nav aria-label="Views">
          <button className={view === "leavers" ? "tab on" : "tab"} aria-pressed={view === "leavers"} onClick={() => setView("leavers")}>Leavers</button>
          <button className={view === "exports" ? "tab on" : "tab"} aria-pressed={view === "exports"} onClick={() => setView("exports")}>Exports ({files})</button>
        </nav>
        <div className="tools">
          {desk.mode === "sample" && <label>As of <input type="datetime-local" value={stamp(desk.asOf)}
            onChange={(e) => { const t = parseWhen(e.target.value); if (t !== null) change({ ...desk, asOf: t }); }} /></label>}
          <button onClick={() => start(sampleDesk(), "The sample data is back to its first state.", "leavers")}>Reset sample data</button>
        </div>
      </header>
      <main>
        {view === "leavers" && files > 0 && (
          <section className={h.notClosed ? "headline bad" : "headline good"}>
            <h2>{!h.closedTickets ? "No offboarding ticket is marked closed yet." : h.notClosed ? `${h.notClosed} of ${h.closedTickets} closed offboarding tickets are not closed.` : `${h.closedTickets} of ${h.closedTickets} closed offboarding tickets are proven closed.`}</h2>
            <p>{h.records ? `${h.records} ${h.records === 1 ? "person who left can" : "people who left can"} still reach member records.` : "No one who left has a known way to member records."} {files} exports checked.</p>
          </section>
        )}
        <p className="note" role="status">{note}</p>
        {report.problems.length > 0 && <ul className="problems">{report.problems.map((p) => <li key={p}>{p}</li>)}</ul>}
        {view === "exports" ? <Exports desk={desk} report={report} change={change} startOwn={() => start(emptyDesk("own"), "The desk is empty. Load the staff list first.", "exports")} />
          : !current ? <p className="empty">{desk.files.hr ? "Nobody on this staff list has a last day." : "Load a staff list under Exports to see who left."}</p>
          : <div className="desk">
              <ul className="people" aria-label="People who left or are leaving">
                {leavers.map((l) => (
                  <li key={l.person.id}>
                    <button className={l === current ? "person on" : "person"} aria-pressed={l === current} onClick={() => { setChosen(l.person.id); setTapped(true); setNote(""); }}>
                      <strong>{l.person.name}</strong>
                      <span>{l.person.id === NOBODY ? `${l.paths.filter((p) => p.state === "ask").length} live accounts to decide`
                        : `${l.phase === "leaving" ? "Leaves" : "Left"} ${showDay(l.person.lastDay!)}${l.person.ticket ? `, ${l.person.ticket} ${l.person.ticketClosed ? "closed" : "open"}` : ""}`}</span>
                      <em className={`chip v-${l.verdict}`}>{l.reopened ? "Open again" : l.signed ? "Signed" : VERDICT[l.verdict]}</em>
                    </button>
                  </li>
                ))}
              </ul>
              <Leaver key={current.person.id} desk={desk} l={current} people={report.people} change={change} scroll={tapped && window.innerWidth <= 860} toExports={() => setView("exports")} />
            </div>}
      </main>
      <footer>{desk.mode === "sample" ? "The company, its people and all accounts are invented. " : ""}Exports are read in this browser tab and are never sent to a server.</footer>
    </>
  );
}
