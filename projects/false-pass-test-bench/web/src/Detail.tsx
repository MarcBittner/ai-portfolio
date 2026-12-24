import { useRef, useState } from "react";
import * as api from "./api";
import { saveFile } from "./keep";
import type { Change, Outcome, Ran, Report, System, Test, Workspace } from "./types";
import { freeTestId, LABELS, outOfDate, putTest } from "./view";

interface Props {
  id: string; ws: Workspace; ran: Ran | null; busy: boolean;
  setWs: (ws: Workspace) => void; run: () => void; back: () => void;
  attempt: (work: () => Promise<void>) => Promise<void>;
}

const CALLS: [string, string][] = [
  ["bench.reset()", "power the module off and on, time starts at 0"],
  ["bench.wait(ms)", "let time pass"], ["bench.frames(count)", "go on to the start of a later 20 ms frame"],
  ["bench.now()", "ms since the last reset"],
  ["bench.overrun(partition, ms)", "make FLIGHT, DISPLAY or MAINT run too long once"],
  ["bench.start_delay(partition)", "worst late start in ms"],
  ["bench.miss_deadline(partition, times)", "miss one deadline per frame"],
  ["bench.restart(partition)", "command a restart"], ["bench.restarts(partition)", "restarts so far"],
  ["bench.state(partition)", '"RUNNING" or "STARTING"'],
  ["bench.write(port, value)", "send a message to a port, for example ATTITUDE"],
  ["bench.read(port)", 'gives .value and .status: "VALID", "INVALID" or "EMPTY"'],
  ["bench.send(queue, value)", '"OK" or "FULL"'], ["bench.receive(queue)", "next message, or None"],
  ["bench.stop_heartbeat()", "PRIMARY goes silent"], ["bench.resume_heartbeat()", "PRIMARY is back"],
  ["bench.active_channel()", '"PRIMARY" or "STANDBY"'], ["bench.takeover_ms()", "ms from last heartbeat to takeover, or None"],
];

export function Detail({ id, ws, ran, busy, setWs, run, back, attempt }: Props) {
  const tests = ws.tests.filter((t) => t.requirement === id);
  const [chosen, setChosen] = useState(tests[0]?.id ?? "");
  const [change, setChange] = useState<{ change: Change; before: Workspace } | null>(null);
  const [report, setReport] = useState<{ test: string; for: Ran | null; report: Report } | null>(null);
  const [copied, setCopied] = useState("");
  const systems = useRef<HTMLDivElement>(null);
  const test = tests.find((t) => t.id === chosen) ?? tests[0];
  const req = ws.requirements.find((r) => r.id === id)!;
  const old = outOfDate(ws, ran, id);
  const row = ran?.result.requirements.find((r) => r.id === id);
  const result = ran?.result.tests.find((t) => t.id === test?.id);
  const edit = (t: Test) => { setChange(null); setWs(putTest(ws, t)); };

  const strengthen = () => attempt(async () => {
    const c = await api.strengthen(ws, id, test?.id);
    setChange({ change: c, before: ws });
    setWs(putTest(ws, c.test));
    setChosen(c.test.id);
  });
  const weak = !old && row !== undefined && ["weak", "too_strict", "no_test"].includes(row.verdict);
  const removeTest = (t: Test) => {
    if (!window.confirm(`Delete ${t.id} and its script?`)) return;
    setChange(null);
    setWs({ ...ws, tests: ws.tests.filter((x) => x.id !== t.id) });
  };
  const removeRequirement = () => {
    if (!window.confirm(tests.length ? `Delete ${id} and its tests (${tests.length})?` : `Delete ${id}?`)) return;
    setWs({ ...ws, requirements: ws.requirements.filter((r) => r.id !== id), tests: ws.tests.filter((t) => t.requirement !== id) });
    back();
  };
  const blank = () => {
    const t = { id: freeTestId(ws, id), requirement: id, title: "New test", script: "def test_new(bench):\n    bench.reset()\n" };
    setWs(putTest(ws, t));
    setChosen(t.id);
  };

  return <>
    <button disabled={busy} onClick={back}>Back to the matrix</button>
    <section className="head">
      <h2>{id} <span className={`tag ${old || !row ? "stale" : row.verdict}`}>{old || !row ? "Run again" : LABELS[row.verdict]}</span></h2>
      <p>{old || !row ? "The requirement, a script or the build changed. The old result no longer counts." : row.reason}</p>
    </section>

    <div className="split">
      <div>
        <h3>Requirement</h3>
        <textarea aria-label="Requirement text" readOnly={busy} rows={3} value={req.text} maxLength={600}
          onChange={(e) => setWs({ ...ws, requirements: ws.requirements.map((r) => (r.id === id ? { ...r, text: e.target.value } : r)) })} />
        {!old && row?.meaning && <p className="quiet"><b>Read as:</b> {row.meaning}</p>}

        <h3>Test script</h3>
        {tests.length > 1 && <div className="tools left">{tests.map((t) =>
          <button key={t.id} aria-pressed={t.id === test?.id} onClick={() => { setChosen(t.id); setChange(null); }}>{t.id}</button>)}</div>}
        {test ? <>
          <p className="quiet">{test.id}: {test.title}</p>
          <Editor value={test.script} busy={busy} onChange={(script) => edit({ ...test, script })}
            mark={!old && result?.build?.result === "fail" ? result.build.line : null} />
        </> : <p>Nothing checks this requirement yet.</p>}
        <div className="tools left">
          {test && <button className={weak ? "" : "main"} disabled={busy} onClick={run}>Run on all systems</button>}
          <button className={weak || !test ? "main" : ""} disabled={busy} onClick={strengthen}>Add the missing checks</button>
          <button disabled={busy} onClick={blank}>New test</button>
          {test && <button disabled={busy} onClick={() => removeTest(test)}>Delete {test.id}</button>}
          <button disabled={busy} onClick={removeRequirement}>Delete {id}</button>
        </div>
        {test && !old && row && <p className="phone" role="status">Result: <span className={`tag ${row.verdict}`}>{LABELS[row.verdict]}</span>{" "}
          <a href="#systems" onClick={(e) => { e.preventDefault(); systems.current?.scrollIntoView(); }}>See every system</a></p>}
        {change && <div className="card" role="status">
          {change.change.added.length + change.change.removed.length === 0
            ? <p>Nothing to add. Every broken system is already caught.</p>
            : <>
              {change.change.removed.map((r) => <p key={r}>Removed <code>{r}</code>, because a system that meets the requirement fails it.</p>)}
              {change.change.added.length > 0 && <p>Checks added at the end of the script: {change.change.added.length}. They catch:</p>}
              <ul>{change.change.added.flatMap((a) => a.catches).map((c) => <li key={c}>{c}</li>)}</ul>
              <p>{old && <>Now press <b>Run on all systems</b>. </>}<button disabled={busy} onClick={() => { setWs(change.before); setChange(null); }}>Undo</button></p>
            </>}
        </div>}
        <details><summary>What a script can use</summary>
          <p>Bench calls, <code>assert</code>, <code>for</code> loops, names and whole-number arithmetic. It is plain Python, one step per line.</p>
          <div className="scroll"><table><tbody>{CALLS.map(([c, d]) => <tr key={c}><td><code>{c}</code></td><td>{d}</td></tr>)}</tbody></table></div>
        </details>
      </div>

      <div ref={systems} className={old ? "old" : ""}>
        {!result || !result.build ? <p>{result && !old ? result.reason : "Run the test to see it on every system."}</p> : <>
          <Systems title={`Build ${ran!.result.build}`} note="The software under test"
            systems={[{ ...result.build, name: `Build ${ran!.result.build}`, detail: "" }]} />
          {!old && result.verdict === "defect" && <p><button className="main" disabled={busy} onClick={() => attempt(async () => {
            const r = await api.defect(ws, result.id);
            setCopied("");
            setReport({ test: result.id, for: ran, report: r });
          })}>Write defect report</button></p>}
          {!old && report && report.test === result.id && report.for === ran && <div className="card">
            <h3>Defect report</h3>
            <pre>{report.report.markdown}</pre>
            <div className="tools left">
              <button onClick={() => copy(report.report.markdown).then(() => setCopied("Copied"), () => setCopied("Copying is blocked here. Use Download."))}>Copy</button>
              <button onClick={() => saveFile(`defect-${id}.md`, new Blob([report.report.markdown], { type: "text/markdown" }))}>Download</button>
              <span role="status">{copied}</span>
            </div>
          </div>}
          <Systems title="Systems that break the requirement" note="A useful test fails on every one" systems={result.broken} broken />
          <Systems title="Systems that meet the requirement" note="A fair test passes on every one" systems={result.conforming} />
        </>}
      </div>
    </div>
  </>;
}

