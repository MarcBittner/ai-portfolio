import { useEffect, useRef, useState } from "react";
import { Board } from "./Board";
import { DataPage } from "./DataPage";
import { firstDraft, LetterPage, type Draft } from "./LetterPage";
import { RecordPage } from "./RecordPage";
import { load, ownState, save, start, type State } from "./store";
import { StreamPage } from "./Stream";

const TABS = [["letters", "This week"], ["check", "Check a letter"], ["record", "Tell the partner"], ["data", "Your own data"]];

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
    return [page || "letters", decodeURIComponent(rest.join("/")), go];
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
  const [stored, setStored] = useState(true);
  const [said, setSaid] = useState<{ text: string; before: State } | null>(null);
  const [version, setVersion] = useState(0);
  const [draft, setDraft] = useState<Draft>(() => firstDraft(state));
  const [page, arg, go] = useRoute();
  useEffect(() => { const box = storage(); setStored(!!box && save(box, state)); }, [state]);

  // The message belongs to the page where the step was taken.
  const keep = useRef(false);
  useEffect(() => { if (!keep.current) setSaid(null); keep.current = false; }, [page, arg]);

  function act(next: State, text: string) {
    if (text) setSaid({ text, before: state });
    // Undo would also take back a number typed after the step, so it ends there.
    else setSaid(null);
    setState(next);
  }
  function replace(next: State, text: string) {
    setState(next);
    setSaid({ text, before: state });
    keep.current = page !== "letters" || arg !== "";
    setDraft(firstDraft(next));
    setVersion((v) => v + 1);
    go("#/letters");
  }

  const tab = page === "letter" ? "letters" : page;
  const known = state.streams.some((s) => s.id === arg);
  let body;
  if (page === "letters") body = <Board state={state} act={act} />;
  else if (page === "letter" && known) body = <StreamPage key={arg} state={state} id={arg} act={act} />;
  else if (page === "check") body = <LetterPage state={state} draft={draft} set={setDraft} />;
  else if (page === "record") body = <RecordPage state={state} />;
  else if (page === "data") body = <DataPage state={state} use={(streams, reads) => replace(ownState(streams, reads, state.settings), "Your tables are in use.")} />;
  else body = <><h1>There is no such page here</h1><p className="actions"><a className="button" href="#/letters">Go to the letters</a></p></>;

  return (
    <>
      <header>
        <a className="brand" href="#/letters">Translated Letter Release Desk</a>
        <nav aria-label="Pages">{TABS.map(([id, label]) => <a key={id} href={`#/${id}`} aria-current={tab === id ? "page" : undefined}>{label}</a>)}</nav>
        <button className="second" onClick={(e) => e.detail < 2 && replace(start(), "The sample is back as it was at the start.")}>{state.own ? "Back to the sample" : "Reset sample data"}</button>
      </header>
      <main key={version}>
        <p className="data-note">{state.own ? "You are looking at your own tables. They stay in this browser tab." : "Sample: three invented agencies and invented letters. Nobody else sees your changes."}
          {!stored && " This browser does not store them, so a reload starts over."}</p>
        {said && <p className="said" role="status"><span>{said.text}</span> <button className="link" onClick={() => { setState(said.before); setSaid(null); }}>Undo</button></p>}
        {body}
      </main>
    </>
  );
}
