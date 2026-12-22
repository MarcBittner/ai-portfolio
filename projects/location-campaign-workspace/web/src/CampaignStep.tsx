import { useState } from "react";
import type { Audience, Measurement } from "../../src/shared/types.js";
import { api } from "./api.js";

const pct = (n: number) => `${(n * 100).toFixed(1)}%`;
const points = (n: number) => `${n >= 0 ? "+" : ""}${n.toFixed(1)}`;

export function CampaignStep({ audiences }: { audiences: Audience[] }) {
  const [audienceId, setAudienceId] = useState("");
  const [budget, setBudget] = useState(6000);
  const [holdoutPercent, setHoldout] = useState(20);
  const [result, setResult] = useState<Measurement>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const chosen = audiences.find((a) => a.id === audienceId) ?? audiences.at(-1);

  async function run() {
    if (!chosen) return;
    setBusy(true);
    setError("");
    try {
      setResult(await api<Measurement>("/api/campaigns", { audienceId: chosen.id, name: `${chosen.name} offer`, budget, holdoutPercent }));
    } catch (e) {
      setResult(undefined);
      setError((e as Error).message);
    }
    setBusy(false);
  }

  return (
    <section id="campaign" aria-labelledby="campaign-h">
      <h2 id="campaign-h">3. Run a campaign and measure visit lift</h2>
      {!chosen ? (
        <p>Save an audience in step 2 first.</p>
      ) : (
        <div className="row">
          <label>Audience
            <select value={chosen.id} onChange={(e) => setAudienceId(e.target.value)}>
              {audiences.map((a) => <option key={a.id} value={a.id}>{a.name} ({a.devices.toLocaleString()})</option>)}
            </select>
          </label>
          <label>Budget, USD<input type="number" min={100} step={500} value={budget} onChange={(e) => setBudget(Math.trunc(Number(e.target.value)))} /></label>
          <label>Holdout, percent not shown the ad<input type="number" min={5} max={50} value={holdoutPercent} onChange={(e) => setHoldout(Math.trunc(Number(e.target.value)))} /></label>
          <button className="primary" onClick={run} disabled={busy}>Run campaign</button>
        </div>
      )}
      {error && <p className="error" role="alert">{error}</p>}
      {result && (
        <div className={`result ${result.verdict}`} role="status">
          <h3>
            {result.verdict === "lift" && `Visit lift: ${points(result.liftPoints)} points`}
            {result.verdict === "no-clear-lift" && "No clear lift. Do not report one."}
            {result.verdict === "too-small" && "Groups too small to measure."}
          </h3>
          <p>
            Saw the ad: {result.exposed.visited} of {result.exposed.devices.toLocaleString()} visited your stores ({pct(result.exposed.rate)}). Held out:{" "}
            {result.holdout.visited} of {result.holdout.devices.toLocaleString()} ({pct(result.holdout.rate)}).
          </p>
          {result.verdict !== "too-small" && <p>95% range of the difference: {points(result.low)} to {points(result.high)} points.</p>}
          {result.costPerIncrementalVisitor !== null && (
            <p><strong>{result.incrementalVisitors} extra visitors, ${result.costPerIncrementalVisitor.toFixed(2)} each.</strong></p>
          )}
          {result.verdict !== "lift" && <p>Cost per extra visitor is withheld. Widen the audience, or raise the budget or holdout.</p>}
        </div>
      )}
    </section>
  );
}
