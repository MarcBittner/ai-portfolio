import { Fragment, useEffect, useRef, useState } from "react";
import { BriefPage } from "./BriefPage";
import { FileView } from "./FileView";
import { RENEWALS, TRIAGE } from "./files";
import { OwnPage } from "./OwnPage";
import { RulePage } from "./RulePage";
import { NO_WORK, START, useHash, useStored, type State, type Work } from "./state";
import type { Rule } from "./types";

const PAGES = [
  { to: "", label: "Set the rule" },
  { to: "own", label: "Read your own" },
  { to: "brief", label: "Pod brief" },
];

const without = (shared: Rule, exception: Partial<Rule>) =>
  Object.fromEntries(Object.entries(exception).filter(([k, v]) => shared[k as keyof Rule] !== v)) as Partial<Rule>;

export function App() {
  const [state, setState] = useStored();
  const page = useHash();
  const [resets, setResets] = useState(0);
  // Coming back from a file returns to the row it was opened from, on a long list.
  const listAt = useRef(0);
  const before = useRef(page);
  useEffect(() => {
    // Newer browsers return a promise here, which an effect must not hand back to React.
    scrollTo(0, page === "" && before.current.startsWith("file/") ? listAt.current : 0);
    before.current = page;
  }, [page]);

  const update = (change: Partial<State>) => setState((s) => ({ ...s, ...change }));
  const change = (renewal: boolean) => (c: Partial<Rule>) =>
    setState((s) => {
      if (renewal) return { ...s, exception: without(s.shared, { ...s.exception, ...c }) };
      const shared = { ...s.shared, ...c };
      return { ...s, shared, exception: without(shared, s.exception) };
    });
  const ruleFor = (renewal: boolean): Rule => (renewal ? { ...state.shared, ...state.exception } : state.shared);
  const setWork = (id: string) => (w: Work) => setState((s) => ({ ...s, work: { ...s.work, [id]: w } }));
  const reset = () => {
    setState(START);
    setResets((n) => n + 1); // A new key also clears half-typed fields.
    location.hash = "#/";
  };

  const id = page.startsWith("file/") ? page.slice(5) : "";
  const renewal = RENEWALS.some((s) => s.id === id);
  const file = [...TRIAGE, ...RENEWALS].find((s) => s.id === id);
  const current = PAGES.some((p) => p.to === page) ? page : "";

  let body;
  if (page === "own") body = <OwnPage key={state.own ? "read" : "new"} {...{ state, update }} rule={state.shared} setRule={change(false)} limits={state.limits} work={state.work.own ?? NO_WORK} setWork={setWork("own")} />;
  else if (page === "brief") body = <BriefPage state={state} />;
  else if (file)
    body = (
      <main>
        <p className="back"><a href="#/">Back to the rule and all files</a></p>
        <h1>{file.insured} <span className="soft">{file.place}</span></h1>
        <FileView key={id} s={file} rule={ruleFor(renewal)} limits={state.limits} work={state.work[id] ?? NO_WORK} setWork={setWork(id)} setRule={change(renewal)} />
      </main>
    );
  else body = <RulePage state={state} rule={ruleFor(state.set === "renewals")} update={update} setRule={change(state.set === "renewals")} onOpen={() => (listAt.current = scrollY)} />;

  return (
    <>
      <header>
        <a className="brand" href="#/">Underwriting handoff rule desk</a>
        <nav aria-label="Pages">
          {PAGES.map(({ to, label }) => (
            <a key={to} href={`#/${to}`} aria-current={to === current ? "page" : undefined}>{label}</a>
          ))}
        </nav>
        <button onClick={reset}>Reset sample data</button>
      </header>
      <Fragment key={resets}>{body}</Fragment>
      <footer>All businesses, documents and numbers are invented. Sample files arrived on 18 December 2026. Your changes stay in this browser tab.</footer>
    </>
  );
}
