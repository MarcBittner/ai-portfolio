import { useState } from "react";
import { readBootLog } from "./api";
import type { BootTimes, Facts } from "./types";

type NumberKey = { [K in keyof Facts]: Facts[K] extends number ? K : never }[keyof Facts];

const GROUPS: { title: string; fields: [NumberKey, string][] }[] = [
  { title: "A new pod", fields: [["pull_s", "Schedule and pull, s"], ["boot_s", "Boot until it listens, s"], ["warm_s", "Warm-up after that, s"], ["cold_percent", "Capacity when cold, %"]] },
  { title: "Load", fields: [["rps_per_pod", "Requests/s one warm pod serves"], ["slow_percent", "Long requests, %"], ["slow_s", "Longest request, s"], ["propagation_s", "Endpoint update takes, s"]] },
  { title: "PostgreSQL", fields: [["db_pool", "Pool per pod"], ["db_other", "Connections of others"], ["db_max", "Usable connections"]] },
  { title: "Your limit", fields: [["accept_failed", "Failed requests you accept per deploy"]] },
];

export function NumberField({ label, value, onChange }: { label: string; value: number; onChange: (n: number) => void }) {
  const [text, setText] = useState<string | null>(null);
  return (
    <label className="field">
      <span>{label}</span>
      <input type="number" min={0} value={text ?? value} onBlur={() => setText(null)}
        onChange={(e) => {
          setText(e.target.value);
          if (e.target.value !== "" && Number.isFinite(e.target.valueAsNumber)) onChange(e.target.valueAsNumber);
        }} />
    </label>
  );
}

export function FactsForm({ facts, log, onChange }: { facts: Facts; log: string; onChange: (f: Facts) => void }) {
  const [text, setText] = useState(log);
  const [found, setFound] = useState<BootTimes | null>(null);
  const [error, setError] = useState("");
  const [traffic, setTraffic] = useState(facts.traffic.join(" "));
  const [trafficError, setTrafficError] = useState("");

  const read = async () => {
    setError("");
    setFound(null);
    try {
      const times = await readBootLog(text);
      setFound(times);
      onChange({ ...facts, boot_s: times.boot_s, warm_s: times.warm_s });
    } catch (e) {
      setError((e as Error).message);
    }
  };
  const useTraffic = () => {
    const numbers = traffic.split(/[\s,;]+/).filter(Boolean).map(Number);
    if (numbers.length !== 24 || numbers.some((n) => !Number.isFinite(n) || n < 0)) {
      setTrafficError(`Give 24 numbers, one per hour from 00:00. There are ${numbers.length}.`);
      return;
    }
    setTrafficError("");
    onChange({ ...facts, traffic: numbers });
  };

  return (
    <div className="facts">
      <p className="hint">A manifest does not say any of this, and the answer depends on all of it.</p>
      <div className="groups">
        {GROUPS.map((group) => (
          <fieldset key={group.title}>
            <legend>{group.title}</legend>
            {group.fields.map(([key, label]) => (
              <NumberField key={key} label={label} value={facts[key]} onChange={(n) => onChange({ ...facts, [key]: n })} />
            ))}
            {group.title === "A new pod" && (
              <label className="field">
                <span>Path that waits for the warm-up</span>
                <input value={facts.warm_path} placeholder="none" onChange={(e) => onChange({ ...facts, warm_path: e.target.value.trim() })} />
              </label>
            )}
            {group.title === "Load" && (
              <label className="field">
                <span>On SIGTERM the app</span>
                <select value={facts.on_sigterm} onChange={(e) => onChange({ ...facts, on_sigterm: e.target.value as Facts["on_sigterm"] })}>
                  <option value="drain">finishes its requests</option>
                  <option value="exit">exits at once</option>
                </select>
              </label>
            )}
          </fieldset>
        ))}
      </div>
      <div className="two">
        <div>
          <label className="area">
            <span>Startup log of one pod</span>
            <textarea rows={8} spellCheck={false} wrap="off" value={text} onChange={(e) => setText(e.target.value)}
              placeholder={"2026-03-02T14:00:01Z Starting\n2026-03-02T14:00:09Z Listening on :8080"} />
          </label>
          <button type="button" onClick={read} disabled={!text.trim()}>Read boot times from log</button>
          {found && <p className="hint">Boot {found.boot_s} s, warm-up {found.warm_s} s. Read from: <code>{found.listening_line}</code>{found.warm_line && <> and <code>{found.warm_line}</code></>}</p>}
          {error && <p className="error" role="alert">{error}</p>}
        </div>
        <div>
          <label className="area">
            <span>Requests/s by hour, US Central, 24 numbers from 00:00</span>
            <textarea rows={8} value={traffic} onChange={(e) => setTraffic(e.target.value)} />
          </label>
          <button type="button" onClick={useTraffic}>Use this traffic</button>
          {trafficError && <p className="error" role="alert">{trafficError}</p>}
        </div>
      </div>
    </div>
  );
}
