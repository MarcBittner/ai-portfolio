import { useState } from "react";
import { call } from "./api";
import type { Report, ScreenCheck } from "./types";
import { headline, NAMES, plain } from "./view";

const folder = { webkitdirectory: "" } as Record<string, string>;

const sample = async (name: string) => {
  const response = await fetch(`/api/samples/${name}`);
  if (!response.ok) throw new Error(`The sample ${name} could not be loaded`);
  return response.text();
};

export function Own({ library }: { library: string }) {
  return (
    <>
      <Files />
      <Android />
      <section className="card">
        <h2>In a release pipeline</h2>
        <p>The same check as a command. It exits with 1 when an answer has one of the listed verdicts, and with 2 when a file
          could not be read.</p>
        <pre>answer-replay check --map new.json --answers answers/ --fail-on wrong-result,not-possible</pre>
        <h3>From an MCP client</h3>
        <p>Streamable HTTP, no key. This address reads your copy, with the repairs you approved. An assistant can read answers
          but cannot approve one. The address stops working some time after you leave.</p>
        <pre>{JSON.stringify({ mcpServers: { "support-answers": { type: "http", url: `${location.origin}/mcp?library=${library}` } } }, null, 2)}</pre>
      </section>
    </>
  );
}

function Files() {
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const check = async (files: () => Promise<FormData>) => {
    setBusy(true); setError(""); setReport(null);
    try { setReport(await call<Report>("/api/check", await files())); } catch (x) { setError((x as Error).message); }
    setBusy(false);
  };
  const samples = async () => {
    const sent = new FormData();
    sent.append("new_map", new Blob([await sample("8.4.0.json")]), "8.4.0.json");
    sent.append("old_map", new Blob([await sample("8.3.0.json")]), "8.3.0.json");
    sent.append("pasted", await sample("answers.md"));
    return sent;
  };
  const submit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const given = new FormData(e.currentTarget);
    const sent = new FormData();
    for (const [key, value] of given) {
      // An empty file field still sends a nameless file, and a folder brings files that are not answers.
      if (value instanceof File && (!value.name || (key === "answers" && !/\.(md|markdown|txt)$/i.test(value.name)))) continue;
      sent.append(key, value);
    }
    await check(async () => sent);
  };
  return (
    <section className="card">
      <h2>Check your own answers</h2>
      <p>Bring a map of the new build and your answers. Nothing you send is stored. This tool starts where a map exists: it
        does not explore an app by itself.</p>
      <p>Samples: <a href="/api/samples/8.3.0.json">old map</a>, <a href="/api/samples/8.4.0.json">new map</a>,{" "}
        <a href="/api/samples/answers.md">answers</a>. <a href="/api/samples/format.md">How the files are written</a></p>
      <form onSubmit={submit}>
        <label>New map (JSON) <input type="file" name="new_map" accept=".json,application/json" required /></label>
        <label>Old map (JSON, optional) <input type="file" name="old_map" accept=".json,application/json" /></label>
        <label>Folder of answers (Markdown) <input type="file" name="answers" multiple {...folder} /></label>
        <label>Or paste answers <textarea name="pasted" rows={6} spellCheck={false}
          placeholder={"---\nid: H-1\ntitle: Pause my plan\ngoal: plan_state = paused\nmay_change: nothing else\n---\n1. Open **Plan**.\n2. Tap **Pause**."} /></label>
        <button disabled={busy}>{busy ? "Checking" : "Check these answers"}</button>{" "}
        <button type="button" className="quiet" disabled={busy} onClick={() => check(samples)}>Try it with the sample files</button>
      </form>
      {error && <p role="alert">{error}</p>}
      {report && (
        <>
          <p className="headline">{headline(report)}</p>
          {(report.could_not_read ?? []).map((x) => <p key={x} role="alert">Could not read {x}</p>)}
          <div className="scroll"><table>
            <thead><tr><th>Answer</th><th>Old build</th><th>New build</th><th>Why</th><th>Repair</th></tr></thead>
            <tbody>{report.answers.map((r) => (
              <tr key={r.id}>
                <td>{r.id}<br />{r.title}</td>
                <td>{r.before ? NAMES[r.before] : "no map"}</td>
                <td><span className={`badge v-${r.verdict}`}>{NAMES[r.verdict]}</span></td>
                <td>{plain(r.explanation)}</td>
                <td>{r.repair ? <>{r.repair.message}{r.repair.markdown && (
                  <details><summary>Repaired answer</summary><pre>{r.repair.markdown}</pre></details>)}</> : ""}</td>
              </tr>))}</tbody>
          </table></div>
        </>
      )}
    </section>
  );
}

function Android() {
  const [xml, setXml] = useState("");
  const [answer, setAnswer] = useState("");
  const [result, setResult] = useState<ScreenCheck | null>(null);
  const [error, setError] = useState("");
  const fill = async () => {
    setError(""); setResult(null);
    try { setXml(await sample("screen.xml")); setAnswer(await sample("answer.md")); } catch (x) { setError((x as Error).message); }
  };
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(""); setResult(null);
    try { setResult(await call<ScreenCheck>("/api/screen-check", { xml, answer })); } catch (x) { setError((x as Error).message); }
  };
  return (
    <section className="card">
      <h2>Check one screen from a real Android phone</h2>
      <p>Run <code>adb shell uiautomator dump /dev/tty</code> and paste what it prints. One screen has no routes, so this
        compares names and nothing more.</p>
      <form onSubmit={submit}>
        <label>Screen (XML) <textarea rows={5} value={xml} required spellCheck={false} onChange={(e) => setXml(e.target.value)} /></label>
        <label>One answer (Markdown) <textarea rows={5} value={answer} required spellCheck={false}
          onChange={(e) => setAnswer(e.target.value)} /></label>
        <button>Check this screen</button>{" "}
        <button type="button" className="quiet" onClick={fill}>Fill in a sample</button>
      </form>
      {error && <p role="alert">{error}</p>}
      {result && (
        <>
          <p className="headline">{result.scope[0].toUpperCase() + result.scope.slice(1)}.</p>
          <div className="scroll"><table>
            <thead><tr><th>Step</th><th>Control</th><th>Found</th><th>Note</th></tr></thead>
            <tbody>{result.steps.map((s) => <tr key={`${s.step}${s.control}`}><td>{s.step}</td><td><b>{s.control}</b></td>
              <td>{s.status}</td><td>{s.note}</td></tr>)}</tbody>
          </table></div>
          {result.could_not_read.length > 0 && <><h3>Could not read</h3>
            <ul>{result.could_not_read.map((x) => <li key={x}>{x}</li>)}</ul></>}
        </>
      )}
    </section>
  );
}
