import { useEffect, useMemo, useState } from "react";
import { ChangeDesk } from "./ChangeDesk";
import { Files } from "./Files";
import { readSite } from "./core/site";
import { own, sample, useStore } from "./store";

type View = "change" | "files";
const here = (): View => (location.hash === "#files" ? "files" : "change");

export function App() {
  const [state, update] = useStore();
  const [view, show] = useState(here);
  useEffect(() => {
    const follow = () => show(here());
    addEventListener("popstate", follow);
    return () => removeEventListener("popstate", follow);
  }, []);
  const setView = (to: View) => {
    if (to !== here()) history.pushState(null, "", to === "files" ? "#files" : location.pathname);
    show(to);
  };
  const [round, setRound] = useState(0);
  const read = useMemo(() => readSite(state.files), [state.files]);

  const restart = (next: typeof state, to: View) => {
    const own = JSON.stringify(state.files) !== JSON.stringify(sample().files);
    if (own && !confirm("This throws away your own building files. Go on?")) return;
    update(() => next);
    setRound((r) => r + 1);
    setView(to);
  };

  return (
    <>
      <header className="top">
        <div>
          <strong>Stage-safe switch changes</strong>
          <span>For the IT manager whose office and stages share the same switches. Check a change here before you paste it there.</span>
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
      <footer>Invented building, people and shoots. Configs you paste stay in this browser tab. The page sends them nowhere.</footer>
    </>
  );
}
