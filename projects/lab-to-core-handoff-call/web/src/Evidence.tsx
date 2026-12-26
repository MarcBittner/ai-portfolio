import { useState } from "react";
import * as api from "./api";
import type { Edit } from "./App";
import { addRun, change } from "./edit";
import type { Capability, Commit, NoteReading, NoteRun, Workspace } from "./types";

const COMMAND = "git log -50 --reverse --date=short --pretty=format:'%h|%ad|%an|%s' --name-only";
const reason = (e: unknown) => (e instanceof api.Refused ? e.problems.join(" ") : "Something went wrong on this page.");

export default function Evidence({ w, c, edit }: { w: Workspace; c: Capability; edit: Edit }) {
  return <div className="two">
    <LogBox w={w} c={c} edit={edit} />
    <NoteBox w={w} c={c} edit={edit} />
  </div>;
}

function LogBox({ w, c, edit }: { w: Workspace; c: Capability; edit: Edit }) {
  const last = c.commits[c.commits.length - 1];
  const [text, setText] = useState("");
  const [said, setSaid] = useState("");
  const [bad, setBad] = useState("");
  const [busy, setBusy] = useState(false);
  const example = () => setText(`${last.id}|${last.on}|${last.by}|${last.summary}\n${last.files.join("\n")}\n\n5d1e7a2|${w.today}|agent-41|Rename two settings\n${c.criteria[0].watches[0].replace(/^[^:/]+:\s*/, "").replace(/\/$/, "/Settings.cs")}`);
  const add = async () => {
    setBusy(true); setBad(""); setSaid("");
    try {
      const r = await api.ask<{ commits: Commit[]; said: string }>("/api/log", w, c.id, text);
      await edit("Added commits from a git log", (x) => change(x, c.id, (y) => ({ ...y, commits: r.commits, waiting: y.waiting.filter((m) => !r.commits.some((n) => n.id === m.id)) })));
      setSaid(r.said); setText("");
    } catch (e) { setBad(reason(e)); } finally { setBusy(false); }
  };
  return <div className="box">
    <h3>Add newer builds from git</h3>
    <p>Run this in the prototype's repository and paste the result. Only commits after {last.id} are added.</p>
    <code className="command">{COMMAND}</code>
    <label>Output of git log<textarea rows={6} value={text} maxLength={300000} onChange={(e) => setText(e.target.value)} /></label>
    <div className="row"><button className="main" disabled={busy || !text.trim()} onClick={() => void add()}>Add the commits</button><button onClick={example}>Fill in an example log</button></div>
    {said && <p role="status">{said}</p>}{bad && <p className="bad" role="alert">{bad}</p>}
  </div>;
}

const EMPTY: NoteRun = { criterion: null, platforms: [], sessions: null, commit: null, on: null, pass: null, result: "", testBy: null };

function NoteBox({ w, c, edit }: { w: Workspace; c: Capability; edit: Edit }) {
  const [text, setText] = useState("");
  const [read, setRead] = useState<NoteReading | null>(null);
  const [bad, setBad] = useState("");
  const [said, setSaid] = useState("");
  const [busy, setBusy] = useState(false);
  const head = c.commits[c.commits.length - 1];
  const need = c.criteria.find((k) => k.sessions === 0 && k.must) ?? c.criteria[0];
  const example = () => { setText(`${need.id} again on ${need.platforms[0]}, build ${head.id}, ${w.today}. ${need.text}: it passed, no failures${need.sessions ? `, with ${need.sessions} sessions` : ""}. Test written by Tomas.`); setRead(null); };
  const go = async () => {
    setBusy(true); setBad(""); setSaid(""); setRead(null);
    try { setRead(await api.ask<NoteReading>("/api/note", w, c.id, text)); } catch (e) { setBad(reason(e)); } finally { setBusy(false); }
  };
  return <div className="box">
    <h3>Add a run from a lab note</h3>
    <p>Paste what an engineer wrote about one test run. You check the reading before it counts.</p>
    <label>Lab note<textarea rows={6} value={text} maxLength={4000} onChange={(e) => setText(e.target.value)} /></label>
    <div className="row"><button className="main" disabled={busy || !text.trim()} onClick={() => void go()}>{busy ? "Reading" : "Read the note"}</button><button onClick={example}>Fill in an example note</button>
      <button onClick={() => { setRead({ run: EMPTY, source: "rules", why: "Filled in by hand.", missing: [] }); setBad(""); }}>Fill in by hand</button></div>
    {bad && <p className="bad" role="alert">{bad}</p>}{said && <p role="status">{said}</p>}
    {read && <RunForm key={JSON.stringify(read)} c={c} today={w.today} read={read} add={(run) => {
      void edit(`Added a run for ${run.criterion}`, (x) => change(x, c.id, (y) => addRun(y, {
        name: "Lab note", criteria: [run.criterion!], platforms: run.platforms, sessions: run.sessions ?? 0, commit: run.commit!, on: run.on!, pass: run.pass!, result: run.result.slice(0, 300), testBy: run.testBy!,
      })));
      setRead(null); setText(""); setSaid(`The run for ${run.criterion} is added.`);
    }} />}
  </div>;
}

