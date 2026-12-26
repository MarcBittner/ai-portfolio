import { useMemo, useState } from "react";
import { isMonday } from "./dates.ts";
import { COLUMNS, FILES, read } from "./parse.ts";
import type { File as Table, Texts } from "./parse.ts";
import { SAMPLE, SAMPLE_MONDAY } from "./sample.ts";

export interface Draft { texts: Texts; monday: string }

const ABOUT: Record<Table, { title: string; text: string }> = {
  launches: { title: "Launches", text: "One line per launch. The last five columns are the days of each craft that one test round takes. The order of the lines is the order in which launches get people today." },
  parts: { title: "Parts of each launch", text: "What is tested on its own. bar is the share of cases that must pass, in per cent. fee_share is the per cent of the fee that waits if the part is held. fallback says what the client could accept: none, hold, check or both." },
  tests: { title: "Test rounds", text: "How many cases passed, per part and round. Two rounds are enough for a forecast; it uses the last three." },
  crew: { title: "Crew", text: "Days a week you have in each craft, and what a freelancer costs and how soon one can start." },
};
const BIGGEST = 200_000;

interface Props {
  draft: Draft;
  onDraft: (change: (d: Draft) => Partial<Draft>) => void;
  onUse: (texts: Texts, monday: string, own: boolean) => void;
}

export function DataPage({ draft: { texts, monday }, onDraft, onUse }: Props) {
  const [wrong, setWrong] = useState("");
  const { faults, studio } = useMemo(() => read(texts, monday), [texts, monday]);
  const day = isMonday(monday);

  const load = async (file: Table, picked: globalThis.File | undefined) => {
    if (!picked) return;
    if (picked.size > BIGGEST) return setWrong(`${picked.name} is too large. A table may have ${BIGGEST / 1000} KB.`);
    const text = await picked.text();
    if (text.includes("\0") || text.includes("\uFFFD")) return setWrong(`${picked.name} is not a text file. Save the sheet as CSV first.`);
    setWrong("");
    onDraft((d) => ({ texts: { ...d.texts, [file]: text } }));
  };

  return (
    <main>
      <section className="brief">
        <h1>Put your own week in</h1>
        <p className="lead">Four tables, as CSV or pasted from a spreadsheet. They stay in this browser tab. Only when you ask for a client note does the page send that one launch to its server.</p>
      </section>
      <section className="use">
        <label>Week starting on Monday <input type="date" value={monday} onChange={(e) => onDraft(() => ({ monday: e.target.value }))} /></label>
        <button className="main" disabled={!studio || !day} onClick={() => onUse(texts, monday, FILES.some((f) => texts[f] !== SAMPLE[f]) || monday !== SAMPLE_MONDAY)}>Use this data</button>
        <button onClick={() => { onDraft(() => ({ texts: SAMPLE, monday: SAMPLE_MONDAY })); setWrong(""); }}>Put the sample back</button>
        <div role="status">
          {!day && <p className="late">Pick a date that is a Monday.</p>}
          {wrong && <p className="late">{wrong}</p>}
          {faults.length ? (
            <ul className="late">{faults.map((f, i) => <li key={i}><b>{ABOUT[f.file].title}, line {f.line}:</b> {f.text}</li>)}</ul>
          ) : <p className="good">All four tables read well: {studio!.jobs.length} launches.</p>}
        </div>
      </section>
      {FILES.map((f) => (
        <section key={f}>
          <h2>{ABOUT[f].title}</h2>
          <p>{ABOUT[f].text}</p>
          <p className="fine">Columns: {COLUMNS[f].join(", ")}</p>
          <textarea className="csv" rows={Math.min(14, texts[f].split("\n").length + 1)} spellCheck={false} wrap="off" aria-label={ABOUT[f].title}
            value={texts[f]} onChange={(e) => onDraft((d) => ({ texts: { ...d.texts, [f]: e.target.value } }))} />
          <label className="file">Load a CSV file <input type="file" accept=".csv,.tsv,.txt,text/csv" onChange={(e) => {
            void load(f, e.target.files?.[0]);
            e.target.value = "";
          }} /></label>
        </section>
      ))}
    </main>
  );
}
