import type { Case, Look, Trigger } from "./types";

type Props = { draft: Case; look: Look | null; busy: boolean; changed: boolean; onChange: (c: Case) => void; onReplay: () => void };

const DEFAULTS: Record<Trigger["kind"], Trigger> = {
  slow: { kind: "slow", factor: 4, seconds: 45 },
  pods: { kind: "pods", factor: 2, seconds: 60 },
  spike: { kind: "spike", factor: 3, seconds: 30 },
};

export default function Inputs({ draft, look, busy, changed, onChange, onReplay }: Props) {
  const pool = look?.pool.name ?? "The last service";
  const set = (part: Partial<Case>) => onChange({ ...draft, ...part });
  const num = (label: string, key: keyof Case, unit: string) => (
    <label>
      <span>{label}</span>
      <span className="field">
        <input
          type="number"
          step="any"
          inputMode="decimal"
          value={(draft[key] as number | null) ?? ""}
          onChange={(e) => set({ [key]: e.target.value === "" ? null : Number(e.target.value) })}
        />
        <em>{unit}</em>
      </span>
    </label>
  );
  const t = draft.trigger;
  const setT = (part: Partial<Trigger>) => set({ trigger: { ...t, ...part } });

  return (
    <form
      className="panel inputs"
      onSubmit={(e) => {
        e.preventDefault();
        onReplay();
      }}
    >
      <h2>Your system</h2>
      <fieldset>
        <legend>The failure</legend>
        <label className="wide">
          <span>What goes wrong</span>
          <select value={t.kind} onChange={(e) => set({ trigger: DEFAULTS[e.target.value as Trigger["kind"]] })}>
            <option value="slow">{pool} gets slower</option>
            <option value="pods">{pool} loses pods</option>
            <option value="spike">Traffic spike</option>
          </select>
        </label>
        <label>
          <span>{t.kind === "pods" ? "Pods lost" : "How much"}</span>
          <span className="field">
            <input type="number" step="any" value={t.factor ?? ""} onChange={(e) => setT({ factor: e.target.value === "" ? (null as never) : Number(e.target.value) })} />
            <em>{t.kind === "pods" ? "pods" : "times"}</em>
          </span>
        </label>
        <label>
          <span>Lasts</span>
          <span className="field">
            <input type="number" step="any" value={t.seconds ?? ""} onChange={(e) => setT({ seconds: e.target.value === "" ? (null as never) : Number(e.target.value) })} />
            <em>s</em>
          </span>
        </label>
      </fieldset>
      <fieldset>
        <legend>What the manifests do not say</legend>
        {num("Requests per second", "rate", "/s")}
        {num("One call takes", "service_ms", "ms")}
        {num("Client tries", "client_tries", "tries")}
        {num("SLO", "slo", "%")}
        {num("You act after", "act_after", "s")}
        {num("One pod a month", "pod_cost", "$")}
        <details className="wide">
          <summary>More settings</summary>
          <div className="more">
            {num("Client timeout", "client_timeout_s", "s")}
            {num("Client waits before a retry", "client_backoff_s", "s")}
            {num("Good answer within", "good_within_s", "s")}
            {num("One pod handles at once", "slots_per_pod", "calls")}
          </div>
          <p className="hint">Leave "One pod handles at once" empty to read gunicorn workers and threads from the Deployment.</p>
        </details>
      </fieldset>
      <label className="yaml">
        <span>Manifests: VirtualService, DestinationRule, Deployment, Service, HorizontalPodAutoscaler</span>
        <textarea spellCheck={false} value={draft.manifests} onChange={(e) => set({ manifests: e.target.value })} />
      </label>
      <p className="hint">Paste your own. They are replayed in memory and not stored.</p>
      {changed && look && <p className="hint">You changed the settings. The results on this page are from before.</p>}
      <button className={changed ? "main" : ""} disabled={busy}>
        {busy ? "Replaying…" : "Replay this failure"}
      </button>
    </form>
  );
}
