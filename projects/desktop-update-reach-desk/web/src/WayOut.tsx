import type { MoveInputs, MovePlan, Rehearsal } from "./core/bridge.ts";
import type { Build, ReleaseFile } from "./core/types.ts";
import { FolderButton } from "./FolderButton.tsx";

interface Props {
  plan: MovePlan | null;
  inputs: MoveInputs;
  onInputs: (next: MoveInputs) => void;
  bridge: Build | null;
  rehearsal: Rehearsal | null;
  oldAddress: string;
  onOldAddress: (address: string) => void;
  sample: boolean;
  onSampleBridge: () => void;
  onBridgeFiles: (path: string, files: ReleaseFile[]) => void;
  onError: (message: string) => void;
  onAppUpdate: (text: string) => void;
  onDropBridge: () => void;
}

export function WayOut(p: Props) {
  const { plan, inputs, bridge, rehearsal } = p;
  const set = (part: Partial<MoveInputs>) => p.onInputs({ ...inputs, ...part });
  const canBridge = plan !== null && plan.pick !== "now";
  return (
    <section aria-labelledby="way-out">
      <h2 id="way-out">{plan ? `Way out for the ${plan.locked} locked-out Windows copies` : "Bridge rehearsal"}</h2>
      {plan && (
        <>
          <p>
            A bridge is one more release, {plan.bridgeVersion}. The old certificate signs it, so these copies take it, and it carries a new
            <code> app-update.yml</code> that accepts both names. {plan.releaseVersion !== plan.bridgeVersion && `After it they accept ${plan.releaseVersion}.`}
          </p>
          <div className="fields">
            <label>Release day<input type="date" value={inputs.day} onChange={(e) => e.target.value && set({ day: e.target.value })} /></label>
            <label>Old certificate signs until<input type="date" value={inputs.oldCertUntil} onChange={(e) => e.target.value && set({ oldCertUntil: e.target.value })} /></label>
            <label>Copies we accept to lose<input type="number" min={0} placeholder="0" value={inputs.maxLeft || ""} onChange={(e) => set({ maxLeft: Math.max(0, Math.floor(Number(e.target.value) || 0)) })} /></label>
            <label className="tick"><input type="checkbox" checked={inputs.secondAddress} onChange={(e) => set({ secondAddress: e.target.checked })} />We can publish at a second address</label>
          </div>
          <div className="scroll">
            <table className="routes">
              <thead><tr><th>Route</th><th className="num">Copies lost</th><th className="num">Wait</th><th>What it costs</th></tr></thead>
              <tbody>
                {plan.routes.map((r) => (
                  <tr key={r.id} className={r.id === plan.pick ? "picked" : r.possible ? "" : "off"}>
                    <th scope="row">{r.title}<br />{r.id === plan.pick && <span className="tag go">Advised</span>}{!r.possible && <span className="tag kept">Not possible</span>}</th>
                    <td className="num" data-label="Copies lost">{r.possible ? r.left : "–"}</td>
                    <td className="num" data-label="Wait">{r.possible ? `${r.days} ${r.days === 1 ? "day" : "days"}` : "–"}</td>
                    <td className="wide">{r.why}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="because" aria-live="polite">{plan.pick && <b>{plan.routes.find((r) => r.id === plan.pick)!.title}. </b>}{plan.because}</p>
          {plan.bridgeVersion && !bridge && canBridge && (
            <details>
              <summary>What to change in the build for {plan.bridgeVersion}</summary>
              <pre>{snippet(plan, inputs.secondAddress, p.oldAddress)}</pre>
            </details>
          )}
        </>
      )}
      <div className="row">
        {!bridge && p.sample && <button type="button" className="main" disabled={!canBridge} onClick={p.onSampleBridge}>Load the bridge build</button>}
        {!p.sample && <FolderButton kind="bridge" label="Open bridge folder" onFiles={p.onBridgeFiles} onError={p.onError} />}
        {!bridge && p.sample && !canBridge && <span>No bridge to load: the advice is to ship without one.</span>}
        {bridge && <button type="button" onClick={p.onDropBridge}>Remove the bridge</button>}
      </div>
      {bridge && rehearsal && (
        <div className="bridge">
          <h3>Bridge {bridge.feed?.version ?? "?"}: {rehearsal.go ? `${rehearsal.arrive} of ${rehearsal.total} copies get through` : "the rehearsal fails"}</h3>
          {rehearsal.reason && <p className="error">{rehearsal.reason}</p>}
          <p>
            Each installed copy above was walked over the files of both builds.
            {p.sample && ` The sample also loads ${plan?.releaseVersion ?? "the release"} built again, signed before its feed was written${rehearsal.sameAddress ? "" : ", and pointed at the second address"}.`} Edit the text below and the result above changes.
          </p>
          <label>Address installed copies read today<input type="url" value={p.oldAddress} onChange={(e) => p.onOldAddress(e.target.value)} /></label>
          <label>app-update.yml inside the bridge
            <textarea rows={7} spellCheck={false} wrap="off" value={bridge.appUpdateText ?? ""} onChange={(e) => p.onAppUpdate(e.target.value)} />
          </label>
        </div>
      )}
    </section>
  );
}

function snippet(plan: MovePlan, secondAddress: boolean, address: string): string {
  return `# electron-builder.yml, only for ${plan.bridgeVersion}
win:
  signtoolOptions:
    publisherName:
      - <name on the old certificate>
      - <name on the new certificate>
publish:
  provider: generic
  url: ${secondAddress ? "<second address>" : address || "<same address as today>"}

# Let electron-builder sign during the build. Then the feed is
# written after the signature, and its hash is right.`;
}
