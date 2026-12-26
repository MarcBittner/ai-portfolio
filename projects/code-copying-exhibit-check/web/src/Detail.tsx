import { useEffect, useState, type RefObject } from "react";
import { CALLS, isOpen, lines, markWords, pieces, status } from "./logic";
import type { Call, Cite, CodeFile, Entry, Finding, Matter, Passage, Result } from "./types";

interface Props {
  box: RefObject<HTMLElement>; matter: Matter; result: Result; entry?: Entry; found?: Finding; passage?: Passage; note: string;
  next: (() => void) | null; close: () => void; undo: (() => void) | null; follow: () => void; add: () => void;
  edit: (part: Partial<Entry>) => void; drop: () => void;
}

export default function Detail({ box, matter, result, entry, found, passage, note, next, close, undo, follow, add, edit, drop }: Props) {
  const [why, setWhy] = useState(entry?.reason ?? "");
  const [editing, setEditing] = useState(false);
  const f = found;
  const open = f && isOpen(f);
  const button = !f?.fix ? "" : f.status === "narrow" ? `Cite ${lines(f.fix.ours!)} and ${lines(f.fix.theirs!)}`
    : f.status === "restore" ? `Put ${lines(f.fix.ours!)} back in as copied` : `Take it out: ${CALLS[f.fix.call].toLowerCase()}`;
  const source = passage?.source ?? result.passages.find((p) => p.source && p.ours.file === passage?.ours.file && p.theirs.file === passage?.theirs.file)?.source;
  const pub = matter.public.find((p) => p.name === source);
  const pubLines = new Map<number, string>();
  if (pub && passage) {
    for (const p of result.passages) if (p.source === pub.name && p.ours.file === passage.ours.file) for (const [a, b] of p.public_lines) for (let n = a; n <= b; n++) pubLines.set(n, "public");
  }
  // For lines that are not public, show where they would stand in the public file.
  const pubStarts = result.passages.filter((p) => pub && p.source === pub.name && p.ours.file === passage?.ours.file).map((p) => p.public_lines[0]?.[0] ?? 1);
  return (
    <section ref={box} className="anchor detail">
      <div className="bar">
        <h2>{entry ? `Entry ${entry.id}` : "Shared passage that nobody cited"} {f && <span className={`tag ${open ? "bad" : f.status === "overruled" ? "warn" : "ok"}`}>{f.head}</span>}</h2>
        <button onClick={close}>Close</button>
      </div>
      <p className="finding">{f ? f.text : passage?.text}</p>
      {(passage || f?.question) && (
        <dl className="cross">
          <dt>The question to expect</dt><dd>"{f?.question ?? passage?.question}"</dd>
          <dt>What the file lets you answer</dt><dd>{f?.answer ?? passage?.answer}</dd>
        </dl>
      )}
      {note && <p className="note" role="status">{note}</p>}
      <div className="btns">
        {open && <button className="main" onClick={follow}>{button}</button>}
        {!entry && <button className="main" onClick={add}>Add to the exhibit</button>}
        {next && <button className={open || !entry ? "" : "main"} onClick={next}>Next problem</button>}
        {undo && <button onClick={undo}>Undo</button>}
      </div>

      {entry && (
        <div className="own">
          <Said value={entry.what} save={(what) => edit({ what })} />
          {f && f.wording.length > 0 && <p className="error">"{f.wording.join('", "')}" is a conclusion for the court. Say what the code shows.</p>}
          {(open || f?.status === "overruled") && (
            <details open={f?.status === "overruled"}>
              <summary>Keep the call as it is, and say why</summary>
              <label>The reason, as it will stand in the memo
                <textarea rows={2} maxLength={600} value={why} onChange={(e) => setWhy(e.target.value)} /></label>
              <button disabled={why.trim().length < 15 || why === entry.reason} onClick={() => edit({ reason: why })}>Keep the call with this reason</button>
              {entry.reason && <button onClick={() => { setWhy(""); edit({ reason: "" }); }}>Drop the reason</button>}
              {why.trim().length < 15 && <small> At least 15 characters.</small>}
            </details>
          )}
          <button className="link" onClick={() => setEditing(!editing)}>{editing ? "Hide the citation" : "Change the citation or the call"}</button>
          {editing && (
            <div className="rules">
              <CiteFields label="Claimant" cite={entry.ours} files={matter.ours} save={(ours) => edit({ ours })} />
              <CiteFields label="Accused" cite={entry.theirs} files={matter.theirs} save={(theirs) => edit({ theirs })} />
              <label>Call
                <select value={entry.call} onChange={(e) => edit({ call: e.target.value as Call })}>
                  {Object.entries(CALLS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                </select></label>
              <button onClick={drop}>Delete this entry</button>
            </div>
          )}
        </div>
      )}

      {passage && passage.marks.length > 0 && (
        <ul className="marks">
          {passage.marks.map((m) => (
            <li key={m.kind}><b>{m.title[0].toUpperCase() + m.title.slice(1)}</b>{m.count && ` (${m.count})`}
              <span>{m.items.join(" · ")}</span></li>
          ))}
        </ul>
      )}
      <div className={`panes ${pub ? "three" : ""}`}>
        <Code title="Claimant" file={matter.ours.find((x) => x.name === (passage?.ours.file ?? entry?.ours.file))} date={passage?.ours.date}
          state={passage ? status(result, passage.id, "ours") : new Map()} cited={entry?.ours} words={passage ? markWords(passage, 0) : []} from={passage?.ours.lines[0]?.[0]} />
        <Code title="Accused" file={matter.theirs.find((x) => x.name === (passage?.theirs.file ?? entry?.theirs.file))} date={passage?.theirs.date}
          state={passage ? status(result, passage.id, "theirs") : new Map()} cited={entry?.theirs} words={passage ? markWords(passage, 1) : []} from={passage?.theirs.lines[0]?.[0]} />
        {pub && <Code title="Public" file={pub} state={pubLines} words={[]} caption={pub.source} from={passage?.public_lines[0]?.[0] ?? Math.max(1, ...pubStarts)} />}
      </div>
      <ul className="legend dark">
        <li><i className="b-stands" /> shared, can be defended</li><li><i className="b-public" /> in a public source</li>
        <li><i className="b-before" /> accused side had it already</li><li><i className="b-thin" /> common shape</li>
        <li><mark>marked</mark> what both sides share</li><li><i className="cited" /> lines the entry cites</li>
      </ul>
    </section>
  );
}

function Said({ value, save }: { value: string; save: (v: string) => void }) {
  const [text, setText] = useState(value);
  useEffect(() => setText(value), [value]);
  return (
    <label>What this code does, in one sentence for a reader who does not program
      <span className="row"><input value={text} maxLength={600} placeholder="For example: finds the cheapest place for a new stop in a day's route"
        onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") save(text); }} />
        <button disabled={text === value} onClick={() => save(text)}>Save the sentence</button></span></label>
  );
}

function CiteFields({ label, cite, files, save }: { label: string; cite: Cite; files: CodeFile[]; save: (c: Cite) => void }) {
  const [a, setA] = useState(String(cite.lines[0]));
  const [b, setB] = useState(String(cite.lines[1]));
  useEffect(() => { setA(String(cite.lines[0])); setB(String(cite.lines[1])); }, [cite.lines[0], cite.lines[1]]);
  const good = /^\d{1,6}$/.test(a) && /^\d{1,6}$/.test(b) && Number(a) >= 1 && Number(a) <= Number(b);
  return (
    <fieldset><legend>{label}</legend>
      <select aria-label={`${label} file`} value={cite.file} onChange={(e) => save({ ...cite, file: e.target.value })}>
        {!files.some((f) => f.name === cite.file) && <option>{cite.file}</option>}
        {files.map((f) => <option key={f.name}>{f.name}</option>)}
      </select>
      <span className="row">
        <input aria-label={`${label} first line`} inputMode="numeric" value={a} onChange={(e) => setA(e.target.value)} />
        <input aria-label={`${label} last line`} inputMode="numeric" value={b} onChange={(e) => setB(e.target.value)} />
        <button disabled={!good} onClick={() => save({ ...cite, lines: [Number(a), Number(b)] })}>Set lines</button>
      </span>
      {!good && <small className="error">The first line must be a number, and not after the last.</small>}
    </fieldset>
  );
}

interface CodeProps { title: string; file?: CodeFile; state: Map<number, string>; cited?: Cite; words: string[]; from?: number; date?: string; caption?: string }

function Code({ title, file, state, cited, words, from, date, caption }: CodeProps) {
  const [box, setBox] = useState<HTMLElement | null>(null);
  useEffect(() => {
    const row = box?.querySelector<HTMLElement>(`[data-n="${from}"]`);
    if (box && row) box.scrollTop = Math.max(0, row.offsetTop - 46);
  }, [box, from, file?.name]);
  if (!file) return <div className="pane"><h3>{title}</h3><p>This file is not in the matter.</p></div>;
  return (
    <div className="pane">
      <h3>{title}: {file.name}</h3>
      <small>{caption ?? (date ? `First seen ${date}` : "No date given")}</small>
      <div className="code" ref={setBox} tabIndex={0} aria-label={`${title} code`}>
        {file.text.split("\n").slice(0, 6000).map((text, i) => {
          const n = i + 1, s = state.get(n) ?? "";
          const inside = cited && cited.file === file.name && n >= cited.lines[0] && n <= cited.lines[1];
          return (
            <div key={n} data-n={n} className={`l ${s && `s-${s}`} ${inside ? "in" : ""}`}><i>{n}</i><code>
              {(s === "stands" || s === "before") ? pieces(text, words).map((p, k) => (p.mark ? <mark key={k}>{p.text}</mark> : p.text)) : text}{"\n"}</code></div>
          );
        })}
      </div>
    </div>
  );
}
