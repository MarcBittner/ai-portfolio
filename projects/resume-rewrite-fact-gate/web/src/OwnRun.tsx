import { useRef, useState } from "react";
import { call } from "./api";
import type { OwnLine, Suite } from "./types";

type CaseResult = { lines: OwnLine[]; source: string; model: boolean; note: string };

export function OwnRun({ suite, useOwn }: { suite: Suite; useOwn: (own: OwnLine[]) => void }) {
  const [prompt, setPrompt] = useState(suite.runs.find((r) => r.id === "v9")!.prompt);
  const [text, setText] = useState("");
  const [error, setError] = useState("");
  const [done, setDone] = useState<number>();
  const [result, setResult] = useState<{ own: OwnLine[]; model: number; sources: string[]; note: string }>();
  const runNo = useRef(0);

  const runAll = async () => {
    setError(""); setResult(undefined); setDone(0);
    const mine = ++runNo.current;
    const got = new Map<string, CaseResult>();
    const queue = suite.cases.map((c) => c.id);
    const work = async () => {
      for (let id = queue.shift(); id && mine === runNo.current; id = queue.shift()) {
        got.set(id, await call<CaseResult>("run/case", { case: id, prompt }));
        if (mine === runNo.current) setDone(got.size);
      }
    };
    try {
      await Promise.all([work(), work(), work()]);
      if (mine === runNo.current) {
        const all = suite.cases.map((c) => got.get(c.id)!);
        setResult({
          own: all.flatMap((r) => r.lines), model: all.filter((r) => r.model).length,
          sources: [...new Set(all.map((r) => r.source))], note: all.find((r) => r.note)?.note ?? "",
        });
      }
    } catch (e) { if (mine === runNo.current) setError((e as Error).message); }
    if (mine === runNo.current) { runNo.current++; setDone(undefined); }
  };
  const paste = async () => {
    setError("");
    try { useOwn((await call<{ own: OwnLine[] }>("run/parse", { text })).own); } catch (e) { setError((e as Error).message); }
  };

  return <>
    <h1>Put your own prompt through the same rules</h1>
    {error && <p className="error" role="alert">{error}</p>}
    <section className="two">
      <div>
        <h2>Run a prompt on the twelve test resumes</h2>
        <p className="notice">{suite.model ? "A model is connected. If it fails on a resume, plain rules rewrite that one and you are told."
          : "No model is connected here. Plain rules will rewrite the lines and will not read your prompt."}</p>
        <label className="stack">Prompt<textarea rows={8} maxLength={4000} value={prompt} onChange={(e) => setPrompt(e.target.value)} /></label>
        {done === undefined ? <button className="primary" disabled={!prompt.trim()} onClick={runAll}>Run on the test set</button>
          : <><p role="status">{done} of {suite.cases.length} resumes done</p><button onClick={() => { runNo.current++; setDone(undefined); }}>Stop</button></>}
        {result && <div className="reading"><p><b>{result.model} of {suite.cases.length} resumes were written by a model.</b> {result.model < suite.cases.length &&
          `Plain rules wrote ${result.model ? "the rest" : "them"}. ${result.note}`} Written by: {result.sources.join("; ")}.</p>
          <button className="primary" onClick={() => useOwn(result.own)}>Judge this run</button></div>}
      </div>
      <div>
        <h2>Paste outputs you already have</h2>
        <p>One JSON object a row, with <code>line</code> and <code>text</code>. Add <code>cents</code> and <code>seconds</code> to have the limits checked. The sample is what v9 wrote. Change a line and see what happens.</p>
        <label className="stack">Outputs<textarea rows={12} className="code" value={text} onChange={(e) => setText(e.target.value)} placeholder='{"line": "c01-a", "text": "Moved 14 services to Kubernetes"}' /></label>
        <div className="acts"><button className="primary" disabled={!text.trim()} onClick={paste}>Judge these outputs</button>
          <button onClick={() => setText(suite.sample_run.map((l) => JSON.stringify(l)).join("\n"))}>Fill in the sample</button></div>
      </div>
    </section>
    <section><h2>The test set</h2>
      <div className="scroll"><table><thead><tr><th>Test resume</th><th>Resume</th><th>Job</th></tr></thead>
        <tbody>{suite.cases.map((c) => <tr key={c.id}><td className="move"><b>{c.from} to {c.to.toLowerCase()}</b><br />{c.group}<br />{c.id}-a, {c.id}-b</td>
          <td className="pre">{c.resume}</td><td className="job">{c.job}</td></tr>)}</tbody></table></div></section>
  </>;
}
