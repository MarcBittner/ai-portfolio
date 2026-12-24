import { useMemo, useState } from "react";
import { ChangeDesk } from "./ChangeDesk";
import { Files } from "./Files";
import { readSite } from "./core/site";
import { own, sample, useStore } from "./store";

export function App() {
  const [state, update] = useStore();
  const [view, setView] = useState<"change" | "files">("change");
  const [round, setRound] = useState(0);
  const read = useMemo(() => readSite(state.files), [state.files]);

  const restart = (next: typeof state, to: typeof view) => {
    update(() => next);
    setRound((r) => r + 1);
    setView(to);
  };

  return (
    <>
      <header className="top">
        <div>
          <strong>Stage-safe switch changes</strong>
          <span>Office and stage share these switches. Check a change here before you paste it there.</span>
        </div>
        <nav>
          <button aria-pressed={view === "change"} onClick={() => setView("change")}>Check a change</button>
          <button aria-pressed={view === "files"} onClick={() => setView("files")}>
            Building files{read.errors.length ? ` (${read.errors.length} to fix)` : ""}
          </button>
          <button className="quiet" onClick={() => restart(sample(), "change")}>Reset sample data</button>
        </nav>
      </header>
      <main key={round}>
        {view === "change"
          ? <ChangeDesk state={state} update={update} read={read} openFiles={() => setView("files")} />
          : <Files state={state} update={update} read={read} startOwn={() => restart(own(state), "files")} />}
      </main>
      <footer>Invented building, people and shoots. Configs you paste stay in this browser tab: the page has no way to send them.</footer>
    </>
  );
}