// Async, so a page without a clipboard rejects instead of throwing.
const copy = async (text: string) => navigator.clipboard.writeText(text);

function Editor({ value, busy, onChange, mark }: { value: string; busy: boolean; onChange: (v: string) => void; mark: number | null }) {
  const lines = Math.max(value.split("\n").length, 6);
  return <div className="editor">
    <div className="gutter" aria-hidden="true">{Array.from({ length: lines }, (_, i) =>
      <div key={i} className={i + 1 === mark ? "mark" : ""}>{i + 1}</div>)}</div>
    <textarea aria-label="Test script" readOnly={busy} spellCheck={false} wrap="off" rows={lines} value={value} maxLength={8000}
      onChange={(e) => onChange(e.target.value)} />
  </div>;
}

function word(s: Outcome & { caught?: boolean }, broken?: boolean): [string, string] {
  if (s.result === "error" || s.result === "not_in_build") return ["Cannot run", "fail"];
  if (broken) return s.caught ? [`Caught, line ${s.line}`, "pass"] : ["Missed: the test passes", "fail"];
  return s.result === "pass" ? ["Passes", "pass"] : [`Fails, line ${s.line}`, "fail"];
}

function Systems({ title, note, systems, broken }: { title: string; note: string; systems: System[]; broken?: boolean }) {
  const [open, setOpen] = useState("");
  return <section>
    <h3>{title}</h3>
    <p className="quiet">{note}</p>
    {systems.map((s) => {
      const [text, tone] = word(s, broken);
      return <div className="system" key={s.name}>
        <button className="line" aria-expanded={open === s.name} onClick={() => setOpen(open === s.name ? "" : s.name)}>
          <span><b>{s.name}</b>{s.detail && <><br /><span className="quiet">{s.detail}</span></>}</span>
          <b className={tone}>{text}</b>
        </button>
        {open === s.name && <div className="log">
          {s.message && <p>Line {s.line}: {s.message}</p>}
          <div className="scroll"><table><tbody>{s.log.map(([t, l], i) => <tr key={i}><td>{t} ms</td><td>{l}</td></tr>)}</tbody></table></div>
          {s.log.length === 0 && <p>The bench saw nothing.</p>}
        </div>}
      </div>;
    })}
  </section>;
}
