import { useEffect, useMemo, useState } from "react";
import { Decide } from "./Decide";
import { Extracts } from "./Extracts";
import { FRESH, load, save, type Desk } from "./keep";
import { ProofView } from "./ProofView";
import { TestLoad } from "./TestLoad";
import { loadFiles } from "./engine/files";
import { EMPTY_POD, runImport, type Fix } from "./engine/importer";
import { addUnitCode, readFiles, setSite, type FileName } from "./engine/parse";
import { DEFAULTS, moneyIn, plan, type Choices } from "./engine/plan";
import { prove } from "./engine/proof";

type Tab = "decide" | "load" | "proof" | "extracts";

export function App() {
  const [desk, setDesk] = useState<Desk>(load);
  const [tab, setTab] = useState<Tab>("decide");
  const [notice, setNotice] = useState("");
  const [round, setRound] = useState(0);
  useEffect(() => { if (!save(desk)) setNotice("This browser cannot store the desk, so a reload starts it again."); }, [desk]);

  const data = useMemo(() => readFiles(desk.files).data!, [desk.files]);
  const current = useMemo(() => plan(data, desk.choices), [data, desk.choices]);
  const files = useMemo(() => loadFiles(current, data), [current, data]);
  const proof = useMemo(() => prove(current, data, desk.pod), [current, data, desk.pod]);
  const money = useMemo(() => moneyIn(data.currency), [data.currency]);
  const { totals, undecided } = current;

  // Documents already loaded were built from the old choices, so a new choice empties the test environment.
  const change = (choices: Partial<Choices>, bulk = desk.bulk) => {
    const loaded = desk.results.length > 0;
    setNotice(loaded ? "A choice changed, so the test environment was emptied. Run the test load again." : "");
    setDesk({ ...desk, choices: { ...desk.choices, ...choices }, bulk, pod: EMPTY_POD, results: [], fixed: [] });
  };
  const answer = (key: string, value: string) =>
    change({ answers: { ...desk.choices.answers, [key]: value } }, desk.bulk.filter((k) => k !== key));
  // A decision can raise the next question, so proposals are taken over until none is left.
  const acceptAll = () => {
    let answers = desk.choices.answers;
    const taken: string[] = [];
    for (let open = current; open.undecided; open = plan(data, { ...desk.choices, answers })) {
      const next = open.deals.flatMap((d) => d.questions).filter((q) => !q.answer);
      answers = { ...answers, ...Object.fromEntries(next.map((q) => [q.key, q.proposal])) };
      taken.push(...next.map((q) => q.key));
    }
    change({ answers }, [...desk.bulk, ...taken]);
  };
  const run = () => {
    const { pod, results } = runImport(files, data, desk.pod);
    setNotice("");
    setDesk({ ...desk, pod, results, fixed: [] });
  };
  const fix = (f: Fix, value: string) => {
    let next = desk.files;
    if (f.kind === "unit") next = addUnitCode(next, value, f.code);
    else for (const s of data.suppliers.values())
      if (s.fusionSupplier === f.vendor && s.fusionSite === f.site) next = setSite(next, s.no, value);
    setDesk({ ...desk, files: next, fixed: [...desk.fixed, JSON.stringify(f)] });
  };
  const useFiles = (next: Record<FileName, string>) => {
    setDesk({ ...FRESH, files: next, own: true, choices: { ...DEFAULTS, cutover: desk.choices.cutover } });
    setNotice("New extracts in use. Earlier decisions and the test load were cleared.");
    setTab("decide");
  };
  const reset = () => { setDesk(FRESH); setNotice("Sample data is back to the start."); setTab("decide"); setRound(round + 1); };

  const loadedOnce = desk.results.length > 0;
  const rejected = desk.results.filter((r) => r.status === "rejected").length;
  const tabs: [Tab, string, string][] = [
    ["decide", "1 Decide", undecided ? `${undecided} open` : "done"],
    ["load", "2 Test load", !loadedOnce ? "not run" : rejected ? `${rejected} rejected` : "clean"],
    ["proof", "3 Proof", proof.gate === "no-go" ? "no-go" : proof.gate === "go" ? "go" : "go, with exceptions"],
    ["extracts", "Extracts", desk.own ? "your files" : "sample"],
  ];

  return (
    <main>
      <header>
        <h1>Agreement cutover desk</h1>
        <div className="settings">
          <label>Cutover date
            <input type="date" value={desk.choices.cutover} onChange={(e) => e.target.value && change({ cutover: e.target.value })} />
          </label>
          <label>Open orders at cutover
            <select value={desk.choices.orders} onChange={(e) => change({ orders: e.target.value as Choices["orders"] })}>
              <option value="move">Move to Fusion</option>
              <option value="finish">Finish in the old system</option>
            </select>
          </label>
          <button onClick={reset}>Reset sample data</button>
        </div>
      </header>

      <section className="verdict" aria-label="What the extracts would do">
        <p className="lead">
          {totals.asExtracted > totals.room
            ? <>Load these extracts as they stand and buyers can spend <strong>{money(totals.asExtracted - totals.room)}</strong> that is not there.</>
            : <>These extracts hold no money twice.</>}
        </p>
        <dl className="sum">
          <div><dt>Contracts plus agreements, as extracted</dt><dd>{money(totals.asExtracted)}</dd></div>
          <div className="minus"><dt>Same money recorded more than once</dt><dd>{money(totals.twice)}</dd></div>
          <div className="minus"><dt>Already spent, given back by a fresh limit</dt><dd>{money(totals.spent)}</dd></div>
          <div className="equals"><dt>Really left to spend{undecided ? ", if the proposals hold" : ""}</dt><dd>{money(totals.room)}</dd></div>
        </dl>
      </section>

      <nav aria-label="Steps">
        {tabs.map(([id, name, state]) => (
          <button key={id} aria-current={tab === id ? "page" : undefined} onClick={() => setTab(id)}>{name}<small>{state}</small></button>
        ))}
      </nav>
      <p className="notice" role="status">{notice}</p>

      {tab === "decide" && <Decide key={round} data={data} plan={current} money={money} bulk={desk.bulk} answer={answer} acceptAll={acceptAll}
        sign={(key) => change({ signedNow: [...desk.choices.signedNow, key] })}
        unsign={(key) => change({ signedNow: desk.choices.signedNow.filter((k) => k !== key) })} />}
      {tab === "load" && <TestLoad data={data} plan={current} files={files} results={desk.results} fixed={desk.fixed} run={run} fix={fix}
        empty={() => { setNotice("The test environment is empty."); setDesk({ ...desk, pod: EMPTY_POD, results: [], fixed: [] }); }}
        toProof={() => setTab("proof")} />}
      {tab === "proof" && <ProofView proof={proof} plan={current} money={money} ran={loadedOnce} />}
      {tab === "extracts" && <Extracts key={round} files={desk.files} use={useFiles} />}
    </main>
  );
}
