import { useCallback, useEffect, useRef, useState } from "react";
import { type Files, type Plan, type Side, get } from "./api";
import { EditTable, KeyPanel, SidePanel } from "./Panels";
import { OwnFiles } from "./OwnFiles";
import { FATE, headline, keyWords, name, plural, when } from "./view";

const SAMPLES = { number: "Row number as key", hash: "Hash with a date in it" };
type Source = keyof typeof SAMPLES | "own";

export default function App() {
  const [source, setSource] = useState<Source>("number");
  const [files, setFiles] = useState<Files | null>(null);
  const [withLate, setWithLate] = useState(false);
  const [columns, setColumns] = useState<string[]>([]);
  const [wins, setWins] = useState<Record<string, Side>>({});
  const [plan, setPlan] = useState<Plan | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const turn = useRef(0);

  const load = useCallback(async (next: Source, own?: Files) => {
    const id = ++turn.current;
    setBusy(true);
    setError("");
    try {
      const f = own ?? (await get<Files>(`/api/sample/${next}`));
      if (id !== turn.current) return;
      setSource(next); setFiles(f); setWithLate(false); setColumns([]); setWins({}); setPlan(null);
    } catch (e) {
      if (id === turn.current) { setError((e as Error).message); setBusy(false); }
    }
  }, []);
  useEffect(() => { void load("number"); }, [load]);

  useEffect(() => {
    if (!files) return;
    const id = ++turn.current;
    setBusy(true);
    get<Plan>("/api/plan", { ...files, late: withLate ? files.late : "", columns, wins })
      .then((p) => { if (id === turn.current) { setPlan(p); setError(""); } })
      .catch((e: Error) => { if (id === turn.current) { setPlan(null); setError(e.message); } })
      .finally(() => { if (id === turn.current) setBusy(false); });
  }, [files, withLate, columns, wins]);

  useEffect(() => {
    if (error) document.getElementById("error")?.scrollIntoView({ block: "center", behavior: "smooth" });
  }, [error]);

  const save = (file: string) => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([plan!.files![file]], { type: "text/plain" }));
    a.download = file;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  const h = plan && headline(plan);
  const best = plan?.search.best;
  const lateCount = files ? files.late.trim().split("\n").length - 1 : 0;
  const behind = plan?.edits.filter((e) => e.fate !== "move" && e.fate !== "undecided") ?? [];
  const toDecide = () => document.getElementById("sides")?.scrollIntoView({ behavior: "smooth" });

  return (
    <>
      <header>
        <div>
          <h1>Will people's edits survive this merge?</h1>
          <p>For the engineer who changes a pipeline behind an object type that people edit. The platform stores each edit under the object's primary key.
            When a build hands out other keys, the edits land on other objects. Here you see which ones, before you merge, and get the files that move them.</p>
        </div>
        <button className="quiet" onClick={() => void load("number")}>Reset sample data</button>
      </header>
      <main aria-busy={busy}>
        <nav aria-label="Data">
          {(Object.keys(SAMPLES) as (keyof typeof SAMPLES)[]).map((s) => <button key={s} aria-pressed={source === s} onClick={() => void load(s)}>{SAMPLES[s]}</button>)}
          <button aria-pressed={source === "own"} onClick={() => document.getElementById("own")?.scrollIntoView({ behavior: "smooth" })}>Your own files</button>
          <span>{source === "own" ? "Your files are sent to the server to be compared. It keeps no copy." : "An invented buying desk: planners edit order lines that come from an ERP system each night."}</span>
        </nav>
        {error && <p className="error" id="error" role="alert">{error}</p>}
        {!plan && !error && <p>Comparing the builds…</p>}
        {plan && h && (
          <>
            <section className={`verdict ${h.tone}`} aria-live="polite">
              <div><h2>{h.title}</h2><p>{h.text}</p></div>
              {best && !plan.tried_key?.ok && plan.verdict === "stop" && <button className="main" onClick={() => setColumns(best.columns)}>Use {keyWords(best.columns)}</button>}
              {!best && plan.tried_key && !plan.tried_key.ok && <button className="main" onClick={() => setColumns([])}>Go back to {plan.old_key}</button>}
              {plan.verdict === "decide" && <button className="main" onClick={toDecide}>Go to step 3</button>}
              {plan.verdict === "ready" && <a className="button" href="#files">Go to the files</a>}
            </section>
            {plan.edits.length > 0 && <EditTable plan={plan} />}
            <KeyPanel plan={plan} columns={columns} choose={setColumns} />
            {plan.verdict !== "fine" && plan.properties.length > 0 && <SidePanel plan={plan} wins={wins} choose={(p, s) => setWins((w) => ({ ...w, [p]: s }))} />}
            {plan.verdict !== "fine" && plan.edits.length > 0 && (
              <section id="files">
                <h2>4. Move the edits</h2>
                {files!.late.trim() && source !== "own" && (
                  <p>People kept working after the export.{" "}
                    <button disabled={withLate} onClick={() => setWithLate(true)}>{withLate ? `${plural(lateCount, "later edit")} added` : `Add the ${plural(lateCount, "edit")} made since`}</button></p>)}
                {source === "own" && files!.late.trim() && !withLate && <p><button onClick={() => setWithLate(true)}>Add the {plural(lateCount, "edit")} made since</button></p>}
                {!plan.files ? <p className="wait">The files appear here when the key holds and each property has a side.</p> : (
                  <>
                    <ol className="steps">
                      <li>Switch the edit actions off in the app. An edit made after {when(plan.last_edit)} is not in this plan.</li>
                      <li>Merge the branch with <b>transform.py</b> in front of the object type. <button onClick={() => save("transform.py")}>Download transform.py</button></li>
                      {plan.properties.filter((p) => p.in_source && (p.choice === "column" || p.choice === "row")).map((p) => (
                        <li key={p.name}>Give {p.name} a backing dataset of its own, together with {p.choice === "row" ? plan.changed_at : `${p.name}_changed_at`}, and let the newer value win there. The platform sets the winning side per dataset, not per property.</li>))}
                      {plan.reused > 0 && <li>Delete the old edits first. {plural(plan.reused, "edit")} sit under a key that the new keys use again for an object, so they would show there.</li>}
                      <li>Apply the {plan.totals.fates.move} edits through the app's own edit action. <button onClick={() => save("edits_to_apply.csv")}>Download edits_to_apply.csv</button></li>
                      <li>Compare a few objects with the table above, then switch the edit actions on.</li>
                    </ol>
                    <h3>What stays behind</h3>
                    <ul className="behind">{behind.map((e) => <li key={e.edit_id}><b>{FATE[e.fate]}</b> {e.edited_by}, {e.property} "{e.value}" on {name(e.made_on) || `key ${e.key}`}<small>{e.why}</small></li>)}
                      {!behind.length && <li>Nothing.</li>}</ul>
                    <details><summary>Read transform.py</summary><pre>{plan.files["transform.py"]}</pre></details>
                  </>)}
              </section>)}
          </>
        )}
        {files && <OwnFiles key={source + files.builds.length + files.edits.length} files={files} use={(f) => void load("own", f)} />}
      </main>
    </>
  );
}
