import { useEffect, useState } from "react";
import { post } from "./api";
import { Contract, Desk, Recording } from "./lib";

function Findings({ got }: { got: Contract }) {
  return <ul className="findings">{got.findings.map((f) => <li key={f.name} className={f.ok ? "ok" : "bad"}>
    <span aria-hidden>{f.ok ? "✓" : "✕"}</span><div><b>{f.name}.</b> {f.text}{f.effect && <em> {f.effect.charAt(0).toUpperCase() + f.effect.slice(1)}.</em>}</div></li>)}</ul>;
}

type Props = { desk: Desk; provider: string; busy: boolean; onProvider: (id: string) => void; onUse: (id: string, r: Recording) => void };

export default function Evidence({ desk, provider, busy, onProvider, onUse }: Props) {
  const mine = desk.providers.find((p) => p.id === provider)!;
  const [draft, setDraft] = useState("");
  const [probe, setProbe] = useState<{ why: string; result: Contract; recording: Recording } | null>(null);
  const [probing, setProbing] = useState(false);
  const [note, setNote] = useState("");
  useEffect(() => { setDraft(mine.recording?.stream ?? ""); setNote(""); }, [mine.id, mine.recording?.stream]);
  const after = desk.after_fix[provider];
  const sent = mine.recording?.sent ?? Object.values(desk.after_fix)[0]?.sent ?? desk.providers.find((p) => p.recording)?.recording?.sent
    ?? { prompt_tokens: 2140, repeated_tokens: 1792, tool: { name: "find_flights", required: ["from", "to", "day"] } };

  async function live() {
    setProbing(true);
    setNote("");
    try { setProbe(await post("/api/probe", {})); } catch (e) { setNote((e as Error).message); }
    setProbing(false);
  }

  return (
    <section id="evidence" className="panel">
      <h2>What each provider really sends back</h2>
      <p>The same request went to each provider: {sent.prompt_tokens.toLocaleString("en-US")} input tokens, {sent.repeated_tokens.toLocaleString("en-US")} of them sent before, and one tool, <code>{sent.tool.name}</code>. The recorded answer decides what may be routed there.</p>
      <div className="tabs" role="group" aria-label="Provider">{desk.providers.map((p) => {
        const faults = p.contract?.findings.filter((f) => !f.ok).length ?? 0;
        return <button key={p.id} aria-pressed={p.id === provider} onClick={() => onProvider(p.id)}>{p.id} <small>{!p.contract ? "no recording" : faults ? `${faults} ${faults > 1 ? "faults" : "fault"}` : "✓"}</small></button>;
      })}</div>
      <div className="two">
        <div>
          {mine.contract ? <Findings got={mine.contract} /> : <p>No recording. The plan trusts this provider until you paste one.</p>}
          {mine.keeps_prompts && <p className="flag">{mine.id} keeps prompts, so private routes do not go there.</p>}
          {after && after.stream !== mine.recording?.stream && <button disabled={busy} onClick={() => onUse(provider, after)}>Load the recording after the fix</button>}
        </div>
        <div>
          <label htmlFor="stream">Recorded stream from {mine.id}. Edit it or paste your own.</label>
          <textarea id="stream" rows={11} spellCheck={false} value={draft} onChange={(e) => setDraft(e.target.value)} />
          <button className="quiet" disabled={busy || draft === (mine.recording?.stream ?? "")} onClick={() => draft.length > 60_000 ? setNote("The recording is over 60,000 characters. Paste one answer only.") : onUse(provider, { sent, stream: draft })}>Check this stream and plan again</button>
        </div>
      </div>
      <div className="probe">
        <button className="quiet" disabled={probing} onClick={live}>{probing ? "Waiting for the answer" : "Test the connected model"}</button>
        <span className="dim">If a model is connected, this sends it one real request with a tool and checks the stream, the request ID and the tool call.</span>
        {probe && <div className="probed"><p role="status"><b>{probe.why}</b></p><Findings got={probe.result} /></div>}
      </div>
      {note && <p className="error" role="alert">{note}</p>}
    </section>
  );
}
