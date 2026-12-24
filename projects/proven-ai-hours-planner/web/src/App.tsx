import { useEffect, useMemo, useState } from "react";
import { Claims } from "./Claims";
import { DataPage } from "./DataPage";
import { Detail } from "./Detail";
import { NotePage, type Note } from "./NotePage";
import { PlanPage } from "./PlanPage";
import { findingsOf, load, save, start, type State } from "./store";

const TABS = [["claims", "What holds up"], ["plan", "Next four weeks"], ["note", "Note for leaders"], ["data", "Your own data"]];

function useRoute(): [string, string, (to: string) => void] {
  const [hash, setHash] = useState(location.hash);
  useEffect(() => {
    const on = () => { setHash(location.hash); scrollTo(0, 0); };
    addEventListener("hashchange", on);
    return () => removeEventListener("hashchange", on);
  }, []);
  // Changes the page in the same render as the data, so no old page is drawn with new data.
  const go = (to: string) => { location.hash = to; setHash(to); };
  const [page = "", ...rest] = hash.replace(/^#\/?/, "").split("/");
  try {
    return [page || "claims", decodeURIComponent(rest.join("/")), go];
  } catch {
    return [page, "", go];
  }
}

// Some browsers throw on the mere mention of storage when cookies are off.
function storage(): Storage | null {
  try {
    return sessionStorage;
  } catch {
    return null;
  }
}

export function App() {
  const [state, setState] = useState<State>(() => { const box = storage(); return box ? load(box) : start(); });
  const [note, setNote] = useState<Note | null>(null);
  const [stored, setStored] = useState(true);
  const [version, setVersion] = useState(0);
  const [page, arg, go] = useRoute();
  const set = (s: Partial<State>) => setState((old) => ({ ...old, ...s }));
  useEffect(() => { const box = storage(); setStored(!!box && save(box, state)); }, [state]);
  const { claims, rows, standard, approved } = state;
  const findings = useMemo(() => findingsOf({ claims, rows, standard }, approved), [claims, rows, standard, approved]);
  const found = findings.find((f) => f.task === arg);

  function reset() {
    setState(start());
    setNote(null);
    setVersion((v) => v + 1);
    go("#/claims");
  }

  const tab = page === "claim" ? "claims" : page;
  let body;
  if (page === "claims") body = <Claims state={state} findings={findings} set={set} />;
  else if (page === "claim" && found) body = <Detail f={found} findings={findings} state={state} />;
  else if (page === "plan") body = <PlanPage state={state} findings={findings} set={set} />;
  else if (page === "note") body = <NotePage state={state} findings={findings} set={set} note={note} setNote={setNote} />;
  else if (page === "data") {
    body = <DataPage state={state} use={(own, r) => {
      set({ own, claims: r.claims, rows: r.rows, approved: [], plan: { ...state.plan, overrides: {} } });
      setNote(null);
      go("#/claims");
    }} />;
  } else body = <><h1>There is no such page here</h1><p className="actions"><a className="button" href="#/claims">Go to the claims</a></p></>;

  return (
    <>
      <header>
        <a className="brand" href="#/claims">Proven AI Hours Planner</a>
        <nav aria-label="Pages">{TABS.map(([id, label]) => <a key={id} href={`#/${id}`} aria-current={tab === id ? "page" : undefined}>{label}</a>)}</nav>
        <button className="second" onClick={reset}>{state.own ? "Back to the sample" : "Reset sample data"}</button>
      </header>
      <main key={version}>
        <p className="data-note">{state.own ? "You are looking at your own tables. They stay in this browser tab."
          : "Sample: an invented insurer with seven kinds of work. Nobody else sees your changes."}
          {!stored && " This browser does not store them, so a reload starts over."}</p>
        {body}
      </main>
    </>
  );
}
