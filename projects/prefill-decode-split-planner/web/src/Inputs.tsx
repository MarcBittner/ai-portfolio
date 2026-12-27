import { useEffect, useState } from "react";
import { GPUS, kvRoom, type Weights } from "./hardware";
import { kvBytesPerToken, totalParams } from "./model";
import { CONFIGS } from "./models";
import { MODELS, OWN, type Ready, type Setup } from "./setup";
import { WORKLOADS } from "./traffic";

/** Keeps what is typed until the field is left, so that half a number starts nothing. */
function Num({ label, unit, value, onSet, step = 1 }: { label: string; unit: string; value: number; onSet: (v: number) => void; step?: number }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const commit = () => { const v = text.trim() === "" ? NaN : Number(text); if (!Object.is(v, value)) onSet(v); };
  return (
    <label className="field"><span>{label}</span>
      <span className="with-unit"><input type="number" step={step} value={text} inputMode="decimal"
        onChange={(e) => setText(e.target.value)} onBlur={commit} onKeyDown={(e) => e.key === "Enter" && commit()} /> {unit}</span>
    </label>
  );
}

const LOG = "arrival_s,prompt_tokens,output_tokens,cached_tokens";

function sampleLog() {
  // Two bursts with a lull between them: the shape a drawn trace does not have.
  const rows = Array.from({ length: 120 }, (_, i) => {
    const at = i < 60 ? i * 0.05 : 12 + (i - 60) * 0.05;
    return `${at.toFixed(2)},${6000 + ((i * 7919) % 9000)},${120 + ((i * 101) % 300)},0`;
  });
  return [LOG, ...rows].join("\n");
}

export function Inputs({ setup, onChange, ready }: { setup: Setup; onChange: (s: Setup) => void; ready: Ready | null }) {
  const w = setup.workload;
  const set = (part: Partial<Setup>) => onChange({ ...setup, ...part });
  const work = (part: Partial<typeof w>) => set({ workload: { ...w, ...part, id: "own", name: "Own" }, log: "" });
  const [config, setConfig] = useState(setup.config);
  const [log, setLog] = useState(setup.log);
  useEffect(() => { setConfig(setup.config); setLog(setup.log); }, [setup.config, setup.log]);

  return (
    <section className="inputs" id="case" aria-label="Your case">
      <h2>Workload</h2>
      <div className="tabs">{WORKLOADS.map((x) => (
        <button key={x.id} aria-pressed={x.id === w.id && !setup.log} onClick={() => set({ workload: x, log: "" })}>{x.name}</button>
      ))}</div>
      {setup.log
        ? <p>Your log: {ready ? `${ready.traces[0].length} requests, recorded at ${ready.logRate!.toFixed(1)} a second.` : "not usable yet."}{" "}
          <button className="link" onClick={() => set({ log: "" })}>Back to a described workload</button></p>
        : <div className="fields">
          <Num label="Prompt" unit="tokens" value={w.prompt} onSet={(v) => work({ prompt: v })} />
          <Num label="Answer" unit="tokens" value={w.output} onSet={(v) => work({ output: v })} />
          <Num label="Prompt already cached" unit="%" value={Math.round(w.cachedShare * 100)} onSet={(v) => work({ cachedShare: v / 100 })} />
        </div>}
      <div className="fields">
        <Num label="First token (TTFT) within" unit="ms" value={w.ttftMs} onSet={(v) => set({ workload: { ...w, ttftMs: v } })} />
        <Num label="Then per token (TPOT)" unit="ms" value={w.tpotMs} onSet={(v) => set({ workload: { ...w, tpotMs: v } })} />
      </div>

      <h2>Model</h2>
      <label className="field"><span>Shape</span>
        <select value={setup.model} onChange={(e) => set({ model: e.target.value })}>{MODELS.map((m) => <option key={m}>{m}</option>)}</select></label>
      <label className="field"><span>Weights</span>
        <select value={setup.weights} onChange={(e) => set({ weights: e.target.value as Weights })}>
          <option value="bf16">BF16</option><option value="fp8">FP8</option><option value="int4">INT4, computed in BF16</option>
        </select></label>
      {ready && <p className="quiet">{(totalParams(ready.model) / 1e9).toFixed(0)} billion weights, {ready.model.attention}{ready.model.experts ? `, ${ready.model.experts} experts` : ""}.
        KV cache {Math.round(kvBytesPerToken(ready.model) / 1000)} KB per token, room for {(kvRoom(ready.fleet.server) / 1e6).toFixed(1)} million tokens per server.</p>}

      <h2>Fleet</h2>
      <label className="field"><span>GPU</span>
        <select value={setup.gpu} onChange={(e) => set({ gpu: e.target.value })}>{GPUS.map((g) => <option key={g.id}>{g.id}</option>)}</select></label>
      <div className="fields">
        <Num label="GPUs per server" unit="" value={setup.gpus} onSet={(v) => set({ gpus: v })} />
        <Num label="Servers" unit="" value={setup.servers} onSet={(v) => set({ servers: v })} />
        <Num label="Network per GPU" unit="Gbit/s" value={setup.gbit} onSet={(v) => set({ gbit: v })} />
        <Num label="Price" unit="$ per GPU hour" step={0.1} value={setup.gpuHour} onSet={(v) => set({ gpuHour: v })} />
        <Num label="Split must gain at least" unit="%" value={setup.margin} onSet={(v) => set({ margin: v })} />
      </div>
      <label className="check"><input type="checkbox" checked={setup.streamed} onChange={(e) => set({ streamed: e.target.checked })} /> Send the KV cache layer by layer during prefill</label>

      <details>
        <summary>Your own model, log and measurements</summary>
        <h3>config.json</h3>
        <textarea rows={5} spellCheck={false} aria-label="config.json" value={config} onChange={(e) => setConfig(e.target.value)} />
        <div className="buttons">
          <button className="plain" onClick={() => set({ config, model: OWN })}>Use this config</button>
          <button className="link" onClick={() => setConfig(JSON.stringify(CONFIGS["Qwen3-235B-A22B"], null, 1))}>Fill in an example</button>
        </div>
        <h3>Request log</h3>
        <p className="quiet">CSV with <code>arrival_s, prompt_tokens, output_tokens</code> and, if known, <code>cached_tokens</code>. It stays in your browser.</p>
        <textarea rows={5} spellCheck={false} aria-label="Request log" value={log} onChange={(e) => setLog(e.target.value)} />
        <div className="buttons">
          <button className="plain" onClick={() => set({ log: log.trim() ? log : `${LOG}\n` })}>Use this log</button>
          <button className="link" onClick={() => setLog(sampleLog())}>Fill in an example</button>
        </div>
        <h3>Two measurements of one server</h3>
        <p className="quiet">The formula assumes half the peak compute and 60% of the peak bandwidth. Two numbers from your own benchmark replace that. 0 means not measured.</p>
        <div className="fields">
          <Num label="Prompt speed, 2,048-token prompts" unit="tokens/s" value={setup.promptRate} onSet={(v) => set({ promptRate: v })} />
          <Num label="Decode step, 32 requests of 2,000 tokens" unit="ms" value={setup.decodeMs} onSet={(v) => set({ decodeMs: v })} />
        </div>
        {ready && <p className="quiet">In use: {Math.round(100 * ready.fleet.server.computeShare)}% of peak compute, {Math.round(100 * ready.fleet.server.memoryShare)}% of peak bandwidth.</p>}
      </details>
    </section>
  );
}
