import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { call, type Setup } from "./api";
import { CallPage, OwnPage } from "./CallPage";
import { Desk } from "./Desk";
import { Rules } from "./Rules";
import { Score } from "./Score";
import { fresh, load, save, type State } from "./store";
import "./style.css";

export type Shared = { setup: Setup; state: State; change: (f: (s: State) => State) => void };

const where = () => window.location.hash.replace(/^#\/?/, "");
const TABS = [
  { to: "", name: "Today" }, { to: "own", name: "Check a call" },
  { to: "results", name: "Test results" }, { to: "rules", name: "Deadline rules" }];

function App() {
  const [setup, setSetup] = useState<Setup>();
  const [error, setError] = useState("");
  const [state, setState] = useState(load);
  const [route, setRoute] = useState(where);
  const [resets, setResets] = useState(0);
  useEffect(() => {
    call<Setup>("/api/setup").then(setSetup).catch((e) => setError(e.message));
    const go = () => { setRoute(where()); window.scrollTo(0, 0); };
    window.addEventListener("hashchange", go);
    return () => window.removeEventListener("hashchange", go);
  }, []);
  useEffect(() => save(state), [state]);

  function reset() {
    setState(fresh());
    setResets(resets + 1);
    window.location.hash = "#/";
  }

  let page = <p className="wait">{error || "Loading today's calls."}</p>;
  if (setup) {
    const shared = { setup, state, change: setState };
    const id = route.startsWith("call/") ? route.slice(5) : "";
    const sample = [...setup.desk, ...setup.past].find((c) => c.id === id);
    page = sample ? <CallPage key={id} sample={sample} {...shared} />
      : route === "own" ? <OwnPage {...shared} />
      : route === "results" ? <Score {...shared} />
      : route === "rules" ? <Rules setup={setup} />
      : <Desk {...shared} />;
  }
  const tab = route.startsWith("call/T") ? "" : route.startsWith("call/P") ? "results" : route;
  return (
    <>
      <header>
        <a className="brand" href="#/">Turned-away caller recheck</a>
        <nav>
          {TABS.map(({ to, name }) => (
            <a key={to} href={`#/${to}`} aria-current={tab === to ? "page" : undefined}>{name}</a>))}
        </nav>
        <button className="quiet" onClick={reset}>Reset sample data</button>
      </header>
      <main key={resets}>{page}</main>
      <footer>All callers and calls are invented. This sorts calls for people to act on. It is not legal advice.</footer>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