function RunForm({ c, today, read, add }: { c: Capability; today: string; read: NoteReading; add: (r: NoteRun) => void }) {
  const [r, setR] = useState(read.run);
  const set = (x: Partial<NoteRun>) => setR({ ...r, ...x });
  const k = c.criteria.find((x) => x.id === r.criterion);
  const places = [...new Set(k ? k.platforms : c.criteria.flatMap((x) => x.platforms))];
  const chosen = r.platforms.filter((p) => places.includes(p));
  const gaps = [!k && "the criterion", chosen.length === 0 && "a platform", !r.commit && "the build", !r.on && "the date", r.pass === null && "the result", !r.testBy?.trim() && "who wrote the test", (k?.sessions ?? 0) > 0 && r.sessions === null && "the sessions"].filter(Boolean);
  return <div className="form">
    <p><span className="chip none">{read.source === "model" ? "Language model" : "No language model"}</span> {read.why}</p>
    <label>Criterion<select value={r.criterion ?? ""} onChange={(e) => set({ criterion: e.target.value || null })}><option value="">choose</option>{c.criteria.map((x) => <option key={x.id} value={x.id}>{x.id} {x.text}</option>)}</select></label>
    <fieldset><legend>Platforms</legend>{places.map((p) => <label key={p} className="tick"><input type="checkbox" checked={chosen.includes(p)} onChange={(e) => set({ platforms: e.target.checked ? [...chosen, p] : chosen.filter((x) => x !== p) })} />{p}</label>)}</fieldset>
    <div className="grid">
      <label>Build<select value={r.commit ?? ""} onChange={(e) => set({ commit: e.target.value || null })}><option value="">choose</option>{[...c.commits].reverse().map((m) => <option key={m.id} value={m.id}>{m.id}</option>)}</select></label>
      <label>Date<input type="date" value={r.on ?? ""} max={today} onChange={(e) => set({ on: e.target.value || null })} /></label>
      <label>Result<select value={r.pass === null ? "" : String(r.pass)} onChange={(e) => set({ pass: e.target.value === "" ? null : e.target.value === "true" })}><option value="">choose</option><option value="true">passed</option><option value="false">failed</option></select></label>
      <label>Sessions<input type="number" min={0} max={10000000} value={r.sessions ?? ""} onChange={(e) => { const n = Number(e.target.value); set({ sessions: e.target.value === "" || !Number.isInteger(n) || n < 0 || n > 1e7 ? null : n }); }} /></label>
      <label>Who wrote the test<input value={r.testBy ?? ""} maxLength={100} onChange={(e) => set({ testBy: e.target.value })} /></label>
    </div>
    {gaps.length > 0 && <p className="bad">Still needed: {gaps.join(", ")}.</p>}
    <button className="main" disabled={gaps.length > 0} onClick={() => add({ ...r, platforms: chosen, testBy: r.testBy!.trim() })}>Add this run</button>
  </div>;
}
