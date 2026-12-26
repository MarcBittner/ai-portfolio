import { useState } from "react";
import { LANGUAGES } from "./logic";
import type { CodeFile, Matter, PublicFile } from "./types";

type Side = "ours" | "theirs" | "public";
const TITLES: Record<Side, string> = { ours: "Claimant's code", theirs: "Accused code", public: "Public sources" };
const LIMIT = 250_000;

export default function Setup({ matter, update, startEmpty }: { matter: Matter; update: (m: Matter, say?: string) => void; startEmpty: () => void }) {
  return (
    <section>
      <div className="bar"><h2>Use your own code</h2><button onClick={startEmpty}>Clear everything and start empty</button></div>
      <p>Add files for both sides. Shared passages then show up in the exhibit, ready to add. The comparison runs on the server that sent you this page,
        so code under a protective order belongs on a copy of this tool on your review machine.</p>
      <label className="inline">Language
        <select value={matter.language} onChange={(e) => update({ ...matter, language: e.target.value })}>
          {Object.entries(LANGUAGES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select></label>
      <div className="sides">{(["ours", "theirs", "public"] as Side[]).map((s) => <Files key={s} side={s} matter={matter} update={update} />)}</div>
    </section>
  );
}

function Files({ side, matter, update }: { side: Side; matter: Matter; update: (m: Matter, say?: string) => void }) {
  const [name, setName] = useState("");
  const [text, setText] = useState("");
  const [problem, setProblem] = useState("");
  const files: CodeFile[] = matter[side];

  const put = (added: { name: string; text: string }[]) => {
    const keep = files.filter((f) => !added.some((a) => a.name === f.name));
    const all = [...keep, ...added.map((a) => ({ ...a, dates: "", ...(side === "public" ? { kind: "open source", source: "", on: true } : {}) }))];
    if (added.some((a) => a.text.includes("\0"))) return setProblem("That is not a text file.");
    if (all.reduce((n, f) => n + f.text.length, 0) > LIMIT) return setProblem(`Too much code. The limit is ${LIMIT.toLocaleString("en-US")} characters a side.`);
    if (added.some((a) => a.name.length > 200)) return setProblem("A file name is too long. The limit is 200 characters.");
    if (all.length > 60) return setProblem("The limit is 60 files a side.");
    setProblem(""); setName(""); setText("");
    update({ ...matter, [side]: all });
  };
  const edit = (i: number, part: Partial<PublicFile>) => update({ ...matter, [side]: files.map((f, j) => (i === j ? { ...f, ...part } : f)) });

  return (
    <div className="side">
      <h3>{TITLES[side]}: {files.length}</h3>
      <ul className="files">
        {files.map((f, i) => (
          <li key={f.name}>
            <span className="bar"><b>{f.name}</b><button className="link" aria-label={`Remove ${f.name}`} onClick={() => update({ ...matter, [side]: files.filter((_, j) => j !== i) })}>Remove</button></span>
            {side === "public"
              ? <Field label="Name, licence and date" value={(f as PublicFile).source} save={(source) => edit(i, { source })} max={300} />
              : <Field label="First seen" value={f.dates} save={(dates) => edit(i, { dates })} max={4000} date />}
          </li>
        ))}
      </ul>
      <label>Add files<input type="file" multiple onChange={async (e) => {
        const chosen = Array.from(e.target.files ?? []);
        e.target.value = "";
        if (chosen.some((f) => f.size > LIMIT * 2)) return setProblem("One of the files is too large.");
        put(await Promise.all(chosen.map(async (f) => ({ name: f.name, text: await f.text() }))));
      }} /></label>
      <details><summary>Or paste code</summary>
        <label>File name<input value={name} maxLength={200} onChange={(e) => setName(e.target.value)} /></label>
        <label>Code<textarea rows={6} value={text} spellCheck={false} onChange={(e) => setText(e.target.value)} /></label>
        <button disabled={!name.trim() || !text.trim()} onClick={() => put([{ name: name.trim(), text }])}>Add this code</button>
      </details>
      {problem && <p className="error" role="alert">{problem}</p>}
    </div>
  );
}

const DATES = /^\s*$|^\s*(\d{1,6}\s*-\s*\d{1,6}\s+)?\d{4}-\d{2}-\d{2}(\s*;\s*\d{1,6}\s*-\s*\d{1,6}\s+\d{4}-\d{2}-\d{2})*\s*;?\s*$/;

function Field({ label, value, save, max, date }: { label: string; value: string; save: (v: string) => void; max: number; date?: boolean }) {
  const [text, setText] = useState(value);
  const good = !date || DATES.test(text);
  return (
    <label className="tiny">{label}
      <input value={text} maxLength={max} placeholder={date ? "2021-03-01" : "Library 1.4, MIT licence, 2016"} onChange={(e) => setText(e.target.value)}
        onBlur={() => { if (good && text !== value) save(text); }} />
      {!good && <small className="error">Write 2021-03-01, or 1-40 2021-03-01; 41-60 2022-01-10</small>}
    </label>
  );
}
