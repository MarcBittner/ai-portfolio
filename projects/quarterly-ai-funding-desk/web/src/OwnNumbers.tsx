import { useEffect, useState } from "react";
import type { Change } from "./App";
import { readTable, Refused, writeTable } from "./api";
import type { Desk } from "./types";

export function OwnNumbers({ desk, change, done }: { desk: Desk; change: Change; done: () => void }) {
  const [text, setText] = useState("");
  const [problems, setProblems] = useState<string[]>([]);
  useEffect(() => {
    let here = true;
    writeTable(desk).then((r) => { if (here) setText(r.text); }, () => undefined);
    return () => { here = false; };
  }, [desk]);
  const use = async () => {
    try {
      const table = await readTable(text);
      setProblems([]);
      if (await change((d) => ({ ...d, recorded: null, agenda: { ...d.agenda, ...table, force: [], out: [] } }))) done();
    } catch (e) {
      setProblems(e instanceof Refused ? e.problems : ["The table could not be read."]);
    }
  };
  const load = async (f: File | undefined) => {
    if (!f) return;
    if (f.size > 150_000) return setProblems([`${f.name} is too large for one agenda.`]);
    setText(await f.text());
    setProblems([]);
  };
  return (
    <section className="panel">
      <h2>Use your own numbers</h2>
      <p>One line for each ask, at most 16. Paste cells from a spreadsheet, open a CSV file, or change the table below. The first line names
        the columns. Only id, name, stage (idea, pilot or live) and evidence (measured, no_baseline or estimate) are required. An ask
        with no owner is held until it has one.
        The days and the funding of the teams stay as they are now, and you can change them below. The server works out the plan and does not
        store the table.</p>
      <textarea aria-label="Table of asks" rows={9} wrap="off" spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} />
      {problems.length > 0 && <ul className="wrong" role="alert">{problems.map((p) => <li key={p}>{p}</li>)}</ul>}
      <div className="row">
        <button className="main" onClick={() => void use()}>Use this table</button>
        <label className="file">Open a CSV file<input type="file" accept=".csv,.tsv,.txt,text/csv" onChange={(e) => { void load(e.target.files?.[0]); e.target.value = ""; }} /></label>
        <button onClick={done}>Close</button>
      </div>
    </section>
  );
}
