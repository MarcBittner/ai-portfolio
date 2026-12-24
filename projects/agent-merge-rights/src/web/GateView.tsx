import { useState } from "react";
import { type Decision, gate } from "../core/gate.ts";
import { metricsText } from "../core/metrics.ts";
import type { Policy } from "../core/policy.ts";
import { applyRequest, type SampleRequest, sampleRequests } from "../core/sample-requests.ts";
import { sentence } from "../core/sentences.ts";
import type { MeasuredChange } from "../engine/measure.ts";
import type { Files } from "../engine/types.ts";
import { measureHere } from "./engine.ts";
import { Diff } from "./ui.tsx";

const WORDS = { merge: "An agent may merge", person: "Waits for a person", blocked: "Blocked", "not an agent": "Not an agent" };

interface Props {
  files: Files;
  /** Gives the rights measured in this tab, and measures first if there are none yet. */
  currentPolicy: () => Promise<Policy>;
  decisions: Record<string, Decision>;
  setDecision: (id: string, decision: Decision) => void;
  busy: boolean;
}

export function GateView({ files, currentPolicy, decisions, setDecision, busy }: Props) {
  const [running, setRunning] = useState<string | null>(null);
  const [trouble, setTrouble] = useState<Record<string, string>>({});

  async function run(request: SampleRequest) {
    setRunning(request.id);
    setTrouble({ ...trouble, [request.id]: "" });
    try {
      const policy = await currentPolicy();
      setDecision(request.id, await gate({ before: files, after: applyRequest(files, request), policy, author: request.author, measure: (tree, only) => measureHere(tree, only) }));
    } catch (error) {
      setTrouble({ ...trouble, [request.id]: error instanceof Error ? error.message : String(error) });
    } finally {
      setRunning(null);
    }
  }

  const made = Object.values(decisions);
  return (
    <>
      <p>Five merge requests by an agent. The gate uses the rights from the table. It is the same code as the command in the CI job.</p>
      {sampleRequests.map((request, index) => {
        const decision = decisions[request.id];
        return (
          <section key={request.id} className="request">
            <h2>{index + 1}. {request.title}</h2>
            <p>{request.about}</p>
            <details><summary>The change</summary>{request.edits.map((edit, at) => <div key={at}><code>{edit.file}</code><Diff lines={editLines(edit.from, edit.to)} /></div>)}</details>
            <button className="main" disabled={busy || running !== null} onClick={() => run(request)}>{running === request.id ? "Running ..." : "Run the gate"}</button>
            {trouble[request.id] && <p className="trouble" role="alert">{trouble[request.id]}</p>}
            {decision && (
              <div role="status" className={`decision ${decision.outcome}`}>
                <strong>{WORDS[decision.outcome]}</strong>
                <ul className="plain">{decision.reasons.map((reason) => <li key={reason}>{reason}</li>)}</ul>
                <Changes title="No longer caught" changes={decision.lost} open />
                <Changes title="Wrong changes that would have passed there" changes={decision.wouldPass} />
                <small>{decision.testRuns === 0 ? "No test run was needed." : `${decision.testRuns} test runs, ${decision.seconds.toFixed(1)} s, in this tab.`}</small>
              </div>
            )}
          </section>
        );
      })}
      {made.length > 0 && (
        <details className="file"><summary>Numbers of the gate <span>Prometheus text, for the metrics report of GitLab</span></summary><pre>{metricsText(made)}</pre></details>
      )}
    </>
  );
}

function editLines(from: string, to: string): string[] {
  const [old, now] = [from.replace(/\n$/, "").split("\n"), to.replace(/\n$/, "").split("\n")];
  return [...old.filter((line) => !now.includes(line)).map((line) => `- ${line}`), ...now.map((line) => (old.includes(line) ? `  ${line}` : `+ ${line}`))];
}

function Changes({ title, changes, open = false }: { title: string; changes: MeasuredChange[]; open?: boolean }) {
  if (changes.length === 0) return null;
  return <details open={open}><summary>{title}: {changes.length}</summary><ul>{changes.map((change) => <li key={change.key}>{sentence(change)}</li>)}</ul></details>;
}
