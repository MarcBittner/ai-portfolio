import { useState } from "react";
import { addModuleMoves, addWorkspaceMoves, goneWhereTaken, plural } from "./draft";
import type { Decision, Draft, Result } from "./types";

const WORDS = { stop: "Do not publish", hold: "Publish, with a hold:", go: "Publish" };
const SHORT = { stop: "stop", hold: "publish with a hold", go: "publish" };

export function Verdict({ draft, result, change, waiting }: {
  draft: Draft; result: Result; change: (d: Draft) => void; waiting: boolean;
}) {
  const { decision, fix } = result;
  const gone = goneWhereTaken(result);
  const way = decision.status === "stop" ? result.options.find((o) => o.status !== "stop") : undefined;
  const others = Object.keys(fix.workspaces).length;
  return (
    <section className={`verdict ${decision.status}`}>
      <div className="question">
        <p>
          Module <code>{draft.module}</code>, published as {result.current_version}. Which number may the next release
          carry?
        </p>
        <div className="versions" role="group" aria-label="Version to publish">
          {result.options.map((o) => (
            <button key={o.version} aria-pressed={o.version === decision.version} className={o.status}
              onClick={() => change({ ...draft, version: o.version })}>
              <b>{o.version}</b> <span>{o.kind}</span>
              <small>{plural(o.auto.length, "workspace")} {o.auto.length === 1 ? "takes" : "take"} it on the next run</small>
              <small className="call">{SHORT[o.status]}</small>
            </button>
          ))}
        </div>
      </div>
      <div className="answer" aria-live="polite">
        <h1>{WORDS[decision.status]} {decision.version}</h1>
        {decision.reasons.map((r) => <p key={r}>{r}</p>)}
        {decision.status === "go" && (
          <p>{gone === 0 ? "No workspace loses an object." : `${plural(gone, "object")} would be destroyed or replaced. `
            + "None is known to hold data or cut a service off, but read the plans first."}</p>
        )}
        {way && <p><b>The same change may go out as {way.version}.</b> Press that number to see why.</p>}
        {(fix.module_count > 0 || fix.workspace_count > 0) && (
          <div className="fix">
            <p>
              <b>Missing moved blocks.</b> With them, destroyed or replaced objects go
              from {fix.destroys_before} to {fix.destroys_after} across all workspaces.
            </p>
            {fix.module_count > 0 && (
              <button className="main" disabled={waiting} onClick={() => change(addModuleMoves(draft, result))}>
                Add {plural(fix.module_count, "moved block")} to the module
              </button>
            )}
            {fix.workspace_count > 0 && (
              <button className="main" disabled={waiting} onClick={() => change(addWorkspaceMoves(draft, result))}>
                Add {plural(fix.workspace_count, "moved block")} to {plural(others, "workspace")}
              </button>
            )}
            <details>
              <summary>Show the blocks</summary>
              {fix.module && <><h4>Module, moved.tf</h4><pre>{fix.module}</pre></>}
              {Object.entries(fix.workspaces).map(([name, text]) => (
                <div key={name}><h4>{name}</h4><pre>{text}</pre></div>
              ))}
              {fix.workspace_count > 0 && (
                <p>These instance keys come from each workspace's own inputs, so one shared block cannot name them.</p>
              )}
            </details>
          </div>
        )}
        {fix.by_hand.map((t) => <p key={t} className="ask">Check by hand: {t}.</p>)}
        {result.notes && <Notes text={result.notes} decision={decision} />}
      </div>
    </section>
  );
}

function Notes({ text, decision }: { text: string; decision: Decision }) {
  const [copied, setCopied] = useState("");
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied("Copied");
    } catch {
      setCopied("Open the note below and copy it by hand");
    }
  };
  return (
    <div className="fix">
      <button className="main" onClick={copy}>Copy release note</button> <span role="status">{copied}</span>
      <details><summary>Read the note for {decision.version}</summary><pre className="wrap">{text}</pre></details>
    </div>
  );
}
