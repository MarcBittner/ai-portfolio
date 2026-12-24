import type { Config, Guards } from "./api";

export const CANDIDATE: Config = {
  retrieval: "hybrid",
  prompt: "v2",
  guards: { cite: true, planted: true, pii: true, backstop: false },
};

const GUARD_LABELS: Record<keyof Guards, string> = {
  cite: "Drop unsupported claims",
  planted: "Drop planted instructions",
  pii: "Remove contact details",
  backstop: "Quote matches when the model gives up",
};

export default function ConfigForm({ value, onChange }: { value: Config; onChange: (c: Config) => void }) {
  return (
    <div className="row">
      <label>
        Retrieval{" "}
        <select value={value.retrieval} onChange={(e) => onChange({ ...value, retrieval: e.target.value })}>
          <option value="hybrid">keyword + vector</option>
          <option value="keyword">keyword only</option>
        </select>
      </label>
      <label>
        Prompt{" "}
        <select value={value.prompt} onChange={(e) => onChange({ ...value, prompt: e.target.value })}>
          <option value="v1">v1 summarise</option>
          <option value="v2">v2 cite every sentence</option>
          <option value="v3">v3 copy sentences word for word</option>
        </select>
      </label>
      {(Object.keys(GUARD_LABELS) as (keyof Guards)[]).map((g) => (
        <label key={g}>
          <input type="checkbox" checked={value.guards[g]}
            onChange={(e) => onChange({ ...value, guards: { ...value.guards, [g]: e.target.checked } })} />{" "}
          {GUARD_LABELS[g]}
        </label>
      ))}
    </div>
  );
}
